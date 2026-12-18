# Priority 9 · Mac-local historical acquisition

**Recommend frozen boards first.** Keep the first authentic passes and their original ATR. If Gate A clears, measure one historical feed on three preselected boards before scaling. Keep historical membership reconstruction independent. No source choice, download, recorder, feature approval, training or rollout follows from this design.

Scope is [v0.3](../../SPEC.md), [contract](../../CONTRACT.md) and [gates](../../VALIDATION.md). Scanner code inspected at 3782878a3205b5bbac25071097c2b749a280885a. [Schema and examples](SCHEMA.md) define the records. [Budgets](COSTS.md) separate assumptions from measurements.

## Data flow

```text
                   permission and capability check at every edge
 frozen scan bytes + clock + version          dated independent listing population
       |                                         + issuer/class links + actions
       |                                         + known units + compatible prices
       |                                                     |
       |                                           refresh membership ledger
       |                                                     |
       |                      quote snapshot OR tagged bar approximation + prior close
       |                                                     |
       |                          coarse flags -> daily + PM history -> fine flags
       |                                                     |
 observed board + original ATR                 reconstructed board + computed ATR
       |                                                     |
       +----------- separate cohort IDs, never fill one from the other
                              |
                dated mapping + eligibility ledger
                              |
              candidates only, per feed and session
            /                    |                     \
 15 prior minute windows   current bars + trades    selected quotes
            \                    |                     /
               immutable authorized input snapshot
                              |
        source replay OR measured arrival stream -> Task 2 state
                              |                         |
              synthetic queries OR real presses   path diagnostics
                              |
           frozen decision ID and permitted observation
                              |
             separate, later outcome process only
```

### Adapter boundaries

Every adapter exposes capabilities by date, product, feed, venue and purpose. Return typed records with evidence and coverage, including unsupported, unavailable and unknown. Never silently fall back to a different feed, current roster, generic cap or inferred timestamp.

| Proposed interface | Contract |
|---|---|
| `Archive.board(session, archive_manifest)` | Mirror [inputs.board](../../task2/inputs.py) over a sealed allowlist. Choose earliest genuine nonempty all-Schwab scan before 09:20 ET with the required columns and valid Boolean flags. Hash and pin it. Keep every passes_all row regardless of rank, sizing, account or subsequent trades. Preserve source symbol, decimal ATR, version and time precision. Flag invalid ATR, duplicate/blank names and mapping failures per row. Missing board is a missing session. Never switch to a later scan to improve support. |
| `Reference.roster(effective, known_before, vintage)`, `resolve(listing, at, known_before)`, `facts(unit, known_before)`, `actions(id, interval, vintage)` | Enumerate all dated listings including future delistings. Require historical exchange, test/issue flags, descriptions, class and issuer evidence, unit basis, announcement and effective dates, availability and revision coverage. Require dated provider aliases for archive joins too. Unsupported history remains visible. |
| `Universe.refresh(reference_snapshot, cutoff, policy)` | Pure membership ledger for the entire independent population. Reuse its ID until the next proven refresh. Seven **calendar** days is the configured cache lifetime. Skips, rebuilds and stale checkpoints need evidence. Without observed timing, version a simulated schedule and mark it exploratory. Never call the live universe builder, even with an as-of date. |
| `Market.pages(query, cursor)` | Typed pages for daily RTH, PM or RTH minutes, scan quotes, eligible trades or bid/ask. Declare venue coverage, condition, auction and odd-lot treatment, time semantics, adjustment, order guarantees, correction support, revision token, delay, limits and evidence of completeness. Refuse unsupported combinations. |
| `Screen.run(membership, quote_mode, as_of, inputs, pins)` | Only dated in-memory frames and pinned code/config. Output per-row flags, metrics, unknowns and input IDs. No pipeline orchestration, default feed, scanner cache or account dependencies. |
| `Windows.plan(board, candidates, calendar, feed, quote_sample)` | Emit the union of required intervals by mapped security and session plus reasons for exclusions. Keep the board denominator. Restrict the high-volume endpoints to candidate mornings. Quote sample chosen before looking at activity, with inclusion rules saved. |
| `Snapshot.open(id, purpose, clock_mode)` | Check permissions, hashes and coverage, then stream immutable partitions. Supply ordered inputs to the common engine. An unavailable observation includes its reason. No outcome interface in the input reader. |

