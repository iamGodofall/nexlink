# SPDX-License-Identifier: Apache-2.0
"""Integrated finite-buffer virtual-channel wormhole router model.

Research model: fixed deterministic shortest paths, per-directed-link VC pools,
per-VC downstream credits, packet head/body/tail leases, one-flit/cycle output
service, and round-robin input-VC arbitration per output. This is not RTL and
does not model a pipelined allocator/crossbar, physical link errors, or clocks.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from math import ceil

from .router_wide_buffer_pool import RouterWideBufferPool
from .router_wide_pipeline import RouterWidePipelineLedger, SlotToken
from .topology import Topology
from .traffic import Demand


@dataclass(frozen=True)
class VCRouterConfig:
    input_buffer_depth: int = 4
    virtual_channels: int = 2
    link_latency_cycles: int = 1
    router_latency_cycles: int = 1
    credit_return_latency_cycles: int = 0
    buffer_allocation_mode: str = "fixed"
    shared_buffer_minimum_per_vc: int = 1
    buffer_bank_count: int = 2
    router_wide_bank_mapping: str = "dynamic"
    buffer_bank_read_ports: int = 1
    buffer_bank_write_ports: int = 1
    arbitration_policy: str = "round_robin"

    def __post_init__(self) -> None:
        if self.input_buffer_depth < 1 or self.virtual_channels < 1:
            raise ValueError("buffer depth and virtual_channels must be positive")
        if min(self.link_latency_cycles, self.router_latency_cycles,
               self.credit_return_latency_cycles) < 0:
            raise ValueError("latencies cannot be negative")
        if self.arbitration_policy not in {"round_robin", "oldest_ready", "longest_wait"}:
            raise ValueError("arbitration_policy must be round_robin, oldest_ready, or longest_wait")
        if self.buffer_allocation_mode not in {"fixed", "shared", "banked", "router_wide"}:
            raise ValueError("buffer_allocation_mode must be fixed, shared, banked, or router_wide")
        if self.buffer_allocation_mode == "banked" and (
                not isinstance(self.buffer_bank_count, int)
                or isinstance(self.buffer_bank_count, bool)
                or self.buffer_bank_count < 1
                or self.buffer_bank_count > self.virtual_channels):
            raise ValueError("buffer_bank_count must be an integer in [1, virtual_channels]")
        if self.buffer_allocation_mode == "router_wide" and (
                not isinstance(self.buffer_bank_count, int)
                or isinstance(self.buffer_bank_count, bool)
                or self.buffer_bank_count < 1):
            raise ValueError("router-wide buffer_bank_count must be a positive integer")
        if self.buffer_allocation_mode == "router_wide" and self.router_wide_bank_mapping not in {
                "dynamic", "port_local", "vc_interleaved", "xor"}:
            raise ValueError("unsupported router-wide bank mapping")
        if (not isinstance(self.buffer_bank_read_ports, int)
                or isinstance(self.buffer_bank_read_ports, bool)
                or self.buffer_bank_read_ports < 1):
            raise ValueError("buffer_bank_read_ports must be a positive integer")
        if (not isinstance(self.buffer_bank_write_ports, int)
                or isinstance(self.buffer_bank_write_ports, bool)
                or self.buffer_bank_write_ports < 1):
            raise ValueError("buffer_bank_write_ports must be a positive integer")
        if (not isinstance(self.shared_buffer_minimum_per_vc, int)
                or isinstance(self.shared_buffer_minimum_per_vc, bool)
                or self.shared_buffer_minimum_per_vc < 0
                or self.shared_buffer_minimum_per_vc > self.input_buffer_depth):
            raise ValueError("shared_buffer_minimum_per_vc must be an integer in [0, input_buffer_depth]")
        if self.buffer_allocation_mode in {"shared", "banked"}:
            bank_count = 1 if self.buffer_allocation_mode == "shared" else self.buffer_bank_count
            total_capacity = self.input_buffer_depth * self.virtual_channels
            for bank in range(bank_count):
                members = sum(1 for vc in range(self.virtual_channels) if vc % bank_count == bank)
                bank_capacity = total_capacity // bank_count + (1 if bank < total_capacity % bank_count else 0)
                if self.shared_buffer_minimum_per_vc * members > bank_capacity:
                    raise ValueError("VC guarantees exceed capacity in at least one buffer bank")


def _assert_credit_pipeline_invariants(
    edges: tuple[tuple[str, str], ...],
    vc_count: int,
    occupancy: dict,
    owners: dict,
    queues: dict,
    events: list[tuple],
    credit_events: list[tuple] | None = None,
) -> None:
    """Check sender reservations against forward, receiver, and reverse stages.

    Credit events are reverse-path tokens. They consume sender reservations
    until arrival, but do not retain packet VC ownership after tail consumption.
    """
    forward_counts: dict[tuple[tuple[str, str], int], int] = defaultdict(int)
    active_packets: dict[tuple[tuple[str, str], int], set[int]] = defaultdict(set)

    for event in events:
        _, _, edge, vc, flit = event
        key = (edge, vc)
        forward_counts[key] += 1
        active_packets[key].add(flit[0])

    reverse_counts: dict[tuple[tuple[str, str], int], int] = defaultdict(int)
    for event in credit_events or ():
        _, _, edge, vc, *_ = event
        reverse_counts[(edge, vc)] += 1

    receiver_counts: dict[tuple[tuple[str, str], int], int] = defaultdict(int)
    for input_key, queue in queues.items():
        if input_key[1] == "LOCAL":
            continue
        incoming_edge = (input_key[1], input_key[0])
        key = (incoming_edge, input_key[2])
        receiver_counts[key] += len(queue)
        active_packets[key].update(flit[0] for flit in queue)

    for edge in edges:
        for vc in range(vc_count):
            key = (edge, vc)
            observed = forward_counts[key] + receiver_counts[key] + reverse_counts[key]
            tracked = occupancy.get(key, 0)
            if tracked != observed:
                raise RuntimeError(
                    "per-VC credit pipeline mismatch: "
                    f"edge={edge}, vc={vc}, reserved={tracked}, "
                    f"forward={forward_counts[key]}, receiver={receiver_counts[key]}, "
                    f"reverse={reverse_counts[key]}"
                )
            packets = active_packets[key]
            if len(packets) > 1:
                raise RuntimeError(
                    f"multiple packets occupy one VC pipeline: edge={edge}, vc={vc}"
                )
            if packets and owners.get(key) != next(iter(packets)):
                raise RuntimeError(
                    f"VC owner does not match in-flight packet: edge={edge}, vc={vc}"
                )


def simulate_vc_router(
    topology: Topology,
    demands: tuple[Demand, ...],
    config: VCRouterConfig = VCRouterConfig(),
    max_cycles: int = 1_000_000,
    verify_credit_pipeline: bool = True,
) -> dict[str, object]:
    """Run fixed-route wormhole packets through finite per-VC input buffers.

    Demands are injected at their packet-specific release_cycle. Packet latency
    is measured from that release time. A packet acquires one downstream VC
    on HEAD and retains it through BODY.
    The VC becomes reusable when TAIL arrives at the downstream input (not
    merely when TAIL is launched). SINGLE packets acquire/release atomically
    at arrival. A credit is reserved at launch and returned when the receiver
    forwards or consumes the flit. Arbitration is round-robin per directed
    output across eligible input queues.
    """
    if max_cycles < 1:
        raise ValueError("max_cycles must be positive")

    # Flit tuple: packet, index, kind, route, hop, sequence, ready_cycle.
    queues: dict[tuple[str, str, int], deque] = defaultdict(deque)
    routes = [topology.shortest_path(d.source, d.destination) for d in demands]
    events: list[tuple[int, int, tuple[str, str], int, tuple]] = []
    credit_events: list[tuple[int, int, tuple[str, str], int]] = []
    serial = count()
    packet_done: dict[int, list[int]] = defaultdict(list)
    packet_flit_count = [d.flits for d in demands]
    total_flits = sum(packet_flit_count)
    delivered = 0
    next_flit_to_deliver = [0 for _ in demands]
    cycle = 0

    # Credits are per downstream input VC, addressed by directed edge + VC.
    occupancy: dict[tuple[tuple[str, str], int], int] = defaultdict(int)
    # Exclusive downstream VC ownership until the packet tail reaches receiver.
    owners: dict[tuple[tuple[str, str], int], int] = {}
    leases: dict[tuple[int, tuple[str, str]], int] = {}
    # Last winning input queue per directed output for round-robin arbitration.
    rr_last: dict[tuple[str, str], tuple[str, str, int] | None] = defaultdict(lambda: None)

    vc_allocations = 0
    vc_allocation_stalls = 0
    credit_stalls = 0
    link_transmissions = 0
    credits_reserved = 0
    credits_returned = 0
    max_occupancy = 0
    reverse_credit_events = 0
    max_reverse_credit_inflight = 0
    bank_read_stalls = 0
    bank_reads = 0
    bank_write_stalls = 0
    bank_writes = 0
    grants_by_output: dict[tuple[str, str], int] = defaultdict(int)
    grants_by_input_output: dict[tuple[tuple[str, str], tuple[str, str, int]], int] = defaultdict(int)
    grant_cycles_by_input_output: dict[tuple[tuple[str, str], tuple[str, str, int]], list[int]] = defaultdict(list)
    contenders_by_output: dict[tuple[str, str], set[tuple[str, str, int]]] = defaultdict(set)
    # Consecutive cycles in which an input queue is ready for this output
    # but does not receive its grant. Absence from the ready candidate set
    # resets the streak; bank/VC/credit blocking remains visible as waiting.
    eligible_wait_streaks: dict[tuple[tuple[str, str], tuple[str, str, int]], int] = defaultdict(int)
    max_eligible_wait_by_input: dict[tuple[tuple[str, str], tuple[str, str, int]], int] = defaultdict(int)
    eligible_cycles_by_input: dict[tuple[tuple[str, str], tuple[str, str, int]], int] = defaultdict(int)
    service_outcomes_by_input: dict[
        tuple[tuple[str, str], tuple[str, str, int]], dict[str, int]
    ] = defaultdict(lambda: defaultdict(int))
    packet_first_arrival: dict[int, int] = {}

    pending_packets = sorted((d.release_cycle, i) for i, d in enumerate(demands))
    next_pending = 0

    def inject_released_packets(now: int) -> None:
        nonlocal next_pending, delivered
        while next_pending < len(pending_packets) and pending_packets[next_pending][0] <= now:
            _, packet_id = pending_packets[next_pending]
            next_pending += 1
            demand = demands[packet_id]
            route = routes[packet_id]
            if len(route) == 1:
                packet_done[packet_id].extend([demand.release_cycle] * demand.flits)
                delivered += demand.flits
                next_flit_to_deliver[packet_id] = demand.flits
                continue
            for flit_index in range(demand.flits):
                kind = ("single" if demand.flits == 1 else
                        "head" if flit_index == 0 else
                        "tail" if flit_index == demand.flits - 1 else "body")
                queues[(demand.source, "LOCAL", packet_id)].append(
                    (packet_id, flit_index, kind, route, 0, next(serial), now)
                )

    directed_outputs = tuple(sorted(
        (src, dst) for src in topology.nodes for dst in topology.adjacency[src]
    ))
    incoming_edges_by_router = {
        node: tuple(sorted((neighbor, node) for neighbor in topology.nodes
                           if node in topology.adjacency[neighbor]))
        for node in topology.nodes
    }
    incoming_edge_index = {
        (node, edge): index
        for node, edges in incoming_edges_by_router.items()
        for index, edge in enumerate(edges)
    }
    router_wide_ledgers: dict[str, RouterWidePipelineLedger] = {}
    router_wide_tokens: dict[tuple[tuple[str, str], int, int, int], SlotToken] = {}
    router_wide_bank_counts: dict[str, int] = {}
    if config.buffer_allocation_mode == "router_wide":
        for router, incoming_edges in incoming_edges_by_router.items():
            requesters = tuple((edge[0], vc) for edge in incoming_edges for vc in range(config.virtual_channels))
            if not requesters:
                continue
            capacity = config.input_buffer_depth * len(requesters)
            bank_count = min(config.buffer_bank_count, capacity)
            bank_capacities = tuple(
                capacity // bank_count + (1 if bank < capacity % bank_count else 0)
                for bank in range(bank_count)
            )
            pool = RouterWideBufferPool(
                requesters=requesters, bank_capacities=bank_capacities,
                guarantees=(config.shared_buffer_minimum_per_vc,) * len(requesters),
                mapping=config.router_wide_bank_mapping,
            )
            router_wide_ledgers[router] = RouterWidePipelineLedger(pool, credit_depth=capacity)
            router_wide_bank_counts[router] = bank_count
    credit_pipeline_invariant_checks = 0

    def check_credit_pipeline() -> None:
        nonlocal credit_pipeline_invariant_checks
        if verify_credit_pipeline:
            _assert_credit_pipeline_invariants(
                directed_outputs, config.virtual_channels, occupancy, owners,
                queues, events, credit_events,
            )
            credit_pipeline_invariant_checks += 1

    def return_credit(edge: tuple[str, str], vc: int, token: SlotToken | None = None) -> None:
        nonlocal credits_returned, reverse_credit_events, max_reverse_credit_inflight
        key = (edge, vc)
        if occupancy[key] <= 0:
            raise RuntimeError("credit return underflow")
        if config.buffer_allocation_mode == "router_wide":
            if token is None:
                raise RuntimeError("router-wide credit return missing slot token")
            if config.credit_return_latency_cycles == 0:
                router_wide_ledgers[edge[1]].acknowledge_credit(token)
                occupancy[key] -= 1
                credits_returned += 1
                return
            else:
                heappush(credit_events, (cycle + config.credit_return_latency_cycles, next(serial), edge, vc, token))
                reverse_credit_events += 1
                max_reverse_credit_inflight = max(max_reverse_credit_inflight, len(credit_events))
                return
        elif config.credit_return_latency_cycles == 0:
            occupancy[key] -= 1
            credits_returned += 1
            return
        else:
            heappush(credit_events, (cycle + config.credit_return_latency_cycles, next(serial), edge, vc))
        reverse_credit_events += 1
        max_reverse_credit_inflight = max(
            max_reverse_credit_inflight, len(credit_events)
        )

    inject_released_packets(cycle)
    check_credit_pipeline()

    while delivered < total_flits:
        if cycle >= max_cycles:
            raise RuntimeError(
                f"VC-router simulation exceeded max_cycles={max_cycles}; "
                "possible routing deadlock or insufficient horizon"
            )

        inject_released_packets(cycle)

        # Reverse credits restore sender capacity only when their return event arrives.
        while credit_events and credit_events[0][0] <= cycle:
            credit_event = heappop(credit_events)
            _, _, edge, vc, *token_data = credit_event
            if config.buffer_allocation_mode == "router_wide":
                if len(token_data) != 1:
                    raise RuntimeError("router-wide reverse credit missing slot token")
                router_wide_ledgers[edge[1]].acknowledge_credit(token_data[0])
            occupancy[(edge, vc)] -= 1
            credits_returned += 1
            check_credit_pipeline()

        # Complete forward link traversals subject to receiver-bank write ports.
        bank_writes_this_cycle: dict[tuple[str, int], int] = defaultdict(int)
        blocked_forward_channels: set[tuple[tuple[str, str], int]] = set()
        while events and events[0][0] <= cycle:
            _, event_serial, edge, vc, flit = heappop(events)
            channel_key = (edge, vc)
            if channel_key in blocked_forward_channels:
                heappush(events, (cycle + 1, event_serial, edge, vc, flit))
                continue
            packet_id, flit_index, kind, route, hop, sequence_id, _ = flit
            destination = edge[1]
            wide_key = (edge, vc, packet_id, flit_index)
            wide_token = router_wide_tokens.get(wide_key)
            if config.buffer_allocation_mode == "router_wide" and wide_token is None:
                raise RuntimeError("router-wide forward arrival missing slot token")
            if hop == len(route) - 2:
                if config.buffer_allocation_mode == "router_wide":
                    router_wide_ledgers[destination].arrive(wide_token)
                if flit_index != next_flit_to_deliver[packet_id]:
                    raise RuntimeError(
                        "packet flit order violated: "
                        f"packet={packet_id}, expected={next_flit_to_deliver[packet_id]}, "
                        f"received={flit_index}"
                    )
                next_flit_to_deliver[packet_id] += 1
                delivered += 1
                packet_done[packet_id].append(cycle)
                packet_first_arrival.setdefault(packet_id, cycle)
                if config.buffer_allocation_mode == "router_wide":
                    router_wide_ledgers[destination].consume(wide_token)
                    del router_wide_tokens[wide_key]
                return_credit(edge, vc, wide_token)
                # A destination consumes the flit at arrival, so its tail
                # releases the VC immediately (there is no router input queue).
                if kind in ("tail", "single"):
                    owner_key = (edge, vc)
                    if owners.get(owner_key) != packet_id:
                        raise RuntimeError("VC ownership mismatch at destination consumption")
                    del owners[owner_key]
                    del leases[(packet_id, edge)]
            else:
                if config.buffer_allocation_mode == "fixed":
                    write_bank = incoming_edge_index[(destination, edge)] * config.virtual_channels + vc
                elif config.buffer_allocation_mode == "shared":
                    write_bank = 0
                elif config.buffer_allocation_mode == "router_wide":
                    write_bank = router_wide_ledgers[destination].pool.snapshot()[wide_token.slot_index].bank
                else:
                    write_bank = (incoming_edge_index[(destination, edge)] + vc) % config.buffer_bank_count
                write_key = (destination, write_bank)
                if bank_writes_this_cycle[write_key] >= config.buffer_bank_write_ports:
                    bank_write_stalls += 1
                    blocked_forward_channels.add(channel_key)
                    heappush(events, (cycle + 1, event_serial, edge, vc, flit))
                    continue
                bank_writes_this_cycle[write_key] += 1
                bank_writes += 1
                if config.buffer_allocation_mode == "router_wide":
                    router_wide_ledgers[destination].arrive(wide_token)
                input_key = (destination, edge[0], vc)
                queues[input_key].append(
                    (packet_id, flit_index, kind, route, hop + 1,
                     sequence_id, cycle + config.router_latency_cycles)
                )
            # The receiver still owns this VC while the tail is buffered.
            # Release occurs when the tail is consumed or forwarded below.
            check_credit_pipeline()

        # Input-buffer banks have a finite number of read ports per cycle.
        # LOCAL endpoint queues are deliberately outside this SRAM abstraction.
        bank_reads_this_cycle: dict[tuple[tuple[str, str], int], int] = defaultdict(int)

        # Each directed output gets at most one flit traversal per cycle.
        for edge in directed_outputs:
            src, dst = edge
            candidates: list[tuple[tuple[str, str, int], tuple]] = []
            for input_key, queue in queues.items():
                if not queue or input_key[0] != src:
                    continue
                flit = queue[0]
                packet_id, _, kind, route, hop, _, ready = flit
                if ready <= cycle and route[hop] == src and route[hop + 1] == dst:
                    candidates.append((input_key, flit))
            if not candidates:
                # A queue that is not ready for this output is not continuously
                # eligible; close its current waiting streak.
                for wait_key in [item for item in eligible_wait_streaks if item[0] == edge]:
                    eligible_wait_streaks[wait_key] = 0
                continue
            candidate_keys = {key for key, _ in candidates}
            contenders_by_output[edge].update(candidate_keys)
            for wait_key in [item for item in eligible_wait_streaks
                             if item[0] == edge and item[1] not in candidate_keys]:
                eligible_wait_streaks[wait_key] = 0

            # Round-robin among currently eligible input virtual channels.
            candidates.sort(key=lambda item: item[0])
            last = rr_last[edge]
            start = 0
            if last is not None:
                for index, (key, _) in enumerate(candidates):
                    if key == last:
                        start = (index + 1) % len(candidates)
                        break
                else:
                    start = next(
                        (i for i, (key, _) in enumerate(candidates) if key > last),
                        0,
                    )
            round_robin_order = candidates[start:] + candidates[:start]
            if config.arbitration_policy == "oldest_ready":
                # Stable sorting preserves the RR order for equal ready times.
                # Resource feasibility is still checked in this priority order;
                # an older candidate blocked by a resource does not block others.
                ordered = sorted(round_robin_order, key=lambda item: item[1][6])
            elif config.arbitration_policy == "longest_wait":
                # Prioritise the contender with the longest consecutive
                # eligible-but-unserved streak. Stable sorting preserves RR
                # order for ties. Blocked contenders are skipped by the
                # ordinary resource checks below, so they cannot waste a grant.
                ordered = sorted(
                    round_robin_order,
                    key=lambda item: -eligible_wait_streaks[(edge, item[0])],
                )
            else:
                ordered = round_robin_order

            selected = None
            selected_vc = None
            selected_wide_token: SlotToken | None = None
            selected_order_index: int | None = None
            outcomes_this_cycle: dict[tuple[str, str, int], str] = {}
            for order_index, (input_key, flit) in enumerate(ordered):
                packet_id, _, kind, route, hop, _, _ = flit
                if input_key[1] != "LOCAL":
                    incoming_edge = (input_key[1], input_key[0])
                    if config.buffer_allocation_mode == "fixed":
                        read_bank = incoming_edge_index[(src, incoming_edge)] * config.virtual_channels + input_key[2]
                    elif config.buffer_allocation_mode == "shared":
                        read_bank = 0
                    elif config.buffer_allocation_mode == "router_wide":
                        read_token = router_wide_tokens.get(
                            (incoming_edge, input_key[2], packet_id, flit[1])
                        )
                        if read_token is None:
                            raise RuntimeError("router-wide input read missing slot token")
                        read_bank = router_wide_ledgers[src].pool.snapshot()[read_token.slot_index].bank
                    else:
                        read_bank = (incoming_edge_index[(src, incoming_edge)] + input_key[2]) % config.buffer_bank_count
                    read_key = (src, read_bank)
                    if bank_reads_this_cycle[read_key] >= config.buffer_bank_read_ports:
                        bank_read_stalls += 1
                        outcomes_this_cycle[input_key] = "bank_read_port"
                        continue
                lease_key = (packet_id, edge)
                if kind in ("head", "single"):
                    vc = leases.get(lease_key)
                    if vc is None:
                        vc = next(
                            (candidate for candidate in range(config.virtual_channels)
                             if (edge, candidate) not in owners),
                            None,
                        )
                        if vc is None:
                            vc_allocation_stalls += 1
                            outcomes_this_cycle[input_key] = "downstream_vc_unavailable"
                            continue
                        owners[(edge, vc)] = packet_id
                        leases[lease_key] = vc
                        vc_allocations += 1
                else:
                    vc = leases.get(lease_key)
                    if vc is None:
                        raise RuntimeError("body/tail flit has no downstream VC lease")
                if config.buffer_allocation_mode == "router_wide":
                    token = router_wide_ledgers[dst].reserve_forward((src, vc), packet_id, flit[1])
                    has_capacity = token is not None
                elif config.buffer_allocation_mode == "fixed":
                    has_capacity = occupancy[(edge, vc)] < config.input_buffer_depth
                else:
                    bank_count = 1 if config.buffer_allocation_mode == "shared" else config.buffer_bank_count
                    bank = vc % bank_count
                    bank_vcs = [
                        candidate for candidate in range(config.virtual_channels)
                        if candidate % bank_count == bank
                    ]
                    total_capacity = config.input_buffer_depth * config.virtual_channels
                    bank_capacity = total_capacity // bank_count + (1 if bank < total_capacity % bank_count else 0)
                    bank_used = sum(occupancy[(edge, candidate)] for candidate in bank_vcs)
                    free = bank_capacity - bank_used
                    protected_for_others = sum(
                        max(0, config.shared_buffer_minimum_per_vc - occupancy[(edge, other_vc)])
                        for other_vc in bank_vcs if other_vc != vc
                    )
                    has_capacity = free > 0 and free - 1 >= protected_for_others
                if not has_capacity:
                    credit_stalls += 1
                    outcomes_this_cycle[input_key] = "downstream_credit_or_buffer_capacity"
                    continue
                selected = (input_key, flit)
                selected_vc = vc
                selected_wide_token = token if config.buffer_allocation_mode == "router_wide" else None
                selected_order_index = order_index
                outcomes_this_cycle[input_key] = "granted"
                break

            # Candidates after the first successful grant are deliberately
            # labelled not_examined_after_grant: this simulator does not probe
            # their independent resource readiness after consuming the winner's
            # resources, so attributing a more specific cause would be invented.
            for order_index, (candidate_key, _) in enumerate(ordered):
                if candidate_key not in outcomes_this_cycle:
                    if selected_order_index is None or order_index < selected_order_index:
                        raise RuntimeError("eligible contender is missing a service outcome")
                    outcomes_this_cycle[candidate_key] = "not_examined_after_grant"
                outcome_key = (edge, candidate_key)
                eligible_cycles_by_input[outcome_key] += 1
                service_outcomes_by_input[outcome_key][outcomes_this_cycle[candidate_key]] += 1

            selected_input_key = selected[0] if selected is not None else None
            for candidate_key in candidate_keys:
                wait_key = (edge, candidate_key)
                if candidate_key == selected_input_key:
                    eligible_wait_streaks[wait_key] = 0
                else:
                    eligible_wait_streaks[wait_key] += 1
                    max_eligible_wait_by_input[wait_key] = max(
                        max_eligible_wait_by_input[wait_key],
                        eligible_wait_streaks[wait_key],
                    )

            # Count a cycle even when every ready candidate is blocked by a
            # bank, VC lease, or downstream credit. These are service waits,
            # not arbitration wins; the metric is eligibility-to-grant delay.
            if selected is None or selected_vc is None:
                continue

            input_key, flit = selected
            packet_id, flit_index, kind, route, hop, sequence_id, _ = flit
            queues[input_key].popleft()
            if input_key[1] != "LOCAL":
                incoming_edge = (input_key[1], input_key[0])
                if config.buffer_allocation_mode == "fixed":
                    read_bank = incoming_edge_index[(input_key[0], incoming_edge)] * config.virtual_channels + input_key[2]
                elif config.buffer_allocation_mode == "shared":
                    read_bank = 0
                elif config.buffer_allocation_mode == "router_wide":
                    read_token = router_wide_tokens.get(
                        (incoming_edge, input_key[2], packet_id, flit_index)
                    )
                    if read_token is None:
                        raise RuntimeError("router-wide input read missing slot token")
                    read_bank = router_wide_ledgers[input_key[0]].pool.snapshot()[read_token.slot_index].bank
                else:
                    read_bank = (incoming_edge_index[(input_key[0], incoming_edge)] + input_key[2]) % config.buffer_bank_count
                bank_reads_this_cycle[(input_key[0], read_bank)] += 1
                bank_reads += 1

            # Returning the credit of the input VC as this router consumes it.
            incoming_wide_token = None
            if input_key[1] != "LOCAL":
                incoming_edge = (input_key[1], input_key[0])
                credit_key = (incoming_edge, input_key[2])
                if occupancy[credit_key] <= 0:
                    raise RuntimeError("input credit underflow")
                if config.buffer_allocation_mode == "router_wide":
                    incoming_key = (incoming_edge, input_key[2], packet_id, flit_index)
                    incoming_wide_token = router_wide_tokens.pop(incoming_key, None)
                    if incoming_wide_token is None:
                        raise RuntimeError("router-wide input consumption missing slot token")
                    router_wide_ledgers[input_key[0]].consume(incoming_wide_token)
                return_credit(incoming_edge, input_key[2], incoming_wide_token)

                # The upstream-owned downstream VC remains leased until this
                # packet's tail leaves the receiver input buffer. Releasing at
                # arrival would allow a second packet to share a VC still
                # occupied by the first packet's tail.
                if kind in ("tail", "single"):
                    owner_key = (incoming_edge, input_key[2])
                    if owners.get(owner_key) != packet_id:
                        raise RuntimeError("VC ownership mismatch at tail consumption")
                    del owners[owner_key]
                    del leases[(packet_id, incoming_edge)]

            if config.buffer_allocation_mode == "router_wide":
                if selected_wide_token is None:
                    raise RuntimeError("router-wide output launch missing slot token")
                router_wide_tokens[(edge, selected_vc, packet_id, flit_index)] = selected_wide_token
            occupancy[(edge, selected_vc)] += 1
            credits_reserved += 1
            max_occupancy = max(max_occupancy, occupancy[(edge, selected_vc)])
            if config.buffer_allocation_mode == "router_wide":
                within_capacity = True
            elif config.buffer_allocation_mode == "fixed":
                within_capacity = (
                    0 <= occupancy[(edge, selected_vc)] <= config.input_buffer_depth
                )
            else:
                bank_count = 1 if config.buffer_allocation_mode == "shared" else config.buffer_bank_count
                bank = selected_vc % bank_count
                bank_vcs = [vc for vc in range(config.virtual_channels) if vc % bank_count == bank]
                total_capacity = config.input_buffer_depth * config.virtual_channels
                bank_capacity = total_capacity // bank_count + (1 if bank < total_capacity % bank_count else 0)
                bank_occupancy = sum(occupancy[(edge, vc)] for vc in bank_vcs)
                within_capacity = (
                    0 <= occupancy[(edge, selected_vc)] <= bank_capacity
                    and bank_occupancy <= bank_capacity
                )
            if not within_capacity:
                raise RuntimeError("downstream buffer-pool capacity violated")

            rr_last[edge] = input_key
            grants_by_output[edge] += 1
            grants_by_input_output[(edge, input_key)] += 1
            grant_cycles_by_input_output[(edge, input_key)].append(cycle)
            link_transmissions += 1
            arrival_cycle = cycle + 1 + config.link_latency_cycles
            heappush(
                events,
                (arrival_cycle, next(serial), edge, selected_vc, flit),
            )
            check_credit_pipeline()
        cycle += 1

    # Delivery can finish before the last reverse credits reach their senders.
    while credit_events:
        if cycle >= max_cycles:
            raise RuntimeError("VC-router simulation exceeded max_cycles while draining credits")
        while credit_events and credit_events[0][0] <= cycle:
            credit_event = heappop(credit_events)
            _, _, edge, vc, *token_data = credit_event
            if config.buffer_allocation_mode == "router_wide":
                if len(token_data) != 1:
                    raise RuntimeError("router-wide reverse credit missing slot token")
                router_wide_ledgers[edge[1]].acknowledge_credit(token_data[0])
            occupancy[(edge, vc)] -= 1
            credits_returned += 1
            check_credit_pipeline()
        cycle += 1

    check_credit_pipeline()
    outstanding = sum(occupancy.values())
    if credits_reserved != credits_returned or outstanding != 0:
        raise RuntimeError(
            "credit conservation failed: "
            f"reserved={credits_reserved}, returned={credits_returned}, "
            f"outstanding={outstanding}"
        )
    if owners or leases:
        raise RuntimeError("VC ownership leaked after all packets completed")
    if config.buffer_allocation_mode == "router_wide":
        if router_wide_tokens:
            raise RuntimeError("router-wide slot-token map leaked after packet completion")
        for ledger in router_wide_ledgers.values():
            if ledger.snapshot()["occupied_slots"] != 0:
                raise RuntimeError("router-wide buffer slots leaked after packet completion")

    packets = []
    for packet_id, demand in enumerate(demands):
        finishes = packet_done[packet_id]
        packets.append({
            "packet_id": packet_id,
            "source": demand.source,
            "destination": demand.destination,
            "flits": demand.flits,
            "route": list(routes[packet_id]),
            "first_flit_completion_cycle": min(finishes) if finishes else 0,
            "completion_cycle": max(finishes) if finishes else 0,
            "release_cycle": demand.release_cycle,
            "latency_cycles": (max(finishes) - demand.release_cycle) if finishes else 0,
        })

    packet_latencies = sorted(p["latency_cycles"] for p in packets)
    measurement_start = min((d.release_cycle for d in demands), default=0)
    measurement_end = max((p["completion_cycle"] for p in packets), default=measurement_start)
    measurement_duration = max(1, measurement_end - measurement_start)

    def percentile(values: list[int], fraction: float) -> int:
        """Nearest-rank percentile; empty samples produce zero."""
        if not values:
            return 0
        rank = max(1, ceil(fraction * len(values)))
        return values[min(rank - 1, len(values) - 1)]

    output_fairness = {}
    for edge in sorted(grants_by_output):
        contenders = sorted(contenders_by_output[edge])
        counts = [grants_by_input_output.get((edge, key), 0) for key in contenders]
        total = sum(counts)
        squares = sum(value * value for value in counts)
        per_input_cycles = {
            f"{key[0]}:{key[1]}:vc{key[2]}": grant_cycles_by_input_output.get((edge, key), [])
            for key in contenders
        }
        intergrant_gaps = [
            later - earlier
            for cycles in per_input_cycles.values()
            for earlier, later in zip(cycles, cycles[1:])
        ]
        max_eligible_wait = max(
            (max_eligible_wait_by_input.get((edge, key), 0) for key in contenders),
            default=0,
        )
        output_fairness[f"{edge[0]}->{edge[1]}"] = {
            "jains_index": (total * total / (len(counts) * squares)) if squares else 1.0,
            "input_grants": {
                f"{key[0]}:{key[1]}:vc{key[2]}": grants_by_input_output.get((edge, key), 0)
                for key in contenders
            },
            "grant_cycles_by_input": per_input_cycles,
            "max_intergrant_gap_cycles": max(intergrant_gaps, default=0),
            "max_consecutive_eligible_wait_cycles": max_eligible_wait,
            "max_eligible_wait_by_input": {
                f"{key[0]}:{key[1]}:vc{key[2]}": max_eligible_wait_by_input.get((edge, key), 0)
                for key in contenders
            },
            "eligible_cycles_by_input": {
                f"{key[0]}:{key[1]}:vc{key[2]}": eligible_cycles_by_input.get((edge, key), 0)
                for key in contenders
            },
            "service_outcome_cycles_by_input": {
                f"{key[0]}:{key[1]}:vc{key[2]}": dict(service_outcomes_by_input.get((edge, key), {}))
                for key in contenders
            },
            "contending_input_queue_count": len(contenders),
        }

    return {
        "model": "integrated_vc_wormhole_router",
        "time_unit": "cycle",
        "packet_count": len(packets),
        "offered_flits": total_flits,
        "scheduled_injection": any(d.release_cycle != 0 for d in demands),
        "first_release_cycle": min((d.release_cycle for d in demands), default=0),
        "last_release_cycle": max((d.release_cycle for d in demands), default=0),
        "delivered_flits": delivered,
        "packet_flit_order": "passed",
        "link_transmissions": link_transmissions,
        "vc_allocations": vc_allocations,
        "vc_allocation_stalls": vc_allocation_stalls,
        "credit_stalls": credit_stalls,
        "bank_read_stalls": bank_read_stalls,
        "bank_reads": bank_reads,
        "bank_write_stalls": bank_write_stalls,
        "bank_writes": bank_writes,
        "buffer_bank_read_ports": config.buffer_bank_read_ports,
        "buffer_bank_write_ports": config.buffer_bank_write_ports,
        "bank_read_mapping": "router_wide_incoming_edge_plus_vc_modulo",
        "credits_reserved": credits_reserved,
        "credits_returned": credits_returned,
        "outstanding_credits": outstanding,
        "credit_conservation": "passed",
        "credit_pipeline_invariant": "passed" if verify_credit_pipeline else "not_checked",
        "credit_pipeline_invariant_checks": credit_pipeline_invariant_checks,
        "reverse_credit_events": reverse_credit_events,
        "max_reverse_credit_inflight": max_reverse_credit_inflight,
        "vc_ownership": "all_released",
        "makespan_cycles": max((p["completion_cycle"] for p in packets), default=0),
        "measurement_start_cycle": measurement_start,
        "measurement_end_cycle": measurement_end,
        "measurement_duration_cycles": measurement_duration,
        "average_packet_latency_cycles": (
            sum(p["latency_cycles"] for p in packets) / len(packets) if packets else 0.0
        ),
        "packet_latency_p50_cycles": percentile(packet_latencies, 0.50),
        "packet_latency_p95_cycles": percentile(packet_latencies, 0.95),
        "packet_latency_p99_cycles": percentile(packet_latencies, 0.99),
        "throughput_flits_per_cycle": (
            delivered / measurement_duration if delivered else 0.0
        ),
        "output_fairness": output_fairness,
        "fairness_definition": "Jain index over all input queues observed requesting each directed output, including zero-grant contenders",
        "max_input_buffer_occupancy": max_occupancy,
        "input_buffer_depth_per_vc": config.input_buffer_depth,
        "virtual_channels_per_directed_link": config.virtual_channels,
        "buffer_allocation_mode": config.buffer_allocation_mode,
        "router_wide_router_count": len(router_wide_ledgers),
        "router_wide_total_capacity_slots": sum(ledger.pool.capacity for ledger in router_wide_ledgers.values()),
        "router_wide_free_slots_at_completion": sum(ledger.pool.free_count for ledger in router_wide_ledgers.values()),
        "router_wide_bank_counts": dict(router_wide_bank_counts),
        "shared_buffer_minimum_per_vc": (
            config.shared_buffer_minimum_per_vc
            if config.buffer_allocation_mode in {"shared", "banked"} else None
        ),
        "buffer_bank_count": (
            1 if config.buffer_allocation_mode == "shared"
            else config.buffer_bank_count if config.buffer_allocation_mode in {"banked", "router_wide"}
            else None
        ),
        "buffer_capacity_scope": (
            "per_router_incoming_port_pool" if config.buffer_allocation_mode == "router_wide"
            else "per_directed_link"
        ),
        "buffer_capacity_slots_per_directed_link": (
            None if config.buffer_allocation_mode == "router_wide"
            else config.input_buffer_depth * config.virtual_channels
        ),
        "output_grants": {f"{a}->{b}": n for (a, b), n in sorted(grants_by_output.items())},
        "config": {
            "link_latency_cycles": config.link_latency_cycles,
            "router_latency_cycles": config.router_latency_cycles,
            "credit_return_latency_cycles": config.credit_return_latency_cycles,
            "buffer_allocation_mode": config.buffer_allocation_mode,
            "shared_buffer_minimum_per_vc": config.shared_buffer_minimum_per_vc,
            "buffer_bank_count": (1 if config.buffer_allocation_mode in {"shared", "router_wide"} else config.buffer_bank_count),
            "buffer_bank_read_ports": config.buffer_bank_read_ports,
            "buffer_bank_write_ports": config.buffer_bank_write_ports,
            "bank_read_mapping": (
                "dynamic_least_occupied_router_wide_bank" if config.buffer_allocation_mode == "router_wide"
                else "shared_single_bank" if config.buffer_allocation_mode == "shared"
                else "fixed_per_input_vc_bank" if config.buffer_allocation_mode == "fixed"
                else "router_wide_incoming_edge_and_vc_interleaving"
            ),
            "buffer_capacity_slots_per_directed_link": (
                config.input_buffer_depth * config.virtual_channels
            ),
            "routing": "deterministic_shortest_path",
            "arbitration": config.arbitration_policy,
            "endpoint_injection_queue": "unbounded",
        },
        "packets": packets,
    }
