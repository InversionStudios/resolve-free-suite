"""Shared dark-mode widgets: path pickers, console, cards, and the job page."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from resolve_suite.workers import Job


class PathField(QWidget):
    """A line edit plus a native macOS Finder picker."""

    changed = pyqtSignal(str)

    def __init__(
        self,
        mode: str = "open",
        caption: str = "Choose file",
        file_filter: str = "All files (*)",
        placeholder: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.mode = mode
        self.caption = caption
        self.file_filter = file_filter
        self.line = QLineEdit()
        self.line.setPlaceholderText(placeholder)
        self.button = QPushButton("Browse...")
        self.button.setObjectName("Ghost")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(self.line, 1)
        layout.addWidget(self.button)
        self.button.clicked.connect(self._browse)
        self.line.textChanged.connect(self.changed)

    def _browse(self) -> None:
        start = self.line.text().strip() or str(Path.home())
        if self.mode == "dir":
            path = QFileDialog.getExistingDirectory(self, self.caption, start)
        elif self.mode == "save":
            path, _ = QFileDialog.getSaveFileName(
                self, self.caption, start, self.file_filter
            )
        else:
            path, _ = QFileDialog.getOpenFileName(
                self, self.caption, start, self.file_filter
            )
        if path:
            self.line.setText(path)

    def value(self) -> Path | None:
        text = self.line.text().strip()
        return Path(text).expanduser() if text else None

    def set_value(self, path: str | Path | None) -> None:
        self.line.setText("" if path is None else str(path))

    def text(self) -> str:
        return self.line.text().strip()


class ConsolePanel(QFrame):
    """Collapsible live stdout/stderr console."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        header = QHBoxLayout()
        title = QLabel("Console")
        title.setStyleSheet("font-weight: 600;")
        self.clear_button = QPushButton("Clear")
        self.clear_button.setObjectName("Ghost")
        self.toggle_button = QPushButton("Hide")
        self.toggle_button.setObjectName("Ghost")
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.clear_button)
        header.addWidget(self.toggle_button)
        layout.addLayout(header)

        self.view = QPlainTextEdit()
        self.view.setObjectName("Console")
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(6000)
        self.view.setMinimumHeight(140)
        self.view.setMaximumHeight(190)
        self.view.setFont(QFont("SF Mono", 11))
        layout.addWidget(self.view)

        self.clear_button.clicked.connect(self.view.clear)
        self.toggle_button.clicked.connect(self.toggle)

    def append(self, text: str) -> None:
        for line in str(text).splitlines() or [""]:
            self.view.appendPlainText(line)
        scrollbar = self.view.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def toggle(self) -> None:
        visible = not self.view.isVisible()
        self.view.setVisible(visible)
        self.toggle_button.setText("Hide" if visible else "Show")

    def clear(self) -> None:
        self.view.clear()


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("PageTitle")
        layout.addWidget(title_label)
        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setObjectName("PageSubtitle")
            subtitle_label.setWordWrap(True)
            layout.addWidget(subtitle_label)


def make_card(title: str = "") -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("Card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(12)
    if title:
        label = QLabel(title)
        label.setObjectName("CardTitle")
        layout.addWidget(label)
    return card, layout


def hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("Hint")
    label.setWordWrap(True)
    return label


def combo(items: list[str], current: int = 0) -> QComboBox:
    box = QComboBox()
    box.addItems(items)
    if 0 <= current < len(items):
        box.setCurrentIndex(current)
    return box


def row(*widgets: QWidget, stretch: int | None = None) -> QWidget:
    container = QWidget()
    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    for index, widget in enumerate(widgets):
        if stretch is not None and index == stretch:
            layout.addWidget(widget, 1)
        else:
            layout.addWidget(widget)
    return container


class JobPage(QWidget):
    """Scrollable page with a run/cancel footer and a background job."""

    def __init__(self, console: ConsolePanel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.console = console
        self._job: Job | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        body = QWidget()
        self.form = QVBoxLayout(body)
        self.form.setContentsMargins(0, 0, 8, 0)
        self.form.setSpacing(14)
        self.scroll.setWidget(body)
        outer.addWidget(self.scroll, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("Hint")
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.run_button = QPushButton("Run")
        self.run_button.setObjectName("Primary")
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setObjectName("Danger")
        self.cancel_button.setEnabled(False)
        footer.addWidget(self.status_label, 2)
        footer.addWidget(self.progress, 3)
        footer.addWidget(self.run_button)
        footer.addWidget(self.cancel_button)
        outer.addLayout(footer)

        self.run_button.clicked.connect(self._start_clicked)
        self.cancel_button.clicked.connect(self.cancel)

    def add_card(self, title: str = "") -> QVBoxLayout:
        card, layout = make_card(title)
        self.form.addWidget(card)
        return layout

    def add_widget(self, widget: QWidget) -> None:
        self.form.addWidget(widget)

    def add_stretch(self) -> None:
        self.form.addStretch(1)

    def _start_clicked(self) -> None:
        try:
            self.start()
        except Exception as exc:  # noqa: BLE001 - validation feedback in the UI
            self.console.append(f"ERROR: {exc}")
            self.status_label.setText("Check the settings")

    def start(self) -> None:
        raise NotImplementedError

    def cancel(self) -> None:
        if self._job is not None:
            self._job.cancel()
            self.console.append("Cancellation requested ...")
            self.cancel_button.setEnabled(False)

    def run_job(self, fn: Callable) -> None:
        if self._job is not None:
            return
        job = Job(fn)
        self._job = job
        job.log.connect(self.console.append)
        job.progress.connect(self._on_progress)
        job.succeeded.connect(self._on_success)
        job.failed.connect(self._on_failed)
        job.cancelled.connect(self._on_cancelled)
        job.finished.connect(self._on_finished)
        self.progress.setValue(0)
        self.status_label.setText("Running ...")
        self.run_button.setEnabled(False)
        self.cancel_button.setEnabled(True)
        job.start()

    def _on_progress(self, percent: int, message: str) -> None:
        self.progress.setValue(percent)
        if message:
            self.status_label.setText(message)

    def _on_success(self, result: object) -> None:
        self.status_label.setText("Done")
        message = self.success_message(result)
        if message:
            self.console.append(message)

    def success_message(self, result: object) -> str:
        return "Finished."

    def _on_failed(self, message: str) -> None:
        self.status_label.setText("Failed")
        self.console.append("ERROR: " + message)

    def _on_cancelled(self) -> None:
        self.status_label.setText("Cancelled")
        self.console.append("Cancelled.")

    def _on_finished(self) -> None:
        self.run_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self._job = None

    def shutdown(self) -> None:
        if self._job is not None:
            self._job.cancel()
            self._job.wait(5000)
            self._job = None
