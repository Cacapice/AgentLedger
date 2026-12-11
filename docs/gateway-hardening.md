# Gateway hardening increment

The secure gateway remains a reference implementation, not a certified security boundary. The HTTP transport is intended for loopback or a protected TLS reverse proxy; do not expose plaintext HTTP publicly. The TypeScript and MCP clients forward signed envelopes without retries. Provision keys outside agent processes, isolate the gateway database and tool credentials, and disable all legacy direct execution paths in production. The sample NetworkPolicy requires an enforcing CNI, a dedicated namespace and trusted workload labels; it is not a complete sandbox. Agents must run without host networking, privileged mode, host mounts or service-account credentials. Configure gateway egress separately for each provider.

Signed neuralese metadata binds a codec and SHA-256 commitment to the execution envelope; it does not prove the underlying payload existed or was delivered. Admission evidence records principal, tool, request, approval and delegation commitments. Delegation depth, cycles and expiry attenuation are checked. Shadow callback errors do not deny otherwise valid requests. Approval and directly scoped workload roles must be disjoint. Existing legacy APIs remain available for compatibility and must not be exposed to untrusted workloads.

## Remaining acceptance gates

- P0: mandatory routing and sandbox enforcement verified in a real deployment; workload identity issuance/revocation; atomic external-effect reconciliation (external providers cannot participate in SQLite transactions).
- P1: provider-enforced fencing, capability revocation, comprehensive DLP and trusted provenance, output policy, distributed circuit breakers and adversarial certification.
- P2: cross-language build and integration certification, full policy replay and signed portable evidence integration.

Do not retry unknown outcomes without provider reconciliation. No comparative superiority or production certification is asserted.
