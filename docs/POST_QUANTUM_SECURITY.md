# M4 integrity and authenticated message protection

The optional crypto extra implements research integrity and communication experiments with cryptography 51.0.1. The existing crypto.sign, crypto.verify and crypto.trial APIs remain available.

## Signed round manifests

The integrity module constructs an immutable versioned RoundManifest containing sender, recipient, round, purpose, message ID, signing algorithm, signing-key fingerprint and sorted named SHA-256 artifact digests. The signature covers a domain-separated canonical JSON representation. Call sign_manifest with the actual bytes of every artifact and verify_manifest with independently trusted keys and the expected context and bytes.

TrustedKeyRegistry accepts Ed25519 or ML-DSA-65 public keys provisioned by a trusted administrator. Register one active key per sender. rotate replaces the key and retires the previous fingerprint in the running registry. revoke removes the active key. A verifier uses current trust configuration and rejects unknown, retired or mismatched keys. Restore the current trusted configuration after restart and synchronize rotation across any parallel verifier processes.

ReplayLedger retains accepted slots in SQLite. verify_and_consume verifies the entire signed manifest again while holding the registry lock and commits an atomic insertion before returning. One artifact bundle may be accepted per sender, recipient, round and purpose. Message IDs are also unique per sender. Fresh nonces, signatures and key rotation cannot authorize a duplicate slot. Keep the durable database associated with the recipient. The implementation cannot prevent an administrator from replacing or restoring an older database.

For private keys, key_storage.export_encrypted_key and load_encrypted_key provide password-encrypted PKCS#8 PEM for Ed25519, ML-DSA-65 and ML-KEM-768. Loading checks the expected algorithm. The caller must provision strong passwords independently, protect the file and backups, and keep both outside the repository. No passwords or private keys are written by the library. Real deployments require independent key custody, access revocation, secure backup and a trusted key distribution procedure.

## Protected site summaries

secure_messages seals a validated M1 SiteSummary using the library HPKE suite ML-KEM-768, HKDF-SHA256 and AES-256-GCM. The sender obtains the receiver public key from a trusted source; the receiver obtains the sender's active signing key independently. The HPKE context binds the protocol, suite, identities, public-key identifiers, round, expected contract digest, cohort and logical message ID.

The public envelope contains the ciphertext and signed manifest. The signature binds ciphertext bytes, the receiver public key and the expected public round contract via digests. No plaintext-count digest is included. The receiver checks the size, JSON structure and expected message ID, verifies the signature and artifact hashes, decrypts, validates the inner SiteSummary, then atomically consumes the slot before returning it. Invalid signed ciphertext does not consume a slot. ML-DSA-65 provides post-quantum signing in the default example; the generic manifest API also supports Ed25519.

Run the local two-process synthetic example after installing the crypto extra.

```bash
python examples/pqc_exchange.py path/to/local-replay.sqlite
```

In the demonstration the trusted harness provisions public keys and transports an encrypted message over process IPC. The signer's private key stays in the sender process and the receiver generates its ML-KEM private key inside the receiver process. One measured envelope was 9,868 bytes, including the hex-encoded signature, base64 ciphertext and public metadata.

HPKE base mode protects message contents and detects ciphertext modifications. The separate signature authenticates the sender under the provisioned keys. The local IPC prototype has no remote authenticated provisioning, TLS session, production transport, endpoint hardening, delivery guarantees, or independent audit. It does not provide forward secrecy against later compromise of the receiver's static private key. Metadata and ciphertext length remain visible and may leak information about the input size. Treat contract metadata as public and use only synthetic or appropriately licensed public data. A crash after replay commit but before downstream processing can lose a message; production delivery needs transactional coordination with the application.

This protects one site summary in transit. A receiver can read that site's counts after decryption. It is separate from the M2 encrypted sum and M3 trusted-curator release. Secure aggregation and differential privacy must retain their documented contribution and trust assumptions if these components are composed.

## Repeated benchmarks

Run `python examples/pqc_benchmark.py --repetitions 30 --payload-size 1024`. The checked-in machine-readable [sample report](../benchmarks/pqc_m4.json) contains 30 measured repetitions after one warm-up per algorithm. Each measurement includes key generation and the entire local round trip. Signing measures signing and verification of the same small manifest. X25519 uses bilateral ephemeral key agreement, and ML-KEM uses key generation, encapsulation and decapsulation. The HPKE cases encrypt and decrypt a fixed 1,024-byte synthetic message. The two HPKE cases use the same KDF and AEAD, with different KEMs.

Example measurements on Windows, Python 3.11.4 and cryptography 51.0.1:

| Algorithm | Median wall time (microseconds) | p95 wall time (microseconds) | Public key bytes | Operation payload bytes |
|---|---:|---:|---:|---:|
| Ed25519 | 251.6 | 282.1 | 32 | 64 |
| ML-DSA-65 | 442.85 | 868.6 | 1952 | 3309 |
| X25519 | 175.05 | 186.4 | 32 | 32 |
| ML-KEM-768 | 304.25 | 334.5 | 1184 | 1088 |
| HPKE-X25519 | 260.05 | 313.0 | 32 | 1072 |
| HPKE-ML-KEM-768 | 367.5 | 413.9 | 1184 | 2128 |

The JSON also records minimum and maximum times, CPU time, Python peak allocated bytes and private serialization lengths. p95 uses the nearest-rank definition. CPU clock resolution can yield zeros, and tracemalloc excludes native allocations. Private-key lengths reflect serialized forms such as seeds. The operation payload is the signature, exchanged public key, encapsulation or HPKE ciphertext as appropriate. Public-key provisioning, signatures around HPKE, outer encoding, network framing and storage cost are separate. The sample is machine-specific, with no inference about performance on other machines or equivalent security levels.

## References

- [Cryptography HPKE](https://cryptography.io/en/51.0.0/hazmat/primitives/hpke/)
- [Cryptography ML-KEM](https://cryptography.io/en/51.0.0/hazmat/primitives/asymmetric/mlkem/)
- [Cryptography ML-DSA](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/mldsa/)
- [RFC 9180 security considerations](https://www.rfc-editor.org/rfc/rfc9180.html#section-9)
