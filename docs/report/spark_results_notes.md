# Notes for chapters 13–15: what the SPARK layer contributes

*Author: Ibrahim Badiane. Input for the shared Results and Discussion
chapters.*

> **Provisional figures.** They come from `integration/evaluate_configs.py`
> (Ryan's branch `ryan-live-integration`) run on 25 November 2026 together
> with Sami's `sami-ml-feature-fix` branch (Random Forest accuracy 0.96).
> Re-run the script after the branches are merged and update the numbers.

## Attacks missed by the ML but blocked by SPARK

In the hybrid run, 69 of the 234 attack commands were classified as
`normal` by the Random Forest and still rejected by SPARK:

| Attack | Missed by ML, blocked by SPARK |
|--------|-------------------------------|
| Invalid state transition | 19 |
| Malformed message | 18 |
| Replay | 16 |
| Out-of-range temperature | 16 |
| **Total** | **69 / 234** |

In the ML-only configuration, these same 69 commands are accepted. This is
the clearest evidence that the deterministic layer adds protection the ML
cannot provide: these attacks look statistically normal, but they break a
rule that SPARK checks exactly.

## What SPARK alone misses

In the SPARK-only configuration, 138 flooding commands were accepted. Each
of them is individually valid (authorized, fresh, legal); flooding is only
visible in timing, which SPARK does not see. In the hybrid configuration the
ML flags the flood, and the resulting rejections drive the controller into
the safe state.

## Cost of the hybrid configuration

- 39 valid commands were rejected in the hybrid run because the ML
  classified them as suspicious (`ML_THREAT_DETECTED`). SPARK cannot correct
  an ML false positive, because the ML is allowed to add rejections. This
  is the price of letting the ML veto commands.
- Average decision time: SPARK 0.03 ms, ML 10.6 ms, end to end 10.7 ms. The
  SPARK layer adds less than 0.3 % to the latency; the ML dominates.

## Behaviour when the ML fails

All seven failure-handling cases behaved as specified:

| Case | Decision | Reason |
|------|----------|--------|
| ML unavailable, valid command | ACCEPT | `VALID_COMMAND` (rules alone) |
| Threat score 7.0 | REJECT | `INVALID_ML_ASSESSMENT` |
| Class contradicts score | REJECT | `INVALID_ML_ASSESSMENT` |
| ML says normal, unauthorized source | REJECT | `UNAUTHORIZED_SOURCE` |
| ML says normal, 80 °C | REJECT | `INVALID_TEMPERATURE` |
| ML says normal, replayed sequence | REJECT | `REPLAYED_COMMAND` |
| ML says suspicious, valid command | REJECT | `ML_THREAT_DETECTED` |

## Suggested conclusion for chapter 15

The two layers are complementary. The ML detects behavioural anomalies,
such as flooding, that no per-command rule can express, while SPARK
guarantees, with proof, that rule-breaking commands are rejected even when
the ML misses them, fails or is manipulated. Combining them costs a few
false positives from the ML and almost no latency from SPARK.
