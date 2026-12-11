import json, ssl
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from agent_ledger.shared_gateway import build_shared_gateway
from agent_ledger.gateway_transport import serve

if __name__=='__main__':
    cfg=json.loads(Path('/config/policy.json').read_text())
    keys={k:Ed25519PublicKey.from_public_bytes(bytes.fromhex(v)) for k,v in cfg['keys'].items()}
    gateway=build_shared_gateway(Path('/secrets/dsn').read_text().strip(),artifact=cfg['artifact'],keys=keys,approvers=set(cfg['approvers']),scopes={k:set(v) for k,v in cfg['scopes'].items()})
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version=ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain('/secrets/tls.crt','/secrets/tls.key')
    serve(gateway,host='0.0.0.0',tls=tls)
