# M4 · Artifact and request policy binding

**Ready for director review, generated fixtures only.** All 136 Priority 11 tests and 20 subtests passed. The six pre-change and post-change prediction arrays had identical SHA-256 values. H1 retained four holds and two harm vetoes. Every M3 arm stays on hold. Gate A remains 0/5. Stopped before M5 and live integration.

## Boundary and compatibility

The three-key `p11-synthetic-v1` vector header, eight input columns and target / stop / unresolved order are unchanged. The saved envelope is now `p11-bound-v2`. It adds `artifact`, `policy` and `policy_sha256` to the existing manifest. A legacy artifact lacks evidence of how its inputs were produced. Rebuild from verified generated inputs. There is no default policy or automatic upgrade.

1. **Producer.** [policy.py](policy.py) registers each generated source. The adapter declares its price basis, predictor mapping, label feed, eligibility and adapter version against the selected snapshot. It emits the verified policy SHA-256 on the request. The H2 path retains its own coverage context. The label result still has four fields.
2. **Training.** [join](data.py) now requires the full request with eight source fields, including the four existing H2 pins. It verifies them before constructing an immutable row. The policy travels beside the vector. The calendar checks even unknown rows before exclusions. Blocks, pooled folds, calibration, label-free batch inference and export check compatibility. Training rechecks the local implementation and freezes the binding with the native model. No sources, IDs, timestamps, tokens or labels were added to the eight predictors.
3. **Startup.** [Scorer.load](model.py) requires the separately retained manifest SHA-256 and a caller-selected runtime profile. It rejects duplicate JSON keys and unbound artifacts, checks the policy digest, and compares the full canonical policy with a fresh build from local files and versions. The manifest still covers tree identity, fit and calibration IDs, native model SHA, setting, CatBoost version, schema, classes and temperature. Native digest and fitted-model checks remain in place. The deterministic tree hash is recorded for replay comparisons.
4. **Scoring.** The [press callback](../integration/replay.py) receives the token from the same source that generated the observation. Replay benchmarks use the verified row binding. Neither reads the token from the scorer or manifest. An exact built-in string comparison precedes vector validation and prediction. The warmed scorer has no policy hashing, file reads or previous response. Source configuration is cached per process. Restart after a code or configuration change.

### Generated policy example

The scheduled fixture's token is `4693c6bdd9e6022f38e4b4758432ea129b9665beb331b56d46d14bfccf1c8c1b`. This excerpt omits the other fields for readability.

```json
{
  "version": "p11-policy-v1",
  "snapshot_id": "scheduled-v1",
  "price_basis": "fictional-raw-v1",
  "eligibility_policy": "all-generated-v1",
  "feeds": {
    "training_predictor": "11c-replay",
    "serving_predictor": "11c-receipts",
    "label": "fictional-clock-v1"
  },
  "adapters": {
    "training": "11c-current-v1",
    "serving": "11c-current-v1",
    "label": "synthetic-coverage-v1"
  }
}
```

The digest covers compact ASCII JSON with sorted object keys, ordered arrays and no nonfinite numbers. It includes ordered definitions and units, clock and receipt rules, eligibility, native five-bar OR, prior scan ATR14 and R, cumulative completed-bar typical-price VWAP, same-clock 15-session RVOL and the three-minute comparison. Relative file names identify byte hashes of `task2/core.py`, `volume.py`, `inputs.py` and the selected generator. Replay profiles also bind the applicable label and calendar code and NYSE calendar package version. Moving the source tree preserves the digest. Even comment changes in a fingerprinted file require review and a rebuild.

| Generated source | Historical predictor → serving predictor | Label role | Calendar |
|---|---|---|---|
| 11A, separate expiry and directional draws | 11a-generated → 11a-vector | 11a-categorical | Fictional weekdays v1, direct covariates |
| 11C, separate short and scheduled snapshots | 11c-replay → 11c-receipts | fictional-clock-v1 | Fictional weekdays v1, NYSE 5.4.0 fixed baseline template |
| H1 and M3 with matching process and seed | h1-replay → h1-receipts | h1-final-clock | NYSE 5.4.0, dated baseline and full-session embargo |

The mapping distinguishes historical replay, the receipt stream being simulated and the label path. The proposed historical SIP to local Schwab use would need its own approved mapping, feed-specific baselines and independent label policy. No real feed is registered. I pinned fixture snapshots, including H1 process and seed, conservatively to prevent pooling different synthetic experiments.

### Rejection matrix

