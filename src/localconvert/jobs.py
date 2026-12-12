"""Background jobs connect the synchronous core to Qt's event loop."""

import logging
from pathlib import Path
from threading import Event

from PySide6.QtCore import QThread, Signal

from .conversion import Settings
from .core import discover
from .registry import SUFFIXES, Probe, convert_batch, probe

logger = logging.getLogger(__name__)


class ScanJob(QThread):
    collected = Signal(object, object, object)
    failed = Signal()

    def __init__(self, paths: list[Path]) -> None:
        super().__init__()
        self.paths = paths
        self.cancelled = Event()

    def run(self) -> None:
        errors: list[Path] = []
        try:
            files = list(discover(self.paths, errors.append, SUFFIXES))
            probes = {}
            for path in files:
                if self.cancelled.is_set():
                    return
                probes[path] = probe(path, self.cancelled)
            self.collected.emit(files, errors, probes)
        except Exception:
            logger.exception("File selection failed")
            self.failed.emit()


class ConversionJob(QThread):
    result = Signal(object)
    current = Signal(object)
    failed = Signal()

    def __init__(
        self,
        sources: tuple[Path, ...],
        destination: Path | None,
        options: Settings,
        probes: dict[Path, Probe],
    ) -> None:
        super().__init__()
        self.sources = sources
        self.destination = destination
        self.options = options
        self.probes = probes
        self.cancelled = Event()

    def run(self) -> None:
        try:
            for result in convert_batch(
                self.sources,
                self.destination,
                self.options,
                self.cancelled,
                self.probes,
                self.current.emit,
            ):
                self.result.emit(result)
        except Exception:
            logger.exception("Conversion job stopped unexpectedly")
            self.failed.emit()
