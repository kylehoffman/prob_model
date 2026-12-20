"""One SPY observation on Dec 18 only. No arguments runs local preflight."""
import asyncio
import datetime as dt
import json
import math
import ssl
import sys
import time
from collections import Counter

import certifi
import httpx
from websockets.exceptions import ConnectionClosed

from . import grants, pilot, shutdown
from .adapters import MS, Schwab
from .inputs import ET, MIN, S, mcal

DAY = dt.date(2026, 12, 18)
STARTUP, CAPTURE, CLEANUP = 45, 60, shutdown.BUDGET
LEVEL, CHART = pilot.SERVICES
OHLC = ('OPEN_PRICE', 'HIGH_PRICE', 'LOW_PRICE', 'CLOSE_PRICE')


def schedule():
    sessions = mcal._nyse().schedule(start_date=DAY, end_date=DAY)
    if len(sessions) != 1:
        raise ValueError
    return sessions.market_open.iloc[0].value, sessions.market_close.iloc[0].value


def eastern(ns):
    return dt.datetime.fromtimestamp(ns / S, ET).isoformat(timespec='milliseconds')


class Access(pilot.StreamAccess):
    """Keep the SDK's single preferences GET cancellable under the startup deadline."""
    async def get_user_preferences(self):
        t0 = time.time_ns()
        try:
            async with httpx.AsyncClient(timeout=15, trust_env=False, follow_redirects=False) as c:
                response = await c.get(grants.PREFERENCES, headers={
                    'Authorization': 'Bearer ' + self.token_metadata.token['access_token']})
        except (httpx.RequestError, OSError):
            raise pilot.PreferencesFailure() from None
        return self._validate_preferences(response, t0)


def positive(x):
    return type(x) is int and x > 0 or type(x) is float and x > 0 and math.isfinite(x)


def whole(x):
    return type(x) is int and x >= 0 or type(x) is float and x >= 0 and x.is_integer()


class Observations:
    """Keep numeric delta state only. Never retain the SDK row or an event history."""
    def __init__(self, start):
        self.adapter = Schwab(start)
        self.latest = {}
        self.level = Counter(rows=0, snapshots=0, quote_only=0, fresh_trades=0,
                             volume_changes=0, missing_fields=0, stale=0, regressions=0)
        self.chart = Counter(rows=0, usable_rows=0, missing_fields=0, stale=0, regressions=0)
        self.deadline = 0

    def handle(self, msg):
        counts = self.level if msg['service'] == LEVEL else self.chart
        for row in msg['content']:
            if asyncio.get_running_loop().time() >= self.deadline:
                return
            wall, mono = time.time_ns(), time.monotonic_ns()
            if (row.get('key') or row.get('SYMBOL')) != 'SPY':
                counts['unmapped'] += 1
                continue
            counts['rows'] += 1
            if counts is self.level:
                self.on_level(row, wall, mono)
            else:
                self.on_chart(row, wall, mono)
            self.adapter.events.clear()

    def timestamp(self, value, kind, wall, age, counts):
        if not whole(value):
            counts['invalid_time'] += 1
            return False
        ns = int(value) * MS
        prev = self.latest.get(kind)
        if ns > wall:
            counts['future'] += 1
            return False
        if prev is not None and ns < prev:
            counts['regressions'] += 1
        if ns < self.adapter.start or wall - ns > age:
            counts['stale'] += 1
            if kind == 'trade':
                counts['stale_trades'] += 1
            return False
        if prev is not None and ns <= prev:
            if ns == prev:
                counts['repeats'] += 1
            return False
        self.latest[kind] = ns
        return True

    def on_level(self, row, wall, mono):
        counts = self.level
        snapshot = counts['rows'] == 1
        counts['snapshots'] += int(snapshot)
        delta = {}
        if 'TOTAL_VOLUME' in row:
            v = row['TOTAL_VOLUME']
            old = self.adapter.fields.get('TOTAL_VOLUME')
            if whole(v):
                delta['TOTAL_VOLUME'] = v
                if old is not None and old != v:
                    counts['volume_changes'] += 1
                    if v < old:
                        counts['volume_decreases'] += 1
            else:
                counts['invalid_volume'] += 1
        elif snapshot:
            counts['missing_fields'] += 1

        # The SDK delivers deltas. A timestamp alone may reuse a known price,
        # but neither a price alone nor a repeated stamp establishes a trade.
        if not snapshot and not any(k in row for k in ('LAST_PRICE', 'TRADE_TIME_MILLIS',
                                                        'LAST_SIZE', 'TOTAL_VOLUME')):
            if any(k in row for k in ('BID_PRICE', 'ASK_PRICE', 'BID_TIME_MILLIS', 'ASK_TIME_MILLIS')):
                counts['quote_only'] += 1
        for kind, field, stamp in (('trade', 'LAST_PRICE', 'TRADE_TIME_MILLIS'),
                                   ('bid', 'BID_PRICE', 'BID_TIME_MILLIS'),
                                   ('ask', 'ASK_PRICE', 'ASK_TIME_MILLIS')):
            if stamp not in row and field not in row and not snapshot:
                continue
            price = row.get(field, self.adapter.fields.get(field))
            counts['missing_fields'] += int(price is None) + int(row.get(stamp) is None)
            if not positive(price):
                if price is not None:
                    counts['invalid_price'] += 1
                self.adapter.fields.pop(field, None)
                continue
            if row.get(stamp) is None:
                if field in row:
                    delta[field] = price
                continue
            if self.timestamp(row[stamp], kind, wall, S if kind == 'trade' else 2*S, counts):
                delta.update({field: price, stamp: row[stamp]})
        self.adapter.update(LEVEL, delta, wall, mono)
        if not snapshot and any(e.kind == 'trade' for e in self.adapter.events):
            counts['fresh_trades'] += 1

    def on_chart(self, row, wall, mono):
        counts = self.chart
        required = (*OHLC, 'VOLUME', 'CHART_TIME_MILLIS')
        missing = sum(row.get(k) is None for k in required)
        if missing:
            counts['missing_fields'] += missing
            return
        op, hi, lo, close = (row[k] for k in OHLC)
        if not (all(positive(row[k]) for k in OHLC) and lo <= op <= hi and lo <= close <= hi):
            counts['invalid_ohlc'] += 1
            return
        if not whole(row['VOLUME']) or not row['VOLUME']:
            counts['invalid_volume'] += 1
            return
        stamp = row['CHART_TIME_MILLIS']
        if not whole(stamp) or (int(stamp)*MS - self.adapter.start) % MIN:
            counts['invalid_time'] += 1
            return
        if self.timestamp(stamp, 'chart', wall, 2*MIN, counts):
            self.adapter.update(CHART, {k: row[k] for k in required}, wall, mono)
            if any(e.kind == 'bar' for e in self.adapter.events):
                counts['usable_rows'] += 1  # No claim of finality.


