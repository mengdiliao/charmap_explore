"""One analysis for archived CSVs and fresh Java evaluations. No model selection."""
import csv
from decimal import Decimal
import json

from scripts.experiment3 import EXPECTED
from .protocol import (ANCHOR, CONTROL_SEED, E3, GRID, HASH_VERSION, LEVELS, PROFILE,
                       REF, REFERENCE, SEED, SENSITIVITY, WORKLOADS, controls, positions_text)

BASELINES = ("Oracle", "OptimizedBloom", REFERENCE)
STORED = 2_926_705
QUERIES = 10_000_000
POSITIVE = {"uniform": 7_493_560, "zipf": 9_442_030}


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or any(None in r or None in r.values() for r in rows):
        raise ValueError(f"Empty or malformed CSV: {path}")
    return rows


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(rows, key, expected, label):
    indexed = {}
    for row in rows:
        k = key(row)
        require(k not in indexed, f"Duplicate {label}: {k}")
        indexed[k] = row
    missing, extra = expected - indexed.keys(), indexed.keys() - expected
    require(not missing and not extra, f"Invalid {label}: missing {missing}, extra {extra}")
    return indexed


def metric_key(r):
    return int(r["partition_size"]), int(r["budget_bytes"]), r["workload"], r["algorithm"]


def archived():
    """Only take unselected baselines and the complete fixed-k random subset."""
    rows = []
    for r in read(SENSITIVITY):
        if r["method"] in BASELINES:
            require(r["method"] == r["algorithm"] and r["hash_version"] == HASH_VERSION
                    and int(r["partition_seed"]) == SEED, "Sensitivity configuration changed")
            rows.append(r)
    cfg = json.loads((E3 / "config.json").read_text(encoding="utf-8"))
    runtime = json.loads((E3 / "runtime.json").read_text(encoding="utf-8"))
    require(cfg["input_sha256"] == EXPECTED and runtime["hash_version"] == HASH_VERSION
            and cfg["partition_seed"] == SEED and cfg["random_seeds"] == [CONTROL_SEED]
            and (cfg["partition_size"], cfg["budget"]) == ANCHOR, "Experiment 3 settings changed")
    # Require the anchor to agree across the two separately published evaluations.
    anchor = unique((r for r in read(E3 / "results.csv") if r["algorithm"] in BASELINES),
                    metric_key, {(*ANCHOR, w, a) for w in WORKLOADS for a in BASELINES}, "anchor")
    for row in rows:
        key = metric_key(row)
        if key in anchor:
            for field in ("positions", "retained", "pruning_pct", "exact_joint_pruning_pct"):
                require(row[field] == anchor[key][field], f"Anchor mismatch: {key} {field}")
    for r in read(E3 / "proposal_results.csv"):
        if r["group"] == "Random" and len(r["positions"].split(";")) == 4:
            rows.append(dict(r, algorithm=r["proposal_id"]))
    return rows, read(PROFILE)


def replayed(raw):
    settings = json.loads((raw / "settings.json").read_text(encoding="utf-8"))
    require(settings == dict(input_sha256=EXPECTED, hash_version=HASH_VERSION,
                             partition_seed=SEED, random_seed=CONTROL_SEED), "Replay settings changed")
    rows = []
    for p, b in GRID:
        batch = read(raw / f"p{p}_b{b}/results.csv")
        require(all(metric_key(r)[:2] == (p, b) for r in batch), f"Wrong batch: {p}/{b}")
        rows.extend(batch)
    return rows, read(raw / "profile/partitions.csv")


def validate(row, designs):
    p, b, w, name = metric_key(row)
    partitions = (STORED + p - 1) // p
    pairs = QUERIES * partitions
    retained = int(row["retained"])
    expected = dict(dataset_rows=STORED, unique_stored=STORED, queries=QUERIES,
                    partitions=partitions, global_positive=POSITIVE[w],
                    global_negative=QUERIES - POSITIVE[w], query_partition_pairs=pairs,
                    oracle_retained=POSITIVE[w], false_positive_pairs=retained - POSITIVE[w],
                    false_negatives=0, payload_used_bytes=0 if name == "Oracle" else b)
    for field, value in expected.items():
        require(int(row[field]) == value, f"Invalid {field} at {metric_key(row)}")
    score = Decimal(row["pruning_pct"])
    require(POSITIVE[w] <= retained <= pairs and
            abs(score - Decimal(100 * (pairs - retained)) / pairs) <= Decimal("1e-9"),
            f"Inconsistent pruning at {metric_key(row)}")
    if name == "Oracle":
        require(retained == POSITIVE[w], "Invalid oracle")
    if name in designs:
        require(row["positions"] == positions_text(designs[name]), f"Position mismatch: {name}")
        require(score <= Decimal(row["exact_joint_pruning_pct"]) <= 100,
                f"Invalid projection ceiling: {name}")


