# SPDX-License-Identifier: Apache-2.0
"""Reference virtual-channel and switch-allocation primitives.

This module models resource ownership and arbitration independently of the
cycle simulator. It is an executable allocator contract, not a complete
wormhole router: packet lifetime, crossbar traversal, credits, and timing are
integrated by a later router model.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable


@dataclass(frozen=True, order=True)
class VCRequest:
    """A head flit requesting a downstream VC from one input VC."""

    input_port: str
    input_vc: int
    packet_id: int

    def __post_init__(self) -> None:
        if not self.input_port:
            raise ValueError("input_port cannot be empty")
        if self.input_vc < 0 or self.packet_id < 0:
            raise ValueError("input_vc and packet_id must be non-negative")


@dataclass(frozen=True)
class VCGrant:
    output_port: str
    output_vc: int
    owner: VCRequest


class VirtualChannelAllocator:
    """Exclusive downstream-VC ownership plus fair per-output arbitration.

    Each output port owns a fixed number of downstream virtual channels.
    A granted VC remains reserved for its exact VCRequest until explicitly
    released. Switch arbitration uses round-robin order over the currently
    requesting input VCs, independently for each output port.
    """

    def __init__(self, output_ports: Iterable[str], vcs_per_output: int) -> None:
        ports = tuple(sorted(set(output_ports)))
        if not ports or any(not port for port in ports):
            raise ValueError("at least one non-empty output port is required")
        if vcs_per_output < 1:
            raise ValueError("vcs_per_output must be at least 1")
        self._owners: dict[str, list[VCRequest | None]] = {
            port: [None] * vcs_per_output for port in ports
        }
        self._vc_cursor: dict[str, int] = {port: 0 for port in ports}
        self._switch_cursor: dict[str, VCRequest | None] = {
            port: None for port in ports
        }

    @property
    def output_ports(self) -> tuple[str, ...]:
        return tuple(self._owners)

    @property
    def vcs_per_output(self) -> int:
        return len(next(iter(self._owners.values())))

    def _check_port(self, output_port: str) -> None:
        if output_port not in self._owners:
            raise KeyError(f"unknown output port: {output_port!r}")

    def allocate(self, output_port: str, owner: VCRequest) -> VCGrant | None:
        """Reserve a free downstream VC, or return None when none is free.

        Repeating the same request is idempotent and returns its existing
        grant. A request cannot own two VCs on the same output simultaneously.
        """
        self._check_port(output_port)
        slots = self._owners[output_port]
        for port, existing_slots in self._owners.items():
            for vc, current in enumerate(existing_slots):
                if current == owner:
                    if port != output_port:
                        raise RuntimeError("request already owns a VC on another output")
                    return VCGrant(output_port, vc, owner)
        start = self._vc_cursor[output_port]
        for offset in range(len(slots)):
            vc = (start + offset) % len(slots)
            if slots[vc] is None:
                slots[vc] = owner
                self._vc_cursor[output_port] = (vc + 1) % len(slots)
                return VCGrant(output_port, vc, owner)
        return None

    def release(self, grant: VCGrant) -> None:
        """Release a VC only when output, VC index, and owner all match."""
        self._check_port(grant.output_port)
        slots = self._owners[grant.output_port]
        if not 0 <= grant.output_vc < len(slots):
            raise ValueError("output_vc is outside the configured range")
        if slots[grant.output_vc] != grant.owner:
            raise RuntimeError("VC release rejected: requester does not own this VC")
        slots[grant.output_vc] = None

    def owner(self, output_port: str, output_vc: int) -> VCRequest | None:
        self._check_port(output_port)
        slots = self._owners[output_port]
        if not 0 <= output_vc < len(slots):
            raise ValueError("output_vc is outside the configured range")
        return slots[output_vc]

    def arbitrate(
        self, output_port: str, requests: Iterable[VCRequest]
    ) -> VCRequest | None:
        """Grant one switch traversal using per-output round-robin fairness.

        Duplicate requests are collapsed. The cursor is the last winner;
        the next search starts immediately after that requester in sorted
        stable requester order. Empty request sets produce no grant.
        """
        self._check_port(output_port)
        candidates = sorted(set(requests))
        if not candidates:
            return None
        last = self._switch_cursor[output_port]
        if last is None or last not in candidates:
            winner = candidates[0]
        else:
            winner = candidates[(candidates.index(last) + 1) % len(candidates)]
        self._switch_cursor[output_port] = winner
        return winner

    def snapshot(self) -> dict[str, object]:
        """Return a stable, read-only diagnostic representation."""
        return {
            port: [
                None if owner is None else {
                    "input_port": owner.input_port,
                    "input_vc": owner.input_vc,
                    "packet_id": owner.packet_id,
                }
                for owner in slots
            ]
            for port, slots in sorted(self._owners.items())
        }

    def assert_invariants(self) -> None:
        """Raise if an owner appears more than once on one output."""
        allocated: list[VCRequest] = []
        for port, slots in self._owners.items():
            current = [owner for owner in slots if owner is not None]
            if len(current) != len(set(current)):
                raise RuntimeError(f"duplicate VC ownership on output {port!r}")
            allocated.extend(current)
        if len(allocated) != len(set(allocated)):
            raise RuntimeError("one input-VC packet request owns multiple output VCs")



class FlitKind(str, Enum):
    """Packet position carried by a flit in a wormhole flow."""

    HEAD = "head"
    BODY = "body"
    TAIL = "tail"
    SINGLE = "single"


class WormholeVCLeaseManager:
    """Bind downstream VC lifetime to packet head/body/tail progression.

    HEAD acquires a VC, BODY requires and retains that exact lease, TAIL
    releases it, and SINGLE acquires/releases within one forwarding event.
    This validates packet-level ownership sequencing; it does not model
    flit timing, crossbar grants, or link credits.
    """

    def __init__(self, allocator: VirtualChannelAllocator) -> None:
        self.allocator = allocator
        self._leases: dict[tuple[str, int], VCGrant] = {}

    def forward_flit(
        self, output_port: str, request: VCRequest, kind: FlitKind
    ) -> VCGrant | None:
        key = (output_port, request.packet_id)
        active = self._leases.get(key)

        if kind is FlitKind.HEAD:
            if active is not None:
                raise RuntimeError("packet head arrived while its VC lease is active")
            if any(
                lease.owner.input_port == request.input_port
                and lease.owner.input_vc == request.input_vc
                for lease in self._leases.values()
            ):
                raise RuntimeError("input VC already has an active packet lease")
            grant = self.allocator.allocate(output_port, request)
            if grant is not None:
                self._leases[key] = grant
            return grant

        if kind is FlitKind.SINGLE:
            if active is not None:
                raise RuntimeError("single-flit packet already has an active lease")
            grant = self.allocator.allocate(output_port, request)
            if grant is not None:
                self.allocator.release(grant)
            return grant

        if active is None or active.owner != request:
            raise RuntimeError("body/tail flit has no matching packet VC lease")

        if kind is FlitKind.BODY:
            return active

        if kind is FlitKind.TAIL:
            self.allocator.release(active)
            del self._leases[key]
            return active

        raise ValueError(f"unsupported flit kind: {kind!r}")

    def active_leases(self) -> tuple[VCGrant, ...]:
        return tuple(
            self._leases[key]
            for key in sorted(self._leases)
        )

    def assert_invariants(self) -> None:
        self.allocator.assert_invariants()
        for (port, packet_id), grant in self._leases.items():
            if grant.output_port != port or grant.owner.packet_id != packet_id:
                raise RuntimeError("wormhole lease index does not match its grant")
            if self.allocator.owner(port, grant.output_vc) != grant.owner:
                raise RuntimeError("wormhole lease is not backed by allocator ownership")
