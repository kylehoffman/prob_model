# H2 · Independent coverage for synthetic future paths

**Ready for director review · December 18, 2026.** The original short replay retains all 10,625 hits at their original times. All 3,164 former unresolved rows become unknown. The unchanged class-support guard stops development on that replay. A separate scheduled fixture exercises the three-class interface. The results establish software behavior only. Gate A remains 0/5. No market fitting, real adapter, live action or H1 redesign is authorized here.

## Decision rule

Each call freezes E, side and R = 3/20 of scan ATR14. The exact signed displacement must reach ≥ 1.5R or ≤ −1R. Trades must be eligible and strictly inside (press, 10:30 ET). Times are integer UTC nanoseconds. The ET session supplies both bounds. A source interval [a,b) includes a and excludes b. Legacy explicit gaps and trade uncertainty bounds are closed.

| Evidence and observation | Result |
|---|---|
| Bad request, bracket, basis, trade, gap or order metadata | Existing validation reason. Conflicting duplicate IDs raise `LabelConflictError`. |
| Explicit gap in the decision interval | Unknown, `gap_before_resolution`. |
| Missing proof, wrong version or wrong expected pins | Unknown, `missing_coverage`, `invalid_coverage` or `coverage_context_mismatch`. Existing identity and basis errors still take precedence. |
| No continuous verified interval for this press | Unknown. Use the first acquisition issue in record order, or `incomplete_coverage` for a clean early end or uncovered start. |
| Exact unique first hit h, verified [t+1,h+1) | Target or stop with h. This includes every print at h. A subsequent stall, missing segment or gap leaves the hit intact. |
| Ambiguous order, uncertain boundary or uncertain first hit time with adequate evidence | Unknown with the original reason and feasible alternatives. Only reliable sequence at identical exact timestamps can break ties. |
| No hit, verified [t+1,cutoff) | Unresolved, including verified silence. |

For uncertain hits the earliest upper bound among guaranteed in-window hits bounds the latest possible first hit. Require coverage through that bound inclusively. Without a guaranteed hit require the entire window. Keep possible earlier overlapping hits, including boundary uncertainty. Missing observations conservatively leave all three outcomes possible. A confirmed recross never resets a bracket.

## Acquisition and trust boundary

[coverage.py](coverage.py) separates fixture production (`fake_segment`, `coverage_record`, `fake_path`) from validation (`verify_coverage`). The simulator supplies the acquisition schedule, source identity and generated event log. The producer reads only source pins, order mode, schedule, pagination and rows. It has no dependency on barriers, outcomes, press IDs, feature vectors or the labeler. The fake source promises final event-time intervals at scheduled clock ticks even when there are zero events. **This is a synthetic assumption.** Hashes detect mismatches after publication. Anyone able to invent the source records can also invent their hashes.

The expected source comes from the request and the integration policy. The path metadata and coverage record must independently match all six pins below. The requested audit window is always [09:35,10:30) ET. Verified segments may be much shorter. Here is a two-nanosecond empty history acquisition with digest aliases Q, F and P for readability. It cannot prove a quiet morning.

```json
{
  "schema": "synthetic-coverage-v1",
  "source": {"security_id":"s","session":"2025-02-04","label_feed":"fake",
             "price_basis":"raw","eligibility_policy":"v1","snapshot_id":"sim-1"},
  "requested": [1738679700000000000,1738683000000000000],
  "segments": [{
    "mode":"history","start":1738679760000000000,"end":1738679760000000002,
    "query":"Q","page_size":2,
    "pages":[{"query":"Q","member":"s","ordinal":0,"cursor":null,"next":null,
              "terminal":true,"count":0,"digest":"P"}],
    "clock":[{"seq":0,"at":1738679760000000000,"digest":"Q"},
             {"seq":1,"at":1738679760000000002,"digest":"F"}]
  }]
}
```

