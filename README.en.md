<p align="center">
  <img src="src/localconvert/assets/localconvert.svg" width="84" alt="LocalConvert mark: a document and conversion arrows">
</p>

<h1 align="center">LocalConvert</h1>

<p align="center">Batch file conversion. Local, private and efficient.</p>

<p align="center">
  <strong>English</strong> · <a href="README.md">Português (Brasil)</a>
</p>

<p align="center">
  <a href="https://github.com/oliverzxr/local-convert/releases/download/v1.1.0/LocalConvert-1.1.0-Windows-x64.zip"><strong>Download the portable Windows x64 build</strong></a>
</p>

<p align="center">
  <a href="https://github.com/oliverzxr/local-convert/releases/tag/v1.1.0"><img alt="Version 1.1.0" src="https://img.shields.io/badge/version-1.1.0-315f9c"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-58a68d"></a>
  <img alt="Windows x64 and Linux" src="https://img.shields.io/badge/platform-Windows%20x64%20%7C%20Linux-45566c">
  <a href="https://github.com/oliverzxr/local-convert/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/oliverzxr/local-convert/actions/workflows/ci.yml/badge.svg?branch=main"></a>
</p>

![LocalConvert window converting synthetic files](docs/screenshots/workspace-en.png)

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

## Measured performance

The published benchmark converts uncompressed synthetic RGB TIFFs to JPEG at
quality 85. Peak memory was 77.9 MiB for 100 MP and 189.6 MiB for 1 GP. Full
results and test conditions are in [`docs/development.en.md`](docs/development.en.md).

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
binary is unsigned. [Download Windows x64 ZIP](https://github.com/oliverzxr/local-convert/releases/download/v1.1.0/LocalConvert-1.1.0-Windows-x64.zip) · [SHA-256](https://github.com/oliverzxr/local-convert/releases/download/v1.1.0/LocalConvert-1.1.0-Windows-x64.zip.sha256).

- [Formats and conversion routes](docs/compatibility.en.md)
- [Limitations and security](docs/limitations.en.md)
- [Development, build and benchmarks](docs/development.en.md)
- [Third-party licenses and notices](THIRD_PARTY_NOTICES.md)
- [Release history](CHANGELOG.md)
- [Roadmap](ROADMAP.md)
- [README in Portuguese](README.md)

## License

LocalConvert source code is licensed under the [MIT License](LICENSE).
Dependencies retain their own terms; read
[`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) before redistributing the
portable package.
