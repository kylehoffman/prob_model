"""Run the real SDK against synthetic observer credentials and two fake transports."""
import asyncio
import json
import logging
import ssl
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from schwab import streaming
from websockets.legacy.exceptions import InvalidStatusCode

from . import grants, pilot, stream_check as check
from .inputs import MIN, S, opening

FLAGS = ['--live-check', '--exclusive-stream']
STAGES = ['streamer_metadata', 'socket_login', 'level_one_subscription', 'chart_subscription']
START = opening(check.DAY)
NOW = START + 300*MIN + 5*S
MS = NOW // check.MS
BAR = {'2': 721.25, '3': 722, '4': 720, '5': 721, '6': 100, '7': MS-65000}
SNAP = {'1': 721, '2': 722, '3': 721.25, '8': 500, '9': 12,
        '35': MS-500, '37': MS-500, '38': MS-500}


@pytest.fixture
def run(local_grants, monkeypatch, capsys, caplog):
    caplog.set_level(logging.DEBUG)
    grants.SCANNER.unlink()
    monkeypatch.setattr(check, 'CAPTURE', .02)
    monkeypatch.setattr(check, 'CLEANUP', .02)
    real_read = grants.read_file

    def read(path, **kw):
        if path != grants.OBSERVER:
            pytest.fail('unexpected grant read')
        return real_read(path, **kw)

    monkeypatch.setattr(grants, 'read_file', read)

    def invoke(*, args=FLAGS, now=NOW, lifetime=600, mode=0o600, http_status=200,
               failure=None, frames=(), cleanup=None, sent=3, sockets=1, requests=1):
        local_grants(grants.OBSERVER, 'PRIVATE-stream', now/S + lifetime)
        grants.OBSERVER.chmod(mode)
        before = grants.OBSERVER.read_bytes()
        monkeypatch.setattr(grants, 'time', SimpleNamespace(time=lambda: now/S))
        monkeypatch.setattr(check, 'time', SimpleNamespace(time_ns=lambda: now,
                                                          monotonic_ns=lambda: now-START))
        gets, messages = [], []
        pending = None
        incoming = iter(frames)

        async def get(self, request):
            gets.append((request.method, str(request.url), request.headers['Authorization'],
                         set(request.extensions['timeout'].values())))
            logging.getLogger('httpx').critical('PRIVATE-HTTP')
            if failure == 'timeout_get':
                await asyncio.Future()
            if http_status is None:
                raise httpx.ConnectError('PRIVATE-network 401')
            info = dict(schwabClientCorrelId='PRIVATE-correlation',
                        schwabClientCustomerId='PRIVATE-customer',
                        schwabClientChannel='PRIVATE-channel',
                        schwabClientFunctionId='PRIVATE-function',
                        streamerSocketUrl=pilot.STREAM_URL)
            if failure == 'destination':
                info['streamerSocketUrl'] += '/PRIVATE-other'
            if failure == 'metadata':
                info.pop('schwabClientChannel')
            return httpx.Response(http_status, headers={'Location': 'https://PRIVATE.invalid'},
                                  json={'account': 'PRIVATE-body', 'streamerInfo': [info]})

        async def send(raw):
            nonlocal pending
            req, = json.loads(raw)['requests']
            messages.append(req)
            pending = {k: req[k] for k in ('service', 'command', 'requestid')}
            pending['content'] = dict(code=403 if failure == req['service'] else 0,
                                      msg='PRIVATE-reply')

        async def recv():
            nonlocal pending
            if pending is not None:
                if failure == 'timeout_login':
                    await asyncio.Future()
                reply, pending = pending, None
                return json.dumps({'response': [reply]})
            frame = next(incoming, None)
            if frame is not None:
                service, rows = frame
                return json.dumps({'data': [dict(service=service, content=[
                    {'key': 'SPY', 'PRIVATE-extra': 'PRIVATE-value', **r} for r in rows])]})
            if failure == 'disconnect':
                raise ConnectionError('PRIVATE-disconnect')
            if failure == 'cancel':
                asyncio.current_task().cancel()
            if failure == 'bad_json':
                return 'PRIVATE-bad-json'
            await asyncio.Future()  # silence

        async def close():
            logging.getLogger('websockets').critical('PRIVATE-shutdown')
            if cleanup == 'timeout':
                await asyncio.Future()
            if cleanup == 'error':
                raise OSError('PRIVATE-close')
            sock.closed = True
            if cleanup == 'cancel':
                raise asyncio.CancelledError('PRIVATE-cancel')

        sock = SimpleNamespace(send=send, recv=recv, close=AsyncMock(side_effect=close),
                               closed=False, close_reason='PRIVATE-reason',
                               close_code=1006 if cleanup == 'unclean' else 1000)
        connect = AsyncMock(return_value=sock)
        if failure == 'handshake':
            connect.side_effect = InvalidStatusCode(503, {'X-Test': 'PRIVATE-header'})
        monkeypatch.setattr(httpx.AsyncHTTPTransport, 'handle_async_request', get)
        monkeypatch.setattr(streaming.ws_client, 'connect', connect)
        code = check.main(args)
        out, err = capsys.readouterr()
        assert not err
        for marker in ('PRIVATE', 'https://', 'wss://', 'Authorization', 'streamerInfo',
                       '721.25', 'SPY', 'access_token', 'Traceback'):
            assert marker not in out + caplog.text
        report = json.loads(out)
        assert code == (0 if report['status'] == 'local_ready' or
                        report['status'] == 'finished' and report['cleanup'] == 'closed' else 1)
        assert grants.OBSERVER.read_bytes() == before
        assert gets == [('GET', grants.PREFERENCES, 'Bearer PRIVATE-stream', {15})] * requests
        assert connect.await_count == sockets
        if sockets:
            assert connect.await_args.args == ('wss://streamer-api.schwab.com/ws',)
            options = connect.await_args.kwargs
            assert options['ssl'].verify_mode == ssl.CERT_REQUIRED and options['ssl'].check_hostname
            assert options['create_protocol'] is pilot._NoRedirect
            assert options['close_timeout'] == 1
        assert [r['service'] for r in messages] == ['ADMIN', *pilot.SERVICES][:sent]
        assert [r['command'] for r in messages] == ['LOGIN', 'SUBS', 'SUBS'][:sent]
        for i, req in enumerate(messages):
            if not i:
                assert req['parameters']['Authorization'] == 'PRIVATE-stream'
            else:
                fields = '0,1,2,3,8,9,35,37,38' if i == 1 else '0,1,2,3,4,5,6,7,8'
                assert req['parameters'] == dict(keys='SPY', fields=fields)
        assert sock.close.await_count == int(sent > 0)
        assert report['cleanup'] == ('failed' if cleanup else 'closed' if sent else 'not_needed')
        if sent:
            assert report['cleanup_reason'] == {
                'timeout': 'timeout', 'error': 'exception', 'unclean': 'unexpected_code',
                'cancel': 'cancelled', None: 'normal'}[cleanup]
            assert report['local_closed'] == (cleanup not in ('timeout', 'error'))
            assert report['cleanup_s'] < .5
        return report

    return invoke


