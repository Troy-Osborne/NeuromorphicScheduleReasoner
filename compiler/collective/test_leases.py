import copy, json, shutil, subprocess, unittest
from compiler.collective import lease_verify as V

# Independent expected plan; not a Prolog response.
def expected():
    return {'schema':'nsr.collective_lease_plan/1','worlds':[
        {'world':'early','status':'candidate','ticks':[1,2,3,4,5,6]},
        {'world':'late','status':'candidate','ticks':[2,3,4,5,6,7]},
        {'world':'busy','status':'no_schedule_in_catalogue'},
        {'world':'unknown','status':'authority_obligation'},
        {'world':'denied','status':'authority_denied'}]}

class Leases(unittest.TestCase):
    def test_two_collectives(self):
        report=V.verify(V.fixture(),expected()); early=report['worlds'][0]
        self.assertEqual(early['checked_rows'],72)
        self.assertIn(['old','A',0,3],early['leases'])
        self.assertIn(['old','B',4,9],early['leases'])
        self.assertEqual(early['trace'][3]['owners'],{'base':'B','spare':'A'})
        self.assertEqual(report['worlds'][2]['enumerated_candidates'],28)
        self.assertEqual(report['execution_status'],'blocked')
    def test_wrong_schedule(self):
        f=V.fixture()
        for ticks in ([1,2,3,3,5,6],[1,2,3,4,4,6],[0,2,3,4,5,6],[2,3,6,7,8,9]):
            with self.assertRaises(ValueError): V.replay(f,f['worlds'][0],list(ticks))
        for key,value in [('latency',2),('capacity',2)]:
            g=copy.deepcopy(f);g[key]=value
            with self.assertRaises(ValueError): V.verify(g,expected())
    def test_overlapping_claims(self):
        with self.assertRaises(ValueError): V.validate_leases([['old','A',0,4],['old','B',3,9]])
        V.validate_leases([['old','A',0,4],['old','B',4,9]])
    def test_bad_table(self):
        f=V.fixture();f['components']['spare']=[0,0,0,0]
        with self.assertRaises(ValueError): V.verify(f,expected())
    def test_false_no_schedule(self):
        f=V.fixture();f['worlds'][2]['spare_from']=1
        with self.assertRaises(ValueError): V.verify(f,expected())
    def test_unknown_is_not_permission(self):
        f=V.fixture()
        with self.assertRaises(ValueError): V.replay(f,f['worlds'][3],[1,2,3,4,5,6])
    @unittest.skipUnless(shutil.which('swipl'),'SWI-Prolog unavailable')
    def test_actual_prolog(self):
        p=json.loads(subprocess.run(['swipl','-q','-s',str(V.HERE/'lease_planner.pl'),'--',str(V.HERE/'lease_fixture.json')],capture_output=True,text=True,check=True,timeout=15).stdout)
        self.assertEqual(p,expected()); V.verify(V.fixture(),p)

if __name__=='__main__': unittest.main()
