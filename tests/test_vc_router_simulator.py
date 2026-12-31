# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.topology import Topology, ring
from nexlink_sim.traffic import Demand
from nexlink_sim.vc_router_simulator import (
    VCRouterConfig,
    _assert_credit_pipeline_invariants,
    simulate_vc_router,
)


class IntegratedVCRouterTests(unittest.TestCase):
    def test_single_hop_packet_conserves_credits_and_releases_vc(self):
        result = simulate_vc_router(
            ring(4),
            (Demand("n0", "n1", 3),),
            VCRouterConfig(input_buffer_depth=1, virtual_channels=1,
                           link_latency_cycles=0, router_latency_cycles=0),
        )
        self.assertEqual(result["delivered_flits"], 3)
        self.assertEqual(result["link_transmissions"], 3)
        self.assertEqual(result["credits_reserved"], 3)
        self.assertEqual(result["credits_returned"], 3)
        self.assertEqual(result["outstanding_credits"], 0)
        self.assertEqual(result["vc_ownership"], "all_released")
        self.assertEqual(result["credit_pipeline_invariant"], "passed")
        self.assertGreater(result["credit_pipeline_invariant_checks"], 0)
        self.assertEqual(result["packets"][0]["completion_cycle"], 3)

    def test_multihop_packet_retains_packet_order_and_completes(self):
        result = simulate_vc_router(
            ring(4),
            (Demand("n0", "n2", 4),),
            VCRouterConfig(2, 2, 0, 0),
        )
        self.assertEqual(result["delivered_flits"], 4)
        self.assertEqual(result["link_transmissions"], 8)
        self.assertEqual(result["credits_reserved"], result["credits_returned"])
        self.assertEqual(result["vc_ownership"], "all_released")

    def test_single_flit_packet_uses_atomic_vc_lease(self):
        result = simulate_vc_router(
            ring(3),
            (Demand("n0", "n1", 1),),
            VCRouterConfig(2, 1, 0, 0),
        )
        self.assertEqual(result["vc_allocations"], 1)
        self.assertEqual(result["delivered_flits"], 1)
        self.assertEqual(result["vc_ownership"], "all_released")

    def test_shared_output_uses_multiple_input_queues_and_vcs(self):
        graph = Topology("merge")
        graph.add_edge("a", "r")
        graph.add_edge("b", "r")
        graph.add_edge("r", "d")
        result = simulate_vc_router(
            graph,
            (Demand("a", "d", 3), Demand("b", "d", 3)),
            VCRouterConfig(input_buffer_depth=2, virtual_channels=2,
                           link_latency_cycles=0, router_latency_cycles=0),
        )
        self.assertEqual(result["delivered_flits"], 6)
        self.assertEqual(result["output_grants"]["r->d"], 6)
        self.assertEqual(result["credits_reserved"], result["credits_returned"])
        self.assertEqual(result["vc_ownership"], "all_released")

    def test_independent_endpoint_flows_do_not_head_of_line_block(self):
        graph = Topology("independent-egress")
        graph.add_edge("a", "r")
        graph.add_edge("r", "d")
        graph.add_edge("a", "s")
        graph.add_edge("s", "e")
        result = simulate_vc_router(
            graph,
            (Demand("a", "d", 4), Demand("a", "e", 1)),
            VCRouterConfig(input_buffer_depth=4, virtual_channels=1,
                           link_latency_cycles=0, router_latency_cycles=0),
        )
        self.assertEqual(result["delivered_flits"], 5)
        # The one-flit flow uses a different egress and must progress while
        # the four-flit flow is still being serialized on a->r.
        self.assertEqual(result["packets"][1]["completion_cycle"], 2)
        self.assertEqual(result["credits_reserved"], result["credits_returned"])

    def test_credit_backpressure_is_observable(self):
        result = simulate_vc_router(
            ring(4),
            (Demand("n0", "n2", 5),),
            VCRouterConfig(input_buffer_depth=1, virtual_channels=1,
                           link_latency_cycles=3, router_latency_cycles=0),
        )
        self.assertEqual(result["delivered_flits"], 5)
        self.assertGreater(result["credit_stalls"], 0)
        self.assertEqual(result["credits_reserved"], result["credits_returned"])

    def test_vc_is_not_reused_while_tail_waits_in_receiver_buffer(self):
        graph = Topology("tail-hold")
        graph.add_edge("a", "r")
        graph.add_edge("b", "r")
        graph.add_edge("r", "d")
        result = simulate_vc_router(
            graph,
            (
                Demand("b", "d", 6),
                Demand("a", "d", 2),
                Demand("a", "d", 1),
            ),
            VCRouterConfig(
                input_buffer_depth=8,
                virtual_channels=1,
                link_latency_cycles=2,
                router_latency_cycles=0,
            ),
        )
        self.assertEqual(result["delivered_flits"], 9)
        self.assertGreater(
            result["vc_allocation_stalls"],
            0,
            "the second packet must wait while the first packet's tail still occupies its input VC",
        )
        self.assertEqual(result["credits_reserved"], result["credits_returned"])
        self.assertEqual(result["vc_ownership"], "all_released")

    def test_tail_hold_regression_agrees_with_exhaustive_protocol_model(self):
        from nexlink_sim.vc_model import build_single_vc_model

        safe = build_single_vc_model(capacity=2, packet_count=2, flits_per_packet=2)
        faulty = build_single_vc_model(
            capacity=2,
            packet_count=2,
            flits_per_packet=2,
            release_tail_on_arrival=True,
        )
        self.assertTrue(safe.explore().invariant_holds)
        self.assertFalse(faulty.explore().invariant_holds)

        # The concrete event-driven regression must also observe allocation
        # backpressure while the prior packet's tail is still buffered.
        graph = Topology("tail-hold-crosscheck")
        graph.add_edge("a", "r")
        graph.add_edge("b", "r")
        graph.add_edge("r", "d")
        result = simulate_vc_router(
            graph,
            (Demand("b", "d", 6), Demand("a", "d", 2), Demand("a", "d", 1)),
            VCRouterConfig(8, 1, 2, 0),
        )
        self.assertGreater(result["vc_allocation_stalls"], 0)
        self.assertEqual(result["vc_ownership"], "all_released")

    def test_shared_output_reports_latency_percentiles_and_fairness(self):
        graph = Topology("fair-merge")
        graph.add_edge("a", "r")
        graph.add_edge("b", "r")
        graph.add_edge("r", "d")
        result = simulate_vc_router(
            graph,
            (Demand("a", "d", 4), Demand("b", "d", 4)),
            VCRouterConfig(input_buffer_depth=4, virtual_channels=1,
                           link_latency_cycles=0, router_latency_cycles=0),
        )
        self.assertEqual(result["packet_latency_p50_cycles"], 5)
        self.assertEqual(result["packet_latency_p95_cycles"], 9)
        self.assertEqual(result["packet_latency_p99_cycles"], 9)
        self.assertGreater(result["throughput_flits_per_cycle"], 0)
        fairness = result["output_fairness"]["r->d"]
        self.assertEqual(fairness["jains_index"], 1.0)
        self.assertEqual(sorted(fairness["input_grants"].values()), [4, 4])
        self.assertEqual(fairness["contending_input_queue_count"], 2)


    def test_pipeline_monitor_detects_missing_credit_accounting(self):
        edge = ("a", "b")
        event = (1, 0, edge, 0, (7,))
        _assert_credit_pipeline_invariants(
            (edge,), 1, {(edge, 0): 1}, {(edge, 0): 7}, {}, [event]
        )
        with self.assertRaisesRegex(RuntimeError, "per-VC credit pipeline mismatch"):
            _assert_credit_pipeline_invariants(
                (edge,), 1, {(edge, 0): 0}, {(edge, 0): 7}, {}, [event]
            )

    def test_pipeline_monitor_counts_receiver_fifo_and_forward_pipeline(self):
        edge = ("a", "b")
        queues = {("b", "a", 0): [(7, 0, "head")]}
        events = [(3, 0, edge, 0, (7, 1, "tail"))]
        _assert_credit_pipeline_invariants(
            (edge,), 1, {(edge, 0): 2}, {(edge, 0): 7}, queues, events
        )
        returning = [(4, 1, edge, 0)]
        _assert_credit_pipeline_invariants(
            (edge,), 1, {(edge, 0): 3}, {(edge, 0): 7}, queues, [events[0]], returning
        )


    def test_timed_reverse_credit_delays_sender_reuse_and_drains(self):
        graph = Topology("reverse-credit")
        graph.add_edge("a", "b")
        result = simulate_vc_router(
            graph,
            (Demand("a", "b", 4),),
            VCRouterConfig(
                input_buffer_depth=1,
                virtual_channels=1,
                link_latency_cycles=0,
                router_latency_cycles=0,
                credit_return_latency_cycles=3,
            ),
        )
        self.assertEqual(result["delivered_flits"], 4)
        self.assertGreater(result["credit_stalls"], 0)
        self.assertEqual(result["reverse_credit_events"], 4)
        self.assertGreater(result["max_reverse_credit_inflight"], 0)
        self.assertEqual(result["credits_reserved"], result["credits_returned"])
        self.assertEqual(result["outstanding_credits"], 0)
        self.assertEqual(result["credit_pipeline_invariant"], "passed")
        self.assertEqual(result["vc_ownership"], "all_released")

    def test_reverse_credit_latency_is_independent_of_forward_latency(self):
        graph = Topology("independent-credit-path")
        graph.add_edge("a", "b")
        demand = (Demand("a", "b", 4),)
        immediate = simulate_vc_router(
            graph, demand, VCRouterConfig(1, 1, 0, 0, 0)
        )
        delayed = simulate_vc_router(
            graph, demand, VCRouterConfig(1, 1, 0, 0, 2)
        )
        self.assertEqual(immediate["packets"][0]["completion_cycle"], 4)
        self.assertGreater(
            delayed["packets"][0]["completion_cycle"],
            immediate["packets"][0]["completion_cycle"],
        )
        self.assertEqual(delayed["reverse_credit_events"], 4)

    def test_shared_pool_borrows_idle_vc_capacity_at_equal_total_budget(self):
        graph = Topology("shared-buffer-borrowing")
        graph.add_edge("a", "b")
        demand = (Demand("a", "b", 8),)
        common = dict(
            input_buffer_depth=2,
            virtual_channels=2,
            link_latency_cycles=3,
            router_latency_cycles=0,
            credit_return_latency_cycles=3,
        )
        fixed = simulate_vc_router(
            graph, demand, VCRouterConfig(**common, buffer_allocation_mode="fixed")
        )
        shared = simulate_vc_router(
            graph, demand, VCRouterConfig(
                **common, buffer_allocation_mode="shared",
                shared_buffer_minimum_per_vc=1,
            )
        )
        self.assertEqual(
            fixed["buffer_capacity_slots_per_directed_link"],
            shared["buffer_capacity_slots_per_directed_link"],
        )
        self.assertEqual(fixed["buffer_capacity_slots_per_directed_link"], 4)
        self.assertEqual(fixed["delivered_flits"], shared["delivered_flits"])
        self.assertGreater(shared["max_input_buffer_occupancy"], 2)
        self.assertLess(shared["credit_stalls"], fixed["credit_stalls"])
        self.assertLess(
            shared["packets"][0]["completion_cycle"],
            fixed["packets"][0]["completion_cycle"],
        )
        self.assertEqual(shared["credits_reserved"], shared["credits_returned"])
        self.assertEqual(shared["outstanding_credits"], 0)
        self.assertEqual(shared["credit_pipeline_invariant"], "passed")

    def test_shared_pool_protects_other_vc_minimum_capacity(self):
        graph = Topology("shared-buffer-guarantee")
        graph.add_edge("a", "b")
        result = simulate_vc_router(
            graph,
            (Demand("a", "b", 8),),
            VCRouterConfig(
                input_buffer_depth=2,
                virtual_channels=2,
                link_latency_cycles=3,
                router_latency_cycles=0,
                credit_return_latency_cycles=3,
                buffer_allocation_mode="shared",
                shared_buffer_minimum_per_vc=1,
            ),
        )
        self.assertEqual(result["buffer_capacity_slots_per_directed_link"], 4)
        self.assertEqual(result["config"]["buffer_allocation_mode"], "shared")
        self.assertEqual(result["config"]["shared_buffer_minimum_per_vc"], 1)


    def test_router_wide_pool_is_coupled_to_packet_events_and_reverse_credit(self):
        graph = Topology("router-wide-single-link")
        graph.add_edge("a", "b")
        result = simulate_vc_router(
            graph,
            (Demand("a", "b", 6),),
            VCRouterConfig(
                input_buffer_depth=1,
                virtual_channels=1,
                link_latency_cycles=0,
                router_latency_cycles=0,
                credit_return_latency_cycles=3,
                buffer_allocation_mode="router_wide",
                shared_buffer_minimum_per_vc=1,
            ),
        )
        self.assertEqual(result["delivered_flits"], 6)
        self.assertGreater(result["credit_stalls"], 0)
        self.assertEqual(result["credits_reserved"], 6)
        self.assertEqual(result["credits_returned"], 6)
        self.assertEqual(result["outstanding_credits"], 0)
        self.assertEqual(result["router_wide_router_count"], 2)
        self.assertEqual(result["router_wide_total_capacity_slots"], 2)
        self.assertEqual(result["router_wide_free_slots_at_completion"], 2)
        self.assertEqual(result["credit_pipeline_invariant"], "passed")
        self.assertEqual(result["vc_ownership"], "all_released")

    def test_router_wide_pool_tracks_each_hop_and_releases_all_router_slots(self):
        graph = Topology("router-wide-multihop")
        graph.add_edge("a", "r")
        graph.add_edge("b", "r")
        graph.add_edge("r", "d")
        result = simulate_vc_router(
            graph,
            (Demand("a", "d", 5), Demand("b", "d", 5)),
            VCRouterConfig(
                input_buffer_depth=2,
                virtual_channels=2,
                link_latency_cycles=1,
                router_latency_cycles=0,
                credit_return_latency_cycles=2,
                buffer_allocation_mode="router_wide",
                shared_buffer_minimum_per_vc=1,
            ),
        )
        self.assertEqual(result["delivered_flits"], 10)
        self.assertEqual(result["credits_reserved"], result["credits_returned"])
        self.assertEqual(result["outstanding_credits"], 0)
        self.assertEqual(result["router_wide_router_count"], 4)
        self.assertEqual(result["router_wide_total_capacity_slots"], 24)
        self.assertEqual(result["router_wide_free_slots_at_completion"], 24)
        self.assertEqual(result["packet_flit_order"], "passed")
        self.assertEqual(result["credit_pipeline_invariant"], "passed")
        self.assertEqual(result["vc_ownership"], "all_released")

    def test_router_wide_pool_supports_immediate_credit_acknowledgement(self):
        graph = Topology("router-wide-immediate-credit")
        graph.add_edge("a", "b")
        result = simulate_vc_router(
            graph,
            (Demand("a", "b", 3),),
            VCRouterConfig(
                input_buffer_depth=1,
                virtual_channels=1,
                link_latency_cycles=0,
                router_latency_cycles=0,
                credit_return_latency_cycles=0,
                buffer_allocation_mode="router_wide",
            ),
        )
        self.assertEqual(result["delivered_flits"], 3)
        self.assertEqual(result["credits_reserved"], result["credits_returned"])
        self.assertEqual(result["router_wide_free_slots_at_completion"], 2)


    def test_router_wide_pool_borrows_idle_input_port_capacity_at_equal_total_budget(self):
        graph = Topology("router-wide-cross-port-borrowing")
        for left, right in (
            ("a", "r"), ("b", "r"), ("x", "r"),
            ("r", "d"), ("y", "d"), ("z", "d"),
        ):
            graph.add_edge(left, right)
        demand = (Demand("a", "d", 16),)
        common = dict(
            input_buffer_depth=2,
            virtual_channels=2,
            link_latency_cycles=3,
            router_latency_cycles=0,
            credit_return_latency_cycles=3,
            shared_buffer_minimum_per_vc=1,
        )
        results = {
            mode: simulate_vc_router(
                graph,
                demand,
                VCRouterConfig(
                    **common,
                    buffer_allocation_mode=mode,
                    buffer_bank_count=1 if mode == "router_wide" else 2,
                ),
            )
            for mode in ("fixed", "shared", "banked", "router_wide")
        }
        directed_edge_count = sum(len(graph.adjacency[node]) for node in graph.nodes)
        equal_network_capacity = (
            directed_edge_count * common["input_buffer_depth"] * common["virtual_channels"]
        )
        wide = results["router_wide"]
        self.assertEqual(wide["router_wide_total_capacity_slots"], equal_network_capacity)
        self.assertEqual(wide["router_wide_free_slots_at_completion"], equal_network_capacity)
        self.assertEqual(wide["delivered_flits"], 16)
        self.assertEqual(wide["credits_reserved"], wide["credits_returned"])
        self.assertEqual(wide["credit_pipeline_invariant"], "passed")
        self.assertGreater(
            wide["max_input_buffer_occupancy"],
            results["shared"]["max_input_buffer_occupancy"],
        )
        self.assertLess(
            wide["packets"][0]["completion_cycle"],
            results["shared"]["packets"][0]["completion_cycle"],
        )
        for result in results.values():
            self.assertEqual(result["delivered_flits"], 16)
            self.assertEqual(result["credits_reserved"], result["credits_returned"])
            self.assertEqual(result["credit_pipeline_invariant"], "passed")
        print("ROUTER_WIDE_CROSS_PORT_BENCHMARK", {
            mode: {
                "completion_cycle": result["packets"][0]["completion_cycle"],
                "max_vc_occupancy": result["max_input_buffer_occupancy"],
                "credit_stalls": result["credit_stalls"],
                "throughput_flits_per_cycle": result["throughput_flits_per_cycle"],
                "p95_packet_latency_cycles": result["packet_latency_p95_cycles"],
            }
            for mode, result in results.items()
        })



    def test_router_wide_dynamic_multi_bank_placement_avoids_single_bank_conflicts(self):
        graph = Topology("router-wide-dynamic-multibank")
        for left, right in (("a", "r"), ("c", "r"), ("r", "x"), ("r", "y")):
            graph.add_edge(left, right)
        demands = (Demand("a", "x", 8), Demand("c", "y", 8))
        result = simulate_vc_router(
            graph,
            demands,
            VCRouterConfig(
                input_buffer_depth=2,
                virtual_channels=2,
                link_latency_cycles=2,
                router_latency_cycles=0,
                credit_return_latency_cycles=2,
                buffer_allocation_mode="router_wide",
                buffer_bank_count=2,
                buffer_bank_read_ports=1,
                buffer_bank_write_ports=1,
                shared_buffer_minimum_per_vc=1,
            ),
        )
        self.assertEqual(result["delivered_flits"], 16)
        self.assertGreaterEqual(result["router_wide_bank_counts"]["r"], 2)
        self.assertEqual(result["bank_read_stalls"], 0)
        self.assertEqual(result["bank_write_stalls"], 0)
        self.assertEqual(result["credits_reserved"], result["credits_returned"])
        self.assertEqual(result["router_wide_free_slots_at_completion"],
                         result["router_wide_total_capacity_slots"])

    def test_router_wide_multi_flow_output_fairness_is_preserved(self):
        graph = Topology("router-wide-two-flow-fairness")
        graph.add_edge("a", "r")
        graph.add_edge("b", "r")
        graph.add_edge("r", "d")
        result = simulate_vc_router(
            graph,
            (Demand("a", "d", 8), Demand("b", "d", 8)),
            VCRouterConfig(
                input_buffer_depth=2,
                virtual_channels=2,
                link_latency_cycles=0,
                router_latency_cycles=0,
                credit_return_latency_cycles=0,
                buffer_allocation_mode="router_wide",
                shared_buffer_minimum_per_vc=1,
            ),
        )
        fairness = result["output_fairness"]["r->d"]
        self.assertEqual(result["delivered_flits"], 16)
        self.assertEqual(fairness["jains_index"], 1.0)
        self.assertEqual(sorted(fairness["input_grants"].values()), [8, 8])
        self.assertEqual(result["credits_reserved"], result["credits_returned"])
        self.assertEqual(result["router_wide_free_slots_at_completion"],
                         result["router_wide_total_capacity_slots"])

    def test_router_wide_single_bank_read_write_port_contention_is_visible(self):
        graph = Topology("router-wide-bank-port-contention")
        for left, right in (("a", "r"), ("c", "r"), ("r", "x"), ("r", "y")):
            graph.add_edge(left, right)
        demands = (Demand("a", "x", 8), Demand("c", "y", 8))
        common = dict(
            input_buffer_depth=2,
            virtual_channels=2,
            link_latency_cycles=2,
            router_latency_cycles=0,
            credit_return_latency_cycles=2,
            buffer_allocation_mode="router_wide",
            buffer_bank_count=1,
            shared_buffer_minimum_per_vc=1,
        )
        narrow = simulate_vc_router(
            graph, demands,
            VCRouterConfig(**common, buffer_bank_read_ports=1, buffer_bank_write_ports=1),
        )
        wider = simulate_vc_router(
            graph, demands,
            VCRouterConfig(**common, buffer_bank_read_ports=2, buffer_bank_write_ports=2),
        )
        self.assertGreater(narrow["bank_read_stalls"], 0)
        self.assertGreater(narrow["bank_write_stalls"], 0)
        self.assertEqual(wider["bank_read_stalls"], 0)
        self.assertEqual(wider["bank_write_stalls"], 0)
        for result in (narrow, wider):
            self.assertEqual(result["delivered_flits"], 16)
            self.assertEqual(result["credits_reserved"], result["credits_returned"])
            self.assertEqual(result["credit_pipeline_invariant"], "passed")
            self.assertEqual(result["router_wide_free_slots_at_completion"],
                             result["router_wide_total_capacity_slots"])


    def test_router_wide_bank_mapping_policies_expose_port_conflicts(self):
        graph = Topology("router-wide-bank-mapping-policies")
        for left, right in (("a", "r"), ("b", "r"), ("r", "x"), ("r", "y")):
            graph.add_edge(left, right)
        demands = (Demand("a", "x", 8), Demand("b", "y", 8))
        common = dict(
            input_buffer_depth=2,
            virtual_channels=2,
            link_latency_cycles=2,
            router_latency_cycles=0,
            credit_return_latency_cycles=2,
            buffer_allocation_mode="router_wide",
            buffer_bank_count=2,
            buffer_bank_read_ports=1,
            buffer_bank_write_ports=1,
            shared_buffer_minimum_per_vc=1,
        )
        results = {
            mapping: simulate_vc_router(
                graph, demands,
                VCRouterConfig(**common, router_wide_bank_mapping=mapping),
            )
            for mapping in ("dynamic", "port_local", "vc_interleaved", "xor")
        }
        for result in results.values():
            self.assertEqual(result["delivered_flits"], 16)
            self.assertEqual(result["credits_reserved"], result["credits_returned"])
            self.assertEqual(result["router_wide_free_slots_at_completion"],
                             result["router_wide_total_capacity_slots"])
        self.assertEqual(results["dynamic"]["bank_write_stalls"], 0)
        self.assertEqual(results["dynamic"]["bank_read_stalls"], 0)
        self.assertGreater(results["vc_interleaved"]["bank_write_stalls"], 0)
        self.assertGreater(results["vc_interleaved"]["bank_read_stalls"], 0)
        self.assertEqual(results["port_local"]["bank_write_stalls"], 0)
        self.assertEqual(results["xor"]["bank_write_stalls"], 0)

    def test_router_wide_bank_mapping_rejects_unknown_policy(self):
        with self.assertRaises(ValueError):
            VCRouterConfig(
                buffer_allocation_mode="router_wide",
                router_wide_bank_mapping="random",
            )

    def test_invalid_buffer_allocation_mode_and_guarantee_are_rejected(self):
        with self.assertRaises(ValueError):
            VCRouterConfig(buffer_allocation_mode="unbounded")
        with self.assertRaises(ValueError):
            VCRouterConfig(input_buffer_depth=2, shared_buffer_minimum_per_vc=3)
        with self.assertRaises(ValueError):
            VCRouterConfig(shared_buffer_minimum_per_vc=-1)


    def test_banked_pool_shares_within_bank_without_cross_bank_borrowing(self):
        graph = Topology("banked-buffer-isolation")
        graph.add_edge("a", "b")
        demand = (Demand("a", "b", 16),)
        common = dict(
            input_buffer_depth=2,
            virtual_channels=4,
            link_latency_cycles=4,
            router_latency_cycles=0,
            credit_return_latency_cycles=4,
            shared_buffer_minimum_per_vc=1,
        )
        fixed = simulate_vc_router(
            graph, demand, VCRouterConfig(**common, buffer_allocation_mode="fixed")
        )
        banked = simulate_vc_router(
            graph, demand, VCRouterConfig(
                **common, buffer_allocation_mode="banked", buffer_bank_count=2
            )
        )
        shared = simulate_vc_router(
            graph, demand, VCRouterConfig(**common, buffer_allocation_mode="shared")
        )
        self.assertEqual(fixed["buffer_capacity_slots_per_directed_link"], 8)
        self.assertEqual(banked["buffer_capacity_slots_per_directed_link"], 8)
        self.assertEqual(shared["buffer_capacity_slots_per_directed_link"], 8)
        self.assertGreater(banked["max_input_buffer_occupancy"], 2)
        self.assertLessEqual(banked["max_input_buffer_occupancy"], 4)
        self.assertLess(banked["credit_stalls"], fixed["credit_stalls"])
        self.assertEqual(banked["buffer_bank_count"], 2)
        self.assertEqual(banked["credits_reserved"], banked["credits_returned"])
        self.assertEqual(banked["credit_pipeline_invariant"], "passed")
        self.assertEqual(shared["credits_reserved"], shared["credits_returned"])

    def test_invalid_bank_count_is_rejected(self):
        with self.assertRaises(ValueError):
            VCRouterConfig(2, 2, buffer_allocation_mode="banked", buffer_bank_count=3)
        with self.assertRaises(ValueError):
            VCRouterConfig(2, 2, buffer_allocation_mode="banked", buffer_bank_count=0)

    def test_negative_credit_return_latency_is_rejected(self):
        with self.assertRaises(ValueError):
            VCRouterConfig(1, 1, 0, 0, -1)

    def test_empty_workload(self):
        result = simulate_vc_router(ring(3), ())
        self.assertEqual(result["delivered_flits"], 0)
        self.assertEqual(result["makespan_cycles"], 0)
        self.assertEqual(result["vc_ownership"], "all_released")

    def test_invalid_configuration_and_horizon(self):
        with self.assertRaises(ValueError):
            VCRouterConfig(0, 1, 0, 0)
        with self.assertRaises(ValueError):
            VCRouterConfig(1, 0, 0, 0)
        with self.assertRaises(ValueError):
            simulate_vc_router(ring(3), (), max_cycles=0)


    def test_bank_write_ports_expose_simultaneous_arrival_contention(self):
        graph = Topology("bank-write-contention")
        graph.add_edge("a", "b")
        graph.add_edge("c", "b")
        graph.add_edge("b", "x")
        graph.add_edge("b", "y")
        demands = (Demand("a", "x", 8), Demand("c", "y", 8))
        common = dict(input_buffer_depth=4, virtual_channels=2,
                      link_latency_cycles=2, router_latency_cycles=0,
                      credit_return_latency_cycles=2, buffer_bank_read_ports=2,
                      buffer_bank_write_ports=1)
        one_bank = simulate_vc_router(graph, demands, VCRouterConfig(
            **common, buffer_allocation_mode="banked", buffer_bank_count=1,
            shared_buffer_minimum_per_vc=1))
        two_banks = simulate_vc_router(graph, demands, VCRouterConfig(
            **common, buffer_allocation_mode="banked", buffer_bank_count=2,
            shared_buffer_minimum_per_vc=1))
        self.assertGreater(one_bank["bank_write_stalls"], 0)
        self.assertEqual(two_banks["bank_write_stalls"], 0)
        self.assertEqual(one_bank["delivered_flits"], 16)
        self.assertEqual(two_banks["delivered_flits"], 16)
        self.assertEqual(one_bank["credits_reserved"], one_bank["credits_returned"])
        self.assertEqual(two_banks["credits_reserved"], two_banks["credits_returned"])
        self.assertEqual(one_bank["credit_pipeline_invariant"], "passed")
        self.assertEqual(two_banks["credit_pipeline_invariant"], "passed")
        self.assertEqual(one_bank["packet_flit_order"], "passed")
        self.assertEqual(two_banks["packet_flit_order"], "passed")

    def test_invalid_bank_write_port_count_is_rejected(self):
        with self.assertRaises(ValueError):
            VCRouterConfig(buffer_bank_write_ports=0)

    def test_invalid_bank_read_port_count_is_rejected(self):
        with self.assertRaises(ValueError):
            VCRouterConfig(
                2, 2, buffer_allocation_mode="banked",
                buffer_bank_count=2, buffer_bank_read_ports=0,
            )


if __name__ == "__main__":
    unittest.main()
