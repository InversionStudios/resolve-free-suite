"""Local AI captions page."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QLineEdit,
    QSpinBox,
)

from resolve_suite.core.captions import CaptionOptions, run_captions
from resolve_suite.ui.widgets import (
    ConsolePanel,
    JobPage,
    PageHeader,
    PathField,
    combo,
    hint,
)


class CaptionsPage(JobPage):
    def __init__(self, console: ConsolePanel, parent=None) -> None:
        super().__init__(console, parent)
        self.add_widget(
            PageHeader(
                "Local AI Captions & Word Popups",
                "Transcribes locally with faster-whisper (CPU int8 on Apple "
                "Silicon), then writes subtitles and keyword markers.",
            )
        )

        source = self.add_card("Source & Model")
        form = QFormLayout()
        form.setSpacing(8)
        self.input = PathField(
            "open",
            "Choose a video or audio file",
            "Media (*.mp4 *.mov *.mkv *.m4a *.wav *.mp3 *.aiff);;All files (*)",
        )
        self.output_dir = PathField(
            "dir", "Choose an output folder", placeholder="Defaults to the input folder"
        )
        form.addRow("Input", self.input)
        form.addRow("Output folder", self.output_dir)
        self.model = combo(
            ["tiny", "base (bundled)", "small", "medium", "large-v3"], current=1
        )
        self.language = QLineEdit()
        self.language.setPlaceholderText("auto, or en / fr / de / ja ...")
        form.addRow("Whisper model", self.model)
        form.addRow("Language", self.language)
        self.device = combo(["Apple GPU (MPS)", "Auto", "CPU"])
        self.compute = combo(["int8", "int8_float32", "float32"])
        form.addRow("Inference device", self.device)
        form.addRow("Compute type", self.compute)
        self.vad = QCheckBox("Voice activity filter (skip silence)")
        self.vad.setChecked(True)
        form.addRow("", self.vad)
        form.addRow(
            "",
            hint(
                "The base model is bundled in the app and works offline; other "
                "sizes download from Hugging Face on first use. faster-whisper "
                "uses the Apple Silicon Metal backend when available, with a "
                "CPU int8 fallback."
            ),
        )
        source.addLayout(form)

        outputs = self.add_card("Caption Outputs")
        form = QFormLayout()
        form.setSpacing(8)
        self.write_srt = QCheckBox("Standard .srt subtitles")
        self.write_srt.setChecked(True)
        self.write_shorts = QCheckBox("Punchy 1-3 word short-form .srt")
        self.write_shorts.setChecked(True)
        self.write_otio = QCheckBox("OTIO marker track for keyword highlights")
        self.write_otio.setChecked(True)
        self.max_words = QSpinBox()
        self.max_words.setRange(1, 6)
        self.max_words.setValue(3)
        self.keywords = QLineEdit()
        self.keywords.setPlaceholderText("hook, price, subscribe (comma separated)")
        form.addRow("", self.write_srt)
        form.addRow("", self.write_shorts)
        form.addRow("", self.write_otio)
        form.addRow("Max words per short", self.max_words)
        form.addRow("Highlight keywords", self.keywords)
        form.addRow(
            "",
            hint(
                "Segments containing a keyword are marked red in the OTIO marker "
                "track; everything else is blue."
            ),
        )
        outputs.addLayout(form)
        self.add_stretch()
        self.run_button.setText("Transcribe")

    def start(self) -> None:
        input_path = self.input.value()
        if input_path is None:
            raise ValueError("choose an input file")
        output_dir = self.output_dir.value() or input_path.parent
        model_label = self.model.currentText()
        options = CaptionOptions(
            input_path=input_path,
            output_dir=output_dir,
            model_size="base" if model_label.startswith("base") else model_label,
            language=self.language.text().strip() or None,
            device=("mps", "auto", "cpu")[self.device.currentIndex()],
            compute_type=self.compute.currentText(),
            max_words=self.max_words.value(),
            write_srt=self.write_srt.isChecked(),
            write_short_srt=self.write_shorts.isChecked(),
            write_otio=self.write_otio.isChecked(),
            highlight_keywords=self.keywords.text(),
            vad_filter=self.vad.isChecked(),
        )
        self.run_job(lambda ctx: run_captions(ctx, options))

    def success_message(self, result: object) -> str:
        outputs = getattr(result, "outputs", {})
        return "Captions written: " + ", ".join(
            f"{key} -> {value}" for key, value in outputs.items()
        )
