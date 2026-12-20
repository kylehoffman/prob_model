# Priority 12 · Independent review of 11A–11C · December 18, 2026

**Verdict: the code is accepted for synthetic engineering, but the 11C results are not evidence about the model.** I found no defect in the implemented rules for causality, frozen entry, label boundaries, ambiguity, chronological splits, weighting, calibration selection, artifact checks or loss decomposition that would block Monday's observation. Monday runs no model. The 11C reproduction matched exactly. However, the integrated gain over time/side comes almost entirely from how the synthetic tape is generated (H1). Six items must close before any market fitting. Nothing here approves live use, fitting or display, and I made no implementation changes.

Scope: I reviewed the working tree as of the hashes in the appendix. Everything was generated. No market outcomes, credentials, key file, live service or sealed data were used. All `priority11/` files are untracked in git (L8).

## Reproduction

I followed the 11C commands in a new offline `uv` environment under the session scratch directory. The scanner `.venv` was used only for the read-only observer commands, as 11C does.

| Check | 11C claim | This review |
|---|---|---|
| Priority 11 tests | 41 passed | 41 passed, 20 subtests |
| Observer tests (`task2`) | 147 passed | **267** passed. Priority 15 has uncommitted `task2` edits. `core.py`, `volume.py` and `inputs.py` are unchanged from HEAD. |
| Fixture `cmp` (both) | byte-identical | byte-identical |
| `check_example` | passes | passes |
| Labeler benchmark | 1,175 T / 2,029 S / 96 U | identical |
| Integration run | counts, T = 0.911583, losses | identical: tree hash `5be7daf2…`, T = 0.9115827, all four loss rows, the 1/3 fold rule, pooled Δ −0.000331 and Brier +0.000224 |
| Latency | scorer p95 0.049 ms, press p95 0.080 ms | 0.044 ms and 0.074 ms (same machine class) |

New files, all in this folder:
- [test_probes.py](test_probes.py): 19 minimal examples, all passing. Tests named `test_hazard_*` pin the behaviors flagged below.
- [artifacts.py](artifacts.py) and its saved [output](artifacts_output.json): the synthetic decomposition behind H1–M3.

```sh
PYTHONPATH=src:. "$py" -B -m pytest -q -p no:cacheprovider prob_model/reviews/12/test_probes.py
PYTHONPATH=src:. "$py" -B prob_model/reviews/12/artifacts.py
```

## Findings, by severity

Each finding is labeled as one of three kinds: an implemented-rule flaw, a P10 requirement that was explicitly deferred, or a synthetic artifact.

### H1 · The integrated gain is produced by the generator · synthetic artifact

Evidence: [replay.py:66-82](../../priority11/integration/replay.py). Every first press is followed by a scheduled trade at the opening-range midpoint 4 s later. The entry is mid + d(w + x), so that trade is a stop exactly when w + x ≥ R. In feature terms the rule is **or_atr/0.3 + extension_r ≥ 1**. The label is therefore fixed by two of the eight inputs. The second press gets a 12-step random walk with no planted signal.

| Synthetic evaluation tail (locked raw vs time/side, ticker-day paired, H = P10 conservative half-width) | n | Δ three-class | Δ resolved |
|---|---:|---:|---:|
| All rows | 7,124 | −0.0912 ± 0.0172 | −0.0226 ± 0.0074 |
| First presses | 3,638 | −0.1426 ± 0.0132 | −0.0356 ± 0.0073 |
| Second presses | 3,486 | −0.0367 ± 0.0263 | **+0.0085 ± 0.0127** |

The rule marks 2,959 of the 3,638 first-press rows (81%). All 2,959 are stops at exactly +4 s (precision 1.000). The rule's accuracy over first presses is 0.947. **All of 11C's resolved improvement comes from this rule.** Where the outcome is noise, CatBoost is slightly worse than time/side, which is the correct result on noise.

The model cannot tell first presses from second presses, by design. It carries first-press certainty into the second presses. On the 2,803 second presses where the rule holds, mean predicted (T, S, U) is (0.13, **0.72**, 0.15) against observed (0.26, **0.42**, 0.32). Time/side predicts S = 0.64. The pooled numbers hide a 0.30 overconfidence on stop for a later-break group. Real first and later breaks could differ in the same way (see P10 §6 subgroups).

