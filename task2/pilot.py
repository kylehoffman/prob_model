"""Manual one-morning in-memory observer. Default invocation is local preflight only."""
import argparse
import asyncio
import datetime as dt
import json
import ssl
import time
from collections import Counter
from email.utils import parsedate_to_datetime
from pathlib import Path
from types import SimpleNamespace

import certifi
import httpx
from schwab.streaming import StreamClient
from websockets.exceptions import InvalidHandshake, InvalidStatus
from websockets.legacy.exceptions import InvalidStatusCode

from . import grants, press, shutdown
from .adapters import MS, Schwab, sip_stream
from .compare import compare, features
from .core import Engine
from .current import coverage, views
from .inputs import (ET, MIN, S, History, Truncated, board, mcal, opening, prior,
                     put_volume, sip_volumes)
from .volume import Baseline, summary

PRICE_HISTORY = 'https://api.schwabapi.com/marketdata/v1/pricehistory'
STREAM_URL = 'wss://streamer-api.schwab.com/ws'
SERVICES = ('LEVELONE_EQUITIES', 'CHART_EQUITY')


def mornings():
    day = dt.date(2026, 12, 16)
    result = []
    for _ in range(5):
        day = mcal.next_session(day)
        result.append(day)
    return result


def bearer(path=None):
    try:
        return grants.validate(json.loads((path or grants.SCANNER).read_text()), 'scanner')
    except grants.GrantError as exc:
        raise SystemExit(str(exc)) from None
    except (OSError, ValueError, RuntimeError):
        raise SystemExit("No readable Schwab access token.") from None


class PreferencesFailure(Truncated):
    """The preferences GET failed before the streaming client got a response."""
    def __init__(self, status=None):
        super().__init__()
        self.status = status


def _get(url, access, params=None):
    return httpx.get(url, params=params, headers={'Authorization': 'Bearer ' + access},
                     timeout=15, follow_redirects=False, trust_env=False)


class StreamAccess:
    """The SDK reads the same access token for ADMIN LOGIN."""
    def __init__(self, access):
        self.token_metadata = SimpleNamespace(token={'access_token': access})
        self.offset = None
        self.metadata_valid = False

    def get_user_preferences(self):
        t0 = time.time_ns()
        try:
            r = _get(grants.PREFERENCES, self.token_metadata.token['access_token'])
        except (httpx.RequestError, OSError):
            raise PreferencesFailure() from None
        return self._validate_preferences(r, t0)

    def _validate_preferences(self, r, t0):
        if r.status_code != 200:
            raise PreferencesFailure(r.status_code)
        t1 = time.time_ns()
        if 'date' in r.headers:
            # Coarse interval including one second of HTTP date quantization.
            server = int(parsedate_to_datetime(r.headers['date']).timestamp())*S
            self.offset = [(server-t1)/MS, (server+S-t0)/MS]
        # Validate before returning to the SDK. Its login decodes the same
        # buffered response and uses streamerInfo[0] to select the destination.
        info = r.json()['streamerInfo'][0]
        fields = ('schwabClientCorrelId', 'schwabClientCustomerId',
                  'schwabClientChannel', 'schwabClientFunctionId')
        if (info['streamerSocketUrl'] != STREAM_URL
                or any(not isinstance(info[k], str) or not info[k].strip() for k in fields)):
            raise ValueError('Invalid streamer metadata.')
        self.metadata_valid = True
        return r


class MarketAccess:
    def __init__(self, access):
        self._access = access

    def baseline(self, day, sym):
        days = prior(day)
        time.sleep(0.6)
        resp = _get(PRICE_HISTORY, self._access, dict(
            symbol=sym, frequencyType='minute', frequency=1, periodType='day',
            startDate=opening(days[0])//MS, endDate=(opening(days[-1])+60*MIN)//MS-1,
            needExtendedHoursData='false'))
        if resp.status_code != 200:
            raise Truncated(f'Schwab HTTP {resp.status_code}')
        data = resp.json()
        result = {d: {} for d in days}
        for row in data.get('candles', []):
            stamp = dt.datetime.fromtimestamp(row['datetime']/1000, ET)
            j = stamp.hour*60+stamp.minute-570
            if stamp.date() in result and 0 <= j < 60 and not (stamp.second or stamp.microsecond):
                put_volume(result[stamp.date()], j, row['volume'])
        return Baseline(day, result)


