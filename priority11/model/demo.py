"""Run both predeclared fictional laws, print only aggregate JSON."""
import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import catboost
import numpy as np

from .maths import probabilities
from .model import Scorer, export
from .pipeline import develop, evaluate
from .settings import header
from .synthetic import generate


def benchmark(lock, block, *, runtime, samples=1000):
    meta = header()
    features = [(r.x._asdict(), r.policy.token) for r in block.rows[:samples]]
    expected = probabilities(lock.base.logits(block)[:len(features)], lock.scale.temperature)
    with TemporaryDirectory() as folder:
        path = Path(folder)
        manifest = export(path, lock.base, lock.scale)
        start = perf_counter_ns()
        scorer = Scorer.load(path, manifest, runtime=runtime)
        cold = perf_counter_ns() - start
        for x, token in features[:20]:
            scorer.score(meta, x, token=token)
        timings, triples = [], []
        for x, token in features:
            start = perf_counter_ns()
            result = scorer.score(meta, x, token=token)
            timings.append(perf_counter_ns() - start)
            triples.append(result["probabilities"])
        np.testing.assert_allclose(triples, expected, rtol=0, atol=1e-12)
        p50, p95 = np.percentile(timings, [50, 95])
        return dict(cold_load_ms=cold/1e6, samples=len(features),
                    p50_ms=p50/1e6, p95_ms=p95/1e6, manifest_sha=manifest)


def run(scenario, grid):
    calendar = generate(scenario)
    lock = develop(calendar, grid=grid)
    final = calendar.block(lock.tail)
    report = evaluate(lock, final)
    rows = [r for day in calendar.by_day.values() for r in day]
    return dict(requests=len(rows), unknown=dict(Counter(r.reason for r in rows if r.y is None)),
                empty=sum(not v for v in calendar.by_day.values()), scheduled=len(calendar.days),
                development=lock.report, **report, latency=benchmark(lock, final, runtime=f'draws-v1/{scenario}'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grid", action="store_true", help="run all four P10 settings")
    args = parser.parse_args()
    cpu = platform.processor()
    if platform.system() == "Darwin":
        cpu = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
    results = dict(python=platform.python_version(), platform=platform.platform(), cpu=cpu,
                   catboost=catboost.__version__, grid=args.grid)
    for scenario in ("expiry", "directional"):
        results[scenario] = run(scenario, args.grid)
    print(json.dumps(results, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
