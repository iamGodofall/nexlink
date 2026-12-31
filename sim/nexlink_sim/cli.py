# SPDX-License-Identifier: Apache-2.0
"""Command-line entry point for reproducible NEXLINK toy experiments."""
from __future__ import annotations

import argparse
import json
from .simulator import SimulationConfig, simulate
from .flit_simulator import FlitSimulationConfig, simulate_flit_pipeline
from .topology import fully_connected, mesh, ring
from .traffic import all_to_all, permutation
from .deadlock import analyze_shortest_path_routing
from .deadlock_analysis import analyze_minimal_routing_dependencies
from .buffered_simulator import BufferedSimulationConfig, simulate_finite_buffers
from .vc_router_simulator import VCRouterConfig, simulate_vc_router


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a deterministic NEXLINK network experiment.")
    parser.add_argument("--model", choices=("store-forward", "flit-pipeline", "finite-buffer", "vc-router"), default="store-forward")
    parser.add_argument("--analyze-dependencies", action="store_true", help="include channel-dependency cycle analysis for generated routes")
    parser.add_argument("--analyze-adaptive-dependencies", action="store_true", help="analyze the union channel-dependency graph for all minimal adaptive-routing turns")
    parser.add_argument("--link-latency", type=int, default=1, help="propagation cycles per hop")
    parser.add_argument("--buffer-depth", type=int, default=4, help="receiver input slots per virtual channel")
    parser.add_argument("--virtual-channels", type=int, default=2, help="vc-router model: downstream virtual channels per directed link")
    parser.add_argument("--buffer-allocation-mode", choices=("fixed", "shared", "banked", "router_wide"), default="fixed", help="vc-router receiver-buffer allocation policy")
    parser.add_argument("--buffer-bank-count", type=int, default=2, help="bank count for banked per-link or router-wide mode")
    parser.add_argument("--router-wide-bank-mapping", choices=("dynamic", "port_local", "vc_interleaved", "xor"), default="dynamic", help="router-wide slot-to-bank placement policy")
    parser.add_argument("--arbitration-policy", choices=("round_robin", "oldest_ready", "longest_wait"), default="round_robin", help="vc-router output arbitration policy")
    parser.add_argument("--shared-buffer-minimum-per-vc", type=int, default=1, help="protected minimum slots per input VC requester")
    parser.add_argument("--topology", choices=("ring", "mesh", "torus", "fully-connected"), default="ring")
    parser.add_argument("--nodes", type=int, default=4, help="node count (ring/fully-connected) or square side (mesh/torus)")
    parser.add_argument("--traffic", choices=("all-to-all", "permutation"), default="all-to-all")
    parser.add_argument("--flits", type=int, default=4, help="flits per packet")
    parser.add_argument("--link-rate", type=int, default=1, help="flits per cycle per directed link")
    parser.add_argument("--router-latency", type=int, default=1, help="cycles between completed hops")
    parser.add_argument("--credit-return-latency", type=int, default=0, help="vc-router reverse-credit propagation cycles")
    args = parser.parse_args()

    if args.nodes < 2:
        parser.error("--nodes must be at least 2")
    if args.flits < 1 or args.link_rate < 1 or args.router_latency < 0 or args.link_latency < 0 or args.credit_return_latency < 0 or args.buffer_depth < 1 or args.virtual_channels < 1:
        parser.error("--flits and --link-rate must be positive; buffer depth must be positive; forward, router, and credit-return latencies cannot be negative")
    if args.model == "flit-pipeline" and args.link_rate != 1:
        parser.error("flit-pipeline currently models exactly one flit per cycle per directed link")

    if args.topology == "ring":
        graph = ring(args.nodes)
    elif args.topology == "fully-connected":
        graph = fully_connected(args.nodes)
    else:
        graph = mesh(args.nodes, args.nodes, wrap=args.topology == "torus")

    if args.traffic == "all-to-all":
        workload = all_to_all(graph.nodes, args.flits)
    else:
        workload = permutation(graph.nodes, flits=args.flits)

    if args.model == "store-forward":
        result = simulate(graph, workload, SimulationConfig(args.link_rate, args.router_latency))
    elif args.model == "flit-pipeline":
        if args.link_rate != 1:
            parser.error("flit-pipeline currently models exactly one flit per cycle per directed link")
        result = simulate_flit_pipeline(
            graph,
            workload,
            FlitSimulationConfig(args.link_latency, args.router_latency),
        )
    elif args.model == "finite-buffer":
        if args.link_rate != 1:
            parser.error("finite-buffer currently models exactly one flit per cycle per directed link")
        result = simulate_finite_buffers(
            graph,
            workload,
            BufferedSimulationConfig(args.buffer_depth, args.link_latency, args.router_latency),
        )
    else:
        if args.link_rate != 1:
            parser.error("vc-router currently models exactly one flit per cycle per directed link")
        result = simulate_vc_router(
            graph,
            workload,
            VCRouterConfig(
                args.buffer_depth,
                args.virtual_channels,
                args.link_latency,
                args.router_latency,
                args.credit_return_latency,
                buffer_allocation_mode=args.buffer_allocation_mode,
                buffer_bank_count=args.buffer_bank_count,
                router_wide_bank_mapping=args.router_wide_bank_mapping,
                shared_buffer_minimum_per_vc=args.shared_buffer_minimum_per_vc,
                arbitration_policy=args.arbitration_policy,
            ),
        )
    if args.analyze_dependencies:
        result["channel_dependency_analysis"] = analyze_shortest_path_routing(graph)
    if args.analyze_adaptive_dependencies:
        result["minimal_adaptive_channel_dependency_analysis"] = (
            analyze_minimal_routing_dependencies(graph)
        )
    result["experiment"] = {
        "topology": args.topology,
        "nodes": len(graph.nodes),
        "traffic": args.traffic,
        "model": args.model,
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
