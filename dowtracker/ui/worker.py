"""Run a function on a background thread so the window never freezes."""
from __future__ import annotations

from PyQt5.QtCore import QThread, pyqtSignal


class Worker(QThread):
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(object)

    def __init__(self, fn, *args, parent=None, **kwargs):
        super().__init__(parent)
        self._fn, self._args, self._kwargs = fn, args, kwargs

    def run(self) -> None:
        try:
            result = self._fn(*self._args, **self._kwargs)
        except Exception as e:  # reported to the UI thread
            self.failed.emit(e)
        else:
            self.succeeded.emit(result)
