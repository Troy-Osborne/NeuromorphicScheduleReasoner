import unittest
from research import octo_navigation as N
class NavigationTest(unittest.TestCase):
    def sample(self):
        return dict(schema=N.SCHEMA,step=0,local_delta=[0,0,0,0,0,0,0,4],
                    distance=4,turn_alignment=[0,0,0,0,0,0,1],speed=0,done=False,success=False)
    def test_sensor_and_policy(self):
        o=N.validate(self.sample(),0)
        self.assertEqual(N.teacher(o),"turn-7+")
        self.assertEqual(len(N.encode(o)),13)
        o["local_delta"]=[0]*7
        with self.assertRaises(ValueError):N.validate(o,0)
    def test_existing_decoder_and_abstention(self):
        dec=N.decoder("a"*40)
        counts=[0]*len(N.ACTIONS);counts[-1]=16
        self.assertEqual(dec(counts,0),(N.ACTIONS[-1],False))
        self.assertEqual(dec([0]*len(N.ACTIONS),1),("brake",True))
    def test_training_repeatability(self):
        x=N.encode(self.sample());rows=[(x,"turn-7+")]*8
        a=N.train(rows);self.assertEqual(a,N.train(rows))
        self.assertEqual(len(N.network_counts(a,x)),17)
        self.assertFalse(set(N.DEV)&set(N.EVAL))
if __name__=="__main__":unittest.main()
