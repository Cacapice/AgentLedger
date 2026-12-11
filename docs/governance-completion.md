# Governance hardening increment

The gateway now supports durable issuer revocation, signed portable gateway snapshots, hash-chain verification and counterfactual evaluation against separately retained request preimages. Candidate policy callbacks must be trusted and side-effect-free; this is not a sandbox for policy code. Snapshots attest to the exported chain, not its completeness relative to an external checkpoint. Use a separate evidence signing key and publish checkpoints externally. Revocation is prospective, not cancellation of in-flight operations. Rotate by provisioning a new issuer ID and revoking the old one through a trusted administrator; key issuance remains external.

The dedicated namespace manifest adds restricted Pod Security Admission and default-deny networking. It intentionally does not enable gateway connectivity; operators must configure a narrowly scoped allow rule for their actual gateway and verify the CNI. No cluster or container runtime was available for certification.

## Release gates still open
- Mandatory mediation and sandbox/egress bypass testing in an actual deployment.
- Authenticated workload provisioning and rotation orchestration; revocation of in-flight authority is not guaranteed.
- Provider-side fencing, independent external reconciliation and crash recovery; SQLite cannot atomically commit remote effects.
- Comprehensive DLP, provenance enforcement, output inspection and distributed circuit breakers.
- MCP build, cross-language integration and adversarial certification.
- Unified selective-disclosure certificates and external checkpoints; gateway snapshots are a separate evidence format.
- Independent competitor benchmarks.

Local Python regression: 57 passed, 3 skipped. No claim of production certification.
