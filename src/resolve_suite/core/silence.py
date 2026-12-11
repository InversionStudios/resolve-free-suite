"""Smart silence and filler cutting by wrapping the auto-editor CLI."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .ffmpeg import CommandError, find_tool, run_command


@dataclass
class SilenceOptions:
    input_path: Path
    output_path: Path
    threshold_db: float = -30.0
    margin: float = 0.2
    min_cut: float = 0.2
    min_clip: float = 0.1


def auto_editor_path() -> str | None:
    return find_tool("auto-editor")


def run_silence_cut(ctx, options: SilenceOptions) -> Path:
    executable = auto_editor_path()
    if not executable:
        raise RuntimeError(
            "auto-editor was not found. Reinstall the project dependencies with uv sync."
        )
    if not options.input_path.exists():
        raise FileNotFoundError(options.input_path)
    if not -80.0 <= options.threshold_db <= 0.0:
        raise ValueError("threshold must be between -80 dB and 0 dB")

    output = Path(options.output_path).expanduser()
    if output.suffix.lower() != ".fcpxml":
        output = output.with_suffix(".fcpxml")
    output.parent.mkdir(parents=True, exist_ok=True)

    edit = f"audio:threshold={options.threshold_db:g}dB"
    command = [
        executable,
        str(options.input_path),
        "--edit",
        edit,
        "--margin",
        f"{max(0.0, options.margin):g}s",
        "--smooth",
        f"{max(0.0, options.min_cut):g}s,{max(0.0, options.min_clip):g}s",
        "--export",
        "final-cut-pro",
        "-o",
        str(output),
    ]
    ctx.log("auto-editor " + " ".join(command[1:]))
    ctx.progress(10, "Analysing audio")
    try:
        run_command(command, log=ctx.log, cancel=ctx.cancel_event)
    except CommandError as exc:
        raise RuntimeError(f"auto-editor failed: {exc.tail or exc}") from exc
    ctx.progress(100, "Silence cut written")
    if not output.exists():
        raise RuntimeError("auto-editor finished but no FCPXML was written")
    ctx.log(f"Wrote {output}")
    return output
