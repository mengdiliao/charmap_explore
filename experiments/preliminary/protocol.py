"""Frozen experimental design. Reuse historical position sampling and the full budget matrix."""
from pathlib import Path
import random

from scripts.experiment3 import HASH_VERSION, POSITIONS, REF, canonical
from scripts.position_budget_sensitivity import BUDGETS

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = "ReferenceJointCM"
ANCHOR = (8000, 512)
SEED = 55
CONTROL_SEED = 155
WORKLOADS = ("uniform", "zipf")
GRID = tuple((p, b) for p, budgets in BUDGETS.items() for b in budgets)
LEVELS = (0.512, 1.024, 2.048, 4.096)
PUBLISHED = ROOT / "results/preliminary"
E3 = ROOT / "runs/experiment3_unified_hashing"
SENSITIVITY = ROOT / "results/joint_cm_sensitivity.csv"
PROFILE = ROOT / "results/joint_profile/partitions.csv"


def controls():
    """Experiment 3 drew eight four-position controls first. Keep their original IDs."""
    rng = random.Random(CONTROL_SEED)
    seen = {REF}
    result = {}
    while len(result) < 8:
        positions = canonical(rng.sample(POSITIONS, 4))
        if positions not in seen:
            seen.add(positions)
            result[f"R1_{len(result)+1:02d}"] = positions
    return result


def positions_text(positions):
    return ";".join(map(str, positions))
