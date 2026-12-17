# Stage 5: Initial Zoom Out Review

- **Target:** `prob_model/OPUS_EGM_01.md` (whole file, 211 lines)
- **Date:** 2026-12-16
- **Reviewers:** `egm-zoom-out` (standard: `zoom-out-standard`) and `egm-inventive-catalyst` (Mode: REVIEW). Each ran in a fresh context with no conversation history.
- **GoldfishContext given to both:** `PREREG_2026-10-25.md`, `PREREG_2026-12-16_exits.md`, `src/orb_scanner/pipeline.py`, `src/orb_scanner/screen.py`. The trader chose this "suggested" set. The other 9 local links and all URLs were left out.
- **Failed reviewers:** none.

## Summary

| Reviewer | Verdict | Blocker | Major | Nit |
| :--- | :--- | ---: | ---: | ---: |
| Zoom Out | FAIL: revise before next stage | 1 | 6 | 3 |
| Inventive Catalyst | False compromises found (advisory) | 0 | 4 | 1 |

**Where the two reviewers agree.** Both say the historical population rebuild (contract §2) copies scanner logic into prose. They want it to call the existing code instead: `screen.coarse_screen` / `fine_screen`, the metric functions, and `run_scan --replay-mode bars` behind a point-in-time provider. See Zoom Out F4 and Catalyst F2. This is the finding with the most support.

**Where they pull in different directions.** Zoom Out F5 says to cut serving down to a ~100 ms budget, a startup check and an append-only log, and to put off operations work. Catalyst F1 and F3 propose more serving architecture: one event-driven core for both training and serving, a recorder process with a tape journal, and a B-only fallback artifact. These can be reconciled only through sequencing. Zoom Out F1 (Phase 0 feasibility first) decides whether either direction is needed yet.

## Elephant verification of code claims

I checked these reviewer claims against the repo before writing this report:

- `pipeline.py` has `make_provider` (line 35), `uses_bar_quotes` (line 100) and `_synth_quotes_from_bars` (line 44). The docstring of `_synth_quotes_from_bars` says the coarse screen is "identical in live and replay mode". **Confirmed.**
- `screen.coarse_screen(quotes, cfg)` and `fine_screen(metrics, cfg)` are pure DataFrame functions. The coarse docstring says "its only job is to shrink the priceHistory fetch list". **Confirmed.**
- `scripts/vwap_test.py:66` defines `session_vwap`. **Confirmed** that it exists. I did not check that it matches B4's formula line by line.
- `PROJECT_CONTEXT.md:17` says the scanner is "**batch, not streaming**". **Confirmed.**
- Zoom Out F8 (only `price_min` binds in coarse): `config/default.yaml` has `price_min: 5.0` (applied only in `coarse_screen`), fine gap 1.5–30%, coarse slack 0.5 (so 1.0–30.5%), coarse dollar floor $250k, and fine liquidity of 100k PM shares OR $10M. With price ≥ $5, 100k shares is ≥ $500k, so the claim holds by arithmetic. One caveat: coarse volume uses the quote's total volume, while fine `pm_volume` counts from 07:00. A narrower fine window only strengthens the claim. **Plausible; not tested on data.**
- Not checked: Catalyst F1's claim that the plan implies two separate feature builders (it is a reading of the plan text). Zoom Out F3's claim that bar-computable Base features exist for a cheap pilot. Zoom Out F2's reading of the project's earlier evidence.

---

## Part A: Zoom Out reviewer (`egm-zoom-out`)

**Verdict: FAIL. Revise before the next stage.** The problem is clear and the design is careful about leakage and causality. But it fully specifies serving, a schema freeze, release gates and secondary experiments on top of two feasibility questions that are still open. It also restates scanner logic in prose when that logic already exists as reusable code.

Extra files the reviewer read to check reuse: `README.md`, `PROJECT_CONTEXT.md` (first 150 lines), `src/orb_scanner/providers/base.py`, `src/orb_scanner/metrics/volatility.py`, parts of `scripts/live_replay.py` and `scripts/vwap_test.py`. It did not read the sibling files in `prob_model/` (SPEC, CONTRACT, VALIDATION, HANDOFF, README), because they were not supplied.

