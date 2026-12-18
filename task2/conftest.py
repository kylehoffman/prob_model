"""Task 2 is an offline suite. Never fall through to a provider or browser."""
import json
import socket
import time
import webbrowser

import pytest
from schwab import auth

from . import grants, observer_setup


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail('Unexpected external operation')

    for name in ('connect', 'connect_ex', 'bind'):
        monkeypatch.setattr(socket.socket, name, blocked)
    monkeypatch.setattr(socket, 'getaddrinfo', blocked)
    monkeypatch.setattr(webbrowser, 'get', blocked)
    monkeypatch.setattr(webbrowser, 'open', blocked)
    monkeypatch.setattr(auth, 'client_from_login_flow', blocked)


@pytest.fixture
def local_grants(monkeypatch, tmp_path):
    root = tmp_path.resolve()
    monkeypatch.setattr(grants, 'SCANNER', root / 'schwab_token.json')
    monkeypatch.setattr(grants, 'OBSERVER', root / 'prob_model_schwab_token.json')
    monkeypatch.setattr(observer_setup, 'SETTINGS', root / '.env.schwab-observer')

    def write(path, access, expiry=None):
        expiry = time.time()+600 if expiry is None else expiry
        path.write_text(json.dumps({'token': {'access_token': access, 'expires_at': expiry}}))
        path.chmod(0o600)

    write(grants.SCANNER, 'PRIVATE-market')
    write(grants.OBSERVER, 'PRIVATE-stream')
    return write
