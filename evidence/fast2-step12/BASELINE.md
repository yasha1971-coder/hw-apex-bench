# Decoder A before the group check

The frozen `wide_copy_decode` already has four copies of the direct path and
one loop back edge (`cf33 → cdaa`). The outer code computes a batch limit from
remaining commands, output extent and padded literal extent (`cd68–cda4`).
The direct copies each check literal length, match length and whether the
match source is within the decoded prefix.

| Part | Static instructions in or around hot quartet | Sampled instruction pointers in decoder A |
|---|---:|---:|
| Per-token eligibility checks | 36/114 (31.58%) | 2,071/31,817 (6.51%) |
| Command cursor and loop edge | 6/114 (5.26%) | 11,079/31,817 (34.82%) |
| Batch extent limit, outside the quartet | 16 per batch limit calculation | 252/31,817 (0.79%) |
| Payload work and remaining bookkeeping in quartet | 72/114 (63.16%) | 15,044/31,817 (47.28%) |
| Other decoder instructions | — | 3,371/31,817 (10.59%) |

The static normal path executes nine eligibility instructions and 1.5 command
cursor/loop instructions per token in a complete quartet. The earlier grouped
PMU total for this archive is 30.49 retired instructions/token (step 10).
The static counts are a per-token model for the normal path. They exclude the
rate and cost of checked tokens, and hardware fuses some instruction pairs
for dispatch. The 2 s decode-only `instructions:u` capture attributes
31,817 of 31,856 samples to A. It is a non-precise event. Skid clusters
samples at sites just after match loads; the cursor-site share is unsuitable
as the percentage of retired loop instructions. Perf also reports 505 throttle
and 504 unthrottle records, with zero lost records. The static counts are the
better allocation for the normal path. The capture's instrumented speed is
excluded from the comparison. Raw `baseline.data` remains on the benchmark host
with SHA-256 `0fe93547321001c251a8525b4e6aa4c86a9efde72eaa163e9e70b501e6414746`.

Address ranges are inclusive: eligibility `cdc4–cde2`, `ce29–ce47`,
`ce8e–ceac`, `cef3–cf09`. Cursor/edge `ce02`, `ce67`, `cecc`, `cf11`,
`cf30–cf33`. The complete quartet is `cdaa–cf33`. The percentages are
reconstructible from the [disassembly](baseline-disassembly.txt) and
[sample counts](baseline-sites.tsv). The [capture receipt](profile-attempts.jsonl)
records load1 0.20 at both boundaries and byte-equal restoration.
