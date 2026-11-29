import unittest

import torch

from experiments.rapid_substrate_checks import make_substrate
from research.partitioned_substrate import PartitionedSubstrate, SpikeLink
from research.shadow_state import state_hash


class PartitionTest(unittest.TestCase):
    def setup_models(self):
        left, right = make_substrate(), make_substrate()
        for s in (left, right):
            for slot in range(6):
                s._init_con_node(slot, 45.)
            s._init_police_node(6)
            s.W.zero_()
            s.G.zero_()
        return left, right

    def test_disconnected_components_keep_independent_dynamics(self):
        left, right = self.setup_models()
        left.y[0] = 1.1
        right.y[:6].fill_(1.1)
        standalone = PartitionedSubstrate({"left": left}, {"left": 7})
        merged = PartitionedSubstrate({"left": left, "right": right}, {"left": 7, "right": 20})
        for _ in range(25):
            standalone.step({"left": torch.zeros(left.N)})
            merged.step({"left": torch.zeros(left.N), "right": torch.zeros(right.N)})
        standalone.develop({"left": .5})
        merged.develop({"left": .5, "right": .9})
        self.assertEqual(state_hash(standalone.compartments["left"]), state_hash(merged.compartments["left"]))
        self.assertTrue((merged.compartments["right"].I_history[:6] == -1.5).any())

    def test_declared_spike_link_is_delayed_and_opt_in(self):
        left, right = self.setup_models()
        left.y[0] = 1.2
        scope = PartitionedSubstrate({"left": left, "right": right}, {"left": 7, "right": 20},
                                     [SpikeLink("left", 0, "right", 0, 1.25)])
        zeros = {"left": torch.zeros(left.N), "right": torch.zeros(right.N)}
        self.assertTrue(scope.step(zeros)["left"][0])
        self.assertEqual(float(scope.compartments["right"].I_history[0, -1]), 0.)
        scope.step(zeros)
        self.assertEqual(float(scope.compartments["right"].I_history[0, -1]), 1.25)
        self.assertEqual(float(scope.compartments["right"].I_history[1, -1]), 0.)


    def test_substitution_preserves_declared_receiver_and_unlinked_observer(self):
        sender, receiver = self.setup_models()
        alternate, observer = self.setup_models()
        # The replacement has an additional private recurrent edge, with no
        # path from its destination back to the declared output.
        alternate.W[2, 1] = .75
        alternate.G[2, 1] = .5
        alternate.y[1] = 1.2
        link = SpikeLink("sender", 0, "receiver", 0, 1.25)
        seeds = {"sender": 11, "receiver": 21, "observer": 31}
        reference = PartitionedSubstrate({"sender": sender, "receiver": receiver, "observer": observer},
                                         seeds, [link])
        swapped = PartitionedSubstrate({"sender": alternate, "receiver": receiver, "observer": observer},
                                       seeds, [link])
        drives = {key: torch.zeros(sender.N) for key in seeds}
        pulses = []
        for sample in range(100):
            drives["sender"][0] = 1.25 if sample % 10 == 0 else 0.
            original_spikes = reference.step(drives)
            replacement_spikes = swapped.step(drives)
            pulses.append(bool(original_spikes["sender"][0]))
            self.assertEqual(pulses[-1], bool(replacement_spikes["sender"][0]))
            self.assertTrue(torch.equal(original_spikes["receiver"], replacement_spikes["receiver"]))
        self.assertTrue(any(pulses), "the substitution must exercise the link")
        self.assertNotEqual(state_hash(reference.compartments["sender"]),
                            state_hash(swapped.compartments["sender"]))
        for name in ("receiver", "observer"):
            self.assertEqual(state_hash(reference.compartments[name]), state_hash(swapped.compartments[name]))


if __name__ == "__main__":
    unittest.main()
