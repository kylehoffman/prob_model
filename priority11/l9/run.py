"""Disposable local custodian simulation. A new directory is a new trust domain."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from prob_model.priority11.model.policy import ROOT, canonical
from .admission import admit, commitment
from .plan import STANDARD, START, manifest, require, sha, verify
from .review import finish, reconcile
from .source import generate, sealed_inputs
from .worker import ARTIFACT, read, write

STEPS = ("registered", "developed", "sealed", "scored", "released")


def hashes(folder, names):
    return {name: sha256((folder/name).read_bytes()).hexdigest() for name in names}


def worker(folder, stage, pins):
    # Fresh exec with closed descriptors, empty stdin and an allowlisted environment.
    env = {"PYTHONPATH": f"{ROOT.parent}:{ROOT.parent/'src'}", "PYTHONNOUSERSITE": "1"}
    subprocess.run([sys.executable, "-B", "-P", "-m", "prob_model.priority11.l9.worker",
                    stage, json.dumps(pins)], cwd=folder, env=env, check=True, close_fds=True,
                   stdin=subprocess.DEVNULL)
    require(hashes(folder, pins) == pins, "worker inputs changed")


def stamp():
    return datetime.now(timezone.utc).isoformat()


class Custodian:
    """A fixed cohort per registry. Commit intent before entering each stage."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.registry = self.root/"custody.sqlite"
        self.study = self.root/"study"
        self.dev = self.study/"development"
        self.scoring = self.study/"scoring"
        self.outcomes = self.study/"sealed"/"outcomes.json"
        self.plan = self.study/"registration.json"

    def register(self, n=480, *, profile=STANDARD):
        doc = manifest(n, profile=profile)
        self.root.mkdir(mode=0o700, exist_ok=False)
        self.study.mkdir()
        digest = write(self.plan, doc)
        self.plan.chmod(0o400)
        with closing(sqlite3.connect(self.registry)) as db, db:
            db.execute("CREATE TABLE audit (step TEXT PRIMARY KEY, utc TEXT, payload BLOB)")
            db.execute("INSERT INTO audit VALUES (?,?,?)",
                       ("registered", stamp(), canonical(dict(run=doc["run"], digest=digest))))
        return digest

    def connect(self):
        return sqlite3.connect(self.registry.as_uri()+"?mode=rw", uri=True)

    def audit(self):
        with closing(self.connect()) as db:
            return [dict(step=k, utc=t, **json.loads(v)) for k, t, v in
                    db.execute("SELECT * FROM audit ORDER BY rowid")]

    @contextmanager
    def stage(self, name):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            events = dict(db.execute("SELECT step,payload FROM audit ORDER BY rowid"))
            require(tuple(events) == STEPS[:STEPS.index(name)], "wrong stage or retired cohort")
            db.execute("INSERT INTO audit VALUES (?,?,?)",
                       ("busy", stamp(), canonical(dict(at=name))))
        # A crash leaves 'busy' terminal. Never resume a possibly consumed release.
        try:
            log = {k: json.loads(v) for k, v in events.items()}
            doc = verify(self.plan, log["registered"]["digest"])
            require(doc["run"] == log["registered"]["run"], "wrong run")
            result = {}
            yield doc, log, result
            verify(self.plan, log["registered"]["digest"])
            with closing(self.connect()) as db, db:
                changed = db.execute("UPDATE audit SET step=?,utc=?,payload=? WHERE step='busy'",
                                     (name, stamp(), canonical(result)))
                require(changed.rowcount == 1, "missing intent")
        except BaseException as error:
            with closing(self.connect()) as db, db:
                db.execute("UPDATE audit SET step='failed',utc=?,payload=? WHERE step='busy'",
                           (stamp(), canonical(dict(at=name, error=type(error).__name__))))
            raise

    def develop(self):
        with self.stage("developed") as (doc, _, result):
            cal = doc["calendar"]
            slots = cal["slots"][:START]
            limits = {k: v for k, v in cal["limits"].items() if k != "tail"}
            self.dev.mkdir()
            f, y = generate(slots, limits)
            pins = {"spec.json": write(self.dev/"spec.json", dict(slots=slots, limits=limits)),
                    "features.json": write(self.dev/"features.json", f),
                    "receipts.json": write(self.dev/"receipts.json", y)}
            del f, y
            require(set(self.study.iterdir()) == {self.plan, self.dev}, "tail must be absent")
            worker(self.dev, "develop", pins)
            outputs = hashes(self.dev, ARTIFACT)
            lock = read(self.dev/"lock.json", outputs["lock.json"])
            result.update(inputs=pins, artifact=outputs, support=lock["development"],
                          stable=sha(lock["stable"]), tail_absent=True)

    def seal(self):
        with self.stage("sealed") as (doc, _, result):
            cal = doc["calendar"]
            slots = cal["slots"][START:]
            profile = doc["generator"]["tail_predictor"]
            self.scoring.mkdir()
            self.outcomes.parent.mkdir()
            f, outcome_digest = sealed_inputs(slots, cal["limits"]["tail"], profile,
                                               lambda y: write(self.outcomes, y))
            pins = {"spec.json": write(self.scoring/"spec.json", dict(slots=slots, profile=profile)),
                    "features.json": write(self.scoring/"features.json", f)}
            self.outcomes.chmod(0o400)
            rows, stale = admit(read(self.scoring/"features.json", pins["features.json"]),
                                slots, profile=profile)
            result.update(inputs=pins, outcomes=outcome_digest, support=commitment(rows, stale),
                          end=slots[-1]["close"], sessions=len(f["sessions"]))

    def check_lock(self, log):
        dev = log["developed"]
        expected = {**dev["inputs"], **dev["artifact"]}
        require(hashes(self.dev, expected) == expected, "development or lock mutation")
        pins = log["sealed"]["inputs"]
        require(hashes(self.scoring, pins) == pins, "feature mutation")
        return {**pins, **dev["artifact"]}

    def batch(self, doc, log, predictions):
        slots = doc["calendar"]["slots"][START:]
        pins = self.check_lock(log)
        require(hashes(self.scoring, pins) == pins, "scoring copy mutation")
        rows, stale = admit(read(self.scoring/"features.json", pins["features.json"]),
                            slots, profile=doc["generator"]["tail_predictor"])
        require(commitment(rows, stale) == log["sealed"]["support"], "support mutation")
        pairs = reconcile(rows, stale, read(self.scoring/"predictions.json", predictions),
                          pins["features.json"], pins["lock.json"])
        return rows, stale, pairs

    def score(self):
        with self.stage("scored") as (doc, log, result):
            pins = self.check_lock(log)
            for name in ARTIFACT:
                (self.scoring/name).write_bytes((self.dev/name).read_bytes())
            worker(self.scoring, "score", pins)
            digest = hashes(self.scoring, ["predictions.json"])["predictions.json"]
            rows, stale, _ = self.batch(doc, log, digest)
            result.update(predictions=digest, support=commitment(rows, stale))

    def release(self, run, end, support):
        with self.stage("released") as (doc, log, result):
            cal = doc["calendar"]
            limit = cal["limits"]["tail"]
            require(run == doc["run"] and type(end) is int and end == limit["cutoff"]
                    == log["sealed"]["end"] and log["sealed"]["sessions"] == doc["n"]
                    and canonical(support) == canonical(log["scored"]["support"])
                    == canonical(log["sealed"]["support"]), "wrong cohort, end or incomplete request")
            rows, stale, pairs = self.batch(doc, log, log["scored"]["predictions"])
            # The only post-seal read. The intent is already durable.
            (self.root/"release-attempted").touch(exist_ok=False)
            outcomes = read(self.outcomes, log["sealed"]["outcomes"])
            report = finish(rows, stale, pairs, outcomes, cal["slots"][START:], limit)
            result.update(report=write(self.study/"final.json", report), support=report["support"],
                          end=end)
        return report


def rehearse(root):
    c = Custodian(root)
    digest = c.register()
    c.develop()
    c.seal()
    c.score()
    events = c.audit()
    report = Custodian(root).release(events[0]["run"], events[2]["end"], events[3]["support"])
    lock = read(c.dev/"lock.json", events[1]["artifact"]["lock.json"])
    return dict(manifest=digest, audit=c.audit(), development=lock["stable"], final=report)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="l9-") as temp:
        print(canonical(rehearse(Path(temp)/"run")).decode())
