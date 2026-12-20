"""Flatten aggregate JSON for review. No row data or simulator imports."""
import csv
import json
from pathlib import Path
import sys


def table(folder, out):
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["arm", "slice", "weight", "attempts", "stale", "paired", "unknown",
                     "target", "stop", "unresolved", "resolved_days", "paired_rate", "known_rate",
                     "resolved_rate", "resolved_delta", "resolved_H", "resolved_min", "resolved_max",
                     "nll_delta", "nll_H", "nll_min", "nll_max", "expiry_delta", "expiry_H",
                     "brier_delta", "brier_H", "T_resolved", "S_resolved", "U_resolved",
                     "T_nll", "S_nll", "U_nll", "full_only_paired", "full_resolved", "full_H",
                     "full_nll", "full_nll_H", "ticker_day_verdict"])
    for path in sorted(folder.glob("*.json")):
        result = json.loads(path.read_text())
        for name, r in result.get("slices", {}).items():
            support = r["scores"]["ticker_day"]["support"]
            for mode, data in r["sensitivity"].items():
                rates = r["coverage"][mode]
                row = [path.stem, name, mode, r["attempts"], sum(r["suppressed"].values()),
                       r["paired"], sum(r["unknown"].values()), *support["class_rows"],
                       support["resolved_days"], rates["paired"], rates["known"], rates["resolved"]]
                for metric in ("resolved", "nll", "expiry", "brier"):
                    b = r["scores"][mode]["bands"].get(metric) or {}
                    row.extend([b.get("delta"), b.get("h"), *data["outer"].get(metric, [])])
                row.extend(data["stress"][k][m] for m in ("resolved", "nll") for k in "TSU")
                row.append(r["full_count"])
                for metric in ("resolved", "nll"):
                    b = (r["full_only"] or r)["scores"][mode]["bands"].get(metric) or {}
                    row.extend([b.get("delta"), b.get("h")])
                row.append(r["decision"]["status"])
                writer.writerow(["NA" if x is None else x for x in row])


if __name__ == "__main__":
    table(Path(sys.argv[1]), sys.stdout)
