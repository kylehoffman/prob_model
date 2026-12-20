# H1 director review · December 19, 2026

**Accepted for synthetic testing.** No blocking implementation defect found. All six screening decisions stand. Four holds and two harm vetoes. No market fitting, feature change, power claim or live use follows from this result.

I reviewed the [manifest](MANIFEST.md), [generator](morning.py), [replay](replay.py), [analysis](analysis.py) and [report](REPORT_H1.md). I reran all six registered scenarios and the null repeat in an isolated directory. The regenerated appendix matched byte for byte. The only JSON differences were elapsed time and native model SHA fields. All 93 tests and 20 subtests passed with two calendar deprecation warnings. The hand example and both H2 integrations reproduced, including the short replay's expected support rejection.

## Findings

The press policy uses independent randomness. The first five minutes determine the opening range, and no price is forced back to the midpoint. Under the null both barriers require two net moves on the selected lattice. Reflecting future moves exchanges the outcomes. Neither null run showed directional benefit. Both signal runs recovered the planted effect, but pooled half-widths 0.0252 and 0.0281 exceeded the 0.004 precision limit.

In the reversal tests, paired resolved log loss versus time and side improved overall by 0.0868 and 0.0855 nats. For first presses on later excursions it worsened by 0.1578 and 0.1263. Both lower bounds exceeded the 0.02 harm limit. In seed 63001 the second-key slice alone looked favorable. Retain separate excursion and press diagnostics. Keep unknown history separate. The evidence does not justify adding a breakout counter to the model.

The simulator prints twice per minute. A +4 second stop is impossible by construction. There is no evidence here on dense-tape timing or the prevalence of later-break harm in real trading. The [guard](analysis.py) evaluates known outcomes. The [replay](replay.py) injects label outages independently of prices. Neither establishes robustness to selective loss of hard cases.

## Decision

Proceed with [M3](../../M3_SENSITIVITY_PRIMARY.md) offline. Retain H2 and H1 as regression fixtures. Monday's authorized observation procedure remains unchanged. Gate A remains 0/5.
