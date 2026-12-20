# M6 · Named model inputs · December 20, 2026

**Implemented for generated replays and offline scoring.** The two Priority 12 counterexamples were an unlabeled array with transposed opening and minute participation, and a strict-arm prefix containing a count in place of extension. Both now fail at the named input boundary even with a matching policy token.

## Contract

- [The current-arm adapter](fields.py) requires a successful CurrentState at the request clock. It constructs named values from the clock, opening edges, ATR, side, VWAP, volume components and extension. It checks the result against the complete original vector. A substituted observer order, strict State or incomplete observation fails before a request is emitted. No change to the live Task 2 engine.
- The synthetic draw producer uses explicit names. The [join and vector checks](data.py) require exactly eight names, reject positional lists and tuples, validate numeric domains, and materialize an immutable named tuple in registered order. Dictionary insertion order and canonical JSON key sorting cannot change matrix order. M3 and L9 reconstitute that type from names. The scorer accepts a dictionary and the independent producer token. Failures return unavailable without caching a previous triple.
- [The policy](policy.py) binds the producer code and named-object-v1 format. The artifact is p11-bound-v3, with policy p11-policy-v3. Rebuild old synthetic artifacts. Class order, numeric column order, fitted settings, labels and decision rules remain unchanged. The original hand example remains archival. Its explicit ordered header is used only in fixture tests. The historical Priority 12 hazard probe intentionally describes the old behavior.
- A caller can still misrepresent one valid number under another valid name. The producer comparison catches disagreement between the engine vector and its named quantities. No token or schema can authenticate a falsely labeled external source. Keep the actual producer and input provenance inside independent review.

## Verification

From the scanner root, use the disposable environment in the [L9 report](../l9/REPORT_L9.md). Set PYTHONPATH to src:. and use a fresh scratch directory. The L9 code registration changes when Python code changes. Do not edit the implementation while the rehearsal is running.

```sh
p=prob_model/priority11
work=$(mktemp -d /tmp/p11m6.XXXXXXXX)
export PYTHONPATH=src:.
"$py" -B -m pytest -q -p no:cacheprovider "$p"
"$py" -B -m prob_model.priority11.check_example
"$py" -B -m prob_model.priority11.integration.run > "$work/fixtures.json"
"$py" -B -m prob_model.priority11.h1.run "$work/h1"
"$py" -B -m prob_model.priority11.h1.tables "$work/h1" > "$work/appendix"
cmp "$work/appendix" "$p/h1/APPENDIX.md"
"$py" -B -m prob_model.priority11.m3.run "$work/m3"
diff -rq "$p/m3/results" "$work/m3"
"$py" -B -m prob_model.priority11.l9.run > "$work/l9.json"
```

The full Priority 11 suite passed 229 tests and 20 subtests. All 459 warnings were calendar-library pandas weekday deprecations. The hand example passed. The [M4 matrix check](REPORT_M4.md) reproduced all six locked and diagnostic prediction arrays, with combined digest 39bf50f0bd78e5fb5d74f06b767b3a6dcec7b2c44c38001be76784bc97d5895f. H1's appendix and all 13 M3 files matched byte for byte. Fresh L9 runs before and after M6 matched on both development and final objects, including the H1 harm veto and three M3 holds. The registration and file commitments necessarily change. Existing audit files were preserved.

The scheduled fixture measured warm scorer p50/p95 of 0.0511/0.0678 ms across 7,107 rows. Across 1,000 prepared presses including named extraction and prediction, p50/p95 was 0.0974/0.2426 ms during concurrent verification jobs. This excludes feed, keyboard and display latency. No live performance claim.
