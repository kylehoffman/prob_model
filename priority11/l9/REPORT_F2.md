# F2 · Verifying participation at the L9 boundary

**Ready for director review · generated data only · December 20, 2026.** The [original swap probe](../../reviews/post_l9_m6/test_probes.py) reproduced the defect before editing. Admission accepted the swapped values and the scorer changed its triple. The unchanged probe now fails at line 118 with `ValueError: RVOL disagrees with received observations`, as intended for a test that asserts the hazard. The [maintained tests](test_f2.py) assert rejection. The historical report, probes, scenarios and [original audit](AUDIT_L9.json) are unchanged.

**No numerical change on the original generator.** The two fresh 480-slot runs matched on all development and evaluation requests, stable development, every ordered ID and both probability triples, all outcome versions apart from request commitments, and the complete released report. H1 vetoed later-break harm. M3 held `all`, `first_key_later` and `later`. This completes the generated F2 check. Market fitting, genuine press capture and display remain on hold.

## What a press now proves

1. **Registration.** [Plan](plan.py) advances to `l9-generated-v2` and pins `l9-observations-v1`, the predictor profile, receipt rule, process, seed, security list, calendar, code, environment and existing M4 policy. The 480-slot run uses only `h1-original`. The held-out worker gets the profile from its separately pinned spec. A feature store cannot select its own source. The development profile is always original. Older stores and request commitments fail closed.
2. **Producer.** [Source](source.py) projects the actual H1 predictor receipts through each key, including exact ties. [Capture](observations.py) retains the trade time, receipt, E, key time, event watermark, m and explicit minute references. Each dated security has one source identity including share basis, one ATR and one copy of each required bar. Each bar carries its UTC start, completion, receipt, sequence, revision ordinal and observed shares. Opening highs and lows are preserved. The first eligible completed positive bar wins. An unfinished minute, later correction or later key cannot revise an earlier selection. A key references only the union of 0–4 and m−3 through m. At m = 4 this takes five records. Disagreement on a shared minute fails. The tail has 34,338 distinct selected bars across 4,701 ticker-days. Development has 32,579 across 4,438.
3. **Independent source check.** [Admission](admission.py) rebuilds the expected observations separately from the registered seed, date and security. H1 draws its halt first and draws two trade delays per active minute before drawing any bar delays. The verifier advances the latency RNG accordingly, retaining only the required trade delay. It reconstructs volumes and bar times only through m. The bar at minute j has sequence 3(j+1). The current trade must already have arrived and be at most one second old. The verifier checks the key watermark, lag and age. It draws only the ATR, activity setting and ten opening prices from the price RNG. It never calls the tape generator, observation engine or outcome path to verify the key. Canonical equality of the complete pooled store catches missing, extra, misdated, revised, duplicated or incorrectly typed records. File reads also reject noncanonical JSON, including duplicate object keys.
4. **Exact arithmetic.** The verifier reconstructs the 15 M5 daily publications from preceding NYSE sessions including half days, checks source, publication and digest evidence, and uses the immutable `CheckedBaseline.at(...).features()` over the registered counts. Those counts must match the delivered observations exactly. It compares `log_open_rvol`, `log_minute_rvol` and `log_rvol_change` by name with no tolerance. An observed historical zero participates. Missing history or a zero denominator invalidates the dependent value. Current counts must be positive signed 64-bit integers. Decimal opening extrema, scan ATR and frozen E also determine width and signed extension using the side-specific edge and 0.15 × ATR. The ordered matrix still has eight columns.
5. **Bindings and order.** The per-ID SHA-256 covers store version, profile, M4-pinned request, M5 window digest, key and just its selected observations. Each outcome record commits to that digest. [Workers](worker.py) admit the whole store before development selection or model loading and scoring. The [custodian](run.py) repeats admission at seal, score reconciliation and release before its outcome read. [Receipt validation](receipts.py) replays the immutable study press and checks the new request commitment again before as-of selection and exclusion, even for pending and unknown outcomes. Generic M3 presses, bare fixtures and direct draws cannot substitute for study presses.

## Checks and isolation

The 49 new cases include the in-domain swap, the old +1 perturbation, one-ULP edits, stale denominators with genuine history, changed shares and clocks, missing evidence, malformed counts, revision selection, exact ties, reordered requests and dictionaries, overlapping windows, repeats and a first key on a later break. Worker tests replace the downstream operations with failures to show rejection precedes them. A coordinated rewrite doubles shared counts, recomputes all three logs and renews request and outcome commitments. It fails independent replay. A compensating change to two opening counts that leaves the logs equal also fails. Tests exercise an observed historical zero, an unavailable slot and an all-zero denominator separately.

