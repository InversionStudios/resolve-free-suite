"""Batch multi-track timeline assembly and Apple Silicon proxy transcoding."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .exports import ClipSpec, MarkerSpec, TrackSpec, build_timeline, write_otio
from .ffmpeg import VIDEO_EXTENSIONS, list_media, probe_media, run_ffmpeg

TRACK_COLORS = ("BLUE", "GREEN", "YELLOW", "PURPLE", "CYAN", "ORANGE", "PINK", "RED")


@dataclass
class AssemblyOptions:
    folder: Path
    output_path: Path
    sort_by: str = "creation"
    track_count: int = 2
    fps: float = 30.0
    start_tc: str = "01:00:00:00"


@dataclass
class AssemblyResult:
    output: Path
    clip_count: int = 0
    track_count: int = 0
    duration: float = 0.0


@dataclass
class ProxyOptions:
    folder: Path
    codec: str = "prores"
    resolution: str = "source"


@dataclass
class ProxyResult:
    output_dir: Path
    files: list[Path] = field(default_factory=list)
    skipped: int = 0


def run_assembly(ctx, options: AssemblyOptions) -> AssemblyResult:
    folder = Path(options.folder)
    if not folder.is_dir():
        raise NotADirectoryError(folder)
    clips = list_media(folder, VIDEO_EXTENSIONS)
    if not clips:
        raise FileNotFoundError(f"no video clips found in {folder}")

    ctx.log(f"Scanning {len(clips)} clips in {folder} ...")
    infos = []
    for index, clip in enumerate(clips, start=1):
        ctx.check_cancelled()
        info = probe_media(clip, cancel=ctx.cancel_event)
        if info.has_video and info.duration > 0:
            infos.append(info)
        else:
            ctx.log(f"skipping {clip.name}: no video stream")
        ctx.progress(int(index / len(clips) * 60), f"Probed {clip.name}")
    if not infos:
        raise RuntimeError("no usable video clips were found")

    if options.sort_by == "filename":
        infos.sort(key=lambda info: info.name.lower())
    else:
        infos.sort(key=lambda info: (info.creation_time, info.name.lower()))
    ctx.log(
        "Order: "
        + ", ".join(info.name for info in infos[:6])
        + (" ..." if len(infos) > 6 else "")
    )

    track_count = max(1, min(int(options.track_count), len(infos)))
    buckets: list[list] = [[] for _ in range(track_count)]
    for index, info in enumerate(infos):
        buckets[index % track_count].append(info)

    track_specs = []
    duration = 0.0
    for track_index, bucket in enumerate(buckets):
        items = []
        cursor = 0.0
        for info in bucket:
            items.append(
                ClipSpec(
                    name=info.name,
                    path=info.path,
                    duration=info.duration,
                    markers=[
                        MarkerSpec(
                            name=info.name,
                            time=0.0,
                            color=TRACK_COLORS[track_index % len(TRACK_COLORS)],
                        )
                    ],
                )
            )
            cursor += info.duration
        duration = max(duration, cursor)
        track_specs.append(TrackSpec(f"V{track_index + 1}", "video", items))

    timeline = build_timeline(
        f"{folder.name} Assembly", track_specs, options.fps, options.start_tc
    )
    destination = write_otio(options.output_path, timeline)
    ctx.progress(100, "Timeline assembled")
    ctx.log(
        f"Wrote {destination}: {len(infos)} clips on {track_count} tracks, "
        f"{duration:.1f}s"
    )
    return AssemblyResult(
        output=destination,
        clip_count=len(infos),
        track_count=track_count,
        duration=duration,
    )


def _proxy_args(codec: str, resolution: str) -> list[str]:
    args: list[str] = []
    scale = None
    if resolution == "1080":
        scale = "scale=-2:1080"
    elif resolution == "720":
        scale = "scale=-2:720"
    if scale:
        args += ["-vf", scale]
    if codec == "h264":
        args += [
            "-c:v",
            "h264_videotoolbox",
            "-b:v",
            "12M",
            "-allow_sw",
            "1",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
        ]
    else:
        args += [
            "-c:v",
            "prores_ks",
            "-profile:v",
            "0",
            "-pix_fmt",
            "yuv422p10le",
            "-vendor",
            "apl0",
            "-c:a",
            "pcm_s16le",
        ]
    return args


def run_proxies(ctx, options: ProxyOptions) -> ProxyResult:
    folder = Path(options.folder)
    if not folder.is_dir():
        raise NotADirectoryError(folder)
    clips = list_media(folder, VIDEO_EXTENSIONS)
    if not clips:
        raise FileNotFoundError(f"no video clips found in {folder}")
    output_dir = folder / "Proxies"
    output_dir.mkdir(parents=True, exist_ok=True)
    result = ProxyResult(output_dir=output_dir)
    ctx.log(
        f"Transcoding {len(clips)} clips to "
        f"{'ProRes Proxy' if options.codec == 'prores' else 'H.264 VideoToolbox'} "
        f"in {output_dir}"
    )

    durations = []
    for clip in clips:
        ctx.check_cancelled()
        try:
            durations.append(probe_media(clip, cancel=ctx.cancel_event).duration)
        except Exception as exc:  # noqa: BLE001 - keep the batch going
            ctx.log(f"warning: could not probe {clip.name}: {exc}")
            durations.append(0.0)

    total = sum(durations) or float(len(clips))
    finished = 0.0
    for index, (clip, duration) in enumerate(zip(clips, durations)):
        ctx.check_cancelled()
        target = output_dir / f"{clip.stem}_proxy.mov"
        counter = 1
        while target.exists() and counter < 1000:
            target = output_dir / f"{clip.stem}_proxy_{counter}.mov"
            counter += 1
        base = finished

        def progress(
            percent: int, _message: str, base=base, duration=duration, index=index
        ) -> None:
            overall = (base + duration * percent / 100.0) / total * 100.0
            ctx.progress(int(min(99, overall)), f"Proxy {index + 1}/{len(clips)}")

        ctx.log(f"[{index + 1}/{len(clips)}] {clip.name} -> {target.name}")
        run_ffmpeg(
            ["-i", str(clip), *_proxy_args(options.codec, options.resolution), str(target)],
            log=ctx.log,
            cancel=ctx.cancel_event,
            duration=duration or None,
            progress=progress,
            label=clip.name,
        )
        result.files.append(target)
        finished += duration or 1.0

    ctx.progress(100, "Proxies done")
    ctx.log(f"Wrote {len(result.files)} proxy files to {output_dir}")
    return result
