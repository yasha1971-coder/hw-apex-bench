"""Keep accepted nightly tables and render the corresponding Pages homepage."""

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import tarfile
from datetime import datetime, timezone
from pathlib import Path


REPOSITORY = 'https://github.com/yasha1971-coder/hw-apex-bench'
ARCHIVE_SHA256 = 'f9f33a3e21fa5cabc84b5b832d36564da79bbf1e7378a289c1f52b215add9f43'
ARCHIVE_SLUG = 'archive/verified-results-2026-11'
GPU_REPORT = Path('evidence/hw-gpu-vram-1/RESULTS.md')
TRUNK_REPORT = Path('evidence/hw-trunk-gpu-1/RESULTS.md')
TRUNK_EVIDENCE_REVISION = '48397711738966e4cd7bea977ee8d6095a5eaac2'
RA_REPORT = Path('evidence/hw-trunk-gpu-2/RA_RESULTS.md')
TRUNK3_REPORT = Path('evidence/hw-trunk-gpu-3/RESULTS.md')
STAMP = re.compile(r'^Run started at ([^ ]+) UTC · ', re.M)


def trunk_presentation(root):
    """Add receipt links without changing the retained comparison's numbers."""
    evidence = root / TRUNK_REPORT.parent
    cpu_sources = {}
    archive_sources = {}

    def receipt_link(path, line):
        return f'{REPOSITORY}/blob/{TRUNK_EVIDENCE_REVISION}/{TRUNK_REPORT.parent.as_posix()}/{path.name}#L{line}'

    for corpus, stem in (('chr1.fa', 'chr1'), ('clean.fastq', 'fastq')):
        initial = evidence / f'cpu-{stem}.jsonl'
        archive_sources[corpus] = receipt_link(initial, 1)
        retried = set()
        for path in (initial, *sorted(evidence.glob(f'cpu-{stem}-retry*.jsonl'))):
            for line, text in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                row = json.loads(text)
                kind = row['type']
                if kind not in ('full', 'section'):
                    continue
                key = (corpus, row['codec'], kind, row['threads' if kind == 'full' else 'length'])
                if path == initial:
                    cpu_sources[key] = receipt_link(path, line)
                else:
                    passed = row['aa_pass'] if kind == 'full' else row['aa_p50_pass'] and row['aa_p99_pass']
                    if row['load_pass'] and passed and key not in retried:
                        cpu_sources[key] = receipt_link(path, line)
                        retried.add(key)

    gpu_sources = {}
    gpu = evidence / 'gpu-public.json'
    corpus = None
    for line, text in enumerate(gpu.read_text(encoding='utf-8').splitlines(), 1):
        group = re.fullmatch(r'    "(chr1\.fa|clean\.fastq)": \{', text)
        if group:
            corpus = group[1]
        path = re.fullmatch(r'\s+"path": "([a-z0-9-]+)",', text)
        if path and corpus:
            gpu_sources[corpus, path[1]] = receipt_link(gpu, line)

    labels = {'ACEAPEX v2 / 12': 'aceapex', 'BGZF / 3': 'bgzf', 'Zstd-seekable / 3': 'zstd',
              'nvCOMP Zstd': 'nvcomp-zstd', 'nvCOMP LZ4': 'nvcomp-lz4', 'nvCOMP ANS': 'nvcomp-ans'}
    lines = (root / TRUNK_REPORT).read_text(encoding='utf-8').splitlines()
    for i, line in enumerate(lines):
        if not line.startswith(('| chr1.fa |', '| clean.fastq |')):
            continue
        fields = [cell.strip() for cell in line.strip('|').split('|')]
        if len(fields) != 12:
            continue  # The separate input/identity passport is not a timing row.
        corpus, codec = fields[0], labels[fields[1]]
        archive = gpu_sources[corpus, codec + '-vram'] if codec.startswith('nvcomp-') else archive_sources[corpus]
        sources = [archive, archive,
                   cpu_sources.get((corpus, codec, 'full', 1)), cpu_sources.get((corpus, codec, 'full', 16)),
                   gpu_sources.get((corpus, codec + '-vram')), gpu_sources.get((corpus, codec + '-pinned-h2d-decode')),
                   cpu_sources.get((corpus, codec, 'section', 4096)), cpu_sources.get((corpus, codec, 'section', 65536)),
                   gpu_sources.get((corpus, 'aceapex-range-4096')), gpu_sources.get((corpus, 'aceapex-range-65536'))]
        for column, source in enumerate(sources, 2):
            if re.search(r'\d', fields[column]):
                if not source or (column >= 10 and codec != 'aceapex'):
                    raise ValueError(f'missing genomic cell receipt: {corpus}, {codec}, column {column}')
                fields[column] = f'[{fields[column]} · P1]({source})'
        lines[i] = '| ' + ' | '.join(fields) + ' |'

    introduction = [
        '', f"**Where ACEAPEX leads.** Smallest archive on both corpora ([23.397% · P1]({archive_sources['chr1.fa']}) and [25.012% · P1]({archive_sources['clean.fastq']})), with the fastest measured CPU full decode at one thread on both corpora and sixteen threads on chr1.",
        '', '**Where competitors lead.** BGZF and Zstd-seekable have lower measured CPU region latency on both corpora, and Zstd-seekable has the fastest measured CPU region access and sixteen-thread FASTQ full decode. All three measured nvCOMP codecs (Zstd, LZ4 and ANS) have lower H100 full-decode times than ACEAPEX on both corpora in both the resident and H2D-plus-decode paths. ANS has the lowest time in those H100 full-decode columns. ACEAPEX is the only measured H100 region reader here, so that column has no direct competitor verdict.',
        '', f'**Evidence labels.** [P1]({REPOSITORY}/blob/{TRUNK_EVIDENCE_REVISION}/{TRUNK_REPORT.as_posix()}#passport-and-verification) indicates a measurement by this benchmark. P3 would indicate an external result. Every numeric comparison cell below links to its P1 receipt. No P3 numbers enter this table.',
        '', '**Measurement scope.** Stored size is for the shared CPU/H100 ACEAPEX archive, the CPU BGZF/Zstd-seekable archives, or the indexed nvCOMP GPU batch container. CPU timings use the pinned library on EPYC 4344P in RAM, with an external frame dispatcher for Zstd-seekable at sixteen threads. H100 timings use the native pinned GPU library, initialized plans and either input resident in VRAM or H2D plus decode. Timed ACEAPEX CPU full decode includes XXH3, and H100 validation runs separately from the timed call.',
    ]
    return '\n'.join(lines[:1] + introduction + lines[1:]) + '\n'


