"""Run fixed H1 replications. Write only aggregate JSON and failure records."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
import traceback

from prob_model.priority11.model.model import ids
from .analysis import accounting, analyze
from .replay import replay

ROOT = Path(__file__).parent
PLAN = "61b655b7e3350c2e1cbbf3998a8c8e298c2ebdb8f55cc1a41ad7b4504927d7a7"
RUNS = (("null", 41001), ("null", 41002), ("signal", 52001), ("signal", 52002),
        ("harm", 63001), ("harm", 63002))


def execute(process, seed):
    start = perf_counter()
    lock, block, dev, rows, meta, hits, audit = replay(process, seed)
    slices, guard = analyze(lock, block, meta)
    return dict(audit=audit, development=lock.report, evaluation_ids=ids(block),
                excluded=block.exclusions, dev_counts=accounting(dev, meta, hits),
                tail_counts=accounting(rows, meta, hits), slices=slices, guard=guard,
                elapsed=perf_counter()-start)


def worker(job):
    folder, process, seed, suffix = job
    result = dict(manifest=PLAN, process=process, seed=seed)
    name = f"{process}-{seed}{suffix}"
    with (folder / (name+".json")).open("x") as f:
        try:
            result.update(execute(process, seed))
            payload = json.dumps(result, allow_nan=False, separators=(",", ":"))
        except Exception:
            result["failure"] = traceback.format_exc()
            json.dump({k: result[k] for k in ("manifest", "process", "seed", "failure")}, f)
            raise
        f.write(payload+"\n")
    print(name, round(result["elapsed"], 2), "s", flush=True)
    # Return a canonical fingerprint, not process-local defaultdict factories.
    checked = [result[k] for k in ("audit", "dev_counts", "tail_counts", "evaluation_ids")]
    return sha256(json.dumps(checked, sort_keys=True).encode()).hexdigest()


def main(folder):
    start = perf_counter()
    if sha256((ROOT/"MANIFEST.md").read_bytes()).hexdigest() != PLAN:
        raise ValueError("unregistered manifest")
    folder.mkdir(exist_ok=False)
    jobs = [(folder, process, seed, "") for process, seed in RUNS]
    jobs.append((folder, *RUNS[0], "-repeat"))
    with ProcessPoolExecutor(max_workers=4) as pool:
        checks = list(pool.map(worker, jobs))
    if checks[0] != checks[-1]:
        raise AssertionError("repeat counts, label digest or ID mismatch")
    print("First null reproduced. Wall seconds", round(perf_counter()-start, 2))


if __name__ == "__main__":
    import sys
    main(Path(sys.argv[1]))
