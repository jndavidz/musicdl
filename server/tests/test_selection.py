'''offline tests for the unified four-platform 320k selection (K-01). No network,
   no NAS: adapters and the byte fetcher are faked at the documented seams, and the
   HTTP endpoint is exercised through a real in-process uvicorn. Covers pure rules
   (normalize / variant / identity / meta screen / byte verify) plus orchestration
   (fallback order, all-fail miss, upstream fault, envelope contract).
   Run: XDG_STATE_HOME=$PWD/.state .venv/bin/python server/tests/test_selection.py'''
import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

from server.config import Settings
from server.app import create_app
from server import selection
from server.adapters import AdapterError

PASSED, FAILED = 0, []


def check(name, cond, detail=''):
    global PASSED
    print(f'  {"PASS" if cond else "FAIL"} {name} {detail}')
    if cond:
        PASSED += 1
    else:
        FAILED.append(name)


def _free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def start_app(app):
    import uvicorn
    port = _free_port()
    srv = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=port, log_level='error'))
    threading.Thread(target=srv.run, daemon=True).start()
    base = f'http://127.0.0.1:{port}'
    for _ in range(50):
        try:
            urllib.request.urlopen(base + '/healthz', timeout=1)
            return base, srv
        except Exception:
            time.sleep(0.2)
    raise RuntimeError('app did not start')


def call(base, path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, method='POST',
                                 headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode()), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode()), dict(e.headers)


# ---- build a REAL CBR 320k MPEG1 Layer III byte stream (44100Hz, no CRC) ----
def mp3_bytes(frames=40, bitrate=320, sr=44100):
    bidx = {32: 1, 40: 2, 48: 3, 56: 4, 64: 5, 80: 6, 96: 7, 112: 8, 128: 9,
            160: 10, 192: 11, 224: 12, 256: 13, 320: 14}[bitrate]
    sidx = {44100: 0, 48000: 1, 32000: 2}[sr]
    h0, h1 = 0xFF, 0xFB  # sync + MPEG1 + Layer III + no CRC
    h2 = (bidx << 4) | (sidx << 2)
    h3 = 0x00  # stereo
    flen = 144 * bitrate * 1000 // sr
    frame = bytes([h0, h1, h2, h3]) + b'\x00' * (flen - 4)
    return frame * frames


print('== four-platform 320k selection (K-01) ==')

# ---- A: pure rules ----
print('[A] pure rules')
norm = selection.normalize_text
check('normalize: full-width -> half-width, casefold, collapse spaces',
      norm('　王　菲　 ') == norm('王 菲') == '王 菲' and norm('ＡＢＣ') == 'abc'
      and norm('A  B') == 'a b')
check('variant excluded: bracketed Live/伴奏/翻唱/Remix/铃声',
      all(selection.is_variant(t) for t in
          ['歌 (Live)', '歌（伴奏）', '歌 [翻唱]', '歌 - Remix', '歌 铃声版']))
check('variant excluded: bare suffix tokens', selection.is_variant('歌 DJ') and selection.is_variant('歌 cover'))
check('plain title is not a variant', not selection.is_variant('风吹麦浪'))
check('identity: exact artist+title match',
      selection.identity_match({'name': '风吹麦浪', 'singer': '李健'}, '李健', '风吹麦浪'))
check('identity: lead artist of a multi-artist string matches',
      selection.identity_match({'name': '歌', 'singer': 'A / B'}, 'A', '歌'))
check('identity: case/width/edge-space normalized on both sides',
      selection.identity_match({'name': '  ＡＢＣ  ', 'singer': ' 王菲 '}, '王菲', 'abc'))
check('identity: different artist rejected',
      not selection.identity_match({'name': '歌', 'singer': '周杰伦'}, '李健', '歌'))
check('identity: variant candidate rejected',
      not selection.identity_match({'name': '歌 (Live)', 'singer': '李健'}, '李健', '歌'))
check('identity: variant request rejected',
      not selection.identity_match({'name': '歌', 'singer': '李健'}, '李健', '歌 (Live)'))

