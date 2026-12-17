# Priority 9 · Acquisition budget

**Spend so far is zero.** Only the synthetic fixture below was run. All other costs are planning scenarios using existing aggregate evidence. No network, quota, purchase or real acquisition. Decimal MB and GB throughout. [Reproduce the arithmetic](costs.py) from the scanner root with `.venv/bin/python -B prob_model/task4/p9/costs.py`.

## Evidence and measured local fixture

* The [72-board aggregate](../coverage_by_day.csv) has 886 candidate-days, 4 at the inclusive 10th percentile per board, median 10 and maximum 61. [Sourcing](../../DATA_SOURCING.md) reports 297 distinct tickers, 1,138 universe and 206 coarse on average. Future 252/2,520-session cases use approximately 12.3 final names/day. These are extrapolations without a validated future roster.
* [Task 1](../../ALPACA_CHECK.md) observed about 11 MB uncompressed JSON and 9–12 s per **ten** capped quote pages. Some 55-minute trade samples exceeded 100k records. Ten pages did not exhaust those quotes. The hour, per-name distributions, wire compression, older coverage and entitlements remain unmeasured.
* One run of `.venv/bin/python -B prob_model/task4/p9/prototype.py` on this Mac, Python 3.13.5, PyArrow 25.0.0, SQLite 3.49.1. Three in-memory fake pages, 30,000 generated trades, no wire bytes. First publication including verification took 0.0646 s, verified hit 0.0192 s with zero additional calls. Peak process RSS 153,993,216 bytes on Darwin. Sampled just before commit 3,140,895 bytes on disk, after close 3,099,343 bytes including 309,967 bytes of Zstd Parquet. Temporary directory then deleted. The disk sample is not a continuous high-water measurement. SQLite retains freed staging pages. Synthetic regular prices and sizes compress easily. Timing excludes imports, calendar lookup, setup and data generation. Never multiply this speed or compression ratio into a real feed forecast.

## Market data · frozen-board path

Assume one hypothetical permitted historical feed. USD 0 incremental provider fee in **each** case only if the existing Basic allowance and intended use are confirmed. No plan upgrade, storage purchase or live subscription assumed. Unknown fees require a new budget. Storage, labor and electricity are excluded from dollar totals. A second feed requires its own coverage and cost model.

* Let D be sessions, N candidate-days, Q selected quote windows. Request [09:30,10:30) ET trades for all N, same interval quotes for a preregistered subset of ceil(board size/5) chosen independently of outcomes. Across the archive this sums to 204. Use Q=714/year, 7,140/decade at similar density. Count no all-market ticks.
* Per name assume 2/8 trade/quote pages on quiet days, 6/15 typical and 12/30 busy, at 10,000 rows/page. Use typical depth for aggregate scenarios, independently of board size. These are sensitivity assumptions, not sampled percentiles of traffic. Allow 1.1 MB/page for both trades and quotes. Use uncompressed body size as transfer proxy. Actual wire and decoded bytes must be metered separately.
* Include 60 minute bars × (today + 15 priors) × N at 100 bytes/row. Batch each board by date, up to 100 names, one bar page per date at these sizes. Use 16D calls and no cross-board reuse for planning. In operation take the union of (security, session, feed, policy) before fetching. Actual savings require overlap counts. No daily/PM refresh or reference calls on the frozen route assuming verified mappings already supplied. Missing mapping costs are separate.
* Calls = trade pages + quote pages + 16D. At 1.1 s per serial call including pacing and routine validation, reserve 18.3 min per 1,000 calls. This is below the proposed 120/min request cap. Rate-only floor at that cap is calls/120 minutes. A slow connection, retries, partial pages, revisions and transformations add time. Budget with no concurrency or retry discount.
* Estimate 24/32/32 compressed bytes per trade/quote/bar plus 10% for catalog and indexes. One retained revision. Peak disk = retained + 512 MB working reserve for bounded staging, journals and compaction, assuming rolling capped shards and no full duplicate snapshot. Shared unchanged objects count once. Additional retained versions add actual changed bytes and metadata. Plan **512 MB peak RAM per case** for a single streaming worker (roughly 160 MB runtime, 128 MB page/column buffers and 224 MB encoder/overhead margin). These are design allowances requiring measurement, not enforced limits in the proof.

