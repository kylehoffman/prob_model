# M5 · History behind each RVOL feature

**Ready for director review, generated replays only.** The 2025 template produced a plausible vector for a 2040 press in the original observer. The new adapter rejects it before the first press. H1 and M3 use the preceding 15 NYSE sessions. Both 11C replays remain isolated checks of the legacy fictional weekday schedule. No authorization for market fitting, live scoring or display follows from this work.

## What a press can use

1. **At generation.** [H1](h1/morning.py) publishes a frozen daily record before rolling-window selection. The synthetic security ID is stable across dates. Its identity on each date includes that date, the ID, predictor feed, raw price basis, unadjusted share basis, calendar and source snapshot. H1 snapshots distinguish process and seed. The predictor is the simulated historical replay feed. Receipt timing is simulated for that feed. Label coverage supplies no predictor volumes.
2. **At preparation.** [The adapter](baseline.py) checks 60 consecutive UTC minute starts against each day's 09:30 New York open. An integer in the nonnegative signed 64-bit range means observed shares. A null value means unavailable. An absent slot, duplicate or out-of-order timestamp is malformed. The daily SHA-256 binds identity, publication time, timestamps and values. A different revision must be published as a new record. Reusing the old digest fails.
3. **At the session open.** Each synthetic daily batch is assumed available at 10:30:01 ET on its source date, including known silence after a simulated halt. Validation allows publication from completion through the anchor open, inclusive. This deliberately freezes a common history for all keys. Even an update after the open but before a later press is too late. There is no use of download time. Ordered dates must equal Task 2's half-day-inclusive prior sessions for H1 and M3. Today's separately generated volume is used to make the tape and never enters its own denominator.
4. **Before engine construction.** Source identity comes from the daily records. The adapter checks it against independently registered request pins, the security, session and actual engine start. The latter is compared to a separate New York opening calculation. Each baseline derives its immutable minute columns and OR totals directly from those records. There is no shared cache of fitted denominators. Calendar lookups and registered rules are reusable. H1 and [M3](m3/replay.py) retain only the required rolling daily records for each simulation and check them again on selection.
5. **On a key.** The existing Task 2 arithmetic reads the validated tuples in memory. The OR uses the mean of 15 five-minute sums. The minute ratio uses the 15 values for that exact clock minute. The change uses the preceding three completed minutes, each with its own denominator. Missing history or a zero denominator suppresses each dependent diagnostic and prevents a complete vector when required. An observed historical zero still counts toward 15. The observer's positive current-bar rule is unchanged.
6. **After observation.** Each generated replay row carries immutable audit metadata beside its eight predictors. It records the anchor, source and 15 ordered dates with publication times and daily content digests. The window digest binds the anchor and ordered daily digests. Repeated presses can share it. The full minute records remain on the prepared baseline. The join checks the evidence by request ID and context, including unknown labels. M3 carries it through label-free prediction and the official join while retaining its registered feature digest. No file reads or history hashing are required at keydown.

## Compatibility and migration

- H1 and M3 use `h1-current-v2`. Their shared policy fingerprints both replay producers, H1 morning generation, the new adapter, the model join and clock, Task 2 dependencies, label code, scanner calendar and installed calendar version. The half-day embargo for model splits remains separate from inclusion in a volume window.
- [11C](integration/replay.py) uses `11c-legacy-v2`. The short and scheduled profiles each generate their own dated 1,000-share normalizers for the previous 15 fictional weekdays. These artificial normalizers are independent of the randomly generated intraday bars. A weekday exchange holiday stays on its original date. No NYSE history claim attaches to this fixture.
- Direct 11A draws keep `11a-direct-v1` and the original policy. They sample covariates without a history or engine. The checked engine rejects that profile. The hand example remains a separate unchanged reference calculation.
- Replay policies advance to `p11-policy-v2`. The manifest envelope, feature schema, positions and class order are unchanged. Rebuild affected models from generated inputs and retain fresh manifest identities. Old replay tokens and manifests are incompatible. Session evidence never changes the reusable policy token. Restart after code or policy changes.
- Use `morning(session, security, rng, covered=...)` or supply an explicit matching `baseline(session, security, covered=...)`. There is no undated factory. H1 volumes now take the process as well as the seed, date and security. Historical review scripts using the old no-argument factory require migration if rerun. They remain archived as written.

