# Priority 6 · December 18 benchmark sealed

**2026-12-18 09:20 ET.** Verified a December 18 default Schwab build on orb-vm and the committed 08:50 board. Preserved a read-only copy of each in ignored data/benchmark. Custody SHA-256 is `e3eb80f023b6b55c7fade5c0d878f31a65395014c3484b4ffefba3019f467b19`. All three manifests passed. Pending independent preparation, prediction lock and comparison after noon ET once the live pilot is idle. No target results inspected beyond automated custody checks.

## December 17 preparation record

**December 17, 2026 ET · Stage A complete. Stages B and C pending.** Hold the ten-year study. No eligible refresh exists yet. There is no prospective estimate of precision, recall, threshold errors, lost candidates or false additions. Keep recorded boards authoritative.

The local default parquet has a single December 11 built_at. The scanner reuses a cache younger than seven calendar days. December 18 is the earliest expected refresh under that cadence. The [official VM](../../../VM_MIGRATION_PLAN.md) has produced daily boards since December 15 and its cache can differ from the workstation. A new CSV cannot establish the build date. The December 18 capture attempt on December 17 stopped at the date guard before any VM access. No target contents were inspected. No jobs were scheduled. No provider requests, authentication, live writes, message sends or purchases occurred.

## Resume from the orbScanner root

**First preserve the benchmark** after 09:20 ET on December 18, once the official morning commit exists, before the VM cache rotates. This is a manual command. It requires existing read-only instance lookup, SSH access and a known host key for orb-vm. The command does not provision keys or invoke the scanner.

```sh
.venv/bin/python -B prob_model/task4/p6/p6.py capture --day 2026-12-18 --vm
```

The exporter selects the earliest bare pre-09:20 filename on the VM. Capture checks the official commit subject, committed bytes, timestamps, pinned source/config, Schwab feed, uniform build date and scan caps against the full cache. The cache must already have been written when the board was saved. It may be built during the scan. Missing quote rows are counted separately. The snapshot and hashes stay in ignored data/benchmark. The VM path is untested against a live host. File times and commit provenance are evidence, not cryptographic proof of live quotes. Stop on any sign of replay, unexpected overrides, partial transfer or inconsistent history.

If the board uses an older build, capture preserves the evidence and exits pending. Repeat capture on the next session with its actual ISO date, retaining each intervening stale checkpoint. If a genuine earlier build is missing, or a delayed build cannot be proved first, document the gap and reserve another unseen refresh with the director. Do not overwrite snapshots or silently skip dates. A missing board or unavailable VM is a prerequisite failure. Never force a scan or refresh.

**Only after verified capture**, use the same build date below. Run the first line after noon ET, once the live pilot is idle and the exact-date roster is available. The existing ignored key file and permitted provider quota are required. No credentials belong in command arguments. The December 18 cap price session is December 16. This lag never enters the morning screens.

```sh
.venv/bin/python -B prob_model/task4/p6/p6.py prepare --day 2026-12-18 --fetch
.venv/bin/python -B prob_model/task4/p6/p6.py predict --day 2026-12-18
.venv/bin/python -B prob_model/task4/p6/p6.py compare --day 2026-12-18
```

Run each step only after the preceding command succeeds. Omit `--fetch` for an offline preparation repeat. Stop on provider or quota errors and resume from the same cache only when permitted. A failed request counts against the ledger. If the budget is exhausted, retain the partial cache, report the unfinished denominator and hold the comparison. Do not fill gaps with scanner data.

