"""Settings in %APPDATA%\\HeritageCapital\\DowTracker.

Nothing secret is stored here: the FastTrack sign-in is kept by the FastTrack
CLI itself (in the Windows credential store).
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes
import json
import os
import sys
from typing import Any

DEFAULT_DIVISOR = 0.16824816528350  # effective 2026-06-29 (GOOGL in, VZ out)
DEFAULT_DIVISOR_DATE = "2026-06-29"


# ---------------------------------------------------------------- paths
def app_data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "HeritageCapital", "DowTracker")
    os.makedirs(path, exist_ok=True)
    return path


def settings_path() -> str:
    return os.path.join(app_data_dir(), "settings.json")


def cache_path() -> str:
    return os.path.join(app_data_dir(), "cache.json")


def desktop_path() -> str:
    """Real Desktop (follows OneDrive redirection). Falls back to home."""
    try:
        buf = ctypes.create_unicode_buffer(ctypes.wintypes.MAX_PATH)
        ctypes.windll.shell32.SHGetFolderPathW(None, 0x0000, None, 0, buf)
        if buf.value and os.path.isdir(buf.value):
            return os.path.normpath(buf.value)
    except Exception:
        pass
    return os.path.expanduser("~")


def resource_path(*parts: str) -> str:
    """Path to bundled files (works in dev and in a PyInstaller exe)."""
    base = getattr(sys, "_MEIPASS", os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir)))
    return os.path.join(base, *parts)


# ---------------------------------------------------------------- settings
def _read_json(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json(path: str, data: dict) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


class Settings:
    def __init__(self) -> None:
        self._data: dict[str, Any] = _read_json(settings_path())

    def save(self) -> None:
        _write_json(settings_path(), self._data)

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self._data[key] = value
        self.save()

    # FastTrack saved export ("setup") this app runs
    @property
    def setup_id(self) -> str | None:
        return self._data.get("setup_id")

    @setup_id.setter
    def setup_id(self, value: str) -> None:
        self.set("setup_id", value)

    # folder the Save dialog opens in (the last one used)
    @property
    def save_folder(self) -> str:
        return self._data.get("save_folder") or desktop_path()

    @save_folder.setter
    def save_folder(self, value: str) -> None:
        self.set("save_folder", os.path.normpath(value))

    # divisor (entered by hand in Settings; changes once or twice a year)
    @property
    def divisor(self) -> float:
        try:
            v = float(self._data.get("divisor") or DEFAULT_DIVISOR)
        except (TypeError, ValueError):
            v = DEFAULT_DIVISOR
        return v if v > 0 else DEFAULT_DIVISOR

    @divisor.setter
    def divisor(self, value: float) -> None:
        import datetime as dt

        self._data["divisor"] = float(value)
        self._data["divisor_updated"] = dt.date.today().isoformat()
        self.save()

    @property
    def divisor_updated(self) -> str:
        return self._data.get("divisor_updated") or DEFAULT_DIVISOR_DATE


def load_cache() -> dict:
    return _read_json(cache_path())


def save_cache(data: dict) -> None:
    _write_json(cache_path(), data)
