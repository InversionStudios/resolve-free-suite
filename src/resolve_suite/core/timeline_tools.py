"""Import existing DaVinci Resolve timelines, inspect them, and modify them."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlparse

import opentimelineio as otio
from davinci_auto_marker.timecode import TimecodeRate, seconds_to_frames

from .exports import file_uri, parse_time_value
from .ffmpeg import probe_media

_OTIO = otio.opentime
_SCHEMA = otio.schema

IMPORT_SUFFIXES = (".otio", ".otioz", ".otiod", ".fcpxml", ".xml", ".edl", ".aaf")
EXPORT_FORMATS = {
    ".otio": "OTIO",
    ".fcpxml": "FCPXML",
    ".xml": "FCP 7 XML",
    ".edl": "CMX 3600 EDL",
}


@dataclass
class TimelineOps:
    offset_seconds: float = 0.0
    new_start_tc: str = ""
    trim_start: str = ""
    trim_end: str = ""
    add_audio_path: Path | None = None
    add_audio_at: float = 0.0
    add_audio_track: str = "A1"
    remove_audio: bool = False
    remove_empty_tracks: bool = False
    close_gaps: bool = False
    track_prefix: str = ""
    relink_old: str = ""
    relink_new: str = ""
    srt_markers: Path | None = None


@dataclass
class TimelineImportOptions:
    input_path: Path
    output_path: Path
    fps: float = 30.0
    ops: TimelineOps = field(default_factory=TimelineOps)


@dataclass
class TimelineSummary:
    name: str
    start_tc: str
    duration: float
    fps: float
    video_tracks: int
    audio_tracks: int
    clips: int
    markers: int
    media: list[str] = field(default_factory=list)
    track_lines: list[str] = field(default_factory=list)

    def as_text(self) -> str:
        lines = [
            f"Timeline: {self.name}",
            f"Start timecode: {self.start_tc}",
            f"Duration: {self.duration:.3f}s",
            f"Tracks: {self.video_tracks} video, {self.audio_tracks} audio",
            f"Clips: {self.clips}   Markers: {self.markers}   Media: {len(self.media)}",
            "",
            *self.track_lines,
        ]
        if self.media:
            lines += ["", "Media references:"]
            lines += [f"  {url}" for url in self.media[:30]]
            if len(self.media) > 30:
                lines.append(f"  ... and {len(self.media) - 30} more")
        return "\n".join(lines)


@dataclass
class TimelineImportResult:
    output: Path
    summary: TimelineSummary
    notes: list[str] = field(default_factory=list)


def _normalize_track_names(timeline) -> None:
    """Give FCPXML/OTIO tracks readable V1/A1 names when they are numeric."""
    used = {
        track.name.strip()
        for track in timeline.tracks
        if track.name and not track.name.strip().isdigit()
    }
    video = 0
    audio = 0
    for track in timeline.tracks:
        name = (track.name or "").strip()
        if name and not name.isdigit():
            continue
        if _track_kind(track) == "audio":
            audio += 1
            candidate = f"A{audio}"
        else:
            video += 1
            candidate = f"V{video}"
        while candidate in used:
            if candidate.startswith("A"):
                audio += 1
                candidate = f"A{audio}"
            else:
                video += 1
                candidate = f"V{video}"
        track.name = candidate
        used.add(candidate)


def read_timeline(path: str | Path) -> otio.schema.Timeline:
    """Read an OTIO, FCPXML, FCP 7 XML, EDL, or AAF timeline."""
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(source)
    loaded = otio.adapters.read_from_file(str(source))
    timeline = None
    if isinstance(loaded, _SCHEMA.Timeline):
        timeline = loaded
    elif isinstance(loaded, _SCHEMA.SerializableCollection):
        for child in loaded:
            if isinstance(child, _SCHEMA.Timeline):
                timeline = child
                break
    elif isinstance(loaded, _SCHEMA.Track):
        timeline = _SCHEMA.Timeline(name=source.stem)
        timeline.tracks.append(loaded)
    elif isinstance(loaded, _SCHEMA.Clip):
        track = _SCHEMA.Track(name="V1", kind=_SCHEMA.TrackKind.Video)
        track.append(loaded)
        timeline = _SCHEMA.Timeline(name=source.stem)
        timeline.tracks.append(track)
    if timeline is None:
        raise TypeError(
            f"{source.name} did not contain a timeline (got {type(loaded).__name__})"
        )
    _normalize_track_names(timeline)
    return timeline


def _count_markers(item) -> int:
    count = len(getattr(item, "markers", []))
    if isinstance(item, otio.core.Composition):
        for child in item:
            count += _count_markers(child)
    return count


def _track_kind(track) -> str:
    kind = getattr(track, "kind", "")
    return "audio" if str(kind).lower().endswith("audio") else "video"


def summarize_timeline(timeline: otio.schema.Timeline) -> TimelineSummary:
    duration = timeline.duration()
    fps = duration.rate or 24.0
    start = timeline.global_start_time
    if start is None:
        start_tc = "00:00:00:00"
    else:
        start_tc = TimecodeRate.from_fps(fps).frames_to_timecode(
            round(start.rescaled_to(fps).value)
        )
    video_tracks = 0
    audio_tracks = 0
    clips = 0
    markers = 0
    media: list[str] = []
    track_lines: list[str] = []
    for track in timeline.tracks:
        kind = _track_kind(track)
        if kind == "audio":
            audio_tracks += 1
        else:
            video_tracks += 1
        track_clips = 0
        track_markers = _count_markers(track)
        for item in track:
            if isinstance(item, _SCHEMA.Clip):
                track_clips += 1
                reference = item.media_reference
                if isinstance(reference, _SCHEMA.ExternalReference):
                    url = reference.target_url
                    if url and url not in media:
                        media.append(url)
        clips += track_clips
        markers += track_markers
        track_lines.append(
            f"  {track.name or '(unnamed)':<20} {kind:<5} "
            f"{track_clips:>4} clips  {track_markers:>3} markers  "
            f"{track.duration().to_seconds():.2f}s"
        )
    return TimelineSummary(
        name=timeline.name or "(untitled)",
        start_tc=start_tc,
        duration=duration.to_seconds(),
        fps=fps,
        video_tracks=video_tracks,
        audio_tracks=audio_tracks,
        clips=clips,
        markers=markers,
        media=media,
        track_lines=track_lines,
    )


def _rebuild(track, items: list) -> None:
    track.clear()
    for item in items:
        track.append(item)


def _trim_track_start(track, seconds: float, fps: float) -> None:
    remaining = seconds_to_frames(seconds, fps)
    if remaining <= 0:
        return
    items = list(track)
    kept = []
    for item in items:
        if remaining <= 0:
            kept.append(item)
            continue
        duration = round(item.duration().rescaled_to(fps).value)
        if duration <= remaining:
            remaining -= duration
            continue
        trim = _OTIO.RationalTime(remaining, fps)
        if item.source_range is None:
            item.source_range = _OTIO.TimeRange(trim, item.duration() - trim)
            kept.append(item)
        else:
            source_range = item.source_range
            if source_range.duration > trim:
                item.source_range = _OTIO.TimeRange(
                    source_range.start_time + trim,
                    source_range.duration - trim,
                )
                kept.append(item)
        remaining = 0
    _rebuild(track, kept)


def _offset_timeline(timeline, seconds: float, fps: float) -> None:
    if abs(seconds) < 1e-6:
        return
    if seconds > 0:
        gap = _SCHEMA.Gap(
            source_range=_OTIO.TimeRange(
                _OTIO.RationalTime(0, fps),
                _OTIO.RationalTime(seconds_to_frames(seconds, fps), fps),
            )
        )
        for track in timeline.tracks:
            track.insert(0, gap.deepcopy())
    else:
        for track in timeline.tracks:
            _trim_track_start(track, -seconds, fps)


def _relink(timeline, old: str, new: str) -> int:
    old = str(Path(old).expanduser()).rstrip("/")
    new = str(Path(new).expanduser()).rstrip("/")
    if not old or not new:
        return 0
    changed = 0
    for clip in timeline.find_clips():
        reference = clip.media_reference
        if not isinstance(reference, _SCHEMA.ExternalReference):
            continue
        url = reference.target_url or ""
        if url.startswith("file:"):
            path = unquote(urlparse(url).path)
        else:
            path = url
        if path.startswith(old):
            updated = new + path[len(old) :]
            reference.target_url = file_uri(updated)
            changed += 1
    return changed


def _add_audio(ctx, timeline, options: TimelineImportOptions, fps: float) -> None:
    ops = options.ops
    if ops.add_audio_path is None:
        return
    source = Path(ops.add_audio_path)
    if not source.exists():
        raise FileNotFoundError(source)
    info = probe_media(source, cancel=ctx.cancel_event)
    frames = seconds_to_frames(info.duration, fps)
    clip = _SCHEMA.Clip(
        name=source.stem,
        media_reference=_SCHEMA.ExternalReference(
            target_url=file_uri(source),
            available_range=_OTIO.TimeRange(
                _OTIO.RationalTime(0, fps), _OTIO.RationalTime(frames, fps)
            ),
        ),
        source_range=_OTIO.TimeRange(
            _OTIO.RationalTime(0, fps), _OTIO.RationalTime(frames, fps)
        ),
    )
    track_name = ops.add_audio_track.strip() or "A1"
    existing = None
    for track in timeline.tracks:
        if track.name == track_name and _track_kind(track) == "audio":
            existing = track
            break
    start_frames = seconds_to_frames(max(0.0, ops.add_audio_at), fps)
    if existing is not None:
        cursor = round(existing.duration().rescaled_to(fps).value)
        if start_frames > cursor:
            existing.append(
                _SCHEMA.Gap(
                    source_range=_OTIO.TimeRange(
                        _OTIO.RationalTime(0, fps),
                        _OTIO.RationalTime(start_frames - cursor, fps),
                    )
                )
            )
        existing.append(clip)
        ctx.log(f"Appended {source.name} to audio track {track_name}")
        return
    track = _SCHEMA.Track(name=track_name, kind=_SCHEMA.TrackKind.Audio)
    if start_frames > 0:
        track.append(
            _SCHEMA.Gap(
                source_range=_OTIO.TimeRange(
                    _OTIO.RationalTime(0, fps),
                    _OTIO.RationalTime(start_frames, fps),
                )
            )
        )
    track.append(clip)
    last_audio = -1
    for index, candidate in enumerate(timeline.tracks):
        if _track_kind(candidate) == "audio":
            last_audio = index
    if last_audio >= 0:
        timeline.tracks.insert(last_audio + 1, track)
    else:
        timeline.tracks.append(track)
    ctx.log(f"Added audio track {track_name} with {source.name}")


def _parse_srt(path: Path) -> list[tuple[float, str]]:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    cues: list[tuple[float, str]] = []
    pattern = re.compile(
        r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*"
        r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*\n(.*?)(?=\n\s*\n|\Z)",
        re.DOTALL,
    )
    for match in pattern.finditer(text):
        hh, mm, ss, ms = map(int, match.groups()[:4])
        start = hh * 3600 + mm * 60 + ss + ms / 1000.0
        body = " ".join(match.group(9).strip().splitlines())
        cues.append((start, body))
    return cues


def _add_srt_markers(ctx, timeline, srt_path: Path, fps: float) -> int:
    cues = _parse_srt(srt_path)
    if not cues:
        raise ValueError(f"no cues found in {srt_path.name}")
    target = None
    for track in timeline.tracks:
        if _track_kind(track) == "video" and len(track):
            target = track
            break
    if target is None:
        raise ValueError("the timeline has no video track to attach markers to")
    clips = []
    cursor = 0.0
    for item in target:
        duration = item.duration().to_seconds()
        if isinstance(item, _SCHEMA.Clip):
            media_start = (
                item.source_range.start_time.to_seconds()
                if item.source_range is not None
                else 0.0
            )
            clips.append((cursor, cursor + duration, item, media_start))
        cursor += duration
    if not clips:
        raise ValueError("the timeline has no clips to attach markers to")
    added = 0
    for start, label in cues:
        nearest = min(
            clips,
            key=lambda entry: (
                0.0
                if entry[0] <= start < entry[1]
                else min(abs(start - entry[0]), abs(start - entry[1]))
            ),
        )
        clip_start, clip_end, item, media_start = nearest
        relative = min(max(start - clip_start, 0.0), max(0.0, clip_end - clip_start))
        marker_time = media_start + relative
        item.markers.append(
            _SCHEMA.Marker(
                name=label[:80] or "Subtitle",
                marked_range=_OTIO.TimeRange(
                    _OTIO.RationalTime(marker_time * fps, fps),
                    _OTIO.RationalTime(1, fps),
                ),
                color=_SCHEMA.MarkerColor.YELLOW,
            )
        )
        added += 1
    ctx.log(f"Added {added} subtitle markers from {srt_path.name}")
    return added


def apply_operations(ctx, timeline, options: TimelineImportOptions) -> list[str]:
    ops = options.ops
    fps = float(timeline.duration().rate or options.fps)
    notes: list[str] = []

    trim_start = parse_time_value(ops.trim_start) if ops.trim_start.strip() else None
    trim_end = parse_time_value(ops.trim_end) if ops.trim_end.strip() else None
    if trim_start is not None or trim_end is not None:
        start = trim_start or 0.0
        end = trim_end if trim_end is not None else timeline.duration().to_seconds()
        if end <= start:
            raise ValueError("trim end must be greater than trim start")
        trim_range = _OTIO.TimeRange(
            _OTIO.RationalTime(seconds_to_frames(start, fps), fps),
            _OTIO.RationalTime(seconds_to_frames(end - start, fps), fps),
        )
        trimmed = otio.algorithms.timeline_trimmed_to_range(timeline, trim_range)
        timeline.tracks.clear()
        for track in trimmed.tracks:
            timeline.tracks.append(track.deepcopy())
        notes.append(f"Trimmed to {start:.3f}s - {end:.3f}s")
        ctx.log(notes[-1])

    if abs(ops.offset_seconds) > 1e-6:
        _offset_timeline(timeline, ops.offset_seconds, fps)
        notes.append(f"Shifted content by {ops.offset_seconds:+.3f}s")
        ctx.log(notes[-1])

    if ops.new_start_tc.strip():
        rate = TimecodeRate.from_fps(fps)
        frames = rate.timecode_to_frames(ops.new_start_tc.strip())
        timeline.global_start_time = _OTIO.RationalTime(frames, fps)
        notes.append(f"Start timecode set to {ops.new_start_tc.strip()}")
        ctx.log(notes[-1])

    if ops.relink_old.strip() and ops.relink_new.strip():
        changed = _relink(timeline, ops.relink_old, ops.relink_new)
        notes.append(f"Relinked {changed} media reference(s)")
        ctx.log(notes[-1])

    _add_audio(ctx, timeline, options, fps)

    if ops.srt_markers is not None:
        _add_srt_markers(ctx, timeline, Path(ops.srt_markers), fps)
        notes.append(f"Subtitle markers from {Path(ops.srt_markers).name}")

    if ops.remove_audio:
        removed = 0
        for index in range(len(timeline.tracks) - 1, -1, -1):
            if _track_kind(timeline.tracks[index]) == "audio":
                del timeline.tracks[index]
                removed += 1
        notes.append(f"Removed {removed} audio track(s)")
        ctx.log(notes[-1])

    if ops.remove_empty_tracks:
        removed = 0
        for index in range(len(timeline.tracks) - 1, -1, -1):
            track = timeline.tracks[index]
            if not any(isinstance(item, _SCHEMA.Clip) for item in track):
                del timeline.tracks[index]
                removed += 1
        notes.append(f"Removed {removed} empty track(s)")
        ctx.log(notes[-1])

    if ops.close_gaps:
        closed = 0
        for track in timeline.tracks:
            items = []
            for item in track:
                if isinstance(item, _SCHEMA.Gap):
                    closed += 1
                else:
                    items.append(item)
            _rebuild(track, items)
        notes.append(f"Closed {closed} gap(s)")
        ctx.log(notes[-1])

    if ops.track_prefix.strip():
        prefix = ops.track_prefix.strip()
        for track in timeline.tracks:
            if not track.name.startswith(prefix):
                track.name = f"{prefix}{track.name}"
        notes.append(f"Prefixed track names with {prefix!r}")
        ctx.log(notes[-1])

    return notes


def _adapter_for(path: Path) -> str | None:
    suffix = path.suffix.lower()
    return {
        ".otio": "otio_json",
        ".fcpxml": "fcpx_xml",
        ".xml": "fcp_xml",
        ".edl": "cmx_3600",
    }.get(suffix)


def run_timeline_import(ctx, options: TimelineImportOptions) -> TimelineImportResult:
    ctx.log(f"Reading {options.input_path} ...")
    timeline = read_timeline(options.input_path)
    ctx.progress(15, "Inspecting timeline")
    summary = summarize_timeline(timeline)
    ctx.log(summary.as_text())
    ctx.check_cancelled()

    ctx.progress(35, "Applying timeline operations")
    notes = apply_operations(ctx, timeline, options)

    output = Path(options.output_path).expanduser()
    adapter = _adapter_for(output)
    if adapter is None:
        raise ValueError(
            "use an export extension Resolve can import: "
            + ", ".join(EXPORT_FORMATS)
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    ctx.progress(80, f"Writing {EXPORT_FORMATS[output.suffix.lower()]}")
    try:
        otio.adapters.write_to_file(timeline, str(output), adapter_name=adapter)
    except Exception as exc:
        raise RuntimeError(
            f"could not export {EXPORT_FORMATS[output.suffix.lower()]}: {exc}. "
            "Try OTIO or FCPXML, which keep multi-track timelines."
        ) from exc
    ctx.progress(100, "Timeline exported")
    ctx.log(f"Wrote {output}")
    return TimelineImportResult(output=output, summary=summary, notes=notes)
