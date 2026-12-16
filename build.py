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
DATA_FILE = os.path.join(HERE, "data", "snapshot-2026-12-15.json")
OUT_FILE = os.path.join(HERE, "index.html")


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
"""


# ---------- section builders ----------

def sparkline(history):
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
    svg = (f'<svg class="spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" '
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


def mood_panel(mood):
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
    return f'''<section class="panel" aria-label="Market mood">
      <div class="mood-head"><span class="mood-phase">{mood.get("phase", "")}</span>
      <span class="mood-score">Market mood {num(mood.get("score"), 1)} of 100, {mood.get("trend", "")}{weekly_txt} · SentiSense, {short_date(mood.get("asOf", ""))}</span></div>
      <div class="mood-grid">{items}</div>{sectors}
    </section>'''


def overview_card(w, t):
    """One overview card. t is the snapshot row, or None for a watchlist
    name with no snapshot row yet (an honest stub, never invented data)."""
    ticker, name = w["ticker"], w["companyName"]
    role = w.get("roleLabel") or ""
    role_html = f'<p class="crole">{role}</p>' if role else ""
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
        cells = ""
        for label, key in (("1 mo", "return1m"), ("3 mo", "return3m"), ("1 yr", "return1y")):
            v = pct(t.get(key), 1)
            if v:
                cells += f'<div class="cell"><span>{label}</span><b class="{cls_for(t.get(key))}">{v}</b></div>'
        strip = f'<div class="strip">{cells}</div>' if cells else ""
    return f'''<article class="card">
      <div class="chead"><h3 class="ticker"><a href="#{ticker.lower()}">{ticker}</a></h3>
      <p class="cname">{name}</p>{role_html}</div>
      <div class="cvalue">{value}{strip}</div>
      <div class="cfoot"><a href="#{ticker.lower()}">Full detail below</a></div>
    </article>'''


def detail_section(w, t):
    ticker, name = w["ticker"], w["companyName"]
    role = w.get("roleLabel") or ""
    sub = f'{name} · {role}' if role else name
    if t is None:
        body = ('<div class="dgrid"><div class="panel"><h4>Status</h4>'
                '<p class="signal">New to the watchlist. Figures land with the next data pull.</p>'
                '</div></div>')
        return (f'<section class="detail" id="{ticker.lower()}"><h3>{ticker}</h3>'
                f'<p class="dsub">{sub}</p>{body}'
                '<p class="backtop"><a href="#top">Back to top</a></p></section>')
    if not t.get("dataAvailable"):
        note = t.get("unavailableNote") or "No figures are available for this name."
        body = (f'<div class="dgrid"><div class="panel"><h4>Status</h4>'
                f'<p class="signal">{note}</p></div></div>')
        return (f'<section class="detail" id="{ticker.lower()}"><h3>{ticker}</h3>'
                f'<p class="dsub">{sub}</p>{body}'
                '<p class="backtop"><a href="#top">Back to top</a></p></section>')

    panels = []

    # Returns and trend
    rows = ""
    for label, key in (("Today", "dayChangePct"), ("5 days", "return5d"), ("1 month", "return1m"),
                       ("3 months", "return3m"), ("6 months", "return6m"),
                       ("Year to date", "returnYtd"), ("1 year", "return1y")):
        v = pct(t.get(key))
        if v:
            rows += fact(label, f'<span class="{cls_for(t.get(key))}">{v}</span>')
    rows += fact("RSI (14)", num(t.get("rsi"), 1))
    rows += fact("50-day average", money(t.get("sma50")))
    rows += fact("200-day average", money(t.get("sma200")))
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

    # Price history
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
            f'<div class="dgrid">{"".join(panels)}</div>'
            '<p class="backtop"><a href="#top">Back to top</a></p></section>')


def main():
    data = json.load(open(DATA_FILE))
    snap = data["snapshot"]
    watch = sorted(data["watchlist"], key=lambda w: w["ticker"])
    by_ticker = {t["ticker"]: t for t in snap["tickers"]}

    cards = "".join(overview_card(w, by_ticker.get(w["ticker"])) for w in watch)
    details = "".join(detail_section(w, by_ticker.get(w["ticker"])) for w in watch)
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
    <p class="intro">The watchlist, A to Z, with the full board behind each name: returns, trend, valuation, analyst view, sentiment, price history, and the latest news.</p>
  </header>

  <h2 class="section">Market mood</h2>
  {mood_panel(snap.get("marketMood"))}

  <h2 class="section">Overview</h2>
  <div class="grid">{cards}</div>

  <h2 class="section">Detail</h2>
  {details}

  <footer>
    <p class="credit">Closing data from Drillr and SentiSense as of {asof}. Information only, not investment advice.</p>
    <p class="lockup">A Northbrand Collective project · <a href="https://northbrand.net">northbrand.net</a></p>
  </footer>
</div>
</body>
</html>
"""
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"built {OUT_FILE}: {len(html)} chars, {len(watch)} names")


if __name__ == "__main__":
    main()
