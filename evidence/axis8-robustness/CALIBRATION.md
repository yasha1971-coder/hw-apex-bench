# Axis 8 · integrity controls

This run checks the intact-input control on one x86-64 host. Use two identical seeded corpora of 1,000 independent valid 16 KiB inputs. Require equal reconstructed lengths and bytes on both passes for each of ten compression configurations. Pin the LZBench checkout and the two source overlays from the existing CROWN-3 setup, and record the complete executable SHA-256. Use one pinned thread and the OVH-BENCH lock. Discard throughput values.

For the separate positive control, use a standard Zstandard frame with its checksum enabled. Confirm the intact frame passes validation. Change one byte of the checksum footer while leaving the encoded content intact. Confirm checksum validation rejects it through the documented CLI path.

Forecast before the run: probability 95% that all ten configurations restore all 1,000 intact inputs on both passes. Probability 99% that the fixed checksum-footer control rejects the mismatch. The three forecasts in HW-AXIS8-1 for malformed-input behavior are outside the evidence from these controls.
