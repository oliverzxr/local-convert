"""Image conversion and batch bookkeeping, independent of Qt."""

from __future__ import annotations

import os
import stat
import warnings
from collections.abc import Callable, Iterable, Iterator
from contextlib import ExitStack, suppress
from dataclasses import dataclass
from enum import Enum, StrEnum, auto
from importlib import import_module
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event
from typing import BinaryIO

from PIL import Image, ImageOps, UnidentifiedImageError, features

with suppress(ImportError, OSError):
    heif = import_module("pillow_heif")
    heif.register_heif_opener(thumbnails=False, depth_images=False, decode_threads=2)

with suppress(ImportError, OSError):
    import_module("pillow_jxl")

MAX_PIXELS = 60_000_000
MAX_SIDE = 32_768
MAX_INPUT_BYTES = 512 * 1024 * 1024
MAX_TIFF_PIXELS = 1_000_000_000
MAX_TIFF_SIDE = 100_000
MAX_TIFF_BYTES = 4 * 1024**3
WEBP_MAX_SIDE = 16_383
JPEG_MAX_SIDE = 65_500
TIFF_MAGIC = (b"II*\0", b"MM\0*")
BIGTIFF_MAGIC = (b"II+\0", b"MM\0+")


class Format(StrEnum):
    JPEG = "JPEG"
    PNG = "PNG"
    TIFF = "TIFF"
    WEBP = "WEBP"
    BMP = "BMP"
    GIF = "GIF"
    ICO = "ICO"
    AVIF = "AVIF"
    JPEG2000 = "JPEG2000"
    TGA = "TGA"
    PPM = "PPM"
    PGM = "PGM"
    HEIF = "HEIF"
    JXL = "JXL"

    @property
    def extension(self) -> str:
        return {
            Format.JPEG: ".jpg",
            Format.JPEG2000: ".jp2",
            Format.HEIF: ".heic",
        }.get(self, f".{self.value.lower()}")

    @property
    def pillow_name(self) -> str:
        return "PPM" if self is Format.PGM else self.value


BASE_FORMATS = (Format.JPEG, Format.PNG, Format.TIFF, Format.WEBP, Format.BMP)
STREAM_FORMATS = (Format.JPEG, Format.PNG, Format.TIFF)
OPAQUE_FORMATS = (Format.JPEG, Format.BMP, Format.PPM, Format.PGM)
Image.init()
INPUT_FORMATS = sorted(
    {format_.pillow_name for format_ in Format if format_.pillow_name in Image.OPEN}
)
IMAGE_SUFFIXES = {format_.extension for format_ in Format} | {
    ".jpeg",
    ".jpe",
    ".tif",
    ".j2k",
    ".j2c",
    ".heif",
    ".heics",
    ".heifs",
    ".pnm",
}
SAFE_MODES = {"1", "L", "LA", "P", "PA", "RGB", "RGBA", "RGBX", "CMYK", "YCbCr"}


class Issue(Enum):
    UNRECOGNIZED = auto()
    INVALID = auto()
    LIMIT = auto()
    PIXEL_MODE = auto()
    WEBP_LIMIT = auto()
    JPEG_LIMIT = auto()
    RASTER_OUTPUT_LIMIT = auto()
    TIFF_LIMIT = auto()
    TIFF_LAYOUT = auto()
    TIFF_PROCESS = auto()
    NOT_FILE = auto()
    READ = auto()
    WRITE = auto()
    CODEC = auto()
    INCOMPATIBLE = auto()
    PASSWORD = auto()
    PAGE_RANGE = auto()
    PDF_RASTER_LIMIT = auto()
    NO_TEXT = auto()
    RESOURCE_LIMIT = auto()
    UNSAFE_CONTENT = auto()
    MEDIA_REQUIRED = auto()
    MEDIA_STREAM = auto()
    TIMEOUT = auto()
    ENCODING = auto()
    PDF_GLYPH = auto()


class Notice(Enum):
    FIRST_FRAME = auto()
    WHITE_BACKGROUND = auto()
    COLOR_CONVERSION = auto()
    TIFF_METADATA = auto()
    TEMPORARY_LEFT = auto()
    PDF_ARCHIVE = auto()
    PDF_CONTENT = auto()
    TEXT_LAYOUT = auto()
    TABLE_FORMULAS = auto()
    MEDIA_TRACKS = auto()
    GROUPED_PDF = auto()


