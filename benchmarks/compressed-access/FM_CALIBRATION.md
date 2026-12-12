# BENCH-AUTO-3 · FM-index

Register before the runner timing. On full hg38 chr22, with the persistent SDSL FM-index already loaded, the series of 100 exact 23-mer searches on both strands will take at most 0.1× the corresponding raw ripgrep time on at least two of three runner types (90%). Report one-time index construction, loading the finished index, stored bytes including all samples, cumulative query time at 1/10/100 and median of 15 exact 4 KiB extracts separately.

The verified chr22 input has SHA-256 `292914196668b049e0db93ef46c2460c2381ae8a49be8696837daf5a8ac13752`. Correctness preflight on Linux x86-64 restored the complete input from the 17,291,309-byte FM-index, matched all 100 both-strand hit sets against overlapping byte search, and matched three 4 KiB extracts at the start, across a 16 KiB boundary and at the end. Keep the existing search A/A gate and reject any mismatched byte, range or coordinate before publishing.
