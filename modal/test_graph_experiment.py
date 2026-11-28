import copy
import json
import sys
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from modal import graph_experiment as G
import testkit


def sample():
    def graph(name,op):
        return dict(name=name,world='world_'+name,nodes=[dict(handle='g0',name='g',rigid_id='entity_0',revision=int(op=='xor'),op=op,args=['a','b'],parent='none'),dict(handle='g1',name='h',rigid_id='entity_1',revision=0,op='and',args=['g0','n'],parent='none')],output='g1',expected_table=[((a|b) if op=='or' else (a^b))&n for a,b,n,e in G.DOMAIN])
    return dict(schema=G.SCHEMA,id='test',graphs=[graph('intact','or'),graph('rewritten','xor')])


def rejected(obj):
    try: G.execute(obj)
    except ValueError: return
    raise AssertionError('invalid request accepted')


def test_composite_and_counterfactual():
    r=G.execute(sample()); assert r['all_predictions_match']
    assert r['comparisons'][0]['different_rows']==[14,15]
    assert len(r['results'][0]['rows'])==16


def test_wrong_prediction_preserved():
    a=sample(); a['graphs'][0]['expected_table'][0]=1
    r=G.execute(a); assert not r['all_predictions_match']
    assert r['results'][0]['mismatch_indices']==[0]


def test_bad_topology_rejected():
    a=sample(); a['graphs'][0]['nodes'][0]['args'][0]='g1'; rejected(a)
    a=sample(); a['graphs'][0]['nodes'][1]['args'][0]='absent'; rejected(a)
    a=sample(); a['graphs'][0]['nodes'][1]['op']='eval'; rejected(a)


def test_identity_and_schema_rejected():
    a=sample(); a['graphs'][0]['nodes'][1]['rigid_id']='entity_0'; rejected(a)
    a=sample(); a['graphs'][1]['name']='intact'; rejected(a)
    a=sample(); a['graphs'][0]['nodes'][0]['revision']=True; rejected(a)
    a=sample(); a['graphs'][0]['expected_table'][0]=True; rejected(a)


def test_exclusive_artifact_and_fingerprints():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'request.json'; q=Path(d)/'result.json';p.write_text(json.dumps(sample()))
        artifact=G.run(p,q); before=q.read_bytes()
        assert artifact['scope']=='exact_boolean_reference_only' and artifact['request_sha256']==G.sha(p)
        assert len(artifact['source_sha256'])==2
        try: G.run(p,q)
        except FileExistsError: pass
        else: raise AssertionError('overwrote')
        assert q.read_bytes()==before


def test_duplicate_json_key_rejected():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'request.json';p.write_text('{"id":"a","id":"b"}')
        try: G.read_request(p)
        except ValueError: return
        raise AssertionError('duplicate key accepted')

if __name__=='__main__': sys.exit(testkit.run(testkit.discover(globals())))
