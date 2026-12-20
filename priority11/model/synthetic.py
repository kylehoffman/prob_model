"""Fictional weekday slots, predictors and categorical draws. No path reader."""
from datetime import date, timedelta
from math import log1p

import numpy as np
from scipy.special import expit

from .data import Calendar, NS, cutoff, join
from .policy import declare
from .settings import CLASSES, SLOTS, header


def generate(scenario, n=SLOTS):
    if scenario not in ("expiry", "directional"):
        raise ValueError("unknown simulation")
    pins = declare(f"draws-v1/{scenario}", price_basis="draws-raw-v1",
                   label_feed="11a-categorical", eligibility_policy="generated-draws-v1",
                   predictor_feed="11a-generated", serving_feed="11a-vector",
                   predictor_adapter="11a-direct-v1")
    rng = np.random.default_rng(11011)
    days, requests, labels, ready = [], [], [], {}
    day = date(2040, 1, 1)
    while len(days) < n:
        day += timedelta(days=1)
        if day.weekday() >= 5:
            continue
        session = day.isoformat()
        days.append(session)
        if len(days) % 23 == 0:
            continue
        end = cutoff(session)
        for j in range(8):
            security = f"fictional-{j:02d}"
            width, opening = rng.uniform(.1, 1), log1p(rng.lognormal())
            for left in rng.choice(3300, size=int(rng.integers(1, 5)), replace=False) + 1:
                t = end - int(left)*NS
                uid = f"{scenario}/{session}/{security}/{t}"
                side = int(rng.choice([-1, 1]))
                minute = log1p(rng.lognormal())
                change = minute - log1p(rng.lognormal())
                distance, extension = float(rng.normal(.2, .25)), float(rng.exponential(.5))
                x = dict(seconds_left=int(left), side=side, or_atr=width,
                         signed_vwap_atr=distance, log_open_rvol=opening,
                         log_minute_rvol=minute, log_rvol_change=change, extension_r=extension)
                edge = 100 + j + side*width*2
                requests.append(dict(**pins, request_id=uid, session=session, security_id=security,
                                     t_ns=t, cutoff_ns=end, side=side, atr="4.00",
                                     entry=f"{edge + side*.6*extension:.8f}", features=x))
                expiry = expit(1.2 - left/850 - .9*change)
                q = .4 if scenario == "expiry" else expit(-.4 + 4*(distance-.2) + .8*change)
                missing, expires, target = rng.random(3)
                y = None if missing < .03 else (2 if expires < expiry else int(target >= q))
                labels.append(dict(request_id=uid, outcome=None if y is None else CLASSES[y],
                                   reason="gap" if y is None else None,
                                   hit_ns=t + NS//2 if y in (0, 1) else None))
                ready[uid] = end + NS
    return Calendar(days, join(header(), requests, reversed(labels), available_ns=ready))
