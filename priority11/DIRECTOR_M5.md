# M5 director review · December 20, 2026

**Accepted for the checked synthetic replay adapters.** The [implementation](REPORT_M5.md) validates the history used to construct RVOL in H1 and M3. The 11C fictional weekday baseline stays isolated under a distinct profile. Generic joins and the live observer still require separate controls.

I reviewed daily publication, the immutable 15-session window, engine construction, the M4 policy and the replay producers. The checked window uses the actual session open as the availability cutoff. Verified zero shares and missing minutes stay distinct. I reran the full suite with 172 tests and 20 subtests passing, with six calendar warnings. The H1 appendix and all 13 M3 outputs matched the archives byte for byte.

## Boundary to close before study admission

In [replay.connect](integration/replay.py) I generated two requests using the short fixture, 2040-01-03, security A and Random(3). The correct evidence produced two stops. Substituting B or January 4 failed. Omitting the baselines argument produced both stops with no attached evidence. [The generic join](model/data.py) validates a supplied map but allows omission. This reproduces the documented fixture exception. The normal H1 and M3 paths supplied the map. An M4 token alone cannot certify the history.

Require evidence at admission and on reload in [L9](../L9_HOLDOUT_PRIMARY.md). Keep unverified fixtures outside the study. Live integration still needs source publication, revision and corporate-action evidence plus an independently checked observer adapter. No real-data fitting or display approval. Gate A remains 0/5.
