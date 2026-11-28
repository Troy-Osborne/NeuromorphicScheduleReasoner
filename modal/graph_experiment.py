"""ECL symbolic graph /1: independent exact evaluator; no physical claims."""
from __future__ import annotations
import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from experiments.conditional_microcircuits import Circuit, Gate, DOMAIN, PORTS

SCHEMA = 'nsr.symbolic_graph/1'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_request(path):
    def unique(pairs):
        d = dict(pairs)
        require(len(d) == len(pairs), 'duplicate JSON key')
        return d
    obj = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique)
    json.dumps(obj, allow_nan=False)
    return obj


def text(v):
    return type(v) is str and 0 < len(v) <= 32768


def bits(v):
    return type(v) is list and len(v) == 16 and all(type(b) is int and b in (0, 1) for b in v)


def fields(d, expected):
    return type(d) is dict and set(d) == set(expected.split())


def validate(request):
    require(fields(request, 'schema id graphs') and request['schema'] == SCHEMA and text(request['id']), 'invalid request')
    graphs = request['graphs']
    require(type(graphs) is list and 1 <= len(graphs) <= 64, 'invalid graph count')
    names = set()
    circuits = []
    for graph in graphs:
        require(fields(graph, 'name world nodes output expected_table'), 'invalid graph fields')
        require(text(graph['name']) and graph['name'] not in names and text(graph['world']), 'invalid or duplicate variant')
        names.add(graph['name'])
        require(bits(graph['expected_table']) and text(graph['output']), 'invalid expected table or output')
        nodes = graph['nodes']
        require(type(nodes) is list and len(nodes) <= 16, 'invalid node count')
        ids, labels, gates = set(), set(), []
        for node in nodes:
            require(fields(node, 'handle name rigid_id revision op args parent'), 'invalid node fields')
            require(all(text(node[k]) for k in ('handle','name','rigid_id','op','parent')), 'invalid node text')
            require(node['rigid_id'] not in ids and node['name'] not in labels, 'duplicate rigid identity or local name')
            require(type(node['revision']) is int and node['revision'] >= 0, 'invalid revision')
            require(type(node['args']) is list and all(text(x) for x in node['args']), 'invalid wires')
            ids.add(node['rigid_id']); labels.add(node['name'])
            gates.append(Gate(node['handle'],node['op'],tuple(node['args'])))
        # Existing reference implementation validates operators, arities,
        # topological order, unique wire handles and output existence.
        circuits.append(Circuit(tuple(gates),graph['output']))
    return circuits


def execute(request):
    circuits = validate(request)
    results = []
    for graph,circuit in zip(request['graphs'],circuits):
        rows = [dict(inputs=dict(zip(PORTS,row)),output=circuit.evaluate(row)) for row in DOMAIN]
        observed = [r['output'] for r in rows]
        expected = graph['expected_table']
        results.append(dict(name=graph['name'],world=graph['world'],rows=rows,observed_table=observed,
                            mismatch_indices=[i for i,(x,y) in enumerate(zip(observed,expected)) if x!=y],
                            prediction_matches=observed==expected))
    # Compare output functions, not physical or metaphysical identity.
    comparisons = [dict(left=a['name'],right=b['name'],different_rows=[i for i,(x,y) in enumerate(zip(a['observed_table'],b['observed_table'])) if x!=y])
                   for i,a in enumerate(results) for b in results[i+1:]]
    return dict(results=results,comparisons=comparisons,all_predictions_match=all(r['prediction_matches'] for r in results))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(request_path, output_path):
    if output_path.exists():
        raise FileExistsError(output_path)
    request = read_request(request_path)
    result = execute(request)
    sources = [Path(__file__).resolve(),ROOT/'experiments/conditional_microcircuits.py']
    # Include producer source identity as present at execution, not proof of origin.
    producer = sorted((ROOT/'modal').glob('*.pl'))
    artifact = dict(schema='nsr.symbolic_graph_result/1', scope='exact_boolean_reference_only',
                    request_sha256=sha(request_path),request=request,python=platform.python_version(),
                    source_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in sources},
                    available_prolog_sha256={p.relative_to(ROOT).as_posix():sha(p) for p in producer},**result)
    output_path.parent.mkdir(parents=True,exist_ok=True)
    with output_path.open('x',encoding='utf-8') as f:
        json.dump(artifact,f,indent=2,allow_nan=False)
        f.write('\n')
    return artifact


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request',type=Path); parser.add_argument('output',type=Path)
    args=parser.parse_args()
    result=run(args.request,args.output)
    for r in result['results']:
        print(r['name'], 'matches' if r['prediction_matches'] else 'COUNTEREXAMPLE',r['mismatch_indices'])
    # A scientific mismatch is retained evidence, not an execution failure.


if __name__=='__main__': main()
