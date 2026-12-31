# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.topology import fully_connected, mesh, ring
from nexlink_sim.traffic import all_to_all, analyze_load, permutation


class TopologyTests(unittest.TestCase):
    def test_ring_has_expected_edges_and_route(self):
        graph = ring(4)
        self.assertEqual(len(graph.edges), 4)
        self.assertEqual(len(graph.shortest_path("n0", "n2")) - 1, 2)

    def test_mesh_and_torus(self):
        plain = mesh(2, 3)
        wrapped = mesh(2, 3, wrap=True)
        self.assertEqual(len(plain.nodes), 6)
        self.assertEqual(plain.name, "mesh")
        self.assertEqual(wrapped.name, "torus")

    def test_fully_connected_shortest_path(self):
        graph = fully_connected(5)
        self.assertEqual(len(graph.edges), 10)
        self.assertEqual(graph.shortest_path("n0", "n4"), ("n0", "n4"))

    def test_all_to_all_load_accounting(self):
        graph = ring(4)
        demands = all_to_all(graph.nodes, flits=2)
        result = analyze_load(graph, demands)
        self.assertEqual(result["demand_count"], 12)
        self.assertEqual(result["offered_flits"], 24)
        self.assertEqual(result["flit_hops"], 32)

    def test_permutation_is_one_to_one(self):
        nodes = ring(6).nodes
        demands = permutation(nodes, offset=2)
        self.assertEqual(len(demands), 6)
        self.assertEqual(len({d.destination for d in demands}), 6)

    def test_invalid_permutation_offset(self):
        with self.assertRaises(ValueError):
            permutation(("a", "b"), offset=2)


if __name__ == "__main__":
    unittest.main()
