# M7 research workspaces and local API

Install the optional application extra, then run the dashboard from the checkout.

```bash
python -m pip install -e ".[app]"
streamlit run app/dashboard.py --server.address 127.0.0.1
```

The dashboard opens with a small synthetic dataset. Upload CSV, JSON or JSONL predictions with an approved public provenance alias. Input files are capped at 1 MB, validated and handled in temporary files. The dashboard does not store raw uploads in a shared cache. Use synthetic or approved public data only.

![Research Lab with a synthetic dataset and site summary](images/m7_research_lab.png)

## Research Lab

Inspect dataset dimensions, labeled prediction counts, endpoints, and the reproducibility manifest. Download the evaluation as JSON. The report selector connects:

- Synthetic M1 site summaries, using a recomputed pooled result. An approved bundle can contain a round contract and serialized SiteSummary payloads. Complete-roster checks still apply.
- Saved M2 encrypted-sum synthetic aggregate with measured message sizes. The dashboard does not run trustee operations or accept sensitive counts for encryption.
- M3 seeded public utility measurements of relative count distortion versus epsilon and sample size. Actual private releases stay within the trusted-curator workflow.
- M4 signing, encapsulation and HPKE timing and payload-size measurements.
- The locked M5 policy results, cost budgets, reviewer profiles, paired intervals and detector outcomes.
- The M6 public MRI QA agreement results with sample support and source caveats.
- Task-specific synthetic benchmark submissions and approved detection or structured finding panels. File and workload caps protect the local research preview from oversized jobs.

The bundled M1, M2 and M3 demo artifacts contain public synthetic aggregate information. M5 and M6 files remain linked to their frozen study manifests. The UI does not merge exact private data with noisy releases, or present the synthetic results as clinical risk. Advanced imaging arrays are evaluated through the SDK; only aggregate reports and structured output panels belong in this local UI.

## Model Reliability

Review individual model counts, binary or per-class performance, calibration, uncertainty, risk-coverage and correlated failures. Pair statistics report matched and jointly labeled denominators. Missing or undefined estimates are retained as null. Compare a separately uploaded reference window for comparable task, endpoint and class definitions. If a model version changes, the interface flags it, as drift can include model as well as data changes.

## Review Workspace

Local session mode uses public draft and monitor predictions with explicit uncertainty signals to rank paired cases. It exposes no reference labels. Inspect predictions and disagreement, then accept, correct or reject a draft. Feedback is an independent record; duration includes any time spent idle. Select another budget or policy and return to the original configuration to recover its queue and feedback. Local queues expire one hour after creation and the session retains up to 20 queues. Export individual or all retained feedback before ending the browser session. A dashboard restart or new browser session does not restore local history.

Team API mode connects only to a localhost service on the chosen port. Enter the opaque review ID and an externally provisioned bearer credential. Credentials are scoped to the selected port and changing ports requires a new entry. A team queue survives separate browser sessions while the API process and its retention window remain active. The server replaces original case keys with review-only aliases and removes references before routing. Concurrent clients use an explicit queue revision; stale decisions are rejected and the UI refreshes. Researchers create queues, authorized reviewers record decisions, and readers cannot access case-level review histories.

Local history distinguishes reordered eligible drafts because first, seeded random and tied rankings can depend on input order. Local exports retain the caller's case aliases; use approved non-identifying aliases. Team API exports use review-only aliases instead.

## Local API usage

Provision distinct secrets in the environment as MEDCONTROL_RESEARCHER_TOKEN, MEDCONTROL_REVIEWER_TOKEN and MEDCONTROL_READER_TOKEN. Keep them out of Git and logs. Start the loopback service in a separate trusted process:

```bash
python examples/local_team_api.py --port 8000 --retention 3600
```

Using the researcher's environment, create the demo dataset and review queue:

```bash
python examples/create_team_review.py --port 8000
```

Copy the opaque queue ID into the dashboard's Team API session and use the reviewer's credential. The source remains synthetic. OpenAPI is available at /openapi.json for authenticated clients. See [API reference](API_REFERENCE.md) for all endpoints.

The API uses a process-local, synchronized team-scoped store with fixed retention and a bounded global resource count. This initial service uses trusted host provisioning; there is no remote authentication infrastructure or production data handling. No private-key or patient-level DP ledger operations are exposed. A process restart discards stored sessions and reports. Retention does not erase previously exported copies. The original standalone HTML dashboard remains independent.

## Browser and API checks

The local smoke script scripts/test_browser_m7.py accepts an application Python, an installed Chromium browser and a private artifact directory. Install Playwright and requests into a separate test environment. It starts loopback-only Streamlit and FastAPI subprocesses, creates a synthetic queue, exercises all three workspaces, records team feedback, reconnects in a new browser session, checks a 390-pixel viewport, and opens the original standalone dashboard. It cleans up the servers and writes screenshots and a small outcome report. Browser binaries are not a package dependency. The final review used Chrome headless and Playwright 1.66.1. All checked flows completed with zero page errors.

The final Astra review identified two issues that were corrected before the last browser run. The credential widget now has a port-specific key to avoid reuse across services. Oversized numeric benchmark values and detection workloads are rejected or handled with a sanitized error. Model-version changes in reference-window comparisons are explicitly flagged. The functional checks do not replace independent security testing.
