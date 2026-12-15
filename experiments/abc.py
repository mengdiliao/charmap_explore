"""Reproduce the published ABC study through its existing offline CLI."""
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED = ROOT / "runs/experiment_abc"
CLI = ROOT / "scripts/experiment_abc.py"


def stage(dest: Path, *, cached: bool):
    """Start from the frozen inputs. Never carry over reports, lock files or batches."""
    dest.mkdir(parents=True, exist_ok=False)
    for name in ("config.json", "random_candidates.json", "sample_manifest.json",
                 "sample_representativeness.json"):
        shutil.copyfile(PUBLISHED / name, dest / name)
    for folder in ("conditions", "preparation_benchmark", "profiles", "samples"):
        shutil.copytree(PUBLISHED / folder, dest / folder, ignore=shutil.ignore_patterns(".DS_Store"))
    if cached:
        cache, = (PUBLISHED / "evaluation").glob("*/cache.json")
        target = dest / cache.relative_to(PUBLISHED)
        target.parent.mkdir(parents=True)
        shutil.copyfile(cache, target)


def invoke(dest, action, *options):
    if action not in ("evaluate", "report"):
        raise ValueError(f"Unsupported offline operation {action}")
    subprocess.run([sys.executable, CLI, action, "--out", dest, *options], cwd=ROOT, check=True)


def stable(row):
    return {k: v for k, v in row.items()
            if k != "evaluation_batch" and not k.endswith("_seconds")}


def scores(folder):
    cache, = (folder / "evaluation").glob("*/cache.json")
    rows = json.loads(cache.read_text(encoding="utf-8"))
    return {name: stable(row) for name, row in rows.items()}


def stable_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return [stable(row) for row in csv.DictReader(stream)]


def compare(dest):
    """Timing and batch identifiers change when rebuilding the evaluation cache."""
    expected, actual = scores(PUBLISHED), scores(dest)
    if expected != actual:
        keys = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
        raise ValueError(f"{len(keys)} ABC cache differences, first key: {keys[0]}")
    for name in ("candidate_results", "baseline_results", "condition_status",
                 "condition_summary", "a3_96_call_summary", "matched_random", "factorial_effects",
                 "ai_overheads", "sample_token_counts", "failed_attempts"):
        file = Path("report") / f"{name}.csv"
        if stable_rows(dest / file) != stable_rows(PUBLISHED / file):
            raise ValueError(f"ABC replay differs from the published results in {file}")
    print("Verified ABC and A3-96 proposal scores, baselines and summaries.")


def reproduce(dest, data=None, heap="8g", plots=True):
    stage(dest, cached=data is None)
    if data is not None:
        invoke(dest, "evaluate", "--condition", "all", "--data", data, "--heap", heap)
    invoke(dest, "report", *(["--plots"] if plots else []))
    compare(dest)