ok_meta, why = selection.screen_320k_meta({'ext': 'mp3', 'size_bytes': 7_200_000, 'duration_s': 180})
check('meta screen: real 320k derived from size/duration passes', ok_meta, why)
check('meta screen: non-mp3 rejected', not selection.screen_320k_meta({'ext': 'flac', 'bitrate_kbps': 320})[0])
check('meta screen: 128k rejected', not selection.screen_320k_meta({'ext': 'mp3', 'bitrate_kbps': 128})[0])
check('meta screen: unknown bitrate rejected', not selection.screen_320k_meta({'ext': 'mp3'})[0])
check('meta screen: bad sample rate rejected',
      not selection.screen_320k_meta({'ext': 'mp3', 'bitrate_kbps': 320, 'sample_rate_hz': 22050})[0])

good = mp3_bytes(40)
vr = selection.verify_mp3(good, 40 * 1152 / 44100, len(good))
check('byte verify: real 320k frames pass', vr['ok'] and vr['bitrate_kbps'] == 320 and vr['frames'] == 40, str(vr))
check('byte verify: 128k frames rejected',
      not selection.verify_mp3(mp3_bytes(bitrate=128))['ok'])
check('byte verify: too-small payload rejected', not selection.verify_mp3(b'ID3' + b'x' * 10)['ok'])
check('byte verify: truncated tail rejected', not selection.verify_mp3(good[:-200])['ok'])
check('byte verify: foreign bytes between frames rejected',
      not selection.verify_mp3(good[:1100] + b'ZZZZ' + good[1100:])['ok'])
check('byte verify: declared duration mismatch rejected',
      not selection.verify_mp3(good, 999, len(good))['ok'])

# ---- B: orchestration via HTTP seam ----
print('[B] orchestration through /v1/select320')
bytes_by_source = {'netease': mp3_bytes(40), 'kuwo': mp3_bytes(40), 'kugou': mp3_bytes(40), 'qq': mp3_bytes(40)}


class FakeAdapter:
    def __init__(self, key, *, items=None, url=None, search_exc=None, url_exc=None):
        self.source_key = key
        self.items, self.url, self.search_exc, self.url_exc = items or [], url, search_exc, url_exc
        self.calls = []

    async def search_items(self, keywords, limit, page=1):
        self.calls.append(('search', keywords))
        if self.search_exc:
            raise self.search_exc
        return self.items

    async def song_url(self, song_id, quality, **kw):
        self.calls.append(('url', song_id, quality))
        if self.url_exc:
            raise self.url_exc
        return self.url


def resolved(key, payload):
    return {'id': 's1', 'source': key, 'quality': '320k', 'url': f'http://fake.test/{key}.mp3',
            'ext': 'mp3', 'size_bytes': len(payload), 'bitrate_kbps': 320,
            'duration_s': 40 * 1152 / 44100, 'cover': None, 'headers': {}, 'extra': {}}


def identity_items(key, name='风吹麦浪', singer='李健'):
    return [{'id': 's1', 'name': name, 'singer': singer, 'album': '专辑', 'ext': 'mp3',
             'size_bytes': 7_200_000, 'duration_s': 180, 'cover': None, 'source': key}]


app = create_app(Settings(env={'API_KEY': ''}))
base, srv = start_app(app)

# kugou: no exact identity; netease: exact + 320k; kuwo/qq: exact too (should not be reached)
app.state.adapters['kugou'] = FakeAdapter('kugou', items=[{'id': 'x', 'name': '别的歌', 'singer': '别人',
                                                          'ext': 'mp3', 'bitrate_kbps': 320}])
app.state.adapters['netease'] = FakeAdapter('netease', items=identity_items('netease'),
                                           url=resolved('netease', bytes_by_source['netease']))
app.state.adapters['kuwo'] = FakeAdapter('kuwo', items=identity_items('kuwo'),
                                        url=resolved('kuwo', bytes_by_source['kuwo']))
app.state.adapters['qq'] = FakeAdapter('qq', items=identity_items('qq'), url=resolved('qq', bytes_by_source['qq']))


def fake_downloader(url, headers, max_bytes=selection.MAX_DOWNLOAD_BYTES):
    key = url.split('/')[-1].replace('.mp3', '')
    return bytes_by_source[key]


app.state.selection_downloader = fake_downloader

st, body, _hdr = call(base, '/v1/select320', {'artist': '李健', 'title': '风吹麦浪', 'return_content': True})
data = body.get('data') or {}
check('success envelope + verified result', st == 200 and body.get('code') == 200
      and data.get('status') == 'selected' and data.get('verified') is True, f'code={body.get("code")}')
