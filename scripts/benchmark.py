"""Generate map-like TIFFs and measure conversion in fresh processes."""

import argparse
import json
import os
import platform
import subprocess
import sys
from hashlib import file_digest
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from threading import Event
from time import perf_counter

from localconvert import core
from localconvert.core import Format, Options, Summary, convert_batch, output_formats

PRESETS = {
    50: (10_000, 5_000),
    100: (10_000, 10_000),
    250: (20_000, 12_500),
    500: (25_000, 20_000),
    1000: (40_000, 25_000),
}


def make_input(path: Path, width: int, height: int, sample: int) -> None:
    import pyvips

    pyvips.cache_set_max(0)
    pyvips.concurrency_set(2)
    coordinates = pyvips.Image.xyz(width, height)
    x, y = coordinates[0], coordinates[1]
    shade = ((x // 112 + y // 173 + sample) % 40).cast("uchar")
    background = (shade + 195).bandjoin([shade + 182, shade + 163])
    grid = ((x % 263) < 2) | ((y % 197) < 2)
    raster = grid.ifthenelse([48, 76, 91], background).cast("uchar").copy(interpretation="srgb")
    raster.tiffsave(
        path,
        tile=min(width, height) >= 16,
        tile_width=max(16, min(512, width // 16 * 16)),
        tile_height=max(16, min(512, height // 16 * 16)),
        compression="none",
        bigtiff=width * height * 3 >= 2 * 1024**3,
    )


def peak_rss() -> int:
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("page_fault_count", wintypes.DWORD),
                ("peak_working_set", ctypes.c_size_t),
                ("working_set", ctypes.c_size_t),
                ("quota_peak_paged_pool", ctypes.c_size_t),
                ("quota_paged_pool", ctypes.c_size_t),
                ("quota_peak_nonpaged_pool", ctypes.c_size_t),
                ("quota_nonpaged_pool", ctypes.c_size_t),
                ("pagefile_usage", ctypes.c_size_t),
                ("peak_pagefile_usage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        function = kernel.K32GetProcessMemoryInfo
        function.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
        function.restype = wintypes.BOOL
        if not function(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.peak_working_set

    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(peak if sys.platform == "darwin" else peak * 1024)


def measure(engine: str, destination: str, format_: str, quality: str, paths: list[str]) -> None:
    if engine == "libvips":
        core.MAX_PIXELS = 0  # Route the same non-BigTIFF sample to the large-image branch.
    options = Options(Format(format_), quality=int(quality))
    start = perf_counter()
    results = list(convert_batch(map(Path, paths), Path(destination), options, Event()))
    seconds = perf_counter() - start
    peak = peak_rss()
    summary = Summary.from_results(results)
    if summary.converted != len(paths):
        errors = {item.source.name: item.issue.name for item in results if item.issue}
        raise SystemExit(f"Conversion failed: {errors}")
    print(
        json.dumps(
            {
                "seconds": round(seconds, 6),
                "peak_rss_bytes": peak,
                "input_bytes": summary.original_bytes,
                "output_bytes": summary.output_bytes,
            }
        )
    )


def hashes(paths: list[Path]) -> list[str]:
    digests = []
    for path in paths:
        with path.open("rb") as stream:
            digests.append(file_digest(stream, "sha256").hexdigest())
    return digests


def run_case(
    root: Path, size: tuple[int, int], count: int, repetitions: int, options: Options, compare: bool
) -> dict[str, object]:
    width, height = size
    sources = [root / f"synthetic-{index:03}.tiff" for index in range(count)]
    for index, source in enumerate(sources):
        make_input(source, width, height, index)
    originals = hashes(sources)
    runs = {}
    for engine in ("pillow", "libvips") if compare else ("auto",):
        samples = []
        for index in range(repetitions):
            destination = root / f"{engine}-{index}"
            destination.mkdir()
            command = [
                sys.executable,
                __file__,
                "--worker",
                engine,
                str(destination),
                options.format.value,
                str(options.quality),
                *map(str, sources),
            ]
            response = subprocess.run(command, check=False, capture_output=True, text=True)
            if response.returncode:
                raise SystemExit(
                    response.stderr.strip() or f"Benchmark worker exited {response.returncode}."
                )
            samples.append(json.loads(response.stdout))
        runs[engine] = {
            "median_seconds": median(sample["seconds"] for sample in samples),
            "max_peak_rss_bytes": max(sample["peak_rss_bytes"] for sample in samples),
            "samples": samples,
        }
    if hashes(sources) != originals:
        raise SystemExit("A source file changed during the benchmark.")
    return {"width": width, "height": height, "count": count, "sha256": originals, "runs": runs}


def main() -> None:
    import pyvips
    from PIL import __version__ as pillow_version

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--width", type=int, default=4000)
    parser.add_argument("--height", type=int, default=3000)
    parser.add_argument("--megapixels", type=int, nargs="+", choices=PRESETS)
    parser.add_argument("--count", type=int)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--format", type=Format, choices=output_formats(), default=Format.JPEG)
    parser.add_argument("--quality", type=int, choices=range(1, 101), default=85, metavar="1-100")
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    sizes = (
        [PRESETS[mp] for mp in args.megapixels] if args.megapixels else [(args.width, args.height)]
    )
    count = args.count if args.count is not None else (1 if args.megapixels else 3)
    if min(count, args.repeat) < 1:
        parser.error("--count and --repeat must be positive")
    for width, height in sizes:
        if (
            not 1 <= width <= core.MAX_TIFF_SIDE
            or not 1 <= height <= core.MAX_TIFF_SIDE
            or width * height > core.MAX_TIFF_PIXELS
        ):
            parser.error("dimensions exceed the large TIFF limits")
        if args.compare and (
            width * height > core.MAX_PIXELS or max(width, height) > core.MAX_SIDE
        ):
            parser.error("--compare needs an input that fits the Pillow route")

    options = Options(args.format, quality=args.quality)
    cases = []
    for size in sizes:
        with TemporaryDirectory(prefix="localconvert-benchmark-") as temporary:
            cases.append(run_case(Path(temporary), size, count, args.repeat, options, args.compare))
    print(
        json.dumps(
            {
                "platform": platform.platform(),
                "machine": platform.machine(),
                "python": platform.python_version(),
                "pillow": pillow_version,
                "pyvips": pyvips.__version__,
                "libvips": ".".join(str(pyvips.version(part)) for part in range(3)),
                "output": {"format": options.format.value, "quality": options.quality},
                "input": {"format": "RGB TIFF, uncompressed"},
                "cases": cases,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        engine, path, format_, quality, *sources = sys.argv[2:]
        measure(engine, path, format_, quality, sources)
    else:
        main()
