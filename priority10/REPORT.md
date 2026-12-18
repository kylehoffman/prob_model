# Priority 10 · Director recommendation

**Continue Gate A only. Hold fitting, acquisition at scale and display.** The next evidence needed is the first permitted paired morning and review of its clock, continuity, eligibility and delay. The five-morning pilot can reject an observation policy. It cannot measure demand for a genuine hotkey or prove predictive skill.

A useful confirmation study looks difficult under the proposed budget. At **2.5 genuine requests per scheduled session** in the synthetic central case, 480 sessions yield about **741 resolved paired presses**. The median confidence half-width is **0.0105 nats**, over twice the proposed minimum useful gain. The replay case also exceeds budget. Only the optimistic press scenario passes the synthetic sizing checks, and it fails if dependence is much more persistent. All five scenarios are assumptions. **No live press rate, effect size or deployment probability was measured.**

The [preregistration](PREREGISTRATION.md) is a proposal for the lead director. It adds operating limits, sample requirements and vetoes for review. The [calculator](power.py), [30 scenario rows](scenarios.csv) and [tests](test_power.py) use no new outcomes. Central specifications are unchanged.

## Evidence and decision threshold

[Task 3](../task3/REPORT.md) evaluated 482 first-outside minute closes over 40 sessions, with 428 resolved. Rich logistic minus the **bucketed prior** was −0.0412 nats overall and −0.0375 on expiry, about 91% of the gain. Against the **time/side logistic** proposed here the resolved difference was **+0.0003** with a published session interval of **[−0.0081,+0.0085]**. Neither establishes target-versus-stop value. Do not reuse these data to confirm, tune the proxy or estimate genuine request rates. The [Task 2B review](../task2/DIRECTOR_2B.md) documents zero usable live mornings and zero genuine presses at handoff. The current pilot CLI generates grid keys.

I recommend **0.005 nats per resolved event** as an engineering hurdle. It is the expected scale of correcting an error of five percentage points near the middle of the conditional probability range, large enough to motivate testing a more complex predictor. For a true target fraction of 55% among resolutions, moving q from .50 to .55 gains .55 ln(1.1) + .45 ln(.9) = **.005008**. At 40%, moving .35 to .40 gains **.005387**. Across observations .005 means a factor exp(.005) ≈ **1.005** in geometric mean probability assigned to the observed resolved class. It need not mean a uniform five-point improvement.

This is a transparent design choice independent of the archived result. **Kyle has not approved a utility threshold.** The triple estimates price touches. Conditional q omits the chance of expiry. It cannot establish profitability or value an unresolved position without a trading, execution, cost and exit study.

## What would count as evidence

Compare one development-locked CatBoost output with time/side logistic on identical IDs, in natural logs, candidate minus baseline. Use ticker-day weights for synthetic replay and event weights for genuine presses. Preserve empty sessions and keep every overlap together. Use one untouched analysis per gate. Require the resolved estimate ≤−.005, upper paired 95% bound <0 and half-width ≤.004. Claiming a gain **exceeding** .005 requires the upper bound itself below −.005. A gain in expiry cannot substitute. Separate three-class, Brier, reliability, coverage, lag, simplicity and sensitivity vetoes apply.

Plan for ≥80% power to put the upper bound below zero at true gain .005. At the exact hurdle, even an accurate symmetric estimate will land on the favorable side of the point threshold only about half the time. Require ≥80% probability of the stricter statistical screen plus the modeled count floors at a **larger** .010 gain. No assertion that .010 is attainable. Use lower Monte Carlo confidence limits for these power checks.

The proposed cap of **480 scheduled confirmation sessions per gate** gives approximately two trading years before drift and carrying costs warrant rethinking a frozen artifact. This budget and the other numerical limits need approval. There is no scheduled interim look or extension. A day of missing observation consumes a position. The 252-session conversion below is a planning convention. It excludes development, pilots, intervening sessions, warmup, extra calendar gaps and approval delays.

