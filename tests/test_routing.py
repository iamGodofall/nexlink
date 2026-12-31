# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.routing import minimal_next_hops, select_minimal_next_hop
from nexlink_sim.topology import Topology


class AdaptiveRoutingPolicyTests(unittest.TestCase):
    def setUp(self):
        self.graph = Topology("diamond")
        self.graph.add_edge("a", "b")
        self.graph.add_edge("b", "d")
        self.graph.add_edge("a", "c")
        self.graph.add_edge("c", "d")

    def test_minimal_candidates_preserve_shortest_distance(self):
        self.assertEqual(minimal_next_hops(self.graph, "a", "d"), ("b", "c"))
        self.assertEqual(minimal_next_hops(self.graph, "d", "d"), ())

    def test_congestion_pressure_selects_less_loaded_minimal_path(self):
        result = select_minimal_next_hop(
            self.graph, "a", "d",
            buffer_occupancy={("a", "b"): 4, ("a", "c"): 1},
            buffer_capacity=4,
            free_vcs={("a", "b"): 0, ("a", "c"): 2},
            total_vcs=2,
        )
        self.assertEqual(result["selected_next_hop"], "c")
        self.assertEqual(result["minimal_hop_count"], 2)
        self.assertEqual(len(result["candidates"]), 2)

    def test_equal_pressure_uses_deterministic_lexical_tiebreak(self):
        result = select_minimal_next_hop(
            self.graph, "a", "d",
            buffer_occupancy={}, buffer_capacity=4,
            free_vcs={}, total_vcs=2,
        )
        self.assertEqual(result["selected_next_hop"], "b")

    def test_policy_does_not_take_a_nonminimal_detour(self):
        graph = Topology("detour")
        graph.add_edge("a", "d")
        graph.add_edge("a", "b")
        graph.add_edge("b", "d")
        result = select_minimal_next_hop(
            graph, "a", "d",
            buffer_occupancy={("a", "d"): 4, ("a", "b"): 0},
            buffer_capacity=4, free_vcs={}, total_vcs=2,
        )
        self.assertEqual(result["selected_next_hop"], "d")

    def test_invalid_telemetry_and_configuration_are_rejected(self):
        with self.assertRaises(ValueError):
            select_minimal_next_hop(
                self.graph, "a", "d",
                buffer_occupancy={}, buffer_capacity=0,
                free_vcs={}, total_vcs=2,
            )
        with self.assertRaises(ValueError):
            select_minimal_next_hop(
                self.graph, "a", "d",
                buffer_occupancy={("a", "b"): 5}, buffer_capacity=4,
                free_vcs={}, total_vcs=2,
            )
        with self.assertRaises(ValueError):
            select_minimal_next_hop(
                self.graph, "a", "d",
                buffer_occupancy={}, buffer_capacity=4,
                free_vcs={("a", "b"): 3}, total_vcs=2,
            )
        with self.assertRaises(ValueError):
            select_minimal_next_hop(
                self.graph, "a", "d",
                buffer_occupancy={}, buffer_capacity=4,
                free_vcs={}, total_vcs=2,
                congestion_weight=float("nan"),
            )


if __name__ == "__main__":
    unittest.main()
