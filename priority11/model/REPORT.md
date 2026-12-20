# Priority 11A · Synthetic CatBoost pipeline

**Follow-up.** The [11C director review](../integration/REPORT.md) records the integrated results and subsequent fixes. The original return follows.

**Ready for director integration review. Gate A and the hold on market fitting remain in place.** These runs check the software on two invented laws. In the expiry-only example, lower three-class loss accompanied slightly worse target-versus-stop loss. In the directional example, the resolved loss fell. Both retained the raw output under the same forward selection rule.

## Reproduce from the scanner root

Tested with CPython 3.13.5 on macOS 27.2.1 arm64, Apple M4, CatBoost 1.2.10, NumPy 2.5.5 and SciPy 1.18.1. [requirements.txt](requirements.txt) pins all 18 packages. Create a disposable environment outside the scanner. Only installation needs a package source. The verification run also succeeded with `uv pip install --offline` from the local cache.

```sh
work=$(mktemp -d /tmp/p11-astra.XXXXXXXX)
uv venv --python python3.13 "$work/env"
py="$work/env/bin/python"
uv pip install --python "$py" --only-binary :all: -r prob_model/priority11/model/requirements.txt
uv pip check --offline --python "$py"
```

Run offline in the same shell. The demo writes aggregate JSON to stdout and deletes temporary native models and manifests on exit. No downloads, accounts, scanner imports, live input, or persistent row files are needed.

```sh
"$py" -B -m unittest discover -s prob_model/priority11/model -t . -v
"$py" -B -m prob_model.priority11.model.demo
"$py" -B -m prob_model.priority11.model.demo --grid > "$work/grid.json"
```

All 19 tests passed. The default demo and tests use the single preassigned depth 4, 100-tree configuration. The integration run fits all four proposed settings per fold for each law. Repeating the grid in a freshly rebuilt environment reproduced the selected tree hashes, selection losses and final losses exactly. The fixed demo also matched the grid's chosen outputs here.

## Interface for review

- Pass `data.join(meta, requests, labels, available_ns=receipts)` the three-key batch header from [example.json](../example.json), separate lists of shared request and label objects, and a separate mapping from request ID to simulated label receipt time in UTC ns. The example test uses its expected label only as a fixture. No path is consumed. The function returns immutable rows sorted by decision time, then ID.
- Deduplicate transport retries upstream. Both sides require unique IDs, including across days. Conflicts, missing or extra IDs, bad headers, invalid decimals, time/side inconsistencies, nonfinite or out-of-domain features and malformed labels raise errors. A null outcome needs a reason. A known outcome needs a null reason. Only target and stop carry a hit strictly inside the future window.
- `Calendar(days, rows).block(span)` keeps all scheduled dates. Unknowns remain in the calendar and count by reason. Missing receipt times and labels unavailable before 16:00 ET on the last fictional day of a block are excluded. Omitting the entire receipt map permits checking a join only. No such known rows can enter a fit. A supplied map must cover exactly the joined IDs. The demo assumes receipt one second after cutoff.
- The scorer accepts only `score(meta, features)`. The eight fields and three classes match the shared fixture exactly. Success returns a fresh `probabilities` list, failure an `unavailable` reason alone. The call has no previous-result cache. A malformed artifact fails at load. The caller must retain the expected manifest SHA-256 independently. This detects accidental substitutions and provides no signing infrastructure.

## Fictional population and split

[synthetic.py](synthetic.py) uses NumPy PCG64 seed 11011, eight invented securities per active weekday, one to four sampled seconds per security, both sides and a 3% simulated gap probability. Every 23rd session is empty. Both scenarios share the same covariates, missingness and expiry draws. With seconds left s, log RVOL change c and signed VWAP distance v, the expiry logit is `1.2 − s/850 − 0.9c`. Conditional on resolution, target probability is 0.4 in the expiry law and `sigmoid(−0.4 + 4(v − 0.2) + 0.8c)` in the directional law. Known hits use a synthetic half-second delay. No prices were replayed.

