# H1 v1 · Synthetic breakout replay

**Director review requested.** The eight-feature pipeline recovered the planted directional signal twice. Neither null replication showed a directional gain. Both reversal runs exposed material harm on later excursions despite favorable pooled losses. **All six runs remain on hold or vetoed under the registered screens.** The signal runs missed the precision requirement. This offline experiment makes no claim about market performance, power or trading. Gate A and Monday's observation are unchanged.

The key distinction is visible in seed 63001. On **second presses** the resolved loss change was −0.0619 ± 0.0382 nats. On **first presses on later breakouts** it was **+0.1578 ± 0.0266**. Counting keys alone would hide the problem.

[Pre-evaluation manifest](MANIFEST.md) · [Per-run counts, cross-tabs, scores and support](APPENDIX.md) · [Machine-readable aggregates](results/)

## Locked results

Each cell below is CatBoost minus time/side on identical known IDs. Negative favors CatBoost. The endpoint is conditional target versus stop log loss in nats, with equal weight per resolved ticker-day within each column. ± gives the conservative paired half-width H. An asterisk marks an inconclusive slice under the predeclared dependence check. The repeat contributes no extra observations.

| Scenario and seed | Pooled | First excursion | Later excursions | First key on later excursion |
|---|---|---|---|---|
| Null 41001 | +.0016 ± .0034 | +.0020 ± .0027 | −.0011 ± .0156 | −.0012 ± .0156 |
| Null 41002 | +.0042 ± .0034 | +.0046 ± .0038 | +.0015 ± .0136 | +.0016 ± .0137 |
| Signal 52001 | −.3250 ± .0252 | −.3186 ± .0260 | −.3411 ± .0598 | −.3371 ± .0595 |
| Signal 52002 | −.3155 ± .0281 | −.3114 ± .0314* | −.3343 ± .0508 | −.3211 ± .0636 |
| Harm 63001 | −.0868 ± .0248 | −.1257 ± .0270* | **+.1582 ± .0272** | **+.1578 ± .0266** |
| Harm 63002 | −.0855 ± .0166 | −.1185 ± .0199 | **+.1254 ± .0332** | **+.1263 ± .0422** |

The reversal also hurt three-class loss on later excursions by +.0930 ± .0210 and +.0779 ± .0198, while pooled three-class loss improved by −.0696 ± .0184 and −.0631 ± .0120. First excursions contributed 4,905/5,947 and 4,953/5,985 known keys. On later excursions the model assigned target probabilities .325 and .348 against weighted frequencies .437 and .456. It overpredicted expiry at .409 and .402 against .336 and .339. The first-key-on-later subgroup alone supplied 436 and 437 resolved ticker-days across 282 and 302 sessions. This is supported harm, independent of the inconclusive first-excursion slice in 63001.

### Pooled levels

Each row gives time/side, raw CatBoost and locked CatBoost in that order. Brier is the sum of three squared errors. The appendix gives levels and predicted versus observed T/S/U for every nonempty slice. Raw and locked paired component widths, mean residual intervals, floor checks, decomposition terms and fixed-bin reliability including conditional q are in each JSON. No probability floors were hit overall.

| Seed | Resolved | Three-class | Expiry | Brier |
|---|---|---|---|---|
| 41001 | .69418 / .69577 / .69577 | 1.04383 / 1.04618 / 1.04618 | .56268 / .56393 / .56393 | .62919 / .63134 / .63134 |
| 41002 | .69381 / .69799 / .69799 | 1.03964 / 1.04308 / 1.04308 | .56170 / .56227 / .56227 | .62662 / .62911 / .62911 |
| 52001 | .68592 / .36471 / .36094 | 1.02655 / .78750 / .78589 | .55732 / .53835 / .53934 | .61765 / .46660 / .46638 |
| 52002 | .68584 / .37032 / .37032 | 1.03953 / .79938 / .79938 | .56187 / .54090 / .54090 | .62699 / .47670 / .47670 |
| 63001 | .68161 / .59476 / .59479 | 1.01474 / .94523 / .94518 | .50536 / .50122 / .50116 | .61205 / .55869 / .55867 |
| 63002 | .68527 / .59978 / .59978 | 1.01397 / .95089 / .95089 | .50453 / .50542 / .50542 | .61235 / .56258 / .56258 |