## Synthetic sample requirements

The first table shows rounded **initial precision designs**, including infeasible horizons for scale. Expected counts are rounded. Genuine requests include ineligible attempts and intentional repeats. Resolved counts require eligibility, both predictions, a known label and a barrier hit. B uses one effective ticker-day unit in this simulation, with zero genuine presses.

| Case | Sign-only normal estimate, sessions | Initial sessions | Genuine requests | Paired known | Paired resolved | Years at 252 |
|---|---:|---:|---:|---:|---:|---:|
| C low | 17,152 | 31,080 | 28,283 | 16,749 | 11,389 | 123.33 |
| C central | 2,732 | 4,960 | 12,400 | 9,333 | 7,653 | 19.68 |
| C high | 240 | 440 | 3,947 | 3,499 | 3,324 | 1.75 |
| C persistent, high activity | 910 | 1,680 | 15,070 | 13,360 | 12,692 | 6.67 |
| B replay | 434 | 800 | 0 | 7,886 | 6,467 | 3.17 |

Only C high fits the proposed cap on paper. At 440 its .010 screen plus count success rate is 79.1% [77.8%,80.3%], below the required lower limit. The next simulated size, **480**, reaches 88.1% [87.1%,89.0%]. This is the only `selected_by_synthetic_screen` case. It does **not** clear the real gate. The multi-decade equivalents show infeasibility under fixed assumptions, with no credible expectation of stationarity that long.

### Operating characteristics at the cap

Each row uses **480 sessions ≈ 1.90 years**. H is the median buffered half-width at true gain .005. Sign power means a negative upper confidence bound. Screen requires that bound, the practical point estimate and precision. The last column adds overall and one synthetic 10% subgroup's count support. The actual full gate can be harder.

| Case | Genuine requests | Expected resolved (simulated 5th–95th) | H | Null sign false positive | Sign power at .005 | Screen at .005 | Screen at .010 | Screen + counts at .010 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C low | 437 | 176 (150–201) | .02584 | 1.44% | 3.8% | 0% | 0% | 0% |
| C central | 1,200 | 741 (689–793) | .01047 | 1.22% | 11.8% | 0% | 0% | 0% |
| C high | 4,306 | 3,626 (3,479–3,770) | .00310 | 0.88% | 90.5% | 43.9% | 90.9% | 88.1% |
| C persistent | 4,306 | 3,626 (3,484–3,772) | .00549 | 2.27% | 41.1% | 3.3% | 6.8% | 6.5% |
| B replay | 0 | 3,880 (3,684–4,078) | .00414 | 1.05% | 66.3% | 21.6% | 44.1% | 44.1% |

At the cap, null **screen** false positives were zero in 4,096 trials for low, central and high, 0.37% for persistent and 0.073% for B. Zero observed has a 95% Wilson upper limit of 0.094%. C high sign power at .005 has Monte Carlo interval [89.6%,91.4%]. At .010 the probability of an upper bound below −.005 alone is 90.6% for C high vs 12.7% central. Simulation error is smaller than uncertainty about the inputs. Confidence limits here describe random simulation error only.

### Calibration and minority groups need their own data

Count distinct ticker-days, even with repeated requests. These are **expected count floors** before margins, session spread, dependence and actual reliability checks. For a hypothetical different sample at each rate, the temperature column needs 300 known and 30 of each class. Overall evaluation needs 385 known and 50 of each. A marginal slice requires 100 resolved and 10 of each class. Assume 10% share independent of outcomes. Halving share roughly doubles the slice requirement.

| Case | T support, sessions | Overall support, sessions | 10% slice, sessions | Chance of slice count support at 480 |
|---|---:|---:|---:|---:|
| C low | 780 | 1,001 | 3,821 | 0% |
| C central | 200 | 256 | 811 | 0% |
| C high / persistent | 87 | 145 | 290 | 96.8% / 96.4% |
| B replay | 31 | 40 | 124 | 100% |

