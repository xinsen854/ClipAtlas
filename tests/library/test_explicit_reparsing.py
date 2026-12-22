from pathlib import Path
from uuid import UUID

import pytest

from clipatlas.catalog.checkpoints import PreparedMediaCheckpointStore
from clipatlas.catalog.store import CatalogStore
from clipatlas.domain.models import (
    AnnotationOrigin,
    SegmentSource,
    SemanticAnnotation,
    VideoAsset,
    VideoSegment,
)
from clipatlas.library.models import LibraryItemStatus
from clipatlas.library.store import LibraryStore
from clipatlas.library.worker import SequentialLibraryWorker
from clipatlas.providers.contracts import (
    AnalyzeSegmentRequest,
    AnalyzeSegmentResult,
    ProviderCapabilities,
)
from clipatlas.video.models import IngestedVideo, MediaMetadata


class RecordingProcessor:
    def __init__(self, result: IngestedVideo) -> None:
        self.result = result
        self.calls = 0

    async def prepare(self, item_id, source_path, on_stage):
        self.calls += 1
        on_stage(LibraryItemStatus.PROBING)
        on_stage(LibraryItemStatus.SCENE_DETECTION)
        on_stage(LibraryItemStatus.FRAME_EXTRACTION)
        return self.result


class SequenceProcessor:
    def __init__(self, results: list[IngestedVideo]) -> None:
        self.results = results
        self.calls = 0

    async def prepare(self, item_id, source_path, on_stage):
        result = self.results[min(self.calls, len(self.results) - 1)]
        self.calls += 1
        on_stage(LibraryItemStatus.PROBING)
        return result


class RevisionBlindProvider:
    def __init__(self) -> None:
        self.calls: list[UUID] = []

    @property
    def name(self) -> str:
        return "qwen"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(image_input=True, structured_output=True)

    async def analyze_segment(self, request: AnalyzeSegmentRequest) -> AnalyzeSegmentResult:
        self.calls.append(request.segment_id)
        annotation = SemanticAnnotation(
            segment_id=request.segment_id,
            origin=AnnotationOrigin.AI,
            provider=self.name,
            model="qwen-test",
            description=f"ai-call-{len(self.calls)}",
            revision=1,
        )
        return AnalyzeSegmentResult(
            provider=self.name,
            model="qwen-test",
            annotation=annotation,
        )


class RecordingIndexer:
    def __init__(self, catalog: CatalogStore) -> None:
        self.catalog = catalog
        self.effective: list[tuple[UUID, AnnotationOrigin, int, UUID]] = []

    async def index_segment(self, segment_id: UUID) -> bool:
        annotation = self.catalog.get_effective_annotation(segment_id)
        assert annotation is not None
        self.effective.append(
            (segment_id, annotation.origin, annotation.revision, annotation.id)
        )
        return True


def _prepared(source: Path) -> IngestedVideo:
    video = VideoAsset(
        filename=source.name,
        source_uri=source.resolve().as_uri(),
        duration_ms=8_000,
        width=1280,
        height=720,
        fps=25.0,
    )
    first = VideoSegment(
        video_id=video.id,
        start_ms=0,
        end_ms=4_000,
        source=SegmentSource.SCENE_DETECTION,
    )
    second = VideoSegment(
        video_id=video.id,
        start_ms=4_000,
        end_ms=8_000,
        source=SegmentSource.SCENE_DETECTION,
    )
    return IngestedVideo(
        video=video,
        metadata=MediaMetadata(
            duration_ms=8_000,
            width=1280,
            height=720,
            fps=25.0,
            video_codec="h264",
            has_audio=False,
        ),
        segments=[first, second],
        frames_by_segment={
            first.id: ["file:///cache/first.jpg"],
            second.id: ["file:///cache/second.jpg"],
        },
    )


