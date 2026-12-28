# Multi-site paired evaluation

The M1 experiment evaluates two fixed model versions on the same endpoint at multiple simulated institutions. Each institution prepares its own validated predictions and sends counts. The coordinator combines the counts and reports both pooled and site-level results.

## Study contract

Agree on a round ID, participating sites and their cohort IDs, task and endpoint, ordered classes, reference definition and ordered model metadata before evaluation. Cohorts must contain distinct patients across sites, with one case per patient for this example. The contract binds these assertions to a round. A coordinator cannot verify the clinical meaning of the class mapping or detect overlapping patients from aggregate counts.

Within a site, use the union of case keys with a prediction from either named model. A matched case has both predictions. A labeled pair requires an observed reference for each prediction, as in the existing SDK. Missing labels are excluded from paired error estimates. Unmatched and matched-but-unlabeled counts are reported separately. An empty labeled panel is valid evidence of missing support.

## Estimands

Each labeled pair contributes to exactly one cell in the order neither model wrong, second only wrong, first only wrong, both wrong. Add counts across sites before computing any rate. The denominator for joint error and marginal error rates is the total number of jointly labeled pairs. Overlap is the Jaccard ratio of the two error sets. Phi is the Pearson correlation between the two binary error indicators. Conditional rates divide the joint error count by the corresponding marginal error count. Undefined rates are JSON null. Disagreement uses all matched predictions, including those without references. Same wrong answer uses jointly labeled cases.

Pooled estimates weight sites by their eligible observations. Site estimates answer a different question about each local population. Pooled correlation can differ from within-site correlation because of differences in case mix and marginal error frequencies. These are descriptive estimates, with no inference about new institutions. AUROC and calibration from this count table are unavailable.

The contract orders the first and second model explicitly. SDK output orders pairs by role and alias, so reverse the directional marginal and conditional rates and the off-diagonal cells when comparing the opposite order. The newer workflows evaluate phi from the integer determinant and four integer marginal counts before converting to floating point. This is equivalent to Pearson correlation of the two error indicators and avoids spurious undefined values or values outside [-1, 1] on very imbalanced tables. The frozen v1 mathematical engine is unchanged.

## Data disclosure

Use synthetic or approved public data for these exercises. The coordinator receives site and cohort aliases, study metadata and integer counts. Small counts can reveal rare events. Report bytes for serialized application submissions separately from eventual transport overhead. The round contract and completeness checks detect duplicate submissions within one aggregation, but authentication, confidentiality, persistent replay prevention, secure aggregation and differential privacy require later milestones.

Run `python examples/federated_evaluation.py` from the repository root after installing the package. The three synthetic cohorts have 2, 3 and 4 cases. The script constructs local counts, serializes three messages, and passes those messages to the in-process coordinator. Local case keys deliberately repeat across site boundaries.

The public entry points are `RoundContract`, `SiteCohort`, `summarize_site` and `aggregate_round` in `medcontrol.federated`. Serialize each local SiteSummary with `model_dump_json()`. The default coordinator requires all expected submissions. Explicit `allow_partial=True` allows a nonempty subset and reports missing sites. The returned RoundReport exposes counts, metrics, site results and incoming byte totals. See tests/test_federated.py for parity against the pooled SDK.

The runnable example yields 9 union cases, 8 matches and 7 labeled pairs. The four error cells are (2, 1, 2, 2), giving joint error 2/7, overlap 2/5 and phi 1/6. The serialized messages total 2,694 UTF-8 bytes in the tested environment. The regression fixture additionally exercises unequal multiclass sites of sizes 2, 5 and 7, and all-unlabeled and constant-outcome panels.

The same example accepts `--secure` with the optional secure extra. See the [M2 guide](SECURE_AGGREGATION.md) for threat assumptions and communication measurements.
