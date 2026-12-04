# H2.28 — peel the final categorical run on the accepted H2.24 build

H2.24 reached 0.98950×, 0.99410× and 0.99087× paired bsc on ace-core. H2.27's adjacent CDF load reached 0.99340× in its pair. The current categorical loop already knows how many runs a chunk has. It still checks whether this is the last run in the lane before every rank decode and updates the lane total on every run. Only the final run of each lane can carry the last-run rank marker.

Peel that run into the existing checked path. Run ordinary categorical iterations with the last condition and per-run lane counter resolved at compile time. Add the ordinary runs to the lane total at the chunk boundary. Keep the entropy model, dictionary, encoder, input validation, x86-64-v3 ISA, and H2.24 flags and objects. Compare against the actual accepted executable and same-run bsc. Archive identity and restoration must match H2.12 and H2.24 in all seven DEV-2 pieces (12,056,427 B), including the existing corruption control.

Forecast before code. The expected D change is +0.5–3.0% over H2.24, central +1.4%, with 50% probability for this interval and 55% for parity in the first accepted pair. The last-rank check is predictable and code duplication can change placement. Two independent full series must both achieve exact D ≥ bsc to claim parity. Archive identity probability is 99%.

On Intel, compare H2.24 `-O2 -mtune=znver3` against identical source, compiler, ISA, flags and objects with `-O2 -mtune=generic` for the entropy translation unit. Forecast before build: tuned/generic D in [0.98, 1.02], probability 65%, central 1.00. Also test the new reader on that Intel host. Record paired variation. A point above 1.00 can establish a win in the series. A sub-1.00 point inside measurement variation is inconclusive, and a confirmed loss rules out global AMD tuning.

Use the established ace-core CPU0 protocol under OVH-BENCH, with A/A <2%, warmup ≥250 ms and at least 1 s per observation. Use five paired alternating rounds with a clean confirmation after any parity hit. On Intel use the same seven locked inputs, one pinned logical CPU, the same time and warmup gates and alternating order. No Silesia.
