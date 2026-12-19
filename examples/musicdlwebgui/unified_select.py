'''
Function:
    WebGUI client for the kwqq unified four-platform 320k selection (K-01).
    The WebGUI does NOT re-implement matching / 320k screening / byte verification:
    it calls ONE capability on the kwqq-api and receives the verified candidate
    (optionally the verified bytes) back. Manual picks are judged by the same
    quality rules — the server never transcodes or downgrades to pretend 320k.
'''
import requests

from config import SETTINGS


class UnifiedSelectError(Exception):
    def __init__(self, code: int, msg: str, data=None):
        super().__init__(msg)
        self.code, self.msg, self.data = code, msg, data


def select_320k(artist: str, title: str, return_content: bool = True) -> dict:
    '''Call kwqq-api POST /v1/select320. Returns its data payload on success;
       raises UnifiedSelectError(code, msg, data) on business miss (404) or fault
       (502). Parse the body BEFORE raise_for_status so the upstream's own code
       (incl. 502) survives instead of being flattened into a generic 500.'''
    base = str(SETTINGS['kwqq_api_base']).rstrip('/')
    headers = {'X-API-Key': SETTINGS['kwqq_api_key']} if SETTINGS.get('kwqq_api_key') else {}
    payload = {'artist': artist, 'title': title, 'return_content': bool(return_content)}
    resp = requests.post(f'{base}/v1/select320', json=payload, headers=headers,
                         timeout=max(30, int(SETTINGS.get('search_timeout_s', 90))))
    try:
        body = resp.json()
    except Exception:
        body = {}
    if body.get('code') != 200:
        raise UnifiedSelectError(int(body.get('code') or 502),
                                 str(body.get('msg') or resp.reason), body.get('data'))
    resp.raise_for_status()
    return body.get('data') or {}
