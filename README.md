# Northbrand Stocks

The public stocks page for the Northbrand Collective: https://stocks.northbrand.net

A dark Northbrand data page mirroring Brandon's Stocks board: market mood,
an overview card per watchlist name (A to Z), and a full detail section per
name (returns, trend, valuation, analyst view, sentiment, price history,
news). Figures come from Drillr closes and SentiSense sentiment, exactly as
the board's snapshot records them; names with no feed or no pull yet show an
honest stub instead of invented figures.

## Layout

- `build.py` — the generator. Reads a saved board snapshot plus three
  sidecar files and writes the page.
- `merge_fxaix.py` — fills the FXAIX row from Fidelity's published NAV
  (via Yahoo Finance); Drillr carries no mutual funds.
- `data/snapshot-YYYY-MM-DD.json` — snapshot exports in the shape
  `{"snapshot": ..., "watchlist": [...], "spaceSavedAt": ...}`.
  The one named by `DATA_FILE` in `build.py` is the page's source.
- `data/history-1y.json` — one year of weekly closes per name (Drillr;
  FXAIX from the merge script), feeding the Past year panels and the
  compared chart.
- `data/mood-history.json` — dated Market Mood reads (SentiSense via the
  board), feeding the 7-day mood trend line. Grows one point per dated
  read; never backfilled or invented.
- `data/alarm-signals.json` — the four classic crash alarms (10-year
  yield and policy rate from FRED via Drillr, Shiller CAPE, Buffett
  Indicator from Fed Z.1 and BEA), each with value, status, and as-of.
- `refresh-log.md` — one line per publish run.
- `index.html` — the built page (the deploy artifact).

## Refresh (automated, weekdays)

Board pulls (Stocks Space `refreshstocks` action): 08:35, 11:35, and
15:05 CT (`stocks-open-refresh`, `stocks-midday-refresh`,
`stocks-close-refresh`). Page publishes follow at 08:50, 11:50, and
15:20 CT (`stocks-page-open`, `stocks-page-midday`, `stocks-page-close`):
export the board snapshot, run the FXAIX merge, append any new mood
point, rebuild, verify, deploy, archive to GitHub. The close publish
also refreshes the alarm signals and the year of weekly closes.
SentiSense is never called by a schedule; it stays on-demand only.
Manual refresh is the same steps by hand: getstocks export, merge,
build, stage `index.html` into `~/workspace/cloudflare-sites/stocks/`,
deploy the `stocks` Cloudflare Pages project.

## Facts

- Cloudflare Pages project `stocks` (subdomain stocks-adf.pages.dev),
  custom domain stocks.northbrand.net, DNS CNAME in the northbrand.net zone.
- northbrand.net/stocks 301-redirects here via the zone's
  "Northbrand short links" ruleset, alongside /weekend, /cfb, and the rest.
- Design follows the Northbrand DNA in `~/workspace/northbrand-hub/DESIGN.md`.
