# SPDX-License-Identifier: Apache-2.0
"""Exact-rational vertex enumeration for small network-flow polytopes.

This is a deliberately small research tool, not a general-purpose polyhedral
library. It enumerates vertices by activating enough inequalities to complete
the equality-constraint rank, solves each candidate system over Fraction, and
checks every original constraint exactly.
"""
from __future__ import annotations

from fractions import Fraction
from itertools import combinations
from typing import Iterable, Sequence

Rational = Fraction
Vector = tuple[Fraction, ...]
Matrix = tuple[Vector, ...]


def _fraction(value: int | Fraction) -> Fraction:
    return value if isinstance(value, Fraction) else Fraction(value)


def _rank(matrix: Sequence[Sequence[Fraction]]) -> int:
    if not matrix:
        return 0
    rows = [list(row) for row in matrix]
    row_count, columns = len(rows), len(rows[0])
    pivot_row = 0
    for column in range(columns):
        pivot = next((r for r in range(pivot_row, row_count)
                      if rows[r][column] != 0), None)
        if pivot is None:
            continue
        rows[pivot_row], rows[pivot] = rows[pivot], rows[pivot_row]
        scale = rows[pivot_row][column]
        rows[pivot_row] = [v / scale for v in rows[pivot_row]]
        for r in range(row_count):
            if r == pivot_row:
                continue
            factor = rows[r][column]
            if factor:
                rows[r] = [a - factor * b
                           for a, b in zip(rows[r], rows[pivot_row])]
        pivot_row += 1
        if pivot_row == row_count:
            break
    return pivot_row


def _solve_square(matrix: Sequence[Sequence[Fraction]],
                  rhs: Sequence[Fraction]) -> Vector | None:
    size = len(matrix)
    if size == 0 or any(len(row) != size for row in matrix):
        return None
    augmented = [list(row) + [rhs[i]] for i, row in enumerate(matrix)]
    for column in range(size):
        pivot = next((r for r in range(column, size)
                      if augmented[r][column] != 0), None)
        if pivot is None:
            return None
        augmented[column], augmented[pivot] = augmented[pivot], augmented[column]
        scale = augmented[column][column]
        augmented[column] = [v / scale for v in augmented[column]]
        for r in range(size):
            if r == column:
                continue
            factor = augmented[r][column]
            if factor:
                augmented[r] = [
                    a - factor * b
                    for a, b in zip(augmented[r], augmented[column])
                ]
    return tuple(augmented[i][-1] for i in range(size))


class ExactPolytope:
    """Bounded polytope {x | E x = e, G x <= h}, with exact coefficients."""

    def __init__(
        self,
        variable_names: Sequence[str],
        equalities: Iterable[tuple[Sequence[int | Fraction], int | Fraction]],
        inequalities: Iterable[tuple[str, Sequence[int | Fraction], int | Fraction]],
    ) -> None:
        self.names = tuple(variable_names)
        self.dimension = len(self.names)
        if not self.names or len(set(self.names)) != self.dimension:
            raise ValueError("variable names must be nonempty and unique")
        self.equalities = tuple(
            (tuple(map(_fraction, row)), _fraction(rhs))
            for row, rhs in equalities
        )
        self.inequalities = tuple(
            (name, tuple(map(_fraction, row)), _fraction(rhs))
            for name, row, rhs in inequalities
        )
        if any(len(row) != self.dimension for row, _ in self.equalities):
            raise ValueError("equality row width does not match variables")
        if any(len(row) != self.dimension
               for _, row, _ in self.inequalities):
            raise ValueError("inequality row width does not match variables")
        if len({name for name, _, _ in self.inequalities}) != len(self.inequalities):
            raise ValueError("inequality names must be unique")

    def contains(self, point: Sequence[int | Fraction]) -> bool:
        x = tuple(map(_fraction, point))
        if len(x) != self.dimension:
            return False
        return (
            all(sum(a * b for a, b in zip(row, x)) == rhs
                for row, rhs in self.equalities)
            and all(sum(a * b for a, b in zip(row, x)) <= rhs
                    for _, row, rhs in self.inequalities)
        )

    def vertices(self) -> tuple[dict[str, object], ...]:
        # Reduce redundant equalities while detecting inconsistent systems.
        equality_rows: list[Vector] = []
        equality_rhs: list[Fraction] = []
        for row, value in self.equalities:
            if _rank(equality_rows + [row]) > len(equality_rows):
                equality_rows.append(row)
                equality_rhs.append(value)
            else:
                augmented = [r + (v,) for r, v in zip(equality_rows, equality_rhs)]
                if _rank(augmented + [row + (value,)]) > len(equality_rows):
                    return ()
        equality_rank = len(equality_rows)
        active_count = self.dimension - equality_rank
        if active_count < 0 or active_count > len(self.inequalities):
            return ()
        found: dict[Vector, tuple[str, ...]] = {}
        for active in combinations(self.inequalities, active_count):
            rows = equality_rows + [item[1] for item in active]
            rhs = equality_rhs + [item[2] for item in active]
            if len(rows) != self.dimension or _rank(rows) != self.dimension:
                continue
            point = _solve_square(rows, rhs)
            if point is None or not self.contains(point):
                continue
            tight = tuple(
                name for name, row, bound in self.inequalities
                if sum(a * b for a, b in zip(row, point)) == bound
            )
            found[point] = tight
        return tuple(
            {
                "coordinates": {name: value for name, value in zip(self.names, point)},
                "active_facets": tight,
            }
            for point, tight in sorted(found.items())
        )


def diamond_path_polytope() -> ExactPolytope:
    """Two path shares x_A,x_B summing to one."""
    return ExactPolytope(
        ("path_a", "path_b"),
        equalities=[((1, 1), 1)],
        inequalities=[
            ("path_a_zero", (-1, 0), 0),
            ("path_b_zero", (0, -1), 0),
        ],
    )


def shared_bottleneck_polytope() -> ExactPolytope:
    """Two commodities each split across a shared and private path.

    Variables a_shared and b_shared are the shares using the common link.
    Each commodity's remaining share uses its private path. The shared link
    has unit capacity, so a_shared + b_shared <= 1.
    """
    return ExactPolytope(
        ("a_shared", "b_shared"),
        equalities=(),
        inequalities=[
            ("a_shared_zero", (-1, 0), 0),
            ("b_shared_zero", (0, -1), 0),
            ("a_shared_one", (1, 0), 1),
            ("b_shared_one", (0, 1), 1),
            ("shared_link_capacity", (1, 1), 1),
        ],
    )
