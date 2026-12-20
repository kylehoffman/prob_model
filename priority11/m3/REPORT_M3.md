# M3 · Sensitivity to missing outcomes

**December 19, 2026 · Ready for director review. Hold all arms.** Losing the hard later breaks reversed the apparent direction of benefit. Among the remaining later breaks, CatBoost appeared to improve resolved log loss by 0.1425 nats. The complete synthetic record showed **0.1592 nats of harm**. Before revealing that record, the upper point bound reached **+0.1936**, well above the +0.02 harm limit. The first press on a later break gave the same warning. The pooled bound alone would have missed both.

[Pre-evaluation plan](MANIFEST.md) · [135 aggregate rows](AGGREGATES.csv) · [Forecast lock](results/lock.json) · [Final diagnostic comparison](results/comparison.json) · [Unscored sensitivity](results/unscored.csv) · [Tests](test_m3.py)

## What changed when outcomes went missing

The unit below is an equally weighted ticker-day, with equal weight among its qualifying presses for that endpoint and slice. Δ is locked CatBoost loss less time/side loss in nats. Negative favors CatBoost. ± is H1's conservative half-width from paired 10, 20 and 40-session blocks, with the 1.15 long-block multiplier. The outer ranges describe possible **point estimates** under missing labels. They carry no sampling coverage guarantee.

| Generated label source | Unknown / 6,014 scored | Pooled resolved Δ ± H | First excursion | Later excursions | First key on later |
|---|---:|---:|---:|---:|---:|
| [H1 independent](results/independent.json) | 67 | −.0868 ± .0248 | −.1257 ± .0270¹ | +.1582 ± .0272 | +.1578 ± .0266 |
| [Independent 10% outages](results/random10.json) | 601 | −.0871 ± .0251 | −.1249 ± .0265 | +.1523 ± .0259 | +.1501 ± .0262 |
| [Selective outages](results/selective.json) | 638 | −.1297 ± .0259 | −.1293 ± .0275 | **−.1425 ± .0239** | **−.1390 ± .0213** |
| [Complete, revealed last](results/complete.json) | 0 | −.0860 ± .0249 | −.1249 ± .0267 | **+.1592 ± .0285** | **+.1592 ± .0274** |

¹ H1's first-excursion dependence check was inconclusive. Keep this slice on hold. The first-key-on-later slice is a subset of later excursions. It identifies the first accepted press of the ticker-day when an earlier excursion was skipped.

The independent 10% and selective outages removed similar numbers of labels. Only selective loss erased the later-break harm. The generator removed the entire label path on 413 ticker-days where any later resolved key was harder for the candidate than for time/side. This hid 519 of 1,055 later outcomes and 119 of 4,959 first-excursion outcomes. All 340 later unresolved outcomes remained. The resulting later comparison rested on 196 resolved presses across 155 ticker-days, down from 715 across 568. Restricting to fully observed ticker-days reproduced this bias exactly.

### Selective loss and the decision

| Slice | T / S / U observed | Unknown | Known / paired¹ | Resolved outer range | Three-class Δ ± H | Three-class outer range |
|---|---:|---:|---:|---:|---:|---:|
| Pooled | 2,198 / 1,685 / 1,493 | 638 | 91.26% | [−.1479, −.0735] | −.0952 ± .0188 | [−.1118, −.0579] |
| First | 2,086 / 1,601 / 1,153 | 119 | 97.55% | [−.1378, −.1076] | −.1014 ± .0203 | [−.1081, −.0848] |
| Later | 112 / 84 / 340 | 519 | 51.75% | [−.2487, +.1936] | −.0325 ± .0206 | [−.1479, +.1255] |
| First key on later | 72 / 55 / 238 | 314 | 53.76% | [−.2466, +.1917] | −.0350 ± .0212 | [−.1469, +.1227] |
| Unknown history | 0 / 0 / 0 | 0 | NA | NA | NA | NA |

¹ Rates average within ticker-day before averaging across ticker-days. Counts are raw. T and S are target and stop. U is verified no touch by cutoff. An unknown label never enters the observed loss or the U count.

* **Pool.** Both upper bounds meet the proposed −.005 resolved and strictly negative three-class requirements. All nine arms passed the pooled triple check, but every pooled H exceeded .004. Selective label coverage also missed 98%. A favorable known-case sign alone cannot pass.
* **Later.** Both later slices showed directional improvement on observed cases. Both failed the H1 subgroup guard and coverage. Independently, both outer upper bounds on each slice exceeded +.02. The complete diagnostic confirmed harm on both endpoints. For later breaks the three-class change was +.0935 ± .0220. All three weighting schemes included the true endpoints within the missing-label ranges. The later resolved ranges were [−.2459, +.1929] by event and [−.2586, +.2186] by session.
* **Independent controls.** H1 had 98.88% known coverage and the 10% outage arm had 89.95%. Even the latter's best-case later resolved change was +.1038. The H1 path had 43 gaps before resolution and 24 other incomplete intervals. Of 6,014 predictions, 5,897 were on fully covered paths. The remaining 117 included 50 valid known labels. Restricting H1 to fully covered paths gave −.0872 ± .0241 pooled and +.1575 ± .0284 later. Full-only coverage retains all original attempts in the denominator.
* **Unknown history.** No observed attempt had unknown history. This stratum has no estimate or endorsement. An unidentified excursion never becomes a first or later break through key order alone.

