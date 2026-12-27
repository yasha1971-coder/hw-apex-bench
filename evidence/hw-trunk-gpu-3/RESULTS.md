# HW-TRUNK-GPU-3 — H100 full and regional decode

One pinned PR #135 source and one H100 session, on the pinned chr1 and FASTQ inputs. Six ACEAPEX v2 profiles use the same stored archive for CPU and GPU restoration. The earlier CPU/H100 and CPU `--ra` tables are separate historical snapshots.

Full decode columns are median milliseconds. Both region columns give p50 / p99 in milliseconds. Stored bytes include the full required archive and container index. `A/A FAIL` withholds the affected metric, and `N/S` denotes a mode outside this harness. Every accepted numeric comparison cell is linked to its P1 receipt.

ACEAPEX checked full decode uses `flags=0`; no-verify uses `NO_VERIFY=2`. The nvCOMP full rows use the no-global-check comparison columns (same timing boundary and an external byte oracle); no separate checked nvCOMP mode was measured. For ACEAPEX, prebuilt plans and resident input are outside the VRAM timer; the H2D+decode timer includes the pinned archive transfer. The native range API has its own fixed integrity behavior without a global XXH3 mode switch, with synchronized completion and external byte verification. No checked/unchecked range pair is inferred. The comparators' full-output verification also occurs outside the timed call. nvCOMP batch entries include independent 64 KiB chunks and their indexed container overhead.

