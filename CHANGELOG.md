## Unreleased — October 2026 engineering alignment

- Modernize Python packaging license metadata and CI optional-dependency coverage.
- Align SDK and MCP TypeScript compiler ranges; add MCP build verification.
- Document interoperability, supply-chain, privacy, and production-validation gaps without claiming certification.

## 0.6.0

- RFC 8785 JCS canonicalization for signed evidence.
- Signed SHA-256 Merkle run manifests.
- TypeScript runtime/effect parity.
- MCP run/effect/manifest/replay tools.
- Non-effecting replay and divergence reports.

## 0.4.1 — 2026-09-10
- Fixed deployment packaging so nested `npm install` does not query the public registry for unpublished `@agent-ledger/sdk`.
- MCP now resolves the bundled TypeScript SDK through `file:../../packages/typescript`.
- Aligned monorepo package versions to 0.4.1.

## 0.4.0 — 2026-09-10
- Agent Operations: fleet health, loop detection, version regression, failure clustering, and `doctor --production`.

## 0.3.2 — 2026-09-10

- Added canonical Scuderia dogfood command `agent-ledger dogfood-scuderia`.
- The demo performs a real read-only live indexability observation of the Scuderia Maxima page and records it as `scuderia-indexability-agent`.
- Python SDK now exposes the hosted ingestion acknowledgement/`alr_...` receipt on the returned in-memory event without changing the persisted local hash-chain record.
- Added canonical five-minute quickstart and public-demo documentation.
- New signup first SDK keys include `audit:read` so newly created developers can record and immediately verify their first receipt. Existing keys are unchanged and may need an `audit:read` replacement key.
- Added regression coverage proving hosted receipt metadata does not invalidate the local source chain.

## 0.3.1 — 2026-09-10

- Fixed monorepo workspace dependency alignment so `npm install` from `services/ingestion` resolves the bundled `@agent-ledger/sdk` workspace instead of querying npm for unpublished `@agent-ledger/sdk@0.2.0`.
- Aligned MCP and TypeScript SDK package versions at 0.3.1.

## 0.3.0 — 2026-09-10
- Developer Adoption Release: action receipts, verify API/CLI, OpenAI Agents processor, OTel bridge, policy primitive, MCP receipt/policy tools, six examples.

## 0.2.2 — 2026-09-10

- Paid billing defaults to monthly auto-renew with Venmo preferred.
- Added recurring Venmo provider-adapter hooks and scheduled renewal processing.
- Added safe `Venmo_Business_QR` fallback when recurring authorization is unavailable.
- Added subscription status/cancellation endpoints and migration `0006_monthly_venmo_autorenew.sql`.
- QR payment is explicitly not treated as recurring-debit authorization.

## v4.4.3 — Masked Venmo Business QR

- Embedded the provided Venmo business QR as `site/assets/Venmo_Business_QR.jpg`.
- Public checkout/API surfaces use the neutral alias `Venmo_Business_QR`; the underlying Venmo destination remains private server configuration.
- External `VENMO_BUSINESS_QR_URL` remains an optional override.
- Removed the public Venmo profile link/username from checkout payloads and UI.
- Corrected the Scale plan retention constant to 30 days and added regression coverage enforcing 30-day retention across every tier.

## v4.4.2 — Uniform 30-Day Retention
- Standardized tenant audit-event retention to 30 days across Developer, Starter, Pro, Governance, Scale, and Enterprise.
- Added forward migration 0005 to update existing tenants and plan catalog entries.
- Updated signup defaults, provisioning defaults, billing entitlements, retention fallback, pricing site, and tenancy documentation.

## v4.4.1 — Self-Service Launch
- Completed signup/login/tenant provisioning, RBAC, API-key management, dashboard, Stripe-compatible entitlements, retention, external anchor/signing hooks, inventory, audit search/export and package release automation.

## v0.3.0 / Scuderia v4.4.0

