# Task 2F · Primary implementer · Dual-app Schwab observer

**Owner** — Astra in Codex, high effort. **Start now, offline only.** Return the implementation and evidence to the director. No credentials or app approval are needed to do this assignment.

## Why we are splitting access

On December 18, Task 2C stopped before the socket opened. Its HTTP status is unknown. Task 2D added sanitized diagnostics. At 09:37 ET, Task 2E used its one authorized preferences GET with a locally fresh Market Data Production token and received 401. That authorization is spent. The product assignment is a plausible explanation. The 401 alone cannot establish the cause.

Kyle confirmed that the scanner app has Market Data Production only. The portal blocked adding a second app with that product. He submitted a separate Accounts and Trading Production app. Approval, usable streamer metadata, WebSocket login and both equity subscriptions remain unverified. Treat each as a separate question. **Gate A remains at 0/5 usable mornings.**

Read [current status](PROJECT_STATUS.md), [the 2C decision](task2/DIRECTOR_2C_2026-12-18.md), [2D results](task2/REPORT_2D.md), [pilot](task2/pilot.py), [startup tests](task2/test_startup.py), [contract](CONTRACT.md) and [validation](VALIDATION.md). Use the [first morning runbook](TASK_2C_FIRST_MORNING.md) for operational constraints only. Its old single-app launch instructions do not authorize a run.

## Required routing

Today the pilot passes the same ReadOnly instance to baseline collection and capture. Split that boundary explicitly. Give each client only the operations it needs. Verify the installed schwab-py StreamClient login path locally.

| Purpose | Identity and allowed operation |
|---|---|
| Minute volume baselines | Existing scanner Market Data token, GET /marketdata/v1/pricehistory only |
| Streamer setup | New Accounts and Trading token, GET /trader/v1/userPreference only |
| Stream session | Use the same new token for ADMIN LOGIN with metadata returned under that grant. Subscribe to LEVELONE_EQUITIES and CHART_EQUITY under the same session. Keep current fields and cleanup. |
| Delayed SIP comparison | Existing Alpaca flow and timing, unchanged. Keep --key-file specific to the historical provider. |

The SDK reads the login bearer via token_metadata.token['access_token']. Test the actual outgoing mocked login message. Keep the preferences clock offset attached to capture. Use only the expected secure Schwab destinations. Never send one app's token through the other client's routes or combine grants within a login. No product fallback, token swapping, or probing other services on failure. No accounts, balances, positions, transactions, order interfaces or trading.

## Implementation boundaries

1. Work under `prob_model/task2/`. Preserve existing local changes, Task 2D diagnostics and legacy single-app behavior for regression. Add explicit `--dual-app` mode to the pilot. Without `--observe`, run only local checks. With it, retain the exclusive-stream flag, valid board, eligible symbols, ET session and pre-open guards. No new default network path.
2. Read the scanner bearer from `~/.orb_scanner/schwab_token.json` and the new bearer from `~/.orb_scanner/prob_model_schwab_token.json`. Keep scanner authentication, refresh, VM copy and scheduled jobs untouched. Check both independently before any dual-app observation requests. Require nonempty distinct tokens with valid finite expiry more than 60 seconds ahead. Recheck the stream token after baseline work before login. Fail closed with role-specific safe errors. Reject aliased paths, identical files or identical bearers. Expiry alone cannot establish product access.
3. Implement a separate, explicitly invoked local OAuth setup helper for the new app only. Use the installed SDK's supported interactive flow. Proposed callback is `https://127.0.0.1:8183`. Kyle must confirm an exact portal match before real use. Preserve the scanner callback. Read only the two named settings below from the dedicated Git-ignored file `prob_model/.env.schwab-observer` during explicit setup. Resolve it from the project path. Do not load the scanner environment or fall back to generic keys. Reject missing, blank or duplicate fields. No real credential file creation in this task.

   ```dotenv
   ORB_OBSERVER_SCHWAB_CLIENT_ID=<new app key>
   ORB_OBSERVER_SCHWAB_CLIENT_SECRET=<new app secret>
   ```

4. Require private owner-only settings and observer token files (0600). Protect against symlinks and path collisions before any write. Write a validated grant atomically to the dedicated observer token path only. Preserve the previous token on cancellation or failure. Require explicit intent to replace an existing grant. Never copy it to the VM. Observer preflight, diagnosis and capture must never launch OAuth, refresh or persist tokens. Keep imports side-effect free.
5. Provide a separate explicit preferences-only diagnostic for later authorization. Read only the fresh observer token. At most one GET, bounded timeout, no redirects, retries, response persistence or body output. Emit only the preferences stage and numeric HTTP status or null. Stop there even on 200. No baseline, socket, audit or refresh. Keep this separate from a normal SDK login.
6. Preserve existing startup failure attribution, dropped-symbol accounting, in-memory handling, comparison timing, strict and current feature semantics and date guard. No new subscriptions, raw packet retention, new pilot dates or changes to Priority 6. Suppress SDK and HTTP logging and sanitize exceptions. Never expose keys, tokens, OAuth codes, redirected URLs, response bodies, streamer identifiers or account details in console output, logs, reports or test artifacts.

## Acceptance evidence

Use temporary files, distinct fake credentials and mocked HTTP, browser, OAuth and socket boundaries. Block unexpected network calls. Do not open real key files, token files, browsers or providers. Do not edit the scanner, VM or portal.

- Prove default and dual preflight make zero external calls or writes. Cover missing, malformed, expired, near-expiry, identical and aliased tokens, unsafe permissions and expiry during baseline setup. Test the date and exclusivity guards.
- Demonstrate isolated setup and replacement using fake grants. Check file permissions, rejection of scanner-path collisions, cancellation and failure recovery. Ensure scanner bytes never change.
- Assert exact request counts, destinations and bearer identities across baseline, preferences and mocked SDK login. Exercise both subscriptions, failure of either, and cleanup. A failed route must never retry under the other grant.
- Test diagnostic 200, redirect, 401, 403, 429, 5xx and transport failure. Test malformed 200 metadata during normal SDK login. Preserve 2D stage and status semantics. Check stdout, stderr and logs for synthetic secret and identifier markers.
- Run all Task 2 tests and both byte comparisons from the scanner root. Record the results, including any warnings or skipped checks. Do not regenerate expected fixtures.

```sh
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.fixture | cmp - prob_model/task2/fixture_summary.json
.venv/bin/python -B -m prob_model.task2.fixture --current | cmp - prob_model/task2/fixture_current_2026-12-17.json
```

## Return and stop

Write the implementation report in `task2/REPORT_2F.md` with changed files, test evidence, remaining uncertainties and exact operator commands from the scanner root. Separate commands by authorization boundary. Include setup and renewal timing for both short-lived bearers without altering scanner behavior. Flag any SDK limitation that prevents safe separation.

1. After director review and app approval, Kyle confirms the callback, stores the new credentials locally and explicitly initiates the new browser grant.
2. After local preflight and separate authorization, run the one-request diagnostic and return its sanitized result. A 200 establishes only HTTP access. On any other result, stop for review.
3. Only after review and explicit session authorization with exclusive streamer access, attempt a guarded observation. Verify usable metadata, login and both equity subscriptions separately. On denial, report the failing stage and seek Schwab clarification before changing architecture. A successful login alone earns no paired morning.

The PI stops after offline delivery. Do not execute these operator steps, schedule a run, or change project status to live-ready.
