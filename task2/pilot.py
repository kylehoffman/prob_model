"""Manual one-morning in-memory observer. Default invocation is local preflight only."""
import argparse
import asyncio
import datetime as dt
import json
import logging
import ssl
import time
from collections import Counter
from email.utils import parsedate_to_datetime
from pathlib import Path
from types import SimpleNamespace

import certifi
import httpx
from schwab.streaming import StreamClient

from .adapters import MS, Schwab, sip_stream
from .compare import compare, features
from .core import Engine
from .current import coverage, views
from .inputs import (ET, MIN, S, History, Truncated, board, mcal, opening, prior,
                     put_volume, sip_volumes)
from .volume import Baseline, summary

TOKEN = Path('~/.orb_scanner/schwab_token.json').expanduser()
SERVICES = ('LEVELONE_EQUITIES', 'CHART_EQUITY')


def mornings():
    day = dt.date(2026, 12, 16)
    result = []
    for _ in range(5):
        day = mcal.next_session(day)
        result.append(day)
    return result


def bearer(path=TOKEN):
    try:
        token = json.loads(path.read_text())['token']
        if token.get('expires_at', 0) <= time.time()+60:
            raise SystemExit("Schwab bearer expired or less than 60s remaining. No refresh attempted.")
        if token['access_token']:
            return token['access_token']
    except (OSError, ValueError, TypeError, KeyError):
        pass
    raise SystemExit("No readable Schwab access token.")


class ReadOnly:
    """Only two GET routes. No OAuth refresh, token writer or order interface."""
    def __init__(self, access):
        self.token_metadata = SimpleNamespace(token={'access_token': access})
        self.offset = None

    def get(self, route, params=None):
        auth = 'Bearer ' + self.token_metadata.token['access_token']
        resp = httpx.get('https://api.schwabapi.com'+route, params=params,
                         headers={'Authorization': auth}, timeout=15, follow_redirects=False)
        if resp.status_code != 200:
            raise Truncated(f'Schwab HTTP {resp.status_code}')
        return resp

    def get_user_preferences(self):
        t0 = time.time_ns()
        r = self.get('/trader/v1/userPreference')
        t1 = time.time_ns()
        if 'date' in r.headers:
            # Coarse interval including one second of HTTP date quantization.
            server = int(parsedate_to_datetime(r.headers['date']).timestamp())*S
            self.offset = [(server-t1)/MS, (server+S-t0)/MS]
        return r

    def baseline(self, day, sym):
        days = prior(day)
        time.sleep(0.6)
        data = self.get('/marketdata/v1/pricehistory', dict(
            symbol=sym, frequencyType='minute', frequency=1, periodType='day',
            startDate=opening(days[0])//MS, endDate=(opening(days[-1])+60*MIN)//MS-1,
            needExtendedHoursData='false')).json()
        result = {d: {} for d in days}
        for row in data.get('candles', []):
            stamp = dt.datetime.fromtimestamp(row['datetime']/1000, ET)
            j = stamp.hour*60+stamp.minute-570
            if stamp.date() in result and 0 <= j < 60 and not (stamp.second or stamp.microsecond):
                put_volume(result[stamp.date()], j, row['volume'])
        return Baseline(day, result)


