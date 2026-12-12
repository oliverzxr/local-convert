# Development, portable build and benchmarks

## Run locally

Use CPython 3.12 to 3.14 and
[uv](https://docs.astral.sh/uv/getting-started/installation/). The first
install downloads the pinned dependencies from `uv.lock`; later use works
offline.

~~~powershell
uv sync --locked --no-dev --python 3.14
uv run --no-sync --offline python -m localconvert
~~~

## Architecture

[`registry.py`](../src/localconvert/registry.py) centralizes formats, routes,
capabilities and engines. Image, PDF, document, spreadsheet and media adapters
share bounded options and atomic publication. Pillow and libvips share the
TIFF path; libvips reads compatible files in strips or tiles on demand. Qt
workers identify and convert files outside the interface thread.

## Validation

~~~powershell
uv sync --locked --extra extended-images --python 3.14
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync pytest -q
~~~

Audio and video tests use optional executables when available. GitHub Actions
covers Windows and Linux and validates the extracted Windows ZIP.

## Portable Windows x64 build

~~~powershell
uv sync --locked --group build --no-dev --python 3.14
uv run --no-sync python scripts/build_windows.py
.\build\windows-dist-2.0.0.dev5\LocalConvert\LocalConvert.exe
~~~

The build uses versioned output and PyInstaller scratch directories:
`build/windows-dist-<version>` and `build/pyinstaller-<version>`. A rebuild
cleans only those two paths for the current project version, after verifying
they resolve within `build/`; it never cleans the preserved v1.1.0 bundle.
After PyInstaller returns, the script checks the executable, the dark/light
identity assets and `pypdfium2_raw/version.json` before creating the archive.
It writes the portable ZIP and SHA-256 under `dist/`. Extract the whole ZIP to
keep DLLs and license notices together. The app runs without Python or
administrator privileges. The executable is unsigned.

Regenerate PNG, ICO and prototype exports from the SVG masters:

~~~powershell
uv run --no-sync python scripts/export_brand.py
~~~

## Benchmark method and results

The script generates uncompressed synthetic RGB TIFFs, converts each in a
separate process, records elapsed time, peak resident memory and file sizes,
and verifies original-file hashes. Generation and hashing are outside the
timed measurement. Allow at least **4 GiB** on the volume holding the JPEG
corpus up to 1 GP.

~~~powershell
uv run --no-sync --offline python scripts/benchmark.py --megapixels 50 --compare
uv run --no-sync --offline python scripts/benchmark.py --megapixels 100 250 500 1000
~~~

Measurements on Windows x64, Python 3.14.6, JPEG quality 85. Time is the
median of three runs per size; peak memory is the largest of the three runs.

| Input | Time | Peak RAM | Original size | Output |
| --- | ---: | ---: | ---: | ---: |
| 100 MP | 0.370 s | 77.9 MiB | 300.0 MiB | 3.8 MiB |
| 250 MP | 0.647 s | 114.9 MiB | 750.0 MiB | 9.6 MiB |
| 500 MP | 1.108 s | 133.9 MiB | 1,470.0 MiB | 19.2 MiB |
| 1 GP | 2.521 s | 189.6 MiB | 2,903.3 MiB | 38.3 MiB |

These are synthetic data; hardware and methodology limit comparisons with
other systems.