Each law has 928 slots, 40 empty days, 17,577 requests and 528 unknown gap exclusions. There were no late receipts. The 480-slot evaluation block has 9,125 requests, 265 unknowns, 8,860 paired known IDs across 3,643 ticker-days and 5,538 resolved IDs across 3,064 ticker-days. Target / stop / unresolved counts are 2,159 / 3,379 / 3,322 for expiry and 2,384 / 3,154 / 3,322 for directional. Every known row received both outputs. No probability floors were hit.

The code imports [P10 splits and losses](../../priority10/power.py). Prefix-only sizing uses 4,096 circular ten-session block resamples, seed 1020261217 and tenth-percentile daily rates for total ticker-days, class ticker-days and class sessions. Both laws reserve 80 final temperature sessions. A zero lower rate disables scaling. Inadequate history stops the run. Intervals below are zero-based and half-open. Each gap between adjacent roles within a fold consumes a full session.

| Fold | Base | Inner T | Selection | Known rows in those roles |
|---|---|---|---|---|
| 1 | [0,120) | [121,161) | [162,202) | 2,193 / 753 / 730 |
| 2 | [0,202) | [203,243) | [244,284) | 3,714 / 719 / 749 |
| 3 | [0,284) | [285,325) | [326,366) | 5,223 / 740 / 723 |

The selected third-fold base stays frozen. Final T uses [367,447) with 1,432 known rows across 602 ticker-days. Evaluation uses [448,928). An access guard in the tests rejects any attempt to request that tail during development. Earlier selection blocks may enter later expanding fits. Each role logs its ordered ID digest, exclusions and support.

## Fits and scaling

[Task 3](../../task3/models.py) already uses summed NLL plus ½‖W‖² at C=1, a zero-sum unpenalized intercept and population standardization. Its moments, likelihood, gradient and curvature are event-weighted, and it can return a last iterate after exhausting iterations. [maths.py](maths.py) fits a separate two-input multinomial Newton model. It applies inverse known-row multiplicity per dated security throughout, learns weighted moments on the fit prefix, zeros constant columns, uses orthonormal class contrasts and requires projected gradient ≤1e−7. The final maxima were 1.93e−8 and 4.03e−8.

[settings.py](settings.py) fixes CPU MultiClass, one thread, chronological order with `has_time=True`, seed 1020261217, learning rate 0.05, leaf L2 3, no bootstrap, no class weights, no early stopping or best-model truncation and no CatBoost output directory. [defaults.json](defaults.json) records the expanded CatBoost parameters from a structural fixture before scenario fitting. Each fit and reload verifies these with depth, iterations and max_leaves = 2^depth substituted. The grid is ranked by pooled raw resolved loss, then three-class loss, then depth and iterations, with 1e−10 loss ties.

| Depth × trees | Expiry resolved | Expiry three-class | Directional resolved | Directional three-class |
|---|---:|---:|---:|---:|
| 4 × 100 | 0.688289 | 0.969394 | 0.615173 | 0.925076 |
| 4 × 300 | 0.701881 | 0.980639 | 0.627087 | 0.934600 |
| 6 × 100 | 0.692842 | 0.972950 | 0.618873 | 0.930272 |
| 6 × 300 | 0.711630 | 0.991229 | 0.638277 | 0.946116 |

Each fit needs ≥30 distinct ticker-days per class. Each selection block needs ≥10 per class, counted conservatively as ticker-days. Inner T requires 150 known ticker-days and 10 per class. Final T requires 300 known ticker-days and 30 per class across at least 10 sessions per class. Weighted log-sum-exp derivative bisection on inverse T in [0.1,10] stops at width ≤1e−10. Flat, boundary or unsupported fits give a reason and raw fallback. Nonfinite inputs fail. A missing scaled diagnostic is reported as null.

