"""Reference transactional effect provider. No arbitrary external callbacks."""
from __future__ import annotations
import json
import sqlite3
from typing import Any
from .secure_gateway import digest


class FencedProvider:
    """A durable key/value effect provider with atomic fencing and receipts.

    All workers must share this provider database on a supported local filesystem.
    This is not a distributed database or a wrapper for arbitrary external effects.
    """
    def __init__(self, path: str, destination: str):
        self.path, self.destination = path, destination
        with self.db() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS fences(scope TEXT PRIMARY KEY, token INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS receipts(op TEXT PRIMARY KEY, binding TEXT NOT NULL, result TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS values_store(scope TEXT PRIMARY KEY, value TEXT NOT NULL);''')

    def db(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def apply(self, *, op: str, token: int, destination: str, request: dict[str, Any]) -> Any:
        if destination != self.destination or set(request) != {'key', 'value'} or not isinstance(request['key'], str):
            raise PermissionError('provider destination or schema denied')
        scope = request['key']
        binding = digest([destination, request])
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            prior = db.execute('SELECT binding,result FROM receipts WHERE op=?', (op,)).fetchone()
            if prior:
                if prior[0] != binding:
                    raise PermissionError('operation binding mismatch')
                return json.loads(prior[1])
            fence = db.execute('SELECT token FROM fences WHERE scope=?', (scope,)).fetchone()
            if type(token) is not int or token <= (fence[0] if fence else 0):
                raise PermissionError('stale fence')
            db.execute('INSERT OR REPLACE INTO fences VALUES (?,?)', (scope, token))
            db.execute('INSERT OR REPLACE INTO values_store VALUES (?,?)', (scope, json.dumps(request['value'], allow_nan=False)))
            result = {'key': scope, 'value_digest': digest(request['value'])}
            db.execute('INSERT INTO receipts VALUES (?,?,?)', (op, binding, json.dumps(result)))
            return result

    def receipt(self, op: str, binding: str) -> Any:
        with self.db() as db:
            row = db.execute('SELECT binding,result FROM receipts WHERE op=?', (op,)).fetchone()
        if row is None:
            return None
        if row[0] != binding:
            raise PermissionError('receipt binding mismatch')
        return json.loads(row[1])
