# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.bio_routing import StigmergicRoutingPolicy
from nexlink_sim.topology import Topology


class StigmergicRoutingTests(unittest.TestCase):
    def setUp(self):
        self.graph = Topology("diamond")
        self.graph.add_edge("a", "b")
        self.graph.add_edge("b", "d")
        self.graph.add_edge("a", "c")
        self.graph.add_edge("c", "d")

    def policy(self, seed=7):
        return StigmergicRoutingPolicy(
            self.graph, evaporation=0.0, temperature=0.05, seed=seed,
            congestion_weight=3.0, vc_pressure_weight=1.5
        )

    def test_observed_path_reinforces_destination_specific_hops(self):
        policy = self.policy()
        baseline = policy.pheromone("d", "a", "b")
        reward = policy.observe_path("d", ("a", "b", "d"), latency_cycles=1)
        self.assertGreater(reward, 0)
        self.assertGreater(policy.pheromone("d", "a", "b"), baseline)
        self.assertEqual(policy.pheromone("x", "a", "b"), 1.0)

    def test_evaporation_reduces_stale_path_signal(self):
        policy = StigmergicRoutingPolicy(
            self.graph, evaporation=0.5, temperature=0.1, seed=1
        )
        policy.observe_path("d", ("a", "b", "d"), latency_cycles=0)
        before = policy.pheromone("d", "a", "b")
        policy.observe_path("d", ("a", "c", "d"), latency_cycles=100)
        self.assertLess(policy.pheromone("d", "a", "b"), before)

    def test_learning_biases_seeded_route_choice_toward_reinforced_path(self):
        policy = self.policy(seed=11)
        for _ in range(8):
            policy.observe_path("d", ("a", "b", "d"), latency_cycles=1)
        choices = [
            policy.choose_next_hop(
                "a", "d", buffer_occupancy={}, buffer_capacity=4,
                free_vcs={}, total_vcs=2,
            )["selected_next_hop"]
            for _ in range(100)
        ]
        self.assertGreater(choices.count("b"), choices.count("c"))

    def test_live_pressure_can_counter_stale_pheromone(self):
        policy = self.policy(seed=3)
        for _ in range(8):
            policy.observe_path("d", ("a", "b", "d"), latency_cycles=1)
        result = policy.choose_next_hop(
            "a", "d",
            buffer_occupancy={("a", "b"): 4, ("a", "c"): 0},
            buffer_capacity=4,
            free_vcs={("a", "b"): 0, ("a", "c"): 2},
            total_vcs=2,
        )
        self.assertEqual(result["selected_next_hop"], "c")

    def test_observation_rejects_nonminimal_and_invalid_paths(self):
        graph = Topology("detour")
        graph.add_edge("a", "d")
        graph.add_edge("a", "b")
        graph.add_edge("b", "d")
        policy = StigmergicRoutingPolicy(graph)
        with self.assertRaises(ValueError):
            policy.observe_path("d", ("a", "b", "d"), latency_cycles=2)
        with self.assertRaises(ValueError):
            policy.observe_path("d", ("a", "missing", "d"), latency_cycles=2)
        with self.assertRaises(ValueError):
            policy.observe_path("d", ("a", "d"), latency_cycles=-1)

    def test_pheromone_is_bounded_and_parameters_are_validated(self):
        policy = StigmergicRoutingPolicy(
            self.graph, initial_pheromone=1.0,
            maximum_pheromone=1.5, evaporation=0.0,
            deposit_scale=100.0,
        )
        for _ in range(10):
            policy.observe_path("d", ("a", "b", "d"), latency_cycles=0)
        self.assertLessEqual(policy.pheromone("d", "a", "b"), 1.5)
        with self.assertRaises(ValueError):
            StigmergicRoutingPolicy(self.graph, temperature=0)
        with self.assertRaises(ValueError):
            StigmergicRoutingPolicy(self.graph, evaporation=1.1)


if __name__ == "__main__":
    unittest.main()
