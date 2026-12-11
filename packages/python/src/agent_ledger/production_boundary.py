"""Explicit production boundary and conservative destination information policy."""
from __future__ import annotations
import os
from typing import Any


def require_legacy_allowed() -> None:
    if os.environ.get('AGENTLEDGER_GOVERNED_ONLY') == '1':
        raise PermissionError('legacy execution disabled; use signed gateway')


class DestinationPolicy:
    """Exact top-level field allowlists and trusted classification, default deny.

    Classifier is trusted operator code; agent-provided labels are never accepted.
    """
    def __init__(self, rules: dict[str, dict[str, set[str]]], classify: Any):
        self.rules = {d: {k: frozenset(v) for k,v in fields.items()} for d,fields in rules.items()}
        self.classify = classify

    def check(self, destination: str, request: dict[str, Any]) -> bool:
        fields = self.rules.get(destination)
        if fields is None or not isinstance(request, dict) or set(request) != set(fields):
            return False
        return all(self.classify(k, v) in fields[k] for k,v in request.items())


class RecursiveDestinationPolicy:
    """Exact recursive JSON leaf paths, independently configured input/output rules.

    Arrays use '*' as their path component. Empty containers are denied.
    """
    def __init__(self, inputs, outputs, classify):
        self.inputs, self.outputs = inputs, outputs
        self.classify = classify

    def _check(self, rules, destination, value):
        allowed = rules.get(destination, {})
        def visit(path, item, depth):
            if depth > 32:
                return False
            if isinstance(item, dict):
                return bool(item) and all(isinstance(k, str) and visit(path+(k,), v, depth+1) for k,v in item.items())
            if isinstance(item, list):
                return bool(item) and all(visit(path+('*',), v, depth+1) for v in item)
            return self.classify(path, item) in allowed.get(path, ())
        return visit((), value, 0)

    def check(self, destination, request):
        return self._check(self.inputs, destination, request)

    def check_output(self, destination, result):
        return self._check(self.outputs, destination, result)
