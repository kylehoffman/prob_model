# Priority 9 · Proposed logical schema v1

The catalog holds lookups, permissions, manifests, coverage and lineage. Parquet holds immutable facts. Names below are logical fields, so constants may live on a referenced source or partition row. All examples are fictional. [Design](DESIGN.md) describes acquisition order.

## Conventions and clocks

* IDs are opaque strings, scoped by source namespace for external IDs. SHA-256 values use lowercase hex. First column gives the logical key. Append a revision ID to every mutable fact key for its physical key. IDs, mappings and licensed terms evidence remain local and access controlled.
* Use signed int64 UTC epoch nanoseconds for instants and durations, ET civil date for session, ET clock plus zone for requested schedule. Preserve native timestamp value, timezone, resolution (day, second, ms, µs, ns), and meaning (start, end, dissemination, exchange execution). Never round through a float. A millisecond represented in ns still has millisecond precision. Use date fields for date-only sources. Null means unknown with reason. Open interval ends mean unbounded only when explicitly documented. All validity and data intervals are [from,to).
* Prices, ATR and per-share distances use fixed decimals in stated currency per listed unit, e.g. decimal128(24,10). Monetary amounts and counts requiring fractions use decimal128(38,10). Use int64 for integral shares, lots, sequence and row counts, exact positive integer ratios for conversions. Store native scale, currency, multiplier, lot/share units and adjustment basis. Reject overflow, undocumented scaling and lossy rounding. Percent points and ratios are separate units.
* Every fact references **source**, **revision**, **rights** and a clock record or equivalent columns. For a dated fact distinguish economic validity from the time its version became knowable. Event time, publisher release, first supported availability, retrieval and receipt are different. No default publication from fiscal date, archive filename, access time or event time.

| Key | Required fields and interpretation |
|---|---|
| source(source_id) | provider, product, endpoint code, feed, venue scope, tape, eligible condition policy, order guarantees, timestamp semantics, supported coverage, capability/version evidence. For example F0, fake consolidated trades v1, venues V1+V2, no total order. |
| clock(clock_id) | event_ns or observation_date, interval_end_ns, published_ns or publication_date, available_ns or availability bounds, availability_evidence, retrieved_ns, actual_received_ns, monotonic_ns, run_id, receipt_seq, per-clock precision, timezone, missing reasons. Historical files generally have no live receipt. A grid simulation stores its simulated arrival separately. |
| revision(rev_id) | source_id, upstream vintage/ETag digest if valid, observed_at, prior_rev, change_kind, replaces_fact_id, affected interval, payload digest, reason, evidence. Changes are insert, replace, cancel or withdrawal. A local fetch version is not evidence of original publication. |
| rights(grant_id) | source_id, account scope alias, product, intended purpose/broker, evidence reference/hash, agreement version, checked_at, allowed operations, raw/normalized/identifier/derived/weight limits, memory-only flag, retention deadline, termination trigger, review_due, purge domain, state. Example G0 permits synthetic test storage until temporary-directory exit. Unknown scope denies use. |

For an independent refresh at c, resolve the version valid at the relevant economic date with availability strictly before c and permitted by the pinned vintage. Select the latest **known** applicable version, not the latest retrieved version. A known cancellation removes its target from that view. Date-only publications require conservative proof the entire possible release interval preceded c and that the version was then available. Same-day date-only or unknown availability cannot qualify. Use original acceptance/public dissemination evidence for filings. A new file containing revised rows with no vintage chain cannot recreate past knowledge. Preserve it as exploratory only. Live event clocks follow the separate inclusive receipt rule in [the contract](../../CONTRACT.md).

## Dated identity and membership

| Key | Fields and constraints |
|---|---|
| issuer(issuer_id, valid_from) | valid_to, legal entity identifiers with namespaces, domicile and entity type. An issuer can have many classes and funds. |
| class_link(security_id, valid_from) | valid_to, class_id, issuer_id, series_id, instrument_type, underlying_class_id, listed_unit, underlying_per_listed_num/den, currency, evidence. Keep ADR ratio and creation unit size separate. A stable security represents a specific issue. |
| listing(listing_id, valid_from) | valid_to, security_id, primary MIC, native exchange code, as_traded_symbol, status, test flag, directory and provider descriptions, asset type, ETF and ADR flags, delist/relist reason. Retain delisted IDs. |
| alias(source_id, listing_id, valid_from) | valid_to, vendor_security_id, vendor_symbol, mapping version, as_of parameter, punctuation policy. Inverse lookup by source, market, alias and time must resolve uniquely. |
| action(action_id) | security_id, successor_id, type, announced_at, effective_at, ex_date, old/new symbol or new/old unit ratio, currency and cash amount where relevant, status, evidence. Include splits, reverse splits, renames, mergers and delistings. |
| unit_fact(fact_id) | issuer_id, class_id, series_id, security_id if specific, metric, observation_date, count/value, unit, currency, split basis date, filing/sponsor locator, acceptance and publication evidence. Metric distinguishes outstanding listed shares, issued shares, issuer total, fund net assets, NAV estimate and creation units. |
| refresh(refresh_id) | roster manifest, effective date, known_before, observed/inferred/simulated timing, prior_refresh, rule/config IDs, lag policy, price basis, sampling design and permissions. |
| membership(refresh_id, roster_row_id) | listing_id or unresolved source key, security_id, eligibility flags, price_fact_id, unit_fact_ids, action_ids, cap amount and definition, age, comparison threshold, decision in {include, exclude, unknown}, reason, evaluation status, inclusion probability if sampled. Preserve resolved rejections and unresolved rows independently of scanner passes. |

