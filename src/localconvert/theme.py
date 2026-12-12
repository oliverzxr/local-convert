"""Semantic, accessible color themes and reusable layout tokens."""

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from .branding import asset_path

SPACING = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 20, "2xl": 24, "3xl": 32}
RADII = {"small": 4, "control": 7, "drop": 10, "panel": 10, "progress": 3}
TYPE_SIZE = {"body": 10, "title": 20, "section": 14}

THEMES = {
    "dark": {
        "canvas": "#101012",
        "surface": "#1D1D21",
        "raised": "#25252A",
        "input": "#16161A",
        "border": "#303036",
        "border_strong": "#4A4952",
        "text": "#F4F4F5",
        "muted": "#A4A3AE",
        "accent": "#A99AF8",
        "accent_hover": "#B9AEFC",
        "link": "#B9AEFC",
        "link_hover": "#D1C8FF",
        "accent_text": "#17141F",
        "hover": "#2B2A31",
        "selected": "#302A47",
        "success": "#8AC7A2",
        "warning": "#E5BD79",
        "danger": "#E4868F",
        "success_bg": "#1C2A21",
        "warning_bg": "#2A2519",
        "danger_bg": "#342326",
        "footer": "#17171A",
    },
    "light": {
        "canvas": "#E8E8EE",
        "surface": "#F4F4F7",
        "raised": "#E2E2E9",
        "input": "#E8E8EF",
        "border": "#D2D2DD",
        "border_strong": "#9998A6",
        "text": "#24232B",
        "muted": "#656570",
        "accent": "#6954C5",
        "accent_hover": "#5A45B6",
        "link": "#5A45B6",
        "link_hover": "#4E3B9E",
        "accent_text": "#FFFFFF",
        "hover": "#E6E4EF",
        "selected": "#EAE6FA",
        "success": "#247547",
        "warning": "#8C610D",
        "danger": "#B42332",
        "success_bg": "#ECF8F0",
        "warning_bg": "#FFF6E4",
        "danger_bg": "#FFF0F0",
        "footer": "#EEEEF3",
    },
}


