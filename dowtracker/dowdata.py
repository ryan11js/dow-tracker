"""Dow daily high/low from the FastTrack export CSV.

The CSV (one row per stock per day) looks like:
    Ticker,Date,High,Low
    AAPL,2026-11-19,355.28,346.47

For each trading day d (divisor is entered by hand in Settings):
    Dow High_d = sum(high of the 30 stocks) / divisor
    Dow Low_d  = sum(low  of the 30 stocks) / divisor
"""
from __future__ import annotations

import csv
import datetime as dt
import io
from dataclasses import asdict, dataclass, field

DOW_SIZE = 30
DAYS_SHOWN = 5


class DataError(Exception):
    """An error with a message that is safe to show to the user."""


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


# ---------------------------------------------------------------- CSV
def read_csv(text: str) -> tuple[list[str], list[list[str]]]:
    """Header and data rows of the export, exactly as FastTrack wrote them."""
    rows = [r for r in csv.reader(io.StringIO(text.lstrip("﻿"))) if any(c.strip() for c in r)]
    if not rows:
        raise DataError("FastTrack sent back an empty file.")
    return rows[0], rows[1:]


def parse_prices(text: str) -> dict[str, dict[str, tuple[float | None, float | None]]]:
    """{date (YYYY-MM-DD): {ticker: (high, low)}}"""
    header, rows = read_csv(text)
    cols = {h.strip().lower(): i for i, h in enumerate(header)}
    try:
        ti, di, hi, li = cols["ticker"], cols["date"], cols["high"], cols["low"]
    except KeyError:
        raise DataError(
            "The FastTrack file doesn't have Ticker, Date, High and Low columns.\n"
            f"Columns found: {', '.join(header)}"
        )

    by_date: dict[str, dict[str, tuple[float | None, float | None]]] = {}
    for r in rows:
        if len(r) <= max(ti, di, hi, li):
            continue
        ticker = r[ti].strip().upper()
        date = parse_date(r[di])
        if not ticker or not date:
            continue
        by_date.setdefault(date, {})[ticker] = (_num(r[hi]), _num(r[li]))
    if not by_date:
        raise DataError("The FastTrack file had no prices in it.")
    return by_date


def parse_date(text: str) -> str | None:
    text = text.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _num(text: str) -> float | None:
    text = (text or "").strip().replace(",", "").replace("$", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


# ---------------------------------------------------------------- calculation
def compute_days(csv_text: str, divisor: float, days: int = DAYS_SHOWN) -> list[DayResult]:
    """Dow highs/lows from the export CSV, newest day first."""
    by_date = parse_prices(csv_text)
    tickers = sorted({t for day in by_date.values() for t in day})
    if len(tickers) != DOW_SIZE:
        raise DataError(
            f"FastTrack sent prices for {len(tickers)} stocks instead of the {DOW_SIZE} Dow stocks.\n\n"
            + ", ".join(tickers)
        )

    results: list[DayResult] = []
    for date in sorted(by_date, reverse=True):
        prices = by_date[date]
        # skip a day where any stock is missing a high or low (e.g. not updated yet)
        if any(prices.get(t, (None, None))[0] is None or prices.get(t, (None, None))[1] is None
               for t in tickers):
            continue
        sum_h = sum(prices[t][0] for t in tickers)
        sum_l = sum(prices[t][1] for t in tickers)
        results.append(DayResult(
            date=date,
            high=sum_h / divisor,
            low=sum_l / divisor,
            divisor=divisor,
            sum_high=sum_h,
            sum_low=sum_l,
            stocks={t: list(prices[t]) for t in tickers},
        ))
        if len(results) == days:
            break

    if not results:
        raise DataError("FastTrack didn't send any complete trading days.")
    return results
