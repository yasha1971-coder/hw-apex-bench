"""Offline Pages regression tests for the independently measured H100 section."""

import hashlib
import io
import os
import subprocess
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import nightly


REVISION = "a" * 40


class Trunk3PagesTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.report = self.root / nightly.TRUNK3_REPORT
        self.report.parent.mkdir(parents=True)
        self.receipt = self.report.with_name("gpu-public.json")
        self.calibration = self.report.with_name("CALIBRATION.md")

    def write_report(self):
        rows = ["# HW-TRUNK-GPU-3 — H100 full and regional decode", "",
                "| Corpus | Profile | Stored B |", "| --- | --- | --- |"]
        for index in range(18):
            rows.append(f"| fixture | profile-{index} | [{index + 1} · P1](gpu-public.json#L{index + 1}) |")
        rows += ["", "[Public receipt](gpu-public.json)", "[Preregistration](CALIBRATION.md)"]
        self.report.write_text("\n".join(rows) + "\n", encoding="utf-8")
        self.calibration.write_text("# Synthetic test only\n", encoding="utf-8")

    def write_receipt(self):
        self.receipt.write_text("{\n" + "\n" * 18 + "}\n", encoding="utf-8")

    def test_requires_both_evidence_files_and_exact_revision(self):
        self.assertEqual(nightly.trunk3_presentation(self.root, None), "")
        self.write_report()
        self.assertEqual(nightly.trunk3_presentation(self.root, None), "")
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "exact deployment commit"):
            nightly.trunk3_presentation(self.root, "main")
        self.report.unlink()
        self.assertEqual(nightly.trunk3_presentation(self.root, None), "")
        self.write_report()
        text = nightly.trunk3_presentation(self.root, REVISION)
        base = f"{nightly.REPOSITORY}/blob/{REVISION}/{nightly.TRUNK3_REPORT.parent.as_posix()}"
        self.assertEqual(text.count(f"]({base}/gpu-public.json#L"), 18)
        self.assertIn(f"]({base}/gpu-public.json#L18)", text)
        self.assertIn(f"]({base}/CALIBRATION.md)", text)
        self.assertIn(f"]({base}/gpu-public.json)", text)
        self.assertNotIn("](gpu-public.json", text)
        self.report.write_text(text.replace(f"{base}/gpu-public.json#L18", "gpu-public.json#L999"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "invalid H100 receipt line anchor"):
            nightly.trunk3_presentation(self.root, REVISION)

    def test_local_git_head_fallback(self):
        self.write_report()
        self.write_receipt()
        with self.assertRaisesRegex(ValueError, "identifiable local Git HEAD"):
            nightly.trunk3_presentation(self.root, None)
        # A self-contained, temporary fixture repository; no external Git writes.
        git = ["git", "-C", str(self.root)]
        subprocess.run(git + ["init", "-q"], check=True)
        subprocess.run(git + ["add", "--", str(self.report), str(self.receipt), str(self.calibration)], check=True)
        subprocess.run(git + ["-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                              "commit", "-qm", "Synthetic test fixture"], check=True)
        local_head = subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip()
        text = nightly.trunk3_presentation(self.root, None)
        self.assertIn(f"{nightly.REPOSITORY}/blob/{local_head}/{nightly.TRUNK3_REPORT.parent.as_posix()}/gpu-public.json#L1", text)
        self.assertIn(f"{nightly.REPOSITORY}/blob/{REVISION}/", nightly.trunk3_presentation(self.root, REVISION))

    def test_site_preserves_historical_table_and_adds_independent_section(self):
        latest = self.root / "docs/RESULTS/LATEST.md"
        latest.parent.mkdir(parents=True)
        latest.write_text("# Latest results (nightly)\n\nFixture only\n", encoding="utf-8")
        legacy = self.root / nightly.TRUNK_REPORT
        legacy.parent.mkdir(parents=True)
        legacy.write_text("# Existing historical report\n", encoding="utf-8")
        archived = self.root / "archive.tar.gz"
        archive_content = b"archived homepage"
        with tarfile.open(archived, "w:gz") as tar:
            member = tarfile.TarInfo("site_real7d/index.html")
            member.size = len(archive_content)
            tar.addfile(member, io.BytesIO(archive_content))
        checksum = hashlib.sha256(archived.read_bytes()).hexdigest()
        old = "# Historical report\n\n| Codec | Stored B |\n| --- | --- |\n| legacy | 42 |\n"
        before, after = self.root / "before", self.root / "after"
        with patch.object(nightly, "ARCHIVE_SHA256", checksum), \
                patch.object(nightly, "combined_trunk_presentation", return_value=old), \
                patch.dict(os.environ, GITHUB_SHA=REVISION):
            nightly.site(self.root, archived, before)
            self.write_report()
            self.write_receipt()
            nightly.site(self.root, archived, after)
        old_page = (before / "index.html").read_text(encoding="utf-8")
        new_page = (after / "index.html").read_text(encoding="utf-8")
        historical = old_page.split('<section id="genomics">', 1)[1].split('</section>', 1)[0]
        self.assertIn(f'<section id="genomics">{historical}</section>', new_page)
        self.assertNotIn('id="genomics-h100-profiles"', old_page)
        self.assertIn('href="#genomics-h100-profiles"', new_page)
        section = new_page.split('<section id="genomics-h100-profiles">', 1)[1].split('</section>', 1)[0]
        self.assertEqual(section.count("<tr>"), 19)  # 18 observations, one header
        base = f"{nightly.REPOSITORY}/blob/{REVISION}/{nightly.TRUNK3_REPORT.parent.as_posix()}"
        self.assertIn(f'href="{base}/gpu-public.json#L18"', section)
        self.assertNotIn('href="gpu-public.json', section)
        self.assertEqual((after / nightly.ARCHIVE_SLUG / "index.html").read_bytes(), archive_content)


if __name__ == "__main__":
    unittest.main()
