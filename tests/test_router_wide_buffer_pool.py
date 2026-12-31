# SPDX-License-Identifier: Apache-2.0
import unittest

from nexlink_sim.router_wide_buffer_pool import RouterWideBufferPool


class RouterWideBufferPoolTests(unittest.TestCase):
    def setUp(self):
        self.a = ("north", 0)
        self.b = ("south", 0)

    def test_global_capacity_and_slot_lifecycle_are_conserved(self):
        pool = RouterWideBufferPool(
            requesters=(self.a, self.b), bank_capacities=(2, 2),
            guarantees=(1, 1), mapping="dynamic",
        )
        initial = pool.snapshot()
        slot = pool.reserve(self.a, 7, 0)
        self.assertIsNotNone(slot)
        self.assertEqual(pool.free_count, 3)
        pool.advance(slot, "resident")
        pool.advance(slot, "release_pending")
        # Release-pending is still occupied; no premature reuse.
        self.assertEqual(pool.free_count, 3)
        pool.release(slot)
        self.assertEqual(pool.free_count, 4)
        self.assertEqual(sum(pool.bank_capacities), pool.capacity)
        self.assertEqual(len(initial), pool.capacity)

    def test_borrowing_never_consumes_another_requesters_unmet_guarantee(self):
        pool = RouterWideBufferPool(
            requesters=(self.a, self.b), bank_capacities=(3,),
            guarantees=(1, 1),
        )
        slots = [pool.reserve(self.a, 1, index) for index in range(3)]
        self.assertEqual(sum(slot is not None for slot in slots), 2)
        self.assertEqual(pool.occupancy(self.a), 2)
        self.assertEqual(pool.free_count, 1)
        self.assertEqual(pool.protected_free(), 1)
        self.assertIsNone(pool.reserve(self.a, 1, 3))
        self.assertIsNotNone(pool.reserve(self.b, 2, 0))

    def test_guarantee_is_protected_across_input_ports_not_just_vcs(self):
        east = ("east", 0)
        west = ("west", 1)
        pool = RouterWideBufferPool(
            requesters=(self.a, east, west),
            bank_capacities=(2, 2), guarantees=(1, 1, 1),
        )
        self.assertIsNotNone(pool.reserve(self.a, 1, 0))
        self.assertIsNotNone(pool.reserve(self.a, 1, 1))
        # Two free slots remain, exactly enough for east and west guarantees.
        self.assertIsNone(pool.reserve(self.a, 1, 2))
        self.assertIsNotNone(pool.reserve(east, 2, 0))
        self.assertIsNotNone(pool.reserve(west, 3, 0))

    def test_duplicate_flit_cannot_double_allocate(self):
        pool = RouterWideBufferPool(
            requesters=(self.a,), bank_capacities=(2,),
        )
        pool.reserve(self.a, 4, 1)
        with self.assertRaises(ValueError):
            pool.reserve(self.a, 4, 1)

    def test_release_before_acknowledged_consumption_is_rejected(self):
        pool = RouterWideBufferPool(
            requesters=(self.a,), bank_capacities=(1,),
        )
        slot = pool.reserve(self.a, 1, 0)
        with self.assertRaises(ValueError):
            pool.release(slot)
        pool.advance(slot, "resident")
        with self.assertRaises(ValueError):
            pool.release(slot)

    def test_illegal_transitions_and_invalid_configurations_are_rejected(self):
        pool = RouterWideBufferPool(
            requesters=(self.a,), bank_capacities=(1,),
        )
        slot = pool.reserve(self.a, 1, 0)
        with self.assertRaises(ValueError):
            pool.advance(slot, "release_pending")
        with self.assertRaises(ValueError):
            RouterWideBufferPool(requesters=(self.a, self.a), bank_capacities=(1,))
        with self.assertRaises(ValueError):
            RouterWideBufferPool(requesters=(self.a,), bank_capacities=(0,))
        with self.assertRaises(ValueError):
            RouterWideBufferPool(
                requesters=(self.a, self.b), bank_capacities=(1,), guarantees=(1, 1)
            )

    def test_bank_mapping_is_deterministic_and_respects_bank_inventory(self):
        requesters = (("north", 0), ("south", 1), ("east", 2))
        for mapping in ("dynamic", "port_local", "vc_interleaved", "xor"):
            pool = RouterWideBufferPool(
                requesters=requesters, bank_capacities=(2, 2, 2), mapping=mapping,
            )
            for index, requester in enumerate(requesters):
                self.assertIsNotNone(pool.reserve(requester, index, 0))
            self.assertEqual(sum(pool.bank_occupancy()), 3)
            self.assertEqual(pool.capacity, 6)


if __name__ == "__main__":
    unittest.main()
