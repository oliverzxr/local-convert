"""Desktop workspace for building and converting a queue of images."""

from __future__ import annotations

import os
from html import escape
from pathlib import Path

from PySide6.QtCore import QLocale, Qt, Slot
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .branding import asset_path
from .conversion import Settings
from .core import (
    MAX_TIFF_SIDE,
    Format,
    Options,
    Result,
    Summary,
    has_tiff_deflate,
)
from .jobs import ConversionJob, ScanJob
from .media import AUDIO
from .registry import CATEGORIES, DOC_IDS, FILES, IMAGE_IDS, SLIDE_IDS, SUFFIXES, Probe, targets
from .strings import TRANSLATIONS

HEADERS = ("name", "format", "original", "output", "status")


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


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("LocalConvert")
        self.setWindowIcon(QIcon(str(asset_path("localconvert.png"))))
        self.setAcceptDrops(True)
        self.resize(1080, 700)
        self.setMinimumSize(940, 640)

        self.language = "pt_BR" if QLocale.system().name().startswith("pt") else "en"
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
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(15)
        layout.addLayout(self._build_header())
        layout.addWidget(rule())
        content = QHBoxLayout()
        content.setSpacing(17)
        content.addLayout(self._build_queue(), 1)
        content.addWidget(self._build_settings())
        layout.addLayout(content, 1)
        layout.addWidget(rule())
        layout.addLayout(self._build_footer())
        self._connect_controls()
        self._translate()

    def t(self, key: str, **values: object) -> str:
        return TRANSLATIONS[self.language][key].format(**values)

    def _build_header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.brand_icon = QLabel()
        self.brand_icon.setObjectName("brandIcon")
        self.brand_icon.setPixmap(QIcon(str(asset_path("localconvert.png"))).pixmap(38, 38))
        self.brand_icon.setAccessibleName("LocalConvert")
        row.addWidget(self.brand_icon)
        row.addSpacing(4)
        title = QLabel("LocalConvert")
        title.setObjectName("title")
        self.subtitle = muted()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(title)
        titles.addWidget(self.subtitle)
        row.addLayout(titles)
        row.addStretch()
        self.privacy = muted()
        row.addWidget(self.privacy)
        row.addSpacing(8)
        self.languages = QComboBox()
        self.languages.setAccessibleName("Idioma / Language")
        self.languages.addItem("Português (Brasil)", "pt_BR")
        self.languages.addItem("English", "en")
        self.languages.setCurrentIndex(self.languages.findData(self.language))
        row.addWidget(self.languages)
        return row

    def _build_queue(self) -> QVBoxLayout:
        queue = QVBoxLayout()
        queue.setSpacing(9)
        heading = QHBoxLayout()
        self.queue_title = section()
        self.queue_count = muted()
        heading.addWidget(self.queue_title)
        heading.addStretch()
        heading.addWidget(self.queue_count)
        queue.addLayout(heading)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)
        self.add_files = QPushButton()
        self.add_folder = QPushButton()
        self.remove = QPushButton()
        self.clear = QPushButton()
        for button in (self.add_files, self.add_folder, self.remove, self.clear):
            toolbar.addWidget(button)
        toolbar.addStretch()
        queue.addLayout(toolbar)

        self.table = QTableWidget(0, len(HEADERS))
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(32)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column, width in enumerate((64, 80, 80, 150), start=1):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
            header.resizeSection(column, width)
        self.drop = QPushButton()
        self.drop.setObjectName("drop")
        self.drop.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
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
        return queue

    def _build_settings(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("sidebar")
        panel.setFixedWidth(286)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 15, 16, 15)
        layout.setSpacing(11)
        self.settings_title = section()
        layout.addWidget(self.settings_title)

        form = QFormLayout()
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.category_label = QLabel()
        self.category = QComboBox()
        self.category_label.setBuddy(self.category)
        form.addRow(self.category_label, self.category)
        self.format_label = QLabel()
        self.formats = QComboBox()
        self.format_label.setBuddy(self.formats)
        form.addRow(self.format_label, self.formats)

        self.option_label = QLabel()
        self.option_stack = QStackedWidget()
        self.quality = QSpinBox()
        self.quality.setRange(1, 100)
        self.quality.setValue(85)
        self.quality.setSuffix("%")
        self.png_compression = QSpinBox()
        self.png_compression.setRange(0, 9)
        self.png_compression.setValue(6)
        self.tiff_compression = QComboBox()
        if has_tiff_deflate():
            self.tiff_compression.addItem("", True)
        self.tiff_compression.addItem("", False)
        self.no_compression = muted()
        for widget in (
            self.quality,
            self.png_compression,
            self.tiff_compression,
            self.no_compression,
        ):
            self.option_stack.addWidget(widget)
        form.addRow(self.option_label, self.option_stack)

        self.dpi_label = QLabel()
        self.dpi = QSpinBox()
        self.dpi.setRange(36, 600)
        self.dpi.setValue(150)
        self.dpi_label.setBuddy(self.dpi)
        form.addRow(self.dpi_label, self.dpi)
        self.pages_label = QLabel()
        self.pages = QLineEdit()
        self.pages.setMaxLength(200)
        self.pages_label.setBuddy(self.pages)
        form.addRow(self.pages_label, self.pages)
        self.bitrate_label = QLabel()
        self.bitrate = QSpinBox()
        self.bitrate.setRange(64, 320)
        self.bitrate.setValue(192)
        self.bitrate.setSuffix(" kb/s")
        self.bitrate_label.setBuddy(self.bitrate)
        form.addRow(self.bitrate_label, self.bitrate)
        self.options_form = form
        layout.addLayout(form)
        self.merge = QCheckBox()
        layout.addWidget(self.merge)
        self.selection_only = QCheckBox()
        layout.addWidget(self.selection_only)

        self.lossless = QCheckBox()
        layout.addWidget(self.lossless)
        self.resize_check = QCheckBox()
        self.max_side = QSpinBox()
        self.max_side.setRange(1, MAX_TIFF_SIDE)
        self.max_side.setValue(2400)
        self.max_side.setSuffix(" px")
        resize_row = QHBoxLayout()
        resize_row.addWidget(self.resize_check, 1)
        resize_row.addWidget(self.max_side)
        layout.addLayout(resize_row)

        layout.addSpacing(3)
        layout.addWidget(rule())
        self.destination_label = QLabel()
        self.destination_text = QLineEdit()
        self.destination_text.setReadOnly(True)
        self.destination_label.setBuddy(self.destination_text)
        self.choose = QPushButton()
        destination_row = QHBoxLayout()
        destination_row.addWidget(self.destination_text, 1)
        destination_row.addWidget(self.choose)
        layout.addWidget(self.destination_label)
        layout.addLayout(destination_row)
        self.notice = QLabel()
        self.notice.setObjectName("notice")
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.notice.setWordWrap(True)
        layout.addWidget(self.notice)
        layout.addStretch()
        self.settings = panel
        return panel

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
        self.languages.currentIndexChanged.connect(self._change_language)
        self.add_files.clicked.connect(self._select_files)
        self.drop.clicked.connect(self._select_files)
        self.add_folder.clicked.connect(self._select_folder)
        self.remove.clicked.connect(self._remove_selected)
        self.clear.clicked.connect(self._clear_queue)
        self.choose.clicked.connect(self._choose_destination)
        self.convert.clicked.connect(self._start_batch)
        self.cancel.clicked.connect(self._cancel_batch)
        self.category.currentIndexChanged.connect(self._update_formats)
        self.formats.currentIndexChanged.connect(self._update_settings)
        self.lossless.toggled.connect(self._update_settings)
        self.resize_check.toggled.connect(self._update_settings)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.selection_only.toggled.connect(self._refresh_targets)
        self.remove_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Delete), self.table)
        self.remove_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.remove_shortcut.activated.connect(self._remove_selected)

    @Slot()
    def _change_language(self) -> None:
        self.language = self.languages.currentData()
        self.locale = QLocale(self.language)
        self._translate()

    def _translate(self) -> None:
        for widget, key in (
            (self.subtitle, "subtitle"),
            (self.privacy, "privacy"),
            (self.queue_title, "queue"),
            (self.add_files, "add_files"),
            (self.add_folder, "add_folder"),
            (self.remove, "remove"),
            (self.clear, "clear"),
            (self.settings_title, "settings"),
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
            (self.cancel, "cancel"),
            (self.convert, "convert"),
            (self.no_compression, "no_compression"),
        ):
            widget.setText(self.t(key))
        self.privacy.setToolTip(self.t("privacy_tip"))
        self.drop.setText(f"{self.t('drop')}\n{self.t('drop_hint')}")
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
        for index in range(self.tiff_compression.count()):
            key = "deflate" if self.tiff_compression.itemData(index) else "no_compression"
            self.tiff_compression.setItemText(index, self.t(key))
        self._refresh_targets()
        for row, source in enumerate(self.sources):
            self._render_row(row, source)
        self._update_controls()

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
        self.available_targets = targets([self.probes[path] for path in chosen])
        previous = self.category.currentData()
        self.category.blockSignals(True)
        self.category.clear()
        for item in CATEGORIES:
            if any(FILES[target].category == item for target in self.available_targets):
                self.category.addItem(self.t(item), item)
        index = self.category.findData(previous)
        if index >= 0:
            self.category.setCurrentIndex(index)
        self.category.blockSignals(False)
        self._update_formats()

    @Slot()
    def _update_formats(self) -> None:
        previous = self.formats.currentData()
        self.formats.blockSignals(True)
        self.formats.clear()
        chosen = self._chosen_sources()
        kinds = {self.probes[path].kind for path in chosen if self.probes[path].kind is not None}
        for target in self.available_targets:
            if FILES[target].category == self.category.currentData():
                label = (
                    self.t("text_pdf")
                    if target == "PDF" and kinds and kinds <= DOC_IDS | SLIDE_IDS
                    else FILES[target].name
                )
                self.formats.addItem(label, target)
        index = self.formats.findData(previous)
        if index >= 0:
            self.formats.setCurrentIndex(index)
        self.formats.blockSignals(False)
        self._update_settings()

    @Slot()
    def _update_settings(self) -> None:
        target = self.formats.currentData()
        chosen = self._chosen_sources()
        kinds = {self.probes[path].kind for path in chosen}
        image_source = not kinds or bool(kinds & IMAGE_IDS)
        pdf_source = "PDF" in kinds
        raster = target is not None and target in Format
        lossless = target == Format.WEBP and self.lossless.isChecked()
        self.lossless.setVisible(target == Format.WEBP)
        self.resize_check.setVisible(raster and image_source and not pdf_source)
        self.max_side.setVisible(raster and image_source and not pdf_source)
        self.max_side.setEnabled(self.resize_check.isChecked())
        self.merge.setVisible(target == "PDF" and len(chosen) > 1 and kinds <= IMAGE_IDS)
        self.options_form.setRowVisible(
            self.pages, pdf_source or (image_source and target == "PDF")
        )
        self.options_form.setRowVisible(
            self.dpi, (raster and pdf_source) or (image_source and target == "PDF")
        )
        self.options_form.setRowVisible(
            self.bitrate, target in AUDIO and target not in {"WAV", "FLAC"}
        )
        controls = {
            Format.JPEG: (self.quality, "quality"),
            Format.WEBP: (self.quality, "quality"),
            Format.AVIF: (self.quality, "quality"),
            Format.HEIF: (self.quality, "quality"),
            Format.JXL: (self.quality, "quality"),
            Format.PNG: (self.png_compression, "compression"),
            Format.TIFF: (self.tiff_compression, "compression"),
        }
        widget, key = controls.get(target, (self.no_compression, "compression"))
        self.option_label.setText(self.t(key))
        self.option_label.setBuddy(widget)
        self.option_stack.setCurrentWidget(widget)
        self.options_form.setRowVisible(
            self.option_stack, raster and not lossless and target in controls
        )

        alerts = []
        if pdf_source:
            if raster:
                alerts.extend(("pdf_archive", "pdf_content"))
            else:
                alerts.append("pdf_content" if target == "PDF" else "text_layout")
        elif image_source and raster:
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
        elif target == "PDF" and image_source:
            alerts.append("images_pdf")
        elif target is not None and FILES[target].category in {"audio", "video"}:
            alerts.append("media_tracks")
        elif target is not None and FILES[target].category == "tables":
            alerts.append("table_formulas")
        elif target is not None:
            alerts.append("text_layout")
        else:
            alerts.append("no_common")
        self.notice.setText("\n".join(self.t(key) for key in alerts))
        self._update_controls()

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
        self.destination_text.setText(os.fspath(path))
        self.destination_text.setToolTip(plain_tooltip(os.fspath(path)))
        self.destination_text.setCursorPosition(0)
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
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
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
            if column in (2, 3):
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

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
        self.convert.setEnabled(
            idle
            and bool(self.sources)
            and self.destination is not None
            and self.formats.count() > 0
        )
        self.cancel.setVisible(isinstance(self.job, ConversionJob))
        self.cancel.setEnabled(
            isinstance(self.job, ConversionJob) and not self.job.cancelled.is_set()
        )
        self.selection_only.setVisible(
            len(self.sources) > 1
            and (self.table.selectionModel().hasSelection() or self.selection_only.isChecked())
        )
        self.queue_count.setText(self.t("ready", count=len(self.sources)))
        self._update_progress()
        self._show_details()

    def _update_progress(self) -> None:
        done = len(self.results)
        total = len(self.batch_sources or self._chosen_sources())
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(done)
        self.progress.setAccessibleName(self.t("processed", done=done, total=total))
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
