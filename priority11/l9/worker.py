"""Two fresh processes with distinct read sets. No custodian or source interface."""
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from prob_model.priority11.model.maths import Baseline, fit_baseline
from prob_model.priority11.model.model import Scorer, calibrate, export, raw
from prob_model.priority11.model.pipeline import audit, select, size_temperature
from prob_model.priority11.model.policy import canonical
from prob_model.priority11.model.settings import GRID, MIN_TEMP, header
from .admission import admit, commitment
from .plan import SNAPSHOT, require, sha
from .receipts import block, validate

ARTIFACT = ("manifest.json", "model.cbm", "lock.json")


def file_guard(folder, allowed):
    """Catch accidental Python opens outside the worker's study file set."""
    domain = folder.parent.parent

    def guard(event, args):
        if event != "open" or isinstance(args[0], int):
            return
        name = args[0]
        path = Path(name.decode() if isinstance(name, bytes) else name).resolve()
        if path.is_relative_to(domain) and (path.parent != folder or path.name not in allowed):
            raise PermissionError("file outside worker allocation")

    return guard


def write(path, value):
    data = canonical(value)
    with path.open("xb") as out:
        out.write(data)
    return sha256(data).hexdigest()


def read(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, "sealed content changed")
    value = json.loads(data)
    require(canonical(value) == data, "noncanonical store")
    return value


def develop(folder, spec, features, outcomes):
    slots = spec["slots"]
    rows, stale = admit(features, slots)
    records = validate(rows, outcomes)
    blocks, log = {}, {}
    for name, limit in spec["limits"].items():
        b, _, rev = block(rows, records, slots, limit)
        blocks[name] = b
        log[name] = dict(**audit(b), revisions=rev)
    ct, eligible, rates = size_temperature(blocks["fit1"])
    require(ct == MIN_TEMP, "reserved calibration length insufficient, stop")
    folds = [tuple(blocks[f"{role}{i}"] for role in ("fit", "temp", "select"))
             for i in (1, 2, 3)]
    base, use, selection = select(folds, GRID)
    baseline = fit_baseline(base.fit)
    folds[-1][2].before(blocks["final"])
    diagnostic = calibrate(base, blocks["final"], final=True, ct=ct)
    scale = diagnostic if use and eligible else raw(
        base, "development chose raw" if eligible else "zero lower rate")
    manifest = export(folder, base, scale)
    comparator = {k: v.tolist() if isinstance(v, np.ndarray) else v
                  for k, v in asdict(baseline).items()}
    # Exclude volatile native serialization IDs from the replication comparison.
    stable = dict(tree=base.tree_hash, setting=list(base.setting), scaled=use,
                  temperature=scale.temperature, diagnostic=diagnostic.temperature,
                  comparator=comparator, blocks=log, rates=rates,
                  selection=sha([selection["raw_grid"], selection["pooled_scaled"],
                                 [f["tree_hash"] for f in selection["folds"]]]))
    write(folder/"lock.json", dict(manifest=manifest, scale=asdict(scale),
                                   diagnostic=asdict(diagnostic), stable=stable,
                                   development=commitment(rows, stale)))


def score(folder, spec, features, pins):
    rows, stale = admit(features, spec["slots"], profile=spec["profile"])
    require(rows, "no prediction support")
    lock = read(folder/"lock.json", pins["lock.json"])
    require(lock["manifest"] == pins["manifest.json"], "model lock mismatch")
    scorer = Scorer.load(folder, lock["manifest"], runtime=SNAPSHOT)
    comparator = lock["stable"]["comparator"]
    baseline = Baseline(**{k: np.asarray(v) for k, v in comparator.items()})
    pairs = []
    for r, b in zip(rows, baseline.predict(np.array([r.x for r in rows])), strict=True):
        p = scorer.score(header(), r.x._asdict(), token=r.policy.token)
        require("probabilities" in p, "unavailable prediction")
        pairs.append([r.uid, p["probabilities"], b.tolist()])
    write(folder/"predictions.json", dict(support=commitment(rows, stale), pairs=pairs,
                                         features=pins["features.json"], lock=pins["lock.json"]))


def main():
    stage, pins = sys.argv[1], json.loads(sys.argv[2])
    folder = Path.cwd()
    names = {"spec.json", "features.json"}
    if stage == "develop":
        names.add("receipts.json")
    else:
        require(stage == "score", "unknown worker")
        names.update(ARTIFACT)
    require(names == pins.keys() == {p.name for p in folder.iterdir()}, "worker input set")
    outputs = set(ARTIFACT) if stage == "develop" else {"predictions.json"}
    sys.addaudithook(file_guard(folder, names | outputs))
    spec = read(folder/"spec.json", pins["spec.json"])
    features = read(folder/"features.json", pins["features.json"])
    if stage == "develop":
        develop(folder, spec, features, read(folder/"receipts.json", pins["receipts.json"]))
    else:
        score(folder, spec, features, pins)


if __name__ == "__main__":
    main()
