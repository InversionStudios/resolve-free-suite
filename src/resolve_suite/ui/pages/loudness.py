"""Audio loudness normalizer page."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import (
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QListWidget,
    QPushButton,
)

from resolve_suite.core.ffmpeg import MEDIA_EXTENSIONS, list_media
from resolve_suite.core.loudness import (
    PRESETS,
    LoudnessOptions,
    run_loudness,
)
from resolve_suite.ui.widgets import (
    ConsolePanel,
    JobPage,
    PageHeader,
    PathField,
    combo,
    hint,
)

PRESET_LABELS = list(PRESETS) + ["Custom"]


class LoudnessPage(JobPage):
    def __init__(self, console: ConsolePanel, parent=None) -> None:
        super().__init__(console, parent)
        self.add_widget(
            PageHeader(
                "Audio Loudness Normalizer",
                "Two-pass EBU R128 loudness normalisation with ffmpeg loudnorm "
                "for web, podcast, or broadcast deliverables.",
            )
        )

        inputs = self.add_card("Inputs")
        self.files = QListWidget()
        self.files.setMinimumHeight(110)
        buttons = QHBoxLayout()
        self.add_files = QPushButton("Add Files...")
        self.add_folder = QPushButton("Add Folder...")
        self.remove_files = QPushButton("Remove")
        self.clear_files = QPushButton("Clear")
        for button in (self.add_files, self.add_folder, self.remove_files, self.clear_files):
            button.setObjectName("Ghost")
            buttons.addWidget(button)
        buttons.addStretch(1)
        inputs.addWidget(self.files)
        inputs.addLayout(buttons)
        self.add_files.clicked.connect(self._pick_files)
        self.add_folder.clicked.connect(self._pick_folder)
        self.remove_files.clicked.connect(self._remove_selected)
        self.clear_files.clicked.connect(self.files.clear)

        target = self.add_card("Target & Output")
        form = QFormLayout()
        form.setSpacing(8)
        self.preset = combo(PRESET_LABELS)
        self.custom_lufs = QDoubleSpinBox()
        self.custom_lufs.setRange(-40.0, -5.0)
        self.custom_lufs.setValue(-14.0)
        self.custom_lufs.setSuffix(" LUFS")
        self.custom_lufs.setEnabled(False)
        self.true_peak = QDoubleSpinBox()
        self.true_peak.setRange(-9.0, 0.0)
        self.true_peak.setValue(-1.5)
        self.true_peak.setSuffix(" dBTP")
        self.lra = QDoubleSpinBox()
        self.lra.setRange(1.0, 30.0)
        self.lra.setValue(11.0)
        self.lra.setSuffix(" LU")
        self.output_format = combo(["Match source", "WAV", "M4A", "MOV"])
        self.output_dir = PathField(
            "dir", "Choose an output folder", placeholder="Defaults beside the inputs"
        )
        form.addRow("Loudness target", self.preset)
        form.addRow("Custom target", self.custom_lufs)
        form.addRow("True peak", self.true_peak)
        form.addRow("Loudness range", self.lra)
        form.addRow("Output format", self.output_format)
        form.addRow("Output folder", self.output_dir)
        target.addLayout(form)
        target.addWidget(
            hint(
                "Pass 1 measures integrated loudness, true peak, LRA and threshold; "
                "pass 2 applies linear loudnorm correction."
            )
        )
        self.preset.currentIndexChanged.connect(
            lambda index: self.custom_lufs.setEnabled(index == len(PRESETS))
        )
        self.add_stretch()
        self.run_button.setText("Normalize")

    def _pick_files(self) -> None:
        filter_text = "Media (" + " ".join(f"*{ext}" for ext in sorted(MEDIA_EXTENSIONS)) + ");;All files (*)"
        paths, _ = QFileDialog.getOpenFileNames(self, "Add media files", str(Path.home()), filter_text)
        self._add_paths([Path(path) for path in paths])

    def _pick_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Add a folder", str(Path.home()))
        if folder:
            self._add_paths(list_media(folder, MEDIA_EXTENSIONS))

    def _add_paths(self, paths: list[Path]) -> None:
        existing = {
            self.files.item(index).text() for index in range(self.files.count())
        }
        for path in paths:
            text = str(path)
            if text not in existing:
                self.files.addItem(text)
                existing.add(text)

    def _remove_selected(self) -> None:
        for item in self.files.selectedItems():
            self.files.takeItem(self.files.row(item))

    def start(self) -> None:
        inputs = [
            Path(self.files.item(index).text())
            for index in range(self.files.count())
        ]
        if not inputs:
            raise ValueError("add at least one input file")
        index = self.preset.currentIndex()
        target = (
            self.custom_lufs.value()
            if index == len(PRESETS)
            else list(PRESETS.values())[index]
        )
        output_dir = self.output_dir.value() or inputs[0].parent
        options = LoudnessOptions(
            inputs=inputs,
            output_dir=output_dir,
            target_lufs=target,
            true_peak=self.true_peak.value(),
            lra=self.lra.value(),
            output_format=("match", "wav", "m4a", "mov")[
                self.output_format.currentIndex()
            ],
        )
        self.run_job(lambda ctx: run_loudness(ctx, options))

    def success_message(self, result: object) -> str:
        outputs = getattr(result, "outputs", [])
        return f"Normalized {len(outputs)} file(s)."
