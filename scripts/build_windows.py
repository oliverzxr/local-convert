"""Build a portable Windows folder using the locked build environment."""

import subprocess
import sys
import sysconfig
from hashlib import file_digest
from importlib.metadata import distribution, version
from pathlib import Path
from shutil import copy2, make_archive

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    if sysconfig.get_platform() != "win-amd64":
        raise SystemExit("Build the Windows executable with CPython for Windows x64.")

    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--onedir",
            "--windowed",
            "--noupx",
            "--hidden-import=_libvips",
            "--name",
            "LocalConvert",
            "--specpath",
            "build",
            "--workpath",
            "build/pyinstaller",
            "--distpath",
            "dist",
            "--paths",
            "src",
            "src/localconvert/__main__.py",
        ],
        cwd=ROOT,
        check=True,
    )

    bundle = ROOT / "dist" / "LocalConvert"
    notices = bundle / "licenses"
    notices.mkdir(exist_ok=True)
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
        copy2(ROOT / name, bundle / name)
    for notice in (ROOT / "licenses").iterdir():
        if notice.is_file():
            copy2(notice, notices / notice.name)
    for name in ("Pillow", "PyInstaller", "pyvips", "pyvips-binary", "cffi", "pycparser"):
        installed = distribution(name)
        for entry in installed.files or ():
            if "licenses" in entry.parts and Path(entry.name).suffix != ".py":
                copy2(installed.locate_file(entry), notices / f"{name}-{entry.name}")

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

    archive_name = bundle.with_name(f"LocalConvert-{version('localconvert')}-Windows-x64")
    archive = Path(make_archive(str(archive_name), "zip", bundle.parent, bundle.name))
    with archive.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    print(archive)


if __name__ == "__main__":
    main()
