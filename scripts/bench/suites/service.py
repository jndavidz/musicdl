'''Service suite: measure kwqq-api HTTP endpoints end-to-end (read-only).'''
import time

from ..fixtures import SONGS
from ..net import get_json
from ..model import Measurement
from ..targets import classify, id_params, resolve_song_target, search_fixture

_ARTIST_IDS = {'qq': '0025NhlN2yWrP4', 'kuwo': '336', 'qianqian': 'A10047663'}


def _record(records, *, return_value, case, source='', kind='', expected_lyric=False,
            quality=None, parser=None, cached=None, detail=None, attempt=1, suite='service'):
    payload = return_value.get('payload')
    status, code, msg = classify(return_value.get('http_status'), payload, kind, expected_lyric)
    if return_value.get('error_kind') == 'timeout':
        status = 'timeout'
    elif return_value.get('error_kind') == 'network' and status == 'failed':
        status = 'failed'
    data = payload.get('data') if isinstance(payload, dict) else None
    if isinstance(data, dict):
        parser = parser or data.get('parser')
        quality = quality or data.get('quality')
        ext = data.get('ext')
        size_bytes = data.get('size_bytes')
        if cached is None and 'cached' in data:
            cached = bool(data.get('cached'))
    else:
        ext = size_bytes = None
    info = dict(detail or {})
    if msg:
        info.setdefault('message', msg)
    if return_value.get('error'):
        info.setdefault('error', return_value['error'])
    records.append(Measurement(
        suite=suite, case=case, source=source, status=status,
        elapsed_ms=return_value.get('elapsed_ms'), attempt=attempt,
        http_status=return_value.get('http_status'), code=code,
        parser=parser, quality=quality, cached=cached,
        ext=ext, size_bytes=size_bytes, detail=info,
    ).to_dict())


def run(target: str, *, sources, runs: int = 3, include_browse: bool = False,
        timeout: float = 35.0, api_key: str | None = None, sleep_s: float = 0.2) -> list[dict]:
    records = []
    health = get_json(target, '/healthz', timeout=min(timeout, 10), api_key=api_key)
    _record(records, return_value=health, case='healthz', kind='healthz')

    for source in sources:
        song = SONGS[source]
        resolved = None
        for attempt in range(1, runs + 1):
            found = search_fixture(target, source, timeout=timeout, api_key=api_key)
            result = found['request']
            case = 'search.cold' if attempt == 1 else 'search.repeat'
            info = {'items': len(found.get('items') or [])}
            _record(records, return_value=result, case=case, source=source, kind='search',
                    parser=None, detail=info, attempt=attempt)
            if found.get('id'):
                resolved = resolved or {
                    'source': source, 'id': found['id'], 'copyright': found.get('copyright') or '',
                    'title': song.get('title') or '', 'artist': song.get('artist') or '',
                    'extra': found.get('extra') or {}, 'first': found.get('first') or {},
                }
            if sleep_s:
                time.sleep(sleep_s)

        if not resolved or not resolved.get('id'):
            for case in ('song.url.auto.cold', 'song.info.cold', 'lyric.cold'):
                records.append(Measurement(
                    suite='service', case=case, source=source, status='failed',
                    detail={'error': 'no target id from search'},
                ).to_dict())
            continue

        params = id_params(resolved)
        for attempt in range(1, runs + 1):
            result = get_json(target, f'/{source}/song/url',
                              {**params, 'quality': 'auto'}, timeout=timeout, api_key=api_key)
            payload = result.get('payload') or {}
            data = payload.get('data') if isinstance(payload, dict) else {}
            cached = bool(data.get('cached')) if isinstance(data, dict) else False
            case = f'song.url.auto.{"cached" if cached else "cold"}'
            _record(records, return_value=result, case=case, source=source, kind='song_url',
                    quality='auto', cached=cached, attempt=attempt)
            if sleep_s:
                time.sleep(sleep_s)

        for attempt in range(1, runs + 1):
            result = get_json(target, f'/{source}/song/info', params, timeout=timeout, api_key=api_key)
            case = 'song.info.cold' if attempt == 1 else 'song.info.repeat'
            _record(records, return_value=result, case=case, source=source, kind='song_info',
                    attempt=attempt)
            if sleep_s:
                time.sleep(sleep_s)

        for attempt in range(1, runs + 1):
            result = get_json(target, f'/{source}/lyric', params, timeout=timeout, api_key=api_key)
            payload = result.get('payload') or {}
            data = payload.get('data') if isinstance(payload, dict) else {}
            cached = bool(data.get('cached')) if isinstance(data, dict) else False
            case = f'lyric.{"cached" if cached else "cold"}'
            _record(records, return_value=result, case=case, source=source, kind='lyric',
                    expected_lyric=bool(song.get('has_lyric')), cached=cached, attempt=attempt)
            if sleep_s:
                time.sleep(sleep_s)

        if include_browse:
            for case, path, bparams, kind in _browse_cases(source, resolved):
                result = get_json(target, path, bparams, timeout=timeout, api_key=api_key)
                _record(records, return_value=result, case=case, source=source, kind=kind)
                if sleep_s:
                    time.sleep(sleep_s)
    return records


def _browse_cases(source: str, resolved: dict):
    out = [
        ('toplists', f'/{source}/toplists', {}, 'browse'),
        ('playlist.tags', f'/{source}/playlist/tags', {}, 'browse'),
        ('album', f'/{source}/album', {'name': '叶惠美', 'artist': '周杰伦'}, 'browse'),
        ('playlist', f'/{source}/playlist', {'name': '叶惠美'}, 'browse'),
    ]
    if source in _ARTIST_IDS:
        out.append(('artist.works.music', f'/{source}/artist/works',
                    {'id': _ARTIST_IDS[source], 'type': 'music', 'limit': 5}, 'browse'))
    if source in ('netease', 'qq', 'kugou', 'kuwo'):
        out.append(('comments', f'/{source}/comments', id_params(resolved), 'browse'))
        out.append(('mv', f'/{source}/mv',
                    {'id': resolved.get('id') or '', 'title': resolved.get('title') or '',
                     'artist': resolved.get('artist') or ''}, 'browse'))
    return out