- Added commercial SaaS billing/control-plane routes with Venmo checkout defaults for `Venmo_Business_QR`.
- Added tenant-scoped Venmo order creation, payment-reference submission, admin verification/rejection, and verified-payment entitlement activation.
- Set self-service pricing to Starter $20, Pro $49, Governance $99, Scale $249 per month.
- Tightened paid event capacity to 50K / 250K / 1M / 5M events per month.
- Added upgrade-pressure signals at 50%, 75%, and 90% utilization, with hard ingestion stop at 100%.
- Added forward migration `0003_tighten_paid_capacity.sql` for existing tenants.

# Changelog

## 0.1.0 — 2026-09-10

Initial distributable product extraction from the Scuderia v4.3.8 audit subsystem.

Added Python SDK/CLI, TypeScript SDK, MCP server, commercial hosted-ingestion Worker, D1 multi-tenant schema, hourly usage metering, API-key hashing/scopes, idempotent event ingestion, OpenAPI contract, product licensing boundary, examples, architecture/distribution documentation, and developer landing page.

## 0.2.0 — 2026-09-10

Commercial SaaS control-plane foundation: tenant billing and entitlement periods, Venmo QR/manual reconciliation flow, admin verify/reject actions, checkout UI, and lower early-adoption thresholds. Current monthly pricing: Developer $0, Starter $20, Pro $49, Governance $99, Scale $249. Public Venmo billing alias: `Venmo_Business_QR`; exact QR image remains deployment-configurable via `VENMO_BUSINESS_QR_URL`.

## 0.5.0
- Restored transactional balance, spending-limit, and request-bound idempotency primitives expected by the safety test suite.
- Added durable run/checkpoint storage with leases and fencing tokens for stale-worker rejection.
- Added a persistent external-effect lifecycle with explicit `UNKNOWN` state and reconciliation semantics.
- Added optional Ed25519 evidence signing and key fingerprints via the `crypto` extra.
- Fixed Python src-layout pytest discovery and public npm workspace references.
- Added runtime/effect tests and documentation.

## 0.7.0
- Added language-neutral runtime contract and shared semantic conformance fixtures.
- Added native Go and Rust runtime-core baselines alongside Python and TypeScript.
- Added SQLite WAL, DB-API Postgres/MySQL, local blob, and S3/MinIO-compatible adapter seams.
- Added framework runtime facades for LangGraph, LangChain, CrewAI, AutoGen, OpenAI Agents SDK, LlamaIndex, and Semantic Kernel.
- Added four-language GitHub Actions conformance matrix.

## 0.8.0
- Real PostgreSQL, MySQL and MinIO CI integration certification.
- Distributed TTL leases, heartbeats and monotonically increasing fencing tokens.
- Adapter certification and deterministic failure-injection utilities.
- Framework-native LangGraph, OpenAI Agents SDK and CrewAI examples.
- Production differentiation roadmap centered on portable evidence, reconciliation and evidence-aware operations.

## Unreleased — experimental neuralese adapter

- Add opaque payload commitments, policy-mediated structured tool execution, and functional replay comparison in Python.

- Experimental Python trusted gateway guardrails: durable admission limits, scoped approvals and emergency stop.

- Added experimental signed secure gateway with scoped delegation, transactional admission evidence and shadow policy.

- Harden signed delegation and approval role separation; add gateway HTTP transport, TypeScript/MCP forwarding and reference network policy.

- Added durable gateway issuer revocation, signed evidence snapshots, counterfactual replay and restricted namespace baseline.

## Unreleased — consolidated gateway

- Integrate resource reservations and business idempotency into signed admission.
- Add bounded TLS transport, rejection evidence and Merkle checkpoint/disclosure support.

- Added opt-in governed provider dispatch, transactional reference fencing and receipt reconciliation.

- Add opt-in legacy execution rejection, destination classification policy, PostgreSQL fenced provider, receipt adapter and gateway client regression.
