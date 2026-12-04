# H2.14 — throughput at the H2.12 bitstream

The accepted H2.13 series on ace-core CPU0 was 68.189 MB/s vs bsc 0e0 at 88.242 MB/s. Reaching 0.8× that baseline takes +3.53% D. H2.13 remains at `3ee87f3`. Reuse the seven SHA-locked DEV-2 archives, totaling 12,056,427 B, with identical entropy choices and serialization.

The decode-only H2.13 profile gathered 36,756 user-cycle samples on those archives. The profiled decoder objects matched the accepted machine code. Estimated cycles per original byte were 74.855 total, 16.930 inverse BWT, 16.163 rANS state, 6.133 CDF lookup, 2.684 CDF update and 4.358 QF MTF. The QF list shift line alone accounts for 3.891 cycles/B. The profile summary SHA-256 is `a9c70bc946525f539b591491bed08fdf877187bcfd3d68e49205d015fdd1e85a`.

One decoder variant. Reuse the existing comparison of the slot and the eight CDF boundaries for both symbol selection and update direction. The comparison mask is a prefix of true lanes. The first false lane is the exponent, and exactly those false lanes take the upper target. Leave the length-one path, scalar interval extraction, rANS state, and encoder unchanged. In the categorical short-rank list shift, shuffle the first 16 entries with a rank-indexed mask, preserving the suffix of the list. Initialize the unused entries before reading that vector. Keep the existing scalar shift for ranks 16 and up and for the other QF variants.

Forecast before code. D improves by 2–6% vs H2.13, central estimate +4%, with 50% probability of D ≥ 0.8× bsc in the same run. On the profiled composition, +3.53% needs about 2.55 fewer cycles/B. The CDF and QF MTF phases account for 13.18 cycles/B combined. Equal archive bytes and SHA-256 have probability 99%.

Gate on all seven exact archive identities, full restoration and damage rejection. Use CPU0 under OVH-BENCH, A/A <2%, ≥250 ms warmup, ≥1 s measured per observation and five alternating rounds against H2.13 and bsc 0e0. Use the same DEV-2 aggregation as H2.13 and compare the unrounded ratio. A mismatch or failed A/A ends that timing series. Silesia stays outside this experiment.
