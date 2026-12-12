import os
from collections.abc import Callable, Iterator
from pathlib import Path
from threading import Event
from time import monotonic

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PIL import Image
from PySide6.QtCore import QMimeData, QPoint, QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QScrollArea

import localconvert.window as window_module
from localconvert import jobs
from localconvert.core import Issue, Notice, Options, Result
from localconvert.icons import lucide_icon
from localconvert.registry import Probe
from localconvert.strings import EN, PT
from localconvert.theme import THEMES, apply_theme
from localconvert.window import AboutDialog, MainWindow, plain_tooltip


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
def app() -> QApplication:
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    return app


@pytest.fixture
def window(app: QApplication) -> Iterator[MainWindow]:
    widget = MainWindow()
    widget.show()
    yield widget
    widget.close()
    wait_until(lambda: widget.job is None)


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
    assert not window.convert.isEnabled()
    window.choose.click()
    assert window.convert.isEnabled()
    window._set_language("pt_BR")
    assert "preservação" in window.notice.text()
    window.convert.click()
    wait_until(lambda: window.job is None)

    assert (destination / "sintético.jpg").is_file()
    assert window.table.item(0, 1).text() == "PNG"
    assert window.table.item(1, 4).text() == PT["unrecognized"]
    window.table.selectRow(1)
    assert window.details.text() == PT["unrecognized"]
    assert window.progress.value() == 2
    assert "Convertidos 1" in window.status.text()
    assert window.size_summary.isVisible()

    window._set_language("en")
    assert window.table.item(1, 4).text() == EN["unrecognized"]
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
    assert window.workspace_title.text() == EN["workspace_title"]
    assert window.advanced_toggle.text() == EN["advanced"]
    window._set_language("pt_BR")
    assert window.workspace_title.text() == PT["workspace_title"]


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
    assert window.optional_dependencies.text() == window.t("optional_dependencies")
    assert not window.progress.isVisible()


def test_preferences_menu_persists_language_and_appearance(window: MainWindow) -> None:
    window._set_language("en")
    window._set_appearance("light")
    assert window.settings_button.menu() is window.settings_menu
    assert not window.findChild(type(window.settings_button), "themeToggle")
    assert [action.text() for action in window.appearance_menu.actions()] == [
        EN["theme_system"],
        EN["theme_light"],
        EN["theme_dark"],
    ]
    assert [action.text() for action in window.language_menu.actions()] == [
        "Português (Brasil)",
        "English",
    ]

    restored = MainWindow()
    try:
        assert restored.language == "en"
        assert restored.appearance_mode == "light"
        assert restored.theme_mode == "light"
    finally:
        restored.close()


def test_format_selection_search_and_jpeg_quality_presets(
    window: MainWindow, tmp_path: Path
) -> None:
    source = tmp_path / "synthetic.png"
    Image.new("RGB", (12, 8), (90, 70, 50)).save(source)
    window.add_paths([source])
    wait_until(lambda: window.job is None)

    assert window.formats.currentData() == "JPEG"
    assert window.formats.currentText() == "JPG / JPEG"
    full_targets = set(window.available_targets)
    assert window.formats.count() >= 10
    assert window.format_search.isVisible()
    window.format_search.setText("png")
    assert [window.formats.itemData(i) for i in range(window.formats.count())] == ["PNG"]
    assert window.formats.currentData() is None
    assert not window.convert.isEnabled()
    window.format_search.clear()
    assert set(window.available_targets) == full_targets
    assert window.formats.currentData() == "JPEG"

    assert window.quality.value() == window.quality_slider.value() == 85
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

    png_index = window.formats.findData("PNG")
    window.formats.setCurrentIndex(png_index)
    assert not window.quality_presets_widget.isVisible()
    assert window.png_compression.value() == 6
    window.quality.setValue(70)
    assert window.png_compression.value() == 6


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
    QTest.mouseClick(window.workspace_title, Qt.MouseButton.LeftButton)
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


def test_about_dialog_uses_real_version_and_theme_logo(window: MainWindow) -> None:
    from localconvert import __version__
    from localconvert.branding import asset_path

    window._set_appearance("light")
    dialog = AboutDialog(window.language, window.theme_mode, window)
    assert dialog.version_label.text() == f"v{__version__}"
    logo = dialog.findChild(QLabel, "aboutLogo")
    assert logo is not None and logo.pixmap() is not None
    assert window.t("about_license") in [widget.text() for widget in dialog.findChildren(QLabel)]
    assert asset_path("localconvert-light.png").is_file()


def test_about_action_uses_current_theme_language_and_parent(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    observed: dict[str, object] = {}

    class DialogStub:
        def __init__(self, language: str, theme: str, parent: MainWindow) -> None:
            observed.update(language=language, theme=theme, parent=parent)

        def exec(self) -> int:
            observed["opened"] = True
            return 0

    monkeypatch.setattr("localconvert.window.AboutDialog", DialogStub)
    window._set_language("en")
    window._set_appearance("light")
    window.about_action.trigger()

    assert observed == {
        "language": "en",
        "theme": "light",
        "parent": window,
        "opened": True,
    }


def test_contextual_advanced_options_remain_reachable_in_short_window(
    window: MainWindow, tmp_path: Path
) -> None:
    sources = [tmp_path / f"imagem-{index}.png" for index in range(2)]
    for source in sources:
        Image.new("RGB", (8, 6), (40, 70, 110)).save(source)
    window.add_paths(sources)
    wait_until(lambda: window.job is None)
    assert window.notice.isVisible()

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
        "queue_summary", count=120, size=window._size(120 * 1024)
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
