"""Optional FFmpeg/FFprobe adapter with a local-file-only protocol policy."""

import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryFile
from threading import Event
from time import monotonic
from typing import BinaryIO

from .conversion import MIB, Task
from .core import ConversionError, Issue, Notice, Result

DEMUXERS = "mov,matroska,webm,avi,asf,mpeg,mpegts,mp3,wav,flac,aac,ogg"
MEDIA_TIMEOUT = 900
MEDIA_BYTES = 4 * 1024 * MIB
LOG_BYTES = MIB
AUDIO = {
    "MP3": ("mp3", "libmp3lame"),
    "WAV": ("wav", "pcm_s16le"),
    "FLAC": ("flac", "flac"),
    "AAC": ("adts", "aac"),
    "M4A": ("ipod", "aac"),
    "OGG": ("ogg", "libvorbis"),
    "OPUS": ("opus", "libopus"),
}
VIDEO = {
    "MP4": ("mp4", "libx264", "aac"),
    "MKV": ("matroska", "libx264", "aac"),
    "MOV": ("mov", "libx264", "aac"),
    "AVI": ("avi", "mpeg4", "libmp3lame"),
    "WEBM": ("webm", "libvpx-vp9", "libopus"),
    "WMV": ("asf", "wmv2", "wmav2"),
    "MPEG": ("mpeg", "mpeg2video", "mp2"),
}
EXTENSIONS = {f".{name.lower()}": name for name in AUDIO | VIDEO} | {
    ".mpg": "MPEG",
    ".m4v": "MP4",
    ".oga": "OGG",
}


@dataclass(frozen=True, slots=True)
class Tools:
    ffmpeg: Path
    ffprobe: Path


@dataclass(frozen=True, slots=True)
class StreamInfo:
    kind: str
    audio: bool
    video: bool


def _require_local_drive(path: Path) -> None:
    if os.name == "nt":
        from ctypes import windll

        if str(path).startswith(("//", "\\\\")) or windll.kernel32.GetDriveTypeW(path.anchor) == 4:
            raise ConversionError(Issue.UNSAFE_CONTENT)


def _local(path: Path) -> Path:
    _require_local_drive(path.absolute())
    resolved = path.resolve(strict=True)
    _require_local_drive(resolved)
    return resolved


def find_tools() -> Tools | None:
    suffix = ".exe" if os.name == "nt" else ""
    configured = os.environ.get("LOCALCONVERT_FFMPEG_DIR")
    adjacent = Path(sys.executable).parent / "tools" / "ffmpeg" / "bin"
    roots = [Path(configured)] if configured else [adjacent]
    for root in roots:
        tools = Tools(root / f"ffmpeg{suffix}", root / f"ffprobe{suffix}")
        try:
            local = Tools(_local(tools.ffmpeg), _local(tools.ffprobe))
            if local.ffmpeg.is_file() and local.ffprobe.is_file():
                return local
        except (OSError, ConversionError):
            continue
    if not configured:
        ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
        if ffmpeg and ffprobe:
            try:
                return Tools(_local(Path(ffmpeg)), _local(Path(ffprobe)))
            except (OSError, ConversionError):
                return None
    return None


def _run(
    executable: Path,
    args: list[str],
    cancelled: Event,
    timeout: float,
    output: Path | None = None,
) -> bytes:
    if cancelled.is_set():
        return b""
    # Drop proxy, report, preload and application-specific environment variables.
    environment = {
        name: os.environ[name]
        for name in ("SystemRoot", "WINDIR", "TEMP", "TMP", "HOME")
        if name in os.environ
    }
    environment["PATH"] = os.defpath
    options = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
    with (
        TemporaryFile() as stdout,
        TemporaryFile() as stderr,
        subprocess.Popen(
            [str(executable), *args],
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            cwd=executable.parent,
            env=environment,
            shell=False,
            **options,
        ) as process,
    ):
        deadline = monotonic() + timeout
        try:
            while True:
                if cancelled.is_set():
                    return b""
                if monotonic() > deadline:
                    raise ConversionError(Issue.TIMEOUT)
                if (
                    max(os.fstat(stdout.fileno()).st_size, os.fstat(stderr.fileno()).st_size)
                    > LOG_BYTES
                ):
                    raise ConversionError(Issue.RESOURCE_LIMIT)
                if output is not None and output.stat().st_size > MEDIA_BYTES:
                    raise ConversionError(Issue.RESOURCE_LIMIT)
                status = process.poll()
                if status is not None:
                    if status != 0:
                        raise ConversionError(Issue.INVALID)
                    stdout.seek(0)
                    return stdout.read(LOG_BYTES)
                cancelled.wait(0.06)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


