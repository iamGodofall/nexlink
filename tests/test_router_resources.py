import unittest

from nexlink_sim.router_resources import VCGrant, VCRequest, VirtualChannelAllocator


class VirtualChannelAllocatorTests(unittest.TestCase):
    def setUp(self):
        self.allocator = VirtualChannelAllocator(("east", "west"), 2)

    def test_allocates_distinct_vcs_and_exhausts_cleanly(self):
        a = VCRequest("north", 0, 10)
        b = VCRequest("south", 1, 11)
        c = VCRequest("north", 1, 12)
        ga = self.allocator.allocate("east", a)
        gb = self.allocator.allocate("east", b)
        self.assertEqual((ga.output_vc, gb.output_vc), (0, 1))
        self.assertIsNone(self.allocator.allocate("east", c))
        self.allocator.assert_invariants()

    def test_same_request_is_idempotent(self):
        request = VCRequest("north", 0, 4)
        first = self.allocator.allocate("east", request)
        second = self.allocator.allocate("east", request)
        self.assertEqual(first, second)
        self.assertEqual(sum(x is not None for x in self.allocator.snapshot()["east"]), 1)

    def test_release_requires_exact_owner(self):
        request = VCRequest("north", 0, 4)
        grant = self.allocator.allocate("east", request)
        forged = VCGrant("east", grant.output_vc, VCRequest("north", 0, 5))
        with self.assertRaises(RuntimeError):
            self.allocator.release(forged)
        self.allocator.release(grant)
        self.assertIsNone(self.allocator.owner("east", grant.output_vc))

    def test_released_vc_can_be_reused(self):
        first = VCRequest("north", 0, 1)
        second = VCRequest("south", 0, 2)
        grant = self.allocator.allocate("east", first)
        self.allocator.release(grant)
        replacement = self.allocator.allocate("east", second)
        self.assertEqual(replacement.output_vc, 1)  # rotating VC allocation
        self.allocator.assert_invariants()

    def test_round_robin_switch_fairness(self):
        a = VCRequest("north", 0, 1)
        b = VCRequest("south", 0, 2)
        c = VCRequest("west", 1, 3)
        winners = [
            self.allocator.arbitrate("east", (a, b, c))
            for _ in range(6)
        ]
        self.assertEqual(winners, [a, b, c, a, b, c])

    def test_switch_arbitration_is_per_output(self):
        a = VCRequest("north", 0, 1)
        b = VCRequest("south", 0, 2)
        self.assertEqual(self.allocator.arbitrate("east", (a, b)), a)
        self.assertEqual(self.allocator.arbitrate("west", (a, b)), a)
        self.assertEqual(self.allocator.arbitrate("east", (a, b)), b)


    def test_one_input_vc_cannot_own_two_output_vcs(self):
        request = VCRequest("north", 0, 50)
        self.allocator.allocate("east", request)
        with self.assertRaises(RuntimeError):
            self.allocator.allocate("west", request)
        self.allocator.assert_invariants()

    def test_one_input_vc_cannot_start_two_wormhole_packets(self):
        manager = WormholeVCLeaseManager(self.allocator)
        first = VCRequest("north", 0, 60)
        second = VCRequest("north", 0, 61)
        manager.forward_flit("east", first, FlitKind.HEAD)
        with self.assertRaises(RuntimeError):
            manager.forward_flit("west", second, FlitKind.HEAD)

    def test_invalid_configuration_and_requests(self):
        with self.assertRaises(ValueError):
            VirtualChannelAllocator((), 2)
        with self.assertRaises(ValueError):
            VirtualChannelAllocator(("east",), 0)
        with self.assertRaises(ValueError):
            VCRequest("north", -1, 1)
        with self.assertRaises(KeyError):
            self.allocator.allocate("up", VCRequest("north", 0, 1))


if __name__ == "__main__":
    unittest.main()
