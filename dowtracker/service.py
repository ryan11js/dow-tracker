"""The full refresh: members -> FastTrack OHLC -> Dow highs/lows.

Runs in a background thread; never touches Settings directly (the UI thread
applies the returned updates)."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from . import dowdata
from .fasttrack import FastTrackClient


@dataclass
class RefreshResult:
    days: list
    tickers: list
    tickers_updated: bool
    notes: list = field(default_factory=list)  # non-fatal issues (tooltip only)


def members_are_stale(updated_iso: str | None, max_age_days: int = 7) -> bool:
    if not updated_iso:
        return True
    try:
        return (dt.date.today() - dt.date.fromisoformat(updated_iso)).days >= max_age_days
    except ValueError:
        return True


def get_members(cached: list | None, cached_when: str | None, force: bool = False) -> tuple[list, bool, str | None]:
    """Returns (tickers, freshly_downloaded, note)."""
    if cached and len(cached) == 30 and not force and not members_are_stale(cached_when):
        return list(cached), False, None
    try:
        return dowdata.fetch_constituents(), True, None
    except dowdata.DataError as e:
        fallback = list(cached) if cached and len(cached) == 30 else list(dowdata.FALLBACK_TICKERS)
        return fallback, False, f"{e} Using the saved list."


def refresh(
    api_key: str,
    cached_members: list | None,
    members_when: str | None,
    divisor: float,
) -> RefreshResult:
    notes: list[str] = []
    tickers, updated, note = get_members(cached_members, members_when)
    if note:
        notes.append(note)

    start, end = dowdata.request_window()
    payload = FastTrackClient(api_key).get_ohlc(tickers, start, end)
    days = dowdata.compute_days(payload, tickers, divisor)
    return RefreshResult(days=days, tickers=tickers, tickers_updated=updated, notes=notes)
