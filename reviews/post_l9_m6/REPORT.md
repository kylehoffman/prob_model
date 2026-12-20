# Independent review · Post-L9 and M6 · December 20, 2026

**Verdict: the L9 rehearsal and M6 reproduce exactly, and their controls work as described inside one trusted account. The rehearsal is not yet a holdout, and three gaps sit in the current code rather than in the custody limits the L9 report already lists.**

- **No published number changes.** I found no defect that alters any published L9, M4 or M6 result.
- **H1 later-break veto.** It fires through the release path in the archived harm scenario. It stays silent in fresh null and signal scenarios run through the same path.
- **M3 safeguards.** M3 holds the later-break slice when I plant outcome-selective missingness into the release reducer.
- **Gaps in the current code:**
  - M5 evidence binds a baseline's identity but not the participation values computed from it (F2).
  - The release reducer accepts any valid probability triple the scoring worker writes. It does not recompute them, so the re-prediction check M3 and H1 used to run has been lost (F3).
  - H1 and M3 decisions are computed at release but not recorded or acted on (F4).
- **Approvals.** Nothing here approves market fitting, genuine hotkey capture or display. Monday's observation runs no model and is unaffected.

Scope: Git HEAD `dd9256e`. All of `priority11/` and `reviews/` are untracked, and `task2` has uncommitted edits. `task2/core.py`, `volume.py` and `inputs.py` match HEAD. I recorded SHA-256 for all 113 reviewed protocol and source files before and after the review. The two sets are identical: no implementation, protocol, observer or archived result changed. The full list is in [HASHES.txt](HASHES.txt) and the key files are in the appendix. I used generated data, disposable roots in the session scratch directory, an offline `uv` environment, no network, no credentials, no sealed data and no real holdout.

Method: I read the code directly and ran the suite, a fresh rehearsal, two scenario variants and 11 probes. Two isolated Goldfish reviewers (codebase details, implementation readiness) audited the same files statically. I verified each of their findings against the code or a probe before including it. Findings marked "Goldfish" originated with them.

## Reproduction

| Check | Claim | This review |
|---|---|---|
| Priority 11 suite | 229 passed, 20 subtests (M6) | **229 passed, 20 subtests**, 459 pandas deprecation warnings, 155.8 s |
| Fresh 480-slot L9 rehearsal | stable development hash and final aggregate match AUDIT_L9 | **Matched.** Steps, development `stable`, sealed=scored support and final report digest `72ff3fd5…` all equal the archive. The registration digest differs, as expected after M6. 44.6 s. |
| L9 outcome | T = 0.9163, depth 6 × 100, 6,025 pairs, 5,969 known, 56 unknown | Identical. Purges: 23 gap, 22 incomplete coverage, 4 unavailable, 4 pending, 3 overlap. H1 `status: harm`, veto `later: harm`. M3 holds `all`, `first_key_later`, `later`. |
| Null scenario (scratch copy, `PROCESS="null"`) | not run by L9 | H1 `later_harm: false`, no `later` veto. M3 holds `all`, `first`. |
| Signal scenario (scratch copy, `PROCESS="signal"`) | not run by L9 | H1 `later_harm: false`, pooled hold. M3 holds `all`, `first_key_later`. |
| Selective loss through `review.finish` (signal root) | not run by L9 | See F6. `later` becomes a hold at every planted fraction. |
| Review probes | none | **11 passed** ([test_probes.py](test_probes.py)) |

Outputs are saved in [scenario_results.json](scenario_results.json) and [m3_selective_signal.json](m3_selective_signal.json). These are synthetic point summaries, not power estimates.

### Commands

From the scanner root (`orbScanner/`), with the environment from REPORT_L9 built in a fresh scratch directory:

```sh
export PYTHONPATH=src:. UV_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
"$py" -B -m pytest -q -p no:cacheprovider prob_model/priority11
work=$(mktemp -d); "$py" -B prob_model/reviews/post_l9_m6/rehearse_keep.py "$work"
"$py" -B -m pytest -q -p no:cacheprovider prob_model/reviews/post_l9_m6/test_probes.py
```

Scenario variants: copy `prob_model/{priority10,priority11,task2,probe_alpaca.py,L9_HOLDOUT_PRIMARY.md}` and `src/orb_scanner` into a scratch tree, change `PROCESS` on `priority11/l9/plan.py:19` to `"null"` or `"signal"`, and run `rehearse_keep.py` from that tree. `probe_alpaca.py` is needed only for an import; it reads no key at import. Then, from the signal tree, run `"$py" -B <copy of m3_selective.py> "$work"/run`. Never edit the live tree.

