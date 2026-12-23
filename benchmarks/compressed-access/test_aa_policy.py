"""Local replay of runner and report policy; no benchmark or network needed."""
from pathlib import Path
import copy
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from nightly import prepare

with patch.dict(sys.modules, rapidgzip=types.ModuleType("rapidgzip")):
    from run import AANoise, aa, qualify_axis

HERE = Path(__file__).resolve().parent
RUNNERS = ("ubuntu-24.04", "ubuntu-24.04-arm", "macos-15")
IDENTITY = dict(input_sha256="a" * 64, input_bytes=1000, chromosome="UCSC hg38 chr22", hits=5, absent=1)


def axis(rows, **extra):
    return dict(aa=[dict(gap=0.0)], effect=0.5, accepted=True, rows=rows, **extra)


def noisy():
    return aa(lambda: ([1.0] * 5, [1.1] * 5))


def fixtures():
    search_rows = [dict(codec=c, bytes=10, setup_ms=0.1, queries_ms=dict.fromkeys(("1", "10", "100"), t),
                        total100_ms=t + 0.1) for c, t in
                   (("panvram parse", 2), ("zstdcat | rg", 3), ("xzcat | rg", 4), ("rg (raw)", 1))]
    audit = dict(worker_cpu_ns=[100] * 4, process_cpu_ms=2, wall_ms=2, decode_mb_s=10)
    p = axis([dict(codec="aceapex", bytes=10, workers=i, mb_s=10) for i in (1, 2, 4)],
             ace_audit=dict.fromkeys(("1", "2", "4"), audit), ace_blocks=4, ace_block_bytes=4096,
             copy_mb_s=dict.fromkeys(("1", "2", "4"), [20]))
    return [dict(runner=r, platform=r, cpus=4, input_sha256="b" * 64, input_bytes=1024, mode="time",
                 axes=dict(search=axis(search_rows, **IDENTITY), parallel=copy.deepcopy(p))) for r in RUNNERS]


class Policy(unittest.TestCase):
    def test_runner_keeps_linux_and_correctness_strict(self):
        for r in RUNNERS[:-1]:
            with self.assertRaises(AANoise):
                qualify_axis(r, True, noisy)
        with self.assertRaises(AANoise):
            qualify_axis("macos-15", False, noisy)
        with self.assertRaisesRegex(RuntimeError, "byte mismatch"):
            qualify_axis("macos-15", True, lambda: (_ for _ in ()).throw(RuntimeError("byte mismatch")))

    def run_report(self, receipts, root):
        inputs = root / "inputs"
        for r in receipts:
            path = inputs / r["runner"] / "receipt.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(r))
        env = dict(os.environ, COMPRESSED_ACCESS_PARALLEL="true", COMPRESSED_ACCESS_REGION="false",
                   COMPRESSED_ACCESS_FM="false")
        return subprocess.run([sys.executable, HERE / "report.py", inputs, root / "report"], env=env,
                              capture_output=True, text=True)

    def test_no_verdict_still_renders_and_prepares_nightly(self):
        rs = fixtures()
        rs[-1]["axes"]["search"] = qualify_axis("macos-15", True, noisy, lambda: IDENTITY)
        rs[-1]["axes"]["parallel"] = qualify_axis("macos-15", True, noisy)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            result = self.run_report(rs, root)
            self.assertEqual(result.returncode, 0, result.stderr)
            summary = root / "report/SUMMARY.md"
            md = summary.read_text()
            self.assertEqual(md.count("| No verdict |"), 2)
            self.assertIn("| ubuntu-24.04-arm | 4 | 0.00% | +50.00% | Published |", md)
            self.assertNotIn("### macos-15", md)
            self.assertIn("INCOMPLETE (A/A)", md)
            prepare(root, summary, "2026-12-14T19:00:00Z", "e" * 40, "49375691030")
            self.assertIn("No verdict", (root / "docs/RESULTS/LATEST.md").read_text())

    def test_report_rejects_linux_omission_or_invalid_receipt(self):
        for runner, corruption in ((0, None), (2, "gap"), (2, "rows"), (2, "attempts"), (2, "identity")):
            with self.subTest(runner=runner, corruption=corruption), tempfile.TemporaryDirectory() as d:
                rs = fixtures()
                omission = qualify_axis("macos-15", True, noisy, lambda: IDENTITY)
                if corruption == "gap":
                    omission["aa"][-1]["gap"] = 0.03
                elif corruption == "rows":
                    omission["rows"] = [{"codec": "should not publish"}]
                elif corruption == "attempts":
                    omission["aa"].pop()
                elif corruption == "identity":
                    omission["input_sha256"] = "c" * 64
                rs[runner]["axes"]["search"] = omission
                self.assertNotEqual(self.run_report(rs, Path(d)).returncode, 0)


if __name__ == "__main__":
    unittest.main()
