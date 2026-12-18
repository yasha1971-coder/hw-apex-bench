"""Keep accepted nightly tables and render the corresponding Pages homepage."""

import argparse
import hashlib
import html
import re
import tarfile
from datetime import datetime, timezone
from pathlib import Path


REPOSITORY = 'https://github.com/yasha1971-coder/hw-apex-bench'
ARCHIVE_SHA256 = 'f9f33a3e21fa5cabc84b5b832d36564da79bbf1e7378a289c1f52b215add9f43'
ARCHIVE_SLUG = 'archive/verified-results-2026-11'
GPU_REPORT = Path('evidence/hw-gpu-vram-1/RESULTS.md')
TRUNK_REPORT = Path('evidence/hw-trunk-gpu-1/RESULTS.md')
STAMP = re.compile(r'^Run started at ([^ ]+) UTC · ', re.M)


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
    trunk = root / TRUNK_REPORT
    if trunk.exists():
        text = trunk.read_text(encoding='utf-8')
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
            return f']({REPOSITORY}/{resource}/main/{resolved.relative_to(root.resolve()).as_posix()}{anchor}{fragment})'

        body += render(re.sub(r'\]\(([^)]+)\)', link_to_source, trunk_body))
        diagnostics += '\n\n' + re.sub(r'\]\(([^)]+)\)', link_to_source, trunk_diagnostics)
    genomic_overview = (
        "**ACEAPEX v2 / 12 stored 23.40% of chr1 and 25.01% of FASTQ, including required indexes.** For each input, the same SHA-256-identified archive decoded byte-exactly on AMD EPYC and NVIDIA H100.\n\n"
        "[Full HW-TRUNK-GPU-1 table and receipts](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/SHOWCASE.md#genomic-storage-cpu-and-nvidia-h100--hw-trunk-gpu-1)\n\n"
        "**Trade-offs:** Zstd-seekable had lower measured CPU region latency on both inputs. All three measured nvCOMP paths completed full H100 decode sooner in both timing modes. GPU region timings are available only for ACEAPEX in this run.\n\n"
        "**In progress:** a separate region-read profile; not part of this comparison.\n\n"
        "[Details: region reads, search, reproducibility and nightly history](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/DETAILS.md)\n\n"
    )
    overview = f'<section aria-label="Genomic comparison">{render(genomic_overview)}</section>'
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
  const number = label.replaceAll(',', '').replace(/%$/, '');
  cell.dataset.key = number && Number.isFinite(Number(number)) ? number : label;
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
        f'<body><main>{overview}{body}{details}{archive_link}</main>{sortable_headers}{SORT}\n',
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
