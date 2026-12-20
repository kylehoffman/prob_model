"""Fresh L9 rehearsal that keeps its disposable root for later probes.

Usage (from the scanner root): PYTHONPATH=src:. python -B prob_model/reviews/post_l9_m6/rehearse_keep.py <new-dir>
Prints the same object as `python -m prob_model.priority11.l9.run` and compares
the stable development and final aggregate digests with the archived AUDIT_L9.json.
"""
import json
import sys
from pathlib import Path

from prob_model.priority11.l9.plan import sha
from prob_model.priority11.l9.run import rehearse
from prob_model.priority11.model.policy import ROOT, canonical

root = Path(sys.argv[1])
result = rehearse(root/"run")
(root/"rehearsal.json").write_bytes(canonical(result))
reference = json.loads((ROOT/"priority11/l9/AUDIT_L9.json").read_bytes())
checks = dict(
    steps=[e["step"] for e in result["audit"]] == [e["step"] for e in reference],
    development=sha(result["development"]) == reference[1]["stable"],
    support=result["audit"][2]["support"] == result["audit"][3]["support"] == reference[2]["support"],
    final=sha(result["final"]) == reference[4]["report"],
    registration_changed=result["manifest"] != reference[0]["digest"],
)
print(json.dumps(dict(checks=checks, h1=result["final"].get("h1"),
                      m3_holds=result["final"].get("m3_holds"),
                      purges=result["final"]["purges"], support=result["final"]["support"]),
                 indent=1, default=str))
