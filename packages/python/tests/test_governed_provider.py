import time
import pytest
from agent_ledger.secure_gateway import SecureGateway, digest
from agent_ledger.fenced_provider import FencedProvider
from agent_ledger.jcs import canonicalize_bytes
crypto = pytest.importorskip('cryptography.hazmat.primitives.asymmetric.ed25519')


def test_provider_fencing_and_receipts(tmp_path):
    p = FencedProvider(str(tmp_path/'provider'), 'local')
    r = {'key':'k','value':1}
    result = p.apply(op='a',token=2,destination='local',request=r)
    assert p.receipt('a',digest(['local',r])) == result
    assert p.apply(op='a',token=2,destination='local',request=r) == result
    with pytest.raises(PermissionError): p.apply(op='b',token=1,destination='local',request=r)
    with pytest.raises(PermissionError): p.apply(op='b',token=3,destination='other',request=r)
    with pytest.raises(PermissionError): p.apply(op='a',token=3,destination='local',request={'key':'k','value':2})


def test_governed_crash_recovery(tmp_path):
    a,h = (crypto.Ed25519PrivateKey.generate() for _ in range(2))
    class Interrupted(FencedProvider):
        def apply(self, **kw):
            super().apply(**kw)
            raise RuntimeError('lost response')
    p = Interrupted(str(tmp_path/'provider'),'local')
    g = SecureGateway(str(tmp_path/'gateway'),keys={'a':a.public_key(),'h':h.public_key()},approvers={'h'},scopes={'a':{'put'}},tools={'put':lambda **kw: pytest.fail('legacy callback')},validators={'put':lambda r: True},policy='p',approval_tools={'put'},strict=True,governed=True,providers={'put':p},costs={'put':lambda r:1},destinations={'put':{'local'}})
    def sign(k,b): return {'body':b,'signature':k.sign(canonicalize_bytes(b)).hex()}
    b = dict(issuer='a',kind='execute',policy='p',expires=int(time.time())+60,nonce='n',tool='put',request={'key':'k','value':1},operation_key='business',destination='local',provenance='untrusted')
    approval = sign(h,dict(issuer='h',kind='approve',policy='p',expires=int(time.time())+60,nonce='h',binding=digest(b)))
    with pytest.raises(PermissionError): g.execute(sign(a,b))
    with pytest.raises(RuntimeError): g.execute(sign(a,b),approval)
    with pytest.raises(PermissionError): g.resume()
    assert g.reconcile(digest(['a','n']))
    assert not g.reconcile(digest(['a','n']))
    g.resume()
    with pytest.raises(PermissionError): g.execute(sign(a,b),approval)