Only B fits T, in an independent block of at least 80 sessions. C keeps the same frozen model and T. The C temperature numbers illustrate the cost of a future separate recalibration study. As a rough precision yardstick, the worst-case independent Bernoulli half-width 1.96√(.25/n) needs 385 units for ±5 points, 1,068 for ±3 points and 97 for ±10 points. Clustered calibration residuals require actual block intervals. Counts alone cannot show calibration or subgroup superiority.

B would need **1,248** indexed sessions for the illustrative 800-session tail with minimum development and temperature blocks, plus warmup and any additional embargo days. The 72 studied boards cannot supply even the development minimum. [P9](../task4/p9/COSTS.md) also shows why quote depth, rights and actual retention have to be measured separately. A reconstruction cannot solve this by silently changing the cohort.

## How the calculation works

All rows are synthetic. For C draw K distinct request ticker-days each session with probabilities below. A ticker-day adds one identical repeat with probability r. Every press in that cluster shares availability, resolution and loss. Real repeats can differ. B collapses the entire grid to one weighted unit per contributing ticker-day for planning. The B count distribution is illustrative of quiet and busy boards, with no assumption about recovered history. It has no genuine presses.

| Case | K values @ probabilities | Requests/day | r | Eligible × available × known × resolved | q₀ ± step | Shock, persistence |
|---|---|---:|---:|---|---|---|
| C low | 0,1,2 @ .50,.35,.15 | .91 | .40 | .70 × .90 × .94 × .68 | .30 ± .050 | .09, .75 |
| C central | 0,2,4 @ .25,.50,.25 | 2.50 | .25 | .80 × .96 × .98 × .82 | .35 ± .045 | .07, .50 |
| C high | 0,6,12 @ .10,.50,.40 | 8.97 | .15 | .90 × .99 × .995 × .95 | .40 ± .032 | .04, .25 |
| C persistent | Same as C high | 8.97 | .15 | Same as C high | .40 ± .032 | .08, .90 |
| B replay | 4,10,27 @ .20,.60,.20 | 12.2 ticker-days | 0 | .85 × .97 × .98 × .82 | .35 ± .040 | .07, .50 |

Each rate conditions on surviving the preceding stage. Thinning is independent of signal and regime in this simulation. Low coverage or unknown labels may independently veto a real study. For example, in the central case 2.5 × .80 × .96 × .98 × .82 = 1.543 resolved presses/session. With 740 known resolved outcomes at Δ=−.006, 18 additional ambiguous outcomes averaging +.05 would move the result to (−4.44+.90)/758 = **−.00467** and fail the hurdle. This is a hypothetical tipping example. The [preregistration](PREREGISTRATION.md) requires path-order scenarios, adverse bounds on scored unknowns and a separate reach analysis for unscored IDs.

**Paired losses.** Draw an independent fair sign X per ticker-day. The baseline gives q₀ and candidate gives q₀ + step × X. These are conditional forecasts in a stylized stratum. Generate a stationary session sign Z with flip probability (1−ρ)/2, shared by all names that day. Its lag-j correlation is ρʲ. Given resolution, target probability is q₀ + X(b + shock × Z). The stop gets the complement. Choose b algebraically so expected candidate-minus-baseline log loss equals −g for g=0,.005,.010. Specifically, for sign x let Tₓ and Sₓ be the logarithms of baseline divided by candidate probability for each realized class. The mean is A + bB where A averages q₀Tₓ+(1−q₀)Sₓ and B averages x(Tₓ−Sₓ). Thus b=(−g−A)/B. All probabilities are checked. This uses actual paired binary log scores, including under the equal-risk null. No models are fit. The conditional score study does not simulate full triple quality.

**Planning variance.** Write k=E[K], f=E[K(K−1)], π for the product of the four rates, v for the marginal variance of a resolved difference and c=shock × B. The asymptotic variance of the paired mean is V/N, where

