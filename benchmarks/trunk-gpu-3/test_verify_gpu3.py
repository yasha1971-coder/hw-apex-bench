"""Synthetic receipt regression checks; no timing or GPU resource is used."""

import copy
import hashlib
import json
from pathlib import Path
import unittest

from verify_gpu3 import (ACE_FULL, ACE_RANGE, BINARIES, BLOCKS, CPU_RANGES, ENCODERS,
                         HARNESS, INPUTS, INPUT_BYTES, NV_FULL, PIN, PROFILES,
                         SCHEMA, SHORT_NAMES, ZSTD_PIN, public_json_text, summarize)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def archive_row(corpus, variant):
    profile, block_name = variant.split("_")
    size = INPUT_BYTES[corpus]
    block = BLOCKS[block_name]
    blocks = (size + block - 1) // block
    metadata = 68 + 64 * blocks
    streams = {}
    for name in ("lit", "off", "len", "cmd"):
        kind = ("mode2" if profile == "open" else "mode0") if name == "lit" else "raw"
        streams[name] = {"stored_bytes": 1000, "decoded_bytes": 1000,
                         "chunk_bytes": 65536 if name == "lit" else 4096, "chunks": {kind: 1}}
    return {"type": "archive", "corpus": SHORT_NAMES[corpus], "input_bytes": size, "input_sha256": INPUTS[corpus],
            "profile": profile, "variant": variant, "archive": f"{SHORT_NAMES[corpus]}.{variant}.aet",
            "archive_bytes": metadata + 4000, "archive_sha256": digest(corpus + variant), "format_version": 2,
            "block_bytes": block, "blocks": blocks, "archive_metadata_bytes": metadata, "payload_bytes": 4000,
            "header_xxh3_le_hex": "1" * 16, "streams": streams, "output_bytes": size,
            "output_sha256": INPUTS[corpus], "byte_equal": True}


def timing(corpus, path, archive=None):
    width = int(path.rsplit("-", 1)[1]) if path in ACE_RANGE else 0
    return {"path": path, "raw_bytes": INPUT_BYTES[corpus],
            "stored_bytes": archive["archive_bytes"] if archive else 1000,
            "temp_bytes": 1000, "windows": 1000 if width else 0, "read_bytes": width,
            "byte_equal": True, "archive_sha256": archive["archive_sha256"] if archive else digest("-".join(path.split("-")[:2])),
            "output_sha256": CPU_RANGES[(corpus, width)] if width else INPUTS[corpus],
            "samples_ms": [1.0] * (2000 if width else 10)}


def mutations(archive):
    stored = archive["archive_bytes"]
    start = max(archive["archive_metadata_bytes"], stored // 2)
    rows = [{"kind": "magic", "offset": 0, "xor_mask": 1, "plan_error": -2,
             "verified": {"outcome": "plan_rejected"}, "unverified": {"outcome": "plan_rejected"}},
            {"kind": "xxh3", "offset": 28, "xor_mask": 1, "plan_error": 0,
             "verified": {"outcome": "status_rejected", "rc": -9, "status": 16},
             "unverified": {"outcome": "identical", "rc": 0, "status": 0}}]
    for i in range(20):
        rows.append({"kind": "payload", "offset": start + (stored - start - 1) * i // 19,
                     "xor_mask": 1 << ((i + 2) % 8), "plan_error": 0,
                     "verified": {"outcome": "status_rejected", "rc": -9, "status": 16},
                     "unverified": {"outcome": "wrong_bytes", "rc": 0, "status": 0}})
    return rows


def fixture():
    record = {"schema": SCHEMA, "codec_sha": PIN, "benchmark_sha": "a" * 40, "receipt_sha256": "b" * 64,
              "worker_status": 0, "lifecycle": {"compute_rate_usd_h": 4.39, "controller_elapsed_s": 3600,
              "compute_cost_upper_estimate_usd": 4.39, "confirmed_deleted": True},
              "passport": {"gpu_model": "NVIDIA H100 80GB HBM3", "encoder_zstd_commit": ZSTD_PIN,
                           "encoder_profiles": ENCODERS, "nvcomp_version": "5.3.0.16", "full_verified_flag": 0,
                           "full_no_verify_flag": 2, "range_global_verification": False,
                           "binary_sha256": {name: digest(name) for name in BINARIES},
                           "harness_sha256": {name: digest(name) for name in HARNESS}},
              "smoke_pass": True, "cpu_post_identity_pass": True, "corpora": {}}
    for corpus in INPUTS:
        item = {"input": {"bytes": INPUT_BYTES[corpus], "sha256": INPUTS[corpus]},
                "profiles": {}, "nvcomp": [timing(corpus, p) for p in NV_FULL]}
        for variant in PROFILES:
            archive = archive_row(corpus, variant)
            item["profiles"][variant] = {"archive": archive, "rows": [timing(corpus, p, archive) for p in (*ACE_FULL, *ACE_RANGE)],
                                          "mutations": mutations(archive)}
        record["corpora"][corpus] = item
    return record


class GPU3ReceiptTests(unittest.TestCase):
    def test_exact_grid_and_diagnostic_wrong_bytes(self):
        result = summarize(fixture())
        self.assertEqual(len(result["rows"]), 84)
        self.assertEqual(len(result["corruption"]), 12)
        self.assertTrue(all(row["p50_accepted"] for row in result["rows"]))
        self.assertEqual(result["corruption"][0]["unverified"]["wrong_bytes"], 20)

    def test_public_projection_compact_and_lossless(self):
        record = fixture()
        encoded = public_json_text(record)
        self.assertEqual(json.loads(encoded), record)
        self.assertLess(len(encoded.encode("utf-8")), 1_000_000)
        self.assertEqual(encoded.count('"samples_ms": ['), 84)

    def test_failed_aa_is_withheld(self):
        record = fixture()
        row = record["corpora"]["chr1.fa"]["profiles"]["zstd_1m"]["rows"][0]
        row["samples_ms"] = [1.0] * 5 + [2.0] * 5
        result = summarize(record)
        self.assertFalse(result["rows"][0]["p50_accepted"])

    def test_integrity_gates(self):
        for what in ("archive", "range", "verified_mutation", "missing", "deletion", "budget"):
            with self.subTest(what=what):
                record = fixture()
                first = record["corpora"]["chr1.fa"]["profiles"]["zstd_1m"]
                if what == "archive":
                    first["archive"]["archive_bytes"] += 1
                elif what == "range":
                    first["rows"][-1]["output_sha256"] = "0" * 64
                elif what == "verified_mutation":
                    first["mutations"][2]["verified"] = {"outcome": "wrong_bytes", "rc": 0, "status": 0}
                elif what == "missing":
                    first["rows"].pop()
                elif what == "deletion":
                    record["lifecycle"]["confirmed_deleted"] = False
                else:
                    record["lifecycle"]["controller_elapsed_s"] = 20000
                with self.assertRaises((ValueError, KeyError)):
                    summarize(record)


if __name__ == "__main__":
    unittest.main()
