"""Beat-synced marker and auto-montage generation on top of davinci_auto_marker."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

from .exports import (
    ClipSpec,
    GapSpec,
    MarkerSpec,
    TrackSpec,
    build_timeline,
    format_seconds,
    validate_start_timecode,
    write_otio,
)
from .ffmpeg import VIDEO_EXTENSIONS, list_media, probe_media


@dataclass
class BeatSyncOptions:
    audio_path: Path
    output_path: Path
    fps: float = 30.0
    start_tc: str = "01:00:00:00"
    mode: str = "fixed"
    division: int = 2
    bpm: float | None = None
    half_time: bool = False
    double_time: bool = False
    trim_in: float = 0.0
    trim_out: float | None = None
    offset_ms: float = 0.0
    stems: bool = False
    video_placeholders: bool = False
    export_format: str = "edl"
    broll_folder: Path | None = None


@dataclass
class BeatSyncResult:
    output: Path
    tempo: float
    effective_bpm: float
    marker_count: int
    grid_beats: int
    sections: dict[str, int]
    duration: float
    suggested_half_time: bool = False
    broll_segments: int = 0
    broll_clips: int = 0
    formats: list[str] = field(default_factory=list)

    def summary(self) -> str:
        parts = [
            (
                f"Detected tempo {self.tempo:.2f} BPM "
                f"(effective {self.effective_bpm:.2f})"
            ),
            f"{self.marker_count} markers from {self.grid_beats} grid beats",
            "sections: "
            + ", ".join(f"{name} {count}" for name, count in self.sections.items()),
            f"duration {format_seconds(self.duration)}",
        ]
        if self.suggested_half_time:
            parts.append("tip: half-time may fit this track better")
        if self.broll_segments:
            parts.append(
                f"b-roll montage: {self.broll_segments} cuts, {self.broll_clips} clips"
            )
        return " | ".join(parts)


def _require_module():
    from davinci_auto_marker.detection import analyse
    from davinci_auto_marker.export import export_timeline
    from davinci_auto_marker.markers import build_markers
    from davinci_auto_marker.timecode import normalize_fps

    return analyse, export_timeline, build_markers, normalize_fps


def run_beat_sync(ctx, options: BeatSyncOptions) -> BeatSyncResult:
    analyse, export_timeline, build_markers, normalize_fps = _require_module()
    ctx.check_cancelled()
    fps = normalize_fps(options.fps)
    validate_start_timecode(options.start_tc, fps)
    if options.half_time and options.double_time:
        raise ValueError("half-time and double-time are mutually exclusive")
    if not options.audio_path.exists():
        raise FileNotFoundError(options.audio_path)

    ctx.log(f"Analysing {options.audio_path.name} at {fps:g} fps ...")
    ctx.log(
        f"mode={options.mode} division={options.division} "
        f"bpm={options.bpm or 'auto'} offset={options.offset_ms:+.0f}ms "
        f"stems={'yes' if options.stems else 'no'}"
    )
    ctx.progress(5, "Loading audio and tracking beats")
    analysis = analyse(
        options.audio_path,
        division=options.division,
        mode=options.mode,
        bpm_override=options.bpm,
        half_time=options.half_time,
        double_time=options.double_time,
        start=options.trim_in,
        end=options.trim_out,
        offset_ms=options.offset_ms,
        stems=options.stems,
    )
    ctx.check_cancelled()
    ctx.progress(70, "Classifying sections and building markers")
    markers = build_markers(analysis)

    result = BeatSyncResult(
        output=options.output_path,
        tempo=analysis.tempo,
        effective_bpm=analysis.effective_bpm,
        marker_count=len(markers),
        grid_beats=analysis.grid_beat_count,
        sections=dict(analysis.section_counts),
        duration=analysis.duration,
        suggested_half_time=analysis.suggested_half_time,
        formats=[options.export_format],
    )
    ctx.log(result.summary())

    if not markers:
        ctx.log("warning: no beats detected in the requested range")

    if options.broll_folder is not None:
        segments, clips = _build_broll_timeline(ctx, analysis, markers, options, fps)
        result.broll_segments = segments
        result.broll_clips = clips
        result.output = options.output_path.with_suffix(".otio")
        result.formats = ["otio"]
        ctx.progress(100, "B-roll montage written")
        return result

    ctx.progress(85, f"Writing {options.export_format.upper()}")
    written = export_timeline(
        options.export_format,
        options.output_path,
        analysis,
        markers,
        fps,
        start_tc=options.start_tc,
        video_placeholders=options.video_placeholders,
    )
    result.output = written
    ctx.progress(100, "Timeline written")
    ctx.log(f"Wrote {written}")
    return result


def _cut_times(markers, duration: float) -> list[float]:
    cuts = [0.0]
    for marker in markers:
        time = min(max(0.0, marker.time), duration)
        if time > cuts[-1] + 1e-6:
            cuts.append(time)
    if duration > cuts[-1] + 1e-6:
        cuts.append(duration)
    return cuts


def _build_broll_timeline(ctx, analysis, markers, options: BeatSyncOptions, fps: float):
    folder = Path(options.broll_folder) if options.broll_folder else None
    if folder is None or not folder.is_dir():
        raise NotADirectoryError(f"b-roll folder not found: {folder}")
    clips = list_media(folder, VIDEO_EXTENSIONS)
    if not clips:
        raise FileNotFoundError(f"no video clips found in {folder}")

    ctx.log(f"Probing {len(clips)} b-roll clips ...")
    sources = []
    for index, clip in enumerate(clips, start=1):
        ctx.check_cancelled()
        info = probe_media(clip, cancel=ctx.cancel_event)
        if info.has_video and info.duration > 0:
            sources.append((clip, info.duration))
        else:
            ctx.log(f"skipping {clip.name}: no usable video stream")
        ctx.progress(5 + int(index / len(clips) * 45), f"Probed {clip.name}")
    if not sources:
        raise RuntimeError("none of the b-roll clips have a usable video stream")

    cuts = _cut_times(markers, analysis.duration)
    video_items: list[ClipSpec | GapSpec] = []
    source_index = 0
    source_offset = 0.0
    clip_number = 0
    for start, end in pairwise(cuts):
        remaining = end - start
        if remaining <= 1e-6:
            continue
        while remaining > 1e-6:
            path, source_duration = sources[source_index % len(sources)]
            available = source_duration - source_offset
            if available <= 1e-6:
                source_index += 1
                source_offset = 0.0
                continue
            take = min(available, remaining)
            clip_number += 1
            video_items.append(
                ClipSpec(
                    name=f"{path.stem} #{clip_number}",
                    path=path,
                    source_start=source_offset,
                    duration=take,
                )
            )
            source_offset += take
            remaining -= take
            if source_offset >= source_duration - 1e-6:
                source_index += 1
                source_offset = 0.0

    audio_markers = [
        MarkerSpec(
            name=marker.name,
            time=analysis.slice_start + marker.time,
            color=marker.color,
            note=marker.section,
        )
        for marker in markers
    ]
    audio_clip = ClipSpec(
        name=analysis.audio_path.stem,
        path=analysis.audio_path,
        source_start=analysis.slice_start,
        duration=analysis.duration,
        markers=audio_markers,
    )
    timeline = build_timeline(
        f"{analysis.audio_path.stem} B-Roll Montage",
        [
            TrackSpec("V1", "video", video_items),
            TrackSpec("A1", "audio", [audio_clip]),
        ],
        fps,
        options.start_tc,
    )
    destination = write_otio(options.output_path, timeline)
    ctx.log(
        f"Built b-roll montage with {len(video_items)} clips across "
        f"{len(cuts) - 1} cuts -> {destination}"
    )
    return len(cuts) - 1, len(video_items)