## How much missing evidence would change the result?

[Event tipping](results/selective.json) adds the most adverse feasible resolutions first. Remaining unknowns stay excluded. This stress can violate shared-path constraints. The fraction denominator is all unknown labels, identical here to all resolution-capable unknown labels. The event estimates differ from the ticker-day estimates above.

| Selective slice | Resolved events W | Observed event Δ | Reach −.005 | Reach zero |
|---|---:|---:|---:|---:|
| Pooled | 3,883 | −.1299 | Unreached in 638 | Unreached in 638 |
| First | 3,687 | −.1296 | Unreached in 119 | Unreached in 119 |
| Later | 196 | −.1372 | 36 / 519 (6.94%) | 38 / 519 (7.32%) |
| First key on later | 127 | −.1390 | 24 / 314 (7.64%) | 25 / 314 (7.96%) |

**Unscored attempts.** The original 6,802 attempts comprised 6,014 paired predictions and 788 stale suppressions. Paired reach was 88.42% per event and 91.34% per ticker-day. First, later and first-key-on-later had 634, 154 and 21 stale attempts respectively. Stale attempts have no valid local decision price, paired forecast or standalone baseline loss. All count conservatively against reach. A suppressed key uses the ordinal it would have received given preceding accepted keys.

For each putative resolved count M from zero to every suppression in the slice, the [14,418-row table](results/unscored.csv) gives the missing mean difference required to reach zero, −WΔ/M, and the floor, [−.005(W+M)−WΔ]/M. M=0 and absent W are NA. At M=154 for selective later breaks, the respective thresholds are +.1747 and +.1633 nats. These are hypothetical break-even values. No probability or outcome was assigned to a suppression.

## Feasibility and shared paths

[Evidence projection](evidence.py) keeps H2's original set and the sensitivity set on each in-memory ID. It reports session-wide acquisition faults [separately](results/orders.json). At press level an unverified interval receives the generic incomplete-coverage cause. This isolates H2's unrelated pre-press issue without modifying H2. Swapping segments including broken pre-press queries left press evidence unchanged. Verified silence fixes U. A verified hit before an outage fixes the class and timestamp. An earlier gap leaves the outcome unknown. For 28 of H1's 67 unknowns a later certified touch ruled out U, narrowing TSU to TS. The other 39 retained TSU. The complete reveal agreed with every retained class set and every known hit time in the three missingness arms.

[Bounds](bounds.py) use P10's resolved envelope. Forced resolved rows stay in. Where U is feasible the optimizer tries every prefix of increasingly adverse or favorable resolved differences, including zero additions when possible. It repeats this across groups that can drop out. Three-class bounds use row extrema with all predictions included. Weights are rebuilt per endpoint, inclusion pattern, slice and weighting. The relaxation allows overlapping presses to disagree about a common path.

For the selective later slice, assigning every feasible unknown to T, S or U produced resolved changes of +.0374, −.0754 and −.1425 respectively. Three-class changes were +.0127, −.0621 and +.0312. These are rowwise stresses only. Fixed classes remain fixed. An incompatible ambiguous row is excluded from that stress and counted in JSON. In particular, tied hits cannot become U.

### Coherent order stress

The [tie fixture](results/tie.json) inserted two synthetic prints at the same instant after the last accepted key on selected paths. This changes the label source, so comparison to the unmodified complete tape would be inappropriate. All 283 ambiguous labels required resolution. In each convention the generator applied a **single physical sequence per ticker-day** to all brackets. All four conventions were feasible here. A separate opposing-side test rejected both impossible all-target and all-stop requests. No ordering repairs a missing path.

| Tie source | Pooled resolved Δ ± H | Later resolved Δ ± H | Later three-class Δ ± H | Decision |
|---|---:|---:|---:|---|
| Known only | −.0860 ± .0293 | +.1617 ± .0308 | +.0942 ± .0248 | Hold, harm |
| [Target first](results/target_first.json) | −.0763 ± .0283 | +.1587 ± .0262 | +.0926 ± .0219 | Hold, harm |
| [Stop first](results/stop_first.json) | −.0728 ± .0282 | +.1420 ± .0346 | +.0814 ± .0259 | Hold, harm |
| [High print first](results/high_first.json) | −.0757 ± .0297 | +.1551 ± .0321 | +.0902 ± .0255 | Hold, harm |
| [Low print first](results/low_first.json) | −.0733 ± .0269 | +.1456 ± .0292 | +.0838 ± .0224 | Hold, harm |

