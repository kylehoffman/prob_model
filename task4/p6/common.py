from datetime import datetime
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DATA = HERE / "data"
ET = ZoneInfo("America/New_York")
PLAN = "c57cde8eee3f3307f02b2738441286be58df1d286451482aa39c9c6bc4f324b4"
SOURCES = "f586a35f2e1e89bd7a34c9d0b15acfa1895a9a77fd82d92a32fbce9380920578"


def now():
    return datetime.now(ET)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))+"\n").encode()


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        require(path.read_bytes() == raw, "immutable artifact differs: "+path.name)
        return
    with path.open("xb") as out:
        out.write(raw)
    path.chmod(0o400)


def seal(folder, name, obj):
    raw = encode(obj)
    save(folder / (name+".json"), raw)
    save(folder / (name+".sha256"), (digest(raw)+"\n").encode())
    return digest(raw)


def sealed(folder, name):
    raw = (folder / (name+".json")).read_bytes()
    key = (folder / (name+".sha256")).read_text().strip()
    require(digest(raw) == key, "changed "+name)
    return json.loads(raw), key


def pins():
    require(digest((HERE/"PLAN.md").read_bytes()) == PLAN and
            digest((HERE/"SOURCES.sha256").read_bytes()) == SOURCES, "protocol mismatch")
    for manifest in ("SOURCES.sha256", "CODE.sha256"):
        for line in (HERE/manifest).read_text().splitlines():
            sha, path = line.split("  ")
            require(digest((ROOT/path).read_bytes()) == sha, "changed pin: "+path)
    return digest((HERE/"CODE.sha256").read_bytes())