## Findings by severity

Every finding has a probe, a line reference, or both. The "Blocks" column uses **F** for market fitting, **C** for genuine hotkey capture and **D** for live display. "Custodian" means local code cannot provide the control.

| # | Severity | Finding | Kind | Blocks |
|---|---|---|---|---|
| F1 | High | One-time release and isolation hold only inside one intact directory | Custodian | F, C, D |
| F2 | High | M5 evidence does not bind RVOL values | Current-scope gap | F, D |
| F3 | High | Release does not recompute predictions or comparator | Current-scope defect (regression) | F |
| F4 | Medium | H1/M3 decisions are not recorded, gated or regression-tested | Current-scope gap | F, D |
| F5 | Medium | Scoring worker can reach sealed outcomes without Python `open` | Rehearsal-fixable, custodian for real | F |
| F6 | Medium | L9 never exercised selective missingness, null control or tail unprovability | Verification gap (closed here by probes) | F |
| F7 | Medium | Revisions can flip one known class to another, silently | Policy not frozen | F |
| F8 | Medium | Scorer needs no M5 evidence; token is public; live adapter not wired | Interface gap | C (logging), D |
| F9 | Medium | L7 retry versus ID reuse still open | Open prior finding | C |
| F10 | Medium | Legacy `pipeline.develop` still builds blocks from a calendar holding tail labels | Entry-point hazard | F |
| F11 | Low | Malformed release request retires the cohort | Operational | F |
| F12 | Low | Development store holds receipts dated after the lock | As-of by code, not by snapshot | F |
| F13 | Low | P10 §4 wording and generic `Block` cutoff differ from L9 | Text and defence depth | F |
| F14 | Low | No commit identity; packages pinned by version only | Process | F, C, D |

### F1 · High · One-time release and isolation hold only inside one intact directory · custodian

**Evidence**
- The cohort, its registry and the release marker all live in one root:
  - `run.py:42-49` defines the paths.
  - `run.py:57-60` stores the registration digest in `custody.sqlite` next to the registration it protects.
  - `run.py:169` writes `release-attempted` inside the same root.
- `register()` refuses only an existing directory (`run.py:53`).
- Probe `test_residual_clone_and_rollback_release_same_cohort_again`:
  - Two copies of a scored root both release `L9-synthetic-91027-8`, with identical aggregates.
  - A released root restored from a pre-release copy releases again.
- The "fixed close" check is argument equality, not time (`run.py:163-166`; Goldfish).
- The development worker imports the generator and seed (`admission.py:11, 20-22`), so it could rebuild the tail.
- REPORT_L9 and DIRECTOR_L9 disclose all of this. I confirm it rather than discover it.

**What the local rehearsal establishes:** inside one intact root, with trusted code:
- stage order;
- a single release;
- a terminal `busy` state on interruption;
- retirement on failure;
- refusal when the registry is missing.

It establishes nothing against an operator who can copy, roll back or recreate storage.

**Acceptance (custodian):**
- An append-only ledger outside the study account, keyed by run ID, registration digest and outcome digest.
- `register` refuses a known run, and `release` refuses a ledgered release.
- Test: release the original root, then the copy and a re-registration with the same seed must both fail.
- Signed transitions, a trusted finality clock, distinct OS identities and mounts, and a network-denial test.

### F2 · High · M5 evidence binds the baseline's identity, not the RVOL values · current-scope gap

**Evidence**
- `BaselineEvidence.check` compares only the source tuple and the anchor date (`baseline.py:130-137`).
- Admission checks that the attached proof equals the regenerated publication (`admission.py:56-60`). It binds only `seconds_left` and `side` to the request (`admission.py:48-52`).
- `vector()` checks domains only (`data.py:50-53`).
- Probe `test_residual_plausible_rvol_value_swap_passes_admission`: swapping valid `log_open_rvol` and `log_minute_rvol` values under their correct names passes `admit()`, and the scorer returns a different triple.
- The suite's own isolation twin adds 1.0 to `log_open_rvol` and the row clears admission, sealing and scoring (`test_l9.py:321-322`).
- A count placed under `extension_r` passes whenever it is ≥ 0 (Goldfish).

**Impact:** M5's purpose was to catch "a stale or misaligned baseline [that] would produce plausible participation values" (Priority 12 M5). The code now rejects stale or missing evidence. But values computed from a stale baseline, with fresh evidence attached, pass every check. The synthetic generator is trusted, so no L9 number is affected. With real data, this is exactly the M5 failure mode.

