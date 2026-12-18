# Priority 8 · Experiment Plan: Historical ETF Shares Outstanding

**Written prior to comparing any new share-based cap estimates against archived scanner `market_cap`.** Never fit or back-solve share counts by dividing scanner `market_cap` by price.

## 1. Sample Definition and Reconciliation

1. **Primary development sample (27 candidate-days across 17 conventional ETFs):**
   - Start from the 72 archived pre-09:20 ET scanner boards (`2026-07-22` through `2026-12-15`, 886 candidate-days across 297 tickers) assembled by `boards.archive()` and `boards.annotate()`.
   - Reconcile all 57 `listing == 'ETF'` candidate-days into:
     - **30 trust appearances (7 tickers):** `GLD` (7), `GLDM` (3), `IAU` (3), `IBIT` (5), `PHYS` (3), `PSLV` (6), `SLV` (3) — already evaluated via dated trust filings (`10-Q`/`10-K`/`6-K`) in Priority 5 (`coverage45.py`).
     - **27 conventional ETF appearances (17 tickers):** `BAI` (1), `EEM` (1), `EWZ` (3), `GDX` (5), `QLD` (1), `QQQM` (1), `SMH` (2), `SOXL` (2), `SOXX` (2), `TLH` (1), `TLT` (1), `VGT` (1), `XBI` (1), `XLE` (2), `XLF` (1), `XLK` (1), `XLP` (1).
   - Every evaluation metric preserves **all 27 candidate-days** in the denominator; unresolved rows are never dropped from coverage accounting.
2. **Separate scope fixture (December 11 rehearsal universe):**
   - `prob_model/task4/p6/data/rehearsal/universe_schwab_c76989a6.parquet` and `scan_20261211_0852.csv` (`1,136` universe rows, `230` `is_etf=True`: `223` `fund_units_unknown` + `7` trusts).
   - Used strictly to characterize sponsor family distribution and missing-family scope separately from the 27-row recall/error experiment.

## 2. Source Hierarchy and Strict Valuation-Track Separation

Three distinct valuation quantities are tracked separately and never mixed silently:

