# Priority 12 · Independent review of 11A–11C

**Owner — Opus, independent reviewer, High effort.** Start now in parallel with Priority 15. Restrict writes to `prob_model/reviews/12/`. This is a focused engineering and statistical review. The larger Stage 6 review stays paused.

Read the [contract](CONTRACT.md), [spec](SPEC.md), [validation gates](VALIDATION.md), [draft P10 protocol](priority10/PREREGISTRATION.md), [shared example](priority11/README.md), [11A](priority11/model/REPORT.md), [11B](priority11/labels/REPORT.md) and [11C](priority11/integration/REPORT.md). Inspect the actual implementation and tests. Treat thresholds as draft and all observed 11C results as synthetic.

1. Independently reproduce the synthetic checks in an isolated environment using the 11C instructions. Do not change scanner dependencies. Use generated inputs only. No market outcomes, credentials, live services, sealed benchmark or network access.
2. Try to falsify causality, immutable entry and label boundaries, ambiguity handling, basis and identity checks, retry semantics and prior-press independence. Include adversarial sub-cent, tie, gap, missing-bar, recross, partial-path and repeated-request examples.
3. Audit chronological splits, embargo and label availability, support sizing, weights, comparator fairness, calibration selection and fallback, artifact identity, field/class order, loss decomposition and leakage into the reserved tail. Distinguish a flaw in an implemented rule from an explicitly deferred P10 requirement.
4. Identify synthetic artifacts that would make real-world interpretation unsafe. Check how the mandatory recross, path length and missingness affect apparent model gains. Challenge latency and calibration claims within the stated scope. Do not tune the prototype.
5. Return `reviews/12/REPORT.md` with a severity-ranked verdict, file and line evidence, minimal reproducible examples or tests, impact and proposed acceptance checks. State what blocks Monday’s observation, what blocks future market fitting and what can wait. Record remaining uncertainties even if no defect is found. No implementation changes or live approval.
