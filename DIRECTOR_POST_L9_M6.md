# Director decision · Independent review after L9 and M6 · December 20, 2026

**Accept the independent review with one F6 correction. Start [F2](F2_RVOL_PRIMARY.md) offline.** Market fitting, genuine press capture and display remain on hold. Gate A is 0/5. The [Monday discovery procedure](morning/2026-12-21/01_DUAL_APP_OBSERVATION.md) can proceed with its usual authorization, exclusivity and preflight checks. It runs an independent observer without model scoring or genuine hotkey capture.

## Evidence checked

I verified all 113 entries in the [review inventory](reviews/post_l9_m6/HASHES.txt) and all 14 Monday pilot files. I reran nine of the eleven [probes](reviews/post_l9_m6/test_probes.py) in disposable synthetic roots. All nine reproduced the specified behavior, including the deliberate failures of protection. I inspected the two F5 access probes and relied on the reviewer's execution for those. The [review](reviews/post_l9_m6/REPORT.md) distinguishes static Goldfish review from execution by the lead reviewer.

A fresh 480-session L9 run matched the archived report digest 72ff3fd5ae0ff308c1d67b2fbb928d5bc70235dfa9e8b91c284913bb2f16bd85. There were 6,025 pairs, 5,969 known outcomes and 56 unknowns. H1 flagged later harm and M3 held all, first_key_later and later. No published L9 loss or decision needs correction.

## F6 correction and supplementary experiment

The [masking script](reviews/post_l9_m6/m3_selective.py) ranks rows by the final stored receipt. Use the same availability, proof and overlap rules as the reducer before ranking. On disposable signal and harm replays at seed 91027 I applied this change in scratch after the single synthetic release. Preserve the archived review script and results.

```python
from prob_model.priority11.l9.receipts import validate, asof
records = validate(rows, outcomes)
later = []
for r in rows:
    if not m3.member("later", r.diag.number, r.diag.ordinal):
        continue
    _, evidence = asof(r, records[r.uid], limit["cutoff"], limit["boundary"])
    if evidence.y is None:
        continue
    pair = pairs[r.uid]
    losses = power.losses([pair.locked, pair.baseline], [evidence.y, evidence.y])
    later.append((float(losses[0, 0] - losses[1, 0]), r.uid))
later.sort(reverse=True)
```

Use the original script's pending replacement and finish on a fresh copy for each fraction. Rank by adverse three-class log loss. Fractions refer to the raw count of usable later presses. Coverage below uses equal ticker-day weighting.

| Scenario | Raw last version → eligible at close | 1% hidden | Weighted known | Later result |
|---|---|---:|---:|---|
| Signal | 1,151 → 1,148 | 11 | 98.34% | H1 inconclusive, M3 hold |
| Harm | 1,084 → 1,081 | 11 | 98.62% | H1 harm, M3 upper resolved bound +0.1092 |

Signal still held at 1%, 2%, 5% and 10%. Correct counts at 1% and 5% are 11 and 57. At 1.9% raw removal in the harm run, weighted coverage fell to 97.76%. Hiding just under 2% of rows can breach the coverage minimum. Use actual weighted coverage when testing whether a safeguard can detect harm above the 98% floor. At the 1% setting the observed harm was still detectable. A dedicated near-boundary case where the apparent result reverses is still needed. These are sensitivity checks on an exposed synthetic design.

## Disposition and order

1. **F2, primary implementer.** The verified prior window and correct field names still allow two valid participation values to be interchanged. Recompute against the current-session evidence available at the press. The scorer token checks declared policy. F8 requires independent serving integration later.
2. **F3, F5 and F4, release controls.** Keep outcome bytes outside the scoring worker's accessible files. Independently recompute every ordered candidate and comparator triple from the pinned inputs and lock before any outcome read. Existing hashes detect changes after commitment. The reproduced F3 case concerns incorrect values accepted at commitment. Cross-check the verified digest again at release. Preserve the outcome-blind scoring boundary. Persist the full reducer decision and reasons in the audit. Separate operational completion from the statistical hold or redesign verdict. The final report already contains those fields. Require long-run harm and null regressions, selective loss and the missing tail fault in F6.
3. **F7, F12, F13 and F10, study protocol.** Before real use freeze label finality, version coverage with each receipt, enforce actual exchange close throughout and cut development snapshots at lock. Retain explicit unavailable placeholders and the original denominator. Count revisions by transition and hold conflicting known outcomes for review. Exercise missing embargo days and restrict the pre-L9 pipeline to generated fixtures. F11 should validate caller arguments before committing release intent while keeping post-intent failures terminal.
4. **F1 and F14, custody and reproducibility.** Design independent identities, inaccessible outcome storage, a durable cross-run ledger, time and finality evidence, pinned build and signed registration before real confirmation. A local directory and audit hook cannot enforce custody. Record reviewed revisions and dependency identities. Keep research and independent confirmation approval decisions explicit.
5. **F8 and F9, genuine capture and display.** Resolve L7 request retries and conflicts, record causal evidence under approved retention rules, and require checked serving inputs with suppression on errors before their corresponding uses. Monday's aggregate-only observer has a different scope.

The [full finding list](reviews/post_l9_m6/REPORT.md) remains the acceptance checklist. Repeat independent review of the repaired boundaries before any decision to use market outcomes.
