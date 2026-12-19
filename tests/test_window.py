import os
from collections.abc import Callable, Iterator
from pathlib import Path
from string import Formatter
from threading import Event
from time import monotonic

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PIL import Image
from PySide6.QtCore import QEvent, QMimeData, QPoint, QPointF, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QScrollArea,
)

import localconvert.window as window_module
from localconvert import jobs
from localconvert.core import Issue, Notice, Options, Result
from localconvert.icons import lucide_icon
from localconvert.registry import Probe
from localconvert.strings import EN, PT
from localconvert.theme import THEMES, apply_theme
from localconvert.window import (
    MainWindow,
    PreferencesDialog,
    ThirdPartyLicensesDialog,
    plain_tooltip,
)


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    QSettings.setPath(
        QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path / "settings")
    )
    settings = QSettings(
        QSettings.Format.IniFormat,
        QSettings.Scope.UserScope,
        "LocalConvert",
        "LocalConvert",
    )
    settings.clear()
    # Keep assertions in this suite independent of the runner's system locale.
    settings.setValue("language", "pt_BR")
    settings.sync()
    monkeypatch.setattr(
        window_module,
        "QSettings",
        lambda organization, application: QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            organization,
            application,
        ),
    )


@pytest.fixture(scope="module")
def app() -> Iterator[QApplication]:
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    yield app
    for widget in tuple(app.topLevelWidgets()):
        job = getattr(widget, "job", None)
        if job is not None and job.isRunning():
            cancelled = getattr(job, "cancelled", None)
            if cancelled is not None:
                cancelled.set()
            job.wait()
        widget.close()
        widget.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


@pytest.fixture
def window(app: QApplication) -> Iterator[MainWindow]:
    widget = MainWindow()
    widget.show()
    yield widget
    widget.close()
    wait_until(lambda: widget.job is None)
    widget.deleteLater()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def wait_until(check: Callable[[], bool], timeout: float = 5) -> None:
    deadline = monotonic() + timeout
    while not check() and monotonic() < deadline:
        app = QApplication.instance()
        if app is not None:
            app.processEvents()
        QTest.qWait(10)
    assert check()


def test_translation_keys() -> None:
    keys = {issue.name.lower() for issue in Issue} | {notice.name.lower() for notice in Notice}
    assert EN.keys() == PT.keys()
    assert keys <= EN.keys()

    def placeholders(value: str) -> set[str]:
        return {
            field.split(".", maxsplit=1)[0].split("[", maxsplit=1)[0]
            for _, field, _, _ in Formatter().parse(value)
            if field is not None
        }

    assert all(placeholders(EN[key]) == placeholders(PT[key]) for key in EN)


