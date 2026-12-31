# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.deadlock import analyze_channel_dependencies, analyze_shortest_path_routing
from nexlink_sim.topology import ring


class ChannelDependencyTests(unittest.TestCase):
    def test_acyclic_route_dependency(self):
        graph = ring(4)
        result = analyze_channel_dependencies(graph, (("n0", "n1", "n2"),))
        self.assertTrue(result["acyclic"])
        self.assertEqual(result["channel_count"], 2)
        self.assertEqual(result["dependency_count"], 1)

    def test_cycle_is_flagged_as_potential_deadlock(self):
        graph = ring(4)
        routes = (
            ("n0", "n1", "n2"),
            ("n1", "n2", "n3"),
            ("n2", "n3", "n0"),
            ("n3", "n0", "n1"),
        )
        result = analyze_channel_dependencies(graph, routes)
        self.assertFalse(result["acyclic"])
        self.assertEqual(len(result["potential_deadlock_components"]), 1)
        self.assertEqual(len(result["potential_deadlock_components"][0]), 4)

    def test_disconnected_dependencies_are_separate(self):
        graph = ring(6)
        result = analyze_channel_dependencies(
            graph,
            (("n0", "n1", "n2"), ("n3", "n4", "n5")),
        )
        self.assertTrue(result["acyclic"])
        self.assertEqual(result["dependency_count"], 2)

    def test_rejects_non_edge(self):
        graph = ring(4)
        with self.assertRaises(ValueError):
            analyze_channel_dependencies(graph, (("n0", "n2"),))

    def test_rejects_zero_hop_route(self):
        graph = ring(4)
        with self.assertRaises(ValueError):
            analyze_channel_dependencies(graph, (("n0",),))


    def test_all_pairs_analysis_covers_every_ordered_pair(self):
        graph = ring(4)
        result = analyze_shortest_path_routing(graph)
        self.assertEqual(result["ordered_pairs"], 12)
        self.assertEqual(result["route_count"], 12)
        self.assertEqual(
            result["analysis_scope"],
            "one deterministic shortest path for every ordered source-destination pair",
        )

    def test_all_pairs_analysis_is_deterministic(self):
        graph = ring(5)
        first = analyze_shortest_path_routing(graph)
        second = analyze_shortest_path_routing(graph)
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
