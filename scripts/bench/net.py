'''Minimal HTTP helper for benchmark suites (stdlib only, timing in monotonic seconds).'''
import base64
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

from .redact import redact_text, redact_url

UA = 'musicdl-bench/1.0 (read-only probe)'


def build_url(base: str, path: str, params: dict | None = None) -> str:
    url = base.rstrip('/') + path
    if params:
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, '')})
        if query:
            url += ('&' if '?' in url else '?') + query
    return url


def get_json(base: str, path: str, params: dict | None = None, *,
             timeout: float = 35.0, api_key: str | None = None) -> dict:
    url = build_url(base, path, params)
    headers = {'Accept': 'application/json', 'User-Agent': UA}
    if api_key:
        token = base64.b64encode(f'{api_key}:'.encode()).decode()
        headers['Authorization'] = f'Basic {token}'
    request = urllib.request.Request(url, headers=headers)
    started = time.perf_counter()
    status = None
    raw = b''
    err = None
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            raw = response.read()
    except urllib.error.HTTPError as exc:
        status = exc.code
        try:
            raw = exc.read()
        except Exception:
            raw = b''
        err = f'HTTP {exc.code}'
    except (urllib.error.URLError, socket.timeout, TimeoutError) as exc:
        err = f'{type(exc).__name__}: {exc}'
        return {
            'http_status': None, 'payload': None, 'elapsed_ms': round((time.perf_counter() - started) * 1000, 2),
            'error': redact_text(err), 'url': redact_url(url), 'error_kind': 'timeout' if 'timeout' in str(exc).lower() or isinstance(exc, (socket.timeout, TimeoutError)) else 'network',
        }
    except Exception as exc:
        return {
            'http_status': None, 'payload': None, 'elapsed_ms': round((time.perf_counter() - started) * 1000, 2),
            'error': redact_text(f'{type(exc).__name__}: {exc}'), 'url': redact_url(url), 'error_kind': 'failed',
        }
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    payload = None
    try:
        payload = json.loads(raw.decode('utf-8'))
    except Exception:
        err = err or 'non-JSON response'
    return {
        'http_status': status, 'payload': payload, 'elapsed_ms': elapsed_ms,
        'error': redact_text(err) if err else None, 'url': redact_url(url),
        'error_kind': None if not err else 'failed',
    }
