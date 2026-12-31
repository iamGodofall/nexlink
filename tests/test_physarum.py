# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.physarum import solve_physarum_conductance
from nexlink_sim.topology import Topology


class PhysarumConductanceTests(unittest.TestCase):
    def test_short_direct_route_gains_conductance_over_longer_alternative(self):
        graph = Topology("direct-versus-detour")
        graph.add_edge("s", "t")
        graph.add_edge("s", "a")
        graph.add_edge("a", "t")
        result = solve_physarum_conductance(
            graph, "s", "t", iterations=40,
            pressure_iterations=100, evaporation=0.05, reinforcement=0.5,
            flow_exponent=0.5,
        )
        values = {
            tuple(item["edge"]): item["value"]
            for item in result["conductance"]
        }
        self.assertGreater(values[("s", "t")], values[("a", "t")])
        self.assertGreater(values[("s", "t")], values[("a", "s")])
        self.assertTrue(all(value < 1e6 for value in values.values()))

    def test_line_network_has_finite_positive_conductance(self):
        graph = Topology("line")
        graph.add_edge("s", "a")
        graph.add_edge("a", "t")
        result = solve_physarum_conductance(
            graph, "s", "t", iterations=50, pressure_iterations=50
        )
        self.assertTrue(all(item["value"] > 0 for item in result["conductance"]))
        self.assertTrue(all(item["value"] >= 0 for item in result["flow"]))

    def test_disconnected_terminals_are_rejected(self):
        graph = Topology("disconnected")
        graph.add_edge("s", "a")
        graph.add_edge("t", "b")
        with self.assertRaises(ValueError):
            solve_physarum_conductance(graph, "s", "t")

    def test_invalid_parameters_are_rejected(self):
        graph = Topology("line")
        graph.add_edge("s", "t")
        with self.assertRaises(ValueError):
            solve_physarum_conductance(graph, "s", "t", iterations=0)
        with self.assertRaises(ValueError):
            solve_physarum_conductance(graph, "s", "t", evaporation=0)
        with self.assertRaises(ValueError):
            solve_physarum_conductance(graph, "s", "t", reinforcement=float("inf"))
        with self.assertRaises(ValueError):
            solve_physarum_conductance(graph, "s", "t", flow_exponent=1.0)


if __name__ == "__main__":
    unittest.main()