| Scope | D / N / Q | Calls | Transfer MB | Wall min | Retained MB | Peak disk MB |
|---|---:|---:|---:|---:|---:|---:|
| Quiet | 1 / 4 / 1 | 32 | 18.0 | 0.6 | 5.1 | 517.1 |
| Median | 1 / 10 / 2 | 106 | 100.0 | 1.9 | 26.7 | 538.7 |
| Busy stress | 1 / 61 / 13 | 1,138 | 1,240.1 | 20.9 | 332.6 | 844.6 |
| Archive | 72 / 886 / 204 | 9,528 | 9,298.7 | 174.7 | 2,510.5 | 3,022.5 |
| Year | 252 / 3,100 / 714 | 33,342 | 32,538.6 | 611.3 | 8,785.1 | 9,297.1 |
| Decade | 2,520 / 31,000 / 7,140 | 333,420 | 325,386.0 | 6,112.7 | 87,850.8 | 88,362.8 |

Example archive breakdown is 5,316 trade pages + 3,060 quote pages + 1,152 bar pages. At 15 pages for **all** 886 quote windows instead, add 10,230 calls, 11,253 MB and 187.6 min. At 30 pages for only the 204 selected names, add 3,060 calls. The first scaling risk is uncertain terminal page depth, particularly quotes. At sampled pacing the serial request path binds before the nominal rate ceiling. Rights and observability are earlier go/no-go constraints.

### Optional subminute baseline · excluded from v0.3

A trailing-seconds experiment would need much more history. Let U be distinct additional prior symbol-sessions after subtracting reusable current windows. Extra calls = U × assumed trade pages/name. Shown here U=15N with no overlap, same rates, sizes, scratch, RAM and conditional USD 0 assumption. These figures exclude quotes. Prior activity can differ substantially. An authorized one-second aggregate alternative would need up to 3,600 × U slots plus proven condition and time alignment. It cannot reconstruct ordering within a second.

| Additional only | Calls | Transfer MB | Wall min | Retained MB | Peak disk MB |
|---|---:|---:|---:|---:|---:|
| Quiet | 120 | 132 | 2.2 | 31.7 | 543.7 |
| Median | 900 | 990 | 16.5 | 237.6 | 749.6 |
| Busy | 10,980 | 12,078 | 201.3 | 2,898.7 | 3,410.7 |
| Archive | 79,740 | 87,714 | 1,461.9 | 21,051.4 | 21,563.4 |
| Year | 279,000 | 306,900 | 5,115 | 73,656 | 74,168 |
| Decade | 2,790,000 | 3,069,000 | 51,150 | 736,560 | 737,072 |

## Market data · independent reconstruction increment

Separate synthetic planning case for a continuous run of D sessions at 1,138 members. Real archived dates are discontinuous. The 72-day line is a **contiguous equivalent**. Expand actual dates and take their union before quoting a job. The one-day line includes a cold start for any board size. Assume a stable roster, 26 seed daily dates for 25 full sessions plus a possible half day, 20 prior PM dates and D rolling additions. Use the calendar for the exact count. Add entrants and longer holiday/short-session histories as needed.

Budget six daily batches of ≤200 symbols and 19 PM batches of ≤60 per date, up to 150 minutes per symbol [07:00,09:30) for reuse. Calls = 6(D+26) + 19(D+20). Dense rows = 1,138 × [(D+26) + 150(D+20)]. At 100 bytes transferred and 32 compressed bytes per row use the same overhead, RAM, fee and pacing assumptions. At 08:50 permit only the first 110 minutes for today's scan. Later PM rows are prior inputs for later days only. An 04:00 native window would be 330 minutes and need smaller batches. This case models a bar proxy. True historical scan quote snapshots require an additional entitled product with unknown coverage and price.

| Additional only | Calls | Transfer MB | Wall min | Retained MB | Peak disk MB |
|---|---:|---:|---:|---:|---:|
| Any one board | 561 | 361.5 | 10.3 | 127.3 | 639.3 |
| 72 sessions | 2,336 | 1,581.6 | 42.8 | 556.7 | 1,068.7 |
| Year | 6,836 | 4,674.7 | 125.3 | 1,645.5 | 2,157.5 |
| Decade | 63,536 | 43,647.5 | 1,164.8 | 15,363.9 | 15,875.9 |

