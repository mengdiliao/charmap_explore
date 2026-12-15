# Joint Character Maps for partition pruning

Can a small bitmap over selected characters skip more partitions than a Bloom filter on the full key? This repository contains the design, measurements and reproduction code for a master's thesis on equality queries over string identifiers.

**Start with the [preliminary results](results/preliminary/README.md)** for the reference design, its limitations and the motivation for position selection. Continue to the [AI experiments](docs/experiment-abc.md) to see how character count, statistical profiles and raw examples affect that choice.

## Read the experiments in order

| Study | Question | Protocol and results |
| --- | --- | --- |
| 1 · Partition size and memory | When does the first-two, last-two map compete with optimized Bloom? | [23 configurations](results/preliminary/README.md#1-partition-size-and-memory) |
| 2 · Performance limits | How much pruning is lost through projection and bitmap hashing? | [Loss decomposition](results/preliminary/README.md#2-performance-limits) |
| 3 · Character selection | What changes when we add two positions or move four positions? | [Nested projections and eight random controls](results/preliminary/README.md#3-character-selection) |
| A · Representation search | How do fixed and free character counts compare? | [Protocol](docs/experiment-abc.md#experiment-a) · [A3-96 calls](runs/experiment_abc/report/a3_96_call_summary.csv) |
| B · Information source | What do profiles and raw examples contribute, separately and together? | [Protocol](docs/experiment-abc.md#experiment-b) · [Factorial effects](runs/experiment_abc/report/factorial_effects.csv) |
| C · Information quantity | How does the number of examples affect pruning and cost? | [Protocol](docs/experiment-abc.md#experiment-c) · [Condition summaries](runs/experiment_abc/report/condition_summary.csv) |
| RQ3 · Overheads | What are the preparation, generation, storage and runtime costs? | [Protocol](docs/rq3-overheads.md) · [Design costs](runs/experiment_abc/report/design_overheads_conditions.csv) · [JMH measurements](runs/experiment_abc/runtime/) |

[All ABC tables and figures](runs/experiment_abc/report/) · [Earlier studies and original files](docs/reproduction.md#historical-studies) · [Code map](experiments/README.md)

## Reproduce the results

Run from the repository root. **None of the commands below send model requests or require an API key.** The checked-in data include the frozen responses, evaluation cache and report inputs. The full Shalla text files are needed only to rerun measurements.

### Verify published tables

With Python 3.12, no third-party packages are needed for this check.

```bash
python3 -m experiments check
```

### Rebuild both reports from saved results

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-plotting.txt
python -m experiments report --out runs/reports
```

Open `runs/reports/preliminary/report/` for the four tables, three PNGs and three vector PDFs, or `runs/reports/abc/report/` for ABC including A3-96. Use a new output directory each time.

### Re-evaluate from Shalla

Follow the [input guide](docs/data-preparation.md) and install JDK 21. With the environment above active, run either study independently, or replace the study name with `all` for both.

```bash
python -m experiments run preliminary --out runs/replay-preliminary
python -m experiments run abc --out runs/replay-abc
```

The runner checks the three input hashes, rebuilds scores in a new directory and compares them with the published results. ABC reuses the saved responses and starts with an empty evaluation cache. No generation or JMH timing runs are triggered. See the [reproduction guide](docs/reproduction.md) for relocated data, timing, tests, historical experiments and optional new generations.

## Research questions

- **RQ1** Which data and workload information helps AI select partition statistics?
- **RQ2** Can those statistics improve pruning compared with generic alternatives?
- **RQ3** What costs does AI-assisted design introduce?

The main study fixes 8,000 rows and 512 bitmap bytes per partition (0.512 nominal bits/key). Results describe Shalla and two known 10-million-query workloads. The study has no held-out workload. The preliminary random controls and the ABC search pools have separate provenance.
