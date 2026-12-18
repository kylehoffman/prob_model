# Task 2D · December 18, 2026 · Offline startup diagnosis

**Hold live observation pending access verification and director review.** The [original attempt](REPORT_2C_2026-12-18.md) ended at preferences retrieval before socket initialization. The HTTP status and cause remain unknown. Neither a simulation nor a later request can recover them. Gate A remains at **0/5 usable paired mornings**.

## Changes and offline checks

[The pilot](pilot.py) now reports `startup_failed` with `startup_stage` and a numeric `http_status` or `null`. Stages are `preferences`, `socket_login`, `level_one_subscription`, `chart_subscription` and `unknown`. A failed WebSocket handshake can supply its own HTTP status. An ambiguous failure inside login before a socket is observed stays unknown. Baseline responses, successful preferences reads and stream protocol codes never supply a later failure's HTTP status.

Board exclusions survive startup failure. Only a subscribed capture that reaches the open can add `no_RTH_trade_or_chart`. Baseline handling, event rules and the date guard are unchanged.

All **51 tests passed** with one legacy WebSocket deprecation warning. Both strict and current fixture outputs matched byte for byte. [New tests](test_startup.py) exercised the real read-only adapter and installed streaming client with mocked HTTP and sockets. Each simulated 401, 403, 429, 503 and transport failure made one preferences request, with no socket attempt, retry, delayed audit or raw data in captured output or logs. A simulated 200 exercised later failures and successful subscriptions. No provider calls, real credential access, live retry or scheduling occurred. The December 18 records are unchanged.

## Before Monday, December 21

Kyle and the observer owner should first confirm the authorized app's trader preferences permissions. Local bearer freshness checks only the stored expiry and token presence. Successful market-data reads also leave trader-route access unverified.

**Proposal only, pending separate authorization.** Outside preflight and observation, explicitly opt in to one read-only preferences GET with an existing fresh bearer. Disable logging and redirects, bound the timeout, discard the body and emit only the fixed stage and numeric HTTP status or `null`. Stop without refresh, writes, retries, baseline reads, socket, subscription or audit. Review the result before any authentication or permission change.

A 200 would establish route access at that time only. Actual access, usable streamer preferences, login, subscriptions and feed continuity remain unverified. The director should reassess readiness before December 21. The remaining guarded dates are December 21–23.
