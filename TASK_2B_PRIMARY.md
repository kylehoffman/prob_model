# Task 2B · Primary implementer · Next observation pilot

Read [Task 2 findings](task2/REPORT.md), [contract](CONTRACT.md) and [validation gates](VALIDATION.md). The existing strict arm and historical results must remain reproducible. Deliver an additive current-state comparison, offline tests and a dated aggregate report. No trading, automatic refresh, scheduled jobs, raw capture or model fitting.

## Before the first available morning

1. Preserve the existing strict run if the new comparison is not ready. Run the offline suite and preflight below. Check that the actual local Schwab bearer is valid following normal authorized authentication. The pilot never refreshes it. Confirm the scheduled scan CSV is present locally and the streamer can be used exclusively with applicable permissions. Never claim exclusivity based on a file check. Do not displace another trading client.
2. Test a second view in the shared engine. Retain independent validity for current price, range, closed bars and full historical path. On an unresolved cross-zone tie suppress the current decision, invalidate count history, then allow current features following a later clean trade if all other dependencies remain verified. Retain suppression on true gaps. Test strict arm unchanged, ambiguous prices, later recovery, no fabricated counts, chart revisions, future edits and disconnects.
3. Report current-state coverage **without requiring a count**, and separately with VWAP, OR RVOL, minute RVOL/change and spread. Pair current side and extension even after count ambiguity. Separate ineligible, stale, unknown, incomplete and missing baseline. Compare error at decision instants as well as the existing later minute diagnostic. Summarize by symbol-day and chosen arm, without treating repeated seconds as independent.
4. Validate the actual CHART_EQUITY timestamp convention, first complete bars, sequence continuity and Level One lag. Check that a real pre-open connection stays healthy. Do not guess packet eligibility from final bars. Preserve only permitted aggregate outputs. Current CLI has no real-key listener. A future genuine-press study needs a separate opt-in method.

## Existing runner from scanner root

```sh
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.pilot
```

The preflight is local only. With the prerequisites confirmed, manually invoke after the board appears and with enough time before 09:30 ET to load baselines and log in. The following flag asserts verified exclusivity. No second streamer.

```sh
.venv/bin/python -B -m prob_model.task2.pilot --observe --exclusive-stream --key-file prob_model/key.txt
```

The runner currently accepts December 17, 18, 21, 22 and 23, 2026 only. It observes through 10:30 and waits until after 10:45 for SIP comparisons. Keep it running through completion. It prints aggregates to stdout, with no built-in report persistence. Preserve permitted aggregates and record startup failures. Count partial mornings separately and propose replacement dates for missing sessions. Report denominators before estimating agreement. A failed preflight is not a live observation.

## Return to director

After the first morning, report clock/field sanity and one example of each suppression cause before using the rest of the window. After five usable mornings, return coverage, conditional disagreements and recommended retained inputs, unresolved gaps and reproducible commands. Do not implement a full service or switch forecasts automatically.
