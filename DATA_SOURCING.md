# Data acquisition decision · 2026-12-16

Working note outside the Opus review snapshot. Aim for a $0 pilot before purchasing history. The local model needs to reconstruct repeated OR breaks and fresh decisions within a minute. A cloud-only minute study answers a narrower question.

## Source decisions

| Source | Use | Boundary |
|---|---|---|
| Existing scanner archives | First pilot universe, actual PM features, ATR, daily board membership, OR comparisons | Already observed. Use for engineering only. No historical hotkeys. |
| [Alpaca Basic](https://docs.alpaca.markets/us/docs/about-market-data-api) | First choice for historical price, volume, trades and bid/ask | Free paper or live plan. 200 requests/minute, advertised stock history since 2016. Specify feed=sip and end at least 15 minutes in the past per [FAQ](https://docs.alpaca.markets/us/docs/market-data-faq). Free real-time IEX alone is unsuitable for this volume comparison. Confirm earliest dates separately for each endpoint. |
| [QuantConnect Free](https://www.quantconnect.com/docs/v2/cloud-platform/organizations/tier-features) | Optional cloud minute baseline or feasibility checks | Published Free range is minute through daily. Quant Researcher adds second and tick. [Terms §2.6](https://www.quantconnect.com/terms) restrict platform data export, including Object Store contents. Paid cloud resolution by itself does not supply local download rights. |
| [Databento credits](https://databento.com/docs/faqs/usage-pricing-and-data-credits) | Independent checks on selected intervals after matching feed coverage | $125 for new users, shared per team, expires after six months. Estimate each request before using credits. Confirm venue, off-exchange and quote coverage. [Security master](https://databento.com/security-master) has separate subscription commitments and limits. Do not assume a free multi-year universe. |
| [SEC EDGAR](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | Free feasibility test for historical shares outstanding | Bulk submissions and company facts. Requires independent dated listings, identifier history, share-class and corporate-action reconciliation. |
| [Massive reference data](https://massive.com/knowledge-base/article/does-massive-have-a-downloadable-security-master) | Conditional research option only | Basic has two years of reference history. [Market Data Terms §(g)](https://massive.com/legal/market-data-terms-of-service) require express ML permission. Exclude from training unless cleared. |

Per Kyle, the [Alpaca Basic follow-up](ALPACA_CHECK.md#support-update) covers the proposed private training and Schwab-assisted manual trading workflow. Indefinite and post-termination retention remain unspecified. See the [Priority 7 comparison](task4/p7/REPORT.md) for separate universe data options.

## First experiment

From the scanner root, run `.venv/bin/python -B prob_model/probe_alpaca.py` to list windows offline. With APCA_API_KEY_ID and APCA_API_SECRET_KEY supplied in the process environment, add `--fetch` for a bounded, read-only historical probe. The program does not read .env, save raw responses, place orders or print keys. The authenticated [Task 1 report](ALPACA_CHECK.md) supersedes the initial offline checks. The probe also accepts an ignored local credential file via --key-file.

- Inspect early 2016, March 2020, the session after Thanksgiving weekend 2022 and the three names on the 2026-12-15 board. Check both PM and OR minutes and first-hour post-OR trades and quotes. Verify all named symbols return rows where activity is expected. Truncation after ten pages is intentional. Multi-symbol pages are symbol-first, so later missing names on a truncated request are inconclusive. Repeat separately with narrower windows for a complete sample.
- Compare December OR high, low and volume against Schwab. Expand to 72 cached pre-open boards if the smoke test works. Report gaps by year, symbol, side, and minutes from open. Quantify PM volume, ATR and RVOL baseline differences, boundary differences in cents and R, missed or reordered crossings, quote freshness, ambiguous outcomes, and how often feed choice changes labels. Investigate auction prints, sale conditions, corrections, splits and timestamp precision. A discrepancy of one cent can change an excursion count.
- Compare the live observation process to historical trades on a forward sample. Archive request/receive times and simulated state where allowed. No historical vendor reconstructs the trader's attention, actual receive delays or actual hotkey choices. Reserve future real presses for validation.

## Automate in stages

1. Start with frozen historical boards. Test labels and features on historical SIP intervals. Do not depend on matching every past market cap for this pilot. Historical intraday RVOL needs 15 prior matching sessions. Do not use final breakout minute volume at keydown.
2. For a longer run, first solve the historical universe. Use listings effective that week including later delistings, price and shares known by the scanner's refresh time. For simple single-class issuers, test prior raw close × publicly available shares on a consistent split basis. Join by filing acceptance time, never just fiscal period end. Check against archived cap and eligibility near $10B. Flag ADRs, ETFs, multiple classes, renamed and missing names. Never backfill today's members into the past. If this fails, obtain a licensed historical universe or explicitly narrow the supported cohort and revalidate. Keep collecting actual boards meanwhile.
3. Batch daily bars and 07:00–08:50 PM minutes by date across that universe. Update rolling PM and daily aggregates once per session. Use 25 prior full sessions for scanner daily metrics and 20 prior PM sessions. Reproduce the board before requesting expensive intraday data. Request 09:30–10:30 trades only on candidates. Initially test spread on a subset. Download quotes on all candidates only if justified. The live 60-second RVOL variant also needs historical subminute baselines. Budget it separately from completed-minute RVOL.
4. Fetch the [bars](https://docs.alpaca.markets/us/reference/stockbars), [trades](https://docs.alpaca.markets/us/reference/stocktrades-1) and [quotes](https://docs.alpaca.markets/us/reference/stockquotes-1) by window with explicit SIP, raw bars and dated symbol mappings. Follow pagination until exhausted. Throttle below 200/minute, respect rate headers, retry transient errors with backoff, checksum completed partitions, and resume by day and symbol. Process one partition at a time. Keep only permitted compact data and manifests. Measure peak disk before scaling.
5. Use the proposed 2016–2022 development years only after coverage checks. The 2016 start needs pre-2016 warmup. If unavailable, drop initial sessions until all histories exist. Keep 2023 calibration and 2024–2025 evaluation sealed. A shorter reliable window is preferable to silent gaps.

## Workload, not a runtime promise

On 72 matched pre-open scanner boards through December 15, 886 candidate symbol-days covered 297 distinct symbols. Mean daily counts were 1,138 universe, 206 coarse and 12.3 final. These are planning proxies for other years.

Assume 2,520 sessions and 12.3 candidates/day. Roughly 31,000 candidate mornings. The endpoints accept up to 10,000 records per page. At the plan ceiling of 200 calls/minute, assuming separate per-symbol trade and quote requests, the theoretical floors are:

| Combined trade + quote pages per candidate | Calls | Rate-only hours |
|---:|---:|---:|
| 2 | 62,000 | 5.2 |
| 10 | 310,000 | 25.8 |
| 50 | 1,550,000 | 129.2 |

Full-universe PM minutes at 1,138 × 110 × 2,520 would be up to 315 million rows before sparsity. At full pages that is about 31,546 calls. Daily data, prior RVOL windows, incomplete pages, bandwidth, retries, computation and local retention add cost. Historical 60-second RVOL can multiply tick demand if pulled naively. Estimate separately using unique symbol-sessions after overlap. Do not extrapolate a capped probe as complete. Measure a calm, typical and busy board before choosing the full job.
