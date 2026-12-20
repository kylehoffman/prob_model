# Priority 6 · December 18 refresh

**Hold broad acquisition.** The VM refresh is verified and sealed. The frozen preparation run stopped at 12:00:25 ET when the first SEC filing document returned HTTP 403. No further SEC requests were made. **Prediction and comparison remain pending.** No prospective precision, recall, cap errors, flips, additions, screen replay or final-pass losses can be reported. The archived board remains authoritative.

## Custody and request history

* The December 18 cache was written at 01:30:40 ET. The earliest genuine pre-09:20 Schwab board was stamped 08:50, written at 08:51:38 and committed at 08:51:41 on orb-vm in `a1ca4a80d39a3034112093bd4235c9367c317cf4`. The 09:20 capture verified build date, scan provenance, pinned versions and scan-to-cache consistency in 6.545 seconds. Copies are read-only in ignored data/benchmark. No manual inspection of target rows or joins before lock.
* At noon the Task 2C report said the attempt had ended at 09:04 and no pilot process was running. All three manifests passed. The exact-date Alpha Vantage roster and first SEC submission index were received. Matching the failed request digest to the document selected from that index identified a filing archive request. The response code alone does not establish why it was denied.
* The frozen preparation attempt took 4.512 seconds, made one Alpha Vantage and two SEC requests, and had zero cache hits. Successful payloads totaled 1,244,880 bytes. No Alpaca requests, retries, additional blocks or purchases. Authorization stopped the run before the numeric ceilings. Keep the original ledger and cached successes for resumption.

## Offline availability check

[availability.py](availability.py) reuses the frozen listing rules, selection, filing parser and valuation logic with only the two successful responses and earlier Task 4 files. It has no benchmark input and makes no network calls. It records unavailable SEC responses separately from unusable facts. It writes only to ignored data/reference/2026-12-18/availability, leaving primary artifacts and all three manifests untouched. These are **input availability counts**, not a replacement membership result. Two runs produced identical seals. The first took 0.327 seconds. The 33 older SEC file hits contained 26,598,822 bytes. Copies, evidence metadata, full row accounting and seals use 33,322,525 bytes. Local modification times are provenance hints only. Prior submissions may omit later eligible filings.

| Roster category | Rows | Eligible for reference work | In frozen selection | Unit facts locally usable before event and price checks |
|---|---:|---:|---:|---:|
| Stock outside reviewed routes | 8,516 | 6,177 | 128 | 1 |
| Conventional ETF | 6,124 | 4,456 | 0 | 0 |
| Reviewed trust | 7 | 7 | 7 | 7 |
| Reviewed ADR | 3 | 3 | 3 | 2 |
| Other reviewed foreign | 3 | 3 | 3 | 3 |
| **All** | **14,653** | **10,646** | **141** | **13** |

* The active roster had 14,653 distinct normalized keys and 32 punctuation translations. Relative to December 11, 154 keys disappeared and 1,473 appeared. Of the latter, 1,440 report IPO dates on or before December 11. These are roster differences. They do not establish new issues, delistings or ticker reuse. Investigate vendor vintage and symbol history independently.
* Listing rules excluded 3,688 rows, comprising 2,144 venues, 856 descriptions, 683 suffixes and five test issues. Another 319 stayed unresolved before eligibility, including 136 missing identities, 110 changed episodes, 63 ambiguous descriptions and ten unresolved symbols.
* The fixed budget deferred 6,049 stocks. Another 4,456 funds lack a verified unit route. Together these are 10,505 of 10,646 eligible rows. Even perfect resolution within the primary selection could decide only 1.32% of eligible listings. The [director review](../P6_DIRECTOR_REVIEW.md) distinguishes the budget ceiling from estimation quality.
* Within the 141, the offline audit lacked 114 submission histories and the denied filing document. Twelve issuer links were unresolved and one measurement was stale or unavailable. The remaining 13 comprised seven trusts, two traded classes, three other foreign counts and one provisional in-issue count. No action or price checks have run. All 10,965 rows outside the listing exclusions therefore remain unknown in this offline inventory. No missing value was converted to a cap rejection.

