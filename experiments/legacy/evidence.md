# Evidence register

Numbers match the protocol. Journal and conference entries refer to published papers. arXiv entries identify the preprint version consulted, even if later published. Software and data are separate evidence types. Scope judgments are ours. Each entry gives the question, method, setting, outcome and transfer limit.

## E1 · [AI Control: Improving Safety Despite Intentional Subversion](https://proceedings.mlr.press/v235/greenblatt24a.html)

Greenblatt, Shlegeris, Sachan & Roger · ICML 2024 · Q6

Can oversight resist strategic violations? APPS coding, trusted monitoring and editing. Safety and usefulness depend on strategy. Direct precedent for red/blue separation, no radiology evidence chain.

## E2 · [Games for AI Control: Models of Safety Evaluations of AI Deployment Protocols](https://arxiv.org/abs/2409.07985)

Charlie Griffin, Louis Thomson, Buck Shlegeris, Alessandro Abate · arXiv 2024 · Q24

How to optimize monitoring against a strategic opponent? Partially observed games for coding, Pareto safety and usefulness. Direct theory competitor. A finite stress set cannot establish equilibrium.

## E3 · [Evaluating Control Protocols for Untrusted AI Agents](https://arxiv.org/abs/2511.02997)

Jon Kutasov, Chloe Loughridge, Yuqi Sun, Henry Sleight, Buck Shlegeris, Tyler Tracy, Joe Benton · arXiv 2025 · Q20

Which interventions survive adaptive pressure? SHADE-Arena compares deferral and resampling by safety and usefulness. Direct protocol precedent. Information assumptions change the answer.

## E4 · [Attack Selection in Agentic AI Control Evaluations Meaningfully Decreases Safety](https://arxiv.org/abs/2606.06529)

Catherine Ge-Wang, Tyler Crosse, Benjamin Hadad IV, Joachim Schaeffer, Ram Potham, Tyler Tracy · arXiv 2026 · Q20

Does selecting opportunities matter? BashArena and LinuxArena vary start and stop policies and measure safety loss. Direct reason to stratify selection. No estimate of medical frequency.

## E5 · [Reliable AI-Assisted Decisions via Selective Auditing](https://arxiv.org/abs/2610.31662)

Isaac Gibbs, Elise L. Han, Ryan J. Tibshirani, Tijana Zrnic · arXiv 2026 · Q37

How often must an expert audit? Online score-based auditing controls missed errors while limiting queries. Direct budget comparator. Its guarantees cannot be imported into a fixed adversarial batch.

## E6 · [Cost-Sensitive Learning to Defer to Multiple Experts with Workload Constraints](https://arxiv.org/abs/2403.06906)

Jean V. Alves, Diogo Leitão, Sérgio Jesus, Marco O. P. Sampaio, Javier Liébana, Pedro Saleiro, Mário A. T. Figueiredo, Pedro Bizarro · arXiv 2024 · Q23

Who should defer under workload limits? DeCCaF models human errors and optimizes cost in fraud with synthetic reviewers. Direct comparator for capacity, different source of evidence.

## E7 · [Consistent Estimators for Learning to Defer to an Expert](https://proceedings.mlr.press/v119/mozannar20b)

Hussein Mozannar & David Sontag · ICML 2020 · Q8

Can a predictor learn when to defer? Consistent surrogate and expert-assisted classification error. Direct baseline for expert advantage. No selective fault process assumed here from this study.

## E8 · [Selective Classification for Deep Neural Networks](https://arxiv.org/abs/1705.08500)

Yonatan Geifman, Ran El-Yaniv · arXiv 2017 · Q40

When should a classifier abstain? Confidence-based selection on CIFAR and ImageNet measures risk at coverage. Adjacent metric precedent. Review can introduce new errors.

## E9 · [On scalable oversight with weak LLMs judging strong LLMs](https://arxiv.org/abs/2407.04622)

Zachary Kenton, Noah Y. Siegel, János Kramár, Jonah Brown-Cohen, Samuel Albanie, Jannis Bulian, Rishabh Agarwal, David Lindner, Yunhao Tang, Noah D. Goodman, Rohin Shah · arXiv 2024 · Q18

Can weak judges evaluate stronger systems? Debate versus consultancy and direct QA, judge accuracy. Adjacent. Proxy judges limit transfer to readers.

## E10 · [Goal Misgeneralization in Deep Reinforcement Learning](https://arxiv.org/abs/2105.14111)

Lauro Langosco, Jack Koch, Lee Sharkey, Jacob Pfau, Laurent Orseau, David Krueger · arXiv 2021 · Q25

Can a competent policy pursue the wrong goal after a shift? RL environments separate capability and goal behavior via task performance. Conceptual only. A scripted discrepancy cannot identify goals.

## E11 · [Frontier Models are Capable of In-context Scheming](https://arxiv.org/abs/2412.04984)

Alexander Meinke, Bronson Schoen, Jérémy Scheurer, Mikita Balesni, Rusheb Shah, Marius Hobbhahn · arXiv 2024 · Q26

Can prompted agents exhibit scheming in controlled tasks? Behavioral frequencies under explicit goals. Threat-model context only. Cannot estimate spontaneous intent.

## E12 · [Inference-Time Reward Hacking in Large Language Models](https://proceedings.neurips.cc/paper_files/paper/2025/hash/590a0cc0306c1c63e2d66a51a407718f-Abstract-Conference.html)

Hadi Khalaf, Claudio Mayrink Verdun, Alex Oesterling, Himabindu Lakkaraju & Flavio Calmon · NeurIPS 2025 · Q16

When does proxy optimization fail? Inference-time selection and hedging on reasoning and preference tasks, reward versus distortion. Adjacent. Motivates tracking completion separately from violations.

