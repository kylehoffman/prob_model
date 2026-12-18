# ORB probability model · Director status

**December 18, 2026, morning ET · Phase 0 · Priorities 7–10 complete**

Task 2F passed director review. The new observer grant returned HTTP 200 on the preferences request. Streaming access remains unverified. The synthetic acquisition planner passed offline review. Keep actual scanner boards and their original ATR as the research cohort. No model is approved for live display. The two outstanding questions are whether the live feed reproduces the decision state and whether current features improve target-versus-stop discrimination.

## Current decisions

| Workstream | Evidence and decision |
|---|---|
| [Alpaca Basic](ALPACA_CHECK.md#support-update) | Kyle reports approval for personal historical training and local inference with Schwab inputs for manual trading. Keep the replies. Other providers and indefinite retention require separate consideration. |
| [Observation](task2/DIRECTOR_2F_2026-12-18.md) | December 17 missed, December 18 startup failed at user preferences. The later dual-app diagnostic passed. Zero of five usable mornings and no genuine presses recorded. Keep current side and extension separate from ambiguous crossing history. |
| [Signal study](task3/REPORT.md) | On 482 evaluation rows, about 91% of the overall log-loss gain came from expiry. Target-versus-stop improvement remains unproven. Stop tuning the minute proxy. |
| [Historical membership](task4/P4_P5.md) | Provisional recovery of 711/886 prior passes. False additions remain unknown. Preserve recorded boards. |
| [Priority 6](task4/p6/REPORT.md) | [December 18 VM benchmark sealed at 09:20 ET](task4/p6/REPORT.md). Independent reconstruction awaits noon ET. The [rehearsal](task4/P6_DIRECTOR_REVIEW.md) selected only 27/1,136 existing members. Report operational coverage and budget deferrals separately from valuation failures. |
| [Priority 7](task4/p7/REPORT.md) | Sharadar is a conditional stock reference candidate. Resolve vintage, coverage and retention questions first. No subscription decision. |
| [Priority 8 · Workhorse](task4/p8/REPORT.md) | Complete. All 8 offline tests passed independently. Of 27 conventional ETF appearances, 8 had timely SEC class counts and cleared $10B using cached Schwab prices. The remaining 19 lacked fresh counts. Sponsor histories covered 7, with 12 distinct appearances across both sources. Publication timing is unverified for sponsor data. Keep the 30 trust appearances separate and retain the 711/886 SIP planning estimate. |
| [Priority 9 · Primary implementer](task4/p9/DESIGN.md) | **Complete for design and offline proof.** The storage proof passed 11 tests. The [offline planner](task4/p9/planner/REPORT.md) passed 11 more. Its two synthetic boards required 234 distinct windows for 412 uses. The 178 repeats were minute windows. No provider pages were read. It demonstrates local recovery and cache behavior. Real feed throughput, power-loss recovery and concurrent writers remain unverified. Use the [schema](task4/p9/SCHEMA.md) and [cost scenarios](task4/p9/COSTS.md) as planning inputs. |
| [Priority 10 · Director](priority10/REPORT.md) | Statistical planning complete. The [draft protocol](priority10/PREREGISTRATION.md) needs approval before outcome analysis. The central simulated press scenario and replay scenario exceed the proposed budget. No real demand estimate exists. |

## Next steps

1. **Observer owner and Kyle.** [Task 2F](task2/DIRECTOR_2F_2026-12-18.md) passed 147 tests and both fixtures. The observer grant returned HTTP 200 after the scanner grant's earlier 401. Both one-request authorizations are spent. For Monday, December 21, follow the [dual-app observation instructions](task2/REPORT_2F.md#3-separate-session-authorization-and-confirmed-exclusive-streamer-access) after separate authorization, fresh local checks and confirmation of exclusive streamer access. Verify metadata, login, both subscriptions and feed continuity during that session.
2. **Priority 6 operator, after noon ET.** Capture succeeded. Once the exact-date roster is available and the live pilot is idle, follow the [resume instructions](task4/p6/REPORT.md) for preparation, prediction lock and comparison. Preserve the sealed target.
3. **Director.** Review the first dual-app session before another attempt. December 21–23 remain in the runner. December 28–29 are proposed replacement sessions requiring a reviewed guard change.
4. **Director, after observation discovery.** Review live support and tolerances before finalizing the [statistical proposal](priority10/PREREGISTRATION.md). Resolve the utility threshold, precision, feasible time budget and blinded sizing plan before comparative outcomes. A five-morning grid cannot establish real hotkey demand.
5. **Director, next reference check.** Require dated ETF class units and split alignment in any vendor pilot. XBI cleared the floor using exploratory sponsor data. Both SOXX appearances remain unresolved under the strict ETF rule. Recheck the eight SEC-covered rows on the original SIP basis before adding any to planning coverage. Preserve the frozen Priority 6 test unchanged. No purchase recommended.

After Gate A, measure one quiet, one typical and one busy archived board under a bounded budget. Record actual pages, bytes, elapsed time, peak storage and missing paths. A separate fresh universe test is necessary for broad historical expansion. Hold decade-scale downloads, model fitting and live display. Rerun Stage 5 after the evidence is integrated into v0.3. Keep Stage 6 paused.