Path length makes this worse. The tape ends 12 s after the second press and 9.75–22 s after the first. Each path is then declared complete ([replay.py:58-59](../../priority11/integration/replay.py), lines 79–82). "Unresolved" therefore means "no touch within about 12–22 s". Time remaining has almost no effect: the unresolved share is 22.3 / 22.9 / 23.8% across `seconds_left` terciles. As a result, the primary comparator is close to a side-only prior in this fixture. Price steps are fixed in dollars rather than scaled to ATR, so `or_atr` alone separates expiry (39.8 / 21.5 / 8.5%).

Impact: 11C shows that the components connect. It does not show that the integrated pipeline can find a planted, non-mechanical signal, or that its guards catch subgroup harm. Only 11A's directional law, which samples labels and replays no prices, shows learning.

Acceptance check, before using any synthetic run as a power or guard check:
- Use a replacement replay with optional, randomized recrosses, tape to 10:30 and ATR-scaled volatility.
- Plant a known directional law and a time-dependent expiry law in the price process, with Bayes loss computable from the law.
- Report Δ by press order and by any planted subgroup.
- The P10 subgroup harm screen must flag a deliberately planted later-break harm, and must not flag the null case.

### H2 · A completeness flag alone creates the "unresolved" class · implemented-rule interface hazard

Evidence: [labeler.py:442-444, 513-529](../../priority11/labels/labeler.py). A path with **zero trades** and `complete_to_cutoff: true` labels as known `unresolved` (`test_hazard_empty_path_declared_complete_is_unresolved`). The contract says "unresolved only on complete observation to cutoff". The code follows it literally, but the flag is a caller assertion with no evidence behind it. H1 shows the fixture already relies on this. With market data, a silent feed stall with the flag set would produce false U labels. Expiry is the class that carried the Phase 0 gain, so these errors would land in the most sensitive place.

Blocks market fitting. Acceptance check: each path carries independently produced coverage evidence, for example per-feed observed-through ≥ cutoff, sequence continuity and a heartbeat or terminal record. The labeler returns unknown when that evidence is missing. Tests: a zero-trade path without coverage proof gives unknown, and a stall with the flag set gives unknown.

### M3 · Unknown labels concentrate in the harder group · deferred P10 §7, made worse by a synthetic artifact

Evidence: the injected faults sit at `press + 1 ns` after the second press ([replay.py:84-92](../../priority11/integration/replay.py)). Unknowns across the calendar: 356 second-press against 63 first-press. Excluding unknowns therefore drops mostly the noise group. The effect is small here (about 2.5%). With market data, missing or tied evidence is likely to correlate with fast tape and with outcome. The model code has no unknown-sensitivity path: `resolved_envelope` exists in `power.py` but is not wired in.

Blocks market fitting. Acceptance check: wire the P10 §7 envelopes and tipping fractions into evaluation. Show on a replay with planted outcome-correlated missingness that the envelope exposes the bias and that the decision rule holds.

### M4 · The artifact manifest does not bind feed policy, price basis or feature version · deferred (no production schema frozen)

Evidence: [model.py:107-118](../../priority11/model/model.py) binds schema tag, field and class order, CatBoost version, setting, digests and T. The integration adapter checks `price_basis` and then strips it before the join ([replay.py:20-31](../../priority11/integration/replay.py)). The SPEC boundary requires "versioned field order, units, policy". A model fitted on one basis or feed policy could therefore be scored on another without detection.

Blocks market fitting. Acceptance check: the manifest includes feature-code hashes (`task2/core.py`, `volume.py`), feed policy, price basis, adapter and calendar versions. `Scorer.score` refuses a request whose policy token differs.

### M5 · The volume baseline has no session identity · implemented-rule gap

Evidence: `Baseline` drops its `day` ([volume.py:43-47](../../task2/volume.py)). The 11C replay normalizes 2040 sessions with a 2025 template ([replay.py:36-39](../../priority11/integration/replay.py)), and nothing objects (`test_hazard_volume_baseline_carries_no_session_identity`). The contract requires the 15 *preceding* sessions. A stale or misaligned baseline would produce plausible participation values.

