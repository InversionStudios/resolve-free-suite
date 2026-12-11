"""CSV / script-to-timeline builder page."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QLineEdit,
    QPushButton,
)

from resolve_suite.core.csv_builder import CsvBuildOptions, run_csv_build
from resolve_suite.core.exports import FPS_CHOICES, write_sample_csv
from resolve_suite.ui.widgets import (
    ConsolePanel,
    JobPage,
    PageHeader,
    PathField,
    combo,
    hint,
)


class CsvBuilderPage(JobPage):
    def __init__(self, console: ConsolePanel, parent=None) -> None:
        super().__init__(console, parent)
        self.add_widget(
            PageHeader(
                "CSV / Script-to-Timeline",
                "Turn a spreadsheet of clips and timecodes into a multi-track "
                "OTIO rough cut with named, coloured markers.",
            )
        )

        source = self.add_card("CSV & Timeline")
        form = QFormLayout()
        form.setSpacing(8)
        self.csv = PathField(
            "open",
            "Choose a CSV",
            "CSV (*.csv);;All files (*)",
        )
        self.fps = combo([f"{value:g}" for value in FPS_CHOICES], current=4)
        self.start_tc = QLineEdit("01:00:00:00")
        self.output = PathField(
            "save",
            "Save OTIO timeline",
            "OpenTimelineIO (*.otio)",
            placeholder="Defaults to <csv>_rough_cut.otio",
        )
        form.addRow("CSV file", self.csv)
        form.addRow("Frame rate", self.fps)
        form.addRow("Timeline start TC", self.start_tc)
        form.addRow("Output timeline", self.output)
        source.addLayout(form)
        source.addWidget(
            hint(
                "Required columns: clip_path, start_tc, end_tc. Optional: track, "
                "marker_name, marker_color."
            )
        )

        self.template_button = QPushButton("Generate Sample CSV Template...")
        self.template_button.clicked.connect(self._write_template)
        self.add_widget(self.template_button)
        self.add_stretch()
        self.run_button.setText("Build Timeline")

    def _write_template(self) -> None:
        suggested = self.csv.value()
        start = (
            suggested.with_name("sample_timeline.csv")
            if suggested
            else Path.home() / "Desktop" / "sample_timeline.csv"
        )
        path, _ = QFileDialog.getSaveFileName(
            self, "Save sample CSV", str(start), "CSV (*.csv)"
        )
        if not path:
            return
        written = write_sample_csv(path)
        self.console.append(f"Sample CSV written to {written}")

    def start(self) -> None:
        csv_path = self.csv.value()
        if csv_path is None:
            raise ValueError("choose a CSV file")
        output = self.output.value() or csv_path.with_name(
            csv_path.stem + "_rough_cut.otio"
        )
        options = CsvBuildOptions(
            csv_path=csv_path,
            output_path=output,
            fps=FPS_CHOICES[self.fps.currentIndex()],
            start_tc=self.start_tc.text().strip() or "01:00:00:00",
        )
        self.run_job(lambda ctx: run_csv_build(ctx, options))

    def success_message(self, result: object) -> str:
        return f"Rough cut written to {getattr(result, 'output', '')}"
