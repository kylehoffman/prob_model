"""Run the full P11C synthetic walk-forward test and print aggregate results."""
from dataclasses import replace
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from prob_model.priority11.model.fields import current_features
from prob_model.priority11.model.demo import benchmark
from prob_model.priority11.model.model import Scorer, export
from prob_model.priority11.model.pipeline import develop, evaluate
from prob_model.priority11.model.settings import header
from .replay import generate, morning

RUNTIME = "scheduled-v1"


def press_latency(lock):
    """From a prepared engine to the triple, without keyboard, feed or UI."""
    with TemporaryDirectory() as folder:
        path = Path(folder)
        scorer = Scorer.load(path, export(path, lock.base, lock.scale), runtime=RUNTIME)
        timings, meta = [], header()

        def on_press(engine, t, uid, token):
            start = perf_counter_ns()
            state = engine.press(t, uid)
            result = scorer.score(meta, current_features(engine, state, t), token=token)
            timings.append(perf_counter_ns() - start)
            p = result["probabilities"]
            if len(p) != 3 or not all(0 <= v <= 1 for v in p) or abs(sum(p)-1) > 1e-12:
                raise AssertionError("invalid score")
            return state

        rng = Random(1104)
        for i in range(510):
            morning("2045-02-06", f"speed-{i}", rng, on_press=on_press, covered=True)
        measured = timings[20:]
        p50, p95, p99 = np.percentile(measured, [50, 95, 99])/1e6
        return dict(samples=len(measured), p50_ms=p50, p95_ms=p95, p99_ms=p99)


def run():
    short, legacy = generate()
    try:
        develop(short, grid=True)
    except ValueError as exc:
        if str(exc) != "insufficient selection support":
            raise
        legacy["development_blocked"] = str(exc)
    else:
        raise AssertionError("short fixture unexpectedly passed the class guard")
    calendar, counts = generate(covered=True)
    lock = develop(calendar, grid=True)
    tail = calendar.block(lock.tail)
    report = evaluate(lock, tail)
    # Benchmark the actual policy and independently exercise the fitted T, even
    # if the forward rule locked T=1. The diagnostic cannot change the lock.
    latency = benchmark(lock, tail, runtime=RUNTIME, samples=len(tail.rows))
    diagnostic = None
    if not lock.diagnostic.reason and lock.diagnostic != lock.scale:
        diagnostic = benchmark(replace(lock, scale=lock.diagnostic), tail, runtime=RUNTIME)
    return dict(synthetic=True, legacy=legacy, fixture="scheduled-v1", counts=counts, scheduled=len(calendar.days),
                development=lock.report, **report, latency=latency, diagnostic_latency=diagnostic,
                press_latency=press_latency(lock))


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
