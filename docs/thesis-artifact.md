# Source provenance and reproduction

## Frozen sources

- Final preliminary report and its archived data/plots: [experiment/position-budget-sensitivity at 6a2d349e426a59a9c90cf7c4b74d632a55c7a1c9](https://github.com/mengdiliao/charmap_explore/tree/6a2d349e426a59a9c90cf7c4b74d632a55c7a1c9).
- ABC, A3-96, frozen model responses, runtime and preparation measurements: [experiment/a3-96-descriptive-plots at 98d329a1a1fe57c45134c28c26bdd132006da7ec](https://github.com/mengdiliao/charmap_explore/tree/98d329a1a1fe57c45134c28c26bdd132006da7ec).
- The old preliminary-and-ai branch is excluded. Historical studies outside the two approved sources are not independent thesis evidence.

## Preliminary figures (offline)

From the repository root, Node.js 18+; no model requests and no dataset download needed. The scripts use the archived 322-row sweep, exact projection profiles and candidate-level scores. To avoid rewriting published outputs, use a separate checkout/copy.

```sh
node scripts/plot_random_selected_advantage.mjs
node scripts/plot_preliminary_performance_limits.mjs
node scripts/plot_preliminary_character_selection.mjs
```

See [the final report](../results/preliminary_experiment.md). Its seven SVGs and derived 40-row mechanism table come from the pinned preliminary source. The raw sweep and profiles remain unmodified. The historical AI-inclusive report is retained because the final report links to it; only the final three-layer report is the thesis evidence. For an exact historical benchmark replay use the pinned preliminary checkout, not the ABC Java version in this branch.

## ABC and A3-96 (offline report and evaluation)

See [ABC protocol](experiment-abc.md), [extension protocol](a3-96-migration.md) and [overheads](rq3-overheads.md). To redraw existing report CSVs (no API calls), work in a separate output directory:

```sh
python3 -m pip install -r requirements-abc.txt
mkdir -p /tmp/thesis-abc-replot
cp -R runs/experiment_abc/report /tmp/thesis-abc-replot/
python3 scripts/experiment_abc.py replot --out /tmp/thesis-abc-replot
```

To reconstruct a report from frozen candidates and the existing evaluation cache, copy the complete run into a new output directory, then run `python3 scripts/experiment_abc.py report --out <copy> --plots`. Re-evaluation requires the full [pinned Shalla inputs](data-preparation.md) and JDK 21. See the protocol for commands; never issue new model generations to reproduce the saved results. Timing on new hardware is not expected to match the archived timings.

## Compatibility and scope

The ABC cache fingerprint includes every Java source under src/main/java and build.gradle. These files are retained byte-for-byte from the ABC source, including legacy entry points that are not independent thesis experiments. The experiment3.py and experiment4.py modules are retained because ABC imports their utilities. The original source branches are authoritative for historical replay; the preliminary Python sensitivity runner and its selected TSV remain for provenance and static validation, not a claim that the ABC Java build reproduces historical measurements.

Unrelated old run directories, stand-alone comparison/sensitivity plots and scripts, incomplete Experiment 5, and obsolete workflows are omitted from this curated tree. The ABC run archive is preserved except .DS_Store. Full provenance remains accessible through the original commits. No saved research data have been recomputed or modified.

## Checks to run

```sh
python3 -m unittest discover -s scripts -p 'test_abc*.py' -v
./gradlew --console=plain test
```

The existing ABC workflow is preserved; its original push trigger is experiment/abc, so run checks explicitly on this branch. Tree and blob identity checks verify file preservation, not successful execution of the full experimental workflow.
