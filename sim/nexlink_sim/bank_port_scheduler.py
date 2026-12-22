"""Deterministic finite bank-port scheduler for router-wide buffer experiments.

The scheduler models service bandwidth only. It does not model SRAM timing,
physical placement, arbitration logic delay, or crossbar bandwidth.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Literal

Operation = Literal["read", "write"]


@dataclass(frozen=True)
class BankRequest:
    request_id: str
    bank: int
    operation: Operation
    requester: tuple[str, int]


@dataclass(frozen=True)
class BankServiceResult:
    cycle: int
    granted: tuple[BankRequest, ...]
    pending: tuple[BankRequest, ...]


class BankPortScheduler:
    """Per-bank FIFO service with explicit single- or dual-direction ports.

    With shared_ports configured, reads and writes compete for the same
    per-bank ports. Otherwise, read_ports and write_ports are independent,
    permitting simultaneous read/write only when both have capacity.
    """

    def __init__(
        self,
        *,
        bank_count: int,
        read_ports: int = 1,
        write_ports: int = 1,
        shared_ports: int | None = None,
    ) -> None:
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
        self._queues = [deque() for _ in range(bank_count)]
        self._pending_ids: set[str] = set()
        self._cycle = 0

    @property
    def cycle_count(self) -> int:
        return self._cycle

    def pending(self, bank: int | None = None) -> tuple[BankRequest, ...]:
        if bank is not None:
            self._check_bank(bank)
            return tuple(self._queues[bank])
        return tuple(request for queue in self._queues for request in queue)

    def submit(self, request: BankRequest) -> None:
        self._check_bank(request.bank)
        if request.operation not in {"read", "write"}:
            raise ValueError("operation must be read or write")
        if not request.request_id:
            raise ValueError("request_id must be nonempty")
        if request.request_id in self._pending_ids:
            raise ValueError("duplicate pending request_id")
        self._queues[request.bank].append(request)
        self._pending_ids.add(request.request_id)

    def tick(self) -> BankServiceResult:
        granted: list[BankRequest] = []
        for bank, queue in enumerate(self._queues):
            if self.shared_ports is not None:
                for _ in range(min(self.shared_ports, len(queue))):
                    request = queue.popleft()
                    granted.append(request)
                    self._pending_ids.remove(request.request_id)
                continue

            reads = 0
            writes = 0
            retained = deque()
            while queue:
                request = queue.popleft()
                if request.operation == "read" and reads < self.read_ports:
                    reads += 1
                    granted.append(request)
                    self._pending_ids.remove(request.request_id)
                elif request.operation == "write" and writes < self.write_ports:
                    writes += 1
                    granted.append(request)
                    self._pending_ids.remove(request.request_id)
                else:
                    retained.append(request)
            self._queues[bank] = retained

        self._cycle += 1
        return BankServiceResult(
            cycle=self._cycle,
            granted=tuple(granted),
            pending=self.pending(),
        )

    def _check_bank(self, bank: int) -> None:
        if not isinstance(bank, int) or isinstance(bank, bool) or not 0 <= bank < self.bank_count:
            raise ValueError("bank index outside scheduler")
