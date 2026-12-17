# Priority 7 · Director · Historical universe providers

**Start now.** Decide whether we can obtain a defensible historical US equity universe more cheaply and reliably than reconstructing it ourselves. Recommend a specific pilot or document why no candidate qualifies. This is an independent research assignment. Leave the project’s final acquisition decision to Kyle.

## Context

Read the [design](SPEC.md), [sourcing notes](DATA_SOURCING.md), [permissions update](ALPACA_CHECK.md#support-update), [72-board result](task4/BOARD_COVERAGE.md), [foreign and fund evidence](task4/P4_P5.md), [Priority 6 review](task4/P6_DIRECTOR_REVIEW.md) and [scanner configuration](../config/default.yaml).

The model estimates ORB outcome probabilities for personal manual trading. We need point-in-time membership before a premarket scan, including instruments later renamed or delisted. The scanner uses a $10B inclusive floor, NYSE, NASDAQ and ARCA, and allows ETFs and ADRs. The universe normally refreshes every seven calendar days. Check the scanner’s actual directory and issue filters before evaluating vendors. Separate the reference universe from subsequent quote, gap, RVOL, liquidity and volatility screens.

The prior estimate retained 711 of 886 known candidate-days across 72 boards. It cannot establish false additions. Priority 6 is a separate frozen operational pilot. Its December 11 rehearsal could select only 27 of 1,136 actual members within the initial budget. Neither figure estimates vendor accuracy.

## Research

1. Compare Financial Modeling Prep, Tiingo, EODHD, Massive, Nasdaq Data Link and at least one credible alternative with dated listings and delistings. Identify the specific dataset, publisher, endpoint and cheapest applicable plan. Include the existing free reconstruction and archived-board-only strategies as baselines. Coordinate scope with Priority 8 by leaving detailed sponsor-level ETF experiments to that agent.
2. Browse current first-party documentation, price pages and governing terms. Link the exact evidence next to each material claim and record access dates. Distinguish verified sample results, documentation, estimates and unknowns. A historical price endpoint or currently active ticker table cannot by itself establish historical membership.
3. For each option check date coverage, bulk enumeration by date, publication versus effective dates, revision history, survivorship, stable security and issuer IDs, delisting and relisting, historical exchange, class, ADR ratios, splits and share basis. Determine how market cap is calculated and whether issuer cap, traded-class value and fund assets are distinguishable. Flag future-restated facts. Preserve missing values as unknown.
4. Check whether an individual may store raw history, create features and labels, train locally, retain derived data and model weights after cancellation, and use private probabilities for Schwab trading. Check whether using only a membership filter has separate terms. Record any non-display, exchange, ML or renewal restrictions. Kyle has already sent an Alpaca follow-up. Do not assume another vendor resolves Alpaca’s separate cross-broker question.
5. Compare a free pilot, legitimate free trial, one paid month followed by cancellation, and recurring access. Estimate actual requests, pagination, bytes, elapsed time, fees and commitments for one refresh, one year and roughly 520 weekly refreshes spanning 2016–2025 plus warmup. State whether a one-month extraction is both feasible and permitted. Include a shorter reliable window if appropriate. Do not assume a price ceiling beyond preferring free access.
6. Where public samples permit, check representative older fixtures including FB/META in June 2022, TWTR around delisting, SNDK reuse, a multi-class issuer, an ADR and an ETF. For gated data, supply exact unexecuted test steps and evidence needed. Never claim an untested provider passed.

## Boundaries and return

Work only in `prob_model/task4/p7/`. Create the directory. Use public pages and permitted small public samples. No account creation, trial activation, purchases, messages, credential use, bulk downloads, Schwab or VM access, scheduled jobs, training or changes to shared files. Leave the Priority 6 target, manifests and caches untouched. Do not examine new boards or outcomes. Start independently of Priorities 8 and 9.

Return `REPORT.md` with a ranked shortlist, decisive gaps, recommended next action and fallback, `providers.csv` with comparable evidence and cost assumptions, and `PILOT.md` with a bounded independent test. Specify inclusion, exclusion and unknown rules, comparison against full membership including rejects, cost limits and stop conditions before examining any new target. Include draft vendor questions for unresolved terms. Do not send them. Identify the fields Priority 9 must preserve and any ETF dependencies for Priority 8. End with a concise summary and absolute artifact paths.
