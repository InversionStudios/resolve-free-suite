"""CSV / script-to-timeline rough cut builder."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .exports import (
    ClipSpec,
    GapSpec,
    MarkerSpec,
    TrackSpec,
    build_timeline,
    timecode_to_seconds,
    validate_start_timecode,
    write_otio,
)

REQUIRED_COLUMNS = ("clip_path", "start_tc", "end_tc")


@dataclass
class CsvBuildOptions:
    csv_path: Path
    output_path: Path
    fps: float = 30.0
    start_tc: str = "01:00:00:00"


@dataclass
class CsvBuildResult:
    output: Path
    rows: int = 0
    tracks: int = 0
    skipped: int = 0
    duration: float = 0.0


def run_csv_build(ctx, options: CsvBuildOptions) -> CsvBuildResult:
    csv_path = Path(options.csv_path)
    if not csv_path.exists():
        raise FileNotFoundError(csv_path)
    validate_start_timecode(options.start_tc, options.fps)

    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        columns = [column.strip() for column in (reader.fieldnames or [])]
        missing = [column for column in REQUIRED_COLUMNS if column not in columns]
        if missing:
            raise ValueError(
                f"CSV is missing required columns: {', '.join(missing)}"
            )
        rows = list(reader)

    if not rows:
        raise ValueError("CSV has no data rows")

    order: list[str] = []
    grouped: dict[str, list[dict]] = {}
    for row in rows:
        track = (row.get("track") or "V1").strip() or "V1"
        if track not in grouped:
            grouped[track] = []
            order.append(track)
        grouped[track].append(row)

    track_specs: list[TrackSpec] = []
    result = CsvBuildResult(output=options.output_path)
    base = timecode_to_seconds(options.start_tc, options.fps)
    for track_name in order:
        entries = []
        for row in grouped[track_name]:
            try:
                start = max(
                    0.0,
                    timecode_to_seconds(row["start_tc"].strip(), options.fps) - base,
                )
                end = max(
                    start,
                    timecode_to_seconds(row["end_tc"].strip(), options.fps) - base,
                )
            except Exception as exc:  # noqa: BLE001 - report the row and continue
                ctx.log(f"warning: {track_name}: bad timecode ({exc}); row skipped")
                result.skipped += 1
                continue
            if end <= start:
                ctx.log(f"warning: {track_name}: end <= start; row skipped")
                result.skipped += 1
                continue
            raw_path = Path(row["clip_path"].strip()).expanduser()
            if not raw_path.is_absolute():
                raw_path = (csv_path.parent / raw_path).resolve()
            entries.append(
                {
                    "start": start,
                    "end": end,
                    "path": raw_path,
                    "marker": (row.get("marker_name") or "").strip(),
                    "color": (row.get("marker_color") or "BLUE").strip() or "BLUE",
                }
            )
        entries.sort(key=lambda entry: entry["start"])

        items: list[ClipSpec | GapSpec] = []
        cursor = 0.0
        for entry in entries:
            if entry["start"] > cursor + 1e-6:
                items.append(GapSpec(entry["start"] - cursor))
                cursor = entry["start"]
            elif entry["start"] < cursor - 1e-6:
                ctx.log(
                    f"warning: {track_name}: overlap at {entry['start']:.3f}s; "
                    "clamped to the previous clip's end"
                )
            markers = []
            if entry["marker"]:
                markers.append(
                    MarkerSpec(name=entry["marker"], time=0.0, color=entry["color"])
                )
            items.append(
                ClipSpec(
                    name=entry["path"].stem or track_name,
                    path=entry["path"],
                    duration=entry["end"] - entry["start"],
                    markers=markers,
                )
            )
            cursor += entry["end"] - entry["start"]
        result.duration = max(result.duration, cursor)
        kind = "audio" if track_name.upper().startswith("A") else "video"
        track_specs.append(TrackSpec(track_name, kind, items))
        result.rows += len(entries)

    if not track_specs:
        raise ValueError("no valid rows could be turned into clips")

    timeline = build_timeline(
        f"{csv_path.stem} Rough Cut", track_specs, options.fps, options.start_tc
    )
    destination = write_otio(options.output_path, timeline)
    result.output = destination
    result.tracks = len(track_specs)
    ctx.log(
        f"Wrote {destination}: {result.rows} clips on {result.tracks} tracks "
        f"({result.skipped} skipped)"
    )
    return result
