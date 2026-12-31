# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.vc_model import build_single_vc_model


class SingleVCModelTests(unittest.TestCase):
    def test_correct_tail_release_rule_holds_exhaustively(self):
        model = build_single_vc_model(
            capacity=2, packet_count=2, flits_per_packet=2
        )
        report = model.explore()
        self.assertTrue(report.invariant_holds)
        self.assertIsNone(report.invariant_counterexample)
        self.assertGreater(len(report.reachable_states), 1)
        self.assertEqual(report.deadlock_states, ())

    def test_negative_control_catches_release_on_tail_arrival(self):
        model = build_single_vc_model(
            capacity=2,
            packet_count=2,
            flits_per_packet=2,
            release_tail_on_arrival=True,
        )
        report = model.explore()
        self.assertFalse(report.invariant_holds)
        self.assertIsNotNone(report.invariant_counterexample)
        self.assertGreaterEqual(len(report.invariant_counterexample), 2)
        broken_state = report.invariant_counterexample[-1]
        self.assertIsNone(broken_state.owner)
        self.assertTrue(broken_state.buffer)
        self.assertEqual(broken_state.buffer[-1].kind, "TAIL")

    def test_capacity_one_is_safe_for_two_packet_transactions(self):
        model = build_single_vc_model(
            capacity=1, packet_count=2, flits_per_packet=2
        )
        report = model.explore()
        self.assertTrue(report.invariant_holds)

    def test_longer_packet_includes_body_flits(self):
        model = build_single_vc_model(
            capacity=2, packet_count=2, flits_per_packet=4
        )
        report = model.explore()
        self.assertTrue(report.invariant_holds)
        self.assertTrue(
            any(
                flit.kind == "BODY"
                for state in report.reachable_states
                for flit in state.buffer
            )
        )

    def test_rejects_invalid_model_bounds(self):
        for kwargs in (
            {"capacity": 0},
            {"packet_count": 0},
            {"flits_per_packet": 1},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    build_single_vc_model(**kwargs)


if __name__ == "__main__":
    unittest.main()