def _stylesheet(colors: dict[str, str], mode: str) -> str:
    spin_up = asset_path(f"lucide/spin-up-{mode}.svg").as_posix()
    spin_down = asset_path(f"lucide/spin-down-{mode}.svg").as_posix()
    return f"""
QWidget#workspace {{ background: {colors["canvas"]}; color: {colors["text"]}; }}
QLabel {{ color: {colors["text"]}; }}
QLabel#title {{ font-size: {TYPE_SIZE["title"]}px; font-weight: 650; }}
QLabel[heading="true"] {{ font-size: {TYPE_SIZE["section"]}px; font-weight: 650; }}
QLabel[muted="true"] {{ color: {colors["muted"]}; }}
QLabel#privacy {{ color: {colors["success"]}; }}
QLabel#emptyHint {{ color: {colors["muted"]}; }}
QLabel#notice {{
    color: {colors["muted"]}; background: {colors["warning_bg"]};
    border-left: 3px solid {colors["warning"]}; border-radius: {RADII["small"]}px;
    padding: 9px 10px;
}}
QLabel#details {{ color: {colors["muted"]}; background: {colors["raised"]};
    border-radius: {RADII["control"]}px; padding: 9px 10px; }}
QFrame#rule {{ background: {colors["border"]}; max-height: 1px; min-height: 1px; border: 0; }}
QFrame#queuePanel, QFrame#sidebar {{
    background: {colors["surface"]}; border: 1px solid {colors["border"]};
    border-radius: {RADII["panel"]}px;
}}
QFrame#toolbar {{ background: transparent; border: 0; }}
QFrame#emptyDrop {{ background: {colors["canvas"]}; border: 1px dashed {colors["border_strong"]};
    border-radius: {RADII["drop"]}px; }}
QFrame#emptyDrop[dragActive="true"] {{ border: 2px solid {colors["accent"]};
    background: {colors["selected"]}; }}
QScrollArea#settingsScroll {{ background: transparent; border: 0; }}
QScrollArea#settingsScroll QWidget#sidebar {{ background: {colors["surface"]}; }}
QFrame#statusBar {{ background: {colors["footer"]}; border: 0; }}
QPushButton, QComboBox, QSpinBox, QLineEdit {{
    background: {colors["input"]}; color: {colors["text"]};
    border: 1px solid {colors["border"]}; border-radius: {RADII["control"]}px;
    min-height: 30px; padding: 5px 10px;
}}
QPushButton:hover, QComboBox:hover, QSpinBox:hover, QLineEdit:hover {{
    background: {colors["hover"]}; border-color: {colors["border_strong"]};
}}
QPushButton:pressed, QToolButton:pressed {{ background: {colors["selected"]}; }}
QPushButton:focus, QComboBox:focus, QSpinBox:focus, QLineEdit:focus,
QTableWidget:focus, QToolButton:focus {{ border: 1px solid {colors["accent"]}; }}
QPushButton:disabled, QComboBox:disabled, QSpinBox:disabled, QLineEdit:disabled {{
    color: {colors["muted"]}; background: {colors["raised"]}; border-color: {colors["border"]};
}}
QComboBox {{ padding-right: 34px; }}
QComboBox::drop-down {{
    subcontrol-origin: border; subcontrol-position: top right; width: 30px;
    border: 0; border-left: 1px solid {colors["border"]};
    border-top-right-radius: {RADII["control"]}px;
    border-bottom-right-radius: {RADII["control"]}px; background: {colors["raised"]};
}}
QComboBox#anchoredComboBox::down-arrow {{ image: none; }}
QToolButton#comboChevron {{ background: transparent; border: 0; padding: 0;
    min-height: 0; min-width: 0; border-top-right-radius: {RADII["control"]}px;
    border-bottom-right-radius: {RADII["control"]}px; }}
QToolButton#comboChevron:hover {{ background: {colors["hover"]}; }}
QComboBox QAbstractItemView {{
    background: {colors["surface"]}; color: {colors["text"]};
    border: 1px solid {colors["border"]}; selection-background-color: {colors["selected"]};
    selection-color: {colors["text"]}; outline: 0; padding: 4px;
}}
QComboBox QAbstractItemView::item {{ min-height: 32px; padding: 5px 8px; }}
QFrame#formatPopup {{ background: {colors["surface"]}; border: 1px solid {colors["border"]};
    border-radius: {RADII["control"]}px; }}
QLineEdit#formatPopupSearch {{ min-height: 30px; }}
QToolButton#formatSearchClear {{ color: {colors["muted"]}; background: transparent;
    border: 0; min-height: 28px; min-width: 28px; padding: 2px; }}
QToolButton#formatSearchClear:hover {{ color: {colors["text"]};
    background: {colors["hover"]}; border-radius: {RADII["small"]}px; }}
QListWidget#formatPopupList {{ background: transparent; border: 0; outline: 0; padding: 2px; }}
QListWidget#formatPopupList::item {{ min-height: 32px; padding: 4px 8px;
    border-radius: {RADII["small"]}px; }}
QListWidget#formatPopupList::item:hover {{ background: {colors["hover"]}; }}
QListWidget#formatPopupList::item:selected {{ background: {colors["selected"]};
    color: {colors["text"]}; }}
QTabWidget::pane {{ border: 1px solid {colors["border"]}; border-radius: {RADII["control"]}px;
    top: -1px; }}
QTabBar::tab {{ color: {colors["muted"]}; background: transparent; padding: 8px 12px;
    border: 0; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {colors["text"]}; border-bottom-color: {colors["accent"]}; }}
QTabBar::tab:hover:!selected {{ color: {colors["text"]}; background: {colors["hover"]}; }}
QGroupBox {{ border: 1px solid {colors["border"]}; border-radius: {RADII["control"]}px;
    margin-top: 10px; padding: 10px 12px 12px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 5px;
    color: {colors["muted"]}; }}
QSpinBox::up-button, QSpinBox::down-button {{
    background: {colors["raised"]}; border: 0; width: 18px; subcontrol-origin: border;
}}
QSpinBox::up-button {{ subcontrol-position: top right;
    border-left: 1px solid {colors["border"]}; border-top-right-radius: {RADII["control"]}px; }}
QSpinBox::down-button {{ subcontrol-position: bottom right;
    border-left: 1px solid {colors["border"]}; border-top: 1px solid {colors["border"]};
    border-bottom-right-radius: {RADII["control"]}px; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {colors["hover"]}; }}
QSpinBox::up-arrow {{ image: url("{spin_up}"); width: 10px; height: 10px; }}
QSpinBox::down-arrow {{ image: url("{spin_down}"); width: 10px; height: 10px; }}
QPushButton#primary, QPushButton#convert {{
    color: {colors["accent_text"]}; background: {colors["accent"]}; border: 0;
    font-weight: 650; padding: 8px 16px; min-height: 34px;
}}
QPushButton#primary:hover, QPushButton#convert:hover {{ background: {colors["accent_hover"]}; }}
QPushButton#primary:focus, QPushButton#convert:focus {{ border: 2px solid {colors["text"]}; }}
QPushButton#convert {{ min-width: 160px; }}
QPushButton#primary:disabled, QPushButton#convert:disabled {{
    color: {colors["muted"]}; background: {colors["raised"]}; border: 1px solid {colors["border"]};
}}
QToolButton#toolbarPrimary, QToolButton#toolbarSecondary, QToolButton#toolbarDanger,
QToolButton#settingsButton {{
    background: {colors["raised"]}; border: 1px solid {colors["border"]};
    border-radius: {RADII["control"]}px; padding: 5px 9px; min-height: 30px;
}}
QToolButton#toolbarPrimary {{ background: {colors["selected"]}; border-color: {colors["accent"]};
    color: {colors["text"]}; }}
QToolButton#toolbarDanger {{ color: {colors["danger"]}; }}
QToolButton#toolbarPrimary:hover, QToolButton#toolbarSecondary:hover,
QToolButton#settingsButton:hover {{
    background: {colors["hover"]}; border-color: {colors["border_strong"]};
}}
QToolButton#toolbarDanger:hover {{ color: {colors["danger"]}; background: {colors["danger_bg"]};
    border-color: {colors["danger"]}; }}
QToolButton#linkButton {{ color: {colors["link"]}; background: transparent; border: 0;
    padding: 4px 8px; min-height: 26px; }}
QToolButton#linkButton:hover {{ color: {colors["link_hover"]}; background: {colors["hover"]};
    border-radius: {RADII["small"]}px; }}
QToolButton#aboutAuthorLink {{ color: {colors["link"]}; background: transparent;
    border: 1px solid transparent; border-radius: {RADII["small"]}px;
    padding: 2px 4px; min-height: 26px; font-weight: 600; }}
QToolButton#aboutAuthorLink:hover {{ color: {colors["link_hover"]};
    background: {colors["hover"]}; }}
QToolButton#aboutAuthorLink:focus {{ border-color: {colors["accent"]}; }}
QToolButton#aboutAuthorLink:pressed {{ background: {colors["selected"]}; }}
QPushButton#aboutAction {{ min-height: 34px; padding: 7px 10px; font-weight: 600; }}
QPushButton#aboutAction[primaryLink="true"] {{
    background: {colors["selected"]}; border-color: {colors["accent"]}; }}
QPushButton#aboutAction[primaryLink="true"]:hover {{
    background: {colors["hover"]}; border-color: {colors["accent_hover"]}; }}
QPushButton#qualityPreset {{ min-height: 25px; padding: 4px 7px; font-size: 9pt; }}
QPushButton#qualityPreset:checked {{ color: {colors["accent_text"]}; background: {colors["accent"]};
    border-color: {colors["accent"]}; }}
QPushButton#qualityPreset:focus {{ border: 1px solid {colors["accent"]}; }}
QToolButton#advancedToggle {{
    color: {colors["muted"]}; background: transparent; border: 0;
    border-top: 1px solid {colors["border"]}; text-align: left; padding: 10px 0 4px;
    font-weight: 600;
}}
QToolButton#advancedToggle:hover {{ color: {colors["text"]}; }}
QCheckBox {{ color: {colors["text"]}; spacing: 8px; }}
QCheckBox:focus {{ color: {colors["accent"]}; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {colors["border_strong"]};
    border-radius: {RADII["small"]}px; background: {colors["input"]}; }}
QCheckBox::indicator:hover {{ border-color: {colors["accent"]}; }}
QCheckBox::indicator:checked {{ background: {colors["accent"]}; border-color: {colors["accent"]}; }}
QSlider::groove:horizontal {{ height: 4px; background: {colors["border"]}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {colors["accent"]}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 14px; margin: -5px 0; border-radius: 7px;
    background: {colors["text"]}; border: 2px solid {colors["accent"]}; }}
QSlider::handle:horizontal:hover {{ background: {colors["accent_hover"]}; }}
QTableWidget {{
    background: {colors["surface"]}; alternate-background-color: {colors["canvas"]};
    border: 0; gridline-color: {colors["border"]}; selection-background-color: {colors["selected"]};
    selection-color: {colors["text"]}; outline: 0;
}}
QTableWidget::item {{ padding: 3px 6px; border-bottom: 1px solid {colors["border"]}; }}
QTableWidget::item:hover {{ background: {colors["hover"]}; }}
QTableWidget::item:selected {{ background: {colors["selected"]}; }}
QHeaderView::section {{
    background: {colors["surface"]}; color: {colors["muted"]}; padding: 7px 8px;
    border: 0; border-bottom: 1px solid {colors["border"]}; font-size: 9pt; font-weight: 600;
}}
QProgressBar {{ background: {colors["raised"]}; border: 0; border-radius: {RADII["progress"]}px;
    max-height: 5px; min-height: 5px; text-align: center; }}
QProgressBar::chunk {{ background: {colors["accent"]}; border-radius: {RADII["progress"]}px; }}
QMenu {{ background: {colors["surface"]}; color: {colors["text"]};
    border: 1px solid {colors["border"]}; padding: 5px; }}
QMenu::item {{ padding: 8px 28px 8px 10px; border-radius: {RADII["small"]}px; min-height: 22px; }}
QMenu::item:selected {{ background: {colors["selected"]}; }}
QMenu::separator {{ height: 1px; background: {colors["border"]}; margin: 5px 6px; }}
QToolTip {{ color: {colors["text"]}; background: {colors["surface"]};
    border: 1px solid {colors["border"]}; padding: 5px 7px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{
    background: {colors["border_strong"]}; border-radius: {RADII["small"]}px; min-height: 26px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent; height: 0;
}}
QDialog {{ background: {colors["surface"]}; }}
"""


