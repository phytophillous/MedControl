# Research threat model

Use synthetic or appropriately licensed public material only. Do not upload clinical files. Use random study keys and remove identifiers, free text, DICOM headers and burned-in identifiers upstream. This software cannot guarantee anonymity. Do not put secrets or patient data in provenance, URLs, feedback or logs. Store keys outside the repository. Restrict access to authorized users and encrypted storage. Delete exports and session data after approved retention ends.

## Site experiments

For M2, see [local data protection and encrypted sums](SECURE_AGGREGATION.md). The optional BFV prototype performs a local encrypted aggregation with a separate trustee and a complete nonempty roster. Production transport, independent audit and privacy accounting remain open.

The M1 round coordinator in `medcontrol.federated` adds a versioned study contract, roster validation, missing-case accounting and byte counts to the plaintext simulation. See [multi-site evaluation](FEDERATED_EVALUATION.md).

privacy.local reduces a complete paired label panel to four counts (neither, second only, first only, both wrong), model versions, task and label. Counts expose cohort size, marginal and joint errors, and can reveal rare events. aggregate assumes disjoint sites and pools plaintext tables. It cannot detect repeated patients across sites. Pooled phi can differ from within-site phi. Do not average site AUROCs to obtain a pooled AUROC.

An honest-but-curious coordinator, colluding sites, forged records and repeated overlapping queries are risks. SecureSum is only a client interface. Before networking, require authenticated encrypted transport, approved cohorts, minimum participation, replay controls, suppression of small groups, audited query limits and review of dropout and collusion assumptions. Evaluate [Flower SecAgg+](https://flower.ai/docs/framework/main/en/ref-api/flwr.server.workflow.SecAggPlusWorkflow.html) for integer summation with explicit bounds, encoding tests and no unintended example reweighting. Consider audited MPC for nonadditive functions. Neither backend is deployed.

noise_trial measures relative L1 distortion with seeded Laplace noise of scale 1/epsilon and nonnegative clipping. One add/remove contribution to one cell is assumed. The illustrative pure-DP target would use delta zero. Reusing seeds, repeated releases and multiple contributions invalidate naive accounting. No DP guarantee is provided. [Opacus](https://opacus.ai/api/privacy_engine.html) is a training option for future learned models. Record clipping norm, sampling rate, noise multiplier, steps, accountant and achieved epsilon at a prespecified delta alongside held-out utility.

## Experimental integrity

Install the crypto extra. Use crypto.sign(manifest, key) and crypto.verify(manifest, signature, trusted_public_key) with caller-managed Ed25519 or [ML-DSA](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/mldsa/) keys. Verify against an independently provisioned key. Preserve the exact canonical JSON rules and include file digests for every artifact to be authenticated. Rotate keys and restrict signing outside the evaluation process. Signatures alone provide no confidentiality.

Run crypto.trial() repeatedly in an isolated process. Compare signing pairs and key establishment pairs separately. X25519 exchanges ephemeral public keys and ML-KEM-768 encapsulates to a public key. Report public and payload bytes separately. Private bytes reflect library serialization including seed forms. CPU clock resolution can yield zeros. Python peak allocations exclude native memory. Timings include generation and verification or agreement. No handshake or network protocol is implemented.
