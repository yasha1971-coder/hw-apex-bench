# NBD-1 step 4

```bash
bash evidence/nbd1-step4/reproduce.sh WORK STEP3_WORK
```

The script uses the Step 3 work directory with the original archives, plugins,
SQLite fixtures, NBD trace and nbdfuse. Run on ace-core with the same CPU0
affinity. Run in a shell that can create a private user, network and mount
namespace. No host qdisc changes or host TCP listeners are needed.

All timed endpoints bind the private loopback. A rate is configured through
`tc netem` for traffic on that interface, including TCP ACKs. On the delayed
1 Gbit/s profile, 100 µs per egress adds approximately 0.20 ms to RTT.
A bulk NBD read verifies the delivered payload rate and the ping probe checks
RTT. The NBD receiver still gets the original bytes. TCP TX counters include
headers, ACKs and connection setup.

Each timed observation has its own admission receipt and can resume from
`receipts.jsonl`. Control transfers and the comparison hold OVH-BENCH over
the timed observations. Full image hashing and SQLite integrity checks run
on unshaped private TCP. The per-profile control rechecks crossing and final
reads under shaping.

The last xz aggregations at 100 Mbit/s may share a single long-run admission
receipt. Each round still opens a fresh server and mount and contributes its
own SQL latency and byte count. The raw receipts distinguish this series from
independently admitted observations.