- **Binding.** SHA-256 covers compact sorted-key JSON. Q binds version, expected pins, mode, bounds, same-timestamp policy and page size. The frame digest binds Q, sequence, endpoints and the actual ordered row slice, including eligibility, uncertainty and sequence fields. Every row appears in every frame its possible times intersect. A changed or missing tied row invalidates the frame. Rows wholly outside an independently closed segment cannot change its digest.
- **Stream.** An initial clock receipt anchors Q. Each next sequence closes a 60-second frame or the scheduled shorter final frame. Recompute the time, sequence and digest. Stop at the first missing or inconsistent tick. Retain earlier closed frames. Restart only with a separate verified acquisition. A price, count or watermark alone provides no coverage.
- **History.** The fake API has one explicit member per query, deterministic fixed-size pages, offset cursors and a terminal page even for an empty member. Check the entire expected chain against the supplied receipts, including member, ordinal, query, cursor links, row counts, payload digests and terminal state. A broken chain contributes zero time, even if page one contains a hit. Transport exhaustion still needs the separate complete source clock for that segment.
- **Audit.** `verify_coverage` on validated inputs returns `Coverage(requested, verified, uncovered, issues)`. It merges adjacent or overlapping verified intervals and computes their complement. Raw terminal and clock receipts stay on the path. Explicit legacy gaps independently veto a decision even with apparent source coverage. The replay also splits acquisitions around injected gaps. A bad acquisition cannot revoke a separate valid one.
- **Limitations.** A real adapter must establish rights, dated listings and mappings, pinned feed and venue scope, adjustment and eligibility rules, timestamp precision and sequence domains, query and page integrity, source vintage, late prints, cancels, corrections and finality. It needs independent evidence that every eligible event was delivered through each boundary, including silence, outages and restarts. No such guarantee is assumed for SIP. Never generate these synthetic receipts from a downloaded tape. Without trustworthy upstream evidence keep the label unknown.

## Migration and empty-path reproduction

The four result keys remain `request_id`, `outcome`, `reason` and `hit_ns`. `label`, `label_with_diagnostics` and `label_batch` share the check. Both Boolean values of `complete_to_cutoff` are ignored. A supplied non-Boolean remains invalid. Add the six pins to request and path and attach acquisition receipts to the path only. Use `price_basis` explicitly. A batch reuses parsing and coverage only for the same path object and expected pins within a static batch. Each press gets its own decision interval. Custom lookups are snapshotted for retry comparison without parse reuse. Supply stable JSON data during each call.

Run after environment setup below. The first call returns unknown with `missing_coverage`. The second returns known unresolved. Both have null hit time. The maintained suite also includes the exact bare Priority 12 counterexample.

```sh
"$py" -B - <<'PY'
from prob_model.priority11.labels import fake_path, label
source = dict(session="2025-02-04", security_id="s", price_basis="raw",
              label_feed="fake", eligibility_policy="v1", snapshot_id="sim-1")
t, end = 1738679760000000000, 1738683000000000000
r = dict(source, request_id="r", t_ns=t, cutoff_ns=end, side=1, entry="100", atr="1")
print(label(r, dict(source, complete_to_cutoff=True, trades=[])))
print(label(r, fake_path(source, [], [(t+1, end)])))
PY
```

The original `example.json` stays unchanged. Direct labeling of the bare example now returns `missing_coverage`. The integration test and benchmark add four seconds of independent scheduled evidence to reproduce the hand-checked +2 s target. `check_example` remains a separate hand check. The Decimal oracle moved out of package exports to `labels.oracle` for testing only. It takes the simulator's exclusive `observed_end` and assumes an ordered, gap-free observed interval. It does no receipt validation.

## Replay reconciliation

Seed 1103, 928 fictional weekday slots, 40 empty slots, 888 retries collapsed and 7,104 paths. The short simulation ends just after the entire second-press +12 s tick. Injected truncation ends just after the second press. The receipt time of cutoff +1 s is availability metadata only.

| State or unknown reason | First before | First H2 | Second before | Second H2 | Total before | Total H2 |
|---|---:|---:|---:|---:|---:|---:|
| Target | 248 | 248 | 1,610 | 1,610 | 1,858 | 1,858 |
| Stop | 6,074 | 6,074 | 2,693 | 2,693 | 8,767 | 8,767 |
| Unresolved | 719 | 0 | 2,445 | 0 | 3,164 | 0 |
| `gap_before_resolution` | 23 | 23 | 107 | 107 | 130 | 130 |
| `ambiguous_same_timestamp_order` | 17 | 17 | 126 | 126 | 143 | 143 |
| `truncated_path` | 23 | 0 | 123 | 0 | 146 | 0 |
| `incomplete_coverage` | 0 | 742 | 0 | 2,568 | 0 | 3,310 |
| **Unknown subtotal** | **63** | **782** | **356** | **2,801** | **419** | **3,583** |

