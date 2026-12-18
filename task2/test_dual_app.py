"""Offline CLI boundaries, file safety, and the single-GET diagnostic."""
import datetime as dt
import io
import logging
import os
import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from . import grants, observer_setup, pilot, preferences_check
from .fixture import ATR
from .inputs import S, opening


@pytest.fixture
def morning(local_grants, monkeypatch):
    day = pilot.mornings()[0]
    start = opening(day)
    monkeypatch.setattr(pilot, 'time', SimpleNamespace(time_ns=lambda: start-120*S,
                                                      sleep=lambda seconds: None))
    monkeypatch.setattr(pilot, 'board', lambda d: ('board.csv', {'X': ATR}, {}))
    monkeypatch.setattr(pilot, 'History', Mock(side_effect=lambda *_: pytest.fail('History')))
    monkeypatch.setattr(httpx, 'get', Mock(side_effect=lambda *_a, **_k: pytest.fail('GET')))
    return day


@pytest.mark.parametrize('dual', [False, True])
def test_preflight_read_only(morning, monkeypatch, capsys, dual):
    if not dual:
        grants.OBSERVER.unlink()
    monkeypatch.setattr(sys, 'argv', ['pilot'] + (['--dual-app'] if dual else []))
    raw_open, text_open = os.open, io.open
    opened = []

    def read_only(path, flags, *args, **kwargs):
        assert flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC) == 0
        opened.append(path)
        return raw_open(path, flags, *args, **kwargs)

    def text_read_only(path, mode='r', *args, **kwargs):
        assert mode == 'r'
        return text_open(path, mode, *args, **kwargs)

    def forbidden(*args, **kwargs):
        pytest.fail('Unexpected mutation')

    with monkeypatch.context() as patch:
        patch.setattr(os, 'open', read_only)
        patch.setattr(io, 'open', text_read_only)
        for name in ('replace', 'unlink', 'chmod', 'link', 'mkdir'):
            patch.setattr(os, name, forbidden)
        pilot.main()
    assert opened == ([grants.SCANNER, grants.OBSERVER] if dual else [])
    assert 'PRIVATE' not in capsys.readouterr().out


@pytest.mark.parametrize('role', ['scanner', 'observer'])
@pytest.mark.parametrize('failure', ['missing', 'malformed', 'empty', 'spaces', 'nonstring',
                                     'missing_expiry', 'nan', 'inf', 'expired', 'near', 'text',
                                     'symlink', 'writable'])
def test_bad_grant_stops_before_history_or_get(morning, monkeypatch, local_grants, role, failure):
    path = grants.SCANNER if role == 'scanner' else grants.OBSERVER
    now = time.time()
    monkeypatch.setattr(grants, 'time', SimpleNamespace(time=lambda: now))
    if failure == 'missing':
        path.unlink()
    elif failure == 'malformed':
        path.write_text('PRIVATE-invalid')
    elif failure == 'missing_expiry':
        path.write_text('{"token":{"access_token":"PRIVATE-invalid"}}')
    elif failure == 'symlink':
        target = path.rename(path.with_suffix('.other'))
        path.symlink_to(target)
    elif failure == 'writable':
        path.chmod(0o622)
    elif failure in ('empty', 'spaces', 'nonstring'):
        local_grants(path, {'empty': '', 'spaces': '  ', 'nonstring': 1}[failure])
    else:
        expiry = {'nan': float('nan'), 'inf': float('inf'), 'expired': now-1,
                  'near': now+60, 'text': str(now+120)}[failure]
        local_grants(path, 'PRIVATE-invalid', expiry)
    with pytest.raises(grants.GrantError, match=role) as caught:
        pilot.run(morning, None, dual_app=True)
    assert 'PRIVATE' not in str(caught.value)


@pytest.mark.parametrize('failure', ['identical', 'bearer', 'hardlink', 'same_path', 'public'])
def test_distinct_private_grants(morning, monkeypatch, local_grants, failure):
    if failure == 'identical':
        grants.OBSERVER.write_bytes(grants.SCANNER.read_bytes())
    elif failure == 'bearer':
        local_grants(grants.OBSERVER, 'PRIVATE-market', time.time()+900)
    elif failure == 'hardlink':
        grants.OBSERVER.unlink()
        grants.OBSERVER.hardlink_to(grants.SCANNER)
    elif failure == 'public':
        grants.OBSERVER.chmod(0o644)
    else:
        monkeypatch.setattr(grants, 'OBSERVER', grants.SCANNER)
    with pytest.raises(grants.GrantError):
        pilot.run(morning, None, dual_app=True)