async def capture(api, streams, start, connection, factory=StreamClient):
    client = factory(api, ssl_context=ssl.create_default_context(cafile=certifi.where()))
    anchor = time.time_ns()-time.monotonic_ns()
    skew = 0
    stop = start+60*MIN
    connection.update(preopen_messages=0, preopen_rows=Counter(), max_message_gap_ms=0)

    def mark(reason):
        wall, mono = time.time_ns(), time.monotonic_ns()
        for adapter in streams.values():
            adapter.update(reason, {}, wall, mono)

    def handle(msg):
        nonlocal skew
        wall, mono = time.time_ns(), time.monotonic_ns()
        skew = max(skew, abs(wall-mono-anchor))
        if wall >= stop:
            return
        if wall < start:
            connection['preopen_rows'][msg['service']] += len(msg['content'])
        for r in msg['content']:
            symbol = r.get('key') or r.get('SYMBOL')
            if symbol in streams:
                streams[symbol].update(msg['service'], r, wall, mono)
            else:
                connection['unmapped'] = connection.get('unmapped', 0)+1

    client.add_level_one_equity_handler(handle)
    client.add_chart_equity_handler(handle)
    fields = [f for f in StreamClient.LevelOneEquityFields if f.value in (0,1,2,3,8,9,35,37,38)]
    connection.update(status='starting', services=SERVICES)
    try:
        if time.time_ns() >= start:
            raise ValueError("late subscription")
        async with asyncio.timeout(min(45, (start-time.time_ns())/S)):
            await client.login()
            await client.level_one_equity_subs(list(streams), fields=fields)
            await client.chart_equity_subs(list(streams))
        subscribed = time.time_ns()
        if subscribed >= start:
            raise ValueError("late subscription")
        connection.update(status='subscribed', subscribed_utc_ns=subscribed,
                          preopen_lead_s=(start-subscribed)/S,
                          http_server_minus_local_ms=api.offset)
        last = time.monotonic_ns()
        while time.time_ns() < stop:
            try:
                await asyncio.wait_for(client.handle_message(), min(15, (stop-time.time_ns())/S))
            except TimeoutError:
                if time.time_ns() >= stop:
                    break
                mark('gap')
                connection['silence'] = True
                break
            now = time.monotonic_ns()
            elapsed = now-last
            connection['max_message_gap_ms'] = max(connection['max_message_gap_ms'], elapsed/MS)
            if time.time_ns() < start:
                connection['preopen_messages'] += 1
            if elapsed > 15*S or skew > 100*MS:
                mark('gap')
                connection['timing_gap'] = True
                break
            last = now
        connection['status'] = ('ended' if time.time_ns() >= stop and
                                not connection.get('timing_gap') else 'partial')
    except Exception as exc:
        mark('disconnect')
        status = 'partial' if 'subscribed_utc_ns' in connection else 'startup_failed'
        connection.update(status=status, failure=type(exc).__name__)
    finally:
        connection['max_wall_drift_ms'] = skew/MS
        # Close only the socket opened by this process. No logout on another connection.
        if client._socket is not None:
            await client._socket.close()


def field_sanity(adapter, atr, base):
    """Arrival diagnostics only. A final bar cannot establish live publication time."""
    start = adapter.start
    bars = Engine(start, atr, base)
    chart = Counter()
    lags = {kind: [] for kind in ('trade', 'bid', 'ask')}
    for e in adapter.events:
        if e.received >= start+60*MIN:
            continue
        if e.kind in lags and e.at >= start and e.value is not None:
            lags[e.kind].append((e.received-e.at)/MS)
        if e.kind != 'bar':
            continue
        bars.receive(e)
        if (e.at-start) % MIN:
            chart['off_minute'] += 1
        delta = e.received-e.at
        bucket = ('future_stamp' if delta < 0 else 'under_60s' if delta < MIN
                  else '60_to_120s' if delta < 2*MIN else '120s_or_more')
        chart[bucket] += 1
    lag = {i: (at-start-(i+1)*MIN)/MS for i, at in bars.available.items()}
    return dict(chart_convention='unverified_start_stamp', receipt_minus_chart_stamp=chart,
                first_complete_opening_lag_ms=[lag.get(i) for i in range(5)],
                first_complete_lag_ms=summary(lag.values()), chart_flags=bars.stats,
                or_lock_lag_ms=None if bars.lock_time is None else (bars.lock_time-start-5*MIN)/MS,
                level_one_lag_ms={k: summary(xs) for k, xs in lags.items()},
                future_source_counts={k: sum(x < 0 for x in xs) for k, xs in lags.items()})


