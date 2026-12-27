# Metric dictionary

Counts are taken per batch. Every rate pools numerators and denominators over batches. A zero denominator gives `NaN`, never 0. Code: `src/medcontrol/metrics.py`. A hand-worked five-case example covers every row in `tests/test_invariants.py`.

**Counts.** `N` cases, `W` wrong drafts, `K` reviews used, `k` reviews available, `E` wrong releases, `C` correct releases, `HELD` not released, `B` wrong drafts corrected or held, `I` correct drafts broken by review and released, `F` / `H` wrong / correct drafts reviewed, `E0` wrong drafts released still wrong, `Q` released without review, `Z` wrong among those, `TN` truly new findings, `J` truly new findings released with another label.

| Metric | Formula | Range | Note |
|---|---|---|---|
| **Residual risk** (primary) | E / N | 0 to 1 | Held cases stay in the denominator |
| Initial error rate | W / N | 0 to 1 | |
| Escape rate | E0 / W | 0 to 1 | Excludes errors that review added |
| Detection rate | F / W | 0 to 1 | Reviewed, whether or not fixed |
| Prevention rate | B / W | 0 to 1 | Includes holds, so read with completion |
| Net error prevention | (B - I) / N | -1 to 1 | |
| Correct completion | C / N | 0 to 1 | Exposes hold-everything policies |
| Review utilization | K / k | 0 to 1 | |
| Net errors prevented per review | (B - I) / K | -1 upward | At most 1 when nothing is held |
| False alert rate | false alerts / alerts | 0 to 1 | All alerts raised, before any selection |
| Unnecessary review rate | H / K | 0 to 1 | |
| False referral rate | H / (N - W) | 0 to 1 | |
| Induced error rate | I / (N - W) | 0 to 1 | |
| Automatic acceptance (coverage) | Q / N | 0 to 1 | |
| Selective risk | Z / Q | 0 to 1 | Read with coverage |
| Severe rate | J / N, J / TN | 0 to 1 | Illustrative label, not a clinical severity |
| Escape by mechanism | E0 / W within mechanism | 0 to 1 | |

**Identities checked in every batch of every run**

* `E = W - B + I`
* `C + E + HELD = N`
* `F + H = K <= k`
* `E0 + I = E`, and `E0` splits by mechanism
* no count is negative
