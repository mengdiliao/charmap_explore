"""Check the offline boundary and ensure reproduction can't reuse stale outputs."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiments import abc
from experiments.__main__ import main


class ReproductionTests(unittest.TestCase):
    def test_fresh_abc_replay_has_no_cached_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "abc"
            abc.stage(out, cached=False)
            self.assertEqual(len(list(out.glob("conditions/*/generation/response.txt"))), 29)
            self.assertFalse((out / "evaluation").exists())
            self.assertFalse((out / "report").exists())
            with self.assertRaises(FileExistsError):
                abc.stage(out, cached=True)

    def test_archived_scores_and_aliases(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "abc"
            abc.reproduce(out, plots=False)
            rows = abc.stable_rows(out / "report/candidate_results.csv")
            self.assertEqual(len(rows), 816)
            self.assertTrue(all(r["evaluation_status"] == "evaluated" and
                                r["false_negatives"] == "0" for r in rows))
            for r in rows:
                if r["group"] in ("B0", "C0"):
                    self.assertEqual(r["source_condition"], "A3")
                if r["group"] == "C2":
                    self.assertEqual(r["source_condition"], "B2_" + r["workload"])

    def test_api_actions_blocked(self):
        with patch("subprocess.run") as run:
            for action in ("count-tokens", "generate"):
                with self.assertRaises(ValueError):
                    abc.invoke(Path("unused"), action)
            run.assert_not_called()

    def test_published_directories_and_existing_runs_protected(self):
        for dest in (abc.PUBLISHED, abc.PUBLISHED / "conditions/new", abc.ROOT / "results/new"):
            with patch("sys.argv", ["experiments", "report", "--out", str(dest)]), \
                    patch("sys.stderr"), self.assertRaises(SystemExit):
                main()