async def observe(api, start, report):
    loop = asyncio.get_running_loop()
    data = Observations(start)
    completed = report['startup_completed']
    report.update(level_one=data.level, chart=data.chart, disconnects=0)
    stage = 'login'
    client = None
    subscribed = None
    began = loop.time()
    try:
        async with asyncio.timeout(STARTUP):
            tls = ssl.create_default_context(cafile=certifi.where())
            client = pilot.ObserverStream(api, ssl_context=tls)
            client.add_level_one_equity_handler(data.handle)
            client.add_chart_equity_handler(data.handle)
            await client.login()
            completed.append('socket_login')
            stage = 'level_one_subscription'
            await client.level_one_equity_subs(['SPY'], fields=pilot.level_one_fields())
            completed.append(stage)
            stage = 'chart_subscription'
            await client.chart_equity_subs(['SPY'])
            completed.append(stage)
        subscribed = loop.time()
        data.deadline = subscribed + CAPTURE
        report.update(subscribed_et=eastern(time.time_ns()), startup_s=round(subscribed-began, 3))
        stage = 'capture'
        limit = asyncio.timeout_at(data.deadline)
        try:
            async with limit:
                while loop.time() < data.deadline:
                    await client.handle_message()
        except TimeoutError:
            if not limit.expired():
                raise
        report['status'] = 'finished'
    except (Exception, asyncio.CancelledError) as exc:
        if isinstance(exc, (ConnectionClosed, ConnectionError)):
            report['disconnects'] += 1
        if subscribed is None:
            report.update(pilot._startup_failure(exc, stage, client))
        else:
            report['status'] = 'interrupted'
    finally:
        stop = loop.time()
        if api.metadata_valid:
            completed.insert(0, 'streamer_metadata')
        if subscribed is None:
            report['startup_s'] = round(stop-began, 3)
        else:
            report['capture_s'] = round(stop-subscribed, 3)
        report.update(await shutdown.cleanup(client, CLEANUP))
        report.update(elapsed_s=round(loop.time()-began, 3), ended_et=eastern(time.time_ns()))


@grants.quiet_logs()
def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    report = dict(status='preflight_failed', startup_completed=[], http_status=None,
                  **shutdown.no_socket())
    try:
        if args and sorted(args) != ['--exclusive-stream', '--live-check']:
            report['status'] = 'flags_required'
        else:
            start, close = schedule()
            report.update(open_et=eastern(start), close_et=eastern(close),
                          checked_et=eastern(time.time_ns()))
            access = grants.observer(min_remaining=180)
            now = time.time_ns()
            if not start <= now <= close-3*MIN:
                report['status'] = 'outside_window'
            elif not args:
                report['status'] = 'local_ready'
            else:
                asyncio.run(observe(Access(access), start, report))
    except grants.StaleGrant:
        report['status'] = 'observer_stale'
    except grants.GrantError:
        report['status'] = 'observer_unavailable'
    except (Exception, KeyboardInterrupt):
        report['status'] = 'interrupted'
    print(json.dumps(report))
    return 0 if (report['status'] == 'local_ready' or
                 report['status'] == 'finished' and report['cleanup'] == 'closed') else 1


if __name__ == '__main__':
    sys.exit(main())
