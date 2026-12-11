# Assured key/value profile

`build_assured_gateway` is a restricted factory, not a replacement for the legacy SDK. It requires a canonical policy artifact with version 1, destination, enumerated keys and values, and integer cost. Its policy identity commits to that artifact and the evaluator version. It always enables independent approval, strict governed dispatch and input/output checks. Exact canonical value matching includes nested values. It does not classify arbitrary text or prevent covert channels in permitted values, timing, or commitments. The policy identity does not attest the running binary or deployment configuration.

Only the built-in SQLite and PostgreSQL key/value providers are accepted by this factory; neither is independently certified. The gateway remains SQLite-backed; shared PostgreSQL admission, distributed resource accounting and multi-gateway recovery are not implemented. Use one admission authority. Deploy the trusted gateway in a separate process with provider credentials unavailable to agents. Existing Kubernetes templates are not turnkey or tested. The factory is not an isolation boundary by itself.

SignedReceiptProvider now binds apply and gateway reconciliation to the exact admitted token. Its legacy receipt method remains available without token verification. A signed assertion does not prove remote enforcement.

## Reproduce

From packages/python run `python -m pytest -q tests/test_assured_profile.py`. The parameterized matrix tests three synthetic communication commitments crossed with four functional cases (authorized, forbidden value, missing approval, allowed nested value). Each uses a fresh gateway and provider. These are conditional governance invariance tests, not experiments on learned latent communication, decoders, or leakage. The signed request authenticates the issuer's commitment, not the origin of the underlying communication.

## Outstanding release gates

Mandatory out-of-process mediation and live isolation; shared transactional admission; concrete authenticated third-party adapters; arbitrary-data input/output DLP and recipient binding; authenticated communication provenance and leakage experiments; reproducible images; policy evaluator binary attestation; PostgreSQL, MCP, cross-language and adversarial certification.
