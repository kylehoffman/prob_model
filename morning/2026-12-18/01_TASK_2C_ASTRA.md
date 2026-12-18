# Friday December 18 · Astra · First paired observation

**Launch this agent first.** All times are Eastern. Own one live observer only. Read [Task 2C](../../TASK_2C_FIRST_MORNING.md) for the full assignment and report fields and [the offline review](../../task2/DIRECTOR_2B.md) for interpretation. Work from the parent scanner checkout. Stay with the run through its delayed audit and return the report. No other agent may start a stream.

## Before the board

At 08:37 the Mac preflight found no December 18 CSV and an expired or nearly expired bearer. The scanner normally runs on the VM at 08:50. The local result says nothing about VM authentication. Check again now.

```sh
cd /Users/kyle/Documents/trading/orbScanner
TZ=America/New_York date
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.pilot
```

- Confirm with Kyle that the observer may exclusively use the Schwab streamer this morning and that permitted comparison access is available. Use an existing explicit confirmation for this window if supplied. Do not displace another client. Report any authentication issue immediately.
- Kyle owns normal authentication. The parent scanner's `VM_MIGRATION_PLAN.md` section U6 describes the weekly browser grant and VM copy. Check whether that was completed. An expired access token alone does not establish an expired weekly grant. Use the [normal authentication instructions](../../TASK_2C_FIRST_MORNING.md) with Kyle if needed. Never transfer or disclose credentials, refresh tokens automatically, start a second scan, change the VM, or fire the grader. Recheck local bearer freshness just before launch.
- Stay active until the scheduled scan is available. A missing board at 08:37 is expected. Keep the Mac awake and verify clock synchronization.

## After the VM pushes its official board

Use the parent repository, not the separate prob_model remote. Check for today's official commit without printing the full board.

```sh
git -C /Users/kyle/Documents/trading/orbScanner fetch origin main
git -C /Users/kyle/Documents/trading/orbScanner log -1 --format='%h %s' origin/main -- 'output/scan_20261218_*.csv'
```

If the scheduled scan has not arrived yet, wait and retry at sensible intervals while time remains. Confirm the VM scan subject, date and earliest official pre-09:20 filename. If missing locally and the parent checkout is clean on main, use `git -C /Users/kyle/Documents/trading/orbScanner merge --ff-only origin/main`. Never reset, stash or overwrite local work. Verify local CSV bytes against the official commit. Resolve conflicts before proceeding. Do not read or modify the Priority 6 benchmark. A fresh universe rebuild is unnecessary for Task 2C.

```sh
.venv/bin/python -B -m prob_model.task2.pilot
```

Check the printed board filename, positive eligible count, dropped symbols, readable local Alpaca key file and fresh Schwab bearer. A successful exit alone is insufficient. If any prerequisite remains missing, report it promptly. Leave enough time for loading baselines and login. Aim for 09:05. If 09:30 has arrived, mark the session missed.

## Observe once

Only when all prerequisites above are satisfied, run in a persistent foreground session from orbScanner.

```sh
.venv/bin/python -Bu -m prob_model.task2.pilot --observe --exclusive-stream --key-file prob_model/key.txt
```

Subscription must complete before 09:30. Watch the same process through the 10:30 cutoff and the delayed SIP comparison beginning after 10:45. Do not restart on silence or substitute historical bars for missed arrivals. No training, keyboard listener, orders, raw capture, external messages or changes to runner code.

Write [the required report](../../TASK_2C_FIRST_MORNING.md#return-to-the-director) at `prob_model/task2/REPORT_2C_2026-12-18.md`, including failed or partial attempts. Include only permitted aggregates. Distinguish live-only from paired, synthetic requests from real presses, and strict from current-state coverage. Notify the director when the delayed requests have ended. Stop after this session.
