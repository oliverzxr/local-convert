"""Synthetic documents, images and PDF workflows through the public dispatcher."""

from io import BytesIO
from pathlib import Path
from threading import Event
from zipfile import ZipFile

import pytest
from docx import Document
from openpyxl import Workbook, load_workbook
from PIL import Image
from pptx import Presentation
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas

from localconvert import media, pdfs
from localconvert.conversion import Settings
from localconvert.core import Format, Issue, Options, output_formats
from localconvert.registry import convert_batch, probe, targets


def run(source: Path, target: str, **options):
    raster = Options(Format(target)) if target in Format else Options(Format.JPEG)
    settings = Settings(target, raster, **options)
    return next(convert_batch((source,), source.parent, settings, Event()))


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "três páginas.pdf"
    canvas = Canvas(str(path), pagesize=(180, 120))
    for page in range(1, 4):
        canvas.drawString(20, 65, f"Synthetic page {page}")
        canvas.showPage()
    canvas.save()
    return path


@pytest.mark.parametrize("target", ["JPEG", "PNG", "TIFF", "WEBP", "BMP"])
def test_pdf_renders_selected_pages_in_order(sample_pdf: Path, target: str) -> None:
    before = sample_pdf.read_bytes()
    result = run(sample_pdf, target, pages="3, 1", dpi=144)
    assert result.issue is None and result.output and result.output.suffix == ".zip", result
    with ZipFile(result.output) as archive:
        assert [name.split(".")[0] for name in archive.namelist()] == ["page-000001", "page-000003"]
        for name in archive.namelist():
            with Image.open(BytesIO(archive.read(name))) as image:
                assert image.size == (360, 240)
                assert image.format == target
                image.load()
    assert sample_pdf.read_bytes() == before


def test_pdf_single_page_text_and_rewrite(sample_pdf: Path) -> None:
    raster = run(sample_pdf, "PNG", pages="2")
    assert raster.output and raster.output.suffix == ".png"
    text = run(sample_pdf, "TXT")
    assert text.output
    assert text.output.read_text(encoding="utf-8").count("Synthetic page") == 3
    rewritten = run(sample_pdf, "PDF", pages="2-3")
    assert rewritten.output
    with rewritten.output.open("rb") as stream:
        pdf = PdfReader(stream)
        assert len(pdf.pages) == 2
        assert "Synthetic page 2" in pdf.pages[0].extract_text()
    assert run(sample_pdf, "PNG", pages="4").issue is Issue.PAGE_RANGE


def test_protected_pdf_reports_why(tmp_path: Path) -> None:
    source = tmp_path / "encrypted.pdf"
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.encrypt("synthetic-password")
    with source.open("wb") as stream:
        writer.write(stream)
    assert run(source, "PNG").issue is Issue.PASSWORD
    assert run(source, "PDF").issue is Issue.PASSWORD
    assert set(tmp_path.iterdir()) == {source}


def test_images_to_pdf_keeps_all_frames_and_queue_order(tmp_path: Path) -> None:
    first, second = tmp_path / "a.tiff", tmp_path / "b.png"
    with Image.new("RGB", (40, 20), "red") as a, Image.new("RGB", (20, 40), "blue") as b:
        a.save(first, save_all=True, append_images=[b])
        b.save(second)
    results = list(
        convert_batch((first, second), tmp_path, Settings("PDF", merge_images=True), Event())
    )
    assert len(results) == 2
    assert results[0].output and results[0].output == results[1].output, results
    with results[0].output.open("rb") as stream:
        assert len(PdfReader(stream).pages) == 3


def test_pdf_cancellation_during_render_cleans_partial_archive(
    sample_pdf: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stop = Event()
    render = pdfs._render_page

    def render_then_cancel(*args):
        render(*args)
        stop.set()

    monkeypatch.setattr(pdfs, "_render_page", render_then_cancel)
    result = list(
        convert_batch((sample_pdf,), sample_pdf.parent, Settings("PNG", Options(Format.PNG)), stop)
    )
    assert stop.is_set() and not result
    assert set(sample_pdf.parent.iterdir()) == {sample_pdf}


@pytest.mark.parametrize("format_", ["GIF", "AVIF", "JPEG2000", "TGA", "PPM", "PGM", "HEIF", "JXL"])
def test_extra_image_roundtrip(tmp_path: Path, format_: str) -> None:
    if Format(format_) not in output_formats():
        pytest.skip("Optional image codec is unavailable.")
    source = tmp_path / "source.png"
    with Image.new("RGB", (48, 32), "orange") as image:
        image.save(source)
    derivative = run(source, format_)
    assert derivative.output and derivative.issue is None, derivative
    found = probe(derivative.output, Event())
    assert found.kind == format_, found
    returned = run(derivative.output, "PNG")
    assert returned.output and returned.issue is None, returned
    with Image.open(returned.output) as image:
        assert image.size == (48, 32)


def test_ico_and_static_svg(tmp_path: Path) -> None:
    icon = tmp_path / "icon.ico"
    with Image.new("RGB", (32, 32), "green") as image:
        image.save(icon)
    assert run(icon, "PNG").output

    source = tmp_path / "draw.svg"
    source.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="24">'
        '<rect width="32" height="24" fill="red"/></svg>',
        encoding="utf-8",
    )
    bitmap = run(source, "PNG")
    assert bitmap.output, bitmap
    with Image.open(bitmap.output) as image:
        assert image.getpixel((0, 0))[:3] == (255, 0, 0)
    blocked = tmp_path / "external.svg"
    blocked.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.invalid/a.png"/></svg>',
        encoding="utf-8",
    )
    assert run(blocked, "PNG").issue is Issue.UNSAFE_CONTENT