@pytest.mark.asyncio
async def test_reparse_reprobes_media_and_refreshes_every_segment_semantics(
    tmp_path: Path,
) -> None:
    media = tmp_path / "media"
    media.mkdir()
    source = media / "movie.mp4"
    source.write_bytes(b"video")
    db_path = tmp_path / "clipatlas.sqlite3"
    library = LibraryStore(db_path)
    catalog = CatalogStore(db_path)
    checkpoints = PreparedMediaCheckpointStore(db_path)
    root = library.add_root(media)
    stat = source.stat()
    library.save_observation(root.id, source, stat.st_size, stat.st_mtime_ns, "fp")
    item = library.get_item_by_path(source)
    assert item is not None

    prepared = _prepared(source)
    processor = RecordingProcessor(prepared)
    provider = RevisionBlindProvider()
    indexer = RecordingIndexer(catalog)
    worker = SequentialLibraryWorker(
        store=library,
        processor=processor,
        catalog=catalog,
        provider=provider,
        checkpoints=checkpoints,
        indexer=indexer,
    )

    assert await worker.parse_item(item.id) is True
    completed = library.get_item(item.id)
    assert completed is not None
    assert completed.status is LibraryItemStatus.COMPLETED
    assert completed.attempts == 1
    assert processor.calls == 1
    assert provider.calls == [prepared.segments[0].id, prepared.segments[1].id]

    human = SemanticAnnotation(
        segment_id=prepared.segments[0].id,
        origin=AnnotationOrigin.HUMAN,
        description="human correction",
        revision=1,
    )
    catalog.save_annotation(human)

    assert await worker.reparse_item(item.id) is True

    reparsed = library.get_item(item.id)
    assert reparsed is not None
    assert reparsed.status is LibraryItemStatus.COMPLETED
    assert reparsed.video_id == prepared.video.id
    assert reparsed.attempts == 2
    # Explicit reparse re-probes instead of returning the checkpointed
    # preparation, so a stale duration can actually be corrected.
    assert processor.calls == 2
    assert provider.calls == [
        prepared.segments[0].id,
        prepared.segments[1].id,
        prepared.segments[0].id,
        prepared.segments[1].id,
    ]

    for segment in prepared.segments:
        ai_history = catalog.list_annotations(segment.id, origin=AnnotationOrigin.AI)
        assert len(ai_history) == 2
        assert [annotation.revision for annotation in ai_history] == [1, 2]
        assert ai_history[0].id != ai_history[1].id

    first_effective = catalog.get_effective_annotation(prepared.segments[0].id)
    second_effective = catalog.get_effective_annotation(prepared.segments[1].id)
    assert first_effective is not None
    assert second_effective is not None
    assert first_effective.id == human.id
    assert first_effective.origin is AnnotationOrigin.HUMAN
    assert second_effective.origin is AnnotationOrigin.AI
    assert second_effective.revision == 2
    assert indexer.effective[-2:] == [
        (prepared.segments[0].id, AnnotationOrigin.HUMAN, 1, human.id),
        (
            prepared.segments[1].id,
            AnnotationOrigin.AI,
            2,
            second_effective.id,
        ),
    ]