### Accounting and lock

Each tail has 480 sessions, 5,760 generated ticker-days, and at least one resolution in every session. K/R counts known and resolved ticker-days. Attempts include suppressions. Every suppression in these registered paths was stale. Gap and incomplete are unknown, excluded before training, calibration, selection and evaluation. There were zero unknown histories and zero tied labels in the main samples. Ties are separate deterministic probes. The appendix splits all reasons by accepted ordinal, observable excursion, same-side count, skipped first and repeat status. The JSON also includes the development period and all fold exclusions.

| Seed | Attempts | Stale | Target | Stop | U | Gap | Incomplete | K/R | Depth × trees | Diagnostic / locked T |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| 41001 | 6,655 | 708 | 2,038 | 2,043 | 1,795 | 28 | 43 | 4790/3320 | 6 × 100 | 1.057586 / 1 |
| 41002 | 6,619 | 682 | 2,049 | 2,009 | 1,806 | 31 | 42 | 4747/3270 | 4 × 100 | .888551 / 1 |
| 52001 | 6,922 | 754 | 1,836 | 2,322 | 1,945 | 32 | 33 | 4704/3252 | 6 × 100 | .897933 / .897933 |
| 52002 | 6,855 | 707 | 1,907 | 2,265 | 1,881 | 38 | 57 | 4728/3318 | 4 × 300 | .969551 / 1 |
| 63001 | 6,802 | 788 | 2,553 | 1,922 | 1,472 | 43 | 24 | 4674/3518 | 4 × 100 | .995258 / .995258 |
| 63002 | 6,755 | 700 | 2,499 | 1,985 | 1,501 | 34 | 36 | 4685/3505 | 4 × 100 | 1.014166 / 1 |

[Replay](replay.py) indexes 928 generated exchange mornings from 2031-01-02 through 2034-09-12, using the pinned NYSE calendar projection. No embargo needed expansion. The first 120 slots sized final calibration at 80 in every run. The three expanding fit ends were 120, 202 and 284 exclusive. Each had one gap, 40 temperature slots, one gap and 40 selection slots. The existing pipeline chose among all four settings by pooled raw resolved loss, then raw three-class loss and model size. It retained the last-fold base and fit the same-prefix time/side L2 comparator. Independent final scaling used [367,447), followed by a gap. Development chose raw in all four T=1 cases. The evaluation tape for [448,928) began on 2032-10-14 and was generated only after lock. No subgroup refits. Label availability was cutoff +1 s and the existing block availability checks stayed active. One exact retry per nonempty session was collapsed by H2 before the ID join.

