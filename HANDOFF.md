# ORB Probability Model (`prob_model`) — Design Handoff

**Date:** 2026-12-16  
**Prepared for:** GPT 6.3 Astra (Lead Developer — Spec Planning & Design)  
**Target Directory:** `orbScanner/prob_model/` (training, live hosting/serving, and documentation)  
**Status:** Ideation complete; ready for formal specification and architecture design. No model code or training has been started yet.

---

## 1. Agent Team & Workflow Roles

| Role | Agent | Scope |
| :--- | :--- | :--- |
| **Lead Developer** | **GPT 6.3 Astra** | Specification planning, data/feature/label schema, validation protocol, calibration & serving architecture |
| **Reviewer** | **Opus 5.5** | Rigorous spec review, leakage/overfitting audits, statistical & code review |
| **Primary Implementer** | **Astra in Codex** | Core pipeline implementation, QuantConnect extraction script, CatBoost training, calibration, and live inference service |
| **Workhorse** | **Gemini 4 Hydrogen** | Hyperparameter-sweep scaffolding, diagnostic/calibration plotting, refactors, and unit/integration tests |

---

## 2. Objective & Output Contract

Build a fast, well-calibrated, locally hosted probabilistic model for live discretionary/systematic trading of the **`orbScanner`** 5-minute Opening Range Breakout (ORB) strategy on Kyle's **MacBook Air M4 (16GB RAM, 256GB SSD)**.

### Target Output (Explicitly NOT a Trade/No-Trade Signal)
Given live market state for a specific ticker at a specific minute $t \in [09{:}35, 10{:}30)$ ET and a candidate direction $d \in \{\text{LONG (ORH break)},\; \text{SHORT (ORL break)}\}$, output a **calibrated 3-class probability triple**:

$$\hat{\mathbf{p}}(x_t, d) = \big(\hat{P}(+1.5\text{R}),\; \hat{P}(-1\text{R}),\; \hat{P}(\text{10:30 unresolved})\big), \quad \sum_{c=1}^{3} \hat{p}_c = 1$$

- **Class 0 (`+1.5R`):** Price reaches $+1.5\text{R}$ before hitting $-1\text{R}$ or `10:30 ET`.
- **Class 1 (`-1R`):** Price reaches $-1\text{R}$ stop-loss before hitting $+1.5\text{R}$ or `10:30 ET`.
- **Class 2 (`10:30 unresolved`):** Neither barrier is hit by `10:30 ET` (vertical time barrier).
- **Optional Companion Head:** A lightweight conditional regression model estimating $\hat{E}[R \mid \text{10:30 unresolved}, x_t, d]$ so live UI/sizing can compute expected R net of live bid/ask spread:
  $$\hat{E}[R_{\text{net}}] = 1.5\,\hat{P}(+1.5\text{R}) - 1.0\,\hat{P}(-1\text{R}) + \hat{E}[R \mid \text{unresolved}]\,\hat{P}(\text{unresolved}) - \frac{f \cdot \text{spread}}{\text{1R}}$$

### Selected Model Family
- **Primary Model:** **CatBoost 3-class (`MultiClass` log-loss)** with **post-hoc Temperature Scaling** fitted strictly out-of-fold (and benchmarked against uncalibrated CatBoost, regularized multinomial logistic regression, and ODIR-regularized Dirichlet calibration).

---

## 3. Strategy Context (`orbScanner`) & Repo Ground Truth

Read `../RULES.md`, `../README.md`, `../ARCHITECTURE.md`, and `../PREREG_2026-10-25.md` for full details. Key verified parameters:

### Universe & Pre-Market Filter (`orbScanner/RULES.md`)
- **Universe (Tier 1, ~1,166–1,173 symbols):** NYSE/NASDAQ/ARCA equities, `market_cap_min = $10B`, `price_min = $5.00`, `adv_min = 500,000`, `atr_period = 14`, `atr_dollar_min = $0.50`.
- **Pre-market Screen:** `|gap| ∈ [1.5%, 30.0%]`, pre-market `RVOL >= 2.0` (20-day lookback, 15-min cumulative time-bucketed median), `pm_volume >= 100,000` OR `pm_dollar_volume >= $10M` (Rule 7).
- **Funnel:** Tier 1 (~1,173) → Tier 2 `stage-2` (`passes_coarse`, ~130) → Tier 3 `candidates` (`passes_all`, ~11) → Tier 4 traded (~3).

