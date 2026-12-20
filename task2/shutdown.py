"""One local shutdown per observer socket. Never log protocol or exception text."""
import asyncio

from websockets.frames import CloseCode
from websockets.legacy.client import WebSocketClientProtocol

BUDGET = 6
# Legacy clients can spend five close_timeout intervals in close(). Bound these
# from connect time, including when a peer starts closing before capture ends.
INTERVAL = BUDGET / 6
ERRORS = (Exception, asyncio.CancelledError, KeyboardInterrupt)


class _Shutdown:
    def __init__(self):
        self.reason = None
        self.abort_result = 'not_needed'
        self.result = None
        self.running = False

    def error(self, exc):
        if isinstance(exc, (asyncio.CancelledError, KeyboardInterrupt)):
            self.reason = 'cancelled'
        elif self.reason not in ('cancelled', 'timeout', 'exception'):
            self.reason = 'timeout' if isinstance(exc, TimeoutError) else 'exception'

    def read(self, obj, name):
        try:
            return getattr(obj, name, None)
        except ERRORS as exc:
            self.error(exc)
            return None

    def closed(self, sock):
        state = self.read(sock, 'closed')
        return state if type(state) is bool else None

    def abort(self, sock):
        if self.abort_result != 'not_needed' or self.closed(sock) is True:
            return
        abort = self.read(self.read(sock, 'transport'), 'abort')
        if not callable(abort):
            self.abort_result = 'unavailable'
            return
        try:
            abort()
            self.abort_result = 'returned'
        except ERRORS as exc:
            self.abort_result = 'exception'
            self.error(exc)

    async def finish(self, sock, until):
        if self.closed(sock) is True:
            return
        # Run inline. Legacy close can swallow a cancellation while awaiting
        # transfer_data, then shield close_connection. Keep the final deadline
        # active across both that second wait and any abort confirmation.
        loop = asyncio.get_running_loop()
        interval = max(0, until - loop.time()) / 6
        graceful = asyncio.timeout_at(until - interval)
        try:
            async with asyncio.timeout_at(until), graceful:
                sock.close_timeout = interval
                await sock.close()
                await asyncio.sleep(0)  # Deliver any pending caller cancellation.
        except ERRORS as exc:
            self.error(exc)
        if graceful.expired() or loop.time() >= until:
            self.error(TimeoutError())
        closed = self.closed(sock)
        if closed is not True:
            self.reason = self.reason or ('still_open' if closed is False else 'unknown_state')
            self.abort(sock)

    def summary(self, sock, elapsed):
        closed = self.closed(sock)
        code = self.read(sock, 'close_code')
        if type(code) not in (int, CloseCode) or not 1000 <= code <= 4999:
            code = None
        else:
            code = int(code)
        if self.reason:
            reason = self.reason
        elif sock is None:
            reason = 'no_socket'
        elif closed is not True:
            reason = 'still_open' if closed is False else 'unknown_state'
        elif code is None or code == 1005:
            reason = 'missing_code'
        elif code not in (1000, 1001):
            reason = 'unexpected_code'
        else:
            reason = 'normal'
        status = {'no_socket': 'not_needed', 'normal': 'closed'}.get(reason, 'failed')
        return dict(cleanup=status, cleanup_reason=reason, socket_close_code=code,
                    local_closed=closed, abort_attempted=self.abort_result in ('returned', 'exception'),
                    abort_result=self.abort_result, cleanup_s=round(elapsed, 6))


class ObserverProtocol(WebSocketClientProtocol):
    """Expose legacy timeouts and internal aborts even with a normal peer code."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._observer_shutdown = _Shutdown()

    async def settle(self, until):
        # A write error can bypass close()'s transfer and shielded waits. End
        # only this protocol's workers. close_connection cancels keepalive.
        tasks = (self.transfer_data_task, self.keepalive_ping_task, self.close_connection_task)
        if not all(t.done() for t in tasks):
            self.close_timeout = 0
            self.transfer_data_task.cancel()
            _, pending = await asyncio.wait(tasks, timeout=max(0, until - self.loop.time()))
            if pending:
                self._observer_shutdown.error(TimeoutError())
                for task in pending:
                    task.cancel()
        for task in tasks:
            if task.done() and not task.cancelled() and task.exception() is not None:
                self._observer_shutdown.error(task.exception())
        # Legacy close consumes the timeout that cancelled transfer_data.
        if isinstance(self.transfer_data_exc, asyncio.CancelledError):
            self._observer_shutdown.error(TimeoutError())

    async def wait_for_connection_lost(self):
        lost = await super().wait_for_connection_lost()
        if not lost:
            self._observer_shutdown.error(TimeoutError())
        return lost

    async def close_transport(self):
        # Same sequence as websockets.legacy 16.1.1, sharing the one abort
        # attempt with our outer deadline instead of silently forcing closure.
        if self.connection_lost_waiter.done() and self.transport.is_closing():
            return
        self.transport.close()
        if not await self.wait_for_connection_lost():
            self._observer_shutdown.abort(self)
            await self.wait_for_connection_lost()


def no_socket():
    return _Shutdown().summary(None, 0)


async def cleanup(client, budget=BUDGET):
    loop = asyncio.get_running_loop()
    began = loop.time()
    task = asyncio.current_task()
    initial = task.cancelling()
    state = _Shutdown()
    sock = state.read(client, '_socket')
    if sock is None:
        return state.summary(None, 0)
    try:
        previous = getattr(sock, '_observer_shutdown', None)
        if isinstance(previous, _Shutdown):
            state = previous
        else:
            sock._observer_shutdown = state
        if state.result is not None:
            return state.result.copy()
        if state.running:
            return dict(no_socket(), cleanup='failed', cleanup_reason='in_progress')
        state.running = True
        # Leave 50 ms at full scale for event loop wakeup and reporting.
        until = began + min(budget, BUDGET - .05)
        await state.finish(sock, until)
        if isinstance(sock, ObserverProtocol):
            await sock.settle(until)
        if state.closed(sock) is not True and loop.time() < until:
            wait = state.read(sock, 'wait_closed')
            if callable(wait):
                async with asyncio.timeout_at(until):
                    await wait()
    except ERRORS as exc:
        state.error(exc)
        state.abort(sock)
    if task.cancelling() > initial:
        state.reason = 'cancelled'
    state.result = state.summary(sock, loop.time() - began)
    return state.result.copy()
