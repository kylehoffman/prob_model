# Task 2G · SPY streaming check · Friday, December 18, 2026

**SPY streaming worked. Clean shutdown remains unverified.** The one authorized session finished its capture but returned exit code 1 because cleanup failed the diagnostic's acceptance check. Both the one-time observer refresh and streaming authorization are spent. No retry.

The earlier preflight stopped locally on an expired grant. Kyle confirmed exclusive streamer access and subsequently authorized one explicit refresh and the 60-second check. Schwab returned HTTP 200 on the refresh. The observer grant was saved privately and passed the 180-second preflight. The scanner grant was untouched. No automatic refresh was added.

| Boundary | Observed result |
|---|---|
| December 18 ET | Checked 15:06:51.830, both subscriptions acknowledged by 15:06:53.026, ended 15:07:53.086 |
| Startup | Validated streamer metadata, socket login and both subscription acknowledgments in 1.196 s |
| LEVELONE_EQUITIES | 59 rows including one snapshot, 50 fresh trade observations, 3 stale trade timestamps, 57 cumulative volume changes and one quote-only update. No missing fields or timestamp regressions counted. Categories can overlap. |
| CHART_EQUITY | 2 usable rows. No missing fields, staleness or regressions counted. Bar finality remains unverified. |
| Capture | 60.002 s with zero observed disconnects. Total elapsed 61.256 s. |
| Shutdown | Capture finished, cleanup failed, process exited. No follow-up connection. |

The [close routine](stream_check.py) accepts only a closed socket with code 1000 or 1001. It attempts a transport abort if normal closure cannot be confirmed and a transport exists. The diagnostic retained no precise close code or failure category. The roughly 58 ms after startup and capture makes a full six-second cleanup timeout unlikely. Neither a particular remote response nor a lingering server session can be inferred. Do not count this as a clean pass.

**Next offline work.** Distinguish a missing or unexpected close code, exception, timeout and still-open socket. Capture only numeric close status, fixed failure category, transport abort attempt and local closure state. Test these paths with mocks. Review the morning pilot separately because it currently awaits socket close without validating the code. Do not issue a second live probe or broad logout.

## Offline verification

From the scanner root, `TZ=America/New_York date` and the default [command](stream_check.py) checked local timing and readiness. `.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2` passed **184 tests** in 6.47 seconds with one existing WebSocket deprecation warning. Both pilot fixture comparisons matched byte for byte.

The [offline tests](test_stream_check.py) use synthetic grants and the installed SDK with mock HTTP and socket transports. They check exact request counts, observer isolation, missing flags, date and early-close boundaries, expiry, malformed metadata, denials, delayed startup, silence, absent charts, cancellation, disconnects, cleanup failures and output redaction. The diagnostic shares the pilot's metadata validator and field set. Its asynchronous preferences GET keeps SDK login within the 45-second startup deadline. Capture lasts at most 60 seconds after the second acknowledgment, with a separate six-second cleanup limit.

The first level-one row is a snapshot. Subsequent trades require a positive price and an advancing, in-session timestamp no more than one second old. Bid and ask freshness uses two seconds. Chart evidence requires a distinct in-session minute timestamp at most two minutes old, consistent positive OHLC and positive whole volume. These are diagnostic filters. A row cannot establish the chart timestamp convention or prove a completed bar.

## Monday, December 21

Review shutdown handling first. Keep the [guarded dual-app pilot](REPORT_2F.md#3-separate-session-authorization-and-confirmed-exclusive-streamer-access) conditional on fresh grants, a valid pre-open board, separate session and delayed comparison authorization, and exclusive access. SPY access was demonstrated for this session only. No schedule changes. Gate A remains **0/5**. This diagnostic cannot validate opening-range reconstruction, SIP agreement, five-morning coverage or trading performance.