### Three different fidelity checks

1. **Stored-input replay.** Feed archived quote fields and archived fine metrics back to pinned [coarse_screen and fine_screen](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/src/orb_scanner/screen.py). Recombine as coarse AND fine, preserve nulls and warn on dead fields. The [December 11 rehearsal](../P6_DIRECTOR_REVIEW.md) reproduced 176 coarse and 13 final passes including 30 incomplete fine rows in the input. This checks flag logic only.
2. **Independent market and screen check.** Hold membership fixed. For the coarse frame map lastPrice, closePrice and totalVolume to last_price, prior_close and total_volume at the actual quote watermark. A bar alternative uses last positive-volume PM close, prior RTH close and summed PM volume per [pipeline](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/src/orb_scanner/pipeline.py). Tag it separately. Quote volume coverage, live partial minutes, timestamp and batching differences can change who survives. Measure field differences, missing names and both directions of flag changes, then compare independently computed metrics on the union of survivors. Live-only values without historical evidence remain unavailable.
3. **Independent population check.** Apply the dated [directory and issue rules](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/src/orb_scanner/universe.py) before screening. Remove tests, dollar issues and non-class suffixes, allow plain and .A/.B/.C, apply the suffixed-name and provider-description non-common exclusions, and translate provider punctuation only after resolving identity. NYSE, NASDAQ and ARCA, inclusive USD 10B minimum, no explicit ETF/ADR or shortable gate. Description exclusions can still matter. Compare additions, omissions, unknowns, class identity, cap vintage and threshold flips on untouched full refreshes including rejects. Report selection deferrals separately from unsupported instruments and failed valuations. A probability sample needs inclusion probabilities and uncertainty. Exact membership needs enumeration. The 711/886 estimate on known passes and 27/1,136 budget overlap cannot establish recall on new refreshes.

Use the [dated config](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/config/default.yaml) for each run. Current defaults imply a coarse absolute gap of 1–30.5%, USD 250k approximate turnover and USD 5 price floor. Fine uses 1.5–30%, PM RVOL ≥2, ADV ≥500k and (100k PM shares or USD 10M PM turnover), ATR ≥USD 0.50. Float disabled. Preserve original inputs even when current defaults differ. No ranking limit in cohort selection.

## Clocks and warmups verified against code

Use [mcal](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/src/orb_scanner/mcal.py) and the pinned NYSE schedule in America/New_York. Reject closed dates, honor actual open/close and exceptions, store UTC ns and ET session. Require normal opening window for this policy. 09:30 is 14:30 UTC before March 8, 2026 and 13:30 after the spring change. Anchor prior windows at `p = prior_session(D)`. Never subtract civil days for bars.

