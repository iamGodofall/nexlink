# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.topology import Topology
from nexlink_sim.traffic import Demand
from nexlink_sim.vc_router_simulator import VCRouterConfig, simulate_vc_router


class RouterWideFairnessTests(unittest.TestCase):
    def test_equal_backlogged_incast_flows_receive_equal_output_service(self):
        graph = Topology("router-wide-equal-flow-fairness")
        sources = ("a", "b", "c", "d")
        for source in sources:
            graph.add_edge(source, "r")
        graph.add_edge("r", "sink")
        demands = tuple(Demand(source, "sink", 16) for source in sources)

        common = dict(
            input_buffer_depth=4,
            virtual_channels=4,
            link_latency_cycles=1,
            router_latency_cycles=0,
            credit_return_latency_cycles=1,
            shared_buffer_minimum_per_vc=1,
            buffer_bank_read_ports=1,
            buffer_bank_write_ports=1,
        )
        configurations = {
            "fixed": VCRouterConfig(**common, buffer_allocation_mode="fixed"),
            "shared": VCRouterConfig(**common, buffer_allocation_mode="shared"),
            "banked": VCRouterConfig(
                **common, buffer_allocation_mode="banked", buffer_bank_count=4
            ),
        }
        for mapping in ("dynamic", "port_local", "vc_interleaved", "xor"):
            configurations[f"router_wide:{mapping}"] = VCRouterConfig(
                **common,
                buffer_allocation_mode="router_wide",
                buffer_bank_count=4,
                router_wide_bank_mapping=mapping,
            )

        for name, config in configurations.items():
            with self.subTest(policy=name):
                result = simulate_vc_router(graph, demands, config)
                self.assertEqual(result["delivered_flits"], 64)
                self.assertEqual(result["packet_flit_order"], "passed")
                self.assertEqual(result["credit_conservation"], "passed")
                self.assertEqual(result["credit_pipeline_invariant"], "passed")
                self.assertEqual(result["outstanding_credits"], 0)
                self.assertEqual(result["vc_ownership"], "all_released")
                fairness = result["output_fairness"]["r->sink"]
                grants = tuple(fairness["input_grants"].values())
                self.assertEqual(len(grants), 4)
                self.assertEqual(set(grants), {16})
                self.assertEqual(fairness["jains_index"], 1.0)
                if name.startswith("router_wide:"):
                    self.assertEqual(
                        result["router_wide_free_slots_at_completion"],
                        result["router_wide_total_capacity_slots"],
                    )
                print("ROUTER_WIDE_EQUAL_FLOW_FAIRNESS", name, {
                    "makespan_cycles": result["makespan_cycles"],
                    "throughput_flits_per_cycle": result["throughput_flits_per_cycle"],
                    "jains_fairness": fairness["jains_index"],
                    "input_grants": fairness["input_grants"],
                    "credit_stalls": result["credit_stalls"],
                    "bank_read_stalls": result["bank_read_stalls"],
                    "bank_write_stalls": result["bank_write_stalls"],
                })


if __name__ == "__main__":
    unittest.main()