Scaling must win on three-class NLL in at least two folds, improve pooled NLL by ≥0.001, avoid any pooled resolved or Brier increase, and limit each absolute mean residual increase to 0.005. Scaled minus raw fold NLLs were +0.001353, +0.004258, −0.000100 for expiry and +0.000886, +0.009082, +0.003775 for directional. Neither qualified. The separately fitted final T values 0.920525 and 0.927862 remain diagnostics. **Both locked T values are 1.**

## Held-out software checks

Losses are in nats except unscaled three-class Brier. Δ is locked CatBoost minus time/side logistic on identical ordered IDs. The JSON includes paired 10/20/40-session block half-widths through P10 with empty slots retained. These descriptive runs establish no validation decision.

| Law and output | Three-class NLL | Brier | Expiry NLL | Resolved NLL |
|---|---:|---:|---:|---:|
| Expiry · baseline | 0.980453 | 0.587616 | 0.564129 | 0.669514 |
| Expiry · raw and locked | 0.946475 | 0.566167 | 0.529330 | 0.670796 |
| Expiry · scaled diagnostic | 0.945595 | 0.565740 | 0.528421 | 0.670823 |
| Expiry · Δ | −0.033978 | −0.021449 | −0.034799 | +0.001282 |
| Directional · baseline | 0.989860 | 0.593507 | 0.564128 | 0.683399 |
| Directional · raw and locked | 0.884442 | 0.525578 | 0.528900 | 0.572853 |
| Directional · scaled diagnostic | 0.882204 | 0.524581 | 0.527899 | 0.570984 |
| Directional · Δ | −0.105418 | −0.067929 | −0.035228 | −0.110546 |

The resolved column recomputes equal ticker-day weights after excluding expiry. The decomposition inherits all-known weights. For the expiry-law locked output, 0.529330445 + 0.621557325 × 0.671127410 ≈ 0.946474603. Every summary checks this identity to 1e−12 before rounding. The two resolved means differ because a ticker-day's expiry share changes its inherited weight.

## Artifact and latency

Calibration uses frozen native bytes. Each fit checks native predictions before and after serialization. Export binds the schema, ordered fields, class order, setting, version, fit and calibration ID hashes, CBM digest and T in a hashed manifest. Tests exercise a non-unit T, changed bytes, mismatched T, class and schema failures, bad inputs and prediction failures. Native files include a timestamp and GUID. For repeatability the tree hash covers sorted JSON model structure excluding model_info.

| Law | Predictive SHA-256 |
|---|---|
| Expiry | `3475fd93f368a92d9165155fb263202b78c1aa8ade4636974dfcf1672fc48195` |
| Directional | `3253fc83689185ffd2e32afa38459eeba28b5233bc8ed81e2f8e1638c8070d7f` |

On the M4, the repeat grid measured one fresh scorer load per scenario followed by 20 warm-ups and 1,000 timed single-row calls each. Times in ms use `perf_counter_ns`. Warm calls include validation, native prediction and normalization. The first load includes file reads, digest and parameter checks, and deserialization in an already running interpreter with potentially cached files. All timed triples matched batch predictions within 1e−12.

| Law | Cold scorer load | Warm p50 | Warm p95 |
|---|---:|---:|---:|
| Expiry | 0.4024 | 0.0438 | 0.0472 |
| Directional | 0.4615 | 0.0430 | 0.0481 |

Process startup, feed handling, keyboard, feature generation, and display are excluded. These timings give no end-to-end guarantee.

## Scope and deviations

Fictional full weekdays ignore holidays and half days. Generated covariates bypass historical warmup and observer reconstruction. Repeated labels are independent draws conditional on features and need not describe one coherent shared trade path. The experiment uses the P11 eight-field order, a sampled set of requests and a fixed 480-slot test tail. It omits live coverage, formal sizing and blinding, full L2, priors, ablations, alternate weightings, missing-path sensitivities and the complete P10 inference and gate checks. No production artifact, endpoint, display or listener is provided. Independent path-label integration, timing policy and any further authorization remain with the director.
