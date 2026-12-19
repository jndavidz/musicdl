'''
Function:
    Unified four-platform 320k MP3 selection (K-01, unified-music-library).

    One capability shared by the kwqq-api HTTP seam, Songloft's play-triggered
    library download and the musicdl WebGUI. Given an artist + title identity,
    it walks 酷狗/网易云/酷我/QQ in order, normalizes and exactly matches the
    identity, excludes version variants (Live/伴奏/翻唱/Remix/铃声版/...),
    screens candidates by metadata for a REAL 320k MP3, downloads the bytes and
    re-verifies the actual bitrate / sample-rate / integrity, then moves to the
    next platform candidate on any failure.

    Contract decisions (spec + architecture裁决 2026-12-19):
      - never transcode, never pass a lower bitrate off as 320k;
      - business miss (no exact identity / no qualifying 320k) != upstream fault;
      - provenance (source platform) and delivered quality stay in the result;
      - the downloader is an injected seam (app.state.selection_downloader) so the
        whole capability is exercisable offline with fake sources and fake bytes.

    The pure helpers (normalize_text / is_variant / identity_match / screen_320k_meta
    / verify_mp3) have no app/config dependency and are imported by the WebGUI too,
    so "manual pick also judged by quality re-verification" uses the same rules.
'''
import re
import base64
import asyncio
import unicodedata

from server.adapters import AdapterError

'''fallback order is the platform order fixed by the spec: 酷狗/网易云/酷我/QQ'''
UNIFIED_PLATFORMS = ('kugou', 'netease', 'kuwo', 'qq')

'''accepted real-CBR-320k band (kbps). Declarations and measured frames must both
   fall inside it; the file is never transcoded or rounded up to pretend 320k.'''
BITRATE_MIN, BITRATE_MAX = 300, 340
'''MPEG-1 Layer III CBR 320k frame bitrate index is 14; only these sample rates are
   sane for a 320k MP3 master.'''
SAMPLE_RATES = {32000, 44100, 48000}
MIN_DURATION_S, MAX_DURATION_S = 1, 6 * 3600
MAX_DOWNLOAD_BYTES = 60 * 1024 * 1024   # hard bound on a single candidate fetch

_VARIANT_WORDS = (
    'live', '现场', '演唱会', '伴奏', '翻唱', 'cover', 'remix', '混音', '铃声',
    '来电', 'dj', 'karaoke', '卡拉ok', '纯音乐', 'inst', 'instrumental', 'acoustic',
    '不插电', 'remaster', '重制', 'demo', '试听',
)
_BRACKETS_RE = re.compile(r'[（(\[【]([^)）\]】]*)[)）\]】]')
_VARIANT_TOKEN_RE = [re.compile(r'(?:^|[\s\-—_])' + re.escape(w) + r'版?(?:$|[\s\-—_(（\[])', re.I)
                     for w in _VARIANT_WORDS]


def normalize_text(text) -> str:
    '''NFKC (full/half width unify) + casefold + strip + collapse whitespace.
       Used for BOTH artist and title so "王 菲"/"王菲"/"Wáng Fěi" style width and
       spacing differences do not defeat exact matching. Punctuation is kept —
       identity is exact, not fuzzy.'''
    if text is None:
        return ''
    return ' '.join(unicodedata.normalize('NFKC', str(text)).casefold().split())


def is_variant(title) -> bool:
    '''True when the title carries a version suffix that must be excluded from
       same-song comparison: bracketed Live/伴奏/翻唱/Remix/铃声 etc., or a bare
       token at a word boundary. Applied to BOTH the requested title and the
       candidate title, so a request for "歌曲 (Live)" is rejected as a variant
       instead of silently matching a studio master.'''
    t = normalize_text(title)
    if not t:
        return False
    for seg in _BRACKETS_RE.findall(t):
        if any(w in seg for w in _VARIANT_WORDS):
            return True
    return any(rx.search(t) for rx in _VARIANT_TOKEN_RE)


def _artist_parts(value) -> str:
    '''First (lead) artist is the identity anchor; applied SYMMETRICALLY to the
       request and the candidate, so "A / B" matches on both sides.'''
    return re.split(r'[/、,&]|feat\.?', normalize_text(value))[0].strip()