def apply_theme(app: QApplication, mode: str = "dark") -> None:
    """Apply semantic tokens while leaving the system's native Qt style active."""
    if mode not in THEMES:
        raise ValueError(f"Unsupported theme: {mode}")

    colors = THEMES[mode]
    palette = QPalette()
    role_colors = {
        QPalette.ColorRole.Window: colors["canvas"],
        QPalette.ColorRole.WindowText: colors["text"],
        QPalette.ColorRole.Base: colors["input"],
        QPalette.ColorRole.AlternateBase: colors["surface"],
        QPalette.ColorRole.Text: colors["text"],
        QPalette.ColorRole.Button: colors["raised"],
        QPalette.ColorRole.ButtonText: colors["text"],
        QPalette.ColorRole.Highlight: colors["selected"],
        QPalette.ColorRole.HighlightedText: colors["text"],
        QPalette.ColorRole.PlaceholderText: colors["muted"],
        QPalette.ColorRole.ToolTipBase: colors["surface"],
        QPalette.ColorRole.ToolTipText: colors["text"],
        QPalette.ColorRole.Link: colors["link"],
    }
    for role, value in role_colors.items():
        palette.setColor(role, QColor(value))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(colors["danger"]))
    app.setPalette(palette)

    font = QFont(app.font())
    families = QFontDatabase.families()
    if "Segoe UI Variable" in families:
        font.setFamily("Segoe UI Variable")
    elif "Segoe UI" in families:
        font.setFamily("Segoe UI")
    elif "Noto Sans" in families:
        font.setFamily("Noto Sans")
    font.setPointSizeF(TYPE_SIZE["body"])
    app.setFont(font)
    app.setStyleSheet(_stylesheet(colors, mode))
