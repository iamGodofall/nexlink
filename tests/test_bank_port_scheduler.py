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
        self.assertEqual({item.request_id for item in result.granted}, {"r0", "w0"})
        self.assertEqual(result.pending, ())

    def test_single_port_makes_reads_and_writes_compete_fifo(self):
        scheduler = BankPortScheduler(bank_count=1, shared_ports=1)
        scheduler.submit(self.req("w0", "write"))
        scheduler.submit(self.req("r0", "read"))
        first = scheduler.tick()
        second = scheduler.tick()
        self.assertEqual([item.request_id for item in first.granted], ["w0"])
        self.assertEqual([item.request_id for item in second.granted], ["r0"])

    def test_independent_port_saturation_does_not_block_other_operation(self):
        scheduler = BankPortScheduler(bank_count=1, read_ports=1, write_ports=1)
        scheduler.submit(self.req("r0", "read"))
        scheduler.submit(self.req("r1", "read"))
        scheduler.submit(self.req("w0", "write"))
        result = scheduler.tick()
        self.assertEqual({item.request_id for item in result.granted}, {"r0", "w0"})
        self.assertEqual([item.request_id for item in result.pending], ["r1"])

    def test_fifo_service_bounds_wait_for_finite_backlog(self):
        scheduler = BankPortScheduler(bank_count=1, shared_ports=1)
        for index in range(7):
            scheduler.submit(self.req(f"q{index}", "read" if index % 2 else "write"))
        observed = []
        for _ in range(7):
            observed.extend(item.request_id for item in scheduler.tick().granted)
        self.assertEqual(observed, [f"q{index}" for index in range(7)])
        self.assertEqual(scheduler.pending(), ())

    def test_banks_progress_independently(self):
        scheduler = BankPortScheduler(bank_count=2, shared_ports=1)
        scheduler.submit(self.req("slow-bank", "read", bank=0))
        scheduler.submit(self.req("other-bank", "write", bank=1))
        result = scheduler.tick()
        self.assertEqual({item.request_id for item in result.granted},
                         {"slow-bank", "other-bank"})

    def test_invalid_and_duplicate_requests_are_rejected(self):
        scheduler = BankPortScheduler(bank_count=1)
        with self.assertRaises(ValueError):
            scheduler.submit(self.req("bad", "atomic"))
        scheduler.submit(self.req("same", "read"))
        with self.assertRaises(ValueError):
            scheduler.submit(self.req("same", "write"))
        with self.assertRaises(ValueError):
            BankPortScheduler(bank_count=0)
        with self.assertRaises(ValueError):
            BankPortScheduler(bank_count=1, shared_ports=0)


if __name__ == "__main__":
    unittest.main()