@pytest.mark.parametrize('args,status', [
    ([], 'local_ready'), (FLAGS[:1], 'flags_required'), (FLAGS[1:], 'flags_required'),
    (['--live', FLAGS[1]], 'flags_required'), (FLAGS+['PRIVATE-untrusted'], 'flags_required')])
def test_flags(run, args, status):
    assert run(args=args, requests=0, sockets=0, sent=0)['status'] == status


@pytest.mark.parametrize('kwargs,status', [
    ({'lifetime': 179.99}, 'observer_stale'), ({'lifetime': -1}, 'observer_stale'),
    ({'mode': 0o644}, 'observer_unavailable'), ({'now': START-1}, 'outside_window'),
    ({'now': START+387*MIN+1}, 'outside_window'), ({'now': NOW+3*86400*S}, 'outside_window')])
def test_local_stop(run, kwargs, status):
    assert run(**kwargs, requests=0, sockets=0, sent=0)['status'] == status


def test_early_close(run, monkeypatch):
    monkeypatch.setattr(check, 'schedule', lambda: (START, START+210*MIN))
    r = run(now=START+207*MIN+1, requests=0, sockets=0, sent=0)
    assert r['status'] == 'outside_window'
    assert run(now=START+207*MIN, lifetime=180)['status'] == 'finished'


@pytest.mark.parametrize('status', [302, 401, 403, 429, 503, None])
def test_denial(run, status):
    report = run(http_status=status, sent=0, sockets=0)
    assert report['startup_completed'] == []
    assert report['startup_stage'] == 'preferences' and report['http_status'] == status


@pytest.mark.parametrize('failure,sent,sockets,completed,stage', [
    ('metadata', 0, 0, 0, 'unknown'), ('destination', 0, 0, 0, 'unknown'),
    ('handshake', 0, 1, 1, 'socket_login'), ('ADMIN', 1, 1, 1, 'socket_login'),
    (check.LEVEL, 2, 1, 2, 'level_one_subscription'),
    (check.CHART, 3, 1, 3, 'chart_subscription')])
def test_startup(run, failure, sent, sockets, completed, stage):
    report = run(failure=failure, sent=sent, sockets=sockets)
    assert report['status'] == 'startup_failed' and report['startup_stage'] == stage
    assert report['startup_completed'] == STAGES[:completed]
    assert report['http_status'] == (503 if failure == 'handshake' else None)


