"""Application entry point."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from PIL import Image
from PySide6.QtWidgets import QApplication

from .core import Format, Options, convert_one, has_tiff_deflate, output_formats
from .theme import apply_theme
from .window import MainWindow


def _smoke_test(window: MainWindow) -> int:
    """Check the packaged Qt platform plugin and both image engines."""
    import pyvips

    if not window.isVisible() or set(output_formats()) != set(Format) or not has_tiff_deflate():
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
            for format_ in Format:
                options = Options(format_, max_side=max_side)
                result = convert_one(source, directory, options, Event())
                if result is None or result.output is None:
                    return 1
                with Image.open(result.output) as image:
                    image.load()
                    if image.format != format_.value or image.size != (32, 24):
                        return 1
    return 0


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("LocalConvert")
    apply_theme(app)
    window = MainWindow()
    window.show()
    if sys.argv[1:] == ["--smoke-test"]:
        app.processEvents()
        return _smoke_test(window)
    return app.exec()