## Checks

[Regression probes](test_baseline.py) reproduce the old stale-anchor vector and exercise wrong dates, security, predictor and label feeds, calendar, adjustments, snapshots, revision clocks, mutable inputs, stale caches, reordered history, copied evidence and two keys on one baseline. The calendar examples include Thanksgiving, the November 29 half day, leap day, March daylight saving and a December month boundary. An initial test run expected a different rejection order for a mixed calendar and a different Python exception for read-only fields. I isolated the mixed record and checked the actual constructor rejection.

The independent arithmetic example uses a prior mean of 80 + j shares at minute j. The 15 OR totals range from 60 to 760 in steps of 50, with mean 410. Today's OR is 820. Volumes 85, 172, 261 and 352 over means 85, 86, 87 and 88 give ratios 1, 2, 3 and 4. Both keys match the entire vector exactly, including ln(3), ln(5) and ln(5) − ln(3). A separate test changes an unused minute and checks that the evidence changes while the features stay equal.

| Final run | Result | Wall time |
|---|---|---:|
| Complete Priority 11 suite | **172 passed, 20 subtests passed**, six calendar library warnings for deprecated pandas weekday access | 40.81 s pytest |
| Hand example | All eight fields and first touch matched | 1.40 s |
| H2 | 3,300 instants, 1,175 targets, 2,029 stops, 96 unresolved, zero unknown | 5.74 s |
| Both 11C fixtures | Short blocked on selection support. Scheduled depth 4, 100 trees, locked T = 1 and diagnostic T = 0.95706044731773 | 30.81 s |
| H1 | Six runs plus null repeat. Four holds and two harm vetoes. Appendix byte-identical | 69.63 s |
| M3 | All 13 files and aggregate CSV byte-identical. All arms hold, both selective bias checks fired | 81.70 s |
| Post-change comparison | 11A and 11C ordered rows, three full grids and six tail probability matrices | 54.76 s |

The final jobs overlapped on one machine. These elapsed times are not additive. The scheduled benchmark reloaded and checked 7,107 locked and 1,000 diagnostic scores against batch predictions. Warm locked scorer p50/p95 was 0.0431/0.0502 ms. Prepared engine through score was 0.0734/0.0810 ms over 1,000 presses. This excludes window construction, transport, keyboard and display.

### Results independent of policy changes

- **11C short** retained 1,858 targets, 8,767 stops, zero unresolved and 3,583 unknown. The ordered oracle checked 13,742 requests. Development raised `insufficient selection support`.
- **11C scheduled** retained 2,607 targets, 8,374 stops, 2,767 unresolved and 460 unknown. The oracle checked 13,680 requests. Both schedules retained 928 slots, including 40 empty slots.
- **H1** matched all seven archived JSON objects after omitting elapsed time and the five native model SHA fields per run. Native serialization includes run-specific metadata. Tree hashes, development and tail label hashes, IDs, temperatures, subgroup metrics and decisions matched. Both harm runs vetoed. Both nulls and both signals held.
- **M3** matched the archived development label digest `f2bdc3a6bf449277`, feature digest `ee849d27b9f9d7d2` and score digest `4c325b81aed90c73`. Both later-break and first-key-on-later sensitivity checks exposed the planted selective bias.

I captured the following before editing and again on the final code. Ordered ID plus label/reason/availability and ID plus feature digests matched for every row, including exclusions. Tree hashes, temperatures and all ordered float64 triple arrays matched exactly. Hashes in the tables show 16 hex digits. The short fixture has no fitted probabilities.

