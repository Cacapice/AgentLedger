import time
import pytest
from agent_ledger.secure_gateway import SecureGateway, digest
from agent_ledger.jcs import canonicalize_bytes

crypto = pytest.importorskip('cryptography.hazmat.primitives.asymmetric.ed25519')


def test_gateway(tmp_path):
    keys = {x: crypto.Ed25519PrivateKey.generate() for x in ('agent', 'human')}
    def sign(issuer, kind, **kw):
        body = dict(issuer=issuer, kind=kind, policy='p', expires=int(time.time())+60, **kw)
        return dict(body=body, signature=keys[issuer].sign(canonicalize_bytes(body)).hex())
    g = SecureGateway(str(tmp_path/'db'), keys={k:v.public_key() for k,v in keys.items()},
                      approvers={'human'}, scopes={'agent': {'quote'}}, tools={'quote': lambda amount: amount},
                      validators={'quote': lambda r: type(r['amount']) is int}, policy='p', approval_tools={'quote'})
    req = sign('agent','execute', tool='quote', request={'amount': 1}, nonce='1')
    with pytest.raises(PermissionError): g.execute(req)
    approval = sign('human','approve', binding=digest(req['body']), nonce='a')
    assert g.execute(req, approval) == 1
    with pytest.raises(PermissionError): g.execute(req, approval)
    g.stop()
    req2 = sign('agent','execute', tool='quote', request={'amount': 2}, nonce='2')
    with pytest.raises(PermissionError): g.execute(req2)