The later resolved outer range was [+.1353, +.1655]. The coherent scenarios lie inside it. The scenarios do not establish sharp joint bounds. The CSV includes all five strata and three weights for every arm. JSON retains support, paired component bands, baseline losses, cause counts, stresses, tipping and vetoes. A null full-only entry means every selected path was fully covered, so the main result applies.

## Reproduction and integrity

The [manifest](MANIFEST.md) was hashed before evaluation. [Replay](replay.py) used the exposed H1 harm seed 63001 and the H1 development-only fit, grid and calibration rules. The 480-session tail ran from 2032-10-14 to 2034-09-12. Depth 4, 100 trees and T=0.9952575652 reproduced H1. The [lock](results/lock.json) includes tree, development labels, calendar, fit, temperature, features, IDs, suppression and paired score hashes. Only the eight frozen features entered prediction. All scoreable IDs received both predictions before any label filtering. The official Calendar.block still excludes unknowns. Known-only predictions matched diagnostic predictions exactly in every arm.

Only the [generator](generator.py) inspected private outcomes to induce selective loss. The [runner](run.py) closed observed-arm outputs and verdicts before regenerating the complete tape for the diagnostic. Evidence and prediction manifests are hashed, with individual rows kept in memory. This is logical separation in a generated fixture. A custodian and independent access controls remain necessary for a sealed study.

From the scanner root with the cached offline wheels, run the following commands.

```sh
set -e
work=$(mktemp -d /tmp/p11m3.XXXXXXXX)
py="$work/env/bin/python"
m=prob_model/priority11/m3
export PYTHONPATH=src
uv venv --offline --python python3.13 "$work/env"
uv pip install --offline --python "$py" --only-binary :all: -r prob_model/priority11/model/requirements.txt certifi==2026.7.22 pandas_market_calendars==5.4.0 pytest==9.1.1
uv pip check --offline --python "$py"
shasum -a 256 "$m/MANIFEST.md"
"$py" -B -m pytest -q -p no:cacheprovider prob_model/priority11
"$py" -B -m prob_model.priority11.check_example
"$py" -B -m prob_model.priority11.labels.benchmark
"$py" -B -m prob_model.priority11.integration.run > "$work/fixtures.json"
"$py" -B -m prob_model.priority11.h1.run "$work/h1"
"$py" -B -m prob_model.priority11.h1.tables "$work/h1" > "$work/h1.md"
cmp "$work/h1.md" prob_model/priority11/h1/APPENDIX.md
"$py" -B -m prob_model.priority11.m3.run "$work/check"
diff -rq "$m/results" "$work/check"
"$py" -B -m prob_model.priority11.m3.tables "$work/check" > "$work/aggregates.csv"
cmp "$m/AGGREGATES.csv" "$work/aggregates.csv"
```

* **Priority 11** passed 107 tests and 20 subtests, including 14 M3 tests. Two pandas calendar deprecation warnings remain. Exhaustive four-row tests enumerated 2,401 allowed-set patterns per weighting and every class assignment within each. They included repeated keys, optional groups and zero denominators. The hand example passed.
* **H2** reproduced 1,175 targets, 2,029 stops and 96 unresolved on 3,300 instants. The short integration retained 10,625 hits, 3,583 unknowns and the required support rejection. Scheduled integration retained 460 unknowns and 7,107 held-out scores.
* **H1** reproduced the archived appendix byte for byte across all six runs and the null repeat. The independent M3 arm matched H1's tree, temperature, development label digest, official known IDs, exclusions, support and paired point estimates and widths for the reported slices. All 52 pre-existing Priority 11 files retained their original hashes.
* **M3** reproduced all 13 result files and the aggregate CSV byte for byte. The initial test invocation had a relative import collection error, corrected with package-qualified imports. An early diagnostic run preceded retention of both raw and refined H2 sets. A requested pause interrupted a repeat. The fresh repeat completed after resumption. No seed, threshold or missingness mechanism changed.

## Remaining blockers

This proves the software can detect one deliberately planted failure on an already exposed synthetic replay. It cannot estimate real loss rates, feed reliability, power or trading value. Two prints per minute, artificial ties and a trusted synthetic source clock limit transfer. More general overlapping timestamp intervals and mixed sequence constraints need a separate joint solver. No live latency measurements exist for the draft median and p95 timing arms. Those comparisons remain on hold, as do provider continuity, finality, missing eligibility, genuine press capture, the remaining review findings and the wider P10 confirmation requirements.

**Stop for director review.** Keep the later-break veto, market-fitting hold and Gate A unchanged. No observer, archived result or trading rule changed.