### Z1. 🔴 Blocker: Feasibility is unresolved, yet everything downstream is fully specified
**Scope:** "Implementation plan › 3. Data routes and feasibility" and "4. Local serving". Quotes: "Keep cloud computations, rows and stored models inside QC under ordinary hosted access." / "Do not assume a free cloud-to-Mac path." / "If sampled updates miss crossings, replay that same observation policy or disable the affected model."

**Rationale:** Two open questions could each make the design a dead end. The first is whether licensed, ordered tick history for 2016–2025 can legally reach the Mac and be used for a local model. If models must stay inside QC, local in-process serving does not apply. The second is whether the Schwab stream gives tick-equivalent crossings. If it conflates updates, the features and labels cannot be reproduced at serving time. The document admits both are open, yet it specifies the latency budget, artifact packaging, the 7-table schema, the release gates and maintenance. **Fix:** restructure as Phase 0 with two time-boxed checks, each with an explicit go/no-go. The first is a written data-rights and cost answer. The second is a measurement of the Schwab stream against an ordered reference. Keep downstream sections at outline level until both pass.

### Z2. 🟡 Major: No decision use or usefulness criterion
**Scope:** "Feature specification" and the intro to "Validation… plan 0.2". Quotes: "They want an on-demand forecast for a **new** trade" / "No entry threshold, trading rule or profitability claim follows from this plan." / "Do not interpret a new score as advice on an existing bracket."

**Rationale:** The document says what the forecast is but not what it changes. Nothing says what the trader does differently at p_target = 0.38 than at 0.31. The project's own record makes this matter. Every exit arm had negative mean R (`PREREG_2026-12-16_exits.md`). H2 failed (`PREREG_2026-10-25.md`). The 2026-08-17 selectability analysis found no premarket metric that ordered realised R. Every release gate checks calibration against priors, and none checks whether a decision gets better. The design also adds a long-running streaming service to a project that describes itself as "batch, not streaming". **Fix:** add one paragraph naming the decision the forecast supports. Add a minimum usefulness criterion that gates the investment, not only the release.

### Z3. 🟡 Major: A cheap go/no-go on existing data is skipped
**Scope:** "Pilot order", step 1. Quote: "Use existing board/bar caches for scanner joins, time conventions, OR, event counts and fixtures. They cannot establish historical tick order, quoted spread or full RVOL history."

**Rationale:** Nothing is learned until tick data is bought or authorised. The 72 archived boards, the minute bars, `scripts/live_replay.py` and `scripts/exit_test.py` could support a first check now. Score the time-and-side prior against a small logistic model on bar-computable Base features. Use entries after the first minute, and bound the ambiguous first-minute cases both ways, which the design already specifies. If even the optimistic bound shows no gain over time-and-side, especially on q = target vs stop, the tick-data project is not worth starting.

### Z4. 🟡 Major: Reinventing the wheel in the population rebuild
**Scope:** "Event and data contract 0.2 › 2. Reconstruct the population". Quotes: "Match pipeline and ATR implementation… recurse A ← (13A + TR)/14" / "Replicate PM RVOL…" / "Mirror coarse and fine screens with default thresholds… Require price ≥$5, absolute coarse gap 1–30.5%…"

**Rationale:** The scanner logic already exists as pure DataFrame functions behind a provider interface: `metrics/volatility.atr`, `metrics/rvol.build_pm_profile` / `time_bucketed_rvol`, `metrics/gap.gap_pct`, `metrics/liquidity.liquidity`, `screen.coarse_screen` / `fine_screen`, `mcal.trading_sessions` / `prior_session`, `cache.pm_bars_through`, and the `BarProvider` / `FundamentalsProvider` interfaces in `providers/base.py`. `run_scan --replay-mode bars` already rebuilds the board from bars. Re-specifying these in prose, including literal thresholds from `config/default.yaml`, creates a second copy that drifts as soon as the config changes. **Fix:** write a historical provider over the licensed data and call the existing functions. Replace only the universe step with a point-in-time version, since `build_universe` uses today's caps. Point to `config/default.yaml` instead of copying numbers. One check is needed: that the authorised environment can import `orb_scanner`, which depends on pandas and pandas_market_calendars.

