# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.deadlock_analysis import (
    analyze_minimal_routing_dependencies,
    minimal_channel_dependencies,
)
from nexlink_sim.topology import Topology


class ChannelDependencyAnalysisTests(unittest.TestCase):
    def test_line_has_acyclic_minimal_routing_dependencies(self):
        graph = Topology("line")
        graph.add_edge("a", "b")
        graph.add_edge("b", "c")
        result = analyze_minimal_routing_dependencies(graph)
        self.assertTrue(result["channel_dependency_acyclic"])
        self.assertEqual(result["potential_deadlock_cycles"], [])

    def test_ring_union_contains_potential_dependency_cycle(self):
        graph = Topology("ring")
        graph.add_edge("a", "b")
        graph.add_edge("b", "c")
        graph.add_edge("c", "d")
        graph.add_edge("d", "a")
        result = analyze_minimal_routing_dependencies(graph)
        self.assertFalse(result["channel_dependency_acyclic"])
        self.assertTrue(result["potential_deadlock_cycles"])

    def test_dependencies_are_deterministic_and_sorted(self):
        graph = Topology("diamond")
        graph.add_edge("a", "b")
        graph.add_edge("b", "d")
        graph.add_edge("a", "c")
        graph.add_edge("c", "d")
        first = minimal_channel_dependencies(graph)
        second = minimal_channel_dependencies(graph)
        self.assertEqual(first, second)
        self.assertEqual(first, tuple(sorted(first)))

    def test_destination_scope_can_be_restricted(self):
        graph = Topology("line")
        graph.add_edge("a", "b")
        graph.add_edge("b", "c")
        all_targets = minimal_channel_dependencies(graph)
        one_target = minimal_channel_dependencies(graph, destinations=("c",))
        self.assertGreater(len(all_targets), len(one_target))
        with self.assertRaises(KeyError):
            minimal_channel_dependencies(graph, destinations=("missing",))


if __name__ == "__main__":
    unittest.main()
