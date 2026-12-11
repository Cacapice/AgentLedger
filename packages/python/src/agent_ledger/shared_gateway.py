"""PostgreSQL admission authority for the restricted assured profile."""
from .secure_gateway import SecureGateway, digest
from .assured_policy import AssuredPolicy
from .postgres_provider import PostgresFencedProvider


class Transaction:
    def __init__(self, dsn):
        import psycopg
        self.conn = psycopg.connect(dsn, connect_timeout=5)

    def __enter__(self):
        self.conn.execute("SET LOCAL lock_timeout='5s'")
        self.conn.execute("SET LOCAL statement_timeout='10s'")
        self.conn.execute('SELECT pg_advisory_xact_lock(714028193)')
        return self

    def __exit__(self, *exc):
        try:
            return self.conn.__exit__(*exc)
        finally:
            self.conn.close()

    def commit(self):
        self.conn.commit()

    def execute(self, sql, args=()):
        if sql == 'BEGIN IMMEDIATE':
            return None
        sql = sql.replace('?', '%s').replace('SELECT rowid FROM secure_ops', 'SELECT seq FROM secure_ops')
        if sql.startswith('INSERT OR IGNORE'):
            sql = sql.replace('INSERT OR IGNORE', 'INSERT', 1) + ' ON CONFLICT DO NOTHING'
        if sql.startswith('INSERT INTO secure_ops VALUES'):
            sql = sql.replace('secure_ops VALUES', 'secure_ops(id,state) VALUES')
        return self.conn.execute(sql, args)

    def executescript(self, script):
        script = script.replace('secure_ops(id TEXT PRIMARY KEY, state TEXT)', 'secure_ops(id TEXT PRIMARY KEY, state TEXT, seq BIGSERIAL UNIQUE)').replace('seq INTEGER PRIMARY KEY, body', 'seq BIGSERIAL PRIMARY KEY, body').replace('token INTEGER NOT NULL','token BIGINT NOT NULL').replace('ts REAL','ts DOUBLE PRECISION').replace('cost INTEGER','cost BIGINT')
        for sql in script.split(';'):
            if sql.strip():
                self.execute(sql.strip())


class SharedGateway(SecureGateway):
    require_resolved = True
    def db(self):
        return Transaction(self.path)

    def verify(self, envelope, kind):
        # Revocation is checked inside the admission transaction below; avoid nested locks.
        import time
        from .jcs import canonicalize_bytes
        body = envelope['body']
        if not isinstance(body.get('nonce'), str) or not 1 <= len(body['nonce']) <= 128:
            raise ValueError('nonce')
        now = time.time()
        if body['kind'] != kind or body['policy'] != self.policy or not now < body['expires'] <= now+3600:
            raise ValueError('invalid envelope')
        self.keys[body['issuer']].verify(bytes.fromhex(envelope['signature']), canonicalize_bytes(body))
        return body

    def execute(self, envelope, approval=None, delegation=None):
        if delegation:
            raise PermissionError('delegation unavailable in shared profile')
        return super().execute(envelope, approval, delegation)


def build_shared_gateway(dsn, *, artifact, keys, approvers, scopes, max_calls=100, max_cost=10000, calls_per_minute=60):
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    p = AssuredPolicy(artifact)
    destination = p.artifact['destination']
    config = digest([p.identity, {k:v.public_bytes(Encoding.Raw, PublicFormat.Raw).hex() for k,v in keys.items()}, sorted(approvers), {k:sorted(v) for k,v in scopes.items()}, max_calls,max_cost,calls_per_minute])
    with Transaction(dsn) as db:
        provider = PostgresFencedProvider(dsn, destination)
        db.execute('CREATE TABLE IF NOT EXISTS secure_config(id INTEGER PRIMARY KEY, commitment TEXT NOT NULL)')
        db.execute('INSERT INTO secure_config VALUES(1,?) ON CONFLICT DO NOTHING', (config,))
        if db.execute('SELECT commitment FROM secure_config WHERE id=1').fetchone()[0] != config:
            raise ValueError('replica configuration mismatch')
    return SharedGateway(dsn, keys=keys, approvers=approvers, scopes=scopes, tools={'put':lambda **kw: None}, validators={'put':lambda r:p.check(destination,r)}, policy=p.identity, approval_tools={'put'}, strict=True, governed=True, providers={'put':provider}, costs={'put':p.cost}, destinations={'put':{destination}}, information_policy=p, max_calls=max_calls,max_cost=max_cost,calls_per_minute=calls_per_minute)
