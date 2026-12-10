import copy
import shutil
import unittest
from research import audio_composite as A


class AudioCompositeTests(unittest.TestCase):
    def test_validation(self):
        p=dict(schema="nsr.audio_or_plan/1",width=2,root=2,depth=1,
               nodes=[dict(id=2,left=0,right=1)])
        A.validate_plan(p)
        self.assertEqual(A.evaluate(p,[0,1]),1)
        bad=copy.deepcopy(p);bad["nodes"][0]["right"]=0
        with self.assertRaises(ValueError): A.validate_plan(bad)

    @unittest.skipUnless(shutil.which("swipl"),"SWI-Prolog not installed")
    def test_prolog_scale(self):
        for width in (2,16,1024):
            result=A.symbolic(width)
            self.assertEqual(result["gates"],width-1)

    def test_audio(self):
        import numpy as np
        x,rate,_=A.load_audio(None,2.5)
        bands=A.features(x,rate,8)
        self.assertEqual(len(bands),5)
        self.assertEqual([int(any(v>=A.THRESHOLD for v in b)) for b in bands],[0,1,1,1,0])
        self.assertTrue(any(v>=A.THRESHOLD for v in bands[1][:4]))
        self.assertTrue(any(v>=A.THRESHOLD for v in bands[2][4:]))
        self.assertTrue(np.isfinite(bands).all())


if __name__=="__main__": unittest.main()
