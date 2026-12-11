import json
import pytest
from agent_ledger import AuditLogger, JsonlSink, EffectLedger, NeuraleseAdapter, compare_functional, verify_chain
from agent_ledger.core import PolicyBlockedError
from agent_ledger.effects import EffectConflictError
from agent_ledger.policy import PolicyDecision


def test_neuralese(tmp_path):
    calls = []
    def run(name, payload, amount=3, allow=True):
        path = tmp_path / (name + '.jsonl')
        adapter = NeuraleseAdapter(AuditLogger(sink=JsonlSink(path)), EffectLedger(tmp_path / (name + '.effects')),
            agent_id='agent', principal_id='operator', run_id=name,
            authorize=lambda p,t,r: PolicyDecision('ALLOW' if allow else 'DENY', '', 'p1'),
            tools={'write': lambda amount: calls.append(amount) or {'amount': amount}})
        args = dict(codec='latent-v1', peer='peer', tool='write', request={'amount': amount}, idempotency_key='one')
        if allow:
            assert adapter.execute(payload, **args) == {'amount': amount}
        else:
            with pytest.raises(PolicyBlockedError): adapter.execute(payload, **args)
        assert verify_chain(path)['valid']
        assert payload.hex() not in path.read_text()
        events = [json.loads(line) for line in path.read_text().splitlines()]
        if allow:
            with pytest.raises(EffectConflictError): adapter.execute(payload, **args)
        return events
    a = run('a', b'opaque-alpha')
    b = run('b', b'opaque-beta')
    c = run('c', b'opaque-gamma', 4)
    d = run('d', b'opaque-delta', allow=False)
    assert compare_functional(a,b).equivalent
    assert not compare_functional(a,c).equivalent
    assert not compare_functional(a,d).equivalent
    assert calls == [3,3,4]
