"""Evidence interchange, not scientific certification or execution authorization."""
from __future__ import annotations
import hashlib
from typing import Any
from .jcs import canonicalize_bytes

DOMAINS = {'construct-validity', 'representation-invariance', 'inferential-fidelity', 'measurement-stewardship', 'uncertainty', 'operational-assurance'}

def commitment(value: Any) -> str:
    return hashlib.sha256(canonicalize_bytes(value)).hexdigest()

def observation(*, source: str, revision: str, domain: str, claim: str, evidence: list[dict[str, Any]], limitations: list[str], status: str) -> dict[str, Any]:
    if domain not in DOMAINS or status not in {'observed', 'failed', 'unavailable'}:
        raise ValueError('invalid domain or observation status')
    if not all(isinstance(x, str) and x.strip() for x in (source, revision, claim)) or not limitations or not all(isinstance(x,str) and x.strip() for x in limitations):
        raise ValueError('source, revision, claim and limitations required')
    if status == 'observed' and not evidence:
        raise ValueError('observation requires evidence')
    for item in evidence:
        if set(item) != {'name', 'sha256'} or not isinstance(item['name'],str) or not item['name'] or not isinstance(item['sha256'],str) or len(item['sha256']) != 64 or any(c not in '0123456789abcdef' for c in item['sha256']):
            raise ValueError('invalid evidence reference')
    body = dict(schema='agentledger.portfolio.v1', source=source, revision=revision, domain=domain, claim=claim, evidence=evidence, limitations=limitations, status=status)
    return {'body':body,'sha256':commitment(body)}

def verify(record: dict[str, Any]) -> dict[str, Any]:
    if set(record) != {'body','sha256'}: raise ValueError('invalid envelope')
    body = dict(record['body'])
    if body.pop('schema',None) != 'agentledger.portfolio.v1': raise ValueError('invalid schema')
    expected = observation(**body)
    if expected != record: raise ValueError('invalid commitment')
    return expected['body']

def qualification_inputs(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Never confer publication authority or scientific validity from a hash."""
    bodies = [verify(r) for r in records]
    return {'schema':'agentledger.qualification-input.v1','observations':bodies,'missing_domains':sorted(DOMAINS-{b['domain'] for b in bodies if b['status']=='observed'}),'qualification':'unqualified','publication_authorized':False}
