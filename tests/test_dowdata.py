"""Offline checks for the Dow high/low math.  Run:  python -m pytest tests  (or python tests/test_dowdata.py)"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir)))

from dowtracker.dowdata import FALLBACK_TICKERS, DataError, compute_days  # noqa: E402

DATES = ["2026-11-20", "2026-11-21", "2026-11-24", "2026-11-25", "2026-11-26", "2026-11-27"]
DIV = 0.16824816528350


def payload(highs=100.0, lows=90.0, close=95.0, unadj=95.0, overrides=None):
    overrides = overrides or {}
    results = []
    for t in FALLBACK_TICKERS:
        item = {
            "ticker": t,
            "ohlc": {
                "opens": [None] * len(DATES),
                "highs": [highs] * len(DATES),
                "lows": [lows] * len(DATES),
                "close": [close] * len(DATES),
            },
            "prices_unadjusted": [unadj] * len(DATES),
        }
        item.update(overrides.get(t, {}))
        results.append(item)
    return {"results": results, "metadata": {"dates": DATES}}


def test_basic_math():
    days = compute_days(payload(), FALLBACK_TICKERS, DIV)
    assert len(days) == 5
    assert days[0].date == "2026-11-27"  # newest first
    assert abs(days[0].high - 30 * 100 / DIV) < 1e-6
    assert abs(days[0].low - 30 * 90 / DIV) < 1e-6
    assert abs(days[0].range - 30 * 10 / DIV) < 1e-6


def test_adjusted_ohlc_is_scaled_back():
    # OHLC adjusted down 2% vs as-traded close -> highs/lows scaled up by 95/93.1
    days = compute_days(payload(close=93.1, unadj=95.0), FALLBACK_TICKERS, DIV)
    assert abs(days[0].sum_high - 30 * 100 * 95.0 / 93.1) < 1e-6


def test_incomplete_day_skipped():
    p = payload()
    p["results"][3]["ohlc"]["highs"][-1] = None  # today's bar not in yet
    days = compute_days(p, FALLBACK_TICKERS, DIV)
    assert days[0].date == "2026-11-26"
    assert len(days) == 5


def test_invalid_ticker_raises():
    p = payload(overrides={"HON": {"error": {"code": "INVALID_TICKER", "message": "x"}}})
    try:
        compute_days(p, FALLBACK_TICKERS, DIV)
    except DataError as e:
        assert "HON" in str(e)
    else:
        raise AssertionError("expected DataError")


def test_missing_ticker_raises():
    p = payload()
    p["results"] = p["results"][1:]
    try:
        compute_days(p, FALLBACK_TICKERS, DIV)
    except DataError as e:
        assert FALLBACK_TICKERS[0] in str(e)
    else:
        raise AssertionError("expected DataError")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