### Z5. 🟡 Major: Premature optimisation and operations in serving
**Scope:** "4. Local serving" and "5. Decision gates › Maintenance". Quotes: "p95 ≤5 ms and p99 ≤10 ms from keydown… Benchmark at least 10,000 replays including a simultaneous board burst." / "Promote atomically between sessions with rollback." / "Monitor queue loss, lags… NLL and calibration by week and trailing 60 sessions."

**Rationale:** A person pressing a hotkey cannot tell 5 ms from 100 ms. The document itself says "A fast model cannot remove feed delay" and accepts a 1-second-old trade. One CatBoost prediction on about 11 floats takes microseconds. The 5 ms target drives several choices: thread warming, the ban on file reads, async logging, out-of-order buffering and the burst benchmark. Atomic promotion and rollback, golden I/O files, restart-replay, weekly drift dashboards and monthly or quarterly challenger cycles are operations for a model that has not yet beaten a prior. **Fix:** set a perceptual budget (for example, under 100 ms), a minimal startup check (model hash, class order, feature order) and an append-only log. Defer promotion, rollback, drift monitoring and maintenance until the shadow gate passes.

### Z6. 🟡 Major: Secondary calibration experiments have no decision attached
**Scope:** "3. Independent calibration", second and third bullets. Quotes: "Secondary refinement stopping experiment…" / "Secondary ODIR Dirichlet comparator… Neither secondary experiment can replace the primary model without a new review."

**Rationale:** By the document's own wording, these experiments cannot change the shipped model. Yet they add data splits (Jul–Sep / Oct–Dec of the tuning half-year, H1/H2 of the calibration year with buffers), penalty grids and reporting. **Fix:** drop both. Keep the single comparison of temperature scaling against T = 1, and revisit only if calibration fails in shadow.

### Z7. 🟡 Major: Detail frozen too early; no component or data-flow view
**Scope:** "Event and data contract 0.2". Quote: "All schema names and feature order below are proposed for freeze after review." Related details sit throughout "Local serving" and "What to report": a sum-to-one check within 1e−9, a log T search over [−4, 4], clipping at 1e−15, bootstrap seed 42 with 2,000 replicates, "rightmost endpoint included", the JSON field list and per-column Parquet types.

**Rationale:** Freezing 7 tables, a ~30-field event row and a wire format before the feasibility pilot gets the order backwards, because the pilot will change them. The document has no high-level view of where event rows are built (QC or local), where training runs, how the artifact reaches the worker, how the Schwab adapter, hotkey, display and log connect, or where labels are joined later. **Fix:** add a component diagram and move numeric tolerances and field lists to an appendix. Defer the freeze until after pilot step 2.

### Z8. 🟢 Nit: The historical coarse stage is redundant
**Scope:** "2. Reconstruct the population", coarse/fine bullet. Quote: "Mirror coarse and fine screens… Record attrition per step."

**Rationale:** Coarse exists only to shrink the fetch list. In a historical replay on the same PM bars, the fine gap band (1.5–30%) sits inside the coarse band (1–30.5%). At $5 or more, 100k shares clears the $250k coarse floor. Only `price_min ≥ $5`, which is applied in coarse alone, actually binds. **Fix:** apply the price floor plus the fine screen, and drop the separate historical coarse stage. (See the verification section above.)

### Z9. 🟢 Nit: The VWAP definition already exists
**Scope:** Feature B4. Quote: "`vwap_distance`… W is Σ[(high + low + close)/3 × volume] / Σvolume on completed RTH minutes from 09:30 to b"

**Rationale:** `scripts/vwap_test.py::session_vwap` already implements a typical-price VWAP anchored at 09:30. Reuse it, or move it into a shared module.

### Z10. 🟢 Nit: Three documents joined together, with duplication
**Scope:** The whole document. Quotes: "The model is CatBoost MultiClass with independently tested temperature scaling." (Feature specification) vs "Candidate must beat… full logistic regression" (Decision gates).

**Rationale:** The file reads as three documents: the spec, "Event and data contract 0.2" and "Validation… plan 0.2". The feature list appears twice. The §1 worked example repeats the fixture rows. "Do not change either existing preregistration" appears more than once. The spec fixes CatBoost before the gate that requires it to beat logistic regression; it should say "a calibrated multiclass model, with CatBoost as the leading candidate". Merging the duplicates shortens the file and prevents sections from contradicting each other.

