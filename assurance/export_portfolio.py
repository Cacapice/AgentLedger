"""Export finite experimental evidence for downstream adapters."""
import argparse, hashlib, json
from pathlib import Path
from agent_ledger.portfolio import observation, qualification_inputs

def main():
    p=argparse.ArgumentParser(); p.add_argument('--revision',required=True); p.add_argument('--experiment',type=Path,required=True); a=p.parse_args()
    raw=a.experiment.read_bytes(); data=json.loads(raw)
    record=observation(source='AgentLedger',revision=a.revision,domain='representation-invariance',claim='Finite synthetic decoder agreement',evidence=[{'name':a.experiment.name,'sha256':hashlib.sha256(raw).hexdigest()}],limitations=data['limitations'],status='observed' if data['cases']==768 and data['malformed_rejected']==768 else 'failed')
    print(json.dumps({'record':record,'qualification_input':qualification_inputs([record])},indent=2))
if __name__=='__main__': main()
