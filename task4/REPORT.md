# Task 4 · Can we reconstruct the scanner's historical universe?

See the subsequent [authenticated three-source results](THREE_SOURCE_RESULT.md) for the current decision.

**2026-12-16 · Hold full-universe backfill. Proceed with actual archived boards.** This feasibility study reproduced the screen from saved inputs and found a plausible cap estimator for some domestic stocks. It did not establish a complete, survivorship-safe historical roster. No changes to the scanner or review snapshot, paid acquisition, Alpaca usage or model fitting.

## What reproduced

The five trading sessions of December 10–16 covered 5,672 scanner rows. Replaying the pinned coarse and fine functions from recorded inputs reproduced all recorded flags for coarse survival and final inclusion. Recomputing ATR on 25 prior full sessions for December 11 reproduced 13/13 candidate ATRs within 1e−8. This tests the screens and selected ATRs conditional on the stored universe and inputs. It cannot expose missing listings or independently verify historical PM metrics.

| Scan (ET) | Universe | Coarse | Final |
|---|---:|---:|---:|
| Dec 10 08:52 | 1,138 | 247 | 6 |
| Dec 11 08:52 | 1,136 | 176 | 13 |
| Dec 14 08:43 | 1,136 | 111 | 5 |
| Dec 15 08:50 | 1,131 | 149 | 3 |
| Dec 16 08:50 | 1,131 | 215 | 7 |

The December 11 snapshot contained 230 ETFs (20.2%) and 112 descriptions with the standalone token ADR (a hint, not definitive classification). BIO and BIO/B carried identical issuer caps at different share prices. A domestic single-class estimator cannot be applied across this population.

## Near the $10B cutoff

The deliberately difficult sample consists of the 25 lowest-cap non-ETF symbols admitted on December 11 plus all 15 December 10 names absent on December 11. Absence alone does not establish a cap failure. No unbiased recall or precision estimate follows from this sample.

Use [SEC company concepts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) for DEI EntityCommonStockSharesOutstanding, in shares, from annual and quarterly reports and amendments. Use the latest measurement available from filings strictly before the scan date. A same-day filing is excluded for conservatism. Reject ambiguous values. Apply an exploratory maximum age of 180 days from measurement to scan for the lag comparison. Multiply by archived Schwab daily close. Current SEC ticker mapping was used only to find candidate CIKs for this diagnostic. It is unsuitable for historical membership. Daily archive vintages and split factors have not been independently certified.

- **14 of 25** included and **8 of 15** removed names had usable estimates. The other 18 remained unknown. Some reported share counts were grossly stale, including 2010 for BIO. Never convert missing or stale shares into a failed cap screen.
- On those same 22 names, the prior session close disagreed with membership 9 times. Two sessions back agreed on all 22, three back missed 4. These results are exploratory and selected after inspecting prices. The pilot script also prints an unscreened diagnostic for stale facts. Use the filtered lag script for comparisons.
- To test stability, add 21 separate controls at fixed ranks on the December 10 cap-sorted roster. Across the combined set, compare the preceding nine trading closes against each snapshot's stored caps for included names with complete histories. Minimize median absolute relative cap error per date. Repeated names and selected dates are not independent validation.

| Snapshot | Closest pricing date | Trading sessions back | Within 0.01% on that date |
|---|---|---:|---:|
| Oct 23 | Oct 21 | 2 | 12/23 |
| Oct 30 | Oct 28 | 2 | 9/20 |
| Nov 6 | Nov 4 | 2 | 15/23 |
| Nov 13 | Nov 11 | 2 | 20/26 |
| Dec 4 | Dec 2 | 2 | 21/27 |
| Dec 11 | Dec 9 | 2 | 16/22 |
| Dec 15 | Dec 8 | 5 | 14/18 |

These dates are inferred. Do not select the best lag retrospectively to manufacture membership. The December 15 update just four calendar days after December 11 also argues against assuming an uninterrupted weekly refresh schedule. Record actual universe build time, host, membership, exclusions, cap values, input provenance and config version prospectively. Test a two-session price lag on unseen refreshes and compare with one-session estimates. This concerns only the cap filter. Gap and ATR references stay unchanged.

## Corporate actions and listing evidence

- [Apple's 4-for-1 split](https://www.apple.com/newsroom/2020/07/apple-reports-third-quarter-results/) began trading on the new basis August 31, 2020. The available SEC count was still 4,275,634,000 on September 1. Raw post-split prices need corresponding share adjustment before a new report. Quarantine unresolved actions.
- [Meta changed FB to META](https://investor.atmeta.com/investor-news/press-release-details/2022/Meta-Platforms-Inc.-to-Change-Ticker-Symbol-to-META-on-June-9/default.aspx) on June 9, 2022. Task 1 found both tickers on the respective dates. The simple SEC query for the same CIK produced no qualifying share count either side. A dated symbol-to-security-to-issuer mapping and class-aware counts are separate needs.
- The same Twitter share count remained available October 20 and November 2, 2022, across the [merger and removal from trading](https://www.sec.gov/Archives/edgar/data/1418091/000119312522272772/d411753d8k.htm). Filing presence cannot establish listing status.
- [Alpha Vantage LISTING_STATUS](https://www.alphavantage.co/documentation/#listing-status) documents historical listings after January 1, 2010. Its public demo returned a delisted CSV for July 10, 2014 and a current roster, but an empty object for the requested December 11, 2026 active roster. No project key was available. Treat this as an unverified lead. Check permitted use and actual history, whether renames and exchanges are point-in-time, ETF flags and listing gaps. [Free service](https://www.alphavantage.co/support/) generally allows 25 requests/day. Verify endpoint entitlement before estimating a backfill.

## Decision and next experiment

1. For recent engineering and forward research use actual archived premarket membership, features and cap. Continue Tasks 2 and 3. Keep actual and reconstructed populations separate.
2. For longer history test a dated listing source on the fixtures and one unseen refresh with both admitted and excluded names. Require dated class-level identifiers, corporate actions, venue and cap provenance. Obtain explicit coverage and rights before a bulk pull. SEC alone is insufficient.
3. If that fails, propose a separately evaluated universe of supported domestic single-class equities with fresh counts, known listing status, reliable split data and stable eligibility under multiple causal estimates. Quantify coverage of actual **final candidates** before narrowing. Do not silently change the live board. Defer any release to other cohorts.

## Reproduction

Scanner commit 5299fca. Default config SHA-256 e10bb08a974133426a0fce500118e0117714604ca49325087817cafa63afc0f8. Run from the scanner root with the existing local archive. SEC JSON and dated flags are isolated in ignored task4/data. The local daily history can rotate. The scripts fail on missing SEC cache unless --fetch is supplied. The tests also use cached SEC responses for Meta and Twitter.

```sh
.venv/bin/python -B prob_model/task4/pilot.py
.venv/bin/python -B prob_model/task4/lag_check.py
.venv/bin/python -B prob_model/task4/test_pilot.py
```