[Analysis](analysis.py) preserves empty slots within slices. It uses P10 paired session sums and t widths at 10, 20 and 40 sessions, H = max(h10,h20,1.15 h40). Known weights stay fixed for the decomposition check only. Resolved weights reset after filtering. All pooled samples had 12 informative long blocks, largest resolved share below 9.2%, and met class and session support. See [manifest thresholds](MANIFEST.md#scoring-and-holds). A supported upper resolved bound below zero establishes directional recovery for this software test. The stricter P10 screen requires Δ ≤ −.005 and H ≤ .004 as well. A supported lower bound above +.02 on either subgroup loss vetoes the pool. The nulls rule out the practical gain under this interval procedure. Both signal and both reversal runs met the pooled three-class, Brier, expiry and mean reliability checks. None met the resolved precision screen.

**Other holds.** The absolute lag-one correlation limit of .5 applied to each loss series, before rounding. Inconclusive required groups were 41001 late (resolved −.520), 52001 early (resolved −.500218), 52002 first (Brier −.545) and high lag (three-class −.560), 63001 first and high age (expiry −.513 and −.660), and 63002 middle (three-class +.529 and Brier +.593). In 63002 the late upper bounds were +.02094 resolved and +.02477 three-class, a hold. Third and fourth accepted presses, where observed, were sparse and inconclusive. No inference on unknown history. Early/middle/late cut points are 09:40 and 10:00 ET. Low age or receipt lag means ≤0.5 s.

## What the generator tests

[Morning simulator](morning.py) generates prices independently of the decision stream. It starts at 150, samples ATR14 from 1, 2, 4 and 6, and uses two prints per minute, at +2 and +32 seconds. Decimal prices, sizes and UTC nanosecond times supply the open, high, low, close and total volume. The existing current-state engine consumes HLCV for typical-price VWAP. Trade receipts lag 40–650 ms, bars 100–850 ms after completion. The shortest gap to another receipt exceeds the longest key burst on this grid. The latency policy needs a merged event queue before use with denser tapes. Dated volumes include warmup, half days and actual preceding synthetic sessions. A local adapter rejects mismatched dates before constructing the existing Baseline. All names share the clock, with independent simulated innovations. There are no common shocks, revisions, quotes or real instruments.

A fresh outside trade starts the first excursion. Strictly inside rearms, a direct flip starts another excursion, and same-side outside prints maintain it. The press stream can skip one or two breaks, delay by up to three prints, repeat after 300 ms or miss entirely. In the signal and harm processes it can also press on the next excursion. No return, subsequent print, second key or resolution is required. The observer freezes the received entry, side, watermark and eight inputs. History is diagnostic only. A cross-zone tie leaves later clean current observations usable with unknown history. Truth is compared after observation. No scenario, coverage, excursion or future metadata reaches CatBoost.

After the opening five minutes prices move with probability .035 or .09 per print. Under the null a move is ±.12 ATR. The exact stop at .15 and target at .225 both require two net steps. Reflecting future signs swaps target and stop at identical times even given the prefix, silence and outage schedule. A single possible burst gives repeats identical post-key paths and one ticker-day vote. Thus the Bayes resolved loss is ln 2. The manifest derives expiry survival. The test suite exhausts sign sequences through six moves. In the other scenarios, steps vary from .10 to .14 ATR. Completed OR participation above or below the prior mean changes outward probability to .80 or .20 while outside. This corresponds to the sign of log_open_rvol minus ln 2. In harm those odds reverse after the first excursion. Neither policy filters on RVOL. Both outcomes remain possible and no label or barrier hit is prescribed.

The independent H2 source pins the security, date, generated raw basis, final clock, all-print policy and scenario snapshot. Scheduled minute receipts cover [09:35,10:30) ET through silence. Truncation and gaps remove evidence independently of presses. The existing labeler requires coverage through the entire decisive timestamp or to cutoff, with R=.15 ATR, target 1.5R and stop 1R strictly after the key and before cutoff. The tests verify pre-key, key and cutoff exclusions, tied opposing prints, genuine silence with a missing fence, and preservation of a verified hit across a later outage. Mutating the future, including the unfinished minute and a later bar revision, changed a target to a stop without changing the frozen request. Adding, skipping and delaying presses preserved the tape. Deterministic metric fixtures separately exercised pooled improvement with later harm, inadequate support and expiry-only gains. None entered training or the empirical tables.

### Return and timing audit

No-return means no strictly inside print after the first break among paths that broke. A direct flip can still produce a second excursion. Counts include paths with no accepted key. Waits in seconds are conditional on the event occurring, given as p10 / median / p90. The JSON also gives times to first break, key delays, full excursion counts and silent suffix counts.

| Seed | No breaks | One break | No key | No return | Direct flips | First to inside | First to second |
|---|---:|---:|---:|---:|---:|---|---|
| 41001 | 63 | 2342 | 915 | 47.4% | 1538 | 90 / 510 / 1950 | 240 / 900 / 2310 |
| 41002 | 101 | 2323 | 956 | 48.2% | 1679 | 90 / 510 / 1920 | 210 / 900 / 2280 |
| 52001 | 72 | 2657 | 1006 | 47.4% | 2113 | 90 / 540 / 1914 | 210 / 810 / 2160 |
| 52002 | 71 | 2648 | 965 | 48.7% | 2156 | 90 / 540 / 1890 | 210 / 810 / 2100 |
| 63001 | 70 | 2755 | 1033 | 52.9% | 1111 | 90 / 480 / 1740 | 210 / 810 / 2088 |
| 63002 | 76 | 2648 | 1022 | 52.2% | 1222 | 90 / 510 / 1770 | 180 / 840 / 2100 |

### Geometry, expiry and scale

For the old rule `or_atr / 0.3 + extension_r >= 1`, stop counts below use known first presses. Expiry percentages by time use known events in ascending minutes-left bands (0,10], (10,20], …, (50,55]. ATR percentages use ticker-day weights within each scale. These are descriptive diagnostics.

| Seed | Rule true stops | Rule false stops | Expiry % by time left | Expiry % at ATR 1 / 2 / 4 / 6 |
|---|---|---|---|---|
| 41001 | 340/1012 | 1331/3778 | 94.2 / 70.8 / 58.1 / 42.3 / 27.3 / 21.9 | 30.6 / 30.8 / 33.4 / 27.9 |
| 41002 | 320/997 | 1305/3750 | 97.6 / 72.3 / 55.0 / 40.7 / 26.9 / 22.5 | 29.5 / 31.4 / 31.3 / 32.3 |
| 52001 | 377/1027 | 1400/3676 | 96.4 / 79.7 / 59.4 / 42.9 / 24.2 / 23.4 | 31.1 / 31.6 / 31.9 / 32.2 |
| 52002 | 416/1009 | 1362/3719 | 96.7 / 79.3 / 61.2 / 39.8 / 27.0 / 23.0 | 29.7 / 30.4 / 31.2 / 30.2 |
| 63001 | 327/1069 | 1188/3605 | 92.3 / 69.9 / 49.2 / 32.5 / 20.5 / 17.2 | 24.6 / 25.1 / 24.6 / 26.4 |
| 63002 | 301/959 | 1260/3726 | 93.0 / 76.0 / 49.5 / 37.2 / 23.7 / 15.7 | 26.4 / 25.3 / 25.9 / 24.7 |

Exactly **zero +4 s stops** occurred across 35,828 known evaluation IDs, also zero in development. A +4 s source print is impossible on this grid. This removes the old mechanism by construction. It cannot test four-second behavior on dense data. Geometry still affects the distance to re-entry and the chance of changing drift regime in the signal arms. It can proxy for time and volatility selected by the first crossing. In the null that information can affect expiry but cannot break the sign symmetry. All moves and edges scale with ATR, so absolute scale cancels from the normalized path for fixed innovations. Sample proportions still fluctuate. Repeats within a burst have the same entry and future and offer little independent information.

## Verification from the scanner root

Darwin arm64, CPython 3.13.5, uv 0.11.21, 28 offline packages checked. [Model pins](../model/requirements.txt) include CatBoost 1.2.10, NumPy 2.5.5, pandas 3.1.2 and SciPy 1.18.1. The additional pins are below. No scanner environment changes. Manifest SHA-256 `61b655b7e3350c2e1cbbf3998a8c8e298c2ebdb8f55cc1a41ad7b4504927d7a7` is checked at startup and saved in every aggregate. Model and sizing seed 1020261217. Development probes used 901 and 902. No scenario seeds changed.

```sh
work=$(mktemp -d /tmp/p11h1.XXXXXXXX)
py="$work/env/bin/python"
export PYTHONPATH=src
uv venv --offline --python python3.13 "$work/env"
uv pip install --offline --python "$py" --only-binary :all: -r prob_model/priority11/model/requirements.txt certifi==2026.7.22 pandas_market_calendars==5.4.0 pytest==9.1.1
uv pip check --offline --python "$py"
shasum -a 256 prob_model/priority11/h1/MANIFEST.md
time "$py" -B -m pytest -q -p no:cacheprovider prob_model/priority11
time "$py" -B -m prob_model.priority11.check_example
time "$py" -B -m prob_model.priority11.integration.run > "$work/fixtures.json"
time "$py" -B -m prob_model.priority11.h1.run "$work/verified"
"$py" -B -m prob_model.priority11.h1.tables "$work/verified" > "$work/check.md"
cmp "$work/check.md" prob_model/priority11/h1/APPENDIX.md
```

| Check | Outcome | Wall |
|---|---|---:|
| Priority 11, including 12 H1 tests | 93 passed, 20 subtests passed, two pandas calendar deprecation warnings | 12.280 s |
| Hand example | Passed | 1.037 s |
| Both unchanged integration fixtures, seed 1103 | Expected short rejection and scheduled success | 18.498 s |
| H1, four worker processes, six runs plus repeat | All completed and repeat matched | 48.200 s |

The short fixture kept 1,858 targets, 8,767 stops, zero unresolved and 3,583 unknown. Development raised `insufficient selection support` as required. Scheduled kept 2,607 targets, 8,374 stops, 2,767 unresolved and 460 unknown. It selected depth 4, 100 trees, T=1 and scored 7,107 tail rows. Ordered oracle checks numbered 13,742 and 13,680 respectively.

**Run history.** The original 43.440 s invocation used `prob_model/priority11/h1/results` as the output directory. All seven aggregate files were complete when the workers failed to serialize a local default-dictionary factory for the parent process. The original files remain in [results](results/). The runner now returns a canonical digest instead. The verification command above reran all seven unchanged runs. All fields matched except elapsed time and native model SHA values, which include variable metadata. Tree hashes matched. The appendix compared byte-for-byte. An initial toy test expected a repeat despite a generated lag taking its age past one second. The test now specifies 100 ms lag for the accepted-repeat case and checks stale suppression separately. No generator, guard, evaluation seed or threshold changed.

For 41001 the [original](results/null-41001.json) and [repeat](results/null-41001-repeat.json) matched attempt, exclusion, label and cross-tab counts, ID sets and metrics. SHA-256 over ordered label batches including IDs, outcomes, reasons and hit timestamps was `1c1deaf641b12a87e0da4fe121b9b29240adb0111aeeec89d24eea4bdf0e522c` in development and `9aa63e1bfb5bd913aad6fb6d8ac92c7c9c00b8861c575b972d198a152bcdb511` in evaluation. No individual tape, row, model or environment was added to the repository.

## Scope and decision

This is a deliberately strong synthetic law on a sparse clock with artificial participation, independent activity and idealized finality. Two replications cannot establish false-positive rates, coverage or statistical power. P10 remains a draft. H1 covers the fixed eight fields, current pipeline and specified support and harm screens. It omits the full L2, prior and ablation comparisons, alternative weights, ticker and block deletions, half-period and complete-day sensitivities, full reliability diagrams, timing arms, unknown-label envelopes and tipping points, live coverage, focus and disposition checks, revision stress on real feeds, independent sizing and sealed release controls. The support checks and bin summaries cannot substitute for those gates. The prior H2 unrelated-segment attribution caveat remains open. Synthetic dated volume inputs do not fix production provenance.

- **Directional null — expected behavior reproduced.** Neither run showed directional benefit or material later harm. The second model was slightly worse than time/side. No practical gain.
- **Learnable signal — recovered, precision hold.** Both pooled and later resolved losses improved in both runs. H exceeded .004 and some required slices remain inconclusive.
- **Later-break harm — detected and vetoed twice.** Both later-break groups and the first-key-on-later groups breached the harm bound even with favorable pooled estimates. Do not endorse the pooled policy.
- **Unresolved defect.** No blocking shared interface defect was found. Sparse-clock and diagnostic limitations remain as described above.
- **Next action.** Stop for director review of H1 and the subgroup veto. Keep market fitting on hold. If accepted, address M3 sensitivity separately under the director's existing sequence.