def identity_match(item: dict, artist: str, title: str) -> bool:
    '''Normalized EXACT match on artist (lead) + title; variants excluded on both
       sides. A candidate with a missing artist/title can never match.'''
    want_a, want_t = _artist_parts(artist), normalize_text(title)
    if not want_a or not want_t or is_variant(title):
        return False
    cand_t = normalize_text(item.get('name') or item.get('song_name'))
    if not cand_t or cand_t != want_t or is_variant(cand_t):
        return False
    cand_a = _artist_parts(item.get('singer') or item.get('singers'))
    return bool(cand_a) and cand_a == want_a


def _bitrate_of(item: dict):
    '''Declared bitrate (kbps) from an explicit field, else derived from size/
       duration. None when neither is trustworthy.'''
    v = item.get('bitrate_kbps')
    if v is not None:
        try:
            return int(round(float(v)))
        except (TypeError, ValueError):
            return None
    try:
        size, dur = int(item.get('size_bytes')), float(item.get('duration_s'))
        if size > 0 and dur > 0:
            return int(round(size * 8 / dur / 1000))
    except (TypeError, ValueError):
        pass
    return None


def screen_320k_meta(item: dict):
    '''Metadata-only screen for a REAL 320k MP3. Returns (ok, reason).
       Rejects: non-mp3 container, missing/unknown bitrate, a bitrate outside the
       CBR-320k band, an implausible sample rate, and absurd duration. Encrypted
       containers (mflac/mgg/ncm) are never accepted as 320k MP3.'''
    ext = str(item.get('ext') or '').lower().lstrip('.')
    if ext != 'mp3':
        return False, f'not mp3 container ({ext or "unknown"})'
    br = _bitrate_of(item)
    if br is None:
        return False, 'bitrate unknown (no declared rate or size/duration)'
    if not (BITRATE_MIN <= br <= BITRATE_MAX):
        return False, f'bitrate {br}kbps outside real 320k band'
    sr = item.get('sample_rate_hz') or item.get('samplerate')
    if sr is not None:
        try:
            if int(float(sr)) not in SAMPLE_RATES:
                return False, f'sample rate {sr}Hz not sane for 320k mp3'
        except (TypeError, ValueError):
            return False, f'sample rate {sr} unparseable'
    dur = item.get('duration_s')
    if dur is not None:
        try:
            d = float(dur)
            if not (MIN_DURATION_S <= d <= MAX_DURATION_S):
                return False, f'duration {d}s implausible'
        except (TypeError, ValueError):
            return False, f'duration {dur} unparseable'
    return True, 'ok'


# -- MPEG-1 Layer III frame parsing (post-download re-verification) --
_MPEG1_LAYER3 = 0xFFFB   # sync 11 bits + MPEG1 (11) + Layer III (01) + no CRC
_BITRATE_INDEX = {1: 32, 2: 40, 3: 48, 4: 56, 5: 64, 6: 80, 7: 96, 8: 112,
                  9: 128, 10: 160, 11: 192, 12: 224, 13: 256, 14: 320}
_SR_INDEX = {0: 44100, 1: 48000, 2: 32000}


def _skip_id3(data: bytes) -> int:
    if len(data) >= 10 and data[:3] == b'ID3':
        # syncsafe size: 4 bytes, 7 bits each
        size = 0
        for b in data[6:10]:
            size = (size << 7) | (b & 0x7F)
        return 10 + size
    return 0


