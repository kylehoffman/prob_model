# Offline first-hour request planner

**Synthetic dry run only.** Two boards and two feed policies required 412 logical window uses. The union contained **234 distinct windows**. All 178 repeated uses were minute windows. The planner made zero provider calls and read zero pages.

## Reproduce from orbScanner

```sh
.venv/bin/python -B prob_model/task4/p9/planner/test_planner.py -v
.venv/bin/python -B prob_model/task4/p9/planner/test_planner.py --demo
.venv/bin/python -B prob_model/task4/p9/planner/planner.py --help
```

All 11 tests passed. The demo writes fictional CSVs and an identity map into a temporary subdirectory here, invokes the actual CLI and removes the fixtures on exit. Two CLI runs produced byte-identical aggregate JSON. No network, credential, archive, pilot, cache or label inputs are involved.

## Fixture results

The selected boards were the 08:50 ET scans on Friday Nov 27 and Monday Nov 30, 2026. Friday's earlier scan used a different feed and was skipped. The later valid scan did not replace the 08:50 cohort. Of 19 rows, 18 passed the board flag. One duplicate (also present as a non-pass), one blank symbol and one invalid ATR left 15 candidates across the two dates.

Each candidate was checked against both fictional raw feeds. Of 30 candidate-policy pairs, 24 supported current windows. Six were excluded, two each for missing identity, ambiguous vendor alias and incompatible basis. Of the 24, **20 had all 15 prior mappings**. A Nov 18 gap for one security affected both dates and both feeds, leaving four incomplete histories. Their current requests and 14 resolvable priors remain in the plan. The earliest required session was Nov 5.

| Window type | Uses | Distinct | Reused uses |
|---|---:|---:|---:|
| Trades | 24 | 24 | 0 |
| First-hour minute bars | 380 | 202 | 178 |
| Selected quotes | 8 | 8 | 0 |
| Total | 412 | 234 | 178 |

Minute uses equal 24 × 16 less four gaps. Six securities span 17 dates per feed after union, less one gap per feed. A Friday current bar window doubles as Monday history. The CLI counts every use after the first as reused and counts each multiply referenced window once as shared. These counts describe logical requests before any batching or pagination.

## Inputs and decisions

- `plan(days, scans, identities, policies)` takes exchange dates, a filename-to-CSV-bytes dictionary, dated `Identity` records and `Policy` records. It returns selected boards with hashes, original decimal ATRs, row issues, support by consumer and windows with all consumers. Only `summary()` is printed. A consumer identifies the target date, one-based CSV data row and policy.
- The CLI requires `--date YYYY-MM-DD`, `--synthetic-boards DIR`, `--identity-map FILE` and `--policy FEED ADJUSTMENT VERSION`. Repeat dates and policies for a union. The demo uses both dates above and `--policy alpha raw v1 --policy beta raw v1`. Supply only synthetic files. The directory contains `scan_YYYYMMDD_HHMM.csv` files directly. Only clocks before 09:20 ET qualify. All rows must have feed `schwab` and flags `True` or `False`. The first valid nonempty board wins even with no usable passes.
- The UTF-8 map has the following shape. Validity is [from, to) in exchange dates. An explicit null end is unbounded. Each row declares the basis compatible with that day's archived ATR. If the optional CSV column `atr_basis` is present, it must agree. No price conversion is attempted.

```json
{
  "synthetic": true,
  "identities": [
    {
      "security": "s-NEW", "listing": "l-NEW", "symbol": "NEW",
      "aliases": {"alpha": "NEW.A", "beta": "NEW.B"},
      "version": "map2", "basis": "raw",
      "valid_from": "2026-11-20", "valid_to": null
    }
  ]
}
```

- Resolve the board symbol on its date, then require the same security and listing and unique symbol and feed alias independently on each prior date. The fixture changes OLD to NEW on Nov 20. An unrelated owner of a reused ticker cannot supply history. Missing aliases, collisions, overlaps and unsupported listing changes block affected windows.
- For each board, rank validated passes by SHA-256 of compact UTF-8 JSON `["p9-frozen-quotes-v1", "YYYY-MM-DD", symbol]` without spaces, breaking ties by symbol. The first string is the fixed seed. Select the first ceil(n/5) before mapping, with no replacement for exclusions. The four sampled rows span both feeds.
- The scanner's NYSE calendar includes Nov 27's half day and skips Thanksgiving. Each window covers [09:30, 10:30) New York time in integer UTC nanoseconds. Tests check the change from 13:30 UTC on Oct 30 to 14:30 UTC on Nov 2. Window keys hash canonical sorted JSON with policy, kind, session, bounds, security, listing, symbol, alias, mapping version and synthetic schema version. Adding a later board and a future mapping conflict preserved all earlier consumers, keys and support.
- `Support.baseline(j)` selects slot j from each of the 15 prior minute windows. Calling it without j selects slots 0–4 for each opening total. A gap makes both selectors unavailable. No older substitution, zero fill, daily ATR calculation or premarket reconstruction occurs.

## Limits and smallest next step

Support measures whether dependencies can be planned. It cannot establish actual minute coverage, denominator validity, availability at request time, permissions or provider completeness. The dated map is assumed to be a supplied, frozen synthetic version. The synthetic flag alone cannot authenticate provenance. The keys cover this offline schema only.

Next, test a synthetic coverage mask with one missing minute and one explicit zero against the same selectors. Verify that only dependent slots and opening totals lose support under Task 2 rules. Keep acquisition disabled.
