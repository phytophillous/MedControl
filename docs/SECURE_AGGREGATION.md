# M2 research privacy controls and encrypted sums

## Local controls

Use synthetic or appropriately licensed public inputs. The data_protection module provides minimize_predictions, which generates fresh random case aliases and drops scores, timestamps, confidence and uncertainty before calculating the paired error counts. Local pairing and reference consistency are preserved. The alias mapping is discarded, and the remaining task, model and study names must already be non-sensitive. De-identification has no guarantee of anonymity.

ResearchStore accepts externally provisioned bearer credentials mapped to a site and an analyst or auditor role. Analysts can create and read that site's aggregate summaries. Auditors can read that site's redacted events. Events retain time, action and outcome, with no case IDs, credentials or payloads. Unknown credentials are denied without site attribution. Known cross-site denials are attributed to the caller's own site. Distinct artifact and audit retention durations use a monotonic clock. Hosts can call purge_expired while idle. This store operates in trusted process memory, with no persistent authentication service, secure erasure or protection of exported copies.

## Exact integer sum experiment

Install the extra with `python -m pip install -e ".[secure]"`. Run `python examples/federated_evaluation.py --secure` from the repository root.

The local synthetic harness launches a fresh trusted key-holder (trustee), one process per site and a coordinator using Windows-compatible spawn. The trustee generates an ephemeral BFV context using TenSEAL, backed by Microsoft SEAL. Only the public serialization is passed to the coordinator and site processes. Each site validates its own M1 contract and counts, then encrypts the 16 count fields in PairCounts order. The coordinator adds the vectors and forwards one combined ciphertext to the trustee. The trustee checks the declared roster, decrypts once and validates the pooled count table. The report uses the same metric formulas as M1 and omits site-level plaintext counts.

The roster must have at least three distinct expected sites. Every site must submit a nonempty cohort. Missing, duplicate, malformed and out-of-bound submissions abort. A failed worker or a timeout aborts the round. There is no partial result or retry within a round. A new run generates a new ephemeral key. The plaintext modulus is 1,032,193 and the polynomial degree is 4,096. The caller sets a per-site upper bound on the number of cases. The roster size multiplied by that bound must be strictly below half the modulus. This keeps all honest count sums in the positive decoded range. No cryptographic primitive is implemented by MedControl.

## Threat model and limitations

The local processes simulate honest-but-curious participants, assuming they execute the specified code, accurately describe distinct patient cohorts and do not collude with the trustee. The harness supplying synthetic data and the privileged host are trusted. A coordinator receives public context, site identities and ciphertexts. A trustee retains the private context and receives the aggregate ciphertext and roster. Anyone receiving the pooled output sees exact counts and can make inferences about rare events. Colluding sites can subtract their contributions. One site may supply all labeled cases even with three nonempty cohorts. The roster requirement provides no minimum support for each statistic.

There is no malicious-input proof, remote authentication, durable replay protection, independent key custody, threshold decryption, dropout recovery or formal differential privacy. A malicious coordinator could submit an individual ciphertext to the trustee, which trusts the coordinator's roster assertion and prescribed computation. Local processes on the same host are not protection against the host administrator. Encrypted sums are therefore a cryptographic research experiment, not a medical data sharing service. The ResearchStore is a separate local authorization hook and does not authenticate remote nodes.

The report measures incoming ciphertext bytes from all sites, aggregate ciphertext bytes and the serialized public context size once. Total network overhead, public context replication, operating system IPC and transport security are outside these numbers.

One Windows run of the three-cohort example produced 265,679 bytes of site ciphertexts, 88,511 bytes of aggregate ciphertext and 134,142 bytes for the public context. These are sample measurements, not fixed sizes or a latency benchmark. Randomized encryption and serialization can change byte counts across runs.

## Backend evaluation

Flower 1.47.0 was installed temporarily and its SecAggPlusWorkflow interface inspected. Its workflow supports masking, secret sharing and participant reconstruction thresholds, but is designed for weighted model updates with clipping and quantization. An exact-sum adapter must prove integer round-trip parity and handle weighting explicitly. That version also requires cryptography below 51 and incompatible versions of the existing API stack. It was removed from the project environment and the previous pinned dependencies restored. Keep any future Flower experiment in an isolated environment.

TenSEAL 0.3.18 provides BFV integer operations through Microsoft SEAL without introducing a training framework. Its Windows wheel was tested with Python 3.11. An independent audit covering this exact wrapper, backend and configuration has not been verified. This is a remaining requirement before trusted deployment. Consider a separately audited protocol with authenticated participant identities and threshold key custody for later research.

References

- [Flower SecAgg+ example](https://flower.ai/docs/examples/flower-secure-aggregation.html)
- [Flower SecAgg+ workflow](https://flower.ai/docs/framework/main/en/ref-api/flwr.server.workflow.SecAggPlusWorkflow.html)
- [TenSEAL project](https://github.com/OpenMined/TenSEAL)
- [Microsoft SEAL project](https://github.com/microsoft/SEAL)
