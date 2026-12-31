# SPDX-License-Identifier: Apache-2.0
import unittest
from fractions import Fraction

from nexlink_sim.markov_kernel import FiniteMarkovKernel


class FiniteMarkovKernelTests(unittest.TestCase):
    def test_exact_fractional_kernel_and_step(self):
        kernel = FiniteMarkovKernel(
            ("idle", "busy"),
            {
                "idle": {"idle": Fraction(3, 4), "busy": Fraction(1, 4)},
                "busy": {"idle": Fraction(1, 2), "busy": Fraction(1, 2)},
            },
        )
        self.assertEqual(
            kernel.step_distribution(
                {"idle": Fraction(1), "busy": Fraction(0)}
            ),
            {"idle": Fraction(3, 4), "busy": Fraction(1, 4)},
        )

    def test_two_state_markov_polytope_has_four_deterministic_vertices(self):
        vertices = list(FiniteMarkovKernel.deterministic_vertices(("a", "b")))
        self.assertEqual(len(vertices), 4)
        self.assertEqual(len({kernel.matrix for kernel in vertices}), 4)

    def test_n_state_vertex_count_is_n_to_n(self):
        for n in (1, 2, 3):
            states = tuple(range(n))
            self.assertEqual(
                len(list(FiniteMarkovKernel.deterministic_vertices(states))),
                n ** n,
            )


    def test_constrained_policy_polytope_dimension_and_vertices(self):
        allowed = {
            "idle": ("idle", "busy"),
            "busy": ("busy",),
            "blocked": ("idle", "blocked", "busy"),
        }
        vertices = list(FiniteMarkovKernel.deterministic_vertices(
            ("idle", "busy", "blocked"),
            allowed_transitions=allowed,
        ))
        self.assertEqual(len(vertices), 2 * 1 * 3)
        self.assertTrue(all(
            kernel.deterministic_vertex_count == 6
            and kernel.policy_dimension == 3
            for kernel in vertices
        ))
        for kernel in vertices:
            for state, targets in allowed.items():
                for target in kernel.states:
                    if target not in targets:
                        self.assertEqual(kernel.rows[state][target], 0)

    def test_rejects_probability_on_forbidden_transition(self):
        with self.assertRaises(ValueError):
            FiniteMarkovKernel(
                ("safe", "unsafe"),
                {
                    "safe": {"safe": Fraction(1, 2), "unsafe": Fraction(1, 2)},
                    "unsafe": {"safe": 0, "unsafe": 1},
                },
                allowed_transitions={
                    "safe": ("safe",),
                    "unsafe": ("unsafe",),
                },
            )

    def test_rejects_unknown_allowed_target(self):
        with self.assertRaises(ValueError):
            list(FiniteMarkovKernel.deterministic_vertices(
                ("a", "b"),
                allowed_transitions={"a": ("a", "missing"), "b": ("b",)},
            ))

    def test_rejects_empty_allowed_target_set(self):
        with self.assertRaises(ValueError):
            list(FiniteMarkovKernel.deterministic_vertices(
                ("a", "b"),
                allowed_transitions={"a": (), "b": ("b",)},
            ))

    def test_rejects_non_stochastic_rows(self):
        with self.assertRaises(ValueError):
            FiniteMarkovKernel(("a", "b"), {
                "a": {"a": Fraction(1, 2), "b": Fraction(1, 3)},
                "b": {"a": Fraction(0), "b": Fraction(1)},
            })

    def test_rejects_negative_probability(self):
        with self.assertRaises(ValueError):
            FiniteMarkovKernel(("a",), {"a": {"a": -1}})

    def test_rejects_incomplete_distribution(self):
        kernel = FiniteMarkovKernel(("a", "b"), {
            "a": {"a": 1, "b": 0},
            "b": {"a": 0, "b": 1},
        })
        with self.assertRaises(ValueError):
            kernel.step_distribution({"a": 1})


if __name__ == "__main__":
    unittest.main()