def test_document_text_exports_without_external_content(tmp_path: Path) -> None:
    source = tmp_path / "document.html"
    source.write_text(
        "<html><body><p>Texto visível</p><script>hidden</script>"
        '<img src="https://example.invalid/file.png"></body></html>',
        encoding="utf-8",
    )
    document = run(source, "DOCX")
    assert document.output, document
    assert "Texto visível" in Document(document.output).paragraphs[1].text
    simple = run(document.output, "TXT")
    assert simple.output
    assert "hidden" not in simple.output.read_text(encoding="utf-8")
    pdf = run(document.output, "PDF")
    assert pdf.output
    assert "Texto visível" in PdfReader(pdf.output).pages[0].extract_text()


def test_spreadsheet_multiple_sheets_and_inactive_formulas(tmp_path: Path) -> None:
    source = tmp_path / "sheets.xlsx"
    workbook = Workbook()
    workbook.active.append(["Value", "=1+1"])
    workbook.create_sheet("Second").append(["This sheet is kept"])
    workbook.save(source)
    delimited = run(source, "TSV")
    assert delimited.output and delimited.output.suffix == ".zip", delimited
    with ZipFile(delimited.output) as archive:
        assert archive.namelist() == ["sheet-001.tsv", "sheet-002.tsv"]
        assert b"'=1+1" in archive.read("sheet-001.tsv")
        assert b"This sheet is kept" in archive.read("sheet-002.tsv")
    csv = tmp_path / "table.csv"
    csv.write_text("safe,=1+1\n", encoding="utf-8")
    derivative = run(csv, "XLSX")
    assert derivative.output
    readback = load_workbook(derivative.output)
    assert readback.active["B1"].data_type == "s"
    readback.close()


def test_presentation_keeps_all_slides_as_text_pages(tmp_path: Path) -> None:
    source = tmp_path / "slides.pptx"
    presentation = Presentation()
    for text in ("First slide", "Second slide"):
        slide = presentation.slides.add_slide(presentation.slide_layouts[0])
        slide.shapes.title.text = text
    presentation.save(source)
    result = run(source, "PDF")
    assert result.output, result
    pdf = PdfReader(result.output)
    assert [page.extract_text().strip() for page in pdf.pages] == ["First slide", "Second slide"]


