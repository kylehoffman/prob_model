"""Scanner inputs and bounded, memory-only public market-data reads."""
import csv
import datetime as dt
import json
import time
from collections import Counter
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request

import pandas as pd
from orb_scanner import mcal
from prob_model.probe_alpaca import ET, ROOT, client, credentials, request_params

S = 10**9
MIN = 60 * S


def opening(day):
    if not mcal.is_session(day):
        raise ValueError("not an exchange session")
    return int(dt.datetime.combine(day, mcal.RTH_START, ET).timestamp()) * S


@lru_cache(None)
def prior(day):
    dates = mcal.trading_sessions(day, 16, include_half_days=True)
    if len(dates) != 16 or dates[-1] != day:
        raise ValueError("not an exchange session")
    return tuple(dates[:-1])


def board(day, root=ROOT):
    """Same early cutoff as the director's archive check, with input validation."""
    paths = sorted((root / 'output').glob(f'scan_{day:%Y%m%d}_????.csv'))
    for path in paths:
        if path.stem[-4:] >= '0920':
            break
        with path.open() as f:
            reader = csv.DictReader(f)
            if not {'passes_all', 'symbol', 'feed', 'atr'} <= set(reader.fieldnames or ()):
                continue
            rows = list(reader)
        if not rows or any(r['feed'] != 'schwab' or r['passes_all'] not in ('True', 'False')
                           for r in rows):
            continue
        counts = Counter(r['symbol'] for r in rows)
        atr, dropped = {}, {}
        for r in rows:
            if r['passes_all'] != 'True':
                continue
            sym = r['symbol']
            try:
                value = Decimal(r['atr'])
                if not value.is_finite() or value <= 0:
                    raise ValueError
                if not sym or counts[sym] != 1:
                    dropped[sym] = 'invalid_or_duplicate_symbol'
                else:
                    atr[sym] = value
            except (InvalidOperation, ValueError, TypeError):
                dropped[sym] = 'invalid_atr'
        return path.name, atr, dropped
    raise ValueError("missing valid pre-open board")


class Truncated(Exception):
    """Never score any prefix of a failed query."""


def pages(get, kind, params):
    seen = set()
    while True:
        data = get(kind, params)
        if kind not in data or 'next_page_token' not in data:
            raise Truncated("invalid envelope")
        yield data[kind] or {}
        token = data['next_page_token']
        if not token:
            return
        if token in seen:
            raise Truncated("pagination loop")
        seen.add(token)
        params = dict(params, page_token=token)


class History:
    def __init__(self, key_file=None):
        self.headers = credentials(key_file)
        self.opener = client()
        self.counts = Counter()

    def get(self, kind, params):
        url = 'https://data.alpaca.markets/v2/stocks/' + kind + '?' + urlencode(params)
        for attempt in range(4):
            time.sleep(0.4 * 2**attempt)
            try:
                with self.opener.open(Request(url, headers=self.headers), timeout=45) as resp:
                    self.counts[kind + '_pages'] += 1
                    return json.load(resp, parse_float=Decimal)
            except HTTPError as exc:
                if exc.code not in (429, 500, 502, 503, 504):
                    raise Truncated(f"HTTP {exc.code}") from None
            except (OSError, ValueError):
                pass
        raise Truncated("request failed")

    def rows(self, day, symbols, kind, start='09:30', end='10:30'):
        names = {s.replace('/', '.'): s for s in symbols}
        if len(names) != len(symbols) or not names:
            raise ValueError("ambiguous or empty symbols")
        params = request_params(day.isoformat(), ','.join(sorted(names)), kind, start, end)
        # Inclusive upper bound. Preserve all nine fractional digits.
        right = pd.Timestamp(day.isoformat() + ' ' + end, tz=ET)
        left = pd.Timestamp(day.isoformat() + ' ' + start, tz=ET)
        params['end'] = (right - pd.Timedelta(1, 'ns')).isoformat()
        if time.time_ns() < right.value + 15 * MIN:
            raise ValueError("SIP delay not elapsed")
        last = {}
        for block in pages(self.get, kind, params):
            for name, records in block.items():
                if name not in names:
                    raise Truncated("unexpected symbol")
                stamps = pd.to_datetime([r['t'] for r in records], utc=True, format='ISO8601')
                for stamp, r in zip(stamps, records):
                    ns = stamp.value
                    if not left.value <= ns < right.value or ns < last.get(name, 0):
                        raise Truncated("time order or window error")
                    last[name] = ns
                    self.counts[kind + '_rows'] += 1
                    yield names[name], ns, r


def put_volume(series, minute, volume):
    """Only an explicit zero can represent a quiet minute."""
    v = Decimal(str(volume))
    series[minute] = int(v) if minute not in series and v >= 0 and v == int(v) else None


def sip_volumes(history, day, symbols, end='10:30', left='09:30'):
    start = opening(day)
    result = {sym: {} for sym in symbols}
    for sym, ns, row in history.rows(day, symbols, 'bars', start=left, end=end):
        if (ns - start) % MIN:
            raise Truncated("misaligned bar")
        put_volume(result[sym], (ns - start) // MIN, row['v'])
    return result
