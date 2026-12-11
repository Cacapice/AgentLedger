# Neuralese adapter (Python, experimental)

The trusted gateway records opaque bytes as SHA-256 commitments, never decodes or logs the bytes, and independently authorizes a structured JSON request before invoking a registered tool. Codec and peer are labels, not authenticated identities. The caller must authenticate the transport and supply trusted agent/principal/run identifiers. No semantic equivalence of latent messages is claimed.

```python
from agent_ledger import AuditLogger, EffectLedger, NeuraleseAdapter, PolicyEngine

policy = PolicyEngine('limits-v1', deny_over=100)
adapter = NeuraleseAdapter(
    AuditLogger(), EffectLedger('effects.json'),
    agent_id='agent-a', principal_id='operator-a', run_id='run-1',
    authorize=lambda principal, tool, request: policy.evaluate(amount=request['amount']),
    tools={'quote': lambda amount: {'quoted': amount}},
)
result = adapter.execute(b'opaque representation', codec='latent-v1', peer='agent-b',
                         tool='quote', request={'amount': 10}, idempotency_key='quote-1')
```

The gateway emits message, decision, attempt and outcome records into the existing audit chain. Requests and results are committed using RFC 8785 hashes; retain the structured preimages separately under appropriate access controls if auditors need to inspect them. A digest is not encryption and may reveal low-entropy inputs through guessing. Use non-sensitive codec/peer labels. The existing manifest and bundle machinery can include these events and effect records without schema changes.

`compare_functional` compares ordered adapter-only events after the caller verifies complete chains and selects the relevant run. It ignores transport messages and generated correlation identifiers, but retains action, principal, request/result digests, policy identifier, decision and outcome. It is not a completeness verifier, does not execute effects, and does not prove semantic equivalence or absence of unobserved actions. Keep the full original evidence, including message commitments. An empty or partial stream is not evidence of successful execution.

## Deployment boundary

Route all consequential tools through the trusted gateway; deny direct network/tool access from untrusted agents. Authorization callback and tool registry must be trusted, and policy must validate all relevant request fields. The adapter accepts only synchronous JSON-compatible tools. A returned result is treated as a successful tool completion, not independent proof of an external write. Reconcile UNKNOWN effects with the provider; do not blindly retry. The existing file EffectLedger is single-process storage; do not use multiple independent writers. Audit and effect persistence are not atomic; reconcile interrupted runs and verify evidence completeness before certification. No TypeScript/MCP gateway parity or hosted deployment is included in this experimental addition.
