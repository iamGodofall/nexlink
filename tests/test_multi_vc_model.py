# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.multi_vc_model import build_multi_vc_model


class MultiVCModelTests(unittest.TestCase):
    def test_two_vcs_preserve_ownership_and_credit_bounds_exhaustively(self):
        model = build_multi_vc_model(
            vc_count=2, capacity=2, packet_count=2, flits_per_packet=2
        )
        report = model.explore()
        self.assertTrue(report.invariant_holds)
        self.assertIsNone(report.invariant_counterexample)
        self.assertGreater(len(report.reachable_states), 10)
        self.assertEqual(report.deadlock_states, ())
        self.assertTrue(
            all(
                all(0 <= credit <= 2 for credit in model.credits(state))
                for state in report.reachable_states
            )
        )

    def test_independent_packets_can_occupy_distinct_vcs(self):
        model = build_multi_vc_model(
            vc_count=2, capacity=2, packet_count=2, flits_per_packet=2
        )
        report = model.explore()
        self.assertTrue(
            any(
                sum(owner is not None for owner in state.owners) == 2
                for state in report.reachable_states
            )
        )

    def test_negative_control_detects_early_tail_release(self):
        model = build_multi_vc_model(
            vc_count=2,
            capacity=2,
            packet_count=2,
            flits_per_packet=2,
            release_tail_on_arrival=True,
        )
        report = model.explore()
        self.assertFalse(report.invariant_holds)
        self.assertIsNotNone(report.invariant_counterexample)
        broken = report.invariant_counterexample[-1]
        self.assertTrue(any(buffer for buffer in broken.buffers))
        self.assertTrue(any(flit.kind == "TAIL" for buffer in broken.buffers for flit in buffer))

    def test_single_vc_pool_reduces_to_exclusive_service(self):
        model = build_multi_vc_model(
            vc_count=1, capacity=1, packet_count=2, flits_per_packet=2
        )
        report = model.explore()
        self.assertTrue(report.invariant_holds)
        self.assertTrue(
            all(sum(owner is not None for owner in state.owners) <= 1
                for state in report.reachable_states)
        )

    def test_body_flits_and_credit_return_are_explored(self):
        model = build_multi_vc_model(
            vc_count=2, capacity=2, packet_count=2, flits_per_packet=3
        )
        report = model.explore()
        self.assertTrue(report.invariant_holds)
        self.assertTrue(
            any(flit.kind == "BODY"
                for state in report.reachable_states
                for buffer in state.buffers for flit in buffer)
        )
        self.assertTrue(
            any(credit == 2 for state in report.reachable_states
                for credit in model.credits(state))
        )

    def test_rejects_invalid_bounds(self):
        for kwargs in (
            {"vc_count": 0},
            {"capacity": 0},
            {"packet_count": 0},
            {"flits_per_packet": 1},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    build_multi_vc_model(**kwargs)


if __name__ == "__main__":
    unittest.main()
