# Consolidated gateway release

The signed SecureGateway now reserves cost and rolling rate capacity in the same SQLite transaction as nonce, business-operation identity, approval consumption and admission evidence. Use a fresh database for strict deployments; older databases lack historical cost reservations. Costs are conservative and not refunded. Strict mode requires explicit cost and destination rules for every tool, a stable operation_key, and untrusted provenance marking. Destination rules check the signed declaration; trusted tool code must independently bind actual network destinations. Agent-supplied provenance is not trusted provenance. Legacy Guardrails and NeuraleseAdapter remain compatibility APIs, not security boundaries. Do not expose their tool registries or provider credentials to untrusted agents.

Remote HTTP binds require a TLS context; worker concurrency is bounded. Configure certificate validation in clients and preferably mutual TLS. The service remains a reference transport, not an internet-facing hardened server. Signed snapshots now include a Merkle root; store checkpoint() output independently and supply it to verify_evidence() to verify append-only extension. disclose_event() and verify_event() provide signed selective event inclusion using existing Merkle primitives. Earlier snapshots without roots require legacy verification. Inclusion does not prove external effect truth or completeness after the last checkpoint.

## Outstanding acceptance gates

- Mandatory mediation across legacy SDKs and actual isolated deployments; CNI and sandbox bypass tests.
- Provider-enforced fencing, independent reconciliation, distributed crash recovery.
- Trusted workload issuance, rotation, policy content commitments, authenticated provenance and comprehensive destination-bound DLP.
- Unified execution certificates across gateway, effect ledger and run manifests; verified functional comparison.
- Cross-language/MCP builds, conformance, adversarial certification and competitor benchmarks.

Local tests cover signed admission, business replay, cost exhaustion, destination rejection, invalid signature evidence, checkpoint rollback and disclosure tampering. No claim of production certification.
