# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.topology import Topology
from nexlink_sim.traffic import Demand
from nexlink_sim.vc_router_simulator import VCRouterConfig, simulate_vc_router


class RouterWideStressTests(unittest.TestCase):
    @staticmethod
    def incast_workload():
        graph = Topology("router-wide-bursty-incast")
        for source in ("a", "b", "c", "d"):
            graph.add_edge(source, "r")
        graph.add_edge("r", "sink")
        demands = (
            Demand("a", "sink", 32, release_cycle=0),
            Demand("b", "sink", 16, release_cycle=0),
            Demand("c", "sink", 8, release_cycle=4),
            Demand("d", "sink", 4, release_cycle=8),
        )
        return graph, demands

    def test_bursty_unequal_incast_drains_under_every_allocation_policy(self):
        graph, demands = self.incast_workload()
        common = dict(
            input_buffer_depth=4,
            virtual_channels=4,
            link_latency_cycles=2,
            router_latency_cycles=0,
            credit_return_latency_cycles=2,
            shared_buffer_minimum_per_vc=1,
            buffer_bank_read_ports=1,
            buffer_bank_write_ports=1,
        )
        configurations = {
            "fixed": VCRouterConfig(**common, buffer_allocation_mode="fixed"),
            "shared": VCRouterConfig(**common, buffer_allocation_mode="shared"),
            "banked": VCRouterConfig(
                **common, buffer_allocation_mode="banked", buffer_bank_count=2
            ),
        }
        for mapping in ("dynamic", "port_local", "vc_interleaved", "xor"):
            configurations[f"router_wide:{mapping}"] = VCRouterConfig(
                **common,
                buffer_allocation_mode="router_wide",
                buffer_bank_count=2,
                router_wide_bank_mapping=mapping,
            )

        results = {
            name: simulate_vc_router(graph, demands, config)
            for name, config in configurations.items()
        }
        expected_capacity = (
            sum(len(graph.adjacency[node]) for node in graph.nodes)
            * common["input_buffer_depth"]
            * common["virtual_channels"]
        )
        for name, result in results.items():
            with self.subTest(policy=name):
                self.assertEqual(result["delivered_flits"], 60)
                self.assertEqual(result["offered_flits"], 60)
                self.assertEqual(result["packet_flit_order"], "passed")
                self.assertEqual(result["credit_conservation"], "passed")
                self.assertEqual(result["credit_pipeline_invariant"], "passed")
                self.assertEqual(result["credits_reserved"], result["credits_returned"])
                self.assertEqual(result["outstanding_credits"], 0)
                self.assertEqual(result["vc_ownership"], "all_released")
                self.assertEqual(len(result["packets"]), 4)
                self.assertTrue(all(packet["latency_cycles"] >= 0
                                    for packet in result["packets"]))
                self.assertGreaterEqual(
                    result["packet_latency_p99_cycles"],
                    result["packet_latency_p50_cycles"],
                )
                self.assertIn("r->sink", result["output_fairness"])
                fairness = result["output_fairness"]["r->sink"]["jains_index"]
                self.assertGreaterEqual(fairness, 0.25)
                if name.startswith("router_wide:"):
                    self.assertEqual(
                        result["router_wide_total_capacity_slots"], expected_capacity
                    )
                    self.assertEqual(
                        result["router_wide_free_slots_at_completion"],
                        expected_capacity,
                    )

        print("ROUTER_WIDE_BURSTY_INCAST", {
            name: {
                "makespan_cycles": result["makespan_cycles"],
                "throughput_flits_per_cycle": result["throughput_flits_per_cycle"],
                "p50_packet_latency_cycles": result["packet_latency_p50_cycles"],
                "p95_packet_latency_cycles": result["packet_latency_p95_cycles"],
                "p99_packet_latency_cycles": result["packet_latency_p99_cycles"],
                "credit_stalls": result["credit_stalls"],
                "bank_read_stalls": result["bank_read_stalls"],
                "bank_write_stalls": result["bank_write_stalls"],
                "incast_jain_fairness": result["output_fairness"]["r->sink"]["jains_index"],
            }
            for name, result in results.items()
        })


if __name__ == "__main__":
    unittest.main()
