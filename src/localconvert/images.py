"""Raster conversion adapter and bounded rendering of self-contained SVG."""

import re
from collections.abc import Iterator
from pathlib import Path

from defusedxml.ElementTree import fromstring
from PIL import Image
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

from .conversion import MIB, Task, read_regular
from .core import (
    ConversionError,
    Issue,
    Result,
    _convert_pillow,
    convert_one,
)
from .large_tiff import MEMORY_OUTPUT_PIXELS

SVG_NS = "http://www.w3.org/2000/svg"
SVG_ELEMENTS = {
    "svg",
    "g",
    "defs",
    "title",
    "desc",
    "path",
    "rect",
    "circle",
    "ellipse",
    "line",
    "polyline",
    "polygon",
    "text",
    "tspan",
    "linearGradient",
    "radialGradient",
    "stop",
    "clipPath",
    "mask",
    "pattern",
    "marker",
    "use",
    "symbol",
}
URL = re.compile(r"url\(\s*['\"]?(#[\w.-]+)['\"]?\s*\)", re.IGNORECASE)


def svg_image(path: Path) -> Image.Image:
    with read_regular(path, 2 * MIB) as stream:
        data = stream.read(2 * MIB + 1)
    if len(data) > 2 * MIB:
        raise ConversionError(Issue.RESOURCE_LIMIT)
    root = fromstring(data, forbid_dtd=True)
    if root.tag != f"{{{SVG_NS}}}svg":
        raise ConversionError(Issue.INVALID)
    allowed = {f"{{{SVG_NS}}}{tag}" for tag in SVG_ELEMENTS}
    for count, element in enumerate(root.iter()):
        if count >= 10_000:
            raise ConversionError(Issue.RESOURCE_LIMIT)
        if element.tag not in allowed:
            raise ConversionError(Issue.UNSAFE_CONTENT)
        for name, value in element.attrib.items():
            local = name.rpartition("}")[2].lower()
            if local.startswith("on") or local == "base":
                raise ConversionError(Issue.UNSAFE_CONTENT)
            if local == "href" and re.fullmatch(r"#[\w.-]+", value) is None:
                raise ConversionError(Issue.UNSAFE_CONTENT)
            remainder = URL.sub("", value).lower()
            if "url" in remainder or "@" in remainder or "\\" in remainder:
                raise ConversionError(Issue.UNSAFE_CONTENT)

    if QGuiApplication.instance() is None and any(
        node.tag in (f"{{{SVG_NS}}}text", f"{{{SVG_NS}}}tspan") for node in root.iter()
    ):
        raise ConversionError(Issue.CODEC)
    renderer = QSvgRenderer()
    renderer.setAnimationEnabled(False)
    if not renderer.load(QByteArray(data)):
        raise ConversionError(Issue.INVALID)
    size = renderer.defaultSize()
    width, height = size.width(), size.height()
    if (
        min(width, height) < 1
        or width * height > MEMORY_OUTPUT_PIXELS
        or max(width, height) > 16_384
    ):
        raise ConversionError(Issue.RESOURCE_LIMIT)
    image = QImage(size, QImage.Format.Format_RGBA8888)
    if image.isNull():
        raise ConversionError(Issue.RESOURCE_LIMIT)
    image.fill(0)
    painter = QPainter(image)
    try:
        renderer.render(painter)
    finally:
        painter.end()
    return Image.frombytes("RGBA", (width, height), bytes(image.constBits()))


def convert(task: Task) -> Result | None:
    if task.kind != "SVG":
        return convert_one(task.source, task.destination, task.settings.raster, task.cancelled)
    notices = []
    with svg_image(task.source) as frame:
        output = _convert_pillow(
            frame, b"", task.source, task.destination, task.settings.raster, task.cancelled, notices
        )
    if output is None:
        return None
    return Result(task.source, task.kind, task.size, *output, tuple(notices))


def frame_indices(total: int, indexes: list[int], cancelled) -> Iterator[int]:
    for index in indexes:
        if cancelled.is_set():
            return
        if not 0 <= index < total:
            raise ConversionError(Issue.PAGE_RANGE)
        yield index
