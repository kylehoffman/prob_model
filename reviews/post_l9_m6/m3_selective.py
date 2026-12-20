"""Replay the L9 release reducer on a kept disposable root with planted selective loss.

Usage, from the code root whose rehearsal produced <root>:
    PYTHONPATH=src:. python -B prob_model/reviews/post_l9_m6/m3_selective.py <root>/run

<root> must come from rehearse_keep.py (already released, generated data only).
The script never writes to <root>. For each fraction it hides the known later-break
rows on which the locked model did WORST relative to time/side (outcome-selective
missingness), replacing every receipt with a pending all-feasible version, and
reruns review.finish exactly as the release stage does.
"""
from dataclasses import asdict
import json
import sys
from pathlib import Path

import numpy as np

from prob_model.priority10 import power
from prob_model.priority11.l9.admission import admit
from prob_model.priority11.l9.plan import START, sha
from prob_model.priority11.l9.review import finish, reconcile
from prob_model.priority11.m3 import analysis as m3
from prob_model.priority11.m3.evidence import Evidence

root = Path(sys.argv[1])
audit = [dict(step=s) | json.loads(p) for s, p in __import__("sqlite3").connect(
    root/"custody.sqlite").execute("SELECT step, payload FROM audit ORDER BY rowid")]
doc = json.loads((root/"study/registration.json").read_bytes())
slots, limit = doc["calendar"]["slots"][START:], doc["calendar"]["limits"]["tail"]
scoring = root/"study/scoring"
features = json.loads((scoring/"features.json").read_bytes())
predictions = json.loads((scoring/"predictions.json").read_bytes())
outcomes = json.loads((root/"study/sealed/outcomes.json").read_bytes())
rows, stale = admit(features, slots)
pairs = reconcile(rows, stale, predictions, audit[2]["inputs"]["features.json"],
                  audit[1]["artifact"]["lock.json"])

base = finish(rows, stale, pairs, outcomes, slots, limit)
assert sha(base) == audit[4]["report"], "reducer does not reproduce the released aggregate"

later = []
for r in rows:
    last = outcomes[r.uid]["receipts"][-1][1]
    if m3.member("later", r.diag.number, r.diag.ordinal) and last["y"] is not None:
        p = np.array([pairs[r.uid].locked]); b = np.array([pairs[r.uid].baseline])
        y = np.array([last["y"]])
        later.append((float(power.losses(p, y)[0, 0] - power.losses(b, y)[0, 0]), r.uid))
later.sort(reverse=True)


def summary(report):
    s = report["sensitivity"]["later"]
    return dict(h1_status=report["h1"]["status"], h1_later=report["h1"]["veto"].get("later"),
                m3_holds=report["m3_holds"], later_reasons=s["decision"]["reasons"],
                later_outer=s["sensitivity"]["ticker_day"]["outer"],
                later_coverage=s["coverage"], tipping=s["tipping"])


out = {"known_later": len(later), "baseline": summary(base)}
for fraction in (0.01, 0.02, 0.05, 0.10):
    hidden = [uid for _, uid in later[:round(fraction*len(later))]]
    changed = json.loads(json.dumps(outcomes))
    for uid in hidden:
        ns = changed[uid]["receipts"][0][0]
        changed[uid]["receipts"] = [[ns, asdict(Evidence(uid, None, "pending", None, "TSU", False, "TSU"))]]
    out[f"selective_{fraction}"] = dict(hidden=len(hidden), **summary(
        finish(rows, stale, pairs, changed, slots, limit)))
print(json.dumps(out, indent=1, default=str))
