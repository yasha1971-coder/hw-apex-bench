# NBD-1 step 5 — slow storage, forecast before measurement

Use the identical Step 3 NYC SQLite image, pinned plans and answers, and three archive files already measured: raw (1,126,711,296 B), ACEAPEX fast 7 (385,379,556 B) and zstd-seekable 3 (315,485,269 B). Raw has 2.92× the stored bytes of fast 7. Step 3 warm full aggregation was 7.74/7.88 s for raw/fast 7. A cold full image needs another 11.27 s of I/O at 100 MB/s or 4.51 s at 250 MB/s if it is read once. Lower archive bytes benefit storage traffic, while SQLite, copying and decoder work remain.

- User forecast: fast 7 beats raw for full aggregation and ranges (potentially 2–3×), and loses for points because random reads decode a full block.
- P1 (75%): raw/fast 7 full-aggregation p50 is 1.20–1.80× at 100 MB/s and 1.05–1.50× at 250 MB/s. Both are below 2× because SQL runtime is already several seconds.
- P2 (55%): fast 7 reduces range p50 at both caps, but stays below 2× because a storage fault fetches whole pages and may read ahead.
- P3 (70%): fast 7 increases point p50 at both caps. Its cold point series reads more from the device than raw because the reader needs each complete archive member.
- P4 (95%): fast 7 reads under 55% of raw device bytes in the full aggregation, at both caps. Measure zstd as a same-run comparator without selecting from historical data.

Use a single-vCPU KVM guest on ace-core CPU0, the host kernel version and the same SQLite/libnbd/nbdkit versions. The guest has a dedicated read-only ext4 virtio disk containing the three exact files. QEMU opens that disk with cache=none (O_DIRECT) to bypass host page cache. Only nbdkit runs in a guest cgroup v2 with io.max rbps=100000000 or 250000000 on that virtio device. SQLite, FUSE and local Unix NBD transport run outside this cgroup. The host OVH-BENCH lock covers timed observations. Use Step 3 start/end load admission and retain all rejected observations.

Before each SQL workload start a fresh read-only export and SQLite mount. Drop guest page cache before opening the export. For the two prepared mmap readers, clear the mapping's page-table entries after index construction with MADV_DONTNEED, then drop guest page cache again after server startup and before SQLite setup. Verify zero resident archive pages using mincore at this boundary. Apply the same two cache resets for raw. Time startup separately, including the cold parse, and collect its device bytes separately. Query timing covers execute and materialization after SQLite setup, as before. Query-series bytes include SQLite setup and any kernel read-ahead; report also the total with archive startup bytes. Take I/O statistics in bytes from the guest cgroup io.stat for the relevant block device and cross-check with device sectors.

Replay five original rounds per cap and export. Each round has 1,000 point rowid selects, 100 windows of 4,096 rowids and one full-table aggregation grouped by PULocationID. Keep exact Step 3 query semantics, a 2 MiB SQLite cache, mmap disabled and in-memory temp, and verify all SQL rows against the pinned raw reference. Report pooled p50/p99, median per-round bytes and raw/fast 7 time ratios before rounding. Aggregation p99 is the slowest of five.

Before the grid check pinned file SHA-256, full exported SHA-256, crossing/final reads and PRAGMA integrity_check through local NBD. Confirm configured io.max and delivered read rate with a 256 MiB sequential direct read on the target device at each cap (85–105% of nominal; no warm reads). Run five paired raw A/A rounds on both rates with identical inputs before that rate's grid. Retain the Step 3 limits of 5% for p50 and batch totals, 10% for p99, and stop affected grid on failure. Warm the CPU before each timed workload outside the timed interval. Keep qemu data, control files and VM cache resets isolated from the host.

The preliminary 250 MB/s control read 256 MiB at 262.521 MB/s, just above
the registered 262.500 MB/s upper bound. Check this rate with a 512 MiB
direct read to reduce the effect of io.max's temporary burst on the average.
The 85–105% gate stays in effect. Keep the old failed record and the qualified
100 MB/s control. This qualification correction occurs before A/A or SQL timing.
