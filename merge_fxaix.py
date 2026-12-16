#!/usr/bin/env python3
"""Merge real FXAIX data into the Stocks page export.

Why this exists: Drillr (the board's data source) carries no rows for
FXAIX, a mutual fund, so the Stocks board saves it as unavailable and
the public page would show an empty stub. Fidelity publishes the fund's
NAV daily; Yahoo Finance's public chart API mirrors it. This script
fetches two years of daily NAVs, computes the same figures the board
computes for the other names (price, day change, returns, RSI, moving
averages, 100-session history), and writes them into the exported
snapshot row, plus the weekly series into history-1y.json.

Run it after every export, before build.py:
  ~/workspace/tools/zyra-venv/bin/python ~/workspace/stocks-site/merge_fxaix.py

It also writes data/market-strip.json (S&P 500, Nasdaq Composite, VIX
from the same Yahoo chart API), the market context band on the page.
If the strip fetch fails, the last saved strip stays in place.

CHANGE-ME:
- SYMBOL and the API URL below are the obvious knobs if the fund or the
  mirror ever changes.
- Returns use session windows (5, 21, 63, 126, 252 sessions) computed on
  unadjusted NAV closes, the same price-return basis Drillr's closes
  give the other rows. FXAIX distributions are not reinvested here.
- On any fetch or parse failure the script exits non-zero and changes
  nothing, so the page keeps the board's honest stub rather than a
  half-written row.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
SYMBOL = "FXAIX"
API = ("https://query1.finance.yahoo.com/v8/finance/chart/"
       f"{SYMBOL}?range=2y&interval=1d")
SOURCE_LABEL = "Fidelity fund NAV via Yahoo Finance"


def fetch_series():
    req = urllib.request.Request(API, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    result = payload["chart"]["result"][0]
    stamps = result["timestamp"]
    closes = result["indicators"]["quote"][0]["close"]
    ny = ZoneInfo("America/New_York")
    series = []
    for ts, close in zip(stamps, closes):
        if close is None:
            continue
        day = datetime.fromtimestamp(ts, ny).date().isoformat()
        series.append({"date": day, "close": round(float(close), 4)})
    if len(series) < 260:
        raise ValueError(f"only {len(series)} sessions returned")
    return series


def pct_change(now, then):
    if not then:
        return None
    return (now / then - 1) * 100


def rsi(closes, period=14):
    """Wilder's RSI on daily closes."""
    if len(closes) <= period:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100 - 100 / (1 + rs)


def build_row(series):
    closes = [s["close"] for s in series]
    last = closes[-1]

    def back(n):
        return closes[-1 - n] if len(closes) > n else None

    # Year to date: against the last close of the previous calendar year.
    last_year = series[-1]["date"][:4]
    prior = [s for s in series if s["date"][:4] < last_year]
    ytd_base = prior[-1]["close"] if prior else None

    return {
        "price": last,
        "dayChangePct": pct_change(last, back(1)),
        "return5d": pct_change(last, back(5)),
        "return1m": pct_change(last, back(21)),
        "return3m": pct_change(last, back(63)),
        "return6m": pct_change(last, back(126)),
        "return1y": pct_change(last, back(252)),
        "returnYtd": pct_change(last, ytd_base),
        "rsi": rsi(closes),
        "sma50": sum(closes[-50:]) / 50,
        "sma200": sum(closes[-200:]) / 200,
        "history": series[-100:],
        "dataAvailable": True,
        "unavailableNote": None,
        "dataSource": SOURCE_LABEL,
    }


def weekly_series(series):
    """Last close per ISO week over the trailing year, the same shape
    history-1y.json holds for the Drillr names."""
    weeks = {}
    for s in series:
        y, m, d = (int(x) for x in s["date"].split("-"))
        from datetime import date as _date
        iso = _date(y, m, d).isocalendar()
        weeks[(iso[0], iso[1])] = s
    out = [weeks[k] for k in sorted(weeks)]
    return out[-53:]


def fetch_index(symbol):
    """Latest two daily bars for an index symbol, for the market strip."""
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           f"{urllib.parse.quote(symbol, safe='')}?range=5d&interval=1d")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    result = payload["chart"]["result"][0]
    ny = ZoneInfo("America/New_York")
    bars = []
    for ts, close in zip(result["timestamp"],
                         result["indicators"]["quote"][0]["close"]):
        if close is None:
            continue
        day = datetime.fromtimestamp(ts, ny).date().isoformat()
        bars.append({"date": day, "close": float(close)})
    return bars


def write_market_strip():
    items = []
    for symbol, label, fmt in (("^GSPC", "S&P 500", "index"),
                               ("^IXIC", "Nasdaq Composite", "index"),
                               ("^VIX", "VIX", "vix")):
        bars = fetch_index(symbol)
        if len(bars) < 2:
            raise ValueError(f"{symbol}: only {len(bars)} bars")
        last, prev = bars[-1], bars[-2]
        items.append({"label": label, "value": round(last["close"], 2),
                      "changePct": pct_change(last["close"], prev["close"]),
                      "asOf": last["date"], "fmt": fmt})
    strip = {"asOf": items[0]["asOf"], "items": items}
    path = os.path.join(HERE, "data", "market-strip.json")
    json.dump(strip, open(path, "w"), indent=1)
    print("market strip:", ", ".join(
        f"{i['label']} {i['value']} ({i['changePct']:+.2f}%)" for i in items))


def main():
    build_py = open(os.path.join(HERE, "build.py")).read()
    m = re.search(r'DATA_FILE = os\.path\.join\(HERE, "data", "([^"]+)"\)', build_py)
    if not m:
        print("could not find DATA_FILE in build.py", file=sys.stderr)
        return 1
    export_path = os.path.join(HERE, "data", m.group(1))
    export = json.load(open(export_path))

    series = fetch_series()
    row = build_row(series)

    tickers = export["snapshot"]["tickers"]
    target = next((t for t in tickers if t["ticker"] == SYMBOL), None)
    if target is None:
        print(f"{SYMBOL} not in snapshot", file=sys.stderr)
        return 1
    target.update(row)
    json.dump(export, open(export_path, "w"), indent=1)

    hist_path = os.path.join(HERE, "data", "history-1y.json")
    hist = json.load(open(hist_path)) if os.path.exists(hist_path) else {}
    hist[SYMBOL] = weekly_series(series)
    json.dump(hist, open(hist_path, "w"), indent=1)

    print(f"{SYMBOL}: NAV {row['price']} on {series[-1]['date']}, "
          f"day {row['dayChangePct']:+.2f}%, 1y {row['return1y']:+.2f}%, "
          f"weekly points {len(hist[SYMBOL])}")
    try:
        write_market_strip()
    except Exception as e:  # the strip keeps its last saved values
        print(f"market strip skipped: {e}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
