import time
import pytest
from agent_ledger.secure_gateway import SecureGateway
from agent_ledger.jcs import canonicalize_bytes
from agent_ledger.governance_evidence import export_evidence, checkpoint, verify_evidence, disclose_event, verify_event
crypto = pytest.importorskip('cryptography.hazmat.primitives.asymmetric.ed25519')


def test_consolidated_admission(tmp_path):
    key = crypto.Ed25519PrivateKey.generate()
    calls = []
    g = SecureGateway(str(tmp_path/'db'), keys={'a':key.public_key()}, approvers=set(), scopes={'a':{'t'}}, tools={'t':lambda x: calls.append(x) or x}, validators={'t':lambda r: True}, policy='p', approval_tools=set(), strict=True, costs={'t':lambda r:r['x']}, destinations={'t':{'local'}}, max_cost=3)
    def req(n, op, x=2, dest='local'):
        b = dict(issuer='a', kind='execute', policy='p', expires=int(time.time())+60, nonce=n, tool='t', request={'x':x}, operation_key=op, destination=dest, provenance='untrusted')
        return dict(body=b, signature=key.sign(canonicalize_bytes(b)).hex())
    assert g.execute(req('1','business')) == 2
    old = export_evidence(g,key)
    anchor = checkpoint(old,key.public_key())
    for r in [req('2','business'), req('3','other'), req('4','third',1,'outside')]:
        with pytest.raises(PermissionError): g.execute(r)
    assert g.execute(req('5','third',1)) == 1
    bad = req('6','bad'); bad['signature']='00'
    with pytest.raises(Exception): g.execute(bad)
    assert calls == [2,1]
    new = export_evidence(g,key)
    assert verify_evidence(new,key.public_key(),checkpoint=anchor)
    assert not verify_evidence(old,key.public_key(),checkpoint=checkpoint(new,key.public_key()))
    packet = disclose_event(new,0,key)
    assert verify_event(packet,key.public_key())
    packet['event']['body']['cost']=999
    assert not verify_event(packet,key.public_key())
    with g.db() as db:
        assert db.execute('SELECT SUM(cost) FROM secure_reservations').fetchone()[0]==3
        assert db.execute("SELECT COUNT(*) FROM secure_events WHERE body LIKE '%REJECTED_OR_FAILED%'").fetchone()[0]==1
