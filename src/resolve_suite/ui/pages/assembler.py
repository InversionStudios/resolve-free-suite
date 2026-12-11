"""Batch timeline assembler and Apple Silicon proxy transcoder page."""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QFormLayout,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from resolve_suite.core.assembler import (
    AssemblyOptions,
    AssemblyResult,
    ProxyOptions,
    ProxyResult,
    run_assembly,
    run_proxies,
)
from resolve_suite.core.exports import FPS_CHOICES
from resolve_suite.ui.widgets import (
    ConsolePanel,
    JobPage,
    PageHeader,
    PathField,
    combo,
    hint,
)


def _tab() -> tuple[QWidget, QVBoxLayout]:
    widget = QWidget()
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 12, 0, 0)
    layout.setSpacing(10)
    return widget, layout


class AssemblerPage(JobPage):
    def __init__(self, console: ConsolePanel, parent=None) -> None:
        super().__init__(console, parent)
        self.add_widget(
            PageHeader(
                "Batch Timeline & Proxies",
                "Assemble a folder of clips into a multi-track OTIO timeline, "
                "or transcode ProRes Proxy / hardware H.264 proxies.",
            )
        )

        self.tabs = QTabWidget()
        self.tabs.addTab(*self._assembler_tab())
        self.tabs.addTab(*self._proxy_tab())
        self.tabs.currentChanged.connect(self._tab_changed)
        self.add_widget(self.tabs)
        self.add_stretch()
        self.run_button.setText("Assemble Timeline")

    def _assembler_tab(self):
        widget, layout = _tab()
        form = QFormLayout()
        form.setSpacing(8)
        self.assembly_folder = PathField(
            "dir", "Choose a folder of clips", placeholder="/Users/you/Movies/footage"
        )
        self.assembly_sort = combo(["Creation timestamp", "Filename"])
        self.assembly_tracks = QSpinBox()
        self.assembly_tracks.setRange(1, 8)
        self.assembly_tracks.setValue(2)
        self.assembly_fps = combo([f"{value:g}" for value in FPS_CHOICES], current=4)
        self.assembly_output = PathField(
            "save",
            "Save OTIO timeline",
            "OpenTimelineIO (*.otio)",
            placeholder="Defaults to <folder>_assembly.otio",
        )
        form.addRow("Clips folder", self.assembly_folder)
        form.addRow("Sort clips by", self.assembly_sort)
        form.addRow("Track count", self.assembly_tracks)
        form.addRow("Timeline frame rate", self.assembly_fps)
        form.addRow("Output timeline", self.assembly_output)
        layout.addLayout(form)
        layout.addWidget(
            hint(
                "Clips are probed with ffprobe, sorted, and distributed round-robin "
                "across V1..Vn. Every track starts at the same timecode."
            )
        )
        return widget, "Timeline Assembler"

    def _proxy_tab(self):
        widget, layout = _tab()
        form = QFormLayout()
        form.setSpacing(8)
        self.proxy_folder = PathField(
            "dir", "Choose a folder of clips", placeholder="/Users/you/Movies/footage"
        )
        self.proxy_codec = combo(["ProRes Proxy (.mov)", "H.264 VideoToolbox"])
        self.proxy_resolution = combo(["Source resolution", "1080p", "720p"])
        form.addRow("Clips folder", self.proxy_folder)
        form.addRow("Codec", self.proxy_codec)
        form.addRow("Resolution", self.proxy_resolution)
        layout.addLayout(form)
        layout.addWidget(
            hint(
                "Proxies are written to a /Proxies subfolder beside the source clips, "
                "ready to attach in Resolve's Project Settings > Proxy Media."
            )
        )
        return widget, "Proxy Generator"

    def _tab_changed(self, index: int) -> None:
        self.run_button.setText(
            "Assemble Timeline" if index == 0 else "Generate Proxies"
        )

    def start(self) -> None:
        if self.tabs.currentIndex() == 0:
            folder = self.assembly_folder.value()
            if folder is None:
                raise ValueError("choose a clips folder")
            output = self.assembly_output.value() or folder.with_name(
                folder.name + "_assembly.otio"
            )
            options = AssemblyOptions(
                folder=folder,
                output_path=output,
                sort_by="filename"
                if self.assembly_sort.currentIndex() == 1
                else "creation",
                track_count=self.assembly_tracks.value(),
                fps=FPS_CHOICES[self.assembly_fps.currentIndex()],
            )
            self.run_job(lambda ctx: run_assembly(ctx, options))
            return
        folder = self.proxy_folder.value()
        if folder is None:
            raise ValueError("choose a clips folder")
        options = ProxyOptions(
            folder=folder,
            codec="h264" if self.proxy_codec.currentIndex() == 1 else "prores",
            resolution=("source", "1080", "720")[
                self.proxy_resolution.currentIndex()
            ],
        )
        self.run_job(lambda ctx: run_proxies(ctx, options))

    def success_message(self, result: object) -> str:
        if isinstance(result, AssemblyResult):
            return f"Timeline assembled: {result.output}"
        if isinstance(result, ProxyResult):
            return f"{len(result.files)} proxies written to {result.output_dir}"
        return "Finished."