def audit(day, streams, atr, live_bases, h, genuine=None):
    """genuine maps symbols to authorized (UTC ns, request ID) pairs if available."""
    start = opening(day)
    symbols = list(streams)
    remote = {}
    for d in prior(day):
        try:
            remote[d] = sip_volumes(h, d, symbols)
        except Truncated:
            remote[d] = {s: {} for s in symbols}
            h.counts['failed_prior_queries'] += 1
    for s, adapter in streams.items():
        stats = Counter()
        keys = list((genuine or {}).get(s, ()))
        ref_base = Baseline(day, {d: vs[s] for d, vs in remote.items()})
        sanity = field_sanity(adapter, atr[s], live_bases[s])
        report = dict(symbol=s, session=str(day), live_counts=adapter.stats, sip_counts=stats,
                      field_sanity=sanity, source_to_handler_ms=sanity['level_one_lag_ms']['trade'])
        try:
            report.update(compare(start, atr[s], adapter.events, sip_stream(h, day, s, start, stats),
                                  (live_bases[s], ref_base), keys, include_current=True))
        except (Truncated, KeyError, ValueError, TypeError) as exc:
            report['reference_failed_or_truncated'] = type(exc).__name__
            engine = Engine(start, atr[s], live_bases[s])
            rows = list(views(engine, adapter.events, keys, include_current=True))
            report['live_only'] = {
                kind: dict(strict=features([a for k, a, _ in rows if k[1] == kind]),
                           current=coverage(b for k, _, b in rows if k[1] == kind))
                for kind in ('grid', 'genuine')}
        yield report


def run(day, key_file):
    if day not in mornings() or time.time_ns() >= opening(day):
        raise SystemExit("Outside pilot dates or already at/after open. No subscription.")
    start = opening(day)
    name, atr, dropped = board(day)
    if not atr:
        raise SystemExit('No eligible symbols on pre-open board.')
    h = History(key_file)
    api = ReadOnly(bearer())
    streams = {s: Schwab(start) for s in atr}
    live_bases, unavailable = {}, []
    for s in atr:
        try:
            if time.time_ns() >= start-45*S:
                raise Truncated("insufficient setup time")
            live_bases[s] = api.baseline(day, s)
        except (Truncated, httpx.HTTPError):
            unavailable.append(s)
            live_bases[s] = Baseline(day, {})
    connection = dict(session=str(day), board=name, dropped=dropped, requested_symbols=len(atr),
                      baseline_read_failed=unavailable)
    asyncio.run(capture(api, streams, start, connection))
    for s, adapter in streams.items():
        if not adapter.stats['trade_observations'] or not adapter.stats['bar']:
            dropped[s] = 'no_RTH_trade_or_chart'
    print(json.dumps(connection), flush=True)
    if 'subscribed_utc_ns' not in connection:
        return
    if not any(a.stats['bar'] for a in streams.values()):
        for s, adapter in streams.items():
            print(json.dumps(dict(session=str(day), symbol=s, live_counts=adapter.stats,
                                  field_sanity=field_sanity(adapter, atr[s], live_bases[s]))),
                  flush=True)
        return
    time.sleep(max(0, (start+75*MIN+S-time.time_ns())/S))
    for report in audit(day, streams, atr, live_bases, h):
        print(json.dumps(report), flush=True)
    print(json.dumps(h.counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--key-file', type=Path)
    parser.add_argument('--observe', action='store_true')
    parser.add_argument('--exclusive-stream', action='store_true',
                        help='Schwab streamer is available exclusively for this pilot')
    args = parser.parse_args()
    if not args.observe:
        today = dt.datetime.now(ET).date()
        print('Candidate mornings ET', *mornings(), flush=True)
        try:
            name, atr, dropped = board(today)
            print(name, 'eligible', len(atr), 'dropped', len(dropped), flush=True)
        except ValueError:
            print(today, 'no valid local pre-open board yet.', flush=True)
        print('Stream exclusivity and permissions require independent confirmation.', flush=True)
        bearer()
        print('Existing bearer present with >60s remaining. No connection attempted.')
        return
    if not args.exclusive_stream:
        raise SystemExit('No subscription without an exclusive stream.')
    logging.disable(logging.CRITICAL)
    try:
        run(dt.datetime.now(ET).date(), args.key_file)
    except Exception as exc:
        raise SystemExit(f'Pilot incomplete ({type(exc).__name__}). No automatic restart.') from None


if __name__ == '__main__':
    main()
