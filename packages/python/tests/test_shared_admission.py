import multiprocessing as mp
import os, time
import pytest
from agent_ledger.shared_gateway import build_shared_gateway
from agent_ledger.secure_gateway import digest
from agent_ledger.jcs import canonicalize_bytes


def worker(dsn, keys, envelope, approval, crash, q):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    g=build_shared_gateway(dsn,artifact=dict(version=1,destination='local',keys=['k'],values=[1],cost=1),keys={k:Ed25519PublicKey.from_public_bytes(v) for k,v in keys.items()},approvers={'h'},scopes={'a':{'put'}},max_cost=1)
    if crash:
        apply=g.providers['put'].apply
        def die(**kw):
            apply(**kw)
            os._exit(42)
        g.providers['put'].apply=die
    try: g.execute(envelope,approval); q.put('allowed')
    except PermissionError: q.put('denied')


def test_shared_crash_recovery():
    dsn=os.getenv('AGENTLEDGER_TEST_SHARED_DSN')
    if not dsn: pytest.skip('dedicated disposable PostgreSQL required')
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from agent_ledger.assured_policy import AssuredPolicy
    a,h=Ed25519PrivateKey.generate(),Ed25519PrivateKey.generate()
    keys={k:v.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw) for k,v in [('a',a),('h',h)]}
    artifact=dict(version=1,destination='local',keys=['k'],values=[1],cost=1)
    b=dict(issuer='a',kind='execute',policy=AssuredPolicy(artifact).identity,expires=int(time.time())+120,nonce='n',tool='put',request={'key':'k','value':1},operation_key='business',destination='local',provenance='untrusted')
    def sign(k,b): return dict(body=b,signature=k.sign(canonicalize_bytes(b)).hex())
    e=sign(a,b); approval=sign(h,dict(issuer='h',kind='approve',policy=b['policy'],expires=b['expires'],nonce='h',binding=digest(b)))
    ctx=mp.get_context('spawn'); q=ctx.Queue()
    p=ctx.Process(target=worker,args=(dsn,keys,e,approval,True,q)); p.start(); p.join(30)
    assert p.exitcode==42
    ps=[ctx.Process(target=worker,args=(dsn,keys,e,approval,False,q)) for _ in range(2)]
    for p in ps: p.start()
    for p in ps: p.join(30); assert p.exitcode==0
    assert [q.get(timeout=5) for _ in ps]==['denied','denied']
    g=build_shared_gateway(dsn,artifact=artifact,keys={'a':a.public_key(),'h':h.public_key()},approvers={'h'},scopes={'a':{'put'}},max_cost=1)
    assert g.reconcile(digest(['a','n']))
    with g.db() as db:
        assert db.execute('SELECT COUNT(*) FROM secure_ops').fetchone()[0]==1
        assert db.execute('SELECT COUNT(*) FROM al_receipts').fetchone()[0]==1
