# Final review — LocalConvert v2.0.0

This review records screenshots and checks for the release candidate, built
on Windows 11 x64 with Python 3.14.6. Examples use synthetic files only. The
screenshots were captured from the real application with
`scripts/capture_screenshots_round4.py`; they are not mockups.

## Visual evolution in v2.0

| v1.1.0 | v2.0.0 |
| --- | --- |
| ![Version 1.1.0 before the redesign](screenshots/v1.1.0-before.png) | ![Version 2.0.0](screenshots/v2.0.0-queue-dark-en.png) |

The queue has more room, output settings respond to the selected files, and the
Transform mark appears in the app window. Search now lives in the format popup
and keeps the confirmed selection while typing. Language, appearance, default
JPEG quality, and output-folder modes are organized in one window. The default
Documents/LocalConvert folder is created only when a conversion starts, alongside
source-folder, last-used, and custom modes. The interface remains on Qt Widgets
and uses the existing conversion engine. [Design decisions and prototypes](design-decisions-v2.md) ·
[tokens and components](design-system-v2.md) ·
[visual review](visual-review-v2.0.0.en.md) ·
[round-three review](visual-review-v2-round3.md) ·
[round-four polish](visual-review-v2-round4.en.md).

## Official screenshots

| Português · escuro | Português · claro |
| --- | --- |
| ![Queue in Portuguese, dark theme](screenshots/v2.0.0-queue-dark-pt.png) | ![Queue in Portuguese, light theme](screenshots/v2.0.0-queue-light-pt.png) |

| English · dark | English · light |
| --- | --- |
| ![Queue in English, dark theme](screenshots/v2.0.0-queue-dark-en.png) | ![Queue in English, light theme](screenshots/v2.0.0-queue-light-en.png) |

The About tab was also captured for every language and theme combination:
[Português escuro](screenshots/v2.0.0-preferences-about-dark-pt.png) ·
[Português claro](screenshots/v2.0.0-preferences-about-light-pt.png) ·
[English dark](screenshots/v2.0.0-preferences-about-dark-en.png) ·
[English light](screenshots/v2.0.0-preferences-about-light-en.png).
Other state captures are in `docs/screenshots/v2.0.0-*.png`.

## Local checks

- `pytest -q -ra`: **118 passed, 17 skipped**, exit code 0. Sixteen audio/video
  tests were skipped because FFmpeg/FFprobe are not installed in this Windows
  environment; one symlink test requires a privilege that is unavailable.
  The Linux CI matrix installs FFmpeg and runs that optional coverage.
- `ruff check .`: passed. `ruff format --check .`: 50 files already formatted.
- `git diff --check`: passed.
- The portable executable returned code 0 for `--smoke-test` from both the
  build bundle and the extracted ZIP, with different working directories.
  The smoke exercises formats, synthetic conversions, repeated Settings
  openings, and the bundled offline license viewers.
- The bundled smoke also passed with `QT_SCALE_FACTOR` 1.0, 1.25, and 1.5.
  These simulate Qt scaling; physical Windows DPI was not changed here.
- The package contains 539 entries, including `pypdfium2_raw/version.json`,
  brand assets, Lucide icons, `LICENSE`, `THIRD_PARTY_NOTICES.md`, and
  individual third-party notices.

## Size and performance

The portable Windows x64 ZIP is 73,056,378 bytes; the executable is
10,254,237 bytes. The preserved v1.1.0 ZIP is 72,993,505 bytes, a difference
of 62,873 bytes (0.086%). Its executable was 10,199,107 bytes, a difference
of 55,130 bytes (0.54%).

For an uncompressed synthetic 100-megapixel RGB TIFF to JPEG at quality 85,
three runs produced a 0.337361 s median and maximum RSS peak of 81,719,296
bytes (77.93 MiB). A v1.1.0 reference measured under the same conditions was
0.370 s and 77.9 MiB. The first of the three v2.0.0 runs took 1.186644 s,
followed by 0.337361 s and 0.290111 s; timing is sensitive to cache warm-up
and local load. This short sample is not a performance guarantee.

For startup, three launches per version were measured from process start to
the main window, with working set sampled after two seconds. Median values
were 1,380.6 ms and 125.2 MiB for v1.1.0, and 1,411.4 ms and 126.7 MiB for
v2.0.0. This small difference is consistent with local measurement noise and
does not indicate a relevant regression. The conversion engine and algorithms
were not changed in this round.

## Build and publication

The artifact was built in `build/windows-dist-2.0.0` to avoid collisions with
prior builds. The ZIP is named `LocalConvert-2.0.0-Windows-x64.zip`; its
SHA-256 is
`facf1d1594267ed5545c3bc3347374c84bbaa850cabc153f90e7d440c5823d92`.

Pull request [#2](https://github.com/oliverzxr/local-convert/pull/2) passed
all five jobs in
[GitHub Actions run 9](https://github.com/oliverzxr/local-convert/actions/runs/49008838070):
Windows/Python 3.12 and 3.14, Linux/Python 3.12 and 3.14, and the portable
Windows build/smoke test.

The first branch run exposed four tests that assumed Portuguese without
setting the language; the runners started in English. The fixture now stores
`pt_BR` without changing the product's system-language behavior. Two
Windows/Python 3.14 runs also exited with code 1 immediately after Pytest
reported 118 passed and 17 skipped, with no failed test or traceback; one
retry and the equivalent pull request job returned code 0. To make shutdown
explicit, the fixture now cancels/waits for any remaining Qt job, closes
top-level widgets, and processes deferred deletions. The full suite was run
twice locally after this change, both with exit code 0. Commit `b6af074` then
passed all five jobs in the
[final GitHub Actions run](https://github.com/oliverzxr/local-convert/actions/runs/49009860515),
including all four OS/Python combinations and the portable ZIP build/smoke.

The final release result and download-link checks will be recorded after the
authorized publication.
