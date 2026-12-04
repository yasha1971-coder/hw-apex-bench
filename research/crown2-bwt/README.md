# CROWN-2 H2.12–H2.32 handoff

[H2.32 integration plan](INTEGRATION_H232.md) is byte-identical to the file in research commit `3b190439273d21ea662f6271c98d0e0859706704`. ACEAPEX owns implementation after 2.7.1. The accepted codec sources in this checkout are from the same commit. The tree is a standalone research handoff with the original MIT and third-party notices.

H2.32 generic stored **1.0% fewer bytes on Silesia**. Decode throughput was **about 1.005× bsc on DEV-2 and HOLD-2 with matched block sizes**. [Silesia archive-size result](RESULTS_H232_SILESIA.md) · [Matched-block comparison](RESULTS_H232_RELEASE.md)

| Stage | Protocol | Result |
| --- | --- | --- |
| H2.12 | [Protocol](CALIBRATION_H212.md) | [Result](RESULTS_H212.md) |
| H2.13 | [Protocol](CALIBRATION_H213.md) | [Result](RESULTS_H213.md) |
| H2.14 | [Protocol](CALIBRATION_H214.md) | [Result](RESULTS_H214.md) |
| H2.15 | [Protocol](CALIBRATION_H215.md) | [Result](RESULTS_H215.md) |
| H2.16 | [Protocol](CALIBRATION_H216.md) | [Result](RESULTS_H216.md) |
| H2.17 | [Protocol](CALIBRATION_H217.md) | [Result](RESULTS_H217.md) |
| H2.18 | [Protocol](CALIBRATION_H218.md) | [Result](RESULTS_H218.md) |
| H2.19 | [Protocol](CALIBRATION_H219.md) | [Result](RESULTS_H219.md) |
| H2.20 | [Protocol](CALIBRATION_H220.md) | [Result](RESULTS_H220.md) |
| H2.21 | [Protocol](CALIBRATION_H221.md) | [Result](RESULTS_H221.md) |
| H2.22 | [Protocol](CALIBRATION_H222.md) | [Result](RESULTS_H222.md) |
| H2.23 | [Protocol](CALIBRATION_H223.md) | [Result](RESULTS_H223.md) |
| H2.24 | [Protocol](CALIBRATION_H224.md) | [Result](RESULTS_H224.md) |
| H2.25 | [Protocol](CALIBRATION_H225.md) | [Result](RESULTS_H225.md) |
| H2.26 | [Protocol](CALIBRATION_H226.md) | [Result](RESULTS_H226.md) |
| H2.27 | [Protocol](CALIBRATION_H227.md) | [Result](RESULTS_H227.md) |
| H2.28 | [Protocol](CALIBRATION_H228.md) | [Result](RESULTS_H228.md) |
| H2.29 | [Protocol](CALIBRATION_H229.md) | [Result](RESULTS_H229.md) |
| H2.30 | [Protocol](CALIBRATION_H230.md) | [Result](RESULTS_H230.md) |
| H2.31 | [Protocol](CALIBRATION_H231.md) | [Result](RESULTS_H231.md) |
| H2.32 | [Protocol](CALIBRATION_H232.md) · [Generic follow-up](CALIBRATION_H232_RELEASE.md) | [Result](RESULTS_H232.md) · [Generic](RESULTS_H232_RELEASE.md) |

The [source map](history/REVISIONS.tsv) records the source commit for every stage. Apply one `history/H*.patch` from the repository root to the committed final source snapshot to inspect that stage's codec differences. The patches are independent alternatives, and the historical flags and profile inputs belong to each stage's protocol.

The standalone Linux x86-64 build uses pinned libsais and links bsc only in a separate reference DSO. The original captured timing runs used their registered builds. Use this checkout to verify the source handoff. [Preprocessing provenance](PREPROCESS_SOURCES.md) · [MIT](LICENSE) · [xqbpb MIT](LICENSE_XQBPB)

```sh
cmake -S research/crown2-bwt -B /tmp/crown2-h232
cmake --build /tmp/crown2-h232 --parallel 2
```
