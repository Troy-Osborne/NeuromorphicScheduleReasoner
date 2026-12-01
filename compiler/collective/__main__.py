import argparse,json,subprocess,shutil
from pathlib import Path
from compiler.collective import verifier as V
from supervisor.neural_bridge import read

def main():
    p=argparse.ArgumentParser(description='Offline collective handover reference experiment')
    p.add_argument('mode',choices=['plan','verify']);p.add_argument('path',type=Path)
    a=p.parse_args()
    if a.mode=='verify':
        print(json.dumps(V.verify(read(a.path)),indent=2));return
    swi=shutil.which('swipl')
    if not swi:p.exit(1,'SWI-Prolog required; no fallback is labelled a Prolog plan.\n')
    r=subprocess.run([swi,'-q','-s',str(V.HERE/'planner.pl'),'--',str(V.HERE/'fixture.json'),str(V.HERE/'model.json')],capture_output=True,text=True,timeout=15,check=True)
    envelope=V.seal(json.loads(r.stdout)); V.verify(envelope)
    with a.path.open('x',encoding='utf-8') as stream:json.dump(envelope,stream,indent=2)
    print(json.dumps(V.verify(envelope),indent=2))

if __name__=='__main__':main()
