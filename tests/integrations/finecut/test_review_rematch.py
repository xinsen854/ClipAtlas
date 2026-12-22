from uuid import UUID, uuid4

from clipatlas.integrations.finecut.review import rematch
from clipatlas.roughcut.models import PlannerSettings, RoughCutPlan, ScriptBeat
from finecut.models import Clip, MediaReference, TimelineDocument, Track


def _row(video_id: UUID, **overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "requirement_id": "req-1",
        "candidate_type": "window",
        "candidate_id": str(uuid4()),
        "video_id": str(video_id),
        "start_ms": 0,
        "end_ms": 30_000,
        "anchor_start_ms": 25_000,
        "anchor_end_ms": 26_000,
        "match_level": "DIRECT",
        "pollution_level": "clean",
        "vector_score": 0.9,
        "preliminary_level": "strong_candidate",
    }
    row.update(overrides)
    return row


def _setup(rows: list[dict[str, object]], extra_clips: list[Clip] | None = None):
    beat = ScriptBeat(
        project_id=uuid4(), narration_track_id=uuid4(), sequence=0, text="当前句",
        timeline_start_ms=0, timeline_end_ms=3_000, target_duration_ms=3_000,
        query_text="当前句", retrieval_intent={"candidate_matrix": rows},
    )
    plan = RoughCutPlan(
        project_id=beat.project_id, narration_track_id=beat.narration_track_id,
        narration_revision=1, revision=1, total_duration_ms=10_000,
        settings=PlannerSettings(), beats=[beat], clips=[],
    )
    clip = Clip(
        source_id="original", source_path="original.mp4", timeline_start_ms=0,
        duration_ms=3_000, source_in_ms=0, source_out_ms=3_000,
        review_reason="related",
    )
    document = TimelineDocument(
        project_id=plan.project_id, source_plan_id=plan.id,
        width=1920, height=1080, fps=30, duration_ms=10_000,
        tracks=[Track(kind="video", clips=[clip, *(extra_clips or [])])],
    )
    lookup = lambda ids: {  # noqa: E731
        media_id: MediaReference(media_id=media_id, source_uri=f"D:/media/{media_id}.mp4")
        for media_id in ids
    }
    return plan, document, clip, lookup


def test_rematch_window_contains_anchor_and_skips_unmatched_candidate() -> None:
    matched, unmatched = uuid4(), uuid4()
    plan, document, clip, lookup = _setup([
        # Higher vector score but unmatched for its requirement: must not win.
        _row(unmatched, vector_score=0.99, preliminary_level="unmatched_candidate",
             anchor_start_ms=None, anchor_end_ms=None),
        _row(matched),
    ])

    result = rematch(plan, document, {clip.id}, lookup).tracks[0].clips[0]

    assert result.source_id == str(matched)
    assert result.review_reason == "rematched"
    # 30s candidate, anchor at 25s, 3s slot: window must contain 25s.
    assert result.source_in_ms <= 25_000 < result.source_out_ms
    assert result.source_in_ms <= 25_000 and 26_000 <= result.source_out_ms


def test_rematch_ranks_preliminary_and_component_scores_over_vector() -> None:
    strong, related = uuid4(), uuid4()
    plan, document, clip, lookup = _setup([
        _row(related, vector_score=0.99, preliminary_level="related_candidate"),
        _row(strong, vector_score=0.10, preliminary_level="strong_candidate"),
    ])
    result = rematch(plan, document, {clip.id}, lookup).tracks[0].clips[0]
    assert result.source_id == str(strong)

    plan, document, clip, lookup = _setup([
        _row(related, vector_score=0.99, subject_score=0.1),
        _row(strong, vector_score=0.10, subject_score=1.0, action_score=1.0),
    ])
    result = rematch(plan, document, {clip.id}, lookup).tracks[0].clips[0]
    assert result.source_id == str(strong)


def test_rematch_shifts_start_within_anchor_interval_on_conflict() -> None:
    media = uuid4()
    blocker = Clip(
        source_id=str(media), source_path="blocker.mp4", timeline_start_ms=3_000,
        duration_ms=1_000, source_in_ms=23_000, source_out_ms=24_000,
    )
    plan, document, clip, lookup = _setup([_row(media)], extra_clips=[blocker])

    result = rematch(plan, document, {clip.id}, lookup).tracks[0].clips[0]

    assert result.source_in_ms == 24_000
    assert result.source_in_ms <= 25_000 and 26_000 <= result.source_out_ms
