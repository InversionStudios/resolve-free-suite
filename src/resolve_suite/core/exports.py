"""Timeline building blocks: OTIO timelines, markers, SRT, and time helpers."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import opentimelineio as otio
from davinci_auto_marker.timecode import (
    TimecodeRate,
    frames_to_timecode,
    seconds_to_frames,
    timecode_to_frames,
)

FPS_CHOICES: tuple[float, ...] = (23.976, 24.0, 25.0, 29.97, 30.0, 50.0, 59.94, 60.0)

_OTIO_TIME = otio.opentime
_OTIO_SCHEMA = otio.schema

_TIME_RE = re.compile(r"^\d+(?::\d+){0,2}(?:\.\d+)?$")


def file_uri(path: str | Path) -> str:
    """Absolute file:/// URI for Resolve and FCPXML consumers."""
    return Path(path).expanduser().resolve().as_uri()


def parse_time_value(text: str) -> float:
    """Parse seconds, MM:SS, or HH:MM:SS into seconds."""
    value = text.strip()
    if not value:
        raise ValueError("empty time value")
    if not _TIME_RE.match(value):
        raise ValueError(
            f"invalid time {text!r}; use seconds, MM:SS, or HH:MM:SS"
        )
    parts = value.split(":")
    if len(parts) == 1:
        seconds = float(parts[0])
    elif len(parts) == 2:
        minutes, second = parts
        seconds = int(minutes) * 60 + float(second)
    else:
        hours, minutes, second = parts
        seconds = int(hours) * 3600 + int(minutes) * 60 + float(second)
    if not math.isfinite(seconds) or seconds < 0:
        raise ValueError("time must be finite and non-negative")
    if len(parts) > 1 and float(parts[-1]) >= 60:
        raise ValueError("seconds component must be below 60")
    return seconds


