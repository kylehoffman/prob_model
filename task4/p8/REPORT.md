# Priority 8 · Historical ETF Shares Outstanding Evaluation

## 1. Executive Verdict

**SEC EDGAR `N-CSR` / `N-CSRS` filings (`Track 1A`) provide exact, auditable, point-in-time listed-class ETF share counts (`median` relative error `2.001%` vs `10.606%` on matched `N-PORT` net assets) and resolve multi-class pooling (`VGT` error drops from `27.386%` to `2.135%`), but semi-annual cadence restricts strict `<=180`-day pre-refresh coverage to `8/27` (`29.63%`) candidate-days and `8/17` tickers.**

**Public first-party daily sponsor archives (`Track 1B`: State Street SPDR `navhist` XLSX and ProShares `historical_nav.csv`) achieve near-zero valuation error (`median 0.047%`, `p95 5.091%`, resolving `XBI` `$10.68B >= $10B`), but lack immutable row-level publication timestamps and cover only `7/27` (`25.93%`) candidate-days (`6/17` tickers); the remaining `11/17` tickers (`iShares`, `VanEck`, `Invesco`, `Vanguard`, `Direxion`) expose current snapshots only or gate automated scraping behind anti-bot challenges and restrictive terms.**

For **Priority 9** offline feature construction, historical ETF coverage cannot rely solely on free first-party sponsor downloads: `N-CSR`/`N-CSRS` gives legally clean PIT class shares at semi-annual lags (safe when paired with a freshness policy or licensed daily vendor shares/splits), whereas automating or retaining most sponsor websites for commercial/ML use is restricted or technically blocked (`BlackRock`, `Invesco`, `Direxion`, `ProShares`, `SSGA` legal footers), requiring explicit vendor licensing via **Priority 7**.

---

## 2. Sample Reconciliation & Cached-Price Comparison Basis

### 2.1 Primary Development Sample (`72` Boards -> `27` Conventional ETF Candidate-Days)
From the 72 archived pre-09:20 ET scanner boards (`2026-07-22` through `2026-12-15`, `886` candidate-days across `297` tickers via [boards.py](../boards.py)):
- `57` candidate-days carry `listing == 'ETF'`, reconciling cleanly via [coverage45.py](../coverage45.py) (`panel()`):
  - **`30` trust appearances (`7` tickers):** `GLD` (`7`), `GLDM` (`3`), `IAU` (`3`), `IBIT` (`5`), `PHYS` (`3`), `PSLV` (`6`), `SLV` (`3`) — already evaluated in Priority 5 via `10-Q`/`10-K`/`6-K`/`40-F`.
  - **`27` conventional ETF appearances (`17` tickers):** `BAI` (`1`), `EEM` (`1`), `EWZ` (`3`), `GDX` (`5`), `QLD` (`1`), `QQQM` (`1`), `SMH` (`2`), `SOXL` (`2`), `SOXX` (`2`), `TLH` (`1`), `TLT` (`1`), `VGT` (`1`), `XBI` (`1`), `XLE` (`2`), `XLF` (`1`), `XLK` (`1`), `XLP` (`1`).
- Every metric below preserves **all `27` candidate-days (`17` tickers)** in the denominator (`coverage.csv`).

