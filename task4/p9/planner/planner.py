"""Frozen synthetic board -> logical first-hour requests. No acquisition interface."""
import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

from orb_scanner import mcal

ET = ZoneInfo("America/New_York")
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
QUOTE_SEED = "p9-frozen-quotes-v1"
KINDS = ("trades", "minute", "quotes")


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def check_labels(*labels):
    if any(not isinstance(s, str) or not s or s != s.strip() for s in labels):
        raise ValueError("missing or malformed label")


@dataclass(frozen=True, order=True)
class Policy:
    feed: str
    adjustment: str
    version: str

    def __post_init__(self):
        check_labels(self.feed, self.adjustment, self.version)


@dataclass(frozen=True)
class Identity:
    security: str
    listing: str
    symbol: str
    aliases: dict[str, str]
    version: str
    basis: str
    valid_from: date
    valid_to: date | None

    def __post_init__(self):
        check_labels(self.security, self.listing, self.symbol, self.version, self.basis)
        if not isinstance(self.aliases, dict):
            raise ValueError("expected feed aliases")
        check_labels(*self.aliases, *self.aliases.values())
        if self.valid_to is not None and self.valid_to <= self.valid_from:
            raise ValueError("empty validity interval")


@dataclass(frozen=True)
class Candidate:
    row: int
    symbol: str
    atr: Decimal
    atr_basis: str | None


@dataclass
class Board:
    name: str | None = None
    sha256: str | None = None
    rows: int = 0
    passes: int = 0
    candidates: list[Candidate] = field(default_factory=list)
    quotes: set[int] = field(default_factory=set)
    issues: list[tuple[str, int | None, str]] = field(default_factory=list)
    prior: tuple[date, ...] = ()


def scan_time(name, day):
    match = re.fullmatch(rf"scan_{day:%Y%m%d}_([0-9]{{2}})([0-9]{{2}})\.csv", name)
    if match:
        hour, minute = map(int, match.groups())
        if hour < 24 and minute < 60:
            return time(hour, minute)
    return None


def parse_scan(raw):
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
        header = reader.fieldnames or []
        required = {"passes_all", "symbol", "feed", "atr"}
        if not required <= set(header) or len(set(header)) != len(header):
            return None
        rows = list(reader)
    except (UnicodeError, csv.Error):
        return None
    if not rows or any(r["feed"] != "schwab" or r["passes_all"] not in ("True", "False")
                       for r in rows):
        return None
    return rows


