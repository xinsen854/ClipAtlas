from pathlib import Path

from finecut.models import MediaReference

from clipatlas.library.models import LibraryItem, LibraryItemStatus


def media_reference(item: LibraryItem) -> MediaReference | None:
    if item.video_id is None or item.status in {LibraryItemStatus.MISSING, LibraryItemStatus.FAILED}:
        return None
    # Status only flips to MISSING on a rescan; a file moved or deleted
    # since then must still read as missing here, or review/rematch will
    # happily point clips at a path that no longer exists.
    if not Path(item.source_path).is_file():
        return None
    return MediaReference(media_id=item.video_id, source_uri=item.source_path)