**Example.** S1 class C1 of I1 on L1 uses OLD until the Nov 2 session, NEW thereafter. A separate S2 reusing OLD in December does not inherit S1 history. Resolve each prior window at its own date. Split a query at alias boundaries. Never equate tickers by string replacement alone. An unresolved overlap suppresses that mapping.

A verified 2-for-1 action effective Nov 3 turns 100M pre-split listed shares and a USD 100 raw close into 200M shares at USD 50 on the new basis. Either consistent pair gives USD 10B, inclusive. Anchor every adjustment to actions known and effective by the chosen clock. Preserve originals, transform prices inversely and shares/volume directly only with proven units. Never apply a later split to an earlier snapshot or adjust twice. If ATR and current prices cannot be reconciled on the recorded basis, suppress the comparison. No silent replacement of archived ATR.

For a reference experiment pin the lag separately, e.g. positive-volume raw RTH close two trading sessions before refresh per [earlier audit](../BOARD_COVERAGE.md). This is independent of the scanner's prior-session gap. Keep issuer cap, traded-class lower bound and listed ETF class value distinct. Only compare an accepted definition against the floor. A lower bound below the floor cannot disprove issuer eligibility. Series assets, stale or unreconciled counts, unknown ADR ratio and ambiguous class links remain unknown. Reasons include unsupported_instrument, missing_price, uncertain_vintage, no_identity and deferred_budget. A deferred name is not a measured miss by the valuation method.

## Observations and derived inputs

| Key | Fields and constraints |
|---|---|
| segment(segment_id) | query_id, source_id, security_id, listing_id, as_traded_symbol, vendor alias, mapping_id, session, venue scope, [start,end), kind, resolution, raw/split/other basis, anchor and action set, condition policy, coverage, row count, ordinal bounds and logical digest. |
| trade(segment_id, native_event_key) | clock_id, execution venue, tape, source sequence and sequence domain, trade ID, price, size in shares, conditions, original ID on correction/cancel, page/row ordinal. Scope native IDs by documented uniqueness domain, e.g. session, tape, venue and security. |
| quote(segment_id, native_event_key) | bid/ask prices and sizes, respective units, per-side venue and clock, conditions, sequence domain, NBBO or venue quote, update type. A one-sided update does not refresh the other side. |
| bar(segment_id, start_ns or daily_session) | end_ns, OHLC, share volume, trade count if supplied, RTH/PM mask, finality, availability, coverage and is_baseline in the consumer view. Daily date uses the provider session convention. Keep daily RTH and minute bars separate. |
| scan_quote(board_id, row_id) | last, previous close, cumulative volume, observation and retrieval clocks, field ages, quote mode and volume definition. Distinct from bid/ask. |
| baseline(security_id, target_session, feed, policy_id, metric, slot, inputs_digest) | exact ordered prior sessions, contributor IDs, validity mask, count, numerator/sum if applicable, statistic, value, unit, minimum support, known_at and basis. Slots are ET bucket ends or zero-based minutes from open. Metric distinguishes daily, PM cumulative, OR total and same-minute. |
| board(board_id) | cohort kind, session, scan time and precision, source/version, archive hash or refresh_id, quote mode, code/config/calendar pins, row counts, availability and evidence. |
| board_row(board_id, row_id) | original symbol, mapping or unknown, quote and metric IDs, coarse/fine flags including nulls, passes_all, recorded ATR and decimal scale, computed ATR separately, cap, validation reason and inclusion. Row ordinal preserves duplicates. |
| request(run_id, request_id) | origin real/grid/simulated, board_row, clock and watermark. Unique event ID includes run and request. No automatic logging grant. |
| observation(event_id, policy_id, arm) | input snapshot, eligibility/reason, frozen side/E/H/L/R, availability mask, history status. |
| outcome(event_id, path_snapshot, policy_id) | Future-only namespace with observation end, path completeness, ambiguity and outcome status. No parent edge from this table to decision inputs. |

**Example.** Two trades T7 and T8 at the same 09:35:01.123 ET with the same price and size are two prints. A repeated T7 from a retried page is one. Without a native key or authoritative sequence use immutable segment + page/row position for storage, preserve identical records and disallow overlap stitching. No ordering across feeds implied. A cancellation C9 known at 09:36 references T7. It cannot rewrite a frozen 09:35:02 observation. A historical feed that silently deletes T7 cannot establish that observation.

