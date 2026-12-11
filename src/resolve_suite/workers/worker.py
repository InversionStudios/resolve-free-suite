"""QThread-based jobs with cooperative cancellation and streamed logs."""

from __future__ import annotations

import threading
import traceback
from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QThread, pyqtSignal

from resolve_suite.core.ffmpeg import CancelledError, run_command


class JobContext:
    """The handle passed to a job function: logging, progress, cancellation."""

    def __init__(self, job: Job) -> None:
        self._job = job

    def log(self, message: str) -> None:
        self._job.log.emit(str(message))

    def progress(self, percent: int, message: str = "") -> None:
        value = max(0, min(100, int(percent)))
        self._job.progress.emit(value, str(message))

    def check_cancelled(self) -> None:
        if self._job.cancel_event.is_set():
            raise CancelledError()

    @property
    def cancel_event(self) -> threading.Event:
        return self._job.cancel_event

    def run_command(self, command, **kwargs):
        kwargs.setdefault("log", self.log)
        kwargs.setdefault("cancel", self.cancel_event)
        return run_command(command, **kwargs)


class Job(QThread):
    """Runs ``fn(ctx)`` off the UI thread and reports back via signals."""

    log = pyqtSignal(str)
    progress = pyqtSignal(int, str)
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(self, fn: Callable[[JobContext], Any], parent=None) -> None:
        super().__init__(parent)
        self._fn = fn
        self._cancel = threading.Event()

    @property
    def cancel_event(self) -> threading.Event:
        return self._cancel

    def cancel(self) -> None:
        self._cancel.set()

    def run(self) -> None:
        ctx = JobContext(self)
        try:
            result = self._fn(ctx)
        except CancelledError:
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI
            detail = traceback.format_exc()
            self.failed.emit(f"{exc}\n\n{detail}")
        else:
            if self._cancel.is_set():
                self.cancelled.emit()
            else:
                self.succeeded.emit(result)
