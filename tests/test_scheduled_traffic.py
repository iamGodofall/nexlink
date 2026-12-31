# SPDX-License-Identifier: Apache-2.0
import unittest
from nexlink_sim.topology import Topology
from nexlink_sim.traffic import Demand, burst, incast, periodic
from nexlink_sim.vc_router_simulator import VCRouterConfig, simulate_vc_router


class ScheduledTrafficTests(unittest.TestCase):
    def setUp(self):
        self.graph = Topology("three-to-one")
        for source in ("a", "b", "c"):
            self.graph.add_edge(source, "r")
        self.graph.add_edge("r", "d")
        self.config = VCRouterConfig(4, 3, 0, 0, 0)

    def test_release_cycles_and_release_relative_latency(self):
        result = simulate_vc_router(self.graph, (
            Demand("a", "d", 2, 0), Demand("b", "d", 2, 10)), self.config)
        self.assertEqual(result["delivered_flits"], 4)
        self.assertTrue(result["scheduled_injection"])
        self.assertEqual(result["packets"][1]["release_cycle"], 10)
        self.assertEqual(result["packets"][0]["latency_cycles"], result["packets"][1]["latency_cycles"])
        self.assertEqual(result["credits_reserved"], result["credits_returned"])


    def test_throughput_is_invariant_to_absolute_schedule_offset(self):
        early = simulate_vc_router(self.graph, (
            Demand("a", "d", 2, 0), Demand("b", "d", 2, 4)), self.config)
        late = simulate_vc_router(self.graph, (
            Demand("a", "d", 2, 100), Demand("b", "d", 2, 104)), self.config)
        self.assertEqual(early["throughput_flits_per_cycle"], late["throughput_flits_per_cycle"])
        self.assertEqual(early["measurement_duration_cycles"], late["measurement_duration_cycles"])
        self.assertEqual(late["makespan_cycles"] - early["makespan_cycles"], 100)
        self.assertEqual(late["measurement_start_cycle"], 100)
        self.assertEqual(late["measurement_end_cycle"], late["makespan_cycles"])

    def test_synchronized_incast_uses_shared_output(self):
        result = simulate_vc_router(self.graph, incast(("a", "b", "c"), "d", 3, 5), self.config)
        self.assertEqual(result["delivered_flits"], 9)
        self.assertEqual(result["output_grants"]["r->d"], 9)
        self.assertGreater(result["makespan_cycles"], 5)
        self.assertEqual(result["credit_conservation"], "passed")

    def test_periodic_and_burst_generators_are_deterministic(self):
        flows = (("a", "d"), ("b", "d"))
        stream = periodic(flows, flits_per_packet=2, period_cycles=4, packets_per_flow=3)
        self.assertEqual([d.release_cycle for d in stream], [0, 0, 4, 4, 8, 8])
        a = burst(flows, flits_per_packet=1, packet_count=3, release_cycle=7, spacing_cycles=2)
        self.assertEqual(a, burst(flows, flits_per_packet=1, packet_count=3, release_cycle=7, spacing_cycles=2))
        self.assertEqual([d.release_cycle for d in a], [7, 7, 9, 9, 11, 11])

    def test_invalid_schedules(self):
        with self.assertRaises(ValueError): Demand("a", "d", 1, -1)
        with self.assertRaises(ValueError): incast((), "d")
        with self.assertRaises(ValueError): periodic((("a", "d"),), flits_per_packet=1, period_cycles=0, packets_per_flow=2)
        with self.assertRaises(ValueError): burst((("a", "d"),), flits_per_packet=1, packet_count=0)


if __name__ == "__main__":
    unittest.main()
