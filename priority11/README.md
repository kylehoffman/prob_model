# Priority 11 · Offline model development

**Director decision, December 18.** [11C passed synthetic integration review](integration/REPORT.md). The live pilot determines which fields can eventually be trusted. It need not delay implementation of the math, timing rules or tests. Use generated data exclusively. Keep [Gate A](../VALIDATION.md), the hold on fitting market outcomes and the [draft statistical rules](../priority10/PREREGISTRATION.md) unchanged.

| Owner | Deliverable | Location |
|---|---|---|
| [Astra · Primary implementer](PRIMARY.md) | Fit real CatBoost on synthetic examples, calibrate, compare, serialize and score one request in memory | model/ |
| [Workhorse](WORKHORSE.md) | Determine the first touch on a future trade path for any frozen request, including later breaks | labels/ |
| [Director · 11C](integration/REPORT.md) | Join a generated request set by ID, validate end-to-end behavior, check timing and review failure cases | integration/ |

## Shared example and interface

Run `.venv/bin/python -B -m prob_model.priority11.check_example` from the scanner root. The [check](check_example.py) reproduces all eight values through the current engine and checks the hand-computed outcome independently.

Both owners read [example.json](example.json) as immutable test input. It is an invented case with the expected answer. No production schema is frozen. The top-level schema tag, ordered field names and class order travel with a batch. An item contains a request and a separate independent path. The expected label is exclusively a test assertion. The scorer accepts eight named numeric values, the schema header and an independently supplied policy token. It never receives the future path, label or identifying fields as predictors.

- Use a unique string request_id across the entire synthetic run. Session is the ET exchange date. Security_id is a dated synthetic identity. Times are integer UTC nanoseconds. Positive entry and scan ATR are decimal strings. Side is +1 or −1. Trade pairs give time and decimal price. The example has eligible, fully ordered trades with no gaps. Tests must explicitly model less certain paths.
- The eight numeric features follow [CurrentState.vector](../task2/core.py) and [volume.py](../task2/volume.py). Compute time left in seconds. Preserve the sign conventions in [CONTRACT.md](../CONTRACT.md). Order is fixed for this fixture only. No path count, account size, press ID, ticker, label status or future information enters the vector.
- Label output has exactly request_id, outcome, reason and hit_ns. Outcome is target, stop, unresolved or null. A null outcome requires a nonempty reason and stays in the accounting. Only target and stop carry a hit timestamp. Known labels have a null reason. The class indices are 0, 1, 2 in that order. Unknown is never a training class.
- In the example, H=101, L=99, VWAP=100.50 and the press is at 09:36 ET. Entry is 101.18, R is 0.60, stop is 100.58 and target is 102.08. The print stamped at the press is excluded from the future path. A recross does not cancel the bracket. The first qualifying touch occurs two seconds later.
- Work in disjoint directories. Return reproducible commands and reports. Do not fetch market data, read credentials, use live sessions, access sealed data, tune on the archived minute proxy or change the scanner. Generated scores are software tests only. Real inputs, production artifacts, trading and display remain outside this work.

### H2 coverage amendment

See [the H2 return](labels/REPORT_H2.md) for the synthetic acquisition schema, migration and replay accounting. A path now needs independent evidence for any known label. Pin `label_feed`, `price_basis`, `eligibility_policy` and `snapshot_id` alongside the dated identity on both request and path. Only the path carries `coverage`. The model join verifies the source metadata separately from the eight columns. The result still has four fields. A Boolean `complete_to_cutoff` is ignored, and the untouched example alone returns `missing_coverage`. The benchmark and integration test supply a separate four-second simulation clock to reproduce its target.

The default replay retains the original short tape and fails the three-class support guard. The integration runner reports that failure and uses a separate scheduled synthetic tape for the full pipeline. Historical 11B, 11C and Priority 12 reports describe the previous interface.

### M6 named feature boundary

Use [current_features](model/fields.py) on a valid current-arm press at the engine's current clock. Supply the independently declared producer token. The eight feature names are the keys of a JSON object. The model validates the exact key set and restores the registered column order. Dictionary order is irrelevant. Positional arrays, strict-arm prefixes and extra or missing keys are rejected.

```python
from prob_model.priority11.model.fields import current_features
from prob_model.priority11.model.settings import header

# After checking for a valid current state with all features available
fields = current_features(engine, state, t_ns)
result = scorer.score(header(), fields, token=producer_token)
```

A missing or invalid state must suppress the request. The adapter raises ValueError on an inconsistent observation. The scorer returns unavailable on invalid features or a policy mismatch. Never reuse a prior triple. The numeric schema and class order are unchanged. The policy and artifact versions are now p11-policy-v3 and p11-bound-v3. Rebuild old artifacts from verified inputs.

The historical example remains a positional hand check. Only the fixture tests explicitly pair it with its recorded header. Do not zip anonymous values to the current field list in a producer. See the [M6 report](model/REPORT_M6.md) and [L9 decision](l9/DIRECTOR_L9.md).
