# Priority 10 · Director handoff · Statistical validation and sample size

**Start offline now.** Design the statistical decision rules for the ORB probability model before anyone examines new outcomes. Deliver a reproducible planning study and a preregistration draft that another agent can implement without choosing thresholds after seeing results. Identify any parameters that must wait for live observations. Do not fit a model or open a new evaluation sample.

## Read first

1. [Project status](PROJECT_STATUS.md), [Phase 0](PHASE_0.md) and [current specification](SPEC.md).
2. [Observation and label contract](CONTRACT.md) and [validation gates](VALIDATION.md). These govern over the original reviewer snapshot. Flag any proposed changes for the lead director.
3. [Task 3 frozen plan](task3/PLAN.md) and [results](task3/REPORT.md), [Task 2B review](task2/DIRECTOR_2B.md) and [first live morning handoff](TASK_2C_FIRST_MORNING.md).
4. [Acquisition design](task4/p9/DESIGN.md), [cost scenarios](task4/p9/COSTS.md) and [Alpaca scope update](ALPACA_CHECK.md#support-update).

The working directory is `/Users/kyle/Documents/trading/orbScanner/prob_model`. Write only under **`priority10/`** inside that directory. Create it if needed. Use the existing scanner environment at `../.venv/bin/python`. This is a separate Director assignment from the Priority 6 universe pilot and the acquisition planner.

## Decision to design

Kyle may request a probability triple while flat at any eligible hotkey press, including a later breakout. The opening range is 09:30–09:35 ET. An eligible press in [09:35, 10:30) at or beyond either edge starts a new hypothetical bracket at the observed reference trade E. R is 0.15 × original scan ATR14 per share. Target is +1.5R and stop is −1R relative to trade direction. Only subsequent eligible trades strictly before 10:30 can resolve it. Account size is irrelevant. Never convert unknown or ambiguous paths into expiry. Retain the contract’s class order of target, stop, unresolved.

The question is whether the probabilities distinguish **target versus stop** better than a time-and-direction logistic baseline while preserving credible three-class probabilities. Task 3 evaluated 482 minute-close proxies in 40 sessions, 428 resolved. About 91% of its overall log-loss gain came from expiry. Its results informed the design and cannot independently confirm it. Neither grid observations nor closed-minute proxies establish performance on genuine presses.

## Required work

### 1. Specify the estimands and cohort

- Separate Gate A feed feasibility, Gate B historical replay and Gate C prospective hidden predictions on genuine presses. Define the decision each can support. Use recorded boards and original ATR first. A reconstructed cohort requires separate validation.
- Define inclusion, deduplication, timing, repeat presses, unavailable reasons, missing labels and coverage denominators. Preserve declined trades. Specify how to handle zero-press days, sessions with no resolved labels and incomplete observation. Show sensitivity to missingness and admissible barrier order.
- Choose a primary weighting rule per gate. Compare event, ticker-day and session weighting. Account for overlapping paths, repeated tickers, multiple presses and dependence across sessions. Never treat grid seconds as independent trades. Restrict first-versus-later claims to identifiable cases.

### 2. Freeze comparisons and metrics

- For resolved events define q = p(target) / [p(target) + p(stop)]. Use paired binary log loss in natural-log units on identical event IDs. Set Δ = candidate loss minus baseline loss, so negative favors the candidate. Define numerical safeguards, weights, aggregation and uncertainty. Report the expiry and resolved components of multiclass log loss separately.
- Name one primary comparison and a fixed hierarchy for feature ablations, raw CatBoost, calibrated CatBoost, global and bucketed priors, time/side logistic and full L2 logistic. Specify multiplicity control or label exploratory work. Avoid selecting a winner on the confirmation set.
- Define secondary safeguards for three-class log loss, Brier score, reliability by class, coverage, feed lag and subgroup support. State which failures block progression. Resolve the difference between improving prediction and demonstrating trading profitability. Do not assign a zero payoff to expiry.

### 3. Specify time splits and calibration

- Give a deterministic session-index algorithm for expanding walk-forward development, selection, independent temperature fitting and untouched forward evaluation. Keep sessions intact, purge overlaps and place at least one full session between blocks. Include an illustrative split and show when history is insufficient. Do not promise calendar years before data availability is known.
- Keep CatBoost MultiClass unbalanced by class. Learn preprocessing, features, iterations and hyperparameters using development data only. Fit one T > 0 to frozen held-out logits by multiclass log-loss minimization. Specify how to decide between calibrated and raw output using development evidence, including a T = 1 fallback. Never refit the base model beneath a fitted temperature.
- Include leakage checks for delayed filings, revised bars, same-minute volume, actual observation times and overlapping future labels. Define versioning and the consequence of modifying the protocol after confirmation starts.

### 4. Quantify minimum useful improvement and sample size

- Recommend and justify a minimum useful resolved log-loss gain in nats per resolved event. Illustrate its magnitude with transparent probability examples. Separate an engineering recommendation from a user-approved utility threshold. Do not choose it to make the historical result pass.
- Specify the null, confidence level, power target, precision target, stopping rule, maximum feasible horizon and handling of repeated looks. At minimum require the preregistered practical gain and an upper paired confidence bound below zero on fresh data. Explain what would justify claiming the effect exceeds the practical threshold itself.
- Build a seeded offline calculator or simulation for paired, session-clustered loss differences. Account for unequal session sizes, serial dependence, nonresolution, missingness, sparse classes and repeated presses. Justify block length and provide sensitivity checks. Include null false-positive and plausible alternative scenarios, Monte Carlo uncertainty and explicit assumptions.
- Report low, central and high scenarios in **sessions, genuine presses, resolved events and calendar time**. Separately quantify calibration and subgroup support. Use published Task 3 aggregates only as planning context. Label synthetic assumptions. If rates are unavailable, specify a blinded pilot update using counts or nuisance estimates without inspecting comparative outcomes. No fixed 60-session shortcut.
- Explain what five paired mornings can settle and which quantities require a separate genuine-press pilot. If feasible sample sizes cannot establish the proposed gain, recommend hold or redesign.

### 5. Provide decision rules and reproducible artifacts

Deliver the following under `prob_model/priority10/`:

| File | Required content |
|---|---|
| `REPORT.md` | Director recommendation, key numerical scenarios, feasibility, risks, open decisions and next handoff |
| `PREREGISTRATION.md` | Executable analysis specification, split rules, pass/hold/redesign table for Gates A–C, pending inputs with owners and freeze procedure |
| `power.py` and `scenarios.csv` | Offline reproducible calculations with seed, units, assumptions, uncertainty and explicit scenario labels |
| `test_power.py` | Tests for sign, loss decomposition, weighting, zero denominators, clustered duplicates, split embargoes, deterministic simulation and decision boundaries |

Document exact commands from the scanner root and run them. Verify that duplicating identical within-session observations does not create fictitious independent sessions. Distinguish simulated evidence from observed data. State what remains provisional. Return absolute artifact paths, test results and the smallest next action.

## Boundaries

Use existing documentation, published aggregates and synthetic data only. Leave unseen labels, new boards, genuine presses, raw market history, broker credentials and Priority 6 targets untouched. No provider calls, subscriptions, external messages, VM access, scanner changes, training, live display or edits to central specifications. Do not launch other agents or resume Opus review. The lead director will reconcile the proposal after Gate A evidence arrives.
