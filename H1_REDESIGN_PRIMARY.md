# H1 · Redesign the synthetic breakout replay

**Astra · Primary implementer · High effort · Start now, offline.** Work from `orbScanner/prob_model`. Return `priority11/h1/REPORT_H1.md` to the director. H2 is accepted. This work is independent of Monday’s observation.

## Question to answer

Can the existing eight-feature CatBoost pipeline learn a non-mechanical directional signal, avoid claiming one under a null, and detect poor predictions on later breakouts even when pooled results look good? Kyle may skip the first breakout and press on the second. **First press and first breakout are different events.**

Read the [H1 finding](reviews/12/REPORT.md), [director decision](DIRECTOR_12_15.md), [H2 acceptance](priority11/labels/DIRECTOR_H2.md), [coverage interface](priority11/labels/REPORT_H2.md), [contract](CONTRACT.md), [11C replay](priority11/integration/replay.py), [model settings](priority11/model/settings.py) and [draft P10 sections 4–7](priority10/PREREGISTRATION.md).

In 11C a scheduled return to the midpoint four seconds after the first press forced 2,959 of 3,638 evaluation first presses to stop. On second presses satisfying the same geometry rule, predicted stop probability averaged about 72% versus 42% observed. H2 also showed the short replay had no defensible unresolved labels. Preserve both H2 fixtures as regression tests.

## Scope and deliverables

- Own a new `priority11/h1/` package with a reproducible generator, runner, subgroup analysis, tests, scenario manifest and report. Reuse the existing engine, H2 labeler and model pipeline. Keep any glue local. Leave existing fixtures, reviewer probes, observer, model controls, eligibility rules and labeler unchanged. Report a blocking interface defect with a minimal reproduction if found.
- Use generated data exclusively and the disposable environment described in [H2 verification](priority11/labels/REPORT_H2.md). No market data, credentials, provider requests, sealed results, live actions or new dependencies in the scanner environment. Keep generated rows, models and environments out of Git.
- Before viewing evaluation results, record the generator version, parameters, independent random seeds, scenario definitions, sampling policy, sample sizes, expected effects, support requirements and decision rules in `MANIFEST.md`. Save its digest with the results. Use separate development seeds for debugging. Preserve failed runs and version any redesign. No seed shopping or tuning against evaluation outcomes.

## Build one coherent morning per security

1. Generate a scheduled exchange-time path from 09:30 through the exclusive 10:30 ET cutoff. Use positive prices, stochastic increments scaled to scan ATR14, variable volatility, volume and plausible delays. Derive completed OHLCV bars and VWAP inputs from the same events. Provide dated prior-session volume baselines. Explain simplifications and clock resolution. Keep runtime practical by processing one session at a time.
2. Let transitions generate inside returns, opposite breaks and repeated excursions. Never force a midpoint print, schedule the next breakout, require a second press, reset prices after a key or discard a path because no return occurred. Include no-break and single-break days. Use separate randomness for prices and press decisions. Test that adding, skipping or delaying a press leaves the tape identical.
3. Feed events in receipt order to the existing engine. Simulate causal decisions from 09:35 onwards, including delayed presses, skipped first breaks, repeat presses during one excursion and a first press on a later excursion. Freeze the received entry, side and features at each press. Suppress stale or invalid requests. Record attempts, suppressions and reasons. No hard RVOL threshold.
4. Record observable excursion number, press ordinal and repeat status separately for diagnostics. Follow the contract for inside rearming, direct flips and ambiguous history. Keep unknown history distinct. Use simulator truth only to audit observability. Never add these fields, scenario IDs, future state, coverage or label metadata to the model inputs.
5. Use independent H2 acquisition schedules and source pins. Verify through the entire decisive timestamp or through cutoff for unresolved. Preserve exact R = 0.15 × ATR14, target = 1.5R, stop = 1R and the open time boundaries. A pre-press touch cannot resolve a new bracket. Exercise genuine simulated silence, truncation, gaps and tied prints separately. Unknowns stay out of every fit and score. Never invent coverage from the last trade.

## Required scenarios

| Scenario | Construction and expected readout |
|---|---|
| Directional null | Design post-break dynamics so extra features carry no directional information beyond the declared baseline among resolved cases. Account for unequal barriers, censoring and press selection. Check the premise analytically or with independent simulation. Expiry improvement alone must never count as directional success. |
| Learnable signal | Let an observable causal feature such as completed-minute RVOL change influence the distribution of subsequent ATR-scaled moves. Keep both outcomes possible. Never sample labels directly or prescribe a barrier hit. Test recovery versus time and side on unseen sessions. |
| Later-break harm | Weaken or reverse the signal on later excursions while first breaks dominate the mixture. Keep excursion identity outside the model. Compare pooled and separate results, including first presses on later breaks. A favorable pooled result must never override demonstrated later-break harm. |

Use fixed independent replications and publish each result. For stochastic tests report inconclusive outcomes honestly. Separately construct deterministic metric-level tests where pooled loss improves while later breaks are harmed, where support is inadequate, and where only expiry improves. These must trigger the appropriate guard even if the simulated fit misses its intended effect. Keep these constructed predictions out of training and empirical results.

## Evaluation and acceptance

- Preserve whole-session chronological splits, embargoes, label availability checks, equal ticker-day weights, exact retry handling, matched comparator IDs, independent temperature fitting and T = 1 fallback. Run the existing time/side baseline and CatBoost with the declared selection protocol. Freeze before final evaluation. Use the same locked model for all slices. No subgroup refits.
- Report target, stop, unresolved and unknown counts by reason, press ordinal and observable excursion. Cross-tabulate skipped-first and repeated presses. Show independent session and ticker-day support. Recompute weights on each resolved comparison. Report raw and locked three-class log loss, Brier, expiry loss, resolved target-versus-stop loss and predicted versus observed class probabilities. Define deltas as model minus baseline. Include paired session-block uncertainty and support checks using the draft P10 rules. Mark unsupported slices inconclusive. Identify any P10 components not implemented. This is a software experiment, no formal power or trading claim.
- Recheck the old rule `or_atr / 0.3 + extension_r >= 1`, the exact +4 s stop frequency, recross and waiting-time distributions, no-return fraction, expiry by time remaining, and sensitivity to ATR scale. Explain residual geometric predictability. Show that mutating future events cannot change frozen features and that a later outage cannot erase an already verified hit.
- Run the complete Priority 11 tests including H1, both existing integration fixtures, the example check and the three new scenarios. Preserve the expected short-replay rejection and successful scheduled fixture. Record commands from the scanner root, pins, seeds, wall time, test totals, manifest digest, aggregate results and limitations. Demonstrate deterministic replay of counts and labels on a repeated seed.
- End the report with a separate verdict for each scenario, any unresolved defect and the next recommended action. Stop for director review. A missing signal, insufficient later-break support or a failed guard is a finding to report. Do not relax thresholds to get a pass.
