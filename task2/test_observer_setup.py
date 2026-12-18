"""Exercise the installed browser flow locally with all external boundaries mocked."""
import json
import logging
import os
import stat
import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from schwab import auth
from schwab.auth import client_from_login_flow

from . import grants, observer_setup as setup

SETTINGS = ('ORB_OBSERVER_SCHWAB_CLIENT_ID=PRIVATE-id\n'
            'ORB_OBSERVER_SCHWAB_CLIENT_SECRET=PRIVATE-secret\n')


@pytest.fixture
def settings(local_grants, monkeypatch, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    setup.SETTINGS.write_text(SETTINGS)
    setup.SETTINGS.chmod(0o600)
    monkeypatch.setenv('ORB_SCHWAB_API_KEY', 'PRIVATE-wrong')
    monkeypatch.setenv(setup.CLIENT_SECRET, 'PRIVATE-wrong')
    monkeypatch.setattr(sys, 'argv', ['observer_setup', '--authorize'])
    scanner = grants.SCANNER
    before = scanner.read_bytes()
    yield setup.SETTINGS
    out, err = capfd.readouterr()
    assert err == ''
    assert not any(marker in out + caplog.text for marker in ('PRIVATE', 'https://', 'code='))
    assert scanner.read_bytes() == before
    assert not list(scanner.parent.glob('.observer-*'))


def test_installed_flow_and_replacement(settings, monkeypatch):
    grants.OBSERVER.unlink()
    monkeypatch.chdir(settings.parent)
    monkeypatch.setattr(auth, 'client_from_login_flow', client_from_login_flow)
    server = Mock(exitcode=None, pid=1234)
    process = Mock(return_value=server)
    queue = Mock()
    queue.get.return_value = 'https://127.0.0.1:8183/?code=PRIVATE-code'
    monkeypatch.setattr(auth, 'multiprocess', SimpleNamespace(Process=process, Queue=lambda: queue))
    kill = Mock()
    monkeypatch.setattr(auth, 'psutil', SimpleNamespace(Process=lambda pid: SimpleNamespace(kill=kill),
                                                       NoSuchProcess=ProcessLookupError))
    probe = Mock()
    monkeypatch.setattr(auth.httpx, 'get', probe)
    browser = Mock()
    monkeypatch.setattr(auth.webbrowser, 'get', lambda name: browser)
    token = dict(access_token='PRIVATE-created', expires_at=time.time()+600,
                 refresh_token='PRIVATE-refresh')
    exchange = Mock(return_value=token)
    monkeypatch.setattr(auth.OAuth2Client, 'fetch_token', exchange)
    setup.main()
    assert process.call_args.kwargs['args'][1:] == (8183, '/')
    probe.assert_called_once_with('https://127.0.0.1:8183/schwab-py-internal/status', verify=False)
    browser.open.assert_called_once()
    assert browser.open.call_args.args[0].startswith('https://api.schwabapi.com/v1/oauth/authorize?')
    assert exchange.call_args.args == ('https://api.schwabapi.com/v1/oauth/token',)
    assert exchange.call_args.kwargs['auth'] == ('PRIVATE-id', 'PRIVATE-secret')
    kill.assert_called_once()
    assert stat.S_IMODE(grants.OBSERVER.stat().st_mode) == 0o600
    assert json.loads(grants.OBSERVER.read_text())['token'] == token
    assert grants.pair() == ('PRIVATE-market', 'PRIVATE-created')
    with pytest.raises(SystemExit, match='--replace'):
        setup.main()
    browser.open.assert_called_once()
    old = grants.OBSERVER.stat()
    monkeypatch.setattr(sys, 'argv', ['observer_setup', '--authorize', '--replace'])
    exchange.return_value = dict(token, access_token='PRIVATE-replaced')
    setup.main()
    assert browser.open.call_count == exchange.call_count == 2
    assert grants.observer() == 'PRIVATE-replaced'
    assert not os.path.samestat(old, grants.OBSERVER.stat())
    assert stat.S_IMODE(grants.OBSERVER.stat().st_mode) == 0o600


@pytest.mark.parametrize('failure', ['cancel', 'after_callback', 'missing', 'invalid', 'stale',
                                     'multiple', 'fsync', 'replace'])
def test_preserve_prior_grant(settings, failure, monkeypatch):
    before = grants.OBSERVER.read_bytes()
    monkeypatch.setattr(sys, 'argv', ['observer_setup', '--authorize', '--replace'])

    def fail(*args, **kwargs):
        raise OSError('PRIVATE-error')

    def flow(key, secret, callback, *, token_path, token_write_func, interactive):
        assert token_path is None and not interactive
        assert callback == 'https://127.0.0.1:8183'
        print('PRIVATE-url')
        print('PRIVATE-code', file=sys.stderr)
        os.write(2, b'PRIVATE-child')
        logging.getLogger('schwab').error('PRIVATE-log')
        if failure == 'cancel':
            raise KeyboardInterrupt('PRIVATE-cancel')
        token = {'access_token': 'PRIVATE-replaced', 'expires_at': time.time()+600}
        if failure == 'missing':
            return
        if failure == 'invalid':
            token['access_token'] = ''
        if failure == 'stale':
            token['expires_at'] = 0
        token_write_func({'token': token})
        if failure == 'after_callback':
            fail()
        if failure == 'multiple':
            token_write_func({'token': token})

    monkeypatch.setattr(auth, 'client_from_login_flow', flow)
    if failure in ('fsync', 'replace'):
        monkeypatch.setattr(os, failure, fail)
    with pytest.raises(SystemExit) as caught:
        setup.main()
    assert 'PRIVATE' not in str(caught.value)
    assert grants.OBSERVER.read_bytes() == before


@pytest.mark.parametrize('failure', ['no_file', 'missing', 'blank', 'quoted', 'duplicate', 'generic',
                                     'public', 'symlink', 'hardlink'])
def test_settings_required_before_oauth(settings, failure, monkeypatch):
    grants.OBSERVER.unlink()
    if failure == 'no_file':
        settings.unlink()
    elif failure == 'public':
        settings.chmod(0o640)
    elif failure in ('symlink', 'hardlink'):
        settings.unlink()
        if failure == 'symlink':
            settings.symlink_to(grants.SCANNER)
        else:
            settings.hardlink_to(grants.SCANNER)
    else:
        settings.write_text({'missing': SETTINGS.splitlines()[0],
                             'blank': SETTINGS.replace('PRIVATE-secret', '  '),
                             'quoted': SETTINGS.replace('PRIVATE-secret', '""'),
                             'duplicate': SETTINGS+SETTINGS,
                             'generic': 'ORB_SCHWAB_API_KEY=PRIVATE-wrong'}[failure])
    with pytest.raises(SystemExit) as caught:
        setup.main()
    assert 'PRIVATE' not in str(caught.value)
    assert not grants.OBSERVER.exists()


@pytest.mark.parametrize('failure', ['same', 'hardlink', 'symlink', 'dangling', 'public',
                                     'parent', 'reverse', 'settings'])
def test_unsafe_destination_before_oauth(settings, failure, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['observer_setup', '--authorize', '--replace'])
    if failure == 'public':
        grants.OBSERVER.chmod(0o644)
    elif failure == 'parent':
        parent = settings.parent / 'alias'
        parent.symlink_to(settings.parent, target_is_directory=True)
        monkeypatch.setattr(grants, 'OBSERVER', parent / grants.OBSERVER.name)
    elif failure == 'same':
        monkeypatch.setattr(grants, 'OBSERVER', grants.SCANNER)
    elif failure == 'settings':
        monkeypatch.setattr(grants, 'OBSERVER', settings)
    elif failure == 'reverse':
        alias = settings.parent / 'alias'
        alias.symlink_to(grants.OBSERVER)
        monkeypatch.setattr(grants, 'SCANNER', alias)
    else:
        grants.OBSERVER.unlink()
        if failure == 'hardlink':
            grants.OBSERVER.hardlink_to(grants.SCANNER)
        elif failure == 'symlink':
            grants.OBSERVER.symlink_to(grants.SCANNER)
        else:
            grants.OBSERVER.symlink_to(settings.parent / 'missing')
    with pytest.raises(SystemExit):
        setup.main()


def test_collision_during_login(settings, monkeypatch):
    grants.OBSERVER.unlink()

    def flow(*args, token_write_func, **kwargs):
        grants.OBSERVER.symlink_to(grants.SCANNER)
        token_write_func({'token': {'access_token': 'PRIVATE-new', 'expires_at': time.time()+600}})

    monkeypatch.setattr(auth, 'client_from_login_flow', flow)
    with pytest.raises(SystemExit):
        setup.main()
    assert grants.OBSERVER.is_symlink()
