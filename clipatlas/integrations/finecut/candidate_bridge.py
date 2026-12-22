from pydantic import ValidationError

from clipatlas.roughcut.candidate_matrix import CandidateMatrixRow
from clipatlas.roughcut.models import ScriptBeat
from finecut.models import CandidateItem, CandidateList

_DISPLAY_LEVELS = {
    "DIRECT": "S",
    "SUPPORT": "A",
    "RELATED": "B",
    "GENERIC": "Generic",
    "SOURCE": "Fallback/Source",
    "REUSE": "Fallback/Reuse",
}

_DISPLAY_RANKS = {"S": 0, "A": 1, "B": 2, "Generic": 3, "Fallback/Source": 4, "Fallback/Reuse": 5}
_PRELIMINARY_RANKS = {
    "strong_candidate": 0,
    "related_candidate": 1,
    "unmatched_candidate": 3,
}
_COMPONENT_FIELDS = (
    "subject_score", "action_score", "scene_score", "environment_score",
    "object_score", "configuration_score", "quantity_score", "relation_score",
    "order_score",
)


def candidate_rank_key(item: CandidateItem) -> tuple[int, int, float, float]:
    """Best-first ordering: display level, preliminary verdict, component
    scores, then vector score. Unscored/legacy rows sit between related and
    unmatched so they are neither promoted nor discarded."""
    return (
        _DISPLAY_RANKS.get(item.display_level, len(_DISPLAY_RANKS)),
        _PRELIMINARY_RANKS.get(item.preliminary_level, 2),
        -sum(getattr(item, field) for field in _COMPONENT_FIELDS),
        -item.vector_score,
    )


def candidate_list_from_beat(beat: ScriptBeat) -> CandidateList:
    items: list[CandidateItem] = []
    raw_rows = (beat.retrieval_intent or {}).get("candidate_matrix") or []
    if not isinstance(raw_rows, list):
        return CandidateList(context_id=beat.id)

    for raw in raw_rows:
        try:
            row = CandidateMatrixRow.model_validate(raw)
        except (TypeError, ValidationError):
            continue
        display_level = _DISPLAY_LEVELS.get(row.match_level or "")
        if (
            display_level is None
            or row.pollution_level == "blocked"
            or row.end_ms <= row.start_ms
        ):
            continue
        items.append(
            CandidateItem(
                requirement_id=row.requirement_id,
                sentence_id=row.sentence_id,
                source_quote=row.source_quote,
                importance=row.importance,
                candidate_type=row.candidate_type,
                candidate_id=row.candidate_id,
                media_id=row.video_id,
                source_in_ms=row.start_ms,
                source_out_ms=row.end_ms,
                anchor_in_ms=row.anchor_start_ms,
                anchor_out_ms=row.anchor_end_ms,
                continuity_status=row.continuity_status,
                display_level=display_level,
                pollution_level=row.pollution_level,
                visual_family=row.visual_family,
                presentation_type=row.presentation_type,
                subject_score=row.subject_score,
                action_score=row.action_score,
                scene_score=row.scene_score,
                environment_score=row.environment_score,
                object_score=row.object_score,
                configuration_score=row.configuration_score,
                quantity_score=row.quantity_score,
                relation_score=row.relation_score,
                order_score=row.order_score,
                vector_score=row.vector_score,
                preliminary_level=row.preliminary_level,
            )
        )
    # The matrix is a requirement x hit cross product, so one window can
    # appear once per visual requirement. Collapse duplicates to the
    # best-matching row, keeping first-occurrence order for the panel.
    deduped: list[CandidateItem] = []
    positions: dict[tuple[object, int, int], int] = {}
    for item in items:
        key = (item.media_id, item.source_in_ms, item.source_out_ms)
        position = positions.get(key)
        if position is None:
            positions[key] = len(deduped)
            deduped.append(item)
        elif candidate_rank_key(item) < candidate_rank_key(deduped[position]):
            deduped[position] = item
    return CandidateList(context_id=beat.id, items=deduped)
