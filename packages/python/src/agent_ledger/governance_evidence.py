"""Portable signed gateway snapshots and side-effect-free counterfactual replay."""
from typing import Any, Callable
import json
from .jcs import canonicalize_bytes
from .secure_gateway import digest, SecureGateway
from .manifest import merkle_root, merkle_proof, verify_merkle_proof


def export_evidence(gateway: SecureGateway, signing_key: Any) -> dict[str, Any]:
    with gateway.db() as db:
        rows = db.execute('SELECT body,hash FROM secure_events ORDER BY seq').fetchall()
    body: dict[str, Any] = {'schema': 'agentledger.gateway.evidence.v1', 'events': [
        {'body': json.loads(raw), 'hash': h} for raw, h in rows]}
    body['root'] = merkle_root(body['events'])
    return {'body': body, 'signature': signing_key.sign(canonicalize_bytes(body)).hex()}


def verify_evidence(bundle: dict[str, Any], public_key: Any, *, checkpoint: dict[str, Any] | None = None) -> bool:
    try:
        body = bundle['body']
        public_key.verify(bytes.fromhex(bundle['signature']), canonicalize_bytes(body))
        if body['schema'] != 'agentledger.gateway.evidence.v1':
            return False
        previous = None
        for event in body['events']:
            if event['body']['previous'] != previous or digest(event['body']) != event['hash']:
                return False
            previous = event['hash']
        if body.get('root') != merkle_root(body['events']):
            return False
        if checkpoint is not None:
            n = checkpoint['count']
            if type(n) is not int or not 0 <= n <= len(body['events']):
                return False
            if merkle_root(body['events'][:n]) != checkpoint['root']:
                return False
        return True
    except Exception:
        return False


def counterfactual(bundle: dict[str, Any], public_key: Any,
                   requests: dict[str, Any], candidate: Callable[[str, str, Any], bool]) -> list[dict[str, Any]]:
    if not verify_evidence(bundle, public_key):
        raise ValueError('invalid evidence')
    results = []
    for event in bundle['body']['events']:
        b = event['body']
        if b['state'] not in ('ADMITTED', 'DENIED'):
            continue
        outcome = 'UNAVAILABLE'
        if all(k in b for k in ('principal', 'tool', 'request_digest')) and b['request_digest'] in requests:
            request = requests[b['request_digest']]
            if digest(request) != b['request_digest']:
                raise ValueError('request commitment mismatch')
            try:
                outcome = 'ALLOW' if candidate(b['principal'], b['tool'], json.loads(canonicalize_bytes(request))) is True else 'DENY'
            except Exception:
                outcome = 'ERROR'
        results.append({'op': b['op'], 'recorded': b['state'], 'candidate': outcome})
    return results


def checkpoint(bundle: dict[str, Any], public_key: Any) -> dict[str, Any]:
    """Store this value independently of the gateway to detect history rewriting."""
    if not verify_evidence(bundle, public_key):
        raise ValueError('invalid evidence')
    return {'count': len(bundle['body']['events']), 'root': bundle['body']['root']}


def disclose_event(bundle: dict[str, Any], index: int, signing_key: Any) -> dict[str, Any]:
    if not verify_evidence(bundle, signing_key.public_key()):
        raise ValueError('invalid evidence')
    events = bundle['body']['events']
    header = {'schema': 'agentledger.gateway.disclosure.v1', 'count': len(events), 'root': bundle['body']['root']}
    return {'header': header, 'signature': signing_key.sign(canonicalize_bytes(header)).hex(),
            'event': events[index], 'proof': merkle_proof(events, index)}


def verify_event(packet: dict[str, Any], public_key: Any) -> bool:
    try:
        header, proof = packet['header'], packet['proof']
        public_key.verify(bytes.fromhex(packet['signature']), canonicalize_bytes(header))
        return (header['schema'] == 'agentledger.gateway.disclosure.v1' and
                0 <= proof['index'] < header['count'] and proof['root'] == header['root'] and
                verify_merkle_proof(packet['event'], proof))
    except Exception:
        return False
