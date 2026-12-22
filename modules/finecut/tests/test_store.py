from uuid import uuid4

import pytest
from finecut.models import Clip, TimelineDocument, Track
from finecut.store import TimelineStore, TimelineVersionConflictError


def make_document() -> TimelineDocument:
    return TimelineDocument(
        project_id=uuid4(),
        source_plan_id=uuid4(),
        width=1920,
        height=1080,
        fps=30.0,
        duration_ms=4_000,
        tracks=[
            Track(
                kind="video",
                clips=[
                    Clip(
                        source_id="segment-1",
                        source_path="D:/media/source.mp4",
                        timeline_start_ms=1_000,
                        duration_ms=2_000,
                        source_in_ms=5_000,
                        source_out_ms=7_000,
                    )
                ],
            )
        ],
    )


def test_timeline_store_survives_reopen(tmp_path) -> None:
    db_path = tmp_path / "finecut.sqlite3"
    document = make_document()

    saved = TimelineStore(db_path).save(document)
    loaded = TimelineStore(db_path).get(document.project_id, document.source_plan_id)

    assert saved.version == document.version + 1
    assert loaded == saved


def test_timeline_store_replaces_same_document_key(tmp_path) -> None:
    db_path = tmp_path / "finecut.sqlite3"
    document = make_document()
    store = TimelineStore(db_path)
    saved = store.save(document)

    edited = saved.model_copy(update={"width": 1280, "height": 720})
    saved_again = store.save(edited)

    loaded = store.get(document.project_id, document.source_plan_id)
    assert saved_again.version == edited.version + 1
    assert loaded == saved_again


def test_timeline_store_rejects_stale_version(tmp_path) -> None:
    store = TimelineStore(tmp_path / "finecut.sqlite3")
    document = make_document()
    saved = store.save(document)

    # Two windows load the same version; the first save wins.
    window_a = saved.model_copy(update={"width": 1280})
    window_b = saved.model_copy(update={"width": 640})
    store.save(window_a)

    with pytest.raises(TimelineVersionConflictError) as excinfo:
        store.save(window_b)
    assert excinfo.value.expected_version == saved.version
    assert excinfo.value.stored_version == saved.version + 1

    loaded = store.get(document.project_id, document.source_plan_id)
    assert loaded is not None
    assert loaded.width == 1280
