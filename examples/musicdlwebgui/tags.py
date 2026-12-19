'''
Function:
    Write the mandatory basic tags (title / artist / album) into a freshly
    downloaded staging file, using the core library's single tag-writer. The
    K-02 contract requires the writing side to embed these three fields so an
    un-organized staging file is still searchable; everything else (cover /
    lyrics / full tag normalization) stays with the organizer stage.
'''
from pathlib import Path

from musicdl.modules.utils import SongInfoUtils


def write_basic_tags(path, title: str, artist: str, album: str) -> bool:
    '''Best-effort, idempotent overwrite of title/artist/album. Returns True only
       when a tag was actually written; never raises (a tag failure must not lose
       an otherwise verified download).'''
    try:
        return bool(SongInfoUtils.embedbasictags(
            Path(path), overwrite=True, title=str(title or '') or None,
            album=str(album or '') or None,
            artists=[str(artist)] if str(artist or '').strip() else None))
    except Exception:
        return False
