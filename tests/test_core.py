import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from typing import BinaryIO

import pytest
from PIL import Image, PngImagePlugin, TiffImagePlugin

from localconvert import core
from localconvert.core import (
    BASE_FORMATS,
    Format,
    Issue,
    Notice,
    Options,
    Result,
    Summary,
    convert_batch,
    convert_one,
    discover,
    has_tiff_deflate,
    has_webp,
)


def test_distribution_has_codecs() -> None:
    assert has_webp()
    assert has_tiff_deflate()


@pytest.mark.parametrize("format_", BASE_FORMATS)
def test_encode_detect_and_round_trip(tmp_path: Path, format_: Format) -> None:
    source = tmp_path / "amostra.dat"
    with Image.new("RGB", (40, 20), "navy") as image:
        image.save(source, format="PNG")
    original = source.read_bytes()
    encoded = convert_one(source, tmp_path, Options(format_), Event())
    assert encoded is not None and encoded.output is not None and encoded.issue is None
    assert encoded.original_format is Format.PNG
    assert encoded.original_bytes == len(original)
    assert encoded.output_bytes == encoded.output.stat().st_size
    assert encoded.output.suffix == format_.extension
    with Image.open(encoded.output) as image:
        assert image.format == format_.value
        assert image.size == (40, 20)
        image.load()

    returned = convert_one(encoded.output, tmp_path, Options(Format.PNG), Event())
    assert returned is not None and returned.original_format is format_
    assert returned.output is not None and returned.issue is None
    assert source.read_bytes() == original


def test_batch_handles_invalid_missing_and_valid_files(tmp_path: Path) -> None:
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not an image")
    unsupported = tmp_path / "unsupported.pcx"
    valid = tmp_path / "orig.png"
    missing = tmp_path / "missing.png"
    with Image.new("RGB", (30, 10)) as image:
        image.save(unsupported)
        image.save(valid)
    files = [broken, unsupported, missing, valid]
    results = list(convert_batch(files, tmp_path, Options(Format.JPEG), Event()))
    assert [result.issue for result in results] == [
        Issue.UNRECOGNIZED,
        Issue.UNRECOGNIZED,
        Issue.READ,
        None,
    ]
    summary = Summary.from_results(results)
    assert summary.converted == 1 and summary.failed == 3
    assert summary.original_bytes == valid.stat().st_size
    assert summary.output_bytes == (tmp_path / "orig.jpg").stat().st_size


def test_detected_but_truncated_image_fails_without_output(tmp_path: Path) -> None:
    source = tmp_path / "truncated.bmp"
    with Image.new("RGB", (60, 30)) as image:
        image.save(source)
    source.write_bytes(source.read_bytes()[:100])
    result = convert_one(source, tmp_path, Options(Format.PNG), Event())
    assert result == Result(source, Format.BMP, 100, issue=Issue.INVALID)
    assert list(tmp_path.iterdir()) == [source]


def test_collisions_and_same_folder_keep_existing_files(tmp_path: Path) -> None:
    source = tmp_path / "original.png"
    occupied = tmp_path / "original (2).png"
    occupied.write_bytes(b"existing bytes")
    with Image.new("RGB", (20, 10)) as image:
        image.save(source)
    original = source.read_bytes()

    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(convert_one, source, tmp_path, Options(Format.PNG), Event())
        b = pool.submit(convert_one, source, tmp_path, Options(Format.PNG), Event())
        results = [a.result(), b.result()]
    assert all(result and result.issue is None for result in results)
    assert {result.output.name for result in results} == {"original (3).png", "original (4).png"}
    assert source.read_bytes() == original
    assert occupied.read_bytes() == b"existing bytes"
    assert not list(tmp_path.glob(".localconvert-*"))


def test_destination_error(tmp_path: Path) -> None:
    source = tmp_path / "original.png"
    with Image.new("RGB", (20, 10)) as image:
        image.save(source)
    result = convert_one(source, tmp_path / "missing", Options(Format.JPEG), Event())
    assert result and result.issue is Issue.WRITE
    assert set(tmp_path.iterdir()) == {source}


