# Task 3 Frozen Analysis Plan

- **Frozen before outcome inspection:** 2026-12-16
- **Scanner repo commit:** `5299fca5dbc601a0908ce9e320df1d3e2d8c8d76`
- **Config (`config/default.yaml`) SHA-256:** `e10bb08a974133426a0fce500118e0117714604ca49325087817cafa63afc0f8`
- **Question:** Can closed-minute bar features improve a time-and-side baseline, especially for `target` vs `stop` among resolved paths?

---

## 1. Population and Audit Reconciliation

- **Source:** Earliest scheduled pre-09:20 ET scan (`hhmm < "0920"`) per session from `output/scan_*.csv` (`passes_all == True`), joined to `data/cache/bars/bars_YYYYMMDD.csv` for sessions `2026-07-22` through `2026-12-15` inclusive (matching `prob_model/audit_timing.py` and `scripts/live_replay.load_boards`).
- **No exclusions by:** share size, catalyst grade, or discretionary trade acceptance.
- **Reconciliation baseline:** `audit_timing.py` counts 72 boards, 886 candidate-days, 1 `no bars or ATR`, 2 `invalid OR`, 0 `flat OR`, 47 `no observed touch`, and 836 `observed first touch`.
- **Bar convention (verified):** Timestamp `s` on cached 1-minute bars is the bar start time (`09:30`..`15:59`), representing `[s, s + 1m)`. A bar completes at `t = s + 1m`.
- **Valid OR requirement:** Exactly 5 distinct bars with start timestamps in `[09:30, 09:35)`, no duplicate timestamps, all `volume > 0`, `scan atr > 0`, and `H = max(high) > L = min(low)`.

## 2. Primary Proxy: Closed-Minute Breakout Entry

- **Decision bar `s`:** Scan post-OR minutes `09:35, 09:36, ..., 10:28` in chronological order. Take the first completed bar whose `close >= H` or `close <= L`.
  - Bar end (decision time) is `t = s + 1m`. Require `t < 10:30` (`s <= 10:28`) so that at least one subsequent minute (`10:29`) exists in `[t, 10:30)`.
  - If any minute in `[09:35, s)` is missing before a close-outside bar is found, mark `missing_before_decision` and exclude (reported in attrition).
  - If the first close-outside bar is `10:29` (`t = 10:30`), exclude as `at_or_after_cutoff` (reported in attrition).
  - One row per ticker-day.
- **Direction and reference price:** `d = +1` if `close >= H`, `d = -1` if `close <= L`. Reference price `E = close(s)`.
- **Prior touch tracking (descriptive only, no inferred intraminute excursion counts):** Record whether any bar in `[09:35, s)` touched `high >= H` or `low <= L` and closed strictly inside `(L, H)` (same edge, opposite edge, or either).
- **Sensitivity subset (`excl_0935`):** Exclude rows whose decision bar is `s = 09:35` (`t = 09:36`), evaluating only `s >= 09:36` (`t >= 09:37`).

## 3. Primary Proxy Outcomes (Price-Touch Classes)

- **Exact decimal arithmetic for barrier tests:** `R = Decimal("0.15") * Decimal(str(atr))`, `Target = E + d * Decimal("1.5") * R`, `Stop = E - d * R`.
- **Classes:** `0 = target`, `1 = stop`, `2 = unresolved`.
- **Observation window:** Minute-by-minute bars with start `u` from `t` through `10:29` (`t <= u < 10:30`), with no execution costs or slippage.
- **Ordering and missingness rules:**
  1. Walk `u = t, t + 1m, ..., 10:29` chronologically.
  2. If minute `u` is missing before either barrier is hit, stop and assign `unknown` (`missing_before_resolution`, excluded from evaluation and reported in attrition).
  3. On each present bar `u`, honor gaps at `open` before checking extremes:
     - For `d = +1`: `gap_stop = (open <= Stop)`, `gap_target = (open >= Target)`.
     - For `d = -1`: `gap_stop = (open >= Stop)`, `gap_target = (open <= Target)`.
     - If `gap_stop` -> `stop`; else if `gap_target` -> `target`.
  4. Otherwise check bar extremes (`hit_stop`, `hit_target`):
     - If `hit_stop` only -> `stop`; if `hit_target` only -> `target`.
     - If both `hit_stop` and `hit_target` (**dual hit**): score twice, once under **`both_stop`** (`stop`) and once under **`both_target`** (`target`).
  5. After the first resolved hit, any later missing bars cannot change the class.
  6. If all minutes `[t, 10:30)` are present and neither barrier is hit -> `unresolved`.

## 4. Legacy First-Touch Diagnostic (Stage 5 Z3)

Kept strictly separate from primary close-entry results; scenarios are sensitivity checks, not statistical bounds on model gain.

