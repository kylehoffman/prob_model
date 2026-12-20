# Monday, December 21 · First dual-app observation

**Astra in Codex · Primary Implementer as observer operator · High effort.** Start preparation at 08:35 ET. One morning only. Return results to the director. Read the [2H decision](../../task2/DIRECTOR_2H_2026-12-18.md), [shutdown table](../../task2/REPORT_2H.md), [2F runbook](../../task2/REPORT_2F.md), [contract](../../CONTRACT.md) and [Gate A](../../VALIDATION.md).

Follow the [aggregate checklist](../../priority15/OPERATOR.md) and [director decision](../../DIRECTOR_12_15.md). Record the scanner and model revisions and any local source differences. The reviewed files include uncommitted work. Review any checksum mismatch before launching.

## Before launch

1. Confirm Kyle authorized this morning's observation and delayed Alpaca comparison and confirmed exclusive Schwab streamer availability for the full stream window. Honor confirmation already supplied for this session. Friday's authorizations are spent. No standalone probe or repeat attempt.
2. Check ET, independent clock synchronization, power and network. Keep the Mac awake through the comparison after 10:45 ET. The default pilot is local only.

```sh
cd /Users/kyle/Documents/trading/orbScanner
TZ=America/New_York date
git rev-parse HEAD
git -C prob_model rev-parse HEAD
git status --short -- src/orb_scanner
git -C prob_model status --short -- task2 probe_alpaca.py
shasum -a 256 -c prob_model/morning/2026-12-21/PILOT.sha256
.venv/bin/python -B -m prob_model.task2.pilot --dual-app
```

3. After the scheduled scan, verify Monday's earliest valid Schwab board before 09:20 ET, eligible names, original positive ATR and exclusions. Never substitute another board. Verify both grants shortly before launch. Friday’s access tokens will be stale. Coordinate any necessary authorized renewal per 2F. The observer and scanner are separate. Do not refresh automatically or expose credentials. Allow sufficient remaining life through baseline reads and login. Recheck immediately before launching.

```sh
.venv/bin/python -B -c 'import datetime as dt; from prob_model.task2.inputs import board, ET; name, atr, excluded = board(dt.datetime.now(ET).date()); print(name, sorted(atr), excluded)'
test -r prob_model/key.txt && .venv/bin/python -B -m prob_model.task2.pilot --dual-app
```

Record the board filename, eligible list and candidate exclusions before launch. Separate later `no_RTH_trade_or_chart` drops and baseline failures from pre-open exclusions.

## One authorized run

Aim for 09:05 ET with both subscriptions acknowledged before 09:30. Only when all conditions hold run once in the foreground. No models, genuine keyboard capture, orders, raw feed storage, schedule changes or additional connections.

In zsh, save only this command's aggregate stdout to a private temporary directory outside Git. Keep stderr and all authentication output out of the file. Record the directory locally. Remove the temporary copy once the sanitized record has been checked and retained.

```zsh
(
  unsetopt ERR_EXIT PIPE_FAIL KSH_ARRAYS
  umask 077
  run_dir=$(mktemp -d "$HOME/.orb_scanner/discovery-20261221.XXXXXXXX") || exit 1
  printf 'Local aggregate directory %s\n' "$run_dir"
  .venv/bin/python -Bu -m prob_model.task2.pilot --dual-app --observe --exclusive-stream --key-file prob_model/key.txt --press-diagnostics | tee "$run_dir/pilot.jsonl"
  codes=("${pipestatus[@]}")
  printf 'Pilot exit %s, tee exit %s\n' "${codes[1]}" "${codes[2]}"
  (( codes[2] == 0 )) || exit 1
  exit "${codes[1]}"
)
```

The [2I review](../../task2/DIRECTOR_2I_2026-12-18.md) approves the added flag for delayed comparison. Use this command in place of the older 2F example. Preserve permitted per-symbol aggregate press-v1 results by session, arm and request kind, including unavailable references, side partition counts, outside union, age bands, same-side E errors and support counts. Keep zero support distinct from missing output. No raw event records.

Record both exit codes and the final History counts if emitted. If saving fails, copy available aggregates manually. The runner may be quiet through capture. Do not restart it. Read the connection summary, counts and comparison output independently of exit status.

- Record independent clock offset and uncertainty where available before capture and promptly after 10:30 ET in a separate terminal, alongside `max_wall_drift_ms` and the coarse HTTP offset. A low drift value cannot rule out a steady clock error affecting age bands or stale eligibility.
- Capture ends at 10:30 ET. Eligible delayed comparisons start after 10:45 ET. For any `reference_failed_or_truncated`, retain the reported exception class, SIP counts, available page completion evidence and live-only fallback. A KeyError, TypeError or ValueError can originate in the diagnostic or the base comparison. Flag it for review without assigning cause or retrying.
- Verify metadata, login, both subscriptions, lead time, continuity, timing and drops. An early startup failure can exit 0.
- Record cleanup reason, numeric socket code, local closure, abort fields and duration separately from capture. A confirmed local closure with only an unexpected or missing code can still yield an eligible comparison and exit 1. Let it finish.
- If closure is uncertain or cleanup times out, throws or requires forced abort, stop without additional requests. Respect cancellation. No retries or broad logout.

Use `priority15.aggregate.extract` only on per-symbol reports. Keep the connection summary and History counts separately. Build the sanitized session record and manifest per the checklist. Mark missing evidence explicitly. Retain any fixed range errors separately from unavailable per-key H and L errors. Never combine symbol percentiles into a session p95.

Return `prob_model/task2/REPORT_2026-12-21.md` with permitted aggregates only. Include strict and current-state denominators, paired coverage, disagreement, missingness, RVOL-change sign and feature differences where measurable. Distinguish unavailable evidence from zero. Flag any shutdown failure and stop for director review before counting a morning or repeating.
