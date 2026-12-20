# H2 · Require independent coverage evidence for future-path labels

**Owner — Astra, primary implementer, high effort. Start now, offline.** Work in `orbScanner/prob_model`. Return `priority11/labels/REPORT_H2.md` for director review when finished. This is independent of Monday’s observer and blocks future market fitting.

## Problem and decision

Today an empty path with `complete_to_cutoff=True` receives a known unresolved label. A stalled feed can look identical to a fully observed quiet interval. Close that gap for **all three outcomes**. A printed target or stop also needs proof that no earlier eligible trade could have changed the answer.

Read the [director decision](DIRECTOR_12_15.md), [review H2 and its reproduction](reviews/12/REPORT.md), [contract](CONTRACT.md), [11B report](priority11/labels/REPORT.md), [shared interface](priority11/README.md) and [P9 coverage and checkpoint schema](task4/p9/SCHEMA.md). Inspect [the current labeler](priority11/labels/labeler.py), [oracle](priority11/labels/oracle.py) and [11C path producer](priority11/integration/replay.py).

## Scope

Own `priority11/labels/`, including tests, benchmark, public exports and report. Update only the necessary synthetic path producers, integration checks and interface notes elsewhere in `priority11/`. Preserve the original example JSON, archived results, reviewer probes and prior reports as historical evidence. Document expected differences from those snapshots.

Use generated events and fake provider responses only. No keys, network, providers, real tapes, sealed outcomes or market fitting. Leave the observer, scanner, Monday instructions, model features, training logic, contract and gate decisions untouched. Defer H1 trajectory redesign. Keep unrelated changes in the shared workspace intact.

## Implementation requirements

1. **Build evidence upstream.** Create a small versioned coverage record and a separate producer/validator. Feed it synthetic acquisition records made independently of the label, barriers and expected answer. Document the trusted inputs and limitations. Bind evidence to the dated security, ET session, label feed, price basis, eligibility policy, source snapshot and actual path or immutable segment identifiers. Check these against the expected request and source context, never solely against fields from the proof itself. A shared session path may serve multiple presses.
2. **Prove the interval.** Specify nanosecond endpoint conventions. Track requested and verified intervals, uncovered intervals, terminal evidence, source continuity and reasons for incomplete coverage. For paged history verify query identity, member coverage, page chain and terminal state for each claimed segment. Reject missing, mismatched, repeated or truncated pages as proof of completion. An exhausted cursor alone establishes transport completion. Market coverage requires separate evidence under a documented source policy. For synthetic streams use an independent clock or heartbeat with continuity checks. A last trade, count, bare watermark or renamed boolean cannot prove silence. Do not assume real SIP offers these guarantees.
3. **Enforce the same rule everywhere.** Apply to `label`, `label_with_diagnostics`, `label_batch` and integration callers. A legacy flag alone must never grant a known label. Remove it from the decision or handle conflicts conservatively and document the migration. Missing, malformed, contradictory or mismatched evidence returns unknown with a stable reason for otherwise valid requests. Preserve validation errors for invalid inputs and conflicting IDs. Ensure cache reuse cannot transfer coverage across requests or paths.
4. **Preserve semantics.** Freeze E, side and R = 0.15 × ATR14 at each press. Use exact signed thresholds +1.5R and −1R strictly after t and before 10:30 ET. For a known touch require continuous coverage through the entire decisive timestamp, including tied prints. Preserve existing uncertainty intervals, reliable sequence rules and feasible outcomes. For uncertain timestamps cover through the latest possible first hit needed to establish the answer. A confirmed touch survives a later gap. An unverified suffix cannot erase an independently verified prefix. Never infer prefix coverage from a partial page alone.
5. **Keep unknown separate.** Only a verified no-touch interval through the exclusive cutoff earns unresolved. Unknown stays outside the three training classes. Preserve the shared result shape and report reason counts separately. Keep all proof fields out of predictors, calibration and live scoring.

## Required acceptance cases

| Generated case | Required outcome |
|---|---|
| Empty path with the old flag alone, stalled stream or unverified early end | Unknown, including when the flag is true |
| Verified quiet interval through cutoff, zero trades or only interior prices | Known unresolved |
| Complete page chain without independent source coverage | Unknown |
| Wrong symbol, session, feed, basis, snapshot, substituted path or uncovered start | Unknown for the affected decision |
| Missing middle page, looping cursor, missing terminal page or discontinuity before a candidate hit | Unknown unless separate valid evidence covers the entire necessary interval |
| Gap before or at first hit, including a timestamp split across pages | Unknown if the decisive group is incomplete |
| Fully verified target or stop followed by a stall or missing later segment | Same known hit and time |
| Conflicting tied barriers without reliable sequence, overlapping uncertain times | Preserve ambiguity and feasible outcomes |
| Touch exactly at press or cutoff, one nanosecond inside either boundary | Exclude exact endpoints and include interior trades |
| Two presses share a path with a gap between them | Evaluate each required interval independently, including a later press with restored coverage |
| Identical retry, conflicting ID, reused batch cache, shuffled request order | Preserve identity checks and scalar/batch equivalence |

Cover both directions and exact threshold equality. Add a seeded property test that removing needed evidence cannot turn an unknown into a known outcome or reverse a verified hit. Validate fully observed ordered paths against an independent oracle. Include the original H2 counterexample in the maintained suite. Keep the historical adversarial probe unchanged and explain why its old assertion now fails.

## Integration and return

The old 11C generator ends seconds after the second press. Preserve its prices and trajectory for regression. Without independent evidence beyond that point its no-touch tail must become unknown. Never stamp a synthetic cutoff on an early-ending tape to reproduce old totals. Use separate genuinely covered fixtures for three-class tests. If the legacy run now lacks class support, show its explicit failure or skip reason and demonstrate the full interface on covered synthetic cases. Do not loosen training guards.

From the scanner root, use the project test environment with the synthetic dependencies in the [integration report](priority11/integration/REPORT.md). Run the full Priority 11 suite, example check, 3,300-instant benchmark and synthetic replay checks. Record exact commands, environment, pass/fail counts, timing and any unrun checks. Reconcile old versus new target, stop, unresolved and unknown counts by reason and press ordinal. Explain every changed expectation and prove unknown rows cannot reach fitting.

Write `prob_model/priority11/labels/REPORT_H2.md` with changed files, schema example, trust boundary, decision table, test evidence, migration notes and outstanding provider assumptions. Include a minimal reproducible empty-path pair with and without coverage. State what a future real adapter still needs to establish. Stop for director review. H2 completion alone does not authorize market fitting or any live action.
