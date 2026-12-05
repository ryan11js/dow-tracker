"""Wrapper around the FastTrack CLI (https://support.fasttrack.net/docs/cli/getting-started).

The CLI is included with a regular FastTrack account (no paid API plan). Every
call uses --json: stdout is one JSON object, {"ok": true, ...} or
{"ok": false, "error": {"code", "message", "hint"}}. Exit codes: 0 ok, 2 bad
input, 3 not signed in, 4 not found, 5 over allowance, 6 server error.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request

CLI_DOWNLOAD_URL = "https://cdn.fasttrack.net/download/FastTrackCLI-latest-x64.msi"
CLI_SIGNER = "Investors FastTrack"

# FastTrack's own Dow 30 family follows index changes automatically.
DOW_FAMILY = "system:Index-Dow Jones Industrials"
SETUP_NAME = "DowTracker - Dow high and low, last 5 trading days"
SETUP = {
    "schema": "fasttrack.export-job",
    "version": 1,
    "kind": "prices",
    "name": SETUP_NAME,
    "source": {"mode": "family", "ref": DOW_FAMILY, "label": "Index-Dow Jones Industrials"},
    "dataPoints": ["high", "low"],
    "dates": {"mode": "5d"},
    "format": "standard",
    "sendEmail": False,
}

EXIT_NOT_SIGNED_IN = 3
EXIT_NOT_FOUND = 4
EXIT_OVER_ALLOWANCE = 5

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # no console flash from the .exe


class FastTrackError(Exception):
    """An error with a message that is safe to show to the user."""


class NotInstalled(FastTrackError):
    pass


class NotSignedIn(FastTrackError):
    pass


class SetupNotFound(FastTrackError):
    pass


# ---------------------------------------------------------------- finding the CLI
def find_cli() -> str | None:
    local = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "FastTrack", "fasttrack.exe")
    if os.path.isfile(local):
        return local
    return shutil.which("fasttrack")


def _cli() -> str:
    exe = find_cli()
    if not exe:
        raise NotInstalled("FastTrack isn't installed on this computer yet.")
    return exe


def _call(args: list[str], timeout: float = 120, stdin_text: str | None = None) -> dict:
    """Run `fasttrack <args> --json` and return the parsed JSON on success."""
    try:
        p = subprocess.run(
            [_cli(), *args, "--json"],
            input=stdin_text,
            stdin=None if stdin_text is not None else subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=_NO_WINDOW,
        )
    except subprocess.TimeoutExpired as e:
        raise FastTrackError("FastTrack took too long to answer. Try again in a few minutes.") from e
    except OSError as e:
        raise FastTrackError(f"Couldn't start FastTrack: {e}") from e

    body = _parse(p.stdout)
    if p.returncode == 0 and body.get("ok"):
        return body

    err = body.get("error") or {}
    msg = (err.get("message") or p.stderr.strip() or "FastTrack reported a problem.").strip()
    if p.returncode == EXIT_NOT_SIGNED_IN or err.get("code") in ("not_signed_in", "unauthenticated"):
        raise NotSignedIn("FastTrack needs you to sign in.")
    if p.returncode == EXIT_NOT_FOUND:
        raise SetupNotFound(msg)
    if p.returncode == EXIT_OVER_ALLOWANCE:
        raise FastTrackError("The FastTrack download allowance for this month is used up.\n\n" + msg)
    hint = err.get("hint")
    raise FastTrackError(msg + (f"\n\n{hint}" if hint else ""))


def _parse(stdout: str) -> dict:
    text = (stdout or "").strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
    except ValueError:
        # be tolerant of a stray log line before the JSON object
        start = text.rfind("\n{")
        try:
            data = json.loads(text[start + 1:]) if start >= 0 else {}
        except ValueError:
            return {}
    return data if isinstance(data, dict) else {}


# ---------------------------------------------------------------- account
def signed_in_account() -> str | None:
    """The signed-in account (email), or None if not signed in."""
    try:
        body = _call(["auth", "status"], timeout=60)
    except NotSignedIn:
        return None
    return body.get("account") if body.get("signedIn") else None


def logout() -> None:
    try:
        _call(["logout"], timeout=60)
    except NotSignedIn:
        pass


class Login:
    """`fasttrack login --no-browser`: prints a sign-in link, then waits until
    the user approves it in the browser. Use from a background thread."""

    def __init__(self) -> None:
        self._proc: subprocess.Popen | None = None

    def start(self) -> tuple[str, str | None]:
        """Start the sign-in and return (link, confirmation code)."""
        self._proc = subprocess.Popen(
            [_cli(), "login", "--no-browser"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_NO_WINDOW,
        )
        link = code = None
        seen: list[str] = []
        for line in self._proc.stdout:  # type: ignore[union-attr]
            seen.append(line.strip())
            m = re.search(r"https://\S+", line)
            if m:
                link = link or m.group(0)
            else:
                m = re.search(r"\b([A-Z0-9]{4}-[A-Z0-9]{4})\b", line)
                if m:
                    code = m.group(1)
            if link and (code or "waiting" in line.lower()):
                return link, code
        self._proc.wait()
        if self._proc.returncode == 0:
            return "", None  # was already signed in
        raise FastTrackError("Couldn't start the FastTrack sign-in.\n\n" + "\n".join(s for s in seen if s))

    def wait(self) -> bool:
        """Block until the user finishes (True) or the sign-in fails/expires (False)."""
        if not self._proc:
            return False
        if self._proc.stdout:
            for _ in self._proc.stdout:  # drain the remaining progress lines
                pass
        return self._proc.wait() == 0

    def cancel(self) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.kill()


# ---------------------------------------------------------------- the export
def find_setup() -> str | None:
    for s in _call(["setups"], timeout=60).get("setups") or []:
        if s.get("name") == SETUP_NAME and s.get("id"):
            return s["id"]
    return None


def create_setup() -> str:
    body = _call(["setups", "create", "--file", "-"], stdin_text=json.dumps(SETUP), timeout=60)
    setup = body.get("setup") if isinstance(body.get("setup"), dict) else body
    setup_id = setup.get("id") or find_setup()
    if not setup_id:
        raise FastTrackError("FastTrack didn't save the export setup. Try again.")
    return setup_id


def ensure_setup() -> str:
    return find_setup() or create_setup()


def run_setup(setup_id: str, out_path: str) -> None:
    """`fasttrack run <setup> --out <file> --force`: make a fresh CSV."""
    _call(["run", setup_id, "--out", out_path, "--force"], timeout=600)


def download_dow_csv(setup_id: str | None) -> tuple[str, str]:
    """Run the 5-day Dow high/low export. Returns (setup_id, csv_text).
    Creates the saved setup in the FastTrack account if it is missing."""
    setup_id = setup_id or ensure_setup()
    fd, path = tempfile.mkstemp(prefix="dowtracker_", suffix=".csv")
    os.close(fd)
    try:
        try:
            run_setup(setup_id, path)
        except SetupNotFound:  # deleted on the website: make it again
            setup_id = ensure_setup()
            run_setup(setup_id, path)
        with open(path, "r", encoding="utf-8-sig") as f:
            return setup_id, f.read()
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


# ---------------------------------------------------------------- installing
def install_cli(progress=None) -> str:
    """Download FastTrack's signed installer and install it for this Windows
    user (no admin needed). Returns the path to fasttrack.exe."""
    folder = tempfile.mkdtemp(prefix="dowtracker_install_")
    msi = os.path.join(folder, "FastTrackCLI-latest-x64.msi")
    try:
        req = urllib.request.Request(CLI_DOWNLOAD_URL, headers={"User-Agent": "DowTracker"})
        with urllib.request.urlopen(req, timeout=60) as r, open(msi, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            done = 0
            while True:
                chunk = r.read(256 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                done += len(chunk)
                if progress and total:
                    progress(int(done * 100 / total))
    except OSError as e:
        raise FastTrackError("Couldn't download FastTrack. Check the internet connection.") from e

    if not _signed_by_fasttrack(msi):
        raise FastTrackError("The downloaded installer isn't signed by FastTrack, so it wasn't run.")

    p = subprocess.run(["msiexec.exe", "/i", msi, "/passive", "/norestart"], creationflags=_NO_WINDOW)
    shutil.rmtree(folder, ignore_errors=True)
    if p.returncode == 1602:
        raise FastTrackError("The FastTrack install was cancelled.")
    if p.returncode not in (0, 3010):
        raise FastTrackError(f"The FastTrack install didn't finish (code {p.returncode}).")
    exe = find_cli()
    if not exe:
        raise FastTrackError("FastTrack was installed, but couldn't be found. Restart the computer and try again.")
    return exe


def _signed_by_fasttrack(path: str) -> bool:
    script = (
        "$s = Get-AuthenticodeSignature -LiteralPath $env:DT_MSI; "
        "if ($s.Status -eq 'Valid') { $s.SignerCertificate.Subject }"
    )
    try:
        p = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=60, creationflags=_NO_WINDOW,
            env={**os.environ, "DT_MSI": path},
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return f"O={CLI_SIGNER}" in p.stdout or f"CN={CLI_SIGNER}" in p.stdout
