# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.router_wide_buffer_pool import RouterWideBufferPool
from nexlink_sim.router_wide_pipeline import RouterWidePipelineLedger


class RouterWidePipelineLedgerTests(unittest.TestCase):
    def setUp(self):
        self.a = ("north", 0)
        self.b = ("south", 0)
        pool = RouterWideBufferPool(
            requesters=(self.a, self.b),
            bank_capacities=(2, 2),
            guarantees=(1, 1),
        )
        self.ledger = RouterWidePipelineLedger(pool, credit_depth=2)

    def test_slot_and_credit_are_reserved_atomically(self):
        token = self.ledger.reserve_forward(self.a, 1, 0)
        self.assertIsNotNone(token)
        state = self.ledger.snapshot()
        self.assertEqual(state["occupied_slots"], 1)
        self.assertEqual(state["outstanding_credits"][self.a], 1)
        self.assertEqual(state["outstanding_credits"][self.b], 0)

    def test_credit_limit_blocks_without_consuming_global_slot(self):
        first = self.ledger.reserve_forward(self.a, 1, 0)
        second = self.ledger.reserve_forward(self.a, 1, 1)
        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertIsNone(self.ledger.reserve_forward(self.a, 1, 2))
        self.assertEqual(self.ledger.snapshot()["occupied_slots"], 2)

    def test_global_guarantee_blocks_without_consuming_credit(self):
        self.assertIsNotNone(self.ledger.reserve_forward(self.a, 1, 0))
        self.assertIsNotNone(self.ledger.reserve_forward(self.a, 1, 1))
        self.assertIsNone(self.ledger.reserve_forward(self.a, 1, 2))
        self.assertEqual(self.ledger.outstanding_credits(self.a), 2)
        self.assertEqual(self.ledger.outstanding_credits(self.b), 0)

    def test_slot_lifecycle_and_acknowledgement_conserve_both_ledgers(self):
        token = self.ledger.reserve_forward(self.a, 5, 0)
        self.ledger.arrive(token)
        self.ledger.consume(token)
        # Consumption alone does not return sender credit or free the slot.
        self.assertEqual(self.ledger.snapshot()["occupied_slots"], 1)
        self.assertEqual(self.ledger.outstanding_credits(self.a), 1)
        self.ledger.acknowledge_credit(token)
        self.assertEqual(self.ledger.snapshot()["occupied_slots"], 0)
        self.assertEqual(self.ledger.outstanding_credits(self.a), 0)

    def test_early_or_out_of_order_transitions_are_rejected(self):
        token = self.ledger.reserve_forward(self.a, 2, 0)
        with self.assertRaises(ValueError):
            self.ledger.consume(token)
        with self.assertRaises(ValueError):
            self.ledger.acknowledge_credit(token)
        self.ledger.arrive(token)
        with self.assertRaises(ValueError):
            self.ledger.arrive(token)
        self.ledger.consume(token)
        with self.assertRaises(ValueError):
            self.ledger.consume(token)

    def test_token_cannot_be_forged_or_reused(self):
        token = self.ledger.reserve_forward(self.a, 3, 0)
        forged = type(token)(token.requester, token.packet_id, token.flit_id, token.slot_index + 1)
        with self.assertRaises(ValueError):
            self.ledger.arrive(forged)
        self.ledger.arrive(token)
        self.ledger.consume(token)
        self.ledger.acknowledge_credit(token)
        with self.assertRaises(ValueError):
            self.ledger.acknowledge_credit(token)

    def test_other_requester_can_use_its_protected_guarantee(self):
        self.assertIsNotNone(self.ledger.reserve_forward(self.a, 4, 0))
        self.assertIsNotNone(self.ledger.reserve_forward(self.a, 4, 1))
        self.assertIsNotNone(self.ledger.reserve_forward(self.b, 5, 0))
        self.assertEqual(self.ledger.outstanding_credits(self.b), 1)

    def test_invalid_credit_depth_rejected(self):
        with self.assertRaises(ValueError):
            RouterWidePipelineLedger(self.ledger.pool, credit_depth=0)


    def test_long_mixed_requester_run_never_leaks_slots_or_credits(self):
        requesters = (("north", 0), ("south", 0), ("east", 1), ("west", 1))
        pool = RouterWideBufferPool(
            requesters=requesters,
            bank_capacities=(4, 4, 4),
            guarantees=(1, 1, 1, 1),
        )
        ledger = RouterWidePipelineLedger(pool, credit_depth=3)
        active = []
        next_flit = {requester: 0 for requester in requesters}

        # Deterministic adversarial schedule: cycle requesters unevenly,
        # hold some credits in the reverse path, and drain in FIFO order.
        for cycle in range(300):
            requester = requesters[(cycle * 3) % len(requesters)]
            flit_id = next_flit[requester]
            token = ledger.reserve_forward(requester, cycle, flit_id)
            if token is not None:
                next_flit[requester] += 1
                ledger.arrive(token)
                ledger.consume(token)
                active.append((cycle + (cycle % 4), token))

            due = [entry for entry in active if entry[0] <= cycle]
            active = [entry for entry in active if entry[0] > cycle]
            for _, due_token in due:
                ledger.acknowledge_credit(due_token)

            snapshot = ledger.snapshot()
            self.assertLessEqual(snapshot["occupied_slots"], snapshot["slot_capacity"])
            self.assertEqual(
                snapshot["occupied_slots"],
                sum(snapshot["outstanding_credits"].values()),
            )

        for _, token in sorted(active, key=lambda item: item[0]):
            ledger.acknowledge_credit(token)
        final = ledger.snapshot()
        self.assertEqual(final["occupied_slots"], 0)
        self.assertEqual(final["free_slots"], final["slot_capacity"])
        self.assertTrue(all(value == 0 for value in final["outstanding_credits"].values()))


if __name__ == "__main__":
    unittest.main()
