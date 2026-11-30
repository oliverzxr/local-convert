"""Small fixtures exercise the real libvips path in both CI platforms."""

from hashlib import sha256
from pathlib import Path
from threading import Event

import pytest
import pyvips
from PIL import Image, TiffImagePlugin

from localconvert import core, large_tiff
from localconvert.core import BASE_FORMATS, Format, Issue, Notice, Options, convert_one


@pytest.fixture(autouse=True)
def exercise_large_route_with_small_fixtures(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(core, "MAX_PIXELS", 0)


def make_tiff(
    path: Path, *, tiled: bool = False, orientation: int = 1, bigtiff: bool = True
) -> None:
    with Image.new("RGB", (40, 20), (38, 84, 118)) as raster:
        raster.putpixel((0, 19), (0, 255, 0))
        pixels = raster.tobytes()
    image = pyvips.Image.new_from_memory(pixels, 40, 20, 3, "uchar").copy(
        interpretation="srgb", xres=12, yres=12
    )
    image.set_type(pyvips.GValue.gint_type, "orientation", orientation)
    image.tiffsave(path, bigtiff=bigtiff, tile=tiled, tile_width=32, tile_height=16)


@pytest.mark.parametrize("format_", BASE_FORMATS)
def test_bigtiff_to_all_formats_keeps_the_source(tmp_path: Path, format_: Format) -> None:
    source = tmp_path / "síntese [mapa].dat"
    make_tiff(source, tiled=True)
    original = sha256(source.read_bytes()).digest()
    result = convert_one(source, tmp_path, Options(format_), Event())

    assert result and result.issue is None and result.output is not None
    assert result.original_format is Format.TIFF
    assert result.output_bytes == result.output.stat().st_size
    assert Notice.TIFF_METADATA in result.notices
    with Image.open(result.output) as image:
        image.load()
        assert image.format == format_.value
        assert image.size == (40, 20)
    assert sha256(source.read_bytes()).digest() == original
    assert not list(tmp_path.glob(".localconvert-*"))


@pytest.mark.parametrize("routing", ["bytes", "pixels", "pillow_warning", "pillow_error"])
def test_classic_large_tiff_uses_vips(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, routing: str
) -> None:
    monkeypatch.setattr(core, "MAX_PIXELS", 60_000_000)
    source = tmp_path / "classic.tiff"
    make_tiff(source, bigtiff=False)
    if routing == "bytes":
        monkeypatch.setattr(core, "MAX_INPUT_BYTES", 16)
    elif routing == "pixels":
        monkeypatch.setattr(core, "MAX_PIXELS", 100)
    else:
        limit = 500 if routing == "pillow_warning" else 100
        monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", limit)
    result = convert_one(source, tmp_path, Options(Format.PNG, max_side=8), Event())
    assert result and result.output and result.issue is None
    with Image.open(result.output) as image:
        assert image.size == (8, 4)


@pytest.mark.parametrize(
    ("format_", "constant", "limit", "issue"),
    [
        (Format.JPEG, "JPEG_MAX_SIDE", 30, Issue.JPEG_LIMIT),
        (Format.WEBP, "WEBP_MAX_SIDE", 30, Issue.WEBP_LIMIT),
        (Format.BMP, None, 400, Issue.RASTER_OUTPUT_LIMIT),
        (Format.WEBP, None, 400, Issue.RASTER_OUTPUT_LIMIT),
    ],
)
def test_codec_limits_and_resize(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    format_: Format,
    constant: str | None,
    limit: int,
    issue: Issue,
) -> None:
    source = tmp_path / "map.tiff"
    make_tiff(source)
    if constant:
        monkeypatch.setattr(core, constant, limit)
    else:
        monkeypatch.setattr(large_tiff, "MEMORY_OUTPUT_PIXELS", limit)
    result = convert_one(source, tmp_path, Options(format_), Event())
    assert result and result.issue is issue
    assert set(tmp_path.iterdir()) == {source}
    resized = convert_one(source, tmp_path, Options(format_, max_side=20), Event())
    assert resized and resized.output
    with Image.open(resized.output) as image:
        assert image.size == (20, 10)


@pytest.mark.parametrize("orientation", [2, 6])
def test_tiled_orientation_keeps_correct_pixels(tmp_path: Path, orientation: int) -> None:
    source = tmp_path / "rotated.tiff"
    make_tiff(source, tiled=True, orientation=orientation)
    result = convert_one(source, tmp_path, Options(Format.PNG), Event())
    assert result and result.output
    with Image.open(result.output) as image:
        if orientation == 6:
            assert image.size == (20, 40)
            assert image.getpixel((0, 0)) == (0, 255, 0)
        else:
            assert image.size == (40, 20)
            assert image.getpixel((39, 19)) == (0, 255, 0)
        assert image.getexif().get(274) is None


def test_stripped_orientation_can_be_rotated_after_bounded_resize(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "rotated.tiff"
    make_tiff(source, orientation=6)
    monkeypatch.setattr(large_tiff, "MEMORY_OUTPUT_PIXELS", 100)
    refused = convert_one(source, tmp_path, Options(Format.PNG), Event())
    assert refused and refused.issue is Issue.TIFF_LAYOUT
    result = convert_one(source, tmp_path, Options(Format.PNG, max_side=10), Event())
    assert result and result.output
    with Image.open(result.output) as image:
        assert image.size == (5, 10)


@pytest.mark.parametrize("bound", ["bytes", "pixels", "tile"])
def test_large_path_retains_limits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bound: str
) -> None:
    source = tmp_path / "map.tiff"
    make_tiff(source, tiled=True)
    if bound == "bytes":
        monkeypatch.setattr(core, "MAX_TIFF_BYTES", 10)
    elif bound == "pixels":
        monkeypatch.setattr(large_tiff, "MAX_TIFF_PIXELS", 100)
    else:
        monkeypatch.setattr(large_tiff, "MAX_TILE_BYTES", 10)
    result = convert_one(source, tmp_path, Options(Format.PNG), Event())
    assert result and result.issue is (Issue.TIFF_LAYOUT if bound == "tile" else Issue.TIFF_LIMIT)
    assert set(tmp_path.iterdir()) == {source}


def test_native_bigtiff_metadata_pages_and_alpha(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "atlas.tiff"
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    tags[33550] = (1.0, 1.0, 0.0)
    tags[270] = "Synthetic archive"
    with (
        Image.new("RGBA", (16, 16), (10, 30, 90, 0)) as first,
        Image.new("RGBA", (16, 16), (0, 0, 255, 255)) as second,
    ):
        first.save(source, save_all=True, append_images=[second], tiffinfo=tags, big_tiff=True)
    monkeypatch.setattr(large_tiff, "BIGTIFF_OUTPUT_BYTES", 1)
    result = convert_one(source, tmp_path, Options(Format.TIFF), Event())
    assert result and result.output and result.output != source
    assert set(result.notices) == {Notice.FIRST_FRAME, Notice.TIFF_METADATA}
    with result.output.open("rb") as stream:
        assert stream.read(4) in core.BIGTIFF_MAGIC
    with Image.open(result.output) as image:
        assert image.n_frames == 1
        assert image.getpixel((0, 0)) == (10, 30, 90, 0)
        assert {270, 33550}.isdisjoint(image.tag_v2)

    derivative = convert_one(source, tmp_path, Options(Format.BMP), Event())
    assert derivative and derivative.output
    assert Notice.WHITE_BACKGROUND in derivative.notices
    with Image.open(derivative.output) as image:
        assert image.getpixel((0, 0)) == (255, 255, 255)


def test_native_cancel_during_evaluation_removes_partial_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "cancel.tiff"
    pyvips.Image.black(512, 512, bands=3).copy(interpretation="srgb").tiffsave(source, bigtiff=True)
    original = source.read_bytes()
    event = Event()
    connect = large_tiff._cancel_during_evaluation

    def trigger_cancel(image: pyvips.Image, cancelled: Event) -> None:
        image.signal_connect("eval", lambda *_: cancelled.set())
        connect(image, cancelled)

    monkeypatch.setattr(large_tiff, "_cancel_during_evaluation", trigger_cancel)
    result = convert_one(source, tmp_path, Options(Format.PNG), event)
    assert event.is_set()
    assert result is None
    assert set(tmp_path.iterdir()) == {source}
    assert source.read_bytes() == original


def test_ordinary_bigtiff_still_uses_pillow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "small.tiff"
    make_tiff(source)
    monkeypatch.setattr(core, "MAX_PIXELS", 60_000_000)
    monkeypatch.setattr(large_tiff, "MEMORY_OUTPUT_PIXELS", 1)
    result = convert_one(source, tmp_path, Options(Format.BMP), Event())
    assert result and result.output and result.issue is None