def ra_presentation(root, revision='main'):
    """Keep the new CPU-only profile separate and link every accepted numeric cell."""
    report = root / RA_REPORT
    if not report.is_file():
        return ''
    base = f'{REPOSITORY}/blob/{revision}/{RA_REPORT.parent.as_posix()}'
    cell_sources, archive_sources = {}, {}
    for corpus, stem in (('chr1.fa', 'chr1'), ('clean.fastq', 'fastq')):
        initial = report.parent / f'cpu-ra-{stem}.jsonl'
        archive_sources[corpus] = f'{base}/{initial.name}#L1'
        retried = set()
        for path in (initial, *sorted(report.parent.glob(f'cpu-ra-{stem}-retry*.jsonl'))):
            for line, text in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                row = json.loads(text)
                kind = row['type']
                if kind not in ('full', 'section'):
                    continue
                key = (corpus, kind, row['threads' if kind == 'full' else 'length'])
                link = f'{base}/{path.name}#L{line}'
                if path == initial:
                    cell_sources[key] = link
                else:
                    passed = row['aa_pass'] if kind == 'full' else row['aa_p50_pass'] and row['aa_p99_pass']
                    if row['load_pass'] and passed and key not in retried:
                        cell_sources[key] = link
                        retried.add(key)

    rows = report.read_text(encoding='utf-8').splitlines()
    for index, line in enumerate(rows):
        if not line.startswith(('| chr1.fa |', '| clean.fastq |')):
            continue
        fields = [cell.strip() for cell in line.strip('|').split('|')]
        corpus = fields[0]
        if len(fields) == 5 and fields[2].startswith('`'):
            control = f'{base}/default-size-control.json'
            for column, source in ((1, control), (3, archive_sources[corpus]), (4, control)):
                fields[column] = f'[{fields[column]} · P1]({source})'
            rows[index] = '| ' + ' | '.join(fields) + ' |'
            continue
        if len(fields) != 12:
            continue
        sources = {2: archive_sources[corpus], 3: archive_sources[corpus],
                   4: cell_sources[corpus, 'full', 1], 5: cell_sources[corpus, 'full', 16],
                   8: cell_sources[corpus, 'section', 4096], 9: cell_sources[corpus, 'section', 65536]}
        for column in range(2, 12):
            if re.search(r'\d', fields[column]):
                if column not in sources:
                    raise ValueError(f'RA table has no P1 source for {corpus}, column {column}')
                fields[column] = f'[{fields[column]} · P1]({sources[column]})'
        rows[index] = '| ' + ' | '.join(fields) + ' |'

    def link_to_source(match):
        target = match[1]
        if target.startswith(('#', 'https://', 'http://')):
            return match[0]
        if (report.parent / target).is_file() and Path(target).name == target:
            return f']({base}/{target})'
        raise ValueError(f'unknown RA results link: {target}')

    return re.sub(r'\]\(([^)]+)\)', link_to_source, '\n'.join(rows)) + '\n'