@pytest.mark.parametrize('failure,sent', [('timeout_get', 0), ('timeout_login', 1)])
def test_startup_deadline(run, monkeypatch, failure, sent):
    monkeypatch.setattr(check, 'STARTUP', .3)
    r = run(failure=failure, sockets=sent, sent=sent)
    assert r['status'] == 'startup_failed' and r['startup_s'] < 1


def test_silence(run):
    r = run()
    assert r['status'] == 'finished' and r['startup_completed'] == STAGES
    assert r['disconnects'] == r['level_one']['rows'] == r['chart']['rows'] == 0
    assert check.CAPTURE <= r['capture_s'] < .5


def test_no_chart(run):
    r = run(frames=[(check.LEVEL, [SNAP, {'1': 721.5, '37': MS}, {'35': MS, '8': 501}])])
    assert r['startup_completed'] == STAGES and r['chart']['rows'] == 0
    assert r['level_one']['quote_only'] == r['level_one']['fresh_trades'] == 1


def test_observations(run):
    levels = [SNAP, {'1': 721.5, '37': MS}, {'8': 502}, {'35': MS-100, '8': 502},
              {'35': MS-100}, {'35': MS-200}, {'35': MS-2000}, {'35': MS+1},
              {'3': -1, '35': MS}, {'35': MS}, {'3': 721.25}, {'8': -1}, {'key': 'PRIVATE'}]
    charts = [BAR, BAR, {**BAR, '7': MS-125000}, {**BAR, '7': MS+55000},
              {**BAR, '7': MS-5001}, {**BAR, '4': 723}, {**BAR, '6': 3.5}, {}]
    r = run(frames=[(check.LEVEL, levels), (check.CHART, charts)])
    assert r['status'] == 'finished' and r['startup_completed'] == STAGES
    l, c = r['level_one'], r['chart']
    assert l['rows'] == 12 and l['snapshots'] == l['fresh_trades'] == l['quote_only'] == 1
    assert l['volume_changes'] == l['invalid_volume'] == l['future'] == l['invalid_price'] == 1
    assert l['stale'] == l['repeats'] == l['unmapped'] == 1
    assert l['regressions'] == l['missing_fields'] == 2
    assert c['rows'] == 8 and c['usable_rows'] == c['repeats'] == c['regressions'] == 1
    assert c['invalid_time'] == c['stale'] == c['future'] == c['invalid_ohlc'] == 1
    assert c['invalid_volume'] == 1 and c['missing_fields'] == 6


def test_session_open_and_snapshot(run):
    at_open = START // check.MS
    preopen = {**SNAP, '35': at_open-1, '37': at_open, '38': at_open}
    r = run(now=START+S//2, frames=[
        (check.LEVEL, [preopen, {'3': 721.25, '35': at_open}, {'8': 499}]),
        (check.CHART, [{**BAR, '7': at_open-60000}, {**BAR, '7': at_open}])])
    assert r['level_one']['stale_trades'] == r['level_one']['fresh_trades'] == 1
    assert r['level_one']['volume_decreases'] == 1
    assert r['chart']['stale'] == r['chart']['usable_rows'] == 1


def test_successful_startup_with_failed_cleanup(run):
    r = run(cleanup='timeout')
    assert r['status'] == 'finished' and r['cleanup'] == 'failed'
    assert r['startup_completed'] == STAGES and r['elapsed_s'] < 1


@pytest.mark.parametrize('failure', ['disconnect', 'cancel', 'bad_json'])
def test_interrupted(run, failure):
    r = run(failure=failure)
    assert r['status'] == 'interrupted' and r['startup_completed'] == STAGES
    assert r['disconnects'] == int(failure == 'disconnect')


@pytest.mark.parametrize('cleanup', ['timeout', 'error', 'unclean', 'cancel'])
def test_cleanup_failure(run, cleanup):
    r = run(failure=check.CHART, cleanup=cleanup)
    assert r['startup_stage'] == 'chart_subscription' and r['elapsed_s'] < 1
    assert r['startup_completed'] == STAGES[:-1] and r['http_status'] is None


@pytest.mark.parametrize('cleanup', ['unclean', 'cancel', 'error'])
def test_capture_counts_survive_shutdown_failure(run, cleanup):
    r = run(cleanup=cleanup, frames=[(check.LEVEL, [SNAP, {'35': MS}]), (check.CHART, [BAR])])
    assert r['status'] == 'finished' and r['disconnects'] == 0
    assert r['startup_completed'] == STAGES and r['capture_s'] >= check.CAPTURE
    assert r['level_one']['fresh_trades'] == r['chart']['usable_rows'] == 1
    assert r['http_status'] is None and r['cleanup'] == 'failed'
    assert r['socket_close_code'] == (1006 if cleanup == 'unclean' else 1000)
