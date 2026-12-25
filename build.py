#!/usr/bin/env python3
"""Build the Northbrand Stocks page (stocks.northbrand.net) from a saved
Stocks board snapshot.

The page mirrors the Stocks Space: a market mood panel, an overview card
per watchlist name, and a full detail section per name (returns, trend,
valuation, analyst view, sentiment, price history, news). Rows follow the
watchlist, sorted A to Z; snapshot names that are not on the watchlist are
ignored, and watchlist names with no snapshot row yet get an honest stub.

CHANGE-ME:
- DATA_FILE below points at the snapshot to render. When the Stocks board
  saves a newer snapshot, export it in the same shape
  ({"snapshot": ..., "watchlist": [...]}) and point DATA_FILE at it.
  The export also carries "spaceSavedAt" (the later of the board's savedAt
  and sentiSavedAt); the morning data pass compares it to decide whether
  the page needs a re-export at all.
- Sidecar data files in data/, all refreshed by the morning data pass:
  history-1y.json (weekly closes, trailing year, per ticker, from Drillr),
  mood-history.json (one point per dated SentiSense mood read), and
  alarm-signals.json (the four classic crash alarms with sourced readings).
  The "For new investors" section text lives in education_section() below;
  its 10-year yield figure is injected from alarm-signals.json at build
  time so it never goes stale silently.
- Colors and type follow the Northbrand DNA (~/workspace/northbrand-hub/
  DESIGN.md): Ink background, Gold accent, Gold Bright for gold text on
  dark, Field Green / Brick dark variants for data meaning only.

Run:  ~/workspace/tools/zyra-venv/bin/python ~/workspace/stocks-site/build.py
Out:  ~/workspace/stocks-site/index.html  (stage it into
      ~/workspace/cloudflare-sites/stocks/ to deploy)
"""
import json
import os
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "data", "snapshot-2026-12-24-midday.json")
HISTORY_1Y_FILE = os.path.join(HERE, "data", "history-1y.json")
MOOD_HISTORY_FILE = os.path.join(HERE, "data", "mood-history.json")
ALARM_FILE = os.path.join(HERE, "data", "alarm-signals.json")
MARKET_STRIP_FILE = os.path.join(HERE, "data", "market-strip.json")
RATES_HISTORY_FILE = os.path.join(HERE, "data", "rates-history.json")
OUT_FILE = os.path.join(HERE, "index.html")

# CHANGE-ME: fund expense ratios, checked Dec 16, 2026 against issuer
# fee compilations (VXUS was cut to 0.05% in late 2026; older sources
# still show 0.07%; SMH 0.35% per VanEck's Nov 30, 2026 fact sheet).
EXPENSE_RATIOS = {"FXAIX": "0.015%", "VOO": "0.03%", "VTI": "0.03%",
                  "VXUS": "0.05%", "SCHD": "0.06%", "SMH": "0.35%"}

# Snapshot date, set in main(). Weekly history rows carry the Sunday
# period_end of their week, so the current week's row is dated in the
# future midweek; shown_date clamps any label to the snapshot date so
# the page never prints a close dated after today.
AS_OF_DATE = None


# ---------- formatting helpers ----------

def money(v, digits=2):
    if v is None:
        return None
    return f"${v:,.{digits}f}"


def big_money(v):
    """Market caps read better abbreviated: $228.4B."""
    if v is None:
        return None
    if v >= 1e12:
        return f"${v / 1e12:,.2f}T"
    if v >= 1e9:
        return f"${v / 1e9:,.1f}B"
    if v >= 1e6:
        return f"${v / 1e6:,.1f}M"
    return money(v)


def pct(v, digits=2):
    if v is None:
        return None
    return f"{v:+.{digits}f}%"


def num(v, digits=2):
    if v is None:
        return None
    return f"{v:,.{digits}f}"


def cls_for(v):
    if v is None:
        return ""
    return "up" if v >= 0 else "down"


def pretty_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return date(y, m, d).strftime("%a, %b %-d, %Y")