class ReadOnly(MarketAccess, StreamAccess):
    """Legacy single-app regression path."""
    def __init__(self, access):
        MarketAccess.__init__(self, access)
        StreamAccess.__init__(self, access)


class _NoRedirect(shutdown.ObserverProtocol):
    async def read_http_response(self):
        status, headers = await super().read_http_response()
        if 300 <= status < 400:
            raise InvalidStatusCode(status, headers)
        return status, headers


class ObserverStream(StreamClient):
    async def login(self):
        # The installed legacy WebSocket connector otherwise follows redirects.
        await super().login(websocket_connect_args={'create_protocol': _NoRedirect,
                                                    'close_timeout': shutdown.INTERVAL})


def level_one_fields():
    return [f for f in StreamClient.LevelOneEquityFields if f.value in (0,1,2,3,8,9,35,37,38)]


def _has_socket(client):
    try:
        return getattr(client, '_socket', None) is not None
    except shutdown.ERRORS:
        return False


def _startup_failure(exc, stage, client):
    """Only report observed boundaries. A successful GET isn't a login status."""
    code = None
    if stage == 'login':
        # login() also decodes and extracts preferences before opening a socket.
        if isinstance(exc, PreferencesFailure):
            stage, code = 'preferences', exc.status
        elif isinstance(exc, InvalidHandshake) or _has_socket(client):
            stage = 'socket_login'
            if isinstance(exc, InvalidStatusCode):
                code = exc.status_code
            elif isinstance(exc, InvalidStatus):
                code = exc.response.status_code
        else:
            stage = 'unknown'
    elif stage not in ('level_one_subscription', 'chart_subscription'):
        stage = 'unknown'
    if type(code) is not int or not 100 <= code <= 599:
        code = None
    return dict(status='startup_failed', startup_stage=stage, http_status=code)


async def capture(api, streams, start, connection, factory=ObserverStream):
    client = None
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

    connection.update(status='starting', services=SERVICES)
    completed = connection.get('startup_completed', [])
    stage = 'unknown'
    try:
        client = factory(api, ssl_context=ssl.create_default_context(cafile=certifi.where()))
        client.add_level_one_equity_handler(handle)
        client.add_chart_equity_handler(handle)
        fields = level_one_fields()
        if time.time_ns() >= start:
            raise ValueError("late subscription")
        async with asyncio.timeout(min(45, (start-time.time_ns())/S)):
            stage = 'login'
            await client.login()
            completed.append('socket_login')
            stage = 'level_one_subscription'
            await client.level_one_equity_subs(list(streams), fields=fields)
            completed.append(stage)
            stage = 'chart_subscription'
            await client.chart_equity_subs(list(streams))
            completed.append(stage)
        stage = 'unknown'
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
    except shutdown.ERRORS as exc:
        if isinstance(exc, (asyncio.CancelledError, KeyboardInterrupt)):
            connection['cancelled'] = True
        mark('disconnect')
        if 'subscribed_utc_ns' in connection:
            connection.update(status='partial', failure=type(exc).__name__)
        else:
            connection.update(_startup_failure(exc, stage, client))
    finally:
        connection['max_wall_drift_ms'] = skew/MS
        connection['reached_open'] = 'subscribed_utc_ns' in connection and time.time_ns() >= start
        connection.update(await shutdown.cleanup(client))
        if connection['cleanup'] == 'failed' and connection['status'] == 'startup_failed':
            connection['socket_close_failed'] = True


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


def audit(day, streams, atr, live_bases, h, genuine=None, *, press_diagnostics=False):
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
                                  (live_bases[s], ref_base), keys, include_current=True,
                                  press_diagnostics=press_diagnostics))
        except (Truncated, KeyError, ValueError, TypeError) as exc:
            report['reference_failed_or_truncated'] = type(exc).__name__
            if press_diagnostics:
                report['press_diagnostics'] = dict(version=press.VERSION, status='unavailable',
                                                   reason='reference_failed_or_truncated')
            engine = Engine(start, atr[s], live_bases[s])
            rows = list(views(engine, adapter.events, keys, include_current=True))
            report['live_only'] = {
                kind: dict(strict=features([a for k, a, _ in rows if k[1] == kind]),
                           current=coverage(b for k, _, b in rows if k[1] == kind))
                for kind in ('grid', 'genuine')}
        yield report


