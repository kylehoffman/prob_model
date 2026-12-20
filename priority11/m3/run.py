"""Offline M3. Emit aggregate results only, to a new directory."""
import csv
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from .analysis import evaluate, missing_table
from .evidence import join_pairs
from .generator import generate
from .replay import SEED, development, fingerprint, freeze, observe

ROOT = Path(__file__).parent
PLAN = "2ce0ff88727441254ae74932f20e0caed8005cdf739d857d401668eee72b32af"


def write(path, result):
    with path.open("x") as out:
        json.dump(result, out, sort_keys=True, allow_nan=False, separators=(",", ":"))
        out.write("\n")


def compare(arms, truth):
    comparisons = {}
    for arm in ("independent", "random10", "selective"):
        comparisons[arm] = {}
        for name, row in arms[arm]["slices"].items():
            full = truth["slices"][name]
            comparison = {}
            for mode, data in row["sensitivity"].items():
                comparison[mode] = {}
                for endpoint, (lo, hi) in data["outer"].items():
                    def point(view):
                        b = view["scores"][mode]["bands"].get(endpoint)
                        return b["delta"] if b else None
                    actual, observed = point(full), point(row)
                    if actual is not None and (lo is None or not lo-1e-12 <= actual <= hi+1e-12):
                        raise AssertionError("truth outside envelope")
                    comparison[mode][endpoint] = (observed-actual if observed is not None
                                                  and actual is not None else None)
            comparisons[arm][name] = comparison
    checks = {}
    for name in ("later", "first_key_later"):
        row = arms["selective"]["slices"][name]
        measured = row["scores"]["ticker_day"]["bands"]["resolved"]
        actual = truth["slices"][name]["scores"]["ticker_day"]["bands"]["resolved"]
        checks[name] = (measured["delta"]+measured["h"] < 0 and actual["delta"]-actual["h"] > .02
                        and "outer harm possible" in row["decision"]["reasons"]
                        and arms["selective"]["status"] == "hold")
    return dict(observed_minus_truth=comparisons, exposed=checks)


def regression(result, audit):
    # Exposed H1 fixture. No access to the archive until all results are fixed.
    original = json.loads((ROOT.parent/"h1/results/harm-63001.json").read_text())
    if (audit["tree"] != original["development"]["tree_hash"]
            or audit["dev_labels"] != original["audit"]["development"]["labels_sha256"]
            or audit["temperature"] != original["development"]["locked"]["temperature"]
            or result["known_ids"] != original["evaluation_ids"]
            or result["excluded"] != original["excluded"]):
        raise AssertionError("H1 lock or official IDs changed")
    for k, r in result["slices"].items():
        actual = r["scores"]["ticker_day"]
        previous = original["slices"][k]
        if actual["support"] != previous["support"]:
            raise AssertionError("H1 support changed")
        for metric, b in actual["bands"].items():
            prior = previous["locked"]["bands"][metric]
            if (b["delta"], b["h"]) != (prior["delta"], prior["h"]):
                raise AssertionError("H1 paired metric changed")


def main(folder):
    if sha256((ROOT/"MANIFEST.md").read_bytes()).hexdigest() != PLAN:
        raise ValueError("unregistered plan")
    folder.mkdir(exist_ok=False)
    lock, days, dev_labels = development()
    rows, stale = observe(lock.tail_days)
    pairs, features, scores = freeze(lock, rows)
    audit = dict(plan=PLAN, seed=SEED, tree=lock.base.tree_hash,
                 chosen=lock.base.setting, temperature=lock.scale.temperature,
                 fit_ids=lock.report["folds"][-1]["fit"]["ids"],
                 temperature_ids=lock.report["final_temp"]["ids"], dev_labels=dev_labels,
                 dates=fingerprint(days), tail=[lock.tail_days[0], lock.tail_days[-1]],
                 feature_manifest=features, scores=scores, ids=fingerprint([r.uid for r in rows]),
                 stale=fingerprint([asdict(s) for s in stale]))
    write(folder/"lock.json", audit)
    print("Forecasts frozen", flush=True)
    inputs, issues, impossible = generate(lock.tail_days, pairs)
    arms = {}
    for arm, evidence in inputs.items():
        result = evaluate(lock, days, join_pairs(pairs, evidence), stale)
        arms[arm] = result
        write(folder/(arm+".json"), result)
        print(arm, result["status"], flush=True)
    write(folder/"orders.json", dict(impossible=impossible, acquisition_issues=issues,
                                    status="hold" if impossible or any(r["holds"] for r in arms.values())
                                    else "timing deferred"))
    # All non-oracle results are now closed. Regenerate complete observations.
    revealed = generate(lock.tail_days, pairs, reveal=True)[0]["complete"]
    for arm in ("independent", "random10", "selective"):
        for uid, e in inputs[arm].items():
            t = revealed[uid]
            if t.feasible not in e.feasible or (e.y is not None and (e.y, e.hit) != (t.y, t.hit)):
                raise AssertionError("incompatible evidence")
    truth = evaluate(lock, days, join_pairs(pairs, revealed), stale)
    write(folder/"complete.json", truth)
    comparison = compare(arms, truth)
    write(folder/"comparison.json", comparison)
    with (folder/"unscored.csv").open("x") as file:
        table = csv.writer(file, lineterminator="\n")
        table.writerow(["arm", "slice", "M", "mean_to_zero", "mean_to_floor"])
        for name, result in sorted((arms | {"complete": truth}).items()):
            for row in missing_table(result):
                table.writerow([name, *("NA" if v is None else v for v in row)])
    regression(arms["independent"], audit)
    if freeze(lock, rows)[1:] != (features, scores) or lock.base.tree_hash != audit["tree"]:
        raise AssertionError("changed model or predictions")
    print("H1 matched. Selective bias exposed", comparison["exposed"])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
