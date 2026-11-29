import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import time
from workbench import apparatus as A, native as N

class NativeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        p=patch.object(A,'DB',self.root/'db.sqlite');p.start();self.addCleanup(p.stop)
        self.db=A.open_db();self.addCleanup(self.db.close)
        self.plan={'schema':'nsr.batch/1','name':'fixture'}
        with patch.object(N,'validate',return_value=[{'id':'fixture'}]):
            self.key=N.save(self.db,self.root,self.plan)['plan_id']
            self.assertEqual(N.save(self.db,self.root,self.plan)['plan_id'],self.key)
    def test_priority_pause_and_reopen(self):
        # Windows clocks can return identical timestamps for consecutive enqueues.
        with patch.object(N.time, "time", return_value=1000.0):
            a=N.enqueue(self.db,self.key,-10)['run_id'];b=N.enqueue(self.db,self.key,10)['run_id']
        A.apply(self.db,'pause',{});self.assertIsNone(N.claim(self.db));A.apply(self.db,'resume',{})
        self.assertEqual(N.claim(self.db)[0],b);self.assertIsNone(N.claim(self.db))
        N.finish(self.db,b,0);self.assertEqual(N.claim(self.db)[0],a)
        with self.assertRaises(ValueError):N.change(self.db,a,'cancel')
        with self.assertRaises(ValueError):N.recover(self.db,a,False)
        N.recover(self.db,a,True);N.change(self.db,a,'retry');self.assertEqual(N.claim(self.db),(a,self.key,2))
        N.finish(self.db,a,0,attempt=1);self.assertIsNone(N.claim(self.db))
        N.finish(self.db,a,1,attempt=2)
        runs={r['id']:r for r in N.snapshot(self.db,self.root)['runs']}
        self.assertEqual(set(runs),{a,b})
        self.assertEqual(runs[a]['status'],'failed')
        self.assertEqual(runs[a]['attempt'],2)
        self.assertEqual([e['status'] for e in runs[a]['events']],
                         ['queued','running','interrupted','queued','running','failed'])
        self.assertEqual(runs[b]['status'],'completed')
        self.assertEqual([e['status'] for e in runs[b]['events']],
                         ['queued','running','completed'])
    def test_worker_real_subprocess_fixture(self):
        f=self.root/'experiments';f.mkdir();(f/'experiment_batch.py').write_text('import sys\nfrom pathlib import Path\np=Path(sys.argv[3]);p.mkdir(parents=True,exist_ok=True)\nprint("fixture runner")\n')
        k=N.enqueue(self.db,self.key)['run_id'];w=N.Worker(self.db,self.root);w.tick()
        for _ in range(200):
            w.tick()
            if w.process is None:break
            time.sleep(.01)
        r=N.snapshot(self.db,self.root)['runs'][0];self.assertEqual(r['status'],'completed');self.assertIn('fixture runner',r['log_tail']);self.assertTrue((self.root/'batches'/('workbench-'+k)).is_dir())
    def test_revisioned_views_and_rejection(self):
        v=dict(name='queue',title='Queue',condition='queue_waiting',actions=['native_list'],enabled=True)
        self.assertEqual(N.save_view(self.db,v)['revision'],1)
        self.assertEqual(N.save_view(self.db,dict(v,enabled=False))['revision'],2)
        self.assertFalse(N.snapshot(self.db,self.root)['views'][0]['enabled'])
        for bad in (dict(v,actions=['shell']),dict(v,condition='call(X)'),dict(v,name='../escape')):
            with self.assertRaises(ValueError):N.save_view(self.db,bad)
    def test_pattern_storage_is_content_addressed(self):
        p={'kind':'leaf','name':'relay','neurons':32,'input':'spike','output':'spike'}
        a=N.save_pattern(self.db,{'pattern':p});b=N.save_pattern(self.db,{'pattern':p})
        self.assertEqual(a,b)
        self.assertEqual(N.snapshot(self.db,self.root)['patterns'][0]['pattern'],p)
        self.assertEqual(len(N.snapshot(self.db,self.root)['patterns']),1)
    def test_source_plan_path_and_immutable_save(self):
        folder=self.root/'experiments'/'plans';folder.mkdir(parents=True);(folder/'demo.json').write_text('{"schema":"nsr.batch/1"}')
        self.assertEqual(N.load(self.root,'demo.json')['schema'],'nsr.batch/1')
        with self.assertRaises(ValueError):N.load(self.root,'../demo.json')
        with self.assertRaises(ValueError):N.enqueue(self.db,self.key,101)
        key=N.enqueue(self.db,self.key)['run_id'];N.change(self.db,key,'cancel');self.assertIsNone(N.claim(self.db))
