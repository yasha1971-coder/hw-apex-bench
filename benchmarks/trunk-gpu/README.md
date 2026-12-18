# Genomic storage, CPU and H100

This benchmark uses the released ACEAPEX v2.9.2 commit `e2cb0463c30d6d3dcce7321cc0ac80f779a09b30` at its default v2 level 12. The two inputs are the [UCSC hg38 chr1 FASTA](https://hgdownload.soe.ucsc.edu/goldenPath/hg38/chromosomes/chr1.fa.gz) and the first 20,000,000 lines of the public [ENA ERR194147 paired read 1](https://www.ebi.ac.uk/ena/browser/view/ERR194147). Both are admitted by SHA-256. The H100 run checks the archive SHA-256 of both CPU-produced archives before timing. The complete CPU and GPU results and raw receipts are in `evidence/hw-trunk-gpu-1/`.

## Free CPU reproduction

On Linux with a C/C++ toolchain, zlib development headers, Git, curl and Python 3, from the repository root:

```bash
work=$(mktemp -d)
mkdir "$work/build" "$work/receipts"
CPU_BUILD_JOBS=2 bash benchmarks/trunk-gpu/build_cpu.sh "$work/build"
python3 benchmarks/trunk-gpu/monthly_cpu.py --build "$work/build" \
  --work "$work/work" --output "$work/receipts"
```

The runner downloads the pinned inputs, validates the archives and executes the timed paths. CPU t16 requires a CPU capacity of at least 16; the free hosted runner explicitly reports unavailable t16 cells. The workflow `Genomic CPU and GPU compatibility preflight` provides a monthly build and free CPU refresh with artifact retention. On a shared measurement host, hold its benchmark lock for the entire timed invocation in `cpu.py`. `--measure` requires `HW_TRUNK_LOCKED=1`; use this only while the host's benchmark lock is held. Inspect the A/A and load gates before accepting results.

## H100

Use the existing pinned CUDA image and RunPod worker in the manually dispatched `GPU / VRAM benchmark` workflow. Its free preflight must build both `trunk_ace_gpu` and `trunk_nv_gpu`, pass a byte round trip, and signal `trunk_verified=true`. The paid run requires an explicit owner dispatch selecting the trunk table and the pinned evidence volume. The controller caps compute and verifies deletion. The schedule runs the free workflow only.

The GPU archive and range SHA checks use the released GPU API. Full decode timing separates device-resident input from pinned H2D + decode. The native range path measures completion per individual request on device-resident input. Hashing and result verification are independent of timing. nvCOMP Zstd/LZ4/ANS use batched 64 KiB chunks with a size-accounted benchmark envelope, a separate codec path from Zstd-seekable on CPU.

To audit the published, allowlisted H100 observations on any Python host:

```bash
python3 benchmarks/trunk-gpu/verify_gpu_receipt.py \
  --public evidence/hw-trunk-gpu-1/gpu-public.json --output verified.json \
  --benchmark-sha 3dec241b94b2671bb29e4b5b6dd76655301e65e8
```

The public record carries all original numeric timing samples, input/output/archive hashes, and an allowlisted build and lifecycle passport. It includes the SHA-256 of the separately retained original receipt. Its final GPU clock query failed after timing; the verifier retains this status and checks all measurement rows. The raw CPU timing projections similarly remove paths and process identities while preserving samples, output hashes, and control decisions.

Reproduce the recorded joint table from the published observations, including the selective CPU retries:

```bash
evidence=evidence/hw-trunk-gpu-1
python3 benchmarks/trunk-gpu/render_results.py \
  --cpu-chr1 "$evidence/cpu-chr1.jsonl" --cpu-fastq "$evidence/cpu-fastq.jsonl" \
  --cpu-chr1-retry "$evidence/cpu-chr1-retry1.jsonl" --cpu-fastq-retry "$evidence/cpu-fastq-retry1.jsonl" \
  --gpu-public "$evidence/gpu-public.json" --benchmark-sha 3dec241b94b2671bb29e4b5b6dd76655301e65e8 \
  --output results-recomputed.md
cmp "$evidence/RESULTS.md" results-recomputed.md
```
