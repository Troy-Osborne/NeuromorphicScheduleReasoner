import sqlite3
import unittest
from workbench import studio_layout as S


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:',isolation_level=None);self.addCleanup(self.db.close);S.initialize(self.db)
        self.layout=dict(name='lab',title='Lab',widgets=['worker','packs'],enabled=True,author='human',expected_revision=0)
    def test_joint_revisions_and_conflict(self):
        self.assertEqual(S.save(self.db,self.layout)['revision'],1)
        self.assertEqual(S.save(self.db,dict(self.layout,expected_revision=1,author='system',widgets=['packs','worker']))['revision'],2)
        with self.assertRaises(ValueError): S.save(self.db,dict(self.layout,expected_revision=1,author='joint'))
        self.assertEqual(S.save(self.db,dict(self.layout,expected_revision=2,author='joint'))['revision'],3)
        self.assertEqual([x['author'] for x in S.history(self.db,'lab')],['human','system','joint'])
        self.assertEqual(S.snapshot(self.db)[0]['widgets'],['worker','packs'])
    def test_invalid_layout(self):
        for patch in (dict(widgets=['shell']),dict(widgets=['worker','worker']),dict(name='../escape'),dict(author='unknown'),dict(enabled='yes')):
            with self.assertRaises(ValueError): S.save(self.db,dict(self.layout,**patch))
        self.assertEqual(S.snapshot(self.db),[])

if __name__=='__main__': unittest.main()
