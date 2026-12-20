# ORB probability model

**v0.3 · Phase 0 research · December 20, 2026**

[Project status and next steps](PROJECT_STATUS.md) · [Specification](SPEC.md) · [Observation and label contract](CONTRACT.md) · [Validation gates](VALIDATION.md)

This project studies a hotkey for discretionary opening-range breakout trades. At the instant of a press, the proposed model estimates three probabilities for a fresh entry on a US equity scanner candidate.

| Output, in order | Meaning before 10:30 ET |
|---|---|
| Target | Price touches +1.5R first |
| Stop | Price touches −1R first |
| Unresolved | Neither barrier is touched and observation is complete |

The five-minute opening range ends at 09:35 ET. A fresh trade at or above the high implies long, and one at or below the low implies short. Each eligible press starts its own bracket, even after a skipped breakout. One R is 15% of the scanner’s original ATR14 per share. Account size and position sizing stay outside the model.

**Current capability.** The offline pipeline fits and evaluates three-class CatBoost with temperature scaling on generated data. It compares each prediction with a time-and-side baseline. The first paired observation morning is pending. Fitting on market outcomes, genuine hotkey capture and live display remain on hold. The project submits no orders.

## What the evidence supports

- **Synthetic replay is reproducible.** [F2](priority11/l9/DIRECTOR_F2.md) checks the three RVOL features against observations available at each press. All 6,025 prediction pairs matched the original run. The deliberately adverse scenario still triggered the later-break harm veto. This tests the safeguards. It gives no estimate of trading performance.

- **Predictive value remains open.** In the [minute-close study](task3/REPORT.md), about 91% of the improvement over a time-and-side prior came from predicting expiry. Target-versus-stop discrimination remains unproven.
- **Keep recorded boards.** [Historical reconstruction](task4/P4_P5.md) provisionally recovered 711 of 886 known candidate-days. This cannot measure erroneous additions. The [ETF study](task4/p8/REPORT.md) used a different price source and remains a separate comparison.
- **Measure before scaling.** The [power study](priority10/REPORT.md) found that only the optimistic simulated press scenario met its proposed budget. Real press rates remain unknown. The [preregistration](priority10/PREREGISTRATION.md) is a draft.

## Repository guide

| Area | Start here |
|---|---|
| Decisions and review history | [Phase 0](PHASE_0.md) · [Stage 5 review](reviews/01/zoom_out_report.md) · [Earlier v0.2 proposal](OPUS_EGM_01.md) |
| Market data and permitted use | [Alpaca support record](ALPACA_CHECK.md#support-update) · [Sourcing](DATA_SOURCING.md) |
| Feed comparison | [December 21 dual-app observation](morning/2026-12-21/01_DUAL_APP_OBSERVATION.md) · [Operator checklist](priority15/OPERATOR.md) · [Aggregate analysis](priority15/REPORT.md) |
| Generated model and holdout | [Model](priority11/model/REPORT.md) · [Feature parity](priority11/model/REPORT_M6.md) · [L9](priority11/l9/REPORT_L9.md) · [RVOL verification](priority11/l9/REPORT_F2.md) |
| Review and next implementation | [Independent findings](reviews/post_l9_m6/REPORT.md) · [Director decisions](DIRECTOR_POST_L9_M6.md) · [Release controls](F3_F5_F4_RELEASE_PRIMARY.md) |
| Universe reconstruction | [72 boards](task4/BOARD_COVERAGE.md) · [Frozen prospective pilot](task4/p6/PLAN.md) · [Sampling limits](task4/P6_DIRECTOR_REVIEW.md) |
| Reference data | [Provider comparison](task4/p7/REPORT.md) · [ETF coverage](task4/p8/coverage.csv) |
| Local storage prototype | [Architecture](task4/p9/DESIGN.md) · [Schema](task4/p9/SCHEMA.md) · [Cost scenarios](task4/p9/COSTS.md) |
| Statistical planning | [Calculator](priority10/power.py) · [Synthetic scenarios](priority10/scenarios.csv) · [Decision rules](VALIDATION.md) |

## Run offline

The statistical tests run from this repository root with Python and NumPy. The recorded environment used Python 3.13.5 and NumPy 2.5.1. These tests need no broker account.

```sh
python3 -B -m unittest discover -s priority10 -v
```

To regenerate the 30 planning rows, run `python3 -B priority10/power.py`. This overwrites `priority10/scenarios.csv`. The simulation uses synthetic data only.

### Scanner integration

This is a separate Git repository. The integrated tools expect this checkout at `orbScanner/prob_model/`, with the [parent scanner](https://github.com/kylehoffman/orbScanner/tree/bd34a94cb298a49552a6635577e6e0808ba1571a)’s `src/orb_scanner`, configuration and Python environment available. Use the parent project's environment setup. Run these commands from **the parent orbScanner directory**. Separate test processes avoid collisions between similarly named modules.

```sh
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2 prob_model/priority15
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task3
for suite in task4/p6 task4/p9 priority10; do
  .venv/bin/python -B -m unittest discover -s "prob_model/$suite" || exit 1
done
```

For Priority 11 use a separate environment with the [locked model dependencies](priority11/model/requirements.txt), the scanner dependencies and pytest. See the [F2 environment and commands](priority11/l9/REPORT_F2.md#reproduction). Run the maintained tests separately from the historical probes under `reviews/`, which deliberately assert the original defects.

```sh
PYTHONPATH=src:. python -B -m pytest -q -p no:cacheprovider prob_model/priority11
PYTHONPATH=src:. python -B -m prob_model.priority11.l9.run
```

The following checks also require local fixtures. The scanner archives, SEC and Alpha Vantage caches, and sponsor downloads are outside a fresh checkout. Missing files mean the corresponding check is unavailable. Preserve the original vintages when reproducing a study.

```sh
.venv/bin/python -B -m unittest discover -s prob_model/task4
.venv/bin/python -B -m unittest discover -s prob_model/task4/p8
for manifest in PLAN SOURCES CODE; do
  shasum -a 256 -c "prob_model/task4/p6/$manifest.sha256" || exit 1
done
```

## Data handling

Keep credentials, local provider responses and prospective benchmark captures out of Git. Approved offline checks do not require live authentication. Use the separate [observation runbook](morning/2026-12-21/01_DUAL_APP_OBSERVATION.md) for a live session and the [Priority 6 resume instructions](task4/p6/REPORT.md) for benchmark capture. Preserve the sealed pilot, respect source-specific retention limits and keep results private.
