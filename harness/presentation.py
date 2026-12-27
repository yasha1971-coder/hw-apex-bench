"""Reader-facing summaries derived from the frozen publication rows."""
from configurations import CODECS

def one(rows, codec, metric):
    found = [r for r in rows if r['codec'] == codec and r['metric'] == metric]
    if len(found) != 1:
        raise ValueError((codec, metric, len(found)))
    return found[0]

def render_legacy_readme(rows):
    table = ['| Codec | Granularity | Ratio | p50 ms | p99 ms | Amplification |',
             '|---|---:|---:|---:|---:|---:|']
    for c in CODECS:
        r = one(rows,c,'ratio')
        block = ('≤ ' if c == 'bgzip+htslib' else '') + str(r['configuration']['block']//1024) + ' KiB'
        vals = [one(rows,c,m)['value'] for m in ['ratio','region_p50','region_p99','amplification']]
        table.append('| '+c+' | '+block+' | '+' | '.join(format(v, '.4g' if i == 0 else '.3g') for i,v in enumerate(vals))+' |')
    text = '''# hw-apex-bench — Compressed Access Benchmark

Measure access to a region of a compressed file without decoding the rest: nine measurement axes, with adapters for BGZF, zstd-seekable, ACEAPEX and blocked XZ.

When a genome, column store or cache stays compressed, a request reads only a piece. hw-apex-bench adds region latency, decoded work and access-pattern measurements alongside full-file costs, with explicit reproduction and verification evidence.

[lzbench](https://github.com/inikep/lzbench) and [TurboBench](https://github.com/powturbo/TurboBench) rank compressors by density and bulk throughput; [SeqBench](https://dl.acm.org/doi/10.1145/3698587.3701386) covers sequence compression; per-format seekable readers exist for gzip ([rapidgzip](https://pypi.org/project/rapidgzip/)), zstd ([zstdra](https://github.com/derijkp/zstdra), [seekable-zstd](https://github.com/3leaps/seekable-zstd)) and BGZF ([htslib bgzip](https://www.htslib.org/doc/bgzip.html)). None of them compares the cost of reading one region across formats at matched block sizes. That is what this measures.

## Matched-g refresh: ACEAPEX v2.1.0 / main open vs BGZF — 2026-09-30

Measured on thirty frozen 2 MiB T2T-CHM13v2.0 windows, not the chr1 snapshot below; ratios are not comparable between the two tables. ACEAPEX is written by the author of this benchmark. Its density advantage and its latency penalty are both reported below; the harness, corpora and raw samples are in the repository.

Each cell is **ratio · p50 / p99 ms**.

| exact g | BGZF | ACE 1b13df3 legacy | ACE v2.1.0 interactive | ACE main open |
|---:|---:|---:|---:|---:|
| 4 KiB | 3.794020 · 0.052949 / 0.067827 | 4.682708 · 0.136184 / 0.269816 | 4.682708 · 0.068290 / 0.135201 | 4.455378 · 0.211221 / 0.458329 |
| 8 KiB | 4.139526 · 0.054550 / 0.071012 | 5.010591 · 0.141694 / 0.263842 | 5.010591 · 0.067162 / 0.139417 | 4.879676 · 0.153141 / 0.467160 |
| 16 KiB | 4.406650 · 0.065482 / 0.083762 | 5.219838 · 0.143850 / 0.272584 | 5.219838 · 0.074632 / 0.149201 | 5.148826 · 0.176257 / 0.482423 |
| 32 KiB | 4.643726 · 0.062581 / 0.142081 | 5.344308 · 0.156778 / 0.303165 | 5.344308 · 0.083464 / 0.180311 | 5.307601 · 0.216979 / 0.529897 |
| 65,280 B | 4.810834 · 0.108651 / 0.244448 | 5.412621 · 0.210062 / 0.438012 | 5.412621 · 0.124668 / 0.277486 | 5.395254 · 0.271045 / 0.757243 |

The modern rows use a persistent C99 decoder handle; the legacy row retains the historical one-shot path as a same-run control. v2.1.0 interactive cuts legacy p50 by 40.7–52.6% and leaves only a 9.2–20.9 µs p50 gap to BGZF. Main open does **not** remove that remainder: it is slower than v2.1.0 interactive at all 5 points and is also less dense at all 5 points.

[ACEAPEX v2.1.0 / open refresh report →](docs/RESULTS/ACEAPEX_UPGRADE_20260930.md)  
[GitHub Actions run 36641590388 →](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/36641590388) · [historical 2026-09-18 matched-g report →](docs/RESULTS/MATCHED_G_INTERACTIVE_20260918.md)

**Independence cost at 16 KiB (separate full-chr1 `c_file(g)` scopes):** historical ACEAPEX default @ ee5a37e is **1.632%**; current main-open @ ec347787 is **1.735%**; matched zstd-seekable is **6.569%**. BGZF is **n/a** because no same-encoder whole-input baseline exists. These ACE values use different revisions/profiles and are shown as separate measured scopes, not as a one-variable profile delta. [Current refresh →](docs/RESULTS/ACEAPEX_UPGRADE_20260930.md) · [Scope definitions →](docs/CG_SCOPES.md)

**Batch sweep scope (2026-09-19):** hg38 chr1, N=5000, 16 KiB ranges, workers=1, Actions run 35427975099.

A native batch API is what makes the dense profile usable at all for region reads: it moves from 659.6 to 12,369.7 ranges/s under uniform access. But dense leads interactive only under uniform access. Once requests concentrate, interactive overtakes it somewhere between 12 and 8 bits of access entropy and keeps the lead: at Hα ≈ 2 bits, interactive reaches 869,088 ranges/s against 467,998 for dense. For batch-heavy workloads with any locality, interactive is the profile to pick.

Concentration helps BGZF more than it helps ACEAPEX in the single-request path. Under uniform access bgzip runs 10,040.6 ranges/s against ACEAPEX interactive at 9,086.4, a 1.1× gap. At Hα ≈ 2 bits bgzip reaches 64,722.7 against 13,847.4, a 4.7× gap. The batch API is where ACEAPEX answers locality; the loop path is not.

[Access-entropy sweep →](docs/RESULTS/ACCESS_ENTROPY_20260919.md)

'''+ '\n'.join(table)+'''

ACEAPEX dense has the highest ratio; zstd-seekable has the lowest p50, p99 and amplification. Both ACEAPEX profiles trade slower regions for greater density.

This is the preserved chr1 CPU snapshot: three formats, four configurations, 200 resident 16 KiB byte reads per configuration; absolute times belong to its host. BGZF granularity is a ceiling; actual blocks vary. XZ has separate qualification and small-corpus evidence, not an invented row in this historical comparison.

[All nine axes and full results →](docs/RESULTS/README.md)
[Explore the measurements →](https://yasha1971-coder.github.io/hw-apex-bench/)
[Add your codec →](CONTRIBUTING.md)

## Quick start

From the repository root on Ubuntu, this prints the Pareto frontier of ratio/p50 across codecs and block sizes g; see [pick options](docs/PICK.md).

```bash
sudo apt-get update -qq && sudo apt-get install -y -qq build-essential autoconf automake cmake zlib1g-dev && python3 harness/quickstart.py download
for codec in bgzip zstd_seekable xz; do ./run.sh --check "codecs/$codec.sh" || exit; done
./run.sh --pick enwik8 --output-dir .work/quickstart-pick
```

## Nine axes

| Axis | Unit | Meaning |
|---|---|---|
| Ratio | input / stored bytes | Density including the complete archive and required indexes. |
| Encode | MB/s | Encoder wall-clock throughput, promoted only after a plateau. |
| Full decode | MB/s | Library wall-clock throughput, promoted only after a plateau. |
| Region p50/p99 | ms | Median and tail latency of 200 resident 16 KiB API reads. |
| Amplification | decoded / returned bytes | Work expanded by the decoder for the requested output. |
| c(g) | fraction or labelled % | Ratio loss against one block per file, changing only granularity. |
| Batch | ranges/s | Five access profiles at equal worker counts; native API availability is explicit. |
| H_alpha | bits | Entropy of request-start frequencies across blocks. |
| Break-even N | queries | First integer where repeated p50 reads exceed one full decode. |

[Definitions and procedures →](docs/METHOD.md) · [New to compressed random access? →](docs/AXES.md)

Amplification can reach one when decoded work matches the requested bytes.
Break-even is a cost model, not a promise about batched or overlapping requests.
[File c_file(g) and window c_window(g)](docs/CG_SCOPES.md) use different baseline inputs; corpus, scale and codec version differ, so their percentages are not directly comparable.
A negative c(g) is valid: local coding statistics can outweigh lost long matches.
Access entropy and block size describe the workload; neither is a quality score.

## Add a codec

Start with one adapter file in `codecs/`; keep codec dispatch out of the harness.
The seven core operations are complemented by capability, artifact and native hooks.
Use [the working XZ adapter](codecs/xz.sh) and [the full contract](docs/ADAPTERS.md).
`--check` must pass before a current adapter can enter a measured comparison.
Follow [CONTRIBUTING.md](CONTRIBUTING.md) for native companions and provenance.

## Measurement discipline

- Absolute timings belong to the host; compare against a baseline in the same run.
- Throughput needs a plateau; otherwise show `data edge` instead of a headline.
- Configuration is part of the row identity, including threads and library backend.
- Every unsupported axis has `n/a` with a reason supplied by the adapter.
- Measurements require a passing qualification receipt for the current adapter.
- Losses appear beside wins, under the same workload and comparison boundary.

## Read the evidence

The overview is generated from [results.jsonl](results.jsonl), whose 435 records retain their original bytes and separate evidence scopes.

[PROVENANCE.md](docs/PROVENANCE.md) explains row identities, commands and hashes. [CODECS.md](docs/CODECS.md) explains configurations and backends. [AUDITS](docs/AUDITS/README.md) collects the checks. [HISTORY.md](docs/HISTORY.md) preserves decisions, corrections and review boundaries.

The full migration comparison and untimed BGZF closure remain distinct receipts.
Their deterministic checks do not assert byte-identical timing on different hosts.
The strict c(g) run uses its own baseline and configuration; do not splice it
into the interactive/dense CPU rows as though it were the same experiment.
Prior open-profile GPU rows are measured external Colab evidence with retained logs. Older owner-declared GPU observations remain historical.

The Pages explorer selects only measured profile points, without interpolation. Unavailable comparisons stay visible with their reasons.
Its tables provide the same values as the graph for keyboard and screen-reader users.
The detailed result pages retain commands and scope for reviewing each conclusion.

## Reproduce the presentation

`python3 harness/report.py` regenerates the overview and full CPU report.
`python3 web/validate_publication.py` checks data, digests and generated reports.
`python3 web/build.py /tmp/hw-apex-bench/index.html` exports the explorer.
These commands render or audit existing evidence; they do not benchmark codecs.

[Documentation index →](docs/README.md) · [Report an issue →](https://github.com/yasha1971-coder/hw-apex-bench/issues)

## License and citation

Code: [Apache-2.0](LICENSE). Measurements: [CC BY 4.0](evidence/LICENSE).
Third-party components retain their licenses; see [NOTICE](NOTICE).
Cite version 0.1 using [CITATION.cff](CITATION.cff), and identify the measured run.
DOI: [10.5281/zenodo.22713364](https://doi.org/10.5281/zenodo.22713364).
'''
    return text.replace('published 435 records', f'published {len(rows)} records')


def render_region_primary(rows):
    """A separate retained run; never insert it into the 435 publication rows."""
    import json
    from fractions import Fraction
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    source = 'evidence/hw-region-1/cases/chr1-g16384.json'
    path = root / source
    if not path.is_file():
        return ''  # Historical/synthetic fixtures may omit this separate run.
    case = json.loads(path.read_bytes())
    if (case.get('schema'), case.get('status'), case.get('case_id'), case.get('corpus'), case.get('g')) != (
            'hw-region-1-case-v1', 'COMPLETE', 'chr1-g16384', 'chr1', 16384):
        raise ValueError('HW-REGION-1 primary presentation scope changed')
    labels = (('aceapex', 'ACEAPEX tag v2.6.5 / ce6b674 interactive (L2)',
               'aceapex-interactive', 'ACEAPEX 1b13df3 interactive (L2)'),
              ('zstd_seekable', 'zstd-seekable 1.5.7 (L3)',
               'zstd-seekable', 'zstd-seekable 1.5.7 (L3)'),
              ('bgzip', 'BGZF / HTSlib 1.24 (L6)',
               'bgzip+htslib', 'BGZF / HTSlib 1.19 (L6)'))
    if set(case['formats']) != {item[0] for item in labels}:
        raise ValueError('HW-REGION-1 requires all three formats')
    table = ['| Date / scope | Codec / source version | g | Stored bytes incl. indexes | Ratio | p50 / p99 ms | Mean amplification |',
             '|---|---|---:|---:|---:|---:|---:|']
    def historical(codec, label):
        ratio = one(rows, codec, 'ratio')
        block = ('≤ ' if codec == 'bgzip+htslib' else '') + str(ratio['configuration']['block'] // 1024) + ' KiB'
        stored = ratio['archive_bytes'] + ratio.get('index_bytes', 0)
        p50, p99, amp = (one(rows, codec, metric)['value']
                         for metric in ('region_p50', 'region_p99', 'amplification'))
        return (f"| 2026-09-10 · historical | {label} | {block} | {stored:,} | {ratio['value']:.6f} | "
                f"{p50:.6f} / {p99:.6f} | {amp:.6f} |")
    for key, label, old_codec, old_label in labels:
        row = case['formats'][key]
        if (row['input_bytes'], row['effective_g'], row['requested_bytes_total']) != (253935557, 16384, 1000 * 16384):
            raise ValueError('HW-REGION-1 input/granularity/trace changed')
        if (Fraction(row['ratio']) != Fraction(row['input_bytes'], row['stored_bytes'])
                or Fraction(row['amplification']) != Fraction(row['decoded_bytes_total'], row['requested_bytes_total'])
                or not all(type(row[k]) is int and row[k] > 0 for k in ('p50_ns', 'p99_ns'))):
            raise ValueError('HW-REGION-1 primary totals differ')
        table.append(historical(old_codec, old_label))
        table.append(f"| 2026-11-26 · HW-REGION-1 | {label} | 16 KiB | {row['stored_bytes']:,} | {float(Fraction(row['ratio'])):.6f} | "
                     f"{row['p50_ns'] / 1000000:.6f} / {row['p99_ns'] / 1000000:.6f} | {float(Fraction(row['amplification'])):.6f} |")
    table.append(historical('aceapex-dense', 'ACEAPEX 1b13df3 dense (L2)'))
    ace, zstd, bgzf = (case['formats'][key] for key in ('aceapex', 'zstd_seekable', 'bgzip'))
    if not (ace['p50_ns'] < min(zstd['p50_ns'], bgzf['p50_ns'])
            and ace['p99_ns'] > max(zstd['p99_ns'], bgzf['p99_ns'])
            and ace['stored_bytes'] < min(zstd['stored_bytes'], bgzf['stored_bytes'])
            and 10 * ace['p50_ns'] <= 11 * zstd['p50_ns']):
        raise ValueError('HW-REGION-1 outcome-(a) presentation predicates changed')
    relative = Fraction(ace['p50_ns'], zstd['p50_ns'])
    non_genome = []
    for corpus in ('enwik8', 'silesia'):
        cell_source = f'evidence/hw-region-1/cases/{corpus}-g16384.json'
        cell = json.loads((root / cell_source).read_bytes())
        if (cell.get('schema'), cell.get('status'), cell.get('case_id'), cell.get('corpus'), cell.get('g')) != (
                'hw-region-1-case-v1', 'COMPLETE', f'{corpus}-g16384', corpus, 16384):
            raise ValueError('HW-REGION-1 non-genome presentation scope changed')
        left, right = (cell['formats'][key] for key in ('aceapex', 'zstd_seekable'))
        if any(row['effective_g'] != 16384 or row['requested_bytes_total'] != 1000 * 16384
               or not all(type(row[key]) is int and row[key] > 0 for key in ('p50_ns', 'stored_bytes'))
               for row in (left, right)):
            raise ValueError('HW-REGION-1 non-genome totals differ')
        p50_ratio = Fraction(left['p50_ns'], right['p50_ns'])
        non_genome.append(f"[{corpus}]({cell_source}) p50 = {float(p50_ratio):.2f}, "
                          f"stored bytes = {left['stored_bytes']:,} / {right['stored_bytes']:,}")
    return ("[written by ChatGPT (AI) at the author's request; checked by the author]\n\n"
            "## Same-run chr1 refresh — 2026-11-26\n\n"
            "Full hg38 chr1 FASTA (253,935,557 bytes), R=16 KiB, archive in RAM; ratio = input / stored bytes including required indexes. "
            "Each date has its own host, source, configuration and request sample. "
            "2026-09-10: Intel Xeon 6973P-C, 200 requests per configuration; ACEAPEX 1b13df3 uses the one-shot "
            "`aceapex_decompress_region` API. BGZF g is a 64 KiB ceiling; ACE dense uses g=256 KiB. "
            "2026-11-26 (HW-REGION-1): one pinned core on ace-core (AMD EPYC 4344P), 1,000 uniform requests per format, "
            "persistent library handles, g=16 KiB for all three formats; ACE interactive LIT=65,536 B, FSE=4,096 B.\n\n"
            + '\n'.join(table) + '\n\n'
            "Same-run non-genome, g=16 KiB, ACEAPEX / zstd: " + '; '.join(non_genome) + '. '
            f"Within 2026-11-26, ACEAPEX / zstd: p50 = {float(relative):.6f}; "
            f"p99 = {ace['p99_ns'] / zstd['p99_ns']:.6f}; stored bytes = {ace['stored_bytes'] / zstd['stored_bytes']:.6f}; "
            f"amplification = {float(Fraction(ace['amplification']) / Fraction(zstd['amplification'])):.6f}. "
            "[Historical rows](results.jsonl) · [Run report](evidence/hw-region-1/RESULTS.md) · [Saved primary cell](" + source + ") · "
            "[Pinned versions, CLI/header strings and build metadata](evidence/hw-region-1/setup.json). "
            "Historical rows below retain their original sources and hosts.\n\n")


def render_region_coordinates():
    """Publish only the independently audited, equivalent coordinate rows."""
    import hashlib
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    base = root / 'evidence/hw-region-2/casefix'
    path = base / 'summary.json'
    if not path.is_file():
        return ''
    value = json.loads(path.read_bytes())
    if value.get('status') != 'COMPLETE':
        return ''
    def require(ok, why):
        if not ok:
            raise ValueError(why)
    audit_path = base / value['audit']['path']
    require(audit_path.resolve().is_relative_to(base.resolve()) and audit_path.is_file()
            and hashlib.sha256(audit_path.read_bytes()).hexdigest() == value['audit']['sha256'], 'coordinate audit changed')
    audit = json.loads(audit_path.read_bytes())
    require(value['schema'] == 'hw-region-2-casefix-summary-v1' and audit['status'] == 'PASS' and audit['stage'] in ('all', 'resumed-all')
            and audit['counts']['cases'] == 31 and audit['counts']['rows'] == 186
            and value['renderer_sha256'] == hashlib.sha256((base / 'report.py').read_bytes()).hexdigest(), 'coordinate summary is not complete/audited')
    if audit['stage'] == 'resumed-all':
        require(audit.get('completion') == 'COMPLETE' and audit.get('full_comparison_complete') is True
                and audit.get('integrity_only') is False, 'resumed coordinate comparison remains incomplete')
    profiles = ('aceapex', 'zstd_seekable', 'bgzip', 'twobit_casefix_mask1')
    require(set(value['primary']) == set(profiles), 'four equivalent coordinate rows required')
    cells = []
    for profile in profiles:
        row = value['primary'][profile]
        require(row['equivalent'] is True and all(type(row[k]) is int and row[k] > 0 for k in ('stored_bytes', 'p50_ns', 'p99_ns')),
                'invalid coordinate primary values')
        cells.append(f"{row['stored_bytes']:,} · {row['p50_ns']/1000:.3f} / {row['p99_ns']/1000:.3f}")
    extension = base.parent / 'binary-search'
    extra_path = extension / 'summary.json'
    if extra_path.is_file():
        from fractions import Fraction
        extra = json.loads(extra_path.read_bytes())
        checked = (root / extra['audit']['path']).resolve()
        require(checked.is_relative_to(extension.resolve()) and checked.is_file()
                and hashlib.sha256(checked.read_bytes()).hexdigest() == extra['audit']['sha256'], 'reader-addition audit changed')
        require(extra['schema'] == 'hw-region-2-binary-search-summary-v1' and extra['status'] == 'COMPLETE'
                and json.loads(checked.read_bytes())['status'] == 'PASS'
                and extra['renderer_sha256'] == hashlib.sha256((extension / 'report.py').read_bytes()).hexdigest()
                and extra['original_summary']['sha256'] == hashlib.sha256(path.read_bytes()).hexdigest(), 'reader addition is not complete/audited')
        main = extra['main']
        label = 'lib2bit-casefix + binary search (reader change, not upstream)'
        require(main['label'] == label and main['corpus'] == 'chr1' and main['stored_bytes'] == value['primary']['twobit_casefix_mask1']['stored_bytes'],
                'reader addition changed archive or identity')
        added = f"{main['stored_bytes']:,} · {main['p50_ns']/1000:.3f} / {main['p99_ns']/1000:.3f}"
        medians = []
        for profile in profiles:
            r = extra['T2T_median_per_window'][profile]
            stored = Fraction(r['stored_bytes'])
            require(stored.denominator == 1, 'window median stored bytes need an exact display')
            medians.append(f"{stored.numerator:,} · {float(Fraction(r['p50_ns'])/1000):.4f} / {float(Fraction(r['p99_ns'])/1000):.4f}")
        return ("[written by ChatGPT (AI) at the author's request; checked by the author]\n\n"
                "**Genome-coordinate chr1 / T2T — 2026-11-26 UTC** · 16,384 case-preserved bases; ace-core EPYC 4344P/CPU0, warm RAM archives; 1,000 requests per corpus. Cells: stored B · p50 / p99 µs; T2T cells are medians of 30 per-window values.\n\n"
                "| UTC / corpus | ACEAPEX 2.6.5 | zstd 1.5.7 | BGZF / HTSlib 1.24 | .2bit-casefix (storeMasked=1) | " + label + " |\n"
                "|---|---:|---:|---:|---:|---:|\n"
                "| 2026-11-26 chr1 | " + ' | '.join(cells) + " | n/a — separate row |\n"
                "| 2026-11-26 chr1, reader addition | n/a — retained above | n/a — retained above | n/a — retained above | n/a — retained above | " + added + " |\n"
                "| 2026-11-26 T2T-30 | " + ' | '.join(medians) + " | n/a — chr1 only |\n\n"
                "[Registered coordinate rows](evidence/hw-region-2/casefix/RESULTS.md) · [Separate reader change and audit](evidence/hw-region-2/binary-search/RESULTS.md).\n\n")
    return ("[written by ChatGPT (AI) at the author's request; checked by the author]\n\n"
            f"**Genome-coordinate chr1 — {value['date_label']} UTC** · "
            "16,384 case-preserved bases; ace-core EPYC 4344P/CPU0, warm RAM archives; 1,000 requests. Cells: stored B · p50 / p99 µs.\n\n"
            "| ACEAPEX 2.6.5 | zstd 1.5.7 | BGZF / HTSlib 1.24 | .2bit-casefix (storeMasked=1) |\n"
            "|---:|---:|---:|---:|\n| " + ' | '.join(cells) + " |\n\n"
            "[Coordinate report, original diagnostics and audit](evidence/hw-region-2/casefix/RESULTS.md).\n\n")


def render_snapshots(rows):
    import re
    import posixpath
    legacy = render_legacy_readme(rows)
    body = legacy.split('## Matched-g refresh:', 1)[1].split('[All nine axes', 1)[0]
    body = '## Matched-g refresh:' + body
    body = body.replace('| Codec | Granularity | Ratio | p50 ms | p99 ms | Amplification |',
                        render_region_primary(rows) + render_region_coordinates() + "[written by ChatGPT (AI) at the author's request; checked by the author]\n\n"
                        '## Historical chr1 snapshot — 2026-09-10 (ACEAPEX before v2.1.0)\n\n'
                        '| Codec | Granularity | Ratio | p50 ms | p99 ms | Amplification |', 1)
    def rebase(match):
        target = match.group(1)
        if re.match(r'(?:[a-z]+:|#|/)', target):
            return match.group(0)
        return '](' + posixpath.relpath(target, 'docs/RESULTS') + ')'
    return 'ACEAPEX is developed by the author of this benchmark.\n\n' + re.sub(r'\]\(([^\s)]+)\)', rebase, body)


def render_readme(rows):
    from pathlib import Path
    legacy = render_legacy_readme(rows)
    quick = legacy.split('## Quick start', 1)[1].split('## Nine axes', 1)[0]
    rest = '## Nine axes' + legacy.split('## Nine axes', 1)[1]
    evidence = 'evidence/hwab-pick-3-20261106/t2t_chrX.fa/pick.md'
    table = (Path(__file__).resolve().parents[1] / evidence).read_text()
    table = '\n'.join(line.replace('|  |', '| dominated |') for line in table.splitlines() if '| n/a |' not in line) + '\n'
    return ("# hw-apex-bench — Compressed Access Benchmark\n\n"
            "Measure random access into compressed data: density, region latency and decoded work, alongside full-file and batch costs.<br>[Benchmark showcase](docs/SHOWCASE.md) · [Latest results (nightly)](docs/RESULTS/LATEST.md)<br>"
            "For codec authors, benchmark maintainers and engineers choosing formats and block sizes for compressed genomic data, column stores or caches.<br>"
            "**Try on Ubuntu (after the setup in Quick start):** `./run.sh --pick enwik8 --output-dir .work/quickstart-pick`<br>"
            "**ACEAPEX v2 / 12 stored 23.40% of chr1 and 25.01% of FASTQ, including required indexes.** For each input, the same SHA-256-identified archive decoded byte-exactly on AMD EPYC and NVIDIA H100.<br>[Full HW-TRUNK-GPU-1 table and receipts](docs/SHOWCASE.md#genomic-storage-cpu-and-nvidia-h100--hw-trunk-gpu-1)<br>[Original measurement report and verification receipts](evidence/hw-trunk-gpu-1/RESULTS.md)<br>**In progress:** a separate region-read profile; not part of this comparison.<br>[Details: region reads, search, reproducibility and nightly history](docs/DETAILS.md)\n\n"
            "## Quick start" + quick +
            '[lzbench](https://github.com/inikep/lzbench) and [TurboBench](https://github.com/powturbo/TurboBench) rank compressors by density and bulk throughput; [SeqBench](https://dl.acm.org/doi/10.1145/3698587.3701386) covers sequence compression; per-format seekable readers exist for gzip ([rapidgzip](https://pypi.org/project/rapidgzip/)), zstd ([zstdra](https://github.com/derijkp/zstdra), [seekable-zstd](https://github.com/3leaps/seekable-zstd)) and BGZF ([htslib bgzip](https://www.htslib.org/doc/bgzip.html)). None of them compares the cost of reading one region across formats at matched block sizes. That is what this measures.\n\n' +
            "## Limitations\n\n"
            "**Trade-offs:** Zstd-seekable had lower measured CPU region latency on both inputs. All three measured nvCOMP paths completed full H100 decode sooner in both timing modes. GPU region timings are available only for ACEAPEX in this run.\n\n"
            "- One host per run; absolute times are declared for that host.\n"
            "- pick supports CPU measurements only.\n"
            "- BGZF g ≤ 65 280 B in the current pick adapter.\n"
            "- Four development corpora; results do not establish general workload coverage.\n"
            "- No concurrent workload is measured.\n"
            "- ACEAPEX is developed by the author of this benchmark.\n\n"
            + render_region_primary(rows) + render_region_coordinates() +
            "## GPU / VRAM — 2026-12-14 UTC\n\n"
            "One hg38 chr1 archive restored byte for byte on the CPU and NVIDIA H100. "
            "Tables cover resident decode, window batches, host-to-device transfers, cold disk and CPU throughput at 1–16 threads. "
            "[Results and receipt](evidence/hw-gpu-vram-1/RESULTS.md)\n\n"
            "## Example pick frontier — chrX\n\n"
            "Retained PR #79 evidence (accepted attempt 2), CPU, 16 KiB reads; not a new benchmark.\n"
            "★ marks nondominated rows across all codecs: higher ratio and lower p50. It is not a universal winner.\n\n"
            + table + "\n[Source table](" + evidence + ") · [Raw values](" + evidence.replace('.md', '.json') + ")\n\n"
            "[Results](docs/RESULTS/README.md) · [ACEAPEX snapshots](docs/RESULTS/ACEAPEX_SNAPSHOTS.md) · "
            "[Explore the measurements](https://yasha1971-coder.github.io/hw-apex-bench/)\n\n" + rest)


def render_axes_intro(rows):
    amp=one(rows,'bgzip+htslib','amplification')['value']
    be=next((r['value'] for r in rows if r['codec']=='bgzip+htslib' and r['metric']=='break_even_n'),None)
    cg=next((r for r in rows if r['metric']=='cg_curve_ratio_loss_percent' and r['value'] is not None and r['value']<0),None)
    h=next((r for r in rows if r['metric']=='batch_throughput' and r['codec']=='bgzip+htslib' and r['access_profile']=='uniform' and r['n']==5000),None)
    be_example=f'The BGZF model reports {be} queries as the first integer exceeding full-decode time.' if be is not None else 'No break-even example has been measured in this run.'
    cg_example=f"The separately audited zstd curve includes {cg['value']:.6f}%: a negative cost, meaning splitting improved density at that point." if cg else 'A negative cost means splitting improved density; this run has no measured negative example.'
    h_example=f"The BGZF uniform profile at {h['n']} requests has {h['H_alpha']:.6f} bits." if h else 'No uniform-profile entropy example has been measured in this run.'
    return f'''# Reading the axes

## Amplification: how much work buys one answer?

A decoder may expand more bytes than the caller receives.
In the published BGZF row it expands {amp:.6f} times the requested output on average.
One is attainable when the requested bytes match the decoded work; an unaligned
request can instead touch several blocks. Smaller amplification does not alone
predict faster reads, because codecs do different work per decoded byte.

## Break-even: when might a full decode cost less?

Compare repeated individual region reads with a single full decode.
{be_example}
It uses the measured median per-read cost, not a new experiment with that many reads.
Overlapping ranges, caching and batch APIs can change the decision.

## c(g): what does independent addressing cost?

Compare density at a chosen granularity against a file compressed as one block,
while holding the other settings fixed. {cg_example}
Local entropy statistics can outweigh lost long matches; the number alone does
not isolate that mechanism. BGZF has no comparable single-parameter baseline.

## H_alpha: where do the requests land?

Entropy describes how spread out request starts are across the codec's blocks.
It is zero when every start lands in one block and is largest for a uniform
block distribution; twice as many equally likely blocks adds one bit.
{h_example}
Uniform byte offsets need not be uniform over variable-size blocks.

## Density and speed answer different questions

Ratio measures original bytes per stored byte, including required indexes.
Encoding and full decoding throughput measure how quickly a whole input is processed.
A plateau separates a sustained rate from a small-input or data-edge observation.

## Typical and slow region reads

p50 describes the middle read; p99 describes the slow tail of the observed sample.
Both use resident archives and a timer around the library API.
Neither includes downloading the archive or starting a command-line process.

## A workload, not just a codec

Batch throughput depends on where requests land and whether native batching exists.
The five profiles are discrete measured workloads; the explorer never invents an
intermediate workload. Loop and native-batch results remain separately labelled.

[Procedures](METHOD.md) · [Full results](RESULTS/README.md) · [Provenance](PROVENANCE.md)
'''
