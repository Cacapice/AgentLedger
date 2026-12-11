import pytest
from agent_ledger.portfolio import observation, verify, qualification_inputs

def sample(**kw):
    args=dict(source='AgentLedger',revision='test',domain='representation-invariance',claim='finite decoder agreement',evidence=[{'name':'result.json','sha256':'a'*64}],limitations=['synthetic only'],status='observed')
    args.update(kw)
    return observation(**args)

def test_roundtrip_and_no_authority():
    r=sample(); assert verify(r)['limitations']==['synthetic only']
    q=qualification_inputs([r]); assert q['qualification']=='unqualified' and not q['publication_authorized']
    assert 'construct-validity' in q['missing_domains']

def test_tamper():
    r=sample(); r['body']['claim']='production secure'
    with pytest.raises(ValueError): verify(r)

def test_missing_evidence():
    with pytest.raises(ValueError): sample(evidence=[])
    assert 'representation-invariance' in qualification_inputs([sample(status='unavailable',evidence=[])])['missing_domains']

def test_missing_limitations():
    with pytest.raises(ValueError): sample(limitations=[])
