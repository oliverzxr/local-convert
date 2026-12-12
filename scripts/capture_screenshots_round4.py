"""Capture documentation images from the real Qt window with synthetic inputs."""

from __future__ import annotations

import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QScrollArea

import localconvert.window as window_module
from localconvert import jobs
from localconvert.window import MainWindow, PreferencesDialog, ThirdPartyLicensesDialog

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = ROOT / "docs" / "screenshots"
SCREENSHOT_PREFIX = os.environ.get("LOCALCONVERT_SCREENSHOT_PREFIX", "v2.0-r4-final")


def synthetic_images(folder: Path) -> list[Path]:
    first = Image.new("RGB", (640, 400), "#E8E5DC")
    draw = ImageDraw.Draw(first)
    draw.rectangle((0, 0, 220, 400), fill="#D5DCCF")
    draw.rectangle((430, 0, 640, 400), fill="#DAD6C8")
    for offset in range(-250, 700, 90):
        draw.line((offset, 400, offset + 260, 0), fill="#F7F5EE", width=18)
    draw.line((50, 305, 190, 250, 325, 205, 560, 115), fill="#A99AF8", width=9)
    for x, y in ((190, 250), (325, 205), (560, 115)):
        draw.ellipse((x - 9, y - 9, x + 9, y + 9), fill="#6954C5", outline="#FFFFFF", width=3)
    first_path = folder / "mapa-sintetico.png"
    first.save(first_path)

    second = Image.new("RGB", (640, 400), "#F4F3EF")
    draw = ImageDraw.Draw(second)
    for y in (70, 150, 230, 310):
        draw.line((58, y, 596, y), fill="#DEDBE2", width=2)
    for x in (90, 220, 350, 480, 590):
        draw.line((x, 45, x, 345), fill="#E5E2E8", width=1)
    points = [(76, 270), (170, 225), (265, 242), (362, 145), (460, 170), (572, 88)]
    draw.line(points, fill="#6954C5", width=7, joint="curve")
    for x, y in points:
        draw.ellipse((x - 7, y - 7, x + 7, y + 7), fill="#A99AF8")
    second_path = folder / "grafico-sintetico.png"
    second.save(second_path)
    return [first_path, second_path]


def save(window: MainWindow, name: str) -> None:
    path = SCREENSHOTS / name
    if not window.grab().save(str(path), "PNG"):
        raise SystemExit(f"Could not capture screenshot: {path}")


def temporary_settings(organization: str, application: str) -> QSettings:
    return QSettings(
        QSettings.Format.IniFormat,
        QSettings.Scope.UserScope,
        organization,
        application,
    )


def wait_for(app: QApplication, predicate, timeout: float = 20) -> None:
    deadline = time.monotonic() + timeout
    while not predicate() and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    app.processEvents()
    if not predicate():
        raise SystemExit("Timed out while waiting for the application screenshot state.")