Blocks historical replay fitting. It does not block Monday: `pilot.py` builds `Baseline(day, …)` per session. Acceptance check: `Baseline` stores the session and source, `Engine` or the adapter asserts that it matches the press session, and a test with a mismatched anchor fails closed.

### M6 · Field order is checked only by header · implemented-rule limitation

Evidence: [data.py:34-45](../../priority11/model/data.py). A vector with the two RVOL fields swapped passes validation. So does the strict arm's `State.vector[:8]`, which puts the excursion count in the `extension_r` slot (`test_hazard_permuted_or_strict_arm_vectors_pass_validation`). The only guard on the producer's ordering is `check_example`, and Priority 15 is actively editing `task2`.

Can wait until before any scoring of real presses. Acceptance check: the scorer takes named fields or a feature-version tag emitted by the producer. A test asserts that the producer's declared names equal `FIELDS`.

### L7 · The engine cannot tell an exact retry from a reused ID · implemented-rule gap

Evidence: [core.py:221-223](../../task2/core.py). Any repeated ID returns `None`, including the same ID at a later time (`test_hazard_engine_retry_cannot_detect_id_reuse_at_another_time`). The contract asks that conflicting IDs be rejected. `label_batch` rejects them downstream, but only when the request content differs.

Can wait until genuine capture. Monday uses grid and diagnostic keys with no genuine capture. Acceptance check: the engine stores (t, watermark) per ID, returns the original state on an exact retry, and flags a conflict.

### L8 · The reviewed code has no commit identity · process

All of `priority11/` and `reviews/` are untracked. The `prob_model` tree also has uncommitted `task2` changes, including `pilot.py` and the untracked `press.py`, which Monday's command uses. This review applies only to the hashes in the appendix.

This is a precondition rather than a finding against 11A–11C. Monday's run should come from a committed, tagged revision with both fixture `cmp` checks rerun.

### L9 · Leakage control relies on convention and tests · deferred P10 §9 sealing

`develop()` receives a calendar that contains the tail labels ([pipeline.py:104-121](../../priority11/model/pipeline.py)). Isolation rests on date-bound `evaluate()` and on a test that withholds the tail and reproduces the lock ([test_integration.py:93-99](../../priority11/integration/test_integration.py)). Both work. With market data, physically separate sealed feature and label stores are required before fitting.