def verify_mp3(data: bytes, declared_duration_s=None, declared_size_bytes=None) -> dict:
    '''Re-verify the DOWNLOADED bytes, not the declaration. Parses consecutive
       MPEG-1 Layer III frames from the first sync (skipping ID3v2), requires a
       real 320k CBR bitrate and a sane sample rate, and checks that the frames
       cover the payload (integrity: no truncation, no foreign bytes). Returns
       {ok, reason, bitrate_kbps, sample_rate_hz, frames, duration_s}.'''
    out = {'ok': False, 'reason': '', 'bitrate_kbps': None, 'sample_rate_hz': None,
           'frames': 0, 'duration_s': None}
    if not isinstance(data, (bytes, bytearray)) or len(data) < 1024:
        out['reason'] = 'payload too small / not bytes'
        return out
    pos = _skip_id3(data)
    br = sr = None
    frames = 0
    n = len(data)
    while pos + 4 <= n:
        if data[pos] != 0xFF or (data[pos + 1] & 0xE0) != 0xE0:
            # allow a few zero pad bytes at the tail, reject otherwise
            if all(b == 0 for b in data[pos:pos + 16]):
                break
            out['reason'] = f'frame sync lost at byte {pos}'
            return out
        hdr = int.from_bytes(data[pos:pos + 4], 'big')
        ver = (hdr >> 19) & 0x3
        layer = (hdr >> 17) & 0x3
        br_idx = (hdr >> 12) & 0xF
        sr_idx = (hdr >> 10) & 0x3
        pad = (hdr >> 9) & 0x1
        if ver != 3 or layer != 1 or br_idx in (0, 15) or sr_idx == 3:
            out['reason'] = f'not MPEG1 Layer III frame at byte {pos}'
            return out
        cur_br = _BITRATE_INDEX.get(br_idx)
        cur_sr = _SR_INDEX.get(sr_idx)
        if not cur_br or not cur_sr:
            out['reason'] = f'bad frame header at byte {pos}'
            return out
        if br is None:
            br, sr = cur_br, cur_sr
        elif cur_br != br or cur_sr != sr:
            out['reason'] = 'VBR / mixed frame headers (not CBR 320k)'
            return out
        frame_len = 144 * cur_br * 1000 // cur_sr + pad
        if frame_len < 4 or pos + frame_len > n:
            out['reason'] = f'truncated frame at byte {pos}'
            return out
        pos += frame_len
        frames += 1
    if frames == 0:
        out['reason'] = 'no MP3 frame found'
        return out
    if not (BITRATE_MIN <= br <= BITRATE_MAX):
        out['reason'] = f'measured bitrate {br}kbps outside real 320k band'
        out['bitrate_kbps'], out['sample_rate_hz'] = br, sr
        return out
    if sr not in SAMPLE_RATES:
        out['reason'] = f'measured sample rate {sr}Hz not sane'
        out['bitrate_kbps'], out['sample_rate_hz'] = br, sr
        return out
    # duration cross-check: declared vs measured (payload frames * 1152 samples)
    measured = round(frames * 1152 / sr, 1)
    if declared_duration_s is not None:
        try:
            declared = float(declared_duration_s)
            if abs(measured - declared) > max(2.0, declared * 0.05):
                out['reason'] = f'duration mismatch (measured {measured}s vs declared {declared}s)'
                out['bitrate_kbps'], out['sample_rate_hz'], out['frames'] = br, sr, frames
                return out
        except (TypeError, ValueError):
            pass
    if declared_size_bytes is not None:
        try:
            declared_size = int(declared_size_bytes)
            if declared_size > 0 and abs(n - declared_size) > max(4096, declared_size * 0.05):
                out['reason'] = f'size mismatch (payload {n}B vs declared {declared_size}B)'
                out['bitrate_kbps'], out['sample_rate_hz'], out['frames'] = br, sr, frames
                return out
        except (TypeError, ValueError):
            pass
    out.update(ok=True, reason='ok', bitrate_kbps=br, sample_rate_hz=sr,
               frames=frames, duration_s=measured)
    return out


class SelectionMiss(Exception):
    '''business miss: four platforms searched, no exact identity or no qualifying
       320k candidate. HTTP 200 + code 404 envelope (no transcode, no downgrade).'''
    def __init__(self, attempts):
        super().__init__('no qualifying 320k candidate on any platform')
        self.attempts = attempts


class SelectionFault(Exception):
    '''upstream fault: at least one platform failed with a transport/provider
       error and none succeeded. Real 502 status (never a business miss).'''
    def __init__(self, attempts, faults):
        super().__init__('upstream failure during four-platform selection')
        self.attempts, self.faults = attempts, faults
        # carry the first Retry-After so the route can honor §4.10 (upstream 429
        # classification) instead of dropping the adapter's throttle signal.
        self.retry_after = next((f.get('retry_after') for f in faults if f.get('retry_after')), None)


def default_downloader(url: str, headers: dict, max_bytes: int = MAX_DOWNLOAD_BYTES) -> bytes:
    '''Real fetch: bounded streaming GET with the anti-hotlink headers returned by
       the resolver. Injected over in tests; never parses a URL from the caller.'''
    import requests
    resp = requests.get(url, headers=headers or {}, stream=True, timeout=(3, 20))
    resp.raise_for_status()
    chunks, total = [], 0
    for chunk in resp.iter_content(65536):
        total += len(chunk)
        if total > max_bytes:
            raise RuntimeError(f'candidate exceeds {max_bytes} byte cap')
        chunks.append(chunk)
    return b''.join(chunks)


def _classify(exc: Exception):
    '''Only a genuine 404 (resource not found) is a business miss. 403 (anti-bot /
    forbidden) and 429 (throttled) are upstream faults, not "no such song".'''
    if isinstance(exc, AdapterError) and exc.code == 404:
        return 'miss'
    return 'fault'


