"""Background jobs connect the synchronous core to Qt's event loop."""

import logging
from pathlib import Path
from threading import Event

from PySide6.QtCore import QThread, Signal

from .core import Options, convert_batch, discover

logger = logging.getLogger(__name__)


class ScanJob(QThread):
    collected = Signal(object, object)
    failed = Signal()

    def __init__(self, paths: list[Path]) -> None:
        super().__init__()
        self.paths = paths

    def run(self) -> None:
        errors: list[Path] = []
        try:
            files = list(discover(self.paths, errors.append))
            self.collected.emit(files, errors)
        except Exception:
            logger.exception("File selection failed")
            self.failed.emit()


class ConversionJob(QThread):
    result = Signal(object)
    failed = Signal()

    def __init__(self, sources: tuple[Path, ...], destination: Path, options: Options) -> None:
        super().__init__()
        self.sources = sources
        self.destination = destination
        self.options = options
        self.cancelled = Event()

    def run(self) -> None:
        try:
            for result in convert_batch(
                self.sources, self.destination, self.options, self.cancelled
            ):
                self.result.emit(result)
        except Exception:
            logger.exception("Conversion job stopped unexpectedly")
            self.failed.emit()
