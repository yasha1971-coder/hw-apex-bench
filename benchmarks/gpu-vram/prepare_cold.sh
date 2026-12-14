#!/usr/bin/env bash
set -euo pipefail

out=$1
volume=${2:-}
volume_digests=${3:-}
mkdir -p "$out"

fetch() {
  curl -fLSs --retry 2 --connect-timeout 15 --max-time 480 "$1" -o "$2"
}

checked() {
  printf '%s  %s\n' "$1" "$2" | sha256sum -c -
}

# Three prefixes of public year-1 assembly files. Check each complete gzip
# and select complete FASTA lines before performing any timing.
hprc=https://human-pangenomics.s3.us-west-2.amazonaws.com/working/HPRC
for sample in HG00438.paternal HG00438.maternal HG00621.paternal; do
  case "$sample" in
    HG00438.paternal) accession=HG00438.1; sha=a5840157a6995c5fbc08698e52b614fbdf6f57a7245db944edb328a0b3e23ff8 ;;
    HG00438.maternal) accession=HG00438.2; sha=ca307e58dfba48336dd3a05d0ea59b87e3383a5a8c839e5b7c6e7ab6178d58ea ;;
    HG00621.paternal) accession=HG00621.1; sha=bb7d30232f423cabf8d2ebf7443d15aa42bdbfe826424e89ac5f0ee33b0bc780 ;;
  esac
  if [[ -n $volume ]]; then
    relative="aceapex_store/hprc/$accession.fa.gz"
    file="$volume/$relative"
    checked "$sha" "$file"
    printf '%s  %s\n' "$sha" "$relative" >> "$volume_digests"
  else
    file="$out/$sample.gz"
    fetch "$hprc/${sample%%.*}/assemblies/year1_f1_assembly_v2_genbank/$sample.f1_assembly_v2_genbank.fa.gz" "$file"
    checked "$sha" "$file"
  fi
  python3 - "$file" "$out/hprc-prefixes.fa" <<'PY'
import gzip
import sys

with gzip.open(sys.argv[1], 'rb') as inp:
    content = inp.read(128 * 1024 * 1024)
if len(content) != 128 * 1024 * 1024 or not content.startswith(b'>'):
    raise SystemExit('HPRC prefix failed the size or FASTA check')
with open(sys.argv[2], 'ab') as out:
    out.write(content[:content.rindex(b'\n') + 1])
PY
done

if [[ -n $volume ]]; then
  relative=genome/clean.fastq
  sha=4904f5398e602a1e7fb0f9490897f7dc2bbf36d4faf045e33dd8d0770284cf60
  cp -- "$volume/$relative" "$out/clean.fastq"
  checked "$sha" "$out/clean.fastq"
  printf '%s  %s\n' "$sha" "$relative" >> "$volume_digests"
fi

git init -q "$out/git-source"
git -C "$out/git-source" remote add origin https://github.com/git/git.git
for sha in 777489f9e09c8d0dd6b12f9d90de6376330577a2 fbe8d3079d4a96aeb4e4529cc93cc0043b759a05 683c54c999c301c2cd6f715c411407c413b1d84e; do
  git -C "$out/git-source" fetch --no-tags --depth=1 origin "$sha"
  git -C "$out/git-source" archive --prefix=git/ --format=tar "$sha" >> "$out/git-snapshots.tar-concat"
done

fetch https://ita.ee.lbl.gov/traces/NASA_access_log_Jul95.gz "$out/nasa-http-jul95.gz"
checked 199109ed0f273e095da6ccd5fc9dc4cd8bb58daa06d62135e62090fea9d27488 "$out/nasa-http-jul95.gz"
gzip -dc "$out/nasa-http-jul95.gz" > "$out/nasa-http-jul95.log"
checked 96551161b5bdcaacbc3c17fa108191c478fb35dfe87895c16e34a8f6552bf29a "$out/nasa-http-jul95.log"
