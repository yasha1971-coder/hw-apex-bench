# H2.32 — portable build and HOLD-2

H2.32 with `-mtune=znver3` reached 1.00514945× and 1.00314811× bsc 0e0 on DEV-2. Relink the already compiled H2.32 `-O2 -mtune=generic` entropy object against the exact AMD timing driver, H2.32 CRC object and other accepted objects. Verify the tuned control relinks byte-for-byte before the generic result is used. Retain `-march=x86-64-v3`, the same bsc DSO, and all seven DEV-2 archive hashes (12,056,427 B).

Prediction for generic DEV-2, before execution. D/bsc in [0.995, 1.012] with probability 65%, central 1.004. First-series exact parity probability 65%. Require exact D ≥ bsc in two independent paired series on identical binaries to carry the DEV-2 result to the portable build.

HOLD-2 uses the six repository-locked inputs on ace-core. For new input, freeze a deterministic encoder rule before seeing any HOLD-2 compression result. Build complete V3 and QFCdf frames with the existing encoder API, which tries the existing filters in each family. Select the smaller complete frame, with V3 on a tie. Use precisely that selected archive for verification and timing. This replaces the DEV-2-specific preselected portfolio with a size-only rule over those same two entropy families. The reference is the pinned complete bsc 0e0 archive API. Charge all frame bytes. No change to source or encoding policy after the first HOLD-2 outcome.

Prediction for HOLD-2, before encoding and timing. Probability of at most the bsc size is 65%, with central relative size −1.5% and expected interval [−5%, +2%]. Expected D/bsc is [0.96, 1.04], central 0.999, with 45% probability of exact parity. Probability both targets hold is 30%. The previous H2.32 portable decoder and the pinned bsc DSO are used for both data sets.

Use the established ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, ≥1 s per observation and five alternating paired rounds. Verify hashes, both readers' exact restoration and corruption rejection. HOLD-2 here belongs only to CROWN-2 and its results do not inform EVOLVE-1. No Silesia.
