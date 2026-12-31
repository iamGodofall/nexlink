# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.credit_pipeline_model import build_credit_pipeline_model


class CreditPipelineModelTests(unittest.TestCase):
    def test_credit_conservation_holds_for_every_reachable_state(self):
        model = build_credit_pipeline_model(
            vc_count=2, capacity=2, packet_count=2, flits_per_packet=2
        )
        report = model.explore()
        self.assertTrue(report.invariant_holds)
        self.assertIsNone(report.invariant_counterexample)
        self.assertGreater(len(report.reachable_states), 10)
        self.assertEqual(report.deadlock_states, ())
        for state in report.reachable_states:
            for vc in range(model.vc_count):
                total = (
                    state.sender_credits[vc]
                    + len(state.forward_inflight[vc])
                    + len(state.receiver_buffers[vc])
                    + state.credits_inflight[vc]
                )
                self.assertEqual(total, model.capacity)

    def test_pipeline_stages_are_reachable(self):
        model = build_credit_pipeline_model(
            vc_count=2, capacity=2, packet_count=2, flits_per_packet=2
        )
        states = model.explore().reachable_states
        self.assertTrue(any(any(state.forward_inflight) for state in states))
        self.assertTrue(any(any(state.receiver_buffers) for state in states))
        self.assertTrue(any(any(state.credits_inflight) for state in states))

    def test_distinct_packets_can_progress_on_separate_vcs(self):
        model = build_credit_pipeline_model(
            vc_count=2, capacity=2, packet_count=2, flits_per_packet=2
        )
        self.assertTrue(any(
            sum(owner is not None for owner in state.owners) == 2
            for state in model.explore().reachable_states
        ))

    def test_negative_control_detects_release_at_tail_arrival(self):
        model = build_credit_pipeline_model(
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
        self.assertTrue(any(
            flit.kind == "TAIL"
            for queue in broken.receiver_buffers for flit in queue
        ))

    def test_rejects_invalid_bounds(self):
        for kwargs in (
            {"vc_count": 0},
            {"capacity": 0},
            {"packet_count": 0},
            {"flits_per_packet": 1},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    build_credit_pipeline_model(**kwargs)


if __name__ == "__main__":
    unittest.main()
