# Scheduled and burst traffic

Demand.release_cycle enables open-loop time-varying workloads.


## Throughput measurement window

For scheduled traffic, throughput is computed over the active experiment window:
`max(1, latest_packet_completion - earliest_packet_release)`. This excludes
idle time before the first scheduled release, so shifting an otherwise
identical workload later in absolute simulation time does not change its
reported throughput. `makespan_cycles` and packet completion timestamps remain
absolute. For an all-cycle-zero workload, the measurement start is zero and
the result preserves the prior makespan-based denominator. The one-cycle floor
defines degenerate zero-duration episodes.
