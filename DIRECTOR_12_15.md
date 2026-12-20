# Director review · December 18, 2026

**Priority 12 accepted. Priority 15 accepted for offline reporting after corrections. Gate A remains 0/5.** Monday is a feed observation only. No model runs, market fitting, user key collection or display are approved here.

## What the synthetic run established

I reproduced the [independent review](reviews/12/REPORT.md) calculations byte for byte and checked all 23 listed source fingerprints. The 41 prototype tests and 19 review probes passed. Several probes demonstrate hazards that still need fixes.

The first press was followed by a scheduled midpoint trade four seconds later. Two input features identify 2,959 of 3,638 synthetic first presses that all hit the stop exactly then. For resolved target versus stop, CatBoost's loss difference against time and side was −0.0356 on first presses and +0.0085 ± 0.0127 on second presses. The latter is inconclusive. Three-class loss still improved in this simulation. Among 2,803 second presses meeting the same rule, predicted stop probability averaged about 72% and observed synthetic stops were about 42%.

Keep 11C as a wiring and latency test. Report first and later breaks separately, including calibration and paired uncertainty. Do not infer a market edge, add a break-number feature or change trading rules from this experiment.

## Development order

1. **Primary implementer, H2 first.** Replace the bare completeness flag with verifiable coverage evidence independent of label generation. Require correct symbol, session, feed, time interval, continuity and page completion through the decisive first touch or the 10:30 ET cutoff. A verified empty interval can be unresolved. An unverified gap before the decision is unknown. Test equal timestamps, incomplete final pages, wrongly dated evidence, verified silence, and gaps before versus after a decisive touch. Keep this work separate from the observer.
2. **H1 before simulation informs power or subgroup safeguards.** Keep the original fixture for regression. Add full-horizon paths with ATR-scaled moves and stochastic recrosses. Test a null, a learnable signal and deliberate degradation on later breaks. Check the latter is flagged even if pooled loss improves.
3. **Before market fitting**, close M3 with unknown-label sensitivity bounds and tipping points, M4 with feed, adjustment policy and feature versions bound to artifacts, M5 with dated baseline provenance, and L9 with sealed holdout controls, revision rules and exchange calendars. Retain the outstanding [Priority 10 protocol](priority10/PREREGISTRATION.md) requirements. Close M6 before scoring real presses and L7 before logging genuine presses.

## Monday evidence

I used [the workhorse report](priority15/REPORT.md) and the live code to update the [operator instructions](morning/2026-12-21/01_DUAL_APP_OBSERVATION.md). The current tree includes 2G through 2I work. A dirty tree alone does not establish that Priority 15 edited the observer. I changed only offline reporting, its tests and demo, and documentation. The review recommends a committed revision. That remains pending. Record both repository revisions and verify the [source fingerprints](morning/2026-12-21/PILOT.sha256) against the working files.

The pilot can emit a symbol with field checks alone. The original tool could mark that session complete. It now flags missing comparisons and rejects impossible strict counts, mismatched manifests or provenance, and comparisons following ineligible cleanup. Extraction keeps additional timing, chart and fixed range-edge summaries. The revised demo reproduced, 41 reporting tests and 267 observer tests passed, and both observer fixtures were unchanged.

Save only the approved private aggregate stdout and independent clock checks. Preserve each eligible symbol even when its output is absent. Fixed range differences do not establish H and L errors at every key. Session p95 cannot be reconstructed from symbol percentiles. Leave both measures unavailable. After the first observation, review coverage, shutdown, clock evidence, diagnostic isolation and any need for new in-memory summaries before another run. No automatic credit.
