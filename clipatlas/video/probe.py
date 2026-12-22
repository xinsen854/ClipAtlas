import json
from json import JSONDecodeError
from math import isfinite
from pathlib import Path
from typing import Any

from clipatlas.video.commands import AsyncCommandRunner, SubprocessCommandRunner
from clipatlas.video.models import MediaMetadata


class MediaProbeError(RuntimeError):
    """Raised when ffprobe cannot produce usable video metadata."""


def _parse_fps(value: str) -> float:
    try:
        if "/" in value:
            numerator_text, denominator_text = value.split("/", 1)
            numerator = float(numerator_text)
            denominator = float(denominator_text)
            if denominator == 0:
                raise ValueError("zero denominator")
            fps = numerator / denominator
        else:
            fps = float(value)
    except (TypeError, ValueError) as exc:
        raise MediaProbeError("ffprobe returned an invalid frame rate") from exc
    if fps <= 0:
        raise MediaProbeError("ffprobe returned a non-positive frame rate")
    return fps


def _stream_seconds(stream: dict[str, Any], key: str) -> float | None:
    try:
        value = float(stream[key])
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    return value if isfinite(value) else None


def _is_attached_pic(stream: dict[str, Any]) -> bool:
    disposition = stream.get("disposition")
    return isinstance(disposition, dict) and bool(disposition.get("attached_pic"))


def _select_video_stream(streams: list[Any]) -> dict[str, Any] | None:
    """Pick the real video stream, ignoring embedded cover art.

    An MP4 with an attached_pic cover often lists that still image first,
    so taking the first video stream reads duration/size/fps from the
    cover. Among real video streams the longest one is the picture track
    (shorter ones are thumbnails/previews); ties keep ffprobe order.
    """
    candidates = [
        stream
        for stream in streams
        if isinstance(stream, dict) and stream.get("codec_type") == "video"
    ]
    real = [stream for stream in candidates if not _is_attached_pic(stream)]
    # A cover-only file keeps the old behaviour instead of failing probe.
    pool = real or candidates
    if not pool:
        return None
    return max(pool, key=lambda stream: _stream_seconds(stream, "duration") or 0.0)


class MediaProbe:
    def __init__(self, runner: AsyncCommandRunner | None = None) -> None:
        self._runner = runner or SubprocessCommandRunner()

    async def probe(self, path: Path) -> MediaMetadata:
        args = [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]
        result = await self._runner.run(args)
        if result.returncode != 0:
            detail = result.stderr.strip() or "unknown ffprobe error"
            raise MediaProbeError(f"ffprobe failed: {detail}")

        try:
            payload = json.loads(result.stdout)
        except JSONDecodeError as exc:
            raise MediaProbeError("ffprobe returned invalid JSON") from exc

        if not isinstance(payload, dict):
            raise MediaProbeError("ffprobe returned an invalid payload")

        streams = payload.get("streams")
        if not isinstance(streams, list):
            raise MediaProbeError("ffprobe output is missing streams")

        video_stream = _select_video_stream(streams)
        has_audio = any(
            isinstance(stream, dict) and stream.get("codec_type") == "audio"
            for stream in streams
        )

        if video_stream is None:
            raise MediaProbeError("ffprobe output has no video stream")

        media_format = payload.get("format")
        if not isinstance(media_format, dict):
            raise MediaProbeError("ffprobe output is missing format metadata")

        try:
            # An audio tail can extend the container past the final video frame.
            # Using that tail for cuts forces Jianying to slow the last shot.
            # The picture ends at start_time + duration: TS/screen recordings
            # can start the video stream well after 0, and ignoring that
            # offset truncates the tail and shifts every cut.
            stream_duration = _stream_seconds(video_stream, "duration")
            if stream_duration is not None and stream_duration > 0:
                start_time = max(_stream_seconds(video_stream, "start_time") or 0.0, 0.0)
                duration_ms = round((start_time + stream_duration) * 1000)
            else:
                duration_ms = 0
            if duration_ms <= 0:
                duration_ms = round(float(media_format["duration"]) * 1000)
            width = int(video_stream["width"])
            height = int(video_stream["height"])
            codec = str(video_stream["codec_name"])
            fps = _parse_fps(str(video_stream["avg_frame_rate"]))
            return MediaMetadata(
                duration_ms=duration_ms,
                width=width,
                height=height,
                fps=fps,
                video_codec=codec,
                has_audio=has_audio,
            )
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise MediaProbeError("ffprobe returned incomplete video metadata") from exc
