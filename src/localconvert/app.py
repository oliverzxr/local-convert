"""Application entry point."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from PIL import Image
from PySide6.QtCore import QEvent
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .branding import asset_path
from .conversion import Settings
from .core import BASE_FORMATS, Format, Options, convert_one, has_tiff_deflate, output_formats
from .registry import convert_batch as dispatch
from .theme import apply_theme
from .window import MainWindow


def _smoke_test(window: MainWindow) -> int:
    """Check the packaged Qt platform plugin and both image engines."""
    import pyvips

    if (
        not window.isVisible()
        or not set(BASE_FORMATS).issubset(output_formats())
        or not has_tiff_deflate()
    ):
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
    return 0


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("LocalConvert")
    app.setOrganizationName("LocalConvert")
    app.setWindowIcon(QIcon(str(asset_path("localconvert.png"))))
    apply_theme(app)
    window = MainWindow()
    window.show()
    if sys.argv[1:] == ["--smoke-test"]:
        app.processEvents()
        result = _smoke_test(window)
        window.close()
        window.deleteLater()
        app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        app.processEvents()
        return result
    return app.exec()
