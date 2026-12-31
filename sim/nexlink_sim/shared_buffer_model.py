# SPDX-License-Identifier: Apache-2.0
"""Exhaustive shared-buffer allocation model with protected per-VC guarantees.

VCs retain exclusive packet ownership, but receiver flit slots come from one
physical pool. Each VC has a minimum guaranteed reservation. A VC may borrow
unreserved capacity only when doing so leaves every other VC's unmet guarantee
available. This is an abstract allocation contract, not SRAM RTL.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .finite_state import FiniteTransitionSystem, ReachabilityReport
from .multi_vc_model import VCFlit


@dataclass(frozen=True)
class SharedBufferState:
    buffers: tuple[tuple[VCFlit, ...], ...]
    owners: tuple[int | None, ...]
    packet_vcs: tuple[int | None, ...]
    next_flit: tuple[int, ...]


@dataclass(frozen=True)
class SharedBufferModel:
    system: FiniteTransitionSystem[SharedBufferState]
    initial: SharedBufferState
    vc_count: int
    total_capacity: int
    guarantees: tuple[int, ...]
    packet_count: int
    flits_per_packet: int

    def occupancy(self, state: SharedBufferState) -> tuple[int, ...]:
        return tuple(len(buffer) for buffer in state.buffers)

    def borrowed(self, state: SharedBufferState) -> tuple[int, ...]:
        return tuple(max(0, used - reserved)
                     for used, reserved in zip(self.occupancy(state), self.guarantees))

    def protected_free(self, state: SharedBufferState) -> int:
        used = self.occupancy(state)
        return sum(max(0, guarantee - used_vc)
                   for guarantee, used_vc in zip(self.guarantees, used))

    def can_admit(self, state: SharedBufferState, vc: int) -> bool:
        used = sum(self.occupancy(state))
        free = self.total_capacity - used
        # The candidate VC may consume free slots only if all other VCs'
        # currently unmet minimum guarantees remain physically available.
        protected_for_others = sum(
            max(0, self.guarantees[other] - len(state.buffers[other]))
            for other in range(self.vc_count) if other != vc
        )
        return free > 0 and free - 1 >= protected_for_others

    def invariant(self, state: SharedBufferState) -> bool:
        if not (len(state.buffers) == len(state.owners) == self.vc_count):
            return False
        if len(state.packet_vcs) != len(state.next_flit) != self.packet_count:
            return False
        if len(state.packet_vcs) != self.packet_count or len(state.next_flit) != self.packet_count:
            return False
        occupancy = self.occupancy(state)
        if sum(occupancy) > self.total_capacity:
            return False
        if any(value < 0 for value in occupancy):
            return False
        assigned = [vc for vc in state.packet_vcs if vc is not None]
        if len(assigned) != len(set(assigned)):
            return False
        for vc, buffer in enumerate(state.buffers):
            owner = state.owners[vc]
            packets = {flit.packet for flit in buffer}
            if len(packets) > 1 or (packets and owner not in packets):
                return False
            if owner is not None and (
                not 0 <= owner < self.packet_count or state.packet_vcs[owner] != vc
            ):
                return False
            if any(flit.kind not in {"HEAD", "BODY", "TAIL"}
                   or not 0 <= flit.index < self.flits_per_packet for flit in buffer):
                return False
            indices = tuple(flit.index for flit in buffer)
            if indices != tuple(sorted(indices)):
                return False
        for packet, vc in enumerate(state.packet_vcs):
            if vc is not None and (
                not 0 <= vc < self.vc_count or state.owners[vc] != packet
            ):
                return False
        if any(not 0 <= index <= self.flits_per_packet for index in state.next_flit):
            return False
        # Any borrowed slot must be backed by total capacity, never by another
        # VC's protected, still-unmet minimum.
        if self.protected_free(state) > self.total_capacity - sum(occupancy):
            return False
        return True

    def explore(self) -> ReachabilityReport[SharedBufferState]:
        def terminal(state: SharedBufferState) -> bool:
            return (
                all(not buffer for buffer in state.buffers)
                and all(owner is None for owner in state.owners)
                and all(vc is None for vc in state.packet_vcs)
                and all(index == self.flits_per_packet for index in state.next_flit)
            )
        return self.system.explore(self.invariant, is_terminal=terminal)


def build_shared_buffer_model(
    *, vc_count: int = 2, total_capacity: int = 3,
    guarantees: tuple[int, ...] | None = None,
    packet_count: int = 2, flits_per_packet: int = 2,
) -> SharedBufferModel:
    """Enumerate shared-pool admission/consumption interleavings.

    Guarantees are minimum simultaneously protectable slots per VC; their sum
    must not exceed the physical shared capacity.
    """
    if min(vc_count, total_capacity, packet_count) < 1 or flits_per_packet < 2:
        raise ValueError("VCs, capacity, packets must be positive; packets need at least 2 flits")
    if guarantees is None:
        guarantees = (1,) * vc_count
    if len(guarantees) != vc_count or any(
        not isinstance(value, int) or isinstance(value, bool) or value < 0
        for value in guarantees
    ):
        raise ValueError("guarantees must contain one nonnegative integer per VC")
    if sum(guarantees) > total_capacity:
        raise ValueError("sum of VC guarantees cannot exceed shared capacity")

    initial = SharedBufferState(
        buffers=tuple(() for _ in range(vc_count)),
        owners=(None,) * vc_count,
        packet_vcs=(None,) * packet_count,
        next_flit=(0,) * packet_count,
    )

    def successors(state: SharedBufferState) -> tuple[SharedBufferState, ...]:
        result: list[SharedBufferState] = []
        # Consume one receiver flit. TAIL consumption releases the VC lease.
        for vc, buffer in enumerate(state.buffers):
            if not buffer:
                continue
            flit = buffer[0]
            buffers = list(state.buffers)
            buffers[vc] = buffer[1:]
            owners = list(state.owners)
            packet_vcs = list(state.packet_vcs)
            if flit.kind == "TAIL":
                if owners[vc] != flit.packet:
                    continue
                owners[vc] = None
                packet_vcs[flit.packet] = None
            result.append(SharedBufferState(
                tuple(buffers), tuple(owners), tuple(packet_vcs), state.next_flit
            ))

        # Arrival: HEAD selects an unowned VC; BODY/TAIL stay on their lease.
        for packet in range(packet_count):
            index = state.next_flit[packet]
            if index >= flits_per_packet:
                continue
            kind = ("HEAD" if index == 0 else
                    "TAIL" if index == flits_per_packet - 1 else "BODY")
            if kind == "HEAD":
                candidates = [vc for vc in range(vc_count)
                              if state.owners[vc] is None and self_admit(state, vc)]
            else:
                assigned = state.packet_vcs[packet]
                candidates = ([assigned] if assigned is not None
                              and state.owners[assigned] == packet
                              and self_admit(state, assigned) else [])
            for vc in candidates:
                buffers = list(state.buffers)
                buffers[vc] = buffers[vc] + (VCFlit(packet, index, kind),)
                owners = list(state.owners)
                packet_vcs = list(state.packet_vcs)
                if kind == "HEAD":
                    owners[vc] = packet
                    packet_vcs[packet] = vc
                progress = list(state.next_flit)
                progress[packet] += 1
                result.append(SharedBufferState(
                    tuple(buffers), tuple(owners), tuple(packet_vcs), tuple(progress)
                ))
        return tuple(dict.fromkeys(result))

    def self_admit(state: SharedBufferState, vc: int) -> bool:
        used = sum(len(buffer) for buffer in state.buffers)
        free = total_capacity - used
        protected = sum(max(0, guarantees[other] - len(state.buffers[other]))
                        for other in range(vc_count) if other != vc)
        return free > 0 and free - 1 >= protected

    graph: dict[SharedBufferState, tuple[SharedBufferState, ...]] = {}
    pending = deque((initial,))
    while pending:
        state = pending.popleft()
        if state in graph:
            continue
        next_states = successors(state)
        graph[state] = next_states
        pending.extend(item for item in next_states if item not in graph)

    return SharedBufferModel(
        FiniteTransitionSystem(graph, (initial,)), initial, vc_count,
        total_capacity, tuple(guarantees), packet_count, flits_per_packet,
    )
