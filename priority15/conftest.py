"""Priority 15 is offline. Any network attempt fails the test."""
import socket

import pytest


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail('Unexpected external operation')

    for name in ('connect', 'connect_ex', 'bind'):
        monkeypatch.setattr(socket.socket, name, blocked)
    monkeypatch.setattr(socket, 'getaddrinfo', blocked)
