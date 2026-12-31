# SPDX-License-Identifier: Apache-2.0
"""Deterministic finite bank-port scheduler for router-wide buffer experiments.

The scheduler models service bandwidth only. It does not model SRAM timing,
physical placement, arbitration logic delay, or crossbar bandwidth.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Literal

Operation = Literal["read", "write"]
Requester = tuple[str, int]


@dataclass(frozen=True)
class BankRequest:
    request_id: str
    bank: int
    operation: Operation
    requester: Requester


@dataclass(frozen=True)
class BankServiceResult:
    cycle: int
    granted: tuple[BankRequest, ...]
    pending: tuple[BankRequest, ...]


class BankPortScheduler:
    """Per-bank FIFO service with explicit single- or dual-direction ports.

    Shared ports use one FIFO. Independent read/write ports use separate FIFOs,
    preserving FIFO order within each operation class and preventing a
    continuously busy write queue from starving reads (or vice versa).
    """

    def __init__(self, *, bank_count: int, read_ports: int = 1,
                 write_ports: int = 1, shared_ports: int | None = None) -> None:
        values = (bank_count, read_ports, write_ports)
        if any(not isinstance(value, int) or isinstance(value, bool) for value in values):
            raise ValueError("bank and port counts must be integers")
        if bank_count < 1 or read_ports < 0 or write_ports < 0:
            raise ValueError("bank count must be positive and port counts nonnegative")
        if shared_ports is not None and (
            not isinstance(shared_ports, int) or isinstance(shared_ports, bool)
            or shared_ports < 1
        ):
            raise ValueError("shared_ports must be a positive integer")
        if shared_ports is not None and (read_ports != 1 or write_ports != 1):
            raise ValueError("set read_ports/write_ports to defaults when using shared_ports")
        self.bank_count = bank_count
        self.read_ports = read_ports
        self.write_ports = write_ports
        self.shared_ports = shared_ports
        self._shared = [deque() for _ in range(bank_count)]
        self._reads = [deque() for _ in range(bank_count)]
        self._writes = [deque() for _ in range(bank_count)]
        self._pending_ids: set[str] = set()
        self._sequence = 0
        self._cycle = 0

    @property
    def cycle_count(self) -> int:
        return self._cycle

    def pending(self, bank: int | None = None) -> tuple[BankRequest, ...]:
        banks = range(self.bank_count) if bank is None else (bank,)
        if bank is not None:
            self._check_bank(bank)
        entries = []
        for index in banks:
            queues = ((self._shared[index],) if self.shared_ports is not None
                      else (self._reads[index], self._writes[index]))
            for queue in queues:
                entries.extend(queue)
        entries.sort(key=lambda item: item[0])
        return tuple(request for _, request in entries)

    def submit(self, request: BankRequest) -> None:
        self._check_bank(request.bank)
        if request.operation not in {"read", "write"}:
            raise ValueError("operation must be read or write")
        if not isinstance(request.request_id, str) or not request.request_id:
            raise ValueError("request_id must be a nonempty string")
        requester = request.requester
        if (not isinstance(requester, tuple) or len(requester) != 2
                or not isinstance(requester[0], str) or not requester[0]
                or not isinstance(requester[1], int) or isinstance(requester[1], bool)
                or requester[1] < 0):
            raise ValueError("requester must be a (nonempty port, nonnegative VC) tuple")
        if request.request_id in self._pending_ids:
            raise ValueError("duplicate pending request_id")
        entry = (self._sequence, request)
        self._sequence += 1
        if self.shared_ports is not None:
            self._shared[request.bank].append(entry)
        elif request.operation == "read":
            self._reads[request.bank].append(entry)
        else:
            self._writes[request.bank].append(entry)
        self._pending_ids.add(request.request_id)

    def tick(self) -> BankServiceResult:
        granted = []
        for bank in range(self.bank_count):
            if self.shared_ports is not None:
                queue = self._shared[bank]
                for _ in range(min(self.shared_ports, len(queue))):
                    _, request = queue.popleft()
                    granted.append(request)
                    self._pending_ids.remove(request.request_id)
                continue
            for queue, limit in ((self._reads[bank], self.read_ports),
                                 (self._writes[bank], self.write_ports)):
                for _ in range(min(limit, len(queue))):
                    _, request = queue.popleft()
                    granted.append(request)
                    self._pending_ids.remove(request.request_id)
        self._cycle += 1
        return BankServiceResult(self._cycle, tuple(granted), self.pending())

    def _check_bank(self, bank: int) -> None:
        if (not isinstance(bank, int) or isinstance(bank, bool)
                or not 0 <= bank < self.bank_count):
            raise ValueError("bank index outside scheduler")
