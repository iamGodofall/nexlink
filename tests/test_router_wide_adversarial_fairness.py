# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.topology import Topology
from nexlink_sim.traffic import Demand
from nexlink_sim.vc_router_simulator import VCRouterConfig, simulate_vc_router


class RouterWideAdversarialFairnessTests(unittest.TestCase):
    def test_unequal_persistent_incast_flows_all_receive_their_offered_service(self):
        graph = Topology("router-wide-unequal-persistent-incast")
        for source in ("a", "b", "c", "d"):
            graph.add_edge(source, "r")
        graph.add_edge("r", "sink")

        # Long-lived, unequal backlogs with staggered arrivals. Each source
        # remains a distinct input contender until its own packet drains.
        demands = (
            Demand("a", "sink", 64, release_cycle=0),
            Demand("b", "sink", 32, release_cycle=0),
            Demand("c", "sink", 16, release_cycle=4),
            Demand("d", "sink", 8, release_cycle=8),
        )
        offered = {"a": 64, "b": 32, "c": 16, "d": 8}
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

        # Challenge round-robin with oldest-ready-first while keeping every
        # buffer, bank, link and traffic parameter identical.
        for allocation_name, base_config in list(configurations.items()):
            if allocation_name == "router_wide:dynamic":
                configurations["router_wide:dynamic:oldest_ready"] = VCRouterConfig(
                    **{
                        **base_config.__dict__,
                        "arbitration_policy": "oldest_ready",
                    }
                )
                configurations["router_wide:dynamic:longest_wait"] = VCRouterConfig(
                    **{
                        **base_config.__dict__,
                        "arbitration_policy": "longest_wait",
                    }
                )

        policy_metrics = {}
        for name, config in configurations.items():
            with self.subTest(policy=name):
                result = simulate_vc_router(graph, demands, config)
                self.assertEqual(result["delivered_flits"], sum(offered.values()))
                self.assertEqual(result["packet_flit_order"], "passed")
                self.assertEqual(result["credit_conservation"], "passed")
                self.assertEqual(result["credit_pipeline_invariant"], "passed")
                self.assertEqual(result["outstanding_credits"], 0)
                self.assertEqual(result["vc_ownership"], "all_released")
                fairness = result["output_fairness"]["r->sink"]
                policy_metrics[name] = {
                    "makespan_cycles": result["makespan_cycles"],
                    "throughput_flits_per_cycle": result["throughput_flits_per_cycle"],
                    "bank_write_stalls": result["bank_write_stalls"],
                    "max_intergrant_gap_cycles": fairness["max_intergrant_gap_cycles"],
                    "max_consecutive_eligible_wait_cycles": fairness["max_consecutive_eligible_wait_cycles"],
                    "grant_cycles_by_input": fairness["grant_cycles_by_input"],
                }
                grants = fairness["input_grants"]
                self.assertGreater(fairness["max_intergrant_gap_cycles"], 0)
                self.assertGreaterEqual(fairness["max_consecutive_eligible_wait_cycles"], 0)
                self.assertTrue(all(
                    value >= 0 for value in fairness["max_eligible_wait_by_input"].values()
                ))
                self.assertEqual(
                    set(fairness["max_eligible_wait_by_input"]), set(grants)
                )
                self.assertEqual(
                    set(fairness["grant_cycles_by_input"]), set(grants)
                )
                self.assertEqual(
                    set(fairness["eligible_cycles_by_input"]), set(grants)
                )
                self.assertEqual(
                    set(fairness["service_outcome_cycles_by_input"]), set(grants)
                )
                for contender, eligible_cycles in fairness["eligible_cycles_by_input"].items():
                    outcomes = fairness["service_outcome_cycles_by_input"][contender]
                    self.assertEqual(sum(outcomes.values()), eligible_cycles)
                    self.assertGreater(eligible_cycles, 0)
                    self.assertGreaterEqual(outcomes.get("granted", 0), 0)
                    self.assertTrue(set(outcomes).issubset({
                        "bank_read_port",
                        "downstream_vc_unavailable",
                        "downstream_credit_or_buffer_capacity",
                        "granted",
                        "not_examined_after_grant",
                    }))
                by_source = {source: 0 for source in offered}
                for input_key, count in grants.items():
                    source = input_key.split(":")[1]
                    by_source[source] += count
                self.assertEqual(by_source, offered)
                if name.startswith("router_wide:"):
                    self.assertEqual(
                        result["router_wide_free_slots_at_completion"],
                        result["router_wide_total_capacity_slots"],
                    )
                print("ROUTER_WIDE_UNEQUAL_INCAST_FAIRNESS", name, {
                    "makespan_cycles": result["makespan_cycles"],
                    "throughput_flits_per_cycle": result["throughput_flits_per_cycle"],
                    "offered_flits": offered,
                    "output_grants_by_source": by_source,
                    "grant_cycles_by_input": fairness["grant_cycles_by_input"],
                    "max_intergrant_gap_cycles": fairness["max_intergrant_gap_cycles"],
                    "max_consecutive_eligible_wait_cycles": fairness["max_consecutive_eligible_wait_cycles"],
                    "eligible_wait_by_input": fairness["max_eligible_wait_by_input"],
                    "service_outcomes_by_input": fairness["service_outcome_cycles_by_input"],
                    "arbitration_policy": result["config"]["arbitration"],
                    "credit_stalls": result["credit_stalls"],
                    "bank_read_stalls": result["bank_read_stalls"],
                    "bank_write_stalls": result["bank_write_stalls"],
                })

        # Keep a deterministic counterexample to the assumption that
        # oldest-ready priority necessarily improves fairness.
        rr = policy_metrics["router_wide:dynamic"]
        oldest = policy_metrics["router_wide:dynamic:oldest_ready"]
        self.assertEqual(oldest["makespan_cycles"], rr["makespan_cycles"])
        self.assertGreater(oldest["max_intergrant_gap_cycles"], rr["max_intergrant_gap_cycles"])
        self.assertGreater(
            oldest["max_consecutive_eligible_wait_cycles"],
            rr["max_consecutive_eligible_wait_cycles"],
        )

        # In this exact workload, longest-wait preserves RR's observed service
        # gaps and makespan while reducing bank-write contention. This is a
        # workload-specific regression guard, not a general scheduler theorem.
        longest = policy_metrics["router_wide:dynamic:longest_wait"]
        self.assertEqual(longest["makespan_cycles"], rr["makespan_cycles"])
        self.assertEqual(
            longest["throughput_flits_per_cycle"],
            rr["throughput_flits_per_cycle"],
        )
        self.assertEqual(
            longest["max_intergrant_gap_cycles"],
            rr["max_intergrant_gap_cycles"],
        )
        self.assertEqual(
            longest["max_consecutive_eligible_wait_cycles"],
            rr["max_consecutive_eligible_wait_cycles"],
        )
        self.assertLess(longest["bank_write_stalls"], rr["bank_write_stalls"])


    def test_arbitration_policies_across_distinct_contention_regimes(self):
        graph = Topology("router-wide-arbitration-regime-matrix")
        for source in ("a", "b", "c", "d"):
            graph.add_edge(source, "r")
        graph.add_edge("r", "sink")

        # Each case changes the offered-load shape. The policy comparison
        # within a case keeps topology, traffic, buffer capacity and timing
        # identical; cases deliberately vary bank service constraints too.
        cases = (
            {
                "name": "equal_simultaneous",
                "demands": tuple(Demand(s, "sink", 12, release_cycle=0)
                                 for s in ("a", "b", "c", "d")),
                "offered": {"a": 12, "b": 12, "c": 12, "d": 12},
                "banks": 4, "read_ports": 1, "write_ports": 1,
                "link_latency": 1, "credit_latency": 1,
            },
            {
                "name": "severe_size_skew",
                "demands": (
                    Demand("a", "sink", 48, release_cycle=0),
                    Demand("b", "sink", 4, release_cycle=0),
                    Demand("c", "sink", 4, release_cycle=0),
                    Demand("d", "sink", 4, release_cycle=0),
                ),
                "offered": {"a": 48, "b": 4, "c": 4, "d": 4},
                "banks": 2, "read_ports": 1, "write_ports": 1,
                "link_latency": 2, "credit_latency": 2,
            },
            {
                "name": "staggered_bursts",
                "demands": (
                    Demand("a", "sink", 20, release_cycle=0),
                    Demand("b", "sink", 12, release_cycle=2),
                    Demand("c", "sink", 8, release_cycle=2),
                    Demand("d", "sink", 4, release_cycle=9),
                ),
                "offered": {"a": 20, "b": 12, "c": 8, "d": 4},
                "banks": 4, "read_ports": 2, "write_ports": 1,
                "link_latency": 1, "credit_latency": 3,
            },
            {
                "name": "late_competing_wave",
                "demands": tuple(Demand(s, "sink", 10, release_cycle=release)
                                 for s, release in zip(("a", "b", "c", "d"), (0, 5, 10, 15))),
                "offered": {"a": 10, "b": 10, "c": 10, "d": 10},
                "banks": 2, "read_ports": 2, "write_ports": 2,
                "link_latency": 3, "credit_latency": 1,
            },
        )
        policies = ("round_robin", "oldest_ready", "longest_wait")
        for case in cases:
            for policy in policies:
                with self.subTest(case=case["name"], arbitration=policy):
                    config = VCRouterConfig(
                        input_buffer_depth=4,
                        virtual_channels=4,
                        link_latency_cycles=case["link_latency"],
                        router_latency_cycles=0,
                        credit_return_latency_cycles=case["credit_latency"],
                        buffer_allocation_mode="router_wide",
                        shared_buffer_minimum_per_vc=1,
                        buffer_bank_count=case["banks"],
                        router_wide_bank_mapping="dynamic",
                        buffer_bank_read_ports=case["read_ports"],
                        buffer_bank_write_ports=case["write_ports"],
                        arbitration_policy=policy,
                    )
                    result = simulate_vc_router(graph, case["demands"], config)
                    self.assertEqual(result["delivered_flits"], sum(case["offered"].values()))
                    self.assertEqual(result["packet_flit_order"], "passed")
                    self.assertEqual(result["credit_conservation"], "passed")
                    self.assertEqual(result["credit_pipeline_invariant"], "passed")
                    self.assertEqual(result["outstanding_credits"], 0)
                    self.assertEqual(result["vc_ownership"], "all_released")
                    self.assertEqual(
                        result["router_wide_free_slots_at_completion"],
                        result["router_wide_total_capacity_slots"],
                    )
                    fairness = result["output_fairness"]["r->sink"]
                    by_source = {source: 0 for source in case["offered"]}
                    for input_key, grants in fairness["input_grants"].items():
                        by_source[input_key.split(":")[1]] += grants
                    self.assertEqual(by_source, case["offered"])
                    for contender, eligible in fairness["eligible_cycles_by_input"].items():
                        outcomes = fairness["service_outcome_cycles_by_input"][contender]
                        self.assertEqual(sum(outcomes.values()), eligible)
                    print("NEXLINK_ARBITRATION_REGIME", case["name"], policy, {
                        "makespan_cycles": result["makespan_cycles"],
                        "throughput_flits_per_cycle": result["throughput_flits_per_cycle"],
                        "max_intergrant_gap_cycles": fairness["max_intergrant_gap_cycles"],
                        "max_eligible_wait_cycles": fairness["max_consecutive_eligible_wait_cycles"],
                        "bank_read_stalls": result["bank_read_stalls"],
                        "bank_write_stalls": result["bank_write_stalls"],
                        "credit_stalls": result["credit_stalls"],
                    })



if __name__ == "__main__":
    unittest.main()
