# Shared buffer pool with protected VC guarantees

A shared physical-capacity abstraction can reduce stranded per-VC slots, but unrestricted borrowing can starve another VC. This model gives each VC a protected minimum guarantee.

Let total capacity be C and VC i occupancy and guarantee be o_i and g_i. Free capacity is F = C - sum(o_i). A candidate slot for VC k is admitted only when F > 0 and F - 1 >= sum(i != k) max(0, g_i - o_i). The grant therefore leaves every other VC's unmet minimum available.

HEAD claims an exclusive VC; BODY and TAIL stay pinned. Receiver consumption frees one shared slot; TAIL consumption releases ownership. Exhaustive tests check total capacity, unique ownership, FIFO order and guarantee preservation, including an actual borrowing state.

This is an abstract finite-state model, not an integrated timed router, SRAM implementation, or measured performance result. It does not establish area, timing, power, fragmentation, fairness or throughput advantages. Shared allocation may add arbitration and critical-path cost. The next step is controlled fixed-versus-shared workload comparison and timed credit integration.
