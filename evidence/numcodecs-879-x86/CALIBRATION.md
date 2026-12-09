# NUMCODECS-879-X86 · preregistration

Numcodecs `444a5429f430a99c7a866581969bcc7a748edd70`, c-blosc2 wrap `d77f4b9167c72ac97bc3f4c0644bf46f77c8d71f`, release, two separate Python 3.12 environments with identical dependencies, ace-core EPYC 4344P pinned CPU 0, one thread. Use [mkitti's benchmark](https://github.com/zarr-developers/numcodecs/pull/879#issuecomment-6301986335), the unchanged source block with its digest, seeded cumulative sums, shuffle, level 5, best of 40. Extend the same method with lz4 uint16 1 MiB on blosc2 with blocksize 262144. Supplement the author's untimed warm-up with at least 250 ms per timing cell. Both timed A/A passes use the same environments and observations.

| Forecast | Coordinator | HW |
|---|---:|---:|
| P1 · default lz4 uint16 1 MiB D, blosc2/blosc1 < 1 | 75% | 70% |
| P2 · default lz4 float32 1 MiB D, blosc2/blosc1 ≥ 0.8 | 60% | 80% |
| P3 · none of the eight default rows gains ≥3× D | 80% | 90% |
| P4 · forced 262144-byte block, lz4 uint16 1 MiB D, blosc2/default blosc1 ≥ 0.95 | 70% | 70% |

Full two-pass A/A on each backend. Reject all timing numbers if any encode or decode row differs by more than 3% relative to the pair mean. Verify the platform and build identity, SIMD shuffle in c-blosc1, every array restored, no memcpy chunks, typesize 2/4/8, and compatible chunks in both directions. Record absolute rates and pre-rounding values in the raw JSON. A forced block below the registered threshold calls the block-size interpretation into question. Stop and retain build logs if blosc2 cannot build within two hours.
