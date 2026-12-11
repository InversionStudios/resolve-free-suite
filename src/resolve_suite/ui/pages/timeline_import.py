"""Import an existing Resolve timeline, modify it, and export it again."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
)

from resolve_suite.core.exports import FPS_CHOICES
from resolve_suite.core.timeline_tools import (
    TimelineImportOptions,
    TimelineOps,
    TimelineSummary,
    read_timeline,
    run_timeline_import,
    summarize_timeline,
)
from resolve_suite.ui.widgets import (
    ConsolePanel,
    JobPage,
    PageHeader,
    PathField,
    combo,
    hint,
)

HELP_TEXT = """\
1. In DaVinci Resolve, open the timeline you want to change.
2. Export it: File > Export > Timeline... (or right-click the timeline in the
   Media Pool > Timelines > Export). Pick a format:
   - OTIO (.otio) keeps tracks, clips, gaps and markers - the best round-trip.
   - FCPXML (.fcpxml) keeps video/audio tracks and clip audio - best when you
     care about the audio layout.
   - FCP 7 XML (.xml) works with older Resolve versions and most NLEs.
   - EDL (.edl) is a flat cut list: one track, no track names or effects.
3. Audio: FCPXML and OTIO keep separate audio tracks. EDL flattens them, so
   export FCPXML/OTIO if you need dialogue, music, or stems intact. Make sure
   every audio track is enabled before exporting.
