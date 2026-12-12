"""Theme-aware Lucide SVG icons shipped with the application."""

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .branding import asset_path
from .theme import THEMES

FILE_ICONS = {
    "images": "image",
    "pdf": "file-text",
    "documents": "file-text",
    "slides": "presentation",
    "tables": "table",
    "audio": "audio-lines",
    "video": "video",
}


@lru_cache(maxsize=192)
def lucide_icon(name: str, mode: str = "dark", size: int = 20, tone: str = "muted") -> QIcon:
    """Render a bundled Lucide SVG at the requested logical size and theme color."""
    colors = THEMES[mode]
    source = asset_path(f"lucide/{name}.svg")
    svg = source.read_text(encoding="utf-8").replace("currentColor", colors[tone])
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    if not renderer.isValid():
        raise ValueError(f"Invalid Lucide SVG asset: {source.name}")

    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter, QRectF(0, 0, pixmap.width(), pixmap.height()))
    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)


@lru_cache(maxsize=42)
def file_type_icon(category: str | None, mode: str = "dark", size: int = 20) -> QIcon:
    """Return the Lucide glyph associated with a detected file category."""
    return lucide_icon(FILE_ICONS.get(category or "", "file"), mode, size, "accent")
