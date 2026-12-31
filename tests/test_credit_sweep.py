# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.credit_sweep import run_credit_sweep
from nexlink_sim.topology import Topology
from nexlink_sim.traffic import Demand


class CreditSweepTests(unittest.TestCase):
    def setUp(self):
        self.graph = Topology("single-link")
        self.graph.add_edge("a", "b")
        self.demands = (Demand("a", "b", 8),)

    def run_small_sweep(self):
        return run_credit_sweep(
            self.graph,
            self.demands,
            buffer_depths=(1, 2),
            virtual_channel_counts=(1, 2),
            link_latencies=(0,),
            credit_return_latencies=(0, 3),
            router_latency_cycles=0,
        )

    def test_cartesian_coverage_and_resource_accounting(self):
        result = self.run_small_sweep()
        self.assertEqual(result["configuration_count"], 8)
        self.assertEqual(len(result["configurations"]), 8)
        for row in result["configurations"]:
            self.assertEqual(row["directed_link_count"], 2)
            self.assertEqual(
                row["buffer_slots"],
                2 * row["virtual_channels"] * row["input_buffer_depth"],
            )
            self.assertEqual(
                row["first_order_bdp_reference_flits"],
                1 + row["link_latency_cycles"]
                + row["router_latency_cycles"]
                + row["credit_return_latency_cycles"],
            )
            self.assertEqual(row["credit_conservation"], "passed")
            self.assertEqual(row["credit_pipeline_invariant"], "passed")

    def test_sweep_is_deterministic_and_order_independent(self):
        first = self.run_small_sweep()
        second = run_credit_sweep(
            self.graph,
            self.demands,
            buffer_depths=(2, 1, 2),
            virtual_channel_counts=(2, 1),
            link_latencies=(0, 0),
            credit_return_latencies=(3, 0),
            router_latency_cycles=0,
        )
        self.assertEqual(first, second)

    def test_delayed_credit_return_reduces_one_slot_flow_throughput(self):
        result = self.run_small_sweep()
        rows = {
            row["credit_return_latency_cycles"]: row
            for row in result["configurations"]
            if row["input_buffer_depth"] == 1 and row["virtual_channels"] == 1
        }
        self.assertGreater(
            rows[0]["throughput_flits_per_cycle"],
            rows[3]["throughput_flits_per_cycle"],
        )
        self.assertGreater(rows[3]["credit_stalls"], rows[0]["credit_stalls"])

    def test_pareto_frontier_contains_only_nondominated_rows(self):
        result = self.run_small_sweep()
        frontier = result["pareto_frontier"]
        self.assertTrue(frontier)
        frontier_ids = {id(row) for row in frontier}
        self.assertEqual(len(frontier_ids), len(frontier))
        for row in frontier:
            for other in result["configurations"]:
                if other is not row:
                    from nexlink_sim.credit_sweep import _dominates
                    self.assertFalse(_dominates(other, row))

    def test_invalid_axes_and_router_latency_are_rejected(self):
        with self.assertRaises(ValueError):
            run_credit_sweep(
                self.graph, self.demands, buffer_depths=(),
                virtual_channel_counts=(1,), link_latencies=(0,),
                credit_return_latencies=(0,),
            )
        with self.assertRaises(ValueError):
            run_credit_sweep(
                self.graph, self.demands, buffer_depths=(0,),
                virtual_channel_counts=(1,), link_latencies=(0,),
                credit_return_latencies=(0,),
            )
        with self.assertRaises(ValueError):
            run_credit_sweep(
                self.graph, self.demands, buffer_depths=(1,),
                virtual_channel_counts=(1,), link_latencies=(0,),
                credit_return_latencies=(0,), router_latency_cycles=-1,
            )


if __name__ == "__main__":
    unittest.main()