For a 09:36:10 query the last completed index is 5. The participation change needs slots 2–5 and the OR needs 0–4. A prior explicit zero at index 5 contributes zero to its 15-session sum. A missing index 5 leaves the ratio unavailable. A separate feed has a separate denominator. A scan stamped only 08:50 has minute precision, not a fabricated exact quote capture at 08:50:00.

## Catalog, cache keys and dependencies

| Key | Contents |
|---|---|
| query(query_id) | SHA-256 of canonical sorted UTF-8 JSON of the fields below, plus stored sanitized descriptor and provider capability version. |
| checkpoint(job_id, shard_id, ordinal) | query_id, pinned source snapshot, validated staged page hash and length, counts, continuation state, retry count, lease, expiry. No secret tokens. |
| coverage(query_id, requested_member, interval) | status, segment IDs, terminal evidence, expected and actual counts where known, gaps, reason and check time. Track transport completion separately from market completeness. |
| partition(object_sha256) | exact compressed byte length, schema and codec, relative path, min/max keys, rows, row-group index, logical hash, rights domain and verification state. Segment index maps slices to partitions. |
| manifest(snapshot_id) | digest of canonical immutable body including parent, build time, kind, scope, query and coverage IDs, ordered partition hashes/slices, row counts, source revisions, input snapshots, permission evidence, calendar/tzdata, config, code and schema versions, exceptions. Mutable head(scope) points to an approved snapshot. |
| depends(child_id, parent_id, selector) | exact contributor ID, fields, security, feed, event interval, session set/slot, knowledge cutoff and purpose. Reverse index on parent. Include absence dependencies for expected missing keys. |
| invalidation(change_id, descendant_id) | prior snapshot, changed selector, reason, status, replacement or purge evidence. Mutable access state is separate from immutable manifests. |

Canonical query fields include provider, endpoint/version, feed, tape/venue, kind, resolution, sorted stable IDs plus provider aliases and dated mapping revisions, as-of argument, [UTC start,end), market/session mask, condition and correction rules, adjustment and anchor, source vintage, fields, filters, ordering, pagination shape, purpose/rights domain and schema version. Exclude transport secrets and retry time. A **logical coverage** lookup can reuse an exact member slice from another batch only if its non-batching semantics, completeness, permissions and revision agree. A derived key adds ordered contributor hashes, cutoff, algorithm/config, calendar and clock mode. Schema changes create new versions with explicit migration manifests. Reject unknown versions.

Example abbreviated manifest body, with digest aliases for readability:

```json
{
  "kind": "candidate_inputs", "schema": 1, "parent": "M1",
  "scope": "synthetic", "board": "B1", "queries": ["Q2"],
  "source_revisions": ["F0-r2"], "coverage": ["C2"],
  "objects": [{"hash": "P2", "rows": 2, "segment": "S1-trades"}],
  "inputs": ["B1", "map1"], "grants": ["G0"],
  "pins": {"code": "demo1", "config": "c1", "calendar": "cal1", "tzdata": "tz1"}
}
```

M1 → P1 remains addressable when M2 → P2 becomes current. A verified empty response is terminal with positive evidence for that symbol and window. It has zero rows and explicit coverage. A missing symbol, failed page, unknown revision, partial response or expired permission cannot satisfy that lookup. Verified empty trade history alone does not imply explicit zero-volume bars or a complete future path.

### Recompute only where the dependency changed

Intersect changed fields, key, interval and availability with pinned selectors. For insertions and moved timestamps search both old and new ranges including expected absences. Rebuild eligible latest views topologically until logical outputs stop changing. Preserve provenance changes even when values agree.

| Revised input | Candidate dependents in a new version |
|---|---|
| Daily session D | Next trading session's gap if D=p. If full, only targets whose 25-full set contains D for ATR and 20-full tail contains D for ADV. Separately revisit refreshes selecting that price. |
| PM bar on D | That day's applicable scans after bar completion plus targets with D in the prior 20 and a used cumulative bucket ending after the bar start. Re-evaluate coarse, fine and selected windows if membership changes. |
| RTH minute j on D | That day's OR if j<5, cumulative VWAP from j onward and exact completed-minute dependencies. For the next 15 exchange sessions using D, update same-feed denominator j, change for m in [j,j+3], and OR total if j<5. Clip to eligible keys and receipt cutoffs. |
| Trade or quote | Only intersecting windows for that instrument/feed. Re-evaluate current state through superseding updates, path-dependent state through cutoff or proven convergence, and separately any authorized future path whose unresolved interval intersects the change. |
| Alias, unit, action or roster | Re-resolve affected validity intervals and known-before refreshes, including old/new IDs, newly eligible absences and carried membership until superseded. Replan affected windows and basis-sensitive histories. Never mutate a sealed board. |
| Rights expiry | Block the full restricted descendant closure regardless of numeric equality. Purge per grant and [retention policy](DESIGN.md). |
