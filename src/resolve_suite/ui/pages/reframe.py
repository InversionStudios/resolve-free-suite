"""9:16 vertical auto-reframer page."""

from __future__ import annotations

from PyQt6.QtWidgets import QCheckBox, QDoubleSpinBox, QFormLayout

from resolve_suite.core.reframe import ReframeOptions, run_reframe
from resolve_suite.ui.widgets import (
    ConsolePanel,
    JobPage,
    PageHeader,
    PathField,
    combo,
    hint,
)

ASPECT_KEYS = ["9:16", "4:5", "1:1", "16:9"]


class ReframePage(JobPage):
    def __init__(self, console: ConsolePanel, parent=None) -> None:
        super().__init__(console, parent)
        self.add_widget(
            PageHeader(
                "9:16 Vertical Auto-Reframer",
                "Tracks faces (with a motion fallback) in horizontal footage and "
                "writes an FCPXML pan/scan timeline or a cropped video.",
            )
        )

        source = self.add_card("Source & Framing")
        form = QFormLayout()
        form.setSpacing(8)
        self.input = PathField(
            "open",
            "Choose a video file",
            "Video (*.mp4 *.mov *.mkv *.m4v *.avi *.webm);;All files (*)",
        )
        self.output_dir = PathField(
            "dir", "Choose an output folder", placeholder="Defaults to the input folder"
        )
        self.aspect = combo(["9:16 vertical", "4:5 portrait", "1:1 square", "16:9 wide"])
        self.mode = combo(["Face tracking", "Motion tracking"])
        self.smooth = QDoubleSpinBox()
        self.smooth.setRange(0.0, 5.0)
        self.smooth.setValue(0.8)
        self.smooth.setSingleStep(0.1)
        self.smooth.setSuffix(" s")
        form.addRow("Input", self.input)
        form.addRow("Output folder", self.output_dir)
        form.addRow("Target aspect", self.aspect)
        form.addRow("Tracking", self.mode)
        form.addRow("Smoothing window", self.smooth)
        source.addLayout(form)

        outputs = self.add_card("Outputs")
        form = QFormLayout()
        form.setSpacing(8)
        self.write_fcpxml = QCheckBox("FCPXML timeline with dynamic pan keyframes")
        self.write_fcpxml.setChecked(True)
        self.render_video = QCheckBox("Render cropped video file (slower)")
        form.addRow("", self.write_fcpxml)
        form.addRow("", self.render_video)
        form.addRow(
            "",
            hint(
                "The cropped video is encoded with H.264 and keeps the original "
                "audio. The FCPXML keeps the full source and animates position."
            ),
        )
        outputs.addLayout(form)
        self.add_stretch()
        self.run_button.setText("Analyze & Reframe")

    def start(self) -> None:
        input_path = self.input.value()
        if input_path is None:
            raise ValueError("choose a video file")
        if not self.write_fcpxml.isChecked() and not self.render_video.isChecked():
            raise ValueError("choose at least one output")
        output_dir = self.output_dir.value() or input_path.parent
        options = ReframeOptions(
            input_path=input_path,
            output_dir=output_dir,
            aspect=ASPECT_KEYS[self.aspect.currentIndex()],
            mode="face" if self.mode.currentIndex() == 0 else "motion",
            smooth_seconds=self.smooth.value(),
            write_fcpxml=self.write_fcpxml.isChecked(),
            render_video=self.render_video.isChecked(),
        )
        self.run_job(lambda ctx: run_reframe(ctx, options))

    def success_message(self, result: object) -> str:
        parts = []
        fcpxml = getattr(result, "fcpxml", None)
        video = getattr(result, "video", None)
        if fcpxml:
            parts.append(str(fcpxml))
        if video:
            parts.append(str(video))
        return "Reframe written: " + ", ".join(parts)
