"""Real optional FFmpeg coverage with short synthetic sources."""

import subprocess
import wave
from pathlib import Path
from threading import Event

import pytest

from localconvert import media
from localconvert.conversion import Settings
from localconvert.core import Issue
from localconvert.registry import convert_batch, probe

TOOLS = media.find_tools()
pytestmark = pytest.mark.skipif(TOOLS is None, reason="FFmpeg and FFprobe are optional")


def convert(path: Path, target: str):
    return next(convert_batch((path,), path.parent, Settings(target), Event()))


@pytest.fixture
def wav(tmp_path: Path) -> Path:
    path = tmp_path / "som sintético.wav"
    with wave.open(str(path), "wb") as source:
        source.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        source.writeframes(b"\x01\x00" * 8000)
    return path


@pytest.fixture
def video(tmp_path: Path) -> Path:
    path = tmp_path / "vídeo sintético.mp4"
    subprocess.run(
        [
            str(TOOLS.ffmpeg),
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=64x48:r=10:d=1.0",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            "-c:v",
            "mpeg4",
            "-c:a",
            "aac",
            "-shortest",
            str(path),
        ],
        check=True,
        capture_output=True,
    )
    return path


@pytest.mark.parametrize("target", list(media.AUDIO))
def test_audio_encodes_and_probes(wav: Path, target: str) -> None:
    before = wav.read_bytes()
    result = convert(wav, target)
    assert result.output and result.issue is None, result
    found = probe(result.output, Event())
    assert found.kind == target and found.streams.audio and not found.streams.video, found
    assert wav.read_bytes() == before


@pytest.mark.parametrize("target", list(media.VIDEO))
def test_video_encodes_and_probes(video: Path, target: str) -> None:
    result = convert(video, target)
    assert result.output and result.issue is None, result
    found = probe(result.output, Event())
    assert found.kind == target and found.streams.video, found


def test_extract_audio_from_video_and_refuse_playlists(video: Path, tmp_path: Path) -> None:
    result = convert(video, "MP3")
    assert result.output
    assert not probe(result.output, Event()).streams.video
    bogus = tmp_path / "playlist.mp4"
    bogus.write_text("#EXTM3U\n#EXTINF:1,\nhttps://example.invalid/a.mpeg\n", encoding="utf-8")
    assert convert(bogus, "MP3").issue is Issue.INVALID


def test_subprocess_timeout_and_output_cleanup(wav: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(media, "MEDIA_TIMEOUT", 0)
    result = convert(wav, "MP3")
    assert result.issue is Issue.TIMEOUT
    assert set(wav.parent.iterdir()) == {wav}
