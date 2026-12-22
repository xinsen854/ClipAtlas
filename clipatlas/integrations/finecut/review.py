"""Reassign only requested video slots, using the existing plan's local candidates."""

from collections import defaultdict
from collections.abc import Callable
from uuid import UUID

from finecut.editing import anchored_source_start
from finecut.models import CandidateItem, MediaReference, TimelineDocument

from clipatlas.integrations.finecut.candidate_bridge import (
    candidate_list_from_beat,
    candidate_rank_key,
)
from clipatlas.roughcut.models import RoughCutPlan


def rematch(
    plan: RoughCutPlan,
    document: TimelineDocument,
    targets: set[UUID],
    lookup: Callable[[set[UUID]], dict[UUID, MediaReference]],
) -> TimelineDocument:
    updated = document.model_copy(deep=True)
    video = next((t for t in updated.tracks if t.kind == "video"), None)
    if not video or not targets or not targets.issubset({c.id for c in video.clips}):
        raise ValueError("请选择当前视频轨上的镜头")
    if any(c.locked and c.id in targets for c in video.clips):
        raise ValueError("请先解锁选中的镜头")

    # Reserve all old windows, including clips referenced by segment rather than video ID.
    sources = {str(c.segment_id): c.video_id for c in plan.clips}
    occupied: dict[str, list[tuple[int, int]]] = defaultdict(list)
    choices: dict[UUID, list[CandidateItem]] = {}
    ranks = {"S": 0, "A": 1, "B": 2}
    for clip in video.clips:
        key = str(sources.get(clip.source_id, clip.source_id))
        occupied[key].append((clip.source_in_ms, clip.source_out_ms))
        if clip.id not in targets:
            continue
        beats = [b for b in plan.beats if b.timeline_start_ms <= clip.timeline_start_ms
                 and clip.timeline_start_ms + clip.duration_ms <= b.timeline_end_ms]
        # An edit crossing a narration boundary needs manual review.
        if len(beats) != 1:
            continue
        choices[clip.id] = sorted(
            (item for item in candidate_list_from_beat(beats[0]).items
             if item.display_level in ranks
             # A row unmatched for its own requirement must not be rematched
             # onto this sentence just because another requirement scored it.
             and item.preliminary_level != "unmatched_candidate"
             and item.source_out_ms - item.source_in_ms >= clip.duration_ms),
            key=candidate_rank_key,
        )

    wanted = {item.media_id for group in choices.values() for item in group}
    media = lookup(wanted) if wanted else {}
    for clip in video.clips:
        for item in choices.get(clip.id, []):
            ref = media.get(item.media_id)
            if ref is None:
                continue
            key = str(item.media_id)
            start = anchored_source_start(item, clip.duration_ms, occupied[key])
            if start is None:
                continue
            end = start + clip.duration_ms
            clip.source_id = key
            clip.source_path = ref.source_uri
            clip.source_in_ms = start
            clip.source_out_ms = end
            clip.review_reason = "rematched"
            occupied[key].append((start, end))
            break
    return updated
