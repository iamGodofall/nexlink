# SPDX-License-Identifier: Apache-2.0
"""Coupled router-wide slot and per-VC credit transaction ledger.

This is the integration boundary between the global physical-slot inventory
and sender-side per-VC credits. It is a deterministic resource model, not a
packet-level router or RTL implementation.
"""
from __future__ import annotations

from dataclasses import dataclass

from .router_wide_buffer_pool import Requester, RouterWideBufferPool


@dataclass(frozen=True)
class SlotToken:
    requester: Requester
    packet_id: int
    flit_id: int
    slot_index: int


class RouterWidePipelineLedger:
    """Atomically couple one global slot reservation to one VC credit.

    A forward reservation consumes both resources. Arrival changes the slot
    from forward-reserved to resident. Receiver consumption changes it to
    release-pending. Only an explicit reverse-credit acknowledgement releases
    the global slot and restores the sender's per-VC credit.
    """

    def __init__(
        self,
        pool: RouterWideBufferPool,
        *,
        credit_depth: int,
    ) -> None:
        if (not isinstance(credit_depth, int) or isinstance(credit_depth, bool)
                or credit_depth < 1):
            raise ValueError("credit_depth must be a positive integer")
        self.pool = pool
        self.credit_depth = credit_depth
        self._outstanding = {requester: 0 for requester in pool.requesters}
        self._tokens: dict[tuple[Requester, int, int], SlotToken] = {}
        self._states: dict[tuple[Requester, int, int], str] = {}

    def outstanding_credits(self, requester: Requester) -> int:
        self._check_requester(requester)
        return self._outstanding[requester]

    def reserve_forward(
        self, requester: Requester, packet_id: int, flit_id: int
    ) -> SlotToken | None:
        self._check_requester(requester)
        if self._outstanding[requester] >= self.credit_depth:
            return None
        identity = (requester, packet_id, flit_id)
        if identity in self._tokens:
            raise ValueError("flit already has an outstanding pipeline token")
        slot_index = self.pool.reserve(requester, packet_id, flit_id)
        if slot_index is None:
            return None
        token = SlotToken(requester, packet_id, flit_id, slot_index)
        self._tokens[identity] = token
        self._states[identity] = "forward_reserved"
        self._outstanding[requester] += 1
        self._assert_invariants()
        return token

    def arrive(self, token: SlotToken) -> None:
        identity = self._identity(token)
        self._require_state(identity, "forward_reserved")
        self.pool.advance(token.slot_index, "resident")
        self._states[identity] = "resident"
        self._assert_invariants()

    def consume(self, token: SlotToken) -> None:
        identity = self._identity(token)
        self._require_state(identity, "resident")
        self.pool.advance(token.slot_index, "release_pending")
        self._states[identity] = "release_pending"
        self._assert_invariants()

    def acknowledge_credit(self, token: SlotToken) -> None:
        identity = self._identity(token)
        self._require_state(identity, "release_pending")
        self.pool.release(token.slot_index)
        self._outstanding[token.requester] -= 1
        del self._tokens[identity]
        del self._states[identity]
        self._assert_invariants()

    def snapshot(self) -> dict[str, object]:
        return {
            "slot_capacity": self.pool.capacity,
            "free_slots": self.pool.free_count,
            "occupied_slots": self.pool.capacity - self.pool.free_count,
            "outstanding_credits": dict(self._outstanding),
            "pipeline_states": dict(self._states),
        }

    def _check_requester(self, requester: Requester) -> None:
        if requester not in self._outstanding:
            raise ValueError(f"unknown requester: {requester!r}")

    def _identity(self, token: SlotToken) -> tuple[Requester, int, int]:
        if not isinstance(token, SlotToken):
            raise ValueError("invalid slot token")
        identity = (token.requester, token.packet_id, token.flit_id)
        if self._tokens.get(identity) != token:
            raise ValueError("unknown, stale, or modified slot token")
        return identity

    def _require_state(self, identity: tuple[Requester, int, int], expected: str) -> None:
        if self._states.get(identity) != expected:
            raise ValueError(
                f"illegal pipeline transition: {self._states.get(identity)} -> "
                f"operation requiring {expected}"
            )

    def _assert_invariants(self) -> None:
        if sum(self._outstanding.values()) != len(self._tokens):
            raise RuntimeError("per-VC credit count differs from active slot tokens")
        if sum(self._outstanding.values()) != self.pool.capacity - self.pool.free_count:
            raise RuntimeError("global slot occupancy differs from outstanding credit tokens")
        for requester, count in self._outstanding.items():
            if count < 0 or count > self.credit_depth:
                raise RuntimeError("per-VC credit capacity violated")
            if self.pool.occupancy(requester) != count:
                raise RuntimeError("requester slot occupancy differs from credit count")
