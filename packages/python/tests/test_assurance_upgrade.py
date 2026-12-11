import pytest
from agent_ledger.production_boundary import RecursiveDestinationPolicy
from agent_ledger.receipt_provider import SignedReceiptProvider
from agent_ledger.secure_gateway import digest
from agent_ledger.jcs import canonicalize_bytes


def test_recursive_policy():
    p = RecursiveDestinationPolicy({'d': {('items','*','text'): {'public'}}}, {'d': {('ok',): {'public'}}}, lambda path,v: 'secret' if v == 'secret' else 'public')
    assert p.check('d', {'items':[{'text':'hello'}]})
    assert not p.check('d', {'items':[{'text':'secret'}]})
    assert not p.check('d', {'items':[{'text':'hello','extra':1}]})
    assert p.check_output('d', {'ok':True})
    assert not p.check_output('d', {'ok':'secret'})


def test_signed_receipt():
    crypto = pytest.importorskip('cryptography.hazmat.primitives.asymmetric.ed25519')
    key = crypto.Ed25519PrivateKey.generate()
    binding = digest(['d', {'key':'k'}])
    body = dict(op='a', binding=binding, destination='d', token=1, state='COMMITTED', result={'ok':True})
    envelope = dict(body=body, signature=key.sign(canonicalize_bytes(body)).hex())
    p = SignedReceiptProvider('d', lambda **kw: envelope, lambda op: envelope, key.public_key())
    assert p.receipt('a', binding) == {'ok':True}
    body['result'] = {'ok':False}
    with pytest.raises(Exception): p.receipt('a', binding)
