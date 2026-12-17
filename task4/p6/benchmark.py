"""Benchmark custody and comparison. Never imported by preparation or prediction."""
import base64
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import io
import re

import numpy as np
import pandas as pd
from orb_scanner import mcal, screen
from orb_scanner.config import load_config

from common import DATA, ET, HERE, ROOT, digest, now, require, save, seal, sealed
from estimate import FLOOR, symbol

FIRST = date(2026, 12, 18)
QUOTES = ["quote_last", "quote_prior_close", "quote_volume"]
METRICS = "gap_pct gap_pct_abs rvol adv pm_volume pm_dollar_volume atr atr_pct last_pm_price".split()


def read_pair(parquet, csv):
    u = pd.read_parquet(io.BytesIO(parquet))
    d = pd.read_csv(io.BytesIO(csv), keep_default_na=False, na_values=[""], float_precision="round_trip")
    require(not u.empty and not d.empty and d.feed.eq("schwab").fillna(False).all(),
            "absent or non-Schwab board")
    for frame in (u, d):
        require(frame.symbol.notna().all() and frame.symbol.is_unique and
                frame.market_cap.ge(FLOOR).all() and np.isfinite(frame.market_cap).all(),
                "invalid symbols or caps")
        frame.index = frame.symbol
    require(u.built_at.nunique(dropna=False) == 1 and u.built_at.notna().all(), "mixed built_at")
    require(d.index.isin(u.index).all() and np.allclose(
            d.market_cap, u.loc[d.index, "market_cap"], rtol=1e-12, atol=.01), "scan/cache mismatch")
    require(set(QUOTES).issubset(d.columns) and
            (not d.passes_coarse.any() or set(METRICS).issubset(d.columns)), "incomplete schema")
    for col in ["passes_coarse", "passes_all"]:
        require(d[col].isin([True, False]).all(), "invalid flags")
    require(not (d.passes_all & ~d.passes_coarse).any(), "invalid funnel")
    return date.fromisoformat(u.built_at.iloc[0]), u, d


def stamp(t):
    return datetime.fromtimestamp(t, ET)


def verify(meta, built, day):
    name = meta["scan"]
    require(meta["host"] == "orb-vm" and meta["day"] == day.isoformat()
            and re.fullmatch(rf"scan_{day:%Y%m%d}_[0-2][0-9][0-5][0-9]\.csv", name)
            and name[-8:-4] < "0920" and meta["subject"] == f"VM scan {day} {name}"
            and re.fullmatch("[0-9a-f]{40}", meta["revision"]), "unverified VM board")
    clock = datetime.strptime(name, "scan_%Y%m%d_%H%M.csv").replace(tzinfo=ET)
    written, cached, committed = map(stamp, (meta["scan_time"], meta["cache_time"], meta["committed"]))
    require(cached.date() == built and cached <= written and clock <= written
            and written <= committed+timedelta(seconds=1)
            and clock <= committed < clock+timedelta(minutes=15) and committed <= now(),
            "unverified scan/build chronology")
    pins = {path: sha for sha, path in (line.split("  ") for line in
            (HERE/"SOURCES.sha256").read_text().splitlines()) if path.startswith(("config/", "src/"))}
    require(pins == meta["pins"], "scanner/config drift")


def capture(packet, day, folder=DATA/"benchmark"):
    parquet, csv = [base64.b64decode(packet.pop(k), validate=True) for k in ("parquet", "csv")]
    built, _, _ = read_pair(parquet, csv)
    verify(packet, built, day)
    require(FIRST <= day <= now().date() and mcal.is_session(day), "ineligible session")
    packet.update(built_at=built.isoformat(), universe_sha256=digest(parquet), scan_sha256=digest(csv))
    dest = folder/day.isoformat()
    save(dest/"universe.parquet", parquet)
    save(dest/"scan.csv", csv)
    seal(dest, "custody", packet)
    require(built == day, f"pending: board uses build {built}, no same-day refresh")
    prior = FIRST
    while prior < day:
        if mcal.is_session(prior):
            old, _ = sealed(folder/prior.isoformat(), "custody")
            require(old["built_at"] < FIRST.isoformat(), "earlier target or intervening build")
        prior += timedelta(days=1)
    seal(folder, "target", packet)
    return packet


def load_target(day, folder=DATA/"benchmark"):
    meta, key = sealed(folder, "target")
    require(meta["day"] == day.isoformat(), "different locked target")
    dest = folder/meta["day"]
    parquet, csv = (dest/"universe.parquet").read_bytes(), (dest/"scan.csv").read_bytes()
    require(digest(parquet) == meta["universe_sha256"] and digest(csv) == meta["scan_sha256"],
            "benchmark changed")
    built, u, d = read_pair(parquet, csv)
    require(built == day, "stale")
    verify(meta, built, day)
    return u, d, key


def replay(d):
    quotes = d[QUOTES].reset_index()
    quotes.columns = ["symbol", "last_price", "prior_close", "total_volume"]
    cfg = load_config(ROOT/"config/default.yaml")
    coarse = screen.coarse_screen(quotes, cfg).passes_coarse
    metrics = d.reindex(columns=METRICS).loc[coarse]
    final = screen.fine_screen(metrics, cfg).passes_all.reindex(d.index, fill_value=False)
    return dict(quote_rows=len(d), quote_incomplete=int(quotes.isna().any(axis=1).sum()),
                coarse=int(coarse.sum()), coarse_mismatches=int((coarse != d.passes_coarse).sum()),
                fine_rows=len(metrics), fine_incomplete=int(metrics.isna().any(axis=1).sum()),
                final=int(final.sum()), final_mismatches=int((final != d.passes_all).sum()))


