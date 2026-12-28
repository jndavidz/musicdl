'''API-aware helpers: classify kwqq-api responses and resolve benchmark song ids.'''
from .fixtures import SOURCES, SONGS
from .net import get_json


def classify(http_status: int | None, payload: dict | None, kind: str,
             expected_lyric: bool = False) -> tuple[str, int | None, str]:
    '''Return (status, business_code, detail). kind is a logical case family.'''
    payload = payload if isinstance(payload, dict) else {}
    code = payload.get('code')
    msg = str(payload.get('msg') or payload.get('message') or '')
    if http_status == 429 or code == 429:
        return 'rate_limited', code, 'upstream/local rate limited'
    if http_status == 501 or code == 501:
        return 'unsupported', code, 'capability not supported'
    if code == 403 and ('disabled' in msg.lower() or 'lossless' in msg.lower() or '无损' in msg):
        return 'gated', code, 'lossless gate or permission gate'
    if http_status is None:
        return 'failed', code, 'no HTTP response'
    if http_status != 200:
        return 'failed', code, f'HTTP {http_status}' + (f': {msg[:120]}' if msg else '')
    if code != 200:
        return 'failed', code, msg[:160] or f'business code {code}'
    data = payload.get('data')
    if kind == 'healthz':
        return ('ok', code, 'up') if isinstance(data, dict) and data.get('status') == 'up' else ('failed', code, 'healthz not up')
    if kind == 'search':
        items = (data or {}).get('items') if isinstance(data, dict) else []
        if items:
            return 'ok', code, f'items={len(items)}'
        return 'degraded', code, 'empty search result'
    if kind == 'song_url':
        if isinstance(data, dict) and str(data.get('url') or '').startswith('http'):
            return 'ok', code, 'url present'
        return 'failed', code, 'no playable url'
    if kind == 'song_info':
        if isinstance(data, dict) and data.get('name'):
            return 'ok', code, 'info present'
        return 'degraded', code, 'empty song info'
    if kind == 'lyric':
        text = str(((data or {}) if isinstance(data, dict) else {}).get('lyric') or '')
        if expected_lyric and len(text) < 50:
            return 'degraded', code, f'lyric len={len(text)}'
        return 'ok', code, f'lyric len={len(text)}'
    return 'ok', code, 'ok'


def search_fixture(base: str, source: str, *, timeout: float, api_key: str | None = None) -> dict:
    song = SONGS[source]
    result = get_json(base, f'/{source}/search', {
        'keywords': song['keyword'], 'page': 1, 'limit': 5,
    }, timeout=timeout, api_key=api_key)
    payload = result.get('payload') or {}
    data = payload.get('data') if isinstance(payload, dict) else {}
    items = (data or {}).get('items') or [] if isinstance(data, dict) else []
    first = items[0] if items else {}
    target_id = song.get('id') or str(first.get('id') or '')
    extra = first.get('extra') if isinstance(first, dict) else {}
    extra = extra if isinstance(extra, dict) else {}
    return {
        'request': result, 'items': items, 'first': first,
        'id': str(target_id), 'copyright': str(extra.get('copyrightId') or ''),
        'extra': extra, 'source': source, 'title': song.get('title') or first.get('name') or '',
        'artist': song.get('artist') or '',
    }


def resolve_song_target(base: str, source: str, *, timeout: float, api_key: str | None = None) -> dict:
    '''Resolve id needed for by-id cases. Fixed fixtures skip a search; derived
    fixtures (migu/qianqian/bilibili) perform one search and read id/copyright.'''
    song = SONGS[source]
    if not song.get('search_derived') and song.get('id'):
        return {
            'source': source, 'id': str(song['id']), 'copyright': '',
            'title': song.get('title') or '', 'artist': song.get('artist') or '',
            'extra': {}, 'first': {}, 'search': None,
        }
    found = search_fixture(base, source, timeout=timeout, api_key=api_key)
    return {
        'source': source, 'id': found['id'], 'copyright': found['copyright'],
        'title': found.get('title') or '', 'artist': found.get('artist') or '',
        'extra': found.get('extra') or {}, 'first': found.get('first') or {},
        'search': found.get('request'),
    }


def id_params(target: dict) -> dict:
    params = {'id': target.get('id') or ''}
    if target.get('copyright'):
        params['copyright'] = target['copyright']
    return params
