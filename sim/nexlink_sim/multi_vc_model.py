# SPDX-License-Identifier: Apache-2.0
"""Exhaustive bounded multi-VC wormhole and credit-accounting model.

This abstraction has a small pool of independent receiver VCs. Packets
nondeterministically acquire a free VC on HEAD; BODY/TAIL stay on that VC.
Receiver consumption returns one credit, and the tail releases ownership only
when it leaves the receiver buffer. Credits are derived from occupancy, making
conservation exact by construction rather than an independently mutable counter.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .finite_state import FiniteTransitionSystem, ReachabilityReport


@dataclass(frozen=True, order=True)
class VCFlit:
    packet: int
    index: int
    kind: str


@dataclass(frozen=True)
class MultiVCState:
    buffers: tuple[tuple[VCFlit, ...], ...]
    owners: tuple[int | None, ...]
    packet_vcs: tuple[int | None, ...]
    next_flit: tuple[int, ...]


@dataclass(frozen=True)
class MultiVCModel:
    system: FiniteTransitionSystem[MultiVCState]
    initial: MultiVCState
    vc_count: int
    capacity: int
    packet_count: int
    flits_per_packet: int
    release_tail_on_arrival: bool

    def credits(self, state: MultiVCState) -> tuple[int, ...]:
        return tuple(self.capacity - len(buffer) for buffer in state.buffers)

    def invariant(self, state: MultiVCState) -> bool:
        if not (
            len(state.buffers) == len(state.owners) == self.vc_count
            and len(state.packet_vcs) == len(state.next_flit) == self.packet_count
        ):
            return False
        if any(len(buffer) > self.capacity for buffer in state.buffers):
            return False
        if any(not 0 <= credit <= self.capacity for credit in self.credits(state)):
            return False
        assigned = [vc for vc in state.packet_vcs if vc is not None]
        if len(assigned) != len(set(assigned)):
            return False
        for vc, buffer in enumerate(state.buffers):
            owner = state.owners[vc]
            packets = {flit.packet for flit in buffer}
            if len(packets) > 1:
                return False
            if packets and owner not in packets:
                return False
            if owner is not None:
                if not 0 <= owner < self.packet_count:
                    return False
                if state.packet_vcs[owner] != vc:
                    return False
            if any(
                flit.index >= self.flits_per_packet
                or flit.kind not in {"HEAD", "BODY", "TAIL"}
                for flit in buffer
            ):
                return False
            if tuple(sorted(flit.index for flit in buffer)) != tuple(
                flit.index for flit in buffer
            ):
                return False
        for packet, vc in enumerate(state.packet_vcs):
            if vc is not None:
                if not 0 <= vc < self.vc_count or state.owners[vc] != packet:
                    return False
        if any(not 0 <= index <= self.flits_per_packet for index in state.next_flit):
            return False
        return True

    def explore(self) -> ReachabilityReport[MultiVCState]:
        def terminal(state: MultiVCState) -> bool:
            return (
                all(not buffer for buffer in state.buffers)
                and all(owner is None for owner in state.owners)
                and all(vc is None for vc in state.packet_vcs)
                and all(index == self.flits_per_packet for index in state.next_flit)
            )

        return self.system.explore(self.invariant, is_terminal=terminal)


def build_multi_vc_model(
    *,
    vc_count: int = 2,
    capacity: int = 2,
    packet_count: int = 2,
    flits_per_packet: int = 2,
    release_tail_on_arrival: bool = False,
) -> MultiVCModel:
    """Enumerate all reachable states for a bounded pool of receiver VCs."""
    if min(vc_count, capacity, packet_count) < 1 or flits_per_packet < 2:
        raise ValueError("VCs, capacity, packets must be positive; packets need at least 2 flits")

    initial = MultiVCState(
        buffers=tuple(() for _ in range(vc_count)),
        owners=(None,) * vc_count,
        packet_vcs=(None,) * packet_count,
        next_flit=(0,) * packet_count,
    )

    def successors(state: MultiVCState) -> tuple[MultiVCState, ...]:
        result: list[MultiVCState] = []

        # Receiver consumption: one credit returns. Tail consumption releases
        # both the VC owner and that packet's VC assignment.
        for vc, buffer in enumerate(state.buffers):
            if not buffer:
                continue
            consumed = buffer[0]
            buffers = list(state.buffers)
            buffers[vc] = buffer[1:]
            owners = list(state.owners)
            packet_vcs = list(state.packet_vcs)
            if consumed.kind == "TAIL":
                if owners[vc] != consumed.packet:
                    continue
                owners[vc] = None
                packet_vcs[consumed.packet] = None
            result.append(MultiVCState(
                tuple(buffers), tuple(owners), tuple(packet_vcs), state.next_flit
            ))

        # Arrival consumes one credit. HEAD may choose any currently free VC;
        # subsequent flits are pinned to the VC assigned to their packet.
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
                    if state.owners[vc] is None and len(state.buffers[vc]) < capacity
                ]
            else:
                assigned_vc = state.packet_vcs[packet]
                candidates = (
                    [assigned_vc]
                    if assigned_vc is not None
                    and state.owners[assigned_vc] == packet
                    and len(state.buffers[assigned_vc]) < capacity
                    else []
                )
            for vc in candidates:
                buffers = list(state.buffers)
                buffers[vc] = buffers[vc] + (VCFlit(packet, index, kind),)
                owners = list(state.owners)
                packet_vcs = list(state.packet_vcs)
                if kind == "HEAD":
                    owners[vc] = packet
                    packet_vcs[packet] = vc
                if kind == "TAIL" and release_tail_on_arrival:
                    owners[vc] = None
                    packet_vcs[packet] = None
                progress = list(state.next_flit)
                progress[packet] += 1
                result.append(MultiVCState(
                    tuple(buffers), tuple(owners), tuple(packet_vcs), tuple(progress)
                ))

        return tuple(dict.fromkeys(result))

    graph: dict[MultiVCState, tuple[MultiVCState, ...]] = {}
    pending = deque((initial,))
    while pending:
        state = pending.popleft()
        if state in graph:
            continue
        next_states = successors(state)
        graph[state] = next_states
        pending.extend(item for item in next_states if item not in graph)

    return MultiVCModel(
        FiniteTransitionSystem(graph, (initial,)),
        initial,
        vc_count,
        capacity,
        packet_count,
        flits_per_packet,
        release_tail_on_arrival,
    )
