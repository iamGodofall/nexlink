# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.flit_simulator import FlitSimulationConfig, simulate_flit_pipeline
from nexlink_sim.topology import ring
from nexlink_sim.traffic import Demand


class FlitPipelineTests(unittest.TestCase):
    def test_single_hop_packet_is_serialized_and_pipelined(self):
        result = simulate_flit_pipeline(
            ring(4),
            (Demand("n0", "n1", 4),),
            FlitSimulationConfig(link_latency_cycles=2, router_latency_cycles=0),
        )
        packet = result["packets"][0]
        self.assertEqual(packet["first_flit_completion_cycle"], 3)
        self.assertEqual(packet["completion_cycle"], 6)
        self.assertEqual(result["flit_hop_events"], 4)

    def test_multihop_pipeline_overlaps_flits(self):
        result = simulate_flit_pipeline(
            ring(4),
            (Demand("n0", "n2", 4),),
            FlitSimulationConfig(link_latency_cycles=0, router_latency_cycles=0),
        )
        self.assertEqual(result["packets"][0]["completion_cycle"], 5)
        self.assertEqual(result["flit_hop_events"], 8)

    def test_same_link_contention_is_deterministic(self):
        result = simulate_flit_pipeline(
            ring(4),
            (Demand("n0", "n1", 2), Demand("n0", "n1", 2)),
            FlitSimulationConfig(link_latency_cycles=0, router_latency_cycles=0),
        )
        first, second = result["packets"]
        self.assertEqual(first["completion_cycle"], 2)
        self.assertEqual(second["completion_cycle"], 4)

    def test_reverse_direction_is_independent(self):
        result = simulate_flit_pipeline(
            ring(4),
            (Demand("n0", "n1", 3), Demand("n1", "n0", 3)),
            FlitSimulationConfig(link_latency_cycles=1, router_latency_cycles=0),
        )
        self.assertEqual(result["packets"][0]["completion_cycle"], 4)
        self.assertEqual(result["packets"][1]["completion_cycle"], 4)

    def test_empty_workload(self):
        result = simulate_flit_pipeline(ring(3), ())
        self.assertEqual(result["packet_count"], 0)
        self.assertEqual(result["makespan_cycles"], 0)

    def test_invalid_latency(self):
        with self.assertRaises(ValueError):
            FlitSimulationConfig(link_latency_cycles=-1)


if __name__ == "__main__":
    unittest.main()
