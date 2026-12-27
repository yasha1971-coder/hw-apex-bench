"""Receipt-only regression checks; synthetic timing values never leave temp files."""

import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from monthly_cpu import CHR1, accepted_ra_table
from ra_results import RA_PIN, RA_PROFILE, ra_receipt, render
from render_results import INPUTS, INPUT_BYTES


ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "evidence/hw-trunk-gpu-1"


def fixture(stem, corpus, threads=(1, 16)):
    raw = [json.loads(line) for line in (BASELINE / f"cpu-{stem}.jsonl").read_text(encoding="utf-8").splitlines()]
    passport = raw[0]
    archive = passport["archive_metadata"]["aceapex"]
    archive.update(archive_sha256="1" * 64, block_bytes=65536, blocks=(INPUT_BYTES[corpus] + 65535) // 65536)
    passport["archive_metadata"] = {"aceapex": archive}
    passport["config"]["aceapex"] = RA_PROFILE
    passport["build"][0] = f"ACEAPEX 2.9.3 {RA_PIN}"
    passport["requested_threads"] = list(threads)
    if threads == (1,):
        passport["cpu_capacity"] = 4
        passport["unsupported_full_t16"] = True
    rows = []
    keys = []
    for row in raw[1:-1]:
        if row["codec"] != "aceapex" or row["type"] == "full" and row["threads"] not in threads:
            continue
        row["archive_sha256"] = archive["archive_sha256"]
        row["begin"]["concurrent_cpu_gt10"] = []
        row["end"]["concurrent_cpu_gt10"] = []
        row["load_pass"] = True
        kind = row["type"]
        if kind == "full":
            row["samples"] = [[1200000000, 10]] * 6
            row["aa_pass"] = True
        else:
            row["samples_ns"] = [[30000] * 1000] * 6
            row["aa_p50_pass"] = row["aa_p99_pass"] = True
        keys.append(f"{kind}:aceapex:{row['threads' if kind == 'full' else 'length']}")
        rows.append(row)
    passport["selected_cells"] = keys
    return [passport, *rows, raw[-1]]


def save(path, records):
    path.write_text("\n".join(json.dumps(row) for row in records) + "\n", encoding="utf-8")
    return path


class RAReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name)
        self.records = fixture("chr1", "chr1.fa")
        self.path = self.work / "cpu-ra-chr1.jsonl"

    def audit(self, *retries):
        return ra_receipt(save(self.path, self.records), "chr1.fa", BASELINE, retries)

    def test_numeric_and_retry(self):
        self.records[1]["begin"]["concurrent_cpu_gt10"] = [{"cpu_percent": 20}]
        self.records[1]["load_pass"] = False
        self.assertEqual(self.audit()[1]["full", "aceapex", 1], "LOADED")
        retry = copy.deepcopy(self.records[:2] + self.records[-1:])
        retry[0]["selected_cells"] = ["full:aceapex:1"]
        retry[1]["begin"]["concurrent_cpu_gt10"] = []
        retry[1]["load_pass"] = True
        path = save(self.work / "cpu-ra-chr1-retry1.jsonl", retry)
        self.assertEqual(self.audit(path)[1]["full", "aceapex", 1], 120.0)
        with self.assertRaisesRegex(ValueError, "retry repeated"):
            self.audit(path, path)

    def test_bad_geometry_and_missing_cell(self):
        self.records[0]["archive_metadata"]["aceapex"]["blocks"] += 1
        with self.assertRaisesRegex(ValueError, "geometry"):
            self.audit()
        self.records = fixture("chr1", "chr1.fa")
        self.records.pop(1)
        with self.assertRaisesRegex(ValueError, "missing RA"):
            self.audit()

    def test_wrong_range_or_control(self):
        row = next(row for row in self.records if row["type"] == "section")
        row["trace_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "range differs"):
            self.audit()
        self.records = fixture("chr1", "chr1.fa")
        self.records[1]["aa_pass"] = False
        with self.assertRaisesRegex(ValueError, "A/A flag"):
            self.audit()

    def test_runner_and_report(self):
        monthly = fixture("chr1", "chr1.fa", (1,))
        row = accepted_ra_table(save(self.path, monthly), CHR1, (1,), BASELINE)
        self.assertIn("Unavailable (runner capacity)", row)
        chr1 = save(self.path, self.records)
        fastq = save(self.work / "cpu-ra-fastq.jsonl", fixture("fastq", "clean.fastq"))
        report = render((chr1, fastq), BASELINE)
        for corpus in INPUTS:
            line = next(row for row in report.splitlines() if row.startswith(f"| {corpus} | ACEAPEX"))
            self.assertEqual(len(line.strip("|").split("|")), 12)
            self.assertEqual(line.count("N/S"), 4)

    def test_same_source_size_control(self):
        controls = {"source_receipt_sha256": "0" * 64, "rows": []}
        paths = []
        for stem, corpus in (("chr1", "chr1.fa"), ("fastq", "clean.fastq")):
            records = fixture(stem, corpus)
            paths.append(save(self.work / f"cpu-ra-{stem}.jsonl", records))
            archive = copy.deepcopy(records[0]["archive_metadata"]["aceapex"])
            archive.update(
                block_bytes=1048576, blocks=(INPUT_BYTES[corpus] + 1048575) // 1048576)
            controls["build"] = records[0]["build"]
            controls["rows"].append({"corpus": stem, "input_sha256": INPUTS[corpus], "output_sha256": INPUTS[corpus],
                                     "profile": "default level 12 (without --ra), size only", "archive_metadata": archive})
        path = self.work / "default-size-control.json"
        path.write_text(json.dumps(controls), encoding="utf-8")
        self.assertIn("Same-source size control", render(paths, BASELINE))
        controls["rows"][0]["output_sha256"] = "4" * 64
        path.write_text(json.dumps(controls), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "input, output or profile"):
            render(paths, BASELINE)

    def test_combined_site_table(self):
        sys.path.insert(0, str(ROOT / "benchmarks/compressed-access"))
        try:
            from nightly import combined_trunk_presentation, comparison_table, trunk_presentation
        finally:
            sys.path.pop(0)
        base = self.work / "evidence/hw-trunk-gpu-1"
        shutil.copytree(BASELINE, base)
        original = trunk_presentation(self.work)
        self.assertEqual(combined_trunk_presentation(self.work), original)
        ra = self.work / "evidence/hw-trunk-gpu-2"
        ra.mkdir()
        (ra / "CALIBRATION.md").write_text("Fixture only", encoding="utf-8")
        paths = [save(ra / f"cpu-ra-{stem}.jsonl", fixture(stem, corpus))
                 for stem, corpus in (("chr1", "chr1.fa"), ("fastq", "clean.fastq"))]
        (ra / "RA_RESULTS.md").write_text(render(paths, BASELINE), encoding="utf-8")
        combined = combined_trunk_presentation(self.work)
        _, _, rows, _ = comparison_table(combined)
        self.assertEqual(len(rows), 14)
        self.assertIn("--ra", rows[1])
        self.assertIn("--ra", rows[8])
        self.assertEqual([row for row in rows if "--ra" not in row], comparison_table(original)[2])
        self.assertEqual(sum(row.count(" · P1](") for row in rows), 80)
        self.assertEqual(combined.count("| Corpus | Codec | Stored B |"), 1)


class BoundedPrefixTests(unittest.TestCase):
    def test_partial_range_retry_is_replaced_and_reused(self):
        import hashlib
        import subprocess
        from unittest.mock import patch
        from fetch_fastq_prefix import SOURCE_SIZE, fetch_prefix

        payload = b"\x1f\x8b\x08abcde"
        attempts = 0

        def fake_curl(command, **kwargs):
            nonlocal attempts
            attempts += 1
            Path(command[command.index("--dump-header") + 1]).write_text(
                f"HTTP/1.1 206 Partial Content\nContent-Range: bytes 0-7/{SOURCE_SIZE}\n")
            out = Path(command[command.index("--output") + 1])
            out.write_bytes(payload[:4] if attempts == 1 else payload)
            status = 28 if attempts == 1 else 0
            return subprocess.CompletedProcess(command, status, "206\t8\t0.1\t80", "")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("fetch_fastq_prefix.subprocess.run", side_effect=fake_curl), \
                    patch("fetch_fastq_prefix.time.sleep"):
                prefix = fetch_prefix(root, limit=len(payload), workers=1)
                self.assertEqual(prefix.read_bytes(), payload)
                receipt = json.loads(prefix.with_suffix(".json").read_bytes())
                self.assertEqual(receipt["prefix_sha256"], hashlib.sha256(payload).hexdigest())
                self.assertEqual(len(receipt["chunks"][0]["attempts"]), 2)
                self.assertEqual(fetch_prefix(root, limit=len(payload), workers=1).read_bytes(), payload)
                self.assertEqual(attempts, 2)

if __name__ == "__main__":
    unittest.main()
