"""Exhaustive link/receiver credit-pipeline model for a bounded VC fabric.

Tracks sender credits, forward flits in flight, receiver FIFO occupancy, and
reverse credit returns independently. Per-VC conservation is exact:
available_sender_credits + forward_in_flight + receiver_occupancy +
credits_in_flight = buffer_capacity.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .finite_state import FiniteTransitionSystem, ReachabilityReport
from .multi_vc_model import VCFlit


@dataclass(frozen=True)
class CreditPipelineState:
    sender_credits: tuple[int, ...]
    forward_inflight: tuple[tuple[VCFlit, ...], ...]
    receiver_buffers: tuple[tuple[VCFlit, ...], ...]
    credits_inflight: tuple[int, ...]
    owners: tuple[int | None, ...]
    packet_vcs: tuple[int | None, ...]
    next_flit: tuple[int, ...]


@dataclass(frozen=True)
class CreditPipelineModel:
    system: FiniteTransitionSystem[CreditPipelineState]
    initial: CreditPipelineState
    vc_count: int
    capacity: int
    packet_count: int
    flits_per_packet: int
    release_tail_on_arrival: bool

    def invariant(self, state: CreditPipelineState) -> bool:
        vectors = (
            state.sender_credits,
            state.forward_inflight,
            state.receiver_buffers,
            state.credits_inflight,
            state.owners,
        )
        if any(len(vector) != self.vc_count for vector in vectors):
            return False
        if len(state.packet_vcs) != len(state.next_flit) != self.packet_count:
            return False
        if len(state.packet_vcs) != self.packet_count or len(state.next_flit) != self.packet_count:
            return False
        for vc in range(self.vc_count):
            credits = state.sender_credits[vc]
            forward = state.forward_inflight[vc]
            receiver = state.receiver_buffers[vc]
            reverse = state.credits_inflight[vc]
            if not 0 <= credits <= self.capacity or reverse < 0:
                return False
            if credits + len(forward) + len(receiver) + reverse != self.capacity:
                return False
            owner = state.owners[vc]
            packets = {flit.packet for flit in forward + receiver}
            if len(packets) > 1 or (packets and owner not in packets):
                return False
            if owner is not None:
                if not 0 <= owner < self.packet_count:
                    return False
                if state.packet_vcs[owner] != vc:
                    return False
            for sequence in (forward, receiver):
                indices = [flit.index for flit in sequence]
                if indices != sorted(indices):
                    return False
                if any(not 0 <= index < self.flits_per_packet for index in indices):
                    return False
        assigned = [vc for vc in state.packet_vcs if vc is not None]
        if len(assigned) != len(set(assigned)):
            return False
        for packet, vc in enumerate(state.packet_vcs):
            if vc is not None and (
                not 0 <= vc < self.vc_count or state.owners[vc] != packet
            ):
                return False
        if any(not 0 <= index <= self.flits_per_packet for index in state.next_flit):
            return False
        return True

    def explore(self) -> ReachabilityReport[CreditPipelineState]:
        def terminal(state: CreditPipelineState) -> bool:
            return (
                all(not queue for queue in state.forward_inflight)
                and all(not queue for queue in state.receiver_buffers)
                and all(count == 0 for count in state.credits_inflight)
                and all(owner is None for owner in state.owners)
                and all(vc is None for vc in state.packet_vcs)
                and all(credit == self.capacity for credit in state.sender_credits)
                and all(index == self.flits_per_packet for index in state.next_flit)
            )

        return self.system.explore(self.invariant, is_terminal=terminal)


def build_credit_pipeline_model(
    *,
    vc_count: int = 2,
    capacity: int = 2,
    packet_count: int = 2,
    flits_per_packet: int = 2,
    release_tail_on_arrival: bool = False,
) -> CreditPipelineModel:
    """Enumerate interleavings of launch, arrival, consume, and credit return."""
    if min(vc_count, capacity, packet_count) < 1 or flits_per_packet < 2:
        raise ValueError("VCs, capacity, packets must be positive; packets need at least 2 flits")

    initial = CreditPipelineState(
        sender_credits=(capacity,) * vc_count,
        forward_inflight=tuple(() for _ in range(vc_count)),
        receiver_buffers=tuple(() for _ in range(vc_count)),
        credits_inflight=(0,) * vc_count,
        owners=(None,) * vc_count,
        packet_vcs=(None,) * packet_count,
        next_flit=(0,) * packet_count,
    )

    def successors(state: CreditPipelineState) -> tuple[CreditPipelineState, ...]:
        result: list[CreditPipelineState] = []

        # Forward link traversal: move oldest launched flit into receiver FIFO.
        for vc, queue in enumerate(state.forward_inflight):
            if not queue:
                continue
            flit = queue[0]
            forward = list(state.forward_inflight)
            forward[vc] = queue[1:]
            receiver = list(state.receiver_buffers)
            receiver[vc] = receiver[vc] + (flit,)
            owners = list(state.owners)
            packet_vcs = list(state.packet_vcs)
            if flit.kind == "TAIL" and release_tail_on_arrival:
                owners[vc] = None
                packet_vcs[flit.packet] = None
            result.append(CreditPipelineState(
                state.sender_credits, tuple(forward), tuple(receiver),
                state.credits_inflight, tuple(owners), tuple(packet_vcs),
                state.next_flit,
            ))

        # Receiver consumes oldest flit; its credit enters the reverse path.
        for vc, queue in enumerate(state.receiver_buffers):
            if not queue:
                continue
            flit = queue[0]
            receiver = list(state.receiver_buffers)
            receiver[vc] = queue[1:]
            reverse = list(state.credits_inflight)
            reverse[vc] += 1
            owners = list(state.owners)
            packet_vcs = list(state.packet_vcs)
            if flit.kind == "TAIL":
                if owners[vc] != flit.packet:
                    continue
                owners[vc] = None
                packet_vcs[flit.packet] = None
            result.append(CreditPipelineState(
                state.sender_credits, state.forward_inflight, tuple(receiver),
                tuple(reverse), tuple(owners), tuple(packet_vcs),
                state.next_flit,
            ))

        # Reverse credit message arrives back at sender.
        for vc, pending in enumerate(state.credits_inflight):
            if pending <= 0:
                continue
            credits = list(state.sender_credits)
            credits[vc] += 1
            reverse = list(state.credits_inflight)
            reverse[vc] -= 1
            result.append(CreditPipelineState(
                tuple(credits), state.forward_inflight, state.receiver_buffers,
                tuple(reverse), state.owners, state.packet_vcs, state.next_flit,
            ))

        # Sender launches next flit only when it owns/allocates a VC and has
        # a sender-side credit. Head reserves the VC before the first launch.
        for packet in range(packet_count):
            index = state.next_flit[packet]
            if index >= flits_per_packet:
                continue
            kind = (
                "HEAD" if index == 0 else
                "TAIL" if index == flits_per_packet - 1 else
                "BODY"
            )
            if kind == "HEAD":
                candidates = [
                    vc for vc in range(vc_count)
                    if state.owners[vc] is None and state.sender_credits[vc] > 0
                ]
            else:
                assigned = state.packet_vcs[packet]
                candidates = (
                    [assigned]
                    if assigned is not None and state.sender_credits[assigned] > 0
                    else []
                )
            for vc in candidates:
                credits = list(state.sender_credits)
                credits[vc] -= 1
                forward = list(state.forward_inflight)
                forward[vc] = forward[vc] + (VCFlit(packet, index, kind),)
                owners = list(state.owners)
                packet_vcs = list(state.packet_vcs)
                if kind == "HEAD":
                    owners[vc] = packet
                    packet_vcs[packet] = vc
                progress = list(state.next_flit)
                progress[packet] += 1
                result.append(CreditPipelineState(
                    tuple(credits), tuple(forward), state.receiver_buffers,
                    state.credits_inflight, tuple(owners), tuple(packet_vcs),
                    tuple(progress),
                ))

        return tuple(dict.fromkeys(result))

    graph: dict[CreditPipelineState, tuple[CreditPipelineState, ...]] = {}
    pending = deque((initial,))
    while pending:
        state = pending.popleft()
        if state in graph:
            continue
        next_states = successors(state)
        graph[state] = next_states
        pending.extend(item for item in next_states if item not in graph)

    return CreditPipelineModel(
        FiniteTransitionSystem(graph, (initial,)),
        initial,
        vc_count,
        capacity,
        packet_count,
        flits_per_packet,
        release_tail_on_arrival,
    )
