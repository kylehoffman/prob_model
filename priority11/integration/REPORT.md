# Priority 11C · Director integration review · December 18, 2026

**Accepted for synthetic engineering.** The [observer](../../task2/core.py), [independent labeler](../labels/labeler.py), [CatBoost pipeline](../model/pipeline.py) and reloaded scorer worked together. Gate A remains **0/5 usable paired mornings**. This review used no market outcomes, key files, external requests, saved model or live scoring. It changes no live observation, fitting or display authorization.

## What ran

[Replay](replay.py) generated 928 fictional weekday slots with 40 empty slots, eight securities per active slot, two distinct presses per security and one retransmission per active slot. Each pair shares a tape. The first press is outside the range, price returns inside and a later break gets a new bracket. Both sides and repeated requests reach the same current-state engine. Each press uses the last received eligible price, scan ATR and the eight ordered fields. Future trades are generated only after both observations freeze. Unknown labels remain in the accounting.

| Check | Result |
|---|---:|
| Distinct presses / retries removed | 14,208 / 888 |
| Known targets / stops / unresolved | 1,858 / 8,767 / 3,164 |
| Unknown from gaps / ambiguous ties / truncation | 130 / 143 / 146 |
| Fully ordered clean labels checked against the separate decimal oracle | 13,496, zero mismatches |
| Evaluation slots / distinct presses | 480 / 7,344 |
| Known evaluation rows / excluded unknowns | 7,124 / 220 |
| Evaluation ticker-days with known outcomes / resolved rows | 3,638 / 5,486 |

The demo uses seed 1103, a constant fictional 15-session volume template and simulated bar and trade receipt. The label path uses eligible trades strictly after each press and before 10:30 ET, with R = 0.15 × ATR and target 1.5R. Receipts for labels are simulated one second after cutoff. Deliberate ties, gaps and truncation affect the independent path. The fixed recross, simplified bars, short random walks, synthetic weekdays and no further trades after the generated suffix are software fixtures. They impose patterns, including the excess of stops. None of the class frequencies or loss differences estimates a trading edge.

## Integration decisions and fixes

- Validate dated identity and matching explicit `price_basis` on both sides in the integration adapter. Only the fixture basis is accepted. Strip it before the strict 11A join. Deduplicate identical retries after 11B checks conflicts. Reject missing paths and field or identity mismatches. Reverse label order to test joining by ID. The original standalone example remains valid.
- Two invalid inputs could previously count as unresolved. The labeler now rejects nonpositive barrier prices and conflicting observation flags. Neither counts as a known outcome.
- An overlapping interval could extend a cluster past a known hit and make a subsequent gap erase it. Bound the first possible touch by the earliest guaranteed hit. A gap at the hit stays unknown. Earlier uncertainty about the exact first timestamp stays unknown even when only one barrier is feasible. Apply trusted sequence order only for exact timestamp ties. Gap diagnostics remain conservative bounds. No cross-venue ordering assumption is approved for market tapes.
- Bind evaluation to the reserved dates as well as positional indices. A shifted block containing calibration sessions now fails even when relabeled with the expected indices. In a fixed-setting regression test, withholding all tail rows reproduced tree structure, calibration temperature, locked temperature and development losses. Altering a future suffix changed labels without changing the eight inputs.
- Real replay still requires the exchange calendar, conditions, revisions, completeness and independent timing evidence. Skip any session without the complete intended window. The synthetic template and default sequence flags must not establish real-data eligibility.

## Model and timing checks

The [runner](run.py) exercised all four draft configurations in each of three expanding folds and froze the selected third-fold base (depth 4, 100 trees, 4,233 fit rows). Final calibration used 1,173 independent known rows. The diagnostic T was 0.911583. Scaling improved three-class loss in only one of three forward selection blocks. Its pooled improvement of 0.000331 fell short of the proposed 0.001 and Brier worsened. **The development rule retained T = 1** before evaluation. No refit or choice based on tail results.

| Synthetic evaluation only | Three-class log loss | Expiry loss | Resolved target vs stop loss | Brier |
|---|---:|---:|---:|---:|
| Time and side logistic | 0.887188 | 0.533596 | 0.422811 | 0.518648 |
| Locked raw CatBoost | 0.796000 | 0.456417 | 0.400221 | 0.461516 |
| Scaled diagnostic | 0.797852 | 0.457930 | 0.397473 | 0.462765 |

Repeated full runs reproduced tree structure, evaluation IDs, counts, selection scores and all three evaluation summaries exactly. The final run on the Mac compared all 7,124 reloaded single-row outputs to batch predictions within 1e−12 absolute tolerance. It also checked 1,000 independently scaled rows. Temporary artifact hashes can change with native metadata.

| Warm local work | Samples | Median | p95 |
|---|---:|---:|---:|
| Scorer alone | 7,124 | 0.043 ms | 0.049 ms |
| Current-state press through probability triple | 1,000 | 0.069 ms | 0.080 ms |

The second benchmark used seed 1104, 20 warmups and independent synthetic presses. It starts with events already received and a loaded in-memory scorer. Its p99 was 0.091 ms. Keyboard dispatch, feed age, symbol focus, scheduling and screen rendering are unmeasured. These timings cannot establish the 100 ms keydown-to-display goal.

## Reproduce from the scanner root

Use an isolated environment. These commands use the local package cache. The scanner environment stays unchanged.

```sh
work=$(mktemp -d /tmp/p11c.XXXXXXXX)
uv venv --offline --python python3.13 "$work/env"
py="$work/env/bin/python"
uv pip install --offline --python "$py" --only-binary :all: -r prob_model/priority11/model/requirements.txt certifi==2026.7.22 pandas_market_calendars==5.4.0 pytest==9.1.1
uv pip check --offline --python "$py"
PYTHONPATH=src "$py" -B -m pytest -q -p no:cacheprovider prob_model/priority11
PYTHONPATH=src "$py" -B -m prob_model.priority11.check_example
PYTHONPATH=src "$py" -B -m prob_model.priority11.integration.run
PYTHONPATH=src "$py" -B -m prob_model.priority11.labels.benchmark
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.fixture | cmp - prob_model/task2/fixture_summary.json
.venv/bin/python -B -m prob_model.task2.fixture --current | cmp - prob_model/task2/fixture_current_2026-12-17.json
```

All 41 Priority 11 tests and 147 observer tests passed. Both observer fixtures matched byte for byte. The shared example passed. The separate 3,300-instant benchmark reproduced 1,175 targets, 2,029 stops and 96 unresolved. Warnings concerned deprecated pandas calendar and legacy WebSocket APIs.

## Next decision

Follow the [dual-app runbook](../../task2/REPORT_2F.md#3-separate-session-authorization-and-confirmed-exclusive-streamer-access) for one separately authorized observation with fresh credentials and confirmed exclusive streamer access. No model in the observation loop. Review live availability, agreement and latency before deciding which inputs survive. The [validation gates](../../VALIDATION.md) and [draft P10 protocol](../../priority10/PREREGISTRATION.md) still control any move to market outcomes.
