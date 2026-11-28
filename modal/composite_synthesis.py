"""Bounded exact single-output synthesis over specialist truth tables."""
from __future__ import annotations
import argparse
from collections import deque
import hashlib
import itertools
import json
from pathlib import Path
import composite_contract as C

SCHEMA = 'nsr.composite_synthesis/1'


def validate(q):
    C.require(C.fields(q, 'schema id registry target inputs allow_constants max_nodes max_evaluations context') and q['schema'] == SCHEMA, 'invalid request')
    C.require(type(q['inputs']) is list and all(p in C.PORTS for p in q['inputs']) and len(set(q['inputs'])) == len(q['inputs']), 'invalid input ports')
    C.require(type(q['allow_constants']) is bool, 'invalid constants policy')
    for k, lo, hi in [('max_nodes',0,6),('max_evaluations',1,50000)]:
        C.require(type(q[k]) is int and lo <= q[k] <= hi, 'invalid '+k)
    # Reuse the registry, metadata and target validation of the exact evaluator.
    C.validate(contract(q, [], {'const':0}))


def contract(q, nodes, output):
    return dict(schema=C.SCHEMA,id=q['id'],registry=q['registry'],nodes=nodes,
                output=output,expected_table=q['target'],context=q['context'],physical_obligations=[])


def mask(bits):
    return sum(v << i for i,v in enumerate(bits))


def apply(table, args):
    result=0
    for row in range(16):
        idx=0
        for arg in args:
            idx=(idx<<1)|((arg>>row)&1)
        result |= table[idx]<<row
    return result


def synthesize(q):
    validate(q)
    target=mask(q['target'])
    # Available functions map to one witness wire. Functional duplicates are
    # redundant for this single-output, unlimited fanout, pure symbolic model.
    base={mask([r[C.PORTS.index(p)] for r in C.DOMAIN]):{'input':p} for p in q['inputs']}
    if q['allow_constants']:
        base.update({0:{'const':0},65535:{'const':1}})
    queue=deque([(base,[])])
    seen={frozenset(base)}
    attempts=0
    expanded=0

    def finish(status, nodes=None, out=None):
        result=dict(status=status, candidate_evaluations=attempts,expanded_states=expanded,
                    distinct_states=len(seen),physical_status='unknown',
                    equivalence='available_boolean_functions_only')
        if status=='found':
            candidate=contract(q,nodes,out)
            checked=C.execute(candidate)
            if not checked['prediction_matches']:
                raise AssertionError('independent evaluator disagrees with search')
            result.update(candidate=candidate,node_count=len(nodes),
                          validation_obligations=checked['unmet_physical_obligations'],
                          dependent_inputs=checked['dependent_inputs'])
        return result

    if target in base:
        return finish('found',[],base[target])
    while queue:
        available,nodes=queue.popleft()
        expanded+=1
        if len(nodes)>=q['max_nodes']:
            continue
        for entry in q['registry']:
            for args in itertools.product(available,repeat=entry['arity']):
                if attempts>=q['max_evaluations']:
                    return finish('budget_exhausted')
                attempts+=1
                value=apply(entry['table'],args)
                if value in available:
                    continue
                handle='g'+str(len(nodes))
                wire={'out':handle}
                added=nodes+[dict(id=handle,key=entry['key'],args=[available[a] for a in args])]
                if value==target:
                    return finish('found',added,wire)
                # Do not queue states which can no longer add a node.
                if len(added)>=q['max_nodes']:
                    continue
                signature=frozenset((*available,value))
                if signature not in seen:
                    seen.add(signature)
                    queue.append(({**available,value:wire},added))
    return finish('not_found_within_bound')


def run(request, output):
    if output.exists():
        raise FileExistsError(output)
    raw=request.read_bytes()
    def unique(pairs):
        d=dict(pairs)
        C.require(len(d)==len(pairs), 'duplicate JSON key')
        return d
    q=json.loads(raw.decode('utf-8'),object_pairs_hook=unique)
    json.dumps(q,allow_nan=False)
    result=synthesize(q)
    artifact=dict(schema='nsr.composite_synthesis_result/1',request=q,
                  request_sha256=hashlib.sha256(raw).hexdigest(),
                  source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                                 (Path(__file__),Path(C.__file__))},**result)
    with output.open('x',encoding='utf-8') as f:
        json.dump(artifact,f,indent=2,allow_nan=False);f.write('\n')
    return artifact


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('request',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args();r=run(a.request,a.output)
    print(r['status'],r.get('node_count'),r['candidate_evaluations'])
