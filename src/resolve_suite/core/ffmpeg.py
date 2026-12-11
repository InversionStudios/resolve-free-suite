"""ffmpeg / ffprobe discovery, media probing, and cancellable subprocess runs."""

from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import sys
import threading
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC
from pathlib import Path

HOMEBREW_BINS = ("/opt/homebrew/bin", "/usr/local/bin")

VIDEO_EXTENSIONS = {
    ".mov",
    ".mp4",
    ".m4v",
    ".mkv",
    ".avi",
    ".webm",
    ".mxf",
    ".mpg",
    ".mpeg",
    ".wmv",
    ".flv",
    ".ts",
}
AUDIO_EXTENSIONS = {
    ".wav",
    ".mp3",
    ".m4a",
    ".aac",
    ".flac",
    ".aiff",
    ".aif",
    ".ogg",
    ".opus",
    ".wma",
}
MEDIA_EXTENSIONS = VIDEO_EXTENSIONS | AUDIO_EXTENSIONS


class CommandError(RuntimeError):
    """A subprocess exited with a non-zero status."""

    def __init__(self, command: Sequence[str], returncode: int, tail: str = ""):
        self.command = list(command)
        self.returncode = returncode
        self.tail = tail
        message = f"command failed ({returncode}): {' '.join(self.command)}"
        if tail:
            message += f"\n{tail}"
        super().__init__(message)


class CancelledError(RuntimeError):
    """Raised when the user aborts a running job."""


def _bundle_bin(name: str) -> Path | None:
    base = getattr(sys, "_MEIPASS", None)
    if not base:
        return None
    candidate = Path(base) / "bin" / name
    return candidate if candidate.exists() else None


def find_tool(name: str) -> str | None:
    """Locate a CLI tool in PATH, Homebrew prefixes, or the app bundle."""
    bundled = _bundle_bin(name)
    if bundled is not None:
        return str(bundled)
    found = shutil.which(name)
    if found:
        return found
    exe_dir = Path(sys.executable).resolve().parent
    for folder in (exe_dir, exe_dir / "bin", *map(Path, HOMEBREW_BINS)):
        candidate = folder / name
        if candidate.exists() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


def ffmpeg_path() -> str | None:
    return find_tool("ffmpeg")


def ffprobe_path() -> str | None:
    return find_tool("ffprobe")


def require_ffmpeg() -> str:
    path = ffmpeg_path()
    if not path:
        raise RuntimeError(
            "ffmpeg was not found. Install it with Homebrew: brew install ffmpeg"
        )
    return path


def require_ffprobe() -> str:
    path = ffprobe_path()
    if not path:
        raise RuntimeError(
            "ffprobe was not found. Install it with Homebrew: brew install ffmpeg"
        )
    return path


def tool_status() -> dict[str, str | None]:
    return {"ffmpeg": ffmpeg_path(), "ffprobe": ffprobe_path()}


@dataclass
class CommandResult:
    command: list[str]
    returncode: int
    lines: list[str] = field(default_factory=list)

    @property
    def output(self) -> str:
        return "\n".join(self.lines)


def _pump(stream, sink: queue.Queue[str | None]) -> None:
    try:
        for line in iter(stream.readline, ""):
            sink.put(line)
    finally:
        sink.put(None)


def run_command(
    command: Sequence[str],
    *,
    log: Callable[[str], None] | None = None,
    cancel: threading.Event | None = None,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    capture: bool = False,
    check: bool = True,
) -> CommandResult:
    """Run a command while streaming output, honouring a cancel event.

    With ``capture`` the output is collected and returned instead of being
    echoed. Cancellation terminates the child process and raises
    :class:`CancelledError`.
    """
    argv = [str(part) for part in command]
    if cancel is not None and cancel.is_set():
        raise CancelledError()

    if capture:
        process = subprocess.Popen(
            argv,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            cwd=str(cwd) if cwd else None,
            env=env,
        )
        lines: list[str] = []
        assert process.stdout is not None
        for line in process.stdout:
            line = line.rstrip("\n")
            lines.append(line)
            if log:
                log(line)
            if cancel is not None and cancel.is_set():
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                raise CancelledError()
        returncode = process.wait()
        if cancel is not None and cancel.is_set():
            raise CancelledError()
        if check and returncode != 0:
            tail = "\n".join(lines[-25:])
            raise CommandError(argv, returncode, tail)
        return CommandResult(argv, returncode, lines)

    process = subprocess.Popen(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        cwd=str(cwd) if cwd else None,
        env=env,
    )
    assert process.stdout is not None
    sink: queue.Queue[str | None] = queue.Queue()
    reader = threading.Thread(
        target=_pump, args=(process.stdout, sink), daemon=True
    )
    reader.start()

    lines = []
    while True:
        try:
            line = sink.get(timeout=0.1)
        except queue.Empty:
            line = ""
        if line is None:
            break
        if line:
            text = line.rstrip("\n")
            lines.append(text)
            if log:
                log(text)
        if cancel is not None and cancel.is_set():
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            raise CancelledError()

    returncode = process.wait()
    if cancel is not None and cancel.is_set():
        raise CancelledError()
    if check and returncode != 0:
        tail = "\n".join(lines[-25:])
        raise CommandError(argv, returncode, tail)
    return CommandResult(argv, returncode, lines)


