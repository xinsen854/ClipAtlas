from finecut.models import Clip, TimelineDocument, Track

from clipatlas.roughcut.models import RoughCutClip, RoughCutPlan

# schedule_level is what the planner actually did with the shot; it wins
# over match_level, whose normalization folds source/reuse fallbacks into
# RELATED (shown as a weak match) and lets related/text_heavy shots with a
# DIRECT director verdict slip past review entirely.
_SCHEDULE_REVIEW_REASON = {
    "reuse": "reuse",
    "source": "source",
    "generic": "generic",
    "c_tail": "generic",
    "related": "related",
    "text_heavy": "related",
}
_MATCH_REVIEW_REASON = {
    "REUSE": "reuse",
    "SOURCE": "source",
    "GENERIC": "generic",
    "RELATED": "related",
    "SUPPORT": "related",
}


def _review_reason(clip: RoughCutClip) -> str | None:
    reason = _SCHEDULE_REVIEW_REASON.get(clip.schedule_level)
    if reason is not None:
        return reason
    # exact/short (or an unknown level): a clean schedule, but a weak
    # director verdict still belongs in the review queue.
    return _MATCH_REVIEW_REASON.get(clip.match_level or "")


def timeline_from_roughcut(
    plan: RoughCutPlan,
    *,
    width: int = 1920,
    height: int = 1080,
    fps: float = 30.0,
) -> TimelineDocument:
    video_clips = [
        Clip(
            review_reason=_review_reason(clip),
            source_id=str(clip.segment_id),
            source_path=clip.source_uri,
            timeline_start_ms=clip.timeline_in_ms,
            duration_ms=clip.timeline_out_ms - clip.timeline_in_ms,
            source_in_ms=clip.source_in_ms,
            source_out_ms=clip.source_out_ms,
            # Source audio starts muted under the narration (the historical
            # export behaviour); raising Volume in Studio is an explicit
            # choice that now reaches the Jianying draft.
            volume=0.0,
        )
        for clip in plan.clips
    ]
    return TimelineDocument(
        project_id=plan.project_id,
        source_plan_id=plan.id,
        width=width,
        height=height,
        fps=fps,
        duration_ms=plan.total_duration_ms,
        tracks=[Track(kind="video", clips=video_clips)],
    )
