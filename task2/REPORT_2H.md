# Task 2H · Socket shutdown · Offline director review

**Ready for director review. Gate A remains 0/5 usable paired mornings.** Both callers now report capture and shutdown separately. The full offline suite passed 259 tests and both fixture comparisons matched byte for byte. Live shutdown remains unverified.

The [December 18 record](REPORT_2G.md) remains unchanged. Friday's 60-second capture finished with zero observed disconnects, then cleanup failed. The approximately 58 ms outside startup and capture makes a six-second timeout unlikely. No retained evidence identifies a close code, cause or remote session state. Friday's authorization is spent. No real preflight, credential access, browser, provider call, live socket, VM, schedule or production change occurred in 2H.

## Shutdown decisions

The pilot flushes the connection JSON before the delayed wait or a cleanup-related exit. It includes live counts on a subscribed run with failed cleanup, cancellation or unconfirmed closure. A startup denial retains its stage, available HTTP status and acknowledgment history. A second cleanup failure also sets the pilot's existing `socket_close_failed` flag.

| Evidence | Cleanup and reason | Pilot action and process exit |
|---|---|---|
| No assigned socket | `not_needed / no_socket` | No subscription means no audit. Existing startup-only return is 0. A subscription with no socket evidence stops with 1. |
| Local closure confirmed with 1000 or 1001 and no fault | `closed / normal` | Keep existing eligibility. Exit 0 on ordinary completion. |
| Local closure confirmed, only issue is an unexpected code such as 1006 or 4003 | `failed / unexpected_code` | Keep an otherwise eligible comparison, then exit 1. |
| Local closure confirmed, only issue is absent or unusable code, including 1005 | `failed / missing_code` | Same comparison rule, then exit 1. |
| Open or indeterminate after close | `failed / still_open` or `unknown_state` | Attempt one available local abort. Skip delayed work and exit 1 even if closure is later confirmed. |
| Timeout, exception or internal forced abort | `failed / timeout` or `exception` | Skip delayed work and exit 1, including when the final code is 1000. Abort only if closure remains unconfirmed. |
| Cancellation during startup, capture or cleanup | Capture retains its own outcome. Cleanup cancellation gives `failed / cancelled`. | Stop before delayed work and exit 130. A clean close cannot reverse cancellation. |
| Overlapping cleanup call | `failed / in_progress` for the overlapping call | No second close. Fail closed. A later call returns the completed socket result. |

The existing comparison still requires a recorded subscription and at least one chart bar. The delay remains open plus 75 minutes and one second. No bars means no delayed requests. A startup failure with failed cleanup exits 1 even without a subscription. An exit of 0 by itself cannot establish a successful pilot startup. Read the connection status.

The **2G diagnostic** still returns 0 only for local readiness or a finished capture with clean shutdown. All other outcomes, including cancellation and failed cleanup after a finished capture, return 1. Its original date and authorization limits remain in place.

## Implementation and evidence

| Changed file | Scope |
|---|---|
| [shutdown.py](shutdown.py) | Shared deadline, per-socket result, sanitized state reads, legacy protocol timeout and abort handling, and bounded completion of owned protocol tasks. |
| [pilot.py](pilot.py) | Connect-time close limit, shared cleanup, capture preservation, summary and delayed comparison decisions for both credential modes. |
| [stream_check.py](stream_check.py) | Replaced the diagnostic close helper with the shared routine. Preserved startup, observation timing, counts and exit checks. |
| [test_shutdown.py](test_shutdown.py) | Synthetic socket, clock, cancellation, transport, repeated invocation and installed legacy protocol tests. |
| [test_startup.py](test_startup.py), [test_stream_check.py](test_stream_check.py) | Both callers with synthetic grants, denials, successful capture, failed shutdown, redaction, exact routing, exits and audit decisions. |
| [test_current.py](test_current.py) | The existing simulated successful pilot now supplies a confirmed closed socket with code 1000. No fixture data or expected output changed. |
| [REPORT_2H.md](REPORT_2H.md) | This offline return. |

