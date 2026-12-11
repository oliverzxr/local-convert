"""Small, dependency-free vector glyphs for the queue and workspace controls."""

from functools import lru_cache

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from .theme import THEMES


def _icon(size: int, mode: str, paint: object) -> QIcon:
    scale = 2
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(scale)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    painter.scale(size / 24, size / 24)
    colors = THEMES[mode]
    paint(painter, colors)
    painter.end()
    return QIcon(pixmap)


def _pen(color: str, width: float = 1.5) -> QPen:
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


@lru_cache(maxsize=64)
def file_type_icon(category: str | None, mode: str = "dark", size: int = 22) -> QIcon:
    """Return a compact category glyph on a quiet raised surface."""

    def paint(painter: QPainter, colors: dict[str, str]) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colors["raised"]))
        painter.drawRoundedRect(QRectF(1, 1, 22, 22), 5, 5)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(_pen(colors["accent"], 1.45))
        kind = (category or "").lower()
        if kind in {"images", "image", "raster"}:
            painter.drawRoundedRect(QRectF(5.5, 6, 13, 12), 1.5, 1.5)
            painter.drawEllipse(QRectF(8.1, 8.3, 2.3, 2.3))
            path = QPainterPath()
            path.moveTo(6.7, 16.5)
            path.lineTo(10.6, 12.7)
            path.lineTo(13, 14.7)
            path.lineTo(15, 12.9)
            path.lineTo(18, 16)
            painter.drawPath(path)
        elif kind == "pdf":
            path = QPainterPath()
            path.moveTo(8, 5.5)
            path.lineTo(14.5, 5.5)
            path.lineTo(18, 9)
            path.lineTo(18, 18.5)
            path.lineTo(8, 18.5)
            path.closeSubpath()
            painter.drawPath(path)
            painter.drawLine(14.5, 5.8, 14.5, 9.1)
            painter.drawLine(14.5, 9.1, 17.6, 9.1)
            painter.drawLine(10, 12, 16, 12)
            painter.drawLine(10, 14.7, 16, 14.7)
        elif kind in {"tables", "spreadsheet"}:
            painter.drawRoundedRect(QRectF(5.5, 6, 13, 12), 1.5, 1.5)
            painter.drawLine(5.8, 10, 18.2, 10)
            painter.drawLine(5.8, 14, 18.2, 14)
            painter.drawLine(10, 6.2, 10, 17.8)
            painter.drawLine(14, 6.2, 14, 17.8)
        elif kind in {"audio", "video"}:
            if kind == "audio":
                for x, height in ((7, 4), (10, 8), (13, 12), (16, 7), (19, 3)):
                    painter.drawLine(x, 12 - height / 2, x, 12 + height / 2)
            else:
                painter.drawRoundedRect(QRectF(4.8, 7, 14.4, 10), 2, 2)
                path = QPainterPath()
                path.moveTo(10, 9.3)
                path.lineTo(15, 12)
                path.lineTo(10, 14.7)
                path.closeSubpath()
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(colors["accent"]))
                painter.drawPath(path)
        elif kind == "slides":
            painter.drawRoundedRect(QRectF(5, 6.5, 14, 9.5), 1.5, 1.5)
            painter.drawLine(12, 16.2, 12, 19)
            painter.drawLine(9, 19, 15, 19)
            painter.drawLine(7.5, 9.5, 16.5, 9.5)
        else:
            path = QPainterPath()
            path.moveTo(8, 5.5)
            path.lineTo(14.5, 5.5)
            path.lineTo(18, 9)
            path.lineTo(18, 18.5)
            path.lineTo(8, 18.5)
            path.closeSubpath()
            painter.drawPath(path)
            painter.drawLine(14.5, 5.8, 14.5, 9.1)
            painter.drawLine(14.5, 9.1, 17.6, 9.1)
            painter.drawLine(10, 12, 16, 12)
            painter.drawLine(10, 15, 15, 15)

    return _icon(size, mode, paint)


@lru_cache(maxsize=8)
def upload_icon(mode: str = "dark", size: int = 38) -> QIcon:
    def paint(painter: QPainter, colors: dict[str, str]) -> None:
        painter.setPen(_pen(colors["accent"], 1.7))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(12, 16.5, 12, 5.5)
        painter.drawLine(7.8, 9.8, 12, 5.5)
        painter.drawLine(12, 5.5, 16.2, 9.8)
        painter.drawLine(5, 17, 5, 20)
        painter.drawLine(19, 17, 19, 20)
        painter.drawLine(5, 20, 19, 20)

    return _icon(size, mode, paint)


@lru_cache(maxsize=8)
def theme_icon(mode: str = "dark", size: int = 18) -> QIcon:
    def paint(painter: QPainter, colors: dict[str, str]) -> None:
        painter.setPen(_pen(colors["muted"], 1.55))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if mode == "dark":
            painter.drawEllipse(QRectF(5.5, 5.5, 13, 13))
            for x1, y1, x2, y2 in (
                (12, 2.5, 12, 4.2),
                (12, 19.8, 12, 21.5),
                (2.5, 12, 4.2, 12),
                (19.8, 12, 21.5, 12),
                (5.3, 5.3, 6.5, 6.5),
                (17.5, 17.5, 18.7, 18.7),
                (17.5, 6.5, 18.7, 5.3),
                (5.3, 18.7, 6.5, 17.5),
            ):
                painter.drawLine(x1, y1, x2, y2)
        else:
            painter.drawArc(QRectF(5.3, 5.3, 13.4, 13.4), -70 * 16, 250 * 16)
            painter.drawLine(15, 4.1, 19, 4.1)
            painter.drawLine(18, 4.1, 18, 7.1)

    return _icon(size, mode, paint)


@lru_cache(maxsize=8)
def settings_icon(mode: str = "dark", size: int = 18) -> QIcon:
    def paint(painter: QPainter, colors: dict[str, str]) -> None:
        painter.setPen(_pen(colors["muted"], 1.55))
        for y, left, right, knob in ((6, 4, 20, 9), (12, 4, 20, 15), (18, 4, 20, 11)):
            painter.drawLine(left, y, knob - 1.7, y)
            painter.drawLine(knob + 1.7, y, right, y)
            painter.setBrush(QColor(colors["surface"]))
            painter.drawEllipse(QRectF(knob - 1.7, y - 1.7, 3.4, 3.4))

    return _icon(size, mode, paint)
