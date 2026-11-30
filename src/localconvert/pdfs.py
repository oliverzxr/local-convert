"""Bounded, local PDF conversion with PDFium, Pillow and pypdf."""

import math
import re
import warnings
from contextlib import closing
from io import BytesIO
from shutil import copyfileobj
from tempfile import SpooledTemporaryFile
from typing import BinaryIO
from zipfile import ZIP_STORED, ZipFile

import pypdfium2 as pdfium
from PIL import Image
from pypdf import PdfReader, PdfWriter

from .conversion import MIB, Task, read_regular
from .core import (
    INPUT_FORMATS,
    ConversionError,
    Format,
    Issue,
    Notice,
    Options,
    Result,
    _check_image,
    _prepare,
)
from .images import frame_indices, svg_image

PDF_BYTES = 384 * MIB
PDF_REWRITE_BYTES = 32 * MIB
MAX_PAGES = 500
MAX_PAGE_PIXELS = 20_000_000
MAX_MERGED_BYTES = 96 * MIB
MAX_ARCHIVE_BYTES = 2 * 1024 * MIB


def pages(spec: str, count: int) -> list[int]:
    if not count:
        raise ConversionError(Issue.INVALID)
    if not spec.strip():
        if count > MAX_PAGES:
            raise ConversionError(Issue.RESOURCE_LIMIT)
        return list(range(count))
    if len(spec) > 200 or re.fullmatch(r"[0-9,\- ]+", spec) is None:
        raise ConversionError(Issue.PAGE_RANGE)
    selected: set[int] = set()
    for piece in spec.split(","):
        first, _, last = piece.strip().partition("-")
        if not first.strip().isdigit() or (last and not last.strip().isdigit()):
            raise ConversionError(Issue.PAGE_RANGE)
        if "-" in piece and not last.strip():
            raise ConversionError(Issue.PAGE_RANGE)
        begin = int(first)
        end = int(last) if last else begin
        if begin < 1 or begin > end or end > count:
            raise ConversionError(Issue.PAGE_RANGE)
        if end - begin + 1 > MAX_PAGES:
            raise ConversionError(Issue.RESOURCE_LIMIT)
        selected.update(range(begin - 1, end))
        if len(selected) > MAX_PAGES:
            raise ConversionError(Issue.RESOURCE_LIMIT)
    return sorted(selected)


def _open_pdf(stream: BinaryIO) -> pdfium.PdfDocument:
    try:
        return pdfium.PdfDocument(stream)
    except pdfium.PdfiumError as error:
        issue = Issue.PASSWORD if error.err_code in (4, 5) else Issue.INVALID
        raise ConversionError(issue) from error


def _render_page(pdf: pdfium.PdfDocument, index: int, task: Task, output: BinaryIO) -> None:
    with closing(pdf[index]) as page:
        scale = task.settings.dpi / 72
        width, height = (math.ceil(side * scale) for side in page.get_size())
        if (
            min(width, height) < 1
            or width * height > MAX_PAGE_PIXELS
            or max(width, height) > 16_383
        ):
            raise ConversionError(Issue.PDF_RASTER_LIMIT)
        with (
            closing(page.render(scale=scale, rev_byteorder=True, draw_annots=True)) as bitmap,
            bitmap.to_pil() as image,
        ):
            options = task.settings.raster
            image.save(
                output,
                format=options.format.pillow_name,
                dpi=(task.settings.dpi, task.settings.dpi),
                **options.encoder_options(),
            )


def _rewrite(task: Task) -> Result | None:
    with read_regular(task.source, PDF_REWRITE_BYTES) as stream:
        reader = PdfReader(stream)
        if reader.is_encrypted:
            raise ConversionError(Issue.PASSWORD)
        indexes = pages(task.settings.pages, len(reader.pages))

        def encode(output: BinaryIO) -> None:
            writer = PdfWriter()
            for index in frame_indices(len(reader.pages), indexes, task.cancelled):
                page = writer.add_page(
                    reader.pages[index], excluded_keys=("/Annots", "/AA", "/Metadata")
                )
                page.compress_content_streams()
            if not task.cancelled.is_set():
                writer.write(output)

        return task.publish(".pdf", [Notice.PDF_CONTENT], encode)