**Acceptance:**
- Each request commits to today's per-feed minute volumes, or their digest plus receipts, through minute *m*.
- Admission recomputes `log_open_rvol`, `log_minute_rvol` and `log_rvol_change` from the 15 committed `Daily` records and those minutes, and requires exact equality or a registered tolerance.
- The swap probe and the +1.0 perturbation must fail. The features isolation twin must then perturb the source volumes, not the derived feature.

### F3 · High · Release does not recompute frozen predictions or the comparator · current-scope defect

**Evidence**
- `reconcile` checks only:
  - the worker-written `features` and `lock` strings;
  - the support commitment;
  - ID order;
  - that each triple is a probability simplex (`review.py:17-28`).
- Neither `score()` nor `release()` re-scores anything (`run.py:149-174`).
- The paths this replaced did recompute: `m3/analysis.py:29-43` (`official()` asserts equality with the lock's predictions) and `h1/analysis.py:197-199`.
- Probe `test_residual_reducer_accepts_substituted_valid_triples`: replacing every locked triple with (⅓, ⅓, ⅓) and every comparator triple with (0.2, 0.3, 0.5) passes `reconcile`.
- Goldfish (codebase details) raised this independently.

**Impact:** the H1 veto and the M3 holds run on locked-minus-baseline loss. Any of the following would pass release and could hide or invent harm: a wrong temperature, a substituted comparator, a scoring bug, or a worker that reached outcomes (F5).

**Acceptance:**
- After `scored` commits, and again before the outcome read, a third process loads `Scorer` from the verified artifact copy and `Baseline(**lock["stable"]["comparator"])`, re-scores the admitted rows and requires exact equality with `predictions.json`.
- Tests must show that a changed simplex and a swapped comparator both stop release before `outcomes.json` is read.

### F4 · Medium · H1 and M3 decisions are computed but not recorded, gated or tested · current-scope gap

**Evidence**
- `finish()` sets `status = "closed synthetic rehearsal"` whatever H1 or M3 decide (`review.py:77-80`).
- The released audit row stores only the report digest and support (`run.py:171-173`; `AUDIT_L9.json`, released step). The archive does not contain the H1 harm veto, the M3 holds, the sensitivity ranges or the purge table quoted in REPORT_L9. They can be checked only by rerunning, which I did.
- Every L9 test uses `calendar(8)` or `register(8)`, so the guard branch (`len(slots) == power.CAP`) never runs under pytest. A regression that turned `later_harm` false would pass the suite.
- Goldfish (readiness) raised this.

**Acceptance:**
- Record `h1.status`, `h1.veto`, `later_harm` and `m3_holds` in the released audit payload.
- Add a pinned 480-slot regression test (harm: `status == "harm"` and holds `["all", "first_key_later", "later"]`; null: no later harm).
- Before any real study, define a single Gate B decision function over P10 §6 and §7 that returns clear, hold or redesign.

### F5 · Medium · The scoring worker can reach sealed outcomes · rehearsal-fixable, custodian for a real study

**Evidence**
- `seal()` writes `study/sealed/outcomes.json` before `score()` runs, under the same UID (`run.py:124-125`).
- The guard filters only the `open` audit event (`worker.py:26-32`).
- Probe `test_residual_audit_hook_bypass_from_scoring_folder`. With the guard installed in the scoring folder:
  - direct `open` is denied (the control works);
  - `os.listdir("../sealed")` succeeds;
  - `subprocess` `cat` returns bytes whose SHA-256 equals the sealed outcome digest;
  - `sqlite3.connect` reads the custody registry.
- Probe `test_residual_hardlink_into_allowlisted_output`: `os.link` puts the outcomes under the allowlisted name `predictions.json`, and the guard then permits the open.
- REPORT_L9 says the hook "cannot contain native code". That understates the gap: none of these routes needs native code.
- The development worker is protected by stage order. The tail does not exist until `seal()` (`run.py:97-113`), which I confirmed.

**Acceptance (rehearsal):**
- Hold outcomes outside the root while scoring, or record only their digest at seal and regenerate them after `scored` commits.
- Add a test that no file under the root matches the outcome digest while the scoring worker runs.
- Fix F3 so a leaking worker cannot shape the released result.

**Acceptance (real study):** distinct OS identity and mount for outcomes, with no read path from scoring.

### F6 · Medium · The L9 run did not exercise selective missingness, a null control or tail unprovability · verification gap, partly closed here

**Evidence**
- Stress faults depend on schedule and name only (`source.py:16-35`).
- REPORT_L9 notes that the known contrast was already adverse, so the tipping count was zero.
- `plan.py:19` fixes the harm process.
- In the evaluation tail, `generated-03` (the unprovable fault) had **no requests** in the last three sessions, so `unprovable` is 0 for the tail. I checked this in the kept rehearsal root.

**What I verified through the release path:**
- **Null and signal scenarios.** Neither produced a later-break harm veto (scenario_results.json). The veto discriminates.
- **Planted selective loss.** On the signal root, I hid the known later-break rows where the locked model did worst relative to time/side, replacing their receipts with pending versions that allow every class, then reran `review.finish`.
  - **Baseline:** the `later` slice is clear.
  - **1% hidden (12 rows):** `later` holds because the H1 guard became inconclusive. The outer bound widened from [−0.311, −0.292] to [−0.352, −0.292].
  - **2%, 5% and 10% hidden:** `later` holds for label coverage (known 0.974, 0.945, 0.895, against a 0.98 floor).
  - **10% hidden:** the outer upper resolved bound rose to −0.165. It still showed benefit, which is the true state for this signal process, so the envelope contained the truth.
- **Conclusion:** M3 safeguards respond correctly through the release reducer. In this test the 0.98 coverage floor did the work, not the 0.02 harm bound. I did not construct a masked-harm case near the floor.

**Acceptance:**
- Make these regression tests in L9: null, signal, and signal with selective loss.
- Force each stress fault to land on a name that has requests in every block's final sessions, so `unprovable` fires in the tail.
- Add a masked-harm case: harm process, hide just under 2% of the worst later rows, and require a hold.

### F7 · Medium · Revisions can flip one known class to another silently · policy not frozen

**Evidence**
- `validate` checks each version on its own and that timestamps strictly increase. It never compares versions with each other (`receipts.py:30-41`).
- `asof` takes the latest version strictly before the cutoff (`receipts.py:46-58`).
- The only trace is the `updated` count (`receipts.py:75`), which does not separate pending→known from known→known.
- Probe `test_residual_known_class_flip_is_accepted`: target followed by stop before the cutoff is accepted, and stop is used.
- The suite's "conflict" case covers equal timestamps only (`test_l9.py:176-178`).
- `through` and `proven` are stored once per path with no receipt time (`receipts.py:11-15`). The final watermark is therefore applied at every earlier cutoff. That is conservative, but it is not an as-of model of coverage.
- The director retained "last available revision" for the rehearsal only.

**Acceptance:**
- A signed P10 amendment that registers:
  - the allowed transitions (for example pending→known only, or known→known with a reason code);
  - the closure and grace rule;
  - versioned coverage watermarks.
- Report counts by transition type.
- Test a target→stop flip: it must be either rejected or counted under its own transition type.

### F8 · Medium · The scorer needs no M5 evidence, the token is public, and the live adapter is not wired · interface gap

**Evidence**
- `Scorer.score(meta, values, token)` takes no evidence (`model.py:169-180`).
- The token is the SHA-256 of local configuration (`policy.py:122-130`). Any caller can compute it.
- Probe `test_residual_scorer_accepts_features_without_m5`.
- `join(..., baselines=None)` skips M5 (`data.py:90-100`).
- `fields.current_features` is used only by priority11 generators and fixtures. Nothing under `task2/` calls it.

**Impact:**
- **Display:** a live display could score values with no history evidence.
- **Capture:** genuine capture must log the M5 evidence and minute volumes per press, so that F2's recomputation is possible later.

**Acceptance:**
- Every serving entry point requires a `CheckedBaseline` bound to session, security and policy, as `checked_engine` does (`baseline.py:182-188`), plus the F2 recomputation.
- Scoring without evidence returns `unavailable`.
- Wire `current_features` into the live press path. Define what the display shows on `unavailable`.
- Describe the token as a policy-mismatch detector, not as producer authentication.

### F9 · Medium · L7 remains open · blocks genuine capture

`task2/core.py:219-223` is unchanged from HEAD: any repeated request ID returns `None`, whatever its time. L9 IDs are `"{session}/{name}/{t}"` (`admission.py:52`). Genuine capture needs a real ID contract.

**Acceptance (Priority 12 L7):** store `(t, watermark)` per ID, return the original state on an exact retry, and flag reuse at another time.

### F10 · Medium · Legacy `pipeline.develop` still builds blocks from a calendar that contains tail labels · entry-point hazard

`pipeline.py:108-121` requires "the fixed 120-session prefix and complete reserved tail" in one `Calendar`. The integration, H1 and M3 runners still use it. This is the original Priority 12 L9 hazard, and it remains outside `l9/` (Goldfish).

**Acceptance:** state that real fitting may only use `l9.run.Custodian` and its workers, and make `pipeline.develop` refuse any non-synthetic policy.

### F11 · Low · A malformed release request retires the cohort

The parameter check runs after the `busy` intent is committed (`run.py:72-79, 160-166`). Probe `test_residual_malformed_release_request_retires_cohort`: a trailing space in the run ID marks the cohort failed, and no outcome is read. This fails closed, but an operator typo destroys a one-time holdout.

**Acceptance:** validate the arguments before writing intent, and record a rejected request separately from a failed release.

### F12 · Low · The development store holds receipts dated after the lock

The development `receipts.json` holds every version for development rows (`run.py:103-106`, `source.py:20-34`). In the kept root:
- 26 of 5,779 receipts are at or after the final development cutoff;
- 3 are at or after the first tail open.

`asof` filters them correctly, but isolation of later information rests on code, not on a snapshot cut.

**Acceptance:** cut the development store at the lock instant. Assert that no development receipt is at or after the final development cutoff.

### F13 · Low · P10 §4 wording and the generic `Block` cutoff differ from L9

- **Availability.** P10 purges labels "unavailable at the next decision or fit cutoff". L9 uses each block's own last close, strictly before (`receipts.py:48`, `plan.py:77-80`). This is stricter.
- **Overlap.** P10 tests whether the outcome window touches a later block. L9 tests the dependency watermark against the next block's open (`receipts.py:49`, `plan.py:79`).
- **Generic `Block` cutoff.** The generic `Block` recheck hardcodes 16:00 ET (`data.py:173`). That is weaker than an early close. L9 is protected by `asof`, but the inner defence does not match the outer rule.
- **Half-day embargo.** This matches P10, and all eight gap positions are tested.
- **Untested:** a missing feed day at a gap position.

**Acceptance:**
- Amend the P10 text to match the code.
- Pass the actual close into `Block`.
- Add a test with a missing session at a gap position.

### F14 · Low · No commit identity, and packages pinned by version only

- `priority11/` is untracked, so Priority 12 L8 is still open.
- The registration pins third-party packages by version string (`plan.py:98`) and checks itself only at stage entry and exit (`run.py:82, 86`).
- Nit: `side` accepts ±1.0 as a float (`data.py:47-52`).

**Acceptance:** run from a tagged commit, and pin wheel hashes in the registration.

## What held under probes

- **Development isolation.** The tail does not exist while the development worker runs (`run.py:108`). The development worker and the twin reruns reproduce the lock.
- **Label and feature isolation.** Changing only unseen labels leaves predictions identical. Changing only held-out features changes predictions and leaves development unchanged (`test_l9.py:308-354`).
- **Stage control within one root.** The following were all rejected:
  - out-of-order stages;
  - duplicate release;
  - an interrupted `busy` state;
  - failed-stage retirement;
  - a missing registry;
  - mutations of the lock, tree, features, predictions or outcomes.
  `BEGIN IMMEDIATE` serializes concurrent transitions. Goldfish found no off-by-one in `asof`, `block`, `expand`, `calendar` or `stage`, and I agree.
- **Time rules.** The following behaved as documented:
  - receipts strictly before the actual exchange close (exact ties are unavailable);
  - each block's as-of is independent, so a later revision cannot rewrite an earlier fit;
  - half-day embargoes consume the early close and the next full session;
  - missing and empty sessions keep their slots;
  - pilot and exposed dates stay confined to development.
- **M5 at admission.** The following were rejected before exclusion, on worker reload and at the final join:
  - omitted, missing or extra evidence;
  - changed source, snapshot, legacy calendar or anchor;
  - a revision digest mismatch;
  - a direct-draw policy;
  - a wrong token;
  - a borrowed ID.
- **M4 and M6 transport.** The following return `unavailable` or raise:
  - positional lists and tuples;
  - a strict-arm name in a slot;
  - a missing or extra input;
  - a boolean side;
  - NaN;
  - a wrong or missing token;
  - swapped predictor and serving roles.
  Reordered keys give the same triple. A valid call after an error recomputes and never returns an earlier triple.
- **Ordered and scaled equivalence.** Single-row named scoring equals batch `probabilities(raw(X), T)` within 1e−12 for the locked T and for T = 1. It also equals the stored `predictions.json` in ID order.
- **H2 and unknowns.** Unknowns enter M3 as all-feasible `TSU` with `full = False`. Gap and incomplete-coverage reasons come from H2 coverage evidence (`m3/evidence.py:70-92`). The full-only reassessment is wired into the holds (`review.py:65-67`).

## Local rehearsal versus independent custodian

| Property | Established locally | Needs an independent custodian or OS separation |
|---|---|---|
| Tail absent during development | Yes, by stage order | Yes, against regeneration from the public seed |
| Scoring cannot read outcomes | Only against accidental Python `open` (F5) | Separate identity and mount |
| Single release | Within one intact root | Ledger across roots, backups and workspaces (F1) |
| Registration integrity | Digest in the same root | Signed, externally held registration |
| Fixed end time | Argument equality | Trusted finality clock |
| Predictions came from the lock | Not established (F3) | Fixable locally |
| Feature provenance | Names and source identity | Values: fixable locally (F2). Producer authenticity: custodian. |

## Decision summary

| Step | Blocking findings |
|---|---|
| Market fitting | F1, F2, F3 (High). F4, F5, F6, F7, F10 (Medium). F11–F14 should close first. Retain the outstanding P10 sign-offs, sizing and §9 signatures. |
| Genuine hotkey capture | F9 (L7). F8: capture must log M5 evidence, minute volumes and the ID contract, so that F2 recomputation and custody are possible later. F1 for a sealed append-only capture log. F14. |
| Live display | Everything that blocks fitting, plus F8 (scorer-level M5, live adapter wiring, behaviour on unavailable). F4 needs a passed Gate B or C decision. P10 requires independent review again before display. |

**Consequences for the independent observer:**
- No observer code changed, and Monday's no-model observation is unaffected.
- Before genuine capture, the observer's logged press record must carry:
  - the ID, time and watermark (F9);
  - the per-feed minute volumes and baseline evidence (F2, F8).
- Its log must be sealed by a custodian outside the capture account (F1).

## Limits of this review

- **Code review.** I did not audit CatBoost internals or network isolation, and I ran no OS-level denial test.
- **Seeds.** I used one seed per scenario. The scenario copies change only `PROCESS`.
- **Selective-loss test.** It runs the release reducer directly on a kept root, not through a second release.
- **Goldfish reviewers.** They ran nothing. I reproduced or probed every runtime claim taken from them.
- **Evidence scope.** No real data, market outcome or live service was used. Nothing here estimates real effects, calibration or latency.

## Appendix · reviewed SHA-256 (first 16 hex, before and after identical)

```
ea0f6df9de5df135 priority11/l9/plan.py         c9509393a94c3701 priority11/model/data.py
4a61b132480e8996 priority11/l9/run.py          618bd23a46245fb7 priority11/model/policy.py
d488762575deafc0 priority11/l9/worker.py       c5220b042e27b370 priority11/model/model.py
05c44c1c367b716a priority11/l9/admission.py    e06b9b41f74e4c20 priority11/model/fields.py
31637acc23323e42 priority11/l9/receipts.py     d8c27e6c680e637a priority11/model/pipeline.py
4bba485bc61cf4b7 priority11/l9/source.py       c4494ad24c522dab priority11/model/settings.py
c2fb02d86c25ace5 priority11/l9/review.py       6fff06215d260f54 priority11/baseline.py
77d629a3db5920a8 priority11/l9/test_l9.py      84758b81f9fa94ff priority11/m3/analysis.py
af5733e258f646e2 priority11/l9/AUDIT_L9.json   10a2d4a525fc77af priority11/m3/evidence.py
3ee0fa058fb8f7e6 priority11/h1/analysis.py     1328244e2f3f1033 priority11/m3/bounds.py
1a3f23ca5d7b0657 priority10/power.py           88aa96216401e31c priority10/PREREGISTRATION.md
5e6d8965606dda23 task2/core.py                 19ab31abd51c19be task2/volume.py
aff3762119fdf9f6 task2/inputs.py               fb6c8634e653a6af CONTRACT.md
```

Review artifacts in this folder: [test_probes.py](test_probes.py), [rehearse_keep.py](rehearse_keep.py), [m3_selective.py](m3_selective.py), [scenario_results.json](scenario_results.json), [m3_selective_signal.json](m3_selective_signal.json), [HASHES.txt](HASHES.txt). Stop for director review.
