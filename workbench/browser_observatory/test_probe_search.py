import json
from itertools import combinations
from pathlib import Path
import tempfile
import unittest

import probe_search as research


class ProbeTests(unittest.TestCase):
    def test_minimum_against_brute_force(self):
        for changes in [[], [0], [3, 6, 5], [9, 10, 12], [15, 6, 10, 3, 8]]:
            expected = next(rows for n in range(5) for rows in combinations(range(4), n)
                            if all(any(m & (1 << r) for r in rows) for m in changes if m))
            self.assertEqual(research.minimum(changes), expected)

    def test_or_xor_controls(self):
        independent = research.experiment(14, 6, False)
        self.assertEqual(independent['masked'], 112)
        self.assertEqual(independent['minimum_probes'], ['1100', '1101', '1110', '1111'])
        for row, witness in independent['drop_one_witnesses'].items():
            self.assertEqual(witness['all_changed_rows'], [row])
        shared = research.experiment(14, 6, True)
        self.assertEqual(shared['masked'], 144)
        self.assertEqual(shared['minimum_probes'], ['1100', '1110'])

    def test_partial_and_corrupt_exports(self):
        data = {'campaign':'nsr-or-xor-gate-pairs-v1', 'scope':'exact Boolean reference',
                'rowOrder':'abnz binary ascending, row zero at least significant bit'}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'export.json'
            record = {'id':0, 'tables':[0, 0]}
            data['results'] = [record]
            path.write_text(json.dumps(data))
            self.assertEqual(research.verify(path)['missing_records'], 255)
            for invalid in [[record, record], [{'id':False, 'tables':[0, 0]}],
                            [{'id':0, 'tables':[0, 1]}]]:
                data['results'] = invalid
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    research.verify(path)


if __name__ == '__main__':
    unittest.main()
