"""Offline regression and failure cases for the published non-AI studies."""
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments.preliminary import analysis, protocol, replay


class PreliminaryTests(unittest.TestCase):
    def setUp(self):
        self.rows, self.profile = analysis.archived()

    def test_primary_grid_and_supplement(self):
        sizes = (500, 2000, 8000, 32000, 128000)
        primary = {(p, p * b // 500) for p in sizes for b in (32, 64, 128, 256)}
        self.assertEqual(set(protocol.GRID), primary | {(p, 256) for p in sizes})
        tables = analysis.analyze(self.rows, self.profile)
        self.assertEqual([len(v) for v in tables.values()], [46, 2, 4, 18])
        self.assertEqual(sum(r["primary_grid"] for r in tables["01_sensitivity"]), 40)
        self.assertEqual(sum(r["fixed_256_bytes"] for r in tables["01_sensitivity"]), 10)
        analysis.compare(protocol.PUBLISHED, tables)

    def test_controls_preserve_historical_ids_and_exclude_ai(self):
        self.assertEqual(len(self.rows), 23 * 2 * 3 + 16)
        controls = protocol.controls()
        self.assertEqual(controls["R1_06"], (6, 7, -10, -5))
        self.assertEqual(len(set(controls.values())), 8)
        self.assertNotIn(protocol.REF, controls.values())
        self.assertTrue(all(r.get("group", "Random") == "Random" for r in self.rows))
        rows = analysis.analyze(self.rows, self.profile)["03b_positions"]
        for w, count in (("uniform", 8), ("zipf", 1)):
            subset = [r for r in rows if r["workload"] == w and r["design"] in controls]
            self.assertEqual(len(subset), 8)
            self.assertEqual(sum(r["delta_bloom_pp"] > 0 for r in subset), count)

    def test_losses_and_nested_projection(self):
        tables = analysis.analyze(self.rows, self.profile)
        for row in tables["02_losses"]:
            self.assertEqual(row["oracle_pct"], row["actual_joint_pct"] +
                             row["projection_loss_pp"] + row["hashing_loss_pp"])
        zipf = next(r for r in tables["02_losses"] if r["workload"] == "zipf")
        self.assertLess(zipf["exact_joint_pct"], zipf["bloom_pct"])
        self.assertEqual(tables["03a_count"][0]["exact_joint_pct"], Decimal("2.240805273"))

    def test_incomplete_or_duplicate_grid_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing"):
            analysis.analyze(self.rows[:-1], self.profile)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            analysis.analyze(self.rows + [self.rows[0]], self.profile)

    def test_corruption_rejected(self):
        for field, value in (("positions", "0;1;-2;-1"), ("false_negatives", "1"),
                             ("pruning_pct", "1"), ("exact_joint_pruning_pct", "0")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                bad = dict(self.rows[-1], **{field: value})
                analysis.analyze(self.rows[:-1] + [bad], self.profile)
        self.profile[-1]["zipf_exact_pruning_pct"] = "0"
        with self.assertRaisesRegex(ValueError, "Profile mismatch"):
            analysis.analyze(self.rows, self.profile)

    def test_unpinned_inputs_never_reach_java(self):
        with tempfile.TemporaryDirectory() as temp, patch("subprocess.run") as run:
            root = Path(temp)
            for name in analysis.EXPECTED:
                (root / name).write_text("wrong\n")
            with self.assertRaisesRegex(ValueError, "pinned"):
                replay.evaluate(root, root / "raw", "1g")
            run.assert_not_called()
