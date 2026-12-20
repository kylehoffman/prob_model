# ORB probability model · Director status

**December 20, 2026 · Phase 0 · F2 accepted for synthetic replay, F3 next**

Task 2F passed director review. The new observer grant returned HTTP 200 on the preferences request. Both SPY subscriptions delivered data in Task 2G. Clean shutdown remains unverified. The synthetic acquisition planner passed offline review. Keep actual scanner boards and their original ATR as the research cohort. No model is approved for live display. The two outstanding questions are whether the live feed reproduces the decision state and whether current features improve target-versus-stop discrimination.

## Current decisions

| Workstream | Evidence and decision |
|---|---|
| [Alpaca Basic](ALPACA_CHECK.md#support-update) | Kyle reports approval for personal historical training and local inference with Schwab inputs for manual trading. Keep the replies. Other providers and indefinite retention require separate consideration. |
| [Observation](task2/DIRECTOR_2F_2026-12-18.md) | December 17 missed, December 18 startup failed at user preferences. The later preferences diagnostic passed. [Task 2G](task2/REPORT_2G.md) completed a 60-second SPY capture after explicit observer renewal. The cleanup check failed. Zero of five usable mornings and no genuine presses recorded. |
| [Signal study](task3/REPORT.md) | On 482 evaluation rows, about 91% of the overall log-loss gain came from expiry. Target-versus-stop improvement remains unproven. Stop tuning the minute proxy. |
| [Historical membership](task4/P4_P5.md) | Provisional recovery of 711/886 prior passes. False additions remain unknown. Preserve recorded boards. |
| [Priority 6](task4/p6/REPORT.md) | [December 18 VM benchmark sealed at 09:20 ET](task4/p6/REPORT.md). At noon the roster and first SEC submissions index arrived. The first SEC filing document returned HTTP 403. Prediction and comparison are pending. The [rehearsal](task4/P6_DIRECTOR_REVIEW.md) selected only 27/1,136 existing members. Report operational coverage and budget deferrals separately from valuation failures. |
| [Priority 7](task4/p7/REPORT.md) | Sharadar is a conditional stock reference candidate. Resolve vintage, coverage and retention questions first. No subscription decision. |
| [Priority 8 · Workhorse](task4/p8/REPORT.md) | Complete. All 8 offline tests passed independently. Of 27 conventional ETF appearances, 8 had timely SEC class counts and cleared $10B using cached Schwab prices. The remaining 19 lacked fresh counts. Sponsor histories covered 7, with 12 distinct appearances across both sources. Publication timing is unverified for sponsor data. Keep the 30 trust appearances separate and retain the 711/886 SIP planning estimate. |
| [Priority 9 · Primary implementer](task4/p9/DESIGN.md) | **Complete for design and offline proof.** The storage proof passed 11 tests. The [offline planner](task4/p9/planner/REPORT.md) passed 11 more. Its two synthetic boards required 234 distinct windows for 412 uses. The 178 repeats were minute windows. No provider pages were read. It demonstrates local recovery and cache behavior. Real feed throughput, power-loss recovery and concurrent writers remain unverified. Use the [schema](task4/p9/SCHEMA.md) and [cost scenarios](task4/p9/COSTS.md) as planning inputs. |
| [Priority 10 · Director](priority10/REPORT.md) | Statistical planning complete. The [draft protocol](priority10/PREREGISTRATION.md) needs approval before outcome analysis. The central simulated press scenario and replay scenario exceed the proposed budget. No real demand estimate exists. |
| [Priority 11 · Director integration](priority11/integration/REPORT.md) | **Original synthetic run, superseded by H2.** 14,208 generated presses, 419 unknown labels and 7,124 held-out scores under the old coverage rule. Raw CatBoost retained T = 1. Warm feature computation plus scoring took 0.080 ms at p95. No real-data performance or end-to-end display claim. |
| [Priority 12 · Independent review](reviews/12/REPORT.md) | Accepted. Synthetic first-press stops explain the apparent directional gain. Later-break performance remains unproven. |
| [Priority 15 · Offline reporting](priority15/REPORT.md) | Accepted after [director corrections](DIRECTOR_12_15.md). 41 tests passed. Gate A remains 0/5. |
| [H2 · Director review](priority11/labels/DIRECTOR_H2.md) | Accepted offline. All 10,625 hits preserved. The 3,164 former unresolved labels lacked cutoff coverage. The original replay now blocks fitting. |
| [H1 · Director review](priority11/h1/DIRECTOR_H1.md) | Six synthetic runs reproduced. Both later-break harm vetoes worked. Four other runs held. |
| [M3 · Director review](priority11/m3/DIRECTOR_M3.md) | Accepted offline. Selective missing labels reversed the observed later-break result. The sensitivity check flagged possible harm. All arms remain on hold. |
| [M4 · Director review](priority11/model/DIRECTOR_M4.md) | Accepted offline. Source policy mismatch blocks scoring. Six prediction arrays reproduced. |
| [M5 · Director review](priority11/DIRECTOR_M5.md) | Checked synthetic RVOL histories accepted. Generic joins allow omission. L9 rejects missing evidence. F2 covers recomputation of actual participation values. |
| [L9 · Director review](priority11/l9/DIRECTOR_L9.md) | Offline rehearsal reproduced. Independent review identified release controls and custody work. |
| [M6 · Named feature inputs](priority11/model/REPORT_M6.md) | Implemented. All six prediction arrays reproduced. H1, M3 and L9 decisions unchanged. |
| [Post-L9/M6 review](DIRECTOR_POST_L9_M6.md) | Accepted with F6 cutoff correction. F2 and F3 reproduced. Market fitting held. |
| [F2 · Director review](priority11/l9/DIRECTOR_F2.md) | Independent RVOL reconstruction accepted for generated L9. All 6,025 prediction pairs matched. The planted later-break harm and three M3 holds remain detectable. Independent prediction verification is still missing. |

## Next steps

**December 20.** Astra can start the [F3 → F5 → F4 release work](F3_F5_F4_RELEASE_PRIMARY.md) offline now. Verify both probability triples before exposing outcomes, isolate outcome storage and record the statistical verdict. Repeat independent review afterward. L7 retry handling is still needed before genuine key capture. Monday’s observation is independent.

**December 18 · [2I accepted](task2/DIRECTOR_2I_2026-12-18.md).** 267 offline tests passed and both fixtures matched. Monday’s handoff now includes press diagnostics. The [director review](DIRECTOR_12_15.md) closes both reports.

**December 18 · [2H director review](task2/DIRECTOR_2H_2026-12-18.md) accepted.** All 259 Task 2 tests passed and both fixtures matched. Friday’s [SPY check](task2/REPORT_2G.md) delivered both services but failed the shutdown check. The cause remains unknown. No further Friday probe.

1. **Observer owner and Kyle.** Follow [Monday’s handoff](morning/2026-12-21/01_DUAL_APP_OBSERVATION.md) starting at 08:35 ET on December 21. Require separate authorization for the session and delayed comparison, fresh grants, a valid board and confirmed exclusive access. Review the new shutdown evidence separately from capture quality.
2. **Priority 6 operator.** Preserve the sealed benchmark and request ledger. Follow the [resume instructions](task4/p6/REPORT.md) only after SEC archive access is restored. The denial does not block synthetic work.
3. **Director.** Review the first dual-app session before another attempt. December 21–23 remain in the runner. December 28–29 are proposed replacement sessions requiring a reviewed guard change.
4. **Director, after observation discovery.** Review live support and tolerances before finalizing the [statistical proposal](priority10/PREREGISTRATION.md). Resolve the utility threshold, precision, feasible time budget and blinded sizing plan before comparative outcomes. A five-morning grid cannot establish real hotkey demand.
5. **Director, next reference check.** Require dated ETF class units and split alignment in any vendor pilot. XBI cleared the floor using exploratory sponsor data. Both SOXX appearances remain unresolved under the strict ETF rule. Recheck the eight SEC-covered rows on the original SIP basis before adding any to planning coverage. Preserve the frozen Priority 6 test unchanged. No purchase recommended.

After Gate A, measure one quiet, one typical and one busy archived board under a bounded budget. Record actual pages, bytes, elapsed time, peak storage and missing paths. A separate fresh universe test is necessary for broad historical expansion. Hold decade-scale downloads, fitting on market outcomes and live display. Rerun Stage 5 after the evidence is integrated into v0.3. Keep Stage 6 paused.
