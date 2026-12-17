# Task 3 · Closed-Minute Bar Proxy Signal Test

**2026-12-16 · Hold further bar-proxy investment.** Closed-minute bar features (`or_atr`, `vwap_distance`, trailing 3-bar `range3_r` and `move3_r`, and the 4-bar `vol_proxy`) significantly reduce overall multiclass NLL across all 4 walk-forward folds (`-0.0412` nats vs `time_side`, 95% session bootstrap `[-0.0688, -0.0146]`). However, exact chain-rule decomposition shows **91% of that gain comes from expiry (`resolved` vs `unresolved`: `-0.0375` nats)**, while **resolved `target`-vs-`stop` binary NLL shows no material improvement** (`-0.0042` `[-0.0171, +0.0087]` vs `time_side`; `+0.0003` `[-0.0081, +0.0085]` vs `logreg_ts`). Because the investment question is whether features distinguish `target` from `stop` better than time and direction alone, closed-minute bar proxies alone do not justify scaling up bar-based modeling. This test cannot rule out tick-level or live microstructure signal.

---

## 1. Frozen Plan, Versions, and Environment

- **Frozen plan:** [PLAN.md](file:///Users/kyle/Documents/trading/orbScanner/prob_model/task3/PLAN.md) (frozen before inspecting outcomes)
- **Scanner commit:** `5299fca5dbc601a0908ce9e320df1d3e2d8c8d76`
- **Config (`config/default.yaml`) SHA-256:** `e10bb08a974133426a0fce500118e0117714604ca49325087817cafa63afc0f8`
- **Dependencies (existing scanner `.venv`, unmodified):** Python `3.13.5`, `numpy 2.5.1`, `pandas 3.0.5`, `pytest 9.1.1`, `orb-scanner 0.1.0` (exact convex L2 multinomial logistic regression solved via damped Newton-Raphson in [models.py](file:///Users/kyle/Documents/trading/orbScanner/prob_model/task3/models.py) with `||grad||_inf <= 1.82e-10` across all fits, zero scanner environment changes).
- **Generated data isolation:** Row-level CSVs and fold predictions are written to `prob_model/task3/data/`, which is git-ignored via root `.gitignore` (`data/`).

### Reproduction commands (from `orbScanner` root)

```sh
.venv/bin/python -B prob_model/audit_timing.py
.venv/bin/pytest -v prob_model/task3/test_task3.py
.venv/bin/python -B prob_model/task3/run_task3.py
```

---

## 2. Population Reconciliation and Attrition

Reconciled against [audit_timing.py](file:///Users/kyle/Documents/trading/orbScanner/prob_model/audit_timing.py) on earliest pre-`09:20` ET `passes_all` boards from `2026-07-22` through `2026-12-15` (no share-size, grade, or trade-acceptance filters):

| Stage | Count | Notes / Exclusions |
|---|---:|---|
| Archived pre-09:20 boards | 72 | `2026-07-22` through `2026-12-15` |
| Candidate-days (`passes_all == True`) | 886 | Unfiltered board members |
| Excluded: no bars or ATR <= 0 | -1 | `2026-09-22 PSKY` (no bars) |
| Excluded: invalid OR (`[09:30, 09:35)`) | -2 | `2026-10-01 GFI` (4 OR bars), `2026-12-01 RBRK` (1 OR bar) |
| Excluded: flat OR (`H <= L`) | 0 | — |
| **Valid-OR candidate-days** | **883** | Common starting denominator |
| Legacy audit: no observed touch in `[09:35, 10:30)` | -47 | `883 - 47 = 836` observed first touches (exact audit match) |
| Primary proxy: no close outside `[L, H]` before `10:29` | -74 | Includes 27 intraminute touches that closed inside `(L, H)` |
| Primary proxy: missing bar before decision / at `>= 10:29` | 0 / 0 | — |
| **Primary close-entry breakout rows (`t < 10:30`)** | **809** | 196 on `09:35` bar (`t=09:36`), 613 on `09:36..10:28` |
| Excluded: incomplete causal features | 0 | Strict `[09:30, m]` and `m-3..m` completeness mask |
| Excluded: missing path before resolution | -1 | `2026-09-24 P` (`09:35` breakout, `09:36..09:39` bars missing) |
| **Evaluable primary close-entry rows** | **808** | 612 excluding `09:35` bar; 482 in 40 evaluated sessions |

Descriptive touch-and-reverse tracking on the 808 evaluable close-entry rows (no intraminute excursion counts inferred):
- Earlier bar(s) in `[09:35, s)` touched an edge and closed strictly inside `(L, H)`: **342 / 808 (42.3%)** (`308` touched the eventual breakout edge, `57` touched the opposite edge).
- Dual-hit bars where stop and target both lie inside one post-entry minute (`y_both_stop != y_both_target`): **2 / 808** (`2026-10-05 XP` in Fold 1 eval; `2026-10-28 GEHC` in Fold 2 eval / Fold 4 fit).
- Missing-minute diagnostics: 5 of 883 valid-OR candidate-days had missing bars in `[09:35, 10:30)` (`SKM`, `FUTU`, `PSLV`, `HSBC` resolved prior to their missing bar; `2026-09-24 P` was masked `unknown`).

---

## 3. Primary Close-Entry Results (40 Walk-Forward Sessions, n = 482)

Expanding walk-forward evaluation across 4 consecutive 10-session blocks (sessions `32..41`, `42..51`, `52..61`, `62..71`), holding out 1 buffer session (`31`, `41`, `51`, `61`) before each block (`31/41/51/61` fit sessions; `323/408/522/701` fit rows). Evaluated class support (`[target, stop, unresolved]`): **145 / 283 / 54** (`both_stop`), **147 / 281 / 54** (`both_target`); **428 resolved rows** across all 40 sessions.

### 3.1 Pooled metrics and paired differences vs `time_side` (seed 42, 2,000 session bootstraps)

| Scenario & Model | Multiclass NLL (sess) | 3-Class Brier (sess) | Expiry Binary NLL | Resolved Binary NLL (sess) |
|---|---:|---:|---:|---:|
| **`close_both_stop` · `prior`** | 0.9280 (0.9890) | 0.5550 (0.5958) | 0.3576 | 0.6423 (0.6780) |
| **`close_both_stop` · `time_side`** | 0.8587 (0.8961) | 0.5232 (0.5554) | 0.2853 | 0.6458 (0.6821) |
| **`close_both_stop` · `logreg_ts`** | 0.8636 (0.8990) | 0.5259 (0.5553) | 0.2942 | **0.6412** (0.6768) |
| **`close_both_stop` · `logreg_full`** | **0.8175** (**0.8526**) | **0.5112** (**0.5374**) | **0.2478** | 0.6415 (0.6769) |
| *Diff `logreg_full − time_side` (event)* | **−0.0412** `[−0.0688, −0.0146]` | −0.0121 `[−0.0272, +0.0027]` | **−0.0375** `[−0.0633, −0.0140]` | −0.0042 `[−0.0171, +0.0087]` |
| *Diff `logreg_full − time_side` (sess-eq)* | **−0.0435** `[−0.0849, −0.0014]` | −0.0181 `[−0.0465, +0.0057]` | **−0.0397** `[−0.0737, −0.0035]` | −0.0052 `[−0.0274, +0.0169]` |
| *Diff `logreg_full − logreg_ts` (event)* | **−0.0461** `[−0.0775, −0.0173]` | **−0.0148** `[−0.0280, −0.0014]` | **−0.0464** `[−0.0761, −0.0192]` | +0.0003 `[−0.0081, +0.0085]` |
| **`close_both_target` · `time_side`** | 0.8611 (0.8992) | 0.5255 (0.5583) | 0.2853 | 0.6485 (0.6851) |
| **`close_both_target` · `logreg_full`** | **0.8201** (**0.8550**) | **0.5139** (**0.5397**) | **0.2478** | 0.6446 (0.6793) |
| *Diff `logreg_full − time_side` (event)* | **−0.0409** `[−0.0672, −0.0154]` | −0.0116 `[−0.0260, +0.0021]` | **−0.0375** `[−0.0634, −0.0140]` | −0.0039 `[−0.0162, +0.0086]` |

Exact NLL identity: $\text{Multiclass NLL} = \text{Expiry Binary NLL} + P(\text{resolved}) \times \text{Resolved Binary NLL}$. Here $P(\text{resolved}) = 428 / 482 = 0.888$, so `0.2478 + 0.888 × 0.6415 = 0.8175`. Almost all of `logreg_full`'s `-0.0412` gain over `time_side` is in expiry (`-0.0375`), while `resolved_nll` (`0.6415`) is indistinguishable from `logreg_ts` (`0.6412`), `prior` (`0.6423`), and `time_side` (`0.6458`).

### 3.2 Per-fold breakdown (`close_both_stop`)

| Fold | Eval n (res) | Counts `[T, S, U]` | `time_side` NLL | `logreg_full` NLL | Δ NLL | `time_side` Res NLL | `logreg_full` Res NLL | Δ Res NLL |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 93 (83) | `[29, 54, 10]` | 0.9385 | 0.8743 | −0.0641 | 0.6591 | 0.6559 | −0.0031 |
| 2 | 115 (106) | `[41, 65, 9]` | 0.8444 | 0.8343 | −0.0101 | 0.6712 | 0.6683 | −0.0029 |
| 3 | 186 (169) | `[51, 118, 17]` | 0.7924 | 0.7564 | −0.0360 | 0.6244 | 0.6194 | −0.0050 |
| 4 | 88 (70) | `[24, 46, 18]` | 0.9331 | 0.8643 | −0.0687 | 0.6431 | 0.6375 | −0.0056 |

### 3.3 Sensitivity excluding `09:35` decision bar and slices

Refitting separately on `s >= 09:36` (`close_excl0935_both_stop`, `n = 362`, `n_res = 313`, counts `[120, 193, 49]`):
- `prior`: `0.9808` NLL / `0.6668` resolved NLL; `time_side`: `0.9057` / `0.6761`; `logreg_ts`: `0.9107` / `0.6687`; `logreg_full`: `0.8647` / `0.6733`.
- Paired diff `logreg_full − time_side`: multiclass NLL **`−0.0410`** `[-0.0730, -0.0074]` (session-equal `−0.0410` `[-0.0871, +0.0060]`); expiry NLL **`−0.0386`** `[-0.0664, -0.0101]`; resolved NLL **`−0.0028`** `[-0.0191, +0.0128]` (vs `logreg_ts`: `+0.0045` `[-0.0077, +0.0176]`). Same conclusion under `close_excl0935_both_target` (`Δ NLL = −0.0377`, `Δ resolved NLL = +0.0010`).

Subgroup slices on the full-sample `close_both_stop` evaluation:

| Slice | n (n_res) | Counts `[T, S, U]` | `time_side` NLL | `logreg_full` NLL | `time_side` Res NLL | `logreg_full` Res NLL |
|---|---:|---:|---:|---:|---:|---:|
| Long (`d = +1`) | 246 (223) | `[86, 137, 23]` | 0.8765 | 0.8132 | 0.6650 | 0.6629 |
| Short (`d = -1`) | 236 (205) | `[59, 146, 31]` | 0.8401 | 0.8219 | 0.6248 | 0.6183 |
| `[09:35, 09:40)` | 251 (239) | `[67, 172, 12]` | 0.7883 | 0.7487 | 0.6139 | 0.6127 |
| `[09:40, 10:00)` | 183 (168) | `[72, 96, 15]` | 0.9183 | 0.8848 | 0.6940 | 0.6912 |
| `[10:00, 10:30)` | 48 (21) | `[6, 15, 27]` | 0.9996 | 0.9202 | 0.6224 | 0.5728 |

Fold 4 standardized weights explain the mechanism: `range3_r` (`+0.408` target, `+0.462` stop, `−0.869` unresolved), `seconds_left` (`+0.264`, `+0.344`, `−0.609`), and `vwap_distance` (`+0.141`, `+0.444`, `−0.586`) strongly separate fast-resolving bars from expiring bars (`unresolved`), while putting nearly parallel weight on `target` and `stop`. Only `or_atr` separates `target` (`+0.119`) from `stop` (`−0.263`), which does not translate into out-of-sample `resolved_nll` gain.

---

## 4. Legacy First-Touch Diagnostic (Stage 5 Z3, Separate)

Of the `836` observed first-touches (`0` excluded for touching both edges in the trigger bar, `0` incomplete features, `1` missing before resolution: `2026-09-24 P`, `40` entries at trigger-bar open), **835** are evaluable (**495** across the 40 evaluated sessions, **455** resolved). Between the two feasible trigger-bar adverse-touch conventions, **39** of 836 rows differ under `both_stop` and **36** differ under `both_target`.

| Scenario (`n_eval = 495`, `n_res = 455`) | Counts `[T, S, U]` | `time_side` NLL | `logreg_full` NLL | Δ NLL `[95% CI]` | `time_side` Res NLL | `logreg_full` Res NLL | Δ Res NLL `[95% CI]` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `adv_before · both_stop` | `[141, 314, 40]` | 0.8418 | 0.8001 | −0.0417 `[−0.0649, −0.0220]` | 0.6404 | 0.6416 | +0.0012 `[−0.0114, +0.0138]` |
| `adv_before · both_target` | `[143, 312, 40]` | 0.8450 | 0.8032 | −0.0419 `[−0.0656, −0.0219]` | 0.6440 | 0.6450 | +0.0010 `[−0.0117, +0.0139]` |
| `adv_after · both_stop` | `[121, 334, 40]` | 0.8041 | 0.7587 | −0.0454 `[−0.0738, −0.0201]` | 0.5994 | 0.5966 | −0.0029 `[−0.0166, +0.0150]` |
| `adv_after · both_target` | `[123, 332, 40]` | 0.8103 | 0.7652 | −0.0451 `[−0.0721, −0.0220]` | 0.6062 | 0.6037 | −0.0025 `[−0.0132, +0.0104]` |

Every sensitivity scenario reproduces the identical pattern: `logreg_full` improves expiry (`−0.0428` across all 4 scenarios) and shows **zero signal on resolved `target` vs `stop`** (`Δ Res NLL` from `−0.0029` to `+0.0012` event-weighted; `+0.0015` to `+0.0031` session-equal).

---

## 5. Offline Verification

[test_task3.py](file:///Users/kyle/Documents/trading/orbScanner/prob_model/task3/test_task3.py) passed **8 / 8** offline tests after the final edit (`0.37s`), covering:
1. Long/short directions, feature signs, and `R = 0.15 × atr`
2. Gap-at-open precedence and dual-hit (`both_stop` vs `both_target`) resolution
3. Legacy first-touch forced open ordering vs `adverse_before` / `adverse_after`
4. Missing data masking (`vwap_complete`, `vol_complete`, `missing_before_decision`, `missing_before_resolution`, and post-resolution missingness)
5. Strict `10:30` cutoff boundary (`s = 10:28` valid, `s = 10:29` excluded for close-entry, `10:30` bar ignored)
6. Adversarial future-bar mutation (features bit-identical, outcomes change)
7. Walk-forward session isolation, buffer exclusion, and fit-only standardization
8. Multinomial logistic finite-difference gradient check (`1e-7`), Newton convergence (`||grad||_inf < 1e-11`), and `time_side` global backoff

---

## 6. Limitations and Recommendation

### Limitations
- **Small sample size:** Only 72 sessions (`31–61` fit sessions, `40` eval sessions, `482` eval events, `428` resolved events), with `n = 48` (`21` resolved) in `[10:00, 10:30)`. Session-cluster CIs on `resolved_nll` span roughly `±0.013` nats (`±0.025` session-equal), which cannot rule out small directional effects (~0.005–0.010 nats).
- **Proxy scope:** Closed-minute bars exclude true 15-session clock-minute RVOL (`B5–B7`), quoted spread/R (`F1`), intrabar excursion counts (`Q1–Q4`), and sub-minute momentum (`V1`), and have already informed scanner design.

### Recommendation
**Do not invest further in closed-minute bar-proxy modeling for target-vs-stop prediction.** All observed improvement over `time_side` comes from predicting whether a trade hits *some* barrier before `10:30` (`expiry`), driven by time remaining and recent bar volatility (`range3_r`), rather than separating winners from losers (`resolved_nll` unchanged vs `prior` and `logreg_ts` across every close-entry and first-touch sensitivity). Per [Phase 0](file:///Users/kyle/Documents/trading/orbScanner/prob_model/PHASE_0.md), an expiry-only gain does not justify the hotkey without separate justification. Any remaining case for Phase 0 rests strictly on unobserved live/tick features (spread, live participation, excursion state) or Task 2 live-feed reproducibility, not closed-minute bars.
