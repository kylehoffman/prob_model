# Task 2F · Dual-app Schwab observer · Offline return

**Hold live access for director review. Gate A remains 0/5 usable paired mornings.** Task 2C's original HTTP status is unknown. The separate Task 2E preferences GET returned 401 at 09:37 ET on December 18. Its authorization is spent. That result does not establish the cause. The new app's approval, callback match, preferences access, metadata, login, both equity subscriptions and feed continuity remain unverified.

No real credentials, browsers, provider requests, VM access or scheduled jobs were used. No pilot dates, feature definitions, expected fixtures, scanner behavior, Priority 6 work or project status changed. The existing Git ignore rule covers `prob_model/`, including the dedicated settings and this local delivery.

## Implementation and limits

| File | Change |
|---|---|
| [pilot.py](pilot.py) | Added explicit `--dual-app`. The scanner client has only minute price history. The observer client supplies preferences, the clock offset and the login bearer. Legacy single-app regression remains available. Both modes validate the socket destination and reject redirects. |
| [grants.py](grants.py) | Checks local files, bearer identity and finite numeric expiry. Dual mode requires distinct grants with more than 60 seconds remaining before any requests. It rereads the observer after baselines and stops on expiry or a changed bearer. |
| [observer_setup.py](observer_setup.py) | Explicit browser setup only. Reads two literal settings from the project, suppresses SDK output and collects one SDK envelope in memory. Validates it before a private atomic install. Existing grants require explicit replacement. |
| [preferences_check.py](preferences_check.py) | Explicit observer-only GET, 15-second HTTP timeout, no redirect, retry or body read. Prints only `startup_stage` and `http_status`. Exits nonzero unless HTTP 200. |
| [conftest.py](conftest.py), [test_dual_app.py](test_dual_app.py), [test_observer_setup.py](test_observer_setup.py), [test_startup.py](test_startup.py) | Offline guards, temporary credentials, simulated browser grant and transport tests, and legacy and dual SDK startup coverage. |

The scanner bearer at `~/.orb_scanner/schwab_token.json` goes only to `GET https://api.schwabapi.com/marketdata/v1/pricehistory` in dual mode. The observer bearer at `~/.orb_scanner/prob_model_schwab_token.json` goes to `GET https://api.schwabapi.com/trader/v1/userPreference` and the same session's ADMIN LOGIN. The scanner retains its own file mode policy. Dual reads require owned, single-link regular files without group or other write access. Observer token and settings must be exactly 0600. Symlinks and shared files fail closed. The diagnostic opens only the observer grant and cannot compare bearer contents across apps. Local checks cannot verify the issuing app or product rights.

**Installed SDK review.** In schwab-py 1.5.1, `StreamClient.login` calls `get_user_preferences()`, uses the first streamer entry and reads `token_metadata.token['access_token']` for the outgoing LOGIN. The adapter validates that entry before returning the buffered response. The only accepted socket URL is `wss://streamer-api.schwab.com/ws`. This is an offline allowlist assumption. Stop for review if actual metadata differs. The installed websockets 16.1.1 legacy connector follows redirects by default. The pilot supplies a protocol that rejects 3xx during the handshake. No SDK limitation prevented separating the grants offline. Recheck the login path, legacy protocol hook and private socket cleanup on SDK upgrades.

The observer uses no refresh-capable client during preflight, diagnosis or capture. Setup uses the SDK browser flow with a custom in-memory writer, discards the returned client and never copies the grant to the VM. `--key-file` goes only to the existing Alpaca history reader. The observation window, delayed SIP timing, strict and current views, dropped-symbol rules and session guard are unchanged.

## Offline verification from the scanner root

```sh
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.fixture | cmp - prob_model/task2/fixture_summary.json
.venv/bin/python -B -m prob_model.task2.fixture --current | cmp - prob_model/task2/fixture_current_2026-12-17.json
```

**147 passed, zero skipped, one warning** in 4.73 seconds. The warning was the installed `websockets.legacy` deprecation. Both comparisons exited 0 with byte-identical output. No expected files were regenerated.

- Default and dual preflights made zero external calls or writes. Invalid files, aliases, duplicate bearers, unsafe modes, missing boards, no eligible symbols, missing exclusivity, out-of-window dates and post-open starts failed closed. An observer reaching the 60-second boundary or changing during baselines stopped before login.
- The installed browser flow ran against a fake callback process, browser, local health check and token exchange. Initial creation and explicit replacement produced 0600 files. Cancellation, SDK failure after callback, invalid grants, sync and replace failures preserved prior bytes. Scanner bytes stayed unchanged. Collision tests included a symlink introduced during login.
- For one simulated symbol, tests verified exactly one scanner baseline GET and one observer preferences GET, the actual serialized SDK LOGIN bearer and metadata, one TLS socket, both subscription field sets and cleanup. No cross-grant retry occurred. Failed preferences made no socket or delayed audit attempt. Malformed HTTP 200 metadata failed before connection at `unknown` with null HTTP status. Handshake and subscription failures retained their own stages. Protocol codes never became HTTP statuses.
- Diagnostic tests covered 200, 302, 401, 403, 429, 500, 503 and transport failure, with exactly one GET each and zero for stale credentials. Tests rejected body reads and checked stdout, stderr and logs for synthetic secret and identifier markers. Unexpected network and browser operations were blocked.