Only two transitions occurred. All former unresolved cases and the 146 old truncations now share `incomplete_coverage`. No hit changed side or timestamp. The tail has 5,486 known out of 7,344, down from 7,124. It excludes 1,714 incomplete, 74 gaps and 70 ties. The ordered oracle now checks 13,742 short-replay labels, up from 13,496 by including 246 requests on explicitly truncated paths. Zero mismatches. `develop(short, grid=True)` raises `insufficient selection support` before fitting. The old losses, calibration and latency are historical.

**Separate scheduled fixture.** `generate(covered=True)` uses a different snapshot. After the second press a random level at entry plus −2, 0 or +2 is printed every 30 s starting at +1 s, with independent clock receipts through cutoff. The designated fault cases still inject gaps, ties or truncation. This deliberately simple wiring test cannot support a power, subgroup or market claim.

| Press | Target | Stop | Unresolved | Gap | Tied order | Incomplete | Unknown total |
|---|---:|---:|---:|---:|---:|---:|---:|
| First | 450 | 6,119 | 454 | 30 | 33 | 18 | 81 |
| Second | 2,157 | 2,255 | 2,313 | 136 | 128 | 115 | 379 |
| All | 2,607 | 8,374 | 2,767 | 166 | 161 | 133 | 460 |

13,680 ordered oracle checks passed. All four grid settings ran across three folds. The selected depth 4, 100-tree fit had 4,217 rows and excluded 135 unknowns. Final calibration used 1,167 and excluded 49. Diagnostic T was 0.957060 and the lock retained T = 1. Evaluation used 7,107 and excluded 237. Reload checks covered all 7,107 rows and 1,000 diagnostic rows. Warm scorer p95 was 0.0455 ms and 1,000 prepared synthetic presses measured 0.0789 ms p95. These exclude feed and UI work.

**Exclusion proof.** `connect` validates source policy and narrows requests to `REQUEST` before joining by ID. Only eight features enter the model. [join and Calendar.block](../model/data.py) retain unknowns as `y=None` in accounting, count each reason and exclude them before creating any training, calibration, selection or evaluation block. `Block` independently rejects any class outside 0, 1, 2. Integration tests check unchanged vectors under altered coverage, an all-unknown empty block, disjoint excluded IDs in fit and tail, direct contamination rejection and a matching blinded lock. No training guard changed.

## Verification from the scanner root

Darwin arm64, CPython 3.13.5, uv 0.11.21, isolated offline 11C pins including CatBoost 1.2.10, NumPy 2.5.5 and pytest 9.1.1. The scanner environment was unchanged. The sandbox initially denied uv cache initialization. The approved offline setup used the local cache and `uv pip check` passed for all 28 packages.

```sh
work=$(mktemp -d /tmp/p11h2.XXXXXXXX)
py="$work/env/bin/python"
export PYTHONPATH=src
uv venv --offline --python python3.13 "$work/env"
uv pip install --offline --python "$py" --only-binary :all: -r prob_model/priority11/model/requirements.txt certifi==2026.7.22 pandas_market_calendars==5.4.0 pytest==9.1.1
uv pip check --offline --python "$py"
time "$py" -B -m pytest -q -p no:cacheprovider prob_model/priority11
time "$py" -B -m prob_model.priority11.check_example
time "$py" -B -m prob_model.priority11.labels.benchmark
time "$py" -B -m prob_model.priority11.integration.run > "$work/replay.json"
time PYTHONPATH=src:. "$py" -B -m pytest -q -p no:cacheprovider --tb=no prob_model/reviews/12/test_probes.py
```

