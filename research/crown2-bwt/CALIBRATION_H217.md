# H2.17 — large pages for the libsais inverse workspace

The accepted H2.15 was 74.489 MB/s vs bsc 0e0 at 88.129 MB/s. H2.16's decode-loop variant was slower in all five pairs. Start H2.17 independently from H2.15 and retain all seven locked DEV-2 archive identities and 12,056,427 B of H2.12 bitstream.

The exact H2.15 profile assigns 16.707 of 68.674 cycles per original byte (24.33%) to the inverse BWT. Its largest inverse source line looks up the decoded symbol following the dependent workspace traversal. The 4-byte-per-position workspace spans thousands of base pages on the multi-MiB inputs. ace-core reports Linux THP in madvise mode and 2 MiB huge pages. This makes page translation a concrete candidate. The original profile did not attribute TLB misses to individual lines, so the possible benefit is uncertain. Profile summary SHA-256 `9ea167c8319980b23e6ab0a66ad00dd40706684e3d2265aacb4bc0d2fad6ed89`.

One change in the Linux inverse wrapper. For a workspace at least 2 MiB, request an aligned allocation rounded to 2 MiB and advise THP for the allocation only. On failure, take the accepted allocation path. Allocate and free on every call, inside the same timed boundary. Keep the pinned libsais build, input/output layout, index validation, framing, and serialized bytes. Leave the encoder, shared host settings, and bsc unchanged.

Forecast before code. The expected D change is +2–8% versus H2.15, centered at +4%, with 45% probability for this interval and 2% for parity with same-run bsc. Exact archive identity has probability 99%. The larger pages can reduce translation work but do not change the workspace's cache footprint or the cost of its dependent loads.

Verify archive SHA-256, full restoration and damage rejection before timing. Use the same ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, measurement ≥1 s per observation, and five alternating rounds against H2.15 and bsc. Promote a change if the complete score improves by at least 1% and is higher in at least four of five paired rounds. Score parity using the exact same-run ratio. No Silesia.
