"""Exercise run, ReadOnly and schwab-py login with both network boundaries replaced."""
import asyncio
import json
import logging
import ssl
import sys
from email.utils import formatdate
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from schwab import streaming
from websockets.legacy.exceptions import InvalidStatusCode

from . import grants, pilot
from .fixture import ATR
from .inputs import S, opening


@pytest.fixture(params=[False, True], ids=['legacy', 'dual'])
def observe(request, local_grants, monkeypatch, capsys, caplog):
    caplog.set_level(logging.DEBUG)
    dual = request.param
    market = 'PRIVATE-market' if dual else 'PRIVATE-token'
    stream = 'PRIVATE-stream' if dual else 'PRIVATE-token'
    key_file = grants.SCANNER.parent / 'historical-only'
    history = Mock(return_value=None)
    day = pilot.mornings()[0]
    start = opening(day)
    now = start-90*S
    sleep = Mock()
    audit = Mock(side_effect=pytest.fail)
    monkeypatch.setattr(pilot, 'time', SimpleNamespace(
        time_ns=lambda: now, monotonic_ns=lambda: now-start+100*S, sleep=sleep))
    monkeypatch.setattr(pilot, 'board', lambda d: ('board.csv', {'X': ATR}, {'Y': 'invalid_atr'}))
    monkeypatch.setattr(pilot, 'bearer', lambda: 'PRIVATE-token')
    monkeypatch.setattr(pilot, 'History', history)
    monkeypatch.setattr(pilot, 'audit', audit)

    def run(status=200, *, fail=None, baseline=200, close_error=False):
        routes = []
        services = []
        messages = []
        pending = None

        def get(url, *, headers, params, timeout, follow_redirects, trust_env):
            logging.getLogger('httpx').warning('PRIVATE-request')
            assert not follow_redirects and not trust_env and timeout == 15
            route = url.removeprefix('https://api.schwabapi.com')
            assert url == 'https://api.schwabapi.com' + route
            routes.append((route, headers))
            if route == '/marketdata/v1/pricehistory':
                assert params['symbol'] == 'X'
                return httpx.Response(baseline, json={'candles': []})
            if status is None:
                raise httpx.ConnectError('PRIVATE-error 401 ' + url)
            info = dict(schwabClientCorrelId='PRIVATE-correlation',
                        schwabClientCustomerId='PRIVATE-customer',
                        schwabClientChannel='PRIVATE-channel',
                        schwabClientFunctionId='PRIVATE-function',
                        streamerSocketUrl='wss://streamer-api.schwab.com/ws')
            if fail == 'destination':
                info['streamerSocketUrl'] = 'wss://streamer-api.schwab.com.PRIVATE.invalid/ws'
            if fail == 'empty':
                info['schwabClientCorrelId'] = ''
            return httpx.Response(status, headers={'X-Test': 'PRIVATE-header',
                                                   'Date': formatdate(now/S, usegmt=True)},
                                  json={'account': 'PRIVATE-body',
                                        'streamerInfo': [] if fail == 'decode' else [info]})

        async def send(raw):
            nonlocal pending
            req, = json.loads(raw)['requests']
            services.append(req['service'])
            messages.append(req)
            pending = {k: req[k] for k in ('service', 'command', 'requestid')}
            # Stream protocol codes must never become HTTP statuses.
            pending['content'] = dict(code=403 if fail == req['service'] else 0,
                                      msg='PRIVATE-reply')

        async def recv():
            nonlocal pending, now
            if pending is None:
                if fail == 'after_open':
                    now = start+S
                raise ConnectionError('PRIVATE-disconnect')
            reply, pending = pending, None
            return json.dumps({'response': [reply]})

        sock = SimpleNamespace(send=send, recv=recv, close=AsyncMock())
        if close_error:
            sock.close.side_effect = OSError('PRIVATE-close')
        connect = AsyncMock(return_value=sock)
        if fail == 'handshake':
            connect.side_effect = InvalidStatusCode(503, {'X-Test': 'PRIVATE-header'})
        monkeypatch.setattr(pilot.httpx, 'get', get)
        monkeypatch.setattr(streaming.ws_client, 'connect', connect)
        if dual:
            class Clock(pilot.dt.datetime):
                @classmethod
                def now(cls, tz=None):
                    assert tz is pilot.ET
                    return cls.fromtimestamp(now/S, tz)

            monkeypatch.setattr(pilot, 'dt', SimpleNamespace(datetime=Clock, date=pilot.dt.date))
            monkeypatch.setattr(sys, 'argv', ['pilot', '--dual-app', '--observe',
                                              '--exclusive-stream', '--key-file', str(key_file)])
            pilot.main()
        else:
            pilot.run(day, key_file)
        history.assert_called_once_with(key_file)

        output = capsys.readouterr()
        assert output.err == ''
        for marker in ('PRIVATE', 'https://', 'wss://', 'Authorization', 'streamerInfo'):
            assert marker not in output.out + caplog.text
        assert routes == [
            ('/marketdata/v1/pricehistory', {'Authorization': 'Bearer ' + market}),
            ('/trader/v1/userPreference', {'Authorization': 'Bearer ' + stream})]
        for i, req in enumerate(messages):
            assert req['SchwabClientCustomerId'] == 'PRIVATE-customer'
            assert req['SchwabClientCorrelId'] == 'PRIVATE-correlation'
            if i == 0:
                assert req['command'] == 'LOGIN'
                assert req['parameters'] == dict(Authorization=stream,
                    SchwabClientChannel='PRIVATE-channel', SchwabClientFunctionId='PRIVATE-function')
            else:
                assert req['command'] == 'SUBS'
                fields = '0,1,2,3,8,9,35,37,38' if i == 1 else '0,1,2,3,4,5,6,7,8'
                assert req['parameters'] == dict(keys='X', fields=fields)
        sleep.assert_called_once_with(0.6)  # Baseline pacing only.
        audit.assert_not_called()
        if status != 200 or fail in ('decode', 'destination', 'empty'):
            connect.assert_not_called()
        else:
            connect.assert_awaited_once()
            assert connect.await_args.args == ('wss://streamer-api.schwab.com/ws',)
            options = connect.await_args.kwargs
            assert options['ssl'].verify_mode == ssl.CERT_REQUIRED and options['ssl'].check_hostname
            assert options['create_protocol'] is pilot._NoRedirect
        assert sock.close.await_count == (1 if services else 0)
        report, *rows = map(json.loads, output.out.splitlines())
        if dual:
            expected = ['streamer_metadata', 'socket_login', 'level_one_subscription',
                        'chart_subscription']
            passed = len(services) - int(fail in services)
            assert report['startup_completed'] == expected[:int(connect.called)+passed]
        else:
            assert 'startup_completed' not in report
        assert report['baseline_read_failed'] == ([] if baseline == 200 else ['X'])
        assert report['dropped']['Y'] == 'invalid_atr'
        if fail != 'after_open':
            assert not report['reached_open']
            assert report['dropped'] == {'Y': 'invalid_atr'}
        if report['status'] == 'startup_failed':
            assert not rows and 'subscribed_utc_ns' not in report
        return report, services

    return run


