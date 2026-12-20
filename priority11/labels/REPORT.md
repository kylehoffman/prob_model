# Priority 11B Report · Independent Future-Path Labeler

**Follow-up.** The [11C director review](../integration/REPORT.md) records the integrated results and subsequent fixes. The original return follows.

Pure-Python (stdlib-only) reference labeler implemented under `prob_model/priority11/labels/` using generated data exclusively. No provider, credentials, real labels, market outcome comparisons, or edits outside `prob_model/priority11/labels/` were made.

## Files

- [labeler.py](labeler.py) — exposes `label(request, path)`, `label_with_diagnostics(request, path)`, `label_batch(requests, paths, *, include_diagnostics=False)`, and `LabelConflictError`.
- [oracle.py](oracle.py) — independent simple `Decimal` linear-scan oracle (`oracle_label`) for fully ordered, complete, gap-free eligible paths.
- [test_labeler.py](tests/test_labeler.py) — deterministic edge-case suite plus 500-trial seeded randomized comparison against `oracle_label`.
- [benchmark.py](benchmark.py) — verifies `example.json` and runs a fictional one-symbol morning across 3,300 integer-second grid instants in `[09:35, 10:30)` ET.

## Contract Behavior

- `label(request, path)` returns exact keys `request_id`, `outcome`, `reason`, `hit_ns`.
  - `outcome` is `"target"`, `"stop"`, `"unresolved"`, or `None` (unknown/invalid).
  - Known outcomes always have `reason=None`; only `"target"` and `"stop"` carry integer `hit_ns`.
  - Null outcomes always have a nonempty `reason` and `hit_ns=None`, keeping every request in accounting.
- Exact rational arithmetic (`fractions.Fraction` parsed from finite positive decimal strings via `Decimal` validation) for `R = 0.15 * atr`, target `E + 1.5 * d * R`, and stop `E - d * R`. Barriers are never rounded to cents.
- Strict open window `(t_ns, cutoff_ns)` where `t_ns` is in `[09:35, 10:30)` ET and `cutoff_ns` equals 10:30 ET on `session` (DST-aware via `ZoneInfo("America/New_York")`).
- Invalid brackets, times, cutoffs, basis mismatches, or known invalid observations (`valid=False` or `observation_status`/`status` not in `{"ok", "valid"}`) never receive a training label.
- `request` and `path` objects are never mutated. Extra fields such as `account_size` or unknown earlier crossing counts do not invalidate or alter a frozen entry.
- `label_batch` matches requests to paths by dated `(security_id, session)`. Exact duplicate retries (identical request and matched path) are idempotent; conflicting duplicate `request_id`s raise `LabelConflictError`.

## Extended Fixture Path Format (For Integration)

Backward-compatible with `example.json` (`complete_to_cutoff` + list of `[ts_ns, price_str]` pairs):

| Field | Location | Type / Default | Meaning |
|---|---|---|---|
| `session` | `path` | optional `str` (YYYY-MM-DD) | If present, must match `request["session"]`. |
| `security_id` | `path` | optional `str` | If present, must match `request["security_id"]`. |
| `price_basis` / `basis` | `request` & `path` | optional `str` | If present on either, must be present and equal on both. |
| `complete_to_cutoff` | `path` | required `bool` | If `False`, a no-touch path returns `outcome=None, reason="truncated_path"`. |
| `same_timestamp_order` | `path` | optional `"seq_only" \| "reliable_seq" \| "unreliable"` (default `"seq_only"`) | Controls whether same-timestamp trades without explicit `order_reliable=False` can be ordered by distinct integer `seq`. |
| `gaps` | `path` | optional list of `[start_ns, end_ns]` or `{"start_ns", "end_ns", "reason"?}` | Closed intervals of missing observation. A gap starting strictly after a unique decisive hit leaves the hit known; a gap before or overlapping resolution yields `outcome=None, reason="gap_before_resolution"`. |
| `trades` | `path` | list of `[ts_ns, price_str]` or dicts | Dict fields: `ts_ns` (`int`), `price` (positive decimal `str`), `eligible` (`bool`, default `True`), `seq` (optional `int`), `order_reliable` (optional `bool`, default `seq is not None`), `ts_lower_ns` / `ts_upper_ns` (optional `int` uncertainty bounds with `ts_lower_ns <= ts_upper_ns`). |

**Ambiguity handling & diagnostics:** `label_with_diagnostics(request, path)` returns the label fields plus `feasible_outcomes`, `barriers`, and `notes`. Tied prices are never sorted to infer order. Overlapping time intervals or same-timestamp conflicting target/stop hits without reliable distinct `seq` yield `outcome=None, reason="ambiguous_same_timestamp_order"` with `feasible_outcomes=["target", "stop"]`. Boundary-straddling timestamps (`ts_lower_ns..ts_upper_ns` crossing `t_ns` or `cutoff_ns`) yield `outcome=None, reason="uncertain_boundary_timestamp"`.

## Verification Results

### Commands

```bash
.venv/bin/python -B -m prob_model.priority11.check_example
.venv/bin/python -B -m pytest prob_model/priority11/labels/tests/test_labeler.py -v
.venv/bin/python -B -m prob_model.priority11.labels.benchmark
```

### Summary

- `check_example`: passed (`Synthetic example matches the eight observer features and first-touch timing.`).
- `test_labeler.py`: **11 passed in 0.07s**, including exact `example.json` match and immutability, long/short symmetry, equality/jump hits, sub-cent exact arithmetic, recross/pre-press/cutoff, DST (EDT) bounds, same-timestamp ordering (with and without reliable `seq`), gaps/truncation/eligibility/uncertain boundary timestamps, invalid inputs/observations, batch idempotency/conflict rejection, overlapping presses/future-suffix invariance/account-size invariance, and 500 seeded randomized comparisons against `oracle_label`.
- `benchmark.py` (seed `20261218`, fictional one-symbol morning, 3,300 grid instants in `[09:35, 10:30)` ET):
  - `example_verified`: `true`
  - `grid_instants`: `3300`
  - `elapsed_seconds`: `3.2976`
  - `state_counts`: `target=1175`, `stop=2029`, `unresolved=96`, `unknown=0`

## Unresolved Timing Conventions for Director Review

1. **Gap endpoint inclusivity at `hit_ns`:** Currently a gap with `start_ns <= hit_ns` (or overlapping a cluster's `[c_lo, c_hi]`) conservatively marks resolution as `gap_before_resolution`. Confirm whether a gap stamped exactly at `hit_ns` with proven sequence strictly *after* the trade should allow a known hit.
2. **Boundary-straddling trades with forced outcome but uncertain `hit_ns`:** When an uncertain-boundary trade hits only the same barrier as a later certain hit (so `feasible_outcomes == ["target"]`), the labeler currently emits `outcome=None, reason="uncertain_boundary_timestamp"` because `hit_ns` cannot be uniquely assigned. Confirm this conservative choice vs. relaxing `hit_ns`.
3. **Price basis naming and requirement:** Both `price_basis` and `basis` are accepted optionally today so `example.json` passes untouched. For integration, freeze a single field name and make it mandatory on both requests and paths.
4. **Exchange half-days / early closes:** The reference cutoff is fixed to 10:30 ET; confirm session calendar handling if any non-standard session cutoff is ever required.
5. **Same-timestamp trade ordering across feeds:** Confirm the authoritative sequence field and cross-venue tie policy before any real label policy freeze.

Integration with the model branch (`model/`) and any real-data label policy freeze remain deferred for director review.
