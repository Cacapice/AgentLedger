import time
import pytest
from agent_ledger.secure_gateway import SecureGateway, digest
from agent_ledger.governance_evidence import export_evidence, verify_evidence, counterfactual
from agent_ledger.jcs import canonicalize_bytes
crypto = pytest.importorskip('cryptography.hazmat.primitives.asymmetric.ed25519')


def test_evidence_and_revocation(tmp_path):
    key = crypto.Ed25519PrivateKey.generate()
    calls = []
    g = SecureGateway(str(tmp_path/'db'), keys={'a':key.public_key()}, approvers=set(), scopes={'a':{'t'}}, tools={'t':lambda x: calls.append(x) or x}, validators={'t':lambda r: True}, policy='p', approval_tools=set())
    def envelope(n):
        b = dict(issuer='a', kind='execute', policy='p', expires=int(time.time())+60, nonce=n, tool='t', request={'x':1})
        return dict(body=b, signature=key.sign(canonicalize_bytes(b)).hex())
    assert g.execute(envelope('1')) == 1
    bundle = export_evidence(g,key)
    assert verify_evidence(bundle,key.public_key())
    assert counterfactual(bundle,key.public_key(),{digest({'x':1}):{'x':1}},lambda *a: False)[0]['candidate']=='DENY'
    assert calls == [1]
    bundle['body']['events'][0]['body']['tool']='changed'
    assert not verify_evidence(bundle,key.public_key())
    g.revoke('a')
    with pytest.raises(ValueError): g.execute(envelope('2'))
    assert calls == [1]
