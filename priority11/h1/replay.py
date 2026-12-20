"""Stream by session, withhold tail rows until the P11 lock exists."""
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
import json

import numpy as np
import pandas_market_calendars as pmc

from prob_model.task2.inputs import prior, S
from prob_model.priority11.labels import label_batch
from prob_model.priority11.model.data import Calendar, join
from prob_model.priority11.model.pipeline import develop, size_temperature
from prob_model.priority11.model.settings import PREFIX, SLOTS, MIN_TEMP, FOLDS, FINAL, header
from .morning import (Policy, acquire, observe, receipts,
                      source, stream, tape_for, volumes)

NAMES = tuple(f"generated-{i:02d}" for i in range(12))


def dates():
    schedule = pmc.get_calendar("NYSE").schedule("2031-01-01", "2036-12-31")
    for day, close in zip(schedule.index, schedule.market_close, strict=True):
        yield day.date(), close.tz_convert("America/New_York").hour < 16


class Audit:
    def __init__(self):
        self.counts = Counter()
        self.breaks = Counter()
        self.wait = defaultdict(list)
        self.labels = sha256()

    def record(self, tape, history, requests, diagnostics):
        c = self.counts
        c["paths"] += 1
        c["silent_suffix"] += int(len(tape.prints) < 120)
        self.breaks[history.count] += 1
        c["flips"] += history.flips
        c["inside_returns"] += len(history.returns)
        if history.starts:
            c["no_inside_after_first"] += int(not history.returns)
            self.wait["to_first"].append((history.starts[0]-tape.start)//S-300)
        if history.returns:
            self.wait["to_inside"].append((history.returns[0]-history.starts[0])//S)
        if len(history.starts) > 1:
            self.wait["to_second"].append((history.starts[1]-history.starts[0])//S)
        for req in requests:
            diag = diagnostics[req["request_id"]]
            at = req["t_ns"]-diag.age_ms*10**6
            if tape.truth[at] != (req["side"], diag.number):
                raise AssertionError("unobservable excursion")
            self.wait["key_from_break"].append((req["t_ns"]-history.starts[diag.number-1])/S)

    def summary(self):
        return dict(counts=self.counts, excursions=self.breaks, labels_sha256=self.labels.hexdigest(),
                    seconds={k: [len(v), *np.percentile(v, [10, 50, 90]).tolist()]
                             for k, v in self.wait.items()})


def session(process, seed, day, past, audit, names=NAMES):
    requests, paths, diagnostics, baselines = [], {}, {}, {}
    for security in names:
        tape, history = tape_for(process, seed, day, past, security)
        pins = source(process, seed, str(day), security)
        feed = receipts(tape, stream(seed, day, security, "latency"))
        policy = Policy.draw(process, stream(seed, day, security, "decision"))
        batch, meta, path = observe(tape.start, tape.atr, history, feed, pins, policy, audit.counts)
        audit.record(tape, path, batch, meta)
        if batch:
            paths[security, str(day)] = acquire(pins, tape, stream(seed, day, security, "acquisition"))
            requests.extend(batch)
            diagnostics.update(meta)
            baselines.update(dict.fromkeys(meta, history.evidence))
    if not requests:
        return (), {}, {}
    audit.counts["retries"] += 1
    labels = label_batch([*requests, requests[0].copy()], paths)
    audit.labels.update(json.dumps(labels, sort_keys=True).encode())
    hits = {item["request_id"]: item["hit_ns"] for item in labels}
    available = {req["request_id"]: req["cutoff_ns"]+S for req in requests}
    rows = join(header(), requests, reversed(labels), available_ns=available,
                baselines=baselines)
    if len(rows) != len(requests) or hits.keys() != diagnostics.keys():
        raise AssertionError("unmatched IDs")
    return rows, diagnostics, hits


def replay(process, seed):
    days, past, meta, hits = [], {}, {}, {}
    extra, omitted = 0, []
    development, evaluation = Audit(), Audit()
    schedule = dates()
    gaps = {s.stop for fold in FOLDS for s in (fold["fit"], fold["temp"])}
    gaps.add(FINAL["temp"].start-1)
    last = FINAL["evaluate"].start-1

    def append_dates(stop):
        while len(days) < stop:
            day, early = next(schedule)
            if early and len(days) in gaps | {last+extra}:
                omitted.append(str(day))
            else:
                days.append(str(day))

    def simulate(span, audit):
        nonlocal past
        rows = []
        for index in span:
            day = date.fromisoformat(days[index])
            needed = (*prior(day), day)
            past = {d: past[d] if d in past else {s: volumes(process, seed, d, s) for s in NAMES}
                    for d in needed}
            batch, info, times = session(process, seed, day, past, audit)
            rows.extend(batch)
            meta.update(info)
            hits.update(times)
        return rows

    append_dates(PREFIX)
    dev_rows = simulate(range(PREFIX), development)
    ct, _, _ = size_temperature(Calendar(days, dev_rows).block(range(PREFIX)))
    extra = ct-MIN_TEMP
    append_dates(SLOTS+extra)
    dev_rows.extend(simulate(range(PREFIX, last+extra+1), development))
    lock = develop(Calendar(days, dev_rows), grid=True)
    rows = simulate(lock.tail, evaluation)
    block = Calendar(days, rows).block(lock.tail)
    if block.days != lock.tail_days or len(block.days) != 480:
        raise AssertionError("tail changed after lock")
    summary = dict(development=development.summary(), tail=evaluation.summary(),
                   schedule=[days[0], block.days[0], days[-1]], extra_embargo=omitted,
                   dates_sha256=sha256(json.dumps(days).encode()).hexdigest())
    return lock, block, dev_rows, rows, meta, hits, summary
