"""Format catalogue, compatible routes and per-file dispatch."""

import os
import warnings
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from zipfile import BadZipFile, ZipFile

from PIL import Image, UnidentifiedImageError

from . import documents, images, media, pdfs, tables
from .conversion import MIB, Settings, Task, check_archive, read_regular
from .core import (
    BIGTIFF_MAGIC,
    IMAGE_SUFFIXES,
    INPUT_FORMATS,
    MAX_INPUT_BYTES,
    TIFF_MAGIC,
    ConversionError,
    Format,
    Issue,
    Notice,
    Result,
    detected_image_format,
    output_formats,
)


@dataclass(frozen=True, slots=True)
class FileType:
    name: str
    category: str
    suffixes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Probe:
    kind: str | None = None
    size: int | None = None
    issue: Issue | None = None
    streams: media.StreamInfo | None = None
    encoders: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class Route:
    inputs: frozenset[str]
    outputs: frozenset[str]
    convert: Callable[[Task], Result | None]
    engine: str


IMAGE_IDS = frozenset(format_.value for format_ in Format) | {"SVG"}
RASTER_IDS = frozenset(format_.value for format_ in Format if format_ is not Format.ICO)
PDF_RASTER = frozenset({"JPEG", "PNG", "TIFF", "WEBP", "BMP"})
DOC_IDS = frozenset(documents.DOCUMENT_IN)
SLIDE_IDS = frozenset(documents.SLIDE_IN)
TABLE_IDS = frozenset(tables.TABLE_IN)
MEDIA_IDS = frozenset(media.AUDIO | media.VIDEO)

ROUTES = (
    Route(IMAGE_IDS, RASTER_IDS, images.convert, "Pillow/libvips"),
    Route(IMAGE_IDS, frozenset({"PDF"}), lambda task: pdfs.images_to_pdf((task,)), "Pillow/pypdf"),
    Route(frozenset({"PDF"}), PDF_RASTER | {"PDF", "TXT"}, pdfs.convert, "PDFium/pypdf"),
    Route(DOC_IDS, frozenset(documents.DOCUMENT_OUT), documents.convert, "Text/Office"),
    Route(SLIDE_IDS, frozenset({"PDF", "TXT"}), documents.convert, "Text/Office"),
    Route(TABLE_IDS, frozenset(tables.TABLE_OUT), tables.convert, "csv/openpyxl"),
    Route(MEDIA_IDS, MEDIA_IDS, media.convert, "FFmpeg/FFprobe"),
)
_IMAGE_LABELS = {"WEBP": "WebP", "JPEG2000": "JPEG 2000", "JXL": "JPEG XL", "HEIF": "HEIC / HEIF"}
FILES = {
    format_.value: FileType(
        _IMAGE_LABELS.get(format_.value, format_.value), "images", (format_.extension,)
    )
    for format_ in Format
}
for keys, category in (
    (("SVG",), "images"),
    (("PDF",), "pdf"),
    (documents.DOCUMENT_IN, "documents"),
    (documents.SLIDE_IN, "slides"),
    (tables.TABLE_IN, "tables"),
    (tuple(media.AUDIO), "audio"),
    (tuple(media.VIDEO), "video"),
):
    FILES.update({name: FileType(name, category, (f".{name.lower()}",)) for name in keys})

SUFFIXES = (
    IMAGE_SUFFIXES
    | set(media.EXTENSIONS)
    | {suffix for item in FILES.values() for suffix in item.suffixes}
)
TEXT_FORMATS = {
    ".txt": "TXT",
    ".csv": "CSV",
    ".tsv": "TSV",
    ".html": "HTML",
    ".htm": "HTML",
    ".rtf": "RTF",
}
SUFFIXES |= set(TEXT_FORMATS)
CATEGORIES = ("images", "pdf", "documents", "tables", "audio", "video")


