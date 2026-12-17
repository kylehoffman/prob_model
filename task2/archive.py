"""Short, delayed bar-only overlap. No tape, outcomes or per-observation output."""
import argparse
import csv
import datetime as dt
import json
from collections import Counter, defaultdict
from pathlib import Path

from .inputs import ET, ROOT, History, board, mcal, prior, put_volume, sip_volumes
from .volume import ratio, summary, total

CACHE = ROOT / 'data/cache'


def archive_minutes(day, syms):
    vs = {s: {} for s in syms}
    with (CACHE / f'bars/bars_{day:%Y%m%d}.csv').open() as f:
        for r in csv.DictReader(f):
            stamp = dt.datetime.fromisoformat(r['ts']).astimezone(ET)
            m = stamp.hour*60 + stamp.minute - 570
            if r['symbol'] in vs and stamp.date() == day and 0 <= m < 60 and not stamp.second:
                put_volume(vs[r['symbol']], m, r['volume'])
    return vs


def coverage():
    """Upper bound only. A single necessary minute must exist on all 15 days."""
    available = defaultdict(set)
    for folder in ('bars', 'bars_stage2', 'bars_liqtest'):
        for path in (CACHE / folder).glob('bars_????????.csv'):
            with path.open() as f:
                for r in csv.DictReader(f):
                    if r['ts'][11:16] == '09:34':
                        available[r['symbol']].add(dt.date.fromisoformat(path.stem[-8:]))
    counts = Counter()
    for path in sorted((CACHE / 'bars').glob('bars_????????.csv')):
        day = dt.date.fromisoformat(path.stem[-8:])
        if not dt.date(2026, 7, 23) <= day <= dt.date(2026, 12, 15):
            continue
        try:
            _, atr, _ = board(day)
        except ValueError:
            continue
        for sym in atr:
            counts[len(available[sym].intersection(prior(day)))] += 1
    return counts


def run(history):
    # Earliest intact header with 15 archived priors through the last OR cache date.
    days = mcal.trading_sessions(dt.date(2026, 8, 12), 30, include_half_days=True)
    boards, need = {}, defaultdict(set)
    skipped = {}
    for d in days[15:]:
        if not (CACHE / f'bars/bars_{d:%Y%m%d}.csv').exists():
            skipped[str(d)] = 'no candidate bars'
            continue
        try:
            name, syms, drop = board(d)
        except ValueError:
            skipped[str(d)] = 'no valid board'
            continue
        boards[d] = (name, syms, drop)
        for day in (*prior(d), d):
            need[day].update(syms)
    stored = {}
    with (CACHE/'or_volume.csv').open() as f:
        for row in csv.DictReader(f):
            key = (dt.date.fromisoformat(row['date']), row['symbol'])
            v = int(row['or_volume'])
            stored[key] = v if key not in stored and row['n_bars'] == '5' and v > 0 else None
    remote, current = {}, {}
    for d, symbols in sorted(need.items()):
        data = sip_volumes(history, d, sorted(symbols), '09:35')
        remote.update({(d, s): total(vs) for s, vs in data.items()})
        if d in boards:
            current[d] = {s: data[s] for s in boards[d][1]}
            later = sip_volumes(history, d, list(current[d]), '10:29', '09:35')
            for s, series in later.items():
                current[d][s].update(series)

    groups = defaultdict(list)
    sessions, tickers = {}, Counter()
    for d, (name, symbols, dropped) in boards.items():
        local = archive_minutes(d, symbols)
        counts = Counter(candidates=len(symbols), paired=0)
        exclusions = {}
        for s in symbols:
            x, y = total(local[s]), remote[d, s]
            for j in range(59):  # 10:29 cannot close before cutoff
                a, b = local[s].get(j), current[d][s].get(j)
                if a and b:
                    group = '0930' if not j else '0931-34' if j < 5 else '0935-1028'
                    groups[group].append(b/a - 1)
                    groups[f'minute_{j:02}'].append(b/a - 1)
            if not x or not y:
                exclusions[s] = 'missing_current'
                counts['missing_current'] += 1
                continue
            alt = stored.get((d, s))
            if alt and alt != x:
                groups['local_revision'].append(x/alt - 1)
            a = ratio(x, (stored.get((p, s)) for p in prior(d)))
            b = ratio(y, (remote.get((p, s)) for p in prior(d)))
            if a and b and alt:
                groups['single_cache_OR'].append(b/(a*alt/x) - 1)
                groups['candidate_cache_OR'].append(b/a - 1)
            if x != alt:
                exclusions[s] = 'current_cache_conflict' if alt else 'current_cache_absent'
            elif not a or not b:
                exclusions[s] = 'missing_schwab_prior' if not a else 'missing_sip_prior'
            if s in exclusions:
                counts[exclusions[s]] += 1
                continue
            groups['raw_OR'].append(y/x - 1)
            groups['normalized_OR'].append(b/a - 1)
            counts['paired'] += 1
            tickers[s] += 1
        sessions[name] = dict(counts, dropped=dropped, exclusions=exclusions)
    return dict(skipped=skipped, sessions=sessions, paired_symbol_days=tickers,
                relative={key: dict(absolute=summary(map(abs, vs)), signed=summary(vs),
                                    within_1pct=sum(abs(x) <= 0.01 for x in vs))
                          for key, vs in groups.items()}, requests=history.counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true')
    parser.add_argument('--key-file', type=Path)
    args = parser.parse_args()
    result = {'available_prior_0934': coverage()}
    if args.fetch:
        result.update(run(History(args.key_file)))
    print(json.dumps(result, indent=2, sort_keys=True))
