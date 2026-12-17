# Task 4 · Three-source historical universe test

2026-12-16 · **Partial reconstruction feasible. Full scanner-equivalent universe unverified.** The archived-board route remains the reference. Proceed with a limited, explicitly covered research cohort once data-use permissions are established. Keep the decade-scale pull on hold. This extends the [initial pilot](REPORT.md).

See the [72-board follow-up](BOARD_COVERAGE.md) for the full sample and traded-class sensitivity.

## Results

The supplied key authenticated. Fifteen Alpha Vantage API queries returned 12 dated rosters plus three quarterly share histories. Public SEC filings and small Alpaca daily SIP requests completed the cross-check. No orders, training, purchases, full-market price extraction or raw Alpaca archives. The user is obtaining Alpaca usage clarification. Reference observations are separate from the held-out outcome study.

| 2026 snapshot | Archived universe matched by unique listed ticker | Final scanner candidates matched by ticker | Simple cap estimates on candidates | Including seven class estimates |
|---|---:|---:|---:|---:|
| Oct 23 | 1,152 / 1,153 | 5 / 5 | 5 | 5 |
| Nov 13 | 1,151 / 1,153 | 8 / 8 | 5 | 6 |
| Dec 4 | 1,136 / 1,138 | 9 / 9 | 7 | 8 |
| Dec 11 | 1,134 / 1,136 | 13 / 13 | 4 | 9 |
| Total symbol-days | 4,573 / 4,580 | 35 / 35 | 21 / 35 | 28 / 35 |

This measures coverage of already selected names. It cannot estimate how many other securities would incorrectly enter a reconstructed board. The same tickers recur across dates. No full independent board has yet been regenerated from the three sources.

