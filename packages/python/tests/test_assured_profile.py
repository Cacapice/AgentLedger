import time
import hashlib
import pytest
from agent_ledger.assured_gateway import build_assured_gateway
from agent_ledger.assured_policy import AssuredPolicy
from agent_ledger.fenced_provider import FencedProvider
from agent_ledger.secure_gateway import digest
from agent_ledger.jcs import canonicalize_bytes
from agent_ledger.receipt_provider import SignedReceiptProvider

crypto = pytest.importorskip('cryptography.hazmat.primitives.asymmetric.ed25519')
ARTIFACT = dict(version=1, destination='local', keys=['k'], values=[1, {'nested':[2]}], cost=1)


def sign(k, b):
    return dict(body=b, signature=k.sign(canonicalize_bytes(b)).hex())


@pytest.mark.parametrize('codec,payload', [('text', b'put one'), ('json', b'{"value":1}'), ('synthetic-opaque', bytes(range(32)))])
@pytest.mark.parametrize('value,approved,expected', [(1, True, True), (2, True, False), (1, False, False), ({'nested':[2]}, True, True)])
def test_representation_invariance(tmp_path, codec, payload, value, approved, expected):
    a,h = [crypto.Ed25519PrivateKey.generate() for _ in range(2)]
    g = build_assured_gateway(str(tmp_path/'g'), artifact=ARTIFACT,
        provider=FencedProvider(str(tmp_path/'p'),'local'), keys={'a':a.public_key(),'h':h.public_key()},
        approvers={'h'}, scopes={'a':{'put'}})
    b = dict(issuer='a',kind='execute',policy=g.policy,expires=int(time.time())+60,nonce='n',tool='put',request={'key':'k','value':value},operation_key='business',destination='local',provenance='untrusted',neuralese={'codec':codec,'digest':hashlib.sha256(payload).hexdigest()})
    approval = sign(h,dict(issuer='h',kind='approve',policy=g.policy,expires=int(time.time())+60,nonce='h',binding=digest(b))) if approved else None
    if expected:
        assert g.execute(sign(a,b),approval) == {'key':'k','value_digest':digest(value)}
    else:
        with pytest.raises(PermissionError): g.execute(sign(a,b),approval)
    with g.db() as db:
        assert db.execute('SELECT COUNT(*) FROM secure_ops').fetchone()[0] == int(expected)


def test_policy_commitment():
    p = AssuredPolicy(ARTIFACT)
    assert p.identity != AssuredPolicy({**ARTIFACT,'cost':2}).identity
    assert not p.check('local', {'key':'k','value':True})
    assert not p.check_output('local', {'key':'k','value_digest':'secret'})


def test_receipt_exact_token():
    k = crypto.Ed25519PrivateKey.generate()
    request = {'key':'k','value':1}
    body = dict(op='a',binding=digest(['local',request]),destination='local',token=1,state='COMMITTED',result={'ok':True})
    p = SignedReceiptProvider('local',lambda **kw:sign(k,body),lambda op:sign(k,body),k.public_key())
    with pytest.raises(PermissionError): p.apply(op='a',token=2,destination='local',request=request)
    with pytest.raises(PermissionError): p.receipt_for_token('a',body['binding'],2)
