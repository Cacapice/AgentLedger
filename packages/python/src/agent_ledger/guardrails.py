"""Trusted gateway policy with durable, conservative admission accounting."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from dataclasses import dataclass
from typing import Any, Callable

from .jcs import canonicalize_bytes
from .policy import PolicyDecision


@dataclass(frozen=True)
class ToolRule:
    principals: frozenset[str]
    validate: Callable[[dict[str, Any]], bool]
    cost: Callable[[dict[str, Any]], int]
    approval_required: bool = True


class Guardrails:
    """One trusted deployment scope per database; costs are integer units.

    Approval issuance and configuration must never be exposed as agent tools.
    Reservations are intentionally not refunded after ambiguous failures.
    """

    def __init__(self, path: str, *, policy_id: str, rules: dict[str, ToolRule],
                 max_cost: int, max_calls: int, calls_per_minute: int,
                 max_request_bytes: int = 65536):
        if any(type(n) is not int or n < 1 for n in
               (max_cost, max_calls, calls_per_minute, max_request_bytes)):
            raise ValueError('positive integer limits required')
        self.path, self.policy_id, self._rules = path, policy_id, dict(rules)
        self.max_cost, self.max_calls = max_cost, max_calls
        self.calls_per_minute, self.max_request_bytes = calls_per_minute, max_request_bytes
        with self._connect() as db:
            db.executescript('''CREATE TABLE IF NOT EXISTS admissions (ts REAL, cost INTEGER);
                CREATE TABLE IF NOT EXISTS approvals (binding TEXT PRIMARY KEY, expires REAL);
                CREATE TABLE IF NOT EXISTS stop (id INTEGER PRIMARY KEY, active INTEGER);
                INSERT OR IGNORE INTO stop VALUES (1,0);''')

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=10)

    def _binding(self, principal: str, tool: str, request: dict[str, Any]) -> str:
        return hashlib.sha256(canonicalize_bytes([self.policy_id, principal, tool, request])).hexdigest()

    def approve(self, principal: str, tool: str, request: dict[str, Any], *, ttl: int = 60) -> None:
        if type(ttl) is not int or not 1 <= ttl <= 3600:
            raise ValueError('invalid approval lifetime')
        with self._connect() as db:
            db.execute('INSERT OR REPLACE INTO approvals VALUES (?,?)',
                       (self._binding(principal, tool, request), time.time() + ttl))

    def emergency_stop(self) -> None:
        with self._connect() as db:
            db.execute('UPDATE stop SET active=1 WHERE id=1')

    def authorize(self, principal: str, tool: str, request: dict[str, Any]) -> PolicyDecision:
        from .production_boundary import require_legacy_allowed
        require_legacy_allowed()
        def deny(reason: str) -> PolicyDecision:
            return PolicyDecision('DENY', reason, self.policy_id)
        try:
            rule = self._rules.get(tool)
            if rule is None or principal not in rule.principals:
                return deny('scope denied')
            raw = canonicalize_bytes(request)
            if len(raw) > self.max_request_bytes or not rule.validate(json.loads(raw)):
                return deny('request rejected')
            cost = rule.cost(json.loads(raw))
            if type(cost) is not int or not 0 <= cost <= self.max_cost:
                return deny('invalid cost')
            with self._connect() as db:
                db.execute('BEGIN IMMEDIATE')
                if db.execute('SELECT active FROM stop WHERE id=1').fetchone()[0]:
                    return deny('emergency stop')
                now = time.time()
                count, total = db.execute('SELECT COUNT(*), COALESCE(SUM(cost),0) FROM admissions').fetchone()
                recent = db.execute('SELECT COUNT(*) FROM admissions WHERE ts>=?', (now-60,)).fetchone()[0]
                if count >= self.max_calls or total + cost > self.max_cost or recent >= self.calls_per_minute:
                    return deny('budget or rate exceeded')
                if rule.approval_required:
                    consumed = db.execute('DELETE FROM approvals WHERE binding=? AND expires>?',
                                          (self._binding(principal, tool, request), now)).rowcount
                    if consumed != 1:
                        return PolicyDecision('REQUIRE_APPROVAL', 'approval missing', self.policy_id)
                db.execute('INSERT INTO admissions VALUES (?,?)', (now, cost))
            return PolicyDecision('ALLOW', 'admission reserved', self.policy_id)
        except Exception:
            return deny('guardrail failure')
