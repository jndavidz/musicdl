'''Sanitize URLs / error strings before they are written to benchmark output.

Never write API keys, cookies, tokens or Authorization headers into results.
The suite is read-only and uses public endpoints by default; this helper is the
last line of defence for exception text and URLs echoed by upstream services.
'''
import re

_QUERY_SECRET_RE = re.compile(
    r'([?&](?:api[_-]?key|apikey|key|ckey|apiKey|token|access[_-]?token|auth|authorization|'
    r'sign|signature|secret|password|cookie|accesskey|vkey|ekey|uid)=)[^&\s\'"<>]+',
    re.I,
)
_HEADER_RE = re.compile(
    r'\b(Authorization|Cookie|X-API-Key|X-Service-Token|X-User-Auth-Token|X-Auth-Token)\s*[:=]\s*(?:Bearer\s+)?[^\s,;]+',
    re.I,
)
_TOKEN_RE = re.compile(r'\b(sk-|ak_|Bearer\s+)[A-Za-z0-9._~+/=-]{8,}', re.I)
_LIBKEY_RE = re.compile(r'charlespikachu[A-Za-z0-9+/=]{12,}')


def redact_url(value: str) -> str:
    text = str(value or '')
    text = _QUERY_SECRET_RE.sub(r'\1<redacted>', text)
    return text


def redact_text(value, limit: int = 300) -> str:
    text = str(value or '')
    text = _QUERY_SECRET_RE.sub(r'\1<redacted>', text)
    text = _HEADER_RE.sub(lambda m: f'{m.group(1)}: <redacted>', text)
    text = _TOKEN_RE.sub(lambda m: f'{m.group(1)}<redacted>', text)
    text = _LIBKEY_RE.sub('<redacted>', text)
    if limit and len(text) > limit:
        text = text[:limit].rstrip() + '...'
    return text
