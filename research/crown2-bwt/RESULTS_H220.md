# H2.20 — profile-guided entropy compilation

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.17 | 12,056,427 | 78.754 |
| H2.20 | 12,056,427 | 82.637 |
| bsc 0e0 | 12,266,900 | 85.826 |

Advance the build technique. H2.20 gained 4.931% over H2.17, faster in five of five paired rounds. On the five withheld pieces it gained 5.714% (84.089 to 88.893 MB/s). The exact ratio to bsc was `3664728853112964/3806112727322597` (0.9628534716813053). [Forecast before code](CALIBRATION_H220.md) at `e214965`. Build recipe at `971dd75`.

The compiler trained the single categorical entropy translation unit on verified d2_text_en and d2_x86. All seven archives and restored bytes passed verification. The final binary had no profile instrumentation and retained the same bsc shared binary and the H2.17 inverse wrapper. The four-lane comparison with H2.21 used ace-core CPU0 under OVH-BENCH with A/A of 0.5191% and five alternating rounds.

Training profile SHA-256 `91ea5761f45e73fd5d7eef169b22eb1dbdce0c2173ef44aea05320069ce2eab1`. Native evidence manifest SHA-256 `4c2d352dcef987ac9e878d03fe3f4a8ce570142341b3fff59afd4c1f6cb52d17`.
