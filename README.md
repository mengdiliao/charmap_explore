# Joint Character Maps — Thesis Experimental Artifact

This repository accompanies a master's thesis on AI-guided statistic design for equality partition pruning over string identifiers. It investigates when Joint Character Maps (Joint CMs) are competitive with Optimized Bloom filters, what limits their performance, and whether AI can select useful character positions using information about the data and query workload.

This branch (`thesis/final-experiments`) is the curated experimental version. The underlying implementation, archived measurements, prompts and evaluation cache retain their original paths to preserve reproducibility.

## Start here: research roadmap

| Study | Research question | Where to read |
| --- | --- | --- |
| Preliminary 1 | When can Joint CM outperform Optimized Bloom? | [Competitiveness](#1-preliminary-experiments) |
| Preliminary 2 | Why does Joint CM win or lose? | [Performance mechanisms](#1-preliminary-experiments) |
| Preliminary 3 | How do character count and positions affect pruning? | [Character selection](#1-preliminary-experiments) |
| Experiment A | Can AI select effective character positions compared with random search? | [Experiment A](#2-experiment-a--character-position-selection) |
| Experiment B | How does the type of information supplied to AI affect design quality? | [Experiment B](#3-experiment-b--input-information) |
| Experiment C | How does the number of raw observations affect design quality? | [Experiment C](#4-experiment-c--sample-size) |
| Overhead analysis | What does AI-guided design cost, and how expensive are construction and pruning? | [Overheads](#5-overhead-analysis) |

**Looking for results?** The [preliminary report](results/preliminary_experiment.md) contains the three preliminary studies and seven figures. The [ABC report directory](runs/experiment_abc/report/) contains the formal A, B and C results, A3-96 extension and overhead tables. The sections below link directly to the individual figures and data files; there is no need to explore the run directory manually.

**Looking to reproduce the experiments?** Start with [reproduction options](#reproduction) and the [artifact and provenance guide](docs/thesis-artifact.md).

## Experimental setting

The experiments use the Shalla dataset of 2,926,705 unique stored strings and two workloads, Uniform and Zipfian, with 10 million query occurrences each. The task is equality partition pruning. All candidate designs are evaluated on the full workloads, not on the samples supplied to the model.

A Joint CM projects each string onto a selected tuple of character positions and hashes that tuple into a bitmap. Optimized Bloom hashes the full key and provides a budget-matched baseline. An exact full-key Oracle and an exact projected-tuple ceiling distinguish the effects of projection and hashing.

The preliminary studies vary partition size and memory budget. ABC fixes the nominal partition size at 8,000 rows, bitmap payload at 512 bytes per partition (0.512 bits per key), and partition shuffle seed at 55. Serialized metadata overhead is distinct from the bitmap payload.

- [Dataset, workload preparation and input hashes](docs/data-preparation.md)
- [Complete ABC experimental protocol and metrics](docs/experiment-abc.md)
- [Joint CM implementation](src/main/java/charmap/statistics/JointCharacterMap.java) and [Bloom implementation](src/main/java/charmap/statistics/BloomFilter.java)
- [Character encoding](src/main/java/charmap/encoding/CharacterEncoding.java) and [shared hashing](src/main/java/charmap/hashing/HashUtils.java)

## 1. Preliminary experiments

[Read the complete preliminary report](results/preliminary_experiment.md) for experimental setup, analysis, findings and limitations. These three studies establish the motivation for AI-guided position selection; they do not use AI-generated designs as the basis of the final preliminary comparison.

| Study | Figures | Supporting data |
| --- | --- | --- |
| 1 — Competitiveness | [Fig. 1: pruning advantage across partition sizes and budgets](results/figures/random_selected_pruning_advantage.svg) | [Original 322-row sweep](results/position_budget_sensitivity.csv) |
| 2 — Performance mechanisms | [Fig. 2: loss decomposition](results/figures/performance_decomposition.svg), [Fig. 3: memory budget and ceilings](results/figures/memory_budget_performance_limits.svg), [Fig. 4: partition size and losses](results/figures/partition_size_information_loss.svg), [Fig. 5: projected NDV and saturation](results/figures/projected_ndv_bitmap_saturation.svg) | [Derived 40-row mechanism table](results/figures/performance_limits.csv), [original sweep](results/position_budget_sensitivity.csv) |
| 3 — Character selection | [Fig. 6: character count and exact ceiling](results/figures/character_count_ceiling.svg), [Fig. 7: character positions and actual pruning](results/figures/character_position_selection.svg) | [Exact projection profiles](results/joint_profile/partitions.csv), [historical candidate-level scores](runs/experiment3_unified_hashing/proposal_results.csv) |

![Pruning advantage of the selected Joint CMs relative to Optimized Bloom](results/figures/random_selected_pruning_advantage.svg)

The first two studies use frozen, workload-specific random winners selected at the original 8,000-row/512-byte configuration. The third examines two nested reference projections and the eight historical four-position random controls. The results are descriptive on the known workloads; post-hoc selection does not establish held-out generalization.

Figure-generation code: [competitiveness](scripts/plot_random_selected_advantage.mjs), [performance mechanisms](scripts/plot_preliminary_performance_limits.mjs), [character selection](scripts/plot_preliminary_character_selection.mjs). The [historical AI-inclusive sweep report](results/position_budget_sensitivity.md) is retained for provenance, not as an additional thesis experiment.

## 2. Experiment A — Character position selection

[Protocol](docs/experiment-abc.md#experiment-a) · [A3-96 extension protocol](docs/a3-96-migration.md)

| Group | Design strategy | Proposal budget |
| --- | --- | --- |
| A1 | Random selection, fixed character count k = 1–8 | 12 per k; 96 total |
| A2 | AI, Basic input, fixed k = 1–8 | 12 per k; 96 total |
| A3 | AI, Basic input, freely chosen k = 1–8 | 12 total |
| A3-96 | Eight additional Basic/free-k requests | 96 total slots |

| Result | Uniform | Zipfian |
| --- | --- | --- |
| Fixed-count comparison | [Figure](runs/experiment_abc/report/A_fixed_k_uniform.png) | [Figure](runs/experiment_abc/report/A_fixed_k_zipf.png) |
| Free-count comparison | [Figure](runs/experiment_abc/report/A_free_k_uniform.png) | [Figure](runs/experiment_abc/report/A_free_k_zipf.png) |
| Information loss | [Figure](runs/experiment_abc/report/A_information_loss_uniform.png) | [Figure](runs/experiment_abc/report/A_information_loss_zipf.png) |
| A3-96 count distribution | [Figure](runs/experiment_abc/report/A3_96_free_k_uniform.png) | [Figure](runs/experiment_abc/report/A3_96_free_k_zipf.png) |
| A3-96 performance | [Figure](runs/experiment_abc/report/A3_96_performance_uniform.png) | [Figure](runs/experiment_abc/report/A3_96_performance_zipf.png) |

Data: [condition summaries](runs/experiment_abc/report/condition_summary.csv) (groups A1/A2/A3/A3-96), [candidate-level results](runs/experiment_abc/report/candidate_results.csv), [A3-96 per-call results](runs/experiment_abc/report/a3_96_call_summary.csv), [matched-random analysis](runs/experiment_abc/report/matched_random.csv), [frozen random candidates](runs/experiment_abc/random_candidates.json).

A1 and A2 have equal proposal budgets per fixed count. A3 has a smaller total budget; A3-96 provides an extended free-count comparison. Repeated designs across A3-96 calls remain proposal slots rather than new independent evaluations. The matched-random analysis is conditional on the AI-selected counts and does not provide an A3-96 matched control.

## 3. Experiment B — Input information

[Protocol](docs/experiment-abc.md#experiment-b)

| Group | Information given to the model |
| --- | --- |
| B0 | Basic task description only (reuses A3) |
| B1 | Basic + dataset/workload profiles |
| B2 | Basic + raw samples (8,000 records per file) |
| B3 | Basic + profiles + the same raw samples |

| Result | Uniform | Zipfian |
| --- | --- | --- |
| Pruning performance | [Figure](runs/experiment_abc/report/B_performance_uniform.png) | [Figure](runs/experiment_abc/report/B_performance_zipf.png) |
| Information loss | [Figure](runs/experiment_abc/report/B_information_loss_uniform.png) | [Figure](runs/experiment_abc/report/B_information_loss_zipf.png) |
| Interaction of profiles and samples | [Figure](runs/experiment_abc/report/B_interaction_uniform.png) | [Figure](runs/experiment_abc/report/B_interaction_zipf.png) |
| Input tokens | [Figure](runs/experiment_abc/report/B_input_tokens_uniform.png) | [Figure](runs/experiment_abc/report/B_input_tokens_zipf.png) |

Data: [condition summaries](runs/experiment_abc/report/condition_summary.csv) (groups B0–B3), [candidate-level results](runs/experiment_abc/report/candidate_results.csv), [factorial effects](runs/experiment_abc/report/factorial_effects.csv), [profiles](runs/experiment_abc/profiles/), [samples](runs/experiment_abc/samples/).

Profiles describe the complete files; samples are partial observations. Comparisons are descriptive rather than inferential: the enriched conditions each have one generation per target workload.

## 4. Experiment C — Sample size

[Protocol](docs/experiment-abc.md#experiment-c)

| Group | Raw records per file |
| --- | ---: |
| C0 (reuses A3/B0) | 0 |
| C1 | 2,000 |
| C2 (reuses B2) | 8,000 |
| C3 | 16,000 |
| C4 | 32,000 |

The dataset and target query file each contribute the specified number of records. Samples are nested prefixes in original file order, not randomly drawn samples.

Figures: [Uniform performance](runs/experiment_abc/report/C_performance_uniform.png), [Zipfian performance](runs/experiment_abc/report/C_performance_zipf.png), [input tokens](runs/experiment_abc/report/C_input_tokens.png), [generation time](runs/experiment_abc/report/C_generation_time.png).

Data: [condition summaries](runs/experiment_abc/report/condition_summary.csv) (groups C0–C4), [candidate-level results](runs/experiment_abc/report/candidate_results.csv), [token counts](runs/experiment_abc/report/sample_token_counts.csv), [sample manifest](runs/experiment_abc/sample_manifest.json), [sample representativeness](runs/experiment_abc/sample_representativeness.json).

## 5. Overhead analysis

[Measurement protocol](docs/rq3-overheads.md). Distinguish original ABC overhead measurements from the separate A3-96 extension, and distinguish single-pass evaluator timings from repeated JMH measurements.

| Measurement | Where to find it |
| --- | --- |
| AI interaction: token counting, input/output tokens, generation latency | [AI overhead table](runs/experiment_abc/report/ai_overheads.csv), [original generation records](runs/experiment_abc/conditions/) |
| Dataset and workload profiling | [Preparation benchmark](runs/experiment_abc/report/preparation_benchmark.csv), [raw measurements](runs/experiment_abc/preparation_benchmark/) |
| Construction and pruning, single-pass evaluator | [Candidate results](runs/experiment_abc/report/candidate_results.csv), [Bloom/Oracle baselines](runs/experiment_abc/report/baseline_results.csv) |
| Construction and pruning, JMH | [Runtime comparison](runs/experiment_abc/runtime/jmh_1796154283658988000/runtime_comparison.csv), [summary](runs/experiment_abc/runtime/jmh_1796154283658988000/runtime_summary.csv), [iterations](runs/experiment_abc/runtime/jmh_1796154283658988000/runtime_iterations.csv), [full runtime archive](runs/experiment_abc/runtime/) |
| Additional design-cost estimates and failed attempts | [Condition costs](runs/experiment_abc/report/design_overheads_conditions.csv), [workload costs](runs/experiment_abc/report/design_overheads_workloads.csv), [failed attempts](runs/experiment_abc/report/failed_attempts.csv) |

JMH runs on selected representative designs and traverses full query occurrences; the main evaluator compresses repeated query keys. Neither measures full database execution time. New timing measurements need not equal historical timings. Blank unmeasured values are not zero.

## Reading the shared ABC tables

A, B and C share a single experiment pipeline and archive. Their CSVs are intentionally not duplicated.

| File | How to use it |
| --- | --- |
| [condition_summary.csv](runs/experiment_abc/report/condition_summary.csv) | Filter by `group`, `workload` and, where relevant, `fixed_k` or `sample_records_per_file`. Contains counts, mean/median and best observed pruning. |
| [candidate_results.csv](runs/experiment_abc/report/candidate_results.csv) | Filter by group and workload; use `source_condition`, `proposal_id`, `algorithm` and `evaluation_batch` to trace candidates, positions, rationales and measurement provenance. Includes loss, size, timing and correctness fields. |
| [baseline_results.csv](runs/experiment_abc/report/baseline_results.csv) | Budget-matched Bloom and exact Oracle results; use the corresponding workload. |
| [condition_status.csv](runs/experiment_abc/report/condition_status.csv) | Check received, valid and evaluated proposals before interpreting summaries. |
| [report_metadata.json](runs/experiment_abc/report/report_metadata.json) | Archive accounting and caveats. |
| [conditions/](runs/experiment_abc/conditions/) | Frozen prompts, responses, model usage and validation records for individual AI calls. |
| [evaluation/](runs/experiment_abc/evaluation/) | Underlying cached evaluation records and batch artifacts. |

**Alias convention:** A3 supplies B0 and C0; B2 supplies C2. These rows intentionally appear in multiple comparisons, but are not independent AI requests, observations or costs. A3-96 is separate and does not replace A3. Do not treat 12 proposals from a single response as 12 independent generations.

## Repository layout and implementation

The filesystem follows the original execution layout; this README is the research-oriented index.

| Path | Purpose |
| --- | --- |
| [results/](results/) | Final preliminary report, archived preliminary tables, exact projection profiles and seven SVGs. |
| [runs/experiment_abc/report/](runs/experiment_abc/report/) | All ABC/A3-96 report tables and figures. |
| [runs/experiment_abc/](runs/experiment_abc/) | Frozen ABC configuration, inputs to the model, responses, evaluation cache and overhead measurements. |
| [runs/experiment3_unified_hashing/](runs/experiment3_unified_hashing/) | Historical candidate scores and configuration required by preliminary evidence. Not an additional thesis study. |
| [scripts/](scripts/) | Data preparation, experiment orchestration, evaluation, reports and plotting. |
| [src/main/java/charmap/](src/main/java/charmap/) | Algorithm implementations, encoding, hashing, diagnostics, evaluation and serialization. |
| [src/jmh/java/charmap/runtime/](src/jmh/java/charmap/runtime/) | Runtime microbenchmark implementation. |
| [src/test/](src/test/) | Java correctness and regression tests. |
| [docs/](docs/) | Detailed protocols, provenance and reproduction instructions. |

Key execution entry points: [ABC CLI](scripts/experiment_abc.py), [design and profiling](scripts/abc_design.py), [API interaction](scripts/abc_api.py), [evaluation](scripts/abc_evaluation.py), [report generation](scripts/abc_reporting.py), [Java evaluator](src/main/java/charmap/experiments/ABCEvaluator.java), [runtime orchestration](scripts/abc_runtime.py). Older helper modules remain because ABC imports their functionality or because the Java cache fingerprint depends on the preserved source tree. See the [script index](scripts/README.md).

## Reproduction

Choose the level of reproduction needed. All commands should use a separate working copy or fresh output directory to avoid changing archived evidence.

| Goal | Requirements | Instructions |
| --- | --- | --- |
| Inspect published results | GitHub browser only | Follow the figures and CSV links above. |
| Redraw figures from archived measurements | Node.js 18+ for preliminary; Python and plotting dependencies for ABC | [Offline figure reproduction](docs/thesis-artifact.md) |
| Re-evaluate frozen ABC designs | Exact Shalla input files, JDK 21, Python | [Data preparation](docs/data-preparation.md), [ABC protocol](docs/experiment-abc.md), [artifact guide](docs/thesis-artifact.md) |
| Re-run historical preliminary measurements | Original pinned preliminary checkout and inputs | [Artifact guide and pinned source](docs/thesis-artifact.md#frozen-sources) |
| Re-run overhead measurements | Same inputs and a documented execution environment | [Overhead protocol](docs/rq3-overheads.md) |

Offline plotting and re-evaluation of saved designs do not require new model generations. Generating new model responses is a new, potentially billable experiment, not an exact replay of the archived responses.

The integrated branch has undergone file-level integrity checks; complete execution-level validation of the integrated branch is not asserted here. See the [artifact guide](docs/thesis-artifact.md) for test commands and compatibility constraints.

## Provenance and limitations

The official preliminary source is [`experiment/position-budget-sensitivity` at 6a2d349](https://github.com/mengdiliao/charmap_explore/tree/6a2d349e426a59a9c90cf7c4b74d632a55c7a1c9). ABC, A3-96 and overhead archives come from [`experiment/a3-96-descriptive-plots` at 98d329a](https://github.com/mengdiliao/charmap_explore/tree/98d329a1a1fe57c45134c28c26bdd132006da7ec). The older `experiment/preliminary-and-ai` preliminary report is superseded and is not used as thesis evidence.

The studies are limited to the specified dataset, known workloads, equality queries and measured configurations. They do not establish universal superiority, global optimality, or performance on unseen workloads. Consult the individual protocols and preliminary report for experiment-specific limitations.
