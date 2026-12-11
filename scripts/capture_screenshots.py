"""Capture documentation images from the real Qt window with synthetic inputs."""

from __future__ import annotations

import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from localconvert import jobs
from localconvert.theme import apply_theme
from localconvert.window import MainWindow

ROOT = Path(__file__).resolve().parents[1]
SCREENSHOTS = ROOT / "docs" / "screenshots"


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
    if not QFontDatabase.families():
        system_root = Path(os.environ.get("WINDIR", r"C:\Windows"))
        font = system_root / "Fonts" / "segoeui.ttf"
        if font.is_file():
            QFontDatabase.addApplicationFont(str(font))
    apply_theme(app, "dark")
    window = MainWindow()
    window.resize(1366, 768)
    window.show()
    app.processEvents()
    window.languages.setCurrentIndex(window.languages.findData("pt_BR"))
    save(window, "v2.0-empty-dark-pt.png")

    with TemporaryDirectory(prefix="localconvert-docs-") as temporary:
        folder = Path(temporary)
        sources = synthetic_images(folder)
        destination = folder / "output"
        destination.mkdir()
        window.add_paths(sources)
        wait_for(app, lambda: window.job is None)
        window.set_destination(destination)
        save(window, "v2.0-queue-dark-pt.png")

        original_batch = jobs.convert_batch
        started = Event()

        def briefly_delayed_batch(*args, **kwargs):
            started.set()
            time.sleep(0.8)
            yield from original_batch(*args, **kwargs)

        jobs.convert_batch = briefly_delayed_batch
        try:
            window.convert.click()
            wait_for(app, started.is_set, timeout=5)
            app.processEvents()
            save(window, "v2.0-processing-dark-pt.png")
            wait_for(app, lambda: window.job is None)
        finally:
            jobs.convert_batch = original_batch

        save(window, "v2.0-result-dark-pt.png")
        for mode in ("light", "dark"):
            window._set_theme(mode)
            for language, suffix in (("pt_BR", "pt"), ("en", "en")):
                window.languages.setCurrentIndex(window.languages.findData(language))
                save(window, f"v2.0-result-{mode}-{suffix}.png")

    window.close()
    app.processEvents()


if __name__ == "__main__":
    main()
