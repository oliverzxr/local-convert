"""Graphite surfaces with a precise blue and jade identity accent."""

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

STYLE = """
QWidget#workspace { background: #15191f; }
QLabel#title { font-size: 25px; font-weight: 700; color: #f1f4f8; }
QLabel#brandIcon { background: transparent; }
QLabel[heading="true"] { font-size: 15px; font-weight: 700; color: #f1f4f8; }
QLabel[muted="true"] { color: #aab6c6; }
QLabel#notice { color: #d8c7a8; padding: 8px 0 0 0; }
QLabel#details { color: #c2cddb; }
QFrame#rule { background: #303844; max-height: 1px; min-height: 1px; }
QFrame#sidebar { background: #1b212a; border: 1px solid #343e4b; border-radius: 7px; }
QPushButton, QComboBox, QSpinBox {
    background: #242c36; color: #e8edf5; border: 1px solid #3c485a; border-radius: 5px;
    min-height: 22px; padding: 6px 10px;
}
QPushButton:hover, QComboBox:hover, QSpinBox:hover { background: #313c4b; }
QPushButton:focus, QComboBox:focus, QSpinBox:focus, QTableWidget:focus {
    border: 1px solid #9bbdff;
}
QCheckBox:focus { color: #a9c7ff; }
QPushButton:disabled, QComboBox:disabled, QSpinBox:disabled {
    color: #8e99ab; background: #20252e; border-color: #343d4b;
}
QPushButton#convert {
    color: #f4f7ff; background: #315f9c; font-weight: 700;
    border-color: #6185ba; padding: 7px 18px; min-width: 122px;
}
QPushButton#convert:hover { background: #3d70ae; }
QPushButton#convert:focus { border-color: #cbddff; }
QPushButton#convert:disabled { color: #a0aec5; background: #27354d; border-color: #465778; }
QPushButton#drop {
    background: #191f27; color: #e0e8f7; font-size: 15px; font-weight: 600;
    border: 1px dashed #62738c; border-radius: 7px;
}
QPushButton#drop:hover { background: #232c3a; border-color: #84a5df; }
QPushButton#drop:focus { border-color: #b7cfff; }
QTableWidget {
    background: #191f27; alternate-background-color: #1d242d;
    border: 1px solid #343e4b; border-radius: 5px;
}
QTableWidget::item { padding: 5px 8px; }
QHeaderView::section {
    background: #242c36; color: #c8d3df; padding: 9px 8px;
    border: 0; border-bottom: 1px solid #3a4657; font-weight: 600;
}
QLineEdit {
    background: #171c23; border: 1px solid #3b485b; border-radius: 5px;
    min-height: 23px; padding: 5px 8px; color: #dce5f3;
}
QLineEdit:focus { border-color: #9bbdff; }
QProgressBar { background: #2a3342; border: 0; border-radius: 3px; max-height: 6px; }
QProgressBar::chunk { background: #719fe7; border-radius: 3px; }
"""


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    for role, color in {
        QPalette.ColorRole.Window: "#15191f",
        QPalette.ColorRole.WindowText: "#e8edf5",
        QPalette.ColorRole.Base: "#1b2029",
        QPalette.ColorRole.AlternateBase: "#242b37",
        QPalette.ColorRole.Text: "#e8edf5",
        QPalette.ColorRole.Button: "#252c37",
        QPalette.ColorRole.ButtonText: "#e8edf5",
        QPalette.ColorRole.Highlight: "#385985",
        QPalette.ColorRole.HighlightedText: "#ffffff",
        QPalette.ColorRole.PlaceholderText: "#99a7bb",
        QPalette.ColorRole.ToolTipBase: "#252c37",
        QPalette.ColorRole.ToolTipText: "#f1f4f8",
    }.items():
        palette.setColor(role, QColor(color))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor("#98a4b6"))
    palette.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor("#98a4b6"))
    app.setPalette(palette)
    font = QFont(app.font())
    font.setFamily("Segoe UI")
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(STYLE)