def test_missing_backend_and_no_common_targets(
    sample_pdf: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wav = tmp_path / "sound.wav"
    wav.write_bytes(b"RIFF" + bytes(4) + b"WAVE")
    monkeypatch.setattr(media, "find_tools", lambda: None)
    found = probe(wav, Event())
    assert found.issue is Issue.MEDIA_REQUIRED
    assert run(wav, "MP3").issue is Issue.MEDIA_REQUIRED
    table = tmp_path / "table.csv"
    table.write_text("amount,3\n", encoding="utf-8")
    assert not targets([probe(sample_pdf, Event()), probe(table, Event())])


@pytest.mark.parametrize(
    ("ext", "mimetype", "body", "target"),
    [
        ("odt", "text", "<text:p>ODT data</text:p>", "TXT"),
        ("odp", "presentation", "<draw:page><text:p>ODP data</text:p></draw:page>", "PDF"),
        (
            "ods",
            "spreadsheet",
            "<table:table><table:table-row><table:table-cell>"
            "<text:p>ODS data</text:p></table:table-cell></table:table-row></table:table>",
            "CSV",
        ),
    ],
)
def test_open_document_input(
    tmp_path: Path, ext: str, mimetype: str, body: str, target: str
) -> None:
    source = tmp_path / f"synthetic.{ext}"
    root = (
        '<root xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
        'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
        'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0">'
    )
    with ZipFile(source, "w") as archive:
        archive.writestr("mimetype", f"application/vnd.oasis.opendocument.{mimetype}")
        archive.writestr("content.xml", root + body + "</root>")
    result = run(source, target)
    assert result.output, result


def test_rtf_to_escaped_html(tmp_path: Path) -> None:
    source = tmp_path / "synthetic.rtf"
    source.write_text(r"{\rtf1 Example <file>}", encoding="ascii")
    result = run(source, "HTML")
    assert result.output
    assert "Example &lt;file&gt;" in result.output.read_text(encoding="utf-8")


def test_corrupt_office_archive_does_not_block_other_items(sample_pdf: Path) -> None:
    broken = sample_pdf.parent / "broken.docx"
    broken.write_bytes(b"PK\x03\x04corrupted")
    results = list(convert_batch((broken, sample_pdf), broken.parent, Settings("TXT"), Event()))
    assert results[0].issue is Issue.INVALID
    assert results[1].output


def test_pdf_resolution_limit_suggests_lower_dpi(tmp_path: Path) -> None:
    source = tmp_path / "oversized-page.pdf"
    canvas = Canvas(str(source), pagesize=(1200, 800))
    canvas.drawString(20, 30, "Synthetic large page")
    canvas.save()
    assert run(source, "PNG", dpi=600).issue is Issue.PDF_RASTER_LIMIT
    assert not list(tmp_path.glob("*.png"))


@pytest.mark.parametrize("text", ["Ação — € •", "漢字 🗺", "A\u00a0B", "A\u00adB", "A\x01B"])
def test_text_pdf_preserves_characters_or_reports_unsupported(tmp_path: Path, text: str) -> None:
    source = tmp_path / "synthetic.txt"
    source.write_text(text, encoding="utf-8")
    result = run(source, "PDF")
    if text == "Ação — € •":
        assert result.issue is None and result.output
        assert PdfReader(result.output).pages[0].extract_text().strip() == text
        extracted = run(result.output, "TXT")
        assert extracted.issue is None and extracted.output
        assert extracted.output.read_text(encoding="utf-8").strip() == text
    else:
        assert result.issue is not None, (
            result,
            [page.extract_text() for page in PdfReader(result.output).pages]
            if result.output
            else [],
        )
        assert result.issue.name == "PDF_GLYPH"
        assert result.output is None
        assert set(tmp_path.iterdir()) == {source}


@pytest.mark.parametrize("section_count", [499, 500])
def test_generated_pdf_limits_total_pages_after_wrapping(
    tmp_path: Path, section_count: int
) -> None:
    source = tmp_path / "synthetic.odp"
    long_slide = "<draw:page>" + "<text:p>Synthetic line</text:p>" * 55 + "</draw:page>"
    short_slide = "<draw:page><text:p>Synthetic slide</text:p></draw:page>"
    with ZipFile(source, "w") as archive:
        archive.writestr("mimetype", "application/vnd.oasis.opendocument.presentation")
        archive.writestr(
            "content.xml",
            '<root xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
            'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'
            + long_slide
            + short_slide * (section_count - 1)
            + "</root>",
        )
    result = run(source, "PDF")
    if section_count == 499:
        assert result.issue is None and result.output
        assert len(PdfReader(result.output).pages) == 500
    else:
        assert result.issue is Issue.RESOURCE_LIMIT
        assert result.output is None
        assert set(tmp_path.iterdir()) == {source}


def test_pdf_page_selection_caps_selected_pages(tmp_path: Path) -> None:
    source = tmp_path / "synthetic.pdf"
    writer = PdfWriter()
    for _ in range(501):
        writer.add_blank_page(20, 20)
    writer.write(source)
    for selection in ("", "1-500,501"):
        rejected = run(source, "PDF", pages=selection)
        assert rejected.issue is Issue.RESOURCE_LIMIT and rejected.output is None
        assert set(tmp_path.iterdir()) == {source}
    accepted = run(source, "PDF", pages="2-501")
    assert accepted.output and len(PdfReader(accepted.output).pages) == 500


def test_merged_pdf_caps_total_raster_frames_and_svg_pages(tmp_path: Path) -> None:
    raster, vector = tmp_path / "stack.tiff", tmp_path / "shape.svg"
    vector.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8">'
        '<rect width="8" height="8" fill="red"/></svg>',
        encoding="utf-8",
    )
    with Image.new("RGB", (8, 8), "blue") as frame:
        frame.save(raster, save_all=True, append_images=[frame] * 499)
    sources = (raster, vector)
    rejected = list(convert_batch(sources, tmp_path, Settings("PDF", merge_images=True), Event()))
    assert len(rejected) == 2
    assert all(r.issue is Issue.RESOURCE_LIMIT and r.output is None for r in rejected)
    assert set(tmp_path.iterdir()) == set(sources)

    settings = Settings("PDF", pages="1-499", merge_images=True)
    accepted = list(convert_batch(sources, tmp_path, settings, Event()))
    assert len(accepted) == 2
    output = accepted[0].output
    assert output and accepted[1].output == output
    assert len(PdfReader(output).pages) == 500