def _archive_kind(stream) -> str | None:
    with ZipFile(stream) as archive:
        check_archive(archive)
        names = set(archive.namelist())
        for name, kind in (
            ("word/document.xml", "DOCX"),
            ("xl/workbook.xml", "XLSX"),
            ("ppt/presentation.xml", "PPTX"),
        ):
            if name in names:
                return kind
        if "mimetype" in names and archive.getinfo("mimetype").file_size <= 128:
            return {
                b"application/vnd.oasis.opendocument.text": "ODT",
                b"application/vnd.oasis.opendocument.spreadsheet": "ODS",
                b"application/vnd.oasis.opendocument.presentation": "ODP",
            }.get(archive.read("mimetype"))
    return None


def probe(path: Path, cancelled: Event) -> Probe:
    size = None
    try:
        with read_regular(path) as stream:
            size = os.fstat(stream.fileno()).st_size
            header = stream.read(4096)
            stream.seek(0)
            if b"%PDF-" in header[:1024]:
                return Probe("PDF", size)
            if header[:4] in TIFF_MAGIC + BIGTIFF_MAGIC:
                return Probe("TIFF", size)
            if header.startswith(b"\xd0\xcf\x11\xe0") and path.suffix.lower() in {
                ".docx",
                ".xlsx",
                ".pptx",
            }:
                return Probe(size=size, issue=Issue.PASSWORD)
            if header.startswith(b"PK\x03\x04"):
                if size > 24 * MIB:
                    return Probe(size=size, issue=Issue.RESOURCE_LIMIT)
                kind = _archive_kind(stream)
                return Probe(kind, size, issue=None if kind else Issue.INCOMPATIBLE)
            text_header = header.lstrip(b"\xef\xbb\xbf \r\n\t").lower()
            if text_header.startswith(b"<svg") or (
                text_header.startswith(b"<?xml") and b"<svg" in text_header
            ):
                return Probe("SVG", size)
            if text_header.startswith(b"{\\rtf"):
                return Probe("RTF", size)
            if size <= MAX_INPUT_BYTES:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    try:
                        with Image.open(stream, formats=INPUT_FORMATS) as image:
                            return Probe(detected_image_format(image, header), size)
                    except UnidentifiedImageError:
                        pass
                    except (Image.DecompressionBombWarning, Image.DecompressionBombError):
                        return Probe(size=size, issue=Issue.LIMIT)
        brands = header[8:48] if header[4:8] == b"ftyp" else b""
        if (
            any(brand in brands for brand in (b"heic", b"heix", b"mif1", b"hevc"))
            and "HEIF" not in Image.OPEN
        ):
            return Probe("HEIF", size, Issue.CODEC)
        if (
            header.startswith((b"\xff\x0a", b"\x00\x00\x00\x0cJXL \x0d\x0a\x87\x0a"))
            and "JXL" not in Image.OPEN
        ):
            return Probe("JXL", size, Issue.CODEC)
        suffix = path.suffix.lower()
        if suffix in media.EXTENSIONS or _media_header(header):
            tools = media.find_tools()
            if tools is None:
                return Probe(media.EXTENSIONS.get(suffix), size, Issue.MEDIA_REQUIRED)
            streams = media.inspect(path, tools, cancelled)
            return Probe(
                streams.kind, size, streams=streams, encoders=media.available_targets(tools)
            )
        if header and b"\x00" not in header:
            if text_header.startswith((b"<!doctype html", b"<html")):
                return Probe("HTML", size)
            kind = TEXT_FORMATS.get(suffix)
            if kind is not None:
                return Probe(kind, size)
        issue = (
            Issue.INCOMPATIBLE
            if suffix in {".doc", ".xls", ".ppt", ".djvu", ".jxr"}
            else Issue.UNRECOGNIZED
        )
        return Probe(size=size, issue=issue)
    except ConversionError as error:
        return Probe(size=size, issue=error.issue)
    except OSError:
        return Probe(size=size, issue=Issue.READ)
    except (BadZipFile, ValueError, SyntaxError, EOFError, TypeError, KeyError):
        return Probe(size=size, issue=Issue.INVALID)