def _parse_time_value(value: str) -> float | None:
    value = value.strip()
    if not value:
        return None
    try:
        if ":" in value:
            hours, minutes, seconds = value.split(":")
            return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
        return float(value)
    except ValueError:
        return None


def run_ffmpeg(
    args: Sequence[str],
    *,
    log: Callable[[str], None] | None = None,
    cancel: threading.Event | None = None,
    duration: float | None = None,
    progress: Callable[[int, str], None] | None = None,
    label: str = "ffmpeg",
) -> CommandResult:
    """Run ffmpeg with machine-readable progress on stdout."""
    executable = require_ffmpeg()
    command = [
        executable,
        "-hide_banner",
        "-nostats",
        "-progress",
        "pipe:1",
        "-y",
        *[str(part) for part in args],
    ]

    def handle(line: str) -> None:
        key, _, value = line.partition("=")
        if key == "out_time" and duration and duration > 0:
            seconds = _parse_time_value(value)
            if seconds is not None and progress:
                percent = int(min(99.0, max(0.0, seconds / duration * 100.0)))
                progress(percent, f"{label}: {seconds:.1f}s / {duration:.1f}s")
            return
        if key in {"progress", "frame", "fps", "bitrate", "total_size", "speed", "out_time_us", "out_time_ms", "dup_frames", "drop_frames"}:
            return
        if value and log:
            log(f"{label}: {line}")

    result = run_command(
        command, log=handle, cancel=cancel, capture=False, check=True
    )
    if progress:
        progress(100, f"{label}: done")
    return result


@dataclass
class MediaInfo:
    path: Path
    duration: float
    width: int
    height: int
    fps: float
    video_codec: str
    audio_codec: str
    has_video: bool
    has_audio: bool
    creation_time: float
    sample_rate: int = 0
    channels: int = 0

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def aspect(self) -> float:
        return self.width / self.height if self.height else 0.0


def _fraction_to_float(value: str | None) -> float:
    if not value or value in {"0/0", "N/A"}:
        return 0.0
    if "/" in value:
        numerator, denominator = value.split("/", 1)
        try:
            num = float(numerator)
            den = float(denominator)
        except ValueError:
            return 0.0
        return num / den if den else 0.0
    try:
        return float(value)
    except ValueError:
        return 0.0


def probe_media(path: str | Path, *, cancel: threading.Event | None = None) -> MediaInfo:
    """Return duration, dimensions, frame rate and codecs for a media file."""
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(source)
    executable = require_ffprobe()
    result = run_command(
        [
            executable,
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(source),
        ],
        cancel=cancel,
        capture=True,
        check=True,
    )
    try:
        data = json.loads(result.output)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"ffprobe did not return JSON for {source}: {exc}") from exc

    streams = data.get("streams", [])
    container = data.get("format", {})
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)

    duration = 0.0
    try:
        duration = float(container.get("duration", 0.0) or 0.0)
    except (TypeError, ValueError):
        duration = 0.0
    if duration <= 0:
        for stream in streams:
            try:
                duration = max(duration, float(stream.get("duration", 0.0) or 0.0))
            except (TypeError, ValueError):
                pass

    fps = 0.0
    if video:
        fps = _fraction_to_float(video.get("avg_frame_rate"))
        if fps <= 0:
            fps = _fraction_to_float(video.get("r_frame_rate"))

    tags = {}
    tags.update(container.get("tags") or {})
    if video:
        tags.update(video.get("tags") or {})
    creation = 0.0
    raw_creation = tags.get("creation_time")
    if raw_creation:
        from datetime import datetime

        text = str(raw_creation).replace("Z", "+00:00")
        try:
            created = datetime.fromisoformat(text)
            if created.tzinfo is None:
                created = created.replace(tzinfo=UTC)
            creation = created.timestamp()
        except ValueError:
            creation = 0.0
    if creation <= 0:
        try:
            creation = source.stat().st_mtime
        except OSError:
            creation = 0.0

    return MediaInfo(
        path=source,
        duration=duration,
        width=int(video.get("width", 0)) if video else 0,
        height=int(video.get("height", 0)) if video else 0,
        fps=fps,
        video_codec=str(video.get("codec_name", "")) if video else "",
        audio_codec=str(audio.get("codec_name", "")) if audio else "",
        has_video=video is not None,
        has_audio=audio is not None,
        creation_time=creation,
        sample_rate=int(audio.get("sample_rate", 0)) if audio else 0,
        channels=int(audio.get("channels", 0)) if audio else 0,
    )


def list_media(folder: str | Path, extensions: Iterable[str] = MEDIA_EXTENSIONS) -> list[Path]:
    """Recursively list media files in a folder, sorted by name."""
    allowed = {ext.lower() for ext in extensions}
    root = Path(folder)
    if not root.exists():
        return []
    return sorted(
        (
            path
            for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in allowed
        ),
        key=lambda path: str(path).lower(),
    )


def extract_audio(
    source: str | Path,
    destination: str | Path,
    *,
    sample_rate: int = 16000,
    channels: int = 1,
    log: Callable[[str], None] | None = None,
    cancel: threading.Event | None = None,
) -> Path:
    """Decode a media file to PCM WAV for analysis pipelines."""
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(
        [
            "-i",
            str(source),
            "-vn",
            "-ac",
            str(channels),
            "-ar",
            str(sample_rate),
            "-c:a",
            "pcm_s16le",
            str(target),
        ],
        log=log,
        cancel=cancel,
        label="extract audio",
    )
    return target