def test_cancel_during_encode_preserves_committed_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = [tmp_path / f"{index}.png" for index in range(3)]
    with Image.new("RGB", (22, 10)) as image:
        for file in files:
            image.save(file)
    event = Event()
    batch = convert_batch(files, tmp_path, Options(Format.JPEG), event)
    done = next(batch)
    assert done.output == tmp_path / "0.jpg"
    save = Image.Image.save

    def cancel_after_write(image: Image.Image, *args: object, **kwargs: object) -> None:
        save(image, *args, **kwargs)
        event.set()

    monkeypatch.setattr(Image.Image, "save", cancel_after_write)
    assert list(batch) == []
    assert done.output.is_file()
    assert set(tmp_path.iterdir()) == {*files, done.output}


def test_resize_orient_and_strip_exif(tmp_path: Path) -> None:
    source = tmp_path / "rotated.jpg"
    exif = Image.Exif()
    exif[274] = 6
    exif[305] = "Synthetic scanner"
    with Image.new("RGB", (40, 20)) as image:
        image.save(source, exif=exif)
    result = convert_one(source, tmp_path, Options(Format.PNG, max_side=12), Event())
    assert result and result.output
    with Image.open(result.output) as image:
        assert image.size == (6, 12)
        assert len(image.getexif()) == 0


def test_resize_never_upscales(tmp_path: Path) -> None:
    source = tmp_path / "small.bmp"
    with Image.new("RGB", (4, 6)) as image:
        image.save(source)
    result = convert_one(source, tmp_path, Options(Format.PNG, max_side=100), Event())
    assert result and result.output
    with Image.open(result.output) as image:
        assert image.size == (4, 6)


@pytest.mark.parametrize("format_", [Format.JPEG, Format.BMP])
def test_flatten_transparency_on_white(tmp_path: Path, format_: Format) -> None:
    source = tmp_path / "alpha.png"
    with Image.new("RGBA", (16, 16), (10, 20, 30, 0)) as image:
        image.save(source)
    result = convert_one(source, tmp_path, Options(format_), Event())
    assert result and result.output
    assert result.notices == (Notice.WHITE_BACKGROUND,)
    with Image.open(result.output) as image:
        assert image.getpixel((0, 0)) == (255, 255, 255)


def test_png_and_lossless_webp_keep_palette_transparency(tmp_path: Path) -> None:
    source = tmp_path / "palette.png"
    with Image.new("P", (24, 20)) as image:
        image.putpalette([66, 111, 222] + [0] * 765)
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("Comment", "Synthetic metadata")
        image.save(source, transparency=0, pnginfo=metadata)
    for options in (Options(Format.PNG), Options(Format.WEBP, webp_lossless=True)):
        result = convert_one(source, tmp_path, options, Event())
        assert result and result.output
        with Image.open(result.output) as image:
            assert image.convert("RGBA").getpixel((0, 0)) == (66, 111, 222, 0)
            assert "Comment" not in image.info


def test_tiff_only_first_page_and_no_source_tags(tmp_path: Path) -> None:
    source = tmp_path / "atlas.tiff"
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    tags[33550] = (1.0, 1.0, 0.0)
    tags[33922] = (0.0, 0.0, 0.0, 100.0, 100.0, 0.0)
    tags[282] = tags[283] = 300.0
    tags[296] = 2
    with Image.new("RGB", (10, 10), "red") as first, Image.new("RGB", (10, 10), "blue") as second:
        first.save(source, save_all=True, append_images=[second], tiffinfo=tags)
    result = convert_one(source, tmp_path, Options(Format.TIFF), Event())
    assert result and result.output
    assert set(result.notices) == {Notice.FIRST_FRAME, Notice.TIFF_METADATA}
    with Image.open(result.output) as image:
        assert image.n_frames == 1
        assert image.getpixel((0, 0)) == (255, 0, 0)
        assert {33550, 33922, 282, 283, 296}.isdisjoint(image.tag_v2)


