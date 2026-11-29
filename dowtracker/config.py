"""Settings + API key storage in %APPDATA%\\HeritageCapital\\DowTracker.

The API key is encrypted with Windows DPAPI (CryptProtectData), so the saved
value can only be decrypted by the same Windows user on the same machine.
"""
from __future__ import annotations

import base64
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


# ---------------------------------------------------------------- DPAPI
class _Blob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _to_blob(data: bytes) -> _Blob:
    buf = ctypes.create_string_buffer(data, len(data))
    return _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def _from_blob(blob: _Blob) -> bytes:
    out = ctypes.string_at(blob.pbData, blob.cbData)
    ctypes.windll.kernel32.LocalFree(blob.pbData)
    return out


def protect(text: str) -> str:
    src = _to_blob(text.encode("utf-8"))
    dst = _Blob()
    if not ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(src), "DowTracker", None, None, None, 0x01, ctypes.byref(dst)
    ):
        raise OSError("Could not encrypt the API key.")
    return base64.b64encode(_from_blob(dst)).decode("ascii")


def unprotect(token: str) -> str:
    src = _to_blob(base64.b64decode(token))
    dst = _Blob()
    if not ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(src), None, None, None, None, 0x01, ctypes.byref(dst)
    ):
        raise OSError("Could not decrypt the API key.")
    return _from_blob(dst).decode("utf-8")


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

    # api key
    @property
    def api_key(self) -> str | None:
        enc = self._data.get("api_key_enc")
        if not enc:
            return None
        try:
            return unprotect(enc)
        except Exception:
            return None

    @api_key.setter
    def api_key(self, value: str) -> None:
        self.set("api_key_enc", protect(value.strip()))

    # save folder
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
