"""Paths to the LocalConvert identity assets."""

from pathlib import Path


def asset_path(name: str) -> Path:
    """Return an identity asset from the installed or bundled application."""
    return Path(__file__).parent / "assets" / name
