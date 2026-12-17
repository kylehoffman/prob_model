# Task 2 · Can replay recover a later hotkey press?

**2026-12-16 ET · Hold live equivalence. 0/5 live mornings completed.** On one historical SIP symbol-day, sampling the last trade each second preserved direction at six comparable keydowns but changed the count on all five later-break keydowns. Full history and sampled history can therefore answer different questions. We still need actual Schwab receipt evidence to choose between them.

## Evidence and decisions

| Dependency | Phase 0 disposition | Reason |
|---|---|---|
| Pre-open board, scan ATR, clock, R | Retain for the pilot | Reuse scanner calendar and earliest valid Schwab scan before 09:20 ET, all passes_all rows and original ATR. R = 0.15 × ATR. |
| Native OR, side, extension/R | Hold | Archived extremes already diverge on some names [in Task 1](../ALPACA_CHECK.md). Compare native and identical boundaries at actual arrival times. |
| Same-side count, prior opposite touch, age | Hold. Test explicit sampled replay | Hidden recrosses change later counts. Replay a measured Schwab policy if repeatable. Remove affected inputs if it cannot be reproduced. One second is a stress test only. |
| Spread/R, VWAP distance | Hold | Quote side timestamps, coverage, live bar publication, volume and eligibility are unverified. |
| OR RVOL | Retain for paired testing only | Normalizing reduced the typical archive discrepancy. The upper tail remained material. |
| Minute RVOL and three-minute change | Hold | No complete paired prior-minute archive. Sign agreement is unmeasured on real feeds. |
| Trailing 60 seconds | Remove from this pilot | Level One last size and cumulative volume do not provide equivalent, attributable subminute trades. No trailing-60s test. PM RVOL is separate. |
| Genuine keydowns, outages and restarts | Hold | No presses supplied or observed. Suppress path-dependent state after a known gap, including after reconnect. No durable recovery. |

### Live pilot status

The assignment arrived after the December 16 window. Its 08:50 board had seven valid names. No subscription was attempted. **Zero partial streams, zero completed streams, zero paired live symbol-days, zero genuine presses.** Live misses, spurious crossings, lag, disagreement and missingness rates have zero denominators and are unknown. December 17, 18, 21, 22 and 23 are the next five scanner sessions. The manual runner caps itself to these candidate dates. No unattended jobs or extensions were created.

- The existing scanner token file was present with an expired Schwab access bearer at preflight. A currently valid bearer is needed for price history, user preferences and stream login. No credential refresh, app secret, file write or account change was attempted. Stream entitlements, exclusivity and chart timestamp conventions remain unverified. Do not start a competing connection.
- The supplied Alpaca key worked for delayed SIP samples. Kyle is handling permission for retention, expanded acquisition, derived datasets, private training and non-display use. Confirm applicable Schwab stream and retention rights as well. No raw tape, market rows, credentials or request-level outputs were saved. All real results below are aggregates of in-memory diagnostics. No orders, forecasts, outcomes, fitting, production changes or subscription changes.

## Completed historical checks

### BP · December 15 · SIP versus itself

First alphabetical candidate on the 08:50 board. [Aggregate results](sip_summary.json) cover 09:30–10:30 ET and the prior 15 sessions for bars. One complete run exhausted 16 bar pages (960 bars), three trade pages (24,800 rows) and 13 quote pages (123,558 rows). Repeated engineering runs count once. Historical arrival was simulated at the event instant, final bars at nominal close. Later revisions and original publication times cannot be recovered. No Schwab ticks enter this comparison.

