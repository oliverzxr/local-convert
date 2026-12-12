"""Application entry point."""

import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from PIL import Image
from PySide6.QtCore import QEvent, QSettings, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .branding import asset_path
from .conversion import Settings
from .core import BASE_FORMATS, Format, Options, convert_one, has_tiff_deflate, output_formats
from .registry import convert_batch as dispatch
from .theme import apply_theme
from .window import MainWindow, PreferencesDialog, ThirdPartyLicensesDialog


def _exercise_settings_dialog(window: MainWindow, repetitions: int) -> bool:
    """Open and close the actual Settings modal from its connected button."""
    for _ in range(repetitions):
        was_visible: list[bool] = []

        def close_dialog(observed: list[bool] = was_visible) -> None:
            dialog = window.preferences_dialog
            observed.append(dialog is not None and dialog.isVisible())
            if dialog is not None:
                dialog.accept()

        QTimer.singleShot(0, close_dialog)
        window.settings_button.click()
        QApplication.processEvents()
        dialog = window.preferences_dialog
        if not was_visible or not was_visible[-1] or dialog is None or dialog.isVisible():
            return False
    return True


def _wait_for_job(window: MainWindow, timeout: float = 30) -> bool:
    deadline = time.monotonic() + timeout
    while window.job is not None and time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)
    QApplication.processEvents()
    return window.job is None


def _exercise_offline_license_buttons(window: MainWindow) -> bool:
    """Open the About actions and verify both bundled documents in the viewer."""
    preferences = PreferencesDialog(window, "about")
    preferences.show()
    QApplication.processEvents()
    for button, document_name, expected in (
        (preferences.license_button, "LICENSE", "MIT License"),
        (preferences.notices_button, "THIRD_PARTY_NOTICES.md", "Third-party software"),
    ):
        observed: list[tuple[str, str]] = []

        def close_viewer(target: list[tuple[str, str]] = observed) -> None:
            viewer = QApplication.activeModalWidget()
            if isinstance(viewer, ThirdPartyLicensesDialog):
                path = viewer.documents[viewer.document_selector.currentIndex()][0]
                target.append((path.name, viewer.viewer.toPlainText()))
                viewer.accept()

        QTimer.singleShot(0, close_viewer)
        button.click()
        QApplication.processEvents()
        if len(observed) != 1:
            preferences.close()
            return False
        actual_name, contents = observed[0]
        if actual_name != document_name or expected not in contents:
            preferences.close()
            return False
    preferences.close()
    return True


def _smoke_test(window: MainWindow) -> int:
    """Check the packaged Qt platform plugin and both image engines."""
    import pyvips

    if (
        not window.isVisible()
        or not set(BASE_FORMATS).issubset(output_formats())
        or not has_tiff_deflate()
    ):
        return 1
    if not _exercise_settings_dialog(window, 3):
        return 1
    if not _exercise_offline_license_buttons(window):
        return 1
    with TemporaryDirectory(prefix="localconvert-smoke-") as temporary:
        directory = Path(temporary)
        png = directory / "synthetic.png"
        tiff = directory / "mapa sintético.tiff"
        with Image.new("RGBA", (32, 24), (25, 50, 90, 120)) as image:
            image.save(png)
        pyvips.Image.black(9600, 7200).tiffsave(
            tiff, compression="deflate", bigtiff=True, tile_height=32
        )
        for source, max_side in ((png, None), (tiff, 32)):
            for format_ in output_formats() if max_side is None else BASE_FORMATS:
                options = Options(format_, max_side=max_side)
                result = convert_one(source, directory, options, Event())
                if result is None or result.output is None:
                    return 1
                with Image.open(result.output) as image:
                    image.load()
                    if image.format != format_.pillow_name or image.size != (32, 24):
                        return 1

        def check(source: Path, target: str) -> Path | None:
            raster = Options(Format(target)) if target in Format else Options(Format.JPEG)
            result = next(dispatch((source,), directory, Settings(target, raster), Event()))
            return result.output

        text = directory / "documento.txt"
        text.write_text("Texto sintético", encoding="utf-8")
        document = check(text, "DOCX")
        pdf = check(document, "PDF") if document else None
        extracted = check(pdf, "TXT") if pdf else None
        if extracted is None or "Texto sintético" not in extracted.read_text(encoding="utf-8"):
            return 1
        if not check(pdf, "PNG") or not check(png, "PDF"):
            return 1
        table = directory / "planilha.csv"
        table.write_text("a,b\n1,2\n", encoding="utf-8")
        workbook = check(table, "XLSX")
        if not workbook or not check(workbook, "TSV"):
            return 1
        ui_input = directory / "ui-input"
        ui_output = directory / "ui-output"
        ui_input.mkdir()
        ui_output.mkdir()
        ui_source = ui_input / "synthetic-ui.png"
        with Image.new("RGBA", (24, 18), (70, 100, 140, 170)) as image:
            image.save(ui_source)
        window.add_paths([ui_source])
        if not _wait_for_job(window) or not window.convert.isEnabled():
            return 1
        window.set_destination(ui_output)
        if not _exercise_settings_dialog(window, 2):
            return 1
        window._start_batch()
        if not _wait_for_job(window):
            return 1
        result = window.results.get(ui_source)
        if result is None or result.issue is not None or result.output is None:
            return 1
        if not _exercise_settings_dialog(window, 2):
            return 1
    return 0


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("LocalConvert")
    app.setOrganizationName("LocalConvert")
    app.setWindowIcon(QIcon(str(asset_path("localconvert.png"))))
    apply_theme(app)
    if sys.argv[1:] == ["--smoke-test"]:
        with TemporaryDirectory(prefix="localconvert-smoke-settings-") as settings_root:
            QSettings.setDefaultFormat(QSettings.Format.IniFormat)
            QSettings.setPath(
                QSettings.Format.IniFormat,
                QSettings.Scope.UserScope,
                settings_root,
            )
            window = MainWindow()
            window.show()
            app.processEvents()
            result = _smoke_test(window)
            window.close()
            window.deleteLater()
            app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()
            return result
    window = MainWindow()
    window.show()
    return app.exec()