| Input or change | Observed behavior |
|---|---|
| Matched manifest, local profile, producer token and vector | Fresh normalized triple, identical on repeated load. Nonunit T also checked against batch probabilities. |
| Missing source metadata, changed basis, feed, adapter, eligibility or token | Reject before the training join completes. H2 still excludes unproven labels as unknown. |
| Different verified policies among rows, across folds, in calibration or batch inference | Reject before pooling or scoring. Unknown labels cannot conceal mixed training sources. |
| Wrong supplied SHA, legacy envelope, duplicate keys, corrupt policy digest, incompatible model or T | Reject at load. No scorer returned. |
| One field changed and both digests recomputed | Local comparison rejects all 20 mutations covering units, definitions, ordering, versions, feed roles, code, calendar, timing, conventions, basis and eligibility. |
| Valid artifact with missing, malformed or different runtime, or changed local code | Reject at startup. A cached producer cannot override the local check. |
| Missing, stale, non-string, subclass, malformed or different token, including a short press on the scheduled scorer | Only `unavailable` with a reason, including directly after success. Bad headers, vectors or logits likewise fail closed. |

## Verification

[Policy tests](test_policy.py) added 29 cases. An initial isolated run loaded the model package under two module names. Using package-qualified imports in the new tests fixed the fixture identity mismatch. The final full run passed in 15.76 s with two existing pandas calendar deprecation warnings. The hand example passed. The H2 benchmark retained 1,175 targets, 2,029 stops and 96 unresolved across 3,300 instants.

- **Short replay** retained 10,625 known hits and 3,583 unknowns. Development stopped as expected with `insufficient selection support`.
- **Scheduled replay** retained 460 unknowns and 7,107 known tail rows. Depth 4, 100 trees and T = 1 remained locked. Diagnostic T was 0.95706044731773. All 7,107 reloaded locked triples and 1,000 diagnostic triples matched batch predictions within 1e−12 absolute error.
- **H1** reproduced the appendix byte for byte. All seven JSON comparisons, including the null repeat, matched after excluding elapsed time and native model SHA fields. Native bytes include variable metadata. Both nulls and both signals held, both harm runs vetoed.
- **M3** reproduced all 13 archived files and the aggregate CSV byte for byte, including score and feature digests. Both later-break and first-key-on-later selective-bias checks fired. The registered feature digest still covers the original fields. The new binding is checked separately.

### Prediction regression

Before edits and again after the final changes I ran the full grid on each trainable fixture and compared the tree hash, count, temperatures and SHA-256 of each ordered float64 probability matrix. All matched. The table shows the first 16 hex digits.

| Fixture | Tail rows | Tree | Locked triples | Diagnostic triples |
|---|---:|---|---|---|
| Directional | 8,860 | `3253fc83689185ff` | `91b773520f9e835f` | `174b41d6aa92c002` |
| Expiry | 8,860 | `3475fd93f368a92d` | `735ac5dfb024ca2a` | `264d9dd063748fe7` |
| Scheduled | 7,107 | `63d87e0e9f8f3ecb` | `4b3f7b32d56ccc32` | `0386c5e37f3f0ad9` |

### Timings

Apple M4, macOS 27.2.1 arm64, CPython 3.13.5, CatBoost 1.2.10. Single-row timings use `perf_counter_ns` after 20 warmups. Cold load is a single observation in an initialized Python process. Press timing starts with an engine that has received its inputs. It excludes data transport, input processing before the press, keyboard and display.

| Path | Warm n | p50 ms | p95 ms | Cold load ms |
|---|---:|---:|---:|---:|
| Scheduled locked scorer | 7,107 | 0.04317 | 0.04438 | 0.837 |
| Scheduled diagnostic scorer | 1,000 | 0.04258 | 0.04500 | 0.804 |
| Scheduled engine press through triple | 1,000 | 0.06969 | 0.07688 | — |
| Directional locked scorer | 1,000 | 0.04721 | 0.05150 | 0.650 |
| Expiry locked scorer | 1,000 | 0.04404 | 0.05242 | 0.588 |

## Caller inventory and changed files

The initial Python search found export, load and single-row scoring in `model/demo.py`, `model/test_pipeline.py`, `integration/run.py` and `integration/test_integration.py`. Native reload and calibration are internal to `model/model.py`. Batch logits also flow through `model/pipeline.py`, `h1/analysis.py`, `m3/replay.py` and the archived `reviews/12/artifacts.py`. H1 analysis and the archived review already consume validated blocks and needed no interface change. No scanner scoring caller was found.

