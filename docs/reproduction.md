# Reproduction guide

The published study comprises [three preliminary comparisons](../results/preliminary/) and [A, B, C including A3-96](experiment-abc.md). All commands on this page reuse saved proposals or deterministic random controls. They never call a model or read an API key for generation. A fresh model response would constitute a different experiment.

## Choose a path

From the repository root, use Python 3.12 and preserve the original file bytes when cloning. On systems with automatic newline conversion, clone with `git -c core.autocrlf=false clone --branch experiment/preliminary-and-ai https://github.com/mengdiliao/charmap_explore.git`. Source, prompt and input hashes are sensitive to line endings.

| Goal | Command | Requirements |
| --- | --- | --- |
| Verify the published scores without plots | `python3 -m experiments check` | Python standard library |
| Rebuild both reports from saved data | `python -m experiments report --out runs/reports` | Plotting environment |
| Rebuild only the preliminary report | `python -m experiments report preliminary --out runs/preview` | Plotting environment |
| Rerun the preliminary measurements | `python -m experiments run preliminary --out runs/new-preliminary` | Plotting environment, JDK 21, Shalla |
| Re-evaluate the saved A/B/C and A3-96 candidates | `python -m experiments run abc --out runs/new-abc` | Same, plus the Gradle wrapper |
| Rerun both studies | `python -m experiments run all --out runs/full` | Same as ABC |

Pick one row. Use an unused output path for each run. Each choice keeps the published files intact. Existing commands for detailed experiments remain available in the [script index](../scripts/README.md).

### Plotting environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-plotting.txt
```

For a raw replay, first [obtain the three full input files](data-preparation.md). Install a JDK with both `java` and `javac` on PATH. The first ABC build can download Gradle and build dependencies. For relocated data, pass the directory containing the three text files with `--data`.

```bash
python -m experiments run all --data /path/to/shalla --heap 4g --out runs/relocated
```

The runner supplies the current data directory even if the historical config names a different computer. The default heap is 4 GiB per Java process. Increase it if needed. The two studies run sequentially. A full ABC evaluation can take many minutes. Progress appears in `abc/evaluation/*/batch_*/benchmark/results.csv`. The output directory is ignored by Git when created under `runs/`.

### What gets verified

- Preliminary evaluation checks all 23 partition/budget settings × 2 workloads × 3 baselines plus 8 positions × 2 workloads. It checks full query counts, true positives, retained counts, hash-independent ceilings and zero false negatives. The two nested tuple profiles are verified at the reference point. [Protocol and input sources](../experiments/preliminary/README.md).
- ABC starts from 96 seeded A1 proposals and 29 saved responses of 12 proposals each. Eight responses belong to the separate A3-96 extension. The report keeps all 96 extension slots, including 18 repeated slots across calls (78 unique designs). A3-12 supplies B0 and C0. B2 supplies C2. No replacement sampling is used for a matched A3-96 control because A1 has only 12 designs per count.
- Offline reporting uses the saved cache. Raw evaluation starts with no cache, revalidates the frozen proposals and compares candidate and baseline metrics, condition summaries, statuses, per-call summaries, matched controls and factorial effects. Times and batch IDs can differ. The published 816 candidate rows include aliases. There are 639 distinct cached design/workload rows including baselines.
- The historical comparison and sensitivity checks rebuild 76 and 276 rows from the archived sources. A nonzero exit indicates missing data, changed results or a setup error. Inspect the first error before rerunning. Preserve failed run directories for diagnosis.

### Outputs

```text
<out>/
  preliminary/
    raw/                    # run only, per-setting CSVs, designs, profiles and bitmaps
    report/                 # 4 CSVs, 3 PNGs and 3 vector PDFs
  abc/
    conditions/             # saved prompts, responses and validation records
    evaluation/             # copied cache for report, fresh batches for run
    report/                 # 14 CSVs, report metadata and 22 PNGs