@dataclass(frozen=True, slots=True)
class Options:
    format: Format
    quality: int = 85
    png_compression: int = 6
    webp_lossless: bool = False
    tiff_deflate: bool = True
    max_side: int | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.quality <= 100 or not 0 <= self.png_compression <= 9:
            raise ValueError("Quality or PNG compression is out of range.")
        if self.max_side is not None and not 1 <= self.max_side <= MAX_TIFF_SIDE:
            raise ValueError("Maximum side is out of range.")

    def encoder_options(self) -> dict[str, int | bool | str]:
        match self.format:
            case Format.JPEG:
                return {"quality": self.quality}
            case Format.PNG:
                return {"compress_level": self.png_compression}
            case Format.WEBP:
                if self.webp_lossless:
                    return {"lossless": True, "quality": 75, "method": 4, "exact": True}
                return {"quality": self.quality, "method": 4}
            case Format.TIFF:
                return {"compression": "tiff_adobe_deflate" if self.tiff_deflate else "raw"}
            case Format.AVIF | Format.HEIF | Format.JXL:
                return {"quality": self.quality}
            case _:
                return {}


@dataclass(frozen=True, slots=True)
class Result:
    source: Path
    original_format: str | None = None
    original_bytes: int | None = None
    output: Path | None = None
    output_bytes: int | None = None
    notices: tuple[Notice, ...] = ()
    issue: Issue | None = None


@dataclass(frozen=True, slots=True)
class Summary:
    converted: int = 0
    failed: int = 0
    original_bytes: int = 0
    output_bytes: int = 0

    @classmethod
    def from_results(cls, results: Iterable[Result]) -> Summary:
        converted = failed = original = output = 0
        for result in results:
            if result.issue is not None:
                failed += 1
            elif result.output is not None:
                converted += 1
                original += result.original_bytes or 0
                # Shared outputs carry their size only on the result that published them.
                output += result.output_bytes or 0
        return cls(converted, failed, original, output)


def output_formats() -> tuple[Format, ...]:
    Image.init()
    return tuple(
        format_
        for format_ in Format
        if format_ is not Format.ICO and format_.pillow_name in Image.SAVE
    )


def has_webp() -> bool:
    return features.check_module("webp")


def has_tiff_deflate() -> bool:
    return features.check_codec("libtiff")


def discover(
    paths: Iterable[Path], on_error: Callable[[Path], None], suffixes: set[str] = IMAGE_SUFFIXES
) -> Iterator[Path]:
    """Include explicit files and likely images immediately inside selected folders."""
    for path in paths:
        try:
            if not stat.S_ISDIR(path.stat().st_mode):
                yield path
                continue
            with os.scandir(path) as entries:
                children = [
                    Path(entry.path)
                    for entry in entries
                    if Path(entry.name).suffix.lower() in suffixes
                    and entry.is_file(follow_symlinks=False)
                ]
            yield from sorted(children, key=lambda child: (child.name.casefold(), child.name))
        except FileNotFoundError:
            yield path
        except OSError:
            on_error(path)


class ConversionError(Exception):
    def __init__(self, issue: Issue) -> None:
        super().__init__(issue.name)
        self.issue = issue


def _check_image(image: Image.Image, file_header: bytes) -> None:
    width, height = image.size
    if max(width, height) > MAX_SIDE or width * height > MAX_PIXELS:
        raise ConversionError(Issue.LIMIT)
    # Pillow may decode some >8-bit PNG and TIFF inputs directly into 8-bit RGB.
    if image.format == Format.PNG and len(file_header) >= 25 and file_header[24] > 8:
        raise ConversionError(Issue.PIXEL_MODE)
    if image.format == Format.TIFF:
        bits = image.tag_v2.get(258, (1,))
        if (bits if isinstance(bits, int) else max(bits)) > 8:
            raise ConversionError(Issue.PIXEL_MODE)
    if image.info.get("bit_depth", 8) > 8 or image.mode not in SAFE_MODES:
        raise ConversionError(Issue.PIXEL_MODE)


