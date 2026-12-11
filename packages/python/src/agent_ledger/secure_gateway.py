"""Isolated-service reference gateway. Only trusted operators configure keys/tools."""
from __future__ import annotations

import hashlib
import inspect
import json
import re
import sqlite3
import time
import threading
import queue
from typing import Any, Callable

from .jcs import canonicalize_bytes
from .production_boundary import require_legacy_allowed, DestinationPolicy


def digest(value: Any) -> str:
    return hashlib.sha256(canonicalize_bytes(value)).hexdigest()


class SecureGateway:
    """Durable single-database admission and evidence; external effects are not atomic."""

    def __init__(self, path: str, *, keys: dict[str, Any], approvers: set[str],
                 scopes: dict[str, set[str]], tools: dict[str, Callable[..., Any]],
                 validators: dict[str, Callable[[Any], bool]], policy: str,
                 approval_tools: set[str], max_calls: int = 100,
                 shadow: Callable[[str, str, Any], bool] | None = None,
                 max_cost: int = 10000, calls_per_minute: int = 60,
                 costs: dict[str, Callable[[Any], int]] | None = None,
                 strict: bool = False,
                 destinations: dict[str, set[str]] | None = None,
                 providers: dict[str, Any] | None = None, governed: bool = False,
                 information_policy: DestinationPolicy | None = None):
        self.information_policy = information_policy
        self._lookup_slots = threading.BoundedSemaphore(8)
        self.lookup_timeout = 5.0
        if not governed:
            require_legacy_allowed()
        self.providers, self.governed = dict(providers or {}), governed
        if governed and (not strict or set(tools) != set(self.providers) or not set(tools) <= approval_tools):
            raise ValueError("governed mode requires strict rules, providers and independent approvals")
        self.path, self.keys, self.approvers = path, dict(keys), frozenset(approvers)
        self.scopes = {k: frozenset(v) for k, v in scopes.items()}
        self.tools, self.validators = dict(tools), dict(validators)
        self.policy, self.approval_tools, self.max_calls = policy, frozenset(approval_tools), max_calls
        self.shadow = shadow
        if any(type(n) is not int or not 0 < n <= 2**53-1 for n in (max_cost, calls_per_minute, max_calls)):
            raise ValueError('invalid limits')
        self.max_cost, self.calls_per_minute = max_cost, calls_per_minute
        self.costs, self.strict = dict(costs or {}), strict
        self.destinations = {k: frozenset(v) for k,v in (destinations or {}).items()}
        if strict and (set(self.tools) != set(self.costs) or set(self.tools) != set(self.destinations)):
            raise ValueError('strict mode requires explicit cost and destination rules')
        if self.approvers & self.scopes.keys():
            raise ValueError("approval and workload roles must be separate")
        if any(inspect.iscoroutinefunction(fn) for fn in self.tools.values()):
            raise ValueError("synchronous tools only")
        with self.db() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS secure_dispatch(op TEXT PRIMARY KEY, tool TEXT NOT NULL, binding TEXT NOT NULL, token INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS secure_ops(id TEXT PRIMARY KEY, state TEXT);
            CREATE TABLE IF NOT EXISTS secure_reservations(op TEXT PRIMARY KEY, ts REAL NOT NULL, cost INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS secure_business(id TEXT PRIMARY KEY, op TEXT NOT NULL, request_hash TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS secure_revoked(id TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS secure_used(id TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS secure_events(seq INTEGER PRIMARY KEY, body TEXT, hash TEXT);
            CREATE TABLE IF NOT EXISTS secure_stop(id INTEGER PRIMARY KEY, active INTEGER);
            INSERT OR IGNORE INTO secure_stop VALUES(1,0);''')

    def db(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def revoke(self, issuer: str) -> None:
        """Trusted administrator only; revocation persists across restarts."""
        with self.db() as db:
            db.execute('INSERT OR IGNORE INTO secure_revoked VALUES (?)', (issuer,))
            self.event(db, {'state': 'REVOKED', 'issuer': issuer})

    def verify(self, envelope: dict[str, Any], kind: str) -> dict[str, Any]:
        body = envelope['body']
        if not isinstance(body.get('nonce'), str) or not 1 <= len(body['nonce']) <= 128:
            raise ValueError('invalid nonce')
        if body['kind'] != kind or body['policy'] != self.policy:
            raise ValueError('wrong purpose or policy')
        now = time.time()
        if not now < body['expires'] <= now + 3600:
            raise ValueError('expired or excessive lifetime')
        with self.db() as db:
            if db.execute('SELECT 1 FROM secure_revoked WHERE id=?', (body['issuer'],)).fetchone():
                raise ValueError('revoked issuer')
        self.keys[body['issuer']].verify(bytes.fromhex(envelope['signature']), canonicalize_bytes(body))
        return body

    def event(self, db: sqlite3.Connection, body: dict[str, Any]) -> None:
        previous = db.execute('SELECT hash FROM secure_events ORDER BY seq DESC LIMIT 1').fetchone()
        record = {'previous': previous[0] if previous else None, **body}
        db.execute('INSERT INTO secure_events(body,hash) VALUES (?,?)',
                   (canonicalize_bytes(record).decode(), digest(record)))

    def stop(self) -> None:
        with self.db() as db:
            db.execute('UPDATE secure_stop SET active=1 WHERE id=1')
            self.event(db, {'state': 'STOP'})

    @staticmethod
    def clean(value: Any) -> bool:
        # Conservative example only; not a comprehensive DLP classifier.
        raw = canonicalize_bytes(value).decode()
        return len(raw) <= 65536 and not re.search(r'(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:sk-[a-z0-9_-]{20,}|AKIA[A-Z0-9]{16})\b', raw)

    def execute(self, envelope: dict[str, Any], approval: dict[str, Any] | None = None,
                delegation: list[dict[str, Any]] | None = None) -> Any:
        try:
            return self._execute(envelope, approval, delegation)
        except Exception as exc:
            # No unverified request contents in rejection evidence.
            if not isinstance(exc, PermissionError) or str(exc) != 'gateway denied':
                with self.db() as db:
                    db.execute('BEGIN IMMEDIATE')
                    self.event(db, {'state': 'REJECTED_OR_FAILED', 'error_type': type(exc).__name__})
            raise

    def _execute(self, envelope: dict[str, Any], approval: dict[str, Any] | None = None,
                delegation: list[dict[str, Any]] | None = None) -> Any:
        if not self.governed:
            require_legacy_allowed()
        envelope = json.loads(canonicalize_bytes(envelope))
        body = self.verify(envelope, 'execute')
        principal, tool, request = body['issuer'], body['tool'], body['request']
        meta = body.get('neuralese')
        if meta is not None and (not isinstance(meta, dict) or set(meta) != {'digest', 'codec'} or not isinstance(meta['digest'], str) or not re.fullmatch('[0-9a-f]{64}', meta['digest']) or not isinstance(meta['codec'], str) or not 1 <= len(meta['codec']) <= 100):
            raise PermissionError('invalid opaque commitment')
        op = digest([principal, body['nonce']])
        binding = digest(body)
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('SAVEPOINT admission')
            try:
                if db.execute('SELECT 1 FROM secure_revoked WHERE id=?', (principal,)).fetchone():
                    raise ValueError('revoked issuer')
                allowed = self.scopes.get(principal, frozenset())
                if delegation:
                    if len(delegation) > 8:
                        raise ValueError("delegation depth")
                    parent = None
                    expiry = float("inf")
                    seen = set()
                    for item in delegation:
                        grant = self.verify(item, 'delegate')
                        issuer = grant['issuer']
                        if issuer in seen or grant['expires'] > expiry or grant['subject'] == issuer:
                            raise ValueError('invalid delegation chain')
                        seen.add(issuer)
                        expiry = grant['expires']
                        if parent is None:
                            allowed = self.scopes.get(issuer, frozenset())
                        elif issuer != parent:
                            raise ValueError('broken delegation')
                        subset = frozenset(grant['tools'])
                        if not subset <= allowed:
                            raise ValueError('privilege escalation')
                        allowed, parent = subset, grant['subject']
                    if parent != principal or principal in seen or body['expires'] > expiry:
                        raise ValueError('wrong delegate')
                if not isinstance(request, dict):
                    raise ValueError('request must be object')
                if principal in self.approvers or tool not in allowed or tool not in self.tools or not self.clean(request):
                    raise ValueError('scope or data denied')
                if self.validators[tool](json.loads(canonicalize_bytes(request))) is not True:
                    raise ValueError('invalid parameters')
                if getattr(self, 'require_resolved', False) and db.execute("SELECT 1 FROM secure_ops WHERE state='UNKNOWN'").fetchone():
                    raise ValueError('unresolved operation')
                if db.execute('SELECT active FROM secure_stop').fetchone()[0]:
                    raise ValueError('stopped')
                if db.execute('SELECT COUNT(*) FROM secure_ops').fetchone()[0] >= self.max_calls:
                    raise ValueError('limit')
                if self.strict and not isinstance(body.get('operation_key'), str):
                    raise ValueError('business operation key required')
                business = body.get('operation_key', body['nonce'])
                if not isinstance(business, str) or not 1 <= len(business) <= 128:
                    raise ValueError('invalid operation key')
                business_id = digest([principal, tool, business])
                if tool in self.destinations and body.get('destination') not in self.destinations[tool]:
                    raise ValueError('destination denied')
                # Destination must also be enforced by the trusted tool implementation.
                if self.strict and body.get('provenance') != 'untrusted':
                    raise ValueError('agent input must be marked untrusted')
                if self.information_policy is not None:
                    destination = body.get('destination')
                    if not isinstance(destination, str) or not self.information_policy.check(destination, request):
                        raise ValueError('information flow denied')
                cost = self.costs[tool](json.loads(canonicalize_bytes(request))) if tool in self.costs else 1
                if type(cost) is not int or not 0 <= cost <= self.max_cost:
                    raise ValueError('invalid cost')
                now = time.time()
                total = db.execute('SELECT COALESCE(SUM(cost),0) FROM secure_reservations').fetchone()[0]
                recent = db.execute('SELECT COUNT(*) FROM secure_reservations WHERE ts>=?', (now-60,)).fetchone()[0]
                if total + cost > self.max_cost or recent >= self.calls_per_minute:
                    raise ValueError('resource limit')
                if db.execute('SELECT 1 FROM secure_business WHERE id=?', (business_id,)).fetchone():
                    raise ValueError('duplicate business operation; reconcile instead')
                if db.execute('SELECT 1 FROM secure_ops WHERE id=?', (op,)).fetchone():
                    raise ValueError('replay')
                if tool in self.approval_tools:
                    if approval is None:
                        raise ValueError('approval required')
                    grant = self.verify(approval, 'approve')
                    if db.execute('SELECT 1 FROM secure_revoked WHERE id=?', (grant['issuer'],)).fetchone():
                        raise ValueError('revoked approver')
                    if grant['issuer'] not in self.approvers or grant['issuer'] == principal or grant['binding'] != binding:
                        raise ValueError('invalid approval')
                    db.execute('INSERT INTO secure_used VALUES (?)', (digest([grant['issuer'], grant['nonce']]),))
                try:
                    shadow: bool | str | None = self.shadow(principal, tool, json.loads(canonicalize_bytes(request))) if self.shadow else None
                except Exception:
                    shadow = 'ERROR'
                db.execute('INSERT INTO secure_ops VALUES (?,?)', (op, 'UNKNOWN'))
                token = db.execute('SELECT rowid FROM secure_ops WHERE id=?', (op,)).fetchone()[0]
                if self.governed and hasattr(self.providers[tool], "allocate_fence"):
                    token = self.providers[tool].allocate_fence(body["destination"], request)
                if self.governed:
                    if body.get('destination') != self.providers[tool].destination:
                        raise ValueError('provider destination mismatch')
                    db.execute('INSERT INTO secure_dispatch VALUES (?,?,?,?)', (op, tool, digest([body.get('destination'), request]), token))
                db.execute('INSERT INTO secure_reservations VALUES (?,?,?)', (op, now, cost))
                db.execute('INSERT INTO secure_business VALUES (?,?,?)', (business_id, op, digest(request)))
                self.event(db, {'op': op, 'binding': binding, 'policy': self.policy, 'state': 'ADMITTED', 'cost': cost, 'business_id': business_id, 'destination': body.get('destination'), 'shadow': shadow, 'principal': principal, 'tool': tool, 'request_digest': digest(request), 'approval_digest': digest(approval) if approval else None, 'delegation_digest': digest(delegation or []), 'neuralese': body.get('neuralese')})
            except Exception:
                db.execute('ROLLBACK TO admission')
                self.event(db, {'op': op, 'binding': binding, 'state': 'DENIED', 'principal': principal, 'tool': tool, 'request_digest': digest(request)})
                db.commit()
                raise PermissionError('gateway denied') from None
        try:
            if self.governed:
                result = self.providers[tool].apply(op=op, token=token, destination=body['destination'], request=request)
            else:
                result = self.tools[tool](**request)
            if inspect.isawaitable(result):
                if inspect.iscoroutine(result):
                    result.close()
                raise TypeError("async result unsupported")
            result_hash = digest(result)
            safe = self.clean(result)
            if self.information_policy is not None and hasattr(self.information_policy, "check_output"):
                safe = safe and self.information_policy.check_output(body.get("destination"), result)
        except BaseException:
            with self.db() as db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('UPDATE secure_stop SET active=1 WHERE id=1')
                self.event(db, {'op': op, 'state': 'UNKNOWN'})
            raise
        with self.db() as db:
            if db.execute("UPDATE secure_ops SET state=? WHERE id=? AND state='UNKNOWN'", ('COMMITTED', op)).rowcount != 1:
                raise PermissionError('operation already reconciled')
            self.event(db, {'op': op, 'state': 'COMMITTED', 'result': result_hash, 'released': safe})
            if not safe:
                db.execute('UPDATE secure_stop SET active=1 WHERE id=1')
        if not safe:
            raise PermissionError('output withheld')
        return result

    def reconcile(self, op: str) -> bool:
        """Trusted operator: resolve only positive provider receipts; never retry."""
        with self.db() as db:
            row = db.execute('SELECT tool,binding,token FROM secure_dispatch WHERE op=?', (op,)).fetchone()
            state = db.execute('SELECT state FROM secure_ops WHERE id=?', (op,)).fetchone()
        if not row or not state or state[0] != 'UNKNOWN':
            return False
        if not self._lookup_slots.acquire(blocking=False):
            return False
        answers: queue.Queue = queue.Queue(maxsize=1)
        def lookup():
            try:
                provider = self.providers[row[0]]
                result = (provider.receipt_for_token(op, row[1], row[2])
                          if hasattr(provider, "receipt_for_token") else provider.receipt(op, row[1]))
                answers.put((True, result))
            except Exception as exc:
                answers.put((False, exc))
            finally:
                self._lookup_slots.release()
        threading.Thread(target=lookup, daemon=True).start()
        try:
            ok, result = answers.get(timeout=self.lookup_timeout)
        except queue.Empty:
            return False
        if not ok:
            raise result
        if result is None:
            return False
        result_hash = digest(result)
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT tool,binding,token FROM secure_dispatch WHERE op=?', (op,)).fetchone() != row:
                return False
            if db.execute("UPDATE secure_ops SET state='COMMITTED' WHERE id=? AND state='UNKNOWN'", (op,)).rowcount != 1:
                return False
            self.event(db, {'op': op, 'state': 'COMMITTED', 'result': result_hash, 'reconciled': True, 'released': False})
            return True

    def resume(self) -> None:
        """Trusted operator only; unresolved operations prevent reopening."""
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute("SELECT 1 FROM secure_ops WHERE state='UNKNOWN'").fetchone():
                raise PermissionError('unresolved effects')
            db.execute('UPDATE secure_stop SET active=0 WHERE id=1')
            self.event(db, {'state': 'RESUMED'})
