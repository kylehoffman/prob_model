# Task 2C · Astra · First live observation morning

**Target Friday, December 18, 2026. All times Eastern.** Start preparation around 08:35. After the scheduled board appears, aim to launch by 09:05. The runner must finish subscribing before 09:30. Stay with the process through the delayed comparison after 10:45 and return one dated report to the director.

December 17 had already closed when this handoff was issued. Afternoon preflight found a valid 08:50 board but cannot reconstruct that morning’s receipt times. No live observation was made by the director.

## Assignment

Compare Schwab observations with delayed historical SIP on the same symbols and decision instants. Determine whether current side, breakout extension and volume features remain measurable when crossing history becomes uncertain. Preserve both arms. This is one observation session, with synthetic grid requests only. No real keyboard capture, orders, predictions, training, raw packet storage, new scheduled jobs or changes to scanner behavior.

Read the [director review](task2/DIRECTOR_2B.md), [offline return](task2/REPORT_2B_2026-12-17.md), [contract](CONTRACT.md) and [Gate A](VALIDATION.md). The [original handoff](TASK_2B_PRIMARY.md) covers the wider pilot. Stop after the first morning for review.

## Before opening a stream

1. Check the Eastern date and clock, including independent clock synchronization. Keep the Mac awake and online through completion. If December 18 was missed, the remaining dates allowed by the runner are December 21, 22 and 23. Record the missed date. Never backdate a run or override the guard. If no dates remain, propose replacement dates to the director.
2. Run from the scanner root. The default pilot command is a local check only.

```sh
cd /Users/kyle/Documents/trading/orbScanner
TZ=America/New_York date
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.pilot
```

3. After the normal scheduled scan, rerun preflight. Verify today's earliest valid Schwab CSV before 09:20, at least one eligible symbol, positive ATR and any dropped names. Confirm the actual board and feed in the output even if the command exits successfully. Check that the local Alpaca key file is readable without displaying it.
4. Check bearer freshness again immediately before launch. If expired, let the usual authorized scanner authentication complete. If a new grant is required, Kyle completes the standard browser flow below from the scanner root. Never expose credentials or callback URLs. Do not add automatic refresh to the observer. Rerun preflight after authentication.

```sh
set -a && source .env && set +a
.venv/bin/orb-scan auth
```

5. **Confirm exclusive Schwab streamer availability with Kyle** for the full observation window and verify permissions for the live observation and delayed comparison. An existing confirmation covering this session suffices. File checks and token freshness cannot establish exclusivity. If uncertain, ask Kyle before launching. Do not open a test stream, displace another client or interrupt trading.

## Run once

Only after the above checks pass, with time for baseline loading and login, run the following in a persistent foreground session. The exclusive flag asserts that access has already been confirmed. Keep the same session alive and monitor it through exit. The runner can be quiet for an hour.

```sh
.venv/bin/python -Bu -m prob_model.task2.pilot --observe --exclusive-stream --key-file prob_model/key.txt
```

- Verify subscription before 09:30 from the connection summary. Observe the 09:30–09:35 opening range and the 09:35–10:30 grid. Allow the post-10:45 delayed SIP requests to finish. Do not stop at 10:30.
- The CLI prints aggregates to stdout. Preserve only permitted aggregates and sanitized errors. Do not record raw responses, secrets or authentication logs.
- If prerequisites fail, report the blocker. If login is late, a stream drops, the clock jumps or the reference fails, retain available evidence and classify the session accordingly. No automatic restart, fabricated packets, late backfill or substitution of final bars for live receipt times.

## Return to the director

Write **prob_model/task2/REPORT_2C_YYYY-MM-DD.md** using the actual session date. Include the following even for a failed attempt, marking unavailable measurements explicitly.

- **Session status** — missed, startup failed, partial, live only or usable paired. Include board filename, eligible and dropped symbols, pre-open lead, message gaps, clock checks, continuity, baseline failures and reference failures.
- **Feed sanity** — first chart timestamp relative to a known minute, sequence increments, jumps, repeats, missing fields, revisions, first five accepted bar lags, range lock, trade and bid/ask lag, future timestamps and any unresolved convention. Verify the start-stamp assumption before interpreting results.
- **Coverage** — per symbol and arm, give request counts, outside, inside, stale, unknown, incomplete range and missing-input counts. Show first suppression minute for each observed cause. Separate strict from current coverage, unknown history, VWAP, opening and minute RVOL, RVOL change and spread. The complete synthetic grid has 3,300 instants per symbol. Genuine presses remain zero.
- **Agreement** — compare native, fixed, delayed and sampled arms. Include one-sided eligibility, opposite sides, same-side pair counts, median and p95 absolute extension error in R, VWAP and RVOL errors, and change-sign mismatch with its own denominator. Keep the later minute diagnostic separate. Do not treat seconds as independent sessions.
- **Recommendation** — identify any issue that must be fixed before a second morning. A connected socket alone cannot establish usability. Report what remains unverified and stop for director review.