| Directory | Changes |
|---|---|
| model/ | Added `policy.py`, `test_policy.py` and this report. Updated `data.py`, `model.py`, `pipeline.py`, `synthetic.py`, `demo.py`, `test_data.py`, `test_pipeline.py`. |
| integration/ | `replay.py`, `run.py`, `test_integration.py` now preserve and pass the producer binding. The timed scheduled press explicitly selects the scheduled source. |
| h1/ | `morning.py` and `replay.py` declare and preserve the source through the join. |
| m3/ | `replay.py`, `analysis.py`, `test_m3.py` carry the verified source across label-free prediction and the official join. |

I checked pre-edit hashes of the 78 existing Priority 11 files plus the three Task 2 dependencies and scanner calendar. Only the 15 listed existing Python files changed. Archived examples, findings, manifests and results are untouched. No change to observation, the scanner, Monday's command, fitting parameters, chronological splits or temperature selection rules. Priority 11 was already untracked in the nested repository. No commit or tag was created.

## Reproduce from the scanner root

Used a disposable environment with cached wheels, 28 packages checked. The following commands use fresh output paths. All simulations use generated inputs. No credentials, network calls, market data or live services were used.

```sh
set -e
work=$(mktemp -d /tmp/p11m4.XXXXXXXX)
py="$work/env/bin/python"
p=prob_model/priority11
export PYTHONPATH=src:. UV_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
uv venv --offline --python python3.13 "$work/env"
uv pip install --offline --python "$py" --only-binary :all: -r "$p/model/requirements.txt" certifi==2026.7.22 pandas_market_calendars==5.4.0 pytest==9.1.1
uv pip check --offline --python "$py"
"$py" -B -m pytest -q -p no:cacheprovider "$p"
"$py" -B -m prob_model.priority11.check_example
"$py" -B -m prob_model.priority11.labels.benchmark
"$py" -B -m prob_model.priority11.model.demo --grid > "$work/grid.json"
"$py" -B -m prob_model.priority11.integration.run > "$work/fixtures.json"
"$py" -B -m prob_model.priority11.h1.run "$work/h1"
"$py" -B -m prob_model.priority11.h1.tables "$work/h1" > "$work/h1.md"
cmp "$work/h1.md" "$p/h1/APPENDIX.md"
"$py" -B -m prob_model.priority11.m3.run "$work/m3"
diff -rq "$p/m3/results" "$work/m3"
"$py" -B -m prob_model.priority11.m3.tables "$work/m3" > "$work/aggregates.csv"
cmp "$p/m3/AGGREGATES.csv" "$work/aggregates.csv"
```

To reproduce the pre/post comparison, the following output had SHA-256 `39bf50f0bd78e5fb5d74f06b767b3a6dcec7b2c44c38001be76784bc97d5895f` on both versions.

```sh
"$py" -B - > "$work/predictions.txt" <<'PY'
from hashlib import sha256
from prob_model.priority11.model import synthetic
from prob_model.priority11.integration import replay
from prob_model.priority11.model.pipeline import develop
from prob_model.priority11.model.maths import probabilities

for name in ("directional", "expiry", "scheduled"):
    c = replay.generate(covered=True)[0] if name == "scheduled" else synthetic.generate(name)
    lock = develop(c, grid=True)
    z = lock.base.logits(c.block(lock.tail))
    print(name, lock.base.tree_hash, len(z))
    for scale in (lock.scale, lock.diagnostic):
        p = probabilities(z, scale.temperature)
        print(scale.temperature, sha256(p.tobytes()).hexdigest())
PY
shasum -a 256 "$work/predictions.txt"
```

## Limits for review

- **M5 remains open.** Policy pins the baseline rule and template type. Each actual session still needs its anchor, dated security, feed identity, 15 specific prior dates, minute coverage, denominator values and source vintage checked against the press. Scan ID and ATR value, current bars, E, receipt watermark, request time and label coverage vary by observation. The 11C template anchored on 2025-02-04 still normalizes fictional 2040+ sessions. M4 does not certify their alignment.
- **M6 remains open.** The token identifies declared semantics. Two permissible RVOL values swapped under an unchanged header and token can still pass. A misrepresented strict-arm prefix can also pass. Named inputs or independent producer checks remain necessary before real scoring.
- Digests detect accidental changes under a trusted producer and independently retained manifest identity. They provide no signing, proof of market provenance or protection against a producer falsely asserting its configuration. Synthetic agreement gives no evidence of live feed equivalence, predictive value or end-to-end latency. L9 and the other fitting and display gates remain open.
