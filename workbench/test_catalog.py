import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from workbench import catalog


class CatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = sqlite3.connect(self.root/'test.sqlite',isolation_level=None)
        self.addCleanup(self.db.close)
        catalog.initialize(self.db)
        self.path = self.root/'experiments/results/old.jsonl'
        self.path.parent.mkdir(parents=True)
        self.path.write_text('{"result":1}\n')

    def test_idempotence_revision_removal_and_review(self):
        catalog.scan(self.db,self.root)
        first = catalog.snapshot(self.db)['artifacts'][0]
        self.assertEqual(first['validity'],'unknown')
        catalog.annotate(self.db,first['id'],'diagnostic','invalidated','Wrong timebase; issue #8')
        catalog.scan(self.db,self.root)
        self.assertEqual(len(catalog.snapshot(self.db)['artifacts']),1)
        self.path.write_text('{"result":2}\n')
        catalog.scan(self.db,self.root)
        new,old = catalog.snapshot(self.db)['artifacts']
        self.assertTrue(new['current'])
        self.assertEqual(new['grade'],'unassessed')
        self.assertFalse(old['current'])
        self.assertEqual(old['validity'],'invalidated')
        self.path.unlink()
        catalog.scan(self.db,self.root)
        self.assertFalse(any(a['current'] for a in catalog.snapshot(self.db)['artifacts']))

    def test_native_receipt_not_automatically_validated(self):
        path = self.root/'batches/test/job/attempt-0001/receipt.json'
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({'status':'complete','verification':{'trials':4}}))
        catalog.scan(self.db,self.root)
        receipt = next(a for a in catalog.snapshot(self.db)['artifacts'] if a['kind']=='batch_receipt')
        self.assertEqual(receipt['metadata']['status'],'complete')
        self.assertEqual(receipt['validity'],'unknown')
        with self.assertRaises(ValueError):
            catalog.annotate(self.db,999,'raw','scoped','nonexistent')

    def test_preview_reads_the_indexed_version(self):
        path = self.path.with_name('summary.json')
        path.write_text('{"count":7}', encoding='utf-8')
        catalog.scan(self.db, self.root)
        first = next(a for a in catalog.snapshot(self.db)['artifacts'] if a['previewable'])
        observed = catalog.inspect_version(self.db, self.root, first['id'])
        self.assertEqual(observed['content'], {'count': 7})
        self.assertEqual(observed['sha256'], first['sha256'])
        path.write_text('{"count":8}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'changed'):
            catalog.inspect_version(self.db, self.root, first['id'])
        catalog.scan(self.db, self.root)
        with self.assertRaisesRegex(ValueError, 'historical'):
            catalog.inspect_version(self.db, self.root, first['id'])

    def test_symlink_excluded(self):
        link = self.path.with_name('alias.jsonl')
        try:
            link.symlink_to(self.path)
        except OSError:
            self.skipTest('symlinks unavailable')
        catalog.scan(self.db,self.root)
        self.assertEqual(len(catalog.snapshot(self.db)['artifacts']),1)
