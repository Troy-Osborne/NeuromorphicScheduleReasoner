"""Independent discrete reference replay; does not import the planner."""
from pathlib import Path
from itertools import combinations
import hashlib, json, subprocess, shutil, sys
from compiler.model import digest, require, exact

HERE = Path(__file__).parent

def fixture():
    return json.loads((HERE / 'lease_fixture.json').read_text(encoding='utf-8'))

def validate_leases(leases):
    for m,c,start,end in leases:
        require(type(start) is int and type(end) is int and 0 <= start < end,'invalid lease interval')
    for (m,c,s,e),(n,d,u,v) in combinations(leases,2):
        require(m!=n or e<=u or v<=s,'overlapping exclusive leases')


def replay(f, w, ticks):
    require(w['permission'] == 'granted', 'authority')
    require(type(ticks) is list and len(ticks) == 6 and
            all(type(t) is int and 0 < t < f['horizon'] for t in ticks) and
            sorted(set(ticks)) == ticks, 'invalid event times')
    r,s,l,u,v,d = ticks
    require(r >= w['spare_from'] and s-r >= f['latency'] and
            v-u >= f['latency'] and l <= f['a_release_by'] and
            d <= f['b_release_by'], 'environment, latency or deadline')
    owners = {'old':'A','base':'B'}; selected = {'A':'old','B':'base'}
    events = dict(zip(ticks, [('recruit','A','spare'),('switch','A','spare'),
        ('release','A','old'),('recruit','B','old'),('switch','B','old'),('release','B','base')]))
    trace=[]; leases=[['spare','environment',0,w['spare_from']]]; starts={'old':0,'base':0}
    for t in range(f['horizon']):
        if t in events:
            op,c,m = events[t]
            if op == 'recruit':
                require(m not in owners, 'double ownership'); owners[m]=c; starts[m]=t
            elif op == 'switch':
                require(owners.get(m)==c and t-starts[m]>=f['latency'], 'not ready'); selected[c]=m
            else:
                require(owners.get(m)==c and selected[c]!=m,'release active member')
                leases.append([m,c,starts.pop(m),t]); del owners[m]
        require(len(owners)+(t<w['spare_from'])<=f['capacity'],'capacity')
        require(all(owners.get(m)==c and f['components'][m]==f['target']
                    for c,m in selected.items()),'function/ownership discontinuity')
        trace.append(dict(tick=t,owners=dict(owners, **({'spare':'environment'} if t<w['spare_from'] else {})),selected=dict(selected),
                          tables={c:f['components'][m] for c,m in selected.items()}))
    require(selected=={'A':'spare','B':'old'} and owners=={'spare':'A','old':'B'},'incomplete handover')
    leases += [[m,c,starts[m],f['horizon']] for m,c in sorted(owners.items())]
    validate_leases(leases)
    return dict(trace=trace,leases=leases,checked_rows=8*f['horizon'],membership_events=4)

def verify(f,p,origin="hand_authored_reference"):
    require(origin in ("hand_authored_reference","prolog_subprocess"),"origin label")
    require(exact(p,'schema worlds') and p['schema']=='nsr.collective_lease_plan/1','plan schema')
    require(type(p['worlds']) is list and len(p['worlds'])==len(f['worlds']),'world coverage')
    results=[]
    for w,row in zip(f['worlds'],p['worlds']):
        require(row['world']==w['id'] and row['status']==w['prediction'],'prediction/world mismatch')
        status=row['status']
        require(exact(row,'world status ticks' if status=='candidate' else 'world status'),'row schema')
        if status=='candidate':
            result=replay(f,w,row['ticks'])
        elif status=='no_schedule_in_catalogue':
            require(w['permission']=='granted','authority not resolved')
            for candidate in combinations(range(1,f['horizon']),6):
                try: replay(f,w,list(candidate))
                except ValueError: continue
                raise ValueError('counterexample to no-schedule claim')
            result={'enumerated_candidates':len(list(combinations(range(1,f['horizon']),6)))}
        else:
            require(w['permission']=={'authority_obligation':'unknown','authority_denied':'denied'}[status],'authority witness')
            result={}
        results.append(dict(row,**result))
    pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
          (HERE/'lease_fixture.json', HERE/'lease_planner.pl',Path(__file__),HERE.parent/'model.py',HERE.parent.parent/'modal'/'modal_logic.pl')}
    observations=[]
    for result in results:
        world=result['world']; status=result['status']
        if status=='candidate':
            observations.extend([
                {'world':world,'predicate':'reference_continuity','args':['A',f['horizon']]},
                {'world':world,'predicate':'reference_continuity','args':['B',f['horizon']]},
                {'world':world,'predicate':'reference_recruited_after_release','args':['old','A','B']},
                {'world':world,'predicate':'reference_exclusive_leases','args':[len(result['leases'])]}])
        else:
            observations.append({'world':world,'predicate':status,'args':[]})
    body=dict(schema='nsr.collective_lease_receipt/1',scope=f['scope'],fixture_digest=digest(f),
              plan_digest=digest(p),proposal_origin=origin,sources=pins,worlds=results,observations=observations,review_status='unreviewed',
              physical_status='unknown',execution_status='blocked')
    return dict(id=digest(body),**body)

def main():
    if len(sys.argv)!=2: raise SystemExit('usage: python -m compiler.collective.lease_verify NEW_RECEIPT.json')
    swi=shutil.which('swipl')
    if not swi: raise SystemExit('SWI-Prolog required; no fallback')
    p=json.loads(subprocess.run([swi,'-q','-s',str(HERE/'lease_planner.pl'),'--',str(HERE/'lease_fixture.json')],
                                capture_output=True,text=True,check=True,timeout=15).stdout)
    receipt=verify(fixture(),p,"prolog_subprocess")
    with Path(sys.argv[1]).open('x',encoding='utf-8') as out: json.dump(receipt,out,indent=2)

if __name__=='__main__': main()
