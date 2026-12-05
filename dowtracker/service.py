"""The full refresh: run the FastTrack export -> Dow highs/lows.

Runs in a background thread; never touches Settings directly (the UI thread
applies the returned updates)."""
from __future__ import annotations

from dataclasses import dataclass

from . import dowdata, fasttrack


@dataclass
class RefreshResult:
    days: list
    csv_text: str
    setup_id: str


def refresh(setup_id: str | None, divisor: float) -> RefreshResult:
    setup_id, csv_text = fasttrack.download_dow_csv(setup_id)
    days = dowdata.compute_days(csv_text, divisor)
    return RefreshResult(days=days, csv_text=csv_text, setup_id=setup_id)