```

The two study folders appear only when requested. A cache-only copy contains no historical benchmark binaries. Its batch IDs refer to the [published evaluation](../runs/experiment_abc/evaluation/). To redraw ABC images from the CSVs alone, use the following independent path.

```bash
mkdir runs/abc-figures && cp -R runs/experiment_abc/report runs/abc-figures/
python scripts/experiment_abc.py replot --out runs/abc-figures
```

## Timing and new generations

The published [JMH results](../runs/experiment_abc/runtime/) cover representative designs from the original ABC protocol. A3-96 is a separate proposal study. Runtime is hardware-dependent. To remeasure on your own machine after the `run abc --out runs/new-abc` option above, run these steps separately on an idle machine. Use your actual input directory.

```bash
python scripts/experiment_abc.py measure-preparation --out runs/new-abc/abc --data data/shalla
python scripts/experiment_abc.py runtime --out runs/new-abc/abc --data data/shalla
python scripts/experiment_abc.py report --out runs/new-abc/abc --plots
```

See the [overhead protocol](rq3-overheads.md) for what each timing includes. The model usage and generation latency remain the original observations. New generation is optional and billable. Use a fresh directory and the separate [ABC generation protocol](experiment-abc.md#commands) and [A3-96 instructions](a3-96-migration.md) only for new samples.

## Historical studies

The original exploratory artifacts stay in their published paths. Their numbering predates the three preliminary questions.

| Archive | How to reproduce or inspect |
| --- | --- |
| [Pilot and original Experiment 2](../results/referenced_JCM/) | The current Java tasks below rerun the statistic families with unified hashing. The original C++ pilot and partition sweep used legacy hashing. For historical source see [the pre-migration snapshot](https://github.com/mengdiliao/charmap_explore/tree/0111fffcb99401d87e261aadc4d483890f31a05c/experiments). |
| [Joint profiling](../results/joint_profile/) | `./gradlew jointProfile -PoutputDir=runs/profile` or the preliminary replay. Compare exact projections across implementations. Hash-dependent fields can change. |
| [Experiment 3](../runs/experiment3_unified_hashing/) | [Re-evaluate the frozen choices](experiment3-level1.md#7-reproduce) with the unified evaluator. [Earlier run](../runs/experiment3_level1/) and [hash comparison](../runs/experiment3_unified_hashing/hash_comparison.csv) are retained. |
| [Experiment 4](experiment4-simple-profiling.md) | Re-evaluate the saved profiled responses for each workload with the commands below. |
| Winner sensitivity | [Position/budget sweep](../experiments/position_budget_sensitivity/) and [matching-workload sweep](../experiments/joint_cm_sensitivity/). These use selected winners and answer a different question from the preliminary grid. |
| Experiment 5 draft | [Uniform](../runs/experiment5_uniform/) and [Zipf](../runs/experiment5_zipf/) contain only configs and first prompts. See the [original stage-one protocol](https://github.com/mengdiliao/charmap_explore/blob/1e4d453a1d6ef349e15c1ccb5e8ff99363662ec7/docs/experiment5-ai-characteristic-extraction.md). No evaluated result is claimed or required. |

The following commands are optional historical replays. Use a fresh destination and run from the root with prepared inputs in `data/shalla`.

```bash
for b in 32 64 128 256; do
  ./gradlew shallaPilot -Pbudget="$b" -PoutputDir="runs/history/pilot_$b" || exit 1
done
python - <<'PY'
import subprocess
from experiments.preliminary.protocol import GRID
for p, b in GRID:
    subprocess.run(["./gradlew", "partitionSensitivity", f"-PpartitionSize={p}",
                    f"-Pbudget={b}", f"-PoutputDir=runs/history/p{p}_b{b}"], check=True)
PY
for w in uniform zipf; do
  python scripts/experiment4.py evaluate --out "runs/experiment4_$w" \
    --dataset-file data/shalla/dataset.txt --query-file "data/shalla/queries_$w.txt" \
    --eval-out "runs/history/e4_$w" || exit 1
done
```

## Tests

```bash
python -m unittest discover -s experiments/tests -v
python -m unittest discover -s scripts -v
./gradlew --console=plain test
python -m experiments check
```

[CI](../.github/workflows/reproduce.yml) verifies the archive, tests and report coverage without AI credentials. A manual workflow run can also regenerate the Linux inputs and evaluate a selected study. The ordinary checks need no external dataset artifact.
