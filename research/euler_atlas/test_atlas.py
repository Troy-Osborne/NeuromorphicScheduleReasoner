import unittest
from atlas import models, basis, closure, derive, FULL, LAWS, experiment
from proofs import search, check

class AtlasTests(unittest.TestCase):
    def test_all_closures(self):
        counts,_=models(3)
        rules=basis(counts)
        self.assertEqual(sum(counts.values()),19683)
        for premise in range(FULL+1):
            self.assertEqual(derive(premise,rules),closure(premise,counts)[0])

    def test_holdout(self):
        result=experiment()
        self.assertEqual(result['models'],19699)
        self.assertEqual(result['basis_size'],30)
        self.assertEqual(len(result['holdout_refutations']),16)

    def test_proof(self):
        premises={'left_identity','right_distributive'}
        goal=(('z','z'),'z')
        proof=search(premises,goal)
        self.assertIsNotNone(proof)
        self.assertTrue(check(premises,goal,proof))
        self.assertFalse(check({'left_identity'},goal,proof))
        self.assertFalse(check(premises,goal,proof[:-1]))
        self.assertTrue(check({'associative'},LAWS['flexible'],
                              [('associative',False,())]))

if __name__=='__main__':
    unittest.main()
