"""Regenerate PNG, ICO and prototype exports from the checked-in SVG masters."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image, ImageDraw, ImageFont
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "localconvert" / "assets"
SIZES = (16, 24, 32, 48, 64, 128, 256)


def render_svg(source: Path, target: Path, width: int, height: int) -> None:
    renderer = QSvgRenderer(str(source))
    if not renderer.isValid():
        raise SystemExit(f"Invalid brand SVG: {source}")
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    renderer.render(painter, QRectF(0, 0, width, height))
    painter.end()
    if not image.save(str(target), "PNG"):
        raise SystemExit(f"Could not write brand export: {target}")


def export_mark_sizes() -> None:
    dark = Image.open(ASSETS / "localconvert.png").convert("RGBA")
    light = Image.open(ASSETS / "localconvert-light.png").convert("RGBA")
    dark.save(ASSETS / "localconvert.ico", format="ICO", sizes=[(size, size) for size in SIZES])

    sheet = Image.new("RGB", (1024, 720), "#F1F0F5")
    labels = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    labels.text((24, 18), "Transform · revisão de legibilidade", fill="#282631", font=font)
    for name, master, y in (("Dark", dark, 62), ("Light", light, 397)):
        labels.text((24, y + 10), name, fill="#282631", font=font)
        x = 146
        for size in SIZES:
            icon = master.resize((size, size), Image.Resampling.LANCZOS)
            sheet.paste(icon, (x, y), icon)
            labels.text((x, y + size + 7), f"{size} px", fill="#5F5D69", font=font)
            x += max(size + 30, 94)
    target = ROOT / "docs" / "brand" / "transform-size-review.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(target)


def export_spin_arrows() -> None:
    for mode, color in (("dark", "#A4A3AE"), ("light", "#62616B")):
        for direction, points in (
            ("up", ((1, 5), (4, 1), (7, 5))),
            ("down", ((1, 1), (4, 5), (7, 1))),
        ):
            image = Image.new("RGBA", (8, 6), (0, 0, 0, 0))
            ImageDraw.Draw(image).polygon(points, fill=color)
            image.save(ASSETS / f"localconvert-spin-{direction}-{mode}.png")


def main() -> None:
    app = QGuiApplication.instance() or QGuiApplication([])
    marks = (
        ("localconvert.svg", "localconvert.png", 256, 256),
        ("localconvert-light.svg", "localconvert-light.png", 256, 256),
        ("localconvert-mono.svg", "localconvert-mono.png", 256, 256),
        ("localconvert-mono-dark.svg", "localconvert-mono-dark.png", 256, 256),
        ("localconvert-wordmark.svg", "localconvert-wordmark.png", 1240, 240),
        ("localconvert-wordmark-dark.svg", "localconvert-wordmark-dark.png", 1240, 240),
    )
    for source, target, width, height in marks:
        render_svg(ASSETS / source, ASSETS / target, width, height)
    prototypes = ROOT / "docs" / "prototypes" / "v2.0"
    for name in ("variant-a", "variant-b"):
        render_svg(prototypes / f"{name}.svg", prototypes / f"{name}.png", 1440, 900)
    export_mark_sizes()
    export_spin_arrows()
    app.processEvents()


if __name__ == "__main__":
    main()