| Dependency | Exact dates and consumption |
|---|---|
| Daily, reconstructed survivors only | [pipeline](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/src/orb_scanner/pipeline.py) requests max(ADV20, ATR14 + 1, PM20) + 5 = **25**. [cache](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/src/orb_scanner/cache.py) uses trading_sessions(p,25) excluding half days, union {p} for the gap. Mark full members is_baseline. Require settled RTH data and known availability. Calendar close + 15 min is a scanner guard, insufficient evidence of publication by itself. [ATR](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/src/orb_scanner/metrics/volatility.py) needs ≥15 bars but runs EWM alpha 1/14, adjust=False on the supplied full window. Recompute over those 25, including first high−low. [ADV](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/src/orb_scanner/metrics/liquidity.py) takes the last 20 full volumes. [Gap](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/src/orb_scanner/metrics/gap.py) needs exactly p, including a half day. On Nov 30, 2026 use Nov 27 for gap and Nov 25 as the last full session. The coarse bar path requests five full days plus p, already covered by the larger set. |
| Premarket, reconstruction | trading_sessions(p,20,include_half_days=True). Use session_mask, pm_bars_through, [build_pm_profile and time_bucketed_rvol](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/src/orb_scanner/metrics/rvol.py), gap_pct and liquidity on the same dated frames. Config starts 04:00, [Schwab history observed from 07:00](https://github.com/kylehoffman/orbScanner/blob/3782878a3205b5bbac25071097c2b749a280885a/BUGS.md). Keep the 04:00 bucket origin. Compare an explicit 07:00 coverage mask against a separately tagged native feed. Never mix them. Baseline is median cumulative shares at each 15-minute bucket, interpolated at scan time with a 1,000-share minimum. At 08:50 use prior 08:45 and 09:00 endpoints, weight 1/3 toward 09:00. Store prior coverage to 09:30 for arbitrary scan times. Today use only completed, available bars before the cutoff, e.g. 110 potential minutes from 07:00 to 08:50. Sum close × shares for turnover. |
| Candidate participation only | [prior](../../task2/inputs.py) takes 16 sessions through D including half days, drops D. [Baseline](../../task2/volume.py) requires the **15** exact preceding trading dates, independently per feed. Store 60 minute slots starting 09:30 per session. Match by clock slot, never observed row number. Mean prior shares for each minute and mean of 15 complete five-minute OR totals. Explicit prior zeros allowed, missing/duplicate volumes and zero sums unavailable. No extra thinness threshold inferred. Minute change uses the current completed ratio and preceding three ratios. No PM denominator reuse. |

Scanner parity diagnostics can reproduce its partial daily warnings and PM zero filling for absent days, including pre-listing days. For independent support require known full coverage and identity before calling these helpers. Never turn a transport gap, pre-listing period or omitted name into a quiet session. Isolate any documented no-print convention to the PM adapter. Retain unknowns even if the scanner would produce a Boolean failure. Delay the first supportable date when history is short. The archive route requires neither rebuilt daily nor PM histories for membership or ATR.

### What was observable

* Source replay keeps provider event time and any documented availability. A final tape without vintage or publication history supports a clearly marked source-time diagnostic only. Simulated delay is a scenario field. Never populate actual receipt from event time, a historical download or a guessed lag.
* Live comparison uses actual receipt order, wall and monotonic times and the frozen watermark at t, processing received events first on an exact tie. Separate real request IDs from grid keys. Keep [strict and current views](../../task2/DIRECTOR_2B.md) on the same sequence. Unknown tie order can invalidate history while a later clean trade restores E. A real gap requires independent recovery of all dependencies. Preserve uncertain ordering without a price sort.
* Use [Task 2](../../task2/core.py) with eligible trades and bars in [09:30,10:30), requests in [09:35,10:30). Freeze H>L from five distinct completed positive-volume OR bars available by t. Use the latest eligible unambiguous E with source ≤t, age ≤1 s. Quotes never refresh E. Require both quote sides strictly before t, age ≤2 s and valid uncrossed prices for spread. At 09:35:12 the newest possible minute starts 09:34. If late, suppress the dependent value. No 09:35 bar or later backfill. Cumulative typical-price VWAP uses completed bars only. Preserve inside/unavailable reasons, side, E and R=0.15 × original scan ATR on the same price basis. No count required.
* A separate future reader may later use an independent path strictly after t and before 10:30 against the frozen bracket. Missing paths and inconsistent barrier order remain unknown. Keep labels, revised data, future roster decisions and future requests inaccessible to earlier features. Test suffix invariance before any dataset release. Group overlapping/same-day requests, use chronological blocks with a one-session buffer, purge overlaps and seal confirmation data.

## Storage choice and updates

| Local option | Trade-off |
|---|---|
| SQLite alone | Atomic indexed metadata, convenient for small dimensions. Tick rows, indexes, rewrites and journal space compete for one writer. |
| Partitioned Parquet alone | Efficient selective columns and compression with installed PyArrow. A directory listing cannot prove completeness, transaction boundaries or dependency lineage. |
| DuckDB over Parquet | Useful later for exploratory analytical joins. Adds a dependency and still needs a snapshot and rights policy. |

**Choose SQLite catalog plus immutable Zstandard Parquet** on one local Mac volume. No server. Proposed private, ignored root `prob_model/task4/p9/data/` for a separately authorized pilot only. Git ignore rule checked. Keep outside sync, indexing, backups and shared scanner caches. Restrict directory to owner, files to owner read/write, use encrypted local storage. No real root created here.

```text
catalog.sqlite                       sole publication authority
stage/<job_digest>/                  incomplete, resumable if permitted
objects/v1/<rights_domain>/<feed_code>/<kind>/YYYY-MM[/DD]/<sha256>.parquet
```

Use opaque codes. Partition reference and membership by refresh month, daily/PM summaries, boards and RTH minute bars by month, PM minutes by month with size splits, candidate trades/quotes by session and kind. Sort by security, session, event and reliable source sequence, preserving page ordinal for forensic replay only. Target 16–32 MB row groups and 64–128 MB files, roll oversized sessions, combine small adjacent days within a month and permission domain. Never create a file per symbol, minute or page in the final layout. Append small deltas then compact in a new snapshot with equivalent logical hashes. Share immutable objects across allowed snapshots, never across purge domains. Deduplicate the union of exact requested symbol-session intervals across rolling windows. Store daily facts and per-session cumulative buckets once, recompute cheap medians and same-minute aggregates from pinned contributors.

1. **Plan from gaps.** Pin rights, config, code, calendar, effective mapping and source vintage. Expand membership first only on the reconstruction route. Plan required prior sessions even for newly selected names. Compare requested coverage to verified segments, subtract exact matches and refresh only declared revision ranges. Keep query and content keys separate as in [SCHEMA](SCHEMA.md). No live builder or read-through to production caches.
2. **Batch and pace.** Group compatible dates, endpoints, rights and sorted symbols. Respect encoded request length, provider symbol and record limits, split adaptively. Use narrow session bounds, convert inclusive ends to the last supported instant then locally enforce [start,end). For the historical SIP scenario pin explicit feed, raw bars and dated as-of aliases. Require end at least 15 min behind wall time. One account-wide limiter including retries, reserve the live pilot and stop on contention. Plan ≤120/min against the recorded 200/min ceiling and lower to remaining/reset headers. Independent public and paid reference queues need documented endpoint/account/day/byte limits and spend caps before enabling. Unknown quota means disabled. No scheduler.
3. **Fetch to exhaustion.** Stable paging order, invariant query and pinned revision. Validate response envelope, next-token presence, requested aliases, bounds, precision, units, per-series monotonicity and control totals. Empty pages with continuation still advance. Detect loops. A symbol-first prefix gives no negative evidence for later names. Only explicit terminal completion plus coverage evidence can verify an empty scope. Timeouts, omitted symbols, truncation and unexpected gaps remain incomplete. Retry timeout, 429 and transient 5xx with jittered exponential delay (1, 2, 4 s base, respect longer Retry-After/reset, four attempts total), then pause. Abort on authorization, schema or integrity failures.
4. **Checkpoint and recover.** Persist validated page digests and progress together after durable staging. Only resume a matching unexpired consistent snapshot with a permitted non-secret cursor. Otherwise restart the narrow shard and verify any repeated prefix. Never splice vintages. Replayed stable IDs deduplicate only on exact equality. Conflicts require documented correction/cancel semantics or quarantine. With no stable IDs preserve multiplicity and rebuild the entire non-overlapping range. No timestamp-based deduplication.
5. **Publish.** One local writer lock, SQLite foreign keys and full synchronization. Readers pin immutable manifests in read transactions. Write sibling temporary files, flush and fsync, verify schema, row count, bounds and SHA-256, rename on the same volume, sync directory, then in one BEGIN IMMEDIATE transaction recheck permissions and expected parent head, insert partitions, lineage, coverage and manifest, move head and retire checkpoint. A stale writer replans. A crash exposes either the old head or the complete new head. Reconcile orphan objects after checking locks, pins and leases. Check hashes on reopen. Quarantine damaged data and block all referencing reads until exact restoration or explicit new version.
6. **Revise without rewriting history.** If separately approved, use a permitted change feed or recheck a declared recent interval and audit a sample of older partitions. Record the uncovered revision horizon. Compare per-key content and availability, append revised facts and tombstones. Invalidate latest dependent views through reverse edges, rebuild only affected windows in a child snapshot. Frozen authorized readings still resolve to original bytes. A permissions purge overrides reproducibility.

### Permission checks

Use [support evidence](../../ALPACA_CHECK.md#support-update) and [source notes](../../DATA_SOURCING.md) as project inputs. Reconfirm governing terms for the actual account, intended broker, use and time. No new terms research here.

| Source | Persistence and intended use |
|---|---|
| Existing scanner archive | Preserve in place for authorized engineering, pin read-only provenance. No new redistribution or assumption that rights extend to training. |
| Schwab live and delayed comparison | Separate Task 2C prerequisites. Default to permitted in-memory observations and approved aggregates only. No persistent raw stream, credentials, identifiers or press traces in this project without clearance. |
| Alpaca historical SIP | Per Kyle’s [follow-up](../../ALPACA_CHECK.md#support-update), Basic covers local personal training and private inference on Schwab inputs for manual trades. No resale, sublicensing, redistribution or customer product. Indefinite and post-termination retention remain unspecified. Respect the observation and acquisition gates. |
| Public listings, SEC and sponsors | Check automation, identification, quota, archive and derivative rights per publication. Persist only cleared versions for the named purpose. Public access alone grants no project approval. |
| Paid reference, other market vendors | Disabled pending explicit rights including membership-only use, extraction, renewal, cancellation and retained derivatives. No Massive ML use without permission, no hosted QuantConnect bulk export. Credits do not confer reuse rights. |
| Synthetic proof | Generated in memory, temporary local files deleted on exit. Only code, documentation and aggregate measurements retained. |

Default deny at plan, request, stage, publish and read. A memory-only grant forbids checkpoints, disk spills and payload logs. Keep secrets in an approved runtime credential mechanism outside artifacts. Allowlist aggregate log fields, never headers, raw errors, redirect URLs, query strings, secrets, sensitive page tokens or identifier-bearing paths. Redact scanner warnings before logging. Hash sanitized parameters only.

Effective rights are the intersection across parents for each purpose. Record expiration, review deadline and termination trigger. On withdrawal, expiry or uncertainty block reads and descendants immediately. Traverse reverse lineage through staging, caches, summaries, exports, datasets and weights. Remove disallowed copies, affected partitions and backups, rebuild permitted subsets from cleared inputs, checkpoint/clear journals and reclaim freed SQLite pages. Use disposable encryption domains where physical deletion cannot be assured. Verify absence and keep only allowed non-identifying purge evidence. A model or membership flag can remain restricted.

## Decision and reproduction

Priority 7 must establish point-in-time enumeration, identity, classifications, cap semantics, historical revisions, entitlements and realistic billable limits. Priority 8 must establish exact listed ETF units, dated releases, freshness, split alignment, sponsor coverage and reuse rights. Without them, mark the corresponding reconstruction capabilities unsupported. Neither changes the archived cohort.

**Gate A remains open.** Alpaca intended use is confirmed per Kyle. Check remaining source and retention requirements and obtain paired mornings measuring continuity, clock/lag, native/common boundaries, E, side, suppression, matched support, RVOL change and friction by delay under both arms. Include partial days and all disagreements. Five mornings can reject or hold a policy. Freeze supported fields and tolerances before fresh confirmation. Genuine presses remain a separate pre-display study. Require independent unselected membership validation before expansion.

**Smallest next implementation** is a read-only archive-to-window planner tested on synthetic scan CSVs with the Task 2 board rules, dated alias failures and exact prior-session coverage. Emit counts and missing reasons only. After Gate A and separate authorization, consider the bounded [measurement plan](COSTS.md). No changes to central specs.

From the scanner root, offline with the existing environment:

```sh
.venv/bin/python -B -m unittest discover -s prob_model/task4/p9 -v
.venv/bin/python -B prob_model/task4/p9/prototype.py
.venv/bin/python -B prob_model/task4/p9/costs.py
```

[Proof](prototype.py) and [tests](test_prototype.py) cover one synthetic security per query with guaranteed stable trade IDs, fake ordinal cursors, explicit empty semantics, numeric revisions, a single writer and direct dependency invalidation. All 11 tests passed offline. The proof materializes its tiny shard and stores staged JSON in SQLite. It tests process interruption by exceptions and reader visibility, not power loss, multi-writer coordination, production purge, real source fidelity or throughput. The proposed schema has no production deployment.