| Corpus | Codec / profile | Block | Stored B | Stored % | VRAM checked ms | VRAM no global check ms | H2D+decode checked ms | H2D+decode no global check ms | 4 KiB p50 / p99 ms | 64 KiB p50 / p99 ms |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| chr1.fa | ACEAPEX 12 default | 1 MiB | [59,471,307 · P1](gpu-public.json#L96) | [23.420 · P1](gpu-public.json#L96) | [18.313 · P1](gpu-public.json#L151) | [11.431 · P1](gpu-public.json#L181) | [19.893 · P1](gpu-public.json#L166) | [13.026 · P1](gpu-public.json#L196) | [5.851 / 7.265 · P1](gpu-public.json#L211) | [5.850 / 7.264 · P1](gpu-public.json#L474) |
| chr1.fa | ACEAPEX 12 --ra | 64 KiB | [59,726,813 · P1](gpu-public.json#L1011) | [23.520 · P1](gpu-public.json#L1011) | [10.037 · P1](gpu-public.json#L1066) | [3.171 · P1](gpu-public.json#L1096) | [11.610 · P1](gpu-public.json#L1081) | [4.771 · P1](gpu-public.json#L1111) | [1.217 / 1.456 · P1](gpu-public.json#L1126) | [1.259 / 1.590 · P1](gpu-public.json#L1389) |
| chr1.fa | ACEAPEX 12 tuned zstd | 16 KiB | [60,499,578 · P1](gpu-public.json#L1926) | [23.825 · P1](gpu-public.json#L1926) | [9.657 · P1](gpu-public.json#L1981) | [2.894 · P1](gpu-public.json#L2011) | [11.255 · P1](gpu-public.json#L1996) | [4.498 · P1](gpu-public.json#L2026) | [1.010 / 1.402 · P1](gpu-public.json#L2041) | [1.051 / 1.404 · P1](gpu-public.json#L2304) |
| chr1.fa | ACEAPEX 12 open | 1 MiB | [62,041,847 · P1](gpu-public.json#L2841) | [24.432 · P1](gpu-public.json#L2841) | [16.910 · P1](gpu-public.json#L2895) | [10.050 · P1](gpu-public.json#L2925) | [18.556 · P1](gpu-public.json#L2910) | [11.703 · P1](gpu-public.json#L2940) | [5.165 / 6.474 · P1](gpu-public.json#L2955) | [5.169 / 6.452 · P1](gpu-public.json#L3218) |
| chr1.fa | ACEAPEX 12 --ra-gpu | 64 KiB | [62,364,802 · P1](gpu-public.json#L3835) | [24.559 · P1](gpu-public.json#L3835) | [8.732 · P1](gpu-public.json#L3889) | [1.874 · P1](gpu-public.json#L3919) | [10.376 · P1](gpu-public.json#L3904) | [3.531 · P1](gpu-public.json#L3934) | [0.634 / 0.792 · P1](gpu-public.json#L3949) | [0.639 / 0.817 · P1](gpu-public.json#L4212) |
| chr1.fa | ACEAPEX 12 tuned open | 16 KiB | [63,137,491 · P1](gpu-public.json#L4829) | [24.864 · P1](gpu-public.json#L4829) | [8.961 · P1](gpu-public.json#L4884) | [2.107 · P1](gpu-public.json#L4914) | [10.626 · P1](gpu-public.json#L4899) | [3.783 · P1](gpu-public.json#L4929) | [0.438 / 0.670 · P1](gpu-public.json#L4944) | [0.446 / 0.671 · P1](gpu-public.json#L5207) |
| chr1.fa | nvCOMP Zstd | 64 KiB | [80,119,664 · P1](gpu-public.json#L5824) | [31.551 · P1](gpu-public.json#L5824) | N/S | [7.489 · P1](gpu-public.json#L5824) | N/S | [9.609 · P1](gpu-public.json#L5839) | N/S | N/S |
| chr1.fa | nvCOMP LZ4 | 64 KiB | [165,324,800 · P1](gpu-public.json#L5854) | [65.105 · P1](gpu-public.json#L5854) | N/S | [4.985 · P1](gpu-public.json#L5854) | N/S | [9.350 · P1](gpu-public.json#L5869) | N/S | N/S |
| chr1.fa | nvCOMP ANS | 64 KiB | [91,112,704 · P1](gpu-public.json#L5884) | [35.880 · P1](gpu-public.json#L5884) | N/S | [0.278 · P1](gpu-public.json#L5884) | N/S | [2.697 · P1](gpu-public.json#L5899) | N/S | N/S |
| clean.fastq | ACEAPEX 12 default | 1 MiB | [334,922,226 · P1](gpu-public.json#L5924) | [25.012 · P1](gpu-public.json#L5924) | [84.756 · P1](gpu-public.json#L5978) | [47.934 · P1](gpu-public.json#L6008) | [93.568 · P1](gpu-public.json#L5993) | [56.561 · P1](gpu-public.json#L6023) | [31.462 / 33.061 · P1](gpu-public.json#L6038) | [31.465 / 33.112 · P1](gpu-public.json#L6301) |
| clean.fastq | ACEAPEX 12 --ra | 64 KiB | [347,063,362 · P1](gpu-public.json#L6838) | [25.919 · P1](gpu-public.json#L6838) | [55.293 · P1](gpu-public.json#L6892) | [18.296 · P1](gpu-public.json#L6922) | [64.463 · P1](gpu-public.json#L6907) | [27.458 · P1](gpu-public.json#L6937) | [3.242 / 3.483 · P1](gpu-public.json#L6952) | [3.277 / 3.548 · P1](gpu-public.json#L7215) |
| clean.fastq | ACEAPEX 12 tuned zstd | 16 KiB | [354,476,103 · P1](gpu-public.json#L7752) | [26.472 · P1](gpu-public.json#L7752) | [54.136 · P1](gpu-public.json#L7806) | [17.710 · P1](gpu-public.json#L7836) | [63.455 · P1](gpu-public.json#L7821) | [27.075 · P1](gpu-public.json#L7851) | [2.246 / 2.459 · P1](gpu-public.json#L7866) | [2.273 / 2.520 · P1](gpu-public.json#L8129) |
| clean.fastq | ACEAPEX 12 open | 1 MiB | [372,431,912 · P1](gpu-public.json#L8666) | [27.813 · P1](gpu-public.json#L8666) | [67.899 · P1](gpu-public.json#L8720) | [31.415 · P1](gpu-public.json#L8750) | [77.408 · P1](gpu-public.json#L8735) | [41.154 · P1](gpu-public.json#L8765) | [21.311 / 22.468 · P1](gpu-public.json#L8780) | [21.320 / 22.521 · P1](gpu-public.json#L9043) |
| clean.fastq | ACEAPEX 12 --ra-gpu | 64 KiB | [387,553,463 · P1](gpu-public.json#L9660) | [28.943 · P1](gpu-public.json#L9660) | [48.261 · P1](gpu-public.json#L9714) | [12.029 · P1](gpu-public.json#L9744) | [58.497 · P1](gpu-public.json#L9729) | [22.274 · P1](gpu-public.json#L9759) | [2.065 / 2.294 · P1](gpu-public.json#L9774) | [2.088 / 2.195 · P1](gpu-public.json#L10037) |
| clean.fastq | ACEAPEX 12 tuned open | 16 KiB | [405,836,926 · P1](gpu-public.json#L10654) | [30.308 · P1](gpu-public.json#L10654) | [48.162 · P1](gpu-public.json#L10710) | [11.150 · P1](gpu-public.json#L10740) | [58.870 · P1](gpu-public.json#L10725) | [21.852 · P1](gpu-public.json#L10755) | [1.130 / 1.176 · P1](gpu-public.json#L10770) | [1.150 / 1.188 · P1](gpu-public.json#L11033) |
| clean.fastq | nvCOMP Zstd | 64 KiB | [360,021,984 · P1](gpu-public.json#L11650) | [26.887 · P1](gpu-public.json#L11650) | N/S | [14.906 · P1](gpu-public.json#L11650) | N/S | [24.416 · P1](gpu-public.json#L11665) | N/S | N/S |
| clean.fastq | nvCOMP LZ4 | 64 KiB | [614,099,552 · P1](gpu-public.json#L11680) | [45.861 · P1](gpu-public.json#L11680) | N/S | [12.253 · P1](gpu-public.json#L11680) | N/S | [28.458 · P1](gpu-public.json#L11695) | N/S | N/S |
| clean.fastq | nvCOMP ANS | 64 KiB | [742,753,520 · P1](gpu-public.json#L11710) | [55.469 · P1](gpu-public.json#L11710) | N/S | [1.498 · P1](gpu-public.json#L11710) | N/S | [21.075 · P1](gpu-public.json#L11725) | N/S | N/S |

## Correctness, A/A and corruption

The receipt gates verify all 12 ACEAPEX CPU/GPU archive identities, full output digests and byte-exact range hashes, the post-GPU archive recheck, six GPU smoke profiles and three nvCOMP smoke paths in both timing boundaries. All 84 timing paths restored the required bytes on valid input. A/A accepts 108/108 timing estimators.

Full decode has ten samples (five per A/A arm); each region path has two passes over the same 1,000 offsets, including both endpoints. The region p50 is the pooled median and p99 is the pooled nearest-rank 99th percentile. A/A compares the corresponding two arm estimators with a 5% limit and uses unrounded samples. p50 and p99 are gated independently; rejected quantiles remain in the public raw samples.

### Corruption controls

For each of 12 ACEAPEX archives, 22 registered mutations exercise magic, the XXH3 field and 20 payload locations. A checked path must reject or return the original data. NO_VERIFY is a diagnostic: wrong bytes on damaged input are recorded and make no valid-input timing claim. The two header controls distinguish plan validation from the checked XXH3 path.

| Corpus | Profile | Checked plan rejected | Checked status rejected | Checked identical | Checked wrong bytes | NO_VERIFY plan rejected | NO_VERIFY status rejected | NO_VERIFY identical | NO_VERIFY wrong bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chr1.fa | zstd_1m | [21 · P1](gpu-public.json#L737) | [1 · P1](gpu-public.json#L737) | [0 · P1](gpu-public.json#L737) | [0 · P1](gpu-public.json#L737) | [21 · P1](gpu-public.json#L737) | [0 · P1](gpu-public.json#L737) | [1 · P1](gpu-public.json#L737) | [0 · P1](gpu-public.json#L737) |
| chr1.fa | zstd_64k | [21 · P1](gpu-public.json#L1652) | [1 · P1](gpu-public.json#L1652) | [0 · P1](gpu-public.json#L1652) | [0 · P1](gpu-public.json#L1652) | [21 · P1](gpu-public.json#L1652) | [0 · P1](gpu-public.json#L1652) | [1 · P1](gpu-public.json#L1652) | [0 · P1](gpu-public.json#L1652) |
| chr1.fa | zstd_16k | [21 · P1](gpu-public.json#L2567) | [1 · P1](gpu-public.json#L2567) | [0 · P1](gpu-public.json#L2567) | [0 · P1](gpu-public.json#L2567) | [21 · P1](gpu-public.json#L2567) | [0 · P1](gpu-public.json#L2567) | [1 · P1](gpu-public.json#L2567) | [0 · P1](gpu-public.json#L2567) |
| chr1.fa | open_1m | [1 · P1](gpu-public.json#L3481) | [21 · P1](gpu-public.json#L3481) | [0 · P1](gpu-public.json#L3481) | [0 · P1](gpu-public.json#L3481) | [1 · P1](gpu-public.json#L3481) | [20 · P1](gpu-public.json#L3481) | [1 · P1](gpu-public.json#L3481) | [0 · P1](gpu-public.json#L3481) |
| chr1.fa | open_64k | [1 · P1](gpu-public.json#L4475) | [21 · P1](gpu-public.json#L4475) | [0 · P1](gpu-public.json#L4475) | [0 · P1](gpu-public.json#L4475) | [1 · P1](gpu-public.json#L4475) | [19 · P1](gpu-public.json#L4475) | [1 · P1](gpu-public.json#L4475) | [1 · P1](gpu-public.json#L4475) |
| chr1.fa | open_16k | [1 · P1](gpu-public.json#L5470) | [21 · P1](gpu-public.json#L5470) | [0 · P1](gpu-public.json#L5470) | [0 · P1](gpu-public.json#L5470) | [1 · P1](gpu-public.json#L5470) | [20 · P1](gpu-public.json#L5470) | [1 · P1](gpu-public.json#L5470) | [0 · P1](gpu-public.json#L5470) |
| clean.fastq | zstd_1m | [21 · P1](gpu-public.json#L6564) | [1 · P1](gpu-public.json#L6564) | [0 · P1](gpu-public.json#L6564) | [0 · P1](gpu-public.json#L6564) | [21 · P1](gpu-public.json#L6564) | [0 · P1](gpu-public.json#L6564) | [1 · P1](gpu-public.json#L6564) | [0 · P1](gpu-public.json#L6564) |
| clean.fastq | zstd_64k | [21 · P1](gpu-public.json#L7478) | [1 · P1](gpu-public.json#L7478) | [0 · P1](gpu-public.json#L7478) | [0 · P1](gpu-public.json#L7478) | [21 · P1](gpu-public.json#L7478) | [0 · P1](gpu-public.json#L7478) | [1 · P1](gpu-public.json#L7478) | [0 · P1](gpu-public.json#L7478) |
| clean.fastq | zstd_16k | [21 · P1](gpu-public.json#L8392) | [1 · P1](gpu-public.json#L8392) | [0 · P1](gpu-public.json#L8392) | [0 · P1](gpu-public.json#L8392) | [21 · P1](gpu-public.json#L8392) | [0 · P1](gpu-public.json#L8392) | [1 · P1](gpu-public.json#L8392) | [0 · P1](gpu-public.json#L8392) |
| clean.fastq | open_1m | [1 · P1](gpu-public.json#L9306) | [21 · P1](gpu-public.json#L9306) | [0 · P1](gpu-public.json#L9306) | [0 · P1](gpu-public.json#L9306) | [1 · P1](gpu-public.json#L9306) | [20 · P1](gpu-public.json#L9306) | [1 · P1](gpu-public.json#L9306) | [0 · P1](gpu-public.json#L9306) |
| clean.fastq | open_64k | [1 · P1](gpu-public.json#L10300) | [21 · P1](gpu-public.json#L10300) | [0 · P1](gpu-public.json#L10300) | [0 · P1](gpu-public.json#L10300) | [1 · P1](gpu-public.json#L10300) | [20 · P1](gpu-public.json#L10300) | [1 · P1](gpu-public.json#L10300) | [0 · P1](gpu-public.json#L10300) |
| clean.fastq | open_16k | [1 · P1](gpu-public.json#L11296) | [21 · P1](gpu-public.json#L11296) | [0 · P1](gpu-public.json#L11296) | [0 · P1](gpu-public.json#L11296) | [1 · P1](gpu-public.json#L11296) | [20 · P1](gpu-public.json#L11296) | [1 · P1](gpu-public.json#L11296) | [0 · P1](gpu-public.json#L11296) |

## Preregistered predictions

Thresholds are evaluated against unrounded accepted timings and exact stored bytes. The resident FASTQ throughput is computed as original bytes divided by elapsed time, in decimal GB/s. A rejected timing makes its prediction inconclusive. The joint four-profile latency forecast uses p50; p99 is reported separately in the main table.

| Forecast | Registered target | Observed (P1) | Verdict |
| --- | --- | --- | --- |
| Coordinator 65% | chr1 zstd 1 MiB resident 9–14 ms no-verify / 16–21 ms checked | 11.431 / 18.313 | HIT |
| Coordinator 55% | chr1 open 64 KiB resident no-verify 2.5–4.5 ms | 1.874 | MISS |
| Coordinator 65% | chr1 open 64 KiB resident checked 9–12 ms | 8.732 | MISS |
| Coordinator 55% | chr1 4 KiB p50 bands: zstd 1 MiB 4–7, zstd 64 KiB 0.5–1.2, open 64 KiB 0.25–0.5, open 16 KiB 0.2–0.4 ms | 5.851 / 1.217 / 0.634 / 0.438 | MISS |
| Coordinator 85% | FASTQ checked resident throughput ≤35 GB/s in every profile | zstd_1m 15.799, zstd_64k 24.217, zstd_16k 24.735, open_1m 19.721, open_64k 27.746, open_16k 27.803 | HIT |
| HW 70% | chr1 zstd 1 MiB resident no-verify 10–16 ms and checked ≥5 ms slower | 11.431 / 18.313 | HIT |
| HW 65% | chr1 open 64 KiB resident no-verify 2.5–5.0 ms | 1.874 | MISS |
| HW 80% | chr1 open 64 KiB 4 KiB region p50 <1 ms | 0.634 | HIT |
| HW 60% | chr1 open 64 KiB 4 KiB region p99 <1.5 ms | 0.792 | HIT |
| HW 65% | chr1 zstd 1 MiB 4 KiB region p50 >4 ms | 5.851 | HIT |
| HW 75% | FASTQ checked resident throughput ≤35 GB/s in every profile | zstd_1m 15.799, zstd_64k 24.217, zstd_16k 24.735, open_1m 19.721, open_64k 27.746, open_16k 27.803 | HIT |
| HW 70% | chr1 --ra-gpu stored bytes >3% above same-run default | +4.865% | HIT |

### chr1 H2D addition (Coordinator 70%, 1.2–2.5 ms)

The registered addition does not name one profile or verification mode. Every measured boundary below is evaluated; no single favorable cell is selected. The difference is between the accepted medians of the complete H2D+decode and resident paths.

| Profile | No-verify addition ms | Band verdict | Checked addition ms | Band verdict |
| --- | ---: | --- | ---: | --- |
| zstd_1m | 1.595 | HIT | 1.579 | HIT |
| zstd_64k | 1.600 | HIT | 1.573 | HIT |
| zstd_16k | 1.604 | HIT | 1.598 | HIT |
| open_1m | 1.653 | HIT | 1.645 | HIT |
| open_64k | 1.656 | HIT | 1.644 | HIT |
| open_16k | 1.676 | HIT | 1.665 | HIT |

## Measurement passport

Benchmark source `287f1281d347fafd042bfafdb121e28770651679`, ACEAPEX source `90f1879e90b5d2d46bc6076fc5f1bd6037d92878` (build version `2.9.3`), private receipt SHA-256 `4d7469e3cd6c7a79d78580cc4cc2329fd4c8f34cb78333bd637f007d397eecca`. One H100 run; UTC `2026-12-18T13:50:12Z` to `2026-12-18T14:19:21Z`.

| Field | Observed |
| --- | --- |
| GPU / driver | `NVIDIA H100 80GB HBM3` / `595.112.07` |
| GPU memory, MiB | `81559.0` |
| Max SM / memory clock, MHz | `1980.0` / `2619.0` |
| End SM / memory clock, MHz | `345.0` / `2619.0` |
| GPU power limit, W | `700.0` |
| CPU / architecture / logical CPUs | `Intel(R) Xeon(R) Platinum 8468` / `x86_64` / `160` |
| Host kernel | `Linux 6.8.0-149-generic x86_64 GNU/Linux` |
| Host allowed CPUs / cgroup cpu.max | `0-159` / `1700000 100000` |
| Compiler / CUDA compiler / target | `13.2.0` / `12.6.85` / `sm_90` |
| Encoder Zstd source | `916e8e70b33317d469a41ee837e47317807815c8` |
| System Zstd / OpenSSL | `1.5.5+dfsg2-2ubuntu0.1` / `3.0.13-0ubuntu3.18` |
| nvCOMP / chunk bytes | `5.3.0.16` / 65,536 |
| RunPod rate / controller elapsed | USD 4.390/h / 1905.923 s |
| Compute cost upper estimate / deletion | USD 2.324167 / confirmed |

| Corpus | Input bytes | Input SHA-256 |
| --- | ---: | --- |
| chr1.fa | 253,935,557 | `04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0` |
| clean.fastq | 1,339,040,170 | `4904f5398e602a1e7fb0f9490897f7dc2bbf36d4faf045e33dd8d0770284cf60` |

One encoder thread for all ACEAPEX archives. Exact encoder commands by profile:

| Profile | Flags |
| --- | --- |
| zstd_1m | `c --level 12 --threads 1` |
| zstd_64k | `c --level 12 --threads 1 --ra` |
| zstd_16k | `ACEAPEX_BS=16384 LIT_CHUNK=65536 FSE_CHUNK=4096 c --level 12 --threads 1` |
| open_1m | `AX_PROFILE=open c --level 12 --threads 1` |
| open_64k | `c --level 12 --threads 1 --ra-gpu` |
| open_16k | `AX_PROFILE=open ACEAPEX_BS=16384 LIT_CHUNK=65536 FSE_CHUNK=4096 c --level 12 --threads 1` |

Build and plan flags:

- `CPU archive flags: c --level 12 --threads 1; clean env; six profiles per encode_archives.sh; make ZSTD_SRC=<pinned-zstd> aceapex`
- `GPU flags: make GPU_ARCH=-arch=sm_90 NVCOMP=<pinned-nvcomp5> gpu-lib; nvcc -O3 -std=c++17 -arch=sm_90`
- `GPU plan flags: ACEAPEX_GPU_VALIDATE_ZSTD outside timer; flags=0 verified / NO_VERIFY=2 unverified; range has no global hash verification; wall clock to stream synchronization`

Actual expanded compiler and linker flags from the measured build (`<build>` denotes its temporary build root):

- `g++ -std=c++17 -O3 -march=native -funroll-loops -DACEAPEX_CLI -DAX_BWT -Ithird_party/libsais/include -I<build>/zstd-src/lib -Isrc -c`
- `g++ -std=c++17 -O2 -march=native -Ithird_party/libsais/include -c`
- `cc -O3 -march=native -Ithird_party/libsais/include -c`
- `cc -O3 -march=native -I<build>/zstd-src/lib -I<build>/zstd-src/lib/common -c`
- `-lpthread build/zstd/libzstd.a`
- `nvcc -std=c++17 -O3 -arch=sm_90 -Isrc -shared -Xcompiler -fPIC -Xlinker -soname=libaceapex_gpu.so.1`
- `-DACEAPEX_GPU_NVCOMP -I<build>/nvcomp/nvidia/libnvcomp/include -L<build>/nvcomp/nvidia/libnvcomp/lib64 -l:libnvcomp.so.5 -lzstd`

Binary and harness SHA-256 values, every archive SHA-256, output SHA-256, raw timing sample, A/A input, stream geometry, and scratch allocation are in the [P1 public receipt](gpu-public.json). The allowlisted projection has the numeric and cryptographic evidence. Raw controller and worker logs are retained privately.

[Preregistration and prediction thresholds](CALIBRATION.md) · [Numeric receipt and source identities](gpu-public.json)