def _prepared_ranges(
    source: Path, duration_ms: int, ranges: list[tuple[int, int]]
) -> IngestedVideo:
    video = VideoAsset(
        filename=source.name,
        source_uri=source.resolve().as_uri(),
        duration_ms=duration_ms,
        width=1280,
        height=720,
        fps=25.0,
    )
    segments = [
        VideoSegment(
            video_id=video.id,
            start_ms=start,
            end_ms=end,
            source=SegmentSource.SCENE_DETECTION,
        )
        for start, end in ranges
    ]
    return IngestedVideo(
        video=video,
        metadata=MediaMetadata(
            duration_ms=duration_ms,
            width=1280,
            height=720,
            fps=25.0,
            video_codec="h264",
            has_audio=True,
        ),
        segments=segments,
        frames_by_segment={segment.id: [] for segment in segments},
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("with_role", [False, True])
async def test_reparse_updates_trailing_audio_duration_without_duplicating_video(
    tmp_path: Path, with_role: bool,
) -> None:
    # Indexed before the trailing-audio fix: container duration 10s with a
    # slow-motion tail segment. Re-probe reports the 8s picture duration.
    from clipatlas.retrieval.models import VideoChunkEmbedding

    media = tmp_path / "media"
    media.mkdir()
    source = media / "movie.mp4"
    source.write_bytes(b"video")
    db_path = tmp_path / "clipatlas.sqlite3"
    library = LibraryStore(db_path)
    catalog = CatalogStore(db_path)
    checkpoints = PreparedMediaCheckpointStore(db_path)
    root = library.add_root(media)
    stat = source.stat()
    library.save_observation(root.id, source, stat.st_size, stat.st_mtime_ns, "fp")
    item = library.get_item_by_path(source)
    assert item is not None

    stale = _prepared_ranges(source, 10_000, [(0, 4_000), (4_000, 10_000)])
    fresh = _prepared_ranges(source, 8_000, [(0, 4_000), (4_000, 8_000)])
    assert fresh.video.id != stale.video.id  # fresh prepare mints new ids
    processor = SequenceProcessor([stale, fresh])
    worker = SequentialLibraryWorker(
        store=library,
        processor=processor,
        catalog=catalog,
        checkpoints=checkpoints,
    )

    assert await worker.parse_item(item.id) is True
    human = SemanticAnnotation(
        segment_id=stale.segments[0].id,
        origin=AnnotationOrigin.HUMAN,
        description="human correction",
        revision=1,
    )
    catalog.save_annotation(human)
    if with_role:
        from clipatlas.catalog.segment_roles import SegmentFallbackRoleStore
        SegmentFallbackRoleStore(catalog).set_role(stale.segments[-1].id, "generic")
    for start, end in ((0, 4_000), (4_000, 10_000)):
        catalog.save_video_chunk_embedding(
            VideoChunkEmbedding(
                video_id=stale.video.id,
                start_ms=start,
                end_ms=end,
                provider="fixture",
                model="fixture",
                dimensions=1,
                chunk_duration_ms=6_000,
                overlap_ms=0,
                vector=[0.5],
            )
        )

    assert await worker.reparse_item(item.id) is True
    assert processor.calls == 2

    reparsed = library.get_item(item.id)
    assert reparsed is not None
    assert reparsed.status is LibraryItemStatus.COMPLETED
    # Same video record, updated duration/segmentation, no duplicate entry.
    assert reparsed.video_id == stale.video.id
    assert catalog.get_ingested_video(fresh.video.id) is None
    updated = catalog.get_ingested_video(stale.video.id)
    assert updated is not None
    assert updated.metadata.duration_ms == 8_000
    assert [(s.start_ms, s.end_ms) for s in updated.segments] == [
        (0, 4_000),
        (4_000, 8_000),
    ]
    # Unchanged segment keeps its id and human annotation; the stale tail
    # segment is gone.
    assert updated.segments[0].id == stale.segments[0].id
    assert updated.segments[1].id != stale.segments[1].id
    effective = catalog.get_effective_annotation(stale.segments[0].id)
    assert effective is not None and effective.id == human.id
    assert catalog.list_annotations(stale.segments[1].id) == []
    # Chunk embeddings reaching past the new duration are invalidated.
    chunks = catalog.list_video_chunk_embeddings(
        stale.video.id,
        provider="fixture",
        model="fixture",
        dimensions=1,
        chunk_duration_ms=6_000,
        overlap_ms=0,
    )
    assert [(chunk.start_ms, chunk.end_ms) for chunk in chunks] == [(0, 4_000)]

async def test_segment_failure_drains_siblings(tmp_path):
    import asyncio
    prepared = _prepared(tmp_path/'test.mp4')
    catalog = CatalogStore(tmp_path/'catalog.db')
    catalog.save_prepared_video(prepared)
    started, finished = asyncio.Event(), asyncio.Event()
    class Provider(RevisionBlindProvider):
        async def analyze_segment(self, request):
            if request.segment_id == prepared.segments[0].id:
                await started.wait()
                raise RuntimeError('fixture')
            started.set()
            await asyncio.sleep(.04)
            finished.set()
            return await super().analyze_segment(request)
    worker = SequentialLibraryWorker(store=LibraryStore(tmp_path/'lib.db'),
        processor=RecordingProcessor(prepared), catalog=catalog, provider=Provider())
    with pytest.raises(RuntimeError, match='fixture'):
        await worker._analyze_and_index_segments(prepared)
    assert finished.is_set()