## Operator commands for later authorization only

Run each approved step from `/Users/kyle/Documents/trading/orbScanner` on the Mac. Stop at each review boundary. None of the following steps was executed for this return.

### 1. Director review, app approval and Kyle's explicit browser grant

Kyle first confirms the new Accounts and Trading Production app has the exact callback `https://127.0.0.1:8183`, including the absence of a trailing slash. The scanner keeps port 8182. Use the existing local scanner directory. On first setup only, create the ignored file privately and edit locally without shell history containing values.

```sh
git check-ignore -q prob_model/.env.schwab-observer &&
.venv/bin/python -B -c 'from pathlib import Path; Path("prob_model/.env.schwab-observer").touch(mode=0o600, exist_ok=False)' &&
vim -Nu NONE -i NONE -n prob_model/.env.schwab-observer
```

Enter just `ORB_OBSERVER_SCHWAB_CLIENT_ID` and `ORB_OBSERVER_SCHWAB_CLIENT_SECRET`, each once on its own line as an unquoted `NAME=value`. Keep the file at 0600. Never paste credentials, authorization links or browser redirects into reports or chat. Once the exact callback and settings are confirmed, Kyle initiates the local browser grant.

```sh
.venv/bin/python -B -m prob_model.task2.observer_setup --authorize
```

The SDK opens the browser immediately and uses a local self-signed callback. Verify the expected loopback origin and path before proceeding. Cancel on any mismatch.

**Renewal timing.** Check both short-lived bearers shortly before the diagnostic and again after the scheduled board, immediately before any authorized observation. Allow time for baseline loading and a fresh login before 09:30 ET. A grant obtained during an earlier review can expire before launch. Use the actual stored expiry. No in-session renewal or automatic restart is available.

For a stale observer, Kyle explicitly repeats the browser flow when authorized to replace the grant, then reruns local preflight.

```sh
.venv/bin/python -B -m prob_model.task2.observer_setup --authorize --replace
```

For a stale scanner, allow normal authorized scanner authentication or refresh to complete. Only if a new scanner grant is required and authorized, Kyle uses the existing scanner flow in its own subshell. Suppress its SDK output. This step never supplies settings to the observer.

```sh
(set -a && source .env && set +a && .venv/bin/orb-scan auth) >/dev/null 2>&1
```

### 2. Local preflight, then separate authorization for one diagnostic

```sh
TZ=America/New_York date
.venv/bin/python -B -m prob_model.task2.pilot --dual-app
```

Resolve local grant failures first. A board is required for observation. Only after separate permission for one preferences GET, run once and return its two-field result to the director.

```sh
.venv/bin/python -B -m prob_model.task2.preferences_check --check-preferences
```

**Stop for review even on 200.** HTTP 200 establishes route access at that instant only. Any other status or null requires review without a retry, alternate product or socket probe.

### 3. Separate session authorization and confirmed exclusive streamer access

Only after review and explicit authorization for the live session and delayed comparison, confirm exclusive access with Kyle for the entire window. The remaining guarded mornings are December 21–23, 2026. Verify ET, independent clock synchronization, today's earliest valid Schwab board before 09:20, eligible symbols, positive ATRs and exclusions. Rerun local preflight after the scheduled scan and after any renewal. Check the historical key file without displaying it.

```sh
TZ=America/New_York date
test -r prob_model/key.txt && .venv/bin/python -B -m prob_model.task2.pilot --dual-app
```

With all checks satisfied, aim for 09:05 ET and allow both subscriptions to finish before 09:30. Run once in a persistent foreground session. Keep the Mac awake through the delayed comparison after 10:45 ET.

```sh
.venv/bin/python -Bu -m prob_model.task2.pilot --dual-app --observe --exclusive-stream --key-file prob_model/key.txt
```

Use the aggregate `startup_completed` list to distinguish validated metadata, socket login, LEVELONE_EQUITIES and CHART_EQUITY acknowledgments. The connection summary prints after capture returns. Check subscription lead and continuity separately. On denial, report the sanitized failing stage and status, stop and seek Schwab clarification before changing architecture. Preserve permitted aggregates only. Login alone earns no paired morning.
