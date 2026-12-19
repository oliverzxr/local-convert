# Limitations and security

Read these limits before converting important files. Derivatives do not
replace originals.

## Privacy and file handling

- Files are processed locally, with no uploads, telemetry or component
  downloads during use. Prefer files on local drives. Third-party sync depends
  on system settings.
- Originals are opened read-only. Output is staged in the destination and
  published without overwriting files. On POSIX, publishing requires hard-link
  support in the destination. Temporary files are removed after normal failure
  or cancellation; a forced shutdown can leave `.localconvert-*` files there.
- ZIP-based Office files have limits on expanded volume, member size and
  member count. Content is read directly without running macros, scripts,
  external links or formulas.
- PDFium uses the standard binary without V8. Native codecs run in the local
  process.
- FFmpeg runs without a shell, with an explicit allowlist of protocols and
  demuxers, a reduced environment and limits on time, dimensions, threads and
  size. Cancellation terminates the helper process. A native codec may finish
  its current call before responding to cancellation.

## Images and TIFF

- Pillow limits inputs to **60 MP**, **32,768 pixels per side** and **512 MiB**.
- libvips handles compatible TIFFs up to **1 GP**, **100,000 pixels per side**
  and **4 GiB**, with up to **8 bits per channel**. It reads strips or tiles on
  demand and retains decoder protections.
- JPEG supports up to **65,500 pixels per side**; WebP supports **16,383**.
- With a large TIFF, formats other than JPEG, PNG and TIFF require resizing the
  output to at most **16 MP**.
- TIFF output switches to BigTIFF when the raster before compression is at
  least **2 GiB**.
- Strips that require out-of-order rotation need an output of at most **16 MP**
  or a tiled TIFF.

## PDF and documents

- PDF rendering accepts up to **20 MP per page**, **500 selected pages**,
  **384 MiB input** and a **2 GiB output ZIP**.
- PDF rewriting accepts PDFs up to **32 MiB** and **500 selected pages**.
  PDF text extraction also accepts up to **500 selected pages**.
- Exporting documents and presentations to PDF allows up to **500 output
  pages**, including pages added by text wrapping. The default font has
  limited coverage. If it cannot preserve a character, the app reports an error
  and produces no PDF. Choose TXT, HTML or DOCX when available for the source.
- Images embedded in PDF have limits of **20 MP per frame**, **500 frames** and
  **96 MiB**.
- For larger maps, first create a resized image derivative.
- Text conversions may discard layout, images, fields, styles and objects.
  Spreadsheet conversions discard styles and cell types. Presentations lose
  layout, images and animations.

## Document preservation

Derivatives may lose metadata, georeferencing, resolution, transparency and
detail. JPEG uses lossy compression. Keep originals; use derived JPEGs as
access copies.

## Licensing

LocalConvert code is MIT licensed. Dependencies retain their own licenses and
notices. FFmpeg/FFprobe are external tools supplied by the user; terms depend
on the build. The optional Python extra for HEIC/HEIF and JPEG XL has GPL
terms and is excluded from the portable package. See
[`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) before redistribution.