def select_board(day, scans):
    board = Board()
    for name in sorted(scans):
        stamp = scan_time(name, day)
        if stamp is None or stamp >= time(9, 20):
            continue
        rows = parse_scan(scans[name])
        if rows is None:
            board.issues.append((name, None, "invalid_board"))
            continue

        board.name = name
        board.sha256 = hashlib.sha256(scans[name]).hexdigest()
        board.rows = len(rows)
        counts = Counter(r["symbol"] for r in rows)  # includes non-passes
        for i, row in enumerate(rows, 1):
            if row["passes_all"] != "True":
                continue
            board.passes += 1
            symbol = row["symbol"]
            try:
                atr = Decimal(row["atr"])
                if not atr.is_finite() or atr <= 0:
                    raise ValueError
            except (InvalidOperation, ValueError, TypeError):
                board.issues.append((name, i, "invalid_atr"))
                continue
            if not symbol or not symbol.strip():
                board.issues.append((name, i, "missing_symbol"))
            elif counts[symbol] != 1:
                board.issues.append((name, i, "duplicate_symbol"))
            else:
                basis = (row["atr_basis"] or "") if "atr_basis" in row else None
                board.candidates.append(Candidate(i, symbol, atr, basis))

        def priority(c):
            return digest([QUOTE_SEED, day.isoformat(), c.symbol]), c.symbol

        ranked = sorted(board.candidates, key=priority)
        board.quotes = {c.row for c in ranked[:(len(ranked) + 4) // 5]}
        return board  # never shop for better support
    board.issues.append(("", None, "missing_board"))
    return board


class Directory:
    """One session's forward and inverse lookups. Overlaps never break by row order."""

    def __init__(self, day, identities):
        self.symbols = defaultdict(list)
        self.securities = defaultdict(list)
        self.listings = Counter()
        self.aliases = Counter()
        for r in identities:
            if r.valid_from <= day and (r.valid_to is None or day < r.valid_to):
                self.symbols[r.symbol].append(r)
                self.securities[r.security].append(r)
                self.listings[r.listing] += 1
                self.aliases.update(r.aliases.items())

    def resolve(self, candidate, policy, target=None):
        if target is None:
            matches = self.symbols.get(candidate.symbol)
        else:
            matches = self.securities.get(target.security)
            if not matches and (target.symbol in self.symbols or self.listings[target.listing]
                                or self.aliases[policy.feed, target.aliases[policy.feed]]):
                return None, "identity_reuse"
        if not matches:
            return None, "missing_identity"
        r = matches[0]
        if (len(matches) != 1 or len(self.securities[r.security]) != 1
                or len(self.symbols[r.symbol]) != 1 or self.listings[r.listing] != 1):
            return None, "ambiguous_identity"
        if target and r.listing != target.listing:
            return None, "listing_change"
        alias = r.aliases.get(policy.feed)
        if alias is None:
            return None, "missing_alias"
        if self.aliases[policy.feed, alias] != 1:
            return None, "ambiguous_alias"
        if (r.basis != policy.adjustment
                or candidate.atr_basis is not None and candidate.atr_basis != r.basis):
            return None, "price_basis_conflict"
        return r, None


def bounds(day):
    def utc_ns(clock):
        instant = datetime.combine(day, clock, ET).astimezone(UTC)
        return ((instant - EPOCH) // timedelta(seconds=1)) * 10**9

    return utc_ns(mcal.RTH_START), utc_ns(time(10, 30))


@dataclass(frozen=True)
class Window:
    policy: Policy
    kind: str
    session: str
    start_ns: int
    end_ns: int
    security: str
    listing: str
    symbol: str
    alias: str
    mapping_version: str
    schema: str = "synthetic-first-hour-v1"

    @property
    def key(self):
        return digest(asdict(self))


@dataclass
class Support:
    excluded: str | None = None
    gaps: dict[date, str] = field(default_factory=dict)
    history: list[Window] = field(default_factory=list)

    def baseline(self, minute: int | None = None):
        """Prior input selectors, oldest first. None as the argument selects OR totals."""
        if minute is not None and not 0 <= minute < 60:
            raise ValueError("minute outside first hour")
        if self.excluded or self.gaps or len(self.history) != 15:
            return None
        slots = tuple(range(5)) if minute is None else (minute,)
        return tuple((window, slots) for window in self.history)


# Board date + original 1-based CSV record + policy identifies a consumer in a plan.
Consumer = tuple[date, int, Policy]


@dataclass
class Plan:
    boards: dict[date, Board] = field(default_factory=dict)
    support: dict[Consumer, Support] = field(default_factory=dict)
    windows: dict[Window, list[Consumer]] = field(default_factory=dict)

    def add(self, consumer, session, identity, kind) -> Window:
        policy = consumer[2]
        window = Window(policy, kind, session.isoformat(), *bounds(session),
                        identity.security, identity.listing, identity.symbol,
                        identity.aliases[policy.feed], identity.version)
        self.windows.setdefault(window, []).append(consumer)
        return window

    def summary(self):
        counts = {}
        for kind in KINDS:
            uses = [len(v) for w, v in self.windows.items() if w.kind == kind]
            counts[kind] = dict(requested=sum(uses), distinct=len(uses),
                                reused=sum(uses) - len(uses), shared=sum(n > 1 for n in uses))
        boards = self.boards.values()
        exclusions = Counter(s.excluded for s in self.support.values() if s.excluded)
        gaps = Counter(reason for s in self.support.values() for reason in s.gaps.values())
        return dict(
            boards=sum(bool(b.name) for b in boards), requested_dates=len(self.boards),
            rows=sum(b.rows for b in boards), passes=sum(b.passes for b in boards),
            candidates=sum(len(b.candidates) for b in boards),
            sampled=sum(len(b.quotes) for b in boards),
            board_issues=Counter(reason for b in boards for _, _, reason in b.issues),
            earliest_warmup=min((b.prior[0].isoformat() for b in boards if b.prior), default=None),
            current_exclusions=exclusions, prior_gaps=gaps,
            current_supported=len(self.support) - exclusions.total(),
            baseline_complete=sum(not s.excluded and not s.gaps for s in self.support.values()),
            baseline_incomplete=sum(bool(s.gaps) for s in self.support.values()),
            planned_windows=counts, provider_pages=0,
        )


def plan(days, scans: dict[str, bytes], identities, policies) -> Plan:
    """Pure union over supplied synthetic bytes, dated identities and feed policies."""
    days = sorted(set(days))
    policies = sorted(set(policies))
    identities = tuple(identities)
    if not days or not policies:
        raise ValueError("explicit dates and policies required")
    result = Plan()
    directories = {}

    for day in days:
        sessions = mcal.trading_sessions(day, 16, include_half_days=True)
        if not sessions or sessions[-1] != day or len(sessions) != 16:
            result.boards[day] = Board(issues=[("", None, "not_session")])
            continue
        board = result.boards[day] = select_board(day, scans)
        if not board.candidates:
            continue
        board.prior = tuple(sessions[:-1])
        for session in sessions:
            if session not in directories:
                directories[session] = Directory(session, identities)

        for c in board.candidates:
            for policy in policies:
                consumer = (day, c.row, policy)
                target, reason = directories[day].resolve(c, policy)
                support = result.support[consumer] = Support(reason)
                if reason:
                    continue
                result.add(consumer, day, target, "trades")
                result.add(consumer, day, target, "minute")
                if c.row in board.quotes:
                    result.add(consumer, day, target, "quotes")
                for prior in board.prior:
                    identity, reason = directories[prior].resolve(c, policy, target)
                    if reason:
                        support.gaps[prior] = reason
                    else:
                        support.history.append(result.add(consumer, prior, identity, "minute"))
    return result


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("ambiguous map field")
    return fields


def load_map(path):
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if data.get("synthetic") is not True:
        raise ValueError("synthetic map required")
    rows = []
    for record in data["identities"]:
        record["valid_from"] = date.fromisoformat(record["valid_from"])
        if record["valid_to"] is not None:
            record["valid_to"] = date.fromisoformat(record["valid_to"])
        rows.append(Identity(**record))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", action="append", required=True, type=date.fromisoformat)
    parser.add_argument("--synthetic-boards", type=Path, required=True)
    parser.add_argument("--identity-map", type=Path, required=True)
    parser.add_argument("--policy", action="append", nargs=3, required=True,
                        metavar=("FEED", "ADJUSTMENT", "VERSION"))
    args = parser.parse_args(argv)
    try:
        identities = load_map(args.identity_map)
        policies = [Policy(*p) for p in args.policy]
        if not args.synthetic_boards.is_dir():
            raise ValueError
        scans = {}
        for day in set(args.date):
            for path in args.synthetic_boards.glob(f"scan_{day:%Y%m%d}_????.csv"):
                stamp = scan_time(path.name, day)
                if stamp is not None and stamp < time(9, 20):
                    if path.is_symlink() or not path.is_file():
                        raise ValueError
                    scans[path.name] = path.read_bytes()
        result = plan(args.date, scans, identities, policies)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        parser.error("invalid synthetic inputs or date outside calendar range")
    print(json.dumps(result.summary(), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
