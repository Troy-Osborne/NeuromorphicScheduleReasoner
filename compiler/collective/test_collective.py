import copy,json,shutil,subprocess,unittest
from compiler.collective import verifier as V

# Hand-authored expected proposal, NOT an actual Prolog response.
def expected_proposal():
    f=V.fixture();s=f['session']
    return dict(schema='nsr.collective_plan/1',request_id=f['request']['request_id'],
                organism=s['organism'],manifest_sha256=s['manifest_sha256'],collective=f['collective'],
                scope=f['scope'],execution_status='blocked',worlds=[
                    dict(world='permitted',status='candidate_schedule',events=[
                        dict(tick=t,action=a,member=m) for t,a,m in [(1,'recruit','spare'),(2,'ready','spare'),(3,'switch','spare'),(4,'release','old')]]),
                    dict(world='committed',status='resource_conflict',port='spare',owner='other-collective',reason='exclusive_port_already_committed'),
                    dict(world='unknown',status='authority_obligation',reason='recruit_permission_unknown'),
                    dict(world='denied',status='authority_denied',reason='recruit_permission_denied')])

class CollectiveTests(unittest.TestCase):
    def test_reference_trace(self):
        v=V.verify(V.seal(expected_proposal()));r=v['worlds'][0];t=r['trace']
        self.assertEqual(r['checked_rows'],20)
        self.assertEqual([x['output_owner'] for x in t],['old','old','old','spare','spare'])
        self.assertEqual(t[-1]['members'],['anchor','spare'])
        self.assertEqual(t[1]['members'],['anchor','old','spare'])
        self.assertNotIn('spare',t[1]['ready'])
        self.assertEqual(v['physical_status'],'unknown');self.assertEqual(v['review_status'],'unreviewed')

    def test_release_before_switch_and_switch_before_ready(self):
        for a,b in [(1,2),(2,3)]:
            p=expected_proposal();e=p['worlds'][0]['events']
            e[a]['action'],e[b]['action']=e[b]['action'],e[a]['action']
            e[a]['member'],e[b]['member']=e[b]['member'],e[a]['member']
            with self.subTest(a=a,b=b),self.assertRaises(ValueError):V.verify(V.seal(p))

    def test_wrong_output_or_capacity(self):
        f=V.fixture();events=expected_proposal()['worlds'][0]['events']
        for mutate in [lambda x:x['components']['spare'].update(table=[0,0,0,0]),
                       lambda x:x.update(compute_capacity=2),
                       lambda x:x['components']['anchor'].update(output_capacity=1),
                       lambda x:x.update(old_available_until=3),
                       lambda x:x.update(construction_ticks=2),
                       lambda x:x['components']['spare'].update(input_type='wrong')]:
            g=copy.deepcopy(f);mutate(g)
            with self.assertRaises(ValueError):V.replay(g,g['worlds'][0],events)

    def test_conflict_and_unknown_cannot_be_schedule(self):
        for i in (1,2,3):
            p=expected_proposal();p['worlds'][i]=dict(p['worlds'][0],world=p['worlds'][i]['world'])
            with self.assertRaises(ValueError):V.verify(V.seal(p))
        p=expected_proposal();p['worlds'][1]['owner']='wrong'
        with self.assertRaises(ValueError):V.verify(V.seal(p))

    def test_digest_and_binding(self):
        e=V.seal(expected_proposal());e['sources']['compiler/collective/fixture.json']='x'
        with self.assertRaises(ValueError):V.verify(e)
        p=expected_proposal();p['organism']='other'
        with self.assertRaises(ValueError):V.verify(V.seal(p))

    @unittest.skipUnless(shutil.which('swipl'),'SWI-Prolog unavailable')
    def test_actual_prolog_reply(self):
        r=subprocess.run(['swipl','-q','-s',str(V.HERE/'planner.pl'),'--',str(V.HERE/'fixture.json'),str(V.HERE/'model.json')],capture_output=True,text=True,timeout=15,check=True)
        actual=json.loads(r.stdout)
        self.assertEqual(actual,expected_proposal());V.verify(V.seal(actual))

if __name__=='__main__':unittest.main()
