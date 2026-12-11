"""Semantic, accessible color themes for the desktop workspace."""

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from .branding import asset_path

SPACING = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 20, "2xl": 24, "3xl": 32}
RADII = {"small": 4, "control": 6, "drop": 8, "panel": 9, "progress": 2}
TYPE_SIZE = {"body": 9.5, "title": 21, "workspace": 24, "section": 15}

THEMES = {
    "dark": {
        "canvas": "#101012",
        "surface": "#1D1D21",
        "raised": "#25252A",
        "input": "#151518",
        "border": "#303036",
        "border_strong": "#494850",
        "text": "#F4F4F5",
        "muted": "#A4A3AE",
        "accent": "#A99AF8",
        "accent_hover": "#B9AEFC",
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
        "canvas": "#F5F5F7",
        "surface": "#FFFFFF",
        "raised": "#F0EFF4",
        "input": "#FFFFFF",
        "border": "#D8D7DF",
        "border_strong": "#B8B6C2",
        "text": "#19191E",
        "muted": "#62616B",
        "accent": "#6556C8",
        "accent_hover": "#5748BB",
        "accent_text": "#FFFFFF",
        "hover": "#EBE9F2",
        "selected": "#F0EDFD",
        "success": "#247547",
        "warning": "#8C610D",
        "danger": "#B42332",
        "success_bg": "#ECF8F0",
        "warning_bg": "#FFF6E4",
        "danger_bg": "#FFF0F0",
        "footer": "#FAFAFC",
    },
}


def _stylesheet(colors: dict[str, str], mode: str) -> str:
    up_arrow = asset_path(f"localconvert-spin-up-{mode}.png").resolve().as_posix()
    down_arrow = asset_path(f"localconvert-spin-down-{mode}.png").resolve().as_posix()
    return f"""
QWidget#workspace {{ background: {colors["canvas"]}; color: {colors["text"]}; }}
QLabel {{ color: {colors["text"]}; }}
QLabel#title {{ font-size: {TYPE_SIZE["title"]}px; font-weight: 650; }}
QLabel#workspaceTitle {{ font-size: {TYPE_SIZE["workspace"]}px; font-weight: 650; }}
QLabel[heading="true"] {{ font-size: {TYPE_SIZE["section"]}px; font-weight: 650; }}
QLabel[muted="true"] {{ color: {colors["muted"]}; }}
QLabel#privacy {{ color: {colors["success"]}; }}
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
QScrollArea#settingsScroll {{ background: transparent; border: 0; }}
QScrollArea#settingsScroll QWidget#sidebar {{ background: {colors["surface"]}; }}
QFrame#statusBar {{ background: {colors["footer"]}; border: 0; }}
QPushButton, QComboBox, QSpinBox, QLineEdit {{
    background: {colors["input"]}; color: {colors["text"]};
    border: 1px solid {colors["border"]}; border-radius: {RADII["control"]}px;
    min-height: 28px; padding: 5px 9px;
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
QComboBox::drop-down {{ border: 0; width: 25px; }}
QSpinBox::up-button, QSpinBox::down-button {{
    background: {colors["raised"]}; border: 0; width: 18px;
    subcontrol-origin: border;
}}
QSpinBox::up-button {{
    subcontrol-position: top right;
    border-left: 1px solid {colors["border"]}; border-top-right-radius: {RADII["control"]}px;
}}
QSpinBox::down-button {{
    subcontrol-position: bottom right;
    border-left: 1px solid {colors["border"]}; border-top: 1px solid {colors["border"]};
    border-bottom-right-radius: {RADII["control"]}px;
}}
QSpinBox::up-arrow {{ image: url("{up_arrow}"); width: 8px; height: 6px; }}
QSpinBox::down-arrow {{ image: url("{down_arrow}"); width: 8px; height: 6px; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {colors["hover"]}; }}
QComboBox QAbstractItemView {{
    background: {colors["surface"]}; color: {colors["text"]};
    border: 1px solid {colors["border"]}; selection-background-color: {colors["selected"]};
    selection-color: {colors["text"]}; outline: 0; padding: 4px;
}}
QPushButton#convert {{
    color: {colors["accent_text"]}; background: {colors["accent"]}; border: 0;
    font-weight: 650; padding: 8px 18px; min-width: 170px; min-height: 34px;
}}
QPushButton#convert:hover {{ background: {colors["accent_hover"]}; }}
QPushButton#convert:focus {{ border: 2px solid {colors["text"]}; }}
QPushButton#convert:disabled {{
    color: {colors["muted"]}; background: {colors["raised"]}; border: 1px solid {colors["border"]};
}}
QPushButton#secondary, QToolButton#themeToggle, QToolButton#settingsMenu {{
    background: {colors["raised"]}; border: 1px solid {colors["border"]};
}}
QToolButton#themeToggle, QToolButton#settingsMenu {{
    min-width: 32px; max-width: 32px; min-height: 32px;
}}
QToolButton#themeToggle:hover, QToolButton#settingsMenu:hover {{
    background: {colors["hover"]}; border-color: {colors["border_strong"]};
}}
QToolButton#advancedToggle {{
    color: {colors["muted"]}; background: transparent; border: 0;
    border-top: 1px solid {colors["border"]}; text-align: left; padding: 10px 0 4px;
    font-weight: 600;
}}
QToolButton#advancedToggle:hover {{ color: {colors["text"]}; }}
QToolButton#drop {{
    color: {colors["text"]}; background: {colors["canvas"]};
    border: 1px dashed {colors["border_strong"]}; border-radius: {RADII["drop"]}px;
    padding: 26px; font-size: 14px; font-weight: 600;
}}
QToolButton#drop:hover {{ background: {colors["selected"]}; border-color: {colors["accent"]}; }}
QToolButton#drop:focus {{ border: 2px solid {colors["accent"]}; }}
QCheckBox {{ color: {colors["text"]}; spacing: 8px; }}
QCheckBox:focus {{ color: {colors["accent"]}; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {colors["border_strong"]};
    border-radius: {RADII["small"]}px; background: {colors["input"]}; }}
QCheckBox::indicator:hover {{ border-color: {colors["accent"]}; }}
QCheckBox::indicator:checked {{ background: {colors["accent"]}; border-color: {colors["accent"]}; }}
QTableWidget {{
    background: {colors["surface"]}; alternate-background-color: {colors["canvas"]};
    border: 0; gridline-color: {colors["border"]}; selection-background-color: {colors["selected"]};
    selection-color: {colors["text"]}; outline: 0;
}}
QTableWidget::item {{ padding: 4px 7px; border-bottom: 1px solid {colors["border"]}; }}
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
QMenu::item {{ padding: 7px 26px 7px 10px; border-radius: {RADII["small"]}px; }}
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
"""


def apply_theme(app: QApplication, mode: str = "dark") -> None:
    """Apply one of the semantic themes to the Qt application."""
    if mode not in THEMES:
        raise ValueError(f"Unsupported theme: {mode}")

    colors = THEMES[mode]
    app.setStyle("Fusion")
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
        QPalette.ColorRole.Link: colors["accent"],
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
