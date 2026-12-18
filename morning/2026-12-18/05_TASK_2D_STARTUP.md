# Task 2D · Astra · Diagnose observer startup offline

Start now in the existing Task 2C session. Read the [operator report](../../task2/REPORT_2C_2026-12-18.md), [director decision](../../task2/DIRECTOR_2C_2026-12-18.md#next-decision) and [pilot](../../task2/pilot.py). The December 18 preferences lookup failed before socket initialization. Its actual HTTP status is unknown. Protect the original evidence.

1. Preserve an allowlisted startup stage and numeric HTTP status when available in the aggregate failure report. Distinguish failed preferences retrieval, socket/login and subscription stages only where observable. Use unknown when attribution is uncertain. Distinguish pre-subscription failure from post-open symbol drops. Never log exception messages, headers, response content, account identifiers, URLs or credentials.
2. Mock a successful preferences request, 401, 403, 429, 503 and a transport exception. For failed requests verify no socket, no retries, no delayed audit and no raw data leakage. Exercise the actual adapter boundary. Preserve baseline behavior, event logic, date guard and both fixture outputs.
3. Propose a separate opt-in preferences-only check that reports sanitized status without printing account data or opening a socket. Keep live verification separate pending authorization. No provider calls, token reads or changes, new sessions, VM work, scheduling or P6 changes in this assignment.

From the scanner root, run the offline checks.

```sh
.venv/bin/python -B -m pytest -q -p no:cacheprovider prob_model/task2
.venv/bin/python -B -m prob_model.task2.fixture | cmp - prob_model/task2/fixture_summary.json
.venv/bin/python -B -m prob_model.task2.fixture --current | cmp - prob_model/task2/fixture_current_2026-12-17.json
```

Return changes and tests under prob_model/task2 and a brief REPORT_2D.md there. Include the next safe verification step, the distinction between token freshness and actual route access, and what remains unknown before December 21. Do not infer the original cause from simulated results or retry today’s observation.