**Listed name matching.** Use [Alpha Vantage LISTING_STATUS](https://www.alphavantage.co/documentation/#listing-status), active as of the scan date, reject duplicated symbols, allow NASDAQ, NYSE and NYSE ARCA, and normalize class punctuation. DOC was missing in all four checks and BXP in three. On December 11, the ETF flag differed for IQMM. The Alpha Vantage roster includes over 13,000 instruments before screening. Do not treat every row as ordinary equity.

**Simple cap estimator.** Use the archived scanner's $10B floor and the [Alpaca raw SIP close](https://docs.alpaca.markets/us/reference/stockbars) two trading sessions before each sampled refresh, with positive price and volume. Multiply by [SEC DEI EntityCommonStockSharesOutstanding](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) reported in a 10-Q, 10-K or corresponding amendment, filed strictly before the scan date, measured no more than 180 days earlier. Do not use the pricing lag for gap or ATR. Two sessions is an exploratory convention from the earlier pilot and fails on some refreshes. The SEC lookup used the current ticker-to-CIK file as a diagnostic shortcut only. No future-derived map is acceptable for production. All 21 estimable candidates cleared the floor, 12 matched the archived cap within 0.01%.

**Threshold stress test.** Repeat the 25 near-cutoff non-ETF names and 15 recently removed names selected in the first pilot. Exclude unresolved rows from agreement, count them in coverage. Of 160 comparisons, only 85 had sufficient data. Of these, 84 agreed on membership and one disagreed (GMED, Nov 13). These are repeated, deliberately chosen names and membership can change for reasons other than cap. Do not report this as 99% historical reconstruction accuracy.

**Class-specific diagnostic.** The SEC company concept API aggregates entity-wide facts. Seven missing names had class counts inside filed cover pages. Read the latest pre-scan 10-Q or 10-K, extract common shares with explicit class dimensions and applicable scale, and test valuing all reported classes at the traded class price. Each estimate exceeded the cutoff. This is an exploratory sensitivity with hand-checked issuers. Different voting, economic and conversion rights may invalidate this shortcut. The small parser is unsuitable for generic filing ingestion.

| Issuer filing | Difference from scanner cap |
|---|---:|
| [NET](https://www.sec.gov/Archives/edgar/data/1477333/000147733326000061/cloud-20260930.htm) | <0.01% |
| [CHWY](https://www.sec.gov/Archives/edgar/data/1766502/000162828026078022/chwy-20261101.htm) | <0.01% |
| [DELL](https://www.sec.gov/Archives/edgar/data/1571996/000157199626000054/dell-20261030.htm) | −1.93% |
| [APP](https://www.sec.gov/Archives/edgar/data/1751008/000175100826000069/app-20260930.htm) | <0.01% |
| [VG](https://www.sec.gov/Archives/edgar/data/2007855/000200785526000088/vg-20260930.htm) | <0.01% |
| [MSTR](https://www.sec.gov/Archives/edgar/data/1050446/000105044626000060/mstr-20260930.htm) | <0.01% |
| [CBRS](https://www.sec.gov/Archives/edgar/data/2021728/000162828026073494/cbrs-20260930.htm) | +2.29% |

Remaining unsupported cases are ARM, GFI, KGC, NU, SKM, TTE and XLE. The first six require separate foreign-issuer and share-class checks, including ADR ratio where applicable. XLE is a fund and requires a dated fund measure consistent with the scanner. Alpha Vantage SHARES_OUTSTANDING for BIO, GOOGL and SCI supplied quarterly basic and diluted counts without publication timestamps. Do not substitute those blindly for tradable shares known on the scan date.

## Earlier years

- SPY coverage in Task 1 did not settle security identity. On January 5, 2016 the roster returned 8,162 rows. 52 ticker strings were duplicated, 47 against multiple names. On June 8, 2022 there were 108 duplicated strings, 90 against multiple names. The 2016 roster assigns B to two distinct issuers. A ticker-only join can double-count names or attach the wrong cap.
- The roster used META in 2016 and on June 8, 2022. Alpaca positive-volume bars used FB, consistent with [the June 9 name change](https://investor.atmeta.com/investor-news/press-release-details/2022/Meta-Platforms-Inc.-to-Change-Ticker-Symbol-to-META-on-June-9/default.aspx). In 2026 FB denotes a different instrument. SNDK has different IPO dates in 2016 and 2026. Reject zero-volume records as evidence of trading. On June 8, 2022 Alpaca returned a zero-volume META record.
- TWTR appeared in both sources October 20, 2022 and disappeared by November 2. The current SEC directory missed TWTR entirely despite the [known historical CIK](https://www.sec.gov/Archives/edgar/data/1418091/000119312522272772/d411753d8k.htm). Use dated filing identities and symbol validity intervals.
- AAPL, MSFT, JNJ, TTC and SCI had all simple inputs on March 1, 2016, June 15, 2018, August 31, 2020 and June 8, 2022. This checks availability only. The January 5, 2016 lagged price window reached into 2015 and failed. Require full warmup, split adjustments to the pricing date and separate instrument lifecycle checks.

## Director recommendation

1. Keep archived passes_all and recorded cap authoritative wherever available. Continue the separate live-feed and archived-bar pilots.
2. For older research, use Alpha Vantage as a candidate list, then establish dated security, class and issuer identity from filings and corporate-action histories. Maintain aliases with start/end dates, delistings and duplicate flags. Require compatible share and raw-price bases, a dated refresh and only information already available. Refuse ambiguous matches. Track unknowns separately from below-threshold names.
3. Before full acquisition, benchmark the entire funnel on previously unused scanner refreshes, including names absent from the scanner. Compare false additions, omissions and changed final candidates. Validate foreign listings, share ratios and ETF handling independently. If coverage remains poor, restrict historical training and serving together to a disclosed supported cohort, subject to user review, or acquire a licensed point-in-time reference source. Do not silently drop 20% of observed opportunities or use a current roster.
4. Keep raw market history and training on hold pending rights. Alpha Vantage [personal-use terms](https://www.alphavantage.co/terms_of_service/) also apply. Dated weekly pulls over ten years would require about 520 roster requests before retries. At [25 requests/day](https://www.alphavantage.co/support/) this alone takes at least 21 quota days. Establish identity quality before using that quota.

## Reproduce

From the repository root. The default combined check reads cached listings only. The fetch variants request bounded SIP history in memory and fill missing SEC or Alpha Vantage references. Public SEC and Alpha Vantage reference caches are in ignored task4/data. Local credentials remain in ignored key.txt. Tests use the local fixture cache.

```sh
.venv/bin/python -B prob_model/task4/combined.py --fetch
.venv/bin/python -B prob_model/task4/cover_check.py --fetch
(cd prob_model/task4 && ../../.venv/bin/python -B -m unittest discover)
```
