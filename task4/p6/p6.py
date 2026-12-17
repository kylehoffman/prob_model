"""Prospective full-universe pilot. Run from the orbScanner root with .venv/bin/python -B."""
import argparse
from datetime import date
import json
import os
import subprocess
import sys
import time

from orb_scanner import mcal

from common import DATA, HERE, PLAN, digest, now, pins, require, seal, sealed
from estimate import predict

FIRST = date(2026, 12, 18)


def vm_packet(day):
    """Use only existing SSH identity and pinned host key. Never provision or rotate keys."""
    host = subprocess.run(["gcloud", "compute", "instances", "describe", "orb-vm",
                           "--zone=us-east1-b", "--format=json(id,networkInterfaces)", "--quiet"],
                          check=True, capture_output=True, timeout=45)
    instance = json.loads(host.stdout)
    ip = instance["networkInterfaces"][0]["accessConfigs"][0]["natIP"]
    cmd = ["ssh", "-F", "/dev/null", "-i", os.path.expanduser("~/.ssh/google_compute_engine"),
           "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=yes",
           "-o", "UpdateHostKeys=no", "-o", "UserKnownHostsFile=~/.ssh/google_compute_known_hosts",
           "-o", "HostKeyAlias=compute."+str(instance["id"]), "-o", "ConnectTimeout=15",
           "kylegigharbor@"+ip, f"cd ~/orbScanner && python3 - {day}"]
    result = subprocess.run(cmd, input=(HERE/"export_vm.py").read_bytes(), capture_output=True, timeout=60)
    require(result.returncode == 0, "VM read failed. Check existing SSH access and committed board availability.")
    return json.loads(result.stdout)


def run(args):
    code = pins()
    day, step = args.day, args.step
    require(FIRST <= day <= now().date() and mcal.is_session(day),
            "pending: need a genuine refresh on or after 2026-12-18 ET, no future dates")
    if step == "capture":
        from benchmark import capture
        require(now().date() > day or (now().hour, now().minute) >= (9, 20),
                "pending: capture after 09:20 ET")
        packet = vm_packet(day) if args.vm else json.load(sys.stdin)
        meta = capture(packet, day)
        print("Verified and sealed", meta["built_at"], meta["scan"], meta["universe_sha256"],
              meta["scan_sha256"])
        return

    work = DATA/"reference"/day.isoformat()
    folder = work/("primary" if not args.block else f"extension-{args.block:04d}")
    if step == "prepare":
        from reference import Cache, prepare
        if args.block:
            # Extensions have separate ledgers and must follow the frozen primary and prior blocks.
            previous = "primary" if args.block == 1 else f"extension-{args.block-1:04d}"
            sealed(work/previous, "predictions")
        cache = Cache(work/"cache", args.fetch, args.block)
        try:
            inputs = prepare(cache, day, args.block)
        finally:
            stats = cache.stats()
            cache.record(status="run", **stats)
            print(json.dumps(stats))
        sha = seal(folder, "inputs", inputs | dict(code=code, plan=PLAN))
        print("Prepared", len(inputs["rows"]), "listings", sha)
        return

    inputs, sha = sealed(folder, "inputs")
    require(inputs["code"] == code and inputs["plan"] == PLAN and inputs["day"] == str(day)
            and inputs["block"] == args.block, "wrong reference lock")
    for key, info in inputs["references"].items():
        require(digest((work/"cache"/key).read_bytes()) == info["sha256"], "reference changed")
    if step == "predict":
        lock = seal(folder, "predictions", dict(inputs=sha, rows=predict(inputs)))
        print("Locked predictions", lock)
        return

    predictions, lock = sealed(folder, "predictions")
    require(predictions["inputs"] == sha and predictions["rows"] == predict(inputs),
            "predictions do not reproduce independently")
    from benchmark import compare, load_target
    u, d, benchmark = load_target(day)
    summary, records = compare(inputs, predictions["rows"], u, d)
    summary.update(inputs=sha, predictions=lock, benchmark=benchmark, plan=PLAN, code=code)
    results = DATA/"comparison"/str(day)/folder.name
    seal(results, "reconciliation", records)
    seal(results, "threshold", [x for x in records if x["near"] or x["flip"]])
    seal(results, "summary", summary)
    print("Aggregate summary", results/"summary.json")
    print(json.dumps(summary, sort_keys=True, indent=2))


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="step", required=True)
    for name in ("capture", "prepare", "predict", "compare"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--day", type=date.fromisoformat, default=FIRST)
        if name == "capture":
            group = cmd.add_mutually_exclusive_group(required=True)
            group.add_argument("--vm", action="store_true", help="read-only snapshot from orb-vm")
            group.add_argument("--stdin", action="store_true", help="private export_vm.py stream")
        else:
            cmd.add_argument("--block", type=int, default=0, help="0 primary, 1+ separate extensions")
        if name == "prepare":
            cmd.add_argument("--fetch", action="store_true", help="bounded reference GETs after pilot")
    args = p.parse_args()
    start = time.monotonic()
    try:
        require(getattr(args, "block", 0) >= 0, "negative block")
        run(args)
    except (subprocess.SubprocessError, OSError, KeyError, IndexError, json.JSONDecodeError) as exc:
        sys.exit("Stopped: "+type(exc).__name__+". Verify prerequisites and private artifacts.")
    except (ValueError, RuntimeError) as exc:
        sys.exit(str(exc))
    print(f"Elapsed {time.monotonic()-start:.3f}s")


if __name__ == "__main__":
    main()
