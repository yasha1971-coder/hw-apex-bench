# NBD-1 step 4 — forecast, 2026-12-07

Use the exact Step 3 image, SQL inputs/results and QD16 offsets, and the same CPU0 host, SQLite/FUSE settings and single nbdkit worker. Exports: raw, fast 7, zstd-seekable 3, xz 64 KiB. Read-only TCP to 127.0.0.1 in a private loopback network namespace. Profiles: 10 Gbit/s, 1 Gbit/s, 1 Gbit/s with 0.20 ms added RTT (100 µs netem delay per egress), 100 Mbit/s. The plain 1 Gbit/s profile is the delay control.

Nbdkit decodes blocks before sending NBD replies. Normal NBD READ replies deliver the requested uncompressed disk bytes. The compression ratio can reduce archive storage but cannot reduce the bytes needed for the same read. Count loopback TCP bytes, including setup and ACK overhead, in each workload. Compare relative SQL p50 and QD16 throughput to the same-profile raw export using unrounded observations. This tells Yakov whether server-side compression pays back its latency when the network is constrained.

- P1 (90%): no compressed export improves SQL p50 or QD16 throughput against raw by 5% or more on any profile. Report even smaller reversals, with the size of A/A variation alongside.
- P2 (80%): at 100 Mbit/s, raw, fast 7 and zstd3 complete the whole aggregation within 5% of each other and their QD16 throughput is within 10%. The 1.127 GB image alone needs roughly 90 s at this link rate. Step 3 on Unix sockets gave 7.74/7.88/8.74 s aggregation and 265/161/62 MB/s QD16.
- P3 (90%): within each profile, QD16 uses 20,480,000 uncompressed reply payload bytes per round in all four exports. Total TX bytes including TCP/ACK overhead differ by less than 5% between exports. At 1 Gbit/s, added RTT increases point-query p50 by at least 0.15 ms for every export.
- XZ reference (80%): xz point queries remain at least 1.5× slower than raw even at 100 Mbit/s.

Retain the five original SQL rounds (1000 points, 100 ranges of 4096 rowids, one whole-image aggregation each) and five 5000-read QD16 rounds. Pin all measured helpers to CPU0, warm before each workload, keep archives in the OS cache, alternate export order, use a fresh server and mount per workload and verify all SQL rows and NBD payload bytes. Compare pooled p50/p99, sum across five SQL rounds, and median QD16 MB/s. With five aggregation observations, p99 is their maximum.

Before timing, verify archive/plugin/trace/SQL-fixture SHA-256, full exported SHA-256, the three boundary reads and PRAGMA integrity_check over TCP for all four exports. Run correctness mounts without shaping; repeat boundary reads under every shaped profile. Use the OVH-BENCH lock for timed observations. Check qdisc settings and drops and verify the link cap with a separate bulk raw TCP transfer and RTT probe. A/A uses fast 7, both lanes with identical inputs. Run five pairs in each profile for points, ranges and QD16, plus five full-aggregation A/A pairs on 10 Gbit/s. Apply Step 3 limits: p50, batch totals and throughput ≤5% spread, p99 ≤10%. Apply the same load rules to each workload independently, keep all attempts and reuse valid observations. Loopback on the host stays outside the private namespace.

## Scheduling note, 2026-12-07

Two 100 Mbit/s aggregations started at load1 0.97–0.98 and exceeded the 1.0
ceiling at the end. Three accepted aggregations started at 0.77–0.80.
Schedule the remaining 100 Mbit/s aggregates at start load1 ≤0.80.
Keep the existing xz headroom of 0.30. The acceptance checks, workload,
archive pins and predictions continue to apply. Keep all earlier receipts.

After two LOADED attempts for the same 100 Mbit/s aggregation, wait for
start load1 ≤0.45 before retrying it. The fifth fast 7 aggregation exceeded
1.0 at the end on three attempts with starting load1 0.72–0.75. This is
headroom for starts. Use the same boundary acceptance on every repeat.

The two unpaired short-admission attempts at the first xz aggregation on
100 Mbit/s both took about 129 s and ended LOADED (start 0.22/0.28, end
1.07/1.06, no foreign process above 10% at either boundary). Run the remaining
xz aggregations at 100 Mbit/s as one consecutive series. Apply the existing
OVH long-run rule to the entire series if it takes more than five minutes:
start load1 <0.30 and no foreign process above 10% at either boundary. Retain
the old short-attempt exclusions. Use a fresh server, mount and SQLite
connection for each of the five original round IDs. Record query time and TCP
bytes per round, and record the single admission for the whole series. All
other results and the experiment forecasts retain their original definitions.
