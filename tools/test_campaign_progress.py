import json
import os
import tempfile
import unittest
from pathlib import Path
from campaign_progress import snapshot


def write(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj), encoding='utf-8')


class ProgressTests(unittest.TestCase):
    def test_batch_partial_and_failed(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)
            write(f/'manifest.json', dict(schema='nsr.batch/1', jobs=[dict(id=i) for i in 'abcd']))
            for i, elapsed in [('a', 100), ('b', 200)]:
                write(f/i/'attempt-0001'/'receipt.json', dict(job_id=i, status='complete', elapsed_seconds=elapsed))
            write(f/'c'/'attempt-0001'/'receipt.json', dict(job_id='c', status='failed'))
            p = f/'d'/'attempt-0001'/'receipt.json'
            p.parent.mkdir(parents=True)
            p.write_text('{', encoding='utf-8')
            s = snapshot(f)
            self.assertEqual((s['reported_complete'], s['estimated_remaining_seconds']), (2, 300))
            self.assertEqual(len(s['warnings']), 1)

    def test_or4_original_timestamps(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)
            write(f/'manifest.json', dict(schema='nsr.or4_campaign/1', jobs=[dict(id=i) for i in 'abc']))
            for i in 'ab':
                p = f/'attempts'/i/'first'/'intent.json'
                q = f/(i+'.json')
                write(p, {}); write(q, {})
                os.utime(p, (1000, 1000)); os.utime(q, (1100, 1100))
            self.assertEqual(snapshot(f)['estimated_remaining_seconds'], 100)
            write(f/'attempts'/'b'/'second'/'intent.json', {})
            self.assertIsNone(snapshot(f)['estimated_remaining_seconds'])
            write(f/'c.json', {})
            self.assertEqual(snapshot(f)['estimated_remaining_seconds'], 0)

    def test_reject_path(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)
            write(f/'manifest.json', dict(schema='nsr.batch/1', jobs=[dict(id='../x')]))
            with self.assertRaises(ValueError):
                snapshot(f)


if __name__ == '__main__':
    unittest.main()