**Credit (no action needed):** pre-break forecasts, managing an existing position, board size, catalyst grades, VIX and news are correctly put off. Leaving the scanner and both preregistrations untouched, and not bringing back retired filters, is sound scope control.

---

## Part B: Inventive Catalyst reviewer (`egm-inventive-catalyst`)

All findings are advisory. The reviewer treated the QuantConnect data-rights limit (§3) and the fact that feed delay cannot be removed (§4) as fixed external constraints, not contradictions, and did not report them.

### C1. 🟡 Major: Training and serving parity is policed by tests instead of guaranteed by design
**Scope:** "Implementation plan, §3 Pilot order (step 2)" and "§4 Local serving". Quotes: "Test identical inputs in both feature builders." / "assemble the ordered numeric vector using the shared causal transformer".

**False compromise:** The transformer is called "shared", but the plan assumes two builders: a batch historical one and an incremental live one. A 1e-9 parity test keeps them in line. Step 4 adds a third parity problem: Schwab conflation must be "replayed" in history, or the model disabled. The cost grows with each feature and is worst for the hardest state: Q1–Q4 excursion counting, flicker re-arming, as-of quotes, and receipt time vs market time.

**Proposed resolution (Inversion + Intermediary):** make the live worker's event-driven core the only implementation. Historical rows then come from the same core, driven by a recorded or vendor tape through a feed adapter, in arrival order, with an injected clock. The every-second candidate grid (Validation §2) becomes synthetic keydown calls on the same handler. Put the observation policy (conflation, stale-update rules, receipt-latency assumption) in the adapter as an explicit, versioned layer. Parity then holds by construction, and the 1e-9 test shrinks to an adapter-equivalence check.

**Secondary liabilities:** per-event Python replay is much slower than vectorised batch builds, so multi-year history needs session-level parallel workers inside the authorised environment. The core must be strictly deterministic (no wall-clock reads, no hidden I/O). Labels look forward and still need a separate vectorised path, so one smaller parity boundary remains. Packaging the core for QC/LEAN adds a deployment artifact.

### C2. 🟡 Major: The scanner is rebuilt from prose instead of reused
**Scope:** "Event and data contract 0.2, §2 Reconstruct the population". Quotes: "Mirror [coarse and fine screens] with [default thresholds]" / "Match [pipeline] and [ATR implementation]".

**False compromise:** describing the scanner again in prose (ATR recursion, PM RVOL interpolation, gate bounds, seven-day universe cadence) creates a second copy that can drift silently. `pipeline.py` already has a provider seam (`make_provider`) and a bar-replay path (`uses_bar_quotes`, `_synth_quotes_from_bars`), written "so the coarse screen is identical in live and replay mode".

**Proposed resolution (Intermediary):** add a point-in-time historical Provider and universe adapter backed by licensed history. Generate 08:50 reference boards with `run_scan --replay-mode bars`, pinned to a commit and `config_hash`. At minimum, import the existing screen, metric and ATR functions. The written spec then becomes a checklist of acceptance fixtures.

**Secondary liabilities:** `build_universe` and the cache are not point-in-time aware (current provider, wall-clock refresh). They need an injected clock and an injected universe source, which is a change to production code. The training population becomes tied to scanner versions, so the pin must be enforced. Bar replay fetches minute bars for the whole universe each session (the pipeline estimates about symbols/110 minutes on Schwab). That cost has to be re-budgeted per vendor, and the scanner has to run inside the authorised environment.

*(Overlaps Z4. Treat them as one action item.)*

### C3. 🟡 Major: A restart or stream gap loses the session, and no durable tape exists
**Scope:** "Implementation plan, §4 Local serving". Quotes: "Restore state after restart only with verified complete replay." / "If a missing earlier observation could change the current state, suppress the score."

**False compromise:** per-symbol state lives only in one process's memory. The async log records decisions, vectors and scores, not the raw stream. A crash, restart or short gap at 09:45 can disable B+Q for every affected symbol for the rest of the window, and Q1–Q3 cannot be rebuilt from minute bars. The B-only model is trained and evaluated, but only as a comparator, never as a validated degraded mode.

