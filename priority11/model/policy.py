"""Closed registry of generated feature producers. No artifact or provider reads."""
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import re

from .settings import FIELDS, header

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = "p11-bound-v3"
FEATURES = (
    ("seconds_left", "s", "(cutoff_ns-t_ns)/1e9"),
    ("side", "sign", "d=+1 if E>=H, -1 if E<=L, otherwise suppress"),
    ("or_atr", "ATR", "(H-L)/A"),
    ("signed_vwap_atr", "ATR", "d*(E-W)/A"),
    ("log_open_rvol", "log ratio", "ln(1+OR volume/mean(prior OR volumes))"),
    ("log_minute_rvol", "log ratio", "ln(1+r[m])"),
    ("log_rvol_change", "log ratio", "ln(1+r[m])-ln(1+mean(r[m-3:m]))"),
    ("extension_r", "R", "d*(E-(H if long else L))/R"),
)
PINS = {"snapshot_id", "price_basis", "predictor_feed", "label_feed",
        "eligibility_policy", "serving_feed", "predictor_adapter", "policy_token"}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def fingerprint(relative):
    return sha256((ROOT / relative).read_bytes()).hexdigest()


def document(snapshot):
    """Build from explicit local configuration, never from a manifest."""
    if type(snapshot) is not str:
        raise ValueError("missing or invalid runtime policy")
    if tuple(f[0] for f in FEATURES) != FIELDS:
        raise ValueError("producer feature order disagrees with model")
    calendar = dict(zone="America/New_York", sessions="fictional-weekdays-v1")
    sources = ["priority11/model/fields.py", "priority11/model/data.py",
               "task2/core.py", "task2/volume.py", "task2/inputs.py"]
    if snapshot in ("short-v1", "scheduled-v1"):
        basis, eligibility = "fictional-raw-v1", "all-generated-v1"
        history, serving, labels = "11c-replay", "11c-receipts", "fictional-clock-v1"
        adapter, delay = "11c-legacy-v2", "trades +100ms, bars +100ms from completion"
        calendar.update(exchange="none (11C legacy fixture)", baseline="11c-fictional-weekdays-v1")
        sources.append("priority11/integration/replay.py")
    elif re.fullmatch(r"h1-v1/(null|signal|harm)/[0-9]+", snapshot):
        basis, eligibility = "generated-raw-v1", "all-prints-v1"
        history, serving, labels = "h1-replay", "h1-receipts", "h1-final-clock"
        adapter, delay = "h1-current-v2", "trades +40..650ms, bars +100..850ms from completion"
        calendar.update(sessions="NYSE-full-embargo-v1", baseline="NYSE-including-half-days-v1",
                        exchange="NYSE", pandas_market_calendars=version("pandas_market_calendars"))
        sources.extend(["priority11/h1/morning.py", "priority11/h1/replay.py",
                        "priority11/m3/replay.py"])
    elif snapshot in ("draws-v1/expiry", "draws-v1/directional"):
        basis, eligibility = "draws-raw-v1", "generated-draws-v1"
        history, serving, labels = "11a-generated", "11a-vector", "11a-categorical"
        adapter, delay = "11a-direct-v1", "direct covariate draws, no receipt simulation"
        calendar["baseline"] = "direct draws"
        sources.append("priority11/model/synthetic.py")
    else:
        raise ValueError("unknown synthetic policy")
    direct = adapter == "11a-direct-v1"
    extras = {}
    if not direct:
        sources.extend(["priority11/baseline.py",
                        "priority11/labels/labeler.py", "priority11/labels/coverage.py"])
        extras["baseline"] = dict(
            version="dated-minutes-v1", volume_basis="unadjusted-shares-v1",
            vintage="first hour published as a unit, frozen by 09:30 ET on anchor",
            observations="60 UTC minute starts from 09:30 ET, explicit zero, null unavailable",
            source="11C legacy constant 1000 shares per slot" if adapter == "11c-legacy-v2"
                   else "H1 generated session volumes including known silence")
    hashes = {name: fingerprint(name) for name in sources}
    if adapter == "h1-current-v2":
        from orb_scanner import mcal
        hashes["orb_scanner/mcal.py"] = sha256(Path(mcal.__file__).read_bytes()).hexdigest()
    return dict(
        version="p11-policy-v3", feature_transport="named-object-v1",
        snapshot_id=snapshot, **header(),
        **extras,
        features=[dict(name=n, unit=u, definition=d) for n, u, d in FEATURES],
        code_sha256=hashes,
        calendar=calendar, price_basis=basis, eligibility_policy=eligibility,
        feeds=dict(training_predictor=history, serving_predictor=serving, label=labels),
        adapters=dict(training=adapter, serving=adapter,
                      label="draw-v1" if direct else "synthetic-coverage-v1"),
        timing=dict(clock="UTC ns, ET [09:35,10:30), receipt <= t, receipts first on ties",
                    sampling=delay, entry="last eligible trade by t, age <=1s, no quote refresh",
                    validity="current arm, suppress ambiguity, gaps and missing inputs, ignore bar revisions"),
        conventions=dict(
            opening="H=max high > L=min low, first five distinct positive-volume RTH minutes from 09:30",
            atr="A=positive prior scan ATR14 in USD/share (synthetic stand-in), R=0.15*A",
            minute="m ends at floor(t to minute), completed bars received by t only",
            vwap="W=sum((high+low+close)*volume)/(3*sum(volume)) from RTH open through m",
            rvol=("11C legacy only, 15 preceding fictional weekdays, same clock, positive means"
                  if adapter == "11c-legacy-v2" else
                  "r[j]=volume[j]/mean(prior same-clock volumes[j]), per feed, "
                  "15 preceding sessions including half days, complete nonnegative history, positive means"),
            labels="categorical draws" if direct else
                   "first d*(price-E)/R >=1.5 or <=-1 in (t,10:30), no recross reset, "
                   "unresolved only with coverage, exclude unknown"),
    )


