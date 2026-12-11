"""Smart silence and filler cutter page."""

from __future__ import annotations

from PyQt6.QtWidgets import QDoubleSpinBox, QFormLayout, QLabel

from resolve_suite.core.silence import (
    SilenceOptions,
    auto_editor_path,
    run_silence_cut,
)
from resolve_suite.ui.widgets import ConsolePanel, JobPage, PageHeader, PathField, hint


class SilencePage(JobPage):
    def __init__(self, console: ConsolePanel, parent=None) -> None:
        super().__init__(console, parent)
        self.add_widget(
            PageHeader(
                "Smart Silence & Filler Cutter",
                "Tightens dialogue and removes dead air with auto-editor, "
                "exporting a Resolve-ready FCPXML timeline.",
            )
        )

        source = self.add_card("Input & Output")
        form = QFormLayout()
        form.setSpacing(8)
        self.input = PathField(
            "open",
            "Choose a video or audio file",
            "Media (*.mp4 *.mov *.mkv *.m4a *.wav *.mp3 *.aiff);;All files (*)",
        )
        self.output = PathField(
            "save",
            "Save FCPXML",
            "Final Cut Pro XML (*.fcpxml)",
            placeholder="Defaults to <name>_silence.fcpxml",
        )
        form.addRow("Input", self.input)
        form.addRow("Output", self.output)
        available = auto_editor_path()
        status = QLabel(
            f"auto-editor: {available}" if available else "auto-editor: not found"
        )
        status.setObjectName("Hint")
        form.addRow("Engine", status)
        source.addLayout(form)

        settings = self.add_card("Cut Detection")
        form = QFormLayout()
        form.setSpacing(8)
        self.threshold = QDoubleSpinBox()
        self.threshold.setRange(-80.0, 0.0)
        self.threshold.setValue(-30.0)
        self.threshold.setSuffix(" dB")
        self.threshold.setDecimals(1)
        self.margin = QDoubleSpinBox()
        self.margin.setRange(0.0, 2.0)
        self.margin.setValue(0.2)
        self.margin.setSingleStep(0.05)
        self.margin.setSuffix(" s")
        self.min_cut = QDoubleSpinBox()
        self.min_cut.setRange(0.0, 5.0)
        self.min_cut.setValue(0.2)
        self.min_cut.setSingleStep(0.05)
        self.min_cut.setSuffix(" s")
        self.min_clip = QDoubleSpinBox()
        self.min_clip.setRange(0.0, 5.0)
        self.min_clip.setValue(0.1)
        self.min_clip.setSingleStep(0.05)
        self.min_clip.setSuffix(" s")
        form.addRow("Volume threshold", self.threshold)
        form.addRow("Frame margin / padding", self.margin)
        form.addRow("Minimum silence to cut", self.min_cut)
        form.addRow("Minimum clip duration", self.min_clip)
        form.addRow(
            "",
            hint(
                "Lower thresholds keep quieter speech; a larger margin keeps more "
                "breathing room around each cut."
            ),
        )
        settings.addLayout(form)
        self.add_stretch()
        self.run_button.setText("Cut Silence")

    def start(self) -> None:
        input_path = self.input.value()
        if input_path is None:
            raise ValueError("choose an input file")
        output = self.output.value() or input_path.with_name(
            input_path.stem + "_silence.fcpxml"
        )
        options = SilenceOptions(
            input_path=input_path,
            output_path=output,
            threshold_db=self.threshold.value(),
            margin=self.margin.value(),
            min_cut=self.min_cut.value(),
            min_clip=self.min_clip.value(),
        )
        self.run_job(lambda ctx: run_silence_cut(ctx, options))

    def success_message(self, result: object) -> str:
        return f"FCPXML timeline written to {result}"