| Fixture | All rows | Labels | Features | Known tail | Locked triples | Diagnostic triples |
|---|---:|---|---|---:|---|---|
| Short | 14,208 | `6fa47e4a37c19dcc` | `95e2f62b61f60e5a` | — | — | — |
| Scheduled | 14,208 | `649c386688cb5906` | `10a5479aa1e7cec1` | 7,107 | `4b3f7b32d56ccc32` | `0386c5e37f3f0ad9` |
| Directional | 17,577 | `7046869093905be7` | `f58185f29574227d` | 8,860 | `91b773520f9e835f` | `174b41d6aa92c002` |
| Expiry | 17,577 | `287b8afcaaefea42` | `c219ba86358add21` | 8,860 | `735ac5dfb024ca2a` | `264d9dd063748fe7` |

### Policy SHA-256 changes

| Snapshot | Before | Final |
|---|---|---|
| short-v1 | `30a5a3baf954c6c7` | `33eb15049a5a5fad` |
| scheduled-v1 | `4693c6bdd9e6022f` | `0d7aa709edc05992` |
| draws-v1/directional | `d7788c4f33116a25` | `d7788c4f33116a25` |
| draws-v1/expiry | `5a85f16ebda416f3` | `5a85f16ebda416f3` |
| h1-v1/null/41001 | `d433a1d547e972bb` | `927b289e62923724` |
| h1-v1/null/41002 | `2db4db95d2eac3d1` | `1b6392b08f4d0cb1` |
| h1-v1/signal/52001 | `fbf195c82bcac0f1` | `8ea2a63ff3353bc7` |
| h1-v1/signal/52002 | `84ab73ca627dd2e2` | `8b47ffb93d8daa3d` |
| h1-v1/harm/63001 | `a725d61cbe8527ca` | `a2267c0eab6a5b0b` |
| h1-v1/harm/63002 | `0e11e7b8902fa623` | `d0ffe2bab6d49293` |

## Reproduction

Apple M4, arm64 macOS 27.2.1, CPython 3.13.5, CatBoost 1.2.10, NumPy 2.5.5, pandas 3.1.2, pandas_market_calendars 5.4.0, pytest 9.1.1. All 28 installed packages passed the offline dependency check. Run from the scanner root with cached wheels and fresh temporary outputs.

```sh
set -e
work=$(mktemp -d /tmp/p11m5.XXXXXXXX)
py="$work/env/bin/python"
p=prob_model/priority11
export PYTHONPATH=src:. UV_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
uv venv --offline --python python3.13 "$work/env"
uv pip install --offline --python "$py" --only-binary :all: -r "$p/model/requirements.txt" certifi==2026.7.22 pandas_market_calendars==5.4.0 pytest==9.1.1
uv pip check --offline --python "$py"
"$py" -B -m pytest -q -p no:cacheprovider "$p"
"$py" -B -m prob_model.priority11.check_example
"$py" -B -m prob_model.priority11.labels.benchmark
"$py" -B -m prob_model.priority11.integration.run > "$work/fixtures-final.json"
"$py" -B -m prob_model.priority11.h1.run "$work/h1-final"
"$py" -B -m prob_model.priority11.h1.tables "$work/h1-final" > "$work/h1-final.md"
cmp "$p/h1/APPENDIX.md" "$work/h1-final.md"
"$py" -B -m prob_model.priority11.m3.run "$work/m3-final"
diff -rq "$p/m3/results" "$work/m3-final"
"$py" -B -m prob_model.priority11.m3.tables "$work/m3-final" > "$work/aggregates-final.csv"
cmp "$p/m3/AGGREGATES.csv" "$work/aggregates-final.csv"
```

Check the seven H1 JSON documents independently of their rendered appendix.

