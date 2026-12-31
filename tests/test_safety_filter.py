# SPDX-License-Identifier: Apache-2.0
import unittest
from fractions import Fraction

from nexlink_sim.safety_filter import filter_action_distribution


class SafetyFilterTests(unittest.TestCase):
    def test_removes_forbidden_mass_and_renormalizes_exactly(self):
        result = filter_action_distribution(
            ("north", "south", "east"),
            {"north": Fraction(1, 2), "south": Fraction(1, 3),
             "east": Fraction(1, 6)},
            ("north", "east"),
            fallback_action="east",
        )
        self.assertEqual(result, {
            "north": Fraction(3, 4),
            "south": Fraction(0),
            "east": Fraction(1, 4),
        })

    def test_all_proposed_mass_forbidden_uses_safe_fallback(self):
        result = filter_action_distribution(
            ("safe", "unsafe"),
            {"safe": Fraction(0), "unsafe": Fraction(1)},
            ("safe",),
            fallback_action="safe",
        )
        self.assertEqual(result, {
            "safe": Fraction(1), "unsafe": Fraction(0)
        })

    def test_preserves_distribution_when_all_actions_allowed(self):
        proposed = {"a": Fraction(2, 3), "b": Fraction(1, 3)}
        self.assertEqual(
            filter_action_distribution(
                ("a", "b"), proposed, ("a", "b"), fallback_action="a"
            ),
            proposed,
        )

    def test_rejects_fallback_outside_safe_set(self):
        with self.assertRaises(ValueError):
            filter_action_distribution(
                ("safe", "unsafe"), {"safe": 1, "unsafe": 0},
                ("safe",), fallback_action="unsafe",
            )

    def test_rejects_incomplete_or_non_normalized_proposal(self):
        with self.assertRaises(ValueError):
            filter_action_distribution(
                ("a", "b"), {"a": 1}, ("a",), fallback_action="a"
            )
        with self.assertRaises(ValueError):
            filter_action_distribution(
                ("a", "b"), {"a": Fraction(1, 2), "b": Fraction(1, 4)},
                ("a",), fallback_action="a"
            )

    def test_rejects_negative_probability(self):
        with self.assertRaises(ValueError):
            filter_action_distribution(
                ("a", "b"), {"a": -1, "b": 2},
                ("a",), fallback_action="a"
            )


if __name__ == "__main__":
    unittest.main()
