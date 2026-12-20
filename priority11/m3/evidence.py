"""Project H2 evidence onto immutable IDs, separately from the forecast batch."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction

from prob_model.priority11.labels import label_batch, verify_coverage
from prob_model.priority11.labels.coverage import source_context
from prob_model.priority11.model.settings import CLASSES
from .replay import Pair

CODES = "TSU"


@dataclass(frozen=True)
class Evidence:
    uid: str
    y: int | None
    reason: str | None
    hit: int | None
    feasible: str
    full: bool
    h2_feasible: str

    def __post_init__(self):
        if (not self.feasible or not set(self.feasible) <= set(self.h2_feasible) <= set(CODES)
                or (self.y is None) != bool(self.reason)
                or self.y is not None and (self.y not in (0, 1, 2) or self.feasible != CODES[self.y])
                or (self.y in (0, 1)) != (self.hit is not None)):
            raise ValueError("invalid H2 evidence")

    def label(self):
        return dict(request_id=self.uid, outcome=None if self.y is None else CLASSES[self.y],
                    reason=self.reason, hit_ns=self.hit)


@dataclass(frozen=True)
class Case:
    pair: Pair
    evidence: Evidence

    def __post_init__(self):
        if self.pair.press.uid != self.evidence.uid:
            raise ValueError("unpaired evidence")

    @property
    def press(self):
        return self.pair.press


def witnessed(req, path, coverage, barriers):
    """A certified later touch rules out U even if an earlier gap hides order."""
    target, stop = (Fraction(barriers[k]) for k in ("target", "stop"))
    lo, hi = sorted((target, stop))
    gaps = [(g["start_ns"], g["end_ns"]) if isinstance(g, dict) else g
            for g in path.get("gaps") or ()]
    for row in path["trades"]:
        if isinstance(row, dict):
            if not row.get("eligible", True) or "ts_lower_ns" in row:
                continue
            t, price = row["ts_ns"], row["price"]
        else:
            t, price = row
        if (req["t_ns"] < t < req["cutoff_ns"] and coverage.covers(t, t+1)
                and not any(a <= t <= b for a, b in gaps)
                and not lo < Fraction(price) < hi):
            return True
    return False


def read(requests, path):
    """One generated security-session. Keep session issues out of press causes."""
    first = requests[0]
    if any(source_context(r) != source_context(first) for r in requests):
        raise ValueError("mixed source pins")
    key = first["security_id"], first["session"]
    audit = verify_coverage(first, path)
    full = audit.covers(*audit.requested) and not path.get("gaps")
    diagnostics = label_batch(requests, {key: path}, include_diagnostics=True)
    by_id = {r["request_id"]: r for r in requests}
    result = {}
    for d in diagnostics:
        uid = d["request_id"]
        y = None if d["outcome"] is None else CLASSES.index(d["outcome"])
        raw = "".join(CODES[CLASSES.index(k)] for k in d["feasible_outcomes"])
        # H2 copies issues[0] into reason on missing coverage. The issue may
        # predate the key. Only attribute the unverified interval to this ID.
        reason = "incomplete_coverage" if d["notes"] else d["reason"]
        touched = raw == "TSU" and witnessed(by_id[uid], path, audit, d["barriers"])
        result[uid] = Evidence(uid, y, reason, d["hit_ns"], "TS" if touched else raw, full, raw)
    if result.keys() != by_id.keys():
        raise ValueError("unmatched diagnostic IDs")
    return result, sorted(set(audit.issues))


def shared_orders(original, alternatives):
    """Select one supplied physical ordering per ticker-day, never per press."""
    if not alternatives:
        raise ValueError("no supported ordering")
    for alt in alternatives:
        if alt.keys() != original.keys():
            raise ValueError("different IDs")
        for uid, obs in original.items():
            new = alt[uid]
            if (new.uid != uid or new.y is None or CODES[new.y] not in obs.feasible
                    or obs.y is not None and new != obs):
                raise ValueError("inconsistent ordering")
    ambiguous = [uid for uid, e in original.items() if e.y is None]
    return {k: next((a for a in alternatives if all(a[u].y == y for u in ambiguous)), None)
            for y, k in enumerate(("target_first", "stop_first"))}


def join_pairs(pairs, evidence):
    if len(pairs) != len(evidence) or {p.press.uid for p in pairs} != evidence.keys():
        raise ValueError("unmatched score manifest")
    return tuple(Case(p, evidence[p.press.uid]) for p in pairs)


def by_path(pairs):
    groups = defaultdict(list)
    for p in pairs:
        groups[p.press.key].append(p)
    return groups
