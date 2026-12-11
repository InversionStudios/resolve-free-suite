"""Dark Qt stylesheet built on the Linear design tokens.

Adapted for a desktop tool from the Linear analysis in awesome-design-md:
near-black canvas, a four-step surface ladder, hairline borders, one
lavender accent, and SF Pro typography.
"""

from __future__ import annotations

# Linear-inspired token ladder.
BG = "#010102"  # canvas
SURFACE = "#0f1011"  # surface-1: sidebar, cards
CARD = "#0f1011"  # surface-1
CARD_LIFT = "#141516"  # surface-2: hover / selected
ELEVATED = "#18191a"  # surface-3: inputs, wells
BORDER = "#23252a"  # hairline
BORDER_STRONG = "#34343a"  # hairline-strong
BORDER_TERTIARY = "#3e3e44"
TEXT = "#f7f8f8"  # ink
MUTED = "#8a8f98"  # ink-subtle
SUBTLE = "#62666d"  # ink-tertiary
ACCENT = "#5e6ad2"  # lavender-blue
ACCENT_HOVER = "#828fff"
ACCENT_PRESSED = "#5e69d1"
ACCENT_SOFT = "rgba(94, 106, 210, 0.16)"
DANGER = "#d24a4a"
SUCCESS = "#27a644"
CONSOLE_BG = "#010102"

APP_QSS = f"""
QWidget {{
    color: {TEXT};
    font-family: "SF Pro Text", "SF Pro Display", "-apple-system",
        "Helvetica Neue", "Helvetica", sans-serif;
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
    font-weight: 600;
    color: {TEXT};
}}
QLabel#BrandSub {{
    color: {MUTED};
    font-size: 11px;
}}
QLabel#StatusBadge {{
    background: {CARD_LIFT};
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 2px 8px;
    color: {MUTED};
    font-size: 10px;
}}
QLabel#BrandEyebrow {{
    color: {ACCENT};
    font-size: 10px;
    font-weight: 600;
}}
QListWidget#Nav {{
    background: transparent;
    border: none;
    outline: none;
}}
QListWidget#Nav::item {{
    padding: 8px 12px;
    margin: 1px 6px;
    border-radius: 6px;
    border-left: 2px solid transparent;
    color: {MUTED};
}}
QListWidget#Nav::item:hover {{
    background: {CARD_LIFT};
    color: {TEXT};
}}
QListWidget#Nav::item:selected {{
    background: {CARD_LIFT};
    color: {TEXT};
    border-left: 2px solid {ACCENT};
}}
QLabel#PageTitle {{
    font-size: 24px;
    font-weight: 600;
    color: {TEXT};
}}
QLabel#PageSubtitle {{
    color: {MUTED};
    font-size: 12px;
}}
QFrame#Card {{
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 12px;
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
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: {ACCENT};
    selection-color: #ffffff;
    min-height: 18px;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border: 1px solid {ACCENT};
}}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
    color: {SUBTLE};
    background: #111213;
}}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background: {ELEVATED};
    border: 1px solid {BORDER_STRONG};
    border-radius: 8px;
    selection-background-color: {ACCENT_SOFT};
    selection-color: {TEXT};
    outline: none;
    padding: 4px;
}}
QPushButton {{
    background: {CARD_LIFT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 500;
}}
QPushButton:hover {{
    background: #1c1d1f;
    border-color: {BORDER_STRONG};
}}
QPushButton:pressed {{
    background: {ELEVATED};
}}
QPushButton#Primary {{
    background: {ACCENT};
    color: #ffffff;
    font-weight: 600;
    border: 1px solid {ACCENT};
}}
QPushButton#Primary:hover {{
    background: {ACCENT_HOVER};
    border-color: {ACCENT_HOVER};
}}
QPushButton#Primary:pressed {{
    background: {ACCENT_PRESSED};
}}
QPushButton#Danger {{
    color: {DANGER};
    border: 1px solid #4a2a2c;
    background: #1c1415;
}}
QPushButton#Danger:hover {{
    background: #261a1c;
    border-color: #6a3336;
}}
QPushButton#Ghost {{
    background: transparent;
    border: 1px solid {BORDER};
    color: {MUTED};
    padding: 5px 10px;
    font-weight: 400;
}}
QPushButton#Ghost:hover {{
    color: {TEXT};
    background: {CARD_LIFT};
    border-color: {BORDER_STRONG};
}}
QPushButton:disabled {{
    color: {SUBTLE};
    background: #141516;
    border-color: {BORDER};
}}
QCheckBox {{
    spacing: 8px;
    color: {TEXT};
}}
QCheckBox::indicator {{
    width: 14px;
    height: 14px;
    border-radius: 4px;
    border: 1px solid {BORDER_STRONG};
    background: {ELEVATED};
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
}}
QCheckBox::indicator:disabled {{
    background: #141516;
}}
QProgressBar {{
    background: {ELEVATED};
    border: none;
    border-radius: 3px;
    height: 6px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 3px;
}}
QPlainTextEdit#Console {{
    background: {CONSOLE_BG};
    border: 1px solid {BORDER};
    border-radius: 12px;
    font-family: "SF Mono", "Menlo", "Monaco", monospace;
    font-size: 11px;
    color: #d0d6e0;
    selection-background-color: #2a2c31;
}}
QPlainTextEdit {{
    background: {ELEVATED};
    border: 1px solid {BORDER};
    border-radius: 8px;
    selection-background-color: {ACCENT_SOFT};
    color: {TEXT};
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
    width: 9px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_STRONG};
    min-height: 24px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: {BORDER_TERTIARY};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar:horizontal {{
    background: transparent;
    height: 9px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {BORDER_STRONG};
    min-width: 24px;
    border-radius: 4px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}
QSlider::groove:horizontal {{
    height: 3px;
    background: {BORDER_STRONG};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 6px;
    background: {TEXT};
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
    border-radius: 10px;
    background: {CARD};
    top: -1px;
}}
QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 8px 14px;
    border: none;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{
    color: {TEXT};
    border-bottom: 2px solid {ACCENT};
}}
QTabBar::tab:hover {{
    color: {TEXT};
}}
QStatusBar {{
    background: {BG};
    color: {SUBTLE};
    border-top: 1px solid {BORDER};
    font-size: 11px;
}}
QStatusBar::item {{
    border: none;
}}
QToolTip {{
    background: {CARD_LIFT};
    color: {TEXT};
    border: 1px solid {BORDER_STRONG};
    border-radius: 6px;
    padding: 5px 8px;
}}
QListWidget {{
    background: {ELEVATED};
    border: 1px solid {BORDER};
    border-radius: 8px;
    outline: none;
}}
QListWidget::item {{
    padding: 5px 8px;
    border-radius: 4px;
}}
QListWidget::item:selected {{
    background: {ACCENT_SOFT};
    color: {TEXT};
}}
"""