* Preparation reads the exact active roster and precommitted references. Every row survives into the decision file. The primary budget selects up to 128 ordinary stock entries by symbol hash plus 13 reviewed foreign and trust routes. Dates, SEC symbol/title contexts, unit evidence, price and action checks can reduce support. Other listings stay explicit exclusions or unknowns.
* Prediction reproduces from data/reference only. It locks the roster decisions to the input digest. Comparison checks both seals and reruns the independent estimator before opening the benchmark. Detailed joins and the two-sided threshold audit stay in data/comparison/DATE/primary. The CLI prints aggregates and hashes. Copy only permitted aggregates into this report, including the request ledger, coverage, unknowns, matched denominators, event audit, decision and limitations.
* An extension is a separate experiment. If justified and given a separate reference budget, append `--block 1` to each of prepare, predict and compare in that order, then increment sequentially. Each block takes the next 128 stock keys in the same order, shares immutable responses and records its own budget. Do not merge a post-comparison extension into the prospective headline. Conventional funds still need dated class-level units.

## Offline checks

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

## Resources and feasibility

The offline rehearsal took 0.304 seconds inside Python, with 33 SEC cache hits, 119 misses and 26,598,822 cached bytes read. The two ignored prior fixtures occupy 216,895 payload bytes. Zero external requests. The target budget allows one successful roster within three attempts, 320 SEC requests and 12 Alpaca requests, up to 1 GiB of new reference payloads and a 30-minute retrieval window. Fetches are sequential. The pilot cannot resolve the full eligible denominator at this scale. It can measure the cost of abstaining and reveal additions within the processed subset. No full-universe precision extrapolation is supported.

**Ten-year planning scenario.** Assume 520 weekly builds, the rehearsal's 5,995 stock and reviewed routes per build, 50 names per market-data batch and no retries. These are workload assumptions for comparison, not authorization to acquire data.

| Resource | Illustrative demand |
|---|---|
| Active rosters | 520 calls, at least 21 quota days at the prior pilot's assumed 25/day |
| SEC without reuse | Two calls per route per build, about 6.23 million requests or 36 continuous days at 2/s before latency |
| SEC with optimistic reuse | One submission index and 40 quarterly covers per stable issuer, about 246,000 calls or 34 hours at 2/s. At 2 MiB per cover, about 468 GiB for covers alone |
| SIP daily and action batches | 120 batches per source per build, 124,800 calls total or 34.7 hours at 1/s before latency |

The reuse case assumes stable issuers and complete indexes. Churn, amendments, foreign exhibits, events, historical aliases, 4,286 unsupported funds on the rehearsal date, licensing and manual review are extra. No paid service is assumed. A reliable dollar estimate for those gaps is unavailable. Prefer better dated identifiers and fund units if those gaps persist. Keep bulk history, model fitting and cross-broker deployment on hold under the [existing scope](../../ALPACA_CHECK.md#support-update).

## Reproduce and verify

```sh
P=prob_model/task4/p6
shasum -a 256 -c "$P/PLAN.sha256"
shasum -a 256 -c "$P/SOURCES.sha256"
shasum -a 256 -c "$P/CODE.sha256"
.venv/bin/python -B -m unittest discover -s "$P" -v
.venv/bin/python -B "$P/rehearsal.py"
git check-ignore -v "$P/data/benchmark/probe" "$P/data/reference/probe" "$P/data/comparison/probe"
```

Rehearsal requires local ignored Task 4 caches and the preserved December 11 fixture copies. The standalone tests use synthetic data. Git ignore checks passed against root .gitignore line 12. Scanner code, configuration, prior research and the live cache were left unchanged.

| Artifact | SHA-256 |
|---|---|
| [Plan](PLAN.md) | `c57cde8eee3f3307f02b2738441286be58df1d286451482aa39c9c6bc4f324b4` |
| [Source manifest](SOURCES.sha256) | `f586a35f2e1e89bd7a34c9d0b15acfa1895a9a77fd82d92a32fbce9380920578` |
| [Implementation manifest](CODE.sha256) | `a735445ae0f020f83bf845b61839f3cc9c5b20d2835fca799b54cd7a44826203` |
| December 11 prior parquet | `1c8c346f22d5a4be704161ec04ac9c0dcb404123542b871ea0370da5053adaa3` |
| December 11 prior CSV | `c4a700affc6dbc4c2b88dca6e722048659714254dceda1f006dd726cab30b8a9` |
