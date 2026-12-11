"""Headless Resolve script generator page."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
)

from resolve_suite.core.resolve_scripts import (
    TEMPLATES,
    ScriptOptions,
    generate_script,
    install_script,
    resolve_script_dir,
)
from resolve_suite.ui.widgets import (
    ConsolePanel,
    JobPage,
    PageHeader,
    combo,
    hint,
)


class ResolveScriptsPage(JobPage):
    def __init__(self, console: ConsolePanel, parent=None) -> None:
        super().__init__(console, parent)
        self.add_widget(
            PageHeader(
                "Headless Resolve Script Generator",
                "Generates app:GetResolve() boilerplate (no UIManager) and installs "
                "it into Resolve Free's Workspace > Scripts > Utility menu.",
            )
        )

        config = self.add_card("Script")
        form = QFormLayout()
        form.setSpacing(8)
        self.template = combo(list(TEMPLATES), current=0)
        self.language = combo(["Python", "Lua"])
        self.script_name = QLineEdit("resolve_suite_script")
        self.scope = combo(["User scripts folder", "System scripts folder (admin)"])
        self.destination = QLabel()
        self.destination.setObjectName("Hint")
        self.destination.setWordWrap(True)
        form.addRow("Template", self.template)
        form.addRow("Language", self.language)
        form.addRow("Script name", self.script_name)
        form.addRow("Install location", self.scope)
        form.addRow("Path", self.destination)
        config.addLayout(form)
        config.addWidget(
            hint(
                "Scripts appear under Workspace > Scripts > Utility inside Resolve Free. "
                "The system folder usually needs administrator permission."
            )
        )

        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setMinimumHeight(240)
        self.preview.setFont(QFont("SF Mono", 11))
        self.add_widget(self.preview)

        buttons = QHBoxLayout()
        self.save_button = QPushButton("Save As...")
        self.save_button.setObjectName("Ghost")
        self.install_button = QPushButton("Install to Resolve")
        self.install_button.setObjectName("Primary")
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.install_button)
        buttons.addStretch(1)
        container = self.add_card()
        container.addLayout(buttons)

        self.template.currentIndexChanged.connect(self._refresh)
        self.language.currentIndexChanged.connect(self._refresh)
        self.scope.currentIndexChanged.connect(self._refresh)
        self.script_name.textChanged.connect(self._refresh)
        self.save_button.clicked.connect(self._save_as)
        self.install_button.clicked.connect(self._install)

        self.progress.hide()
        self.cancel_button.hide()
        self.run_button.setText("Refresh Preview")
        self.add_stretch()
        self._refresh()

    def _options(self) -> ScriptOptions:
        label = self.template.currentText()
        return ScriptOptions(
            template=TEMPLATES.get(label, "project_info"),
            language="lua" if self.language.currentIndex() == 1 else "python",
            script_name=self.script_name.text().strip() or "resolve_suite_script",
            scope="system" if self.scope.currentIndex() == 1 else "user",
        )

    def _refresh(self, *_args) -> None:
        options = self._options()
        self.preview.setPlainText(generate_script(options))
        extension = ".lua" if options.language == "lua" else ".py"
        name = "".join(
            char if char.isalnum() or char in "_-" else "_"
            for char in options.script_name
        )
        directory = resolve_script_dir(options.scope)
        self.destination.setText(str(directory / f"{name}{extension}"))

    def start(self) -> None:
        self._refresh()
        self.status_label.setText("Preview refreshed")

    def _install(self) -> None:
        try:
            path = install_script(self._options())
        except Exception as exc:  # noqa: BLE001 - shown in the console
            self.console.append(f"ERROR: {exc}")
            self.status_label.setText("Install failed")
            return
        self.console.append(f"Installed {path}")
        self.status_label.setText(f"Installed {path.name}")

    def _save_as(self) -> None:
        options = self._options()
        extension = ".lua" if options.language == "lua" else ".py"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save script",
            str(Path.home() / f"{options.script_name}{extension}"),
            f"Script (*{extension})",
        )
        if not path:
            return
        Path(path).write_text(generate_script(options), encoding="utf-8")
        self.console.append(f"Saved {path}")
