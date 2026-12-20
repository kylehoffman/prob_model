"""Synthetic sockets only, including a legacy protocol over an in-memory transport."""
import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from websockets.frames import Close, CloseCode, Frame, OP_CLOSE

from . import pilot, shutdown


def socket(**kwargs):
    sock = SimpleNamespace(closed=False, close_code=1000, close_reason='PRIVATE-reason',
                           close=AsyncMock(), transport=SimpleNamespace(abort=Mock()))
    vars(sock).update(kwargs)
    return sock


def check(sock, budget=.06):
    async def run():
        client = SimpleNamespace(_socket=sock, logout=AsyncMock())
        before = asyncio.all_tasks()
        r = await shutdown.cleanup(client, budget)
        assert r == await shutdown.cleanup(client, budget)
        client.logout.assert_not_called()
        assert asyncio.all_tasks() == before
        assert 'PRIVATE' not in json.dumps(r)
        return r

    return asyncio.run(run())


def test_missing_socket():
    r = check(None)
    assert r['cleanup'] == 'not_needed' and r['cleanup_reason'] == 'no_socket'
    assert r['local_closed'] is r['socket_close_code'] is None
    assert not r['abort_attempted']


@pytest.mark.parametrize('already', [False, True])
@pytest.mark.parametrize('code,reason', [
    (1000, 'normal'), (1001, 'normal'), (CloseCode.NORMAL_CLOSURE, 'normal'),
    (CloseCode.ABNORMAL_CLOSURE, 'unexpected_code'), (4003, 'unexpected_code'),
    (None, 'missing_code'), (1005, 'missing_code'), (True, 'missing_code'),
    ('1000', 'missing_code'), ('PRIVATE', 'missing_code'), (1234567890, 'missing_code')])
def test_codes_and_repeat(already, code, reason):
    sock = socket(closed=already, close_code=code)
    sock.close.side_effect = lambda: setattr(sock, 'closed', True)
    r = check(sock)
    assert r['cleanup_reason'] == reason and r['local_closed'] is True
    assert r['cleanup'] == ('closed' if reason == 'normal' else 'failed')
    expected = int(code) if isinstance(code, int) and 1000 <= code <= 4999 else None
    assert r['socket_close_code'] == expected and sock.close.await_count == int(not already)
    assert r['abort_result'] == 'not_needed'
    sock.transport.abort.assert_not_called()


@pytest.mark.parametrize('outcome', ['open', 'confirmed', 'raises', 'absent', 'cancel'])
def test_abort_is_not_closure(outcome):
    sock = socket()
    if outcome == 'absent':
        del sock.transport
    elif outcome == 'raises':
        sock.transport.abort.side_effect = OSError('PRIVATE-abort')
    elif outcome == 'confirmed':
        sock.wait_closed = AsyncMock(side_effect=lambda: setattr(sock, 'closed', True))
    elif outcome == 'cancel':
        sock.transport.abort.side_effect = asyncio.CancelledError('PRIVATE-abort')
    r = check(sock)
    assert r['cleanup'] == 'failed' and r['local_closed'] == (outcome == 'confirmed')
    assert r['cleanup_reason'] == {'raises': 'exception', 'cancel': 'cancelled'}.get(
        outcome, 'still_open')
    assert r['abort_result'] == {'absent': 'unavailable', 'raises': 'exception',
                                 'cancel': 'exception'}.get(outcome, 'returned')
    assert r['abort_attempted'] == (outcome != 'absent')
    sock.close.assert_awaited_once()
    if outcome != 'absent':
        sock.transport.abort.assert_called_once()


@pytest.mark.parametrize('field', ['closed', 'close_code', 'transport', '_socket'])
def test_unreadable_state(field):
    def broken(self):
        raise RuntimeError('PRIVATE-state')

    class Broken(SimpleNamespace):
        pass

    setattr(Broken, field, property(broken))
    sock = Broken(**vars(socket()))
    if field == '_socket':
        r = asyncio.run(shutdown.cleanup(sock))
    else:
        if field == 'close_code':
            sock.closed = True
        r = check(sock)
    assert r['cleanup'] == 'failed' and r['cleanup_reason'] == 'exception'
    assert 'PRIVATE' not in json.dumps(r)
    if field in ('closed', '_socket'):
        assert r['local_closed'] is None
    if field == 'close_code':
        assert r['socket_close_code'] is None and not r['abort_attempted']


@pytest.mark.parametrize('error,reason', [
    (asyncio.CancelledError, 'cancelled'), (TimeoutError, 'timeout'), (OSError, 'exception')])
def test_error_after_confirmed_closure(error, reason):
    sock = socket()

    async def close():
        sock.closed = True
        raise error('PRIVATE-cleanup')

    sock.close.side_effect = close
    r = check(sock)
    assert r['cleanup'] == 'failed' and r['cleanup_reason'] == reason
    assert r['local_closed'] and not r['abort_attempted']


