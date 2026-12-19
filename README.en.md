<p align="center">
  <img src="src/localconvert/assets/localconvert.svg" width="84" alt="LocalConvert Transform mark: two integrated directional forms">
</p>

<h1 align="center">LocalConvert</h1>

<p align="center">Transform files. Stay local.</p>

<p align="center">
  <strong>English</strong> · <a href="README.md">Português (Brasil)</a>
</p>

<p align="center">
  <a href="https://github.com/oliverzxr/local-convert/releases/download/v2.0.1/LocalConvert-2.0.1-Windows-x64.zip"><img alt="Download portable LocalConvert 2.0.1 for Windows x64" src="https://img.shields.io/badge/Download%20portable%20Windows%20x64%20v2.0.1-6556C8?style=for-the-badge"></a>
</p>

<p align="center">
  <a href="https://github.com/oliverzxr/local-convert/releases/tag/v2.0.1"><img alt="Latest stable version 2.0.1" src="https://img.shields.io/badge/latest%20stable-2.0.1-6556C8"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-58a68d"></a>
  <img alt="Windows x64 and Linux" src="https://img.shields.io/badge/platform-Windows%20x64%20%7C%20Linux-45566c">
  <a href="https://github.com/oliverzxr/local-convert/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/oliverzxr/local-convert/actions/workflows/ci.yml/badge.svg?branch=main"></a>
</p>

LocalConvert is an open-source desktop app for batch conversion of images,
PDFs, documents, spreadsheets, presentations, audio and video.

**Project origins.** LocalConvert grew out of map and collection digitization
work at LAGED, at the Federal University of Alagoas (UFAL), where sending large
files to online services slowed down the work and raised privacy concerns.
It is an independent personal project with no institutional affiliation or
endorsement. Demos and benchmarks use synthetic files.

## Why LocalConvert

- **Private and offline:** processing stays on the computer, with no uploads or
  telemetry. After the initial installation, use does not require a network.
- **Mixed batches:** the queue detects formats, lists compatible destinations
  and reports errors for each file.
- **Controlled memory use:** large TIFFs are processed in strips or tiles on
  demand while file and decoder limits remain active.
- **Predictable output:** originals are preserved, existing files are never
  overwritten, and lossy formats show their tradeoffs.

## Completed conversion

Two synthetic images were merged into a single PDF. The result shows both input
files as converted and the size of the shared PDF.

![Completed conversion of two synthetic images into one PDF](docs/screenshots/v2.0.1-merged-pdf-en.png)

[Interface evolution and v2.0.0 screenshots](docs/visual-review-v2.0.0.en.md)

## Measured performance

The published benchmark converted uncompressed synthetic RGB TIFFs to JPEG
at quality 85 on Windows x64 with Python 3.14.6. Time is the median of three
runs per size and peak resident memory is the highest of the three.
The measurement excludes input generation and hashing.

| Input | Time | Peak RAM | Original size | Output |
| --- | ---: | ---: | ---: | ---: |
| 100 MP | 0.370 s | 77.9 MiB | 300.0 MiB | 3.8 MiB |
| 250 MP | 0.647 s | 114.9 MiB | 750.0 MiB | 9.6 MiB |
| 500 MP | 1.108 s | 133.9 MiB | 1,470.0 MiB | 19.2 MiB |
| 1 GP | 2.521 s | 189.6 MiB | 2,903.3 MiB | 38.3 MiB |

[Benchmark method and reproduction commands](docs/development.en.md)

## Install and develop

Use CPython 3.12 to 3.14 and [uv](https://docs.astral.sh/uv/getting-started/installation/).
To install dependencies and start the app:

~~~powershell
uv sync --locked --no-dev --python 3.14
uv run --no-sync --offline python -m localconvert
~~~

The portable Windows package includes the executable and DLLs. Extract the
entire folder; Python and administrator privileges are not required. The
binary is unsigned. [Download portable Windows x64 v2.0.1](https://github.com/oliverzxr/local-convert/releases/download/v2.0.1/LocalConvert-2.0.1-Windows-x64.zip) · [SHA-256](https://github.com/oliverzxr/local-convert/releases/download/v2.0.1/LocalConvert-2.0.1-Windows-x64.zip.sha256).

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
