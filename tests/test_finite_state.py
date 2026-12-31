# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.finite_state import FiniteTransitionSystem


class FiniteTransitionSystemTests(unittest.TestCase):
    def test_proves_invariant_over_all_reachable_states(self):
        system = FiniteTransitionSystem(
            {
                "idle": ("request",),
                "request": ("grant", "idle"),
                "grant": ("idle",),
                "unreachable_fault": ("unreachable_fault",),
            },
            ("idle",),
        )
        report = system.explore(lambda state: state != "unreachable_fault")
        self.assertTrue(report.invariant_holds)
        self.assertEqual(
            report.reachable_states, frozenset(("idle", "request", "grant"))
        )
        self.assertIsNone(report.invariant_counterexample)
        self.assertEqual(report.deadlock_states, ())

    def test_returns_shortest_invariant_counterexample(self):
        system = FiniteTransitionSystem(
            {
                "start": ("left", "right"),
                "left": ("bad",),
                "right": ("middle",),
                "middle": ("bad",),
                "bad": (),
            },
            ("start",),
        )
        report = system.explore(lambda state: state != "bad")
        self.assertFalse(report.invariant_holds)
        self.assertEqual(report.invariant_counterexample, ("start", "left", "bad"))

    def test_reports_reachable_nonterminal_deadlock(self):
        system = FiniteTransitionSystem(
            {"start": ("stuck",), "stuck": (), "done": ()},
            ("start", "done"),
        )
        report = system.explore(lambda _state: True, is_terminal=lambda s: s == "done")
        self.assertEqual(report.deadlock_states, ("stuck",))

    def test_terminal_state_is_not_reported_as_deadlock(self):
        system = FiniteTransitionSystem({"done": ()}, ("done",))
        report = system.explore(lambda _state: True, is_terminal=lambda _s: True)
        self.assertEqual(report.deadlock_states, ())

    def test_multiple_initial_states_are_explored(self):
        system = FiniteTransitionSystem(
            {"a": (), "b": ()}, ("a", "b")
        )
        report = system.explore(lambda state: state == "a")
        self.assertFalse(report.invariant_holds)
        self.assertEqual(report.invariant_counterexample, ("b",))

    def test_rejects_unknown_successor(self):
        with self.assertRaises(ValueError):
            FiniteTransitionSystem({"a": ("missing",)}, ("a",))

    def test_rejects_unknown_initial_state(self):
        with self.assertRaises(ValueError):
            FiniteTransitionSystem({"a": ()}, ("missing",))

    def test_rejects_empty_initial_states(self):
        with self.assertRaises(ValueError):
            FiniteTransitionSystem({"a": ()}, ())


if __name__ == "__main__":
    unittest.main()