def ratio(a, b):
    return a/b if b else None


def scores(records):
    p = sum(x["state"] == "included" for x in records)
    u = sum(x["universe"] for x in records)
    tp = sum(x["match"] for x in records)
    return dict(predicted=p, universe=u, matches=tp, precision=ratio(tp, p), recall=ratio(tp, u))


def coverage(rows):
    resolved = [r for r in rows if r["state"] != "unknown"]
    eligible = sum(r["eligible"] for r in rows)
    decided = sum(r["eligible"] for r in resolved)
    return dict(rows=len(rows), resolved=len(resolved), fraction=ratio(len(resolved), len(rows)),
                eligible=eligible, decided=decided, eligible_fraction=ratio(decided, eligible),
                states=Counter(r["state"] for r in rows), reasons=Counter(r["reason"] for r in rows))


def groups(rows, key, fn):
    by = defaultdict(list)
    for r in rows:
        by[r[key]].append(r)
    return {k: fn(g) for k, g in by.items()}


def reconcile(rows, u, d):
    pred, actual = defaultdict(list), defaultdict(list)
    for r in rows:
        pred[r["symbol"]].append(r)
    for s in u.index:
        actual[symbol(s)].append(s)
    records = []
    for key in sorted(pred.keys() | actual.keys()):
        candidates = pred[key]
        r = candidates[0] if len(candidates) == 1 else {}
        for position, s in enumerate(actual[key] or [None]):
            observed = s is not None
            b = u.loc[s] if observed else None
            scan = s in d.index
            state = r.get("state", "unknown") if not position else "unknown"
            reason = r.get("reason", "duplicate" if candidates else "roster_absent")
            kind = r.get("kind", "unknown")
            ambiguous = len(actual[key]) > 1 or len(candidates) > 1 or reason in {
                "duplicate", "episode_changed", "instrument_conflict", "class_mismatch",
                "symbol_unverified", "issuer_context", "unresolved_symbol"}
            if observed:
                if r and (bool(b.is_etf) != (kind in ("ETF", "trust")) or r["venue"] != b.exchange):
                    ambiguous = True
                if not r or ambiguous:
                    kind = "unresolved_ETF" if b.is_etf else "unresolved_stock"
            included = state == "included"
            match = observed and included and not ambiguous
            status = ("ambiguous" if ambiguous else "matched" if match else
                      "addition" if included else "roster_absent" if not candidates else state)
            cap = r.get("cap")
            ref = float(b.market_cap) if observed else None
            comparable = ref is not None and cap is not None and not ambiguous and not r.get("lower_bound")
            records.append(dict(symbol=s or key, kind=kind, state=state, reason=reason, status=status,
                universe=observed, match=match, scan=scan, coarse=scan and bool(d.at[s, "passes_coarse"]),
                final=scan and bool(d.at[s, "passes_all"]), cap=cap, benchmark=ref,
                lower_bound=r.get("lower_bound", False), near=any(
                    v is not None and 8e9 <= v <= 12e9 for v in (cap, ref)),
                error=abs(cap/ref-1) if comparable else None,
                flip=comparable and (cap >= FLOOR) != (ref >= FLOOR)))
    return records


def compare(inputs, rows, u, d):
    records = reconcile(rows, u, d)
    errors = [r["error"] for r in records if r["error"] is not None]
    stages = {}
    for stage in ("universe", "scan", "coarse", "final"):
        group = [r for r in records if r[stage]]
        misses = [r for r in group if not r["match"]]
        stages[stage] = dict(total=len(group), lost=len(misses),
                             by_status=Counter(r["status"] for r in misses),
                             by_reason=Counter(r["reason"] for r in misses))
    for record in records:
        record["events"] = inputs["events"].get(symbol(record["symbol"]))
    near = [r for r in records if r["near"]]
    upper = sum(r["state"] == "included" and not r["scan"] for r in records)
    summary = dict(day=inputs["day"], price_day=inputs["price_day"], block=inputs["block"],
        coverage=coverage(rows), by_kind=groups(rows, "kind", coverage),
        disappeared=len(inputs["disappeared"]), new_keys=sum(r["new_listing_key"] for r in rows),
        aliases=sum(r["raw"] != r["symbol"] for r in rows),
        membership=scores(records), membership_by_kind=groups(records, "kind", scores),
        funnel=stages, universe_without_scan=len(u)-len(d), scan_outside_universe=0,
        additions=sum(r["status"] == "addition" for r in records),
        ambiguous_predictions=sum(r["status"] == "ambiguous" and r["state"] == "included"
                                  for r in records),
        events_by_type=Counter(e["type"] for events in inputs["events"].values() for e in events or []),
        missing_morning_inputs=upper, possible_added_candidates=[0, upper],
        scanner_replay=replay(d), independent_morning_replay=None,
        cap_pairs=len(errors), median_p95=np.quantile(errors,[.5,.95]).tolist() if errors else None,
        lower_bounds=sum(r["lower_bound"] for r in records), threshold_flips=sum(r["flip"] for r in records),
        near=len(near), near_by_status=Counter(r["status"] for r in near),
        near_predicted_below=sum(r["cap"] is not None and r["cap"] < FLOOR for r in near),
        event_quarantines=sum(r["reason"] == "event_quarantine" for r in records))
    return summary, records
