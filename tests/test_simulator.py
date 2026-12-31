# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.simulator import SimulationConfig, simulate
from nexlink_sim.topology import ring
from nexlink_sim.traffic import Demand


class SimulatorTests(unittest.TestCase):
    def test_single_packet_serialization_and_router_delay(self):
        result = simulate(
            ring(4),
            (Demand("n0", "n2", 4),),
            SimulationConfig(flits_per_cycle=2, router_latency_cycles=3),
        )
        packet = result["packets"][0]
        self.assertEqual(packet["route"], ["n0", "n1", "n2"])
        self.assertEqual(packet["completion_cycle"], 7)
        self.assertEqual(packet["latency_cycles"], 7)
        self.assertEqual(result["delivered_flits"], 4)

    def test_same_directed_link_contention_is_serialized(self):
        result = simulate(
            ring(4),
            (Demand("n0", "n1", 2), Demand("n0", "n1", 3)),
            SimulationConfig(flits_per_cycle=1, router_latency_cycles=0),
        )
        packets = result["packets"]
        self.assertEqual(packets[0]["completion_cycle"], 2)
        self.assertEqual(packets[1]["completion_cycle"], 5)

    def test_opposite_directions_are_independent(self):
        result = simulate(
            ring(4),
            (Demand("n0", "n1", 3), Demand("n1", "n0", 3)),
            SimulationConfig(router_latency_cycles=0),
        )
        packets = result["packets"]
        self.assertEqual(packets[0]["completion_cycle"], 3)
        self.assertEqual(packets[1]["completion_cycle"], 3)

    def test_empty_workload(self):
        result = simulate(ring(3), ())
        self.assertEqual(result["packet_count"], 0)
        self.assertEqual(result["makespan_cycles"], 0)
        self.assertEqual(result["effective_flits_per_cycle"], 0.0)

    def test_invalid_configuration(self):
        with self.assertRaises(ValueError):
            SimulationConfig(flits_per_cycle=0)
        with self.assertRaises(ValueError):
            SimulationConfig(router_latency_cycles=-1)


if __name__ == "__main__":
    unittest.main()
