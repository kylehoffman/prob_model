"""Run over an existing read-only SSH connection. Stdout is private snapshot data."""
import base64
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import socket
import subprocess
from zoneinfo import ZoneInfo


def git(*args):
    return subprocess.check_output(["git", *args])


def encode(raw):
    return base64.b64encode(raw).decode()


def export(day):
    home = Path("data/cache/universe_schwab_c76989a6.parquet")
    et = ZoneInfo("America/New_York")
    if (socket.gethostname().split(".")[0] != "orb-vm" or
            day < "2026-12-18" or day > datetime.now(et).date().isoformat()):
        raise SystemExit("Wrong host or date")
    stem = "scan_"+day.replace("-", "")+"_"
    paths = sorted(p for p in Path("output").glob(stem+"*.csv")
                   if re.fullmatch(stem+r"[0-2]\d[0-5]\d\.csv", p.name)
                   and p.stem[-4:] < "0920")
    if not paths:
        raise SystemExit("No morning board yet")
    board = paths[0]
    revision = git("log", "-1", "--format=%H", "--", str(board)).decode().strip()
    if not revision:
        raise SystemExit("Morning commit unavailable")
    raw = board.read_bytes()
    if raw != git("show", revision+":"+str(board)):
        raise SystemExit("Uncommitted board")
    files = ["config/default.yaml"] + ["src/orb_scanner/"+f+".py" for f in
            ("config", "universe", "mcal", "screen", "pipeline", "report", "providers/schwab")]
    pins = {}
    for path in files:
        content = git("show", revision+":"+path)
        if Path(path).read_bytes() != content:
            raise SystemExit("Scanner version drift")
        pins[path] = hashlib.sha256(content).hexdigest()
    before = home.stat()
    cache = home.read_bytes()
    if before.st_mtime_ns != home.stat().st_mtime_ns:
        raise SystemExit("Universe rotated during copy")
    return dict(host="orb-vm", day=day, scan=board.name, revision=revision, pins=pins,
                subject=git("show", "-s", "--format=%s", revision).decode().strip(),
                committed=int(git("show", "-s", "--format=%ct", revision)),
                scan_time=board.stat().st_mtime, cache_time=before.st_mtime,
                parquet=encode(cache), csv=encode(raw))


if __name__ == "__main__":
    import sys
    print(json.dumps(export(sys.argv[1])))
