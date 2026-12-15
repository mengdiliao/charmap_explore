"""Run the existing Java evaluator and joint profiler without changing the ABC build."""
import json
from pathlib import Path
import subprocess

from scripts.experiment3 import verify
from .protocol import (ANCHOR, CONTROL_SEED, GRID, HASH_VERSION, REF, REFERENCE, ROOT,
                       SEED, controls)


def evaluate(data: Path, raw: Path, heap: str):
    hashes = verify(data)
    raw.mkdir(parents=True, exist_ok=False)
    classes = raw / "classes"
    classes.mkdir()
    sources = sorted((ROOT / "src/main/java").rglob("*.java"))
    subprocess.run(["javac", "--release", "21", "-encoding", "UTF-8", "-d", classes,
                    *sources, Path(__file__).with_name("Replay.java")], check=True)
    reference = "\t".join(map(str, (REFERENCE, *REF))) + "\n"
    random_rows = "".join("\t".join(map(str, (name, *pos))) + "\n"
                          for name, pos in controls().items())
    (raw / "reference.tsv").write_text(reference, encoding="ascii")
    (raw / "positions.tsv").write_text(reference + random_rows, encoding="ascii")
    with (raw / "grid.tsv").open("w", encoding="ascii") as grid:
        for p, b in GRID:
            design = "positions.tsv" if (p, b) == ANCHOR else "reference.tsv"
            print(p, b, design, sep="\t", file=grid)
    settings = dict(input_sha256=hashes, hash_version=HASH_VERSION, partition_seed=SEED,
                    random_seed=CONTROL_SEED)
    (raw / "settings.json").write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    java = ["java", f"-Xmx{heap}", "-cp", classes]
    with (raw / "evaluation.log").open("w", encoding="utf-8") as log:
        subprocess.run([*java, "Replay", data, raw, str(SEED), HASH_VERSION],
                       stdout=log, check=True)
    subprocess.run([*java, "charmap.experiments.JointProfile", data, raw / "profile"], check=True)