def trunk3_presentation(root, revision):
    """Render the independent H100 grid only with its measured receipt."""
    report = root / TRUNK3_REPORT
    receipt = report.parent / 'gpu-public.json'
    if not report.is_file() or not receipt.is_file():
        return ''
    if revision is None:
        try:
            top, revision = subprocess.check_output(
                ['git', '-C', str(root), 'rev-parse', '--show-toplevel', 'HEAD'],
                encoding="utf-8", stderr=subprocess.DEVNULL,
            ).strip().splitlines()
            if Path(top).resolve() != root.resolve():
                raise ValueError('site root is not the Git checkout root')
        except (OSError, subprocess.CalledProcessError, ValueError) as error:
            raise ValueError('H100 profile publication requires GITHUB_SHA or an identifiable local Git HEAD') from error
    if not re.fullmatch(r'[a-f0-9]{40}', revision):
        raise ValueError('H100 profile publication requires the exact deployment commit')
    base = f'{REPOSITORY}/blob/{revision}/{TRUNK3_REPORT.parent.as_posix()}'
    lines = len(receipt.read_text(encoding='utf-8').splitlines())

    def link_to_source(match):
        target = match[1]
        if target.startswith(('#', 'https://', 'http://')):
            return match[0]
        path, marker, fragment = target.partition('#')
        if path not in ('gpu-public.json', 'CALIBRATION.md') or not (report.parent / path).is_file():
            raise ValueError(f'unknown H100 profile results link: {target}')
        if path == receipt.name and marker:
            line = re.fullmatch(r'L([1-9][0-9]*)', fragment)
            if not line or int(line[1]) > lines:
                raise ValueError(f'invalid H100 receipt line anchor: {target}')
        return f']({base}/{target})'

    return re.sub(r'\]\(([^)]+)\)', link_to_source, report.read_text(encoding='utf-8'))


def comparison_table(text):
    """Split the first 12-column comparison table from its two passports."""
    before, marker, table = text.partition('\n| Corpus | Codec | Stored B |')
    if not marker:
        raise ValueError('genomic comparison table missing')
    table, separator, after = (marker[1:] + table).partition('\n\n')
    if not separator:
        raise ValueError('genomic comparison table lacks its passport')
    lines = table.splitlines()
    if any(len(line.strip('|').split('|')) != 12 for line in lines):
        raise ValueError('genomic comparison does not have 12 columns')
    return before, lines[:2], lines[2:], after


def ra_region_leads(rows):
    """Find strict displayed latency leads; equal rounded values make no verdict."""
    fields = [[cell.strip() for cell in row.strip('|').split('|')] for row in rows]
    leads = []

    def numeric_pair(field):
        match = re.match(r'^\[([^]]+) · P1\]\(', field)
        if not match:
            return (None, None)
        return tuple(float(value) if re.fullmatch(r'\d+\.\d+', value) else None for value in match[1].split(' / '))

    for corpus in ('chr1.fa', 'clean.fastq'):
        part = [row for row in fields if row[0] == corpus]
        ra = next(row for row in part if row[1] == 'ACEAPEX v2 / 12 --ra (64 KiB)')
        for column, width in ((8, '4 KiB'), (9, '64 KiB')):
            for percentile, index in (('p50', 0), ('p99', 1)):
                candidate = numeric_pair(ra[column])[index]
                peers = [numeric_pair(row[column])[index] for row in part if row is not ra]
                peers = [value for value in peers if value is not None]
                if candidate is not None and peers and candidate < min(peers):
                    leads.append(f'{corpus} {width} {percentile}')
    return leads