4. Load the file below, press Inspect, apply your changes, then export.
5. Back in Resolve: File > Import > Timeline and pick the exported file.
   Media is linked by absolute file:// URLs; use the relink option if the
   media lives somewhere else on this machine."""


class TimelineImportPage(JobPage):
    def __init__(self, console: ConsolePanel, parent=None) -> None:
        super().__init__(console, parent)
        self.add_widget(
            PageHeader(
                "Import & Modify Timeline",
                "Round-trip an existing Resolve timeline: trim, shift, relink, "
                "attach audio, add subtitle markers, and export it back.",
            )
        )

        help_card = self.add_card("How to import an existing DaVinci Resolve timeline")
        help_label = hint(HELP_TEXT)
        help_label.setStyleSheet("font-size: 12px;")
        help_card.addWidget(help_label)

        source = self.add_card("Timeline Source")
        form = QFormLayout()
        form.setSpacing(8)
        self.input = PathField(
            "open",
            "Choose a Resolve timeline",
            "Timelines (*.otio *.otioz *.fcpxml *.xml *.edl *.aaf);;All files (*)",
        )
        self.fps = combo([f"{value:g}" for value in FPS_CHOICES], current=4)
        self.inspect_button = QPushButton("Inspect")
        self.inspect_button.setObjectName("Ghost")
        self.inspect_button.clicked.connect(self._inspect)
        self.summary_view = QPlainTextEdit()
        self.summary_view.setReadOnly(True)
        self.summary_view.setMinimumHeight(150)
        self.summary_view.setPlaceholderText(
            "Timeline summary, tracks, markers, and media references appear here."
        )
        form.addRow("Timeline file", self.input)
        form.addRow("Frame rate", self.fps)
        form.addRow("", self.inspect_button)
        form.addRow("Summary", self.summary_view)
        source.addLayout(form)
        source.addWidget(
            hint(
                "Frame rate is used when a format does not carry its own rate "
                "(EDL) and for timecode conversion of the operations below."
            )
        )

        modify = self.add_card("Modify")
        form = QFormLayout()
        form.setSpacing(8)
        self.offset = QDoubleSpinBox()
        self.offset.setRange(-36000.0, 36000.0)
        self.offset.setDecimals(3)
        self.offset.setSingleStep(0.1)
        self.offset.setSuffix(" s")
        self.new_start_tc = QLineEdit()
        self.new_start_tc.setPlaceholderText("keep current, e.g. 01:00:00:00")
        self.trim_start = QLineEdit()
        self.trim_start.setPlaceholderText("start (seconds or 00:00:10)")
        self.trim_end = QLineEdit()
        self.trim_end.setPlaceholderText("end (empty = timeline end)")
        form.addRow("Shift all content", self.offset)
        form.addRow("New start timecode", self.new_start_tc)
        form.addRow("Trim in / out", self._pair(self.trim_start, self.trim_end))

        self.add_audio = PathField(
            "open",
            "Choose an audio file",
            "Audio (*.wav *.mp3 *.m4a *.aiff *.aif *.flac *.ogg *.opus);;All files (*)",
        )
        self.add_audio_at = QDoubleSpinBox()
        self.add_audio_at.setRange(0.0, 36000.0)
        self.add_audio_at.setDecimals(2)
        self.add_audio_at.setSuffix(" s")
        self.add_audio_track = QLineEdit("A1")
        self.add_audio_track.setMaximumWidth(90)
        form.addRow("Attach audio", self.add_audio)
        form.addRow(
            "Audio starts at", self._pair(self.add_audio_at, self.add_audio_track)
        )

        self.relink_old = QLineEdit()
        self.relink_old.setPlaceholderText("old media root, e.g. /Volumes/Old")
        self.relink_new = QLineEdit()
        self.relink_new.setPlaceholderText("new media root, e.g. /Users/you/Movies")
        form.addRow("Relink media", self._pair(self.relink_old, self.relink_new))

        self.srt_markers = PathField(
            "open", "Choose an SRT", "Subtitles (*.srt);;All files (*)"
        )
        form.addRow("Markers from SRT", self.srt_markers)

        self.remove_audio = QCheckBox("Remove every audio track")
        self.remove_empty = QCheckBox("Remove empty tracks")
        self.close_gaps = QCheckBox("Close gaps (ripple each track)")
        self.track_prefix = QLineEdit()
        self.track_prefix.setPlaceholderText("prefix, e.g. EDIT_")
        form.addRow("", self.remove_audio)
        form.addRow("", self.remove_empty)
        form.addRow("", self.close_gaps)
        form.addRow("Prefix track names", self.track_prefix)
        modify.addLayout(form)
        modify.addWidget(
            hint(
                "Operations run in this order: trim, shift, start TC, relink, "
                "attach audio, SRT markers, remove audio, remove empty tracks, "
                "close gaps, rename tracks."
            )
        )

        export = self.add_card("Export")
        form = QFormLayout()
        form.setSpacing(8)
        self.output = PathField(
            "save",
            "Save modified timeline",
            "OTIO (*.otio);;FCPXML (*.fcpxml);;FCP 7 XML (*.xml);;CMX 3600 EDL (*.edl)",
            placeholder="Defaults to <name>_modified.otio",
        )
        form.addRow("Output", self.output)
        export.addLayout(form)
        export.addWidget(
            hint(
                "OTIO and FCPXML keep multi-track video and audio. EDL exports a "
                "single flat track, so use it only for cut lists."
            )
        )
        self.add_stretch()
        self.run_button.setText("Apply & Export")

    @staticmethod
    def _pair(first, second):
        from resolve_suite.ui.widgets import row

        return row(first, second, stretch=0)

    def _inspect(self) -> None:
        path = self.input.value()
        if path is None:
            self.console.append("ERROR: choose a timeline file first")
            return
        self.run_job(lambda ctx: self._inspect_job(ctx, path))

    def _inspect_job(self, ctx, path) -> TimelineSummary:
        ctx.log(f"Inspecting {path} ...")
        timeline = read_timeline(path)
        summary = summarize_timeline(timeline)
        ctx.log(summary.as_text())
        ctx.progress(100, "Inspection complete")
        return summary

    def _on_success(self, result: object) -> None:
        super()._on_success(result)
        if isinstance(result, TimelineSummary):
            self.summary_view.setPlainText(result.as_text())

    def success_message(self, result: object) -> str:
        if isinstance(result, TimelineSummary):
            return ""
        output = getattr(result, "output", "")
        notes = getattr(result, "notes", [])
        suffix = f" ({len(notes)} operation(s))" if notes else ""
        return f"Modified timeline written to {output}{suffix}"

    def start(self) -> None:
        input_path = self.input.value()
        if input_path is None:
            raise ValueError("choose a timeline file")
        output = self.output.value()
        if output is None:
            output = input_path.with_name(input_path.stem + "_modified.otio")
        ops = TimelineOps(
            offset_seconds=self.offset.value(),
            new_start_tc=self.new_start_tc.text().strip(),
            trim_start=self.trim_start.text().strip(),
            trim_end=self.trim_end.text().strip(),
            add_audio_path=self.add_audio.value(),
            add_audio_at=self.add_audio_at.value(),
            add_audio_track=self.add_audio_track.text().strip() or "A1",
            remove_audio=self.remove_audio.isChecked(),
            remove_empty_tracks=self.remove_empty.isChecked(),
            close_gaps=self.close_gaps.isChecked(),
            track_prefix=self.track_prefix.text().strip(),
            relink_old=self.relink_old.text().strip(),
            relink_new=self.relink_new.text().strip(),
            srt_markers=self.srt_markers.value(),
        )
        options = TimelineImportOptions(
            input_path=input_path,
            output_path=output,
            fps=FPS_CHOICES[self.fps.currentIndex()],
            ops=ops,
        )
        self.run_job(lambda ctx: run_timeline_import(ctx, options))
