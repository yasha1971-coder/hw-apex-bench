# BLOSC-814-2 — compression and decompression on EPYC 4344P

One pinned worker on AMD EPYC 4344P, warm resident buffers, median of five interleaved batches. C-Blosc 1.21.6 uses its stock shuffle API. Both filters for c-blosc2 3.9.1 (34faca6, filters enabled) use the same reusable C contexts. C-Blosc 1.21.6 has no native BYTEDELTA lane. Every shuffle lane matched the accepted chunk lengths and actual blocks in the 648 seed-0 cells. All three lanes restored every input exactly.

A/A spreads were aa-v1 C 0.009% / D 0.075%, aa-v2 C 0.010% / D 0.707%, aa-delta C 0.100% / D 0.485% against a 5% ceiling. The log retained 16 load-rejected attempts and 0 waits.

Across the 162 seed-0 uint16 cells, BYTEDELTA increased C in 55, D in 36, ratio in 162, and both D and ratio in 36 cells versus v2 shuffle.

[Full 650-cell CSV](results.csv) · [Accepted BLOSC-814 baseline](../blosc-814/RESULTS.md). Forecasts were recorded before timing in local commit dc25bfd. The plugin-build amendment and public terrain input were pinned in 9ee1891.

## LZ4 level 5, 16-bit input

| Input | Requested block | Library and filter | Actual block KiB | C MB/s | D MB/s | Ratio |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Seed-0, 1 MiB | Default | C-Blosc 1.21.6, shuffle | 256 | 2380.8 | 14976.4 | 2.178 |
| Seed-0, 1 MiB | Default | c-blosc2, shuffle | 128 | 1113.5 | 6932.6 | 2.507 |
| Seed-0, 1 MiB | Default | c-blosc2, shuffle+bytedelta | 128 | 1746.1 | 4276.1 | 2.904 |
| Seed-0, 1 MiB | 256 KiB | C-Blosc 1.21.6, shuffle | 256 | 2376.1 | 14949.9 | 2.178 |
| Seed-0, 1 MiB | 256 KiB | c-blosc2, shuffle | 256 | 2366.4 | 15151.6 | 2.182 |
| Seed-0, 1 MiB | 256 KiB | c-blosc2, shuffle+bytedelta | 256 | 1988.6 | 5429.4 | 3.532 |
| Terrain N46E007, 4 MiB | Default | C-Blosc 1.21.6, shuffle | 256 | 3508.5 | 6489.3 | 1.737 |
| Terrain N46E007, 4 MiB | Default | c-blosc2, shuffle | 128 | 3639.0 | 7888.9 | 1.752 |
| Terrain N46E007, 4 MiB | Default | c-blosc2, shuffle+bytedelta | 128 | 1729.9 | 4493.7 | 1.797 |
| Terrain N46E007, 4 MiB | 256 KiB | C-Blosc 1.21.6, shuffle | 256 | 3480.3 | 6456.8 | 1.737 |
| Terrain N46E007, 4 MiB | 256 KiB | c-blosc2, shuffle | 256 | 4232.5 | 8301.6 | 1.756 |
| Terrain N46E007, 4 MiB | 256 KiB | c-blosc2, shuffle+bytedelta | 256 | 2901.1 | 6092.2 | 1.744 |

## Forecast vs. fact

- P1 (55%). Default v2/v1 shuffle D was 0.4629×. MISS.
- P2 (60%). Seed-0 at 256 KiB gave BYTEDELTA/v2 shuffle ratio 1.6191× and D 0.3583×. MISS.
- P3 (75%). Terrain at 256 KiB gave BYTEDELTA/v2 shuffle ratio 0.9929×. MISS.

The real input is a 4 MiB signed 16-bit window of Skadi N46E007. It uses little-endian row-major samples from zero-based rows 1280–2303 and columns 768–2815. [Terrain Tiles dataset](https://registry.opendata.aws/terrain-tiles/) · [Attribution](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).