Tested with Python 3.13.5, schwab-py 1.5.1, websockets 16.1.1, HTTPX 0.28.1 and pytest 9.1.1. No dependency changes.

- The installed SDK assigns its instance's `_socket` after connecting and before ADMIN LOGIN. A login denial can therefore leave an owned socket. The connector handles failed opening handshakes before assignment. Cleanup uses only this client's socket. It issues no logout, retry or reconnect.
- Legacy client close can use five timeout intervals. It can swallow cancellation while awaiting data transfer, shield the connection task and internally abort a transport despite receiving a normal peer code. The protocol hook records unsuccessful waits and shares one abort attempt with the caller. An early write exception also requires settling the protocol's transfer, keepalive and connection tasks.
- The event loop's monotonic deadline covers graceful close, protocol completion and any fallback confirmation. The initial interval is one second. At full scale the routine reserves 50 ms of the six seconds for wakeup and reporting, uses five sixths of the remaining time for graceful close and retains the same absolute limit if cancellation is consumed. No separate close task is launched. Cooperative timers cannot guarantee wall-clock precision if the process is suspended or the event loop blocks.
- Only a literal closed state confirms termination. A returned abort means the method returned. It cannot prove local closure. The reason preserves the first timeout or exception, with cancellation taking priority. The final state and abort fields record the separate outcome. HTTP status never comes from a socket or subscription code.

### Sanitized output and timing

These are measured **synthetic** cleanup fields. The first socket reported an abnormal local close. The second blocked in both close and confirmation.

```json
{"cleanup":"failed","cleanup_reason":"unexpected_code","socket_close_code":1006,"local_closed":true,"abort_attempted":false,"abort_result":"not_needed","cleanup_s":0.000143}
{"cleanup":"failed","cleanup_reason":"timeout","socket_close_code":null,"local_closed":false,"abort_attempted":true,"abort_result":"returned","cleanup_s":5.952244}
```

The full-budget blocked case took 5.952364 seconds around the routine, with one close, one abort, one confirmation wait and no remaining child tasks. Repeating cleanup returned the saved result. Reduced-budget tests also covered a swallowed first cancellation, an exhausted fake clock and an installed protocol that received 1000 but timed out and forced an abort. These examples do not reconstruct Friday's failure.

`local_closed` is true, false or null for unknown. `socket_close_code` accepts numeric socket codes in 1000–4999 or null. The library's 1005 sentinel retains its number. `abort_result` is `not_needed`, `unavailable`, `returned` or `exception`. Synthetic private markers in peer reasons, HTTP and SDK data, close errors, abort errors and logs were checked against captured JSON, stdout, stderr and logs.

## Verification from the scanner root

```sh
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.fixture | cmp - prob_model/task2/fixture_summary.json
.venv/bin/python -B -m prob_model.task2.fixture --current | cmp - prob_model/task2/fixture_current_2026-12-17.json
```

**259 passed in 7.85 seconds**, 75 above the 184-test 2G baseline. Both comparisons exited 0. One existing warning reports the deprecation of `websockets.legacy`. Recheck the SDK's private socket ownership, protocol overrides and task behavior before any future dependency migration. The offline guards remained active. No expected files were regenerated.

## Monday, December 21

1. Require separate observation and delayed comparison authorization and confirmed exclusive access. Follow the [2F operator checks](REPORT_2F.md#3-separate-session-authorization-and-confirmed-exclusive-streamer-access) for ET, clock sync, the eligible pre-open board, distinct fresh grants and the existing session window. Do not repeat the Friday diagnostic.
2. Verify metadata, login and both service acknowledgments, pre-open lead, capture status, counts and gaps independently of shutdown. Retain only permitted aggregates. Check the cleanup reason, numeric code, local state, abort fields, duration and process exit together.
3. A code-only failure can produce comparison output followed by exit 1. Flag it separately for review. If local closure is uncertain, stop without a delayed request, retry, second connection or broad logout. Escalate unresolved session ownership to the director before any further stream use. Even a clean local result cannot establish server-side session release or earn a paired morning by itself.
