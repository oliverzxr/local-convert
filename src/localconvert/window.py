"""Desktop workspace for building and converting a queue of images."""

from __future__ import annotations

import os
from html import escape
from pathlib import Path

from PySide6.QtCore import (
    QEvent,
    QLocale,
    QPoint,
    QSettings,
    QSize,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QColor,
    QDesktopServices,
    QDragEnterEvent,
    QDragLeaveEvent,
    QDragMoveEvent,
    QDropEvent,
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
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListView,
    QMainWindow,
    QMenu,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .branding import asset_path
from .conversion import Settings
from .core import (
    MAX_TIFF_SIDE,
    Format,
    Issue,
    Options,
    Result,
    Summary,
    has_tiff_deflate,
)
from .icons import FILE_ICONS, file_type_icon, lucide_icon
from .jobs import ConversionJob, ScanJob
from .media import AUDIO
from .registry import CATEGORIES, DOC_IDS, FILES, IMAGE_IDS, SLIDE_IDS, SUFFIXES, Probe, targets
from .strings import TRANSLATIONS
from .theme import SPACING, THEMES, apply_theme

HEADERS = ("name", "format", "original", "output", "status")
POPULAR_FORMATS = ("JPEG", "PNG", "PDF", "WEBP", "TIFF", "DOCX", "XLSX", "CSV", "MP4", "MP3")


class AnchoredComboBox(QComboBox):
    """Combo box with a Lucide chevron and a popup placed against its current geometry."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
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

    def set_icon_mode(self, mode: str) -> None:
        self._icon_mode = mode
        self.chevron.setIcon(lucide_icon("chevron-down", mode, 14))
        self.chevron.setIconSize(QSize(14, 14))

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._position_chevron()

    def _position_chevron(self) -> None:
        width = 30
        self.chevron.setGeometry(self.width() - width - 1, 1, width, max(1, self.height() - 2))
        self.chevron.raise_()

    def showPopup(self) -> None:
        super().showPopup()
        application = QApplication.instance()
        if application is not None:
            application.installEventFilter(self)
        QTimer.singleShot(0, self._place_popup)

    def _place_popup(self) -> None:
        popup = self.view().window()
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
        application = QApplication.instance()
        if application is not None:
            application.removeEventFilter(self)
        super().hidePopup()

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        if event.type() == QEvent.Type.MouseButtonPress and isinstance(watched, QWidget):
            popup = self.view().window()
            inside_combo = watched is self or self.isAncestorOf(watched)
            inside_popup = watched is popup or popup.isAncestorOf(watched)
            if popup.isVisible() and not (inside_combo or inside_popup):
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


class AboutDialog(QDialog):
    def __init__(self, language: str, theme_mode: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        text = TRANSLATIONS[language]
        self.setWindowTitle(text["about"])
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(14)

        identity = QHBoxLayout()
        logo = QLabel()
        logo.setObjectName("aboutLogo")
        logo_asset = "localconvert-light.png" if theme_mode == "light" else "localconvert.png"
        logo.setPixmap(QIcon(str(asset_path(logo_asset))).pixmap(52, 52))
        logo.setAccessibleName("LocalConvert Transform")
        identity.addWidget(logo)
        title_stack = QVBoxLayout()
        title_stack.setSpacing(2)
        name = QLabel("LocalConvert")
        name.setObjectName("title")
        version = QLabel(f"v{__version__}")
        version.setObjectName("aboutVersion")
        version.setProperty("muted", True)
        self.version_label = version
        title_stack.addWidget(name)
        title_stack.addWidget(version)
        identity.addLayout(title_stack)
        identity.addStretch()
        layout.addLayout(identity)

        description = QLabel(text["about_description"])
        description.setWordWrap(True)
        layout.addWidget(description)
        privacy = QLabel(text["about_privacy"])
        privacy.setObjectName("details")
        privacy.setWordWrap(True)
        layout.addWidget(privacy)
        footer = QHBoxLayout()
        license_label = QLabel(text["about_license"])
        github = QLabel('<a href="https://github.com/oliverzxr/local-convert">GitHub</a>')
        github.setOpenExternalLinks(True)
        github.setAccessibleName(text["about_github"])
        footer.addWidget(license_label)
        footer.addStretch()
        footer.addWidget(github)
        layout.addLayout(footer)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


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
        self.destination: Path | None = None
        self.job: ScanJob | ConversionJob | None = None
        self.batch_sources: tuple[Path, ...] = ()
        self.batch_done = False
        self.batch_cancelled = False
        self.closing = False
        self.feedback: tuple[str, dict[str, object]] | None = None

        root = QWidget()
        root.setObjectName("workspace")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(SPACING["xl"], SPACING["md"], SPACING["xl"], SPACING["md"])
        layout.setSpacing(SPACING["sm"])
        layout.addLayout(self._build_header())
        layout.addWidget(rule())
        intro = QVBoxLayout()
        intro.setSpacing(1)
        self.workspace_title = QLabel()
        self.workspace_title.setObjectName("workspaceTitle")
        self.workspace_hint = muted()
        intro.addWidget(self.workspace_title)
        intro.addWidget(self.workspace_hint)
        layout.addLayout(intro)
        content = QHBoxLayout()
        content.setSpacing(SPACING["md"])
        content.addWidget(self._build_queue(), 1)
        content.addWidget(self._build_settings())
        layout.addLayout(content, 1)
        layout.addWidget(rule())
        layout.addLayout(self._build_footer())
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
        self.settings_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.settings_menu = QMenu(self.settings_button)
        self.appearance_menu = self.settings_menu.addMenu(
            lucide_icon("monitor", self.theme_mode, 17), ""
        )
        self.appearance_group = QActionGroup(self)
        self.appearance_group.setExclusive(True)
        self.system_action = QAction(self)
        self.light_action = QAction(self)
        self.dark_action = QAction(self)
        for action in (self.system_action, self.light_action, self.dark_action):
            action.setCheckable(True)
            self.appearance_group.addAction(action)
            self.appearance_menu.addAction(action)
        self.language_menu = self.settings_menu.addMenu(
            lucide_icon("languages", self.theme_mode, 17), ""
        )
        self.language_group = QActionGroup(self)
        self.language_group.setExclusive(True)
        self.language_pt_action = QAction(self)
        self.language_pt_action.setCheckable(True)
        self.language_en_action = QAction(self)
        self.language_en_action.setCheckable(True)
        for action in (self.language_pt_action, self.language_en_action):
            self.language_group.addAction(action)
            self.language_menu.addAction(action)
        self.settings_menu.addSeparator()
        self.about_action = self.settings_menu.addAction(
            lucide_icon("info", self.theme_mode, 17), ""
        )
        self.settings_button.setMenu(self.settings_menu)
        self.settings_button.setAccessibleName(self.t("settings_menu"))
        self.settings_button.setToolTip(self.t("settings_menu"))
        row.addWidget(self.settings_button)
        return row

    def _build_queue(self) -> QFrame:
        self.queue_panel = QFrame()
        self.queue_panel.setObjectName("queuePanel")
        self.queue_panel.setMinimumWidth(580)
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
        self.remove.setObjectName("toolbarDanger")
        self.remove.setToolTip(self.t("remove"))
        self.remove.setAccessibleName(self.t("remove"))
        self.clear = QToolButton()
        self.clear.setObjectName("toolbarDanger")
        self.clear.setToolTip(self.t("clear"))
        self.clear.setAccessibleName(self.t("clear"))
        for button, icon_name in (
            (self.add_files, "file-plus"),
            (self.add_folder, "folder-plus"),
            (self.remove, "trash"),
            (self.clear, "x"),
        ):
            button.setIcon(lucide_icon(icon_name, self.theme_mode, 17))
            button.setIconSize(QSize(17, 17))
        self.remove.setFixedSize(36, 34)
        self.clear.setFixedSize(36, 34)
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
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(40)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column, width in enumerate((68, 86, 100, 112), start=1):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
            header.resizeSection(column, width)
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
        self.supported_types = QLabel()
        self.supported_types.setObjectName("supportedTypes")
        self.supported_types.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.supported_types.setWordWrap(True)
        empty_layout.addWidget(self.supported_types)
        self.optional_dependencies = muted()
        self.optional_dependencies.setObjectName("optionalDependencies")
        self.optional_dependencies.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.optional_dependencies.setWordWrap(True)
        empty_layout.addWidget(self.optional_dependencies)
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
        panel.setFixedWidth(320)
        panel.setMinimumWidth(320)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(SPACING["lg"], SPACING["md"], SPACING["lg"], SPACING["md"])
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
        self.formats = AnchoredComboBox()
        self.formats.setAccessibleName(self.t("format"))
        self.format_label.setBuddy(self.formats)
        form.addRow(self.format_label, self.formats)
        self.format_search = QLineEdit()
        self.format_search.setClearButtonEnabled(True)
        self.format_search.setVisible(False)
        form.addRow(self.format_search)

        self.option_label = QLabel()
        self.option_stack = QStackedWidget()
        self.quality = QualityInput()
        self.quality_percent = QLabel("%")
        self.quality_percent.setProperty("muted", True)
        self.quality_slider = QSlider(Qt.Orientation.Horizontal)
        self.quality_slider.setRange(1, 100)
        self.quality_slider.setValue(85)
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
        self.png_compression.setRange(0, 9)
        self.png_compression.setValue(6)
        self.tiff_compression = QComboBox()
        if has_tiff_deflate():
            self.tiff_compression.addItem("", True)
        self.tiff_compression.addItem("", False)
        self.no_compression = muted()
        for widget in (
            self.quality_widget,
            self.png_compression,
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
        self.dpi_label.setBuddy(self.dpi)
        self.advanced_form.addRow(self.dpi_label, self.dpi)
        self.pages_label = QLabel()
        self.pages = QLineEdit()
        self.pages.setMaxLength(200)
        self.pages_label.setBuddy(self.pages)
        self.advanced_form.addRow(self.pages_label, self.pages)
        self.bitrate_label = QLabel()
        self.bitrate = QSpinBox()
        self.bitrate.setRange(64, 320)
        self.bitrate.setValue(192)
        self.bitrate.setSuffix(" kb/s")
        self.bitrate_label.setBuddy(self.bitrate)
        self.advanced_form.addRow(self.bitrate_label, self.bitrate)
        advanced_layout.addLayout(self.advanced_form)
        self.merge = QCheckBox()
        advanced_layout.addWidget(self.merge)
        self.lossless = QCheckBox()
        advanced_layout.addWidget(self.lossless)
        self.resize_check = QCheckBox()
        self.max_side = QSpinBox()
        self.max_side.setRange(1, MAX_TIFF_SIDE)
        self.max_side.setValue(2400)
        self.max_side.setSuffix(" px")
        self.advanced_form.addRow(self.resize_check, self.max_side)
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
        self.open_destination = QPushButton()
        self.open_destination.setObjectName("secondary")
        layout.addWidget(self.open_destination)
        self.notice = QLabel()
        self.notice.setObjectName("notice")
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        layout.addStretch()
        scroll = QScrollArea()
        scroll.setObjectName("settingsScroll")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(320)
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
        self.system_action.triggered.connect(lambda: self._set_appearance("system"))
        self.light_action.triggered.connect(lambda: self._set_appearance("light"))
        self.dark_action.triggered.connect(lambda: self._set_appearance("dark"))
        self.language_pt_action.triggered.connect(lambda: self._set_language("pt_BR"))
        self.language_en_action.triggered.connect(lambda: self._set_language("en"))
        self.about_action.triggered.connect(self._show_about)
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
        self.format_search.textChanged.connect(self._update_formats)
        self.lossless.toggled.connect(self._update_settings)
        self.resize_check.toggled.connect(self._update_settings)
        self.quality.valueChanged.connect(self.quality_slider.setValue)
        self.quality_slider.valueChanged.connect(self.quality.setValue)
        self.quality.valueChanged.connect(self._update_quality_preset_state)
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
        self.appearance_menu.setIcon(lucide_icon("monitor", mode, 17))
        self.language_menu.setIcon(lucide_icon("languages", mode, 17))
        self.about_action.setIcon(lucide_icon("info", mode, 17))
        self.system_action.setIcon(lucide_icon("monitor", mode, 17))
        self.light_action.setIcon(lucide_icon("sun", mode, 17))
        self.dark_action.setIcon(lucide_icon("moon", mode, 17))
        self.advanced_toggle.setIcon(
            lucide_icon(
                "chevron-down" if self.advanced_toggle.isChecked() else "chevron-right",
                mode,
                15,
            )
        )
        self.category.set_icon_mode(mode)
        self.formats.set_icon_mode(mode)
        for button, icon_name in (
            (self.add_files, "file-plus"),
            (self.add_folder, "folder-plus"),
            (self.remove, "trash"),
            (self.clear, "x"),
            (self.empty_add_files, "file-plus"),
            (self.empty_add_folder, "folder-plus"),
            (self.choose, "folder-open"),
            (self.open_destination, "folder-open"),
        ):
            button.setIcon(lucide_icon(icon_name, mode, 17))
        self.empty_icon.setPixmap(lucide_icon("files", mode, 38, "accent").pixmap(38, 38))
        self.system_action.setChecked(self.appearance_mode == "system")
        self.light_action.setChecked(self.appearance_mode == "light")
        self.dark_action.setChecked(self.appearance_mode == "dark")
        for row, source in enumerate(self.sources):
            self._render_row(row, source)
        self._translate()

    def _category_changed(self) -> None:
        self.format_search.clear()
        self._update_formats()

    def _format_label(self, target: str) -> str:
        if target == "JPEG":
            return self.t("jpeg_format")
        return FILES[target].name

    def _translate(self) -> None:
        self.workspace_title.setText(self.t("workspace_title"))
        self.workspace_hint.setText(self.t("workspace_hint"))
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
            (self.destination_label, "destination"),
            (self.choose, "choose"),
            (self.open_destination, "open_destination"),
            (self.cancel, "cancel"),
            (self.convert, "convert"),
            (self.no_compression, "no_compression"),
            (self.empty_title, "empty_title"),
            (self.empty_hint, "empty_hint"),
            (self.supported_types, "supported_types"),
            (self.optional_dependencies, "optional_dependencies"),
            (self.empty_add_files, "add_files"),
            (self.empty_add_folder, "add_folder"),
        ):
            widget.setText(self.t(key))
        self.advanced_toggle.setText(
            self.t("advanced_hide" if self.advanced_toggle.isChecked() else "advanced")
        )
        self.settings_button.setText(self.t("settings_menu"))
        self.appearance_menu.setTitle(self.t("appearance"))
        self.language_menu.setTitle(self.t("language"))
        self.system_action.setText(self.t("theme_system"))
        self.dark_action.setText(self.t("theme_dark"))
        self.light_action.setText(self.t("theme_light"))
        self.language_pt_action.setText("Português (Brasil)")
        self.language_en_action.setText("English")
        self.language_pt_action.setChecked(self.language == "pt_BR")
        self.language_en_action.setChecked(self.language == "en")
        self.about_action.setText(self.t("about"))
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
        self.format_search.setPlaceholderText(self.t("search_formats"))
        self.format_search.setToolTip(self.t("search_formats"))
        self.format_search.setAccessibleName(self.t("search_formats"))
        self.quality_hint.setText(self.t("quality_tip"))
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
        for index in range(self.tiff_compression.count()):
            key = "deflate" if self.tiff_compression.itemData(index) else "no_compression"
            self.tiff_compression.setItemText(index, self.t(key))
        self._refresh_targets()
        for row, source in enumerate(self.sources):
            self._render_row(row, source)
        self._update_controls()

    def _update_quality_preset_state(self) -> None:
        for value, button in self.quality_presets.items():
            button.setChecked(self.quality.value() == value)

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
        candidates = source_candidates
        search = self.format_search.text().strip().casefold()
        if search:
            candidates = [
                target
                for target in candidates
                if search in self._format_label(target).casefold() or search in target.casefold()
            ]
        popular = [target for target in POPULAR_FORMATS if target in candidates]
        remaining = [target for target in candidates if target not in popular]
        ordered = candidates if search else popular + remaining
        for index, target in enumerate(ordered):
            if not search and index == len(popular) and popular and remaining:
                self.formats.insertSeparator(self.formats.count())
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
        elif ordered and not search:
            self.formats.setCurrentIndex(self.formats.findData(ordered[0]))
        else:
            self.formats.setCurrentIndex(-1)
        self.formats.setEnabled(bool(ordered))
        self.formats.setPlaceholderText(
            self.t("format_placeholder") if chosen else self.t("format_import_hint")
        )
        show_search = len(source_candidates) >= 10
        self.format_search.setVisible(show_search)
        self.format_search.setEnabled(show_search and bool(candidates))
        self.formats.blockSignals(False)
        self._update_settings()

    @Slot()
    def _update_settings(self) -> None:
        target = self.formats.currentData()
        chosen = self._chosen_sources()
        hint = (
            "output_hint"
            if chosen and self.available_targets
            else ("output_unavailable" if chosen else "format_import_hint")
        )
        self.settings_hint.setText(self.t(hint))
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
            Format.PNG: (self.png_compression, "compression"),
            Format.TIFF: (self.tiff_compression, "compression"),
        }
        widget, key = controls.get(target, (self.no_compression, "compression"))
        self.option_label.setText(self.t(key))
        self.option_label.setBuddy(widget)
        self.option_stack.setCurrentWidget(widget)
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
            alerts.extend(("general", "geo"))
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
        self.notice.setVisible(bool(alerts))
        self._update_controls()

    @Slot(bool)
    def _toggle_advanced(self, expanded: bool) -> None:
        self.advanced_panel.setVisible(expanded and self.advanced_toggle.isVisible())
        self.advanced_toggle.setIcon(
            lucide_icon("chevron-down" if expanded else "chevron-right", self.theme_mode, 15)
        )
        self.advanced_toggle.setText(self.t("advanced_hide" if expanded else "advanced"))

    @Slot()
    def _show_about(self) -> None:
        self.about_dialog = AboutDialog(self.language, self.theme_mode, self)
        self.about_dialog.exec()

    @staticmethod
    def _open_path(path: Path | None) -> None:
        if path is not None and path.exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.fspath(path)))

    @Slot()
    def _open_destination(self) -> None:
        self._open_path(self.destination)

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
        self.destination_text.set_path(path)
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
        self.feedback = None
        self.results.clear()
        self.batch_done = self.batch_cancelled = False
        self.batch_sources = ()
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
        if self.job is not None or not self.sources or self.destination is None:
            return
        target = self.formats.currentData()
        picked = self._chosen_sources()
        if target is None or not picked:
            return
        self._reset_rows(clear_selection=False)
        self.batch_sources = picked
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
            tuple(self.sources), self.destination, settings, self.probes.copy()
        )
        self.job.result.connect(self._on_result)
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

    @Slot()
    def _job_failed(self) -> None:
        self.feedback = ("unexpected", {})

    @Slot()
    def _job_finished(self) -> None:
        job = self.job
        self.job = None
        if isinstance(job, ConversionJob):
            self.batch_done = True
            self.batch_cancelled = job.cancelled.is_set()
            if self.batch_cancelled:
                for row, source in enumerate(self.sources):
                    if source not in self.results:
                        self._render_row(row, source)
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
        status = self.t("cancelled" if skipped else "waiting")
        kind = result.original_format if result and result.original_format else found.kind
        format_text = FILES[kind].name if kind in FILES else "—"
        original = self._size(result.original_bytes if result else found.size)
        output = self._size(result.output_bytes) if result else "—"
        details = ""
        if result is not None:
            if result.issue is not None:
                status = self.t(result.issue.name.lower())
            else:
                status = self.t("converted_notice" if result.notices else "converted")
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
        self.open_destination.setEnabled(self.destination is not None and self.destination.is_dir())
        self.convert.setEnabled(
            idle
            and bool(self.sources)
            and self.destination is not None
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
            self.queue_count.setText(
                self.t("queue_summary", count=len(self.sources), size=size_text)
            )
        else:
            self.queue_count.setText(self.t("ready", count=0))
        self._update_progress()
        self._show_details()

    def _update_progress(self) -> None:
        done = len(self.results)
        total = len(self.batch_sources or self._chosen_sources())
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(done)
        self.progress.setAccessibleName(self.t("processed", done=done, total=total))
        self.progress.setVisible(isinstance(self.job, ConversionJob))
        self.size_summary.clear()
        self.size_summary.hide()
        if self.feedback is not None:
            key, values = self.feedback
            status = self.t(key, **values)
        elif isinstance(self.job, ScanJob):
            status = self.t("scan")
        elif isinstance(self.job, ConversionJob):
            key = "cancelling" if self.job.cancelled.is_set() else "processed"
            status = self.t(key, done=done, total=total)
        elif self.batch_done:
            summary = Summary.from_results(self.results.values())
            status = self.t(
                "report",
                converted=summary.converted,
                failed=summary.failed,
                cancelled=total - done if self.batch_cancelled else 0,
            )
            if summary.converted:
                self.size_summary.setText(self._format_summary(summary))
                self.size_summary.show()
        else:
            status = self.t("idle")
        self.status.setText(status)
        self.status.setAccessibleName(status)

    def _format_summary(self, summary: Summary) -> str:
        sizes = self.t(
            "size_summary",
            original=self._size(summary.original_bytes),
            output=self._size(summary.output_bytes),
        )
        delta = summary.original_bytes - summary.output_bytes
        if not delta:
            return f"{sizes}   /   {self.t('size_same')}"
        percent = self.locale.toString(100 * abs(delta) / summary.original_bytes, "f", 1)
        change = self.t(
            "saved" if delta > 0 else "larger", size=self._size(abs(delta)), percent=percent
        )
        return f"{sizes}   /   {change}"