def _media_header(data: bytes) -> bool:
    return (
        data.startswith((b"ID3", b"fLaC", b"OggS", b"\x1aE\xdf\xa3"))
        or data[4:8] == b"ftyp"
        or (data.startswith(b"RIFF") and data[8:12] in (b"WAVE", b"AVI "))
    )


def targets(probes: list[Probe]) -> tuple[str, ...]:
    available_raster = {format_.value for format_ in output_formats()}
    common = None
    for found in probes:
        if found.kind not in FILES or found.issue is not None:
            continue
        options = set()
        for route in ROUTES:
            if found.kind in route.inputs:
                options.update(route.outputs)
        options -= RASTER_IDS - available_raster
        if found.kind in MEDIA_IDS:
            options &= found.encoders
            if not found.streams or not found.streams.audio:
                options -= media.AUDIO.keys()
            if not found.streams or not found.streams.video:
                options -= media.VIDEO.keys()
        common = options if common is None else common & options
    if common is None:
        common = available_raster if not probes else set()
    return tuple(name for name in FILES if name in common)


def _make_task(
    source: Path, found: Probe, destination: Path, settings: Settings, cancelled: Event
) -> Task:
    if found.issue is not None:
        raise ConversionError(found.issue)
    if found.kind is None or found.size is None:
        raise ConversionError(Issue.UNRECOGNIZED)
    return Task(source, found.kind, found.size, destination, settings, cancelled)


def _attempt(source: Path, found: Probe, run: Callable[[], Result | None]) -> Result | None:
    try:
        return run()
    except ConversionError as error:
        issue = error.issue
    except (Image.DecompressionBombWarning, Image.DecompressionBombError, MemoryError):
        issue = Issue.RESOURCE_LIMIT
    except UnicodeError:
        issue = Issue.ENCODING
    except Exception:
        # Third-party decoders have disjoint exception hierarchies. A bad item must
        # never stop the remaining batch. Decoder strings can include private paths.
        issue = Issue.INVALID
    return Result(source, found.kind, found.size, issue=issue)


def convert_batch(
    sources: tuple[Path, ...],
    destination: Path | None,
    settings: Settings,
    cancelled: Event,
    probes: dict[Path, Probe] | None = None,
    on_start: Callable[[Path], None] | None = None,
) -> Iterator[Result]:
    if probes is None:
        probes = {source: probe(source, cancelled) for source in sources}
    if settings.merge_images and len(sources) > 1:
        first = sources[0]
        if on_start is not None:
            on_start(first)
        output_folder = destination if destination is not None else first.parent

        def merge() -> Result | None:
            found = tuple(
                _make_task(source, probes[source], output_folder, settings, cancelled)
                for source in sources
            )
            if settings.target != "PDF" or any(task.kind not in IMAGE_IDS for task in found):
                raise ConversionError(Issue.INCOMPATIBLE)
            return pdfs.images_to_pdf(found)

        result = _attempt(first, probes[first], merge)
        if result is not None and (result.output is not None or not cancelled.is_set()):
            yield result
            for source in sources[1:]:
                found = probes[source]
                yield Result(
                    source,
                    found.kind,
                    found.size,
                    result.output,
                    notices=(Notice.GROUPED_PDF,) if result.output else (),
                    issue=result.issue,
                )
        return

    for source in sources:
        if cancelled.is_set():
            return
        if on_start is not None:
            on_start(source)
        found = probes[source]

        def run(source: Path = source, found: Probe = found) -> Result | None:
            output_folder = destination if destination is not None else source.parent
            task = _make_task(source, found, output_folder, settings, cancelled)
            for route in ROUTES:
                if task.kind in route.inputs and settings.target in route.outputs:
                    return route.convert(task)
            raise ConversionError(Issue.INCOMPATIBLE)

        result = _attempt(source, found, run)
        if result is not None and (result.output is not None or not cancelled.is_set()):
            yield result
