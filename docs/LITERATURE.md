# Literature audit

Date: 26 December 2026. The first register (24 entries, E1 to E24) is kept unchanged in `experiments/legacy/evidence.md`. This audit re-checked its references and searched for closer overlap. It found six papers the register had missed, and they narrow what MedControl can claim.

How papers were read: entries without a mark were read through an automatic summary of their full text, so check an exact number against the paper before reusing it. "(part)" means excerpts or a summary only. "(abstract)" means the abstract only. Most are preprints.

## Closest work

| Work | Setting and method | Threat model and oversight | Overlap with MedControl | What is left |
|---|---|---|---|---|
| [Zavattari 2026, One Human, N Agents](https://arxiv.org/abs/2607.28317) **new** | Simulation and replay. Gaussian copula over agent errors, marginals fixed, audits per round limited | Honest but miscalibrated agents, noisy auditor | **Very high.** Fixed budget, matched marginals, correlation swept, sign reversals reported | Correlation is between agents. MedControl varies overlap between an agent and its own checker |
| [Mei 2026, From AI Advice to Audit Priority](https://arxiv.org/abs/2612.12663) **new** | Paired test of adding human dissent to a fixed audit queue, on real reads including chest radiographs | Reader dissent as the extra signal | **Very high.** An added signal displaces cases already in the queue | Real data, but no control of error overlap at fixed error rates |
| [Zanolini 2026, Correlated Failures of AI Approval Monitors](https://arxiv.org/abs/2610.29178) **new** | 12 monitors by evidence source on synthetic payments, attacks transferred | Adaptive attacker, no human budget | **High.** Shared evidence source predicts joint failure | Marginals not matched, budget not modeled |
| [Jha 2026, Decorrelation Is Not Complementarity](https://arxiv.org/abs/2608.16190) **new** | 24 monitors on backdoored code, partial AUC as audit proxy | Trusted monitoring | **High.** Low agreement alone does not predict gain | No fixed marginals, no explicit queue |
| [Ensemble Monitoring for AI Control 2026](https://arxiv.org/abs/2605.15377) (part) **new** | 12 monitors, ensembles on code tasks | Trusted monitoring | **High.** Diversity helps after weak monitors are removed | Detection scores, not a review queue |
| [Eminovic 2026, Safeguarding Agentic AI in Radiology Workflows](https://arxiv.org/abs/2611.11541) **new** | Six LLM agents, 48 radiology scenarios, rules with and without an LLM checker | Misleading documents | **High for the setting.** Checker cuts high-severity errors from 19.4% to 13.2%, most blocks unnecessary | No review budget. Overlap discussed, not varied |
| [Baghersad 2026, Epistemic Monoculture](https://doi.org/10.1111/risa.70418) (abstract) | Formal model of assessors sharing AI advice | Shared omission bias | **High for the mechanism** | No case-level queue |
| [Gibbs 2026, Selective Auditing](https://arxiv.org/abs/2610.31662) | Online thresholds with error guarantees | Perfect auditor, error target instead of a fixed budget | Medium | Correlation not studied |
| [Greenblatt 2024, AI Control](https://arxiv.org/abs/2312.06942) (part) | Trusted monitoring with a 2% audit budget on code | Intentional subversion, collusion with an untrusted monitor | High for the framing. A colluding monitor is an extreme shared failure | Error overlap not varied at fixed rates |
| [Griffin 2024, Games for AI Control](https://arxiv.org/abs/2409.07985) (part) | Partially observed games, Pareto frontiers | Optimizing attacker | Medium | MedControl has no equilibrium |
| [Kutasov 2025, Evaluating Control Protocols](https://arxiv.org/abs/2511.02997) | Deferral and resampling in SHADE-Arena | Attackers with varied information, 0.5% audits | Medium | Correlation noted for resamples only |
| [Ge-Wang 2026, Attack Selection](https://arxiv.org/abs/2606.06529) (part) | Start and stop policies for attacks at small audit budgets | Selective attacker | Medium. Motivates contrast S1 | |
| [Amoei 2026, Complementary Vulnerabilities](https://arxiv.org/abs/2610.25279) | Proposal for paired-error audits of clinicians and models | Shared clinician and model error | Medium. Argues for measuring the overlap that MedControl assumes | No queue |
| [MedAgentBench 2025](https://doi.org/10.1056/AIdbp2500144) (abstract), [v2](https://doi.org/10.1142/9789819824755_0025) (abstract) | LLM agents in a virtual health record | Task success | Low | No oversight budget |
| [Tang 2026, MedHarnessBench](https://arxiv.org/abs/2610.15714) | 342 tasks, seven process dimensions, planted faults | Runtime support, single faults | Medium | No review budget, no correlated errors |
| [Zheng 2024, RadA-BenchPlat](https://arxiv.org/abs/2412.09529) (part), [Maksudov 2026, ABRA](https://arxiv.org/abs/2605.11224) | Radiology agent benchmarks | Task completion | Low | |

Data and models used in the real-case study: [Wang 2017](https://arxiv.org/abs/1705.02315) and [Cohen 2021](https://arxiv.org/abs/2111.00595). Neither was read in full.

Foundations: coincident failures in redundant software ([Eckhardt 1985](https://doi.org/10.1109/TSE.1985.231895), [Littlewood 1989](https://doi.org/10.1109/32.58771)), diversity measures ([Kuncheva 2003](https://doi.org/10.1023/A:1022859003006)), the reject option ([Chow 1970](https://doi.org/10.1109/TIT.1970.1054406)), learning to defer ([Mozannar 2020](https://proceedings.mlr.press/v119/mozannar20b)), and correlated errors across language models ([Kim 2025](https://arxiv.org/abs/2506.07962)). These six were checked for existence and metadata, not re-read. Task precedent: [Erdağı 2026](https://doi.org/10.3389/fdgth.2026.1919939), who classified temporal change in chest reports.

## Is there a contribution?

| Compared with | Answer |
|---|---|
| AI control simulations | Control over error overlap at exactly fixed error rates is useful. The idea that correlation matters is not new. |
| Selective prediction, learning to defer, risk-based audit | The ranking rule is standard. No method claim. |
| Correlated-failure models | The mechanism is established. |
| Medical agent benchmarks | Different object: queue behavior, not agent skill. No clinical realism is added. |

**Position.** MedControl is a small, exact, reproducible benchmark and teaching tool. Three observations may be worth writing up after a proper citation search: the sign of the overlap effect in a tight queue is the sign of `a - b`, there is an overlap above which a weaker checker is worse than chance, and distinct co-errors reverse the effect. All follow from short algebra, and each may already be known under another name.

**Not claimed:** priority, a new protocol, or a new theorem.

**Still to do before publication:** forward and backward citation tracing on the six new papers, a full reading of the entries marked above, and an independent second screener.

Register entry E23 (the ReXVal dataset on PhysioNet) could not be confirmed in OpenAlex, which does not index every dataset. It is not used here.
