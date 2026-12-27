# Mathematical reference

Code: `src/medcontrol/theory.py`. Checks: `tests/test_math.py`. The results here are elementary. They are stated because they decide the experiment, not as new theorems.

## 1. Value of one review

Draft `i` is wrong with probability `p`. A review fixes a wrong draft with probability `s` and breaks a correct one with probability `f`. Expected errors after review are `p(1 - s) + (1 - p) f`, so one review removes

    G = p s - (1 - p) f

on average. `G` is positive when `p > f / (s + f)`.

**When ranking by G is optimal.** With equal review costs, a fixed number `k` of reviews, additive loss, and gains that do not depend on which other cases are reviewed, picking the `k` largest `G` is optimal. If a chosen case had a smaller gain than an unchosen one, swapping them would raise the total.

Dependence between cases does not matter for this result, because expectation is linear. Dependence between *review outcomes* does matter: if one review changes the next (fatigue, learning), gains are no longer fixed numbers and the argument fails.

| Change | Consequence |
|---|---|
| At most `k` reviews instead of exactly `k` | Skip every case with `G <= 0`. Protocol H* does this. |
| Unequal costs | A knapsack problem. Ranking by gain can fail: gains 6, 5, 5 with costs 3, 2, 2 and budget 4 give 6 by rank and 10 at best. |
| Same `s` and `f` for all cases | `G` increases in `p`, so ranking by risk gives the same order. |
| `s` or `f` varies by case | Ranking by risk can be wrong. A reviewer who shares the error has a low `s` exactly where `p` may be high. |
| `p` estimated with error | Only the order matters. A monotone distortion changes nothing, a swap in order does. |
| Distribution shift | The order learned in development can be wrong later. See section 5. |

## 2. Two error rates and their overlap

Agent error rate `a`, channel error rate `b`, joint error probability `j`:

|  | channel right | channel wrong |
|---|---|---|
| agent right | `1 - a - b + j` | `b - j` |
| agent wrong | `a - j` | `j` |

Both margins stay fixed for every `j` in the feasible range `max(0, a + b - 1) <= j <= min(a, b)`. Independence is `j = ab`. The phi coefficient is `(j - ab) / sqrt(a(1-a) b(1-b))`. It is undefined when a margin is 0 or 1, and its largest feasible value is below 1 unless `a = b`.

## 3. What overlap does to an alert queue

The channel alerts when it disagrees with the draft. If two wrong answers are identical, no alert fires. Then

    alert rate   m = a + b - 2j
    precision    (a - j) / m

More overlap hides errors, but it also removes the same number of false alerts. Which effect wins depends on the budget. Let `q` be the reviewed share of all cases, `C` the share that is wrong and reviewed, and let ties be broken at random.

**Tight queue, `q <= m`.** `C = q (a - j) / m`, and `dC/dj = q (a - b) / m^2`.

* `b > a`: overlap hurts.
* `b = a`: overlap has no effect. Precision is one half at every `j`.
* `b < a`: overlap *helps*, because the remaining alerts are more often true.

**Loose queue, `q > m`.** `C = (a - j) + (q - m) j / (1 - m)`, and

    dC/dj = -(1 - a - b)(1 - q) / (1 - a - b + 2j)^2

which is negative whenever `a + b < 1` and `q < 1`. Overlap always hurts.

**When an alert is worse than chance.** Alerts beat random review only if precision exceeds `a`. For `a < 1/2` this fails above

    j* = a (1 - a - b) / (1 - 2a)

If `b <= a`, `j*` is at or beyond the largest feasible `j`, so harm is impossible. If `b > a`, `j*` is below `a`, and a channel that shares nearly all of the agent's errors sends reviewers to the wrong cases at every budget.

**Different wrong answers.** If co-occurring errors never agree, the alert fires on every wrong draft whatever `j` is. The hidden cell is empty, false alerts still fall with `j`, and more overlap helps. What does damage is agreement on the same wrong answer, not correlation of error events.

## 4. Adding a channel to an existing one

A local alert `L` (draft contradicts summary) is certain in this model. Two ways to add the second alert `V`:

* **Priority.** Local alerts first, then `V`. The local arm is never displaced. The addition helps or harms as in section 3, applied to the cases without a local alert.
* **Pooled.** All alerts share one queue. If `k` is no larger than the number of local alerts, each displaced local alert swaps precision 1 for the pooled precision, so pooling always loses there, at any overlap.

In the default batch the residual rates are `a = 4/36` and `b = 8/36` in the clean-pool version, so `j*/a = 6/7`. Three shared errors of four still help. Four of four harm.

## 5. Primary contrast

`D = G(low) - G(high)` with `G = R(local) - R(priority)`. The local arm does not use `V`, so it cancels and `D = R(priority, high) - R(priority, low)`. After the 4 local alerts, `k - 4 = 4` slots go to `V` alerts. With `h` shared errors and `x` channel errors landing on local errors, precision there is `(4 - h) / (12 - 2h - x)`, and `x` is hypergeometric. With `s = 0.9` and `f = 0.02` this gives `D = 0.01298`. With perfect review and channel errors kept off local errors it gives `(1.2 - 2/3)/40 = 0.01333`, the value in design 0.2.

A benefit policy fitted at low overlap learns the priority order. Deployed at full overlap it keeps sending slots to alerts that are now all false.

## 6. How the formulas were checked

* Every formula against a brute-force enumeration on a six-case problem.
* The exact engine against the original pilot, to 1e-12.
* The exact engine against simulation in 1,744 stress-grid cells. The largest difference is 2.6 standard errors. Cells share random draws, so they are not independent tests.
* The large-batch formulas against a 4,000-case exact computation, to 1e-12.

## 7. Limits

Two binary alerts, one review per case, no learning between reviews, equal costs, and errors placed at random within each group. Weighted placement (contrast S1) has no closed form here and is only simulated.
