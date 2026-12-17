# Priority 3 · Candidate losses across 72 archived boards

2026-12-17 · **Keep the recorded universe.** Applying the prior seven-issuer pilot rule would remove **372 of 886 candidate-days (42.0%)**. Extending the check to the listed share class alone, without pooling classes, reduces that loss to **248 (28.0%)**. Treat this second result as a research estimate. Neither rule has cleared the historical identity and cap checks for deployment.

A candidate-day counts a ticker once on each board where it passed all screens. The sample contains 297 distinct tickers on 72 mornings from July 22 through December 15, 2026. These are counts of opportunities. The archive does not tell us which setups Kyle would have traded or pressed on.

The [P4 and P5 follow-up](P4_P5.md) extends the traded-class rule to selected foreign issuers and trusts.

## Alternative rules

Each row starts with all 886 candidates. The CSV columns use the names in parentheses. A lost ticker has no retained appearance. An affected board loses at least one name.

| Rule | Kept | Lost | Tickers lost entirely | Boards affected | First touches kept / 836 | Complete close proxies kept / 808 |
|---|---:|---:|---:|---:|---:|---:|
| Entity-wide SEC count (simple) | 472 | 414 (46.7%) | 131 | 70 | 446 | 428 |
| Simple plus prior seven issuers (seven) | 514 | 372 (42.0%) | 124 | 69 | 480 | 461 |
| Simple plus traded class alone (traded) | 638 | 248 (28.0%) | 89 | 66 | 597 | 572 |
| Either extension (combined) | 647 | 239 (27.0%) | 87 | 66 | 605 | 580 |

The [four-board pilot](THREE_SOURCE_RESULT.md) replicated at 21/35 simple and 28/35 seven. Those four boards overlap this sample. Their 20% loss under the seven rule understated the full sample's 42%. The prior seven include NET, CHWY, DELL, APP, VG, MSTR and CBRS. Applying the same equal-price assumption to earlier filings is provisional. Only VG and CHWY add coverage beyond the traded-class rule, for nine more appearances.

**Planning case — traded class.** The median board loses three candidates. Nine boards lose at least half. November 6 loses the most, 16 of 61. No board empties under any rule. Of 297 tickers, 206 survive every appearance, AAL and SPCX survive some, and 89 disappear. The same restriction loses 239 first touches and 236 complete close proxies. We joined Task 3 by date and symbol and checked feature and label availability only. No outcomes were compared or models refit.

[By session](coverage_by_day.csv) · [By ticker](coverage_by_symbol.csv). Subtract any rule column from candidates to get its loss. Source denotes the available reference route, independent of the final cap decision.

## Where the 248 losses come from

| First unresolved check | Candidate-days | Interpretation |
|---|---:|---|
| Foreign filing route | 172 | 56 tickers with a prior-year 6-K, 20-F or 40-F and no usable recent domestic report. Includes ARM, B and GFI at nine each. These need dated security and share-unit checks. Some may be ordinary shares. |
| ETF or trust | 57 | 24 tickers classified as ETF by the dated roster, including GLD, PSLV and GDX. A fund-specific historical measure is missing. |
| Traded class alone below $10B | 12 | VG ×8, CHWY, CVNA, W and NTSK. Issuer size remains unresolved. Other classes could matter. |
| Simple estimate below $10B | 3 | AAL ×2 and CIFR. These disagree with the recorded scan. Check price lag, shares and corporate actions before attributing the difference. |
| Listing or issuer link missing | 2 | PSKY missing on the selected roster and WBD missing from the SEC lookup. |
| No usable recent report | 2 | HONA and one SPCX appearance. |

The 172 foreign-route and 57 fund appearances explain 92.3% of this gap. Even perfect recovery of both groups would leave 19 misses under this rule. These are data limitations. All 886 candidates qualified on their original boards.

## Method and limits

- Match the earliest archived pre-09:20 scan for each Task 3 session with bars. Keep passes_all and original cap as the benchmark. Infer the cap refresh as the first observed date of the current consecutive run of identical symbol caps in the full scan files. There were 22 inferred dates. Missing sessions, partial boards and unchanged values can obscure actual refreshes.
- Use the most recent of 13 cached Alpha Vantage active snapshots on or before that refresh, up to 11 days old. Normalize class punctuation, require unique NYSE, NASDAQ or NYSE ARCA stock and use the cached current SEC ticker directory as a diagnostic shortcut. Historical identity, share ratios, effective listings and split basis remain unverified. This can overstate or understate support.
- Follow the [three-source protocol](THREE_SOURCE_RESULT.md) with filings strictly before the inferred refresh and share counts at most 180 days old. For 475 appearances the company concept supplied shares. For another 178 the latest eligible 10-Q or 10-K supplied class facts. Match the filing's trading symbol to its security title and corresponding share class. A class worth at least $10B can establish a lower bound on issuer size if the units and price basis agree. It cannot reproduce the exact issuer cap. This recovered 166 appearances without assigning the quoted price to other classes.
- Use the positive-volume raw SIP close two trading sessions before refresh. Every requested comparison had a price. This exploratory lag applies only to market cap. Only counts were retained from these comparisons. No raw SIP archive or training. Data-use clearance remains pending.
- The exercise measures omissions among known passes. It cannot measure false additions, true multi-year coverage, actual keypress coverage or model quality. These boards have now been used for design. Reserve fresh, complete refreshes for an independent full-universe comparison.

## Decision and next check

Keep all archived passes and continue Task 2B on the original boards. For historical expansion, test a dated foreign-issuer mapping first, starting with ARM, B and GFI. Verify disclosure availability, listed unit, share ratio and corporate actions as of each refresh. Then check a fund-specific source against scanner values. Compare both omissions and false additions on fresh full boards before proposing any common training and serving restriction. Keep bulk acquisition on hold.

## Reproduction

From prob_model/task4 with existing ignored reference caches and Task 3 rows, run the offline checks first. The final command repeats bounded in-memory price comparisons and rewrites both summaries.

```sh
../../.venv/bin/python -B -m unittest discover
../../.venv/bin/python -B coverage72.py
../../.venv/bin/python -B coverage72.py --fetch
```

On the original pilot cache, fetch_checks.py with --fetch rosters, then facts, then missing fills supplemental references. Run class_facts.py --fetch for missing covers. Later SEC directory or roster revisions can change results. Preserve the original cache for comparison.
