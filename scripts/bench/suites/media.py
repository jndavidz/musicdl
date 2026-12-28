'''Media suite: Range-GET throughput/TTFB/magic validation of resolved audio URLs.

Never downloads a full track: reads at most --sample-mib MiB (default 4, max 8).
Signed URLs are short-lived, so each attempt resolves a fresh URL first.
'''
import socket
import time
import urllib.error
import urllib.request

from ..fixtures import SONGS
from ..net import UA, get_json
from ..model import Measurement
from ..redact import redact_text, redact_url
from ..targets import classify, id_params, resolve_song_target

_KNOWN_MAGIC = ('fLaC', 'ID3', 'OggS', 'T+7$(qmc)', 'ftyp(m4a)', 'RIFF', 'mp3')


def magic_label(head: bytes) -> tuple[str, bool]:
    if head.startswith(b'fLaC'):
        return 'fLaC', True
    if head.startswith(b'ID3'):
        return 'ID3', True
    if head[:2] in (b'\xff\xfb', b'\xff\xf3', b'\xff\xf2'):
        return 'mp3', True
    if head.startswith(b'OggS'):
        return 'OggS', True
    if head.startswith(b'T+7$'):
        return 'T+7$(qmc)', True
    if head[4:8] == b'ftyp':
        return 'ftyp(m4a)', True
    if head.startswith(b'RIFF'):
        return 'RIFF', True
    return head[:8].hex() or 'empty', False


def _range_get(url: str, headers: dict, cap_bytes: int, timeout: float) -> dict:
    req_headers = {'User-Agent': UA, 'Range': f'bytes=0-{cap_bytes - 1}', 'Accept': '*/*'}
    for k, v in (headers or {}).items():
        if isinstance(k, str) and isinstance(v, str) and k.lower() not in {'range', 'host'}:
            req_headers[k] = v
    request = urllib.request.Request(url, headers=req_headers)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            ttfb_ms = round((time.perf_counter() - started) * 1000, 2)
            status = response.status
            content_type = response.headers.get('Content-Type')
            content_length = response.headers.get('Content-Length')
            read_started = time.perf_counter()
            chunks = []
            total = 0
            while total < cap_bytes:
                chunk = response.read(min(65536, cap_bytes - total))
                if not chunk:
                    break
                chunks.append(chunk)
                total += len(chunk)
            read_elapsed = max(time.perf_counter() - read_started, 1e-6)
            body = b''.join(chunks)
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                'http_status': status, 'elapsed_ms': elapsed_ms, 'ttfb_ms': ttfb_ms,
                'sample_bytes': total, 'throughput_mibps': round(total / (1024 * 1024) / read_elapsed, 3),
                'magic': magic_label(body[:16])[0], 'magic_recognized': magic_label(body[:16])[1],
                'content_type': content_type, 'content_length': content_length,
                'error': None, 'error_kind': None,
            }
    except urllib.error.HTTPError as exc:
        return {'http_status': exc.code, 'elapsed_ms': round((time.perf_counter() - started) * 1000, 2),
                'error': redact_text(f'HTTP {exc.code}'), 'error_kind': 'failed'}
    except (urllib.error.URLError, socket.timeout, TimeoutError) as exc:
        timed_out = isinstance(exc, (socket.timeout, TimeoutError)) or 'timeout' in str(exc).lower()
        return {'http_status': None, 'elapsed_ms': round((time.perf_counter() - started) * 1000, 2),
                'error': redact_text(f'{type(exc).__name__}: {exc}'),
                'error_kind': 'timeout' if timed_out else 'failed'}
    except Exception as exc:
        return {'http_status': None, 'elapsed_ms': round((time.perf_counter() - started) * 1000, 2),
                'error': redact_text(f'{type(exc).__name__}: {exc}'), 'error_kind': 'failed'}


def run(target: str, *, sources, runs: int = 3, sample_mib: float = 4.0,
        timeout: float = 35.0, media_timeout: float = 20.0,
        api_key: str | None = None, sleep_s: float = 0.2) -> list[dict]:
    cap_bytes = int(max(1, min(sample_mib, 8)) * 1024 * 1024)
    records = []
    for source in sources:
        song = SONGS[source]
        for attempt in range(1, runs + 1):
            resolved = resolve_song_target(target, source, timeout=timeout, api_key=api_key)
            if not resolved.get('id'):
                records.append(Measurement(
                    suite='media', case='media.auto', source=source, status='failed', attempt=attempt,
                    detail={'error': 'no target id from search'},
                ).to_dict())
                continue
            params = {**id_params(resolved), 'quality': 'auto'}
            rv = get_json(target, f'/{source}/song/url', params, timeout=timeout, api_key=api_key)
            payload = rv.get('payload') or {}
            status, code, msg = classify(rv.get('http_status'), payload, 'song_url')
            if rv.get('error_kind') == 'timeout':
                status = 'timeout'
            data = payload.get('data') if isinstance(payload, dict) else {}
            url = str(data.get('url') or '') if isinstance(data, dict) else ''
            if status != 'ok' or not url.startswith('http'):
                records.append(Measurement(
                    suite='media', case='media.auto', source=source, status=status, attempt=attempt,
                    elapsed_ms=rv.get('elapsed_ms'), http_status=rv.get('http_status'), code=code,
                    detail={'error': msg, 'resolve_error': rv.get('error') or ''},
                ).to_dict())
                if sleep_s:
                    time.sleep(sleep_s)
                continue
            headers = data.get('headers') if isinstance(data, dict) else {}
            headers = headers if isinstance(headers, dict) else {}
            sample = _range_get(url, headers, cap_bytes, media_timeout)
            if sample.get('error_kind') == 'timeout':
                mstatus = 'timeout'
            elif sample.get('http_status') in (429,):
                mstatus = 'rate_limited'
            elif sample.get('http_status') not in (200, 206) or not sample.get('sample_bytes'):
                mstatus = 'failed'
            elif not sample.get('magic_recognized'):
                mstatus = 'degraded'
            else:
                mstatus = 'ok'
            detail = {
                'content_type': sample.get('content_type'),
                'content_length': sample.get('content_length'),
                'resolve_ms': rv.get('elapsed_ms'),
                'resolve_cached': bool(data.get('cached')) if isinstance(data, dict) else None,
                'url_host': redact_url(url).split('/')[2] if '://' in url else '',
                'expected_ext': data.get('ext') if isinstance(data, dict) else None,
            }
            if sample.get('error'):
                detail['error'] = sample['error']
            records.append(Measurement(
                suite='media', case='media.auto', source=source, status=mstatus, attempt=attempt,
                elapsed_ms=sample.get('elapsed_ms'), http_status=sample.get('http_status'),
                code=code, quality='auto', cached=detail['resolve_cached'],
                parser=data.get('parser') if isinstance(data, dict) else None,
                ext=data.get('ext') if isinstance(data, dict) else None,
                size_bytes=data.get('size_bytes') if isinstance(data, dict) else None,
                ttfb_ms=sample.get('ttfb_ms'), throughput_mibps=sample.get('throughput_mibps'),
                sample_bytes=sample.get('sample_bytes'), magic=sample.get('magic'), detail=detail,
            ).to_dict())
            if sleep_s:
                time.sleep(sleep_s)
    return records
