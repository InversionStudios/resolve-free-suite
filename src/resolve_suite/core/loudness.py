"""Two-pass EBU R128 loudness normalisation with ffmpeg loudnorm."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .ffmpeg import probe_media, require_ffmpeg, run_command, run_ffmpeg

PRESETS: dict[str, float] = {
    "YouTube / Web (-14 LUFS)": -14.0,
    "Podcast (-16 LUFS)": -16.0,
    "Broadcast (-23 LUFS)": -23.0,
}


@dataclass
class LoudnessOptions:
    inputs: list[Path]
    output_dir: Path
    target_lufs: float = -14.0
    true_peak: float = -1.5
    lra: float = 11.0
    output_format: str = "match"  # match | wav | m4a | mov


@dataclass
class LoudnessResult:
    outputs: list[Path] = field(default_factory=list)
    measured: list[float] = field(default_factory=list)


_JSON_RE = re.compile(r"\{[^{}]*\}", re.DOTALL)


def _parse_measurement(lines: list[str]) -> dict:
    text = "\n".join(lines)
    matches = _JSON_RE.findall(text)
    for chunk in reversed(matches):
        try:
            data = json.loads(chunk)
        except json.JSONDecodeError:
            continue
        if "input_i" in data:
            return data
    raise RuntimeError(
        "could not read loudnorm measurements from ffmpeg output:\n"
        + "\n".join(lines[-20:])
    )


def _output_plan(source: Path, has_video: bool, output_format: str, output_dir: Path):
    if output_format == "match":
        if has_video:
            return output_dir / f"{source.stem}_norm.mov", "mov"
        return output_dir / f"{source.stem}_norm.wav", "wav"
    if output_format == "mov":
        return output_dir / f"{source.stem}_norm.mov", "mov"
    if output_format == "m4a":
        return output_dir / f"{source.stem}_norm.m4a", "m4a"
    return output_dir / f"{source.stem}_norm.wav", "wav"


def run_loudness(ctx, options: LoudnessOptions) -> LoudnessResult:
    if not options.inputs:
        raise ValueError("add at least one input file")
    ffmpeg = require_ffmpeg()
    output_dir = Path(options.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    result = LoudnessResult()
    total = len(options.inputs)

    for index, source in enumerate(options.inputs):
        ctx.check_cancelled()
        if not source.exists():
            ctx.log(f"warning: skipping missing file {source}")
            continue
        info = probe_media(source, cancel=ctx.cancel_event)
        destination, kind = _output_plan(
            source, info.has_video, options.output_format, output_dir
        )
        base = index / total * 100.0
        span = 100.0 / total

        ctx.log(f"[{index + 1}/{total}] Measuring {source.name} ...")
        analysis = [
            "-hide_banner",
            "-nostats",
            "-i",
            str(source),
            "-vn",
            "-af",
            (
                f"loudnorm=I={options.target_lufs:g}:TP={options.true_peak:g}:"
                f"LRA={options.lra:g}:print_format=json"
            ),
            "-f",
            "null",
            "-",
        ]
        measured_lines = run_command(
            [ffmpeg, *analysis],
            log=ctx.log,
            cancel=ctx.cancel_event,
            capture=True,
        ).lines
        data = _parse_measurement(measured_lines)
        measured_i = data.get("input_i")
        ctx.log(
            f"measured I={data.get('input_i')} LUFS TP={data.get('input_tp')} dBTP "
            f"LRA={data.get('input_lra')} LU"
        )
        ctx.progress(int(base + span * 0.4), f"Measured {source.name}")

        filter_text = (
            f"loudnorm=I={options.target_lufs:g}:TP={options.true_peak:g}:"
            f"LRA={options.lra:g}:measured_I={data.get('input_i')}:"
            f"measured_TP={data.get('input_tp')}:"
            f"measured_LRA={data.get('input_lra')}:"
            f"measured_thresh={data.get('input_thresh')}:"
            f"offset={data.get('target_offset')}:linear=true:print_format=summary"
        )
        args = ["-i", str(source)]
        if kind == "mov" and info.has_video:
            args += [
                "-map",
                "0:v?",
                "-map",
                "0:a:0",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "320k",
            ]
        elif kind == "m4a":
            args += ["-vn", "-c:a", "aac", "-b:a", "256k"]
        else:
            args += ["-vn", "-c:a", "pcm_s24le"]

        def progress(
            percent: int, _message: str, base=base, span=span, source=source
        ) -> None:
            ctx.progress(
                int(min(99, base + span * (0.4 + 0.6 * percent / 100.0))),
                f"Normalising {source.name}",
            )

        ctx.log(f"Normalising to {options.target_lufs:g} LUFS -> {destination.name}")
        run_ffmpeg(
            [*args, "-ar", "48000", "-af", filter_text, str(destination)],
            log=ctx.log,
            cancel=ctx.cancel_event,
            duration=info.duration or None,
            progress=progress,
            label=source.name,
        )
        result.outputs.append(destination)
        try:
            result.measured.append(float(measured_i))
        except (TypeError, ValueError):
            pass
        ctx.log(f"Wrote {destination}")

    ctx.progress(100, "Loudness normalisation done")
    return result
