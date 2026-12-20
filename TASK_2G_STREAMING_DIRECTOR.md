# Task 2G · One-minute Schwab streaming check

**Agent — Astra in Codex, Director, High effort.** Work from `/Users/kyle/Documents/trading/orbScanner`. Prepare and test the diagnostic offline immediately. Run at most one live session only after the conditions below are met. Return a short decision to Kyle.

## Purpose

Can the new Accounts and Trading Production app log into the Schwab streamer, subscribe to both equity services and deliver usable observations before Monday’s opening pilot? Task 2F obtained HTTP 200 on the preferences route and stopped at the headers. Metadata, socket login and both subscriptions remain unverified. The previous one-request permissions are spent.

Read [the 2F decision](task2/DIRECTOR_2F_2026-12-18.md), [operator instructions](task2/REPORT_2F.md), [pilot](task2/pilot.py), [grant checks](task2/grants.py), [adapter](task2/adapters.py) and [mock startup tests](task2/test_startup.py). This diagnostic earns no Gate A credit. It is separate from [Priority 11C](priority11/integration/REPORT.md).

## Before any network action

- Confirm Kyle has explicitly authorized this single live test and confirmed exclusive Schwab API streamer access for its full duration. Accept a launch message that already gives both confirmations. This file alone grants neither. If missing, ask once after offline preparation. Do not probe for exclusivity or displace another session.
- Target Friday, December 18, 2026 during regular trading. Check ET and the exchange schedule again immediately before launch. Require at least three minutes before the scheduled close, accounting for early closes. If missed, return offline readiness and leave Monday’s pilot intact. Do not schedule a retry or move to extended hours.
- Use only the Mac observer grant via `grants.observer()`. Require at least 180 seconds of remaining validity at launch. Check existing file protections and expiry locally without printing any token data. If stale, Kyle can explicitly renew through the [2F observer setup](task2/REPORT_2F.md) before the attempt. No automatic refresh or scanner grant changes.
- The live permission must cover the one preferences GET inherent in SDK login, one socket and one subscription per service for **SPY only**. Skip the standalone preferences check. No scanner, VM, browser automation, price-history queries, Alpaca, SEC, account reads, orders, predictions, keyboard capture or data export.

## Implement a separate command

Add `prob_model/task2/stream_check.py` and offline tests in `task2/test_stream_check.py`. Default invocation is local only. Require both explicit flags below for live mode. Do not invoke the morning pilot, bypass its date guard or modify scanner behavior.

1. Reuse the existing observer-only StreamAccess, ObserverStream, TLS and destination checks, redirect rejection, logging suppression, startup diagnostics and pilot field set. Use normal SDK login once. Stop on unexpected metadata or destination. Never substitute another grant.
2. Register handlers before subscribing. Request LEVELONE_EQUITIES then CHART_EQUITY once each. Track acknowledgments separately from received data. Bound startup to 45 seconds. After the second acknowledgment, collect for at most 60 seconds using a monotonic deadline even if the stream stays silent. Aim to cross a minute boundary. Never extend the test to wait for a bar.
3. Count fresh timestamped trades, changes in cumulative volume, usable chart rows, missing fields, stale or regressing timestamps and disconnects. Use the actual session open for adapter time checks. Separate initial snapshots and quote-only updates from new trades. Check price positivity, time plausibility, bar consistency and volume in memory. Distinguish observed chart rows from proven completed bars. A one-minute sample cannot establish chart timestamp convention or completeness.
4. Close only this process’s socket on success, denial, timeout, exception or cancellation. Bound cleanup and report whether it succeeded. No retries, reconnects or fallback. Emit only allowlisted stages, numeric HTTP status when actually observed, aggregate counts, timing and cleanup state. Never print or retain raw messages, prices, headers, URLs, exception text, credentials, account data or streamer identifiers.
5. Test with synthetic grants and mocked HTTP and sockets. Prove no network by default or with missing flags, stale credentials or out-of-session timing. Cover a successful session, preferences denial, bad metadata, login and either subscription failing, silence, missing chart, interrupted capture and cleanup. Assert exact request counts, no retry and no sensitive output.

Run from the scanner root before considering live access.

```sh
TZ=America/New_York date
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.stream_check
```

Only once, after all checks and confirmations, use the following proposed CLI.

```sh
.venv/bin/python -B -m prob_model.task2.stream_check --live-check --exclusive-stream
```

## Return and stop

Write `prob_model/task2/REPORT_2G.md`. Include offline test results, whether the authorized attempt ran, ET window, last successful stage, sanitized failure status, evidence by service, elapsed time and cleanup. Report any missing permission or timing obstacle.

- **Connectivity verified** requires validated metadata, successful login, both acknowledgments and clean closure. Report usable trades and chart evidence separately.
- **Data inconclusive** applies if a service acknowledges but its usable updates are missing or uncertain. A missing one-minute bar alone does not prove denial.
- **Blocked** applies to failed startup, access denial or unsafe cleanup. Stop and identify the narrowest next investigation. No additional request.

Return a Monday readiness recommendation. Even a successful check cannot validate opening-range reconstruction, SIP agreement, five-morning coverage or trading performance. Do not start a full pilot or change the model gates.
