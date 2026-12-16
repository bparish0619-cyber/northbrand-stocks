# Northbrand Stocks

The public stocks page for the Northbrand Collective: https://stocks.northbrand.net

A dark Northbrand data page mirroring Brandon's Stocks board: market mood,
an overview card per watchlist name (A to Z), and a full detail section per
name (returns, trend, valuation, analyst view, sentiment, price history,
news). Figures come from Drillr closes and SentiSense sentiment, exactly as
the board's snapshot records them; names with no feed or no pull yet show an
honest stub instead of invented figures.

## Layout

- `build.py` — the generator. Reads a saved board snapshot and writes the page.
- `data/snapshot-YYYY-MM-DD.json` — snapshot exports in the shape
  `{"snapshot": ..., "watchlist": [...]}`. The newest one is the page's source.
- `index.html` — the built page (the deploy artifact).

## Refresh

1. Pull the board's current snapshot (the Stocks Space `getstocks` action).
2. Save it as `data/snapshot-<date>.json` in the shape above.
3. Point `DATA_FILE` in `build.py` at it (marked CHANGE-ME).
4. Run `~/workspace/tools/zyra-venv/bin/python build.py`.
5. Stage `index.html` into `~/workspace/cloudflare-sites/stocks/` and deploy
   the `stocks` Cloudflare Pages project.

## Facts

- Cloudflare Pages project `stocks` (subdomain stocks-adf.pages.dev),
  custom domain stocks.northbrand.net, DNS CNAME in the northbrand.net zone.
- northbrand.net/stocks 301-redirects here via the zone's
  "Northbrand short links" ruleset, alongside /weekend, /cfb, and the rest.
- Design follows the Northbrand DNA in `~/workspace/northbrand-hub/DESIGN.md`.
