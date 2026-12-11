# Formats and conversion routes

Add files or folders, choose a category, an output format and a destination.
Folders are read without traversing subfolders. Where supported, the queue
detects file types from content; TXT, CSV and TSV use their extensions to tell
text variants apart. CSV uses commas and TSV uses tabs. The destination list
shows formats compatible with all selected files. To process files with
different routes, select the required rows and enable **Convert selected rows
only**. The **Status** column and row details explain errors.

## Compatibility matrix

| Input | Tested outputs | Notes |
| --- | --- | --- |
| JPEG, PNG, TIFF, BigTIFF, WebP, BMP, GIF, AVIF, JPEG 2000, TGA, PPM and PGM | JPEG, PNG, TIFF, WebP, BMP, GIF, AVIF, JPEG 2000, TGA, PPM, PGM and PDF | Image outputs use the first frame or page and show a notice. PDF includes selected frames. |
| ICO and static SVG | The same image and PDF targets | SVG must be self-contained. External resources, scripts and animations are blocked. ICO is input only. |
| HEIC/HEIF and JPEG XL | Image and PDF targets with the Python extra. The extra also enables both formats as image outputs. | Available when the optional plugins are installed. |
| PDF | JPEG, PNG, TIFF, WebP, BMP, TXT and PDF | 36 to 600 DPI. Select pages with `1,3-5`. A single rasterized page creates an image; multiple pages create a ZIP of numbered images. |
| DOCX, ODT, RTF, TXT and HTML | DOCX, TXT, HTML and PDF | Text conversion. Visual structure, images, fields, styles and embedded objects can be discarded. TXT and HTML use UTF-8. |
| XLSX, ODS, CSV and TSV | XLSX, CSV and TSV | Values and formulas become spreadsheet-safe text. Styles and cell types are discarded. Exporting multiple sheets to CSV or TSV creates a numbered ZIP. |
| PPTX and ODP | TXT and text PDF | PDF keeps slide order and inserts page breaks. Layout, images and animations are discarded. |
| MP3, WAV, FLAC, AAC, M4A, OGG and Opus | MP3, WAV, FLAC, AAC, M4A, OGG and Opus | Requires local FFmpeg/FFprobe and the relevant encoders. |
| MP4, MKV, AVI, MOV, WebM, WMV and MPEG | MP4, MKV, AVI, MOV, WebM, WMV, MPEG and the audio formats above | Audio extraction appears only when an audio stream exists. Conversion uses the first compatible stream and drops the rest. |

## Conversion behavior

- To combine images, choose PDF and enable **Merge images into one PDF**. Queue
  order is preserved. A blank range includes all pages or frames.
- PDF to TXT extracts the available text layer. Scanned pages without text
  require external OCR.
- PDF to PDF rewrites page streams and allows page selection. Annotations,
  document structure, forms and metadata can be lost; the result may be larger.
- LibreOffice headless offers DOC, XLS and PPT filters and Office export with
  layout. An evaluation found one requirement still open before using it in
  the portable Windows build: containing network and subprocess access without
  administrator privileges. Those routes are therefore outside the matrix.
- Faithful PDF to DOCX, DjVu and JPEG XR are also outside the matrix.

Reference: [LibreOffice startup parameters](https://help.libreoffice.org/latest/en-US/text/shared/guide/start_parameters.html).

## Optional dependencies

- **Audio and video:** install local FFmpeg and FFprobe on `PATH`, in
  `tools/ffmpeg/bin` beside the executable, or in the directory set by
  `LOCALCONVERT_FFMPEG_DIR`. Restart the app after configuration. The queue
  reports when the pair is missing and lists available encoders. The binaries
  have their own licensing and distribution terms. See
  [FFmpeg downloads](https://ffmpeg.org/download.html) and
  [legal information](https://ffmpeg.org/legal.html).
- **HEIC/HEIF and JPEG XL:** for Python installs, run
  `uv sync --locked --extra extended-images`. The optional wheels have GPL
  terms and are excluded from the portable ZIP. Read the
  [third-party notices](../THIRD_PARTY_NOTICES.md).
