"""Shared transactional provider; requires psycopg and a trusted PostgreSQL service."""
from __future__ import annotations
import json
from typing import Any
from .secure_gateway import digest

class PostgresFencedProvider:
    def __init__(self, dsn: str, destination: str):
        import psycopg
        self.connect = psycopg.connect
        self.dsn, self.destination = dsn, destination
        with self.connect(dsn) as db:
            db.execute('CREATE TABLE IF NOT EXISTS al_fences (scope text PRIMARY KEY, token bigint NOT NULL, value text NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS al_allocations (scope text PRIMARY KEY, token bigint NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS al_receipts (op text PRIMARY KEY, binding text NOT NULL, result text NOT NULL)')

    def allocate_fence(self, destination: str, request: dict[str, Any]) -> int:
        if destination != self.destination or not isinstance(request.get('key'), str):
            raise PermissionError('invalid resource')
        scope = digest([destination, request['key']])
        with self.connect(self.dsn) as db:
            db.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s, 1))', (scope,))
            row = db.execute('SELECT token FROM al_fences WHERE scope=%s', (scope,)).fetchone()
            floor = row[0] if row else 0
            allocation = db.execute('INSERT INTO al_allocations VALUES (%s,%s) ON CONFLICT(scope) DO UPDATE SET token=GREATEST(al_allocations.token+1,excluded.token) RETURNING token', (scope,floor+1)).fetchone()
            if allocation is None:
                raise RuntimeError('fence allocation returned no token')
            return allocation[0]

    def apply(self, *, op: str, token: int, destination: str, request: dict[str, Any]) -> Any:
        if destination != self.destination or set(request) != {'key', 'value'} or not isinstance(request['key'], str) or type(token) is not int or token <= 0:
            raise PermissionError('invalid provider request')
        binding = digest([destination, request])
        scope = digest([destination, request['key']])
        with self.connect(self.dsn) as db:
            # Serialize operation identifiers across resources before checking receipts.
            db.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))', (op,))
            prior = db.execute('SELECT binding,result FROM al_receipts WHERE op=%s', (op,)).fetchone()
            if prior:
                if prior[0] != binding:
                    raise PermissionError('operation binding mismatch')
                return json.loads(prior[1])
            row = db.execute('INSERT INTO al_fences VALUES (%s,%s,%s) ON CONFLICT(scope) DO UPDATE SET token=excluded.token,value=excluded.value WHERE al_fences.token < excluded.token RETURNING token', (scope, token, json.dumps(request['value'], allow_nan=False))).fetchone()
            if row is None:
                raise PermissionError('stale fence')
            result = {'key': request['key'], 'value_digest': digest(request['value'])}
            db.execute('INSERT INTO al_receipts VALUES (%s,%s,%s)', (op,binding,json.dumps(result)))
            return result

    def receipt(self, op: str, binding: str) -> Any:
        with self.connect(self.dsn) as db:
            row = db.execute('SELECT binding,result FROM al_receipts WHERE op=%s', (op,)).fetchone()
        if row is None:
            return None
        if row[0] != binding:
            raise PermissionError('receipt binding mismatch')
        return json.loads(row[1])