check('fallback: kugou miss then netease wins', data.get('platform') == 'netease', str(data.get('platform')))
check('delivered quality is MEASURED 320k / 44100Hz',
      (data.get('quality') or {}).get('bitrate_kbps') == 320
      and (data.get('quality') or {}).get('sample_rate_hz') == 44100, str(data.get('quality')))
check('provenance retained in result', (data.get('track_ref') or {}).get('source') == 'netease')
check('return_content carries base64 of verified bytes',
      bool(data.get('content_base64')) and len(data.get('content_base64', '')) > 100)
check('attempts留痕 records the kugou miss',
      any(a.get('platform') == 'kugou' and a.get('stage') == 'match' for a in data.get('attempts') or []))
check('downloaded byte verify before win (no later platform resolve)',
      not app.state.adapters['kuwo'].calls and not app.state.adapters['qq'].calls)

# variant request -> business miss, no fetch at all
app.state.selection_downloader = lambda *a, **k: (_ for _ in ()).throw(AssertionError('must not download'))
st, body, _hdr = call(base, '/v1/select320', {'artist': '李健', 'title': '风吹麦浪 (Live)'})
check('variant request: HTTP 200 + code 404 business miss', st == 200 and body.get('code') == 404,
      f'status={st} code={body.get("code")}')
check('variant miss has no selected data', (body.get('data') or {}).get('status') == 'miss')

# all platforms no exact identity -> miss, distinct from fault
app.state.selection_downloader = fake_downloader
for key in ('kugou', 'netease', 'kuwo', 'qq'):
    app.state.adapters[key].items = [{'id': 'x', 'name': '无关', 'singer': '无关', 'ext': 'mp3', 'bitrate_kbps': 320}]
st, body, _hdr = call(base, '/v1/select320', {'artist': '李健', 'title': '风吹麦浪'})
check('all-fail business miss: HTTP 200 + code 404', st == 200 and body.get('code') == 404,
      f'status={st} code={body.get("code")}')
check('all-fail miss records four platforms', len({a.get('platform') for a in (body.get('data') or {}).get('attempts') or []}) == 4)

# upstream fault -> real 502 (not a business miss). 403 (anti-bot) and 429 are faults;
# only a genuine 404 is a business miss.
app.state.adapters['kugou'].search_exc = AdapterError(403, 'anti-bot forbidden')
st, body, _hdr = call(base, '/v1/select320', {'artist': '李健', 'title': '风吹麦浪'})
check('upstream fault: HTTP 502 + code 502 (distinct from miss)', st == 502 and body.get('code') == 502,
      f'status={st} code={body.get("code")}')
check('fault body marks status=fault', (body.get('data') or {}).get('status') == 'fault')

# 429 fault carries Retry-After / scope per §4.10 (not dropped)
app.state.adapters['kugou'].search_exc = AdapterError(429, 'upstream throttled', retry_after=42)
st, body, hdr = call(base, '/v1/select320', {'artist': '李健', 'title': '风吹麦浪'})
check('429 fault propagates Retry-After + upstream scope',
      st == 502 and hdr.get('retry-after') == '42' and hdr.get('x-ratelimit-scope') == 'upstream',
      f'headers={hdr}')

# multi-artist identity is symmetric between request and candidate
check('identity: symmetric multi-artist request/candidate',
      selection.identity_match({'name': '歌', 'singer': 'A / B'}, 'A / B', '歌'))

# no transcode/downgrade: a platform returning only 128k cannot win
app.state.adapters['kugou'].search_exc = None
app.state.adapters['kugou'].items = identity_items('kugou')
app.state.adapters['kugou'].url = resolved('kugou', mp3_bytes(bitrate=128))
app.state.adapters['netease'].items = []
app.state.adapters['kuwo'].items = []
app.state.adapters['qq'].items = []
st, body, _hdr = call(base, '/v1/select320', {'artist': '李健', 'title': '风吹麦浪'})
check('no downgrade: 128k candidate rejected -> business miss',
      st == 200 and body.get('code') == 404
      and any(a.get('stage') in ('meta_screen', 'verify') for a in (body.get('data') or {}).get('attempts') or []))

srv.should_exit = True
print(f'\nRESULT: {PASSED} passed, {len(FAILED)} failed' + (f' -> {FAILED}' if FAILED else ''))
sys.exit(1 if FAILED else 0)
