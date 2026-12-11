import os
from collections.abc import Callable, Iterator
from pathlib import Path
from threading import Event
from time import monotonic

import pytest
from PIL import Image
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QScrollArea

from localconvert import jobs
from localconvert.core import Issue, Notice, Options, Result
from localconvert.registry import Probe
from localconvert.strings import EN, PT
from localconvert.theme import THEMES, apply_theme
from localconvert.window import MainWindow, plain_tooltip

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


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
    window.languages.setCurrentIndex(window.languages.findData("pt_BR"))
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

    window.languages.setCurrentIndex(window.languages.findData("en"))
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
    assert not window.convert.isEnabled()
    window.cancel.click()
    wait_until(lambda: window.job is None)
    assert window.table.item(0, 4).text() == window.t("cancelled")
    assert window.convert.isEnabled()


def test_privacy_indicator_is_localized_and_tooltips_treat_paths_as_text(
    window: MainWindow,
) -> None:
    for language in ("pt_BR", "en"):
        window.languages.setCurrentIndex(window.languages.findData(language))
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
    dark_color = window.windowIcon().pixmap(16, 16).toImage().pixelColor(1, 8)
    assert dark_color.name() == "#202026"

    window._set_theme("light")
    light_color = window.windowIcon().pixmap(16, 16).toImage().pixelColor(1, 8)
    assert light_color.name() == "#f1f0f5"
    assert window.theme_mode == "light"

    window.languages.setCurrentIndex(window.languages.findData("en"))
    assert window.workspace_title.text() == EN["workspace_title"]
    assert window.advanced_toggle.text() == EN["advanced"]
    window.languages.setCurrentIndex(window.languages.findData("pt_BR"))
    assert window.workspace_title.text() == PT["workspace_title"]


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


def test_keyboard_focus_can_reach_primary_controls(window: MainWindow) -> None:
    window.add_files.setFocus()
    assert window.focusWidget() is window.add_files
    QTest.keyClick(window.add_files, Qt.Key.Key_Tab)
    assert window.focusWidget() is not None
    assert window.focusWidget() is not window.add_files
