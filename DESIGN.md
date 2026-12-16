# Stocks page (stocks.northbrand.net) — DESIGN.md

## 1. Theme
Northbrand DNA governs: near-black glass, gold accent, serif display.
Master tokens and the footer lockup live in
`~/workspace/northbrand-hub/DESIGN.md`; this file records only what is
specific to the Stocks page.

## 2. Palette
Inherited from the DNA (ink #0b0e13, panel #12161d, gold #c9a227,
gold-bright #e8b33c, paper #f4f3ec, muted #a7aabc, brick #e88a75 for
negative and high-alarm states, green #45a877 for positive). Chart line
colors (build.py COMPARE_COLORS): AMAT gold-bright, SCHD green, VOO
paper, VTI steel blue #7ea6c9, VXUS brick, FXAIX muted. Color is never
the only encoding: every line's year change prints in the legend.

## 3. Typography
Inherited: Georgia serif display for headings and the big figures,
system sans for body and data. Uppercase letter-spaced labels are the
pinned Northbrand pattern (waived in design-tool audits, with reason).

## 4. Components
- Price marquee under the header (hub ticker pattern, flat band, gold
  Latest label). Classes are marquee-*; never reuse .ticker, which
  styles the detail headings (collision caused the Dec 16 pill bug).
- Sticky jump nav (Mood, Alarms, Overview, Year, Guide, Detail);
  sections carry scroll-margin-top so anchors land below it.
- Market strip under the nav: S&P 500, Nasdaq Composite, VIX with day
  changes (data/market-strip.json, written by the merge script).
- Overview cards carry a year minispark, a "percent below its year
  high" line, the NAV date on merged rows, and expense ratios.
- Alarm rows also print a "what would change this" threshold, and the
  10-year row carries a one-year sparkline of daily closes
  (data/rates-history.json).
- Market mood panel with the 7-day trend line on a fixed 0 to 100
  domain.
- Alarm rows: label, status chip (gold = watch, brick = high), big
  value, plain-language note, as-of line.
- Overview cards (A to Z), then the compared year chart, then the
  new-investor guide, then detail sections.
- Detail sections start collapsed (native details, "Full detail"),
  with Expand all / Collapse all controls; in-page links open their
  target's details.

## 5. Layout
Single column, max width 1120px, glance-first order: mood, alarms,
overview, year compared, guide, detail. Footer carries the source
credit line and the Northbrand lockup.

## 6. Depth
Flat panels with 1px line borders and the shared radius; no shadows
beyond the DNA's glass treatment on cards.

## 7. Do / Don't
- Do print every chart's figures as text beside it.
- Do keep stale or missing data as an honest stub with its date.
- Don't invent data points (mood history grows only from dated reads).
- Don't put a border or radius on the marquee band.

## 8. Responsive
Panels stack to one column under 640px; the mood grid and detail grid
collapse to one column under 760px; verify at phone width (390px)
before calling a change done.

## 9. Agent prompt guide
Edit through build.py and the data sidecars, never by hand-editing
index.html. After any build, run the structural checks in the publish
jobs (doctype, closing html, prices present, no false stubs), the
Impeccable detector, and a phone-width screenshot pass.