def _record(attempts: list, faults: list, rec: dict) -> None:
    '''append one attempt; escalate faults into the separate fault list.'''
    attempts.append(rec)
    if rec.get('kind') == 'fault':
        faults.append(rec)


def _fault_rec(platform: str, stage: str, err: Exception, **extra) -> dict:
    rec = {'platform': platform, 'stage': stage, 'reason': str(err)[:180],
           'kind': _classify(err), **extra}
    if isinstance(err, AdapterError) and err.retry_after:
        rec['retry_after'] = err.retry_after
    return rec


async def select_320k(state, artist: str, title: str, platforms=None, *,
                      downloader=None, return_content: bool = False) -> dict:
    '''The unified capability. `state` is the FastAPI app.state (adapters live in
       state.adapters, fetcher in state.selection_downloader). Tries each platform
       in order; each platform may hold several exact-match candidates, tried in
       search order. First candidate whose bytes pass re-verification wins.'''
    platforms = list(platforms or UNIFIED_PLATFORMS)
    downloader = downloader or getattr(state, 'selection_downloader', default_downloader)
    attempts, faults = [], []
    want = normalize_text(title)
    if not normalize_text(artist) or not want or is_variant(title):
        raise SelectionMiss([{'platform': '*', 'stage': 'identity',
                              'reason': 'artist/title empty or title is a variant'}])

    for platform in platforms:
        adapter = getattr(state, 'adapters', {}).get(platform)
        if adapter is None:
            attempts.append({'platform': platform, 'stage': 'adapter', 'reason': 'not enabled'})
            continue
        try:
            items = await adapter.search_items(f'{artist} {title}', 10)
        except Exception as err:
            _record(attempts, faults, _fault_rec(platform, 'search', err))
            continue
        candidates = [it for it in (items or []) if identity_match(it, artist, title)]
        if not candidates:
            attempts.append({'platform': platform, 'stage': 'match', 'reason': 'no exact identity match'})
            continue
        for item in candidates:
            ok, why = screen_320k_meta(item)
            if not ok:
                attempts.append({'platform': platform, 'stage': 'meta_screen',
                                 'id': str(item.get('id') or ''), 'reason': why})
                continue
            try:
                resolved = await adapter.song_url(str(item.get('id')), '320k')
            except Exception as err:
                _record(attempts, faults, _fault_rec(platform, 'resolve', err,
                                                     id=str(item.get('id') or '')))
                continue
            resolved_ok, resolved_reason = screen_320k_meta(resolved)
            if not resolved_ok:
                attempts.append({'platform': platform, 'stage': 'resolve_screen',
                                 'id': str(item.get('id') or ''), 'reason': resolved_reason})
                continue
            url = resolved.get('url')
            if not url:
                attempts.append({'platform': platform, 'stage': 'download',
                                 'reason': 'resolver returned no url'})
                continue
            try:
                data = await asyncio.to_thread(downloader, url, resolved.get('headers') or {})
            except Exception as err:
                _record(attempts, faults, _fault_rec(platform, 'download', err))
                continue
            vr = verify_mp3(data, resolved.get('duration_s'), resolved.get('size_bytes'))
            if not vr['ok']:
                attempts.append({'platform': platform, 'stage': 'verify',
                                 'id': str(item.get('id') or ''), 'reason': vr['reason']})
                continue
            result = {
                'status': 'selected', 'artist': artist, 'title': title,
                'platform': platform,
                'track_ref': {'source': platform, 'id': str(item.get('id') or ''),
                              'extra': resolved.get('extra') or {}},
                'download': {'url': url, 'headers': resolved.get('headers') or {}},
                'quality': {'ext': 'mp3',  # measured from the frames we just parsed
                            'bitrate_kbps': vr['bitrate_kbps'],
                            'sample_rate_hz': vr['sample_rate_hz'],
                            'duration_s': vr['duration_s'], 'size_bytes': len(data)},
                'name': str(item.get('name') or title),
                'singer': str(item.get('singer') or artist),
                'album': str(item.get('album') or ''),
                'cover': resolved.get('cover') or item.get('cover'),
                'verified': True, 'attempts': attempts,
            }
            if return_content:
                result['content_base64'] = base64.b64encode(data).decode('ascii')
            return result
    if faults:
        raise SelectionFault(attempts, faults)
    raise SelectionMiss(attempts)
