# Director review · F2 · December 20, 2026

**Accepted for generated L9 replay.** I found no blocking defect in the [F2 scope](../../F2_RVOL_PRIMARY.md). Proceed to [independent prediction verification](../../F3_F5_F4_RELEASE_PRIMARY.md). No change to Gate A, market fitting, genuine capture or display.

## What I verified

The [producer](source.py) records the current bars seen at each press. The [verifier](observations.py) derives the expected counts, opening extrema and receipt schedule from the registered generator. Matching a newly computed digest alone cannot validate a rewritten observation. [Admission](admission.py) compares all three named RVOL features using the prior 15 sessions and checks the opening geometry. The [worker](worker.py) admits the batch before fitting or scoring. [Receipt validation](receipts.py) repeats the check before unknown labels are excluded.

| Independent check | Result |
|---|---|
| Direct ratios from current shares and historical sums on the eight-slot run | All three log values agreed exactly on 70 presses. Swapping two distinct opening and minute values and regenerating the binding failed admission. |
| Fresh 480-slot rehearsal | All 6,025 ordered ID, candidate and comparator records matched the pre-F2 run. The [archived audit](AUDIT_L9.json) report digest matched. There were 5,969 known labels and 56 unknowns. |
| Planted adverse scenario | H1 detected later-break harm. M3 held `all`, `first_key_later` and `later`. These results describe the synthetic control only. |
| Offline regressions | 278 Priority 11 tests plus 20 subtests, 308 Task 2 and Priority 15 tests, and 13 Priority 6 tests passed. The 14 Monday pilot checksums matched. |

The [implementation report](REPORT_F2.md) has the arithmetic, digest table and environment. For reproduction, Git commit `5e6b106` now contains the exact pre-F2 files from the [113-file inventory](../../reviews/post_l9_m6/HASHES.txt). All entries were checked against the index before committing. Use `ca011de` for F2. The contents of the original independent review and archived audit are preserved.

## Remaining boundaries

The verifier trusts the producer for the frozen entry price, VWAP and excursion history. The generated receipt rules cannot establish live feed accuracy. A separate issue remains in [reconciliation](review.py). A well-formed but incorrect set of probability triples can still pass. F3 must verify the values before any outcome access. F5 and F4 address outcome availability and the meaning of a completed run. Repeat independent review before considering any market study.