def _prepare(image: Image.Image, options: Options, notices: list[Notice]) -> Image.Image:
    ImageOps.exif_transpose(image, in_place=True)
    alpha = image.has_transparency_data
    if alpha and options.format in OPAQUE_FORMATS:
        rgba = image if image.mode == "RGBA" else image.convert("RGBA")
        try:
            prepared = Image.new("RGB", rgba.size, "white")
            with rgba.getchannel("A") as mask:
                prepared.paste(rgba, mask=mask)
        finally:
            if rgba is not image:
                rgba.close()
        notices.append(Notice.WHITE_BACKGROUND)
        if options.format is Format.PGM:
            grayscale = prepared.convert("L")
            prepared.close()
            prepared = grayscale
    else:
        if image.mode in {"CMYK", "YCbCr"}:
            notices.append(Notice.COLOR_CONVERSION)
        mode = "RGBA" if alpha else "L" if image.mode in {"1", "L"} else "RGB"
        if options.format is Format.PGM:
            mode = "L"
        elif mode == "L" and options.format in (Format.BMP, Format.WEBP, Format.PPM):
            mode = "RGB"
        if mode != image.mode:
            prepared = image.convert(mode)
        elif image.format == Format.TIFF and options.format is Format.TIFF:
            # The TIFF encoder copies selected tags when it receives a TIFF subclass.
            prepared = image.copy()
        else:
            prepared = image
    return prepared


def _publish(
    temporary: Path, destination: Path, source: Path, extension: str, cancelled: Event
) -> Path | None:
    """Publish a complete file without replacing even an externally created path."""
    number = 1
    while not cancelled.is_set():
        suffix = "" if number == 1 else f" ({number})"
        # Leave room for a suffix on common 255-byte/U16 filesystem components.
        available = 240 - len(suffix) - len(extension)
        stem = source.stem.encode("utf-8", errors="replace")[:available]
        # Discard a UTF-8 character if the byte limit splits it.
        name = stem.decode("utf-8", errors="ignore").rstrip(" .") or "image"
        target = destination / f"{name}{suffix}{extension}"
        try:
            if os.name == "nt":
                temporary.rename(target)
            else:
                # POSIX rename replaces existing names. A hard link fails atomically instead.
                os.link(temporary, target)
        except FileExistsError:
            number += 1
            continue
        return target
    return None


def _write_output(
    source: Path,
    destination: Path,
    extension: str,
    cancelled: Event,
    notices: list[Notice],
    encode: Callable[[BinaryIO], None],
) -> tuple[Path, int] | None:
    if cancelled.is_set():
        return None

    temporary = published = None
    try:
        with NamedTemporaryFile(dir=destination, prefix=".localconvert-", delete=False) as file:
            temporary = Path(file.name)
            encode(file)
            file.flush()
            size = os.fstat(file.fileno()).st_size
        published = _publish(temporary, destination, source, extension, cancelled)
        if published is None:
            return None
        if os.name == "nt":
            temporary = None  # Rename already removed the temporary name.
        return published, size
    except (OSError, ValueError) as error:
        raise ConversionError(Issue.WRITE) from error
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError as error:
                if published is None:
                    raise ConversionError(Issue.WRITE) from error
                notices.append(Notice.TEMPORARY_LEFT)


def _convert_pillow(
    image: Image.Image,
    header: bytes,
    source: Path,
    destination: Path,
    options: Options,
    cancelled: Event,
    notices: list[Notice],
) -> tuple[Path, int] | None:
    _check_image(image, header)
    _check_output_side(min(max(image.size), options.max_side or max(image.size)), options.format)
    if getattr(image, "is_animated", False):
        notices.append(Notice.FIRST_FRAME)
    if image.format == Format.TIFF:
        notices.append(Notice.TIFF_METADATA)
    if cancelled.is_set():
        return None
    prepared = _prepare(image, options, notices)
    try:
        # Bake orientation and alpha before removing decoder metadata.
        prepared.info.clear()
        if options.max_side is not None and max(prepared.size) > options.max_side:
            prepared.thumbnail((options.max_side, options.max_side), Image.Resampling.LANCZOS)

        def encode(file: BinaryIO) -> None:
            prepared.save(file, format=options.format.pillow_name, **options.encoder_options())

        return _write_output(
            source, destination, options.format.extension, cancelled, notices, encode
        )
    finally:
        if prepared is not image:
            prepared.close()


