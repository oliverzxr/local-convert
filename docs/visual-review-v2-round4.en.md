# Technical and visual review — round 4 (v2.0.0.dev9)

This is an unpublished, unstable local preview on `develop/v2.0-redesign`. The
Transform identity, conversion engine, and compatibility matrix are preserved.
All demonstrations use synthetic images.

## Settings root cause

The Settings button was connected directly to
`MainWindow._show_preferences(section_name="general")`. Qt's `clicked(bool)`
signal also supplies the checked state. The `False` value was received as
`section_name`; `PreferencesDialog` then searched for that boolean in the
section list and raised `ValueError` before showing. Since the exception came
from a Qt callback, the click appeared to do nothing. This explains why the
persisted language, restart, and file import preceded the symptom: no resource
was missing, Qt object reference had been destroyed, or `QSettings` had failed.

The connection now uses an adapter that drops the signal's boolean. The
regression test repeatedly opens and closes the dialog in Portuguese and
English and in light and dark themes, preserves files and destination, runs a
conversion, creates a fresh window (simulating a restart), then repeats the
open/close cycle. Errors while opening are logged with a traceback rather than
silently swallowed.

The packaged dev6 executable, which already contained this fix, was opened on
Windows; clicking Settings showed the Preferences window. Interactive
inspection was interrupted by Escape while closing and repeating the click, so
the repeated cycle was verified by automated regression, not a complete manual
sequence in the executable. Dev9 was checked separately with its package smoke
test.

## Final adjustments

- Fits Preferences to shorter sections and grows it for longer ones; details
  about formats and optional components remain available in a scroll area.
- Makes notices about metadata, animation frames, color profiles,
  georeferencing, and transparency conditional when a property is not known
  before conversion. For example, static images without alpha are no longer
  told that transparency was removed.
- Makes the license viewer's fallback resilient if a bundled notice cannot be
  read.
- Adds no dependencies, codecs, telemetry, or conversion-engine options.
  `jobs.py` and `registry.py` only integrate output-folder selection with the
  existing queue.

## Real screenshots

The screenshots were captured from real PySide6 windows at 1366 × 768. The
script creates synthetic files, sets both languages and themes, and records
empty and populated queues, search, format options, processing, completion,
details, all five Preferences sections, and third-party licenses. The packaged
executable's main and Preferences windows were inspected separately.

| State | Dark, Português | Light, English |
| --- | --- | --- |
| Queue and destination | ![Dark Portuguese queue](screenshots/v2.0-r4-final-queue-dark-pt.png) | ![Light English queue](screenshots/v2.0-r4-final-queue-light-en.png) |
| PNG options | ![PNG compression](screenshots/v2.0-r4-final-compression-png-dark-pt.png) | ![Light PNG settings](screenshots/v2.0-r4-final-compression-png-light-en.png) |
| Preferences | ![General settings](screenshots/v2.0-r4-final-preferences-general-dark-pt.png) | ![Appearance settings](screenshots/v2.0-r4-final-preferences-appearance-light-en.png) |
| Components and licenses | ![Formats and components](screenshots/v2.0-r4-final-preferences-components-dark-pt.png) | ![Third-party licenses](screenshots/v2.0-r4-final-licenses-light-en.png) |
| Completion | ![Conversion result](screenshots/v2.0-r4-final-result-dark-pt.png) | ![English conversion result](screenshots/v2.0-r4-final-result-light-en.png) |

Before/after: [v1.1.0](screenshots/v1.1.0-before.png) and
[v2.0 dev9](screenshots/v2.0-r4-final-queue-dark-pt.png). Other language, theme,
and state combinations are in [`screenshots/`](screenshots/).

## Validation performed

- `pytest -q -rs`: **109 passed, 17 skipped, exit code 0**. Of the skipped
  cases, 16 require optional FFmpeg/FFprobe not available here; one requires
  Windows symlink privileges. Skips are not counted as passing.
- `ruff check .`: passed.
- `ruff format --check .`: all 46 files formatted.
- `git diff --check`: passed. Git emitted only a line-ending conversion notice
  for `ROADMAP.md`.
- Portable Windows x64 build produced on Windows 11, CPython 3.14.6, and
  PyInstaller 6.22.3 in `build/windows-dist-2.0.0.dev9/`. The build directory
  and ZIP are version-isolated; dev5 through dev8 were preserved.
- `LocalConvert.exe --smoke-test` exited 0 from the repository directory, a
  temporary directory, and another working directory. It also passed after
  ZIP extraction while launched from outside the extracted directory. The
  smoke test exercises available raster formats, a large synthetic TIFF, PDF,
  text, and spreadsheet conversions.
- ZIP SHA-256 was recalculated and matched its `.sha256` sidecar. The package
  contains `pypdfium2_raw/version.json`, brand and Lucide assets, `LICENSE`,
  `THIRD_PARTY_NOTICES.md`, and 99 dependency license/notice files.
- EXE size: dev5 **10,233,736 bytes**; dev9 **10,247,395 bytes** (+13,659,
  about 0.13%). ZIP size: dev5 **73,031,497 bytes**; dev9 **73,047,552 bytes**
  (+16,055, about 0.02%). No comparable startup-time or memory measurement was
  made this round.

SHA-256: `64b1cdae4d480b9b3423582b6c52d34f7ef9836478ad45a3eb8d8f1e21de5041`.

## Validation limits

Smoke-test conversions use synthetic contents. FFmpeg and FFprobe tests were
skipped because those optional tools are unavailable; audio/video support needs
manual validation with them installed. Separate DPI runs at 100%, 125%, and
150%, and reproducible performance/memory benchmarks were not run. Screenshots
use 1366 × 768; Qt tests cover resizing, focus, keyboard, popups, Escape, and
outside-click dismissal.

No push, merge, tag, or publication was made. The local branch remains subject
to final approval.
