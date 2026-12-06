# CROWN-3 step 0 — preregistration, 2026-12-06

The table determines whether step 1 should target encoder throughput, decode at comparable density, or density itself. The test compares unmodified aceapex dev `862714fcb6a2b8ad4ff7a9d8c239771c914bc8d7` with misa77 v0.9.0 on ace-core. Use all published fast levels 1–8 in the new numbering and all misa77 v0.9.0 levels, including the entropy profile 11–13. The auxiliary rows are LZ4 Frame 1/9/12 (LZ4 1.11.0) and zxc 1/3/5 (1.0.0). Run the same lzbench executable at `5506d5c8420b65042f3ccb7edc895b4329fb9bb4` for every point. The ACEAPEX adapter must pass API levels 1–8 directly. The old adapter's +10 would select the wrong profile at this pin.

## Evidence and forecasts

The archived CROWN-3a method records 44.95% / 10,051 MB/s for old fast 3 and 41.79% / 9,478 MB/s for old fast 7 on silesia, versus old misa77 points 44.60% / 9,527 MB/s and 42.65% / 9,965 MB/s. The stronger silesia A/A method later put the stock fast 3 at 9,581 MB/s against misa77 0 at 9,724 MB/s. The old levels and releases are historical anchors. On the DEV-L byte probe, optimal parsing improved density on all three inputs. Its change in token count ranged from −7% to +1%. The following predictions are for the new pins, with low confidence on input classes without prior same-host misa77 0.9.0 data.

| Corpus | Prediction for pure-LZ misa77 dominance | Predicted ratio of misa77 C to fast C at comparable density |
| --- | --- | --- |
| silesia | No misa77 point dominates fast 1–2. At least one of misa77 4–5 dominates at least one of fast 6–8 (55%). | 2–8× on the nearest pure-LZ pair involving fast 5–8 (55%). |
| DEV-L Python | At least one of misa77 4–5 dominates at least one of fast 6–8 (50%). | 2–8× on the nearest pure-LZ pair involving fast 5–8 (45%). |
| DEV-L x86 shared libraries | No misa77 point dominates fast 1. At least one of misa77 2–5 dominates at least one of fast 3–8 (50%). | 1.5–6× on the nearest pure-LZ pair involving fast 5–8 (45%). |
| DEV-L XML/HTML/SVG | At least one of misa77 3–5 dominates at least one of fast 5–8 (55%). | 2–8× on the nearest pure-LZ pair involving fast 5–8 (45%). |
| enwik8 | No misa77 point dominates fast 1–2. At least one of misa77 4–5 dominates at least one of fast 6–8 (55%). | 2–8× on the nearest pure-LZ pair involving fast 5–8 (50%). |

The entropy profile is expected to set a denser endpoint than fast 8 on at least four of the five corpora (70%). For C forecasts choose the pair with the smallest absolute ratio difference among misa77 1–6 and fast 5–8. Comparable density means at most 0.50 percentage points apart. Mark the C forecast untestable on a corpus if there is no pair within that band.

## Inputs and comparison

Silesia is the 211,947,520-byte reference TAR, SHA-256 `a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`. enwik8 is 100,000,000 bytes, SHA-256 `2b49720ec4d78c3c9fabaee6e4179a5e997302b3a70029f30f2d582218c024a8`. Treat each named DEV-L component as a separate input. The supplied method gives 16 MiB Python (`941ccbd1…`), 16 MiB x86 shared libraries (`3f42de70…`), and 8 MiB XML/HTML/SVG (`85eb90e7…`). Use exact input copies with recorded full SHA-256. A missing input may leave a dataset pending while other verified datasets proceed.

Pin CPU0 and one thread in the benchmark and in each codec. Use the whole file in memory and each codec's native archive output. Each of five rotated rounds contains one observation per point. Immediately before every timed observation run the same point warm for at least 1 s per phase. In the scored observation require at least 1 s per phase and use lzbench's median times. Measure C and D as input bytes divided by the outer median time. Each point must pass lzbench's full-size and bytewise round-trip check. Require equal stored bytes across all five observations. Check the SHA-256 of each input before and after timing.

For each corpus, A/A compares two identical LZ4 Frame 1 lanes interleaved over five observations each. Both C and D must have median spread (max/min − 1) ≤ 2%, with equal stored bytes and valid round trips. An A/A failure withholds the corpus and retains the receipts. Use `flock /run/lock/ovh-bench.lock` for timed work. Capture UTC, load1, other load fields and nproc at both boundaries. An observation with load1 > 1.0 at either boundary does not enter the medians. Keep all attempts and retry after admission. Yield to active TRINITY benchmark work. Use the same binary and input on resume and keep admitted observations. No benchmark or result is published.

Use unrounded stored bytes and decompression times for Pareto dominance. A row dominates another when it has no larger archive and no slower decode, with at least one strict improvement. C is descriptive on the frontier. For each misa77 frontier point, first check whether any ACEAPEX row is within 0.50 percentage points of its density or denser. If there is no such row, classify the gap as density (c). If there is such a row but all are more than 2% slower in D, classify the gap as decode at comparable or better density (b). Otherwise compare C with the fastest ACEAPEX row meeting both tolerances. An ACEAPEX C deficit over 2% is encoding-only (a). Report the underlying rows and ratios, and record points without a gap.

Method source: Claude, CROWN3A_METHOD_2026-11-29.md. The token-composition result motivates diagnosis after the table. This step makes no changes to codec source or formats.

## 2026-12-06 — CROWN-1 long-observation admission and DEV-L provenance

Yakov authorized applying the CROWN-1 arbiter rule of 2026-12-04. An observation taking strictly more than five minutes is admitted if start load1 is strictly below 0.3 and no foreign process is above 10% CPU in the instantaneous top samples at either boundary. End load1 remains in the receipt. The long-observation decision uses the start load and both CPU samples. For observations up to and including five minutes, retain load1 ≤ 1.0 at both boundaries. Duration covers the warm and measured lzbench invocations for that observation. Keep CPU0, the shared lock, A/A, round trips, five scored observations, and all forecasts unchanged.

The two completed silesia fast 5 attempts started at load1 0.97 and 0.83, so both remain LOADED under the amendment. Preserve the receipts. Other admitted short observations retain their original standing. Any further old long receipt needs evidence for the amended admission to count.

DEV-L comes from the original Claude container archive `DEV-L_crown3a.tar.xz`, SHA-256 `58e5c9871d338c996cbf279f310dedd57350dad72acc8860faa9dbbc8a0f5e4c`. Validate its `SHA256SUMS` on ace-core with `sha256sum -c`. Map `text.bin`, `x86.bin` and `xml.bin` to the three separate study inputs. The archive and per-file hashes establish provenance. The original build recipe is unavailable.