`V = v (1+3r) / [(1+r)² k π] + c² [f/k² + 2ρ/(1−ρ)]`.

The first term counts perfectly correlated copies within a ticker-day, the second adds distinct names sharing a regime and ordered cross-day covariance. This comes from the variance of daily centered loss totals divided by squared expected resolved weight. It assumes independent day sizes and no additional persistent security effects. Use the largest V over the three gains. Size for normal 80% sign power and nominal .0026 half-width, then enforce support and block floors, round up to 40 and check simulation. See sections 5 and 8 of the draft. The statistical screen can pass when expiry is unchanged. The full study must independently demonstrate triple quality.

**Why stress the intervals.** With persistent regimes at 480 sessions, unadjusted 10, 20 and 40-session blocks gave 8.08%, 5.57% and 3.96% null sign false positives. Taking the widest alone gave 3.52%. During synthetic planning I added a buffer on the 40-session half-width. For a purely geometric ρ=.90 component, the long-run to 40-session block standard deviation ratio is √{[(1+ρ)/(1−ρ)] / [1+2Σⱼ₌₁…₃₉(1−j/40)ρʲ]} ≈1.142. Round up to 1.15 and take the maximum of that width and the 10- and 20-session widths. The corresponding simulated rate was 2.27% [1.86%,2.77%]. The same synthetic designs informed this choice. This is a sensitivity check, with no guarantee against stronger persistence, correlated outages, heavy tails, long-lived ticker effects or model drift.

**Reproduction.** Run from `/Users/kyle/Documents/trading/orbScanner` with the existing Python 3.13.5 and NumPy 2.5.1. The calculator overwrites only its sibling CSV.

```sh
.venv/bin/python -B -m unittest discover -s prob_model/priority10 -v
.venv/bin/python -B prob_model/priority10/power.py
shasum -a 256 prob_model/priority10/scenarios.csv
```

All **14 tests passed**, including a 50× within-session duplication check under three weighting schemes, loss decomposition, expiry-only improvement, missing-label bounds against enumeration, split isolation and deterministic trials. The CSV has 5 cases × 2 horizons × 3 effects. Seed = 1020261217 + 100000 × zero-based case index in `CASES` + sessions, NumPy PCG64. Each horizon has 4,096 independent trials sharing draws across effects. Paired rates across effects are dependent. Each rate has Monte Carlo standard error √[p(1−p)/4096], at most 0.79 percentage point. The CSV includes Wilson 95% limits for key rates, unadjusted sign rates by length, median widths, coverage, class counts and expected units. `beyond` tests only whether the upper bound is below −.005. `screen_and_counts` includes the illustrative count checks. `design_sessions` is the initial arithmetic requirement. The selected flag also requires the simulated lower power limits, null checks and budget. SHA-256 of the generated CSV is `f8eefdb13bc50440286d01694015064bdaacffa40ecb24f209c56dff99fbefb0`.

## Return to the lead

1. **Smallest next action** is to review one [Task 2C](../TASK_2C_FIRST_MORNING.md) report under its existing prerequisites before repeating. Verify timestamp convention, subscriptions, continuity, range lock, lag, missing references and support. Record missed or partial sessions honestly.
2. After discovery, resolve source and retention rights, tolerances and the supported feature policy using observations only. Approve or revise the proposed fresh feed confirmation, gain, precision, calendar budget, calibration guardrails and sample split **before** comparative outcomes. Keep recorded boards and original ATR. Limit acquisition to the separately approved P9 measurement after A.
3. Hold B unless an independent historical support and nuisance assessment brings it within budget. If the proposed horizon cannot work, redesign the question or reduce model complexity in a new protocol. Do not mine the old proxy, manufacture presses or relax a threshold after a look. Only after B would an authorized hidden genuine-press capture pilot estimate actual incidence, repeats, missingness, rare classes and dependence. The custodian plan uses one blinded update and fresh later confirmation. No training, deployment or further study is authorized by this report.