def short_date(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return date(y, m, d).strftime("%b %-d")


def shown_date(iso):
    """ISO date safe to print: never later than the snapshot date."""
    if AS_OF_DATE and iso > AS_OF_DATE:
        return AS_OF_DATE
    return iso


def fact(label, value):
    """One fact row in a detail table; skipped entirely when value is None,
    so the page never prints an invented or empty figure."""
    if value is None or value == "":
        return ""
    return f'<div class="fact"><span class="fl">{label}</span><span class="fv">{value}</span></div>'


# ---------- page shell and styles ----------

CSS = """
  /* Northbrand DNA, dark data page (DESIGN.md sections 2, 4, 11, 13):
     Ink ground, raised panels, hairline Line borders, Gold accent,
     Gold Bright for gold text on dark, tabular figures for data. */
  :root {
    --ink: #14161c;          /* background-body, dark */
    --panel: #1c1f27;        /* raised Ink panel */
    --text: #f4f3ec;         /* Paper range */
    --muted: #a7aabc;        /* text-secondary, dark */
    --line: #2c303e;         /* border, dark */
    --gold: #c9a227;         /* accent */
    --gold-bright: #e8b33c;  /* accent-text on dark */
    --up: #45a877;           /* Field Green, dark variant */
    --down: #e88a75;         /* Brick, dark variant */
    --radius: 16px;
  }
  * { box-sizing: border-box; }
  html { -webkit-text-size-adjust: 100%; scroll-behavior: smooth; }
  body {
    margin: 0; background: var(--ink); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, "Avenir Next", sans-serif;
    font-size: 16px; line-height: 1.5;
  }
  .wrap { max-width: 1120px; margin: 0 auto; padding: 24px 16px 48px; }
  @media (min-width: 720px) { .wrap { padding: 40px 24px 64px; } }
  a { color: var(--gold-bright); }

  .eyebrow { margin: 0 0 8px; font-size: 12px; line-height: 1.4; letter-spacing: 4px; text-transform: uppercase; }
  .eyebrow a { color: var(--gold-bright); text-decoration: none; }
  .eyebrow a:hover { text-decoration: underline; }
  h1 { margin: 0; font-family: Georgia, "Playfair Display", "Times New Roman", serif; font-weight: 600; font-size: 39px; line-height: 1.15; }
  .rule { border: 0; border-top: 2px solid var(--gold); margin: 16px 0; }
  .stamp { margin: 0 0 8px; font-size: 13px; line-height: 1.45; color: var(--muted); }
  .intro { margin: 0; }

  h2.section { margin: 36px 0 14px; font-family: Georgia, "Playfair Display", "Times New Roman", serif; font-size: 25px; line-height: 1.2; font-weight: 600; }
  .panel { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 18px 20px; }

  /* Market mood */
  .mood-head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 8px 16px; margin-bottom: 12px; }
  .mood-phase { font-size: 25px; line-height: 1.2; font-weight: 700; }
  .mood-score { color: var(--muted); font-size: 13px; }
  .mood-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px 20px; }
  .mood-item .fl { display: block; }
  .mood-sectors { margin: 12px 0 0; font-size: 13px; color: var(--muted); }

  /* Overview card grid: one shared structure per card (DESIGN.md
     section 13): header zone, value zone, returns strip, action
     pinned to the bottom, equal heights across each row. */
  .grid { display: grid; grid-template-columns: 1fr; gap: 12px; }
  @media (min-width: 640px) { .grid { grid-template-columns: 1fr 1fr; } }
  @media (min-width: 1000px) { .grid { grid-template-columns: 1fr 1fr 1fr; } }
  .card { background: var(--panel); border: 1px solid var(--line); border-radius: var(--radius); padding: 16px 20px; display: flex; flex-direction: column; }
  .card:hover { border-color: var(--gold); }
  .card .chead { min-height: 58px; }
  .ticker { margin: 0; font-family: Georgia, "Playfair Display", "Times New Roman", serif; font-size: 25px; line-height: 1.2; font-weight: 600; }
  .ticker a { color: var(--text); text-decoration: none; }
  .cname { margin: 2px 0 0; font-size: 13px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .crole { margin: 2px 0 0; font-size: 13px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .cvalue { min-height: 56px; margin-top: 10px; }
  .price { margin: 0; font-size: 25px; line-height: 1.2; font-weight: 700; font-variant-numeric: tabular-nums; }
  .daychg { margin: 2px 0 0; font-size: 13px; font-variant-numeric: tabular-nums; }
  .up { color: var(--up); } .down { color: var(--down); }
  .strip { display: flex; gap: 14px; margin-top: 10px; font-size: 13px; font-variant-numeric: tabular-nums; }
  .strip .cell span { display: block; color: var(--muted); font-size: 11px; letter-spacing: 1px; text-transform: uppercase; }
  .cfoot { margin-top: auto; padding-top: 14px; }
  .cfoot a { font-size: 13px; text-decoration: none; }
  .cfoot a:hover { text-decoration: underline; }
  .nodata { color: var(--muted); font-size: 13px; margin: 0; }

  /* Detail sections */
  .detail { margin-top: 28px; }
  .detail h3 { margin: 0; font-family: Georgia, "Playfair Display", "Times New Roman", serif; font-size: 25px; line-height: 1.2; font-weight: 600; }
  .detail .dsub { margin: 4px 0 0; color: var(--muted); font-size: 13px; }
  .dgrid { display: grid; grid-template-columns: 1fr; gap: 12px; margin-top: 14px; }
  @media (min-width: 860px) { .dgrid { grid-template-columns: 1fr 1fr; } }
  .dgrid .panel h4 { margin: 0 0 10px; font-size: 13px; letter-spacing: 2px; text-transform: uppercase; color: var(--gold-bright); font-weight: 600; }
  .fact { display: flex; justify-content: space-between; gap: 16px; padding: 5px 0; border-bottom: 1px solid var(--line); }
  .fact:last-child { border-bottom: 0; }
  .fl { color: var(--muted); font-size: 13px; }
  .fv { font-variant-numeric: tabular-nums; text-align: right; }
  .spark { width: 100%; height: 72px; display: block; }
  .spark-note { margin: 8px 0 0; font-size: 13px; color: var(--muted); font-variant-numeric: tabular-nums; }
  .signal { margin: 0 0 10px; font-size: 13px; }
  .news { margin: 0; padding: 0; list-style: none; }
  .news li { padding: 8px 0; border-bottom: 1px solid var(--line); }
  .news li:last-child { border-bottom: 0; }
  .news .ntitle { margin: 0; }
  .news .nmeta { margin: 2px 0 0; font-size: 13px; color: var(--muted); }
  .news .nsum { margin: 4px 0 0; font-size: 13px; color: var(--muted); }
  .backtop { margin: 14px 0 0; font-size: 13px; }
  .backtop a { text-decoration: none; }
  .backtop a:hover { text-decoration: underline; }

  footer { margin-top: 40px; text-align: center; }
  .credit { margin: 0 0 8px; font-size: 13px; line-height: 1.45; color: var(--muted); }
  .lockup { margin: 0; font-size: 13px; line-height: 1.45; color: var(--muted); }
  .lockup a { color: var(--gold-bright); text-decoration: none; }
  .lockup a:hover { text-decoration: underline; }

  /* Price marquee: the hub's What's New ticker pattern (hub DESIGN DNA),
     carrying the latest snapshot's prices instead of ship news. Class
     names are marquee-* on purpose: plain .ticker already styles the
     detail headings, and sharing it wrapped those headings in this
     band's border (the stretched-pill bug, Dec 16). */
  .marquee { display: flex; align-items: stretch; overflow: hidden; margin-top: 20px; }
  .marquee-label { flex: none; display: flex; align-items: center; padding: 8px 16px; background: var(--gold); color: var(--ink); font-size: 11px; font-weight: 600; letter-spacing: 0.22em; text-transform: uppercase; }
  .marquee-view { flex: 1; display: flex; align-items: center; overflow: hidden; -webkit-mask-image: linear-gradient(90deg, transparent, #000 3%, #000 97%, transparent); mask-image: linear-gradient(90deg, transparent, #000 3%, #000 97%, transparent); }
  .marquee-track { display: flex; width: max-content; white-space: nowrap; animation: ticker-scroll 45s linear infinite; }
  .tk-group { display: flex; align-items: center; }
  .marquee:hover .marquee-track, .marquee:focus-within .marquee-track { animation-play-state: paused; }
  .tk-item { display: inline-flex; align-items: baseline; gap: 8px; padding: 8px; color: var(--muted); font-size: 13.5px; text-decoration: none; }
  .tk-item strong { color: var(--text); font-weight: 600; }
  .tk-sep { color: var(--gold); padding: 0 4px; }
  @keyframes ticker-scroll { to { transform: translateX(-50%); } }
  @media (prefers-reduced-motion: reduce) {
    .marquee-track { animation: none; }
    .marquee-view { overflow-x: auto; }
    .tk-dup { display: none; }
  }

  /* Sticky jump nav, market strip, card extras, alarm thresholds */
  .jumpnav { position: sticky; top: 0; z-index: 5; display: flex; gap: 4px; flex-wrap: wrap; background: rgba(11, 14, 19, 0.94); padding: 10px 0; border-bottom: 1px solid var(--line); margin-top: 14px; }
  .jumpnav a { color: var(--muted); text-decoration: none; font-size: 12.5px; letter-spacing: 1.5px; text-transform: uppercase; padding: 6px 10px; border-radius: 999px; }
  .jumpnav a:hover, .jumpnav a:focus { color: var(--gold-bright); background: var(--panel-2); }
  .market-strip { display: flex; gap: 26px; flex-wrap: wrap; }
  .market-strip .cell span { display: block; color: var(--muted); font-size: 11px; letter-spacing: 1px; text-transform: uppercase; }
  .market-strip .cell b { font-size: 19px; font-variant-numeric: tabular-nums; }
  .market-strip .cell .chg { display: inline-block; font-size: 13.5px; margin-left: 6px; vertical-align: baseline; }
  .minispark { height: 36px; margin-top: 10px; }
  .ddline { margin: 8px 0 0; font-size: 13.5px; color: var(--muted); }
  .alarm-threshold { margin: 8px 0 0; font-size: 13.5px; color: var(--gold-bright); }
  .mood-svg text { fill: var(--muted); font-size: 12px; }
  h2.section, section.detail { scroll-margin-top: 96px; }
  .refresh-note { color: var(--muted); font-size: 13.5px; margin: 8px 0 0; }

  /* Collapsible detail: header and price stay visible; the panel grid
     sits inside a native details element, closed on first open. */
  .dd { margin-top: 14px; }
  .dd-sum { cursor: pointer; color: var(--gold-bright); font-size: 13px; letter-spacing: 2px; text-transform: uppercase; font-weight: 600; padding: 8px 0 2px; }
  .dd .dgrid { margin-top: 10px; }
  .expand-row { display: flex; gap: 10px; margin: 0 0 6px; }
  .expand-row button { background: none; border: 1px solid var(--line); color: var(--gold-bright); border-radius: 999px; padding: 5px 14px; font-size: 13px; cursor: pointer; }
  .expand-row button:hover { border-color: var(--gold); }

  /* Year comparison chart (normalized lines) */
  .compare-svg { width: 100%; height: 190px; display: block; }
  .legend { margin-top: 10px; display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 6px 20px; }
  .lg-row { display: flex; align-items: baseline; gap: 8px; font-size: 13px; font-variant-numeric: tabular-nums; }
  .swatch { flex: none; width: 10px; height: 10px; border-radius: 2px; position: relative; top: 1px; }

  /* Alarm signals */
  .alarm-row { padding: 12px 0; border-bottom: 1px solid var(--line); }
  .alarm-row:first-child { padding-top: 2px; }
  .alarm-row:last-of-type { border-bottom: 0; }
  .alarm-top { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
  .alarm-label { font-weight: 600; }
  .alarm-value { margin: 2px 0 0; font-size: 25px; line-height: 1.2; font-weight: 700; font-variant-numeric: tabular-nums; }
  .alarm-note { margin: 4px 0 0; font-size: 13px; color: var(--muted); }
  .alarm-asof { margin: 2px 0 0; font-size: 13px; color: var(--muted); }
  .chip { flex: none; font-size: 11px; letter-spacing: 1px; text-transform: uppercase; padding: 3px 9px; border-radius: 999px; border: 1px solid var(--line); color: var(--muted); }
  .chip.high { color: var(--down); border-color: var(--down); }
  .chip.watch { color: var(--gold-bright); border-color: var(--gold); }

  /* New investor guide */
  .edu-card h4 { margin: 0 0 10px; font-size: 13px; letter-spacing: 2px; text-transform: uppercase; color: var(--gold-bright); font-weight: 600; }
  .edu-card p { margin: 0 0 10px; font-size: 14px; }
  .edu-card p:last-child { margin-bottom: 0; }
  .edu-card ol, .edu-card ul { margin: 0 0 10px; padding-left: 20px; font-size: 14px; }
  .edu-card li { margin: 4px 0; }
  .plat { margin: 0 0 6px; font-weight: 700; }
"""


# ---------- section builders ----------

def sparkline(history, css_class="spark"):
    """Inline SVG line of closing prices, gold stroke (DNA section 11:
    bars and lines stay muted gold; the printed note beside it carries
    the values, so nothing lives only in the chart)."""
    closes = [h["close"] for h in history]
    if len(closes) < 2:
        return "", ""
    lo, hi = min(closes), max(closes)
    span = (hi - lo) or 1
    w, h, pad = 560, 72, 4
    pts = []
    for i, c in enumerate(closes):
        x = pad + (w - 2 * pad) * i / (len(closes) - 1)
        y = h - pad - (h - 2 * pad) * (c - lo) / span
        pts.append(f"{x:.1f},{y:.1f}")
    svg = (f'<svg class="{css_class}" viewBox="0 0 {w} {h}" preserveAspectRatio="none" '
           f'role="img" aria-label="Price history, {len(closes)} sessions">'
           f'<polyline points="{" ".join(pts)}" fill="none" stroke="#c9a227" '
           f'stroke-width="2" stroke-linejoin="round"/></svg>')
    hi_i = closes.index(hi)
    lo_i = closes.index(lo)
    note = (f'{len(closes)} sessions: {short_date(history[0]["date"])} {money(closes[0])} '
            f'to {short_date(history[-1]["date"])} {money(closes[-1])} · '
            f'High {money(hi)} on {short_date(history[hi_i]["date"])} · '
            f'Low {money(lo)} on {short_date(history[lo_i]["date"])}')
    return svg, note


def load_sidecar(path):
    """Sidecar data files are optional: a missing one degrades the page
    (a panel is skipped) rather than breaking the build."""
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def line_svg(series_list, height=72, domain=None, css_class="spark"):
    """Multi-series inline SVG line chart. series_list is a list of
    (values, color) pairs sharing one x axis. Values are printed in the
    notes beside the chart, so nothing lives only in the drawing."""
    w, h, pad = 560, height, 4
    all_vals = [v for vals, _ in series_list for v in vals]
    if len(all_vals) < 2:
        return ""
    lo, hi = domain if domain else (min(all_vals), max(all_vals))
    span = (hi - lo) or 1
    polylines = ""
    for vals, color in series_list:
        pts = []
        for i, c in enumerate(vals):
            x = pad + (w - 2 * pad) * i / (len(vals) - 1)
            y = h - pad - (h - 2 * pad) * (c - lo) / span
            pts.append(f"{x:.1f},{y:.1f}")
        polylines += (f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" '
                      f'stroke-width="2" stroke-linejoin="round"/>')
    return (f'<svg class="{css_class}" viewBox="0 0 {w} {h}" preserveAspectRatio="none" '
            f'role="img" aria-label="Line chart">{polylines}</svg>')


def mood_dots_svg(window):
    """Fewer than five reads: plot labeled dots instead of a line, so
    two points do not render as a gold bar that looks like a divider.
    Same fixed 0 to 100 domain as the line mode."""
    w, h = 560, 82
    dots = ""
    for i, p in enumerate(window):
        x = 30 + (w - 60) * (i / max(len(window) - 1, 1) if len(window) > 1 else 0.5)
        if len(window) == 1:
            x = w / 2
        y = 56 - (float(p["score"]) / 100) * 36
        dots += (f'<circle cx="{x:.0f}" cy="{y:.0f}" r="4.5" fill="#c9a227"/>'
                 f'<text x="{x:.0f}" y="{y - 10:.0f}" text-anchor="middle">{num(p["score"], 1)}</text>'
                 f'<text x="{x:.0f}" y="76" text-anchor="middle">{short_date(p["date"])}</text>')
    return (f'<svg class="spark mood-svg" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Market mood reads">{dots}</svg>')


def mood_trend_block(points):
    """The past 7 days of dated mood reads, on the fixed 0 to 100 scale
    the score itself uses, so the line's height is honest. Points are
    dated reads the board saved; the line grows as new reads land."""
    if not points:
        return ""
    pts = sorted(points, key=lambda p: p["date"])
    last = pts[-1]
    y, m, d = (int(x) for x in last["date"].split("-"))
    from datetime import timedelta
    cutoff = (date(y, m, d) - timedelta(days=6)).isoformat()
    window = [p for p in pts if p["date"] >= cutoff] or pts[-2:]
    if len(window) < 2:
        p = window[-1]
        return (f'<p class="spark-note">Trend: one dated read so far, '
                f'{short_date(p["date"])} at {num(p["score"], 1)}. The 7-day line '
                f'builds as new reads land.</p>')
    if len(window) < 5:
        svg = mood_dots_svg(window)
    else:
        svg = line_svg([([p["score"] for p in window], "#c9a227")], height=64, domain=(0, 100))
    first = window[0]
    note = (f'Trend, past 7 days: {short_date(first["date"])} {num(first["score"], 1)} '
            f'to {short_date(last["date"])} {num(last["score"], 1)} · Scale 0 to 100 · '
            f'One point per dated read; the line grows as reads accumulate.')
    return f'{svg}<p class="spark-note">{note}</p>'


# CHANGE-ME: line colors for the year comparison chart. Gold first (the
# house accent), then the data-meaning colors, paper last for contrast.
COMPARE_COLORS = {"AMAT": "#e8b33c", "SCHD": "#45a877", "VOO": "#f4f3ec",
                  "VTI": "#7ea6c9", "VXUS": "#e88a75", "FXAIX": "#a7aabc",
                  "SMH": "#b48ec7"}


def compare_panel(history_1y, watch):
    """Every name's year on one chart, each line rebased to 100 at the
    first weekly close, so shapes compare across very different prices.
    The 21st Market Watchlist pattern, in the page's own static SVG."""
    series, legend = [], ""
    for w in watch:
        rows = (history_1y or {}).get(w["ticker"]) or []
        if len(rows) < 2:
            continue
        base = rows[0]["close"]
        norm = [c["close"] / base * 100 for c in rows]
        color = COMPARE_COLORS.get(w["ticker"], "#c9a227")
        series.append((norm, color))
        change = (rows[-1]["close"] / base - 1) * 100
        legend += (f'<div class="lg-row"><span class="swatch" style="background:{color}"></span>'
                   f'<span>{w["ticker"]}</span><b class="{cls_for(change)}">{pct(change, 1)}</b></div>')
    if len(series) < 2:
        return ""
    svg = line_svg(series, height=190, css_class="compare-svg")
    first_rows = next(iter(history_1y.values()))
    note = (f'Weekly closes, {short_date(shown_date(first_rows[0]["date"]))}, {shown_date(first_rows[0]["date"])[:4]} to '
            f'{short_date(shown_date(first_rows[-1]["date"]))}, {shown_date(first_rows[-1]["date"])[:4]}. Each line starts '
            f'at 100, so the shapes compare; the levels are not prices.')
    return (f'<h2 class="section" id="year">The past year, compared</h2>'
            f'<section class="panel">{svg}<div class="legend">{legend}</div>'
            f'<p class="spark-note">{note}</p></section>')


def year_panel(ticker, series):
    """One name's year: weekly closes with the year's change, high and
    low printed as text beside the chart."""
    if not series or len(series) < 2:
        return ""
    svg, _ = sparkline(series)
    closes = [r["close"] for r in series]
    change = (closes[-1] / closes[0] - 1) * 100
    hi_i = closes.index(max(closes))
    lo_i = closes.index(min(closes))
    note = (f'{len(series)} weekly closes: {short_date(shown_date(series[0]["date"]))}, {shown_date(series[0]["date"])[:4]} '
            f'{money(closes[0])} to {short_date(shown_date(series[-1]["date"]))}, {shown_date(series[-1]["date"])[:4]} '
            f'{money(closes[-1])} · '
            f'Year <span class="{cls_for(change)}">{pct(change, 1)}</span> · '
            f'High {money(max(closes))} on {short_date(shown_date(series[hi_i]["date"]))}, {shown_date(series[hi_i]["date"])[:4]} · '
            f'Low {money(min(closes))} on {short_date(shown_date(series[lo_i]["date"]))}, {shown_date(series[lo_i]["date"])[:4]}')
    return (f'<div class="panel"><h4>Past year</h4>{svg}'
            f'<p class="spark-note">{note}</p></div>')


def mood_panel(mood, trend_points=None):
    if not mood:
        return ""
    items = "".join(
        f'<div class="mood-item"><span class="fl">{c["label"]}</span>'
        f'<span class="fv">{num(c["value"], 1)} · {c["phase"]}</span></div>'
        for c in mood.get("components", []))
    sectors = ""
    if mood.get("hottestSector") or mood.get("coolestSector"):
        sectors = (f'<p class="mood-sectors">Hottest sector: {mood.get("hottestSector", "")} · '
                   f'Coolest sector: {mood.get("coolestSector", "")}</p>')
    weekly = pct(mood.get("weeklyChange"), 1)
    weekly_txt = f' · {weekly} this week' if weekly else ""
    trend = mood_trend_block(trend_points)
    trend_html = f'<div style="margin-top:14px">{trend}</div>' if trend else ""
    return f'''<section class="panel" aria-label="Market mood">
      <div class="mood-head"><span class="mood-phase">{mood.get("phase", "")}</span>
      <span class="mood-score">Market mood {num(mood.get("score"), 1)} of 100, {mood.get("trend", "")}{weekly_txt} · SentiSense, {short_date(mood.get("asOf", ""))}</span></div>
      <div class="mood-grid">{items}</div>{sectors}{trend_html}
    </section>'''


def alarm_panel(alarm, rates_history=None):
    """The four classic crash alarms from the Kohler reel, each with its
    current sourced reading. Values live in data/alarm-signals.json and
    refresh in the morning data pass; a failed refresh keeps the last
    reading with its date rather than blanking the panel."""
    if not alarm or not alarm.get("signals"):
        return ""
    rows = ""
    for s in alarm["signals"]:
        threshold = (f'<p class="alarm-threshold">{s["threshold"]}</p>'
                     if s.get("threshold") else "")
        chart = ""
        if "10-year" in s.get("label", "") and rates_history:
            series = rates_history.get("DGS10") or []
            if len(series) >= 2:
                svg, _ = sparkline(series)
                chart = (f'{svg}<p class="spark-note">One year of daily closes: '
                         f'{short_date(series[0]["date"])}, {series[0]["date"][:4]} '
                         f'{series[0]["close"]:.2f}% to {short_date(series[-1]["date"])}, '
                         f'{series[-1]["date"][:4]} {series[-1]["close"]:.2f}%.</p>')
        rows += (f'<div class="alarm-row"><div class="alarm-top">'
                 f'<span class="alarm-label">{s["label"]}</span>'
                 f'<span class="chip {s.get("tone", "")}">{s["status"]}</span></div>'
                 f'<p class="alarm-value">{s["value"]}</p>'
                 f'<p class="alarm-note">{s["note"]}</p>{threshold}{chart}'
                 f'<p class="alarm-asof">As of {s["asOf"]}</p></div>')
    return (f'<section class="panel" aria-label="Classic alarm signals">{rows}'
            f'<p class="spark-note">{alarm.get("sourceNote", "")}</p></section>')


def education_section(ten_year_value):
    """The new-investor guide: what the gauges mean, where money parks
    defensively, how to prepare for a crash and the resurgence, and the
    exact moves on Fidelity, Vanguard, and Empower. Static text on
    purpose (CHANGE-ME: edit here); the one live figure, the 10-year
    yield, is injected from the alarm file. Education, not advice."""
    return f'''<div style="display:grid;gap:12px">
    <section class="panel edu-card"><h4>What the gauges can and cannot tell you</h4>
      <p>Market mood measures the crowd's feelings right now. It is a thermometer for panic and euphoria, not a forecast, and it can swing in a week.</p>
      <p>The four alarms measure price and pressure instead: how expensive stocks are against earnings and against the whole economy, and how hard interest rates are pushing back. All four are lit at once right now, which is rare.</p>
      <p>Here is the catch every honest guide owes you: these gauges can stay in the red for years. Valuations looked stretched for most of the last decade while the market kept rising, and the alarms have no timing value. They argue for being prepared, never for a dated prediction.</p>
    </section>
    <section class="panel edu-card"><h4>Where money parks when it hides</h4>
      <div class="fact"><span class="fl">Cash and money market funds</span><span class="fv" style="max-width:62%;text-align:left">Aim to hold $1.00 a share, pay interest monthly, and stay available the next day. The yield floats with the Fed's rate, about 4% in December 2026, and falls when the Fed cuts.</span></div>
      <div class="fact"><span class="fl">Treasury bills, 4 to 52 weeks</span><span class="fv" style="max-width:62%;text-align:left">Lent directly to the US Treasury and bought at a discount. The short life means the price barely moves. Ladder them, some maturing every month, so cash keeps freeing up.</span></div>
      <div class="fact"><span class="fl">I Bonds</span><span class="fv" style="max-width:62%;text-align:left">US savings bonds whose rate follows inflation, bought at TreasuryDirect. Limit $10,000 a year per person electronically, and the money is locked for 12 months: a shield you set up early, not a last-minute move.</span></div>
      <div class="fact"><span class="fl">Intermediate Treasuries, 2 to 10 years</span><span class="fv" style="max-width:62%;text-align:left">The classic crash hedge when a crash arrives with falling rates, because their prices rise as yields drop. The 10-year pays {ten_year_value} today (see the alarms above).</span></div>
      <div class="fact"><span class="fl">Long Treasuries, 20 to 30 years</span><span class="fv" style="max-width:62%;text-align:left">The strongest hedge in a deflationary crash, the riskiest in an inflationary one. In 2022 stocks and long bonds fell together, because that shock was inflation. Size them with that in mind.</span></div>
      <div class="fact"><span class="fl">Not shields</span><span class="fv" style="max-width:62%;text-align:left">High-yield ("junk") bonds fall alongside stocks. Inverse and leveraged funds reset daily and are trading tools. And selling everything after the drop locks the loss in.</span></div>
    </section>
    <section class="panel edu-card"><h4>Preparing for a crash, and for the resurgence</h4>
      <ul>
        <li>Keep an emergency fund outside the market first. Money you will need within about three years does not belong in stocks at all.</li>
        <li>Write the plan down while you are calm: what you own, why, and the rule that would change it.</li>
        <li>Decide your defensive share in advance, and the trigger for moving back. The hardest trade in a crash is buying again; a written rule makes it mechanical.</li>
        <li>Keep some dry powder. Recoveries begin while the headlines are still bad, and the strongest days tend to cluster right next to the worst ones, which is why sitting out is so costly.</li>
        <li>Rebalance on a schedule or on bands (for example, when an allocation drifts five points), not on feelings.</li>
        <li>Expect the round trip. Every US crash so far has eventually been followed by new highs, but "eventually" has meant months in some cases and years in others. The shield's job is to keep you in the game, not to dodge every loss.</li>
      </ul>
    </section>
    <section class="panel edu-card"><h4>Moving money at Fidelity, Vanguard, or Empower</h4>
      <p class="plat">Fidelity (brokerage or IRA)</p>
      <ol>
        <li>For a mutual fund, use Exchange to move directly into a money market or Treasury fund in one step. For stocks and ETFs, sell, and the proceeds land in your core position.</li>
        <li>The core position is itself a government money market fund (SPAXX for most accounts, about 3.7% in mid-December 2026), so sold cash is already parked and earning.</li>
        <li>For Treasuries themselves: Trade, then Fixed Income, then T-bills at auction or on the secondary market. Auto Roll rebuys at maturity, so a ladder maintains itself.</li>
        <li>Fund orders placed before 16:00 ET get that day's price; after that, the next business day's.</li>
      </ol>
      <p class="plat">Vanguard</p>
      <ol>
        <li>Use Exchange rather than sell-then-buy to move a fund balance in one step; it prices at the next 16:00 ET close.</li>
        <li>Sale proceeds land in the settlement fund, VMFXX (Federal Money Market, about 4.0%). One exchange further, VUSXX holds Treasuries only (about 4.1%, $3,000 minimum), and its income is exempt from state income tax.</li>
        <li>For T-bills themselves: Buy and sell, then Bonds, then Treasuries, at auction with no commission or on the secondary market.</li>
      </ol>
      <p class="plat">Empower (workplace 401(k) or 403(b))</p>
      <ol>
        <li>A workplace plan has no individual T-bills to buy; you move between the funds on your plan's menu. Look for Manage investments, then a transfer of your existing balance.</li>
        <li>The defensive seats are usually a stable value fund or a money market fund, with a short-term bond fund one step less defensive. Every plan's lineup differs, so check your own menu.</li>
        <li>Moving the existing balance and redirecting future paycheck contributions are two separate elections. Set both if you mean both.</li>
        <li>Mind the fine print: transfers price at the day's close, stable value funds usually carry an equity wash rule (about 90 days in a non-competing fund before the money can move into a money market or short bond fund), and frequent-trading rules can block a quick round trip.</li>
      </ol>
      <p>Moves inside an IRA or 401(k) create no immediate tax bill. In a taxable brokerage account, selling can realize capital gains, so when in doubt, make the defensive move inside the retirement account first. Yields quoted here were checked December 16, 2026 and move daily.</p>
    </section>
    </div>'''


def price_marquee(watch, by_ticker):
    """The hub's ticker marquee carrying this page's prices: one group of
    items, duplicated for the loop, each linking to its detail section."""
    items = ""
    for w in watch:
        t = by_ticker.get(w["ticker"])
        if not t or not t.get("dataAvailable"):
            continue
        day = pct(t.get("dayChangePct"))
        items += (f'<a class="tk-item" href="#{w["ticker"].lower()}"><strong>{w["ticker"]}</strong>'
                  f'<span>{money(t.get("price"))}</span>'
                  f'<span class="{cls_for(t.get("dayChangePct"))}">{day}</span></a>'
                  f'<span class="tk-sep" aria-hidden="true">·</span>')
    if not items:
        return ""
    dup = items.replace('class="tk-item"', 'class="tk-item" tabindex="-1"')
    return (f'<div class="marquee" role="region" aria-label="Latest prices">'
            f'<span class="marquee-label">Latest</span><div class="marquee-view">'
            f'<div class="marquee-track"><span class="tk-group">{items}</span>'
            f'<span class="tk-group tk-dup" aria-hidden="true">{dup}</span>'
            f'</div></div></div>')


def market_strip_panel(strip):
    """The market around the watchlist: index levels and the VIX from
    data/market-strip.json (written by the merge script)."""
    if not strip or not strip.get("items"):
        return ""
    cells = ""
    for it in strip["items"]:
        v = it["value"]
        shown = f"{v:,.0f}" if it.get("fmt") == "index" else num(v, 1)
        cells += (f'<div class="cell"><span>{it["label"]}</span>'
                  f'<b>{shown}</b><span class="chg {cls_for(it.get("changePct"))}">'
                  f'{pct(it.get("changePct"), 1)}</span></div>')
    return (f'<section class="panel" aria-label="The market">'
            f'<p class="plat">The market · {short_date(strip.get("asOf", ""))}</p>'
            f'<div class="market-strip">{cells}</div></section>')


def overview_card(w, t, history_1y=None):
    """One overview card. t is the snapshot row, or None for a watchlist
    name with no snapshot row yet (an honest stub, never invented data)."""
    ticker, name = w["ticker"], w["companyName"]
    role = w.get("roleLabel") or ""
    role_html = f'<p class="crole">{role}</p>' if role else ""
    extras = ""
    if t is None:
        value = '<p class="nodata">Awaiting first pull</p>'
        strip = ""
    elif not t.get("dataAvailable"):
        value = '<p class="nodata">No daily price feed</p>'
        strip = ""
    else:
        day = pct(t.get("dayChangePct"))
        value = (f'<p class="price">{money(t.get("price"))}</p>'
                 f'<p class="daychg {cls_for(t.get("dayChangePct"))}">{day} today</p>')
        series = (history_1y or {}).get(ticker) or []
        # Returns strip. The board leaves some of these empty (its daily
        # window cannot always span a year), so fall back to the row's
        # own daily history for 1 mo / 3 mo, and to the weekly year
        # series for 1 yr, the same source the year panels use, so the
        # card and the detail below never disagree.
        hist = t.get("history") or []

        def ret(key, sessions=None):
            v = t.get(key)
            if v is None and sessions and len(hist) > sessions:
                v = (hist[-1]["close"] / hist[-1 - sessions]["close"] - 1) * 100
            return v

        r1y = t.get("return1y")
        if len(series) >= 2:
            r1y = (series[-1]["close"] / series[0]["close"] - 1) * 100
        cells = ""
        for label, v in (("1 mo", ret("return1m", 21)),
                         ("3 mo", ret("return3m", 63)),
                         ("1 yr", r1y)):
            shown = pct(v, 1)
            if shown:
                cells += f'<div class="cell"><span>{label}</span><b class="{cls_for(v)}">{shown}</b></div>'
        strip = f'<div class="strip">{cells}</div>' if cells else ""
        # Card extras: year sparkline, distance from the year high, the
        # NAV date for merged rows (FXAIX), and the fund's expense ratio.
        if len(series) >= 2:
            mini, _ = sparkline(series, "spark minispark")
            extras += mini
            hi = max(r["close"] for r in series)
            if t.get("price") and hi:
                dd = (t["price"] / hi - 1) * 100
                if dd <= -0.5:
                    extras += (f'<p class="ddline"><span class="{cls_for(dd)}">'
                               f'{abs(dd):.0f}% below its year high</span> '
                               f'({money(hi)})</p>')
        if t.get("dataSource") and t.get("history"):
            extras += (f'<p class="ddline">NAV as of '
                       f'{short_date(t["history"][-1]["date"])}</p>')
        if ticker in EXPENSE_RATIOS:
            extras += f'<p class="ddline">Expense ratio {EXPENSE_RATIOS[ticker]}</p>'
    return f'''<article class="card">
      <div class="chead"><h3 class="ticker"><a href="#{ticker.lower()}">{ticker}</a></h3>
      <p class="cname">{name}</p>{role_html}</div>
      <div class="cvalue">{value}{strip}{extras}</div>
      <div class="cfoot"><a href="#{ticker.lower()}">Full detail below</a></div>
    </article>'''


def detail_section(w, t, history_1y=None):
    ticker, name = w["ticker"], w["companyName"]
    role = w.get("roleLabel") or ""
    sub = f'{name} · {role}' if role else name
    if t is None:
        body = ('<div class="dgrid"><div class="panel"><h4>Status</h4>'
                '<p class="signal">New to the watchlist. Figures land with the next data pull.</p>'
                '</div></div>')
        return (f'<section class="detail" id="{ticker.lower()}"><h3>{ticker}</h3>'
                f'<p class="dsub">{sub}</p>'
                f'<details class="dd"><summary class="dd-sum">Full detail</summary>{body}</details>'
                '<p class="backtop"><a href="#top">Back to top</a></p></section>')
    if not t.get("dataAvailable"):
        note = t.get("unavailableNote") or "No figures are available for this name."
        body = (f'<div class="dgrid"><div class="panel"><h4>Status</h4>'
                f'<p class="signal">{note}</p></div></div>')
        return (f'<section class="detail" id="{ticker.lower()}"><h3>{ticker}</h3>'
                f'<p class="dsub">{sub}</p>'
                f'<details class="dd"><summary class="dd-sum">Full detail</summary>{body}</details>'
                '<p class="backtop"><a href="#top">Back to top</a></p></section>')

    panels = []

    # Past year (weekly closes from Drillr), first in the grid
    year = year_panel(ticker, (history_1y or {}).get(ticker) or [])
    if year:
        panels.append(year)

    # Returns and trend. The 1-year figure comes from the weekly year
    # series when it exists (same rule as the overview card), so this
    # panel and the Past year panel above it never disagree.
    series = (history_1y or {}).get(ticker) or []
    r1y = t.get("return1y")
    if len(series) >= 2:
        r1y = (series[-1]["close"] / series[0]["close"] - 1) * 100
    rows = ""
    for label, key in (("Today", "dayChangePct"), ("5 days", "return5d"), ("1 month", "return1m"),
                       ("3 months", "return3m"), ("6 months", "return6m"),
                       ("Year to date", "returnYtd")):
        v = pct(t.get(key))
        if v:
            rows += fact(label, f'<span class="{cls_for(t.get(key))}">{v}</span>')
    v = pct(r1y)
    if v:
        rows += fact("1 year", f'<span class="{cls_for(r1y)}">{v}</span>')
    rows += fact("RSI (14)", num(t.get("rsi"), 1))
    rows += fact("50-day average", money(t.get("sma50")))
    rows += fact("200-day average", money(t.get("sma200")))
    rows += fact("Expense ratio", EXPENSE_RATIOS.get(ticker))
    rows += fact("Data source", t.get("dataSource"))
    if rows:
        panels.append(f'<div class="panel"><h4>Returns and trend</h4>{rows}</div>')

    # Valuation and company figures (companies only; funds skip cleanly)
    rows = ""
    rows += fact("Market cap", big_money(t.get("marketCap")))
    rows += fact("P/E (trailing)", num(t.get("peTtm"), 1))
    rows += fact("P/E (forward)", num(t.get("peFwd"), 1))
    rows += fact("Dividend yield", (pct(t.get("dividendYieldPct")) or "").lstrip("+") or None)
    rows += fact("Revenue growth", pct(t.get("revenueGrowthPct"), 1))
    rows += fact("EPS growth", pct(t.get("epsGrowthPct"), 1))
    rows += fact("Gross margin", (pct(t.get("grossMarginPct"), 1) or "").lstrip("+") or None)
    rows += fact("Net margin", (pct(t.get("netMarginPct"), 1) or "").lstrip("+") or None)
    if rows:
        panels.append(f'<div class="panel"><h4>Valuation and figures</h4>{rows}</div>')

    # Analyst view
    if t.get("consensus") or t.get("ptConsensus"):
        rows = ""
        counts = ""
        if t.get("totalAnalysts"):
            counts = (f'{t.get("buyCount", 0)} buy · {t.get("holdCount", 0)} hold · '
                      f'{t.get("sellCount", 0)} sell of {t["totalAnalysts"]}')
        rows += fact("Consensus", t.get("consensus"))
        rows += fact("Analysts", counts or None)
        rows += fact("Target (consensus)", money(t.get("ptConsensus")))
        rows += fact("Target range", (f'{money(t.get("ptLow"))} to {money(t.get("ptHigh"))}'
                                       if t.get("ptLow") and t.get("ptHigh") else None))
        panels.append(f'<div class="panel"><h4>Analyst view</h4>{rows}</div>')

    # Sentiment (SentiSense, on-demand reads only)
    s = t.get("senti") or {}
    if s.get("covered"):
        rows = ""
        if s.get("ratingLetter"):
            rows += fact("SentiSense rating",
                         f'{s["ratingLetter"]} · {num(s.get("ratingScore"), 1)} of 100 · '
                         f'{num(s.get("ratingPercentile"), 0)}th percentile')
        rows += fact("Sentiment", (f'{s.get("sentimentLabel", "")} '
                                   f'({num(s.get("sentimentLatest"), 2)} latest, '
                                   f'{num(s.get("sentimentAvg30d"), 2)} 30-day average)').strip()
                     if s.get("sentimentLabel") else None)
        rows += fact("Score trend", s.get("scoreTrend"))
        rows += fact("Options put/call", num(s.get("optionsPutCall")))
        rows += fact("Options IV rank", num(s.get("optionsIvRank"), 0))
        rows += fact("Next earnings", (pretty_date(s["nextEarningsDate"])
                                        if s.get("nextEarningsDate") else None))
        rows += fact("Next EPS estimate", money(s.get("nextEpsEstimate")))
        rows += fact("Last EPS surprise", pct(s.get("lastEpsSurprisePct")))
        signal = f'<p class="signal">{s["topSignal"]}</p>' if s.get("topSignal") else ""
        panels.append(f'<div class="panel"><h4>Sentiment</h4>{signal}{rows}</div>')

    # Price history (daily sessions), only when the year view is absent
    if not year:
        svg, note = sparkline(t.get("history") or [])
        if svg:
            panels.append(f'<div class="panel"><h4>Price history</h4>{svg}'
                          f'<p class="spark-note">{note}</p></div>')

    # News
    news = t.get("news") or []
    if news:
        items = ""
        for n in news:
            items += (f'<li><p class="ntitle">{n.get("title", "")}</p>'
                      f'<p class="nmeta">{n.get("source", "")} · {short_date(n.get("date", ""))}</p>'
                      f'<p class="nsum">{n.get("summary", "")}</p></li>')
        panels.append(f'<div class="panel"><h4>Latest news</h4><ul class="news">{items}</ul></div>')

    price_line = f'{money(t.get("price"))} · <span class="{cls_for(t.get("dayChangePct"))}">{pct(t.get("dayChangePct"))} today</span>'
    return (f'<section class="detail" id="{ticker.lower()}"><h3>{ticker}</h3>'
            f'<p class="dsub">{sub}</p>'
            f'<p class="dsub">{price_line}</p>'
            f'<details class="dd"><summary class="dd-sum">Full detail</summary>'
            f'<div class="dgrid">{"".join(panels)}</div></details>'
            '<p class="backtop"><a href="#top">Back to top</a></p></section>')


def main():
    global AS_OF_DATE
    data = json.load(open(DATA_FILE))
    snap = data["snapshot"]
    AS_OF_DATE = snap.get("asOfDate")
    watch = sorted(data["watchlist"], key=lambda w: w["ticker"])
    by_ticker = {t["ticker"]: t for t in snap["tickers"]}

    history_1y = load_sidecar(HISTORY_1Y_FILE) or {}
    mood_history = load_sidecar(MOOD_HISTORY_FILE) or []
    alarm = load_sidecar(ALARM_FILE) or {}
    strip_data = load_sidecar(MARKET_STRIP_FILE) or {}
    rates_history = load_sidecar(RATES_HISTORY_FILE) or {}
    ten_year = next((s["value"] for s in alarm.get("signals", [])
                     if "10-year" in s.get("label", "")), "about 4.9%")

    cards = "".join(overview_card(w, by_ticker.get(w["ticker"]), history_1y)
                    for w in watch)
    details = "".join(detail_section(w, by_ticker.get(w["ticker"]), history_1y)
                      for w in watch)
    marquee_html = price_marquee(watch, by_ticker)
    strip_html = market_strip_panel(strip_data)
    compare_html = compare_panel(history_1y, watch)
    alarm_html = alarm_panel(alarm, rates_history)
    alarm_block = (f'\n  <h2 class="section" id="alarms">Classic alarm signals</h2>\n  {alarm_html}'
                   if alarm_html else "")
    edu_html = education_section(ten_year)
    nav_links = '<a href="#mood">Mood</a>'
    if alarm_html:
        nav_links += '<a href="#alarms">Alarms</a>'
    nav_links += '<a href="#overview">Overview</a>'
    if compare_html:
        nav_links += '<a href="#year">Year</a>'
    nav_links += '<a href="#guide">Guide</a><a href="#detail">Detail</a>'
    nav_html = f'<nav class="jumpnav" aria-label="Page sections">{nav_links}</nav>'
    asof = pretty_date(snap["asOfDate"])
    session = snap.get("sessionLabel", "")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Stocks · Northbrand Collective</title>
<meta name="description" content="The Northbrand stocks page: the watchlist in alphabetical order with closing prices, returns, trend, analyst and sentiment detail for each name.">
<style>{CSS}</style>
</head>
<body id="top">
<div class="wrap">
  <header>
    <p class="eyebrow"><a href="https://northbrand.net">Northbrand Collective</a></p>
    <h1>Stocks</h1>
    <hr class="rule">
    <!-- CHANGE-ME: figures come from the snapshot named in build.py;
         this stamp and the footer credit move with the data. -->
    <p class="stamp">{session} · Data via Drillr, sentiment via SentiSense</p>
    <p class="refresh-note">Not a live feed. This page refreshes three times each weekday, at 08:50, 11:50, and 15:20 Central.</p>
    <p class="intro">This page tracks the six stocks and funds I follow. Prices and a year of history for each, four classic crash warning signs, and a short guide for new investors on getting through a market drop.</p>
  </header>
  {marquee_html}
  {nav_html}
  {strip_html}

  <h2 class="section" id="mood">Market mood</h2>
  {mood_panel(snap.get("marketMood"), mood_history)}{alarm_block}

  <h2 class="section" id="overview">Overview</h2>
  <div class="grid">{cards}</div>
  {compare_html}

  <h2 class="section" id="guide">For new investors</h2>
  {edu_html}

  <h2 class="section" id="detail">Detail</h2>
  <div class="expand-row"><button type="button" onclick="setAllDetails(true)">Expand all</button><button type="button" onclick="setAllDetails(false)">Collapse all</button></div>
  {details}

  <footer>
    <p class="credit">Closing data from Drillr and SentiSense as of {asof}. Alarm readings: FRED (Federal Reserve Bank of St. Louis), Robert Shiller's dataset, and Federal Reserve Z.1 with BEA data. Education only, not investment advice.</p>
    <p class="lockup">A Northbrand Collective project · <a href="https://northbrand.net">northbrand.net</a></p>
  </footer>
</div>
<script>
function setAllDetails(open) {{ document.querySelectorAll('details.dd').forEach(function (d) {{ d.open = open; }}); }}
function openFromHash() {{
  var id = location.hash.slice(1); if (!id) return;
  var s = document.getElementById(id); if (!s) return;
  var d = s.querySelector('details.dd'); if (d) d.open = true;
}}
window.addEventListener('hashchange', openFromHash);
document.querySelectorAll('a[href^="#"]').forEach(function (a) {{
  a.addEventListener('click', function () {{
    var s = document.getElementById(a.getAttribute('href').slice(1));
    if (s) {{ var d = s.querySelector('details.dd'); if (d) d.open = true; }}
  }});
}});
openFromHash();
</script>
</body>
</html>
"""
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"built {OUT_FILE}: {len(html)} chars, {len(watch)} names")


if __name__ == "__main__":
    main()
