"""Bounded libvips pipeline for large TIFF and BigTIFF sources."""

from pathlib import Path
from threading import Event
from typing import BinaryIO

import pyvips
from PIL import Image

from .core import (
    MAX_TIFF_PIXELS,
    MAX_TIFF_SIDE,
    OPAQUE_FORMATS,
    STREAM_FORMATS,
    ConversionError,
    Format,
    Issue,
    Notice,
    Options,
    _check_output_side,
    _write_output,
)

MEMORY_OUTPUT_PIXELS = 16_000_000
BIGTIFF_OUTPUT_BYTES = 2 * 1024**3
MAX_TILE_BYTES = 32 * 1024**2
MAX_TILE_BAND_BYTES = 128 * 1024**2

# The app runs one conversion at a time. Do not retain decoded graphs or file handles.
pyvips.cache_set_max(0)
pyvips.concurrency_set(2)
pyvips.block_untrusted_set(True)


def _open_tiff(file: BinaryIO, access: str) -> pyvips.Image:
    file.seek(0)
    source = pyvips.Source.new_from_descriptor(file.fileno())
    # Select the TIFF loader explicitly and retain libtiff's allocation limits.
    return pyvips.Image.tiffload_source(
        source, access=access, page=0, n=1, fail_on="error", unlimited=False
    )


def _fit_size(image: pyvips.Image, max_side: int | None) -> tuple[int, int]:
    longest = max(image.width, image.height)
    if max_side is None or longest <= max_side:
        return image.width, image.height
    scale = max_side / longest
    return max(1, round(image.width * scale)), max(1, round(image.height * scale))


def _resize(image: pyvips.Image, max_side: int | None) -> pyvips.Image:
    width, height = _fit_size(image, max_side)
    if (width, height) == (image.width, image.height):
        return image
    has_alpha = image.hasalpha()
    if has_alpha:
        image = image.premultiply()
    resized = image.resize(width / image.width, vscale=height / image.height, kernel="lanczos3")
    return resized.unpremultiply().cast("uchar") if has_alpha else resized


def _cancel_during_evaluation(image: pyvips.Image, cancelled: Event) -> None:
    def on_eval(evaluated: pyvips.Image, _progress: object) -> None:
        if cancelled.is_set():
            evaluated.set_kill(True)

    image.set_progress(True)
    image.signal_connect("eval", on_eval)


def _save(image: pyvips.Image, file: BinaryIO, options: Options) -> None:
    if options.format not in STREAM_FORMATS:
        # These encoders need a complete frame. The caller has bounded its dimensions.
        mode = {1: "L", 2: "LA", 3: "RGB", 4: "RGBA"}[image.bands]
        with Image.frombytes(mode, (image.width, image.height), image.write_to_memory()) as frame:
            if options.format is Format.PGM and mode != "L":
                with frame.convert("L") as grayscale:
                    grayscale.save(file, format="PPM")
            else:
                frame.save(file, format=options.format.pillow_name, **options.encoder_options())
        return

    target = pyvips.Target.new_to_descriptor(file.fileno())
    if options.format is Format.JPEG:
        image.jpegsave_target(target, Q=options.quality, interlace=False, keep=0)
    elif options.format is Format.PNG:
        image.pngsave_target(target, compression=options.png_compression, interlace=False, keep=0)
    else:
        image.tiffsave_target(
            target,
            compression="deflate" if options.tiff_deflate else "none",
            tile_height=32,
            bigtiff=image.width * image.height * image.bands >= BIGTIFF_OUTPUT_BYTES,
            xres=1,
            yres=1,
            keep=0,
        )


def convert_tiff(
    file: BinaryIO,
    source: Path,
    destination: Path,
    options: Options,
    cancelled: Event,
    notices: list[Notice],
) -> tuple[Path, int] | None:
    if cancelled.is_set():
        return None
    try:
        image = _open_tiff(file, "sequential")
    except pyvips.Error as error:
        raise ConversionError(Issue.INVALID) from error

    if (
        max(image.width, image.height) > MAX_TIFF_SIDE
        or image.width * image.height > MAX_TIFF_PIXELS
    ):
        raise ConversionError(Issue.TIFF_LIMIT)
    if (
        image.format != "uchar"
        or image.coding != "none"
        or not 1 <= image.bands <= 4
        or image.get("bits-per-sample") > 8
    ):
        raise ConversionError(Issue.PIXEL_MODE)
    width, height = _fit_size(image, options.max_side)
    _check_output_side(max(width, height), options.format)
    if options.format not in STREAM_FORMATS and width * height > MEMORY_OUTPUT_PIXELS:
        raise ConversionError(Issue.RASTER_OUTPUT_LIMIT)

    orientation = image.get("orientation")
    needs_random = orientation in (3, 4, 5, 6, 7, 8)
    tiled = bool(image.get_typeof("tile-width"))
    if tiled:
        tile_width, tile_height = image.get("tile-width"), image.get("tile-height")
        tile_bytes = tile_width * tile_height * 4
        band_bytes = max(image.width, image.height) * max(tile_width, tile_height) * 4
        if tile_bytes > MAX_TILE_BYTES or band_bytes > MAX_TILE_BAND_BYTES:
            raise ConversionError(Issue.TIFF_LAYOUT)
    if needs_random and not tiled and width * height > MEMORY_OUTPUT_PIXELS:
        raise ConversionError(Issue.TIFF_LAYOUT)
    if image.get("n-pages") > 1:
        notices.append(Notice.FIRST_FRAME)
    notices.append(Notice.TIFF_METADATA)

    try:
        if needs_random and tiled:
            # Tiled TIFF can seek directly. Requesting random access on strips would spool pixels.
            image = _open_tiff(file, "random")
        if image.interpretation not in {"b-w", "srgb"}:
            notices.append(Notice.COLOR_CONVERSION)
            image = image.colourspace("srgb")
        if needs_random and not tiled:
            # Rotate a bounded copy of the resized raster in memory.
            image = _resize(image, options.max_side)
            _cancel_during_evaluation(image, cancelled)
            image = image.copy_memory().autorot()
        else:
            if orientation != 1:
                image = image.autorot()
            image = _resize(image, options.max_side)
        if image.hasalpha() and options.format in OPAQUE_FORMATS:
            notices.append(Notice.WHITE_BACKGROUND)
            image = image.flatten(background=[255])
        if options.format in (Format.BMP, Format.WEBP, Format.PPM) and image.bands == 1:
            image = image.colourspace("srgb")
        # The saver also gets keep=0. Resolution is a native image field, so reset it directly.
        image = image.copy(xres=1, yres=1)
        _cancel_during_evaluation(image, cancelled)

        def encode(output: BinaryIO) -> None:
            try:
                _save(image, output, options)
            except pyvips.Error:
                # Drop the native target and its traceback before unlinking the staging file.
                pass
            else:
                return
            if not cancelled.is_set():
                raise ConversionError(Issue.TIFF_PROCESS)

        return _write_output(
            source, destination, options.format.extension, cancelled, notices, encode
        )
    except pyvips.Error as error:
        if cancelled.is_set():
            return None
        raise ConversionError(Issue.TIFF_PROCESS) from error
