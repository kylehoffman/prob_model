# Priority 6 director review · December 17, 2026

**Keep the [frozen pilot](p6/PLAN.md) intact. Treat its first block as an operational test.** All three manifests verified and all 13 tests passed. The December 11 offline replay reproduced 176 coarse and 13 final passes with zero flag differences. It used archived inputs, including 30 incomplete fine rows. No new refresh or remote service was accessed.

## What the sampling budget permits

The [offline capacity check](p6_capacity.py) joins the December 11 roster classification to the archived December 11 membership by normalized symbol. It uses the same roster as its own prior, as in rehearsal. Counts are optimistic upper bounds assuming perfect identity, shares, actions, prices and classification for every selected symbol. They are neither measured recall nor forecasts for the next refresh.

| Cumulative rows eligible for investigation | Universe / 1,136 | Coarse / 176 | Final / 13 |
|---|---:|---:|---:|
| Frozen primary block | 27 | 12 | 2 |
| Also process all deferred stocks | 911 | 171 | 12 |
| Also resolve all deferred funds | 1,134 | 176 | 13 |

Of 141 selected listings, only 27 overlapped the archived universe. The other 114 are important tests of possible additions. The 1,109 out-of-scope scanner members comprise 884 budget deferrals, 223 unsupported funds and two missing roster keys. These categories must remain separate from failures of the valuation method.

Even complete deferred stock processing would top out at 80.2% universe recall here. Reaching 95% requires at least 1,080 matches, hence at least 169 more beyond the 911 stock and reviewed routes. Under a fixed roster this requires 169 of the 223 funds even if every stock check succeeds. It would still leave the independent eligible-listing resolution requirement to test.

## Next actions

1. Keep [Task 2C](../TASK_2C_FIRST_MORNING.md) separate. Its runner reads a local CSV. Confirm the official VM morning board is available on the Mac before observer startup. The later Priority 6 snapshot cannot supply it in time.
2. Follow the [Priority 6 resume commands](p6/REPORT.md) after 09:20 ET on December 18. The VM capture reads committed files. It does not request a Schwab stream. Use the verified refresh date, preserve stale checkpoints and wait until after noon and an idle live pilot for provider work. The local tools and SSH files are present. Remote access remains untested.
3. Before spending quota on additional blocks, scope a dated ETF class-level shares source against earlier boards, especially near $10B and around splits. Require publication timestamps, listed-unit identifiers and split basis. Keep series net assets separate. If comprehensive data is infeasible, propose an explicit narrower population and quantify lost actual opportunities before adopting it.
4. For a future independent test, distinguish roster-wide feasibility from estimation quality. Predeclare a separate probability sample stratified by instrument type and an independent pre-refresh size proxy, with selection probabilities and uncertainty. Use full enumeration to claim exact membership. Do not use the target to select symbols, tune rules or infer anything about unresolved names.

Reproduce from the scanner root with `.venv/bin/python -B prob_model/task4/p6_capacity.py`. The script reads only the older fixtures. No changes to the sealed implementation.
