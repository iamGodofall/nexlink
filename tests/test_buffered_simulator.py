# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.buffered_simulator import (
    BufferedSimulationConfig,
    simulate_finite_buffers,
)
from nexlink_sim.topology import ring
from nexlink_sim.traffic import Demand


class FiniteBufferTests(unittest.TestCase):
    def test_single_hop_delivers_every_flit(self):
        result = simulate_finite_buffers(
            ring(4),
            (Demand("n0", "n1", 3),),
            BufferedSimulationConfig(input_buffer_depth=1, link_latency_cycles=0, router_latency_cycles=0),
        )
        self.assertEqual(result["delivered_flits"], 3)
        self.assertEqual(result["link_transmissions"], 3)
        self.assertEqual(result["credits_reserved"], 3)
        self.assertEqual(result["credits_returned"], 3)
        self.assertEqual(result["outstanding_credits"], 0)
        self.assertEqual(result["credit_conservation"], "passed")
        self.assertEqual(result["max_input_buffer_occupancy"], 1)
        self.assertEqual(result["packets"][0]["completion_cycle"], 3)

    def test_multihop_respects_router_latency(self):
        fast = simulate_finite_buffers(
            ring(4),
            (Demand("n0", "n2", 2),),
            BufferedSimulationConfig(2, 0, 0),
        )
        slow = simulate_finite_buffers(
            ring(4),
            (Demand("n0", "n2", 2),),
            BufferedSimulationConfig(2, 0, 3),
        )
        self.assertEqual(fast["delivered_flits"], 2)
        self.assertGreater(slow["makespan_cycles"], fast["makespan_cycles"])
        self.assertEqual(slow["credits_reserved"], slow["credits_returned"])

    def test_same_output_contention_is_deterministic(self):
        demands = (Demand("n0", "n1", 2), Demand("n0", "n1", 2))
        first = simulate_finite_buffers(
            ring(4), demands, BufferedSimulationConfig(1, 0, 0)
        )
        second = simulate_finite_buffers(
            ring(4), demands, BufferedSimulationConfig(1, 0, 0)
        )
        self.assertEqual(first, second)
        self.assertEqual(first["delivered_flits"], 4)
        self.assertEqual(first["credits_reserved"], first["credits_returned"])
        self.assertEqual(first["outstanding_credits"], 0)

    def test_propagation_occupies_buffer_and_causes_backpressure(self):
        result = simulate_finite_buffers(
            ring(4),
            (Demand("n0", "n2", 4),),
            BufferedSimulationConfig(input_buffer_depth=1, link_latency_cycles=3, router_latency_cycles=0),
        )
        self.assertEqual(result["delivered_flits"], 4)
        self.assertGreater(result["blocked_credit_cycles"], 0)
        self.assertEqual(result["credits_reserved"], result["credits_returned"])
        self.assertEqual(result["outstanding_credits"], 0)

    def test_local_delivery_needs_no_network_hops(self):
        result = simulate_finite_buffers(
            ring(3), (Demand("n0", "n0", 2),)
        )
        self.assertEqual(result["delivered_flits"], 2)
        self.assertEqual(result["link_transmissions"], 0)
        self.assertEqual(result["makespan_cycles"], 0)

    def test_empty_workload(self):
        result = simulate_finite_buffers(ring(3), ())
        self.assertEqual(result["delivered_flits"], 0)
        self.assertEqual(result["makespan_cycles"], 0)

    def test_invalid_configuration(self):
        with self.assertRaises(ValueError):
            BufferedSimulationConfig(input_buffer_depth=0)
        with self.assertRaises(ValueError):
            BufferedSimulationConfig(link_latency_cycles=-1)


if __name__ == "__main__":
    unittest.main()