The primary diagnostic uses positive sizes with a nonempty condition set contained in the [adapter whitelist](adapters.py). The list is a study assumption informed by [Alpaca’s condition table](https://docs.alpaca.markets/us/docs/market-data-faq). For instance, condition I can contribute to bar volume while excluded from the price path. B is admitted only on tape C. The alternative admits every positive-size sale. We also retain only the last eligible timestamp group in each half-open second and deliver it at the next whole second, leaving bars and quotes unchanged. No policy is asserted to reproduce Schwab.

| SIP interval | Prints | Eligible | Excluded | I odd lot | O or Q opening flag |
|---|---:|---:|---:|---:|---:|
| 09:30 | 1,300 | 700 | 600 | 593 | 4 |
| 09:31–10:29 | 23,500 | 15,010 | 8,490 | 8,369 | 0 |

Flags can overlap. The opening minute includes continuous trading. Of 1,360 tied eligible timestamp groups, 146 contained distinct prices. Conflicting tied bid and ask updates affected 289 and 301 groups respectively. Same-zone trade ties can leave the latest price unknown until superseded. A tie spanning zones can change all subsequent counts. The eligible replay first lost order **167.191 seconds after 09:35**, the all-sales replay at 167.177 seconds. Neither suffix can establish truth.

| Grid window ET | Keys | Eligible outside | Inside | Stale | No trade | Path ambiguous | Sampled outside |
|---|---:|---:|---:|---:|---:|---:|---:|
| 09:35 | 60 | 6 | 36 | 17 | 1 | 0 | 6 |
| 09:36 | 60 | 0 | 39 | 21 | 0 | 0 | 0 |
| 09:37 | 60 | 0 | 34 | 14 | 0 | 12 | 1 |
| 09:38–10:29 | 3,120 | 0 | 0 | 0 | 0 | 3,120 | 1,011 |
| Total | 3,300 | 6 | 109 | 52 | 1 | 3,132 | 1,018 |

The eligible and sampled arms lacked an outside state at 3,294 and 2,282 keys respectively. Only six keys had both. All were long/long. Sampled/eligible counts were 1/1 once, 1/2 four times and 2/3 once. The single first-break key agreed. The five later keys disagreed. Absolute age error p50/p95 was 0.180/0.349 s. Opposite-touch, extension/R, spread/R and VWAP-distance errors were zero on those six keys. Quote age p50/p95 was 0.092/0.273 s on the six eligible keys. The sampled arm lost four spreads across its 1,018 outside keys.

- The eligible path had 23 crossings before ambiguity. Sampling matched two, missed one and produced no extra crossing in the common interval. Twenty unmatched reference crossings fell in the final second before order failed. They are censored since a sampled update could still be pending.
- All-sales and eligible paths were both outside at five keys, all long/long. Two counts differed. Three crossings matched, three were extra on all-sales and one was censored at its earlier cutoff. Price eligibility alone matters.
- These are correlated seconds on **one symbol-day**. The extra sampled states after order loss cannot validate the policy. No independent success rate or confidence interval follows.

### Archived Schwab bars versus SIP · July 23–August 12

[Archive aggregates](archive_summary.json) give scan IDs, per-symbol paired day counts, exclusion reasons and minute offsets from 09:30. The overlap uses the existing five-bar totals in [the scanner archive](../../scripts/or_volume.py), starting with 15 prior trading sessions from July 1. July 27 lacked candidate bars and July 28 lacked a valid board header. The 13 usable boards had 182 candidates. Each named session below shows paired OR observations over candidates.

| July | Paired | August | Paired | August | Paired |
|---|---:|---|---:|---|---:|
| 23 | 12/13 | 3 | 10/10 | 7 | 19/21 |
| 24 | 5/5 | 4 | 17/18 | 10 | 0/7 |
| 29 | 11/15 | 5 | 1/27 | 11 | 5/6 |
| 30 | 22/22 | 6 | 13/14 | 12 | 13/14 |
| 31 | 8/10 | | | | |

The primary pairing required complete current windows, agreement between the two local current totals and 15 prior five-bar totals per feed. Thirteen lacked a Schwab prior after excluding 33 conflicting current totals (26 on August 5 and seven on August 10). That left **136 symbol-days, 96 symbols, 12 sessions**. Stored historical totals have bar counts but lack individual timestamps. They cannot certify distinct start stamps, adjustment vintages or auction inclusion. No global scale correction.

| Quantity | Pairs | Median absolute relative difference | p95 | Within 1% |
|---|---:|---:|---:|---:|
| Raw OR shares, matched cohort | 136 | 15.82% | 31.81% | 0 |
| OR RVOL, same cohort | 136 | 2.30% | 11.72% | 26 |
| 09:30 raw shares, all usable minutes | 182 | 12.58% | 41.41% | 0 |
| 09:31–09:34 raw shares | 728 | 20.10% | 47.80% | 2 |
| 09:35–10:28 raw shares | 9,827/9,828 | 25.44% | 60.58% | 18 |

Difference = abs(SIP / Schwab − 1). OR RVOL here is the unlogged ratio to each feed’s own prior mean total. Signed median OR RVOL difference was −0.88%. Relaxing the local-total agreement check gave 164 paired days. Using either current Schwab vintage gave 2.34% median and 11.02% p95 after rounding. Local discrepancies alone do not establish their cause. The archive run used 43 SIP pages and 20,769 bars. This is selected historical overlap, with repeated tickers and overlapping baselines. It cannot establish stream equivalence.

Across 866 eligible archive rows from July 23 through December 15, even the union of candidate, stage-2 and liquidity caches contained at most 11 of the 15 necessary **09:34** priors per ticker-day. Thus zero complete opening decision baselines. No paired real minute-change or sign result is claimed. The live runner reads the prior 15 sessions independently via Schwab minute history and SIP raw bars. Confirm split consistency and history versus live chart semantics before interpreting those comparisons.

## How the harness works

- [Inputs](inputs.py) reuse the scanner calendar including early closes. [Historical pagination](https://docs.alpaca.markets/us/reference/stocktrades-1) uses dated symbols, slash-to-period mapping, explicit SIP, ascending times and inclusive end minus 1 ns. A repeated page token, failed read, invalid ordering or truncation invalidates the query. No scoring a capped prefix.
- [Pilot](pilot.py) uses [schwab-py](https://schwab-py.readthedocs.io/en/latest/streaming.html) LEVELONE_EQUITIES and CHART_EQUITY before 09:30 through 10:30. Level One fields 3/35 carry last price/time, 1/37 and 2/38 bid and ask with individual times, 8 cumulative volume and 9 last size. Neither volume field increments a bar. Advancing trade time can reuse unchanged price. Quote or size updates alone cannot refresh the trade. Chart fields 1, 3–7 give sequence, high, low, close, volume and assumed start time in milliseconds. Only the first complete post-close observation is accepted. Early bars and revisions are counted. Verify that convention against a known live minute.
- UTC receipt is timestamped at handler entry, with monotonic time and list order. The SDK can queue frames. HTTP Date gives a coarse offset interval only. Wall versus monotonic drift over 100 ms, socket silence over 15 s, sequence jumps, volume resets, unstamped price changes after 09:35 and disconnects are conservative diagnostic flags. No missing tick can be ruled out from silence alone. Confirm clock synchronization independently before latency interpretation.
- [One engine](core.py) processes both adapters by receipt. Freeze the five distinct, positive-volume minutes with H > L. Buffer eligible post-09:35 prints during late OR publication without revising past decisions. Touch inclusive, rearm strictly inside, flip immediately. Grid keys run 09:35:00–10:29:59. Received-by-key trades must be at most 1 s old. Quote timestamps must precede the key and both ages be at most 2 s. Unique genuine request IDs can be supplied separately to pilot.audit in memory. No keyboard listener is installed.
- A valid outside diagnostic can lack a complete B+Q vector. Missing closed bars or baselines suppress the vector. Spread is separate. [Volume](volume.py) uses only exact clock minutes and the 15 preceding sessions. Missing is unknown. Explicit quiet history can contribute zero. Change is log1p(last closed RVOL) minus log1p(mean of the three previous RVOLs). Compare once per minute at second 59 of the following minute. OR is counted once. VWAP is volume-weighted completed HLC3. Distance uses signed ATR units.
- [Comparisons](compare.py) run native ORs, shared live boundaries only once available, then shared boundaries with 250 ms simulated delay or last trade per second. A retrospective control removes only observed trade lag, retaining bar and quote availability. It is disabled on gaps or reversals. Residual differences can also reflect eligibility, timestamps or corrections. Match crossings chronologically one-to-one on side and source time within 1 s, censor unmatched final-second events and stop at the first path failure. Matching tolerance is exploratory. First/later means same-side count 1/greater than 1. Errors use same-side pairs. Quantiles use inclusive interpolation.

### Offline verification

[Injected differences](fixture_summary.json) on one fictitious symbol-day gave 3,300 grid keys. Native boundaries gave five matched crossings and one extra. Fixed boundaries exposed one missed recross and one extra, with five matches, median/p95 observed synthetic lag 120/120 ms. Fixed-grid outside pairs were three long/long and two short/short. Three of four comparable later keys differed in count. Two of 55 volume changes disagreed in sign. These are programmed examples only. **21 tests passed** including identical numeric vectors on identical observations, future suffix invariance, gaps, reconnects, page boundaries and a mock subscription. The installed SDK emitted a websockets legacy deprecation warning.

### Reproduction from scanner root

Scanner HEAD 5299fca, Python 3.13.5, pandas 3.0.5, pandas-market-calendars 5.4.0, schwab-py 1.5.1 and pytest 9.1.1. The task directory was untracked at execution. Commands print aggregates only.

```sh
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.fixture
.venv/bin/python -B -m prob_model.task2.archive
.venv/bin/python -B -m prob_model.task2.pilot
```

The last command checks local bearer readiness and exits without connecting. For authorized bounded historical diagnostics only, the following read delayed market data in memory.

```sh
.venv/bin/python -B -m prob_model.task2.archive --fetch --key-file prob_model/key.txt
.venv/bin/python -B -m prob_model.task2.probe --fetch --key-file prob_model/key.txt
```

For an eligible morning with a valid bearer and confirmed exclusive use of the streamer, invoke manually after the pre-open board appears and before 09:30. The flag asserts exclusivity and cannot discover another client. Keep the process alive through the 15-minute delay and subsequent comparisons. Exiting loses the in-memory observations. A partial or missing day stays partial or missing.

```sh
.venv/bin/python -B -m prob_model.task2.pilot --observe --exclusive-stream --key-file prob_model/key.txt
```