## Resume the unchanged primary test

Capture has already succeeded. **Do not recapture or replace the December 18 snapshot.** The morning capture command was `.venv/bin/python -B prob_model/task4/p6/p6.py capture --day 2026-12-18 --vm`. Reproduce the offline inventory separately.

```sh
.venv/bin/python -B prob_model/task4/p6/availability.py
```

The following sequence requires restored permission for the blocked SEC archive request, a post-noon ET window and an idle live pilot. Run from the scanner root. Stop on failure. The original preparation command reuses the roster and submission index and counts all prior attempts. Avoid substitutions, repeated access denials or new blocks. Any revised retrieval method must be disclosed and confirmed on a new unseen refresh under the [plan](PLAN.md).

```sh
P=prob_model/task4/p6
.venv/bin/python -B "$P/p6.py" prepare --day 2026-12-18 --fetch &&
.venv/bin/python -B "$P/p6.py" predict --day 2026-12-18 &&
.venv/bin/python -B "$P/p6.py" compare --day 2026-12-18
```

The price date is December 16 for cap only. The prediction file binds all roster decisions to the hashed reference manifest. Comparison checks the seals and reproduces predictions before loading the target. Keep detailed results private. If a later study is approved, the next 128 eligible stock keys in the same fixed order use `--block 1` on all three steps after primary lock. Continue sequentially only under separate budgets. Conventional funds still require dated class units and split alignment.

## December 18 integrity record

| Artifact | SHA-256 |
|---|---|
| VM universe | `2cf36aa4d45d5c61a9cb000efee6876b4d630ce27ebd6e05493e24621b32b339` |
| Committed scan | `a9eb8b03b5b39c91b0e7f534b3cae5303963a6ba58f00f29bd6e0f7da359deb7` |
| Target custody | `e3eb80f023b6b55c7fade5c0d878f31a65395014c3484b4ffefba3019f467b19` |
| Dated active roster | `aa442747b1f0d8329e704cb72680dcd938727b275667ce269ae696c578a4e70f` |
| SEC submission index | `d46ae71fa5e05eef104a239432b0a3ce6e90db1dd771dec23df3541cfdb524ad` |
| Offline inventory script | `945dc83f2f03b27743244d123867cf0996ae30bcf228ca0fcb42a9d7bca1b700` |
| Offline input manifest | `ce3df73c0521d4a1d2dbf4460adf432bfee57c0610e9bfbb47fb36b37fe2bd5c` |
| Offline row inventory | `a892afe280f9cc2ea1569457fbb0f4bd4995442b94f318688bf8af9aa1bd1726` |
| Offline aggregate | `b65c5c5ba7a3bdc12a1c1e26c422fd6acfa2dc92cfa11e103dbb754b95565673` |

## December 11 rehearsal and offline tests

All **13 tests passed**. The synthetic run covers normalized duplicates and ticker reuse, delistings, pre-IPO prices, filing cutoffs, measurement age, class matching, equality, non-unit ADR ratios, stale and missing prices, corporate actions, trusts, unsupported funds and names absent from the scanner. Changing benchmark caps, venue and pass flags changes the comparison while the prediction digest stays identical. Separate tests reject stale, synthetic, inconsistent and modified files, block comparison before lock, and check cache reuse and request limits.

The December 11 rehearsal exercised listing classification, cached filing extraction and archived screen replay independently. It used the same roster as its own episode baseline, so cannot validate historical identity drift. It made no requests for prices or events and produced no historical membership score.

| December 11 rehearsal | Observed |
|---|---:|
| Active roster rows | 13,334 |
| Venue, issue or test exclusions | 2,936 |
| Ambiguous description, missing identity, symbol or price-date problem | 117 |
| Eligible for reference work | 10,281 |
| Stock entries deferred by the pilot budget | 5,854 |
| Conventional funds without verified units | 4,286 |
| Selected for bounded evidence checks | 141 |
| Unit facts found in prior local cache | 13 |
| Missing cached issuer responses / unresolved IDs / stale or missing units | 119 / 8 / 1 |
| Full prior universe / archived quote rows | 1,136 / 1,136 |
| Coarse survivors / final passes | 176 / 13 |
| Coarse / final flag disagreements | 0 / 0 |
| Incomplete quote rows / fine metric rows | 0 / 30 |

