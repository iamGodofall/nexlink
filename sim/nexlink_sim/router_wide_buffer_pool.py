# SPDX-License-Identifier: Apache-2.0
"""Router-wide finite slot ledger for shared receiver-buffer experiments.

This is a pure state-transition model, deliberately separate from the packet
simulator. It accounts for physical slots shared across every input requester
at one router. It is not RTL and does not model SRAM timing or arbitration.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Requester = tuple[str, int]
SlotState = Literal["free", "forward_reserved", "resident", "release_pending"]


@dataclass(frozen=True)
class SlotRecord:
    bank: int
    state: SlotState = "free"
    requester: Requester | None = None
    packet_id: int | None = None
    flit_id: int | None = None


class RouterWideBufferPool:
    """Finite router-wide slot pool with protected requester guarantees.

    Requester identity is (input_port_name, virtual_channel). Guarantees are
    minimum concurrently held slots per requester, protected globally across
    all banks. A slot is reusable only after release() acknowledges the
    release_pending state; this intentionally keeps slot tokens distinct from
    per-VC credit accounting.
    """

    _TRANSITIONS = {
        "forward_reserved": "resident",
        "resident": "release_pending",
    }

    def __init__(
        self,
        *,
        requesters: tuple[Requester, ...],
        bank_capacities: tuple[int, ...],
        guarantees: tuple[int, ...] | None = None,
        mapping: str = "dynamic",
    ) -> None:
        if not requesters or len(set(requesters)) != len(requesters):
            raise ValueError("requesters must be nonempty and unique")
        if not bank_capacities or any(
            not isinstance(value, int) or isinstance(value, bool) or value < 1
            for value in bank_capacities
        ):
            raise ValueError("each bank capacity must be a positive integer")
        if mapping not in {"dynamic", "port_local", "vc_interleaved", "xor"}:
            raise ValueError("unsupported bank mapping")
        if guarantees is None:
            guarantees = (0,) * len(requesters)
        if len(guarantees) != len(requesters) or any(
            not isinstance(value, int) or isinstance(value, bool) or value < 0
            for value in guarantees
        ):
            raise ValueError("guarantees need one nonnegative integer per requester")
        if sum(guarantees) > sum(bank_capacities):
            raise ValueError("requester guarantees exceed router-wide capacity")

        self.requesters = tuple(requesters)
        self.bank_capacities = tuple(bank_capacities)
        self.guarantees = dict(zip(self.requesters, guarantees))
        self.mapping = mapping
        self._slots = [
            SlotRecord(bank=bank)
            for bank, capacity in enumerate(self.bank_capacities)
            for _ in range(capacity)
        ]
        self._requester_index = {requester: i for i, requester in enumerate(self.requesters)}
        self._assert_invariants()

    @property
    def capacity(self) -> int:
        return len(self._slots)

    @property
    def free_count(self) -> int:
        return sum(slot.state == "free" for slot in self._slots)

    def occupancy(self, requester: Requester) -> int:
        self._check_requester(requester)
        return sum(slot.requester == requester for slot in self._slots)

    def protected_free(self, excluding: Requester | None = None) -> int:
        return sum(
            max(0, guarantee - self.occupancy(requester))
            for requester, guarantee in self.guarantees.items()
            if requester != excluding
        )

    def bank_occupancy(self) -> tuple[int, ...]:
        return tuple(
            sum(slot.bank == bank and slot.state != "free" for slot in self._slots)
            for bank in range(len(self.bank_capacities))
        )

    def _check_requester(self, requester: Requester) -> None:
        if requester not in self._requester_index:
            raise ValueError(f"unknown requester: {requester!r}")

    @staticmethod
    def _stable_port_number(port: str) -> int:
        # Avoid Python's process-randomized hash() so experiments are reproducible.
        return sum((index + 1) * ord(char) for index, char in enumerate(port))

    def _bank_order(self, requester: Requester) -> tuple[int, ...]:
        count = len(self.bank_capacities)
        port, vc = requester
        if self.mapping == "dynamic":
            used = self.bank_occupancy()
            return tuple(sorted(range(count), key=lambda bank: (used[bank], bank)))
        port_number = self._stable_port_number(port)
        if self.mapping == "port_local":
            preferred = port_number % count
        elif self.mapping == "vc_interleaved":
            preferred = vc % count
        else:
            preferred = (port_number ^ vc) % count
        return (preferred,) + tuple(bank for bank in range(count) if bank != preferred)

    def reserve(
        self, requester: Requester, packet_id: int, flit_id: int
    ) -> int | None:
        """Reserve one slot; return its index or None when admission is blocked."""
        self._check_requester(requester)
        if packet_id < 0 or flit_id < 0:
            raise ValueError("packet_id and flit_id must be nonnegative")
        identity = (requester, packet_id, flit_id)
        if any(
            (slot.requester, slot.packet_id, slot.flit_id) == identity
            for slot in self._slots if slot.state != "free"
        ):
            raise ValueError("flit already owns a router-wide slot")

        if self.free_count == 0 or self.free_count - 1 < self.protected_free(excluding=requester):
            return None

        for bank in self._bank_order(requester):
            for index, slot in enumerate(self._slots):
                if slot.bank == bank and slot.state == "free":
                    self._slots[index] = SlotRecord(
                        bank=bank, state="forward_reserved",
                        requester=requester, packet_id=packet_id, flit_id=flit_id,
                    )
                    self._assert_invariants()
                    return index
        raise RuntimeError("free-slot accounting disagrees with bank inventory")

    def advance(self, slot_index: int, state: str) -> None:
        """Advance a slot through forward_reserved -> resident -> release_pending."""
        slot = self._slot(slot_index)
        expected = self._TRANSITIONS.get(slot.state)
        if state != expected:
            raise ValueError(f"illegal slot transition: {slot.state} -> {state}")
        self._slots[slot_index] = SlotRecord(
            bank=slot.bank, state=state, requester=slot.requester,
            packet_id=slot.packet_id, flit_id=slot.flit_id,
        )
        self._assert_invariants()

    def release(self, slot_index: int) -> None:
        """Return a release_pending slot to the free pool after acknowledgement."""
        slot = self._slot(slot_index)
        if slot.state != "release_pending":
            raise ValueError("slot can be released only from release_pending")
        self._slots[slot_index] = SlotRecord(bank=slot.bank)
        self._assert_invariants()

    def _slot(self, slot_index: int) -> SlotRecord:
        if not isinstance(slot_index, int) or isinstance(slot_index, bool):
            raise ValueError("slot index must be an integer")
        if not 0 <= slot_index < self.capacity:
            raise IndexError("slot index outside router-wide pool")
        return self._slots[slot_index]

    def snapshot(self) -> tuple[SlotRecord, ...]:
        """Return an immutable snapshot suitable for deterministic tests."""
        return tuple(self._slots)

    def _assert_invariants(self) -> None:
        if len(self._slots) != sum(self.bank_capacities):
            raise RuntimeError("global slot capacity changed")
        for bank, capacity in enumerate(self.bank_capacities):
            if sum(slot.bank == bank for slot in self._slots) != capacity:
                raise RuntimeError("bank capacity changed")
        identities = []
        for slot in self._slots:
            if slot.state == "free":
                if any(value is not None for value in
                       (slot.requester, slot.packet_id, slot.flit_id)):
                    raise RuntimeError("free slot retains an owner")
                continue
            if slot.state not in {"forward_reserved", "resident", "release_pending"}:
                raise RuntimeError("unknown slot state")
            if slot.requester not in self._requester_index:
                raise RuntimeError("allocated slot has unknown requester")
            if slot.packet_id is None or slot.flit_id is None:
                raise RuntimeError("allocated slot has incomplete identity")
            identities.append((slot.requester, slot.packet_id, slot.flit_id))
        if len(identities) != len(set(identities)):
            raise RuntimeError("one flit owns multiple router-wide slots")
        if self.protected_free() > self.free_count:
            raise RuntimeError("requester guarantees exceed remaining free capacity")