def test_startup_failure_rejects_untrusted_fields():
    info = pilot._startup_failure(ValueError('PRIVATE-message 401'), 'PRIVATE-stage', None)
    assert info == dict(status='startup_failed', startup_stage='unknown', http_status=None)
    for code in ('401', 'PRIVATE-header', 99, 600, True):
        info = pilot._startup_failure(pilot.PreferencesFailure(code), 'login', None)
        assert info == dict(status='startup_failed', startup_stage='preferences', http_status=None)


@pytest.mark.parametrize('status', [302, 401, 403, 429, 503, None])
def test_preferences_failure_stops_before_socket(observe, status):
    report, services = observe(status)
    assert not services
    assert report['status'] == 'startup_failed'
    assert report['startup_stage'] == 'preferences'
    assert report['http_status'] == status


@pytest.mark.parametrize('failure,stage,code,sent', [
    ('decode', 'unknown', None, 0),
    ('destination', 'unknown', None, 0),
    ('empty', 'unknown', None, 0),
    ('handshake', 'socket_login', 503, 0),
    ('ADMIN', 'socket_login', None, 1),
    ('LEVELONE_EQUITIES', 'level_one_subscription', None, 2),
    ('CHART_EQUITY', 'chart_subscription', None, 3),
])
def test_failure_after_successful_preferences(observe, failure, stage, code, sent):
    report, services = observe(fail=failure, baseline=429)
    assert services == ['ADMIN', *pilot.SERVICES][:sent]
    assert report['status'] == 'startup_failed'
    assert report['startup_stage'] == stage
    assert report['http_status'] == code


def test_close_failure_preserves_original_stage(observe):
    report, _ = observe(fail='ADMIN', close_error=True)
    assert report['status'] == 'startup_failed' and report['startup_stage'] == 'socket_login'
    assert report['socket_close_failed'] and report['http_status'] is None


@pytest.mark.parametrize('after_open', [False, True])
def test_subscribed_disconnect_and_symbol_drops(observe, after_open):
    report, services = observe(fail='after_open' if after_open else None)
    assert services == ['ADMIN', *pilot.SERVICES]
    assert report['status'] == 'partial' and 'subscribed_utc_ns' in report
    assert 'startup_stage' not in report and 'http_status' not in report
    assert report['http_server_minus_local_ms'] == [0, 1000]
    assert report['reached_open'] is after_open
    if after_open:
        assert report['dropped']['X'] == 'no_RTH_trade_or_chart'


def test_websocket_redirect_is_not_followed(monkeypatch):
    async def handshake():
        protocol = pilot._NoRedirect()
        monkeypatch.setattr(pilot.WebSocketClientProtocol, 'read_http_response',
                            AsyncMock(return_value=(302, {'Location': 'wss://PRIVATE.invalid'})))
        with pytest.raises(InvalidStatusCode) as caught:
            await protocol.read_http_response()
        assert caught.value.status_code == 302

    asyncio.run(handshake())