| Final check | Result | Wall time |
|---|---|---:|
| Priority 11 | 81 passed, 0 failed, 20 subtests passed, 1 pandas calendar deprecation warning | 12.294 s |
| Shared hand check | Passed | 0.876 s |
| Benchmark, seed 20261218 | 3,300 instants, 1,175 targets, 2,029 stops, 96 unresolved, 0 unknown. Matches 11B. Batch took 3.1752 s. | 3.222 s |
| Integration runner | Expected short-run rejection and successful scheduled replay | 14.572 s |
| Historical Priority 12 probes, unchanged | 7 passed, 12 expected failures, same warning, exit 1 | 1.275 s |

The 55 label tests include 500 fully observed Decimal comparisons (seed 20261218) and 200 randomized monotone evidence-removal trials (seed 121802). The latter remove independently verified segments in random order. They require the exact original result until required coverage is lost, then unknown thereafter. Tests include both directions, equality, ±1 ns boundaries, split ties, silent and stalled streams, page corruption, substituted data, uncertainty, separate restored segments, shuffled batches and changing lookup objects. An intermediate test used an invalid date rejected by the new producer. The corrected test transplants a valid next-day receipt and checks query rejection.

The historical H2 assertion expects known unresolved for a bare flag. It now gets `missing_coverage`. The other 11 failures also omit proof. They cover six decimal cases plus boundaries, recross, ties, gaps with a later hit and exponent syntax. Maintained tests exercise those semantics with independent fixture evidence. Historical probes and prior reports were left intact. No required H2 check was skipped. Observer suites, live feeds, market or sealed data, archived model decomposition and H1 work were outside this run.

## Changed files and comparison audit

- `labels/coverage.py` adds receipts and validation. `labels/labeler.py` enforces coverage and batch isolation. `labels/__init__.py` exports the public interface. `labels/oracle.py` and `labels/benchmark.py` use explicit simulator schedules.
- `labels/tests/test_labeler.py` migrates prior cases. `labels/tests/test_coverage.py` adds H2 regressions. This report and `../README.md` document the interface.
- `integration/replay.py` supplies policy and acquisition schedules. `integration/run.py` separates the blocked and supported runs. `integration/test_integration.py` verifies accounting, guards and model isolation.

The untracked Priority 11 tree was copied with `cp -R prob_model/priority11 "$work/before"` **before editing**. To repeat this extra comparison use that pre-H2 snapshot (11B labeler SHA-256 prefix `5465aed705133347`, replay `f8d0fd9b8c4290f9`). The scratch copy is local and temporary. The original example and probe hashes stayed `70bb4000e9fe5bde` and `a940becb78736f7b` respectively. The following checks took 3.008 s before and 3.526 s after. The combined digest of all original trades, gaps and model requests including features and retries was identical in both runs, `5298620e074de2d5f238ef82b7b50b806c2b6ef83a76702058b408d0c338fc09`.

```sh
for src in "$work/before" prob_model/priority11; do
  time "$py" -B - "$src" "$work" <<'PY'
import hashlib, json, sys
from collections import Counter
from pathlib import Path
import prob_model.priority11 as package
package.__path__ = [sys.argv[1]]
from prob_model.priority11.integration import replay as r
from prob_model.priority11.model.data import REQUEST
from prob_model.priority11.model.settings import FINAL
original, labels, digest = r.label_batch, {}, hashlib.sha256()
def audit(requests, paths):
    results = original(requests, paths)
    if len(requests) == 17:
        for p in paths.values():
            digest.update(json.dumps([p["trades"],p.get("gaps")]).encode())
        for req in requests:
            digest.update(json.dumps({k:req[k] for k in REQUEST}, sort_keys=True).encode())
        for row in results:
            labels[row["request_id"]] = [row["outcome"] or row["reason"],row["hit_ns"]]
    return results
r.label_batch = audit
calendar, counts = r.generate()
tail = calendar.block(FINAL["evaluate"])
print(digest.hexdigest(),len(labels),len(tail.rows),tail.exclusions)
saved = Path(sys.argv[2]) / "audit.json"
if sys.argv[1].endswith("/before"):
    saved.write_text(json.dumps([digest.hexdigest(),labels]))
else:
    fingerprint, old = json.loads(saved.read_text())
    assert fingerprint == digest.hexdigest() and old.keys() == labels.keys()
    assert all(old[u][1] == v[1] for u,v in labels.items())
    print(Counter((u[-1],old[u][0],v[0]) for u,v in labels.items()))
PY
done
```
