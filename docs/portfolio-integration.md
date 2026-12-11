# Portfolio integration candidate

`agent_ledger.portfolio` defines a versioned interchange envelope for observations, source revision, evidence digests, limitations and observation status. It never grants publication authority or scientific qualification. A digest checks integrity against an expected digest, not authorship or scientific validity. Downstream consumers must verify actual artifact bytes and authenticate their origin.

Run `PYTHONPATH=packages/python/src python assurance/export_portfolio.py --revision YOUR_COMMIT --experiment assurance/experiment-result.json` to generate a candidate input. This is an AgentLedger-native interchange format, not the native High-Trust Evidence API. No sibling repository is bundled or modified.

| Target | Intended adapter | Status |
|---|---|---|
| High-Trust Evidence | Native ScientificResult and qualification obligations | Pending API integration |
| Benchmark Stewardship | Time series of comparable governance observations | Pending |
| TransferMod | Declared coverage and decision discrepancy | Pending |
| Optimizer Geometry | Controlled representation transformations | Pending |
| Maritime Intent Probe | Construct validity controls | Pending |
| Bayesian Inferential Fidelity | Uncertainty and estimand mapping | Pending |

The internal CI gate rejects skipped, failed or empty shared-admission test reports and unexpected experiment counts. It is not a production release gate: live isolation, immutable dependencies, cross-language parity, performance, confidentiality and independent review remain outstanding. Production qualification is always false in the generated report.
