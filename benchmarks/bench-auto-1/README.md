# BENCH-AUTO-1 CPU

The [CPU workflow](../../.github/workflows/bench-auto-cpu.yml) runs by manual dispatch on `main` in the public `yasha1971-coder/hw-apex-bench` repository. It uses the standard GitHub-hosted `ubuntu-24.04` runner, which is free for public repositories. The default `smoke` input verifies round trips on a deterministic 4 KiB fixture and publishes no measurements. The `silesia` input opens at 00:00 UTC on 2026-12-14, after 13 December. Before that date the workflow rejects a Silesia dispatch before the checkout, build or measurement. [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners#standard-github-hosted-runners-for-public-repositories)

The upstream lzbench revision is pinned. The driver builds ACEAPEX default 1/3 and fast 1/3, misa77 1/3, zstd 1/3 and LZ4. It checks the complete roster and the round-trip status on smoke before accessing Silesia. In full mode it verifies both downloaded gzip and decompressed TAR hashes. It benchmarks one codec thread on a recorded vCPU, with splitting disabled and the full output in RAM. Each timed cell follows a separate ≥1 s lzbench warm run for the same codec and pinned CPU. The measurement process prefaults its own buffers. A/A on zstd 1 requires spread below 5% for both C and D and identical archive sizes. A successful comparison rotates all nine configurations through three rounds. Each round keeps the lzbench median, and the reducer keeps the median of those three values and exact compressed bytes.

On a successful Silesia run the table appears in the public Actions run summary. The artifact includes the table, complete raw timing CSVs and round order, the runner and compiler record, the source/input/binary fingerprints and a manifest for those files. Build logs, corpus bytes, binaries and checkout trees stay outside the artifact. A failed gate produces no public table. Absolute speeds apply to the observed hosted CPU and input. The workflow measures whole-file CPU throughput. Resident random-access results use a separate harness. [lzbench pin](https://github.com/inikep/lzbench/tree/5506d5c8420b65042f3ccb7edc895b4329fb9bb4)

The forecast for the smoke gate is 95% that the pinned upstream builds and all nine rows are present with successful round trips. Full-run values require a separate forecast before the `silesia` dispatch. Local Linux correctness check:

```sh
python3 benchmarks/bench-auto-1/cpu.py --mode smoke --out /tmp/bench-auto-cpu-smoke
```

## Checked locally, 03.12.2026

Ubuntu WSL2 on Intel i7-1355U built the exact lzbench pin and verified all nine 4 KiB rows. The executable SHA-256 was `78c6d848368c3cbcb402b69c7db0f0d8e82c89b11343ded93fb50b714edd0a63`. The private smoke bundle SHA-256 was `4479bfa2a3d953a838dcf7d464801e39318a1f01a91cdb0cfafddd785ddb5514`. Independent synthetic checks covered the YAML guards, duplicate/missing or invalid CSV rows, the A/A stop, archive-size drift and nine-row reduction. The local run did not use Silesia or dispatch a GitHub Actions job.