def main() -> None:
    app = QApplication([])
    app.setApplicationName("LocalConvert")
    app.setOrganizationName("LocalConvert")
    if not QFontDatabase.families():
        system_root = Path(os.environ.get("WINDIR", r"C:\Windows"))
        font = system_root / "Fonts" / "segoeui.ttf"
        if font.is_file():
            QFontDatabase.addApplicationFont(str(font))
    with TemporaryDirectory(prefix="localconvert-docs-") as temporary:
        temporary_root = Path(temporary)
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            str(temporary_root / "settings"),
        )
        window_module.QSettings = temporary_settings
        for mode in ("dark", "light"):
            for language, suffix in (("pt_BR", "pt"), ("en", "en")):
                prefs = QSettings(
                    QSettings.Format.IniFormat,
                    QSettings.Scope.UserScope,
                    "LocalConvert",
                    "LocalConvert",
                )
                prefs.setValue("language", language)
                prefs.setValue("appearance", mode)
                prefs.sync()

                window = MainWindow()
                window.resize(1366, 768)
                window.show()
                app.processEvents()
                stem = f"{SCREENSHOT_PREFIX}-{{state}}-{mode}-{suffix}.png"
                save(window, stem.format(state="empty"))

                folder = temporary_root / f"{mode}-{suffix}"
                folder.mkdir()
                sources = synthetic_images(folder)
                destination = folder / "output"
                destination.mkdir()
                window.add_paths(sources)
                wait_for(app, lambda active_window=window: active_window.job is None)
                window.set_destination(destination)
                app.processEvents()
                save(window, stem.format(state="queue"))
                window.formats.showPopup()
                app.processEvents()
                groups_path = SCREENSHOTS / f"{SCREENSHOT_PREFIX}-search-groups-{mode}-{suffix}.png"
                if not window.formats.search_popup.grab().save(str(groups_path), "PNG"):
                    raise SystemExit(f"Could not capture format groups: {groups_path}")
                window.formats.search_edit.setText("no-such-format")
                app.processEvents()
                search_path = SCREENSHOTS / f"{SCREENSHOT_PREFIX}-search-empty-{mode}-{suffix}.png"
                if not window.formats.search_popup.grab().save(str(search_path), "PNG"):
                    raise SystemExit(f"Could not capture format search: {search_path}")
                window.formats.hidePopup()
                app.processEvents()

                window.formats.setCurrentIndex(window.formats.findData("PNG"))
                app.processEvents()
                save(window, stem.format(state="compression-png"))
                tiff_index = window.formats.findData("TIFF")
                if tiff_index >= 0:
                    window.formats.setCurrentIndex(tiff_index)
                    app.processEvents()
                    save(window, stem.format(state="compression-tiff"))
                webp_index = window.formats.findData("WEBP")
                if webp_index >= 0:
                    window.formats.setCurrentIndex(webp_index)
                    window.advanced_toggle.setChecked(True)
                    app.processEvents()
                    save(window, stem.format(state="webp-advanced"))
                window.formats.setCurrentIndex(window.formats.findData("PNG"))
                window.advanced_toggle.setChecked(False)
                app.processEvents()

                original_batch = jobs.convert_batch
                started = Event()

                def briefly_delayed_batch(*args, event=started, original=original_batch, **kwargs):
                    event.set()
                    time.sleep(0.65)
                    yield from original(*args, **kwargs)

                jobs.convert_batch = briefly_delayed_batch
                try:
                    window.convert.click()
                    wait_for(app, started.is_set, timeout=5)
                    app.processEvents()
                    save(window, stem.format(state="processing"))
                    wait_for(app, lambda active_window=window: active_window.job is None)
                finally:
                    jobs.convert_batch = original_batch

                save(window, stem.format(state="result"))
                settings_scroll = window.findChild(QScrollArea, "settingsScroll")
                if settings_scroll is not None:
                    scrollbar = settings_scroll.verticalScrollBar()
                    scrollbar.setValue(scrollbar.maximum())
                    app.processEvents()
                    save(window, stem.format(state="details"))
                    scrollbar.setValue(0)
                    app.processEvents()
                preferences = PreferencesDialog(window)
                preferences.show()
                for section_name in PreferencesDialog.SECTIONS:
                    preferences.show_section(section_name)
                    app.processEvents()
                    path = SCREENSHOTS / (
                        f"{SCREENSHOT_PREFIX}-preferences-{section_name}-{mode}-{suffix}.png"
                    )
                    if not preferences.grab().save(str(path), "PNG"):
                        raise SystemExit(f"Could not capture preferences: {path}")
                licenses = ThirdPartyLicensesDialog(preferences, language)
                licenses.show()
                app.processEvents()
                path = SCREENSHOTS / stem.format(state="licenses")
                if not licenses.grab().save(str(path), "PNG"):
                    raise SystemExit(f"Could not capture licenses: {path}")
                licenses.close()
                preferences.close()
                window.close()
                licenses.deleteLater()
                preferences.deleteLater()
                window.deleteLater()
                app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                app.processEvents()


if __name__ == "__main__":
    main()