@lru_cache(maxsize=8)
def available_targets(tools: Tools) -> frozenset[str]:
    report = _run(tools.ffmpeg, ["-hide_banner", "-encoders"], Event(), 8).decode(
        "utf-8", "replace"
    )
    encoders = {match.group(1) for match in re.finditer(r"^ [VAS][A-Z.]{5}\s+(\S+)", report, re.M)}
    return frozenset(
        name for name, (_, *codecs) in (AUDIO | VIDEO).items() if set(codecs) <= encoders
    )


def inspect(path: Path, tools: Tools, cancelled: Event) -> StreamInfo:
    source = _local(path)
    if source.stat().st_size > MEDIA_BYTES:
        raise ConversionError(Issue.RESOURCE_LIMIT)
    raw = _run(
        tools.ffprobe,
        [
            "-v",
            "error",
            "-max_alloc",
            str(128 * MIB),
            "-protocol_whitelist",
            "file",
            "-format_whitelist",
            DEMUXERS,
            "-probesize",
            str(4 * MIB),
            "-analyzeduration",
            "3000000",
            "-max_streams",
            "32",
            "-show_entries",
            "format=format_name:stream=codec_type,codec_name:stream_disposition=attached_pic",
            "-of",
            "json",
            "-i",
            str(source),
        ],
        cancelled,
        12,
    )
    if cancelled.is_set():
        raise ConversionError(Issue.INVALID)
    data = json.loads(raw)
    streams = data.get("streams", [])
    audio = any(stream["codec_type"] == "audio" for stream in streams)
    video = any(
        stream["codec_type"] == "video" and not stream.get("disposition", {}).get("attached_pic")
        for stream in streams
    )
    if not audio and not video:
        raise ConversionError(Issue.MEDIA_STREAM)
    formats = set(data.get("format", {}).get("format_name", "").split(","))
    extension = source.suffix.lower()
    if "mov" in formats:
        kind = "M4A" if not video else "MOV" if extension == ".mov" else "MP4"
    elif "matroska" in formats:
        kind = "WEBM" if extension == ".webm" else "MKV"
    elif "ogg" in formats:
        kind = "OPUS" if any(stream.get("codec_name") == "opus" for stream in streams) else "OGG"
    elif formats & {"mpeg", "mpegts", "mpegvideo"}:
        kind = "MPEG"
    elif "asf" in formats:
        kind = "WMV"
    else:
        kind = next((name.upper() for name in formats if name.upper() in AUDIO | VIDEO), "")
    if not kind:
        raise ConversionError(Issue.UNRECOGNIZED)
    return StreamInfo(kind, audio, video)


def convert(task: Task) -> Result | None:
    tools = find_tools()
    if tools is None:
        raise ConversionError(Issue.MEDIA_REQUIRED)
    target = task.settings.target
    streams = inspect(task.source, tools, task.cancelled)
    if task.cancelled.is_set():
        return None
    if target not in available_targets(tools):
        raise ConversionError(Issue.CODEC)
    if (target in AUDIO and not streams.audio) or (target in VIDEO and not streams.video):
        raise ConversionError(Issue.MEDIA_STREAM)

    def encode(output: BinaryIO) -> None:
        common = [
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-xerror",
            "-y",
            "-max_alloc",
            str(128 * MIB),
            "-protocol_whitelist",
            "file",
            "-format_whitelist",
            DEMUXERS,
            "-max_streams",
            "32",
            "-max_pixels",
            "33177600",
            "-threads",
            "2",
            "-filter_threads",
            "2",
            "-i",
            str(_local(task.source)),
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
        ]
        if target in AUDIO:
            muxer, audio = AUDIO[target]
            codecs = ["-map", "0:a:0", "-vn", "-c:a", audio, "-ac", "2", "-ar", "48000"]
            if target not in ("WAV", "FLAC"):
                codecs += ["-b:a", f"{task.settings.media_bitrate}k"]
        else:
            muxer, video, audio = VIDEO[target]
            codecs = [
                "-map",
                "0:V:0",
                "-map",
                "0:a:0?",
                "-c:v",
                video,
                "-c:a",
                audio,
                "-threads",
                "2",
                "-vf",
                "pad=ceil(iw/2)*2:ceil(ih/2)*2",
                "-pix_fmt",
                "yuv420p",
                "-ac",
                "2",
                "-ar",
                "48000",
                "-b:v",
                "3M",
            ]
        path = _local(Path(output.name))
        _run(
            tools.ffmpeg,
            [*common, *codecs, "-f", muxer, str(path)],
            task.cancelled,
            MEDIA_TIMEOUT,
            path,
        )
        if not task.cancelled.is_set() and path.stat().st_size == 0:
            raise ConversionError(Issue.INVALID)

    return task.publish(f".{target.lower()}", [Notice.MEDIA_TRACKS], encode)
