# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.shared_buffer_model import build_shared_buffer_model


class SharedBufferModelTests(unittest.TestCase):
    def test_global_capacity_and_packet_ownership_hold_exhaustively(self):
        model = build_shared_buffer_model(
            vc_count=2, total_capacity=3, guarantees=(1, 1),
            packet_count=2, flits_per_packet=2,
        )
        report = model.explore()
        self.assertTrue(report.invariant_holds)
        self.assertIsNone(report.invariant_counterexample)
        self.assertEqual(report.deadlock_states, ())
        self.assertGreater(len(report.reachable_states), 10)
        self.assertTrue(all(sum(model.occupancy(s)) <= 3 for s in report.reachable_states))

    def test_one_vc_can_borrow_capacity_without_stealing_other_guarantee(self):
        model = build_shared_buffer_model(
            vc_count=2, total_capacity=3, guarantees=(1, 1),
            packet_count=2, flits_per_packet=2,
        )
        states = model.explore().reachable_states
        borrowed = [s for s in states if model.borrowed(s)[0] == 1 and not s.buffers[1]]
        self.assertTrue(borrowed)
        state = borrowed[0]
        self.assertTrue(model.can_admit(state, 1))
        self.assertEqual(model.protected_free(state), 1)
        self.assertEqual(model.total_capacity - sum(model.occupancy(state)), 1)

    def test_no_vc_can_borrow_another_vcs_unmet_minimum(self):
        model = build_shared_buffer_model(
            vc_count=2, total_capacity=3, guarantees=(1, 1),
            packet_count=2, flits_per_packet=2,
        )
        for state in model.explore().reachable_states:
            free = model.total_capacity - sum(model.occupancy(state))
            protected = model.protected_free(state)
            self.assertGreaterEqual(free, protected)
            for vc in range(model.vc_count):
                if model.can_admit(state, vc):
                    self.assertGreater(free, 0)
                    self.assertGreaterEqual(
                        free - 1,
                        sum(max(0, model.guarantees[other] - len(state.buffers[other]))
                            for other in range(model.vc_count) if other != vc),
                    )

    def test_invalid_guarantees_and_capacity_are_rejected(self):
        with self.assertRaises(ValueError):
            build_shared_buffer_model(total_capacity=1, guarantees=(1, 1))
        with self.assertRaises(ValueError):
            build_shared_buffer_model(guarantees=(1,))
        with self.assertRaises(ValueError):
            build_shared_buffer_model(guarantees=(-1, 1))
        with self.assertRaises(ValueError):
            build_shared_buffer_model(total_capacity=0)


if __name__ == "__main__":
    unittest.main()
