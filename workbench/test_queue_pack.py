import copy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from workbench import native as N, queue_pack as P
from experiments import experiment_batch as B


class QueuePackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = sqlite3.connect(':memory:', isolation_level=None)
        self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE operator(paused INTEGER)')
        self.db.execute('INSERT INTO operator VALUES(0)')
        N.initialize(self.db)
        pins = {p:'a'*64 for p in P.CORE_PINS}
        mock = patch.object(B,'sources',return_value=pins); mock.start(); self.addCleanup(mock.stop)
        def plan(name, depth):
            return dict(schema='nsr.batch/1',name=name,purpose='fixture',required_sources=pins,max_jobs=1,
                groups=[dict(id='cascade',protocol='cascade',params=dict(split='smoke',depths=[depth],candidates=['fixed8']),matrix={},timeout_seconds=10,claim='execution_only')])
        self.pack=dict(schema=P.SCHEMA,name='fixture',purpose='fixture',max_jobs=2,max_timeout_seconds=20,
                       stages=[dict(id='first',plan=plan('first',1)),dict(id='second',plan=plan('second',2))])
    def test_atomic_idempotent_and_staged_claim(self):
        p=P.preview(self.root,self.pack); self.assertEqual((p['jobs'],p['timeout_seconds']),(2,20))
        result=P.enqueue(self.db,self.root,self.pack); self.assertFalse(result['already_imported'])
        self.assertTrue(P.enqueue(self.db,self.root,self.pack)['already_imported'])
        stages=P.snapshot(self.db)[0]['stages']; a,b=[x['run_id'] for x in stages]
        N.change(self.db,b,'priority',100)
        self.assertEqual(N.claim(self.db)[0],a)
        N.finish(self.db,a,1,attempt=1); self.assertIsNone(N.claim(self.db))
        self.assertTrue(P.snapshot(self.db)[0]['stages'][1]['blocked_by_predecessor'])
        N.change(self.db,a,'retry'); self.assertEqual(N.claim(self.db)[0],a)
        N.finish(self.db,a,0,attempt=2); self.assertEqual(N.claim(self.db)[0],b)
        N.finish(self.db,b,0,attempt=1)
        self.assertEqual([s['status'] for s in P.consistent_report(self.db,result['pack_id'])['stages']],['completed','completed'])
    def test_reject_invalid_pack_without_writes(self):
        for case in ('budget','pins','duplicate','plan_reference'):
            p=copy.deepcopy(self.pack)
            if case=='budget': p['max_timeout_seconds']=19
            if case=='pins': p['stages'][1]['plan']['required_sources'].pop('symplectic_rf.py')
            if case=='duplicate': p['stages'][1]['plan']=p['stages'][0]['plan']
            if case=='plan_reference': p['stages'][1]={'id':'second','plan':'../escape.json','git_blob':'0'*40}
            with self.assertRaises(ValueError): P.enqueue(self.db,self.root,p)
            self.assertEqual(self.db.execute('SELECT COUNT(*) FROM wb_runs').fetchone()[0],0)
    def test_pinned_file_and_json_validation(self):
        p=copy.deepcopy(self.pack); plan=p['stages'][0]['plan']; folder=self.root/'experiments'/'plans';folder.mkdir(parents=True)
        raw=json.dumps(plan).encode(); file=folder/'p.json';file.write_bytes(raw)
        p['stages'][0]={'id':'first','plan':'p.json','git_blob':P.git_blob(raw)}
        self.assertEqual(P.preview(self.root,p)['jobs'],2)
        file.write_bytes(raw+b' ')
        with self.assertRaises(ValueError): P.preview(self.root,p)
        for raw in (b'{"a":1,"a":2}',b'{"a":NaN}',b'{"a":1e999}'):
            with self.assertRaises(ValueError): P.decode(raw)
    def test_export_partial_without_overwrite(self):
        k=P.enqueue(self.db,self.root,self.pack)['pack_id']; a=N.claim(self.db)[0];N.finish(self.db,a,1,attempt=1)
        control=self.root/'.nsr'/'runs'/a;control.mkdir(parents=True);(control/'attempt-0001.log').write_text('fixture failure')
        target=self.root/'report.zip';r=P.export(self.db,self.root,k,target)
        self.assertEqual(r['skipped_nonterminal_stages'],['second']); self.assertEqual(len(r['files']),1)
        with self.assertRaises(FileExistsError): P.export(self.db,self.root,k,target)
        self.assertTrue(target.is_file())

if __name__=='__main__': unittest.main()