The purge rule (labels available by 16:00 ET on a block's last day, [data.py:190-196](../../priority11/model/data.py)) is correct. However, the replay never exercises it, because every receipt is cutoff + 1 s ([replay.py:121](../../priority11/integration/replay.py)). The fictional weekday calendar also leaves the P10 half-day embargo rule unimplemented. Blocks market fitting. Acceptance check: a replay with late and revised label receipts and an exchange calendar with half days, plus a test that each purge and half-day embargo fires.

### L10 · Conservative label losses · accepted director decisions, worth monitoring

When the outcome is known but its first timestamp is uncertain, the label is unknown ([labeler.py:505-506](../../priority11/labels/labeler.py)), even if only one barrier is possible. `same_timestamp_order: "reliable_seq"` has no effect on bare `[ts, price]` pairs, because list position is not treated as a sequence. Both choices cost labels without bias in the simple cases tested. Report their counts once real tapes exist.

### Nits

- 11B accepts exponent decimals such as `1.00E2`, which the 11A join rejects. Join is the stricter side, so this is harmless.
- In `label_batch`, the fingerprint and pre-parse caches are keyed by `id()`. Fingerprints computed for duplicate requests are cached under their path's `id()` and kept after that path may be freed. A `Mapping` that builds a new path object on each lookup could reuse a freed `id()` and match a stale fingerprint. Plain dicts are safe.

## What held up under adversarial probes

- **Labeler.** Exact sub-cent barriers on both sides, with equality counted as a touch. Prints at t and at 10:30 are excluded. A pre-press stop does not count. A recross does not cancel. Ties are never price-sorted. Trusted `seq` applies only at identical timestamps. Mixed sequenced and unsequenced ties stay unknown. A gap before or at the hit gives unknown, and a gap after the hit keeps it. A truncated path keeps a prior hit. Boundary-straddling stamps give unknown. Retries are idempotent and conflicting duplicates raise an error. Non-integer or boolean times and sides and non-finite prices are rejected.
- **Observer.** E = H is long. A trade stamped and received at t is used. Same-zone and cross-zone ties suppress. A later clean trade restores the current state with `history_known = False`. Gap and out-of-order events fail closed. Stale trades over 1 s are rejected. A bar received before completion is rejected. A missing minute m gives `vector=None` with reasons. **A prior press leaves a later press byte-identical.** Distinct IDs at the same instant are evaluated independently.
- **Pipeline.** Folds, final T and tail match the P10 §4 table exactly. `Block.before` enforces a one-session gap. Support minima match P10. Fit, T, selection and evaluation use equal ticker-day weights, and resolved weights are recomputed. Time/side is fitted on the same prefix as the locked base. The tie-break and the `prefer_scaled` thresholds match P10 §4. Fallback reasons are logged before the tail. CatBoost `classes_` and parameters are verified at fit and load. The loss decomposition is asserted to 1e−12.

## Calibration and latency claims

- **Calibration.** The T = 1 lock follows the registered rule. In my rerun only fold 2 of 3 improved, the pooled change was −0.00033 (short of −0.001), and Brier got worse. Every synthetic diagnostic T so far is below 1: 0.921 and 0.928 in 11A, 0.912 in 11C. With learning rate 0.05 and at most 300 trees, the grid may underfit by construction, leaving the raw output underconfident. That is a hypothesis to record before real fitting, not something to tune now. The synthetic Ts say nothing about real calibration.
- **Latency.** The claims are scoped correctly. The measured path starts with events already received and a loaded scorer, so `receive()` processing, garbage collection, the feed thread, focus, keyboard and rendering are all excluded. The roughly 1,000× headroom shows that model compute will not limit the 100 ms goal. It says nothing about that goal.

## Decision summary

| Blocks | Items |
|---|---|
| Monday's observation (no model) | **None from 11A–11C.** Precondition: run from a committed revision (L8). |
| Future market fitting | H2, M3, M4, M5, L9. Also the H1 replacement replay, before any synthetic run is cited as evidence of power or guards. All other deferred P10 work stays as listed in 11A's scope (blinding, full L2 and priors, ablations, alternate weightings, subgroup checks). |
| Can wait | M6 (before scoring real presses), L7 (before genuine capture), L10, nits. |

## Remaining uncertainties

- I did not enforce OS-level network isolation. Installation used `--offline`, and the reviewed code paths make no network calls (`inputs.py` imports `urllib` but these paths never call it). Network denial was not tested.
- One seed per generator. I did not audit CatBoost internals, and I did not compare the Newton baseline against an external solver beyond the existing gradient test.
- I did not review Priority 15's uncommitted `task2` work, `pilot.py`, `press.py` or the Monday runbook.
- The H1 decomposition uses the fixed (4, 100) refit. It matches the grid-selected tree hash, so the tails are identical.
- Nothing here estimates real press rates, effects, calibration or latency.

## Appendix · reviewed file SHA-256 (first 16 hex)

```
fb6c8634e653a6af CONTRACT.md                5465aed705133347 priority11/labels/labeler.py
d64b459b215be4c1 SPEC.md                    757c73d8a6c4c6c8 priority11/labels/oracle.py
48dcb06997a20d36 VALIDATION.md              7fc1591113727c37 priority11/labels/tests/test_labeler.py
88aa96216401e31c priority10/PREREGISTRATION.md 46ed2e9d7bc48504 priority11/model/data.py
1a3f23ca5d7b0657 priority10/power.py        36a1c792641320e1 priority11/model/maths.py
07ff535ec5bd5a1c priority11/check_example.py 9142d534ab9ff7af priority11/model/model.py
70bb4000e9fe5bde priority11/example.json    c8ca258c3c5459e6 priority11/model/pipeline.py
f8d0fd9b8c4290f9 priority11/integration/replay.py c4494ad24c522dab priority11/model/settings.py
5dbe9b11e632b310 priority11/integration/run.py 7e7b657b28c40086 priority11/model/defaults.json
642c02e274e03676 priority11/integration/test_integration.py 1d12b743013649ac priority11/model/requirements.txt
5e6d8965606dda23 task2/core.py              19ab31abd51c19be task2/volume.py
aff3762119fdf9f6 task2/inputs.py
```
