"""Fail-closed internal test gate. Independent review is never self-certified."""
import argparse, json, pathlib, hashlib, xml.etree.ElementTree as ET

def junit(path):
    root=ET.parse(path).getroot()
    cases=list(root.iter('testcase'))
    return bool(cases) and all(not any(c.find(t) is not None for t in ('failure','error','skipped')) for c in cases)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--shared',required=True); p.add_argument('--experiment',required=True); p.add_argument('--output',required=True); a=p.parse_args()
    paths=[pathlib.Path(a.shared),pathlib.Path(a.experiment)]
    result=json.loads(paths[1].read_text())
    checks={'shared_no_skips':junit(paths[0]),'finite_decoder_cases':result.get('cases')==768 and result.get('malformed_rejected')==768}
    report={'schema':'agentledger.assurance.v1','checks':checks,'artifacts':{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in paths},'production_qualified':False,'limitations':['live isolation and independent review not verified by this gate','synthetic decoder experiment only']}
    pathlib.Path(a.output).write_text(json.dumps(report,indent=2)+'\n')
    if not all(checks.values()): raise SystemExit(1)
if __name__=='__main__': main()