Cap pricing before membership is separate. For a hypothetical 6,000-listing roster allow 30 additional daily batches of 200 per refresh for a single lagged price date, 0.6 MB, 33 seconds and 0.2112 MB retained per refresh before reuse. This cannot price unknown action feeds or complete issuer histories.

## Reference budgets · alternatives pending Priorities 7 and 8

These hypothetical interfaces have no verified supplier support. Zero reference pulls for frozen boards with verified IDs. For reconstruction, use one cold refresh, 22 inferred archive refreshes from the [audit](../BOARD_COVERAGE.md), 52 per year, 520 per decade. Add seed refreshes if warmup requires them. Use independent queues, 256 MB peak RAM for either serial reference worker, 64 MB scratch, retain half of body bytes plus 10% overhead. Do not sum peak reserves for sequential phases. Add their retained bytes and use the maximum working reserve.

* **Public** assumes a previously seeded reference store, one 2 MB dated roster plus 200 changed issuer/action/sponsor documents at 50 kB each, 2 s/call, USD 0 fees if permitted. This is an incremental scenario. Initial reference hydration, manual unit reconciliation and unavailable history remain unpriced. For 6,000 separate 50 kB documents instead of 200, add 5,800 calls, 290 MB and 193.3 min for that refresh.
* **Paid** assumes six pages of 1,000 dated listing records at 500 bytes each, 1 s/call. For each row budget M × monthly fee + calls × per-page fee + applicable exchange, export, renewal and retention fees. M is the required paid months including any minimum commitment. As a sensitivity only, USD 100/month flat would cost USD 100 for a permitted single-month extraction of any of these runs, USD 1,200/year or USD 12,000/decade of continuous service. No actual offer or right to cancel and retain is established. Authorized paid spend is USD 0.

| Route × refreshes | Calls | Transfer MB | Wall min | Retained MB | Peak disk MB |
|---|---:|---:|---:|---:|---:|
| Public ×1 | 201 | 12 | 6.7 | 6.6 | 70.6 |
| Public ×22 | 4,422 | 264 | 147.4 | 145.2 | 209.2 |
| Public ×52 | 10,452 | 624 | 348.4 | 343.2 | 407.2 |
| Public ×520 | 104,520 | 6,240 | 3,484 | 3,432 | 3,496 |
| Paid ×1 | 6 | 3 | 0.1 | 1.65 | 65.65 |
| Paid ×22 | 132 | 66 | 2.2 | 36.3 | 100.3 |
| Paid ×52 | 312 | 156 | 5.2 | 85.8 | 149.8 |
| Paid ×520 | 3,120 | 1,560 | 52 | 858 | 922 |

## Proposed bounded measurement after Gate A and approval

Preselect one authenticated quiet, median and busy development board by size only. Freeze feed, mappings, exact rights, delays and sample IDs before requests. Start with bars and candidate trades. Add the fixed quote subset only within remaining budget. No labels, subminute histories, roster acquisition or concurrent live-pilot usage.

* Limit the whole run to USD 0 incremental spend, 1,500 calls including retries, 1.8 GB decoded or wire bytes, 40 minutes, 512 MB peak RSS and 1 GB incremental local disk. Require ≥2 GB free reserve. Cap each candidate endpoint at 40 pages. The three planning rows total 1,276 calls and about 1.36 GB. Stop before exceeding a limit, leave the shard partial and report censored depth. No automatic expansion.
* Stop immediately for unclear permission, account conflict, unresolved mapping that changes query scope, schema/order/precision anomaly, conflicting duplicate, checksum failure or inconsistent revision. Pause on rate limiting, respect headers, stop on repeated rate limiting or exhausted retries. Never accept a prefix as complete.
* Record permitted counts by board, endpoint and name, completed pages, bytes on wire and decoded, elapsed and throttled time, actual peak RSS, staged/retained disk, gaps, unknowns, terminal evidence and repeat-read hits. Measure retention eligibility before persisting. Review the observed depth distribution, lost support and revised cost before any archive decision.