### Execution Rules & Verified Empirical Findings
- **Opening Range:** 5-min OR (`09:30–09:35 ET`). Both-sided first break of `ORH` (long) or `ORL` (short) before `10:30 ET` (Rule 3: on `stage-2` $n=2{,}880$, `09:35–10:00` yielded `+0.062R` / 43.0% win vs `10:00–10:30` `−0.049R` / 17.9% win).
- **Risk Unit (`1R`) & Sizing:** `1R = 0.15 × daily ATR14` (**15% of daily ATR**). *(Note: Kyle occasionally refers to this in conversation as "0.15% of ATR"—confirm `0.15 × ATR` = 15% of ATR per `RULES.md` Rule 5 and `PREREG_2026-10-25.md`.)* Dollar risk per trade is sized from account equity (currently 2% of account), which must remain **outside** the model since targets and stops are defined purely in R-multiples.
- **Target / Stop / Cutoff:** Flat `+1.5R` profit target, `-1R` stop-loss, open positions marked at `10:30 ET` (OR/ATR band targets and `>1.00` SKIP were retired 2026-08-18 after OOS failure).
- **Live Discretionary Entry Trigger (Key Modeling Opportunity):** Kyle currently enters after an ORH/ORL break when live RVOL is higher than in previous minutes—currently judged by intuition with no fixed threshold. Quantifying this RVOL-acceleration effect is a primary goal for the model.
- **Previously Tested & Rejected Filters in `orbScanner` (Do Not Re-Hardcode as Filters; Pass as Features if Relevant):**
  - **Aziz first-5m candle filter:** Rejected (`aziz_test.py`, 4,722 breaks across 13 stage-2 sessions). Counter-candle breaks outperformed candle-agreeing breaks by `+0.189R` (DISAGREE: 44.8% win, `+0.338R` vs AGREE: 36.5% win, `+0.149R`; Welch $t = -3.29$, $p \approx 0.001$).
  - **Gap-direction filter:** Null ($p \ge 0.47$).
  - **Opening-range chop metrics (10 variants):** Null (realized `post_eff` vs R: $\rho = +0.018$, $p = 0.36$).
  - **Pre-market single-metric ranking on candidates:** Null ($|\rho| \le 0.10$, $p > 0.19$).
- **Preregistered Readout (2026-12-11, 20 sessions):** HIGH (`A+/A/A-/B+`, $n=61$) mean `-0.165R` (34% win) vs LOW ($n=221$) `-0.486R` (22% win); H1 pass ($p = 0.029$), H2 fail ($p = 0.857$). Board size correlated negatively with daily mean R ($r = -0.42$).

---

## 4. Data Assets & Why `orbRVOL`'s Pipeline (Not Its CSVs) Matters

### Local `orbScanner` Data (Too Small for Primary Training; Good for Smoke-Test & Live Parity)
- 89 daily `outcomes/outcomes_YYYYMMDD.csv` files (`20260724`–`20261215`).
- Cached minute bars in `data/cache/bars_stage2/` (13 sessions × ~99 symbols) and `data/cache/bars/` (22 sessions × ~14 symbols).
- **Schwab API Limitations:** Minute-bar history has a ~46–60 day retention cliff, and quotes are live-only (no historical bid/ask spreads).

