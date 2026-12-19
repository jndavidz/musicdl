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


def source_metadata_path(audio_path) -> Path:
    """Deterministic source-metadata sidecar consumed by the Songloft organizer."""
    return Path(str(audio_path) + '.meta.json')


def write_source_metadata(audio_path, *, title: str, artist: str, album: str,
                          platform: str, source: str = 'musicdl',
                          track: str = '1') -> bool:
    """Best-effort atomic write of `<audio>.meta.json` (Songloft S-02 sidecar).

    Songloft's organizer only uses file tags + download-source metadata to fill
    missing required tags; K-01/K-02 carry no track number, so the deterministic
    fallback track='1' is provided here (an existing track tag in the audio file
    still wins, because the organizer only fills missing fields). Never raises;
    a sidecar failure must not lose an otherwise verified download.
    """
    import json
    import os
    payload = {
        'title': str(title or '').strip(),
        'artist': str(artist or '').strip(),
        'album': str(album or '').strip(),
        'track': str(track or '1').strip() or '1',
        'platform': str(platform or '').strip(),
        'source': str(source or 'musicdl').strip() or 'musicdl',
    }
    payload = {k: v for k, v in payload.items() if v}
    try:
        target = source_metadata_path(audio_path)
        tmp = target.with_name(f'.{target.name}.tmp-{os.getpid()}')
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
        os.replace(tmp, target)
        return True
    except Exception:
        return False


def remove_source_metadata(audio_path) -> None:
    """Best-effort removal of the sidecar (failed publish / rollback cleanup)."""
    import contextlib
    with contextlib.suppress(Exception):
        source_metadata_path(audio_path).unlink()