Two independent calculations from the 2032-06-07 development session follow. The five inputs are opening total, then minutes m−3 through m. Each ratio equals 15 times the current count divided by the sum across 15 sessions. The change subtracts log1p of the mean of the preceding three ratios from the minute log. Both examples and all 70 short-tail keys matched exactly.

| Security and m | Current | Prior sums | Opening, minute, change |
|---|---|---|---|
| generated-00, 8 | 3268, 764, 2262, 1948, 466 | 98148, 26024, 21371, 27560, 19983 | 0.40509824781667597, 0.2999544535715935, −0.4077956649775523 |
| generated-01, 11 | 10198, 2328, 632, 573, 2127 | 127792, 24704, 12861, 23492, 23121 | 0.7871033931836846, 0.8670645053408962, 0.25792998402542566 |

The [isolation twins](test_l9.py) rerun development independently. The label-only twin hides receipt labels and preserves both ordered prediction arrays. The predictor twin registers a distinct eight-slot test run before development. It doubles the share count on predictor bars only on the last tail date, after the unchanged H1 price process has consumed its original opening-volume signal. The last date keeps modified sizes out of subsequent history. Task 2 regenerates the complete vector. Tests compare the full generated tapes, acquired paths and receipt histories, IDs, development inputs and stable lock. Only the candidate predictions change among the two prediction arrays. A standard admission rejects the twin store.

## Rehearsal and digest reconciliation

The unmodified source used harm seed 91027, depth 6, 100 trees and T = 0.9163223484868435. Development retained 5,733 presses and 686 stale attempts. Of 480 scheduled tail positions, 478 had pairs. There were 732 stale attempts and 6,025 paired predictions. The 5,969 known labels comprised 2,510 targets, 1,932 stops and 1,527 unresolved. The 56 unknowns comprised 23 gaps, 22 incomplete paths, 4 unavailable, 4 pending and 3 overlapping paths. The full development block and purge audits matched.

| Stable quantity | SHA-256 |
|---|---|
| Development | `8ce01fffaa6338cf1380a5265a1ec63e54cdfeda3f8e486a0ba91d54b29292b2` |
| Ordered tail IDs | `d88bb77c4fa7845b9b680cc4de68588a6518d31ad2b28f243f2a98fef867762e` |
| Ordered [ID, candidate, comparator] | `3cc73c4f62397017f392ab792605fd58c3a2cf71dcc1b7f2dfc2019beccbba8c` |
| Candidate triples | `0a59fbe6596d2f6c441356c46db4c5435b2e40976735ce0ab5cc65c6e059692c` |
| Comparator triples | `4f9dd67556115c870e619d22b7b1e1f367d917cb37351d1b0be28361dd4bccac` |
| Released report | `72ff3fd5ae0ff308c1d67b2fbb928d5bc70235dfa9e8b91c284913bb2f16bd85` |

The comparison uses a fresh post-M6 baseline. The original L9 archive predates M6 and has different transport and policy commitments. Both fresh runs retain policy token `f8849f250a642939…`, tree hash `eb16fa42f6fdf7eb…` and development spec `53b402b98f4afb78…`. The table shows SHA-256 prefixes for these specific runs.

| Commitment | Before | F2 | Reason |
|---|---|---|---|
| Registration | `a4f6efbb340acc2d` | `78eae20e706d1985` | L9 format, profile, rules and code inventory |
| Development features | `2ca10a7e1a2024c8` | `b0d9c2bbb7d4471d` | Current observations and bindings |
| Development receipts | `7085a92b576d710e` | `59436afc6d7033de` | Stronger request commitment |
| Tail spec | `90c8077f1f84018c` | `0ff7a00551d2a5d1` | Registered predictor profile |
| Tail features | `59709fbbf15906a3` | `36c66c49b389fc82` | Current observations and bindings |
| Tail outcomes | `a6ea4668b3f560cb` | `42444f5cc74b48f8` | Stronger request commitment |
| Native model | `43271ade33eebaca` | `3c1738897597baca` | Execution-specific CatBoost serialization |
| Artifact manifest | `934f23b054c3e348` | `063dcbc8ed2dd386` | Native model hash only |
| Lock | `0e5ddd3525406412` | `e0896125a973b3eb` | Native hashes and manifest reference only |
| Predictions file | `9d11a2b49a8b214b` | `1869681591e49215` | Changed feature and lock references |

## Other regressions