```sh
"$py" -B - "$p" "$work/h1-final" <<'PY'
from pathlib import Path
import json, sys
root, dest = map(Path, sys.argv[1:])
def clean(path):
    doc = json.loads(path.read_text())
    del doc['elapsed']
    dev = doc['development']
    for scale in [f['scale'] for f in dev['folds']] + [dev['locked'], dev['diagnostic']]:
        del scale['model_sha']
    return doc
files = sorted((root/'h1/results').glob('*.json'))
assert len(files)==7 and len(list(dest.glob('*.json')))==7
for ref in files:
    doc=clean(dest/ref.name)
    assert clean(ref)==doc, ref
    print(ref.name,doc['guard']['status'],doc['audit']['tail']['labels_sha256'][:16],doc['development']['tree_hash'][:16])
PY
```

For the pre/post check I ran the following on each revision. Excluding the policy lines, both outputs had SHA-256 `327b806bd0b26a3d4a26de95b9af3a1e88d0a04280bc30901ffc012f51335d9c`.

```sh
"$py" -B - > "$work/comparison.txt" <<'PY'
from hashlib import sha256
from prob_model.priority11.model import synthetic, policy
from prob_model.priority11.integration import replay
from prob_model.priority11.model.pipeline import develop
from prob_model.priority11.model.maths import probabilities
from prob_model.priority11.h1.run import RUNS
for profile in ['short-v1','scheduled-v1','draws-v1/directional','draws-v1/expiry',*(f'h1-v1/{p}/{s}' for p,s in RUNS)]:
    print('policy', profile, policy.local(profile).token,flush=True)
for name in ('short','directional','expiry','scheduled'):
    c = replay.generate(covered=name=='scheduled')[0] if name in ('short','scheduled') else synthetic.generate(name)
    rows = [r for d in c.days for r in c.by_day[d]]
    for attr in (('uid','y','reason','available'), ('uid','x')):
        print(name,attr, len(rows), sha256(repr([tuple(getattr(r,a) for a in attr) for r in rows]).encode()).hexdigest(),flush=True)
    if name=='short':
        continue
    lock = develop(c, grid=True)
    z = lock.base.logits(c.block(lock.tail))
    print(name, lock.base.tree_hash, len(z))
    for scale in (lock.scale, lock.diagnostic):
        p = probabilities(z, scale.temperature)
        print(scale.temperature, sha256(p.tobytes()).hexdigest(),flush=True)
PY
grep -v '^policy ' "$work/comparison.txt" | shasum -a 256
```

## Changed files and limits

| Area | Files under Priority 11 |
|---|---|
| Added | `baseline.py`, `test_baseline.py`, `REPORT_M5.md` |
| H1 | `h1/morning.py`, `h1/replay.py`, `h1/test_h1.py` |
| M3 | `m3/replay.py`, `m3/analysis.py` |
| 11C | `integration/replay.py`, `integration/run.py`, `integration/test_integration.py` |
| M4 | `model/data.py`, `model/policy.py`, `model/test_policy.py` |

I checked pre-edit SHA-256 values for the 82 existing Priority 11 files and four external dependencies. Only the eleven listed existing Python files changed. The Priority 11 tree was already untracked in the nested repository. I made no commit or tag. Archived reports, manifests, results, Task 2, scanner, pilot checksums and Monday commands remain untouched. All runs used generated inputs. No provider, credentials, genuine keys, sealed outcomes or trading-rule changes were involved.

**Trust boundary.** The generator is trusted to label each daily batch honestly. Digests support reproducibility and detect stale associations. They cannot authenticate a source that invents new records and recomputes all metadata. The generic join still supports direct draws and standalone hand-constructed interface tests without history. Only checked replay producers establish M5 evidence. A bare vector or policy token alone cannot establish it.

Live integration still needs authorized, versioned as-of records, independent publication and revision evidence, dated security and corporate-action mapping, per-feed trade eligibility, actual receipt and minute coverage including verified silence, and retention rules for audit reconstruction. Future calendar schedules are synthetic assumptions. The existing observer alone still accepts a bare baseline. L9 holdout controls and M6 named feature verification remain separate. Stopped for director review.
