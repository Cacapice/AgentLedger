import pytest
from agent_ledger.production_boundary import DestinationPolicy, require_legacy_allowed
from agent_ledger.receipt_provider import ReceiptProvider
from agent_ledger.secure_gateway import digest


def test_legacy_disabled(monkeypatch):
    monkeypatch.setenv('AGENTLEDGER_GOVERNED_ONLY', '1')
    with pytest.raises(PermissionError):
        require_legacy_allowed()


def test_information_policy():
    p = DestinationPolicy({'public': {'message': {'public'}}}, lambda k,v: 'public' if v == 'approved' else 'secret')
    assert p.check('public', {'message':'approved'})
    assert not p.check('public', {'message':'secret'})
    assert not p.check('public', {'message':'approved','classification':'public'})
    assert not p.check('other', {'message':'approved'})


def test_receipt_binding_and_no_retry():
    request = {'key':'k','value':1}
    binding = digest(['local',request])
    calls = []
    def submit(**kw):
        calls.append(kw)
        raise TimeoutError()
    p = ReceiptProvider('local',submit,lambda op: {'op':op,'binding':binding,'state':'COMMITTED','result':{'ok':True}})
    with pytest.raises(TimeoutError):
        p.apply(op='a',token=1,destination='local',request=request)
    assert p.receipt('a',binding) == {'ok':True}
    assert len(calls) == 1
    with pytest.raises(PermissionError):
        p.receipt('a','wrong')
