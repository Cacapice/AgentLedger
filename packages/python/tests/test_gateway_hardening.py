import time
import pytest
from agent_ledger.secure_gateway import SecureGateway
from agent_ledger.jcs import canonicalize_bytes

crypto = pytest.importorskip('cryptography.hazmat.primitives.asymmetric.ed25519')


def test_delegation_and_shadow(tmp_path):
    keys = {x: crypto.Ed25519PrivateKey.generate() for x in ('root', 'agent')}
    def sign(issuer, kind, expires, **kw):
        body = dict(issuer=issuer, kind=kind, policy='p', expires=expires, **kw)
        return dict(body=body, signature=keys[issuer].sign(canonicalize_bytes(body)).hex())
    def broken(*args):
        raise RuntimeError('shadow failure')
    g = SecureGateway(str(tmp_path/'db'), keys={k:v.public_key() for k,v in keys.items()}, approvers=set(), scopes={'root': {'quote'}}, tools={'quote': lambda amount: amount}, validators={'quote': lambda r: True}, policy='p', approval_tools=set(), shadow=broken)
    now = int(time.time())
    req = sign('agent', 'execute', now+30, tool='quote', request={'amount': 1}, nonce='r', neuralese={'digest':'a'*64,'codec':'latent'})
    short = sign('root','delegate',now+10,subject='agent',tools=['quote'],nonce='d')
    with pytest.raises(PermissionError):
        g.execute(req, delegation=[short])
    grant = sign('root','delegate',now+60,subject='agent',tools=['quote'],nonce='d2')
    assert g.execute(req, delegation=[grant]) == 1
    with g.db() as db:
        assert 'latent' in db.execute("SELECT body FROM secure_events WHERE body LIKE '%ADMITTED%'").fetchone()[0]


def test_roles_disjoint(tmp_path):
    with pytest.raises(ValueError):
        SecureGateway(str(tmp_path/'db'), keys={}, approvers={'agent'}, scopes={'agent':set()}, tools={}, validators={}, policy='p', approval_tools=set())
