"""9:16 smart reframing with face/motion tracking and FCPXML pan keyframes."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree as ET

from davinci_auto_marker.timecode import frame_duration

from .ffmpeg import CancelledError, require_ffmpeg

ASPECTS: dict[str, tuple[int, int]] = {
    "9:16": (9, 16),
    "4:5": (4, 5),
    "1:1": (1, 1),
    "16:9": (16, 9),
}


@dataclass
class ReframeOptions:
    input_path: Path
    output_dir: Path
    aspect: str = "9:16"
    mode: str = "face"
    smooth_seconds: float = 0.8
    write_fcpxml: bool = True
    render_video: bool = False


@dataclass
class ReframeResult:
    fcpxml: Path | None = None
    video: Path | None = None
    analysis_json: Path | None = None
    keyframes: int = 0
    face_hits: int = 0
    samples: int = 0
    crop: tuple[int, int] = (0, 0)
    duration: float = 0.0
    fps: float = 0.0


def _aspect_value(name: str) -> float:
    if name not in ASPECTS:
        raise ValueError(f"unknown aspect {name!r}")
    width, height = ASPECTS[name]
    return width / height


def _load_cv2():
    import cv2

    return cv2


def _face_cascade(cv2):
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    cascade = cv2.CascadeClassifier(cascade_path)
    if cascade.empty():
        return None
    return cascade


def _smooth(values, window: int):
    import numpy as np

    values = np.asarray(values, dtype=float)
    if values.size == 0 or window <= 1:
        return values
    window = min(window, values.size)
    left = (window - 1) // 2
    right = window - 1 - left
    padded = np.pad(values, (left, right), mode="edge")
    return np.convolve(padded, np.ones(window) / window, mode="valid")


def _track(ctx, options: ReframeOptions):
    cv2 = _load_cv2()
    import numpy as np

    capture = cv2.VideoCapture(str(options.input_path))
    if not capture.isOpened():
        raise RuntimeError(f"could not open video: {options.input_path}")
    try:
        source_w = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        source_h = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = float(capture.get(cv2.CAP_PROP_FPS)) or 30.0
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = frame_count / fps if frame_count else 0.0
        if source_w <= 0 or source_h <= 0:
            raise RuntimeError("video has no usable dimensions")

        target = _aspect_value(options.aspect)
        if source_w / source_h > target:
            crop_w = max(2, round(source_h * target))
            crop_h = source_h
        else:
            crop_w = source_w
            crop_h = max(2, round(source_w / target))
        crop_w -= crop_w % 2
        crop_h -= crop_h % 2

        cascade = _face_cascade(cv2) if options.mode == "face" else None
        if options.mode == "face" and cascade is None:
            ctx.log("face cascade unavailable; falling back to motion tracking")

        sample_rate = 8.0
        step = max(1, round(fps / sample_rate))
        prev_gray = None
        centers: list[float] = []
        times: list[float] = []
        face_hits = 0
        index = 0
        motion_center = source_w / 2.0
        lo = crop_w / 2.0
        hi = source_w - crop_w / 2.0
        while True:
            ctx.check_cancelled()
            if not capture.grab():
                break
            if index % step == 0:
                ok, frame = capture.retrieve()
                if not ok:
                    break
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                center = None
                if cascade is not None:
                    faces = cascade.detectMultiScale(
                        gray,
                        scaleFactor=1.12,
                        minNeighbors=5,
                        minSize=(max(24, source_h // 16), max(24, source_h // 16)),
                    )
                    if len(faces):
                        fx, _fy, fw, _fh = max(
                            faces, key=lambda box: box[2] * box[3]
                        )
                        center = fx + fw / 2.0
                        face_hits += 1
                if center is None:
                    small = cv2.resize(gray, (160, max(1, int(160 * source_h / source_w))))
                    if prev_gray is not None and prev_gray.shape == small.shape:
                        diff = cv2.absdiff(small, prev_gray)
                        _thr, mask = cv2.threshold(diff, 18, 255, cv2.THRESH_BINARY)
                        total = float(mask.sum())
                        if total > 255 * 40:
                            weights = mask.astype(float).sum(axis=0)
                            xs = np.arange(mask.shape[1], dtype=float)
                            centroid = float((weights * xs).sum() / weights.sum())
                            motion_center = centroid / mask.shape[1] * source_w
                    center = motion_center
                    prev_gray = small
                centers.append(min(hi, max(lo, center)))
                times.append(index / fps)
                if frame_count:
                    ctx.progress(
                        min(45, int(index / frame_count * 45)),
                        f"Tracking frame {index}/{frame_count}",
                    )
            index += 1
        if not centers:
            raise RuntimeError("no frames could be tracked")

        window = max(1, round(sample_rate * max(0.0, options.smooth_seconds)))
        smoothed = _smooth(centers, window)
        return {
            "cv2": cv2,
            "fps": fps,
            "source_w": source_w,
            "source_h": source_h,
            "frame_count": frame_count or index,
            "duration": duration or index / fps,
            "crop_w": crop_w,
            "crop_h": crop_h,
            "times": times,
            "centers": smoothed.tolist(),
            "face_hits": face_hits,
        }
    finally:
        capture.release()


def _fraction_time(value: Fraction) -> str:
    if value.denominator == 1:
        return f"{value.numerator}s"
    return f"{value.numerator}/{value.denominator}s"


def _time_from_frames(frames: int, fps: float) -> str:
    return _fraction_time(Fraction(frames) * frame_duration(fps))


def _write_fcpxml(ctx, options: ReframeOptions, track) -> Path:
    fps = track["fps"]
    duration_frames = max(1, round(track["duration"] * fps))
    source_frames = max(1, track["frame_count"])
    target_w, target_h = 1080, 1920
    if options.aspect != "9:16":
        target_w = 1080
        target_h = round(1080 / _aspect_value(options.aspect))
        target_h -= target_h % 2

    scale = max(target_w / track["source_w"], target_h / track["source_h"])
    root = ET.Element("fcpxml", {"version": "1.9"})
    resources = ET.SubElement(root, "resources")
    ET.SubElement(
        resources,
        "format",
        {
            "id": "r1",
            "name": "FFVideoFormatRateUndefined",
            "frameDuration": _fraction_time(frame_duration(fps)),
            "width": str(target_w),
            "height": str(target_h),
        },
    )
    ET.SubElement(
        resources,
        "format",
        {
            "id": "r2",
            "name": "FFVideoFormatRateUndefined",
            "frameDuration": _fraction_time(frame_duration(fps)),
            "width": str(track["source_w"]),
            "height": str(track["source_h"]),
        },
    )
    ET.SubElement(
        resources,
        "asset",
        {
            "id": "r3",
            "name": options.input_path.stem,
            "start": "0s",
            "duration": _time_from_frames(source_frames, fps),
            "hasVideo": "1",
            "videoSources": "1",
            "format": "r2",
        },
    ).append(
        ET.Element(
            "media-rep",
            {
                "kind": "original-media",
                "src": options.input_path.resolve().as_uri(),
            },
        )
    )
    library = ET.SubElement(root, "library")
    event = ET.SubElement(library, "event", {"name": "Resolve Free Suite Reframe"})
    project = ET.SubElement(event, "project", {"name": f"{options.input_path.stem} {options.aspect}"})
    sequence = ET.SubElement(
        project,
        "sequence",
        {
            "format": "r1",
            "duration": _time_from_frames(duration_frames, fps),
            "tcStart": "0s",
            "tcFormat": "NDF",
        },
    )
    spine = ET.SubElement(sequence, "spine")
    clip = ET.SubElement(
        spine,
        "asset-clip",
        {
            "name": options.input_path.stem,
            "ref": "r3",
            "offset": "0s",
            "duration": _time_from_frames(duration_frames, fps),
            "start": "0s",
            "tcFormat": "NDF",
        },
    )
    transform = ET.SubElement(
        clip,
        "adjust-transform",
        {"scale": f"{scale:.6f} {scale:.6f}"},
    )
    position = ET.SubElement(transform, "param", {"name": "position"})
    times = track["times"]
    centers = track["centers"]
    for time, center in zip(times, centers):
        frame = round(time * fps)
        x = (track["source_w"] / 2.0 - center) * scale
        ET.SubElement(
            position,
            "keyframe",
            {
                "time": _time_from_frames(frame, fps),
                "value": f"{x:.3f} 0",
                "interpolation": "linear",
            },
        )
    if not len(position):
        ET.SubElement(position, "keyframe", {"time": "0s", "value": "0 0"})

    ET.indent(root, space="  ")
    body = ET.tostring(root, encoding="unicode")
    destination = Path(options.output_dir) / f"{options.input_path.stem}_{options.aspect.replace(':', 'x')}.fcpxml"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n' + body + "\n",
        encoding="utf-8",
    )
    ctx.log(f"Wrote {destination} ({len(times)} pan keyframes, scale {scale:.3f})")
    return destination


def _render_video(ctx, options: ReframeOptions, track) -> Path:
    import numpy as np

    cv2 = track["cv2"]
    fps = track["fps"]
    crop_w = track["crop_w"]
    crop_h = track["crop_h"]
    source_w = track["source_w"]
    times = np.asarray(track["times"], dtype=float)
    centers = np.asarray(track["centers"], dtype=float)
    output = Path(options.output_dir) / f"{options.input_path.stem}_{options.aspect.replace(':', 'x')}.mp4"
    output.parent.mkdir(parents=True, exist_ok=True)

    ffmpeg = require_ffmpeg()
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{crop_w}x{crop_h}",
        "-r",
        f"{fps:.6f}",
        "-i",
        "-",
        "-i",
        str(options.input_path),
        "-map",
        "0:v:0",
        "-map",
        "1:a?",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        str(output),
    ]
    ctx.log("ffmpeg " + " ".join(command[1:]))
    process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    capture = cv2.VideoCapture(str(options.input_path))
    if not capture.isOpened():
        process.terminate()
        raise RuntimeError(f"could not open video: {options.input_path}")
    index = 0
    total = max(1, track["frame_count"])
    try:
        while True:
            if ctx.cancel_event.is_set():
                process.terminate()
                process.wait(timeout=5)
                raise CancelledError()
            ok, frame = capture.read()
            if not ok:
                break
            center = float(np.interp(index / fps, times, centers)) if times.size else source_w / 2
            x0 = round(center - crop_w / 2)
            x0 = max(0, min(source_w - crop_w, x0))
            y0 = max(0, (frame.shape[0] - crop_h) // 2)
            cropped = frame[y0 : y0 + crop_h, x0 : x0 + crop_w]
            if cropped.shape[1] != crop_w or cropped.shape[0] != crop_h:
                cropped = cv2.resize(cropped, (crop_w, crop_h))
            assert process.stdin is not None
            process.stdin.write(cropped.tobytes())
            index += 1
            if index % 10 == 0:
                ctx.progress(50 + int(index / total * 49), f"Rendering {index}/{total}")
    finally:
        capture.release()
        if process.stdin:
            process.stdin.close()
    stderr = process.stderr.read().decode("utf-8", "replace") if process.stderr else ""
    returncode = process.wait()
    if returncode != 0:
        raise RuntimeError(f"ffmpeg failed while rendering: {stderr[-2000:]}")
    ctx.log(f"Rendered {output}")
    return output


def run_reframe(ctx, options: ReframeOptions) -> ReframeResult:
    if not options.input_path.exists():
        raise FileNotFoundError(options.input_path)
    if not options.write_fcpxml and not options.render_video:
        raise ValueError("choose at least one output: FCPXML timeline or cropped video")
    output_dir = Path(options.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)

    ctx.progress(1, "Opening video")
    track = _track(ctx, options)
    ctx.log(
        f"{options.input_path.name}: {track['source_w']}x{track['source_h']} "
        f"@ {track['fps']:.3f} fps -> crop {track['crop_w']}x{track['crop_h']} "
        f"({options.aspect})"
    )
    ctx.check_cancelled()

    result = ReframeResult(
        keyframes=len(track["times"]),
        face_hits=track["face_hits"],
        samples=len(track["times"]),
        crop=(track["crop_w"], track["crop_h"]),
        duration=track["duration"],
        fps=track["fps"],
    )
    analysis_path = output_dir / f"{options.input_path.stem}_reframe.json"
    analysis_path.write_text(
        json.dumps(
            {
                "source": str(options.input_path),
                "fps": track["fps"],
                "crop": [track["crop_w"], track["crop_h"]],
                "times": track["times"],
                "centers": track["centers"],
            }
        ),
        encoding="utf-8",
    )
    result.analysis_json = analysis_path

    if options.write_fcpxml:
        result.fcpxml = _write_fcpxml(ctx, options, track)
    ctx.progress(50, "Tracking complete")
    if options.render_video:
        result.video = _render_video(ctx, options, track)
    ctx.progress(100, "Reframe done")
    return result