def convert(task: Task) -> Result | None:
    if task.settings.target == "PDF":
        return _rewrite(task)
    with read_regular(task.source, PDF_BYTES) as stream, closing(_open_pdf(stream)) as pdf:
        total = len(pdf)
        indexes = pages(task.settings.pages, total)
        if task.settings.target == "TXT":
            return task.publish(
                ".txt", [Notice.TEXT_LAYOUT], lambda out: _extract(pdf, indexes, task, out)
            )

        extension = task.settings.raster.format.extension
        if len(indexes) == 1:
            return task.publish(
                extension,
                [Notice.PDF_CONTENT],
                lambda out: _render_page(pdf, indexes[0], task, out),
            )

        def encode(output: BinaryIO) -> None:
            with ZipFile(output, "w", compression=ZIP_STORED, allowZip64=True) as archive:
                for index in frame_indices(total, indexes, task.cancelled):
                    with SpooledTemporaryFile(max_size=16 * MIB, dir=task.destination) as rendered:
                        _render_page(pdf, index, task, rendered)
                        rendered.seek(0)
                        name = f"page-{index + 1:06d}{extension}"
                        with archive.open(name, "w", force_zip64=True) as member:
                            copyfileobj(rendered, member, MIB)
                    if output.tell() > MAX_ARCHIVE_BYTES:
                        raise ConversionError(Issue.RESOURCE_LIMIT)

        return task.publish(".zip", [Notice.PDF_ARCHIVE, Notice.PDF_CONTENT], encode)


def _extract(pdf: pdfium.PdfDocument, indexes: list[int], task: Task, output: BinaryIO) -> None:
    any_text = False
    for index in frame_indices(len(pdf), indexes, task.cancelled):
        with closing(pdf[index]) as page, closing(page.get_textpage()) as text_page:
            if text_page.count_chars() > 1_000_000:
                raise ConversionError(Issue.RESOURCE_LIMIT)
            text = text_page.get_text_bounded().replace("\r\n", "\n")
            any_text |= bool(text.strip())
            output.write(f"{text}\n\f\n".encode())
            if output.tell() > 32 * MIB:
                raise ConversionError(Issue.RESOURCE_LIMIT)
    if not any_text and not task.cancelled.is_set():
        raise ConversionError(Issue.NO_TEXT)


def _append_frame(writer: PdfWriter, image: Image.Image, dpi: int) -> int:
    if image.width * image.height > MAX_PAGE_PIXELS:
        raise ConversionError(Issue.RESOURCE_LIMIT)
    options = Options(Format.JPEG)
    frame = _prepare(image, options, [])
    try:
        with BytesIO() as buffer:
            frame.save(buffer, format="PDF", resolution=dpi)
            size = buffer.tell()
            buffer.seek(0)
            writer.add_page(PdfReader(buffer).pages[0])
            return size
    finally:
        if frame is not image:
            frame.close()


def images_to_pdf(tasks: tuple[Task, ...]) -> Result | None:
    task = tasks[0]
    writer = PdfWriter()
    count = size = 0
    for item in tasks:
        if task.cancelled.is_set():
            return None
        if item.kind == "SVG":
            with svg_image(item.source) as image:
                size += _append_frame(writer, image, task.settings.dpi)
                count += 1
        else:
            with read_regular(item.source, 128 * MIB) as stream, warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                header = stream.read(25)
                stream.seek(0)
                with Image.open(stream, formats=INPUT_FORMATS) as image:
                    total = getattr(image, "n_frames", 1)
                    indexes = pages(task.settings.pages, total)
                    for index in frame_indices(total, indexes, task.cancelled):
                        image.seek(index)
                        _check_image(image, header)
                        if count >= MAX_PAGES or size >= MAX_MERGED_BYTES:
                            raise ConversionError(Issue.RESOURCE_LIMIT)
                        size += _append_frame(writer, image, task.settings.dpi)
                        count += 1
        if count > MAX_PAGES or size > MAX_MERGED_BYTES:
            raise ConversionError(Issue.RESOURCE_LIMIT)

    aggregate = Task(
        task.source,
        task.kind,
        sum(item.size for item in tasks),
        task.destination,
        task.settings,
        task.cancelled,
    )
    notices = [Notice.PDF_CONTENT]
    if len(tasks) > 1:
        notices.append(Notice.GROUPED_PDF)
    return aggregate.publish(".pdf", notices, writer.write)
