# HW-LIBDEFLATE-483 measured results

Historical libdeflate v1.26 and zlib-turbo `6c2af987` are used solely for raw-byte reproduction. Modern libdeflate v1.27 and zlib-turbo v1.2.3 are the timed pair. AMD EPYC 4344P, CPU2 pinned, GCC 11.4 -O2, one worker, resident RAM, whole-file raw DEFLATE, median five per lane. Exact [source pins](sources.json), [binary and execution passport](passport.json), [inputs and SHA-256](inputs.json) and [preregistration](CALIBRATION.md). All speeds refer to these measured versions and this host.

[Upstream published raw counts](https://github.com/icodywu/zlib-turbo/blob/6c2af987ca5da66ee220146e97f12e9b03becfba/turbo/results/levels10-12_epyc9334.txt), [historical reproduction CSV](historical.csv), [modern full CSV](per-file.csv), [group CSV](groups.csv), [gates](gates.json) and [raw timing receipts](raw.jsonl).

## Historical size reproduction

39/39 measured historical codec/file sizes match their published raw-byte anchors exactly (39 expected anchors in the manifest).
Historical outputs were verified using the libdeflate decoder only. See `historical.csv` for every expected and actual size and any wrapped-payload control.

39/39 modern reference codec/file sizes match the same historical anchors. The speed comparison uses the current released binaries.

## Modern group totals

Negative size delta is smaller. C time factor >1 is slower compression; D speed factor >1 is faster decompression. MB/s uses decimal bytes.

| Group | Codec | Files | Raw B | DEFLATE B | Delta vs LD12 (%) | Smaller/equal/larger | C MB/s | C time / LD12 | D MB/s | D speed / LD12 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| silesia | LD12 | 12 | 211938580 | 64681628 | 0.000000 | 0/12/0 | 13.729697 | 1.000000 | 1535.005212 | 1.000000 |
| silesia | ZT11 | 12 | 211938580 | 64613145 | -0.105877 | 6/0/6 | 5.862021 | 2.342144 | 1143.512139 | 0.744957 |
| silesia | ZT12 | 12 | 211938580 | 64584749 | -0.149778 | 9/0/3 | 4.170541 | 3.292066 | 1140.227473 | 0.742817 |
| enwik8 | LD12 | 1 | 100000000 | 35103237 | 0.000000 | 0/1/0 | 16.435219 | 1.000000 | 1260.694334 | 1.000000 |
| enwik8 | ZT11 | 1 | 100000000 | 35012093 | -0.259646 | 1/0/0 | 6.983199 | 2.353537 | 967.146311 | 0.767154 |
| enwik8 | ZT12 | 1 | 100000000 | 35007174 | -0.273659 | 1/0/0 | 5.213681 | 3.152325 | 963.446273 | 0.764219 |
| genome | LD12 | 1 | 251492222 | 69129402 | 0.000000 | 0/1/0 | 8.948064 | 1.000000 | 1827.921262 | 1.000000 |
| genome | ZT11 | 1 | 251492222 | 68925073 | -0.295575 | 1/0/0 | 4.494828 | 1.990747 | 1366.351707 | 0.747489 |
| genome | ZT12 | 1 | 251492222 | 68914172 | -0.311344 | 1/0/0 | 3.537319 | 2.529617 | 1363.888046 | 0.746142 |
| fastq | LD12 | 1 | 134210398 | 66825722 | 0.000000 | 0/1/0 | 10.555985 | 1.000000 | 987.603297 | 1.000000 |
| fastq | ZT11 | 1 | 134210398 | 66409898 | -0.622251 | 1/0/0 | 5.674181 | 1.860354 | 733.112349 | 0.742315 |
| fastq | ZT12 | 1 | 134210398 | 66025249 | -1.197852 | 1/0/0 | 3.632927 | 2.905642 | 677.704055 | 0.686211 |
| source | LD12 | 1 | 9523200 | 2486173 | 0.000000 | 0/1/0 | 14.702451 | 1.000000 | 1813.613585 | 1.000000 |
| source | ZT11 | 1 | 9523200 | 2485264 | -0.036562 | 1/0/0 | 5.910869 | 2.487359 | 1445.331977 | 0.796935 |
| source | ZT12 | 1 | 9523200 | 2481793 | -0.176174 | 1/0/0 | 4.077217 | 3.606002 | 1445.541143 | 0.797050 |

Group throughput = total input bytes / sum of lane A per-file median seconds. A group metric is withheld if any constituent file/codec metric is withheld. Size totals are summed only with every constituent size available.

## Registered forecasts

Decisions use exact integer bytes or rational lane timing fractions, before display rounding.

| Forecast | Probability | Measured | Verdict |
|---|---:|---|---|
| Historical 39/39 raw sizes | Coordinator 70%, HW 80% | 39/39 | HIT |
| Combined chr1 + FASTQ Z12 byte gain <0.3% | Coordinator 60%, HW 55% | 0.747087% | MISS |
| Z12 per-file D speed within 0.95–1.05× L12 | Coordinator 80% | 0/16 admitted pairs | MISS |
| Novel-input median Z12 C speed 0.40–0.65× L12 | HW 70% | 0.344158× | MISS |
| Novel-input median Z12 D speed 0.55–0.85× L12 | HW 65% | 0.746142× | HIT |
| Z12 smaller on at least 2 of 3 novel inputs | HW 60% | 3/3 | HIT |

## Modern per-file observations

| File | Codec | DEFLATE B | C MB/s | C A/A (%) | D MB/s | D A/A (%) | CLEAN cycles |
|---|---|---:|---:|---:|---:|---:|---:|
| silesia/dickens | LD12 | 3679105 | 13.548904 | 0.049138 | 1388.553384 | 0.106683 | 5 |
| silesia/dickens | ZT11 | 3679388 | 5.706671 | 0.107006 | 1031.500986 | 0.019963 | 5 |
| silesia/dickens | ZT12 | 3678186 | 4.068180 | 0.014864 | 1029.918657 | 0.038882 | 5 |
| silesia/mozilla | LD12 | 18241312 | 17.001382 | 0.163094 | 1188.168558 | 0.011986 | 5 |
| silesia/mozilla | ZT11 | 18186913 | 7.374972 | 0.027321 | 915.076181 | 0.037129 | 5 |
| silesia/mozilla | ZT12 | 18175274 | 5.222420 | 0.081140 | 908.685807 | 0.025481 | 5 |
| silesia/mr | LD12 | 3447985 | 7.324494 | 0.170345 | 1470.397957 | 0.085768 | 5 |
| silesia/mr | ZT11 | 3441485 | 7.669694 | 0.247749 | 993.378818 | 0.017282 | 5 |
| silesia/mr | ZT12 | 3440140 | 4.117133 | 0.055507 | 990.538153 | 0.015240 | 5 |
| silesia/nci | LD12 | 2748273 | 9.530541 | 0.129539 | 4999.025135 | 0.041496 | 5 |
| silesia/nci | ZT11 | 2748672 | 3.725298 | 0.047323 | 3386.901631 | 0.046852 | 5 |
| silesia/nci | ZT12 | 2745846 | 2.666623 | 0.002462 | 3373.129613 | 0.027673 | 5 |
| silesia/ooffice | LD12 | 2994086 | 21.722259 | 0.346095 | 854.223298 | 0.275430 | 5 |
| silesia/ooffice | ZT11 | 2990046 | 8.817052 | 0.231851 | 638.975186 | 0.061429 | 5 |
| silesia/ooffice | ZT12 | 2990292 | 6.354776 | 0.261508 | 641.120614 | 0.220849 | 5 |
| silesia/osdb | LD12 | 3608138 | 23.671745 | 0.361645 | 1618.004637 | 0.227903 | 5 |
| silesia/osdb | ZT11 | 3609082 | 8.092474 | 0.521777 | 1309.448236 | 0.024766 | 5 |
| silesia/osdb | ZT12 | 3608980 | 6.177140 | 0.186803 | 1310.383058 | 0.009839 | 5 |
| silesia/reymont | LD12 | 1696488 | 11.911100 | 0.305859 | 1829.880522 | 0.070306 | 5 |
| silesia/reymont | ZT11 | 1693770 | 4.602635 | 0.002321 | 1337.694649 | 0.026200 | 5 |
| silesia/reymont | ZT12 | 1693629 | 3.655793 | 0.033063 | 1337.384170 | 0.000328 | 5 |
| silesia/samba | LD12 | 5118130 | 14.955243 | 0.190708 | 1893.248470 | 0.096760 | 5 |
| silesia/samba | ZT11 | 5114183 | 6.471372 | 0.066915 | 1496.747200 | 0.049888 | 5 |
| silesia/samba | ZT12 | 5107370 | 4.324935 | 0.121057 | 1488.572750 | 0.063947 | 5 |
| silesia/sao | LD12 | 5250745 | 28.400244 | 0.409339 | 770.500901 | 0.348580 | 5 |
| silesia/sao | ZT11 | 5242197 | 12.002271 | 0.535579 | 701.767612 | 0.044653 | 5 |
| silesia/sao | ZT12 | 5241374 | 7.726184 | 0.174103 | 700.174024 | 0.026070 | 5 |
| silesia/webster | LD12 | 11520871 | 13.270281 | 0.061212 | 1696.003078 | 0.143866 | 5 |
| silesia/webster | ZT11 | 11528535 | 5.230845 | 0.029056 | 1155.917744 | 0.010649 | 5 |
| silesia/webster | ZT12 | 11526312 | 4.031337 | 0.087016 | 1155.619781 | 0.003566 | 5 |
| silesia/x-ray | LD12 | 5747146 | 34.542299 | 0.140477 | 815.300071 | 0.359157 | 5 |
| silesia/x-ray | ZT11 | 5749175 | 13.451955 | 0.131469 | 584.991431 | 0.014468 | 5 |
| silesia/x-ray | ZT12 | 5748869 | 8.351977 | 0.060977 | 586.038470 | 0.004792 | 5 |
| silesia/xml | LD12 | 629349 | 11.764394 | 0.243827 | 3796.727328 | 0.065046 | 5 |
| silesia/xml | ZT11 | 629699 | 4.332779 | 0.099715 | 2504.372914 | 0.012908 | 5 |
| silesia/xml | ZT12 | 628477 | 2.883847 | 0.078610 | 2497.044780 | 0.015905 | 5 |
| enwik8 | LD12 | 35103237 | 16.435219 | 0.101403 | 1260.694334 | 0.044474 | 5 |
| enwik8 | ZT11 | 35012093 | 6.983199 | 0.088425 | 967.146311 | 0.019645 | 5 |
| enwik8 | ZT12 | 35007174 | 5.213681 | 0.014243 | 963.446273 | 0.051127 | 5 |
| t2t-chr1 | LD12 | 69129402 | 8.948064 | 0.030456 | 1827.921262 | 0.039210 | 5 |
| t2t-chr1 | ZT11 | 68925073 | 4.494828 | 0.056541 | 1366.351707 | 0.042521 | 5 |
| t2t-chr1 | ZT12 | 68914172 | 3.537319 | 0.089034 | 1363.888046 | 0.047571 | 5 |
| srr19746232-128mib | LD12 | 66825722 | 10.555985 | 0.023867 | 987.603297 | 0.084230 | 5 |
| srr19746232-128mib | ZT11 | 66409898 | 5.674181 | 0.036237 | 733.112349 | 0.028103 | 5 |
| srr19746232-128mib | ZT12 | 66025249 | 3.632927 | 0.020743 | 677.704055 | 0.015169 | 5 |
| zstd-v1.6.0-source-tar | LD12 | 2486173 | 14.702451 | 0.180004 | 1813.613585 | 0.024863 | 5 |
| zstd-v1.6.0-source-tar | ZT11 | 2485264 | 5.910869 | 0.226804 | 1445.331977 | 0.085822 | 5 |
| zstd-v1.6.0-source-tar | ZT12 | 2481793 | 4.077217 | 0.131075 | 1445.541143 | 0.079580 | 5 |

A/A accepted 96/96 codec/file/metric comparisons. Five lane A and five lane B observations are required; median lane A is reported only when the symmetric relative difference between lane medians is no more than 3%. Incomplete files and rejected metrics are explicitly withheld. All selected rows were verified for stable archive identity, round trip through both decoder implementations, and output guard integrity.

The exact pre-rounding A/A fractions and lane median times are retained in `gates.json`. All receipt rows are retained separately in `raw.jsonl`.
