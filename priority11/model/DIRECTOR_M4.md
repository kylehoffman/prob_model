# M4 director review · December 19, 2026

**Accepted for synthetic policy binding.** The [implementation](REPORT_M4.md) meets the [handoff](../../M4_ARTIFACT_POLICY_PRIMARY.md). No blocking defect found in the registered synthetic profiles. Gate A remains 0/5. There is no approval for market fitting or live scoring.

I reviewed the producer declarations, training join, calendar, calibration, export and scoring paths. The model checks policy before prediction. A separate runtime configuration is required at load. I ran an additional directional → expiry → directional request sequence on one loaded scorer. The wrong token returned unavailable, both valid triples matched, and loading the directional artifact with the expiry configuration failed.

The Priority 11 suite passed 136 tests and 20 subtests with two calendar deprecation warnings. The hand example passed. I regenerated the six probability arrays across directional, expiry and scheduled data. The combined output digest matched the recorded pre-change value. The H1 appendix and all 13 M3 outputs matched byte for byte. All 14 observer file fingerprints still match.

The producer must accurately declare its inputs. M4 cannot verify that the actual volumes came from the correct prior sessions, or detect a swap of two valid values under a correct header. Treat policy changes as a new artifact version and restart after changes to the cached producer configuration.

Proceed with [M5](../../M5_BASELINE_PRIMARY.md) at the offline adapter boundary. Keep the existing observer intact. Follow with L9 holdout controls before market fitting and M6 named-input verification before scoring genuine presses.
