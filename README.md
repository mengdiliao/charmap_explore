# AI-designed partition statistics — Experiments A, B and C

Master's thesis experiments on equality-based partition pruning for string identifiers.

**Core RQ:** Can AI use data and workload characteristics to select or generate effective partition statistics for string identifiers and improve query pruning performance?

- **RQ1:** What data and workload information should be provided to AI to support statistic selection or generation?
- **RQ2:** Can AI use this information to select or generate partition statistics that improve query pruning performance compared with generic statistics?
- **RQ3:** What are the overheads of using AI to select or generate partition statistics (e.g., AI token usage, profiling cost, metadata size, and processing time)?

## Main experiments

All experiments use the same pinned Shalla dataset, full Uniform and Zipfian query workloads, 8,000-key partitions and a 512-byte bitmap payload per partition (nominal 0.512 bits/key).

| Experiment | Independent variables | Main comparison |
| --- | --- | --- |
| [A — Representation Search Space](docs/experiment-abc.md#experiment-a) | Fixed/free character count; random/AI selection | 12 candidates per fixed k (1–8); 12 free-k AI candidates |
| [B — Information Source](docs/experiment-abc.md#experiment-b) | Statistical characteristics and raw samples | 2×2 factorial, 12 candidates per condition |
| [C — Information Quantity](docs/experiment-abc.md#experiment-c) | Number of raw records per file | 0 / 2K / 8K / 16K / 32K |

Oracle, optimized Bloom and random combinations serve as controls. The historical fixed Reference Joint CM is not a main-experiment baseline. There are 21 planned generation requests, 348 proposals, and 552 candidate-workload evaluations before deduplication (excluding baselines). A3 is reused as B0/C0; B2 is reused as C2.

## Run

Install Python 3.10+ and JDK 21. Obtain the exact input files using [data preparation](docs/data-preparation.md). Use a new local run directory:

```bash
./gradlew test
python3 -m unittest discover -s scripts -p 'test_abc.py' -v
python3 scripts/experiment_abc.py prepare --out runs/experiment_abc
python3 scripts/experiment_abc.py list --out runs/experiment_abc
# Measure preparation costs independently, without changing prompts or calling AI:
python3 scripts/experiment_abc.py measure-preparation --out runs/experiment_abc
# After setting ANTHROPIC_API_KEY locally:
python3 scripts/experiment_abc.py count-tokens --out runs/experiment_abc --condition all
# One explicitly requested paid generation:
python3 scripts/experiment_abc.py generate --out runs/experiment_abc --condition A3
# Evaluate the requested condition and both traditional baselines:
python3 scripts/experiment_abc.py evaluate --out runs/experiment_abc --condition A3
python3 scripts/experiment_abc.py report --out runs/experiment_abc
```

See the [complete experimental protocol and command sequence](docs/experiment-abc.md) before generating any solutions. The output ceiling is 128,000 tokens (including adaptive thinking), with high effort. For a previously prepared run with no generation attempts, use upgrade-output-budget to update the frozen config without resampling. Token preflight must pass; if any prompt exceeds the cap, prepare a new run with revised sample sizes before generation. No API key, sample or new results should be committed to Git. The new implementation has no experimental results yet.

## RQ3 overhead benchmarks

See [RQ3 measurement protocol](docs/rq3-overheads.md). Run `measure-preparation` once on your prepared run (including runs prepared before this change). After completing ABC candidate generation and evaluation, run:

```bash
python3 scripts/experiment_abc.py runtime --out runs/experiment_abc
python3 scripts/experiment_abc.py report --out runs/experiment_abc
```

The runtime command uses JMH 1.37 with 2 JVM forks, 3 warm-up passes and 5 measured full passes per selected statistic/operation. It checks full-occurrence pruning counts against the main evaluator, and does not request new AI designs. The report contains per-condition and per-workload standalone design-cost estimates. Raw timing samples and runtime comparison CSVs are in `runs/experiment_abc/runtime/jmh_*/`.

## Code

| Component | Responsibility |
| --- | --- |
| [scripts/experiment_abc.py](scripts/experiment_abc.py) | Unified CLI |
| [scripts/abc_design.py](scripts/abc_design.py) | Condition matrix, profiles, prefix samples, prompts, validation |
| [scripts/abc_api.py](scripts/abc_api.py) | Token counting, streaming generation, raw response provenance |
| [scripts/abc_evaluation.py](scripts/abc_evaluation.py) | Frozen candidates, input verification and result cache |
| [scripts/abc_reporting.py](scripts/abc_reporting.py) | CSVs, factorial effects, matched random comparison and PNG figures |
| [scripts/abc_overheads.py](scripts/abc_overheads.py) | Offline preparation timing and attributable design cost |
| [scripts/abc_runtime.py](scripts/abc_runtime.py) | Freeze representative winners, invoke JMH, export raw and normalized timing results |
| [JMH benchmark](src/jmh/java/charmap/runtime/) | Separate runtime benchmark over complete occurrence-order queries |
| [ABCBenchmark.java](src/main/java/charmap/evaluation/ABCBenchmark.java) | Full-workload frequency-weighted evaluation and isolated overhead metrics |
| [tests](scripts/test_abc.py) | Offline test fixtures; Java tests are under src/test/java |

## Historical preliminary studies

The earlier Experiment 3, Experiment 4 and partition-size/budget sensitivity results are preserved as preliminary evidence and reproducibility artifacts, not combined with the ABC comparisons. See [historical methodology](docs/experiment3-level1.md), [statistical profiling](docs/experiment4-simple-profiling.md), and [historical results](results/README.md). Their older prompts and reference baselines remain in those historical files only.


Standalone free-count search: see [A3-96 migration and offline replot commands](docs/a3-96-migration.md). Existing A3 remains the B0/C0 baseline.