@pytest.mark.parametrize('change', ['expiry', 'replacement'])
def test_recheck_before_login(morning, monkeypatch, local_grants, change):
    now = time.time()
    local_grants(grants.OBSERVER, 'PRIVATE-stream', now+61)
    monkeypatch.setattr(grants, 'time', SimpleNamespace(time=lambda: now))
    monkeypatch.setattr(pilot, 'History', lambda _: None)
    monkeypatch.setattr(pilot, 'capture', lambda *a: pytest.fail('unexpected login'))
    calls = []

    def get(url, **kwargs):
        nonlocal now
        calls.append(url)
        if change == 'expiry':
            now += 1
        else:
            local_grants(grants.OBSERVER, 'PRIVATE-new')
        return httpx.Response(200, json={'candles': []})

    monkeypatch.setattr(httpx, 'get', get)
    with pytest.raises(grants.GrantError, match='[Oo]bserver'):
        pilot.run(morning, None, dual_app=True)
    assert calls == ['https://api.schwabapi.com/marketdata/v1/pricehistory']


def test_cli_guards(morning, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['pilot', '--dual-app', '--observe'])
    with pytest.raises(SystemExit, match='exclusive'):
        pilot.main()
    assert pilot.mornings() == [dt.date(2026, 12, i) for i in (17, 18, 21, 22, 23)]
    with pytest.raises(SystemExit, match='Outside'):
        pilot.run(dt.date(2026, 12, 28), None, dual_app=True)
    monkeypatch.setattr(pilot, 'board', lambda day: ('board.csv', {}, {}))
    with pytest.raises(SystemExit, match='eligible'):
        pilot.run(morning, None, dual_app=True)
    monkeypatch.setattr(pilot.time, 'time_ns', lambda: opening(morning))
    with pytest.raises(SystemExit, match='Outside'):
        pilot.run(morning, None, dual_app=True)


@pytest.mark.parametrize('helper', [observer_setup, preferences_check])
def test_helper_requires_explicit_flag(helper, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['helper'])
    with pytest.raises(SystemExit) as error:
        helper.main()
    assert error.value.code == 2


def test_missing_board_stops_before_credentials(morning, monkeypatch):
    monkeypatch.setattr(pilot, 'board', Mock(side_effect=ValueError('missing board')))
    monkeypatch.setattr(grants, 'pair', lambda: pytest.fail('Grant read before board'))
    with pytest.raises(ValueError, match='missing board'):
        pilot.run(morning, None, dual_app=True)


def test_roles_are_disjoint():
    market = pilot.MarketAccess('PRIVATE-market')
    stream = pilot.StreamAccess('PRIVATE-stream')
    assert not hasattr(market, 'get_user_preferences') and not hasattr(market, 'token_metadata')
    assert not hasattr(stream, 'baseline')


@pytest.mark.parametrize('code', [200, 302, 401, 403, 429, 500, 503, None, 'stale'])
def test_diagnostic(local_grants, monkeypatch, code, capsys, caplog):
    monkeypatch.setattr(sys, 'argv', ['preferences_check', '--check-preferences'])
    grants.SCANNER.unlink()
    if code == 'stale':
        local_grants(grants.OBSERVER, 'PRIVATE-stream', 0)
    before = grants.OBSERVER.read_bytes()
    caplog.set_level(logging.DEBUG)
    calls = []

    class Body(httpx.SyncByteStream):
        def __iter__(self):
            pytest.fail('Response body read')

    def handle(self, request):
        calls.append((request.method, str(request.url), request.headers['Authorization']))
        assert set(request.extensions['timeout'].values()) == {15}
        logging.getLogger('httpx').error('PRIVATE-log')
        if code is None:
            raise httpx.ReadTimeout('PRIVATE-error 401')
        return httpx.Response(code, headers={'Location': 'https://PRIVATE.invalid'},
                              stream=Body())

    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', handle)
    if code == 200:
        preferences_check.main()
    else:
        with pytest.raises(SystemExit) as exit_info:
            preferences_check.main()
        assert exit_info.value.code == 1
    assert calls == ([] if code == 'stale' else [
        ('GET', 'https://api.schwabapi.com/trader/v1/userPreference', 'Bearer PRIVATE-stream')])
    out, err = capsys.readouterr()
    expected = 'null' if code in (None, 'stale') else str(code)
    assert out == '{"startup_stage": "preferences", "http_status": ' + expected + '}\n'
    assert err == '' and 'PRIVATE' not in caplog.text
    assert grants.OBSERVER.read_bytes() == before