def _check_output_side(side: int, format_: Format) -> None:
    if format_ is Format.WEBP and side > WEBP_MAX_SIDE:
        raise ConversionError(Issue.WEBP_LIMIT)
    if format_ is Format.JPEG and side > JPEG_MAX_SIDE:
        raise ConversionError(Issue.JPEG_LIMIT)


def detected_image_format(image: Image.Image, header: bytes) -> Format:
    if image.format == "PPM" and header.startswith((b"P2", b"P5")):
        return Format.PGM
    return Format(image.format)


def _has_encoder(options: Options) -> bool:
    if options.format is Format.WEBP:
        return has_webp()
    if options.format is Format.TIFF and options.tiff_deflate:
        return has_tiff_deflate()
    return options.format in output_formats()


def convert_one(
    source: Path, destination: Path, options: Options, cancelled: Event
) -> Result | None:
    """Return a file-level result, or None if cancelled before publication."""
    if cancelled.is_set():
        return None
    original_format = original_bytes = None
    notices: list[Notice] = []
    try:
        with ExitStack() as stack:
            try:
                if not stat.S_ISREG(source.stat().st_mode):
                    raise ConversionError(Issue.NOT_FILE)
                file = stack.enter_context(
                    open(
                        source,
                        "rb",
                        buffering=0,
                        opener=lambda path, flags: os.open(
                            path, flags | getattr(os, "O_NONBLOCK", 0)
                        ),
                    )
                )
            except OSError as error:
                raise ConversionError(Issue.READ) from error

            opened = os.fstat(file.fileno())
            if not stat.S_ISREG(opened.st_mode):
                raise ConversionError(Issue.NOT_FILE)
            original_bytes = opened.st_size
            header = file.read(25)
            if not header:
                raise ConversionError(Issue.UNRECOGNIZED)
            file.seek(0)
            is_tiff = header[:4] in TIFF_MAGIC + BIGTIFF_MAGIC
            if is_tiff and original_bytes > MAX_TIFF_BYTES:
                raise ConversionError(Issue.TIFF_LIMIT)
            use_vips = is_tiff and original_bytes > MAX_INPUT_BYTES
            if original_bytes > MAX_INPUT_BYTES and not use_vips:
                raise ConversionError(Issue.LIMIT)
            if not _has_encoder(options):
                raise ConversionError(Issue.CODEC)

            if not use_vips:
                with warnings.catch_warnings():
                    warnings.simplefilter("error", Image.DecompressionBombWarning)
                    try:
                        image = Image.open(file, formats=INPUT_FORMATS)
                    except (Image.DecompressionBombError, Image.DecompressionBombWarning, OSError):
                        if not is_tiff:
                            raise
                        use_vips = True
                    else:
                        with image:
                            original_format = detected_image_format(image, header)
                            use_vips = is_tiff and (
                                max(image.size) > MAX_SIDE
                                or image.width * image.height > MAX_PIXELS
                            )
                            if not use_vips:
                                output = _convert_pillow(
                                    image, header, source, destination, options, cancelled, notices
                                )

            if use_vips:
                original_format = Format.TIFF
                try:
                    from .large_tiff import convert_tiff
                except (ImportError, OSError) as error:
                    raise ConversionError(Issue.CODEC) from error
                file.seek(0)
                output = convert_tiff(file, source, destination, options, cancelled, notices)
            if output is None:
                return None
            return Result(source, original_format, original_bytes, *output, tuple(notices))
    except ConversionError as error:
        issue = error.issue
    except (Image.DecompressionBombError, Image.DecompressionBombWarning, MemoryError):
        issue = Issue.LIMIT
    except UnidentifiedImageError:
        issue = Issue.UNRECOGNIZED
    except (OSError, SyntaxError, EOFError, ValueError, IndexError, OverflowError, TypeError):
        issue = Issue.INVALID
    return Result(source, original_format, original_bytes, notices=tuple(notices), issue=issue)


def convert_batch(
    sources: Iterable[Path], destination: Path, options: Options, cancelled: Event
) -> Iterator[Result]:
    for source in sources:
        result = convert_one(source, destination, options, cancelled)
        if result is None:
            return
        yield result