def analyze(rows, profile):
    random = controls()
    designs = {REFERENCE: REF, **random}
    expected = {(p, b, w, a) for p, b in GRID for w in WORKLOADS for a in BASELINES}
    expected.update((*ANCHOR, w, a) for w in WORKLOADS for a in random)
    data = unique(rows, metric_key, expected, "evaluation")
    for r in rows:
        validate(r, designs)
    by_tuple = unique(profile, lambda r: (int(r["partition_size"]), r["tuple"]),
                      {(p, t) for p, _ in GRID for t in ("pair", "four")}, "profile")
    sensitivity, losses, counts, positions = [], [], [], []
    for p, b in GRID:
        bpk = 8 * b / p
        for w in WORKLOADS:
            oracle, bloom, ref = (data[p, b, w, name] for name in BASELINES)
            ceiling = Decimal(ref["exact_joint_pruning_pct"])
            actual = Decimal(ref["pruning_pct"])
            benchmark = Decimal(bloom["pruning_pct"])
            require(ceiling == Decimal(by_tuple[p, "four"][f"{w}_exact_pruning_pct"])
                    and ceiling <= Decimal(oracle["pruning_pct"]), f"Profile mismatch: {p}/{w}")
            setting = dict(workload=w, partition_size=p, budget_bytes=b, nominal_bpk=bpk)
            sensitivity.append(dict(**setting, primary_grid=int(bpk in LEVELS),
                                    fixed_256_bytes=int(b == 256), reference_pct=actual,
                                    bloom_pct=benchmark, delta_bloom_pp=actual - benchmark,
                                    reference_retained=ref["retained"], bloom_retained=bloom["retained"],
                                    query_partition_pairs=ref["query_partition_pairs"]))
            if (p, b) != ANCHOR:
                continue
            upper = Decimal(oracle["pruning_pct"])
            losses.append(dict(**setting, oracle_pct=upper, exact_joint_pct=ceiling,
                               actual_joint_pct=actual, bloom_pct=benchmark,
                               projection_loss_pp=upper - ceiling, hashing_loss_pp=ceiling - actual))
            for label, pos in (("pair", (0, -1)), ("four", REF)):
                r = by_tuple[p, label]
                exact = Decimal(r[f"{w}_exact_pruning_pct"])
                require(0 <= exact <= ceiling and int(r["partitions"]) == int(ref["partitions"]),
                        f"Inconsistent {label} profile")
                counts.append(dict(workload=w, partition_size=p, position_count=len(pos),
                                   positions=positions_text(pos), mean_distinct_tuples=r["ndv_mean"],
                                   exact_joint_pct=exact))
            for name, pos in designs.items():
                r = data[p, b, w, name]
                score = Decimal(r["pruning_pct"])
                exact = Decimal(r["exact_joint_pruning_pct"])
                require(exact <= upper, f"Above oracle: {name}")
                positions.append(dict(**setting, design=name, positions=positions_text(pos),
                                      exact_joint_pct=exact, actual_joint_pct=score,
                                      retained=r["retained"], bloom_pct=benchmark,
                                      delta_bloom_pp=score - benchmark, delta_reference_pp=score - actual))
    return {"01_sensitivity": sensitivity, "02_losses": losses,
            "03a_count": counts, "03b_positions": positions}


def cells(rows):
    return [{k: format(v, "f") if isinstance(v, Decimal) else str(v) for k, v in r.items()}
            for r in rows]


def write_tables(folder, tables):
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with (folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(cells(rows))


def compare(folder, tables):
    for name, rows in tables.items():
        expected = cells(rows)
        require(read(folder / f"{name}.csv") == expected, f"Result mismatch: {name}")