1. **Track 1A — Direct Listed-Class Share Counts, Point-in-Time (SEC `N-CSR` / `N-CSRS`):**
   - Primary regulatory source: `Statement of Assets and Liabilities` (or audited/semi-annual `Shares outstanding`) in SEC Form `N-CSR`, `N-CSRS`, and `/A` amendments on EDGAR.
   - **Class-identity rule:** Verify exact fund series/name and ticker (`dei:TradingSymbol` in OEF iXBRL plus financial-statement column/table header). Confirm share class count from N-PORT `headerData/classId`:
     - Single-class funds (`len(classIds) == 1`): 16 of 17 tickers (`BAI`, `EEM`, `EWZ`, `GDX`, `QLD`, `QQQM`, `SMH`, `SOXL`, `SOXX`, `TLH`, `TLT`, `XBI`, `XLE`, `XLF`, `XLK`, `XLP`).
     - Multi-class funds (`len(classIds) > 1`): `VGT` (`C000012226` Admiral Shares `VITAX` vs `C000012227` ETF Shares `VGT`). Require explicit extraction of the listed **ETF Shares** class only (`missing_class_identity` if unavailable).
   - **Publication availability rule:** Require `reportDate <= filingDate < refresh` (strictly earlier EDGAR filing calendar date; same-day date-only filings such as `QQQM`'s `2026-11-06` N-CSR are excluded even if pre-open `acceptanceDateTime` exists, and checked only in sensitivity).
   - **Freshness (stale-data) rule:** Require `0 < (refresh - reportDate).days <= 180` calendar days, matching the 180-day limit in `pilot.py`, `coverage72.py`, and `coverage45.py`. Filings older than 180 days are abstained as `stale_units` in the primary rule and reported separately in an unbounded-staleness sensitivity check.
   - **Duplicate/revision rule:** Multiple filings for the same `(symbol, reportDate, filingDate)` must agree on share count or abstain (`duplicate_or_revised_conflict`); pre-refresh amendments (`/A`) supersede original filings for the same `reportDate`.

2. **Track 1B — Direct Listed-Class Share Counts, Exploratory Sponsor Daily Archives:**
   - Sources with confirmed public historical daily `Shares Outstanding` downloads:
     - **State Street / SSGA (`XBI`, `XLE`, `XLF`, `XLK`, `XLP`):** `https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-{ticker}.xlsx` (columns `Date`, `NAV`, `Shares Outstanding`, `Total Net Assets`).
     - **ProShares (`QLD`):** `https://accounts.profunds.com/etfdata/ByFund/QLD-historical_nav.csv` (columns `Date`, `NAV`, `Shares Outstanding (000)`, `Assets Under Management`).
   - **Exploratory classification:** Current sponsor downloads omit immutable row-level first-publication timestamps and revision histories (and ProShares retrospectively adjusts historical rows across splits). Track 1B is therefore kept strictly exploratory (`publication_time_unverified`) and cross-checked against SEC `N-CSR` on overlapping period ends.
   - **Measurement date & lag rule:** Select `Date == t-2` (two trading sessions before `refresh`, matching the price date and preceding `refresh` by ~41 hours); fallback only to the most recent prior trading day within `[t-5, t-2)` if `t-2` is missing, flagging `stale_units` beyond 5 trading days. Never read `refresh` or future dates.
   - **Other sponsors documented as lacking public point-in-time historical share downloads:**
     - **iShares (`BAI`, `EEM`, `EWZ`, `SOXX`, `TLH`, `TLT`):** `/latest-holdings.csv`, `get-product-data` (`keyFundFacts`, `fundHeader`) expose current snapshot only (`HTTP 400` when `asOfDate` is passed to `keyFundFacts`/`fundHeader`; `component=holdings&asOfDate=...` omits `sharesOutstanding`).
     - **VanEck (`GDX`, `SMH`):** `FundDatasetBlock/Get` exposes current `Shares Outstanding` only; holdings `.xlsx` omits ETF share counts.
     - **Invesco (`QQQM`):** `dng-api.invesco.com` `/prices` and `/holdings/fund` ignore `asOfDate` and return current `sharesOutstanding` only (though `/navs` returns daily historical NAV).
     - **Vanguard (`VGT`):** `gn-funds-profile` embeds current `shareClassTotalNetAssets` and 1-month NAV history only; no public historical shares download.
     - **Direxion (`SOXL`):** Public product pages return HTTP `403` behind Cloudflare anti-bot challenge (`cf-mitigated: challenge`); left untouched.

3. **Track 1A∪1B — Combined Direct Class Counts (Descriptive Union):**
   - Primary `1A` preferred where eligible; `1B` used as exploratory fallback where `1A` is missing or stale. Each row preserves its exact source track (`N-CSR_PIT` vs `SPONSOR_EXPLORATORY`) and exploratory flag.

4. **Track 2 — Derived Assets-Divided-by-NAV (`N-PORT netAssets / Historical NAV` × `t-2 Price`):**
   - For verified **single-class** ETFs (`len(classIds) == 1`) with eligible pre-refresh SEC `N-PORT` `netAssets` (`<= 180` days) AND a public first-party historical NAV on `N-PORT` `repPdDate` (`Invesco` `/navs` for `QQQM`, `SSGA` `navhist`, `ProShares` `historical_nav.csv`):
     `derived_shares = NPORT_netAssets / NAV(repPdDate)`
   - Multi-class funds (`VGT`) are explicitly abstained (`multi_class_pooled`) because `N-PORT` `netAssets` pools `Admiral` and `ETF` classes.
   - Single-class funds without a public historical NAV download on `repPdDate` (`iShares`, `VanEck`, `Direxion`) are coded `missing_nav_for_nport`.

5. **Track 3 — Prior `N-PORT` Series Net Assets Baseline (`coverage45.py`):**
   - Matched-row baseline using series `netAssets` directly without multiplying by `t-2` price.

## 3. Price Denominator, Calendar, and Split Alignment Policy

1. **Calendar and `t-2` selection:**
   - Compute `t-2 = mcal.prior_session(mcal.prior_session(refresh))` using `orb_scanner.mcal.prior_session()` (NYSE calendar including half-days, identical to `coverage72.py` and `coverage45.py`).
2. **Price source and separate comparison labeling:**
   - Because Alpaca SIP raw daily bars (`sources.daily`) require credentials in `key.txt` (out-of-bounds for Priority 8), the comparable price experiment uses the permitted local cached **Schwab `data/cache/schwab/daily_bars/{symbol}.parquet`** (`close > 0`, `volume > 0` on `t-2`), explicitly labeled as a **separate cached-Schwab-bar comparison** from the original Alpaca raw SIP convention.
   - Cross-check `daily_bars.close` on `t-2` against raw `quote_prior_close` from `output/scan_*.csv` on `mcal.next_session(t-2)` wherever an archived pre-09:20 scan exists and `t-1` is not an ex-dividend day.
3. **Split alignment policy:**
   - Verify 2026 splits across all 17 ETFs via SEC Form `497`/`N-CSR` disclosures and `daily_bars` vs `scan_*.csv` `quote_prior_close` ratios:
     - `SOXX`: 3-for-1 forward split effective `2026-11-05` (SEC Form 497 `0001193125-26-430480`, filed `2026-10-23`). Cached `daily_bars/SOXX.parquet` holds raw pre-split bars through `2026-10-01` and post-Nov-5 split-adjusted bars from `2026-10-02` through `2026-11-04`. For `t-2` in `[2026-10-02, 2026-11-04]`, recover raw `t-2` close as `daily_bars.close * 3` (`582.82` on `2026-10-07`, matching `scan_20261008_0852.csv`; `450.41` on `2026-11-04`).
     - `VGT`: 8-for-1 forward split effective `2026-04-21` (before `2026-08-31` N-CSR and `2026-11-20` refresh; both shares and `t-2` price are post-split).
     - `QLD`: 2-for-1 forward split effective `2025-11-20` (no 2026 splits; ProShares CSV and `t-2` price share the post-2025-11-20 basis).
     - `XLK`/`XLE`: 2-for-1 forward splits effective `2025-12-04`/`2025-12-05` (prior to 2026 sample; SSGA `navhist` verified unadjusted as-traded).
   - Never mix split-adjusted prices with unadjusted shares (or vice versa); abstain (`unresolved_split`) if split basis is unverified. Never infer a missing close from `market_cap`.

## 4. Fallback, Error Metrics, and Sensitivity Plan

- **Floor & threshold rule:** `estimated_cap >= 10_000_000_000` (inclusive `>=` per `config/default.yaml` `universe.market_cap_min`).
- **Metrics per track:**
  - Candidate-day coverage (`k / 27`) and distinct ticker coverage (`t / 17`).
  - Freshness distribution (calendar/trading days from measurement date to `refresh`).
  - Complete unknown breakdown by explicit reason code.
  - Absolute relative error on matched estimable rows: `abs(est_cap / market_cap - 1)` summarized by `median`, `p95`, and per-ticker median.
  - Threshold disagreements (`est_cap < $10B` among archived passes; noting known passes alone cannot measure false additions).
  - Sensitivity around the floor at `$8B, $9B, $10B, $11B, $12B`, plus sensitivity to removing the 180-day `N-CSR` freshness limit and excluding same-day filings.
  - Matched-row comparison against prior `N-PORT` `netAssets` (`coverage45.py`), and focused forensic walkthroughs of `XBI`, `SOXX`, `EWZ`, `VGT`, `BAI`, and `GDX`.

## 5. Recorded Source Versions and Hashes

- **Repository commit:** `3782878a3205b5bbac25071097c2b749a280885a`
- **Pinned files (SHA-256):**
  - `config/default.yaml`: `e10bb08a974133426a0fce500118e0117714604ca49325087817cafa63afc0f8` (5,887 bytes)
  - `src/orb_scanner/mcal.py`: `21e6d33410dc840ffa234e0bc8e87d99e02d0155d0491079af973d5f1b803097` (4,303 bytes)
  - `src/orb_scanner/providers/schwab.py`: `6be23ef2516bd61e4b2929ba09bfcf4d2770d8f61363592dd8b5eb2e6353ee18` (11,928 bytes)
  - `prob_model/task4/boards.py`: `fee878bfaeb45ac9ee745eb263aa9ad719a9afaee447e8cdb76b4548e16b32ce` (2,425 bytes)
  - `prob_model/task4/fund_series.py`: `1d9833e4d69f57d05b1f9713ff75bc62fbb09009511e5cd91afac28d38b9629b` (2,008 bytes)
  - `prob_model/task4/coverage45.py`: `8044fb3cf77025ab92f1a0275c9a016d0bea5c3652969de54f64c5585e41e675` (4,724 bytes)
  - `prob_model/task4/coverage72.py`: `9535f870cd4da7fc9f4dc05fe847fc61799213083488fb54960479eb97de14c8` (6,138 bytes)
  - `prob_model/task4/filing_sources.csv`: `bed3dc5661c735afd1adbbe6bbc22cb6942aeac26a081a5c221a1d4869a8a9a5` (14,781 bytes)
  - `prob_model/task4/incremental_coverage.csv`: `f4ea30ea35838c400204a370232450bdc51af8d5b20eb6a6bf24e4c3d7eb52eb` (1,536 bytes)
  - `prob_model/task4/unit_evidence.csv`: `31e3a4b4ee00bd8566c157f232ac3c6b99cf56fdf6fcd632bdff46a742b8f761` (1,908 bytes)
  - `prob_model/task4/p6_capacity.py`: `1d498ab44f07a58cfe0d1dedcab8a20db5cbdce847639132b4bf152265e7ab5b` (1,265 bytes)
  - `prob_model/task4/p6/data/rehearsal/universe_schwab_c76989a6.parquet`: `1c8c346f22d5a4be704161ec04ac9c0dcb404123542b871ea0370da5053adaa3` (50,508 bytes)
  - `prob_model/task4/p6/data/rehearsal/scan_20261211_0852.csv`: `c4a700affc6dbc4c2b88dca6e722048659714254dceda1f006dd726cab30b8a9` (166,387 bytes)
- Raw downloaded sponsor and SEC fixture SHA-256 hashes and retrieval timestamps will be recorded automatically in `prob_model/task4/p8/manifest.json`.