### Sibling Repo `../orbRVOL` (`/Users/kyle/Documents/trading/orbRVOL`)
`orbRVOL` is an independent reproduction of Zarattini, Barbon & Aziz (2024). **Its pre-simulated CSVs (`blotter_full.csv`, `blotter_oos.csv`, `spreads_all.csv`) CANNOT be trained on directly** for four reasons:
1. **No raw minute bars on disk:** Only trade-level EOD blotters (`data/processed/` is empty). You cannot relabel `0.10 × ATR` / `16:00 EOD` trades to `0.15 × ATR` / `+1.5R` / `10:30`.
2. **Opposite direction filter:** `orbRVOL` enforces strict Aziz one-sided direction, omitting counter-candle breaks (which were `orbScanner`'s highest-expectancy cohort).
3. **Universe & spread mismatch:** `orbRVOL` trades ~7,000 US stocks + ETFs with no market-cap or gap filter (median entry spread `13.3–20.8 bps`, or `0.93R–1.50R` of its `0.10 × ATR` stop).
4. **Missing live snapshot features:** No VWAP distance, minute-by-minute RVOL trajectory, pre-market gap, or market cap.

### Recommended Training Data Engine: Reuse `orbRVOL`'s $0 QuantConnect (AlgoSeek) Setup
Per `../orbRVOL/docs/data_sourcing.md`, Kyle already has a working **$0 QuantConnect free-tier (AlgoSeek)** setup with:
- Survivorship-bias-free US equity **minute `TradeBar` + `QuoteBar` data back to 1998**.
- Raw unadjusted prices (`DataNormalizationMode.RAW`) and the `+1 day` universe-timestamp normalization already solved.
- QC Fundamentals for historical `$10B+` market-cap filtering (avoids lookahead bias).
- Historical bid/ask spreads from `QuoteBar` (99.8% coverage in `orbRVOL`, where `spread_entry / stop_dist <= 0.159` was decisive for OOS profitability).

**Design implication:** Write a dedicated `orbScanner`-spec QuantConnect extraction job (e.g., 2016–2026) that mirrors `orbScanner`'s exact universe, pre-market/open filters, both-sided breaks (`09:35–10:30`), `0.15 × ATR14` stop, `+1.5R` / `-1R` / `10:30` triple labels, and logs all live break-time features + `QuoteBar` spreads.

---

## 5. Candidate Live Feature Set (Must Be Strictly Point-in-Time)

Every training feature must have an **exact 1-to-1 live computation** from Schwab API streaming/bars during `09:35–10:30 ET` with zero lookahead.

### Core Features Requested by User
1. **RVOL (Level & Live Acceleration):**
   - Pre-market RVOL (20d bucketed median) and 5-min OR RelVol (`09:30–09:35` vs 14d/20d baseline).
   - Live 1-min RVOL at break bar $t$, cumulative intraday RVOL up to $t$.
   - **RVOL acceleration / slope (quantifying Kyle's intuition):** `RVOL_t / RVOL_{t-1}`, `RVOL_t - mean(RVOL_{t-3..t-1})`, `RVOL_t / RVOL_OR`, and count of consecutive rising RVOL minutes into the break.
2. **Distance from VWAP:** Signed `(price_t - vwap_t) / ATR14` (and direction-aligned `d * (price_t - vwap_t) / ATR14`, where $d \in \{+1, -1\}$).
3. **Distance from ORH / ORL:** Direction-aligned breakout extension `(price_t - ORH) / ATR14` (long) or `(ORL - price_t) / ATR14` (short), plus distance to opposite OR boundary.
4. **Price:** `log(price_t)` (raw unadjusted price at break).
5. **Bid/Ask Spread:** Raw `spread_bps` AND stop-normalized `spread_usd / (0.15 * ATR14)` (critical friction feature per `orbRVOL` §3.2j/k).
6. **OR / ATR Ratio:** `(ORH - ORL) / ATR14`.
7. **Market Cap:** `log(market_cap_usd)` (point-in-time historical cap in training).

### Recommended Additional Features to Evaluate in Ablations
- **Time-to-barrier:** `minutes_to_1030` (directly drives $P(\text{10:30 unresolved})$).
- **Direction & OR-candle interaction:** `direction` (`+1`/`-1`), `or_candle_agrees` (boolean/signed — explicitly test given `aziz_test.py` $p \approx 0.001$), `or_body_to_range`.
- **Pre-market / Gap context:** `abs_gap_pct`, `gap_agrees_with_break`, `pm_dollar_volume` (log).
- **Cross-sectional / Regime context:** `daily_board_size` (number of stocks passing pre-market screen that morning; correlated $r = -0.42$ with daily mean R in prereg readout), `spy_5m_return`, `vix_open` (or prior close).

---

## 6. Modeling, Validation & Calibration Blueprint

### Validation Protocol (Leakage Prevention)
- **Unit of Splitting:** Strictly **grouped by trading session (`session_date`)** — never split trades from the same day across train/val/test (cross-sectional intraday correlation across tickers is high).
- **Primary CV:** **Purged & Embargoed Time-Series / Walk-Forward CV** (López de Prado, 2018), with an embargo buffer (e.g., 1–5 trading days) between folds and a strictly untouched multi-year chronological holdout (e.g., 2024–2026) mirroring `orbRVOL`'s IS/OOS split.
- **Baseline Anchors:** Always compare CatBoost against (a) class-prior baseline, (b) regularized multinomial logistic regression (`L2`), and (c) uncalibrated CatBoost.

### Training & Calibration Protocol
1. **Objective:** CatBoost `MultiClass` (multinomial cross-entropy / NLL).
2. **Early Stopping ("Refine, Then Calibrate"):** Evaluate **TS-Refinement early stopping** (Berta et al., 2025) — selecting the boosting iteration that minimizes *post-temperature-scaled* validation log-loss rather than raw validation log-loss, preventing premature stopping due to logit-scale drift.
3. **Post-Hoc Temperature Scaling:** Fit scalar $T > 0$ on **strictly out-of-fold / held-out calibration logits** $\mathbf{z}$ to minimize NLL:
   $$\hat{\mathbf{p}}_{\text{TS}} = \text{softmax}(\mathbf{z} / T)$$
   Never fit $T$ on the same validation set used for final test reporting.
4. **3-Class Calibration Upgrade Check:** Because single-parameter Temperature Scaling guarantees *confidence* calibration but can leave *classwise* bias across 3 asymmetric classes (Kull et al., 2019), run an explicit ablation against **ODIR-regularized Dirichlet calibration** (and compare both against uncalibrated CatBoost via proper scoring rules).
5. **Evaluation Metrics:**
   - Multi-class Log-Loss (NLL) — primary proper scoring rule
   - Multi-class Brier Score
   - Classwise ECE (per class: `+1.5R`, `-1R`, `10:30 unresolved`) + 3-panel reliability diagrams
   - Calibration-conditioned realized expectancy: decile/bin plots of predicted $\hat{E}[R_{\text{net}}]$ vs realized $R_{\text{net}}$ (ensuring the model doesn't merely predict variance as observed in `orbRVOL` §3.2d).

### Hardware & Live Serving Constraints
- **Device:** MacBook Air M4, 16GB RAM, 256GB SSD (CPU inference; CatBoost oblivious trees execute in ~1 ms per query on Apple Silicon CPU).
- **Training Footprint:** 5–10 years of filtered `$10B+` ORB breaks will be roughly $10^4$–$10^5$ rows × ~25–35 features — trains in seconds to low minutes on M4 CPU.
- **Live Hosting:** Package model artifact (`.cbm`) + fitted calibrator (`T` or Dirichlet weights) + feature-schema metadata + unit tests for train/serve feature parity. Decide in spec whether live serving is an in-process Python module imported by `orbScanner` or a lightweight local service.

---

## 7. Relevant Academic Literature

### CatBoost & Tabular GBDT Foundations
1. **Prokhorenkova, L., Gusev, G., Vorobev, A., Dorogush, A. V., & Gulin, A. (2018).** *CatBoost: unbiased boosting with categorical features.* NeurIPS 2018.  
   - Links: [arXiv:1706.09516](https://arxiv.org/abs/1706.09516) | [NeurIPS PDF](https://papers.neurips.cc/paper/7898-catboost-unbiased-boosting-with-categorical-features.pdf)  
   - **Design takeaway:** Introduces **ordered boosting** (reducing prediction shift / target leakage) and symmetric **oblivious decision trees**, which act as structural regularizers on noisy tabular data and give ultra-fast, cache-friendly CPU inference (~1 ms) ideal for live trading on Apple Silicon.
2. **Holzmüller, D., Grinsztajn, L., & Steinwart, I. (2024).** *Better by Default: Strong Pre-Tuned MLPs and Boosted Trees on Tabular Data.* NeurIPS 2024.  
   - Link: [arXiv:2407.04491](https://arxiv.org/abs/2407.04491)  
   - **Design takeaway:** Benchmarks CatBoost tuned defaults (`TD`) across large tabular suites: recommends row subsampling (Bernoulli bootstrap matches Bayesian bootstrap while running faster), high early-stopping patience, and stopping on cross-entropy rather than accuracy when probability quality matters.

### Temperature Scaling, Multiclass Calibration & Early Stopping
3. **Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017).** *On Calibration of Modern Neural Networks.* ICML 2017.  
   - Links: [arXiv:1706.04599](https://arxiv.org/abs/1706.04599) | [PMLR PDF](https://proceedings.mlr.press/v70/guo17a/guo17a.pdf)  
   - **Design takeaway:** Foundational paper for **Temperature Scaling** ($\hat{\mathbf{p}} = \text{softmax}(\mathbf{z}/T)$ fitted via NLL on a hold-out set), Expected Calibration Error (ECE), and reliability diagrams. Preserves class ranking while correcting global over/under-confidence with a single parameter ($T$), minimizing calibration overfitting.
4. **Berta, E., Holzmüller, D., Jordan, M. I., & Bach, F. (2025).** *Rethinking Early Stopping: Refine, Then Calibrate.*  
   - Link: [arXiv:2501.19195](https://arxiv.org/abs/2501.19195)  
   - **Design takeaway:** **Directly applicable to CatBoost + Temperature Scaling.** Decomposes proper loss into *refinement error* (discrimination) and *calibration error*, proving they do not reach their minima at the same training iteration. Proposes **TS-Refinement early stopping** (evaluating validation loss *after* optimal temperature scaling at each checkpoint, then applying post-hoc Temperature Scaling), which provides a theoretical guarantee for Temperature Scaling and consistently lowers final log-loss.
5. **Kull, M., Perello-Nieto, M., Kängsepp, M., Silva Filho, T., Song, H., & Flach, P. (2019).** *Beyond temperature scaling: Obtaining well-calibrated multiclass probabilities with Dirichlet calibration.* NeurIPS 2019.  
   - Links: [arXiv:1910.12656](https://arxiv.org/abs/1910.12656) | [NeurIPS PDF](https://papers.neurips.cc/paper/9397-beyond-temperature-scaling-obtaining-well-calibrated-multi-class-probabilities-with-dirichlet-calibration.pdf)  
   - **Design takeaway:** Demonstrates that single-parameter Temperature Scaling can achieve low confidence-ECE while remaining **classwise miscalibrated** in multiclass problems. Introduces **Dirichlet calibration with ODIR (Off-Diagonal and Intercept Regularisation)**, which strictly generalizes Temperature Scaling ($\hat{\mu}_{\text{TempS}}$ is a special case with diagonal matrix $\frac{1}{T}I$ and zero intercept). Include as a benchmarked candidate if 3-class classwise ECE shows per-class bias.
6. **Silva Filho, T., Song, H., Perello-Nieto, M., Santos-Rodriguez, R., Kull, M., & Flach, P. (2023).** *Classifier calibration: a survey on how to assess and improve predicted class probabilities.* *Machine Learning*, 112(9), 3211–3260.  
   - Link: [arXiv:2112.10327](https://arxiv.org/abs/2112.10327)  
   - **Design takeaway:** Comprehensive reference for multiclass calibration definitions (confidence vs. classwise vs. canonical calibration), proper scoring rules, reliability diagrams, and Bayes-optimal decision thresholds under asymmetric payoffs / prior shifts.

### Calibration Behavior of Gradient-Boosted Trees
7. **Niculescu-Mizil, A., & Caruana, R. (2005).** *Predicting Good Probabilities With Supervised Learning.* ICML 2005.  
   - Link: [ICML 2005 PDF](https://www.cs.cornell.edu/~alexn/papers/calibration.icml05.crc.rev3.pdf)  
   - **Design takeaway:** Classic empirical finding that boosted trees distort raw probabilities (characteristic sigmoid distortion) and yield among the strongest probability estimates of any model family once post-hoc calibrated.
8. **Empirical Benchmark (2026).** *Classifier Calibration at Scale: An Empirical Study of Model-Agnostic Post-Hoc Calibration* (TabArena-v0.1 benchmark).  
   - Link: [arXiv:2601.19944](https://arxiv.org/html/2601.19944v1)  
   - **Design takeaway:** Evaluates post-hoc calibrators across 21 classifiers including CatBoost, XGBoost, and LightGBM, finding that naive Platt or isotonic calibration can *degrade* log-loss/Brier on modern GBDTs. Confirms that Temperature Scaling must be gated on out-of-fold proper-scoring-rule improvement over uncalibrated CatBoost rather than applied blindly.

### Financial ML Methodology & ORB Domain Baseline
9. **López de Prado, M. (2018).** *Advances in Financial Machine Learning.* Wiley.  
   - Link: [Wiley](https://www.wiley.com/en-us/shop/general-finance-investments/advances-in-financial-machine-learning-p-9781119482086)  
   - **Design takeaway:** Formalizes the **Triple-Barrier Method** (directly matching our `+1.5R` upper, `-1R` lower, and `10:30 ET` vertical barriers) and **Purged & Embargoed K-Fold CV** to eliminate temporal/overlap leakage and backtest overfitting.
10. **Zarattini, C., Barbon, A., & Aziz, A. (2024).** *A Profitable Day Trading Strategy For The U.S. Equity Market.* Swiss Finance Institute Research Paper Series 24-98.  
    - Link: [RePEc / SFI 24-98](https://ideas.repec.org/p/chf/rpseri/rp2498.html)  
    - **Design takeaway:** Reference ORB + RelVol baseline reproduced in `../orbRVOL`; useful context for why spread friction (`spread / stop_dist`) and variance-vs-direction separation (`orbRVOL/docs/paper_spec.md` §3.2d, §3.2j/k) must be explicitly audited.

---

## 8. Open Design Decisions for GPT 6.3 Astra (and Opus 5.5 Review)

1. **Data Extraction Spec (QuantConnect):** Exact historical window (e.g., 2016–2023 IS, 2024–2026 OOS), pre-market bar availability in QC for `pm_volume`/`pm_dollar_volume`/20d bucketed RVOL parity, and whether to sample only the *first* break per ticker-day or also subsequent re-breaks.
2. **Fast Local Prototype vs. Full QC First:** Whether to run a schema/pipeline smoke test on `orbScanner/data/cache/bars_stage2/` (13 sessions) + `outcomes/` first to validate train/serve feature parity before launching the QC multi-year pull.
3. **Labeling Edge Cases:** Handling same-minute ambiguity (if a single 1-min bar touches both `+1.5R` and `-1R`, conservative `-1R` tie-break or second-bar/tick check in QC), gap-through stops, and exact entry fill assumption (`ORH`/`ORL` touch vs next-quote mid/ask).
4. **Calibration Split & Recalibration Cadence:** Nested out-of-fold temperature fitting vs dedicated rolling calibration window (e.g., trailing 6–12 months) to guard against volatility-regime drift.
5. **Live Serving Architecture:** In-process Python predictor inside `orbScanner`'s live scanner loop vs local FastAPI/Unix-socket microservice, plus logging every live prediction + feature vector + realized outcome to disk for ongoing calibration monitoring.
