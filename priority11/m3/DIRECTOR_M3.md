# M3 director review · December 19, 2026

**Accepted for synthetic missing-outcome sensitivity. All arms remain on hold.** I reviewed the [implementation report](REPORT_M3.md) against the [handoff](../../M3_SENSITIVITY_PRIMARY.md) and the draft P10 rules. I found no blocking defect in the registered experiment.

## Independent checks

- Replayed M3 in a fresh output directory using the disposable M3 Python environment. All 13 result files and the aggregate CSV matched byte for byte. The complete Priority 11 suite passed 107 tests and 20 subtests with two pandas calendar deprecation warnings.
- Checked both outer bounds against exhaustive assignment of every allowed class in 300 additional random examples with one to seven rows and up to three groups. All matched, including cases with no defined resolved endpoint.
- The scoring path freezes predictions before censoring, checks them against the official known-only rows and keeps stale attempts unscored. The H2 issue attribution workaround is local to M3. It preserves the unknown label while keeping unrelated segment failures out of press-level causes.

## What the result means

The selective generator uses withheld truth to remove whole ticker-days with adverse later-break outcomes. This is a deliberately severe stress test. It removed 519 of 1,055 later labels. On those later breaks, observed resolved loss favored CatBoost by 0.1425 nats. The complete record favored time and side by 0.1592. Before reveal, the later-break range extended to +0.1936 while the pooled upper bound was −0.0735. The veto worked. These are possible point estimates under alternative outcomes, not confidence limits.

Keep separate later-break and first-key-on-later checks. The example uses a previously examined synthetic run. It cannot establish real outage rates, market performance or the frequency of this reversal. Timing arms, general overlapping order constraints and actual source finality remain open.

Proceed with [M4](../../M4_ARTIFACT_POLICY_PRIMARY.md) independently of Monday. Gate A stays at 0/5. Market fitting and live display remain on hold.
