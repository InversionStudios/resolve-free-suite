"""Music beat-sync and auto-montage page."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QLineEdit,
)

from resolve_suite.core.beat_sync import BeatSyncOptions, run_beat_sync
from resolve_suite.core.exports import (
    FPS_CHOICES,
    parse_time_value,
)
from resolve_suite.ui.widgets import (
    ConsolePanel,
    JobPage,
    PageHeader,
    PathField,
    combo,
    hint,
    row,
)


class BeatSyncPage(JobPage):
    def __init__(self, console: ConsolePanel, parent=None) -> None:
        super().__init__(console, parent)
        self.add_widget(
            PageHeader(
                "Music Beat-Sync & Auto-Montage",
                "Beat, drop, and section markers from davinci-auto-marker, "
                "plus a b-roll montage cut to the beat grid.",
            )
        )

        source = self.add_card("Source & Timing")
        form = QFormLayout()
        form.setSpacing(8)
        self.audio = PathField(
            "open",
            "Choose an audio file",
            "Audio (*.wav *.mp3 *.m4a *.aiff *.aif *.flac *.ogg *.opus);;"
            "Video with audio (*.mp4 *.mov *.mkv);;All files (*)",
        )
        form.addRow("Audio file", self.audio)
        self.fps = combo([f"{value:g}" for value in FPS_CHOICES], current=4)
        self.start_tc = QLineEdit("01:00:00:00")
        form.addRow("Frame rate / start TC", row(self.fps, self.start_tc, stretch=1))
        self.output = PathField(
            "save",
            "Save timeline",
            "EDL (*.edl);;OpenTimelineIO (*.otio);;Final Cut Pro XML (*.fcpxml)",
            placeholder="Defaults to <song>_beats.<format>",
        )
        form.addRow("Output", self.output)
        source.addLayout(form)

        density = self.add_card("Marker Density")
        form = QFormLayout()
        form.setSpacing(8)
        self.mode = combo(["Fixed", "Adaptive (by song section)"])
        self.division = combo(["1 beat", "2 half-time", "4 bars", "8 two-bars"], current=1)
        form.addRow("Cut density", self.mode)
        form.addRow("Division (fixed)", self.division)
        self.bpm = QDoubleSpinBox()
        self.bpm.setRange(0.0, 400.0)
        self.bpm.setDecimals(2)
        self.bpm.setSingleStep(0.5)
        self.bpm.setSpecialValueText("Auto-detect")
        form.addRow("BPM override", self.bpm)
        self.half_time = QCheckBox("Half-time")
        self.double_time = QCheckBox("Double-time")
        self.half_time.toggled.connect(
            lambda checked: checked and self.double_time.setChecked(False)
        )
        self.double_time.toggled.connect(
            lambda checked: checked and self.half_time.setChecked(False)
        )
        form.addRow("Tempo", row(self.half_time, self.double_time))
        density.addLayout(form)

        slicing = self.add_card("Slice, Offset & Stems")
        form = QFormLayout()
        form.setSpacing(8)
        self.trim_in = QLineEdit()
        self.trim_in.setPlaceholderText("start (seconds or MM:SS)")
        self.trim_out = QLineEdit()
        self.trim_out.setPlaceholderText("end (empty = full song)")
        form.addRow("In / Out", row(self.trim_in, self.trim_out, stretch=0))
        self.offset = QDoubleSpinBox()
        self.offset.setRange(-500.0, 500.0)
        self.offset.setDecimals(1)
        self.offset.setSingleStep(1.0)
        self.offset.setSuffix(" ms")
        form.addRow("Transient offset", self.offset)
        self.stems = QCheckBox("Isolate drums with Demucs before beat tracking")
        form.addRow("", self.stems)
        form.addRow(
            "",
            hint(
                "Stem isolation needs the optional demucs package "
                "(uv add demucs). Everything else works without it."
            ),
        )
        self.video_placeholders = QCheckBox(
            "OTIO only: add pre-sliced slug clips on V1 at marker cuts"
        )
        form.addRow("", self.video_placeholders)
        slicing.addLayout(form)

        broll = self.add_card("Auto-Montage B-Roll Mode")
        form = QFormLayout()
        form.setSpacing(8)
        self.broll_enabled = QCheckBox(
            "Arrange a folder of clips on V1, synced to beats (exports OTIO)"
        )
        self.broll_folder = PathField(
            "dir", "Choose a folder of video clips", placeholder="/Users/you/Movies/b-roll"
        )
        self.broll_folder.setEnabled(False)
        self.broll_enabled.toggled.connect(self.broll_folder.setEnabled)
        form.addRow("", self.broll_enabled)
        form.addRow("Clips folder", self.broll_folder)
        self.export_format = combo(["edl", "otio", "fcpxml"])
        form.addRow("Export format", self.export_format)
        form.addRow(
            "",
            hint(
                "B-roll mode always writes .otio: V1 is cut to the markers and A1 "
                "carries the song with its markers attached."
            ),
        )
        broll.addLayout(form)

        self.mode.currentIndexChanged.connect(
            lambda _index: self.division.setEnabled(self.mode.currentIndex() == 0)
        )
        self.broll_enabled.toggled.connect(self._sync_broll)
        self.add_stretch()
        self.run_button.setText("Analyze & Export")

    def _sync_broll(self, enabled: bool) -> None:
        self.export_format.setEnabled(not enabled)
        self.video_placeholders.setEnabled(not enabled)

    def start(self) -> None:
        audio = self.audio.value()
        if audio is None:
            raise ValueError("choose an audio file")
        fps = FPS_CHOICES[self.fps.currentIndex()]
        export_format = self.export_format.currentText()
        broll = self.broll_folder.value() if self.broll_enabled.isChecked() else None
        if self.broll_enabled.isChecked() and broll is None:
            raise ValueError("choose a b-roll clips folder")
        output = self.output.value()
        if output is None:
            extension = ".otio" if broll else f".{export_format}"
            output = audio.with_name(audio.stem + "_beats" + extension)
        trim_in = parse_time_value(self.trim_in.text()) if self.trim_in.text().strip() else 0.0
        trim_out = (
            parse_time_value(self.trim_out.text())
            if self.trim_out.text().strip()
            else None
        )
        if trim_out is not None and trim_out <= trim_in:
            raise ValueError("Out must be greater than In")
        options = BeatSyncOptions(
            audio_path=audio,
            output_path=output,
            fps=fps,
            start_tc=self.start_tc.text().strip() or "01:00:00:00",
            mode="adaptive" if self.mode.currentIndex() == 1 else "fixed",
            division=(1, 2, 4, 8)[self.division.currentIndex()],
            bpm=self.bpm.value() or None,
            half_time=self.half_time.isChecked(),
            double_time=self.double_time.isChecked(),
            trim_in=trim_in,
            trim_out=trim_out,
            offset_ms=self.offset.value(),
            stems=self.stems.isChecked(),
            video_placeholders=self.video_placeholders.isChecked(),
            export_format=export_format,
            broll_folder=broll,
        )
        self.run_job(lambda ctx: run_beat_sync(ctx, options))

    def success_message(self, result: object) -> str:
        return f"Timeline written to {getattr(result, 'output', '')}"
