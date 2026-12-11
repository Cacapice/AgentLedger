# Assurance upgrade

This incremental release moves reconciliation lookups outside the SQLite write transaction, bounds caller wait to five seconds and limits outstanding lookups to eight per gateway. Timed-out threads are not forcibly terminated; integrations must implement transport deadlines. State and dispatch binding are rechecked before committing a receipt.

PostgreSQL providers allocate resource-scoped tokens using a durable allocation table, initialized above the existing committed fence. Admission and budgets remain local SQLite; this is not shared admission. All writers must use the allocator and provider credentials must remain trusted. Allocation can leave gaps and occurs inside the local admission transaction.

SignedReceiptProvider verifies Ed25519 receipts with a pinned key, including destination and positive token. It does not prove actual remote fencing or compare the token with the admission token. Legacy receipt providers remain available.

RecursiveDestinationPolicy checks leaf paths for input and output separately; unknown paths and empty containers fail closed. It is optional, uses a trusted classifier, and does not enforce network egress or required-field schemas. Output policy is keyed by provider destination, not recipient identity.

Remaining: mandatory out-of-process mediation, shared admission, concrete certified remote providers, mandatory information policies, content-addressed deterministic policy, turnkey deployment and isolation testing, authenticated neuralese provenance and representation-invariance experiments. No covert-channel containment claim.
