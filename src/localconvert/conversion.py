"""Shared conversion options, input bounds and atomic publication."""

import os
import stat
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from threading import Event
from typing import BinaryIO
from zipfile import ZipFile

from .core import ConversionError, Format, Issue, Notice, Options, Result, _write_output

MIB = 1024**2
MAX_PAGES = 500


@dataclass(frozen=True, slots=True)
class Settings:
    target: str
    raster: Options = field(default_factory=lambda: Options(Format.JPEG))
    dpi: int = 150
    pages: str = ""
    merge_images: bool = False
    media_bitrate: int = 192

    def __post_init__(self) -> None:
        if not 36 <= self.dpi <= 600 or not 64 <= self.media_bitrate <= 320:
            raise ValueError("Conversion settings out of range.")
        if self.target in Format and self.raster.format.value != self.target:
            object.__setattr__(self, "raster", replace(self.raster, format=Format(self.target)))


@dataclass(frozen=True, slots=True)
class Task:
    source: Path
    kind: str
    size: int
    destination: Path
    settings: Settings
    cancelled: Event

    def publish(
        self, extension: str, notices: list[Notice], encode: Callable[[BinaryIO], None]
    ) -> Result | None:
        output = _write_output(
            self.source, self.destination, extension, self.cancelled, notices, encode
        )
        if output is None:
            return None
        return Result(self.source, self.kind, self.size, *output, tuple(notices))


@contextmanager
def read_regular(path: Path, limit: int | None = None) -> Iterator[BinaryIO]:
    if not stat.S_ISREG(path.stat().st_mode):
        raise ConversionError(Issue.NOT_FILE)
    with open(
        path,
        "rb",
        buffering=0,
        opener=lambda name, flags: os.open(name, flags | getattr(os, "O_NONBLOCK", 0)),
    ) as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode):
            raise ConversionError(Issue.NOT_FILE)
        if limit is not None and opened.st_size > limit:
            raise ConversionError(Issue.RESOURCE_LIMIT)
        yield stream


def check_archive(archive: ZipFile) -> None:
    entries = archive.infolist()
    if not entries or len(entries) > 4096 or sum(entry.file_size for entry in entries) > 96 * MIB:
        raise ConversionError(Issue.RESOURCE_LIMIT)
    if len({entry.filename for entry in entries}) != len(entries):
        raise ConversionError(Issue.INVALID)
    if any(entry.flag_bits & 1 for entry in entries):
        raise ConversionError(Issue.PASSWORD)
    if any(entry.file_size > 24 * MIB for entry in entries):
        raise ConversionError(Issue.RESOURCE_LIMIT)
