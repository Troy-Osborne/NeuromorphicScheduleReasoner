import copy
import unittest
import discovery_registry as D


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.pins = {p: 'a'*64 for p in D.PRODUCER_SOURCES}
        self.artifact = dict(source_sha256=self.pins.copy(), protocol='held_carrier_v0',
                             config={}, seeds=[0,1], amplitudes=[.4,.85],
                             settle_ticks=400, measure_ticks=400, threshold=.02,
                             python='test', torch='test', platform='test')
        self.rows = [dict(a=i//2, b=i%2, y=v) for i,v in enumerate([0,1,1,1])]

    def report(self, rows, digest='b'*64):
        obs = dict(id='c06', stable_rows=rows, intervention_changes={})
        return D.project(self.artifact, [obs], digest, self.pins)

    def test_complete_observation_is_scoped(self):
        r = self.report(self.rows)
        self.assertEqual(r['registry'][0]['table'], [0,1,1,1])
        self.assertEqual(r['observations'][0]['status'], 'provisional_observation')
        self.assertEqual(r['physical_status'], 'unknown')
        self.assertEqual(r['context']['amplitudes'], [.4,.85])
        self.assertNotEqual(r['registry'][0]['key'], self.report(self.rows,'c'*64)['registry'][0]['key'])

    def test_unresolved_observation_is_not_a_specialist(self):
        r = self.report(self.rows[:3])
        self.assertEqual(r['registry'], [])
        self.assertEqual(r['observations'][0]['consistent_tables'], [[0,1,1,0],[0,1,1,1]])

    def test_pins_and_windows_paths(self):
        self.artifact['source_sha256'] = {k.replace('/','\\'):v for k,v in self.pins.items()}
        self.assertEqual(D.check_sources(self.artifact,self.pins),self.pins)
        self.artifact['source_sha256']['symplectic_rf.py'] = 'f'*64
        with self.assertRaises(ValueError): D.check_sources(self.artifact,self.pins)

    def test_missing_and_duplicated_sources(self):
        a = copy.deepcopy(self.artifact)
        del a['source_sha256']['functional_discovery.pl']
        with self.assertRaises(ValueError): D.check_sources(a,self.pins)
        a = copy.deepcopy(self.artifact)
        a['source_sha256']['experiments\\functional_discovery_v0.py'] = 'a'*64
        with self.assertRaises(ValueError): D.check_sources(a,self.pins)

    def test_version_three_requires_shadow_source_pin(self):
        self.artifact['artifact_version'] = 3
        with self.assertRaises(ValueError):
            D.check_sources(self.artifact, self.pins)
        self.pins['research/shadow_state.py'] = 'b' * 64
        self.artifact['source_sha256']['research/shadow_state.py'] = 'b' * 64
        self.assertEqual(D.check_sources(self.artifact, self.pins), self.pins)

    def test_strict_json(self):
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}'):
            with self.assertRaises(ValueError): D.decode(raw)


if __name__ == '__main__':
    unittest.main()