- Priority 11 passed **278 tests and 20 subtests** in 116.55 s. All 460 warnings were NYSE calendar library pandas weekday deprecations.
- The eight-field example and first touch matched. H2 classified 3,300 instants with 1,175 targets, 2,029 stops, 96 unresolved and no unknowns.
- 11C short blocked on selection support. Scheduled retained 7,107 known tail rows. All six M4 locked and diagnostic matrices reproduced the combined digest `39bf50f0bd78e5fb5d74f06b767b3a6dcec7b2c44c38001be76784bc97d5895f`.
- All seven H1 JSON results matched after omitting elapsed time and native model hashes. The appendix was byte-identical. All 13 M3 files and the aggregate CSV matched byte for byte. Both selective-bias checks fired.

## Trust and scope

The source of truth for volumes and receipt times is the pinned H1 generator and its deterministic random streams under the registered runtime. Neither an attached digest nor the policy token authenticates an external feed. An H1 change to draw order, latency, print count or revision policy requires a corresponding verifier review. Current H1 emits one revision. The tie and ignored-revision tests exercise capture separately. The key and the exact trade price E are frozen producer observations. The verifier checks the trade schedule, freshness and E consistency against the stored key and geometry. It does not reconstruct post-opening prices, prove which presses a user would make, independently compute VWAP or authenticate path diagnostics such as excursion count. M6 still checks the engine vector at production.

Only the trusted generator builds full paths and deposits outcome bytes. Seal verification and scoring take feature inputs only. They never regenerate a future path or consume outcome evidence. The batch holds the union of selected minutes for different keys. Verification limits each key to its own prefix. The custodian simulation still runs under one account with outcome files on the same filesystem. No OS isolation, network-denial or independent custody test was performed. F3–F5 release work, F8 serving and real access decisions remain separate. No credentials, network requests, provider data, genuine presses, actual holdout or live integration were used.

The nested repository began with Priority 11 untracked. No commit or tag was created. Of 113 existing review inventory entries, only the seven intended L9 Python files changed (`admission`, `plan`, `receipts`, `run`, `source`, `test_l9`, `worker`). Added `observations.py`, `test_f2.py` and this report. The review files and archived audit passed the separate before/after hash check. Task 2, scanner, Monday procedure, rules and archived results were left untouched.

## Reproduction

Run from the scanner root. The disposable environment used CPython 3.13.5 on arm64 Darwin 27.2.0, CatBoost 1.2.10, NumPy 2.5.5, pandas 3.1.2 and pandas_market_calendars 5.4.0. The offline dependency check passed for 28 packages. The baseline section requires the original post-M6 tree identified by [HASHES.txt](../../reviews/post_l9_m6/HASHES.txt). Git HEAD alone does not recover the untracked files. The temporary pre-edit L9 copy for this run was `/tmp/p11f2.4FAfjviV/pre-edit-l9`. Scratch files are disposable. The commands below group jobs by purpose. Some ran concurrently. Keep Python sources fixed throughout each rehearsal.

```sh
set -e
work=$(mktemp -d /tmp/p11f2.XXXXXXXX)
py="$work/env/bin/python"
p=prob_model/priority11
export PYTHONPATH=src:. UV_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
uv venv --offline --python python3.13 "$work/env"
uv pip install --offline --python "$py" --only-binary :all: -r "$p/model/requirements.txt" certifi==2026.7.22 pandas_market_calendars==5.4.0 pytest==9.1.1
uv pip check --offline --python "$py"

# Before editing
(cd prob_model && shasum -a 256 -c reviews/post_l9_m6/HASHES.txt)
shasum -a 256 prob_model/reviews/post_l9_m6/*.* "$p/l9/AUDIT_L9.json" > "$work/intact"
cp -R "$p/l9" "$work/pre-edit-l9"
"$py" -B -m pytest -q -p no:cacheprovider prob_model/reviews/post_l9_m6/test_probes.py::test_residual_plausible_rvol_value_swap_passes_admission
mkdir "$work/before"
"$py" -B prob_model/reviews/post_l9_m6/rehearse_keep.py "$work/before"

# F2 tree
"$py" -B -m pytest -q -p no:cacheprovider "$p/l9/test_f2.py" --disable-warnings
"$py" -B -m pytest -q -p no:cacheprovider "$p" > "$work/suite.log" 2>&1
mkdir "$work/after"
"$py" -B prob_model/reviews/post_l9_m6/rehearse_keep.py "$work/after"
shasum -a 256 -c "$work/intact"

# Only this historical test is expected to fail at admission with the RVOL mismatch.
if "$py" -B -m pytest -q -p no:cacheprovider prob_model/reviews/post_l9_m6/test_probes.py::test_residual_plausible_rvol_value_swap_passes_admission --tb=short
then
    exit 1
fi

"$py" -B -m prob_model.priority11.check_example
"$py" -B -m prob_model.priority11.labels.benchmark
"$py" -B -m prob_model.priority11.integration.run > "$work/fixtures.json"
"$py" -B -m prob_model.priority11.h1.run "$work/h1"
"$py" -B -m prob_model.priority11.h1.tables "$work/h1" > "$work/h1.md"
cmp "$work/h1.md" "$p/h1/APPENDIX.md"
"$py" -B -m prob_model.priority11.m3.run "$work/m3"
diff -rq "$p/m3/results" "$work/m3"
"$py" -B -m prob_model.priority11.m3.tables "$work/m3" > "$work/aggregates.csv"
cmp "$p/m3/AGGREGATES.csv" "$work/aggregates.csv"
sed -n '/^from hashlib import sha256$/,/^PY$/p' "$p/model/REPORT_M4.md" | sed '$d' | "$py" -B - > "$work/predictions.txt"
shasum -a 256 "$work/predictions.txt"
sed -n '/^from pathlib import Path$/,/^PY$/p' "$p/REPORT_M5.md" | sed '$d' | "$py" -B - "$p" "$work/h1"
```