def combined_trunk_presentation(root, revision='main'):
    """Insert the two accepted RA rows while retaining both measured passports."""
    baseline = trunk_presentation(root)
    ra = ra_presentation(root, revision)
    if not ra:
        return baseline
    before, header, old_rows, old_passport = comparison_table(baseline)
    ra_intro, ra_header, ra_rows, ra_passport = comparison_table(ra)
    if header != ra_header or len(old_rows) != 12 or len(ra_rows) != 2:
        raise ValueError('unexpected genomic comparison shape')
    by_corpus = {}
    for row in ra_rows:
        corpus, label, *_ = [cell.strip() for cell in row.strip('|').split('|')]
        if label != 'ACEAPEX v2 / 12 --ra (64 KiB)' or corpus in by_corpus:
            raise ValueError('unexpected or duplicate RA row')
        by_corpus[corpus] = row
    combined = []
    for row in old_rows:
        combined.append(row)
        corpus, label, *_ = [cell.strip() for cell in row.strip('|').split('|')]
        if label == 'ACEAPEX v2 / 12':
            combined.append(by_corpus.pop(corpus))
    if by_corpus or len(combined) != 14:
        raise ValueError('missing accepted RA row placement')
    before = before.replace(' · HW-TRUNK-GPU-1\n', ' · HW-TRUNK-GPU-1 and HW-TRUNK-GPU-2\n', 1)
    before = before.replace('**Where ACEAPEX leads.**', '**Default-profile snapshot, where ACEAPEX leads.**', 1)
    before = before.replace('**Where competitors lead.**', '**Default-profile snapshot, where competitors lead.**', 1)
    before = before.replace('**Measurement scope.**', '**Default-profile measurement scope.**', 1)
    before = before.replace('One SHA-256-identified ACEAPEX v2 archive per corpus',
                            'In the default-profile snapshot, one SHA-256-identified ACEAPEX v2 archive per corpus', 1)
    intro = ra_intro.partition('\n')[2].strip()
    leads = ra_region_leads(combined)
    note = ('\n\nThe RA row has the lowest displayed accepted CPU latency for ' + ', '.join(leads) + '.'
            if leads else '')
    return ('\n\n'.join((before.rstrip(), '**Region-access profile addition.** ' + intro + note,
                        '\n'.join(header + combined), ra_passport.strip(), old_passport.strip())) + '\n')


def prepare(root, summary, started, commit, run_id):
    run = datetime.fromisoformat(started.replace('Z', '+00:00'))
    if run.tzinfo is None or not re.fullmatch(r'[0-9a-f]{40}', commit) or not re.fullmatch(r'[1-9][0-9]*', run_id):
        raise ValueError('invalid benchmark run identity')
    run = run.astimezone(timezone.utc)
    text = summary.read_text(encoding='utf-8')
    title, _, body = text.partition('\n')
    if title != '# Compressed Access Benchmark' or not all(
        f'\n## {heading}\n' in text for heading in ('A/A and pilot screen', 'Pinned competitors', 'Runner receipts')
    ):
        raise ValueError('expected an accepted compressed-access summary')
    if '| Published' not in text:
        raise ValueError('the summary contains no published benchmark row')
    results = root / 'docs/RESULTS'
    latest = results / 'LATEST.md'
    history = results / 'history' / f'{run.date()}.md'
    iso = run.isoformat(timespec='seconds').replace('+00:00', 'Z')
    run_url = f'{REPOSITORY}/actions/runs/{run_id}'
    snapshot = (
        f'# Latest results (nightly)\n\nRun started at {iso} UTC · benchmark commit `{commit}`.\n\n'
        f'[Run and runner receipts]({run_url})'
    )
    if (root / GPU_REPORT).is_file():
        snapshot += f' · [H100 and CPU thread results]({REPOSITORY}/blob/main/{GPU_REPORT.as_posix()})'
    if (root / TRUNK_REPORT).is_file():
        snapshot += f' · [Genomic storage, CPU and H100 results]({REPOSITORY}/blob/main/{TRUNK_REPORT.as_posix()})'
    if (root / RA_REPORT).is_file():
        snapshot += f' · [Genomic CPU region-access profile]({REPOSITORY}/blob/main/{RA_REPORT.as_posix()})'
    snapshot += '\n' + body
    if latest.exists():
        previous = STAMP.search(latest.read_text(encoding='utf-8'))
        if not previous or previous[1] > iso:
            raise ValueError('refusing to replace a newer or unidentified nightly snapshot')
    history.parent.mkdir(parents=True, exist_ok=True)
    for path in (latest, history):
        path.write_bytes(snapshot.encode('utf-8'))
        print(path.relative_to(root).as_posix())


