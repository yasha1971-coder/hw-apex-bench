# H2.23 — stage categorical runs across two existing lanes

Start from H2.21, which delivered 85.503 MB/s against bsc at 87.751 in the most recent paired run. Parity needs +2.63% at this reference. Keep all seven DEV-2 archives byte-identical to H2.12 and H2.21.

The H2.15 profile assigns 23.54% of sampled cycles to the rANS state path. H2.21 improved that path's binary arithmetic. It still processes each categorical lane's complete runs in sequence. H2.11 staged only the first decision across four lanes of older codecs and missed. H2.23 uses two categorical lanes and separates their full length and rank stages so there are two independent states between successive decisions. The two models total 16,512 bytes.

Pair existing lanes 0/1 and 2/3 inside verified chunk run bounds. For each pair, decode both complete lengths, then both ranks, and finally commit output and list updates for both lanes. Keep each lane's event ordering, model updates, byte bounds, terminal handling and chunk checks. If one lane finishes, drain the remaining lane through the accepted scalar schedule. No new threading, archive fields or encoding changes.

Forecast before code. The expected D change is +1–6% vs H2.21, centered at +3%, with 45% probability for this interval and 35% for parity with same-run bsc. New spills, code size and working-set pressure can offset the overlap. Exact archive identity has probability 99%.

Verify archive SHA-256, full restoration and damage rejection before timing. Use the same ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, measurement ≥1 s per observation, and five alternating rounds against H2.21 and bsc. Promote a change if aggregate D improves at least 1% and at least four of five pairs are faster. Any exact parity pass needs a fresh confirmation on the same binaries. No Silesia.
