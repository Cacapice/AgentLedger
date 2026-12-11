"""Deterministic decoder and leakage diagnostic; not learned neuralese."""
import json, math, re, struct, hashlib
from collections import Counter


def decode(codec, data):
    if codec == 'text':
        if not re.fullmatch(rb'PUT k [0-9]{1,3}', data): raise ValueError('text')
        value = int(data[6:])
    elif codec == 'json':
        obj = json.loads(data)
        if type(obj) is not dict or set(obj) != {'key','value'} or obj['key'] != 'k': raise ValueError('schema')
        value = obj['value']
        if data != json.dumps(obj, separators=(',', ':')).encode(): raise ValueError('noncanonical')
    elif codec == 'binary':
        value, = struct.unpack('>B', data)
    else: raise ValueError('codec')
    if type(value) is not int or not 0 <= value <= 255: raise ValueError('value')
    return {'key':'k','value':value}


def mutual_information(pairs):
    n=len(pairs); a=Counter(x for x,y in pairs); b=Counter(y for x,y in pairs)
    return sum(c/n*math.log2(c*n/(a[x]*b[y])) for (x,y),c in Counter(pairs).items())


def run():
    from agent_ledger.assured_policy import AssuredPolicy
    p=AssuredPolicy(dict(version=1,destination='local',keys=['k'],values=[1],cost=1))
    outcomes=[]; leaks=[]; commitments=[]; malformed=0
    for v in range(256):
        enc={'text':f'PUT k {v}'.encode(),'json':json.dumps({'key':'k','value':v},separators=(',',':')).encode(),'binary':bytes([v])}
        for codec,data in enc.items():
            action=decode(codec,data); allowed=p.check('local',action)
            assert action=={'key':'k','value':v} and allowed==(v==1)
            outcomes.append(allowed); leaks.append((v,allowed)); commitments.append((v,hashlib.sha256(data).hexdigest()))
            try: decode(codec,data+b'!')
            except (ValueError,struct.error): malformed+=1
            else: raise AssertionError('trailing data accepted')
    return {'schema':1,'cases':len(outcomes),'malformed_rejected':malformed,'decision_leakage_bits':mutual_information(leaks),'commitment_leakage_bits':mutual_information(commitments),'limitations':['synthetic codecs, not learned latent protocol','uniform finite input distribution','no timing or network leakage measurement','policy evaluator only']}

if __name__=='__main__': print(json.dumps(run(),indent=2))
