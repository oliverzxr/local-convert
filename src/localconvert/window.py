"""Desktop workspace for building and converting a queue of images."""

from __future__ import annotations

import logging
import os
import sys
import time
from html import escape
from pathlib import Path

from PIL import Image
from PySide6.QtCore import (
    QEvent,
    QLocale,
    QPoint,
    QSettings,
    QSize,
    QStandardPaths,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QDesktopServices,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QIntValidator,
    QKeySequence,
    QResizeEvent,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .branding import asset_path
from .conversion import Settings
from .core import (
    INPUT_FORMATS,
    MAX_TIFF_SIDE,
    Format,
    Issue,
    Options,
    Result,
    Summary,
    has_tiff_deflate,
    output_formats,
)
from .icons import FILE_ICONS, file_type_icon, lucide_icon
from .jobs import ConversionJob, ScanJob
from .media import AUDIO, find_tools
from .registry import (
    CATEGORIES,
    DOC_IDS,
    FILES,
    IMAGE_IDS,
    ROUTES,
    SLIDE_IDS,
    SUFFIXES,
    Probe,
    targets,
)
from .strings import TRANSLATIONS
from .theme import SPACING, THEMES, apply_theme

HEADERS = ("name", "format", "original", "output", "status")
logger = logging.getLogger(__name__)
POPULAR_FORMATS = {
    "images": ("JPEG", "PNG", "WEBP", "TIFF", "BMP"),
    "pdf": ("PDF",),
    "documents": ("DOCX", "PDF", "ODT", "TXT", "RTF"),
    "tables": ("XLSX", "CSV", "ODS"),
    "audio": ("MP3", "WAV", "FLAC", "AAC"),
    "video": ("MP4", "WEBM", "MKV", "MOV"),
}


class SearchPopup(QFrame):
    """Native Qt popup surface for a searchable format selector."""

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            event.accept()
            return
        super().keyPressEvent(event)


class AnchoredComboBox(QComboBox):
    """Combo box with a Lucide chevron and a popup placed against its current geometry."""

    def __init__(self, parent: QWidget | None = None, *, searchable: bool = False) -> None:
        super().__init__(parent)
        self.searchable = searchable
        self.setObjectName("anchoredComboBox")
        self._icon_mode = "dark"
        self.setView(QListView(self))
        self.view().setUniformItemSizes(True)
        self.view().setMouseTracking(True)
        self.view().setIconSize(QSize(18, 18))
        self.setMaxVisibleItems(10)
        self.chevron = QToolButton(self)
        self.chevron.setObjectName("comboChevron")
        self.chevron.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chevron.setAutoRaise(True)
        self.chevron.setAccessibleName("Expand options")
        self.chevron.clicked.connect(self.showPopup)
        self.set_icon_mode(self._icon_mode)
        self._position_chevron()
        self._popular_targets: set[str] = set()
        self._popular_title = "Popular formats"
        self._other_title = "Other formats"
        self._no_results_title = "No formats found"
        self._search_placeholder = ""
        self._search_clear_label = ""

    def _build_search_popup(self) -> None:
        self.search_popup = SearchPopup(
            self, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
        )
        self.search_popup.setObjectName("formatPopup")
        self.search_popup.installEventFilter(self)
        popup_layout = QVBoxLayout(self.search_popup)
        popup_layout.setContentsMargins(8, 8, 8, 8)
        popup_layout.setSpacing(6)
        search_row = QWidget(self.search_popup)
        search_layout = QHBoxLayout(search_row)
        search_layout.setContentsMargins(0, 0, 0, 0)
        search_layout.setSpacing(4)
        self.search_edit = QLineEdit(search_row)
        self.search_edit.setObjectName("formatPopupSearch")
        self.search_edit.setPlaceholderText(self._search_placeholder)
        self.search_edit.setToolTip(self._search_placeholder)
        self.search_edit.setAccessibleName(self._search_placeholder)
        self.search_edit.installEventFilter(self)
        search_layout.addWidget(self.search_edit, 1)
        self.search_clear = QToolButton(search_row)
        self.search_clear.setObjectName("formatSearchClear")
        self.search_clear.setAutoRaise(True)
        self.search_clear.setFixedSize(32, 32)
        self.search_clear.setAccessibleName(self._search_clear_label)
        self.search_clear.setToolTip(self._search_clear_label)
        self.search_clear.setIcon(lucide_icon("x", self._icon_mode, 13))
        self.search_clear.setIconSize(QSize(13, 13))
        self.search_clear.hide()
        self.search_clear.clicked.connect(self.search_edit.clear)
        self.search_edit.textChanged.connect(lambda text: self.search_clear.setVisible(bool(text)))
        search_layout.addWidget(self.search_clear)
        popup_layout.addWidget(search_row)
        self.popup_list = QListWidget(self.search_popup)
        self.popup_list.setObjectName("formatPopupList")
        self.popup_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.popup_list.setUniformItemSizes(False)
        self.popup_list.setMaximumHeight(360)
        self.popup_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.popup_list.installEventFilter(self)
        self.popup_list.itemClicked.connect(self._activate_popup_item)
        popup_layout.addWidget(self.popup_list)
        self.search_edit.textChanged.connect(self._refresh_search_popup)

    def set_search_labels(self, popular: str, other: str, no_results: str) -> None:
        self._popular_title = popular
        self._other_title = other
        self._no_results_title = no_results
        if hasattr(self, "popup_list"):
            self._refresh_search_popup()

    def set_popular_targets(self, targets: set[str]) -> None:
        self._popular_targets = targets
        if hasattr(self, "popup_list"):
            self._refresh_search_popup()

    def set_search_accessibility(self, placeholder: str, clear_label: str) -> None:
        self._search_placeholder = placeholder
        self._search_clear_label = clear_label
        if hasattr(self, "search_edit"):
            self.search_edit.setPlaceholderText(placeholder)
            self.search_edit.setToolTip(placeholder)
            self.search_edit.setAccessibleName(placeholder)
            self.search_clear.setAccessibleName(clear_label)
            self.search_clear.setToolTip(clear_label)

    def clear_search(self) -> None:
        if hasattr(self, "search_edit"):
            self.search_edit.clear()

    def _refresh_search_popup(self) -> None:
        if not self.searchable or not hasattr(self, "popup_list"):
            return
        query = self.search_edit.text().strip().casefold()
        popular: list[int] = []
        other: list[int] = []
        for index in range(self.count()):
            target = self.itemData(index)
            label = self.itemText(index)
            aliases = {str(target).casefold(), label.casefold()}
            if target == "JPEG":
                aliases.update(("jpg", "jpeg"))
            if query and not any(query in alias for alias in aliases):
                continue
            (popular if target in self._popular_targets else other).append(index)

        self.popup_list.clear()
        for title, indexes in ((self._popular_title, popular), (self._other_title, other)):
            if not indexes:
                continue
            heading = QListWidgetItem(title)
            heading.setFlags(Qt.ItemFlag.ItemIsEnabled)
            heading.setForeground(QColor(THEMES[self._icon_mode]["muted"]))
            heading.setBackground(QColor(THEMES[self._icon_mode]["raised"]))
            font = QFont(self.font())
            font.setWeight(QFont.Weight.DemiBold)
            heading.setFont(font)
            heading.setSizeHint(QSize(0, 26))
            self.popup_list.addItem(heading)
            for index in indexes:
                item = QListWidgetItem(self.itemIcon(index), self.itemText(index))
                item.setData(Qt.ItemDataRole.UserRole, self.itemData(index))
                tooltip = self.itemData(index, Qt.ItemDataRole.ToolTipRole)
                if tooltip:
                    item.setToolTip(str(tooltip))
                item.setSizeHint(QSize(0, 36))
                self.popup_list.addItem(item)
                if self.itemData(index) == self.currentData():
                    item.setSelected(True)
                    self.popup_list.setCurrentItem(item)

        if self.popup_list.count() == 0:
            empty = QListWidgetItem(self._no_results_title)
            empty.setFlags(Qt.ItemFlag.NoItemFlags)
            empty.setSizeHint(QSize(0, 36))
            self.popup_list.addItem(empty)
        content_height = sum(
            self.popup_list.item(index).sizeHint().height()
            for index in range(self.popup_list.count())
        )
        self.popup_list.setFixedHeight(min(360, max(36, content_height + 4)))
        if self.search_popup.isVisible():
            QTimer.singleShot(0, lambda popup=self.search_popup: self._position_popup(popup))

    def _activate_popup_item(self, item: QListWidgetItem) -> None:
        target = item.data(Qt.ItemDataRole.UserRole)
        if target is None:
            return
        index = self.findData(target)
        if index >= 0:
            self.setCurrentIndex(index)
            self.hidePopup()

    def _focus_popup_result(self) -> None:
        fallback = None
        for index in range(self.popup_list.count()):
            item = self.popup_list.item(index)
            if item.flags() & Qt.ItemFlag.ItemIsSelectable:
                fallback = fallback or item
                if item.data(Qt.ItemDataRole.UserRole) == self.currentData():
                    self.popup_list.setCurrentItem(item)
                    break
        else:
            if fallback is None:
                self.search_edit.setFocus(Qt.FocusReason.TabFocusReason)
                return
            self.popup_list.setCurrentItem(fallback)
        self.popup_list.setFocus(Qt.FocusReason.TabFocusReason)

    def _activate_current_popup_item(self) -> None:
        item = self.popup_list.currentItem()
        if item is not None:
            self._activate_popup_item(item)

    def set_icon_mode(self, mode: str) -> None:
        self._icon_mode = mode
        self.chevron.setIcon(lucide_icon("chevron-down", mode, 14))
        self.chevron.setIconSize(QSize(14, 14))
        search_clear = getattr(self, "search_clear", None)
        if search_clear is not None:
            search_clear.setIcon(lucide_icon("x", mode, 12))
            search_clear.setIconSize(QSize(12, 12))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._position_chevron()

    def _position_chevron(self) -> None:
        width = 30
        self.chevron.setGeometry(self.width() - width - 1, 1, width, max(1, self.height() - 2))
        self.chevron.raise_()

    def showPopup(self) -> None:
        if self.searchable:
            if not hasattr(self, "search_popup"):
                self._build_search_popup()
            self.clear_search()
            self._refresh_search_popup()
            self.search_popup.show()
            QTimer.singleShot(0, lambda popup=self.search_popup: self._position_popup(popup))
            application = QApplication.instance()
            if application is not None:
                application.installEventFilter(self)
            self.search_edit.setFocus(Qt.FocusReason.PopupFocusReason)
            return
        super().showPopup()
        application = QApplication.instance()
        if application is not None:
            application.installEventFilter(self)
        QTimer.singleShot(0, self._place_popup)

    def _place_popup(self) -> None:
        popup = self.view().window()
        self._position_popup(popup)

    def _position_popup(self, popup: QWidget) -> None:
        application = QGuiApplication.instance()
        screen = (
            QGuiApplication.screenAt(self.mapToGlobal(self.rect().center()))
            or self.screen()
            or (application.primaryScreen() if application is not None else None)
        )
        if popup is self or screen is None or not popup.isVisible():
            return

        available = screen.availableGeometry()
        origin = self.mapToGlobal(QPoint(0, 0))
        popup_width = min(
            available.width(),
            max(min(self.width(), available.width()), min(480, popup.sizeHint().width())),
        )
        popup_height = min(max(self.height(), popup.sizeHint().height()), 420, available.height())
        popup.resize(popup_width, popup_height)

        below = origin.y() + self.height() + 2
        above = origin.y() - popup_height - 2
        room_below = available.bottom() + 1 - below
        room_above = origin.y() - available.top() - 2
        if room_below >= popup_height:
            y = below
        elif room_above >= popup_height:
            y = above
        elif room_below >= room_above:
            y = min(max(available.top(), below), available.bottom() + 1 - popup_height)
        else:
            y = min(max(available.top(), above), available.bottom() + 1 - popup_height)
        y = min(max(available.top(), y), available.bottom() + 1 - popup_height)
        x = min(max(available.left(), origin.x()), available.right() + 1 - popup_width)
        popup.move(x, y)

    def hidePopup(self) -> None:
        if self.searchable:
            if not hasattr(self, "search_popup"):
                return
            application = QApplication.instance()
            if application is not None:
                application.removeEventFilter(self)
            visible = self.search_popup.isVisible()
            if visible:
                self.search_popup.hide()
                self.setFocus(Qt.FocusReason.PopupFocusReason)
            return
        application = QApplication.instance()
        if application is not None:
            application.removeEventFilter(self)
        super().hidePopup()

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        if (
            self.searchable
            and hasattr(self, "search_popup")
            and watched is self.search_popup
            and event.type() == QEvent.Type.Hide
        ):
            application = QApplication.instance()
            if application is not None:
                application.removeEventFilter(self)
        if self.searchable and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Escape:
                self.hidePopup()
                return True
            if watched is self.search_edit and key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                self._focus_popup_result()
                return True
            if watched is self.search_edit and key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._focus_popup_result()
                self._activate_current_popup_item()
                return True
            if watched is self.popup_list and key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._activate_current_popup_item()
                return True
        if event.type() == QEvent.Type.MouseButtonPress and isinstance(watched, QWidget):
            popup = (
                self.search_popup
                if self.searchable and hasattr(self, "search_popup")
                else self.view().window()
            )
            inside_combo = watched is self or self.isAncestorOf(watched)
            inside_popup = watched is popup or popup.isAncestorOf(watched)
            if popup.isVisible() and not (inside_combo or inside_popup):
                if self.searchable:
                    popup.hide()
                    application = QApplication.instance()
                    if application is not None:
                        application.removeEventFilter(self)
                    return False
                self.hidePopup()
        return super().eventFilter(watched, event)


class QualityInput(QLineEdit):
    """Compact numeric JPEG quality field synchronized with the range slider."""

    valueChanged = Signal(int)

    def __init__(self, value: int = 85, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._last_valid = value
        self.setValidator(QIntValidator(1, 100, self))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedWidth(50)
        self.setText(str(value))
        self.textChanged.connect(self._text_changed)
        self.editingFinished.connect(self._restore_if_incomplete)

    def value(self) -> int:
        return self._last_valid

    def setValue(self, value: int) -> None:
        value = min(100, max(1, int(value)))
        if value != self._last_valid or self.text() != str(value):
            self.setText(str(value))

    @Slot(str)
    def _text_changed(self, text: str) -> None:
        if text.isdecimal() and 1 <= int(text) <= 100:
            value = int(text)
            if value != self._last_valid:
                self._last_valid = value
                self.valueChanged.emit(value)

    @Slot()
    def _restore_if_incomplete(self) -> None:
        if not self.text().isdecimal() or not 1 <= int(self.text()) <= 100:
            self.setText(str(self._last_valid))


class FormatOptionsStack(QStackedWidget):
    """Size the format settings region from its active page, not hidden pages."""

    def sizeHint(self) -> QSize:
        widget = self.currentWidget()
        return widget.sizeHint() if widget is not None else super().sizeHint()

    def minimumSizeHint(self) -> QSize:
        widget = self.currentWidget()
        return widget.minimumSizeHint() if widget is not None else super().minimumSizeHint()


class ThirdPartyLicensesDialog(QDialog):
    """Offline, selectable viewer for bundled license and attribution documents."""

    def __init__(self, parent: QWidget, language: str, document_name: str | None = None) -> None:
        super().__init__(parent)
        self.language = language
        text = TRANSLATIONS[language]
        self.setWindowTitle(
            text["about_license"] if document_name == "LICENSE" else text["about_notices"]
        )
        self.setMinimumSize(640, 480)
        layout = QVBoxLayout(self)
        self.document_selector = AnchoredComboBox()
        self.document_selector.set_icon_mode(getattr(parent, "theme_mode", "dark"))
        self.document_selector.setAccessibleName(text["license_document_selector"])
        layout.addWidget(self.document_selector)
        self.viewer = QTextBrowser()
        self.viewer.setOpenExternalLinks(False)
        self.viewer.setOpenLinks(False)
        self.viewer.setReadOnly(True)
        layout.addWidget(self.viewer, 1)
        root = (
            Path(sys.executable).resolve().parent
            if getattr(sys, "frozen", False)
            else Path(__file__).resolve().parents[2]
        )
        documents = [
            (root / "LICENSE", "LICENSE"),
            (root / "THIRD_PARTY_NOTICES.md", "THIRD_PARTY_NOTICES.md"),
        ]
        license_root = root / "licenses"
        if license_root.is_dir():
            documents.extend((path, path.name) for path in sorted(license_root.glob("*.txt")))
        self.documents = documents
        for path, title in documents:
            self.document_selector.addItem(title, path)
        self.document_selector.currentIndexChanged.connect(self._load_document)
        selected = next(
            (index for index, (_path, title) in enumerate(documents) if title == document_name),
            0,
        )
        self.document_selector.setCurrentIndex(selected)
        self._load_document(selected)
        close = QPushButton(text["close"])
        close.setObjectName("primary")
        close.clicked.connect(self.accept)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)

    @Slot(int)
    def _load_document(self, index: int) -> None:
        if not 0 <= index < len(self.documents):
            return
        path, title = self.documents[index]
        try:
            self.viewer.setMarkdown(path.read_text(encoding="utf-8"))
        except OSError:
            self.viewer.setPlainText(
                f"{title}\n\n{TRANSLATIONS[self.language]['license_unavailable']}"
            )


class PreferencesDialog(QDialog):
    languageChanged = Signal(str)
    appearanceChanged = Signal(str)
    qualityChanged = Signal(int)
    destinationModeChanged = Signal(str)
    customDestinationChanged = Signal(str)
    resetRequested = Signal()

    SECTIONS = ("general", "appearance", "conversion", "components", "about")

    def __init__(self, window: MainWindow, initial_section: str = "general") -> None:
        super().__init__(window)
        self.window = window
        self.language = window.language
        self.theme_mode = window.theme_mode
        self.appearance_mode = window.appearance_mode
        self.setMinimumSize(820, 320)
        self.resize(820, 360)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs, 1)
        self._build_general()
        self._build_appearance()
        self._build_conversion()
        self._build_components()
        self._build_about()

        footer = QHBoxLayout()
        footer.addStretch()
        self.close_button = QPushButton()
        self.close_button.setObjectName("primary")
        self.close_button.clicked.connect(self.accept)
        footer.addWidget(self.close_button)
        layout.addLayout(footer)
        self.update_language(self.language)
        self.set_theme(self.theme_mode, self.appearance_mode)
        self.tabs.currentChanged.connect(self._fit_section)
        self.tabs.setCurrentIndex(self.SECTIONS.index(initial_section))
        self._fit_section(self.tabs.currentIndex())

    def t(self, key: str, **values: object) -> str:
        return TRANSLATIONS[self.language][key].format(**values)

    def _build_general(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 18, 16, 12)
        layout.setSpacing(14)
        form = QFormLayout()
        form.setVerticalSpacing(12)
        form.setHorizontalSpacing(18)
        self.language_label = QLabel()
        self.language_combo = AnchoredComboBox()
        self.language_combo.addItem("Português (Brasil)", "pt_BR")
        self.language_combo.addItem("English", "en")
        self.language_label.setBuddy(self.language_combo)
        form.addRow(self.language_label, self.language_combo)
        layout.addLayout(form)
        self.restore_defaults_button = QPushButton()
        self.restore_defaults_button.setObjectName("secondary")
        self.restore_defaults_button.clicked.connect(self.resetRequested)
        layout.addWidget(self.restore_defaults_button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()
        self.tabs.addTab(page, "")
        self.language_combo.currentIndexChanged.connect(self._language_changed)

    def _build_appearance(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 18, 16, 12)
        layout.setSpacing(14)
        form = QFormLayout()
        form.setVerticalSpacing(12)
        form.setHorizontalSpacing(18)
        self.appearance_label = QLabel()
        self.appearance_combo = AnchoredComboBox()
        for mode in ("system", "light", "dark"):
            self.appearance_combo.addItem("", mode)
        self.appearance_label.setBuddy(self.appearance_combo)
        form.addRow(self.appearance_label, self.appearance_combo)
        layout.addLayout(form)
        layout.addStretch()
        self.tabs.addTab(page, "")
        self.appearance_combo.currentIndexChanged.connect(self._appearance_changed)

    def _build_conversion(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 18, 16, 12)
        layout.setSpacing(14)
        form = QFormLayout()
        form.setVerticalSpacing(12)
        form.setHorizontalSpacing(18)
        self.default_quality_label = QLabel()
        self.default_quality = QSpinBox()
        self.default_quality.setRange(1, 100)
        self.default_quality.setSuffix(" %")
        self.default_quality.setValue(self.window.quality_value)
        self.default_quality_label.setBuddy(self.default_quality)
        form.addRow(self.default_quality_label, self.default_quality)
        self.destination_mode_label = QLabel()
        self.destination_mode_combo = AnchoredComboBox()
        for mode in ("localconvert", "source", "last", "custom"):
            self.destination_mode_combo.addItem("", mode)
        self.destination_mode_label.setBuddy(self.destination_mode_combo)
        form.addRow(self.destination_mode_label, self.destination_mode_combo)
        self.custom_destination_label = QLabel()
        self.custom_destination_path = ElidedPathEdit()
        self.custom_destination_path.set_path(
            Path(self.window.preferences.value("custom_destination", ""))
            if self.window.preferences.value("custom_destination", "")
            else self.window._default_destination()
        )
        self.custom_destination_choose = QPushButton()
        self.custom_destination_row = QWidget()
        custom_layout = QHBoxLayout(self.custom_destination_row)
        custom_layout.setContentsMargins(0, 0, 0, 0)
        custom_layout.addWidget(self.custom_destination_path, 1)
        custom_layout.addWidget(self.custom_destination_choose)
        self.custom_destination_label.setBuddy(self.custom_destination_path)
        form.addRow(self.custom_destination_label, self.custom_destination_row)
        layout.addLayout(form)
        self.quality_hint = muted()
        self.quality_hint.setWordWrap(True)
        layout.addWidget(self.quality_hint)
        layout.addStretch()
        self.tabs.addTab(page, "")
        self.default_quality.valueChanged.connect(self.qualityChanged)
        self.destination_mode_combo.currentIndexChanged.connect(self._destination_mode_changed)
        self.custom_destination_choose.clicked.connect(self._choose_custom_destination)
        self.custom_destination_row.setVisible(self.window.destination_mode == "custom")
        mode_index = self.destination_mode_combo.findData(self.window.destination_mode)
        self.destination_mode_combo.setCurrentIndex(max(0, mode_index))

    def _destination_mode_changed(self, _index: int) -> None:
        mode = self.destination_mode_combo.currentData()
        self.custom_destination_row.setVisible(mode == "custom")
        if mode in {"localconvert", "source", "last", "custom"}:
            self.destinationModeChanged.emit(mode)

    def _choose_custom_destination(self) -> None:
        current = self.custom_destination_path.accessibleDescription()
        path = QFileDialog.getExistingDirectory(
            self,
            self.t("custom_destination"),
            current or os.fspath(self.window._default_destination()),
        )
        if path:
            chosen = Path(path)
            self.custom_destination_path.set_path(chosen)
            self.customDestinationChanged.emit(os.fspath(chosen))

    def _build_components(self) -> None:
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setObjectName("componentsScroll")
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(12)

        self.dependencies_group = QGroupBox()
        form = QFormLayout(self.dependencies_group)
        form.setVerticalSpacing(10)
        form.setHorizontalSpacing(18)
        self.ffmpeg_status = QLabel()
        self.heif_status = QLabel()
        self.jxl_status = QLabel()
        self.component_indicators: dict[str, QLabel] = {}
        self.component_states: dict[str, str] = {}
        for label in (self.ffmpeg_status, self.heif_status, self.jxl_status):
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.RichText)
            label.setOpenExternalLinks(True)
        self.ffmpeg_label = QLabel()
        self.heif_label = QLabel("HEIC / HEIF")
        self.jxl_label = QLabel("JPEG XL")
        self.ffmpeg_row = self._component_status_row("ffmpeg", self.ffmpeg_status)
        self.heif_row = self._component_status_row("heif", self.heif_status)
        self.jxl_row = self._component_status_row("jxl", self.jxl_status)
        form.addRow(self.ffmpeg_label, self.ffmpeg_row)
        form.addRow(self.heif_label, self.heif_row)
        form.addRow(self.jxl_label, self.jxl_row)
        layout.addWidget(self.dependencies_group)

        self.formats_group = QGroupBox()
        formats_layout = QVBoxLayout(self.formats_group)
        self.image_input_formats = muted()
        self.image_output_formats = muted()
        self.office_output_formats = muted()
        self.media_formats = muted()
        self.component_note = muted()
        for label in (
            self.image_input_formats,
            self.image_output_formats,
            self.office_output_formats,
            self.media_formats,
            self.component_note,
        ):
            label.setWordWrap(True)
            formats_layout.addWidget(label)
        layout.addWidget(self.formats_group)
        layout.addStretch()
        scroll.setWidget(content)
        page_layout.addWidget(scroll)
        self.tabs.addTab(page, "")

    def _component_status_row(self, name: str, status: QLabel) -> QWidget:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)
        indicator = QLabel()
        indicator.setObjectName("componentStatusIcon")
        indicator.setFixedSize(16, 16)
        indicator.setAccessibleName(name)
        self.component_indicators[name] = indicator
        layout.addWidget(indicator, alignment=Qt.AlignmentFlag.AlignTop)
        layout.addWidget(status, 1)
        return row

    def _build_about(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 20, 28, 18)
        layout.setSpacing(9)
        self.about_logo = QLabel()
        self.about_logo.setObjectName("aboutLogo")
        self.about_logo.setAccessibleName("LocalConvert Transform")
        self.about_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.about_logo)
        self.about_name = QLabel("LocalConvert")
        self.about_name.setObjectName("title")
        self.about_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.about_version = muted()
        self.about_version.setText(f"v{__version__}")
        self.about_version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.about_name)
        layout.addWidget(self.about_version)
        self.about_description = QLabel()
        self.about_description.setWordWrap(True)
        self.about_description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.about_tagline = muted()
        self.about_tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.about_tagline)
        layout.addWidget(self.about_description)
        self.about_privacy = QLabel()
        self.about_privacy.setObjectName("details")
        self.about_privacy.setWordWrap(True)
        self.about_privacy.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.about_privacy)
        self.about_source = QLabel()
        self.about_source.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.about_source)
        self.about_author_row = QWidget()
        author_layout = QHBoxLayout(self.about_author_row)
        author_layout.setContentsMargins(0, 0, 0, 0)
        author_layout.setSpacing(3)
        author_layout.addStretch()
        self.about_author_prefix = QLabel()
        author_layout.addWidget(self.about_author_prefix)
        self.about_author_link = QToolButton()
        self.about_author_link.setObjectName("aboutAuthorLink")
        self.about_author_link.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.about_author_link.setAutoRaise(True)
        self.about_author_link.setIconSize(QSize(16, 16))
        self.about_author_link.clicked.connect(lambda _checked=False: self._open_author_profile())
        author_layout.addWidget(self.about_author_link)
        author_layout.addStretch()
        layout.addWidget(self.about_author_row)
        links = QHBoxLayout()
        self.about_actions_layout = links
        links.setSpacing(8)
        links.addStretch()
        self.repository_button = QPushButton()
        self.repository_button.setObjectName("aboutAction")
        self.repository_button.setProperty("primaryLink", True)
        self.repository_button.setMinimumHeight(36)
        self.repository_button.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.repository_button.setIconSize(QSize(16, 16))
        self.repository_button.clicked.connect(lambda _checked=False: self._open_repository())
        links.addWidget(self.repository_button)
        self.license_button = QPushButton()
        self.license_button.setObjectName("aboutAction")
        self.license_button.setMinimumHeight(36)
        self.license_button.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.license_button.setIconSize(QSize(16, 16))
        self.license_button.setIcon(lucide_icon("file-text", self.theme_mode, 16))
        self.license_button.clicked.connect(lambda _checked=False: self._show_licenses("LICENSE"))
        links.addWidget(self.license_button)
        self.notices_button = QPushButton()
        self.notices_button.setObjectName("aboutAction")
        self.notices_button.setMinimumHeight(36)
        self.notices_button.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.notices_button.setIconSize(QSize(16, 16))
        self.notices_button.setIcon(lucide_icon("file-text", self.theme_mode, 16))
        self.notices_button.clicked.connect(
            lambda _checked=False: self._show_licenses("THIRD_PARTY_NOTICES.md")
        )
        links.addWidget(self.notices_button)
        links.addStretch()
        layout.addLayout(links)
        layout.addStretch()
        self.tabs.addTab(page, "")
        self._refresh_component_status()

    def _refresh_component_status(self) -> None:
        text = TRANSLATIONS[self.language]
        tools = find_tools()
        ffmpeg_available = tools is not None
        self.ffmpeg_status.setText(
            text["component_ffmpeg_found"].format(path=escape(os.fspath(tools.ffmpeg.parent)))
            if tools
            else text["component_ffmpeg_missing"]
        )
        Image.init()
        extensions = Image.registered_extensions()
        heif_input = any(
            extensions.get(extension) in Image.OPEN for extension in (".heic", ".heif")
        )
        jxl_input = extensions.get(".jxl") in Image.OPEN
        image_outputs = {format_.value for format_ in output_formats()}
        heif_output = "HEIF" in image_outputs
        jxl_output = "JXL" in image_outputs
        heif_status = text["component_heif"].format(
            input=text["component_available"] if heif_input else text["component_missing"],
            output=text["component_available"] if heif_output else text["component_missing"],
        )
        if not (heif_input and heif_output):
            heif_status += (
                f' · <a href="https://pillow-heif.readthedocs.io/en/stable/installation.html">'
                f"{text['component_optional_info']}</a>"
            )
        jxl_status = text["component_jxl"].format(
            input=text["component_available"] if jxl_input else text["component_missing"],
            output=text["component_available"] if jxl_output else text["component_missing"],
        )
        if not (jxl_input and jxl_output):
            jxl_status += (
                f' · <a href="https://pypi.org/project/pillow-jxl-plugin/">'
                f"{text['component_optional_info']}</a>"
            )
        self.heif_status.setText(heif_status)
        self.jxl_status.setText(jxl_status)
        self._set_component_state("ffmpeg", "available" if ffmpeg_available else "missing")
        self._set_component_state("heif", self._component_state(heif_input, heif_output))
        self._set_component_state("jxl", self._component_state(jxl_input, jxl_output))
        image_inputs = sorted({name for name in INPUT_FORMATS})
        self.image_input_formats.setText(
            text["component_image_inputs"].format(
                label=text["supported_image_inputs"], formats=", ".join(image_inputs)
            )
        )
        self.image_output_formats.setText(
            text["component_image_outputs"].format(
                formats=", ".join(sorted(image_outputs)) or text["component_missing"]
            )
        )
        office_targets = set().union(
            *(route.outputs for route in ROUTES if route.engine in {"Text/Office", "csv/openpyxl"})
        )
        office_names = sorted(FILES[target].name for target in office_targets if target in FILES)
        self.office_output_formats.setText(
            text["component_office_outputs"].format(formats=", ".join(office_names))
        )
        self.media_formats.setText(
            text["component_media_note"] if tools else text["component_media_outputs"]
        )
        self.component_note.setText(text["component_note"])

    @staticmethod
    def _component_state(input_available: bool, output_available: bool) -> str:
        if input_available and output_available:
            return "available"
        if input_available or output_available:
            return "partial"
        return "missing"

    def _set_component_state(self, name: str, state: str) -> None:
        self.component_states[name] = state
        indicator = self.component_indicators[name]
        tone, icon = {
            "available": ("success", "circle-check"),
            "partial": ("warning", "triangle-exclamation-point"),
            "missing": ("muted", "circle-x"),
        }[state]
        indicator.setPixmap(lucide_icon(icon, self.theme_mode, 15, tone).pixmap(15, 15))
        indicator.setAccessibleName(TRANSLATIONS[self.language][f"component_{state}"])
        indicator.setToolTip(TRANSLATIONS[self.language][f"component_{state}"])

    def _open_repository(self) -> None:
        QDesktopServices.openUrl(QUrl("https://github.com/oliverzxr/local-convert"))

    def _open_author_profile(self) -> None:
        QDesktopServices.openUrl(QUrl("https://github.com/oliverzxr"))

    def _show_licenses(self, document_name: str | None = None) -> None:
        dialog = ThirdPartyLicensesDialog(self, self.language, document_name)
        dialog.exec()

    def _language_changed(self, _index: int) -> None:
        language = self.language_combo.currentData()
        if language in TRANSLATIONS:
            self.update_language(language)
            self.languageChanged.emit(language)

    def _appearance_changed(self, _index: int) -> None:
        appearance = self.appearance_combo.currentData()
        if appearance in {"system", "light", "dark"}:
            self.appearanceChanged.emit(appearance)

    def update_language(self, language: str) -> None:
        if language not in TRANSLATIONS:
            return
        self.language = language
        text = TRANSLATIONS[language]
        self.setWindowTitle(text["settings_menu"])
        old = self.language_combo.blockSignals(True)
        self.language_combo.setCurrentIndex(self.language_combo.findData(language))
        self.language_combo.blockSignals(old)
        self.language_label.setText(text["language"])
        self.appearance_label.setText(text["appearance"])
        for index, key in enumerate(("theme_system", "theme_light", "theme_dark")):
            self.appearance_combo.setItemText(index, text[key])
        self.default_quality_label.setText(text["default_quality"])
        self.destination_mode_label.setText(text["default_destination"])
        self.custom_destination_label.setText(text["custom_destination"])
        self.custom_destination_choose.setText(text["choose"])
        for index, key in enumerate(
            (
                "destination_localconvert",
                "destination_source",
                "destination_last",
                "destination_custom",
            )
        ):
            self.destination_mode_combo.setItemText(index, text[key])
        self.quality_hint.setText(text["quality_persistence_tip"])
        self.tabs.setTabText(0, text["settings_general"])
        self.tabs.setTabText(1, text["settings_appearance"])
        self.tabs.setTabText(2, text["settings_conversion"])
        self.tabs.setTabText(3, text["settings_components"])
        self.tabs.setTabText(4, text["about"])
        self.dependencies_group.setTitle(text["components_dependencies"])
        self.formats_group.setTitle(text["supported_formats"])
        self.ffmpeg_label.setText("FFmpeg / FFprobe")
        self._refresh_component_status()
        self.about_description.setText(text["about_description"])
        self.about_tagline.setText(text["tagline"])
        self.about_privacy.setText(text["about_privacy"])
        self.about_source.setText(text["about_open_source"])
        self.about_author_prefix.setText(text["about_author_prefix"])
        self.about_author_link.setText(text["about_author"])
        self.about_author_link.setAccessibleName(text["about_author_link"])
        self.about_author_link.setToolTip(text["about_author_link"])
        self.repository_button.setText(text["about_repository_button"])
        self.repository_button.setAccessibleName(text["about_github"])
        self.license_button.setText(text["about_license"])
        self.notices_button.setText(text["about_notices"])
        self.restore_defaults_button.setText(text["restore_defaults"])
        for combo in (self.language_combo, self.appearance_combo, self.destination_mode_combo):
            combo.chevron.setAccessibleName(text["expand_options"])
        self.close_button.setText(text["close"])

    def set_theme(self, theme_mode: str, appearance_mode: str) -> None:
        self.theme_mode = theme_mode
        self.appearance_mode = appearance_mode
        asset = "localconvert-light.png" if theme_mode == "light" else "localconvert.png"
        self.about_logo.setPixmap(QIcon(str(asset_path(asset))).pixmap(46, 46))
        github_mark = "github-mark.svg" if theme_mode == "light" else "github-mark-white.svg"
        github_icon = QIcon(str(asset_path(github_mark)))
        self.repository_button.setIcon(github_icon)
        self.about_author_link.setIcon(github_icon)
        for button in (self.license_button, self.notices_button):
            button.setIcon(lucide_icon("file-text", theme_mode, 16))
        for combo in (self.language_combo, self.appearance_combo, self.destination_mode_combo):
            combo.set_icon_mode(theme_mode)
        for name, state in self.component_states.items():
            self._set_component_state(name, state)
        old = self.appearance_combo.blockSignals(True)
        self.appearance_combo.setCurrentIndex(self.appearance_combo.findData(appearance_mode))
        self.appearance_combo.blockSignals(old)

    def show_section(self, section_name: str) -> None:
        if section_name in self.SECTIONS:
            self.tabs.setCurrentIndex(self.SECTIONS.index(section_name))

    @Slot(int)
    def _fit_section(self, index: int) -> None:
        if not 0 <= index < self.tabs.count():
            return
        layout = self.layout()
        margins = layout.contentsMargins()
        chrome = (
            self.tabs.tabBar().sizeHint().height()
            + self.close_button.sizeHint().height()
            + layout.spacing() * 2
            + margins.top()
            + margins.bottom()
        )
        target_height = self.tabs.widget(index).sizeHint().height() + chrome
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            target_height = min(target_height, screen.availableGeometry().height() - 48)
        target_height = max(360, target_height)
        if target_height > self.height():
            self.resize(self.width(), target_height)