The 13 unit facts include seven trust, three foreign outstanding, two class and one provisional in-issue count. These are extraction results only. Missing cache entries say nothing about provider coverage. Fine replay applies the pinned missing-value behavior to saved inputs. No independent gap, ATR, RVOL or morning quote reconstruction was attempted. The upper bound on added candidates will count every predicted inclusion missing its scan row.

## Planning assumptions from December 17

The offline rehearsal took 0.304 seconds inside Python, with 33 SEC cache hits, 119 misses and 26,598,822 cached bytes read. The two ignored prior fixtures occupy 216,895 payload bytes. Zero external requests. The target budget allows one successful roster within three attempts, 320 SEC requests and 12 Alpaca requests, up to 1 GiB of new reference payloads and a 30-minute retrieval window. Fetches are sequential. The pilot cannot resolve the full eligible denominator at this scale. It can measure the cost of abstaining and reveal additions within the processed subset. No full-universe precision extrapolation is supported.

**Ten-year planning scenario.** Assume 520 weekly builds, the rehearsal's 5,995 stock and reviewed routes per build, 50 names per market-data batch and no retries. These are workload assumptions for comparison, not authorization to acquire data.

| Resource | Illustrative demand |
|---|---|
| Active rosters | 520 calls, at least 21 quota days at the prior pilot's assumed 25/day |
| SEC without reuse | Two calls per route per build, about 6.23 million requests or 36 continuous days at 2/s before latency |
| SEC with optimistic reuse | One submission index and 40 quarterly covers per stable issuer, about 246,000 calls or 34 hours at 2/s. At 2 MiB per cover, about 468 GiB for covers alone |
| SIP daily and action batches | 120 batches per source per build, 124,800 calls total or 34.7 hours at 1/s before latency |

The reuse case assumes stable issuers and complete indexes. Churn, amendments, foreign exhibits, events, historical aliases, 4,286 unsupported funds on the rehearsal date, licensing and manual review are extra. No paid service is assumed. A reliable dollar estimate for those gaps is unavailable. Prefer better dated identifiers and fund units if those gaps persist. Keep bulk history, model fitting and cross-broker deployment on hold under the [existing scope](../../ALPACA_CHECK.md#support-update).

## Reproduce the rehearsal and verify

```sh
P=prob_model/task4/p6
shasum -a 256 -c "$P/PLAN.sha256"
shasum -a 256 -c "$P/SOURCES.sha256"
shasum -a 256 -c "$P/CODE.sha256"
.venv/bin/python -B -m unittest discover -s "$P" -v
.venv/bin/python -B "$P/rehearsal.py"
git check-ignore -v "$P/data/benchmark/probe" "$P/data/reference/probe" "$P/data/comparison/probe"
```

Rehearsal requires local ignored Task 4 caches and the preserved December 11 fixture copies. The standalone tests use synthetic data. The current nested repository explicitly ignores the benchmark, comparison and reference directories. The older rehearsal fixtures are separate. Scanner code, configuration, prior research and the live cache were left unchanged.

| Artifact | SHA-256 |
|---|---|
| [Plan](PLAN.md) | `c57cde8eee3f3307f02b2738441286be58df1d286451482aa39c9c6bc4f324b4` |
| [Source manifest](SOURCES.sha256) | `f586a35f2e1e89bd7a34c9d0b15acfa1895a9a77fd82d92a32fbce9380920578` |
| [Implementation manifest](CODE.sha256) | `a735445ae0f020f83bf845b61839f3cc9c5b20d2835fca799b54cd7a44826203` |
| December 11 prior parquet | `1c8c346f22d5a4be704161ec04ac9c0dcb404123542b871ea0370da5053adaa3` |
| December 11 prior CSV | `c4a700affc6dbc4c2b88dca6e722048659714254dceda1f006dd726cab30b8a9` |
