"""Dow members and the daily high/low calculation.

For each trading day d (divisor is entered by hand in Settings):
    Dow High_d = sum(high of the 30 stocks) / divisor
    Dow Low_d  = sum(low  of the 30 stocks) / divisor
"""
from __future__ import annotations

import datetime as dt
import io
import re
from dataclasses import asdict, dataclass, field

import requests

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) DowTracker/1.0"
DIA_HOLDINGS_URL = (
    "https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/"
    "etfs/us/holdings-daily-us-en-dia.xlsx"
)

# As of Nov 2026 (GOOGL replaced VZ before the open on 2026-06-29).
FALLBACK_TICKERS = [
    "MMM", "GOOGL", "AMZN", "AXP", "AMGN", "AAPL", "BA", "CAT", "CVX", "CSCO",
    "KO", "DIS", "GS", "HD", "HON", "IBM", "JNJ", "JPM", "MCD", "MRK",
    "MSFT", "NKE", "NVDA", "PG", "CRM", "SHW", "TRV", "UNH", "V", "WMT",
]
DAYS_SHOWN = 5


class DataError(Exception):
    """An error with a message that is safe to show to the user."""


# ---------------------------------------------------------------- members
def fetch_constituents() -> list[str]:
    """Current 30 Dow tickers from the daily holdings file of the SPDR Dow ETF (DIA),
    which holds exactly the DJIA members. Raises DataError unless it gets exactly 30."""
    from openpyxl import load_workbook

    try:
        r = requests.get(DIA_HOLDINGS_URL, headers={"User-Agent": USER_AGENT}, timeout=30)
        r.raise_for_status()
        wb = load_workbook(io.BytesIO(r.content), read_only=True)
        rows = list(wb.active.iter_rows(values_only=True))
    except Exception as e:
        raise DataError("Couldn't download the Dow member list.") from e

    tickers: list[str] = []
    col = None
    for row in rows:
        cells = [str(c).strip() if c is not None else "" for c in row]
        if col is None:
            if "Ticker" in cells:
                col = cells.index("Ticker")
            continue
        if not any(cells):
            break  # end of the holdings table
        t = cells[col].upper() if col < len(cells) else ""
        if re.fullmatch(r"[A-Z]{1,5}([.\-][A-Z])?", t) and t not in tickers:
            tickers.append(t)
    if len(tickers) != 30:
        raise DataError(f"The Dow member list had {len(tickers)} stocks instead of 30.")
    return tickers


# ---------------------------------------------------------------- calculation
@dataclass
class DayResult:
    date: str
    high: float
    low: float
    divisor: float
    sum_high: float
    sum_low: float
    stocks: dict = field(default_factory=dict)  # ticker -> [high, low]

    @property
    def range(self) -> float:
        return self.high - self.low

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "DayResult":
        from dataclasses import fields

        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})


def compute_days(
    payload: dict,
    tickers: list[str],
    divisor: float,
    days: int = DAYS_SHOWN,
) -> list[DayResult]:
    """Turn a FastTrack /data response into Dow highs/lows, newest day first."""
    dates = (payload.get("metadata") or {}).get("dates") or []
    by_ticker: dict[str, dict] = {}
    bad: list[str] = []
    for item in payload.get("results") or []:
        t = str(item.get("ticker") or item.get("asset") or "").upper()
        if item.get("error"):
            bad.append(t or "?")
            continue
        by_ticker[t] = item

    missing = [t for t in tickers if t not in by_ticker and t not in bad]
    bad += missing
    if bad:
        raise DataError(
            "FastTrack has no data for: " + ", ".join(sorted(bad)) + ".\n\n"
            "The Dow member list may be out of date. Open Settings and click "
            "\"Update member list\"."
        )

    results: list[DayResult] = []
    for i, date in enumerate(dates):
        sum_h = sum_l = 0.0
        stocks = {}
        complete = True
        for t in tickers:
            item = by_ticker[t]
            ohlc = item.get("ohlc") or {}
            h = _at(ohlc.get("highs"), i)
            l = _at(ohlc.get("lows"), i)
            c = _at(ohlc.get("close"), i)
            u = _at(item.get("prices_unadjusted"), i)
            if h is None or l is None:
                complete = False
                break
            # The divisor only works on as-traded prices. If FastTrack's OHLC is
            # adjusted (close != unadjusted close), scale it back to as-traded.
            if c and u and abs(c - u) / u > 1e-4:
                f = u / c
                h, l = h * f, l * f
            sum_h += h
            sum_l += l
            stocks[t] = [h, l]
        if not complete:
            continue

        results.append(
            DayResult(
                date=date,
                high=sum_h / divisor,
                low=sum_l / divisor,
                divisor=divisor,
                sum_high=sum_h,
                sum_low=sum_l,
                stocks=stocks,
            )
        )

    if not results:
        raise DataError("FastTrack didn't return any complete trading days.")
    results.sort(key=lambda r: r.date, reverse=True)
    return results[:days]


def _at(arr, i):
    try:
        v = arr[i]
    except (TypeError, IndexError):
        return None
    return float(v) if v is not None else None


def request_window(today: dt.date | None = None) -> tuple[str, str]:
    """Date range for the request: 14 calendar days covers 5 trading days even
    across holidays, and still bills as a single asset-year."""
    today = today or dt.date.today()
    return (today - dt.timedelta(days=14)).isoformat(), today.isoformat()
