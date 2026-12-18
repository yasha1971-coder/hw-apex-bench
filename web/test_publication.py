"""Regression checks for evidence corruption at the publication boundary."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from validate_publication import load_jsonl, verify_files


class PublicationIntegrityTests(unittest.TestCase):
    def test_binary_corruption_is_rejected(self):
        with self.assertRaises(UnicodeDecodeError):
            load_jsonl(b"Y\xaa\xe7\x8ax-")

    def test_truncated_record_is_rejected(self):
        with self.assertRaises(ValueError):
            load_jsonl(b'{"value": 1')

    def test_nonfinite_and_duplicate_values_are_rejected(self):
        for data in (b'{"value": NaN}', b'{"value": Infinity}',
                     b'{"value": 1, "value": 2}'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                load_jsonl(data)

    def test_blank_lines_and_nonobjects_are_rejected(self):
        for data in (b'', b'{}\n\n{}\n', b'[]\n'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                load_jsonl(data)

    def test_valid_utf8_preserves_values(self):
        self.assertEqual(load_jsonl('{"label":"µs", "value":0.87}\n'.encode()),
                         [{"label": "µs", "value": 0.87}])

    def test_same_length_numeric_tampering_is_rejected(self):
        original = b'{"value":0.87}\n'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "results.jsonl"
            expected = {"results.jsonl": {"bytes": len(original),
                        "sha256": hashlib.sha256(original).hexdigest()}}
            path.write_bytes(original)
            verify_files(root, expected)
            path.write_bytes(b'{"value":1.87}\n')
            with self.assertRaisesRegex(ValueError, "integrity mismatch"):
                verify_files(root, expected)


class ManifestRefreshTests(unittest.TestCase):
    def test_generated_readme_refresh_and_determinism(self):
        import json
        import subprocess
        import sys
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            clone = Path(directory) / "repo"
            subprocess.run(["git", "clone", "--quiet", "--local", str(root), str(clone)],
                           check=True, capture_output=True)
            def run(*args):
                return subprocess.run([sys.executable, *args], cwd=clone,
                                      text=True, capture_output=True)
            manifest = clone / "evidence/published-results.json"
            before = manifest.read_bytes()
            self.assertEqual(run("web/refresh_manifest.py").returncode, 0)
            self.assertEqual(before, manifest.read_bytes())
            data = (clone / "results.jsonl").read_bytes()
            source = clone / "harness/presentation.py"
            text = source.read_text()
            readme = clone / "README.md"
            original_readme = readme.read_bytes()
            phrase = "Measure random access into compressed data:"
            replacement = "Measure verified random access into compressed data:"
            self.assertIn(phrase.encode(), original_readme)
            self.assertEqual(text.count(phrase), 1)
            source.write_text(text.replace(phrase, replacement, 1))
            report = run("harness/report.py")
            self.assertEqual(report.returncode, 0, report.stderr)
            self.assertNotEqual(readme.read_bytes(), original_readme)
            self.assertIn(replacement.encode(), readme.read_bytes())
            refused = run("web/validate_publication.py")
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("Publication integrity mismatch: README.md", refused.stderr)
            result = run("web/refresh_manifest.py")
            self.assertEqual(result.returncode, 0, result.stderr)
            accepted = run("web/validate_publication.py")
            self.assertEqual(accepted.returncode, 0, accepted.stderr)
            expected = json.loads(before)
            actual = json.loads(manifest.read_bytes())
            self.assertEqual(set(expected["files"]), set(actual["files"]))
            for name in actual["files"]:
                for key in ("bytes", "sha256"):
                    actual["files"][name][key] = expected["files"][name][key]
            self.assertEqual(actual, expected)
            self.assertEqual(data, (clone / "results.jsonl").read_bytes())
            subprocess.run(["git", "-C", str(clone), "add",
                            "evidence/published-results.json"], check=True)
            first = manifest.read_bytes()
            self.assertEqual(run("web/refresh_manifest.py").returncode, 0)
            self.assertEqual(first, manifest.read_bytes())
            subprocess.run(["git", "-C", str(clone), "diff", "--exit-code",
                            "--", "evidence/published-results.json"], check=True)

    def test_missing_input_leaves_manifest_unchanged(self):
        import json
        from refresh_manifest import refresh
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "evidence").mkdir()
            target = root / "evidence/published-results.json"
            target.write_text(json.dumps({"schema": "cabench-publication-v1",
                "files": {"missing": {"bytes": 0, "sha256": ""}}}))
            before = target.read_bytes()
            with self.assertRaises(FileNotFoundError):
                refresh(root)
            self.assertEqual(before, target.read_bytes())



class GenomicPresentationTests(unittest.TestCase):
    def test_published_comparison_preserves_values_and_receipt_links(self):
        import importlib.util
        import re

        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location(
            "nightly", root / "benchmarks/compressed-access/nightly.py")
        nightly = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nightly)

        original = (root / nightly.TRUNK_REPORT).read_text(encoding="utf-8")
        showcase = (root / "docs/SHOWCASE.md").read_text(encoding="utf-8")
        site = nightly.combined_trunk_presentation(root)

        def table(text):
            lines = text.splitlines()
            start = next(i for i, line in enumerate(lines) if line.startswith("| Corpus | Codec | Stored B |"))
            end = next(i for i in range(start, len(lines)) if not lines[i].startswith("| "))
            return lines[start:end]

        def unlinked(row):
            return re.sub(r"\[([^\]]+) · P1\](?:\([^)]+\)|\[[^\]]+\])", r"\1", row)

        expected = table(original)
        self.assertEqual(len(expected), 14)
        expected_ra = table((root / nightly.RA_REPORT).read_text(encoding="utf-8"))[2:] \
            if (root / nightly.RA_REPORT).is_file() else []
        for page in (site, showcase):
            with self.subTest(page=page[:40]):
                rows = table(page)
                self.assertEqual(len(rows), 14 + len(expected_ra))
                old_rows = [row for row in rows if "ACEAPEX v2 / 12 --ra" not in row]
                new_rows = [row for row in rows if "ACEAPEX v2 / 12 --ra" in row]
                self.assertEqual(sum(row.count(" · P1") for row in old_rows), 68)
                self.assertEqual(sum(row.count("retry1.jsonl") + row.count("-retry]")
                                     for row in old_rows), 4)
                self.assertEqual([unlinked(row) for row in old_rows], expected)
                self.assertEqual([unlinked(row) for row in new_rows], expected_ra)
                for shown, raw in zip(new_rows, expected_ra):
                    numeric = sum(bool(re.search(r"\d", cell)) for cell in raw.strip("|").split("|")[2:])
                    self.assertEqual(shown.count(" · P1"), numeric)
        self.assertLess(showcase.index("## Genomic storage, CPU and NVIDIA H100 · HW-TRUNK-GPU-1"),
                        showcase.index("## Capability map"))
        for row in table(site):
            for directory, path, number in re.findall(
                    r"/evidence/(hw-trunk-gpu-[12])/([^/#]+)#L(\d+)\)", row):
                receipt = root / "evidence" / directory / path
                self.assertTrue(receipt.is_file())
                self.assertLessEqual(int(number), len(receipt.read_text(encoding="utf-8").splitlines()))

if __name__ == "__main__":
    unittest.main()
