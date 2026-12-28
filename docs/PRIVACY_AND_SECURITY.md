# Research threat model

Use synthetic or appropriately licensed public material only. Do not upload clinical files. Use random study keys and remove identifiers, free text, DICOM headers and burned-in identifiers upstream. This software cannot guarantee anonymity. Do not put secrets or patient data in provenance, URLs, feedback or logs. Store keys outside the repository. Restrict access to authorized users and encrypted storage. Delete exports and session data after approved retention ends.

The tested Pillow dependency has an open [ImageMath crash advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). The existing workflows do not call the affected operators. Keep image preparation limited to the approved public sources and upgrade to the official patched release once published. See the [release exposure assessment](RELEASE_REVIEW.md).

## Site experiments

For M2, see [local data protection and encrypted sums](SECURE_AGGREGATION.md). The optional BFV prototype performs a local encrypted aggregation with a separate trustee and a complete nonempty roster. Production transport, independent audit and privacy accounting remain open.

The M1 round coordinator in `medcontrol.federated` adds a versioned study contract, roster validation, missing-case accounting and byte counts to the plaintext simulation. See [multi-site evaluation](FEDERATED_EVALUATION.md).

privacy.local reduces a complete paired label panel to four counts (neither, second only, first only, both wrong), model versions, task and label. Counts expose cohort size, marginal and joint errors, and can reveal rare events. aggregate assumes disjoint sites and pools plaintext tables. It cannot detect repeated patients across sites. Pooled phi can differ from within-site phi. Do not average site AUROCs to obtain a pooled AUROC.

An honest-but-curious coordinator, colluding sites, forged records and repeated overlapping queries are risks. SecureSum is only a client interface. Before networking, require authenticated encrypted transport, approved cohorts, minimum participation, replay controls, suppression of small groups, audited query limits and review of dropout and collusion assumptions. Evaluate [Flower SecAgg+](https://flower.ai/docs/framework/main/en/ref-api/flwr.server.workflow.SecAggPlusWorkflow.html) for integer summation with explicit bounds, encoding tests and no unintended example reweighting. Consider audited MPC for nonadditive functions. Neither backend is deployed.

noise_trial measures relative L1 distortion with seeded Laplace noise of scale 1/epsilon and nonnegative clipping. It remains a utility demonstration. The M3 optional [private release module](DIFFERENTIAL_PRIVACY.md) uses OpenDP integer noise for bounded patient-level counts, with pure-DP accounting and persistent release retries under a trusted-curator model. Opacus remains a training option for future learned models.

## Experimental integrity

Install the crypto extra. Use crypto.sign(manifest, key) and crypto.verify(manifest, signature, trusted_public_key) with caller-managed Ed25519 or [ML-DSA](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/mldsa/) keys. Verify against an independently provisioned key. Preserve the exact canonical JSON rules and include file digests for every artifact to be authenticated. Rotate keys and restrict signing outside the evaluation process. Signatures alone provide no confidentiality.

M4 extends these operations with signed manifests, separately provisioned active keys, durable replay protection and a signed HPKE message experiment using local process IPC. See [post-quantum security](POST_QUANTUM_SECURITY.md) for the repeated benchmarks, encrypted key serialization and threat assumptions. Remote provisioning and deployment remain open.
