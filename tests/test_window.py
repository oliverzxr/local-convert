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
from PySide6.QtWidgets import QApplication, QFileDialog

from localconvert import jobs
from localconvert.core import Issue, Notice, Options, Result
from localconvert.strings import EN, PT
from localconvert.theme import apply_theme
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


def wait_until(check: Callable[[], bool]) -> None:
    deadline = monotonic() + 5
    while not check() and monotonic() < deadline:
        QTest.qWait(10)
    assert check()


def test_translation_keys() -> None:
    keys = {issue.name.lower() for issue in Issue} | {notice.name.lower() for notice in Notice}
    assert EN.keys() == PT.keys()
    assert keys <= EN.keys()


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