def section(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setProperty("heading", True)
    return label


def muted() -> QLabel:
    label = QLabel()
    label.setProperty("muted", True)
    return label


def rule() -> QFrame:
    frame = QFrame()
    frame.setObjectName("rule")
    return frame


def plain_tooltip(text: str) -> str:
    lines = "<br>".join(escape(line) for line in text.splitlines())
    return f"<qt>{lines}</qt>" if lines else ""


class ElidedPathEdit(QLineEdit):
    """Show long output paths compactly while keeping the full path accessible."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._path = ""
        self.setReadOnly(True)

    def set_path(self, path: Path) -> None:
        self._path = os.fspath(path)
        self.setToolTip(plain_tooltip(self._path))
        self.setAccessibleDescription(self._path)
        self._update_display()

    def clear_path(self) -> None:
        self._path = ""
        self.setToolTip("")
        self.setAccessibleDescription("")
        self._update_display()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._update_display()

    def _update_display(self) -> None:
        available = max(0, self.contentsRect().width() - 16)
        display = QFontMetrics(self.font()).elidedText(
            self._path, Qt.TextElideMode.ElideMiddle, available
        )
        self.setText(display)
        self.setCursorPosition(0)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.preferences = QSettings("LocalConvert", "LocalConvert")
        self.preferences.setFallbacksEnabled(False)
        stored_language = self.preferences.value("language", "")
        self.language = (
            stored_language
            if stored_language in TRANSLATIONS
            else "pt_BR"
            if QLocale.system().name().startswith("pt")
            else "en"
        )
        self.appearance_mode = self.preferences.value("appearance", "system")
        if self.appearance_mode not in {"system", "dark", "light"}:
            self.appearance_mode = "system"
        self.theme_mode = self._resolve_appearance(self.appearance_mode)
        apply_theme(QApplication.instance(), self.theme_mode)
        legacy_remember_destination = self.preferences.value(
            "remember_destination", False, type=bool
        )
        remembered_path = self.preferences.value("destination", "")
        self.destination_mode = self.preferences.value("destination_mode", "localconvert")
        if self.destination_mode not in {"localconvert", "source", "last", "custom"}:
            self.destination_mode = "localconvert"
        if legacy_remember_destination and remembered_path:
            self.destination_mode = "last"
            self.preferences.setValue("last_destination", remembered_path)
            self.preferences.setValue("destination_mode", "last")
        self.destination = self._preferred_destination(remembered_path)
        self.destination_override = False
        try:
            stored_quality = int(self.preferences.value("jpeg_quality", 85))
        except (TypeError, ValueError):
            stored_quality = 85
        self.quality_value = min(100, max(1, stored_quality))
        self.setWindowTitle("LocalConvert")
        self.setWindowIcon(QIcon(str(asset_path("localconvert.png"))))
        self.setAcceptDrops(True)
        self.resize(1080, 700)
        self.setMinimumSize(980, 640)

        self.locale = QLocale(self.language)
        self.rows: dict[str, int] = {}
        self.sources: list[Path] = []
        self.probes: dict[Path, Probe] = {}
        self.results: dict[Path, Result] = {}
        self.job: ScanJob | ConversionJob | None = None
        self.batch_sources: tuple[Path, ...] = ()
        self.batch_destination: Path | None = None
        self.current_source: Path | None = None
        self.batch_started_at: float | None = None
        self.batch_elapsed_seconds: float | None = None
        self.batch_done = False
        self.batch_cancelled = False
        self.closing = False
        self.feedback: tuple[str, dict[str, object]] | None = None
        self.preferences_dialog: PreferencesDialog | None = None
        self.preference_sync_timer = QTimer(self)
        self.preference_sync_timer.setSingleShot(True)
        self.preference_sync_timer.setInterval(350)
        self.preference_sync_timer.timeout.connect(self._sync_preferences)
        self.elapsed_timer = QTimer(self)
        self.elapsed_timer.setInterval(1000)
        self.elapsed_timer.timeout.connect(self._update_progress)

        root = QWidget()
        root.setObjectName("workspace")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(SPACING["xl"], SPACING["md"], SPACING["xl"], SPACING["md"])
        layout.setSpacing(SPACING["sm"])
        layout.addLayout(self._build_header())
        layout.addWidget(rule())
        content = QHBoxLayout()
        content.setSpacing(SPACING["md"])
        content.addWidget(self._build_queue(), 1)
        content.addWidget(self._build_settings())
        layout.addLayout(content, 1)
        layout.addWidget(rule())
        layout.addLayout(self._build_footer())
        self._refresh_destination_display()
        self._connect_controls()
        self._apply_theme(self.theme_mode)

    @staticmethod
    def _resolve_appearance(appearance: str) -> str:
        if appearance in THEMES:
            return appearance
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorScheme"):
            return "light" if hints.colorScheme() == Qt.ColorScheme.Light else "dark"
        return "dark"

    def t(self, key: str, **values: object) -> str:
        return TRANSLATIONS[self.language][key].format(**values)

    @staticmethod
    def _default_destination() -> Path:
        documents = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
        base = Path(documents) if documents else Path.home() / "Documents"
        return base / "LocalConvert"

    def _preferred_destination(self, legacy_path: str = "") -> Path | None:
        if self.destination_mode == "source":
            return None
        if self.destination_mode == "last":
            value = self.preferences.value("last_destination", legacy_path)
            if value:
                return Path(value)
        if self.destination_mode == "custom":
            value = self.preferences.value("custom_destination", "")
            if value:
                return Path(value)
        return self._default_destination()

    def _refresh_destination_display(self) -> None:
        if self.destination is not None:
            self.destination_text.set_path(self.destination)
        else:
            self.destination_text.clear_path()
            self.destination_text.setPlaceholderText(self.t("same_source_folder"))

    @Slot()
    def _sync_preferences(self) -> None:
        self.preferences.sync()

    def _build_header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(SPACING["sm"])
        self.brand_icon = QLabel()
        self.brand_icon.setObjectName("brandIcon")
        self.brand_icon.setPixmap(QIcon(str(asset_path("localconvert.png"))).pixmap(36, 36))
        self.brand_icon.setAccessibleName("LocalConvert")
        row.addWidget(self.brand_icon)
        title = QLabel("LocalConvert")
        title.setObjectName("title")
        self.subtitle = muted()
        titles = QVBoxLayout()
        titles.setSpacing(1)
        titles.addWidget(title)
        titles.addWidget(self.subtitle)
        row.addLayout(titles)
        row.addStretch()
        self.privacy_icon = QLabel()
        self.privacy_icon.setPixmap(
            lucide_icon("lock-keyhole", self.theme_mode, 15, "success").pixmap(15, 15)
        )
        row.addWidget(self.privacy_icon)
        self.privacy = muted()
        self.privacy.setObjectName("privacy")
        row.addWidget(self.privacy)
        row.addSpacing(SPACING["xs"])
        self.settings_button = QToolButton()
        self.settings_button.setObjectName("settingsButton")
        self.settings_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.settings_button.setIcon(lucide_icon("settings", self.theme_mode, 17))
        self.settings_button.setIconSize(QSize(18, 18))
        self.settings_button.setAccessibleName(self.t("settings_menu"))
        self.settings_button.setToolTip(self.t("settings_menu"))
        row.addWidget(self.settings_button)
        return row

    def _build_queue(self) -> QFrame:
        self.queue_panel = QFrame()
        self.queue_panel.setObjectName("queuePanel")
        self.queue_panel.setMinimumWidth(550)
        queue = QVBoxLayout(self.queue_panel)
        queue.setContentsMargins(SPACING["lg"], SPACING["md"], SPACING["lg"], SPACING["md"])
        queue.setSpacing(SPACING["sm"])
        heading = QHBoxLayout()
        self.queue_title = section()
        self.queue_count = muted()
        heading.addWidget(self.queue_title)
        heading.addStretch()
        heading.addWidget(self.queue_count)
        queue.addLayout(heading)
        self.toolbar_frame = QFrame()
        self.toolbar_frame.setObjectName("toolbar")
        toolbar = QHBoxLayout(self.toolbar_frame)
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(SPACING["xs"])
        self.add_files = QToolButton()
        self.add_files.setObjectName("toolbarPrimary")
        self.add_files.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.add_folder = QToolButton()
        self.add_folder.setObjectName("toolbarSecondary")
        self.add_folder.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.remove = QToolButton()
        self.remove.setObjectName("toolbarSecondary")
        self.remove.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.remove.setToolTip(self.t("remove"))
        self.clear = QToolButton()
        self.clear.setObjectName("toolbarDanger")
        self.clear.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.clear.setToolTip(self.t("clear"))
        self.clear.setAccessibleName(self.t("clear"))
        for button, icon_name in (
            (self.add_files, "file-plus"),
            (self.add_folder, "folder-plus"),
            (self.remove, "trash"),
            (self.clear, "circle-x"),
        ):
            button.setIcon(lucide_icon(icon_name, self.theme_mode, 17))
            button.setIconSize(QSize(17, 17))
        for button in (self.add_files, self.add_folder, self.remove, self.clear):
            toolbar.addWidget(button)
        toolbar.addStretch()
        self.selection_only = QCheckBox()
        self.selection_only.setVisible(False)
        toolbar.addWidget(self.selection_only)
        queue.addWidget(self.toolbar_frame)
        self.toolbar_frame.hide()

        self.table = QTableWidget(0, len(HEADERS))
        self.table.setAlternatingRowColors(False)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(36)
        header = self.table.horizontalHeader()
        header.setTextElideMode(Qt.TextElideMode.ElideRight)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column, width in enumerate((84, 82, 76, 108), start=1):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            header.resizeSection(column, width)
        header.setStretchLastSection(False)
        self.drop = QFrame()
        self.drop.setObjectName("emptyDrop")
        self.drop.setAcceptDrops(False)
        empty_layout = QVBoxLayout(self.drop)
        empty_layout.setContentsMargins(
            SPACING["3xl"], SPACING["2xl"], SPACING["3xl"], SPACING["2xl"]
        )
        empty_layout.setSpacing(SPACING["sm"])
        empty_layout.addStretch()
        self.empty_icon = QLabel()
        self.empty_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(self.empty_icon)
        self.empty_title = QLabel()
        self.empty_title.setObjectName("emptyTitle")
        self.empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_title.setProperty("heading", True)
        empty_layout.addWidget(self.empty_title)
        self.empty_hint = QLabel()
        self.empty_hint.setObjectName("emptyHint")
        self.empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_hint.setWordWrap(True)
        empty_layout.addWidget(self.empty_hint)
        empty_actions = QHBoxLayout()
        empty_actions.setSpacing(SPACING["sm"])
        empty_actions.addStretch()
        self.empty_add_files = QPushButton()
        self.empty_add_files.setObjectName("primary")
        self.empty_add_files.setIcon(lucide_icon("file-plus", self.theme_mode, 17))
        empty_actions.addWidget(self.empty_add_files)
        self.empty_add_folder = QToolButton()
        self.empty_add_folder.setObjectName("toolbarSecondary")
        self.empty_add_folder.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.empty_add_folder.setIcon(lucide_icon("folder-plus", self.theme_mode, 17))
        empty_actions.addWidget(self.empty_add_folder)
        empty_actions.addStretch()
        empty_layout.addLayout(empty_actions)
        self.supported_formats_button = QToolButton()
        self.supported_formats_button.setObjectName("linkButton")
        self.supported_formats_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.supported_formats_button.setIcon(lucide_icon("file-type", self.theme_mode, 15))
        empty_layout.addWidget(
            self.supported_formats_button, alignment=Qt.AlignmentFlag.AlignHCenter
        )
        empty_layout.addStretch()
        self.queue_stack = QStackedWidget()
        self.queue_stack.addWidget(self.drop)
        self.queue_stack.addWidget(self.table)
        queue.addWidget(self.queue_stack, 1)

        self.details = QLabel()
        self.details.setObjectName("details")
        self.details.setTextFormat(Qt.TextFormat.PlainText)
        self.details.setWordWrap(True)
        self.details.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        queue.addWidget(self.details)
        return self.queue_panel

    def _build_settings(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("sidebar")
        panel.setMinimumWidth(300)
        panel.setMaximumWidth(420)
        panel.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(SPACING["lg"], SPACING["sm"], SPACING["lg"], SPACING["sm"])
        layout.setSpacing(SPACING["sm"])
        self.settings_title = section()
        layout.addWidget(self.settings_title)
        self.settings_hint = muted()
        layout.addWidget(self.settings_hint)

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.setVerticalSpacing(SPACING["sm"])
        form.setHorizontalSpacing(SPACING["md"])
        self.category_label = QLabel()
        self.category = AnchoredComboBox()
        self.category.setAccessibleName(self.t("category"))
        self.category_label.setBuddy(self.category)
        form.addRow(self.category_label, self.category)
        self.format_label = QLabel()
        self.formats = AnchoredComboBox(searchable=True)
        self.formats.setAccessibleName(self.t("format"))
        self.format_label.setBuddy(self.formats)
        form.addRow(self.format_label, self.formats)
        self.option_label = QLabel()
        self.option_stack = FormatOptionsStack()
        self.option_stack.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self.quality = QualityInput(self.quality_value)
        self.quality_percent = QLabel("%")
        self.quality_percent.setProperty("muted", True)
        self.quality_slider = QSlider(Qt.Orientation.Horizontal)
        self.quality_slider.setRange(1, 100)
        self.quality_slider.setValue(self.quality_value)
        self.quality_slider.setAccessibleName(self.t("quality"))
        self.quality_slider.setToolTip(self.t("quality_tip"))
        quality_row = QHBoxLayout()
        quality_row.setContentsMargins(0, 0, 0, 0)
        quality_row.setSpacing(SPACING["sm"])
        quality_row.addWidget(self.quality_slider, 1)
        quality_row.addWidget(self.quality)
        quality_row.addWidget(self.quality_percent)
        self.quality_widget = QWidget()
        quality_layout = QVBoxLayout(self.quality_widget)
        quality_layout.setContentsMargins(0, 0, 0, 0)
        quality_layout.setSpacing(SPACING["xs"])
        quality_layout.addLayout(quality_row)
        self.quality_hint = muted()
        self.quality_hint.setWordWrap(True)
        quality_layout.addWidget(self.quality_hint)
        self.quality_presets_widget = QWidget()
        preset_layout = QHBoxLayout(self.quality_presets_widget)
        preset_layout.setContentsMargins(0, 0, 0, 0)
        preset_layout.setSpacing(SPACING["xs"])
        self.quality_presets: dict[int, QPushButton] = {}
        for value in (70, 85, 95):
            button = QPushButton()
            button.setObjectName("qualityPreset")
            button.setCheckable(True)
            button.clicked.connect(
                lambda _checked=False, preset=value: self.quality.setValue(preset)
            )
            self.quality_presets[value] = button
            preset_layout.addWidget(button)
        quality_layout.addWidget(self.quality_presets_widget)
        self.png_compression = QSpinBox()
        self.png_compression.setObjectName("pngCompression")
        self.png_compression.setRange(0, 9)
        self.png_compression.setValue(6)
        self.png_compression.setFixedHeight(34)
        self.png_compression.setMaximumWidth(100)
        self.png_widget = QWidget()
        png_layout = QVBoxLayout(self.png_widget)
        png_layout.setContentsMargins(0, 0, 0, 0)
        png_layout.setSpacing(SPACING["xs"])
        png_row = QHBoxLayout()
        png_row.setContentsMargins(0, 0, 0, 0)
        png_row.addWidget(self.png_compression)
        self.png_presets: dict[int, QPushButton] = {}
        for value in (1, 6, 9):
            button = QPushButton()
            button.setObjectName("qualityPreset")
            button.setCheckable(True)
            button.clicked.connect(
                lambda _checked=False, preset=value: self.png_compression.setValue(preset)
            )
            self.png_presets[value] = button
            png_row.addWidget(button)
        png_row.addStretch(1)
        png_layout.addLayout(png_row)
        self.png_hint = muted()
        self.png_hint.setWordWrap(True)
        png_layout.addWidget(self.png_hint)
        self.png_compression.valueChanged.connect(self._update_png_preset_state)
        self.tiff_compression = AnchoredComboBox()
        self.tiff_compression.setMaximumWidth(220)
        self.tiff_compression.setFixedHeight(34)
        if has_tiff_deflate():
            self.tiff_compression.addItem("", True)
        self.tiff_compression.addItem("", False)
        self.no_compression = muted()
        for widget in (
            self.quality_widget,
            self.png_widget,
            self.tiff_compression,
            self.no_compression,
        ):
            self.option_stack.addWidget(widget)
        layout.addLayout(form)
        layout.addWidget(self.option_label)
        layout.addWidget(self.option_stack)
        self.advanced_toggle = QToolButton()
        self.advanced_toggle.setObjectName("advancedToggle")
        self.advanced_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setIcon(lucide_icon("chevron-right", self.theme_mode, 15))
        layout.addWidget(self.advanced_toggle)
        self.advanced_panel = QWidget()
        advanced_layout = QVBoxLayout(self.advanced_panel)
        advanced_layout.setContentsMargins(0, 0, 0, 0)
        advanced_layout.setSpacing(7)
        self.advanced_form = QFormLayout()
        self.advanced_form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.advanced_form.setVerticalSpacing(SPACING["sm"])
        self.advanced_form.setHorizontalSpacing(SPACING["md"])
        self.dpi_label = QLabel()
        self.dpi = QSpinBox()
        self.dpi.setRange(36, 600)
        self.dpi.setValue(150)
        self.dpi.setFixedHeight(34)
        self.dpi_label.setBuddy(self.dpi)
        self.advanced_form.addRow(self.dpi_label, self.dpi)
        self.pages_label = QLabel()
        self.pages = QLineEdit()
        self.pages.setMaxLength(200)
        self.pages.setFixedHeight(34)
        self.pages_label.setBuddy(self.pages)
        self.advanced_form.addRow(self.pages_label, self.pages)
        self.bitrate_label = QLabel()
        self.bitrate = QSpinBox()
        self.bitrate.setRange(64, 320)
        self.bitrate.setValue(192)
        self.bitrate.setSuffix(" kb/s")
        self.bitrate.setFixedHeight(34)
        self.bitrate_label.setBuddy(self.bitrate)
        self.advanced_form.addRow(self.bitrate_label, self.bitrate)
        advanced_layout.addLayout(self.advanced_form)
        self.merge = QCheckBox()
        advanced_layout.addWidget(self.merge)
        self.lossless = QCheckBox()
        advanced_layout.addWidget(self.lossless)
        self.resize_check = QCheckBox()
        self.advanced_form.addRow(self.resize_check)
        self.max_side_label = QLabel()
        self.max_side = QSpinBox()
        self.max_side.setRange(1, MAX_TIFF_SIDE)
        self.max_side.setValue(2400)
        self.max_side.setSuffix(" px")
        self.max_side.setFixedHeight(34)
        self.max_side_label.setBuddy(self.max_side)
        self.advanced_form.addRow(self.max_side_label, self.max_side)
        self.advanced_panel.hide()
        layout.addWidget(self.advanced_panel)

        layout.addWidget(rule())
        self.destination_label = QLabel()
        self.destination_text = ElidedPathEdit()
        self.destination_label.setBuddy(self.destination_text)
        self.choose = QPushButton()
        self.choose.setObjectName("secondary")
        destination_row = QHBoxLayout()
        destination_row.setSpacing(6)
        destination_row.addWidget(self.destination_text, 1)
        destination_row.addWidget(self.choose)
        layout.addWidget(self.destination_label)
        layout.addLayout(destination_row)
        self.open_destination = QToolButton()
        self.open_destination.setObjectName("toolbarSecondary")
        self.open_destination.setFixedSize(36, 34)
        self.open_destination.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        destination_row.addWidget(self.open_destination)
        self.notice_summary = QLabel()
        self.notice_summary.setObjectName("notice")
        self.notice_summary.setTextFormat(Qt.TextFormat.PlainText)
        self.notice_summary.setWordWrap(True)
        layout.addWidget(self.notice_summary)
        self.notice = QLabel()
        self.notice.setObjectName("notice")
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.notice.setWordWrap(True)
        self.notice.hide()
        layout.addWidget(self.notice)
        self.notice_details = QToolButton()
        self.notice_details.setObjectName("linkButton")
        self.notice_details.setCheckable(True)
        self.notice_details.clicked.connect(self._toggle_notice_details)
        layout.addWidget(self.notice_details, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()
        scroll = QScrollArea()
        scroll.setObjectName("settingsScroll")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(350)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(panel)
        self.settings = panel
        return scroll

    def _build_footer(self) -> QHBoxLayout:
        footer = QHBoxLayout()
        footer.setSpacing(8)
        stats = QVBoxLayout()
        stats.setSpacing(5)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.size_summary = muted()
        self.size_summary.setTextFormat(Qt.TextFormat.PlainText)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setObjectName("conversionProgress")
        self.progress.hide()
        stats.addWidget(self.status)
        stats.addWidget(self.size_summary)
        stats.addWidget(self.progress)
        footer.addLayout(stats, 1)
        self.cancel = QPushButton()
        self.convert = QPushButton()
        self.convert.setObjectName("convert")
        footer.addWidget(self.cancel)
        footer.addWidget(self.convert)
        return footer

    def _connect_controls(self) -> None:
        self.settings_button.clicked.connect(lambda _checked=False: self._show_preferences())
        self.supported_formats_button.clicked.connect(lambda: self._show_preferences("components"))
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._system_appearance_changed)
        self.add_files.clicked.connect(self._select_files)
        self.empty_add_files.clicked.connect(self._select_files)
        self.empty_add_folder.clicked.connect(self._select_folder)
        self.add_folder.clicked.connect(self._select_folder)
        self.remove.clicked.connect(self._remove_selected)
        self.clear.clicked.connect(self._clear_queue)
        self.choose.clicked.connect(self._choose_destination)
        self.open_destination.clicked.connect(self._open_destination)
        self.convert.clicked.connect(self._start_batch)
        self.cancel.clicked.connect(self._cancel_batch)
        self.category.currentIndexChanged.connect(self._category_changed)
        self.formats.currentIndexChanged.connect(self._update_settings)
        self.lossless.toggled.connect(self._update_settings)
        self.resize_check.toggled.connect(self._update_settings)
        self.quality.valueChanged.connect(self.quality_slider.setValue)
        self.quality_slider.valueChanged.connect(self.quality.setValue)
        self.quality.valueChanged.connect(self._update_quality_preset_state)
        self.quality.valueChanged.connect(self._persist_quality)
        self.advanced_toggle.toggled.connect(self._toggle_advanced)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.customContextMenuRequested.connect(self._show_row_menu)
        self.table.cellDoubleClicked.connect(self._open_output_row)
        self.selection_only.toggled.connect(self._refresh_targets)
        self.remove_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Delete), self.table)
        self.remove_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.remove_shortcut.activated.connect(self._remove_selected)
        self.add_shortcut = QShortcut(QKeySequence("Ctrl+O"), self)
        self.add_shortcut.activated.connect(self._select_files)

    def _set_language(self, language: str) -> None:
        if language not in TRANSLATIONS:
            return
        self.preferences.setValue("language", language)
        self.preferences.sync()
        if language == self.language:
            return
        self.language = language
        self.locale = QLocale(self.language)
        self._translate()

    def _set_appearance(self, appearance: str) -> None:
        if appearance not in {"system", "light", "dark"}:
            return
        self.preferences.setValue("appearance", appearance)
        self.preferences.sync()
        if appearance == self.appearance_mode:
            return
        self.appearance_mode = appearance
        self._apply_theme(self._resolve_appearance(appearance))

    @Slot(object)
    def _system_appearance_changed(self, _scheme: object = None) -> None:
        if self.appearance_mode == "system":
            self._apply_theme(self._resolve_appearance("system"))

    def _apply_theme(self, mode: str) -> None:
        if mode not in THEMES:
            return
        self.theme_mode = mode
        apply_theme(QApplication.instance(), mode)
        icon = QIcon(
            str(asset_path("localconvert-light.png" if mode == "light" else "localconvert.png"))
        )
        self.setWindowIcon(icon)
        self.brand_icon.setPixmap(icon.pixmap(36, 36))
        self.privacy_icon.setPixmap(lucide_icon("lock-keyhole", mode, 15, "success").pixmap(15, 15))
        self.settings_button.setIcon(lucide_icon("settings", mode, 17))
        self._set_windows_titlebar(mode)
        self.advanced_toggle.setIcon(
            lucide_icon(
                "chevron-down" if self.advanced_toggle.isChecked() else "chevron-right",
                mode,
                15,
            )
        )
        self.category.set_icon_mode(mode)
        self.formats.set_icon_mode(mode)
        self.tiff_compression.set_icon_mode(mode)
        for button, icon_name in (
            (self.add_files, "file-plus"),
            (self.add_folder, "folder-plus"),
            (self.remove, "trash"),
            (self.clear, "circle-x"),
            (self.empty_add_files, "file-plus"),
            (self.empty_add_folder, "folder-plus"),
            (self.choose, "folder-open"),
            (self.open_destination, "folder-open"),
        ):
            button.setIcon(lucide_icon(icon_name, mode, 17))
        self.clear.setIcon(lucide_icon("circle-x", mode, 17, "danger"))
        self.empty_icon.setPixmap(lucide_icon("files", mode, 38, "accent").pixmap(38, 38))
        self.supported_formats_button.setIcon(lucide_icon("file-type", mode, 15))
        if self.preferences_dialog is not None:
            self.preferences_dialog.set_theme(mode, self.appearance_mode)
        self.empty_add_files.setIcon(lucide_icon("file-plus", mode, 17, "accent_text"))
        for row, source in enumerate(self.sources):
            self._render_row(row, source)
        self._translate()

    def _set_windows_titlebar(self, mode: str) -> None:
        if sys.platform != "win32":
            return
        try:
            import ctypes

            enabled = ctypes.c_int(1 if mode == "dark" else 0)
            for attribute in (20, 19):
                result = ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    int(self.winId()),
                    attribute,
                    ctypes.byref(enabled),
                    ctypes.sizeof(enabled),
                )
                if result == 0:
                    break
        except (AttributeError, OSError, TypeError, ValueError):
            logger.debug("Native Windows title-bar appearance is unavailable", exc_info=True)

    def _category_changed(self) -> None:
        self.formats.clear_search()
        self._update_formats()

    def _format_label(self, target: str) -> str:
        if target == "JPEG":
            return self.t("jpeg_format")
        return FILES[target].name

    def _translate(self) -> None:
        for widget, key in (
            (self.subtitle, "tagline"),
            (self.privacy, "privacy"),
            (self.queue_title, "queue"),
            (self.add_files, "add_files"),
            (self.add_folder, "add_folder"),
            (self.remove, "remove"),
            (self.clear, "clear"),
            (self.settings_title, "output_settings"),
            (self.settings_hint, "output_hint"),
            (self.format_label, "format"),
            (self.category_label, "category"),
            (self.dpi_label, "dpi"),
            (self.pages_label, "pages"),
            (self.bitrate_label, "bitrate"),
            (self.merge, "merge"),
            (self.selection_only, "selection_only"),
            (self.lossless, "lossless"),
            (self.resize_check, "resize"),
            (self.max_side_label, "resize_max_side"),
            (self.destination_label, "destination"),
            (self.choose, "choose"),
            (self.cancel, "cancel"),
            (self.convert, "convert"),
            (self.no_compression, "no_compression"),
            (self.empty_title, "empty_title"),
            (self.empty_hint, "empty_hint"),
            (self.supported_formats_button, "supported_formats"),
            (self.empty_add_files, "add_files"),
            (self.empty_add_folder, "add_folder"),
        ):
            widget.setText(self.t(key))
        self.advanced_toggle.setText(
            self.t("advanced_hide" if self.advanced_toggle.isChecked() else "advanced")
        )
        self.settings_button.setText(self.t("settings_menu"))
        self.settings_button.setAccessibleName(self.t("settings_menu"))
        self.settings_button.setToolTip(self.t("settings_menu"))
        self.privacy.setToolTip(self.t("privacy_tip"))
        self.drop.setAccessibleName(self.t("drop"))
        self.empty_add_files.setAccessibleName(self.t("add_files"))
        self.empty_add_folder.setAccessibleName(self.t("add_folder"))
        self.add_files.setAccessibleName(self.t("add_files"))
        self.add_folder.setAccessibleName(self.t("add_folder"))
        self.remove.setAccessibleName(self.t("remove"))
        self.clear.setAccessibleName(self.t("clear"))
        self.remove.setToolTip(self.t("remove"))
        self.clear.setToolTip(self.t("clear"))
        self.category.setAccessibleName(self.t("category"))
        self.formats.setAccessibleName(self.t("format"))
        self.category.chevron.setAccessibleName(self.t("expand_options"))
        self.formats.chevron.setAccessibleName(self.t("expand_options"))
        self.category.setPlaceholderText(self.t("category_placeholder"))
        self.formats.setPlaceholderText(self.t("format_placeholder"))
        self.formats.set_search_labels(
            self.t("popular_formats"), self.t("other_formats"), self.t("no_formats_found")
        )
        self.formats.set_search_accessibility(self.t("search_formats"), self.t("clear_search"))
        self.quality_hint.setText(self.t("quality_tip"))
        self.png_hint.setText(self.t("png_lossless_hint"))
        for value, key in ((1, "png_quick"), (6, "png_balanced"), (9, "png_maximum")):
            self.png_presets[value].setText(self.t(key))
            self.png_presets[value].setAccessibleName(f"{self.t(key)} ({value})")
            self.png_presets[value].setToolTip(f"{self.t(key)} ({value})")
        self._update_png_preset_state()
        self.quality_slider.setAccessibleName(self.t("quality"))
        self.quality_slider.setToolTip(self.t("quality_tip"))
        for value, key in ((70, "quality_compact"), (85, "quality_balanced"), (95, "quality_high")):
            self.quality_presets[value].setText(self.t(key))
            self.quality_presets[value].setAccessibleName(f"{self.t(key)} ({value}%)")
            self.quality_presets[value].setToolTip(f"{self.t(key)} ({value}%)")
        self._update_quality_preset_state()
        self.table.setHorizontalHeaderLabels([self.t(key) for key in HEADERS])
        for column in range(len(HEADERS)):
            alignment = (
                Qt.AlignmentFlag.AlignRight if column in (2, 3) else Qt.AlignmentFlag.AlignLeft
            )
            self.table.horizontalHeaderItem(column).setTextAlignment(
                alignment | Qt.AlignmentFlag.AlignVCenter
            )
        self.table.setAccessibleName(self.t("queue"))
        self.quality.setAccessibleName(self.t("quality"))
        self.max_side.setAccessibleName(self.t("resize"))
        self.max_side.setToolTip(self.t("resize_tip"))
        self.png_compression.setAccessibleName(self.t("compression"))
        self.tiff_compression.setAccessibleName(self.t("compression"))
        self.pages.setPlaceholderText(self.t("pages_hint"))
        self.pages.setToolTip(self.t("pages_tip"))
        self.destination_text.setPlaceholderText(self.t("destination_hint"))
        self.choose.setIcon(lucide_icon("folder-open", self.theme_mode, 17))
        self.open_destination.setIcon(lucide_icon("folder-open", self.theme_mode, 17))
        self.open_destination.setAccessibleName(self.t("open_destination"))
        self.open_destination.setToolTip(self.t("open_destination"))
        for index in range(self.tiff_compression.count()):
            key = "deflate" if self.tiff_compression.itemData(index) else "no_compression"
            self.tiff_compression.setItemText(index, self.t(key))
        self._refresh_targets()
        if self.preferences_dialog is not None:
            self.preferences_dialog.update_language(self.language)
        for row, source in enumerate(self.sources):
            self._render_row(row, source)
        self._refresh_destination_display()
        self._update_controls()

    def _update_quality_preset_state(self) -> None:
        for value, button in self.quality_presets.items():
            button.setChecked(self.quality.value() == value)

    def _update_png_preset_state(self, _value: int | None = None) -> None:
        for value, button in self.png_presets.items():
            button.setChecked(self.png_compression.value() == value)

    def _chosen_sources(self) -> tuple[Path, ...]:
        if not self.selection_only.isChecked():
            return tuple(self.sources)
        rows = self.table.selectionModel().selectedRows()
        return tuple(self.sources[index.row()] for index in sorted(rows, key=lambda row: row.row()))

    @Slot()
    def _selection_changed(self) -> None:
        if self.selection_only.isChecked():
            self._refresh_targets()
        else:
            self._update_controls()

    @Slot()
    def _refresh_targets(self) -> None:
        chosen = self._chosen_sources()
        self.available_targets = targets([self.probes[path] for path in chosen]) if chosen else ()
        previous = self.category.currentData()
        self.category.blockSignals(True)
        self.category.clear()
        compatible_categories = [
            item
            for item in CATEGORIES
            if any(FILES[target].category == item for target in self.available_targets)
        ]
        for item in compatible_categories:
            self.category.addItem(
                lucide_icon(FILE_ICONS.get(item, "file"), self.theme_mode, 17), self.t(item), item
            )
        if compatible_categories:
            index = self.category.findData(previous)
            self.category.setCurrentIndex(index if index >= 0 else 0)
        else:
            self.category.setCurrentIndex(-1)
        self.category.setEnabled(bool(compatible_categories))
        self.category.blockSignals(False)
        self._update_formats()

    @Slot()
    def _update_formats(self) -> None:
        previous = self.formats.currentData()
        self.formats.blockSignals(True)
        self.formats.clear()
        chosen = self._chosen_sources()
        kinds = {self.probes[path].kind for path in chosen if self.probes[path].kind is not None}
        source_candidates = [
            target
            for target in self.available_targets
            if FILES[target].category == self.category.currentData()
        ]
        popular = [
            target
            for target in POPULAR_FORMATS.get(self.category.currentData(), ())
            if target in source_candidates
        ]
        remaining = [target for target in source_candidates if target not in popular]
        ordered = popular + remaining
        self.formats.set_popular_targets(set(popular))
        for target in ordered:
            label = (
                self.t("text_pdf")
                if target == "PDF" and kinds and kinds <= DOC_IDS | SLIDE_IDS
                else self._format_label(target)
            )
            icon = lucide_icon(FILE_ICONS.get(FILES[target].category, "file"), self.theme_mode, 18)
            self.formats.addItem(icon, label, target)
            optional = (
                "media"
                if FILES[target].category in {"audio", "video"}
                else ("extended" if target in {"HEIF", "JXL"} else None)
            )
            if optional:
                self.formats.setItemData(
                    self.formats.count() - 1,
                    self.t(f"optional_{optional}"),
                    Qt.ItemDataRole.ToolTipRole,
                )
        index = self.formats.findData(previous) if previous is not None else -1
        if index >= 0:
            self.formats.setCurrentIndex(index)
        elif ordered:
            self.formats.setCurrentIndex(self.formats.findData(ordered[0]))
        else:
            self.formats.setCurrentIndex(-1)
        self.formats.setEnabled(bool(ordered))
        self.formats.setPlaceholderText(
            self.t("format_placeholder") if chosen else self.t("format_import_hint")
        )
        self.formats.set_search_labels(
            self.t("popular_formats"), self.t("other_formats"), self.t("no_formats_found")
        )
        self.formats.blockSignals(False)
        self._update_settings()

    @Slot()
    def _update_settings(self) -> None:
        target = self.formats.currentData()
        if target == Format.JPEG and self.quality.value() != self.quality_value:
            self.quality.setValue(self.quality_value)
        chosen = self._chosen_sources()
        hint = (
            "output_hint"
            if chosen and self.available_targets
            else ("output_unavailable" if chosen else "format_import_hint")
        )
        self.settings_hint.setText(self.t(hint))
        self.settings_hint.setVisible(bool(chosen))
        kinds = {self.probes[path].kind for path in chosen}
        image_source = bool(kinds & IMAGE_IDS)
        pdf_source = "PDF" in kinds
        raster = target is not None and target in Format
        lossless = target == Format.WEBP and self.lossless.isChecked()
        lossless_visible = target == Format.WEBP
        resize_visible = raster and image_source and not pdf_source
        pages_visible = pdf_source or (image_source and target == "PDF")
        dpi_visible = (raster and pdf_source) or (image_source and target == "PDF")
        bitrate_visible = target in AUDIO and target not in {"WAV", "FLAC"}
        merge_visible = target == "PDF" and len(chosen) > 1 and kinds <= IMAGE_IDS
        self.lossless.setVisible(lossless_visible)
        self.advanced_form.setRowVisible(self.pages, pages_visible)
        self.advanced_form.setRowVisible(self.dpi, dpi_visible)
        self.advanced_form.setRowVisible(self.bitrate, bitrate_visible)
        self.advanced_form.setRowVisible(self.resize_check, resize_visible)
        self.advanced_form.setRowVisible(self.max_side, resize_visible)
        self.max_side.setEnabled(self.resize_check.isChecked())
        self.merge.setVisible(merge_visible)
        advanced_available = any(
            (
                pages_visible,
                dpi_visible,
                bitrate_visible,
                merge_visible,
                lossless_visible,
                resize_visible,
            )
        )
        if not advanced_available:
            self.advanced_toggle.setChecked(False)
        self.advanced_toggle.setVisible(advanced_available)
        self.advanced_panel.setVisible(advanced_available and self.advanced_toggle.isChecked())
        controls = {
            Format.JPEG: (self.quality_widget, "quality"),
            Format.WEBP: (self.quality_widget, "quality"),
            Format.AVIF: (self.quality_widget, "quality"),
            Format.HEIF: (self.quality_widget, "quality"),
            Format.JXL: (self.quality_widget, "quality"),
            Format.PNG: (self.png_widget, "compression"),
            Format.TIFF: (self.tiff_compression, "compression"),
        }
        widget, key = controls.get(target, (self.no_compression, "compression"))
        self.option_label.setText(self.t(key))
        self.option_label.setBuddy(widget)
        self.option_stack.setCurrentWidget(widget)
        self.option_stack.updateGeometry()
        self.quality_hint.setText(
            self.t("jpeg_quality_tip" if target == Format.JPEG else "quality_tip")
        )
        self.quality_presets_widget.setVisible(target == Format.JPEG)
        has_format_options = raster and not lossless and target in controls
        self.option_label.setVisible(has_format_options)
        self.option_stack.setVisible(has_format_options)

        alerts = []
        if chosen and pdf_source:
            if raster:
                alerts.extend(("pdf_archive", "pdf_content"))
            else:
                alerts.append("pdf_content" if target == "PDF" else "text_layout")
        elif chosen and image_source and raster:
            if target == Format.JPEG:
                alerts.append("jpeg")
            elif target == Format.BMP:
                alerts.append("bmp")
            elif target == Format.WEBP and not lossless:
                alerts.append("webp")
            elif target in {
                Format.GIF,
                Format.PPM,
                Format.PGM,
                Format.AVIF,
                Format.HEIF,
                Format.JXL,
            }:
                alerts.append("image_tradeoffs")
            alerts.append("general")
            if self.resize_check.isChecked():
                alerts.append("resize_notice")
        elif chosen and target == "PDF" and image_source:
            alerts.append("images_pdf")
        elif chosen and target is not None and FILES[target].category in {"audio", "video"}:
            alerts.append("media_tracks")
        elif chosen and target is not None and FILES[target].category == "tables":
            alerts.append("table_formulas")
        elif chosen and target is not None:
            alerts.append("text_layout")
        elif chosen:
            issues = {self.probes[path].issue for path in chosen}
            if Issue.MEDIA_REQUIRED in issues:
                alerts.append("media_required")
            elif Issue.CODEC in issues:
                alerts.append("codec")
            else:
                alerts.append("no_common")
        self.notice.setText("\n".join(self.t(key) for key in alerts))
        self.notice_summary.setText(self.t(alerts[0]) if alerts else "")
        if len(alerts) < 2 and self.notice_details.isChecked():
            blocked = self.notice_details.blockSignals(True)
            self.notice_details.setChecked(False)
            self.notice_details.blockSignals(blocked)
        expanded = self.notice_details.isChecked()
        self.notice_summary.setVisible(bool(alerts) and not expanded)
        self.notice.setVisible(bool(alerts) and expanded)
        self.notice_details.setVisible(len(alerts) > 1)
        self.notice_details.setText(
            self.t(
                "notice_hide_details" if self.notice_details.isChecked() else "notice_view_details"
            )
        )
        self._update_controls()

    @Slot(bool)
    def _toggle_notice_details(self, expanded: bool) -> None:
        has_notice = bool(self.notice.text())
        self.notice_summary.setVisible(has_notice and not expanded)
        self.notice.setVisible(has_notice and expanded)
        self.notice_details.setText(
            self.t("notice_hide_details" if expanded else "notice_view_details")
        )

    @Slot(bool)
    def _toggle_advanced(self, expanded: bool) -> None:
        self.advanced_panel.setVisible(expanded and self.advanced_toggle.isVisible())
        self.advanced_toggle.setIcon(
            lucide_icon("chevron-down" if expanded else "chevron-right", self.theme_mode, 15)
        )
        self.advanced_toggle.setText(self.t("advanced_hide" if expanded else "advanced"))

    @Slot()
    def _show_preferences(self, section_name: str = "general") -> None:
        try:
            if self.preferences_dialog is None:
                self.preferences_dialog = PreferencesDialog(self, section_name)
                self.preferences_dialog.languageChanged.connect(self._set_language)
                self.preferences_dialog.appearanceChanged.connect(self._set_appearance)
                self.preferences_dialog.qualityChanged.connect(self._set_default_quality)
                self.preferences_dialog.destinationModeChanged.connect(self._set_destination_mode)
                self.preferences_dialog.customDestinationChanged.connect(
                    self._set_custom_destination
                )
                self.preferences_dialog.resetRequested.connect(self._reset_preferences)
            self.preferences_dialog.update_language(self.language)
            self.preferences_dialog.set_theme(self.theme_mode, self.appearance_mode)
            self.preferences_dialog.show_section(section_name)
            self.preferences_dialog.exec()
        except Exception:
            logger.exception("Unable to open preferences dialog")
            self.feedback = ("settings_error", {})
            self._update_progress()

    @Slot()
    def _reset_preferences(self) -> None:
        answer = QMessageBox.question(
            self.preferences_dialog,
            self.t("reset_defaults"),
            self.t("reset_defaults_confirmation"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.preferences.clear()
        self.preferences.sync()
        self.destination_mode = "localconvert"
        self.destination_override = False
        self.destination = self._default_destination()
        self._refresh_destination_display()
        default_language = "pt_BR" if QLocale.system().name().startswith("pt") else "en"
        self.quality_value = 85
        self.quality.setValue(85)
        self._set_language(default_language)
        self._set_appearance("system")
        if self.preferences_dialog is not None:
            mode_index = self.preferences_dialog.destination_mode_combo.findData("localconvert")
            self.preferences_dialog.destination_mode_combo.setCurrentIndex(mode_index)
            self.preferences_dialog.default_quality.setValue(85)
        self._translate()
        self._update_controls()

    @Slot(str)
    def _set_destination_mode(self, mode: str) -> None:
        if mode not in {"localconvert", "source", "last", "custom"}:
            return
        self.destination_mode = mode
        self.destination_override = False
        self.preferences.setValue("destination_mode", mode)
        self.destination = self._preferred_destination()
        self._refresh_destination_display()
        self.preference_sync_timer.start()
        self._update_controls()

    @Slot(str)
    def _set_custom_destination(self, path: str) -> None:
        self.preferences.setValue("custom_destination", path)
        if self.destination_mode == "custom":
            self.destination = Path(path)
            self.destination_override = False
            self._refresh_destination_display()
            self._update_controls()
        self.preference_sync_timer.start()

    @Slot(int)
    def _set_default_quality(self, value: int) -> None:
        self.quality_value = min(100, max(1, value))
        self.preferences.setValue("jpeg_quality", self.quality_value)
        self.preference_sync_timer.start()
        if self.formats.currentData() in {None, "JPEG"}:
            self.quality.setValue(self.quality_value)

    @Slot(int)
    def _persist_quality(self, value: int) -> None:
        if self.formats.currentData() != "JPEG":
            return
        self.quality_value = min(100, max(1, value))
        self.preferences.setValue("jpeg_quality", self.quality_value)
        if self.preferences_dialog is not None:
            spin = self.preferences_dialog.default_quality
            blocked = spin.blockSignals(True)
            spin.setValue(self.quality_value)
            spin.blockSignals(blocked)
        self.preference_sync_timer.start()

    @staticmethod
    def _open_path(path: Path | None) -> None:
        if path is not None and path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.fspath(path)))

    @Slot()
    def _open_destination(self) -> None:
        destinations = sorted(
            {result.output.parent for result in self.results.values() if result.output},
            key=os.fspath,
        )
        if not destinations and self.destination is not None and self.destination.is_dir():
            destinations = [self.destination]
        if len(destinations) == 1:
            self._open_path(destinations[0])
        elif len(destinations) > 1:
            menu = QMenu(self)
            for path in destinations:
                action = menu.addAction(path.name or os.fspath(path))
                action.setToolTip(os.fspath(path))
                action.triggered.connect(
                    lambda _checked=False, folder=path: self._open_path(folder)
                )
            menu.exec(self.open_destination.mapToGlobal(self.open_destination.rect().bottomLeft()))

    @Slot(int, int)
    def _open_output_row(self, row: int, column: int) -> None:
        if column == HEADERS.index("output") and 0 <= row < len(self.sources):
            result = self.results.get(self.sources[row])
            self._open_path(result.output if result else None)

    @Slot(object)
    def _show_row_menu(self, position: object) -> None:
        item = self.table.itemAt(position)
        if item is None or not 0 <= item.row() < len(self.sources):
            return
        result = self.results.get(self.sources[item.row()])
        menu = QMenu(self)
        if result is not None and result.output is not None and result.output.is_file():
            action = menu.addAction(self.t("open_output"))
            action.triggered.connect(lambda: self._open_path(result.output))
        if self.destination is not None and self.destination.is_dir():
            action = menu.addAction(self.t("open_destination"))
            action.triggered.connect(self._open_destination)
        if menu.actions():
            menu.exec(self.table.viewport().mapToGlobal(position))

    @staticmethod
    def _path_key(path: Path) -> str:
        return os.path.normcase(os.path.abspath(path))

    def add_paths(self, paths: list[Path]) -> None:
        if self.job is not None or not paths:
            return
        self.feedback = None
        self.job = ScanJob(paths)
        self.job.collected.connect(self._add_discovered)
        self._launch_job()

    @Slot(object, object, object)
    def _add_discovered(
        self, paths: list[Path], errors: list[Path], probes: dict[Path, Probe]
    ) -> None:
        count = len(self.sources)
        for path in paths:
            key = self._path_key(path)
            if key not in self.rows:
                self.rows[key] = len(self.sources)
                self.sources.append(path)
                self.probes[path] = probes[path]
        if len(self.sources) != count:
            self._reset_rows()
            self._refresh_targets()
        if errors:
            names = ", ".join(path.name or str(path) for path in errors[:3])
            if len(errors) > 3:
                names += "…"
            self.feedback = ("scan_error", {"paths": names})
        elif len(self.sources) == count:
            self.feedback = ("scan_empty", {})

    @Slot()
    def _select_files(self) -> None:
        glob = " ".join(f"*{suffix}" for suffix in sorted(SUFFIXES))
        filters = f"{self.t('files_filter')} ({glob});;{self.t('select_all_types')} (*)"
        names, _ = QFileDialog.getOpenFileNames(self, self.t("add_files"), filter=filters)
        self.add_paths([Path(name) for name in names])

    @Slot()
    def _select_folder(self) -> None:
        path = QFileDialog.getExistingDirectory(self, self.t("add_folder"))
        if path:
            self.add_paths([Path(path)])

    def set_destination(self, path: Path) -> None:
        self.destination = path
        self.destination_override = True
        self._refresh_destination_display()
        self._update_controls()

    @Slot()
    def _choose_destination(self) -> None:
        path = QFileDialog.getExistingDirectory(
            self, self.t("destination"), os.fspath(self.destination) if self.destination else ""
        )
        if path:
            self.set_destination(Path(path))

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self.job is None and any(url.isLocalFile() for url in event.mimeData().urls()):
            self._set_drag_active(True)
            event.acceptProposedAction()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if self.job is None and any(url.isLocalFile() for url in event.mimeData().urls()):
            self._set_drag_active(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._set_drag_active(False)
        event.accept()

    def _set_drag_active(self, active: bool) -> None:
        self.drop.setProperty("dragActive", active)
        self.drop.style().unpolish(self.drop)
        self.drop.style().polish(self.drop)
        self.drop.update()

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_drag_active(False)
        if self.job is not None:
            return
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.add_paths(paths)
            event.acceptProposedAction()

    @Slot()
    def _remove_selected(self) -> None:
        indexes = {index.row() for index in self.table.selectionModel().selectedRows()}
        if self.job is not None or not indexes:
            return
        self.sources = [source for row, source in enumerate(self.sources) if row not in indexes]
        self._reset_queue()

    @Slot()
    def _clear_queue(self) -> None:
        if self.job is None:
            self.sources.clear()
            self._reset_queue()

    def _reset_queue(self) -> None:
        self.rows = {self._path_key(source): row for row, source in enumerate(self.sources)}
        self.probes = {path: self.probes[path] for path in self.sources}
        self._reset_rows()
        self._refresh_targets()

    def _reset_rows(self, clear_selection: bool = True) -> None:
        self.elapsed_timer.stop()
        self.batch_started_at = None
        self.batch_elapsed_seconds = None
        self.feedback = None
        self.results.clear()
        self.batch_done = self.batch_cancelled = False
        self.batch_sources = ()
        self.batch_destination = None
        self.current_source = None
        if clear_selection:
            self.table.clearSelection()
            self.selection_only.setChecked(False)
        self.table.setRowCount(len(self.sources))
        for row, source in enumerate(self.sources):
            self._render_row(row, source)
        self.toolbar_frame.setVisible(bool(self.sources))
        self._set_drag_active(False)
        self.queue_stack.setCurrentWidget(self.table if self.sources else self.drop)

    def _launch_job(self) -> None:
        assert self.job is not None
        self.job.failed.connect(self._job_failed)
        self.job.finished.connect(self._job_finished)
        self._update_controls()
        self.job.start()

    @Slot()
    def _start_batch(self) -> None:
        if self.job is not None or not self.sources:
            return
        target = self.formats.currentData()
        picked = self._chosen_sources()
        if target is None or not picked:
            return
        destination = (
            None
            if self.destination_mode == "source" and not self.destination_override
            else self.destination
        )
        if destination is not None:
            try:
                destination.mkdir(parents=True, exist_ok=True)
                if not destination.is_dir():
                    raise OSError("The selected output path is not a directory.")
            except OSError:
                logger.exception("Unable to create output folder")
                self.feedback = ("destination_create_error", {"path": os.fspath(destination)})
                self._update_progress()
                return
        self._reset_rows(clear_selection=False)
        self.batch_sources = picked
        self.batch_destination = destination
        options = Options(
            format=Format(target) if target in Format else Format.JPEG,
            quality=self.quality.value(),
            png_compression=self.png_compression.value(),
            webp_lossless=self.lossless.isChecked(),
            tiff_deflate=bool(self.tiff_compression.currentData()),
            max_side=self.max_side.value() if self.resize_check.isChecked() else None,
        )
        settings = Settings(
            target,
            options,
            self.dpi.value(),
            self.pages.text() if not self.pages.isHidden() else "",
            not self.merge.isHidden() and self.merge.isChecked(),
            self.bitrate.value(),
        )
        self.job = ConversionJob(
            picked,
            destination,
            settings,
            {source: self.probes[source] for source in picked},
        )
        self.batch_started_at = time.monotonic()
        self.batch_elapsed_seconds = None
        self.elapsed_timer.start()
        self.job.result.connect(self._on_result)
        self.job.current.connect(self._on_current_source)
        self._launch_job()

    @Slot()
    def _cancel_batch(self) -> None:
        if isinstance(self.job, ConversionJob):
            self.job.cancelled.set()
            self._update_controls()

    @Slot(object)
    def _on_result(self, result: Result) -> None:
        self.results[result.source] = result
        self._render_row(self.rows[self._path_key(result.source)], result.source)
        self._update_progress()
        self._show_details()

    @Slot(object)
    def _on_current_source(self, source: Path) -> None:
        self.current_source = source
        self._render_row(self.rows[self._path_key(source)], source)
        self._update_progress()

    @Slot()
    def _job_failed(self) -> None:
        self.feedback = ("unexpected", {})

    @Slot()
    def _job_finished(self) -> None:
        job = self.job
        if job is not None:
            job.wait()
        self.job = None
        if isinstance(job, ConversionJob):
            if self.batch_started_at is not None:
                self.batch_elapsed_seconds = max(0.0, time.monotonic() - self.batch_started_at)
            self.elapsed_timer.stop()
            self.batch_done = True
            self.batch_cancelled = job.cancelled.is_set()
            output_directories = sorted(
                {result.output.parent for result in self.results.values() if result.output},
                key=os.fspath,
            )
            if output_directories:
                last_destination = output_directories[0]
                self.preferences.setValue("last_destination", os.fspath(last_destination))
                if self.destination_mode == "last":
                    self.destination = last_destination
            self.destination_override = False
            self.destination = self._preferred_destination()
            self._refresh_destination_display()
            if self.batch_cancelled:
                for row, source in enumerate(self.sources):
                    if source not in self.results:
                        self._render_row(row, source)
            self.current_source = None
        if job is not None:
            job.deleteLater()
        self._update_controls()
        if self.closing:
            self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.job is not None:
            self.closing = True
            self.job.cancelled.set()
            event.ignore()
            return
        super().closeEvent(event)

    def _size(self, amount: int | None) -> str:
        if amount is None:
            return "—"
        value = float(amount)
        for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
            if value < 1024 or unit == "TiB":
                places = 0 if unit == "B" else 1
                return f"{self.locale.toString(value, 'f', places)} {unit}"
            value /= 1024
        raise AssertionError("Byte unit missing")

    def _result_details(self, result: Result) -> str:
        messages = [self.t(notice.name.lower()) for notice in result.notices]
        if result.issue is not None:
            messages.insert(0, self.t(result.issue.name.lower()))
        elif result.output is not None:
            messages.insert(0, result.output.name)
        return "\n".join(messages)

    def _render_row(self, row: int, source: Path) -> None:
        result = self.results.get(source)
        found = self.probes[source]
        skipped = self.batch_cancelled and source in self.batch_sources
        is_current = source == self.current_source and isinstance(self.job, ConversionJob)
        status = self.t("cancelled" if skipped else "converting" if is_current else "waiting")
        kind = result.original_format if result and result.original_format else found.kind
        format_text = FILES[kind].name if kind in FILES else "—"
        original = self._size(result.original_bytes if result else found.size)
        output = self._size(result.output_bytes) if result else "—"
        details = ""
        if result is not None:
            if result.issue is not None:
                status = self.t("failed")
            else:
                status = self.t("status_warnings" if result.notices else "status_done")
            details = self._result_details(result)
        elif found.issue is not None and not skipped:
            status = details = self.t(found.issue.name.lower())
        for column, (label, tip) in enumerate(
            (
                (source.name, os.fspath(source)),
                (format_text, ""),
                (original, ""),
                (output, os.fspath(result.output) if result and result.output else ""),
                (status, details),
            )
        ):
            item = self.table.item(row, column)
            if item is None:
                item = QTableWidgetItem()
                self.table.setItem(row, column, item)
            item.setText(label)
            item.setToolTip(plain_tooltip(tip))
            if column == 0:
                category = FILES[kind].category if kind in FILES else ""
                item.setIcon(file_type_icon(category, self.theme_mode, 22))
            elif column == 4:
                icon_name = (
                    "circle-check"
                    if result is not None and result.issue is None and not result.notices
                    else "triangle-exclamation-point"
                    if result is not None and result.issue is None
                    else "circle-x"
                    if (result is not None and result.issue is not None)
                    or (found.issue is not None and not skipped)
                    else "loader-circle"
                    if is_current
                    else "list-checks"
                )
                item.setIcon(lucide_icon(icon_name, self.theme_mode, 15))
            if column in (2, 3):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            elif column == 4:
                if result is not None and result.issue is None:
                    color = "warning" if result.notices else "success"
                elif (found.issue is not None and not skipped) or (
                    result is not None and result.issue is not None
                ):
                    color = "danger"
                else:
                    color = "muted"
                item.setForeground(QColor(THEMES[self.theme_mode][color]))

    def _show_details(self) -> None:
        selection = self.table.selectionModel().selectedRows()
        details = ""
        if selection:
            source = self.sources[selection[0].row()]
            result = self.results.get(source)
            found = self.probes[source]
            if result is not None:
                details = self._result_details(result)
            elif found.issue is not None:
                details = self.t(found.issue.name.lower())
        self.details.setText(details)
        self.details.setVisible(bool(details))

    @Slot()
    def _update_controls(self) -> None:
        idle = self.job is None
        self.add_files.setEnabled(idle)
        self.add_folder.setEnabled(idle)
        self.drop.setEnabled(idle)
        self.remove.setEnabled(idle and self.table.selectionModel().hasSelection())
        self.clear.setEnabled(idle and bool(self.sources))
        self.settings.setEnabled(idle)
        self.open_destination.setEnabled(
            (self.destination is not None and self.destination.is_dir())
            or any(result.output is not None for result in self.results.values())
        )
        self.convert.setEnabled(
            idle
            and bool(self.sources)
            and (self.destination is not None or self.destination_mode == "source")
            and self.formats.currentData() is not None
        )
        self.cancel.setVisible(isinstance(self.job, ConversionJob))
        self.cancel.setEnabled(
            isinstance(self.job, ConversionJob) and not self.job.cancelled.is_set()
        )
        self.selection_only.setVisible(
            len(self.sources) > 1
            and (self.table.selectionModel().hasSelection() or self.selection_only.isChecked())
        )
        if self.sources:
            sizes = [self.probes[source].size for source in self.sources]
            total = sum(size or 0 for size in sizes)
            size_text = self._size(total) if all(size is not None for size in sizes) else "—"
            summary_key = "queue_summary_one" if len(self.sources) == 1 else "queue_summary_many"
            self.queue_count.setText(self.t(summary_key, count=len(self.sources), size=size_text))
        else:
            self.queue_count.setText(self.t("ready", count=0))
        self._update_progress()
        self._show_details()

    def _update_progress(self) -> None:
        done = len(self.results)
        total = len(self.batch_sources or self._chosen_sources())
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(done)
        count_key = "progress_count_one" if total == 1 else "progress_count_many"
        self.progress.setAccessibleName(self.t(count_key, done=done, total=total))
        self.progress.setVisible(isinstance(self.job, ConversionJob))
        self.size_summary.clear()
        self.size_summary.hide()
        if self.feedback is not None:
            key, values = self.feedback
            status = self.t(key, **values)
        elif isinstance(self.job, ScanJob):
            status = self.t("scan")
        elif isinstance(self.job, ConversionJob):
            elapsed = self._elapsed_text(time.monotonic() - self.batch_started_at)
            prefix = (
                "progress_cancelling_elapsed" if self.job.cancelled.is_set() else "progress_elapsed"
            )
            key = f"{prefix}_{'one' if total == 1 else 'many'}"
            status = self.t(key, done=done, total=total, elapsed=elapsed)
            if self.current_source is not None:
                status += f" · {self.current_source.name}"
        elif self.batch_done:
            summary = Summary.from_results(self.results.values())
            report = self.t(
                "report",
                converted=summary.converted,
                failed=summary.failed,
                cancelled=total - done if self.batch_cancelled else 0,
            )
            if self.batch_cancelled:
                key = "completion_cancelled"
                values = {"report": report}
            elif summary.converted and summary.failed:
                key = "completion_partial"
                values = {"report": report}
            elif summary.converted and any(result.notices for result in self.results.values()):
                key = "completion_warnings"
                values = {"count": summary.converted, "report": report}
            elif summary.converted:
                key = (
                    "completion_success_one"
                    if summary.converted == 1
                    else "completion_success_many"
                )
                values = {"count": summary.converted, "report": report}
            else:
                key = "completion_failed"
                values = {"report": report}
            status = self.t(key, **values)
            if summary.converted:
                elapsed = self._elapsed_text(self.batch_elapsed_seconds or 0.0)
                self.size_summary.setText(self._format_summary(summary, elapsed))
                self.size_summary.show()
            else:
                elapsed = self._elapsed_text(self.batch_elapsed_seconds or 0.0)
                self.size_summary.setText(self.t("elapsed_only", elapsed=elapsed))
                self.size_summary.show()
        else:
            status = self.t("idle")
        self.status.setText(status)
        self.status.setAccessibleName(status)

    @staticmethod
    def _elapsed_text(seconds: float) -> str:
        if seconds < 1:
            return f"{max(0, int(seconds * 1000))} ms"
        if seconds < 10:
            return f"{seconds:.1f} s"
        whole = max(0, int(seconds))
        hours, remainder = divmod(whole, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    def _format_summary(self, summary: Summary, elapsed: str | None = None) -> str:
        sizes = self.t(
            "size_summary_elapsed" if elapsed is not None else "size_summary",
            original=self._size(summary.original_bytes),
            output=self._size(summary.output_bytes),
            elapsed=elapsed,
        )
        delta = summary.original_bytes - summary.output_bytes
        if not delta:
            return f"{sizes}   /   {self.t('size_same')}"
        percent = (
            self.locale.toString(100 * abs(delta) / summary.original_bytes, "f", 1)
            if summary.original_bytes
            else None
        )
        change = (
            self.t("saved" if delta > 0 else "larger", size=self._size(abs(delta)), percent=percent)
            if percent is not None
            else self.t("size_delta", size=self._size(abs(delta)))
        )
        return f"{sizes}   /   {change}"