@dataclass(frozen=True)
class Binding:
    snapshot: str
    payload: bytes
    token: str
    source: tuple

    def pins(self):
        return dict(self.source, policy_token=self.token)


def local(snapshot):
    spec = document(snapshot)
    payload = canonical(spec)
    pins = dict(snapshot_id=snapshot, price_basis=spec["price_basis"],
                predictor_feed=spec["feeds"]["training_predictor"],
                serving_feed=spec["feeds"]["serving_predictor"],
                predictor_adapter=spec["adapters"]["training"],
                label_feed=spec["feeds"]["label"], eligibility_policy=spec["eligibility_policy"])
    return Binding(snapshot, payload, sha256(payload).hexdigest(), tuple(pins.items()))


# One immutable configuration per generated source. Load independently re-reads
# local code. No file reads or digest calculations on a warmed request.
producer = lru_cache(maxsize=None, typed=True)(local)


def declare(snapshot, **source):
    """Only issue a token for a producer declaring the registered feed mapping."""
    binding = producer(snapshot)
    if source != {k: v for k, v in binding.source if k != "snapshot_id"}:
        raise ValueError("incompatible producer policy")
    return binding.pins()


def verify_source(request):
    snapshot = request.get("snapshot_id")
    if type(snapshot) is not str:
        raise ValueError("missing or invalid source policy")
    binding = producer(snapshot)
    for key, expected in binding.pins().items():
        if type(request.get(key)) is not str or request[key] != expected:
            raise ValueError(f"incompatible source policy: {key}")
    return binding


def common_policy(rows):
    """Check before exclusions too. An empty block carries no training votes."""
    if not rows:
        return None
    binding = rows[0].policy
    if type(binding) is not Binding or binding != producer(binding.snapshot):
        raise ValueError("missing or stale row policy")
    if any(r.policy != binding for r in rows):
        raise ValueError("mixed row policies")
    return binding
