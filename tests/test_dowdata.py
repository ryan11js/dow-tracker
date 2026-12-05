"""Offline checks for the Dow high/low math and the Excel export.
Run:  python -m pytest tests  (or python tests/test_dowdata.py)"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir)))

from dowtracker.dowdata import DataError, compute_days  # noqa: E402

TICKERS = [
    "AAPL", "AMGN", "AMZN", "AXP", "BA", "CAT", "CRM", "CSCO", "CVX", "DIS",
    "GOOGL", "GS", "HD", "HON", "IBM", "JNJ", "JPM", "KO", "MCD", "MMM",
    "MRK", "MSFT", "NKE", "NVDA", "PG", "SHW", "TRV", "UNH", "V", "WMT",
]
DATES = ["2026-11-20", "2026-11-23", "2026-11-24", "2026-11-25", "2026-11-27", "2026-11-30"]
DIV = 0.16824816528350


def make_csv(high=100.0, low=90.0, tickers=TICKERS, blank=None):
    """FastTrack 'standard' layout: Ticker,Date,High,Low; `blank` = (ticker, date) with no prices."""
    lines = ["Ticker,Date,High,Low"]
    for t in tickers:
        for d in DATES:
            if blank == (t, d):
                lines.append(f"{t},{d},,")
            else:
                lines.append(f"{t},{d},{high},{low}")
    return "\n".join(lines) + "\n"


def test_basic_math():
    days = compute_days(make_csv(), DIV)
    assert len(days) == 5
    assert days[0].date == "2026-11-30"  # newest first
    assert days[-1].date == "2026-11-23"
    assert abs(days[0].high - 30 * 100 / DIV) < 1e-6
    assert abs(days[0].low - 30 * 90 / DIV) < 1e-6


def test_real_export_header_and_bom():
    text = "﻿" + make_csv().replace("\n", "\r\n")
    assert len(compute_days(text, DIV)) == 5


def test_incomplete_day_skipped():
    days = compute_days(make_csv(blank=("AAPL", "2026-11-30")), DIV)
    assert days[0].date == "2026-11-27"
    assert len(days) == 5


def test_wrong_stock_count_raises():
    try:
        compute_days(make_csv(tickers=TICKERS[:-1]), DIV)
    except DataError as e:
        assert "29" in str(e)
    else:
        raise AssertionError("expected DataError")


def test_missing_columns_raises():
    try:
        compute_days("Ticker,Date,Close\nAAPL,2026-11-30,1\n", DIV)
    except DataError as e:
        assert "High" in str(e)
    else:
        raise AssertionError("expected DataError")


def test_excel_export():
    from openpyxl import load_workbook

    from dowtracker.export import export_workbook

    text = make_csv()
    days = compute_days(text, DIV)
    path = os.path.join(tempfile.mkdtemp(), "out.xlsx")
    export_workbook(days, text, path)
    wb = load_workbook(path)
    assert wb.sheetnames == ["Dow High-Low", "FastTrack Data"]
    hl = wb["Dow High-Low"]
    assert [c.value for c in hl[1]] == ["Date", "Dow High", "Dow Low"]
    assert abs(hl["B2"].value - 30 * 100 / DIV) < 1e-6
    raw = wb["FastTrack Data"]
    assert raw.max_row == 1 + 30 * len(DATES)
    assert raw["A2"].value == "AAPL" and raw["C2"].value == 100.0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
