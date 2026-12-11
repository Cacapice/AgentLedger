import os
import uuid
from concurrent.futures import ThreadPoolExecutor
import pytest
from agent_ledger.postgres_provider import PostgresFencedProvider


def test_shared_postgres_fencing():
    dsn = os.getenv('AGENTLEDGER_FENCING_DSN')
    if not dsn:
        pytest.skip('requires shared PostgreSQL')
    p = PostgresFencedProvider(dsn, 'test')
    q = PostgresFencedProvider(dsn, 'test')
    key = uuid.uuid4().hex
    def apply(provider, token):
        try:
            return provider.apply(op=key+str(token), token=token, destination='test', request={'key':key,'value':token})
        except PermissionError:
            return None
    with ThreadPoolExecutor(2) as pool:
        a = pool.submit(apply,p,1)
        b = pool.submit(apply,q,2)
        a.result()
        assert b.result() is not None
    with pytest.raises(PermissionError):
        p.apply(op=key+'stale',token=1,destination='test',request={'key':key,'value':0})
