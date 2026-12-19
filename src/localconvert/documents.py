"""Text-oriented Office and HTML conversions with no external resource loader."""

import re
from html import escape
from html.parser import HTMLParser
from typing import BinaryIO
from zipfile import ZipFile

from defusedxml.ElementTree import fromstring
from docx import Document
from docx.table import Table
from pptx import Presentation
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas
from striprtf.striprtf import rtf_to_text

from .conversion import MAX_PAGES, MIB, Task, check_archive, read_regular
from .core import ConversionError, Issue, Notice, Result

DOCUMENT_IN = ("DOCX", "ODT", "RTF", "TXT", "HTML")
DOCUMENT_OUT = ("DOCX", "TXT", "HTML", "PDF")
SLIDE_IN = ("PPTX", "ODP")
TEXT_LIMIT = 2_000_000
PDF_FONT = "Helvetica-cp1252"
# Use the canonical Windows-1252 bytes. ReportLab's WinAnsi codec emits
# the bullet at 0x7f, which PDF text extractors can read as a control.
pdfmetrics.registerEncoding(pdfmetrics.Encoding("cp1252", "WinAnsiEncoding"))
pdfmetrics.registerFont(pdfmetrics.Font(PDF_FONT, "Helvetica", "cp1252"))
# WinAnsi aliases NBSP and soft hyphen to ordinary space and hyphen.
PDF_TEXT_UNSUPPORTED = re.compile(r"[\x00-\x08\x0c\x0e-\x1f\x7f\u00a0\u00ad]")
TEXT_NS = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
DRAW_NS = "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"


class TextHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.ignore = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "head", "template"}:
            self.ignore += 1
        elif not self.ignore and tag in {"br", "p", "div", "li", "tr", "h1", "h2", "h3"}:
            self.parts.append("\n")
        elif not self.ignore and tag in {"td", "th"}:
            self.parts.append("\t")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "head", "template"}:
            self.ignore = max(0, self.ignore - 1)

    def handle_data(self, data: str) -> None:
        if not self.ignore:
            self.parts.append(data)


def _odf_text(stream: BinaryIO, slides: bool) -> list[str]:
    with ZipFile(stream) as archive:
        check_archive(archive)
        root = fromstring(archive.read("content.xml"), forbid_dtd=True)
    groups = list(root.iter(f"{{{DRAW_NS}}}page")) if slides else [root]
    return [
        "\n".join(
            "".join(element.itertext())
            for element in group.iter()
            if element.tag in (f"{{{TEXT_NS}}}p", f"{{{TEXT_NS}}}h")
        )
        for group in groups
    ]


def _docx_text(stream: BinaryIO) -> str:
    doc = Document(stream)
    lines = []
    for item in doc.iter_inner_content():
        if isinstance(item, Table):
            lines.extend("\t".join(cell.text for cell in row.cells) for row in item.rows)
        else:
            lines.append(item.text)
    return "\n".join(lines)


def _pptx_text(stream: BinaryIO) -> list[str]:
    presentation = Presentation(stream)
    sections = []
    for slide in presentation.slides:
        lines = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                lines.append(shape.text)
            if shape.has_table:
                lines.extend("\t".join(cell.text for cell in row.cells) for row in shape.table.rows)
        sections.append("\n".join(lines))
    return sections


def read_sections(task: Task) -> list[str]:
    with read_regular(
        task.source, 24 * MIB if task.kind in {"DOCX", "ODT", "PPTX", "ODP"} else 8 * MIB
    ) as stream:
        if task.kind in {"DOCX", "PPTX"}:
            with ZipFile(stream) as archive:
                check_archive(archive)
            stream.seek(0)
            return [_docx_text(stream)] if task.kind == "DOCX" else _pptx_text(stream)
        if task.kind in {"ODT", "ODP"}:
            return _odf_text(stream, task.kind == "ODP")
        raw = stream.read(8 * MIB + 1)
        if len(raw) > 8 * MIB:
            raise ConversionError(Issue.RESOURCE_LIMIT)
        if task.kind == "RTF":
            return [rtf_to_text(raw.decode("latin-1"))]
        text = raw.decode("utf-8-sig")
        if task.kind == "HTML":
            parser = TextHTMLParser()
            parser.feed(text)
            parser.close()
            return ["".join(parser.parts)]
        return [text]


def _text_pdf(output: BinaryIO, sections: list[str], task: Task) -> None:
    width, height = A4
    canvas = Canvas(output, pagesize=A4, pageCompression=1, initialFontName=PDF_FONT)
    count = 0
    for section in sections:
        if task.cancelled.is_set():
            return
        y = height - 48
        count += 1
        if count > MAX_PAGES:
            raise ConversionError(Issue.RESOURCE_LIMIT)
        # Validate before wrapping, which can discard unsupported whitespace.
        # CR and vertical tabs represent line breaks in the input documents.
        try:
            section.encode("cp1252")
        except UnicodeEncodeError as error:
            raise ConversionError(Issue.PDF_GLYPH) from error
        if PDF_TEXT_UNSUPPORTED.search(section):
            raise ConversionError(Issue.PDF_GLYPH)
        canvas.setFont(PDF_FONT, 11)
        for paragraph in (
            section.replace("\r\n", "\n").replace("\r", "\n").replace("\v", "\n").split("\n")
        ):
            if len(paragraph) > 20_000:
                raise ConversionError(Issue.RESOURCE_LIMIT)
            for line in simpleSplit(paragraph.expandtabs(4), PDF_FONT, 11, width - 96) or [""]:
                if y < 48:
                    count += 1
                    if count > MAX_PAGES:
                        raise ConversionError(Issue.RESOURCE_LIMIT)
                    canvas.showPage()
                    canvas.setFont(PDF_FONT, 11)
                    y = height - 48
                canvas.drawString(48, y, line)
                y -= 15
            if task.cancelled.is_set():
                return
        canvas.showPage()
    canvas.save()


def convert(task: Task) -> Result | None:
    sections = read_sections(task)
    if not sections or len(sections) > MAX_PAGES or sum(map(len, sections)) > TEXT_LIMIT:
        raise ConversionError(Issue.RESOURCE_LIMIT)
    if not any(part.strip() for part in sections):
        raise ConversionError(Issue.NO_TEXT)
    target = task.settings.target
    text = "\n\n".join(sections)

    def encode(output: BinaryIO) -> None:
        if target == "PDF":
            _text_pdf(output, sections, task)
        elif target == "DOCX":
            document = Document()
            for line in text.splitlines():
                if task.cancelled.is_set():
                    return
                document.add_paragraph(line.replace("\x00", ""))
            document.save(output)
        elif target == "HTML":
            output.write(
                f'<!doctype html>\n<meta charset="utf-8">\n<pre>{escape(text)}</pre>'.encode()
            )
        else:
            output.write(text.encode("utf-8"))

    return task.publish(f".{target.lower()}", [Notice.TEXT_LAYOUT], encode)