def test_semantic_text_colors_meet_wcag_aa_in_both_themes() -> None:
    def luminance(color: str) -> float:
        channels = [int(color[index : index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [
            value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
            for value in channels
        ]
        weights = (0.2126, 0.7152, 0.0722)
        return sum(value * weight for value, weight in zip(linear, weights, strict=True))

    def contrast(foreground: str, background: str) -> float:
        lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
        return (lighter + 0.05) / (darker + 0.05)

    for colors in THEMES.values():
        for foreground, background in (
            ("text", "canvas"),
            ("text", "surface"),
            ("muted", "surface"),
            ("link", "surface"),
            ("link_hover", "surface"),
            ("accent_text", "accent"),
            ("success", "success_bg"),
            ("warning", "warning_bg"),
            ("danger", "danger_bg"),
        ):
            assert contrast(colors[foreground], colors[background]) >= 4.5


def test_brand_identity_is_present_in_window(window: MainWindow) -> None:
    from localconvert.branding import asset_path

    assert not window.windowIcon().isNull()
    assert not window.brand_icon.pixmap().isNull()
    assert all(
        asset_path(name).is_file()
        for name in ("localconvert.svg", "localconvert.png", "localconvert.ico")
    )


def test_interface_icon_assets_render_for_both_themes() -> None:
    for mode in ("dark", "light"):
        for name in ("settings", "chevron-down", "image", "file-plus", "lock-keyhole"):
            icon = lucide_icon(name, mode, 16)
            assert not icon.isNull()


def test_window_converts_files_and_updates_localized_results(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "sintético.png"
    bad = tmp_path / "corrompido.png"
    destination = tmp_path / "output"
    destination.mkdir()
    with Image.new("RGB", (100, 50)) as image:
        image.save(source)
    bad.write_bytes(b"invalid")

    monkeypatch.setattr(
        QFileDialog, "getOpenFileNames", lambda *_a, **_kw: ([str(source), str(bad)], "")
    )
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_a: str(destination))
    window.add_files.click()
    wait_until(lambda: window.job is None)
    assert window.table.rowCount() == 2
    assert window.convert.isEnabled()
    window.choose.click()
    window.resize(1366, 768)
    QApplication.processEvents()
    settings_scroll = window.findChild(QScrollArea, "settingsScroll")
    assert settings_scroll is not None
    assert settings_scroll.verticalScrollBar().maximum() == 0
    assert window.convert.isEnabled()
    window._set_language("pt_BR")
    assert "originais" in window.notice.text()
    assert "se houver" in window.notice.text()
    assert "podem ser omitidos" in window.notice.text()
    assert "só a primeira página" not in window.notice.text()
    assert not window.size_summary.isVisible()
    window.convert.click()
    wait_until(lambda: window.job is None)

    assert (destination / "sintético.jpg").is_file()
    assert window.table.item(0, 1).text() == "PNG"
    assert window.table.item(1, 4).text() == PT["failed"]
    window.table.selectRow(1)
    assert window.details.text() == PT["unrecognized"]
    assert window.progress.value() == 2
    assert "Convertidos 1" in window.status.text()
    assert window.size_summary.isVisible()
    assert " ms" in window.size_summary.text() or " s" in window.size_summary.text()

    window._set_language("en")
    assert window.table.item(1, 4).text() == EN["failed"]
    assert window.details.text() == EN["unrecognized"]
    window.remove.click()
    assert window.sources == [source]


def test_folder_drop_deduplicates(window: MainWindow, tmp_path: Path) -> None:
    source = tmp_path / "map.png"
    source.touch()
    data = QMimeData()
    data.setUrls(
        [
            QUrl.fromLocalFile(os.fspath(source)),
            QUrl.fromLocalFile(os.fspath(tmp_path)),
            QUrl("https://example.test/image.png"),
        ]
    )
    action = Qt.DropAction.CopyAction
    button = Qt.MouseButton.LeftButton
    keyboard = Qt.KeyboardModifier.NoModifier
    enter = QDragEnterEvent(QPointF(1, 1), action, data, button, keyboard)
    window.dragEnterEvent(enter)
    assert enter.isAccepted()
    drop = QDropEvent(QPointF(1, 1), action, data, button, keyboard)
    window.dropEvent(drop)
    assert drop.isAccepted()
    wait_until(lambda: window.job is None)
    assert window.sources == [source]


def test_cancel_button_keeps_interface_responsive(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "synthetic.png"
    Image.new("RGB", (10, 10)).save(source)
    entered = Event()

    def blocked_encoder(
        _sources: tuple[Path, ...],
        _destination: Path,
        _options: Options,
        cancelled: Event,
        _probes: object,
        _on_start: object,
    ) -> Iterator[Result]:
        entered.set()
        assert cancelled.wait(5)
        return iter(())

    monkeypatch.setattr(jobs, "convert_batch", blocked_encoder)
    window.add_paths([source])
    wait_until(lambda: window.job is None)
    window.set_destination(tmp_path)
    window.convert.click()
    wait_until(entered.is_set)
    assert window.cancel.isVisible()
    assert window.progress.isVisible()
    assert not window.convert.isEnabled()
    window.cancel.click()
    wait_until(lambda: window.job is None)
    assert window.table.item(0, 4).text() == window.t("cancelled")
    assert not window.progress.isVisible()
    assert window.convert.isEnabled()


def test_privacy_indicator_is_localized_and_tooltips_treat_paths_as_text(
    window: MainWindow,
) -> None:
    for language in ("pt_BR", "en"):
        window._set_language(language)
        assert window.privacy.isVisible()
        assert window.privacy.text() == window.t("privacy")
    assert (
        plain_tooltip("folder/<img> & input.png") == "<qt>folder/&lt;img&gt; &amp; input.png</qt>"
    )


def test_heterogeneous_queue_can_convert_selected_rows(window: MainWindow, tmp_path: Path) -> None:
    raster = tmp_path / "source.png"
    with Image.new("RGB", (20, 12)) as image:
        image.save(raster)
    table = tmp_path / "table.csv"
    table.write_text("item,value\nA,7", encoding="utf-8")
    window.add_paths([raster, table])
    wait_until(lambda: window.job is None)
    window.set_destination(tmp_path)
    assert not window.convert.isEnabled()
    window.table.selectRow(1)
    window.selection_only.setChecked(True)
    assert window.formats.findData("XLSX") >= 0
    window.formats.setCurrentIndex(window.formats.findData("XLSX"))
    window.convert.click()
    wait_until(lambda: window.job is None)
    assert (tmp_path / "table.xlsx").is_file()
    assert not (tmp_path / "source.jpg").exists()
    assert window.progress.maximum() == 1


def test_theme_language_and_brand_assets_stay_in_sync(window: MainWindow) -> None:
    assert not window.notice.isVisible()
    window._set_appearance("dark")
    dark_color = window.windowIcon().pixmap(16, 16).toImage().pixelColor(1, 8)
    assert dark_color.name() == "#202026"

    window._set_appearance("light")
    light_color = window.windowIcon().pixmap(16, 16).toImage().pixelColor(1, 8)
    assert light_color.name() == "#f1f0f5"
    assert window.theme_mode == "light"

    window._set_language("en")
    assert window.settings_button.text() == EN["settings_menu"]
    assert window.advanced_toggle.text() == EN["advanced"]
    window._set_language("pt_BR")
    assert window.settings_button.text() == PT["settings_menu"]


def test_empty_state_has_no_preselected_output_or_idle_progress(window: MainWindow) -> None:
    assert not window.empty_icon.pixmap().isNull()
    assert window.category.count() == 0
    assert window.category.currentData() is None
    assert not window.category.isEnabled()
    assert window.category.placeholderText() == window.t("category_placeholder")
    assert window.formats.count() == 0
    assert window.formats.currentData() is None
    assert not window.formats.isEnabled()
    assert window.formats.placeholderText() == window.t("format_import_hint")
    assert window.queue_stack.currentWidget() is window.drop
    assert not window.toolbar_frame.isVisible()
    assert window.empty_title.text() == PT["empty_title"]
    assert window.empty_hint.text() == PT["empty_hint"]
    assert window.supported_formats_button.text() == PT["supported_formats"]
    assert not hasattr(window.formats, "search_popup")
    assert not window.progress.isVisible()
    window.resize(1366, 768)
    QApplication.processEvents()
    scroll = window.findChild(QScrollArea, "settingsScroll")
    assert scroll is not None
    assert scroll.verticalScrollBar().maximum() == 0


def test_preferences_persist_language_appearance_quality_and_destination(
    window: MainWindow, tmp_path: Path
) -> None:
    destination = tmp_path / "saved-output"
    destination.mkdir()
    window.set_destination(destination)
    assert window.settings_button.menu() is None

    dialog = PreferencesDialog(window)
    dialog.languageChanged.connect(window._set_language)
    dialog.appearanceChanged.connect(window._set_appearance)
    dialog.qualityChanged.connect(window._set_default_quality)
    dialog.destinationModeChanged.connect(window._set_destination_mode)
    dialog.customDestinationChanged.connect(window._set_custom_destination)
    assert [dialog.tabs.tabText(index) for index in range(dialog.tabs.count())] == [
        PT["settings_general"],
        PT["settings_appearance"],
        PT["settings_conversion"],
        PT["settings_components"],
        PT["about"],
    ]

    previous_format = window.formats.currentData()
    dialog.language_combo.setCurrentIndex(dialog.language_combo.findData("en"))
    dialog.appearance_combo.setCurrentIndex(dialog.appearance_combo.findData("light"))
    dialog.destination_mode_combo.setCurrentIndex(dialog.destination_mode_combo.findData("custom"))
    dialog.customDestinationChanged.emit(os.fspath(destination))
    dialog.default_quality.setValue(91)
    assert window.language == "en"
    assert window.appearance_mode == "light"
    assert window.formats.currentData() == previous_format
    assert window.quality.value() == window.quality_slider.value() == 91
    assert all(button.isChecked() is False for button in window.quality_presets.values())
    dialog.close()

    restored = MainWindow()
    try:
        assert restored.language == "en"
        assert restored.appearance_mode == "light"
        assert restored.theme_mode == "light"
        assert restored.destination == destination
        assert restored.quality_value == 91
        assert restored.quality.value() == 91
    finally:
        restored.close()


def test_preferences_fit_short_sections_and_scroll_component_details(window: MainWindow) -> None:
    dialog = PreferencesDialog(window)
    assert dialog.height() == 360
    initial = dialog.height()
    dialog.tabs.setCurrentIndex(dialog.SECTIONS.index("components"))
    QApplication.processEvents()
    assert dialog.height() > initial
    scroll = dialog.findChild(QScrollArea, "componentsScroll")
    assert scroll is not None and scroll.widgetResizable()
    dialog.tabs.setCurrentIndex(dialog.SECTIONS.index("general"))
    assert dialog.height() > initial
    dialog.close()


def test_default_destination_is_created_only_when_conversion_starts(
    app: QApplication, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    documents = tmp_path / "Documents"
    monkeypatch.setattr(
        MainWindow, "_default_destination", staticmethod(lambda: documents / "LocalConvert")
    )
    window = MainWindow()
    try:
        destination = documents / "LocalConvert"
        assert window.destination == destination
        assert not destination.exists()
        source = tmp_path / "default-target.png"
        Image.new("RGB", (12, 8), (50, 100, 150)).save(source)
        window.add_paths([source])
        wait_until(lambda: window.job is None)
        assert window.convert.isEnabled()
        window.formats.setCurrentIndex(window.formats.findData("PNG"))
        window.convert.click()
        wait_until(lambda: window.job is None)
        assert (destination / "default-target.png").is_file()
    finally:
        window.close()
        window.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def test_same_source_destination_keeps_mixed_batch_files_local(
    window: MainWindow, tmp_path: Path
) -> None:
    folders = (tmp_path / "one", tmp_path / "two")
    sources = []
    originals = {}
    for index, folder in enumerate(folders):
        folder.mkdir()
        source = folder / f"source-{index}.jpg"
        Image.new("RGB", (12, 8), (30 + index, 90, 150)).save(source, format="JPEG")
        sources.append(source)
        originals[source] = source.read_bytes()
    window._set_destination_mode("source")
    assert window.destination is None
    window.add_paths(sources)
    wait_until(lambda: window.job is None)
    window.formats.setCurrentIndex(window.formats.findData("PNG"))
    window.convert.click()
    wait_until(lambda: window.job is None)
    for source in sources:
        assert source.read_bytes() == originals[source]
        assert source.with_suffix(".png").is_file()


def test_png_compression_presets_and_inline_license_viewer(
    window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "compression.jpg"
    Image.new("RGB", (8, 8), (140, 80, 20)).save(source, format="JPEG")
    window.add_paths([source])
    wait_until(lambda: window.job is None)
    window.formats.setCurrentIndex(window.formats.findData("PNG"))
    assert window.png_compression.value() == 6
    window.png_presets[1].click()
    assert window.png_compression.value() == 1
    assert window.png_presets[1].isChecked()
    window.png_compression.setValue(4)
    assert not any(button.isChecked() for button in window.png_presets.values())
    window._set_language("en")
    assert "lossless" in window.png_hint.text().lower()
    assert window.max_side_label.text() == EN["resize_max_side"]

    from localconvert.branding import asset_path

    viewer = ThirdPartyLicensesDialog(window, "en")
    try:
        titles = [
            viewer.document_selector.itemText(index)
            for index in range(viewer.document_selector.count())
        ]
        assert "LICENSE" in titles
        assert "THIRD_PARTY_NOTICES.md" in titles
        assert any("lucide" in title.lower() for title in titles)
        assert viewer.viewer.toPlainText()
        viewer.document_selector.setCurrentIndex(titles.index("THIRD_PARTY_NOTICES.md"))
        assert "Lucide" in viewer.viewer.toPlainText()
        assert viewer.language == "en"

        read_text = Path.read_text
        unavailable = viewer.documents[titles.index("THIRD_PARTY_NOTICES.md")][0]

        def fail_for_notice(path: Path, *args: object, **kwargs: object) -> str:
            if path == unavailable:
                raise OSError("synthetic unavailable license")
            return read_text(path, *args, **kwargs)

        monkeypatch.setattr(Path, "read_text", fail_for_notice)
        viewer.document_selector.setCurrentIndex(titles.index("LICENSE"))
        viewer.document_selector.setCurrentIndex(titles.index("THIRD_PARTY_NOTICES.md"))
        assert EN["license_unavailable"] in viewer.viewer.toPlainText()
        assert asset_path("localconvert.svg").is_file()
    finally:
        viewer.close()


def test_settings_button_survives_restart_import_conversion_and_repeated_dialogs(
    window: MainWindow, tmp_path: Path
) -> None:
    def open_and_close(owner: MainWindow) -> None:
        observed: list[bool] = []

        def close_dialog() -> None:
            dialog = owner.preferences_dialog
            observed.append(dialog is not None and dialog.isVisible())
            if dialog is not None:
                dialog.accept()

        QTimer.singleShot(10, close_dialog)
        owner.settings_button.click()
        assert observed == [True]
        assert owner.preferences_dialog is not None
        assert not owner.preferences_dialog.isVisible()

    source = tmp_path / "settings-button.png"
    Image.new("RGBA", (24, 18), (64, 96, 144, 180)).save(source)
    destination = tmp_path / "settings-button-output"
    destination.mkdir()
    window.add_paths([source])
    wait_until(lambda: window.job is None)
    window.set_destination(destination)

    for language, appearance in (("en", "light"), ("pt_BR", "dark"), ("en", "dark")):
        window._set_language(language)
        window._set_appearance(appearance)
        open_and_close(window)

    png_index = window.formats.findData("PNG")
    assert png_index >= 0
    window.formats.setCurrentIndex(png_index)
    window._start_batch()
    wait_until(lambda: window.job is None)
    assert window.results[source].issue is None
    assert window.results[source].output is not None
    open_and_close(window)

    restored = MainWindow()
    try:
        assert restored.language == "en"
        assert restored.appearance_mode == "dark"
        restored.add_paths([source])
        wait_until(lambda: restored.job is None)
        open_and_close(restored)
        open_and_close(restored)
    finally:
        restored.close()
        wait_until(lambda: restored.job is None)
        restored.deleteLater()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        QApplication.processEvents()


def test_supported_formats_action_opens_the_components_section(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = PreferencesDialog(window)
    window.preferences_dialog = dialog
    monkeypatch.setattr(PreferencesDialog, "exec", lambda _dialog: 0)
    window.supported_formats_button.click()
    assert dialog.tabs.currentIndex() == dialog.SECTIONS.index("components")
    assert dialog.ffmpeg_label.text() == "FFmpeg / FFprobe"
    assert dialog.image_input_formats.text().startswith(window.t("supported_image_inputs") + ": ")
    dialog.close()


def test_search_only_filters_popup_and_preserves_confirmed_format(
    window: MainWindow, tmp_path: Path
) -> None:
    source = tmp_path / "synthetic.jpg"
    Image.new("RGB", (12, 8), (90, 70, 50)).save(source, format="JPEG")
    window.add_paths([source])
    wait_until(lambda: window.job is None)
    window.set_destination(tmp_path)

    assert window.formats.currentData() == "JPEG"
    assert window.formats.currentText() == "JPG / JPEG"
    full_targets = set(window.available_targets)
    combo_items = [window.formats.itemData(i) for i in range(window.formats.count())]
    assert None not in combo_items
    assert len(combo_items) == len(set(combo_items))
    selected_format = window.formats.currentData()
    selected_quality = window.quality.value()
    current_notice = window.notice.text()
    window.formats.showPopup()
    search = window.formats.search_edit
    QApplication.processEvents()
    QTest.qWait(20)
    assert search.isVisible()
    search.setText("png")
    QApplication.processEvents()
    assert any(
        window.formats.popup_list.item(index).data(Qt.ItemDataRole.UserRole) == "PNG"
        for index in range(window.formats.popup_list.count())
    )
    assert window.formats.currentData() == selected_format
    assert window.quality.value() == selected_quality
    assert window.quality_widget.isVisible()
    assert window.notice.text() == current_notice
    assert window.convert.isEnabled()
    assert set(window.available_targets) == full_targets

    for query in ("jpg", "jpeg"):
        search.setText(query)
        QApplication.processEvents()
        assert any(
            window.formats.popup_list.item(index).data(Qt.ItemDataRole.UserRole) == "JPEG"
            for index in range(window.formats.popup_list.count())
        )
        assert window.formats.currentData() == selected_format

    search.setText("S")
    QApplication.processEvents()
    QTest.qWait(20)
    assert window.formats.search_popup.height() < 160
    assert window.formats.popup_list.count() == 1
    assert window.formats.popup_list.item(0).text() == window.t("no_formats_found")
    assert window.formats.popup_list.item(0).flags() == Qt.ItemFlag.NoItemFlags
    assert search.isEnabled()
    assert window.formats.currentData() == selected_format
    assert window.quality_widget.isVisible()
    assert window.notice.text() == current_notice
    assert window.convert.isEnabled()
    assert set(window.available_targets) == full_targets
    QTest.keyClick(search, Qt.Key.Key_Down)
    assert QApplication.focusWidget() is search
    QTest.keyClicks(search, "xyz")
    assert window.formats.popup_list.count() == 1
    assert window.formats.currentData() == selected_format

    search.setText("not-a-format")
    QTest.keyClick(search, Qt.Key.Key_Backspace)
    assert search.text() == "not-a-forma"
    search.clear()
    search.setText("no-match")
    clear_button = window.formats.search_clear
    assert clear_button is not None and clear_button.isVisible()
    assert clear_button.accessibleName() == window.t("clear_search")
    clear_button.click()
    QApplication.processEvents()
    assert search.text() == ""
    assert window.formats.currentData() == selected_format
    assert window.quality.value() == selected_quality

    QTest.keyClick(search, Qt.Key.Key_Escape)
    QApplication.processEvents()
    assert not window.formats.search_popup.isVisible()
    assert window.formats.currentData() == selected_format
    window.formats.showPopup()
    QApplication.processEvents()
    QTest.mouseClick(window.table, Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    assert not window.formats.search_popup.isVisible()
    assert window.formats.currentData() == selected_format
    assert QApplication.focusWidget() is window.table
    window.formats.showPopup()
    QApplication.processEvents()

    for index in range(window.formats.popup_list.count()):
        item = window.formats.popup_list.item(index)
        if item.text() == window.t("popular_formats") or item.text() == window.t("other_formats"):
            assert not item.flags() & Qt.ItemFlag.ItemIsSelectable

    search.setText("png")
    QTest.keyClick(search, Qt.Key.Key_Down)
    QTest.keyClick(window.formats.popup_list, Qt.Key.Key_Return)
    QApplication.processEvents()
    assert window.formats.currentData() == "PNG"
    assert not window.formats.search_popup.isVisible()
    assert not window.quality_presets_widget.isVisible()

    window.formats.setCurrentIndex(window.formats.findData("JPEG"))
    assert window.quality.value() == window.quality_slider.value() == selected_quality
    window.quality_presets[70].click()
    assert window.quality.value() == window.quality_slider.value() == 70
    window.quality_slider.setValue(95)
    assert window.quality.value() == 95
    assert window.quality_presets[95].isChecked()
    window.quality.setFocus()
    window.quality.selectAll()
    QTest.keyClicks(window.quality, "88")
    QTest.keyClick(window.quality, Qt.Key.Key_Enter)
    assert window.quality.value() == window.quality_slider.value() == 88
    assert not any(button.isChecked() for button in window.quality_presets.values())

    png_index = window.formats.findData("PNG")
    window.formats.setCurrentIndex(png_index)
    assert not window.quality_presets_widget.isVisible()
    assert window.png_compression.value() == 6
    window.quality.setValue(70)
    assert window.png_compression.value() == 6
    assert window.preferences.value("jpeg_quality", type=int) == 88
    defaults = PreferencesDialog(window)
    defaults.qualityChanged.connect(window._set_default_quality)
    defaults.default_quality.setValue(92)
    assert window.quality.value() == 70
    assert window.preferences.value("jpeg_quality", type=int) == 92
    defaults.close()
    window.formats.setCurrentIndex(window.formats.findData("JPEG"))
    assert window.quality.value() == 92


def test_single_file_queue_uses_singular_copy(window: MainWindow, tmp_path: Path) -> None:
    source = tmp_path / "single.png"
    Image.new("RGB", (6, 4), (20, 40, 60)).save(source)
    window.add_paths([source])
    wait_until(lambda: window.job is None)
    assert window.queue_count.text() == window.t(
        "queue_summary_one", size=window._size(source.stat().st_size)
    )


def test_language_theme_popup_placement_escape_and_outside_click(
    window: MainWindow, tmp_path: Path
) -> None:
    source = tmp_path / "popup.png"
    Image.new("RGB", (12, 8), (10, 20, 30)).save(source)
    window.add_paths([source])
    wait_until(lambda: window.job is None)
    window.resize(1366, 768)
    window.show()

    combo = window.category
    for language, mode in (("pt_BR", "dark"), ("en", "light"), ("pt_BR", "system"), ("en", "dark")):
        window._set_language(language)
        window._set_appearance(mode)
        QApplication.processEvents()
        combo.setFocus()
        assert window.focusWidget() is combo
        combo.showPopup()
        QTest.qWait(30)
        popup = combo.view().window()
        assert popup.isVisible()
        available = combo.screen().availableGeometry()
        geometry = popup.geometry()
        assert available.left() <= geometry.left() <= available.right()
        assert available.top() <= geometry.top() <= available.bottom()
        assert geometry.right() <= available.right()
        assert geometry.bottom() <= available.bottom()
        anchor_below = combo.mapToGlobal(QPoint(0, combo.height())).y() + 2
        if geometry.height() <= available.bottom() + 1 - anchor_below:
            assert geometry.top() == anchor_below
        QTest.keyClick(popup, Qt.Key.Key_Escape)
        QApplication.processEvents()
        assert not popup.isVisible()

    combo.showPopup()
    QApplication.processEvents()
    QTest.keyClick(combo.view(), Qt.Key.Key_Down)
    QTest.keyClick(combo.view(), Qt.Key.Key_Return)
    QApplication.processEvents()
    assert combo.currentData() == "pdf"
    assert not combo.view().window().isVisible()
    QTest.mouseMove(combo.chevron, QPoint(combo.chevron.width() // 2, combo.chevron.height() // 2))

    combo.setCurrentIndex(combo.findData("images"))
    combo.showPopup()
    QTest.qWait(20)
    popup = combo.view().window()
    assert popup.isVisible()
    QTest.mouseClick(window.queue_title, Qt.MouseButton.LeftButton)
    QApplication.processEvents()
    assert not popup.isVisible()

    available = combo.screen().availableGeometry()
    window.move(available.left(), available.bottom() - 100)
    QApplication.processEvents()
    combo.showPopup()
    QTest.qWait(30)
    popup = combo.view().window()
    geometry = popup.geometry()
    anchor_below = combo.mapToGlobal(QPoint(0, combo.height())).y() + 2
    assert available.top() <= geometry.top() and geometry.bottom() <= available.bottom()
    if available.bottom() + 1 - anchor_below < geometry.height():
        assert geometry.bottom() < anchor_below
    combo.hidePopup()


def test_missing_optional_media_dependency_is_explained(window: MainWindow, tmp_path: Path) -> None:
    source = tmp_path / "audio.mp3"
    source.write_bytes(b"synthetic")
    found = Probe(kind="MP3", size=9, issue=Issue.MEDIA_REQUIRED)
    window._add_discovered([source], [], {source: found})
    assert window.category.count() == 0
    assert window.formats.count() == 0
    assert window.t("media_required") in window.notice.text()


def test_repeated_language_and_theme_changes_preserve_valid_selection(
    window: MainWindow, tmp_path: Path
) -> None:
    source = tmp_path / "locale.jpg"
    Image.new("RGB", (9, 7), (80, 50, 120)).save(source)
    destination = tmp_path / "output"
    destination.mkdir()
    window.add_paths([source])
    wait_until(lambda: window.job is None)
    window.set_destination(destination)
    window.quality.setValue(87)
    chosen = window.formats.currentData()
    for language, appearance in (
        ("en", "light"),
        ("pt_BR", "dark"),
        ("en", "system"),
        ("pt_BR", "light"),
        ("en", "dark"),
    ):
        window._set_language(language)
        window._set_appearance(appearance)
        assert len(window.sources) == 1
        assert window.formats.currentData() == chosen
        assert window.quality.value() == window.quality_slider.value() == 87
        assert window.destination == destination
        assert window.convert.isEnabled()


def test_about_tab_uses_real_version_and_localized_close(window: MainWindow) -> None:
    from localconvert import __version__
    from localconvert.branding import asset_path

    window._set_appearance("light")
    dialog = PreferencesDialog(window, "about")
    assert dialog.about_version.text() == f"v{__version__}"
    logo = dialog.findChild(QLabel, "aboutLogo")
    assert logo is dialog.about_logo and logo.pixmap() is not None
    assert dialog.about_author_prefix.text() == PT["about_author_prefix"]
    assert dialog.about_author_link.text() == PT["about_author"] == "@oliverzxr"
    assert dialog.about_author_link.accessibleName() == PT["about_author_link"]
    assert not dialog.about_author_link.icon().isNull()
    assert dialog.repository_button.text() == PT["about_repository_button"]
    assert not dialog.repository_button.icon().isNull()
    assert dialog.license_button.text() == PT["about_license"]
    assert dialog.notices_button.text() == PT["about_notices"]
    assert dialog.about_name.alignment() & Qt.AlignmentFlag.AlignHCenter
    assert dialog.about_tagline.alignment() & Qt.AlignmentFlag.AlignHCenter
    assert asset_path("localconvert-light.png").is_file()
    assert asset_path("github-mark.svg").is_file()
    assert asset_path("github-mark-white.svg").is_file()
    assert dialog.close_button.text() == PT["close"]
    dialog.update_language("en")
    assert dialog.close_button.text() == EN["close"]
    assert dialog.about_author_prefix.text() == EN["about_author_prefix"]
    assert dialog.about_author_link.text() == EN["about_author"]
    assert dialog.repository_button.text() == EN["about_repository_button"]
    for mode in ("dark", "light"):
        dialog.set_theme(mode, mode)
        assert not dialog.repository_button.icon().isNull()
        assert not dialog.about_author_link.icon().isNull()
    assert dialog.license_button.text() == EN["about_license"]
    assert dialog.tabs.tabText(4) == EN["about"]
    dialog.close()


def test_about_action_group_is_single_row_with_consistent_controls(window: MainWindow) -> None:
    dialog = PreferencesDialog(window, "about")
    dialog.resize(680, 460)
    dialog.show()
    QApplication.processEvents()
    buttons = (dialog.repository_button, dialog.license_button, dialog.notices_button)
    assert len({button.height() for button in buttons}) == 1
    assert len({button.iconSize() for button in buttons}) == 1
    assert all(button.iconSize().width() == 16 for button in buttons)
    assert (
        dialog.about_actions_layout.sizeHint().width()
        <= dialog.about_actions_layout.geometry().width()
    )
    assert all(button.width() >= button.minimumSizeHint().width() for button in buttons)
    assert dialog.repository_button.property("primaryLink") is True
    assert all(button.objectName() == "aboutAction" for button in buttons)
    dialog.close()


def test_about_links_open_repository_and_local_mit_viewer(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = PreferencesDialog(window, "about")
    opened_urls: list[QUrl] = []
    license_documents: list[str | None] = []
    monkeypatch.setattr(window_module.QDesktopServices, "openUrl", opened_urls.append)
    monkeypatch.setattr(dialog, "_show_licenses", license_documents.append)

    dialog.repository_button.click()
    dialog.about_author_link.click()
    dialog.license_button.click()

    assert [url.toString() for url in opened_urls] == [
        "https://github.com/oliverzxr/local-convert",
        "https://github.com/oliverzxr",
    ]
    assert license_documents == ["LICENSE"]
    dialog.close()


def test_about_mit_action_selects_local_license_document(window: MainWindow) -> None:
    viewer = ThirdPartyLicensesDialog(window, "en", "LICENSE")
    try:
        assert viewer.windowTitle() == EN["about_license"]
        assert Path(viewer.document_selector.currentData()).name == "LICENSE"
        assert "MIT License" in viewer.viewer.toPlainText()
    finally:
        viewer.close()


def test_third_party_viewer_lists_new_icon_license_offline(window: MainWindow) -> None:
    viewer = ThirdPartyLicensesDialog(window, "en", "THIRD_PARTY_NOTICES.md")
    try:
        assert "GitHub Invertocat social-link mark" in viewer.viewer.toPlainText()
        assert any(path.name == "primer-octicons-MIT.txt" for path, _ in viewer.documents)
        assert any(
            path.name == "primer-octicons-MIT.txt" and path.is_file()
            for path, _ in viewer.documents
        )
    finally:
        viewer.close()


def test_component_availability_has_distinct_theme_aware_status_icons(
    window: MainWindow,
) -> None:
    dialog = PreferencesDialog(window)
    assert set(dialog.component_states) == {"ffmpeg", "heif", "jxl"}
    for name, state in dialog.component_states.items():
        indicator = dialog.component_indicators[name]
        assert indicator.pixmap() is not None
        assert indicator.accessibleName() == dialog.t(f"component_{state}")
    dialog.set_theme("light", "light")
    assert all(label.pixmap() is not None for label in dialog.component_indicators.values())
    dialog.close()


def test_queue_columns_fit_without_horizontal_scrolling_and_elide_long_names(
    window: MainWindow, tmp_path: Path
) -> None:
    source = tmp_path / ("long-name-" * 10 + ".png")
    window._add_discovered([source], [], {source: Probe(kind="PNG", size=9)})
    window.resize(980, 640)
    QApplication.processEvents()

    assert window.table.horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert window.table.horizontalScrollBar().maximum() == 0
    assert window.table.item(0, 0).toolTip() == plain_tooltip(str(source))
    status_rect = window.table.visualItemRect(window.table.item(0, 4))
    assert status_rect.isValid()
    assert status_rect.right() < window.table.viewport().width()
    assert window.table.horizontalHeader().sectionSize(0) > 0


def test_main_workspace_controls_fit_at_current_qt_scale(window: MainWindow) -> None:
    window.resize(1366, 768)
    QApplication.processEvents()
    settings_scroll = window.findChild(QScrollArea, "settingsScroll")
    assert settings_scroll is not None
    assert settings_scroll.viewport().width() >= 300
    assert window.table.horizontalScrollBar().maximum() == 0
    assert window.table.horizontalHeader().sectionSize(4) == 108


def test_image_conversion_warning_combines_metadata_and_geodata_once(
    window: MainWindow, tmp_path: Path
) -> None:
    source = tmp_path / "warning-review.jpg"
    Image.new("RGB", (8, 8), (80, 110, 140)).save(source, format="JPEG")
    window.add_paths([source])
    wait_until(lambda: window.job is None)
    window.formats.setCurrentIndex(window.formats.findData("PNG"))
    details = window.notice.text()
    assert details.count("Metadados") == 1
    assert "perfis de cor e georreferenciamento" in details
    assert details.count("georreferenciamento") == 1


def test_format_options_height_tracks_selected_encoder_control(
    window: MainWindow, tmp_path: Path
) -> None:
    source = tmp_path / "option-stack.jpg"
    Image.new("RGB", (16, 12), (80, 110, 140)).save(source, format="JPEG")
    window.add_paths([source])
    wait_until(lambda: window.job is None)
    window.resize(1366, 768)

    window.formats.setCurrentIndex(window.formats.findData("PNG"))
    QApplication.processEvents()
    png_height = window.option_stack.height()
    assert png_height > window.png_compression.height() + 30

    tiff_index = window.formats.findData("TIFF")
    assert tiff_index >= 0
    window.formats.setCurrentIndex(tiff_index)
    QApplication.processEvents()
    assert window.option_stack.height() < png_height - 24
    assert window.option_stack.height() <= 50


def test_contextual_advanced_options_remain_reachable_in_short_window(
    window: MainWindow, tmp_path: Path
) -> None:
    sources = [tmp_path / f"imagem-{index}.png" for index in range(2)]
    for source in sources:
        Image.new("RGB", (8, 6), (40, 70, 110)).save(source)
    window.add_paths(sources)
    wait_until(lambda: window.job is None)
    assert window.notice_summary.isVisible()

    scroll = window.findChild(QScrollArea, "settingsScroll")
    assert scroll is not None
    window.resize(980, 640)
    window.advanced_toggle.click()
    QTest.qWait(20)
    assert window.advanced_panel.isVisible()
    assert scroll.verticalScrollBar().maximum() > 0

    pdf_category = window.category.findData("pdf")
    assert pdf_category >= 0
    window.category.setCurrentIndex(pdf_category)
    pdf_index = window.formats.findData("PDF")
    assert pdf_index >= 0
    window.formats.setCurrentIndex(pdf_index)
    assert not window.pages.isHidden()
    assert not window.dpi.isHidden()
    assert window.merge.isVisible()

    window.resize(1366, 768)
    QTest.qWait(20)
    assert window.width() == 1366
    assert window.height() == 768
    assert window.settings.width() >= 300


def test_long_queue_keeps_rows_scrollable(window: MainWindow, tmp_path: Path) -> None:
    sources = [tmp_path / f"file-{index:03}.png" for index in range(120)]
    probes = {source: Probe(kind="PNG", size=1024) for source in sources}
    window._add_discovered(sources, [], probes)
    assert window.table.rowCount() == 120
    assert window.queue_count.text() == window.t(
        "queue_summary_many", count=120, size=window._size(120 * 1024)
    )
    assert window.table.verticalScrollBar().maximum() > 0


def test_long_destination_path_is_elided_but_remains_available(
    window: MainWindow, tmp_path: Path
) -> None:
    destination = tmp_path / ("long-folder-name-" * 4) / "output"
    window.destination_text.setFixedWidth(110)
    window.set_destination(destination)
    assert "…" in window.destination_text.text()
    assert window.destination_text.toolTip() == plain_tooltip(str(destination))
    assert window.destination_text.accessibleDescription() == str(destination)


def test_keyboard_focus_can_reach_primary_controls(window: MainWindow) -> None:
    window.add_files.setFocus()
    assert window.focusWidget() is window.add_files
    QTest.keyClick(window.add_files, Qt.Key.Key_Tab)
    assert window.focusWidget() is not None
    assert window.focusWidget() is not window.add_files


def test_merged_image_pdf_completion_counts_inputs(window: MainWindow, tmp_path: Path) -> None:
    sources = [tmp_path / name for name in ("first.png", "second.png")]
    for source in sources:
        with Image.new("RGB", (20, 20), "purple") as image:
            image.save(source)
    destination = tmp_path / "output"
    destination.mkdir()
    window.add_paths(sources)
    wait_until(lambda: window.job is None)
    window.set_destination(destination)
    window.category.setCurrentIndex(window.category.findData("pdf"))
    assert window.formats.currentData() == "PDF"
    window.advanced_toggle.setChecked(True)
    window.merge.setChecked(True)
    window.convert.click()
    wait_until(lambda: window.job is None and window.batch_done)
    outputs = list(destination.iterdir())
    assert len(outputs) == 1 and outputs[0].suffix == ".pdf"
    assert all(window.results[source].output == outputs[0] for source in sources)
    assert window.t("report", converted=2, failed=0, cancelled=0) in window.status.text()
    assert (
        window._size(sum(source.stat().st_size for source in sources)) in window.size_summary.text()
    )
    assert window._size(outputs[0].stat().st_size) in window.size_summary.text()
