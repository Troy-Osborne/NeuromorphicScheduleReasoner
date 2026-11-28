"""Generate exact symbolic interventions and a bounded discriminating row plan."""
from __future__ import annotations
import argparse
import copy
import hashlib
import itertools
import json
from pathlib import Path
import composite_contract as C

MAX_VARIANTS = 128


def candidate(source):
    # Accept a contract or a found synthesis witness, not a negative result.
    C.require(type(source) is dict, 'invalid source')
    if source.get('schema') == 'nsr.composite_synthesis_result/1':
        C.require(source.get('status') == 'found', 'no synthesis witness')
        source = source['candidate']
    checked = C.execute(source)
    C.require(checked['prediction_matches'], 'baseline prediction mismatch')
    return source


def plan(source, max_variants=MAX_VARIANTS, max_rows=16):
    C.require(type(max_variants) is int and 1 <= max_variants <= MAX_VARIANTS, 'variant budget')
    C.require(type(max_rows) is int and 0 <= max_rows <= 16, 'row budget')
    base = candidate(source)
    reg = C.validate(base)
    nodes = base['nodes']
    variants = []
    attempted = 0

    def add(action, graph):
        nonlocal attempted
        attempted += 1
        if len(variants) >= max_variants:
            return False
        checked = C.execute(graph)
        table = checked['observed_table']
        graph['expected_table'] = table
        graph['physical_obligations'] = []
        variants.append(dict(id=len(variants), action=action, graph=graph, table=table,
                             changed_rows=[i for i,(a,b) in enumerate(zip(base['expected_table'],table)) if a!=b],
                             physical_status='unknown'))
        return True

    add({'kind':'intact'},copy.deepcopy(base))
    for i,n in enumerate(nodes):
        for j,w in enumerate(n['args']):
            for bit in (0,1):
                if w == {'const':bit}:
                    continue
                g=copy.deepcopy(base);g['nodes'][i]['args'][j]={'const':bit}
                add(dict(kind='clamp_binding',target=n['id'],port=j,source=w,bit=bit),g)
            if 'out' in w and len(nodes)<32:
                # Clone the producer, preserving its own input bindings, then
                # redirect precisely one consumer port. Original remains live.
                p=next(k for k in nodes if k['id']==w['out'])
                existing={k['id'] for k in nodes};k=0
                while 'fork_'+str(k) in existing: k+=1
                child='fork_'+str(k)
                g=copy.deepcopy(base);dup=copy.deepcopy(p);dup['id']=child
                g['nodes'][i]['args'][j]={'out':child};g['nodes'].insert(i,dup)
                add(dict(kind='fork_reroute',parent=p['id'],child=child,target=n['id'],port=j),g)
        for key,entry in reg.items():
            if key==n['key'] or entry['arity']!=len(n['args']):
                continue
            g=copy.deepcopy(base);g['nodes'][i]['key']=key
            add(dict(kind='substitute',target=n['id'],old_key=n['key'],new_key=key),g)

    # Every distinct structural alternative stays in the ledger even if its
    # table is identical. A row distinguishes pairs of different tables only.
    pairs=list(itertools.combinations(range(len(variants)),2))
    covers=[{(i,j) for i,j in pairs if variants[i]['table'][r]!=variants[j]['table'][r]}
            for r in range(16)]
    unresolved=set().union(*covers)
    distinguishable=len(unresolved)
    selected=[]
    for _ in range(max_rows):
        if not unresolved: break
        row=max(range(16),key=lambda r:(len(covers[r]&unresolved),-r))
        covered=covers[row]&unresolved
        selected.append(dict(row=row,inputs=dict(zip(C.PORTS,C.DOMAIN[row])),
                             newly_distinguished_pairs=len(covered),
                             predictions=[v['table'][row] for v in variants]))
        unresolved-=covered
    groups={}
    for v in variants:
        groups.setdefault(tuple(v['table']),[]).append(v['id'])
    return dict(schema='nsr.counterfactual_plan/1',baseline=base,
                variant_status='complete' if attempted==len(variants) else 'variant_budget_exhausted',
                attempted_variants=attempted,variant_count=len(variants),variants=variants,
                row_status='complete' if not unresolved else 'row_budget_exhausted',
                row_plan=selected,distinguishable_pairs=distinguishable,
                remaining_distinguishable_pairs=len(unresolved),
                equivalent_groups=[g for g in groups.values() if len(g)>1],
                physical_status='unknown',scope='symbolic_intervention_hypotheses_only')


def run(source, output, max_variants=MAX_VARIANTS, max_rows=16):
    if output.exists():
        raise FileExistsError(output)
    raw=source.read_bytes()
    def unique(pairs):
        d=dict(pairs)
        C.require(len(d)==len(pairs), 'duplicate JSON key')
        return d
    parsed=json.loads(raw.decode('utf-8'),object_pairs_hook=unique)
    json.dumps(parsed,allow_nan=False)
    result=plan(parsed,max_variants,max_rows)
    result.update(source_sha256=hashlib.sha256(raw).hexdigest(),
                  code_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                               (Path(__file__),Path(C.__file__))},
                  limits=dict(max_variants=max_variants,max_rows=max_rows))
    with output.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--max-variants',type=int,default=MAX_VARIANTS)
    p.add_argument('--max-rows',type=int,default=16)
    a=p.parse_args();r=run(a.source,a.output,a.max_variants,a.max_rows)
    print(r['variant_status'],r['variant_count'],r['row_status'],len(r['row_plan']))