### Compare the two released synthetic runs

```sh
"$py" -B - "$work" <<'PY'
from pathlib import Path
import json, sys
from prob_model.priority11.l9.plan import sha, manifest, canonical
def load(path):
    return json.loads(path.read_bytes())
a, b = (Path(sys.argv[1])/d for d in ("before","after"))
old, new = [load(d/"rehearsal.json") for d in (a,b)]
archive = load(Path("prob_model/priority11/l9/AUDIT_L9.json"))
assert new["manifest"] == sha(manifest())
assert new["development"] == old["development"] and sha(new["development"]) == archive[1]["stable"]
assert new["final"] == old["final"] and sha(new["final"]) == archive[4]["report"]
assert new["audit"][2]["support"] == new["audit"][3]["support"] == archive[2]["support"]
a, b = a/"run/study", b/"run/study"
assert load(a/"registration.json")["policy"] == load(b/"registration.json")["policy"]
for stage, labels in (("development","development/receipts.json"),("scoring","sealed/outcomes.json")):
    f, g = [load(d/stage/"features.json") for d in (a,b)]
    assert canonical(f) == canonical({k:g[k] for k in f})
    y, z = load(a/labels), load(b/labels)
    assert y.keys() == z.keys() == g["bindings"].keys()
    for uid in y:
        assert z[uid] == dict(y[uid], request=g["bindings"][uid])
    print(stage, len(g["current"]), sum(len(c["bars"]) for c in g["current"].values()))
p, q = [load(d/"scoring/predictions.json")["pairs"] for d in (a,b)]
assert len(p) == 6025 and canonical(p) == canonical(q)
print("pairs",sha(q))
for j in (1,2):
    print(j,sha([r[j] for r in q]))
print(new["audit"])
PY
"$py" -B - "$work" <<'PY'
from pathlib import Path
import json,sys
for name in ("manifest.json", "lock.json"):
    docs = []
    for side in ("before","after"):
        d = json.loads((Path(sys.argv[1])/side/"run/study/development"/name).read_bytes())
        if name == "manifest.json":
            del d["model_sha"]
        else:
            del d["manifest"], d["scale"]["model_sha"], d["diagnostic"]["model_sha"]
        docs.append(d)
    assert docs[0] == docs[1], name
PY
```

### Check the arithmetic examples

```sh
"$py" -B - "$work" <<'PY'
from pathlib import Path
from math import fsum,log1p
import json,sys
from prob_model.priority11.l9.admission import history
f=json.loads((Path(sys.argv[1])/"after/run/study/development/features.json").read_bytes())
for r in (f["requests"][0], f["requests"][2]):
    uid=r["request_id"]
    session=f["current"][uid.rsplit("/",1)[0]]
    bars=session["bars"]
    m=session["keys"][uid]["m"]
    records=history(r["session"],r["security_id"]).records
    today=[sum(bars[str(i)]["shares"] for i in range(5))]+[bars[str(i)]["shares"] for i in range(m-3,m+1)]
    prior=[sum(v for d in records for _,v in d.minutes[:5])]+[sum(d.minutes[i][1] for d in records) for i in range(m-3,m+1)]
    q=[15*v/d for v,d in zip(today,prior,strict=True)]
    logs=[log1p(q[0]),log1p(q[4]),log1p(q[4])-log1p(fsum(q[1:4])/3)]
    assert logs == [r["features"][k] for k in ("log_open_rvol","log_minute_rvol","log_rvol_change")]
    print(uid,today,prior,logs)
PY
```