**Proposed resolution:** (1) Extraction + Cheap Dispensables: a separate recorder process is the only stream consumer. It writes an append-only, sequence-numbered tape journal with explicit gap markers. The scorer is disposable and rebuilds state by replaying the journal. This supplies the source that "verified complete replay" requires. (2) Beforehand Cushioning: when only Q-state is uncertain, serve a separately validated B-only artifact with its own `model_id` and reason. Backfill B's minute-bar inputs from REST history in the background.

**Secondary liabilities:** keeping a journal must stay within Schwab feed rights, and it needs storage and rotation. The recorder can die too, so gaps must still be shown. The extra IPC hop adds latency. The fallback artifact needs its own release gates and shadow evidence, which roughly doubles validation. The display must make a degraded forecast impossible to mistake for a full one.

*(Conflicts with Z5. See the Summary.)*

### C4. 🟢 Nit: The deployed base model is always 12–24 months stale
**Scope:** "Validation, §3 Independent calibration" and "§5 Decision gates (3)". Quotes: "Never refit the tree model after estimating T." / "reserving the last 12 complete months for calibration".

**False compromise:** "T belongs to exactly one base fit" is treated as a law. As a result, the deployed tree never sees the latest 12 months. Avoiding leakage does not require a stale base. A T estimated on base k's forward predictions can be applied to a base refit on the calibration year without leakage. Whether T transfers is an empirical question the document never asks.

**Proposed resolution (Preliminary Action; calibration as a versioned sidecar):** inside the four development folds, pre-register a T-transfer test. Keep the same hyperparameters and tree count, refit the base through the calibration window, apply the transferred T, and fix NLL and ECE tolerances in advance. If it passes, deploy the recent base with the transferred T. If it fails, keep the current scheme.

**Secondary liabilities:** one more pre-registered experiment and a lineage field. Transfer can break under regime shifts (2020). The deployed configuration loses its own held-out calibration estimate, so the 60-session shadow gate carries more weight.

*(Pulls against Z6, which says to cut secondary calibration experiments.)*

### C5. 🟡 Major: Real-press evidence is too thin to settle the gates
**Scope:** "Validation, §2 Fixed comparisons" and "§5 Decision gates (3)". Quote: "A well calibrated grid does not establish calibration on Kyle's choices."

**False compromise:** there are two sources of evidence. One is plentiful but the wrong population: the uniform every-second grid. The other is the right population but small: about 60 sessions of presses. Live display depends almost entirely on the small one. So the per-class ±0.05 and paired-NLL gates will likely be inconclusive, especially in the later-break and opposite-side slices, which are the use case this feature exists for.

**Proposed resolution (Blessing in Disguise):** treat the shadow press log as data on how presses happen. Fit a simple press-propensity model on observed state: delay since crossing, break number, side, extension, time left. Reweight the grid evaluation toward that distribution as a high-sample diagnostic. The real-press gates stay the deciding evidence, unchanged. Use the reweighted grid to target diagnostics and to flag slices with too little support early.

**Secondary liabilities:** this assumes the logged features explain presses, but Kyle also watches the tape and order book, so the bias can go undetected. Importance weights need clipping and an effective-sample-size report. Fitting propensities and gating on the same shadow window reuses evidence. It must stay diagnostic, consistent with "Any refit using presses requires a new forward window".

---

## Traceability

| Item | Source findings | Severity | Notes |
| :--- | :--- | :--- | :--- |
| Phase 0 feasibility gate | Z1 | 🔴 | Decides whether Z5/C1/C3 apply yet |
| State the decision use and a usefulness gate | Z2 | 🟡 | |
| Bar-data go/no-go before buying ticks | Z3 | 🟡 | |
| Reuse scanner code for the population rebuild | Z4, C2, Z8 | 🟡 | Both reviewers; Z8 is a corollary |
| Serving scope: cut it (Z5) or harden it (C1, C3) | Z5, C1, C3 | 🟡 | Conflict; settle after Z1 |
| Calibration experiments: cut (Z6) or add T-transfer (C4) | Z6, C4 | 🟡 / 🟢 | Conflict |
| Component view; defer the schema freeze | Z7, Z10 | 🟡 / 🟢 | |
| Press-propensity reweighting as a diagnostic | C5 | 🟡 | |
| Reuse `session_vwap` | Z9 | 🟢 | |
