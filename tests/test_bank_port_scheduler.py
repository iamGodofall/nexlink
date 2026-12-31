# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.bank_port_scheduler import BankPortScheduler, BankRequest


class BankPortSchedulerTests(unittest.TestCase):
    def req(self, name, operation, bank=0, requester=("port", 0)):
        return BankRequest(name, bank, operation, requester)

    def test_independent_read_and_write_ports_can_serve_same_cycle(self):
        scheduler = BankPortScheduler(bank_count=1, read_ports=1, write_ports=1)
        scheduler.submit(self.req("r0", "read"))
        scheduler.submit(self.req("w0", "write"))
        result = scheduler.tick()
        self.assertEqual({x.request_id for x in result.granted}, {"r0", "w0"})
        self.assertEqual(result.pending, ())

    def test_single_port_makes_reads_and_writes_compete_fifo(self):
        scheduler = BankPortScheduler(bank_count=1, shared_ports=1)
        scheduler.submit(self.req("w0", "write"))
        scheduler.submit(self.req("r0", "read"))
        self.assertEqual([x.request_id for x in scheduler.tick().granted], ["w0"])
        self.assertEqual([x.request_id for x in scheduler.tick().granted], ["r0"])

    def test_independent_port_saturation_does_not_block_other_operation(self):
        scheduler = BankPortScheduler(bank_count=1, read_ports=1, write_ports=1)
        scheduler.submit(self.req("r0", "read"))
        scheduler.submit(self.req("r1", "read"))
        scheduler.submit(self.req("w0", "write"))
        result = scheduler.tick()
        self.assertEqual({x.request_id for x in result.granted}, {"r0", "w0"})
        self.assertEqual([x.request_id for x in result.pending], ["r1"])

    def test_fifo_service_bounds_wait_for_finite_backlog(self):
        scheduler = BankPortScheduler(bank_count=1, shared_ports=1)
        for i in range(7):
            scheduler.submit(self.req(f"q{i}", "read" if i % 2 else "write"))
        observed = []
        for _ in range(7):
            observed.extend(x.request_id for x in scheduler.tick().granted)
        self.assertEqual(observed, [f"q{i}" for i in range(7)])
        self.assertEqual(scheduler.pending(), ())

    def test_banks_progress_independently(self):
        scheduler = BankPortScheduler(bank_count=2, shared_ports=1)
        scheduler.submit(self.req("a", "read", bank=0))
        scheduler.submit(self.req("b", "write", bank=1))
        self.assertEqual({x.request_id for x in scheduler.tick().granted}, {"a", "b"})

    def test_independent_ports_prevent_cross_operation_starvation(self):
        scheduler = BankPortScheduler(bank_count=1, read_ports=1, write_ports=1)
        scheduler.submit(self.req("read-head", "read"))
        for i in range(20):
            scheduler.submit(self.req(f"write-{i}", "write"))
        result = scheduler.tick()
        self.assertIn("read-head", {x.request_id for x in result.granted})
        self.assertEqual(len([x for x in result.granted if x.operation == "write"]), 1)
        self.assertEqual(scheduler.pending()[0].request_id, "write-1")

    def test_fifo_is_preserved_within_each_operation_class(self):
        scheduler = BankPortScheduler(bank_count=1, read_ports=1, write_ports=1)
        for i in range(4):
            scheduler.submit(self.req(f"r{i}", "read"))
            scheduler.submit(self.req(f"w{i}", "write"))
        reads, writes = [], []
        for _ in range(4):
            for request in scheduler.tick().granted:
                (reads if request.operation == "read" else writes).append(request.request_id)
        self.assertEqual(reads, [f"r{i}" for i in range(4)])
        self.assertEqual(writes, [f"w{i}" for i in range(4)])

    def test_invalid_and_duplicate_requests_are_rejected(self):
        scheduler = BankPortScheduler(bank_count=1)
        with self.assertRaises(ValueError):
            scheduler.submit(self.req("bad", "atomic"))
        scheduler.submit(self.req("same", "read"))
        with self.assertRaises(ValueError):
            scheduler.submit(self.req("same", "write"))
        with self.assertRaises(ValueError):
            scheduler.submit(self.req("", "read"))
        with self.assertRaises(ValueError):
            scheduler.submit(self.req("bad-vc", "read", requester=("p", -1)))
        with self.assertRaises(ValueError):
            BankPortScheduler(bank_count=0)
        with self.assertRaises(ValueError):
            BankPortScheduler(bank_count=1, shared_ports=0)


if __name__ == "__main__":
    unittest.main()
