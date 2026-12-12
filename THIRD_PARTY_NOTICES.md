# Third-party software

LocalConvert is licensed under the MIT License. A portable Windows build also
contains software governed by the notices and licenses listed below.

| Component | License and source |
| --- | --- |
| Qt 6.12.0 | LGPL v3 for the Qt libraries used here. [Qt 6.12.0 sources](https://github.com/qt/qtbase/tree/v6.12.0), [Qt image formats 6.12.0 sources](https://github.com/qt/qtimageformats/tree/v6.12.0), [Qt SVG 6.12.0 sources](https://github.com/qt/qtsvg/tree/v6.12.0), [Qt third-party notices](https://doc.qt.io/qt-6/licenses-used-in-qt.html). |
| PySide6 Essentials and Shiboken 6.12.0 | LGPL v3 for the bindings used here. [Qt for Python 6.12.0 sources](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=v6.12.0), [Qt for Python licensing and notices](https://doc.qt.io/qtforpython-6/licenses.html). |
| Pillow 13.0.0 | MIT-CMU/HPND variant. [Pillow source and license](https://github.com/python-pillow/Pillow/tree/13.0.0), [build scripts and bundled libraries](https://github.com/python-pillow/Pillow/tree/13.0.0/winbuild). |
| pyvips 3.2.0 | MIT. [Source and license](https://github.com/libvips/pyvips/tree/v3.2.0). |
| libvips 8.18.7 via pyvips-binary | libvips is LGPL v2.1 or later. The Windows runtime uses LGPL v3 for its combined libraries via the “or later” clause. [libvips source](https://github.com/libvips/libvips/tree/v8.18.7), [wheel source](https://github.com/kleisauke/pyvips-binary/tree/v8.18.7), [runtime sources and build recipes](https://github.com/kleisauke/libvips-packaging/tree/v8.18.7), [Windows upstream build sources](https://github.com/libvips/build-win64-mxe/tree/v8.18.7). The bundle includes the supplier's runtime notices in `licenses/libvips-8.18.7-NOTICES.md`. |
| CFFI and pycparser | MIT and BSD 3-Clause respectively. [CFFI source](https://github.com/python-cffi/cffi), [pycparser source](https://github.com/eliben/pycparser). |
| pypdfium2 and PDFium | BSD-3-Clause, Apache-2.0 and build dependency licenses. [pypdfium2](https://github.com/pypdfium2-team/pypdfium2), [PDFium](https://pdfium.googlesource.com/pdfium/). The supplied PDFium notices are copied under `licenses/pypdfium2/`. |
| pypdf and ReportLab | BSD licenses. [pypdf](https://github.com/py-pdf/pypdf), [ReportLab](https://www.reportlab.com/). |
| python-docx, python-pptx, lxml, openpyxl, striprtf and defusedxml | Individual package notices and license texts accompany the Windows bundle when provided by the distribution. [python-docx](https://github.com/python-openxml/python-docx), [python-pptx](https://github.com/scanny/python-pptx), [lxml](https://lxml.de/), [openpyxl](https://openpyxl.readthedocs.io/), [striprtf](https://github.com/joshy/striprtf), [defusedxml](https://github.com/tiran/defusedxml). |
| CPython | Python Software Foundation license. [CPython releases and sources](https://www.python.org/downloads/source/). |
| PyInstaller 6.22.3 bootloader | GPL v2 or later with the PyInstaller bootloader exception. [PyInstaller source and license](https://github.com/pyinstaller/pyinstaller/tree/v6.22.3). |
| Lucide SVG icons | ISC, with MIT notices for selected icons derived from Feather; see [`licenses/lucide-ISC.txt`](licenses/lucide-ISC.txt). [Lucide source](https://github.com/lucide-icons/lucide/tree/1.90.0). |
| GitHub Invertocat social-link mark | `github-mark.svg` reproduces the 16 px `mark-github` asset from Primer Octicons at commit `3f36397ea8dc694ec2e5f10440a8a1baa19acaa7`; `github-mark-white.svg` is its white contrast variant. The icons are used only as buttons linking to the developer's GitHub profile or repository; they are not part of LocalConvert's identity. [Pinned Primer Octicons source](https://github.com/primer/octicons/blob/3f36397ea8dc694ec2e5f10440a8a1baa19acaa7/icons/mark-github-16.svg), [Octicons MIT license](licenses/primer-octicons-MIT.txt), [GitHub brand guidance](https://brand.github.com/foundations/logo). |

The build keeps Qt and libvips DLLs, plugins and Python extension modules as separate
files under `_internal`. Users may replace those libraries with compatible
modified builds and exercise the reverse-engineering rights granted by the
LGPL to debug those modifications. Keep this notice and the `licenses` directory
with the executable when sharing a build.


## Optional tools and codecs

FFmpeg and FFprobe are separate external executables supplied by the user.
Their licensing depends on the build, which may use the LGPL, GPL, or separate
codec terms. LocalConvert does not redistribute those executables.
[FFmpeg legal information](https://ffmpeg.org/legal.html).

The Python-only extra `extended-images` uses the optional pillow-heif and
pillow-jxl-plugin wheels. Those wheels have GPL terms and are excluded
from LocalConvert's portable Windows build. Their own notices and sources
apply to redistribution. [pillow-heif](https://github.com/bigcat88/pillow_heif),
[pillow-jxl-plugin](https://github.com/Isotr0py/pillow-jxl-plugin).
