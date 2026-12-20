# Task 2H · Schwab socket shutdown diagnostics and reliability

**Owner — Astra in Codex, Primary Implementer, High effort. Start now, offline only.** Return to the director before the next authorized observation. Work in `prob_model/task2/` from the scanner root. Preserve the existing uncommitted work, including Task 2G.

## What happened

The [December 18 SPY check](task2/REPORT_2G.md) authenticated, subscribed to both equity services and captured 60 seconds with 50 fresh trade observations, two usable chart rows and zero capture disconnects. The process exited 1 because cleanup returned `failed`. Roughly 58 ms remained in the elapsed time after startup and capture. That makes a six-second timeout unlikely. No close code or precise reason was retained. The original cause and remote session state are unknown.

Read [stream_check.py](task2/stream_check.py), [pilot.py](task2/pilot.py), [2F operator notes](task2/REPORT_2F.md), [diagnostic tests](task2/test_stream_check.py), [startup tests](task2/test_startup.py) and [offline guards](task2/conftest.py). Inspect the installed schwab-py and websockets implementations for close behavior, cancellation and socket ownership. Do not upgrade dependencies.

## Deliverables

1. Implement one shared, bounded cleanup routine for both the diagnostic and the morning pilot. A small `task2/shutdown.py` is appropriate. The diagnostic currently collapses every failure into one result. The pilot awaits close without checking the code and can lose the capture summary when close raises.
2. Close only the socket owned by this run. Use a single monotonic cleanup budget of at most six seconds, including any fallback wait. Account for the installed library's internal timeout behavior. Handle missing sockets, sockets already closed, cancellation, failure while reading state and failure during transport abort. Avoid duplicate close calls, orphaned tasks and unbounded awaits. Never reconnect, issue broad logout or disturb another client.
3. Preserve `cleanup` values `not_needed`, `closed` and `failed`. No socket means `not_needed`. Require confirmed local closure and code 1000 or 1001 for the clean path. Preserve any timeout, cancellation, exception or forced abort as a failure. Never count an abnormal or unknown close as clean. Attempt a local transport abort only when necessary and possible. An abort attempt alone cannot establish closure.
4. Add sanitized aggregate fields for a fixed reason category, numeric socket close code or null, local closed state or unknown, abort attempt/result and elapsed cleanup time. Distinguish unexpected code, absent code, still open, timeout, cancellation and exception. Keep HTTP status separate. Never emit free-form close reasons, raw exceptions, peer data, URLs, credentials, account information, headers or packets.
5. Preserve startup stage, subscription evidence, capture status, timing, counts and original failure even if cleanup fails too. Keep 2G's nonzero exit on failed cleanup. In the pilot, emit the sanitized summary before exiting on a cleanup failure. Stop before the delayed audit when local termination is unconfirmed. For confirmed local closure with a non-clean handshake alone, preserve otherwise eligible delayed comparison and surface the cleanup failure separately. Never expand audit eligibility or continue on operator cancellation. Document exit behavior for each case.
6. Leave the dual-app credential routing, OAuth flow, session and exclusivity guards, subscription fields, observation rules, fixtures and model gates unchanged. The Friday diagnostic authorization is spent. No real preflight, token access, provider requests, browser, live socket, VM, scheduling or production changes.

## Acceptance tests

Use fake sockets, transports, clocks and synthetic grants. Exercise both callers, including successful capture followed by cleanup failure and startup denial followed by a second failure during cleanup.

- Test no socket, already closed, 1000, 1001, 1006, missing and unexpected codes, still open, timeout, cancellation, close exception, missing transport, abort exception and repeated cleanup. Assert bounded completion and no retries, leaks or cross-session effects.
- Verify original diagnostics, exit behavior and delayed-audit decisions. Inject synthetic sensitive markers into close reasons and exceptions. Check stdout, stderr, JSON and logs for leaks.
- Run the full Task 2 suite and both byte comparisons from the scanner root. The 2G baseline was 184 passing tests. Do not regenerate expected files.

```sh
cd /Users/kyle/Documents/trading/orbScanner
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.fixture | cmp - prob_model/task2/fixture_summary.json
.venv/bin/python -B -m prob_model.task2.fixture --current | cmp - prob_model/task2/fixture_current_2026-12-17.json
```

## Return and stop

Write `prob_model/task2/REPORT_2H.md` with changed files, tested versions, shutdown decision table, sanitized example output, timing evidence, tests, warnings and remaining uncertainty. Recommend what the operator should check during Monday's next separately authorized session. Distinguish offline coverage from observed live shutdown. Preserve the original 2G report and Gate A at 0/5. Do not initiate another live check. Return for director review.