- **Trigger bar `b`:** First bar starting at `s_touch` in `[09:35, 10:30)` with `high >= H` or `low <= L` (excluding any candidate with a missing minute in `[09:35, s_touch)` before first touch).
- **Exclude unknown direction:** If `high >= H` and `low <= L` in `b`, exclude and count in attrition (`touches_both_edges`).
- **Direction & gap-aware edge reference:** `d = +1` if `high >= H`, `-1` if `low <= L`; `E = max(H, b.open)` if `d == +1` else `min(L, b.open)`.
- **Decision time & feature freeze:** `t_feat = s_touch` (features frozen strictly before trigger minute `s_touch`, using completed bars through `m = s_touch - 1m`).
- **Trigger-bar resolution respecting forced ordering:**
  - **Entry at open** (`b.open >= H` for long, `b.open <= L` for short): no before-entry phase exists inside `b`. Check extremes of `b` against `Stop` and `Target`: single hit is forced; dual hit (`hit_stop` and `hit_target`) resolves to `stop` under `stop_first` and `target` under `target_first`.
  - **Entry inside bar** (`b.open < H` for long, `b.open > L` for short): `Target` is strictly past `E` so `hit_target` can only happen after entry. A same-minute `hit_stop` could occur before or after entry:
    - **`adverse_before`:** A `hit_stop` in `b` is placed before entry (so `hit_stop` alone does not close the trade in `b`, continuing to `u > s_touch`; `hit_stop & hit_target` hits `Stop` before entry and `Target` after entry -> `target`).
    - **`adverse_after`:** A `hit_stop` in `b` occurs after entry (`hit_stop` alone -> `stop`; `hit_stop & hit_target` -> `stop` under `stop_first`, `target` under `target_first`).
  - If unresolved in `b`, scan `u = s_touch + 1m, ..., 10:29` using the same gap-first, dual-hit (`stop_first` / `target_first`), and missing-path-unknown rules as §3.

## 5. Features and Completeness Masking

Let `m` be the last completed minute strictly before the decision (`m = s` for close-entry at `t = s + 1m`; `m = s_touch - 1m` for legacy first-touch at `s_touch`).

1. `seconds_left`: `(10:30 - t).total_seconds()` (`t = s + 1m` for close-entry; `t = s_touch` for legacy first-touch).
2. `side`: `float(d)` (`+1.0` or `-1.0`).
3. `or_atr`: `(H - L) / A`.
4. `vwap_distance`: `d * (E - W) / A`, where `W = sum(tp * volume) / sum(volume)` with `tp = (high + low + close) / 3` over all RTH bars `09:30..m`. **Incomplete** if any minute in `[09:30, m]` is missing or cumulative volume `<= 0`.
5. `range3_r`: `(max(high[m-2..m]) - min(low[m-2..m])) / R`. **Incomplete** if any of clock minutes `m-2, m-1, m` is missing.
6. `move3_r`: `d * (close[m] - open[m-2]) / R`. **Incomplete** if any of clock minutes `m-2, m-1, m` is missing.
7. `vol_proxy`: `log1p(vol[m]) - mean(log1p(vol[m-3]), log1p(vol[m-2]), log1p(vol[m-1]))`. **Incomplete** if any of clock minutes `m-3, m-2, m-1, m` is missing or has negative volume.

- **Completeness policy:** Any row with any incomplete or non-finite feature is explicitly masked out (`complete_features == False`), counted in attrition, and all four models are fit and compared on the **identical** set of complete rows.

## 6. Walk-Forward Splits, Models, and Evaluation

- **Splits across the 72 sessions (indices `0..71` chronologically):**
  - Fold 1: fit `0..30` (31 sessions), buffer `31` (1 session), eval `32..41` (10 sessions).
  - Fold 2: fit `0..40` (41 sessions), buffer `41` (1 session), eval `42..51` (10 sessions).
  - Fold 3: fit `0..50` (51 sessions), buffer `51` (1 session), eval `52..61` (10 sessions).
  - Fold 4: fit `0..60` (61 sessions), buffer `61` (1 session), eval `62..71` (10 sessions).
  - Pooled evaluation spans the 40 evaluated sessions (`32..71`). Equal event weights; separate session-equal sensitivity.
- **Models (fit strictly on each fold's fit sessions, refit per scenario):**
  1. `prior`: `(N_k + 1) / (N + 3)` for `k in {0, 1, 2}`.
  2. `time_side`: `(N_{b,d,k} + 1) / (N_{b,d} + 3)` over decision-time buckets `[09:35,09:40)`, `[09:40,10:00)`, `[10:00,10:30)` crossed with `side` `d in {+1, -1}`; falls back to `prior` if `N_{b,d} == 0`.
  3. `logreg_ts`: L2 multinomial logistic regression (`C = 1`, unpenalized intercept, standardized on fit set with `ddof=0`) using `[seconds_left, side]`.
  4. `logreg_full`: Same L2 multinomial logistic regression (`C = 1`, standardized on fit set) using all 7 features `[seconds_left, side, or_atr, vwap_distance, range3_r, move3_r, vol_proxy]`.
- **Solver:** Exact convex L2 multinomial logistic loss minimized via damped Newton-Raphson in NumPy (`grad_inf_tol = 1e-12`), minimizing `(1/(2C)) ||W||_F^2 + sum_i (-log p_{i, y_i})` with zero-sum intercept constraint `sum_k b_k = 0`.
- **Metrics:**
  - Multiclass NLL (`-log p_true`, nats, clipped at `1e-15`).
  - Unscaled 3-class Brier (`sum_k (p_k - y_k)^2`).
  - Binary NLL on resolved rows (`y in {0, 1}`) using `q = p_target / (p_target + p_stop)`.
  - Paired differences `candidate - time_side` per fold and pooled, session-equal sensitivity, and 2,000-replicate paired session bootstrap 95% percentile intervals (`seed = 42`).
  - Slice checks: long vs short, decision-time buckets, expiry (`unresolved` vs resolved) vs target/stop discrimination, `excl_0935` sensitivity.