def format_seconds(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{int(hours):02d}:{int(minutes):02d}:{secs:06.3f}"


def timecode_to_seconds(timecode: str, fps: float) -> float:
    return timecode_to_frames(timecode, fps) / fps


def seconds_to_timecode(seconds: float, fps: float) -> str:
    return frames_to_timecode(seconds_to_frames(seconds, fps), fps)


def validate_start_timecode(timecode: str, fps: float) -> str:
    TimecodeRate.from_fps(fps).timecode_to_frames(timecode)
    return timecode


@dataclass
class MarkerSpec:
    name: str
    time: float
    color: str = "BLUE"
    note: str = ""


@dataclass
class ClipSpec:
    name: str
    path: Path | None = None
    source_start: float = 0.0
    duration: float | None = None
    markers: list[MarkerSpec] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


@dataclass
class GapSpec:
    duration: float


@dataclass
class TrackSpec:
    name: str
    kind: str = "video"
    items: list[ClipSpec | GapSpec] = field(default_factory=list)


def _marker_color(name: str):
    candidate = (name or "BLUE").upper()
    if hasattr(_OTIO_SCHEMA.MarkerColor, candidate):
        return getattr(_OTIO_SCHEMA.MarkerColor, candidate)
    return _OTIO_SCHEMA.MarkerColor.BLUE


def _rational_time(seconds: float, fps: float) -> otio.opentime.RationalTime:
    return _OTIO_TIME.RationalTime(float(seconds_to_frames(max(0.0, seconds), fps)), fps)


def _time_range(start: float, duration: float, fps: float) -> otio.opentime.TimeRange:
    return _OTIO_TIME.TimeRange(
        _rational_time(start, fps), _rational_time(duration, fps)
    )


def clip_to_otio(spec: ClipSpec, fps: float) -> otio.schema.Clip | otio.schema.Gap:
    if spec.path is None:
        available = _time_range(0, spec.duration or 0.0, fps)
        reference = _OTIO_SCHEMA.MissingReference(
            name=spec.name, available_range=available
        )
    elif spec.duration is not None:
        reference = _OTIO_SCHEMA.ExternalReference(
            target_url=file_uri(spec.path),
            available_range=_time_range(
                0, spec.source_start + spec.duration, fps
            ),
        )
    else:
        reference = _OTIO_SCHEMA.ExternalReference(target_url=file_uri(spec.path))
    source_range = (
        _time_range(spec.source_start, spec.duration, fps)
        if spec.duration is not None
        else None
    )
    clip = _OTIO_SCHEMA.Clip(
        name=spec.name, media_reference=reference, source_range=source_range
    )
    for marker in spec.markers:
        otio_marker = _OTIO_SCHEMA.Marker(
            name=marker.name,
            marked_range=_time_range(marker.time, 1.0 / max(fps, 1.0), fps),
            color=_marker_color(marker.color),
        )
        if marker.note:
            otio_marker.metadata["resolve_free_suite"] = {"note": marker.note}
        clip.markers.append(otio_marker)
    if spec.metadata:
        clip.metadata["resolve_free_suite"] = spec.metadata
    return clip


def build_track(spec: TrackSpec, fps: float) -> otio.schema.Track:
    kind = (
        _OTIO_SCHEMA.TrackKind.Audio
        if spec.kind.lower() == "audio"
        else _OTIO_SCHEMA.TrackKind.Video
    )
    track = _OTIO_SCHEMA.Track(name=spec.name, kind=kind)
    for item in spec.items:
        if isinstance(item, GapSpec):
            track.append(_OTIO_SCHEMA.Gap(source_range=_time_range(0, item.duration, fps)))
        else:
            track.append(clip_to_otio(item, fps))
    return track


def build_timeline(
    name: str,
    tracks: Sequence[TrackSpec],
    fps: float,
    start_tc: str = "01:00:00:00",
) -> otio.schema.Timeline:
    rate = TimecodeRate.from_fps(fps)
    rate.timecode_to_frames(start_tc)
    timeline = _OTIO_SCHEMA.Timeline(name=name)
    timeline.global_start_time = _OTIO_TIME.RationalTime(
        float(rate.timecode_to_frames(start_tc)), rate.fps
    )
    for track_spec in tracks:
        timeline.tracks.append(build_track(track_spec, rate.fps))
    return timeline


def write_otio(path: str | Path, timeline: otio.schema.Timeline) -> Path:
    destination = Path(path).expanduser()
    if destination.suffix.lower() != ".otio":
        destination = destination.with_suffix(".otio")
    destination.parent.mkdir(parents=True, exist_ok=True)
    otio.adapters.write_to_file(timeline, str(destination))
    return destination


def write_srt(path: str | Path, cues: Iterable[tuple[float, float, str]]) -> Path:
    destination = Path(path).expanduser()
    if destination.suffix.lower() != ".srt":
        destination = destination.with_suffix(".srt")
    destination.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for index, (start, end, text) in enumerate(cues, start=1):
        lines.append(str(index))
        lines.append(f"{_srt_time(start)} --> {_srt_time(max(end, start + 0.001))}")
        lines.append(text.strip() or " ")
        lines.append("")
    destination.write_text("\n".join(lines), encoding="utf-8")
    return destination


def _srt_time(seconds: float) -> str:
    milliseconds = round(max(0.0, seconds) * 1000)
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


SAMPLE_CSV = """clip_path,start_tc,end_tc,track,marker_name,marker_color
/Users/you/Movies/interview_A.mov,01:00:00:00,01:00:08:12,V1,Opening,RED
/Users/you/Movies/broll_city.mov,01:00:08:12,01:00:14:00,V2,City b-roll,BLUE
/Users/you/Movies/interview_B.mov,01:00:14:00,01:00:24:18,V1,Question,YELLOW
"""


def write_sample_csv(path: str | Path) -> Path:
    destination = Path(path).expanduser()
    if destination.suffix.lower() != ".csv":
        destination = destination.with_suffix(".csv")
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(SAMPLE_CSV, encoding="utf-8")
    return destination
