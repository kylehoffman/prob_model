# Friday December 18 · Priority 6 operator · Preserve the benchmark

**Morning deliverable only.** Verify the pinned files now if useful. Wait until 09:20 ET or later and the official VM commit before capture. This task is independent of the live observer. Do not start Schwab, read candidate membership manually, trigger a scan or consume market-data quota.

Read the [sealed plan](../../task4/p6/PLAN.md), [resume instructions](../../task4/p6/REPORT.md) and [sampling review](../../task4/P6_DIRECTOR_REVIEW.md). The scheduled board normally runs at 08:50 ET. December 11 was the last known local build. A new CSV alone cannot establish a December 18 universe refresh.

## Offline preflight

From the parent scanner checkout, verify the three manifests, the synthetic tests and the nested repository's ignore rules. Do not repair failed pins, rotate keys, modify caches or change any sealed code. Coordinate with Astra if the parent checkout is being updated.

```sh
cd /Users/kyle/Documents/trading/orbScanner
TZ=America/New_York date
P=prob_model/task4/p6
for m in PLAN SOURCES CODE; do shasum -a 256 -c "$P/$m.sha256" || exit 1; done
.venv/bin/python -B -m unittest discover -s "$P"
git -C prob_model check-ignore -v task4/p6/data/benchmark/probe task4/p6/data/reference/probe task4/p6/data/comparison/probe
```

Check that all three paths are ignored in prob_model. If a capture already exists, verify its sealed status before doing anything else. Use the existing read-only VM lookup, SSH key and pinned host identity. Do not provision access or change host verification.

## Capture after 09:20 ET

```sh
.venv/bin/python -B prob_model/task4/p6/p6.py capture --day 2026-12-18 --vm
```

The command reads the official committed scan and VM cache. Let the exporter validate provenance and timing. Keep private artifacts in their existing ignored paths. Do not display the roster, cap values or benchmark contents. Preserve the blind comparison.

| Result | Action |
|---|---|
| Verified and sealed December 18 build | Record scan filename, verified build date and hashes from the command. Stop morning work. |
| Prior build recorded, no same-day refresh | Preserve the dated custody record. Report pending and repeat on the next eligible session with that session's date. Never force a refresh. |
| Missing board, failed transport, pin mismatch or unverified provenance | Report a sanitized cause and any preserved checkpoint. Do not manufacture or overwrite evidence. Distinguish a failed capture from a confirmed stale build. |

Write a short status at `prob_model/task4/p6/CAPTURE_2026-12-18.md`. Include ET time, status, checks, sanitized errors, remaining prerequisites and next command. Leave the protocol, manifests, central status and live pilot untouched.

**No morning reference pulls.** Only after noon ET, verified same-day capture, exact-date roster availability and confirmation that the live pilot is idle may the operator resume [prepare, predict and compare](../../task4/p6/REPORT.md#resume-from-the-orbscanner-root) in order. The sample measures operational coverage. Do not claim full-universe accuracy or start extension blocks.
