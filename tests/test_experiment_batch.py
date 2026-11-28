"""Adversarial tests for batch/1, independent of long experiment runs."""
from pathlib import Path
import copy
import json
import sys
import tempfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiments import experiment_batch as B


def plan(name='smoke_v2'):
    return B.read(ROOT/'experiments/plans'/f'{name}.json')


def rejects(fn):
    try: fn()
    except (ValueError,TypeError,KeyError,FileExistsError): return
    raise AssertionError('invalid operation accepted')


def test_expansion_is_deterministic_and_complete():
    p=plan('cascade_holdout_fixed8_v2'); jobs=B.compile_plan(p)
    assert jobs==B.compile_plan(copy.deepcopy(p)) and len(jobs)==4
    assert [j['params']['depths'] for j in jobs]==[[1],[2],[4],[8]]
    assert len({j['id'] for j in jobs})==4
    assert len(B.compile_plan(plan('discovery_dev_v2')))==7
    assert len(B.compile_plan(plan('matched_tempo_v3_batch_v2')))==9


def test_job_budget_and_overlap_rejected():
    p=plan('cascade_holdout_fixed8_v2'); p['max_jobs']=3
    rejects(lambda:B.compile_plan(p))
    p=plan('cascade_holdout_fixed8_v2'); p['groups'][0]['matrix']['depths']=[[1,2],[2,4]]
    rejects(lambda:B.compile_plan(p))


def test_unknown_protocol_and_injected_option_rejected():
    p=plan(); p['groups'][0]['protocol']='shell'
    rejects(lambda:B.compile_plan(p))
    p=plan(); p['groups'][0]['params']['candidates']=['--output']
    rejects(lambda:B.compile_plan(p))
    p=plan(); p['groups'][0]['params']['output']='somewhere'
    rejects(lambda:B.compile_plan(p))


def test_holdout_cannot_select_multiple_candidates():
    p=plan('cascade_holdout_fixed8_v2'); g=copy.deepcopy(p['groups'][0]); g['id']='other'; g['params']['candidates']=['native8']; p['groups'].append(g)
    rejects(lambda:B.compile_plan(p))


def test_nonfinite_duplicate_json_and_exclusive_write():
    with tempfile.TemporaryDirectory() as d:
        f=Path(d)/'x.json'; f.write_text('{"a":1,"a":2}')
        rejects(lambda:B.read(f)); f.write_text('{"a":1e999}')
        rejects(lambda:B.read(f)); rejects(lambda:B.write(f,{}))
        assert f.read_text()=='{"a":1e999}'


def test_partial_or_failed_attempt_is_not_complete():
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d); j=B.compile_plan(plan())[0]; m={'sources':{}}
        attempt=folder/j['id']/'attempt-0001'; attempt.mkdir(parents=True)
        B.write(attempt/'intent.json',{'test':True})
        assert not B.completed(folder,j,m)
        B.write(attempt/'receipt.json',dict(job_id=j['id'],manifest_sha256=B.digest(m),status='failed'))
        assert not B.completed(folder,j,m)
        assert (attempt/'intent.json').exists()


def test_completed_attempt_revalidated_and_tampering_rejected():
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d); j=B.compile_plan(plan())[0]; m={'sources':{}}
        attempt=folder/j['id']/'attempt-0001'; attempt.mkdir(parents=True)
        output=attempt/'result.json'; B.write(output,{'fixture':True})
        B.write(attempt/'receipt.json',dict(job_id=j['id'],manifest_sha256=B.digest(m),status='complete',files={'result.json':B.sha(output)},verification={'trials':4}))
        with patch.object(B,'verify_output',return_value={'trials':4}) as check:
            assert B.completed(folder,j,m); check.assert_called_once()
            output.write_text('{"fixture":false}')
            rejects(lambda:B.completed(folder,j,m))


def test_invalid_output_retry_preserves_attempt():
    with tempfile.TemporaryDirectory() as d:
        folder=Path(d); j=B.compile_plan(plan())[0]; m={'sources':{}}
        def fake(args,**kw):
            Path(args[-1]).write_text('{}'); return type('Result',(),{'returncode':0})()
        with patch.object(B.subprocess,'run',side_effect=fake), patch.object(B,'sources',return_value={}), patch.object(B,'verify_output',side_effect=ValueError('invalid result')):
            assert not B.run_job(folder,j,m); assert not B.run_job(folder,j,m)
        assert [x.name for x in sorted((folder/j['id']).iterdir())]==['attempt-0001','attempt-0002']
        for x in (folder/j['id']).iterdir(): assert B.read(x/'receipt.json')['status']=='failed'


if __name__=='__main__':
    import testkit
    sys.exit(testkit.run(testkit.discover(globals())))