@pytest.mark.parametrize('swallow', [False, True])
def test_shared_deadline_even_if_cancel_consumed(swallow):
    sock = socket()

    async def block():
        await asyncio.Future()

    async def close():
        try:
            await block()
        except asyncio.CancelledError:
            if not swallow:
                raise
            await block()  # Equivalent to the second shielded wait in legacy close.

    sock.close.side_effect = close
    sock.wait_closed = AsyncMock(side_effect=block)
    r = check(sock, budget=.12)
    assert r['cleanup'] == 'failed' and r['cleanup_reason'] == 'timeout'
    assert r['local_closed'] is False and .11 <= r['cleanup_s'] < .21
    assert sock.close_timeout <= .02 and sock.wait_closed.await_count == int(not swallow)
    sock.transport.abort.assert_called_once()
    sock.close.assert_awaited_once()


def test_no_fresh_budget_after_slow_close(monkeypatch):
    async def run():
        loop = asyncio.get_running_loop()
        now = loop.time()
        sock = socket(wait_closed=AsyncMock())

        async def close():
            nonlocal now
            now += 6

        sock.close.side_effect = close
        with monkeypatch.context() as patch:
            patch.setattr(loop, 'time', lambda: now)
            r = await shutdown.cleanup(SimpleNamespace(_socket=sock), budget=60)
        assert r['cleanup_reason'] == 'timeout' and r['cleanup_s'] == 6
        sock.transport.abort.assert_called_once()
        sock.wait_closed.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize('unknown', [None, 1, 'PRIVATE-state'])
def test_unknown_state_is_not_confirmation(unknown):
    sock = socket(closed=unknown)
    r = check(sock)
    assert r['cleanup_reason'] == 'unknown_state' and r['local_closed'] is None
    assert r['cleanup'] == 'failed' and r['abort_attempted']


def test_caller_cancel_swallowed_after_normal_close():
    sock = socket()

    async def close():
        asyncio.current_task().cancel()
        try:
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            sock.closed = True

    sock.close.side_effect = close
    r = check(sock)
    assert r['cleanup_reason'] == 'cancelled' and r['cleanup'] == 'failed'
    assert r['local_closed'] and r['socket_close_code'] == 1000


def test_overlapping_cleanup_does_not_close_twice_or_touch_another_client():
    async def run():
        a, b = socket(), socket()
        client = SimpleNamespace(_socket=a)
        other = SimpleNamespace(_socket=b)

        async def close():
            again = await shutdown.cleanup(client)
            assert again['cleanup_reason'] == 'in_progress'
            assert other._socket is b
            b.close.assert_not_called()
            b.transport.abort.assert_not_called()
            a.closed = True

        a.close.side_effect = close
        result = await shutdown.cleanup(client, budget=60)
        assert result['cleanup'] == 'closed' and a.close_timeout <= 1
        a.close.assert_awaited_once()
        assert (await shutdown.cleanup(other))['cleanup'] == 'failed'
        b.close.assert_awaited_once()

    asyncio.run(run())


@pytest.mark.parametrize('mode,reason,code,abort', [
    ('normal', 'normal', 1000, False), ('no_reply', 'timeout', 1006, False),
    ('slow_tcp', 'timeout', 1000, False), ('forced', 'timeout', 1000, True),
    ('cancel', 'cancelled', 1006, False), ('write_error', 'exception', 1006, True)])
def test_installed_legacy_protocol(mode, reason, code, abort):
    async def run():
        before = asyncio.all_tasks()
        protocol = pilot._NoRedirect(ping_interval=None)
        transport = Mock()
        transport.is_closing.return_value = False
        transport.can_write_eof.return_value = False
        protocol.connection_made(transport)
        protocol.connection_open()
        if mode == 'write_error':
            transport.write.side_effect = OSError('PRIVATE-write')
        elif mode == 'cancel':
            asyncio.get_running_loop().call_soon(asyncio.current_task().cancel)
        elif mode != 'no_reply':
            payload = Close(1000, 'PRIVATE-peer').serialize()
            protocol.data_received(Frame(OP_CLOSE, payload).serialize(mask=False))
        if mode in ('forced', 'write_error'):
            transport.abort.side_effect = lambda: protocol.connection_lost(None)
        elif mode == 'slow_tcp':
            transport.close.side_effect = lambda: protocol.connection_lost(None)
        else:
            protocol.transfer_data_task.add_done_callback(lambda _: protocol.connection_lost(None))

        r = await shutdown.cleanup(SimpleNamespace(_socket=protocol), budget=.24)
        assert r['cleanup_reason'] == reason and r['local_closed'] is True
        assert r['cleanup'] == ('closed' if reason == 'normal' else 'failed')
        assert r['socket_close_code'] == code and 'PRIVATE' not in json.dumps(r)
        assert transport.abort.call_count == int(abort) and r['abort_attempted'] == abort
        assert r['cleanup_s'] < .24 and asyncio.all_tasks() == before

    asyncio.run(run())