def separate_diagnostics(text):
    main, diagnostics = [], []
    withheld = False
    for line in text.splitlines():
        if line.startswith('## '):
            withheld = line == '## Withheld timings'
        if withheld or line.startswith(('| Timing withheld:', '| No verdict (timing withheld):')) or ' | Screened out' in line:
            if line.startswith('|'):
                diagnostics.append('- ' + ' · '.join(cell.strip() for cell in line.strip('|').split('|') if cell.strip()))
            else:
                diagnostics.append(line)
        else:
            main.append(line)
    return '\n'.join(main), '\n'.join(diagnostics)


def site(root, archive, output):
    import markdown
    from report import SORT

    with archive.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != ARCHIVE_SHA256:
            raise ValueError('archived Pages release checksum differs')
    destination = output / ARCHIVE_SLUG
    with tarfile.open(archive) as source:
        for member in source.getmembers():
            if not (member.isfile() or member.isdir()):
                raise ValueError('unsupported member in the archived Pages release')
            name = Path(member.name)
            if not name.parts or name.parts[0] != 'site_real7d' or '..' in name.parts:
                raise ValueError('unexpected path in the archived Pages release')
            if len(name.parts) > 1:
                member.name = Path(*name.parts[1:]).as_posix()
                source.extract(member, destination, filter='data')
    if not (destination / 'index.html').is_file():
        raise ValueError('archived Pages homepage missing')

    def render(text):
        return markdown.markdown(html.escape(text, quote=False), extensions=['tables'])

    snapshot = (root / 'docs/RESULTS/LATEST.md').read_text(encoding='utf-8')
    latest, diagnostics = separate_diagnostics(snapshot)
    body = render(latest)
    gpu = root / GPU_REPORT
    if gpu.exists():
        text = gpu.read_text(encoding='utf-8').split('\n\n', 1)[1]
        gpu_body, gpu_diagnostics = separate_diagnostics(text)
        gpu_body = re.sub(r'^(#{1,3}) ', r'\1# ', gpu_body, flags=re.M)
        for filename in ('CALIBRATION.md', 'receipt.json'):
            gpu_body = gpu_body.replace(f']({filename})', f']({REPOSITORY}/blob/main/{GPU_REPORT.parent.as_posix()}/{filename})')
        body += render(gpu_body)
        diagnostics += '\n\n' + gpu_diagnostics
    revision = os.environ.get('GITHUB_SHA')
    trunk3 = trunk3_presentation(root, revision)
    trunk3_section = ''
    if trunk3:
        trunk3_body, trunk3_diagnostics = separate_diagnostics(trunk3)
        trunk3_body = re.sub(r'^(#{1,3}) ', r'\1# ', trunk3_body, flags=re.M)
        trunk3_section = f'<section id="genomics-h100-profiles">{render(trunk3_body)}</section>'
        diagnostics += '\n\n' + trunk3_diagnostics
    trunk = root / TRUNK_REPORT
    if trunk.exists():
        text = combined_trunk_presentation(root, revision or 'main')
        trunk_body, trunk_diagnostics = separate_diagnostics(text)
        trunk_body = re.sub(r'^(#{1,3}) ', r'\1# ', trunk_body, flags=re.M)

        def link_to_source(match):
            target = match[1]
            if target.startswith(('#', 'https://', 'http://')):
                return match[0]
            path, anchor, fragment = target.partition('#')
            resolved = (trunk.parent / path).resolve()
            if not resolved.is_relative_to(root.resolve()) or not resolved.exists():
                raise ValueError(f'unknown genomic results link: {target}')
            resource = 'tree' if resolved.is_dir() else 'blob'
            return f']({REPOSITORY}/{resource}/{TRUNK_EVIDENCE_REVISION}/{resolved.relative_to(root.resolve()).as_posix()}{anchor}{fragment})'

        trunk_body = re.sub(r'\]\(([^)]+)\)', link_to_source, trunk_body)
        genomic = render(trunk_body)
        previous = body.replace('<h1>', '<h2>', 1).replace('</h1>', '</h2>', 1)
        legacy_label = 'Historical genomic comparison' if trunk3_section else 'Genomic comparison'
        trunk3_link = ('<a href="#genomics-h100-profiles">H100 profile comparison</a> · '
                       if trunk3_section else '')
        body = ('<h1>Compressed Access Benchmark</h1>'
                f'<nav><a href="#genomics">{legacy_label}</a> · {trunk3_link}'
                '<a href="#nightly">Earlier access and search results</a> · '
                f'<a href="{REPOSITORY}/blob/main/docs/SHOWCASE.md#genomic-storage-cpu-and-nvidia-h100--hw-trunk-gpu-1">Showcase</a> · '
                f'<a href="{REPOSITORY}/blob/main/docs/DETAILS.md">Details and nightly history</a></nav>'
                f'<section id="genomics">{genomic}</section>{trunk3_section}<section id="nightly">{previous}</section>')
        diagnostics += '\n\n' + re.sub(r'\]\(([^)]+)\)', link_to_source, trunk_diagnostics)
    else:
        body += trunk3_section
    nav = (f'<nav aria-label="Related benchmarks"><a href="{REPOSITORY}/tree/main/benchmarks/kv-cache">'
           'KV-cache compression benchmark</a>: Measures stored size and compression and decompression throughput for language-model key/value tensors.</nav>')
    archive_link = f'<p><a href="{ARCHIVE_SLUG}/index.html">Archive: verified results 2026-11</a></p>'
    details = f'<details><summary>Diagnostics</summary>{render(diagnostics)}</details>'
    sortable_headers = """<script>
for (const cell of document.querySelectorAll('thead th')) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = cell.textContent;
  cell.scope = 'col';
  cell.replaceChildren(button);
}
for (const cell of document.querySelectorAll('tbody td')) {
  const label = cell.textContent.trim();
  const sortLabel = / · P[13]$/.test(label) ? label.replace(/ · P[13]$/, '').split(' / ')[0] : label;
  const number = sortLabel.replaceAll(',', '').replace(/%$/, '');
  cell.dataset.key = number && Number.isFinite(Number(number)) ? number : sortLabel;
}
</script>"""
    (output / 'index.html').write_text(
        '<!doctype html>\n<html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<title>Compressed Access Benchmark · Latest results</title>'
        '<style>body{font:16px system-ui;max-width:80rem;margin:2rem auto;padding:0 1rem}'
        'table{border-collapse:collapse;display:block;overflow:auto;font-variant-numeric:tabular-nums;margin:1rem 0}'
        'td,th{padding:.4rem .6rem;border-bottom:1px solid #bbc;text-align:left}'
        'thead{background:#edf3fa}details{margin:1rem 0}a{color:#17438a}'
        'th button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}'
        'th[aria-sort="ascending"] button::after{content:" ↑"}'
        'th[aria-sort="descending"] button::after{content:" ↓"}</style>'
        f'<body>{nav}<main>{body}{details}{archive_link}</main>{sortable_headers}{SORT}\n',
        encoding='utf-8',
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    snapshot = commands.add_parser('prepare')
    snapshot.add_argument('root', type=Path)
    snapshot.add_argument('summary', type=Path)
    snapshot.add_argument('started')
    snapshot.add_argument('commit')
    snapshot.add_argument('run_id')
    homepage = commands.add_parser('site')
    homepage.add_argument('root', type=Path)
    homepage.add_argument('archive', type=Path)
    homepage.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.command == 'prepare':
        prepare(args.root, args.summary, args.started, args.commit, args.run_id)
    else:
        site(args.root, args.archive, args.output)
