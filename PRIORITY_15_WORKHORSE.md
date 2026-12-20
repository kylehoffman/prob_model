# Priority 15 · Cross-session observation reporting

**Owner — Gemini Hydrogen, Workhorse, High effort. Start now, offline only.** Build a reproducible aggregate reporting tool for the Gate A discovery mornings. Work exclusively under `prob_model/priority15/`. No changes to the pilot, existing tests, scanner or Monday command.

Read [validation](VALIDATION.md), [P10 section 3](priority10/PREREGISTRATION.md#3-gate-a-rights-and-timing-lock), [Monday’s handoff](morning/2026-12-21/01_DUAL_APP_OBSERVATION.md), [2H](task2/REPORT_2H.md), [2I](task2/REPORT_2I.md), [pilot](task2/pilot.py), [comparison](task2/compare.py) and [press summaries](task2/press.py).

## First deliverable before Monday

Write `priority15/OPERATOR.md` with a minimal field checklist and an example using only synthetic aggregates. Identify which existing console summaries must survive the morning to support later reporting. Flag any evidence that will disappear when memory clears. Do not assume permission to persist raw output or change collection. Return urgent gaps to the director before adding instrumentation.

## Build and test

1. Create a local CLI accepting a scheduled-session manifest and explicit, sanitized aggregate inputs. Supply a deterministic synthetic demo, tests and Markdown plus machine-readable aggregate results. Document the input schema and distinguish absent days, failed startup, partial capture, unavailable reference, shutdown failure and complete data. Director adjudication determines which mornings count. No automatic gate approval.
2. Reuse the offline press fixture and construct synthetic multi-day cases including empty support, duplicate or inconsistent records and missing symbols. Reject conflicting IDs, unsupported versions and impossible totals. Count each scheduled session once. Keep every scheduled symbol accounted for. Separate candidate exclusions from observation failures.
3. Preserve strict vs current, native vs fixed vs delayed vs sampled, and grid vs genuine. Never sum across arms. For each supported session, aggregate disjoint per-symbol counts before calculating ratios. Outside union equals live-only + reference-only + same + opposite. Report side agreement and opposition, price-error support, age bands, missingness and RVOL-change sign disagreement against the correct paired denominator. Include unknown-history counts separately. Summarize daily ratios equally across informative sessions, with empty denominators explicit. Pooling by request is secondary.
4. Never average per-symbol percentiles into a session percentile or reconstruct joint break/side distributions from marginals. Preserve per-symbol diagnostics with their actual percentile convention. Mark unidentifiable P10 measures unavailable and propose the smallest in-memory computation for future approval. Avoid invented coverage from incomplete references. Test a case where an impressive same-side price result hides poor outside-union coverage.
5. Run the new suite and demo from the scanner root. Report exact commands, evidence, limitations and potential input changes in `priority15/REPORT.md`. Return for director review. No real market data, credentials, network, order or model operations, real press recording, saved raw tapes, or new scheduled jobs.

## Operator checklist details from 2I review

Track the independent clock check, uncertainty where available, max_wall_drift_ms and coarse HTTP server offset separately. Flag absent clock evidence. Preserve reference_failed_or_truncated, SIP counts, available page completion evidence, live-only fallback and diagnostic status by symbol. A KeyError, TypeError or ValueError can originate inside the comparison. Avoid attributing failure to a provider or a diagnostic from the exception class alone. Include a synthetic case. Deliver the checklist before the full CLI.
