"""Dark, Resolve-inspired Qt stylesheet."""

from __future__ import annotations

BG = "#121214"
SURFACE = "#19191c"
CARD = "#1f1f23"
ELEVATED = "#26262b"
BORDER = "#303036"
TEXT = "#e9e9ec"
MUTED = "#9b9ba3"
ACCENT = "#f08a3c"
ACCENT_HOVER = "#ffa057"
ACCENT_SOFT = "#2b2118"
DANGER = "#e5484d"
SUCCESS = "#46b17b"
CONSOLE_BG = "#0d0d0f"

APP_QSS = f"""
QWidget {{
    color: {TEXT};
    font-family: "SF Pro Text", "Helvetica Neue", "Helvetica", sans-serif;
    font-size: 13px;
}}
QMainWindow, QWidget#Root {{
    background: {BG};
}}
QWidget#Sidebar {{
    background: {SURFACE};
    border-right: 1px solid {BORDER};
}}
QLabel#BrandTitle {{
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 1.4px;
    color: {TEXT};
}}
QLabel#BrandSub {{
    color: {MUTED};
    font-size: 11px;
}}
QListWidget#Nav {{
    background: transparent;
    border: none;
    outline: none;
}}
QListWidget#Nav::item {{
    padding: 9px 14px;
    margin: 2px 8px;
    border-radius: 6px;
    color: {MUTED};
}}
QListWidget#Nav::item:hover {{
    background: {ELEVATED};
    color: {TEXT};
}}
QListWidget#Nav::item:selected {{
    background: {ACCENT_SOFT};
    color: {ACCENT};
    border-left: 3px solid {ACCENT};
}}
QLabel#PageTitle {{
    font-size: 22px;
    font-weight: 700;
}}
QLabel#PageSubtitle {{
    color: {MUTED};
    font-size: 12px;
}}
QFrame#Card {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QLabel#CardTitle {{
    font-weight: 600;
    font-size: 13px;
    color: {TEXT};
}}
QLabel#Hint {{
    color: {MUTED};
    font-size: 11px;
}}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
    background: {ELEVATED};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: {ACCENT};
    selection-color: #1a1208;
    min-height: 18px;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border: 1px solid {ACCENT};
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
    color: #6a6a72;
    background: #202024;
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox QAbstractItemView {{
    background: {ELEVATED};
    border: 1px solid {BORDER};
    selection-background-color: {ACCENT};
    selection-color: #1a1208;
    outline: none;
}}
QPushButton {{
    background: {ELEVATED};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 7px 14px;
}}
QPushButton:hover {{
    background: #303038;
}}
QPushButton:pressed {{
    background: #383840;
}}
QPushButton#Primary {{
    background: {ACCENT};
    color: #1a1208;
    font-weight: 600;
    border: none;
}}
QPushButton#Primary:hover {{
    background: {ACCENT_HOVER};
}}
QPushButton#Danger {{
    color: {DANGER};
    border: 1px solid #5a2a2c;
    background: #2a1a1b;
}}
QPushButton#Danger:hover {{
    background: #3a2022;
}}
QPushButton#Ghost {{
    background: transparent;
    border: 1px solid {BORDER};
    color: {MUTED};
    padding: 4px 10px;
}}
QPushButton#Ghost:hover {{
    color: {TEXT};
    background: {ELEVATED};
}}
QPushButton:disabled {{
    color: #6a6a72;
    background: #202024;
    border-color: #2a2a30;
}}
QCheckBox {{
    spacing: 8px;
}}
QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid {BORDER};
    background: {ELEVATED};
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
}}
QCheckBox::indicator:disabled {{
    background: #202024;
}}
QProgressBar {{
    background: {ELEVATED};
    border: none;
    border-radius: 4px;
    height: 8px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 4px;
}}
QPlainTextEdit#Console {{
    background: {CONSOLE_BG};
    border: 1px solid {BORDER};
    border-radius: 8px;
    font-family: "SF Mono", "Menlo", "Monaco", monospace;
    font-size: 11px;
    color: #cfcfd6;
    selection-background-color: #3a3a44;
}}
QPlainTextEdit {{
    background: {ELEVATED};
    border: 1px solid {BORDER};
    border-radius: 8px;
    selection-background-color: #3a3a44;
}}
QScrollArea {{
    border: none;
    background: transparent;
}}
QScrollArea > QWidget > QWidget {{
    background: transparent;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #3a3a42;
    min-height: 24px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical:hover {{
    background: #4a4a54;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: #3a3a42;
    min-width: 24px;
    border-radius: 5px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QSlider::groove:horizontal {{
    height: 4px;
    background: #2c2c33;
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 7px;
    background: {ACCENT};
}}
QSlider::handle:horizontal:hover {{
    background: {ACCENT_HOVER};
}}
QSplitter::handle {{
    background: {BORDER};
    height: 1px;
}}
QTabWidget::pane {{
    border: 1px solid {BORDER};
    border-radius: 8px;
    background: {CARD};
    top: -1px;
}}
QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 8px 16px;
    border: none;
}}
QTabBar::tab:selected {{
    color: {ACCENT};
    border-bottom: 2px solid {ACCENT};
}}
QTabBar::tab:hover {{
    color: {TEXT};
}}
QStatusBar {{
    background: {SURFACE};
    color: {MUTED};
    border-top: 1px solid {BORDER};
}}
QToolTip {{
    background: {ELEVATED};
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 4px;
}}
QListWidget {{
    background: {ELEVATED};
    border: 1px solid {BORDER};
    border-radius: 6px;
}}
QListWidget::item {{
    padding: 4px 6px;
}}
QListWidget::item:selected {{
    background: {ACCENT_SOFT};
    color: {ACCENT};
}}
"""
