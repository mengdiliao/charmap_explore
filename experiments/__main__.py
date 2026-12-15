"""Reproduce the preliminary and AI studies without requesting new model responses."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from . import abc
from .preliminary import analysis, replay
from .preliminary.protocol import PUBLISHED, ROOT


def preliminary(dest, *, data=None, heap="4g", plots=True):
    if data is None:
        inputs = analysis.archived()
    else:
        replay.evaluate(data, dest / "raw", heap)
        inputs = analysis.replayed(dest / "raw")
    tables = analysis.analyze(*inputs)
    folder = dest / "report"
    analysis.write_tables(folder, tables)
    analysis.compare(PUBLISHED, tables)
    if plots:
        from .preliminary.figures import render
        render(folder, tables)
    print(f"Verified preliminary results across 23 settings and both workloads: {folder}")


def check():
    """Rebuild in temporary storage so even a failed check leaves published files alone."""
    with tempfile.TemporaryDirectory() as temp:
        preliminary(Path(temp) / "preliminary", plots=False)
        abc.reproduce(Path(temp) / "abc", plots=False)
    for script, action in (("aggregate_results.py", "--check"), ("joint_cm_sensitivity.py", "check")):
        subprocess.run([sys.executable, ROOT / "scripts" / script, action], check=True, cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("check", help="verify archived scores without Java, plots or raw data")
    for action, help_text in (("report", "rebuild tables and figures from archived scores"),
                              ("run", "evaluate the pinned Shalla inputs and compare to published scores")):
        cmd = commands.add_parser(action, help=help_text)
        cmd.add_argument("study", choices=("preliminary", "abc", "all"), default="all", nargs="?")
        cmd.add_argument("--out", type=Path, required=True, help="new directory for this reproduction")
        if action == "run":
            cmd.add_argument("--data", type=Path, default=ROOT / "data/shalla")
            cmd.add_argument("--heap", default="4g", help="Java heap per process (default 4g)")
    args = parser.parse_args()
    if args.action == "check":
        check()
        return
    out = args.out.resolve()
    if out.exists() or any(out.is_relative_to(path) for path in (abc.PUBLISHED, ROOT / "results")):
        parser.error("Use a new output directory outside results/ and runs/experiment_abc/")
    options = {}
    if args.action == "run":
        options = {"data": args.data.resolve(), "heap": args.heap}
    out.mkdir(parents=True, exist_ok=False)
    if args.study in ("preliminary", "all"):
        preliminary(out / "preliminary", **options)
    if args.study in ("abc", "all"):
        abc.reproduce(out / "abc", **options)


if __name__ == "__main__":
    main()
