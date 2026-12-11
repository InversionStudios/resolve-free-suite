"""Local Whisper captions: SRT, short-form blocks, and OTIO keyword markers."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .exports import (
    ClipSpec,
    MarkerSpec,
    TrackSpec,
    build_timeline,
    write_otio,
    write_srt,
)
from .ffmpeg import extract_audio, probe_media
from .resources import bundled_asset


@dataclass
class CaptionOptions:
    input_path: Path
    output_dir: Path
    model_size: str = "base"
    language: str | None = None
    compute_type: str = "int8"
    device: str = "auto"
    max_words: int = 3
    write_srt: bool = True
    write_short_srt: bool = True
    write_otio: bool = True
    highlight_keywords: str = ""
    vad_filter: bool = True


@dataclass
class CaptionResult:
    outputs: dict[str, Path] = field(default_factory=dict)
    segments: int = 0
    words: int = 0
    language: str = ""
    duration: float = 0.0


def _model_reference(model_size: str) -> tuple[str, str]:
    """Return the model path/name and a note about where it comes from."""
    if model_size == "base":
        bundled = bundled_asset("whisper-base")
        if bundled is not None:
            return str(bundled), " (bundled, works offline)"
    return model_size, " (downloaded on first use)"


def _load_model(options: CaptionOptions):
    from faster_whisper import WhisperModel

    device = options.device or "auto"
    reference, origin = _model_reference(options.model_size)
    hint = (
        f"Loading Whisper model '{options.model_size}'{origin} "
        f"(device={device}, compute={options.compute_type})"
    )
    try:
        model = WhisperModel(
            reference,
            device=device,
            compute_type=options.compute_type,
        )
    except Exception as exc:
        if device == "cpu":
            raise
        hint = (
            f"{hint}\n(device '{device}' unavailable: {exc}; falling back to CPU int8)"
        )
        model = WhisperModel(reference, device="cpu", compute_type="int8")
    return model, hint


def run_captions(ctx, options: CaptionOptions) -> CaptionResult:
    if not options.input_path.exists():
        raise FileNotFoundError(options.input_path)
    output_dir = Path(options.output_dir).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = options.input_path.stem

    info = probe_media(options.input_path, cancel=ctx.cancel_event)
    duration = info.duration
    ctx.log(
        f"{options.input_path.name}: {duration:.1f}s, "
        f"{info.width}x{info.height} @ {info.fps:.3f} fps"
    )

    model, hint = _load_model(options)
    ctx.log(hint)

    result = CaptionResult(duration=duration)
    segments_text: list[tuple[float, float, str]] = []
    words_all: list[tuple[float, float, str]] = []

    with tempfile.TemporaryDirectory(prefix="resolve-suite-whisper-") as temp:
        wav = Path(temp) / "audio.wav"
        ctx.progress(2, "Extracting audio")
        extract_audio(
            options.input_path,
            wav,
            log=ctx.log,
            cancel=ctx.cancel_event,
        )
        ctx.check_cancelled()
        ctx.progress(8, "Transcribing")
        import soundfile as sf

        samples, _rate = sf.read(str(wav), dtype="float32", always_2d=False)
        if getattr(samples, "ndim", 1) > 1:
            samples = samples.mean(axis=1)
        language = options.language.strip() if options.language else None
        segments, transcription_info = model.transcribe(
            samples,
            language=language or None,
            word_timestamps=True,
            vad_filter=options.vad_filter,
            beam_size=5,
        )
        result.language = transcription_info.language or ""
        total = float(transcription_info.duration or duration or 0.0)
        for segment in segments:
            ctx.check_cancelled()
            text = (segment.text or "").strip()
            if text:
                segments_text.append((float(segment.start), float(segment.end), text))
            for word in segment.words or []:
                token = (word.word or "").strip()
                if token:
                    words_all.append(
                        (float(word.start), float(word.end), token)
                    )
            if total > 0:
                ctx.progress(
                    8 + int(min(88.0, float(segment.end) / total * 88.0)),
                    f"{float(segment.end):.1f}s / {total:.1f}s",
                )
            ctx.log(text)

    result.segments = len(segments_text)
    result.words = len(words_all)
    ctx.check_cancelled()

    if options.write_srt:
        destination = write_srt(output_dir / f"{stem}.srt", segments_text)
        result.outputs["srt"] = destination
        ctx.log(f"Wrote {destination}")

    if options.write_short_srt:
        cues = _short_form_cues(words_all, options.max_words)
        destination = write_srt(output_dir / f"{stem}_shorts.srt", cues)
        result.outputs["shorts"] = destination
        ctx.log(f"Wrote {destination}")

    if options.write_otio:
        keywords = [
            keyword.strip().lower()
            for keyword in options.highlight_keywords.split(",")
            if keyword.strip()
        ]
        markers = []
        for start, _end, text in segments_text:
            hit = any(keyword in text.lower() for keyword in keywords)
            markers.append(
                MarkerSpec(
                    name=text[:60] or "Caption",
                    time=start,
                    color="RED" if hit else "BLUE",
                    note="keyword" if hit else "caption",
                )
            )
        clip = ClipSpec(
            name=options.input_path.stem,
            path=options.input_path,
            duration=duration or None,
            markers=markers,
        )
        timeline = build_timeline(
            f"{stem} Captions",
            [TrackSpec("V1", "video", [clip])],
            info.fps or 30.0,
        )
        destination = write_otio(output_dir / f"{stem}_keywords.otio", timeline)
        result.outputs["otio"] = destination
        ctx.log(f"Wrote {destination}")

    if not result.outputs:
        raise ValueError("select at least one caption output")
    ctx.progress(100, "Captions done")
    return result


def _short_form_cues(
    words: list[tuple[float, float, str]], max_words: int
) -> list[tuple[float, float, str]]:
    """Group word timestamps into punchy 1-3 word caption blocks."""
    max_words = max(1, min(6, int(max_words)))
    cues: list[tuple[float, float, str]] = []
    group: list[tuple[float, float, str]] = []

    def flush() -> None:
        if not group:
            return
        text = " ".join(word for _start, _end, word in group)
        cues.append((group[0][0], group[-1][1], text))
        group.clear()

    for word in words:
        if group:
            gap = word[0] - group[-1][1]
            too_long = word[1] - group[0][0] > 2.8
            if len(group) >= max_words or gap > 0.45 or too_long:
                flush()
        group.append(word)
    flush()
    return cues
