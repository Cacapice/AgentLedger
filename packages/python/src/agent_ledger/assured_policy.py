"""Content-addressed, closed-schema policy for a restricted key/value profile.
Only enumerated values are permitted: no claim of semantic DLP for free text.
"""
import json
from .jcs import canonicalize_bytes
from .secure_gateway import digest


class AssuredPolicy:
    def __init__(self, artifact):
        self._raw = canonicalize_bytes(artifact)
        a = self.artifact
        if set(a) != {'version', 'destination', 'keys', 'values', 'cost'} or a['version'] != 1:
            raise ValueError('invalid policy artifact')
        if not isinstance(a['destination'], str) or not a['destination']:
            raise ValueError('destination required')
        if not isinstance(a['keys'], list) or not a['keys'] or any(not isinstance(k, str) for k in a['keys']):
            raise ValueError('enumerated keys required')
        if not isinstance(a['values'], list) or not a['values'] or type(a['cost']) is not int or a['cost'] < 0:
            raise ValueError('enumerated values and cost required')

    @property
    def artifact(self):
        return json.loads(self._raw)

    @property
    def identity(self):
        return 'assured-kv-v1:' + digest(self.artifact)

    def check(self, destination, request):
        a = self.artifact
        return (destination == a['destination'] and isinstance(request, dict)
                and set(request) == {'key', 'value'} and request['key'] in a['keys']
                and any(canonicalize_bytes(request['value']) == canonicalize_bytes(v) for v in a['values']))

    def check_output(self, destination, result):
        a = self.artifact
        return (destination == a['destination'] and isinstance(result, dict)
                and set(result) == {'key', 'value_digest'} and result['key'] in a['keys']
                and result['value_digest'] in {digest(v) for v in a['values']})

    def cost(self, request):
        return self.artifact['cost']
