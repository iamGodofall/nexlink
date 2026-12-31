# SPDX-License-Identifier: Apache-2.0
import unittest
from fractions import Fraction

from nexlink_sim.positive_geometry import (
    ExactPolytope,
    diamond_path_polytope,
    shared_bottleneck_polytope,
)


class ExactPositiveGeometryTests(unittest.TestCase):
    def test_diamond_is_exact_one_simplex(self):
        polytope = diamond_path_polytope()
        vertices = polytope.vertices()
        self.assertEqual(len(vertices), 2)
        points = {
            tuple(item["coordinates"][name]
                  for name in ("path_a", "path_b"))
            for item in vertices
        }
        self.assertEqual(
            points,
            {(Fraction(0), Fraction(1)), (Fraction(1), Fraction(0))},
        )
        self.assertTrue(all(polytope.contains(point) for point in points))

    def test_shared_bottleneck_is_exact_triangle(self):
        polytope = shared_bottleneck_polytope()
        vertices = polytope.vertices()
        self.assertEqual(len(vertices), 3)
        points = {
            tuple(item["coordinates"][name]
                  for name in ("a_shared", "b_shared"))
            for item in vertices
        }
        self.assertEqual(
            points,
            {
                (Fraction(0), Fraction(0)),
                (Fraction(1), Fraction(0)),
                (Fraction(0), Fraction(1)),
            },
        )

    def test_shared_bottleneck_marks_capacity_boundary(self):
        vertices = shared_bottleneck_polytope().vertices()
        capacity_vertices = [
            item for item in vertices
            if "shared_link_capacity" in item["active_facets"]
        ]
        self.assertEqual(len(capacity_vertices), 2)

    def test_fractional_vertices_are_not_rounded(self):
        polytope = ExactPolytope(
            ("x", "y"),
            equalities=(),
            inequalities=[
                ("x_nonnegative", (-1, 0), 0),
                ("y_nonnegative", (0, -1), 0),
                ("sum_bound", (1, 1), 1),
                ("x_bound", (1, 0), Fraction(1, 3)),
            ],
        )
        points = {
            (item["coordinates"]["x"], item["coordinates"]["y"])
            for item in polytope.vertices()
        }
        self.assertIn((Fraction(1, 3), Fraction(2, 3)), points)

    def test_rejects_malformed_constraint_width(self):
        with self.assertRaises(ValueError):
            ExactPolytope(("x", "y"), (), [("bad", (1,), 1)])

    def test_rejects_duplicate_inequality_names(self):
        with self.assertRaises(ValueError):
            ExactPolytope(
                ("x",), (),
                [("same", (1,), 1), ("same", (-1,), 0)],
            )


if __name__ == "__main__":
    unittest.main()
