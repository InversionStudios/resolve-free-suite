"""Main window with the sidebar navigation and shared console."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from resolve_suite import __version__
from resolve_suite.core.ffmpeg import tool_status
from resolve_suite.ui.pages import (
    AssemblerPage,
    BeatSyncPage,
    CaptionsPage,
    CsvBuilderPage,
    LoudnessPage,
    ReframePage,
    ResolveScriptsPage,
    SilencePage,
)
from resolve_suite.ui.widgets import ConsolePanel, JobPage

RESOLVE_APP = Path("/Applications/DaVinci Resolve/DaVinci Resolve.app")


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Resolve Free Suite")
        self.resize(1280, 900)
        self.setMinimumSize(1040, 720)

        central = QWidget()
        central.setObjectName("Root")
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(228)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 20, 14, 16)
        side.setSpacing(6)
        brand = QLabel("RESOLVE FREE SUITE")
        brand.setObjectName("BrandTitle")
        subtitle = QLabel("Automation suite for DaVinci Resolve Free")
        subtitle.setObjectName("BrandSub")
        subtitle.setWordWrap(True)
        side.addWidget(brand)
        side.addWidget(subtitle)
        side.addSpacing(14)

        self.nav = QListWidget()
        self.nav.setObjectName("Nav")
        self.nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        side.addWidget(self.nav, 1)

        footer = QLabel(f"v{__version__}  ·  Inversion Studios")
        footer.setObjectName("BrandSub")
        side.addWidget(footer)
        root.addWidget(sidebar)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(22, 16, 22, 12)
        right_layout.setSpacing(10)
        self.stack = QStackedWidget()
        right_layout.addWidget(self.stack, 1)
        self.console = ConsolePanel()
        right_layout.addWidget(self.console)
        root.addWidget(right, 1)

        self.pages = [
            BeatSyncPage(self.console),
            SilencePage(self.console),
            CaptionsPage(self.console),
            ReframePage(self.console),
            AssemblerPage(self.console),
            LoudnessPage(self.console),
            CsvBuilderPage(self.console),
            ResolveScriptsPage(self.console),
        ]
        self.nav_labels = [
            "Beat Sync & Montage",
            "Silence Cutter",
            "AI Captions",
            "Vertical Reframe",
            "Batch & Proxies",
            "Loudness",
            "CSV Timeline",
            "Resolve Scripts",
        ]
        for page, label in zip(self.pages, self.nav_labels):
            self.stack.addWidget(page)
            self.nav.addItem(label)
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

        status = self.statusBar()
        tools = tool_status()
        ffmpeg = tools["ffmpeg"] or "not found"
        ffprobe = tools["ffprobe"] or "not found"
        resolve = "Resolve found" if RESOLVE_APP.exists() else "Resolve app not found"
        status.showMessage(
            f"ffmpeg: {ffmpeg}   |   ffprobe: {ffprobe}   |   {resolve}"
        )

    def closeEvent(self, event) -> None:
        for page in self.pages:
            if isinstance(page, JobPage):
                page.shutdown()
        super().closeEvent(event)