@grants.quiet_logs()
def run(day, key_file, *, dual_app=False, press_diagnostics=False):
    if day not in mornings() or time.time_ns() >= opening(day):
        raise SystemExit("Outside pilot dates or already at/after open. No subscription.")
    start = opening(day)
    name, atr, dropped = board(day)
    if not atr:
        raise SystemExit('No eligible symbols on pre-open board.')
    if dual_app:
        market, stream = grants.pair()
        baselines = MarketAccess(market)
        api = StreamAccess(stream)
    else:
        baselines = api = ReadOnly(bearer())
    h = History(key_file)
    streams = {s: Schwab(start) for s in atr}
    live_bases, unavailable = {}, []
    for s in atr:
        try:
            if time.time_ns() >= start-45*S:
                raise Truncated("insufficient setup time")
            live_bases[s] = baselines.baseline(day, s)
        except (Truncated, httpx.HTTPError):
            unavailable.append(s)
            live_bases[s] = Baseline(day, {})
    connection = dict(session=str(day), board=name, dropped=dropped, requested_symbols=len(atr),
                      baseline_read_failed=unavailable)
    if dual_app:
        if grants.observer() != stream:
            raise grants.GrantError('Observer bearer changed during baseline collection.')
        connection['startup_completed'] = []
    asyncio.run(capture(api, streams, start, connection))
    if dual_app and api.metadata_valid:
        connection['startup_completed'].insert(0, 'streamer_metadata')
    if connection['reached_open']:
        for s, adapter in streams.items():
            if not adapter.stats['trade_observations'] or not adapter.stats['bar']:
                dropped[s] = 'no_RTH_trade_or_chart'
    failed = connection['cleanup'] == 'failed'
    cancelled = connection.get('cancelled') or connection['cleanup_reason'] == 'cancelled'
    subscribed = 'subscribed_utc_ns' in connection
    if subscribed and (failed or cancelled or connection['local_closed'] is not True):
        connection['live_counts'] = {s: a.stats for s, a in streams.items()}
    print(json.dumps(connection), flush=True)
    if cancelled:
        raise SystemExit(130)
    # A bad or absent peer code alone doesn't invalidate captured data.
    if not subscribed:
        if failed:
            raise SystemExit(1)
        return
    if (connection['local_closed'] is not True or
            connection['cleanup_reason'] not in ('normal', 'unexpected_code', 'missing_code')):
        raise SystemExit(1)
    if not any(a.stats['bar'] for a in streams.values()):
        for s, adapter in streams.items():
            print(json.dumps(dict(session=str(day), symbol=s, live_counts=adapter.stats,
                                  field_sanity=field_sanity(adapter, atr[s], live_bases[s]))),
                  flush=True)
    else:
        time.sleep(max(0, (start+75*MIN+S-time.time_ns())/S))
        for report in audit(day, streams, atr, live_bases, h, press_diagnostics=press_diagnostics):
            print(json.dumps(report), flush=True)
        print(json.dumps(h.counts))
    if failed:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--key-file', type=Path)
    parser.add_argument('--dual-app', action='store_true',
                        help='Use separate scanner and observer grants')
    parser.add_argument('--observe', action='store_true')
    parser.add_argument('--press-diagnostics', action='store_true',
                        help='Include aggregate price and trade age at keydown in the delayed audit')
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
        if args.dual_app:
            try:
                grants.pair()
            except grants.GrantError as exc:
                raise SystemExit(str(exc)) from None
            print('Distinct scanner and observer bearers with >60s remaining. Access unverified.')
        else:
            bearer()
            print('Existing bearer present with >60s remaining. No connection attempted.')
        return
    if not args.exclusive_stream:
        raise SystemExit('No subscription without an exclusive stream.')
    try:
        run(dt.datetime.now(ET).date(), args.key_file, dual_app=args.dual_app,
            press_diagnostics=args.press_diagnostics)
    except grants.GrantError as exc:
        raise SystemExit(str(exc)) from None
    except Exception:
        raise SystemExit('Pilot incomplete. No automatic restart.') from None


if __name__ == '__main__':
    main()
