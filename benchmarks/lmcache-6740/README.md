# Buffered filesystem L2 serving on NVIDIA L4

This is an independent serving check of [LMCache PR 6740](https://github.com/LMCache/LMCache/pull/6740) at `ea6bb884fdb1706a17aa9f8cb3cfb167a0fe2304`. A single BF16 SmolLM2-135M-Instruct snapshot supplied 128 prefixes with two KV chunks per prefix. vLLM 0.35.0 replayed the same requests through the buffered filesystem L2 adapter with host L1 cleared before each arm. The two framed arms enabled `framed_variable_length` and decoded on the CPU before H2D. The raw arms bracketed them.

## Verify the published replay log

From the repository root, using Python 3.9 or later:

```bash
python3 benchmarks/lmcache-6740/verify.py
```

[`replay.tsv`](replay.tsv) is an allowlisted export from the L4 request and host KV check logs. It contains each request's anonymous arm, prefix ordinal, host L1 and filesystem L2 hits, vLLM CUDA-retrieved block count, number of restored host KV chunks that passed SHA-256, and first-token ID. LMCache chunks and vLLM blocks have different sizes. The SHA comparisons ran on the actual restored host buffers before H2D.

The verifier recounts 128/128 L2 hits with CUDA retrieval and 256/256 host KV matches in each arm. First-token IDs agree on all 128 requests across all four arms. The TSV carries check outcomes. Repeating the SHA comparisons requires fresh KV buffers. The experiment covers the buffered serving route with host deserialization. The upstream tests below exercise the filesystem record boundaries directly.

## Replay on an existing L4 runtime

Run on Linux x86-64 with an NVIDIA L4, NVIDIA driver 580 or newer, CPython 3.12 or 3.13 with `venv`, `g++`, `lscpu`, and `libzstd.so.1`. The runner downloads the pinned public sources, wheels, and model, rebuilds the CPU library, generates the same synthetic prompt input, and creates a new shared KV snapshot. It compares all four arms within that run. Use `--self-test` to check the workload SHA-256 and harness without CUDA or network access.

```bash
python3 benchmarks/lmcache-6740/replay.py --self-test
python3 benchmarks/lmcache-6740/replay.py --seconds 2700
```

The recorded L4 run used the same serving harness and a previously built CPU library. The source-built public runner was checked locally with `--self-test`. Its live CUDA mode requires an L4 runtime.

## Repeat the upstream record-boundary tests

In a Linux checkout with LMCache's native CPU extension built, run this from the checkout root. The [PR validation notes](https://github.com/LMCache/LMCache/pull/6740) describe the source build and the broader test set.

```bash
git fetch https://github.com/LMCache/LMCache.git refs/pull/6740/head
git checkout --detach ea6bb884fdb1706a17aa9f8cb3cfb167a0fe2304
python -m pytest -q -p no:cacheprovider --confcutdir=tests/v1/distributed \
  tests/v1/distributed/l2_adapters/test_serde_wrapper.py \
  -k 'short_framed_fs_object or buffered_load_checks_eof_at_capacity or bounded_fs_refuses_invalid_record or framed_serde_refuses_unsupported_adapter'
```
