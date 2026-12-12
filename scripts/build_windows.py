"""Build a portable Windows folder using the locked build environment."""

import subprocess
import sys
import sysconfig
import tomllib
from hashlib import file_digest
from importlib.metadata import distribution
from pathlib import Path
from shutil import copy2, make_archive, rmtree

ROOT = Path(__file__).resolve().parents[1]
PROJECT_VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
    "version"
]


def main() -> None:
    if sysconfig.get_platform() != "win-amd64":
        raise SystemExit("Build the Windows executable with CPython for Windows x64.")

    build_root = ROOT / "build"
    build_dist = build_root / f"windows-dist-{PROJECT_VERSION}"
    pyinstaller_root = build_root / f"pyinstaller-{PROJECT_VERSION}"
    for target in (build_dist, pyinstaller_root):
        resolved = target.resolve()
        if not resolved.is_relative_to(build_root.resolve()):
            raise SystemExit(f"Refusing to clean a path outside build/: {resolved}")
        if target.exists():
            rmtree(target)

    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onedir",
            "--windowed",
            "--noupx",
            "--icon",
            str(ROOT / "src" / "localconvert" / "assets" / "localconvert.ico"),
            "--add-data",
            f"{ROOT / 'src' / 'localconvert' / 'assets'};localconvert/assets",
            "--hidden-import=_libvips",
            "--collect-all=pypdfium2_raw",
            "--collect-data=pypdfium2",
            "--collect-data=docx",
            "--collect-data=pptx",
            "--exclude-module=pillow_heif",
            "--exclude-module=pillow_jxl",
            "--name",
            "LocalConvert",
            "--specpath",
            str(pyinstaller_root / "spec"),
            "--workpath",
            str(pyinstaller_root / "work"),
            "--distpath",
            str(build_dist),
            "--paths",
            "src",
            "src/localconvert/__main__.py",
        ],
        cwd=ROOT,
        check=True,
    )

    bundle = build_dist / "LocalConvert"
    executable = bundle / "LocalConvert.exe"
    if not executable.is_file():
        raise SystemExit(f"Windows executable missing from build: {executable}")
    assets = ROOT / "src" / "localconvert" / "assets"
    required_assets = [
        path
        for path in assets.rglob("*")
        if path.is_file() and path.suffix.lower() in {".svg", ".png", ".ico"}
    ]
    for source in required_assets:
        suffix = (Path("localconvert") / "assets" / source.relative_to(assets)).parts
        packaged = any(
            path.is_file() and path.relative_to(bundle).parts[-len(suffix) :] == suffix
            for path in bundle.rglob(source.name)
        )
        if not packaged:
            raise SystemExit(f"Packaged application asset missing from bundle: {source.name}")
    if not any(path.parent.name == "pypdfium2_raw" for path in bundle.rglob("version.json")):
        raise SystemExit("Packaged pypdfium2_raw/version.json missing from bundle.")

    notices = bundle / "licenses"
    notices.mkdir(exist_ok=True)
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        copy2(ROOT / name, bundle / name)
    for notice in (ROOT / "licenses").iterdir():
        if notice.is_file():
            copy2(notice, notices / notice.name)
    packages = (
        "Pillow",
        "PyInstaller",
        "pyvips",
        "pyvips-binary",
        "cffi",
        "pycparser",
        "pypdfium2",
        "pypdf",
        "reportlab",
        "python-docx",
        "python-pptx",
        "lxml",
        "openpyxl",
        "striprtf",
        "defusedxml",
        "et-xmlfile",
        "xlsxwriter",
        "charset-normalizer",
        "typing-extensions",
        "PySide6-Essentials",
        "shiboken6",
    )
    for name in packages:
        installed = distribution(name)
        for entry in installed.files or ():
            if entry.name.lower().startswith(("license", "copying", "copyright", "notice")) or (
                "licenses" in entry.parts
            ):
                source = installed.locate_file(entry)
                if source.is_file() and ".." not in entry.parts:
                    destination = notices / name / Path(*entry.parts[1:])
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    copy2(source, destination)

    python = Path(sys.base_prefix)
    for candidate in (
        python / "LICENSE.txt",
        python / "LICENSE",
        python / "install" / "LICENSE.txt",
    ):
        if candidate.is_file():
            copy2(candidate, notices / "CPython-LICENSE.txt")
            break
    else:
        raise SystemExit(
            "CPython license file missing. Use a CPython installation with LICENSE.txt."
        )

    release_dir = ROOT / "dist"
    release_dir.mkdir(exist_ok=True)
    archive_name = release_dir / f"LocalConvert-{PROJECT_VERSION}-Windows-x64"
    archive = Path(make_archive(str(archive_name), "zip", bundle.parent, bundle.name))
    with archive.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    print(archive)


if __name__ == "__main__":
    main()