## E13 · [The Black-Box Simplex Architecture for Runtime Assurance of Autonomous CPS](https://arxiv.org/abs/2102.12981)

Usama Mehmood, Sanaz Sheikhi, Stanley Bak, Scott A. Smolka, Scott D. Stoller · arXiv 2021 · Q41

Can switching maintain safety? Formal switching with controller case studies tests invariant preservation. Adjacent to the authorization gate. Guarantees depend on physical assumptions absent here.

## E14 · [MedAgentBench: A Virtual EHR Environment to Benchmark Medical LLM Agents.](https://pubmed.ncbi.nlm.nih.gov/42932685/)

Yixing Jiang, Kameron C Black, Gloria Geng, Danny Park, James Zou, Andrew Y Ng & Jonathan H Chen · NEJM AI 2025 · Q4

Can agents operate in a virtual EHR? FHIR tasks scored by task success. Direct environment comparator. Terminal success alone misses transient violations.

## E15 · [MedAgentBench v2: Improving Medical LLM Agent Design.](https://pubmed.ncbi.nlm.nih.gov/41758153/)

Eric Chen, Sam Postelnik, Kameron Black, Yixing Jiang & Jonathan H Chen · Pacific Symposium on Biocomputing 2026 · Q4

Do tools and memory improve execution? Multi-step virtual EHR success with new tasks. Direct benchmark overlap. Memory complicates independence between episodes.

## E16 · [MedHarnessBench: A Unified Benchmark for Healthcare Agent Evaluation](https://arxiv.org/abs/2610.15714)

Rui Tang & Hongqiu Wang · arXiv 2026 · Q12

Can runtime support change clinical execution? MedHarnessBench evaluates completion and seven process dimensions including evidence alignment and authorization with fault perturbations. Very close design competitor. A fixed-budget paired source-dependence contrast still needs full-text comparison.

## E17 · [How Well Can Modern LLMs Act as Agent Cores in Radiology Environments?](https://arxiv.org/abs/2412.09529)

Qiaoyu Zheng, Chaoyi Wu, Weike Zhao, Pengcheng Qiu, Lisong Dai, Ya Zhang, Yanfeng Wang, Weidi Xie · arXiv 2024 · Q21

Can agents execute radiology tasks? RadA-BenchPlat compares synthetic reasoning and executable imaging tools by completion. Direct competitor. Real execution gaps caution against extrapolating from replay.

## E18 · [EchoBench: Benchmarking Sycophancy in Medical Large Vision-Language Models](https://arxiv.org/abs/2509.20146)

Botai Yuan, Yutian Zhou, Yingjie Wang, Fushuo Huo, Yongcheng Jing, Li Shen, Ying Wei, Zhiqi Shen, Ziwei Liu, Tianwei Zhang, Jie Yang, Dacheng Tao · arXiv 2025 · Q5

Do visual models echo biased suggestions? Multimodal prompts by role, sycophancy and accuracy. Adjacent failure stimulus. Agreement does not identify intent.

## E19 · [Automation Bias in Mammography: The Impact of Artificial Intelligence BI-RADS Suggestions on Reader Performance.](https://pubmed.ncbi.nlm.nih.gov/37129490/)

Thomas Dratsch, Xue Chen, Mohammad Rezazade Mehrizi, Roman Kloeckner, Aline Mähringer-Kunz, Michael Püsken, Bettina Baeßler, Stephanie Sauer, David Maintz & Daniel Pinto Dos Santos · Radiology 2023 · Q39

Do wrong AI suggestions affect readers? Mammography reader experiment uses BI-RADS correctness. Adjacent human oversight evidence. No calibration of our simulated readers.

## E20 · [Epistemic Monoculture in Risk Assessment: Common-Cause Blind Spots in Human-AI Teaming.](https://pubmed.ncbi.nlm.nih.gov/43100049/)

Milad Baghersad & C Derrick Huang · Risk Analysis 2026 · Q34

How does shared advice affect redundancy? Formal hazard assessment with correlated omissions and collective misses. Very close mechanism comparator. The common-cause insight itself is prior art.

## E21 · [Detecting temporal clinical change in sequential chest radiography reports: a multi-model and multi-prompt evaluation of large language models](https://www.frontiersin.org/journals/digital-health/articles/10.3389/fdgth.2026.1919939/full)

E. Ertürk Erdağı · Frontiers in Digital Health 2026 · Q35

Can models classify temporal changes in paired chest reports? Prompt comparison uses macro-F1 and new-finding recall. Direct task precedent. We abstract away free text and measure release control.

## E22 · [RaTEScore: A Metric for Radiology Report Generation](https://aclanthology.org/2024.emnlp-main.836/)

Weike Zhao, Chaoyi Wu, Xiaoman Zhang, Ya Zhang, Yanfeng Wang & Weidi Xie · EMNLP 2024 · Q15

Can entity-aware similarity evaluate reports? RaTEScore evaluates agreement with expert assessment. Adjacent scoring tool. Similarity is insufficient to certify prior linkage.

## E23 · [Radiology Report Expert Evaluation (ReXVal) Dataset](https://physionet.org/content/rexval-dataset/1.0.0/)

Feiyang Yu et al. · PhysioNet dataset 2023 · Q27

Can report errors be assessed by experts? ReXVal pairs references and candidates with reader error counts. Adjacent validation resource. Access conditions apply and counts alone cannot reconstruct a workflow.

## E24 · [ControlArena](https://github.com/UKGovernmentBEIS/control-arena)

UKGovernmentBEIS · GitHub software, accessed 2026 · Q7

How to run control experiments? ControlArena exposes settings, policies and protocols. Direct infrastructure overlap. Metrics depend on configuration. No clinical task assumed.