### 2.2 Price Source, `t-2` Alignment, and Split Verification
Because live Alpaca raw SIP (`sources.daily()`) requires `prob_model/key.txt` credentials excluded from Priority 8, price observations use permitted local cached **`data/cache/schwab/daily_bars/{symbol}.parquet`** on `t-2 = mcal.prior_session(mcal.prior_session(refresh))` via `src/orb_scanner/mcal.py` and are labeled explicitly as a **separate cached-Schwab-bar comparison** from Alpaca raw SIP:
- **Coverage & liquidity:** `27/27` candidate-days have valid `t-2` bars (`close > 0`, `volume > 0`, minimum `2,822,244` shares).
- **Split-basis audit (`split_events.csv`):** Across all `27` rows with available `output/scan_{next_session(t2)}_*.csv` files (`12/27` rows), `scan.quote_prior_close / daily_bars.close` is **`1.0000` (exact match)** on `11/12` scans and **`3.0000`** on `SOXX` (`2026-10-07`: cached `close = 194.2733` vs archived raw `quote_prior_close = 582.8200`), because `SOXX` executed a 3-for-1 forward split effective `2026-11-05` ([SEC Form 497 0001193125-26-430480](https://www.sec.gov/Archives/edgar/data/1100663/000119312526430480/d156277d497.htm)) and cached `SOXX.parquet` stores post-split-adjusted closes from `2026-10-02` through `2026-11-04`. [`resolve_compatible_cap`](sources_etf.py#L323-L385) restores `adjusted_post_horizon` prices by `* 3.0` (`582.82` on `2026-10-07`, `450.41` on `2026-11-04`).
- Other 2025–2026 splits verified in SEC filings (`VGT` 8-for-1 on `2026-04-21`; `QLD` 2-for-1 on `2025-11-20`; `XLE` & `XLK` 2-for-1 on `2025-12-04`) preceded all 2026 measurement and `t-2` dates cleanly.

---

## 3. Data Source Audit, Terms, and Access Restrictions

### 3.1 SEC EDGAR Primary Regulatory Sources (`2026-12-16` / `2026-12-17`)

| Source Form / Endpoint | URL Pattern | Share Class / Units Field | Earliest Date & Cadence | Class Semantics & Split Basis | Inaccessible / Gaps & Terms |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`N-CSR` / `N-CSRS` Statement of Assets and Liabilities** | `sec.gov/Archives/edgar/data/{cik}/{acc}/{doc}` + `data.sec.gov/submissions/CIK{cik}.json` | Table row `Shares outstanding` / `ETF Shares—Net Assets Applicable to X outstanding` | Annual + semi-annual (~60–65d filing lag; multi-year EDGAR depth) | **Exact listed-class share count** as-of period end (GAAP T+1 accrued basis); isolates `VGT` `ETF Shares` from `Admiral Shares`; unadjusted as-of `reportDate` | Semi-annual lag yields `stale_units` under `<=180d` (`19/27` rows). Public EDGAR fair-access: declared `User-Agent`, `<=10 req/s`; retention & ML permitted. |
| **`N-PORT-P` XML (`coverage45.py`)** | `sec.gov/Archives/edgar/data/{cik}/{acc}/primary_doc.xml` | `netAssets`, `repPdDate`, `seriesId`, `classId` list | Quarterly filings (monthly period ends) | Series-level pooled `netAssets` (TA/custodian ledger); **`len(classId) == 1`** confirms single-class (`16/17`), **`2`** confirms multi-class (`VGT`) | Omits `SharesOutstanding` directly; needs historical NAV on `repPdDate` to infer shares (`Track 2`). Same EDGAR fair-access & permitted use. |
| **SEC `N-CEN` XML** | `sec.gov/Archives/edgar/data/{cik}/{acc}/primary_doc.xml` | `<sharesOutstanding .../>`, `<creationUnitNumOfShares>` | Annual | Maps ticker -> `ClassName` -> `ClassId` cleanly (`VGT` -> `ETF Shares` -> `C000012227`); empty `<sharesOutstanding/>` tag | **No total shares outstanding** (`creationUnitNumOfShares` is only basket size, e.g. `25,000`–`100,000`). |
| **SEC OEF iXBRL & `companyfacts` JSON** | `api.sec.gov/api/xbrl/companyfacts/CIK{cik}.json` & `*_htm.xml` | `companyfacts` returns `{"facts":{}}` (`47` bytes); iXBRL lacks `SharesOutstanding` | Same as `N-CSR` | Only `us-gaap:AssetsNet` is tagged systematically in OEF `*_htm.xml`; `SharesOutstanding` requires parsing Item 7 HTML tables | Cannot replace `N-CSR` Statement of Assets and Liabilities HTML parsing. |
| **SEC Form `497` Supplements** | EDGAR submissions `form == '497'` | Text split notices (e.g. `SOXX` 3-for-1 `2026-11-05`) | Event-driven | Authoritative ex-date and split ratio pre-dating financial statements | Unstructured prose; requires event extraction or licensed corporate-action feed. |

### 3.2 ETF Sponsor Websites (`2026-12-16` / `2026-12-17`)

| Sponsor (`Sample Tickers`) | Inspected URL / Endpoint | Returned Fields & Date Span | Class & Split Semantics | Publication / Revision Policy | Terms, `robots.txt`, and ML / Retention Assessment |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **State Street / SSGA** (`XBI, XLE, XLF, XLK, XLP`) | `https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-{tkr}.xlsx` | Daily `Date`, `NAV`, `Shares Outstanding`, `Total Net Assets` (`2006-02-21`/`2006-05-31` through `2026-12-16`) | Single-class ETF shares; **unadjusted as-traded** (verified across `XLK`/`XLE` `2025-12-04` 2:1 split). Matches `N-PORT` `netAssets` to `$1` (`$0` diff across 7 checks) and differs from GAAP `N-CSR` by exact creation baskets (e.g., `XLK` `2026-03-31`: `633,261,794` vs `633,561,794`). | No per-row immutable publication timestamp or revision log (`Last-Modified: Thu, 17 Dec 2026 06:31:29 GMT`; `XBI` XLSX `core.xml` `modified: 2026-11-02T03:20:06Z` despite Dec rows). | `robots.txt` does not disallow `/library-content/products/fund-data/etfs/us/`, **but** site legal notice (`terms_ssga_terms.txt` / `terms_ssga_terms2.txt`) states *"The whole or any part of this work may not be reproduced, copied or transmitted or any of its contents disclosed to third parties without SSGA's express written consent."* Automated retention / ML use **requires clarifying or obtaining written permission**. |
| **ProShares** (`QLD`) | `https://accounts.profunds.com/etfdata/ByFund/QLD-historical_nav.csv` | Daily `Date`, `Ticker`, `NAV`, `Shares Outstanding (000)`, `Assets Under Management` (`2006-06-19` through `2026-12-16`) | ETF shares; **retrospectively split-adjusted** across historical splits (last split 2:1 on `2025-11-20`; `2026-05-29` `147,000,000` matches `2026-05-31` `N-CSR` identically). | No row-level release timestamp or restatement audit trail; historical rows rewritten on split. | `www.proshares.com/robots.txt` disallows `/api/`, `/funds/`, `/product-data/`; ProShares legal terms (`terms_proshares_terms.txt`) state *"provided for information, education and non-commercial purposes only"* and *"No permission is granted to sell, copy, publish, reproduce, distribute, modify, post, 'mirror'..."* Automated trading/ML retention **prohibited without permission**. |
| **Invesco** (`QQQM`) | `dng-api.invesco.com/cache/v1/accounts/en_US/shareclasses/46138G649/{navs,holdings/fund}` | `/navs`: daily `NAV` (`2020-10-13`..`2026-12-16`); `/holdings/fund?asOfDate=20261104`: ignored parameter (`effectiveDate: 2026-12-16`), `sharesOutstanding: None` | `/navs` gives historical NAV only; `sharesOutstanding` snapshot-only on `/prices`. | No historical shares download; only NAV history exists back to launch. | `robots.txt` disallows `/*asOfDate=`, `/*startDate=`, `/*endDate=`. Terms (`terms_invesco_terms.txt`) explicitly prohibit *"devices (including software) that are designed to provide repeated automated access"*, *"data mining, robots, or similar data gathering and extraction tools"*, and *"derivative use"*. **Prohibited for automated scraping / ML.** |
| **BlackRock / iShares** (`BAI, EEM, EWZ, SOXX, TLH, TLT`) | `ishares.com/us/products/.../1467271812596.ajax?fileType=csv` & `1521942788811.ajax?fileType=json&asOfDate=...` | `latest-holdings.csv` gives current snapshot only (`Shares Outstanding` as of `"Dec 16, 2026"`); `keyFundFacts`/`fundHeader` with `asOfDate` return HTTP 400; `holdings?asOfDate=` returns `aaData: []` and omits shares | Snapshot ETF shares only; **historical time-series unavailable** via public endpoints. | Not available publicly as time series. | `terms_blk_terms.txt` explicitly prohibits *"any robot, spider, intelligent agent, other automatic device, or manual process to search, monitor or copy"* and restricts to personal non-commercial use without written permission. **Prohibited without commercial license.** |
| **VanEck** (`GDX, SMH`) | `vaneck.com/Main/FundDatasetBlock/Get?ticker=GDX` & `/holdings/gdx.xlsx` | JSON returns current `Shares Outstanding` (`316,602,500`) only; `gdx.xlsx` has portfolio holdings (`Shares` of constituent miners), no ETF shares | Current ETF share snapshot only; **no historical shares download**. | Not available publicly as time series. | `terms_vaneck_robots.txt` mandates `Crawl-delay: 25` (`MOR`/SEO throttle) and disallows legacy `/holdings/` endpoints; lacks historical share endpoint. |
| **Vanguard** (`VGT`) | `investor.vanguard.com/investment-products/etfs/profile/vgt` | Embedded profile JSON has `hasMoreThan1ShareClass: true`, `shareClassTotalNetAssets: "$133.0 billion"` (`11/30/2026`), current `navPrice: "$101.75"` (`12/16/2026`) | Multi-class share count not exposed in historical public download. | No public historical daily shares feed discovered. | Institutional/advisor bulk feeds require paid subscription or client authentication. |
| **Direxion** (`SOXL`) | Public fund product page | Returns HTTP `403` (`cf-mitigated: challenge` Cloudflare anti-bot gate) | Left untouched (inaccessible in environment). | Unknown without human browser / vendor feed. | Anti-bot gate blocks automated access; must acquire via licensed aggregator (**Priority 7**). |

---

## 4. Valuation Results Across Strictly Separated Tracks

All metrics use cached Schwab `daily_bars` on `t-2` (`volume > 0`, split-aligned) and preserve **all `27` conventional ETF candidate-days (`17` tickers)** in the denominator ([evaluate.py](evaluate.py), [coverage.csv](coverage.csv)). Tracks are never mixed silently.

### 4.1 Primary & Sensitivity Summary Table (`n = 27` Denominator)

| Track / Policy | Est. Rows (`k/27`) | Coverage % | Tickers (`t/17`) | Unknown Breakdown | Freshness (`min / med / max` d) | Median Rel Err % | p95 Rel Err % | Max Rel Err % | `$10B` Agree (`agree / est`) |
| :--- | :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **Track 1A (`N-CSR_PIT`, `<=180d`)** | `8 / 27` | `29.63%` | `8 / 17` | `stale_units: 19` *(incl. 1 same-day `QQQM`)* | `67 / 105.5 / 164` | **`2.001%`** | `17.725%` | `22.359%` | `8 / 8` (`100%`) |
| **Track 1B (`Sponsor Exploratory`)** | `7 / 27` | `25.93%` | `6 / 17` | `no_sponsor_history: 20` | `2 / 2.0 / 4` (`t-2` exact) | **`0.047%`** | `5.091%` | `5.166%` | `7 / 7` (`100%`) |
| **Track 1A∪1B (`Combined Direct`)** | `12 / 27` | `44.44%` | `11 / 17` | `stale_units: 15` | `2 / 76.5 / 164` | **`1.744%`** | `15.077%` | `22.359%` | `12 / 12` (`100%`) |
| **Track 2 (`N-PORT / Hist NAV`)** | `8 / 27` | `29.63%` | `7 / 17` | `missing_nav_for_nport: 18`, `multi_class_pooled: 1` | `62 / 72.5 / 136` | **`2.148%`** | `7.658%` | `8.607%` | `7 / 8` (`87.5%`) |
| **Track 3 (`N-PORT netAssets` Base)** | `27 / 27` | `100.00%` | `17 / 17` | `none` | `62 / 122.0 / 145` | `10.353%` | `27.702%` | `234.603%` | `26 / 27` (`96.3%`) |
| *Sens: `N-CSR` `<=180d` + Same-Day* | `9 / 27` | `33.33%` | `9 / 17` | `stale_units: 18` | `67..164` | `2.135%` | `17.063%` | `22.359%` | `9 / 9` (`100%`) |
| *Sens: `N-CSR` Unbounded Age* | `27 / 27` | `100.00%` | `17 / 17` | `none` | `67 / 213.0 / 251` | `6.629%` | `41.533%` | `93.803%` | `26 / 27` (`96.3%`) |
| *Sens: `N-CSR` Unbounded + Same-Day* | `27 / 27` | `100.00%` | `17 / 17` | `none` | `67..251` | `5.905%` | `41.533%` | `93.803%` | `26 / 27` (`96.3%`) |

*Note on `Track 1A` unknowns:* `18` of `19` `stale_units` rows had no `<=180`-day `N-CSR`/`N-CSRS` before `refresh`; `1` row (`QQQM` `2026-11-06`) had a fresh `2026-08-31` `N-CSR` accepted at `2026-11-06T11:18:23Z` (`06:18:23 ET`, same calendar day as `refresh`), which our causal date rule `filingDate < refresh` rejects, leaving only `2026-02-28` (`251` days old -> `stale_units`). Every `Track 1B` row carries `exploratory=True` and `publication_time_unverified=True`.

### 4.2 Matched-Row Comparison Against Track 3 (`N-PORT netAssets`) Baseline

| Estimable Subset | Rows | Track Median Err | Track p95 Err | Track `$10B` Agree | Matched Track 3 Med Err | Matched Track 3 p95 Err | Matched Track 3 `$10B` Agree |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Track 1A (`N-CSR_PIT`)** | `8` | `2.001%` | `17.725%` | `8 / 8` | `10.606%` | `27.679%` | `8 / 8` |
| **Track 1B (`Sponsor Exploratory`)** | `7` | `0.047%` | `5.091%` | `7 / 7` | `4.445%` | `24.990%` | `6 / 7` |
| **Track 1A∪1B (`Combined`)** | `12` | `1.744%` | `15.077%` | `12 / 12` | `10.606%` | `27.589%` | `11 / 12` |
| **Track 2 (`N-PORT / Hist NAV`)** | `8` | `2.148%` | `7.658%` | `7 / 8` | `3.478%` | `24.691%` | `7 / 8` |

Every direct or NAV-implied share-count track cuts median valuation error sharply compared to raw `N-PORT` net assets (`2.00%` vs `10.61%` on Track 1A; `0.05%` vs `4.45%` on Track 1B).

### 4.3 Floor Sensitivity (`$8B–$12B`)
*(Caution: archived scanner boards observe only passes >= `$10B`, so disagreements measure false drops among archived passes, not false additions below `$10B`.)*

| Track | `$8B` Pass (`% of 27`) | `$9B` Pass | `$10B` Pass | `$11B` Pass | `$12B` Pass | Borderline Symbols (`<=$12B`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Track 1A (`8` est.)** | `8` (`29.63%`) | `8` | `8` (`29.63%`) | `8` | `8` | None among 8 fresh rows (min `QLD` `$12.17B`) |
| **Track 1B (`7` est.)** | `7` (`25.93%`) | `7` | `7` (`25.93%`) | `6` (`22.22%`) | `6` | `XBI` (`$10.68B`) fails at `>=$11B` |
| **Track 1A∪1B (`12` est.)** | `12` (`44.44%`) | `12` | `12` (`44.44%`) | `11` (`40.74%`) | `11` | `XBI` (`$10.68B`) fails at `>=$11B` |
| **Track 2 (`8` est.)** | `8` (`29.63%`) | `8` | `7` (`25.93%`) | `7` | `7` | `XBI` (`$9.28B`) fails `>=$10B` |
| **Track 3 (`27` est.)** | `26` (`96.30%`) | `26` | `26` (`96.30%`) | `23` (`85.19%`) | `22` | `XBI` (`$7.43B < $8B`); `EWZ` (`$10.17B`) & `TLH` (`$11.37B`) fail `$11B–$12B` |
| *Sens: Unbounded `N-CSR` (`27`)* | `27` (`100.00%`) | `26` | `26` (`96.30%`) | `22` (`81.48%`) | `21` | `SOXL 11-06` (`$8.89B < $9B`); `EWZ` (`$10.62B–$10.65B`), `XBI` (`$10.28B`), `TLH` (`$11.20B`) fail `$11B` |

### 4.4 Per-Ticker Median Relative Errors (`%`) & Diagnostic Case Explanations

Per-ticker median relative error across estimable rows (`%`):
- **Track 1A:** `EEM` (`0.291%`), `XLE` (`0.166%` on `12-11`), `BAI` (`1.620%`), `GDX` (`1.868%` on `11-02`), `VGT` (`2.135%`), `XLK` (`2.651%`), `QLD` (`9.119%`), `SOXL` (`22.359%` on `07-30`).
- **Track 1B:** `XLK` (`0.000%`), `XLP` (`0.000%`), `XLE` (`0.024%` across 2 days), `XLF` (`0.706%`), `QLD` (`4.915%`), `XBI` (`5.166%`).
- **Track 2:** `XLK` (`0.069%`), `XLP` (`0.605%`), `XLE` (`1.263%`), `XLF` (`2.345%`), `QLD` (`3.431%`), `QQQM` (`5.895%`), `XBI` (`8.607%`).

Key forensic cases:
1. **`XBI` (`2026-08-19`, recorded `$10.15B`):** Track 3 `N-PORT` (`2026-03-31`) recorded `$7.43B` (`26.79%` error, false fail `< $10B`) because biotech prices rallied `24.8%` (`$127.68` -> `$159.39`) and creations lifted shares from `58,225,000` (`03-31`) to `67,000,000` (`08-12`) by `t-2`. Track 2 fixes price (`58.225M * $159.39 = $9.28B`, `8.61%` err), still below `$10B` due to Q2/Q3 share creations. **Track 1B** SSGA `navhist` captures exact `67.00M` shares (`$10.68B`, `5.17%` err vs `$10.15B`, PASSES `$10B`!). Track 1A abstains (`2025-12-31` `64.475M` shares is `226d` stale; `2026-06-30` was filed `2026-09-04`, after `08-14` refresh). Notice `SSGA` on `2026-08-06` shows `65.725M * $154.50 = $10.155B`, explaining Schwab's `$10.15B` snapshot (`~1` week earlier).
2. **`SOXX` (`2026-10-15` `$48.05B`; `2026-11-06` `$14.29B`) — Solving the Priority 4/5 Anomaly:**
   - Both dates abstain in Track 1A (`2026-03-31` `N-CSR` `61,500,000` shares are `192`/`220` days old).
   - **Split-alignment ablation:** Cached `SOXX.parquet` back-adjusts closes from `2026-10-02` through `2026-11-04` for the Nov 5 3-for-1 forward split (`$194.2733` vs actual `$582.82` on `10-07`; `$150.1367` vs `$450.41` on `11-04`). Unaligned `Unb` yields `$11.95B` (`-75.1%`) and **`$9.23B` (`< $10B` false fail!)**; restored `x3` yields `$35.84B` (`-25.4%`) and `$27.70B` (error stems from March -> Nov creations).
   - **Why archived `SOXX` `market_cap` dropped from `$48.05B` to `$14.29B` on `2026-11-06`:** In `output/scan_20261106_0900.csv`, `quote_prior_close = $131.90` (`2026-11-05`, first post-split close) and `market_cap = $14,293,010,603`. Dividing `$14.293B / $131.90 = 108.36M` shares reveals Schwab's live feed multiplied the **post-split `$131.90` price by pre-split `~108.4M` shares** (`108.36M * 3 * $131.90 = $42.88B`), creating a transient 1/3 vendor split-mismatch in the historical `market_cap` column itself.
3. **`VGT` (`2026-11-20`, recorded `$133.97B`):** Multi-class fund (`C000012226` `Admiral Shares` + `C000012227` `ETF Shares`). Track 3 pooled `N-PORT` `netAssets` (`$170.66B`) has `27.39%` error; Track 2 rightly abstains (`multi_class_pooled`); **Track 1A** parses `ETF Shares` (`1,224,961,969` on `2026-08-31`) cleanly, producing `$131.11B` (`2.13%` error, matching Vanguard's `$133.0B` 11/30 ETF-class disclosure).
4. **`BAI` (`2026-10-09`, `$15.10B`) & `EEM` (`2026-11-11`, `$28.56B`) & `GDX` (`2026-11-02`, `$25.84B`):** Fresh `<=180d` `N-CSR` shares match `t-2` caps tightly (`BAI`: `$15.34B`, `1.62%` vs Track 3 `14.17%`; `EEM`: `$28.64B`, `0.29%` vs Track 3 `9.27%`; `GDX`: `$25.36B`, `1.87%` vs Track 3 `11.95%`).
5. **`EWZ` (`2026-10-15` `$10.80B`, `2026-10-26/27` `$13.97B`):** Near-floor ETF (`$10.17B` `N-PORT` `2026-05-31`). `N-CSRS` (`2026-02-28`, `250.6M`) is `223–237d` stale (`Track 1A` abstains); under unbounded `Unb`, `10-15` hits `1.65%` error (`$10.62B`), while `10-26/27` lags by `23.73%` (`$10.65B` vs `$13.97B`) because creations/inflows expanded shares between Feb and Oct — confirming why `<=180d` staleness protects accuracy.
6. **`SOXL` (`2026-11-06`, `$17.24B`) & `QLD` (`2026-11-06`, `$13.39B`):** `SOXL`'s `190d`-stale `2026-04-30` `N-CSRS` (`133.3M` shares) multiplied by `$66.68` drops to **`$8.89B < $10B`** (`48.4%` error) under unbounded staleness; Track 1A's `180d` cutoff properly abstains. `QLD`'s `159d`-old `2026-05-31` `N-CSR` (`9.12%` err) improves to `4.91%` (`1B` ProShares `153.8M`) and `3.43%` (`Track 2` `156.2M`), reflecting Oct 30 -> Nov 3 redemptions (`161.2M -> 153.8M`).
7. **`SSGA` Daily Precision (`XLE, XLK, XLP, XLF`):** On `t-2`, `Track 1B` matches Schwab's `recorded_market_cap` to `0.00%` (`XLE 11-02`, `XLK 09-17`, `XLP 10-15`), `0.05%` (`XLE 12-11`), and `0.71%` (`XLF 12-03`).

---

## 5. December 11 Rehearsal ETF Scope (`p6/data/rehearsal/`, Separate From 27-Row Accuracy)

From [universe_schwab_c76989a6.parquet](../p6/data/rehearsal/universe_schwab_c76989a6.parquet) and [p6_capacity.py](../p6_capacity.py):
- **Total universe:** `1,136` symbols -> `230` `is_etf=True`: `223` `fund_units_unknown`, `6` trusts `pending` (`GLD, GLDM, IAU, IBIT, PHYS, SLV`), and `1` money-market ETF `budget` (`IQMM`).
- **Coarse pass (`176`):** `5` `fund_units_unknown` (`XLE, GDX, SOXL, DFAI, SPDW`) + `2` trusts (`PHYS, IBIT`).
- **Final selection (`13`):** `1` `fund_units_unknown` (`XLE`, `$39.77B`).
- **223 `fund_units_unknown` Sponsor Breakdown (distinguishing historical `<=180d` `N-CSR` coverage vs daily sponsor feed gaps):**
  - `iShares / BlackRock` (`68`, `30.5%`): **No** public daily history; semi-annual `N-CSR`/`N-CSRS` PIT coverage (`<=180d` intermittent).
  - `Vanguard` (`47`, `21.1%`): Multi-class OEFs require `N-CSR` `ETF Shares` isolation; **no** public daily shares download.
  - `State Street / SSGA` (`28`, `12.6%`): Exploratory `navhist` XLSX covers Select Sector / SPDR funds daily (terms-gated); `N-CSR` `<=180d` intermittent.
  - `ProShares` (`2` in unknown + `1` `IQMM`): Exploratory CSV (split-back-adjusted, non-commercial terms); `N-CSR` annual/semi-annual.
  - Remaining `78` (`35.0%`): `Schwab` (`17`, HTTP `403` blocked), `Dimensional` (`11`), `JPMorgan` (`8`), `Invesco` (`7`), `Avantis` (`6`), `Fidelity` (`5`), `First Trust` (`5`), `Capital Group` (`4`), `VanEck` (`2`), `WisdomTree` (`2`, HTTP `403` blocked), `PGIM` (`2`), `PIMCO` (`2`), `Direxion` (`1`, HTTP `403` blocked), `Other` (`6`: `JAAA, PVAL, QQQI, GSLC, VFLO, AMLP`).
- **Contrast:** Nearly all `223` ETFs have *eventual* `N-CSR`/`N-CSRS` share disclosures in EDGAR (~60–65d filing lag, `<=180d` limit covers ~30%–50% of days depending on fiscal calendar timing), whereas only `SSGA` (`28`) and `ProShares` (`2`) — **`30 / 223` (`13.5%`)** — currently expose unauthenticated public historical daily share downloads, and both carry legal reproduction caveats.

---

## 6. Operational Parameters & Governance

### 6.1 Operational Footprint Estimates (Pilot vs Full `~230`-ETF Universe)
- **SEC EDGAR `N-CSR` / `N-CSRS` (recommended PIT baseline without third-party vendor):**
  - *Requests:* 1 `submissions/CIK{cik}.json` request per trust CIK (~`10` CIKs for 17 ETFs; `~35–60` trust CIKs for 223 ETFs across major families) + 1 shared multi-fund `N-CSR` HTML per trust fiscal half-year (most trusts batch 10–150 funds per HTML). Total **~15–20 requests/year** for the 17-ticker set, or **~150–250 requests/year** for 230 ETFs (`<=10 req/s`, gzip-enabled).
  - *Storage:* Cached 17 SEC N-CSR HTMLs totaled **`825.69 MB`** (`4.77` to `119.93 MB`, median `45.76 MB` raw HTML). For 230 ETFs across ~60–100 filings/year, expect **~2.5–5.0 GB/year** raw HTML (or `<5 MB` if retaining only parsed Statements of Assets and Liabilities).
  - *Cadence & Depth:* Semi-annual (`~180`d updates arriving `~60–65`d after period end); multi-year EDGAR archive (`>=5` years easily).
  - *Manual Effort:* **Moderate-High** per trust family template (different HTML/CSS layouts across iShares, State Street CSS-split tables, Vanguard multi-class `$000s` tables, VanEck, ProShares, Invesco, Direxion) plus `N-CEN`/`N-PORT` class verification and manual `Form 497` split tracking. **Not turnkey across arbitrary smaller sponsors without standard vendor schema.**
- **Sponsor Daily (`SSGA` + `ProShares` exploratory benchmark):** `0.25–0.27 MB` per `SSGA` XLSX (`1.33 MB` total for 5 tickers; `~8 MB` for 28 funds); `461 KB` for `QLD` CSV; **1 HTTP GET/ticker/day**, `20`-year history (`2006`), daily `T+1` updates, zero manual layout work — *blocked for production without written commercial terms clearance*.

### 6.2 Priority 8 Recommendation
1. **Strict PIT Backtesting / Baseline Research:** Use **SEC `N-CSR` / `N-CSRS`** (`Track 1A`) as the legally unencumbered, point-in-time class-share floor with `filingDate < refresh`, `class_verified == True`, and explicit split-event alignment — **not** unbounded >180-day filings (which broke `SOXL` on `11-06`), and accepting ~30–33% `<=180d` coverage where stale-unit abstentions are filled only if daily licensed ETF shares are acquired.
2. **Production Live Pilot / Full Daily ETF Universe (`~230` funds):** **Do not build a production scraper against ETF sponsor websites.** BlackRock, Invesco, ProShares, SSGA, and Direxion restrict automated scraping, ML derivatives, or commercial redistribution, and 86.5% of the `223` ETFs lack historical public share feeds anyway. **Acquire a licensed historical ETF shares + corporate actions feed via Priority 7** (or cross-validate a licensed vendor's shares against semi-annual SEC `N-CSR` ground truth!).
3. **Never silently mix** `N-PORT netAssets` (`Track 3`), sponsor exploratory series (`Track 1B`), or `N-PORT / NAV` (`Track 2`) into one undifferentiated column without explicit provenance and class/split metadata flags.

---

## 7. Impact on Priority 9 & Priority 7

### 7.1 Usable ETF Share-Count Schema & Interface for Priority 9 ([PRIORITY_9_PRIMARY.md](../../PRIORITY_9_PRIMARY.md))
Any Priority 9 ETF fundamentals adapter emitting into `etf_share_evidence` should conform strictly to [sources_etf.py](sources_etf.py):
- **Key & Timing Fields:** `symbol`, `refresh_date` (`YYYY-MM-DD`), `t2_date` (`prior_session(prior_session(refresh_date))`), `report_date`, `filing_date` (requiring `filing_date < refresh_date`), `acceptance_datetime`, `age_days = (refresh_date - report_date).days`.
- **Track & Trust Provenance:** `source_track` (`"N-CSR_PIT"` vs `"SPONSOR_EXPLORATORY"` vs `"NPORT_OVER_NAV"` vs `"NPORT_NET_ASSETS"`), `source_url`, `accession`, `exploratory` (`bool`), `publication_time_unverified` (`bool`), `revision_applied` (`bool`).
- **Class Identity Fields:** `series_id`, `class_id`, `class_count`, `class_verified` (`bool`: single-class verified via `N-PORT` `len(classIds)==1`, or explicit listed `ETF Shares` extracted for multi-class funds).
- **Units & Split Basis:** `shares_raw`, `shares_split_basis` (`"as_of_measurement"` | `"adjusted_post_horizon"` | `"raw_t2"` | `"unknown"`), `split_ratio_applied`, `shares_aligned` (`raw t-2` basis), `nav_at_report`, `net_assets_at_report`.
- **Fail-Closed Reason Enum (`UNKNOWN_REASONS`):** `no_sponsor_history`, `future_or_same_day_filing`, `stale_units`, `missing_class_identity`, `multi_class_pooled`, `duplicate_or_revised_conflict`, `unresolved_split`, `missing_price`, `missing_nav_for_nport`.
- **Priority 9 Acquisition Rules:** (a) never divide `market_cap / close`; (b) pass cached/SIP closes into [`resolve_compatible_cap`](sources_etf.py#L323-L385) alongside verified `split_events` so post-horizon adjusted bars (like `SOXX` `2026-10-02..11-04`) align cleanly or fail closed with `unresolved_split`; (c) validate `abs(shares * nav / net_assets - 1) <= 0.01` on all extracted `N-CSR` statements.

### 7.2 Remaining Vendor & Data-Rights Questions for Priority 7 ([PRIORITY_7_DIRECTOR.md](../../PRIORITY_7_DIRECTOR.md))
Before selecting a third-party fundamental/ETF vendor (e.g., ETFGI / Morningstar / FactSet / Refinitiv / Polygon / Nasdaq Data Link / Financial Modeling Prep / EODHD / Schwab commercial), Priority 7 should ask:
1. **Point-in-time historical ETF shares & revision log:** Does the feed provide **as-reported daily listed-class shares outstanding** back to `2021+` with an **immutable first-published / ingest timestamp (`as_seen_at`)**, rather than overwriting `t` or silently back-adjusting history across splits?
2. **Exact share-class separation on multi-class funds:** For dual/multi-class funds (`VGT` ETF vs Admiral shares, VanEck/Fidelity/Dimensional multi-class wrappers), does the vendor report **listed ETF class shares (`C000012227`)** specifically rather than fund-wide `netAssets`?
3. **Accounting convention (`T+0`/`T+1` TA ledger vs GAAP `N-CSR`):** Does daily share count reflect NSCC/DTCC transfer-agent creation/redemption settlement (matching `SSGA navhist` / `N-PORT` and Schwab's `marketCap` to `0.00%`) or GAAP trade-date accrual, and how many days is publication lagged (`T+1` morning before 08:52 ET vs `T+2`)?
4. **Live/historical split synchronization (`SOXX` failure mode):** On a split ex-date (`2026-11-05` `SOXX`), is the share count adjusted **atomically on the exact same session open** as the split-adjusted reference price (Schwab failed this on `2026-11-06`, emitting `$14.29B`), and is a raw/unadjusted shares column preserved alongside unadjusted prices?
5. **Commercial, local-retention, and ML/model-feature rights:** Does the license explicitly permit (a) automated daily programmatic ingestion, (b) local Parquet/DuckDB retention for backtesting, and (c) training/serving quantitative/ML probability models (`orbScanner` Phase 3) on historical ETF shares without third-party display or pass-through redistribution fees?
6. **ETF coverage breadth vs the `223` universe (`68` iShares, `47` Vanguard, `28` SPDR, `17` Schwab, `11` Dimensional, plus smaller issuers like Direxion/NEOS/WisdomTree):** Confirm exact coverage rate and CUSIP/FIGI/series-ID mapping across US-listed ETFs, ETNs, and PFIC trusts.

---

## 8. Deliverables & Verification Commands

All outputs live strictly under `prob_model/task4/p8/` (`data/` raw caches are gitignored):
- Plan: [PLAN.md](PLAN.md)
- Pure parsers & PIT/split/floor rules: [sources_etf.py](sources_etf.py)
- Evidence extraction & manifest builder: [build_evidence.py](build_evidence.py)
- Track evaluator & coverage table generator: [evaluate.py](evaluate.py)
- Offline unit & fixture tests: [test_etf_shares.py](test_etf_shares.py)
- Generated evidence & accounting outputs: [coverage.csv](coverage.csv), [ncsr_evidence.csv](ncsr_evidence.csv), [nport_class_metadata.csv](nport_class_metadata.csv), [split_events.csv](split_events.csv), [manifest.json](manifest.json), and this report [REPORT.md](REPORT.md).

Exact offline rerun and verification commands (from `orbScanner/prob_model/task4`):
```bash
../../.venv/bin/python -B p8/build_evidence.py
../../.venv/bin/python -B p8/evaluate.py
(cd p8 && ../../../.venv/bin/python -B -m unittest discover -v)
../../.venv/bin/python -B -m unittest discover -v
```
