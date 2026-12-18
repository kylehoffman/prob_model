# ORB probability model · Director status

**December 17, 2026, evening ET · Phase 0 · Priorities 7–10 complete**

Proceed with the first paired morning and an offline acquisition planner. Keep actual scanner boards and their original ATR as the research cohort. No model is approved for live display. The two outstanding questions are whether the live feed reproduces the decision state and whether current features improve target-versus-stop discrimination.

## Current decisions

| Workstream | Evidence and decision |
|---|---|
| [Alpaca Basic](ALPACA_CHECK.md#support-update) | Kyle reports approval for personal historical training and local inference with Schwab inputs for manual trading. Keep the replies. Other providers and indefinite retention require separate consideration. |
| [Observation](task2/DIRECTOR_2B.md) | Offline comparison accepted. Zero of five usable mornings and zero genuine presses. Keep current side and extension separate from ambiguous crossing history. |
| [Signal study](task3/REPORT.md) | On 482 evaluation rows, about 91% of the overall log-loss gain came from expiry. Target-versus-stop improvement remains unproven. Stop tuning the minute proxy. |
| [Historical membership](task4/P4_P5.md) | Provisional recovery of 711/886 prior passes. False additions remain unknown. Preserve recorded boards. |
| [Priority 6](task4/p6/REPORT.md) | Stage A complete. Await a verified VM refresh. The [rehearsal](task4/P6_DIRECTOR_REVIEW.md) selected only 27/1,136 existing members. Report operational coverage and budget deferrals separately from valuation failures. |
| [Priority 7](task4/p7/REPORT.md) | Sharadar is a conditional stock reference candidate. Resolve vintage, coverage and retention questions first. No subscription decision. |
| [Priority 8 · Workhorse](task4/p8/REPORT.md) | Complete. All 8 offline tests passed independently. Of 27 conventional ETF appearances, 8 had timely SEC class counts and cleared $10B using cached Schwab prices. The remaining 19 lacked fresh counts. Sponsor histories covered 7, with 12 distinct appearances across both sources. Publication timing is unverified for sponsor data. Keep the 30 trust appearances separate and retain the 711/886 SIP planning estimate. |
| [Priority 9 · Primary implementer](task4/p9/DESIGN.md) | **Complete for design and offline proof.** All 11 tests passed independently. The synthetic run processed 30,000 rows across three pages. It demonstrates local recovery and cache behavior. Real feed throughput, power-loss recovery and concurrent writers remain unverified. Use the [schema](task4/p9/SCHEMA.md) and [cost scenarios](task4/p9/COSTS.md) as planning inputs. |
| [Priority 10 · Director](priority10/REPORT.md) | Statistical planning complete. The [draft protocol](priority10/PREREGISTRATION.md) needs approval before outcome analysis. The central simulated press scenario and replay scenario exceed the proposed budget. No real demand estimate exists. |

## Next steps

1. **Astra, Friday December 18 around 08:35 ET · [Task 2C](TASK_2C_FIRST_MORNING.md).** Confirm the official VM scan is available locally after its scheduled 08:50 run, bearer freshness, permissions and exclusive stream availability. Aim for launch by 09:05. Subscription must finish before 09:30. Stay through the delayed check after 10:45. Return the first report before repeating. A missed, partial or live-only session needs its own status.
2. **Priority 6 operator, after 09:20 ET.** Preserve the official VM benchmark as directed in the [resume instructions](task4/p6/REPORT.md). No scan or forced refresh. A dated CSV alone is insufficient. If the build is stale, retain the checkpoint and wait for the next eligible session. Only after verified capture, noon ET and an idle live pilot, run preparation, prediction and comparison in order.
3. **Primary implementer, offline when available.** Build the read-only scan-to-request planner suggested by Priority 9. Start with synthetic boards. Test dated symbol mappings, calendar warmups, deduplication and missing reasons. Return counts and estimated request windows only. No downloads. Protect the morning assignment.
4. **Director, after observation discovery.** Review live support and tolerances before finalizing the [statistical proposal](priority10/PREREGISTRATION.md). Resolve the utility threshold, precision, feasible time budget and blinded sizing plan before comparative outcomes. A five-morning grid cannot establish real hotkey demand.
5. **Director, next reference check.** Require dated ETF class units and split alignment in any vendor pilot. XBI cleared the floor using exploratory sponsor data. Both SOXX appearances remain unresolved under the strict ETF rule. Recheck the eight SEC-covered rows on the original SIP basis before adding any to planning coverage. Preserve the frozen Priority 6 test unchanged. No purchase recommended.

After Gate A, measure one quiet, one typical and one busy archived board under a bounded budget. Record actual pages, bytes, elapsed time, peak storage and missing paths. A separate fresh universe test is necessary for broad historical expansion. Hold decade-scale downloads, model fitting and live display. Rerun Stage 5 after the evidence is integrated into v0.3. Keep Stage 6 paused.
