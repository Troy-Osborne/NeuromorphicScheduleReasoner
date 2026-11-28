"""Independent exact evaluation of a specialist-table composite, not a physical simulator."""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
from pathlib import Path

PORTS = ('a', 'b', 'n', 'e')
DOMAIN = tuple(itertools.product((0, 1), repeat=4))
SCHEMA = 'nsr.composite_contract/1'


def require(ok, why):
    if not ok:
        raise ValueError(why)


def fields(d, names):
    return type(d) is dict and set(d) == set(names.split())


def text(s):
    return type(s) is str and 0 < len(s) <= 65536


def bits(table, size):
    return type(table) is list and len(table) == size and all(type(v) is int and v in (0, 1) for v in table)


def read(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), 'duplicate JSON key')
        return result
    result = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)
    json.dumps(result, allow_nan=False)
    return result


def wire_valid(w, known):
    if type(w) is not dict or len(w) != 1:
        return False
    if 'input' in w:
        return w['input'] in PORTS
    if 'const' in w:
        return type(w['const']) is int and w['const'] in (0, 1)
    if 'out' in w:
        return text(w['out']) and w['out'] in known
    return False


def validate(r):
    require(fields(r, 'schema id registry nodes output expected_table context physical_obligations') and r['schema'] == SCHEMA, 'schema or fields')
    require(text(r['id']) and text(r['context']) and bits(r['expected_table'], 16), 'invalid metadata or expected table')
    require(type(r['registry']) is list and len(r['registry']) <= 128, 'invalid registry size')
    reg = {}
    for e in r['registry']:
        require(fields(e, 'key arity table') and text(e['key']) and e['key'] not in reg, 'invalid or duplicate registry key')
        a = e['arity']
        require(type(a) is int and 0 <= a <= 4 and bits(e['table'], 2**a), 'invalid specialist table')
        reg[e['key']] = e
    require(type(r['nodes']) is list and len(r['nodes']) <= 32, 'invalid node count')
    known = set()
    for n in r['nodes']:
        require(fields(n, 'id key args') and text(n['id']) and n['id'] not in known, 'invalid or duplicate instance')
        require(text(n['key']) and n['key'] in reg, 'unknown specialist revision')
        require(type(n['args']) is list and len(n['args']) == reg[n['key']]['arity'], 'incorrect interface arity')
        require(all(wire_valid(w, known) for w in n['args']), 'invalid, cyclic or dangling binding')
        known.add(n['id'])
    require(wire_valid(r['output'], known), 'invalid output')
    require(type(r['physical_obligations']) is list and all(text(x) for x in r['physical_obligations']), 'invalid obligation metadata')
    return reg


def execute(r):
    reg = validate(r)
    rows = []
    for row in DOMAIN:
        env, values = dict(zip(PORTS, row)), {}
        def value(w):
            k, v = next(iter(w.items()))
            return env[v] if k == 'input' else v if k == 'const' else values[v]
        for n in r['nodes']:
            # Independent bit-string indexing instead of the Prolog accumulator.
            binary = ''.join(str(value(w)) for w in n['args'])
            values[n['id']] = reg[n['key']]['table'][int(binary or '0', 2)]
        rows.append({'inputs':env, 'instances':values, 'output':value(r['output'])})
    observed = [x['output'] for x in rows]
    different = [i for i,(a,b) in enumerate(zip(observed,r['expected_table'])) if a != b]
    dependencies = [p for j,p in enumerate(PORTS) if any(observed[i] != observed[i^(1<<(3-j))] for i in range(16))]
    # Reconstruct obligations from actual bindings, irrespective of asserted
    # prose in a request. No physical evidence is consumed by this evaluator.
    obligations = [{'kind':'instance','id':n['id'],'key':n['key']} for n in r['nodes']]
    obligations += [{'kind':'binding','target':n['id'],'port':i,'source':w} for n in r['nodes'] for i,w in enumerate(n['args'])]
    obligations += [{'kind':'output','source':r['output']},{'kind':'joint_behaviour'}]
    return dict(rows=rows,observed_table=observed,mismatch_indices=different,
                prediction_matches=not different,dependent_inputs=dependencies,
                physical_status='unknown',unmet_physical_obligations=obligations)


def run(request, output):
    r = read(request)
    result = execute(r)
    artifact = dict(schema='nsr.composite_contract_result/1',scope='symbolic_table_composition_only',
                    request=r,request_sha256=hashlib.sha256(request.read_bytes()).hexdigest(),
                    evaluator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),**result)
    with output.open('x',encoding='utf-8') as f:
        json.dump(artifact,f,indent=2,allow_nan=False); f.write('\n')
    return artifact


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('request',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args(); r=run(a.request,a.output)
    print('prediction matches:',r['prediction_matches'],'dependent inputs:',r['dependent_inputs'],'physical status:',r['physical_status'])


if __name__=='__main__': main()
