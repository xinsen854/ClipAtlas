from pathlib import Path
from uuid import uuid4

import pytest

from clipatlas.integrations.finecut.media_bridge import media_reference
from clipatlas.library.models import LibraryItem, LibraryItemStatus


def _item(tmp_path: Path, *, status: LibraryItemStatus, with_video_id: bool = True,
          exists: bool = True) -> LibraryItem:
    source = tmp_path / "source.mp4"
    if exists:
        source.write_bytes(b"video")
    return LibraryItem(
        root_id=uuid4(),
        source_path=str(source),
        size_bytes=123,
        mtime_ns=456,
        fingerprint="fingerprint",
        status=status,
        video_id=uuid4() if with_video_id else None,
    )


def test_media_bridge_exposes_only_media_id_and_source_uri(tmp_path: Path) -> None:
    item = _item(tmp_path, status=LibraryItemStatus.COMPLETED)

    result = media_reference(item)

    assert result is not None
    assert result.media_id == item.video_id
    assert result.source_uri == item.source_path
    assert set(result.model_dump()) == {"media_id", "source_uri"}


@pytest.mark.parametrize("status", [LibraryItemStatus.MISSING, LibraryItemStatus.FAILED])
def test_media_bridge_hides_missing_or_failed_items(tmp_path: Path, status: LibraryItemStatus) -> None:
    assert media_reference(_item(tmp_path, status=status)) is None


def test_media_bridge_hides_item_without_video_id(tmp_path: Path) -> None:
    assert media_reference(_item(tmp_path, status=LibraryItemStatus.COMPLETED, with_video_id=False)) is None


def test_media_bridge_does_not_invent_completed_only_policy(tmp_path: Path) -> None:
    result = media_reference(_item(tmp_path, status=LibraryItemStatus.PROBING))

    assert result is not None


def test_media_bridge_hides_completed_item_whose_file_moved_away(tmp_path: Path) -> None:
    # Status only flips to MISSING on a rescan; a moved/deleted file must
    # still read as missing so review marks it and rematch skips it.
    item = _item(tmp_path, status=LibraryItemStatus.COMPLETED, exists=False)

    assert media_reference(item) is None
