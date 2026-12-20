"""Render the review appendix and reconcile the saved aggregates. No re-fitting."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from .run import PLAN, ROOT, RUNS


def line(*cells):
    print("| " + " | ".join(map(str, cells)) + " |")


def head(*cells):
    print()
    line(*cells)
    line(*(["---"] * len(cells)))


def verify(data):
    if data["manifest"] != PLAN:
        raise ValueError("manifest mismatch")
    for stage, name in (("development", "dev_counts"), ("tail", "tail_counts")):
        counts = data["audit"][stage]["counts"]
        assert counts["paths"] == 12*(448 if stage == "development" else 480)
        assert counts["attempts"] == counts["accepted"] + sum(
            v for k, v in counts.items() if k.startswith("suppressed/"))
        tables = data[name]
        for dim in tables.values():
            assert sum(map(Counter, dim.values()), Counter()) == tables["all"]["all"]
        assert counts["accepted"] == tables["all"]["all"]["total"]
    total = data["tail_counts"]["all"]["all"]
    assert data["slices"]["all"]["support"]["known"] + sum(data["excluded"].values()) == total["total"]
    for m in data["slices"].values():
        if not m["support"]["known"]:
            assert m["locked"]["guard"]["status"] == "inconclusive"
            continue
        for model in ("raw", "locked"):
            for key, band in m[model]["bands"].items():
                if band:
                    delta = m[model][key]-m["baseline"][key]
                    assert abs(delta-band["delta"]) < 1e-12


def triple(values):
    return " / ".join(f"{v:.3f}" for v in values)


def interval(b):
    if not b:
        return "NA"
    h = f"{b['h']:.4f}" if b["h"] is not None else "NA"
    return f"{b['delta']:+.4f} ± {h}"


def section(data, filename):
    verify(data)
    print(f"\n## {data['process'].title()} {data['seed']}\n")
    print(f"[Aggregate JSON](results/{filename})")
    head("Tail group", "T", "S", "U", "Gap", "Incomplete", "All")
    for dim in ("all", "ordinal", "excursion", "same_side", "cross", "rule"):
        for key, counts in sorted(data["tail_counts"][dim].items()):
            line(f"{dim} {key}" if dim != "all" else "All",
                 *(counts.get(c, 0) for c in ("target", "stop", "unresolved",
                                              "gap_before_resolution", "incomplete_coverage", "total")))
    print("\n### Locked contrasts and support")
    head("Group", "Known IDs", "Days K/R", "Sessions K/R", "Resolved Δ ± H", "Three-class Δ ± H",
         "Expiry Δ ± H", "Brier Δ ± H", "Guard")
    slices = data["slices"]
    order = ["all", "first", "later", "first_key_later", "first_key", "subsequent_key", "initial", "repeat"]
    order += sorted(set(slices)-set(order))
    for key in order:
        m = slices[key]
        n = m["support"]
        if n["known"] == 0:
            line(key, 0, "0/0", "0/0", "NA", "NA", "NA", "NA", "inconclusive")
            continue
        line(key, n["known"], f"{n['ticker_days']}/{n['resolved_days']}",
             f"{m['sessions']}/{m['resolved_sessions']}",
             *(interval(m["locked"]["bands"][k]) for k in ("resolved", "nll", "expiry", "brier")),
             m["locked"]["guard"]["status"])
    print("\n### Levels and class frequencies")
    head("Group", "Output", "Resolved", "Three-class", "Expiry", "Brier", "Predicted T / S / U", "Observed T / S / U")
    for key in order:
        m = slices[key]
        if not m["support"]["known"]:
            continue
        for model in ("baseline", "raw", "locked"):
            p = m[model]
            line(key, model, *(f"{p[k]:.5f}" if p[k] is not None else "NA"
                               for k in ("resolved", "nll", "expiry", "brier")),
                 triple(p["predicted"]), triple(m["observed"]))


def main(folder):
    assert sha256((ROOT/"MANIFEST.md").read_bytes()).hexdigest() == PLAN
    print("# H1 v1 · Evaluation appendix\n")
    print("See [the director report](REPORT_H1.md) for the decisions. "
          "K and R indicate known and resolved. Days count distinct dated securities. "
          "Cross rows give accepted press ordinal / excursion / skipped first / repeat. "
          "Rule rows give ordinal / old geometry indicator. "
          "Gaps and incomplete coverage are unknown. There were no conflicting ties in these draws.\n")
    print("Each estimate uses its own ticker-day weights. Δ is CatBoost minus time/side. "
          "H is the conservative session-block half-width. Inconclusive estimates are descriptive only. "
          "Clear refers to the indicated slice screen only. The JSON also gives class support, "
          "raw deltas, every component width, residuals, fixed reliability bins and development logs. "
          "The repeat is excluded from the six empirical results.")
    for process, seed in RUNS:
        path = folder/f"{process}-{seed}.json"
        data = json.loads(path.read_text())
        assert (data["process"], data["seed"]) == (process, seed)
        section(data, path.name)
        if (process, seed) == RUNS[0]:
            repeat = json.loads((folder/f"{process}-{seed}-repeat.json").read_text())
            verify(repeat)
            for k in ("audit", "dev_counts", "tail_counts", "evaluation_ids", "slices", "guard"):
                assert data[k] == repeat[k]


if __name__ == "__main__":
    main(Path(sys.argv[1]))
