'''
Function:
    Unified four-platform 320k selection HTTP seam (K-01). Exposes the shared
    selection capability so Songloft and the musicdl WebGUI call ONE standard.
    Business miss -> HTTP 200 + code 404 (envelope, with attempts留痕);
    upstream fault -> real 502 (distinct from a miss). No transcode / downgrade.
'''
from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from server import selection
from server.envelope import ok, envelope


class Select320Body(BaseModel):
    artist: str = Field(..., min_length=1, max_length=120)
    title: str = Field(..., min_length=1, max_length=200)
    return_content: bool = Field(default=False, description='include base64 of the verified bytes')


async def select320(request: Request, body: Select320Body):
    # platform set/order is fixed by the spec (酷狗→网易云→酷我→QQ); callers cannot
    # narrow or reorder it to bypass the four-platform requirement.
    try:
        data = await selection.select_320k(
            request.app.state, body.artist, body.title, return_content=body.return_content)
    except selection.SelectionMiss as miss:
        return JSONResponse(envelope(404, 'no qualifying 320k MP3 on any platform',
                                     {'status': 'miss', 'attempts': miss.attempts}),
                            status_code=200)
    except selection.SelectionFault as fault:
        headers = {}
        if fault.retry_after:
            headers = {'X-RateLimit-Scope': 'upstream',
                       'Retry-After': str(int(fault.retry_after))}
        return JSONResponse(envelope(502, 'upstream failure during selection',
                                     {'status': 'fault', 'attempts': fault.attempts,
                                      'faults': fault.faults}), status_code=502, headers=headers)
    return ok(data)
