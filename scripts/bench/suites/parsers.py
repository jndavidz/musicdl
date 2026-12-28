'''Parser suite: measure each library parser / official path in isolation.

Each call runs in a child process so a dead upstream (or an accidental interactive
verification flow) can be hard-terminated at --parser-timeout without leaking a
blocking thread into the benchmark process.
'''
import contextlib
import multiprocessing
import os
import re
import sys
import time

from ..fixtures import PARSER_CASES, PARSER_CLIENTS, PARSER_SONGS, SKIP_ACCOUNT, SKIP_INTERACTIVE
from ..model import Measurement
from ..redact import redact_text

_RATE_LIMIT_RE = re.compile(r'(?:HTTP|status[=: ]+)\s*429\b|\b429\s*(?:Too Many Requests|Client Error)', re.I)


def _child(module_name: str, class_name: str, method_name: str, search_result: dict,
           kind: str, conn) -> None:
    try:
        with open(os.devnull, 'w') as devnull, contextlib.redirect_stdout(devnull), contextlib.redirect_stderr(devnull):
            module = __import__(module_name, fromlist=['x'])
            client_cls = getattr(module, class_name)
            client = client_cls(disable_print=True, work_dir='/tmp/musicdl-bench',
                                max_retries=1, audio_link_tester_timeout=(2, 4))
            fn = getattr(client, method_name)
            started = time.perf_counter()
            if kind == 'official':
                info = fn(dict(search_result))
            else:
                info = fn(dict(search_result), {})
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            from musicdl.modules.utils import AudioLinkTester
            ok = bool(getattr(info, 'with_valid_download_url', False)
                      and getattr(info, 'ext', None) in AudioLinkTester.VALID_AUDIO_EXTS)
            conn.send({
                'ok': ok, 'elapsed_ms': elapsed_ms, 'ext': getattr(info, 'ext', None),
                'size_bytes': getattr(info, 'file_size_bytes', None),
                'error': None if ok else 'no valid download url',
            })
    except Exception as exc:
        conn.send({
            'ok': False, 'elapsed_ms': None, 'ext': None, 'size_bytes': None,
            'error': redact_text(f'{type(exc).__name__}: {exc}'),
        })
    finally:
        with contextlib.suppress(Exception):
            conn.close()


def _is_rate_limited(text: str) -> bool:
    return bool(_RATE_LIMIT_RE.search(text or ''))


def _run_one(module_name: str, class_name: str, method_name: str, search_result: dict,
             kind: str, timeout: float) -> dict:
    methods = multiprocessing.get_all_start_methods()
    ctx = multiprocessing.get_context('fork') if 'fork' in methods else multiprocessing.get_context()
    parent_conn, child_conn = ctx.Pipe(duplex=False)
    process = ctx.Process(target=_child,
                          args=(module_name, class_name, method_name, search_result, kind, child_conn),
                          daemon=True)
    started = time.perf_counter()
    process.start()
    child_conn.close()
    result = None
    try:
        if parent_conn.poll(timeout):
            result = parent_conn.recv()
    except EOFError:
        result = None
    finally:
        with contextlib.suppress(Exception):
            parent_conn.close()
        if process.is_alive():
            process.terminate()
            process.join(1.0)
            if process.is_alive():
                process.kill()
                process.join(0.5)
        else:
            process.join(0.5)
    if result is None:
        return {
            'status': 'timeout', 'elapsed_ms': round((time.perf_counter() - started) * 1000, 2),
            'ext': None, 'size_bytes': None, 'error': f'parser exceeded hard timeout of {timeout}s',
        }
    if result.get('ok'):
        return {'status': 'ok', **result}
    error = result.get('error') or 'no valid download url'
    if _is_rate_limited(error):
        status = 'rate_limited'
    elif 'timeout' in error.lower() or 'timed out' in error.lower():
        status = 'timeout'
    else:
        status = 'failed'
    return {'status': status, **result}


def run(*, sources=None, runs: int = 1, parser_timeout: float = 12.0,
        sleep_s: float = 0.2) -> list[dict]:
    chosen = list(sources) if sources else list(PARSER_CLIENTS)
    records = []
    for source in chosen:
        spec = PARSER_CLIENTS.get(source)
        if not spec:
            continue
        module_name, class_name = spec
        search_result = PARSER_SONGS[source]
        for tier, method_name, skip_reason, kind in PARSER_CASES.get(source, []):
            if skip_reason:
                records.append(Measurement(
                    suite='parsers', case=method_name, source=source, status='skipped',
                    attempt=1, detail={'tier': tier, 'kind': kind, 'reason': skip_reason},
                ).to_dict())
                continue
            for attempt in range(1, runs + 1):
                outcome = _run_one(module_name, class_name, method_name, search_result, kind,
                                   parser_timeout)
                detail = {'tier': tier, 'kind': kind}
                if outcome.get('error'):
                    detail['error'] = outcome['error']
                records.append(Measurement(
                    suite='parsers', case=method_name, source=source, status=outcome['status'],
                    elapsed_ms=outcome.get('elapsed_ms'), attempt=attempt,
                    ext=outcome.get('ext'), size_bytes=outcome.get('size_bytes'),
                    detail=detail,
                ).to_dict())
                if sleep_s:
                    time.sleep(sleep_s)
            if sleep_s:
                time.sleep(sleep_s)
    return records
