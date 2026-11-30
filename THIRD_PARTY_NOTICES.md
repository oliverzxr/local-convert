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
| CPython | Python Software Foundation license. [CPython releases and sources](https://www.python.org/downloads/source/). |
| PyInstaller 6.22.3 bootloader | GPL v2 or later with the PyInstaller bootloader exception. [PyInstaller source and license](https://github.com/pyinstaller/pyinstaller/tree/v6.22.3). |

The build keeps Qt and libvips DLLs, plugins and Python extension modules as separate
files under `_internal`. Users may replace those libraries with compatible
modified builds and exercise the reverse-engineering rights granted by the
LGPL to debug those modifications. Keep this notice and the `licenses` directory
with the executable when sharing a build.
