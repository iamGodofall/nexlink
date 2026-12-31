# SPDX-License-Identifier: Apache-2.0
"""Exhaustive bounded model of a single wormhole virtual channel.

The model deliberately isolates one downstream VC and a small number of
packets. A head claims the VC; following flits require the same owner; the
tail releases ownership only when it is consumed from the receiver buffer.
The generated transition graph is exhaustively explored by finite_state.py.

This is a protocol-level abstraction, not a cycle-accurate model of the
integrated simulator, an RTL proof, or a complete multi-router deadlock proof.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .finite_state import FiniteTransitionSystem, ReachabilityReport


@dataclass(frozen=True, order=True)
class BufferedFlit:
    packet: int
    index: int
    kind: str


@dataclass(frozen=True)
class SingleVCState:
    buffer: tuple[BufferedFlit, ...]
    owner: int | None
    next_flit: tuple[int, ...]


@dataclass(frozen=True)
class SingleVCModel:
    system: FiniteTransitionSystem[SingleVCState]
    initial: SingleVCState
    capacity: int
    packet_count: int
    flits_per_packet: int
    release_tail_on_arrival: bool

    def invariant(self, state: SingleVCState) -> bool:
        """Check capacity, credit conservation, and exclusive VC ownership."""
        if len(state.buffer) > self.capacity:
            return False
        if not 0 <= self.capacity - len(state.buffer) <= self.capacity:
            return False
        buffered_packets = {flit.packet for flit in state.buffer}
        if len(buffered_packets) > 1:
            return False
        if buffered_packets and state.owner not in buffered_packets:
            return False
        if state.owner is not None and not 0 <= state.owner < self.packet_count:
            return False
        if len(state.next_flit) != self.packet_count:
            return False
        if any(not 0 <= index <= self.flits_per_packet for index in state.next_flit):
            return False
        return True

    def explore(self) -> ReachabilityReport[SingleVCState]:
        def terminal(state: SingleVCState) -> bool:
            return (
                not state.buffer
                and state.owner is None
                and all(index == self.flits_per_packet for index in state.next_flit)
            )

        return self.system.explore(self.invariant, is_terminal=terminal)


def build_single_vc_model(
    *,
    capacity: int = 2,
    packet_count: int = 2,
    flits_per_packet: int = 2,
    release_tail_on_arrival: bool = False,
) -> SingleVCModel:
    """Generate every reachable state for a bounded single-VC protocol.

    Each packet is HEAD followed by zero or more BODY flits and a TAIL. The
    model allows an arrival whenever buffer capacity and ownership permit,
    and allows the receiver to consume the oldest buffered flit. Packet
    identity and order are explicit. Setting release_tail_on_arrival=True
    injects the known early-release bug as a negative-control experiment.
    """
    if capacity < 1 or packet_count < 1 or flits_per_packet < 2:
        raise ValueError("capacity and packet_count must be positive; packets need at least 2 flits")

    initial = SingleVCState(
        buffer=(),
        owner=None,
        next_flit=(0,) * packet_count,
    )

    def successors(state: SingleVCState) -> tuple[SingleVCState, ...]:
        result: list[SingleVCState] = []

        # Receiver consumes the oldest flit. The VC is released only when
        # the tail actually leaves the receiver buffer.
        if state.buffer:
            consumed = state.buffer[0]
            remaining = state.buffer[1:]
            owner = state.owner
            if consumed.kind == "TAIL":
                if owner != consumed.packet:
                    # This state is already invalid in the negative control.
                    owner = None
                else:
                    owner = None
            result.append(SingleVCState(remaining, owner, state.next_flit))

        # A packet's next flit may arrive only if it owns the VC (or is a
        # fresh HEAD and the VC is unowned) and a receiver slot is available.
        if len(state.buffer) < capacity:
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
                    if state.owner is not None:
                        continue
                    new_owner = packet
                else:
                    if state.owner != packet:
                        continue
                    new_owner = state.owner

                updated = list(state.next_flit)
                updated[packet] += 1
                new_buffer = state.buffer + (BufferedFlit(packet, index, kind),)
                if kind == "TAIL" and release_tail_on_arrival:
                    # Negative control: the flawed implementation frees the
                    # lease as soon as the tail arrives, while it is buffered.
                    new_owner = None
                result.append(SingleVCState(new_buffer, new_owner, tuple(updated)))

        return tuple(dict.fromkeys(result))

    graph: dict[SingleVCState, tuple[SingleVCState, ...]] = {}
    pending = deque((initial,))
    while pending:
        state = pending.popleft()
        if state in graph:
            continue
        next_states = successors(state)
        graph[state] = next_states
        pending.extend(next_state for next_state in next_states if next_state not in graph)

    system = FiniteTransitionSystem(graph, (initial,))
    return SingleVCModel(
        system=system,
        initial=initial,
        capacity=capacity,
        packet_count=packet_count,
        flits_per_packet=flits_per_packet,
        release_tail_on_arrival=release_tail_on_arrival,
    )
