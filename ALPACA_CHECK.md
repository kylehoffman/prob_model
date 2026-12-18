# Phase 0 · Task 1 · Alpaca historical SIP

**2026-12-16 · Technical access confirmed on samples. Feed equivalence unresolved. See the [support update](#support-update) for usage scope.** Run locally via authenticated, read-only GETs to data.alpaca.markets/v2/stocks with explicit SIP, dated symbols and raw bars. Only aggregate checks were retained. No purchase, orders, account changes, support message or model training.

## What the supplied credentials returned

- SPY on June 15 (June 17 for 2019, 2024 and 2025) in every year 2016–2026 returned premarket bars in [07:00,08:50), all five OR minutes, and trades and quotes in [09:34:00,09:34:10) ET. No annual sample was truncated. Premarket counts varied from 85 to 110 minutes. Absent minutes require a no-trade versus outage check. December 15, 2015 was empty. AAPL returned a bar on January 4, 2016. Start training only after warmup.
- Additional one-minute spot checks returned records under FB on 2022-06-08, META on 2022-06-10 and TWTR on 2022-10-20. ORCL returned 52 daily bars for Oct 1–Dec 14, 2026. This does not establish a complete point-in-time universe, security identity or delisting coverage.
- No decreasing timestamps in the short annual samples after nanosecond parsing. In 2016, 78 of 155 SPY trade records repeated a timestamp already seen. In 2017, 144 of 243 did. Both samples had millisecond granularity. In 2026, 28 of 672 repeated a timestamp. Do not invent cross-stream order or sort ties by price. Quantify ambiguous excursion counts and labels using alternative feasible paths. Evaluate early years separately.
- No historical outcome labels were built. Coverage checks on reserved years used SPY before 09:35 only.

### Longer post-OR probes

Each interval runs 09:35–10:30 ET, capped at ten 10,000-record pages per endpoint. A plus sign means more pages remained.

| Date | Symbols | Trades | Quotes |
|---|---|---:|---:|
| 2016-01-05 | AAPL | 47,130 | 100,000+ |
| 2020-03-03 | MSFT | 100,000+ | 100,000+ |
| 2022-11-28 | SPY | 71,479 | 100,000+ |
| 2026-12-15 | BP, NET, ORCL combined | 100,000+ | 100,000+ |

The last quote request reached its cap inside BP. Individual short windows confirmed all three names supplied trades and quotes. Never treat later symbols in an incomplete page sequence as missing. Ten quote pages took 9–12 seconds and roughly 11 MB of uncompressed JSON in this probe, including client pacing. These symbols are too few to price a decade. Start with trades on candidates and limited quote intervals to measure incremental value and cost. Skip a full quote archive until justified.

## Scanner overlap and decision

The first recorded pre-09:20 boards from July 22 through December 15, 2026 with archived candidate bars yielded 72 boards and 886 candidate symbol-days. Three local windows failed the five-minute checks. All 883 remaining windows had the five corresponding SIP bars. Schwab class-share notation required BRK/B → BRK.B for Alpaca. The observed rate-limit header was 200.

| Paired opening-range check | Result |
|---|---:|
| Both H and L identical | 831/883 (94.1%) |
| Both within one cent | 837/883 (94.8%) |
| Either differs by over five cents | 33/883 (3.7%) |
| Total OR volume within 1% | 2/883 (0.23%) |
| Absolute relative volume difference, median / 95th percentile | 14.97% / 32.30% |

Volume statistic = abs(SIP OR shares / scanner OR shares − 1). It measures the size of the difference, not a signed bias. Median per-minute differences on three example boards (October 30, November 6, December 15) persisted through 09:31–09:34, ranging from 12.44% to 20.26% over those later minutes. Removing the first minute alone is unlikely to reconcile the samples.

**Task 2 follow-up.** Compare matched 15-session same-minute RVOL baselines separately within each feed, then compare normalized levels, three-minute acceleration signs, VWAP and inferred break counts at identical decision times. A stable scaling difference can cancel in RVOL. A single cross-feed correction factor is unjustified. Check trade conditions, odd lots, auction treatment, corrections and adjustment policy before attributing a cause. Distinguish archived Schwab bars from the live stream. Do not train on SIP volume and silently feed raw Schwab volume into the same transform.

## Rights and cost decision

[Alpaca Basic](https://docs.alpaca.markets/us/docs/about-market-data-api) lists free historical access since 2016 and 200 requests per minute. The [FAQ](https://docs.alpaca.markets/us/docs/market-data-faq) permits historical SIP queries ending at least 15 minutes ago without a paid subscription. The [Historical API](https://docs.alpaca.markets/us/docs/historical-api) explicitly discusses backtesting and trading strategies. No paid upgrade was needed for these requests. The API probe did not establish the account's billing tier or accepted contract versions.

[General terms](https://files.alpaca.markets/disclosures/library/TermsAndConditions.pdf) describe personal noncommercial use. The [Securities customer agreement](https://files.alpaca.markets/disclosures/library/AcctAppMarginAndCustAgmt.pdf) restricts reproduction and distribution without written consent and references exchange agreements where applicable. A brokerage agreement may differ from paper-only terms. Keep the original correspondence with the applicable account terms. This report records support guidance and does not establish which agreements Kyle accepted.

## Support update

Kyle supplied Alpaca Support’s written reply on December 17, 2026. Support confirmed Basic permits personal, noncommercial historical SIP research, backtesting, internal local storage, derived features and labels, and model training for the user's own Alpaca account within API limits. Support also confirmed internal non-display use for that account. No redistribution, resale, sublicensing or customer-facing products. The reply gives no specific indefinite retention or post-termination guarantee.

**Follow-up confirmed by Kyle on December 17, 2026.** Kyle reports that Alpaca Support confirmed Basic permits training and using the model as described in his follow-up. This covers personal offline training on historical SIP data and running the resulting local model with Schwab live inputs for private probabilities and discretionary manual Schwab trades. The first reply left this open. This entry records Kyle’s summary of the follow-up, not a verbatim copy. Preserve both replies with account records.

**Scope.** Close the Alpaca cross-broker question for this workflow. No inference about indefinite or post-termination retention, redistribution, automated trading, other providers’ permissions or expanded uses. The support update supersedes earlier pending language in prior research snapshots.

**Project decision.** Proceed with the observation pilot under its own prerequisites. A bounded acquisition study follows Gate A. Full history still depends on universe fidelity, cost and source-specific permissions. No deployment decision follows from licensing alone.

## Reproduction

From the scanner root, with credentials kept local and ignored by Git, run the following commands. The first probe caps pages. The second checks annual windows and compares archived boards. The rename, daily, timestamp precision and per-minute spot checks were separate diagnostics.

```sh
.venv/bin/python -B prob_model/probe_alpaca.py --fetch --key-file prob_model/key.txt
.venv/bin/python -B prob_model/check_sip_coverage.py --fetch --key-file prob_model/key.txt
```
