<p align="center">
  <img src="src/localconvert/assets/localconvert.svg" width="84" alt="LocalConvert Transform mark: two integrated directional forms">
</p>

<h1 align="center">LocalConvert</h1>

<p align="center">Transform files. Stay local.</p>

<p align="center">
  <strong>English</strong> · <a href="README.md">Português (Brasil)</a>
</p>

<p align="center">
  <a href="https://github.com/oliverzxr/local-convert/releases/download/v2.0.0/LocalConvert-2.0.0-Windows-x64.zip"><strong>Download LocalConvert 2.0.0 for Windows x64</strong></a>
</p>

<p align="center">
  <a href="https://github.com/oliverzxr/local-convert/releases/tag/v2.0.0"><img alt="Latest stable version 2.0.0" src="https://img.shields.io/badge/latest%20stable-2.0.0-6556C8"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-58a68d"></a>
  <img alt="Windows x64 and Linux" src="https://img.shields.io/badge/platform-Windows%20x64%20%7C%20Linux-45566c">
  <a href="https://github.com/oliverzxr/local-convert/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/oliverzxr/local-convert/actions/workflows/ci.yml/badge.svg?branch=main"></a>
</p>

> **v2.0.0 stable:** available as a portable Windows x64 package. The interface has been refined without replacing the conversion engine.

![LocalConvert 2.0.0 workspace in English with synthetic files](docs/screenshots/v2.0.0-queue-light-en.png)

LocalConvert is an open-source desktop app for batch conversion of images,
PDFs, documents, spreadsheets, presentations, audio and video. It grew out of
map and collection digitization work at the Federal University of Alagoas
(UFAL), where sending large files to online services got in the way and raised
privacy concerns. **This is an independent personal project**, with no
institutional affiliation or endorsement from UFAL. Demos and benchmarks use
synthetic files.

## Why LocalConvert

- **Private and offline:** processing stays on the computer, with no uploads or
  telemetry. After the initial installation, use does not require a network.
- **Mixed batches:** the queue detects formats, lists compatible destinations
  and reports errors for each file.
- **Controlled memory use:** large TIFFs are processed in strips or tiles on
  demand while file and decoder limits remain active.
- **Predictable output:** originals are preserved, existing files are never
  overwritten, and lossy formats show their tradeoffs.

## Visual evolution in v2.0

| v1.1.0 | v2.0.0 |
| --- | --- |
| ![Version 1.1.0 before the redesign](docs/screenshots/v1.1.0-before.png) | ![Version 2.0.0](docs/screenshots/v2.0.0-queue-dark-en.png) |

The queue has more room, output settings respond to the selected files, and the
Transform mark appears in the app window. Search now lives in the format popup
and keeps the confirmed selection while typing. Language, appearance, default
JPEG quality, and output-folder modes are organized in one window. The default
Documents/LocalConvert folder is created only when a conversion starts, alongside
source-folder, last-used, and custom modes. The interface remains on Qt Widgets
and uses the existing conversion engine. [Design decisions and prototypes](docs/design-decisions-v2.md) ·
[tokens and components](docs/design-system-v2.md) ·
[visual review](docs/visual-review-v2.0.0.en.md) ·
[round-three review](docs/visual-review-v2-round3.md) ·
[round-four polish](docs/visual-review-v2-round4.en.md).

### v2.0.0 screenshots

| Português · escuro | Português · claro |
| --- | --- |
| ![Fila em português, tema escuro](docs/screenshots/v2.0.0-queue-dark-pt.png) | ![Fila em português, tema claro](docs/screenshots/v2.0.0-queue-light-pt.png) |

| English · dark | English · light |
| --- | --- |
| ![Queue in English, dark theme](docs/screenshots/v2.0.0-queue-dark-en.png) | ![Queue in English, light theme](docs/screenshots/v2.0.0-queue-light-en.png) |

## Measured performance

The reference benchmark converts uncompressed synthetic RGB TIFFs to JPEG at
quality 85 on Windows x64. Peak memory was 77.9 MiB for 100 MP and 189.6 MiB
for 1 GP. Full results and test conditions are in
[`docs/development.en.md`](docs/development.en.md).

![Chart of published benchmark times and peak memory](docs/benchmarks/localconvert-en.svg)

## Install and develop

Use CPython 3.12 to 3.14 and [uv](https://docs.astral.sh/uv/getting-started/installation/).
To install dependencies and start the app:

~~~powershell
uv sync --locked --no-dev --python 3.14
uv run --no-sync --offline python -m localconvert
~~~

The portable Windows package includes the executable and DLLs. Extract the
entire folder; Python and administrator privileges are not required. The
binary is unsigned. [Download portable Windows x64 v2.0.0](https://github.com/oliverzxr/local-convert/releases/download/v2.0.0/LocalConvert-2.0.0-Windows-x64.zip) · [SHA-256](https://github.com/oliverzxr/local-convert/releases/download/v2.0.0/LocalConvert-2.0.0-Windows-x64.zip.sha256).

- [Formats and conversion routes](docs/compatibility.en.md)
- [Limitations and security](docs/limitations.en.md)
- [Development, build and benchmarks](docs/development.en.md)
- [Third-party licenses and notices](THIRD_PARTY_NOTICES.md)
- [Release history](CHANGELOG.md)
- [Roadmap](ROADMAP.md)
- [v2.0 prototyping and visual review](docs/visual-review-v2.md)
- [v2.0.0 final review](docs/visual-review-v2.0.0.en.md)
- [README in Portuguese](README.md)

## License

LocalConvert source code is licensed under the [MIT License](LICENSE).
Dependencies retain their own terms; read
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) before redistributing the
portable package.