@pytest.mark.parametrize("extension", ["png", "tiff"])
def test_reject_high_bit_depth(tmp_path: Path, extension: str) -> None:
    source = tmp_path / f"high.{extension}"
    with Image.new("I;16", (10, 10), 1024) as image:
        image.save(source)
    result = convert_one(source, tmp_path, Options(Format.PNG), Event())
    assert result and result.issue is Issue.PIXEL_MODE


@pytest.mark.parametrize("limit", ["app_pixels", "pillow", "file", "webp_side"])
def test_limits_reject_before_committing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, limit: str
) -> None:
    source = tmp_path / "image.png"
    with Image.new("RGB", (12, 12)) as image:
        image.save(source)
    if limit == "app_pixels":
        monkeypatch.setattr(core, "MAX_PIXELS", 100)
    elif limit == "pillow":
        monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    elif limit == "file":
        monkeypatch.setattr(core, "MAX_INPUT_BYTES", 10)
    else:
        monkeypatch.setattr(core, "WEBP_MAX_SIDE", 10)
    result = convert_one(source, tmp_path, Options(Format.WEBP), Event())
    assert result and result.issue is (Issue.WEBP_LIMIT if limit == "webp_side" else Issue.LIMIT)
    assert set(tmp_path.iterdir()) == {source}


def test_scan_folder_is_shallow_and_explicit_files_ignore_extension(tmp_path: Path) -> None:
    nested = tmp_path / "nested"
    nested.mkdir()
    first = tmp_path / "Å.PNG"
    second = tmp_path / "a.jpeg"
    explicit = tmp_path / "explicit.dat"
    for file in (first, second, explicit, nested / "nested.png"):
        file.touch()
    errors: list[Path] = []
    assert list(discover([tmp_path, explicit], errors.append)) == [second, first, explicit]
    assert errors == []


@pytest.mark.skipif(os.name == "nt", reason="Creating symlinks may require Windows privileges.")
def test_existing_dangling_symlink_is_never_followed(tmp_path: Path) -> None:
    source = tmp_path / "image.png"
    with Image.new("RGB", (20, 10)) as image:
        image.save(source)
    missing_target = tmp_path / "missing.jpg"
    collision = tmp_path / "image.jpg"
    collision.symlink_to(missing_target)
    result = convert_one(source, tmp_path, Options(Format.JPEG), Event())
    assert result and result.output == tmp_path / "image (2).jpg"
    assert collision.is_symlink()
    assert not missing_target.exists()


@pytest.mark.parametrize("format_", [Format.PNG, Format.WEBP])
def test_animated_input_uses_first_frame(tmp_path: Path, format_: Format) -> None:
    source = tmp_path / f"animated{format_.extension}"
    encoder = {"lossless": True} if format_ is Format.WEBP else {}
    with Image.new("RGB", (10, 10), "red") as first, Image.new("RGB", (10, 10), "blue") as second:
        first.save(source, save_all=True, append_images=[second], duration=100, **encoder)
    result = convert_one(source, tmp_path, Options(Format.PNG), Event())
    assert result and result.output
    assert result.notices == (Notice.FIRST_FRAME,)
    with Image.open(result.output) as image:
        assert image.n_frames == 1
        assert image.getpixel((0, 0)) == (255, 0, 0)


def test_partial_encoder_failure_removes_temporary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "original.png"
    with Image.new("RGB", (12, 10)) as image:
        image.save(source)
    original = source.read_bytes()

    def partial_save(_image: Image.Image, stream: BinaryIO, **_kwargs: object) -> None:
        stream.write(b"partial output")
        raise OSError("simulated encoder write failure")

    monkeypatch.setattr(Image.Image, "save", partial_save)
    result = convert_one(source, tmp_path, Options(Format.JPEG), Event())
    assert result and result.issue is Issue.WRITE
    assert set(tmp_path.iterdir()) == {source}
    assert source.read_bytes() == original
