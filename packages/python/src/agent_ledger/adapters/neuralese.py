"""Opaque transport commitments and a mediated, synchronous functional boundary."""
from __future__ import annotations

import hashlib
import json
import inspect
from typing import Any, Callable

from ..production_boundary import require_legacy_allowed
from ..core import AuditLogger, PolicyBlockedError
from ..effects import EffectLedger, EffectConflictError
from ..jcs import canonicalize_bytes
from ..policy import PolicyDecision
from ..replay import compare, ReplayReport


def digest(value: Any) -> str:
    return hashlib.sha256(canonicalize_bytes(value)).hexdigest()


def commitment(payload: bytes) -> str:
    if not isinstance(payload, bytes):
        raise TypeError('opaque payload must be bytes')
    return hashlib.sha256(payload).hexdigest()


class NeuraleseAdapter:
    """Use only at a trusted tool gateway; never treat a payload as authorization."""

    def __init__(self, logger: AuditLogger, effects: EffectLedger, *, agent_id: str,
                 principal_id: str, run_id: str,
                 authorize: Callable[[str, str, dict[str, Any]], PolicyDecision],
                 tools: dict[str, Callable[..., Any]]):
        self.logger, self.effects = logger, effects
        self.agent_id, self.principal_id, self.run_id = agent_id, principal_id, run_id
        self.authorize, self.tools = authorize, dict(tools)
        if any(inspect.iscoroutinefunction(fn) for fn in self.tools.values()):
            raise ValueError('only synchronous tools are supported')

    def _record(self, kind: str, fields: dict[str, Any], status: str = 'SUCCESS') -> dict[str, Any]:
        return dict(self.logger.log_event(agent_id=self.agent_id, user_principal_id=self.principal_id,
                    session_id=self.run_id, tool_name='neuralese.' + kind,
                    action_type='DELEGATED_ACTION' if kind == 'message' else 'TOOL_CALL',
                    input_params={'neuralese_version': '1', 'kind': kind, **fields}, status=status))

    def observe(self, payload: bytes, *, codec: str, peer: str) -> str:
        if not codec or not peer or len(codec) > 100 or len(peer) > 200:
            raise ValueError('invalid codec or peer')
        event = self._record('message', {'codec': codec, 'peer': peer,
                            'payload_digest': commitment(payload), 'byte_length': len(payload)})
        return str(event['event_id'])

    def execute(self, payload: bytes, *, codec: str, peer: str, tool: str,
                request: dict[str, Any], idempotency_key: str) -> Any:
        require_legacy_allowed()
        if not idempotency_key or not isinstance(request, dict):
            raise ValueError('structured request and idempotency key required')
        # Snapshot the exact JSON request before policy or execution.
        snapshot = json.loads(canonicalize_bytes(request))
        message_id = self.observe(payload, codec=codec, peer=peer)
        scope = {'run_id': self.run_id, 'agent_id': self.agent_id, 'principal_id': self.principal_id,
                 'tool': tool, 'request_digest': digest(snapshot)}
        key = digest({'scope': {k: v for k, v in scope.items() if k != 'request_digest'},
                      'key': idempotency_key})
        fields = {**scope, 'message_id': message_id, 'operation_id': key}
        if tool not in self.tools:
            self._record('decision', {**fields, 'decision': 'DENY', 'policy_id': 'tool-registry'}, 'BLOCKED_BY_POLICY')
            raise PolicyBlockedError('unregistered tool')
        try:
            decision = self.authorize(self.principal_id, tool, json.loads(canonicalize_bytes(snapshot)))
            if not isinstance(decision, PolicyDecision):
                raise TypeError("invalid policy decision")
        except Exception:
            decision = PolicyDecision("DENY", "authorization failure", "gateway-fail-closed")
        allowed = decision.decision == 'ALLOW'
        self._record('decision', {**fields, 'decision': decision.decision, 'policy_id': decision.policy_id},
                     'SUCCESS' if allowed else 'BLOCKED_BY_POLICY')
        if not allowed:
            raise PolicyBlockedError('functional action not authorized')
        rec = self.effects.propose(run_id=self.run_id, tool_name=tool, idempotency_key=key,
                                   request=scope, metadata={'message_id': message_id})
        if rec.status != 'PROPOSED':
            raise EffectConflictError('existing effect requires reconciliation; no automatic retry')
        self.effects.transition(rec.effect_id, 'AUTHORIZED')
        self._record('attempt', {**fields, 'effect_id': rec.effect_id})
        self.effects.transition(rec.effect_id, 'ATTEMPTED')
        try:
            result = self.tools[tool](**snapshot)
            if inspect.isawaitable(result):
                if inspect.iscoroutine(result):
                    result.close()
                raise TypeError('async result is not supported')
            result_digest = digest(result)
        except BaseException:
            self.effects.transition(rec.effect_id, 'UNKNOWN')
            self._record('outcome', {**fields, 'effect_id': rec.effect_id, 'outcome': 'UNKNOWN'}, 'FAILED')
            raise
        self.effects.transition(rec.effect_id, 'COMMITTED', response={'result_digest': result_digest})
        self._record('outcome', {**fields, 'effect_id': rec.effect_id, 'outcome': 'COMMITTED',
                                'result_digest': result_digest})
        return result


def compare_functional(expected: list[dict[str, Any]], actual: list[dict[str, Any]]) -> ReplayReport:
    """Compare verified, adapter-only event streams; never execute effects.

    Full chain verification and completeness are caller responsibilities.
    Only transport messages and generated correlation identifiers are excluded.
    """
    def project(events: list[dict[str, Any]]) -> list[Any]:
        result = []
        for event in events:
            fields = event['input_parameters']
            kind = fields['kind']
            if fields['neuralese_version'] != '1' or event['tool_name'] != 'neuralese.' + kind:
                raise ValueError('not a supported adapter event')
            if kind == 'message':
                continue
            if kind not in {'decision', 'attempt', 'outcome'}:
                raise ValueError('unknown functional event')
            result.append({'status': event['execution_status'], **{k: v for k, v in fields.items()
                          if k not in {'message_id', 'effect_id', 'run_id', 'operation_id'}}})
        return result
    return compare(project(expected), project(actual))
