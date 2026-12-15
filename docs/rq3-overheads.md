# RQ3 — overhead measurement protocol

**RQ3:** What are the overheads of using AI to select or generate partition statistics (e.g., AI token usage, profiling cost, metadata size, and processing time)?

The ABC generation design, prompts, sample sizes, pruning algorithm, partition layout, candidate budget and planned 21 AI calls remain unchanged. No new AI calls are required for these benchmarks. Keep the setup fixed and record the machine/OS/CPU/RAM/JDK; do not combine timing measurements from materially different environments.

For the commands below, first create a working copy using the [ABC replay](reproduction.md#timing-and-new-generations). The published runtime targets exclude A3-96.

## 1. Preparation benchmark

After the existing prepare step (or directly on an already prepared run):

~~~bash
python3 scripts/experiment_abc.py measure-preparation --out runs/new-abc/abc --data data/shalla
~~~

This command verifies source hashes, independently recomputes the original profiles, samples, prompts and random proposals and checks them against the frozen artifacts. It does not modify the configuration, prompts, samples, generation artifacts, or token-count caches. It writes a new timestamped measurement directory and a latest pointer.

Measured components:

| Operation | Scope |
| --- | --- |
| Dataset profiling | Full dataset membership set, category/length/prefix/suffix counts, dataset length-bucket finalization |
| Workload profiling | Full query occurrence counting, per-category positive rates, hot keys, length distribution and compact profile preparation |
| Dataset sampling | Read exactly the first n records, separately at each configured n |
| Workload sampling | Read exactly the first n query occurrences in each workload |
| Prompt render | Assemble the frozen context and serialize it to a string, excluding output file write |
| Random generation | Generate the 12 candidates for each fixed k |
| Sample diagnostics | Compute the sample profile for representativeness checking; excluded from attributable AI preparation cost |

Profiles are recomputed using the existing Experiment 4 definitions and common length bucket boundaries. Input hashing, comparison with frozen artifacts, diagnostic calculations and output persistence are verification or experiment infrastructure rather than attributable design work. The sampling benchmark reads each prefix independently instead of assigning the largest-prefix read time to every condition. File-system cache may be warm; all timings are single wall-clock replay measurements, not cold-cache guarantees or JMH samples. Repeat the command if necessary and retain the measurement directory used for reporting.

Files: preparation_benchmark/run_<id>/measurements.json; preparation_benchmark/latest.json. The report produces preparation_benchmark.csv. Original preparation_overheads.csv is retained as a historical log of the initial shared prepare pass.

## 2. AI overhead

ai_overheads.csv records estimated/actual input, total output, thinking and non-thinking output tokens when provided by the API, generation latency, token-counting latency, candidate validation time, configured ceiling, stop reason and optional monetary cost. Thinking is part of total output. Provider fields that are unavailable remain blank, not zero. Monetary cost uses explicitly supplied applicable prices and actual usage, not the output ceiling. Archived failed transport attempts are separate; their monetary usage may be unknown.

## 3. Design-cost summary

After evaluating candidates, run report. Two new tables:

- design_overheads_conditions.csv: one row per actual condition (8 random fixed-k conditions plus 21 AI conditions). Shared A3/B0/C0 and B2/C2 are counted once. A2/A3 use one generation for both workloads.
- design_overheads_workloads.csv: per-target-workload standalone estimates, including B0/C0 and C2 aliases for comparisons. For shared generation, the entire one-time AI cost is shown in each workload view; do not sum these rows.

Per condition, non-required operations are zero and unmeasured required operations are blank. Preparation time is the sum of relevant dataset/workload profiling, sampling, prompt rendering and random generation (where applicable). Design-before-selection time adds token preflight, generation and response validation. Candidate selection time adds one measured construction per unique candidate, a frequency-compressed pruning pass for each candidate and target workload, and the winner ranking cost. It excludes exact diagnostics, separate stored-key correctness pass, serialization, data load and partition setup. The current compressed-query timer includes in-loop correctness accounting, so this is a benchmark-based estimate of the selection procedure, not pure deployed pruning latency. If candidate evaluation is incomplete or a required timing is unavailable, the total is blank. If fewer than 12 valid candidates exist, the valid/evaluated counts make the smaller search explicit. Best means best observed valid evaluated design by exact retained-pair count, tie-broken by canonical design ID.

estimated_total_design_seconds is the sum of design-before-selection and candidate-selection time. It is an attributable, standalone estimate under the measured procedure, not the actual elapsed time of the shared/cached entire experiment. It does not include archived failed attempts; these are reported separately. Cache hits reuse the original measured costs, not zero. Use design_overheads_workloads.csv to relate the estimated cost to best pruning rate and selected metadata size; use condition rows for actual generation accounting, and ai_overheads.csv for token/cost totals. Candidate selection costs use the main single-pass evaluator, not the repeated JMH benchmark; label them accordingly.

## 4. Runtime microbenchmark

Run after generating and evaluating the main candidates:

~~~bash
python3 scripts/experiment_abc.py runtime --out runs/new-abc/abc --data data/shalla
~~~

No Anthropic credentials are needed. The command automatically selects the observed best valid candidate per workload from A1 (all 96 random fixed-k proposals), B0 (A3), B1, B2, B3 and C4, plus optimized Bloom. Selection is based only on pruning performance, never on runtime. This is a representative-winner comparison; A1 has a larger search budget than the 12-candidate AI conditions, and these selected designs are not unbiased samples of each method. Oracle is not a deployed fixed-budget statistic and is excluded from runtime comparison. Reference Joint CM is not a baseline.

The Java JMH source set is separate from the main evaluator. Both use the same StatisticOperations primitives for construction, query hashing/offsets and bitmap intersection; only their workload traversal, measurement and diagnostics differ. Identical position combinations share one construction measurement; identical design/workload pairs share one pruning measurement. Per-group associations are preserved in targets.json and runtime_comparison.csv.

| Parameter | Default |
| --- | --- |
| JMH | 1.37 |
| Mode | SingleShotTime, seconds per complete pass |
| JVM forks | 2 independent JVMs |
| Warmup | 3 complete passes per fork |
| Measurements | 5 complete passes per fork (10 measured values) |
| Threads | 1 |
| JVM | JDK 21, fixed -Xms/-Xmx specified by --heap (8g default) |
| Construction pass | Build a new statistic over every stored key using seed-55 partition order |
| Pruning pass | In-memory traversal of every original query occurrence, in file order; no deduplication |
| Correctness | Each pruning-state setup checks retained-pair count against the validated ABC evaluator |
| Data | Same pinned dataset and full Uniform/Zipf workloads |

Construction includes new bitmap allocation and inserts, but not loading or shuffling. Pruning includes hashing, bitmap lookup/intersection, and counting retained partitions; it excludes file I/O, data loading, construction, exact diagnostics and full database scan execution. JMH trial setup loads and prepares the data, outside measured iterations. The full occurrence list is materialized in memory; run on a machine with sufficient RAM and avoid concurrent benchmarks. For example, --heap 6g fixes each fork to that heap. Keep heap, JDK and hardware identical across results. Raw JMH JSON records JVM details, parameters and per-fork iteration values; request.json records the host platform and launch settings.

The default protocol is pragmatic, not a guarantee of statistical convergence. Inspect variation across raw measurements; if unstable, rerun with more warm-up or measurement iterations and explicitly report the final protocol. --allow-partial enables a deliberately partial run on currently available fully evaluated groups (including offline smoke fixtures). Partial runs must not be interpreted as a complete comparison. The normal runtime command refuses missing required groups.

Outputs under runtime/jmh_<id>/:

| File | Meaning |
| --- | --- |
| targets.json | Frozen selected group/workload/design provenance |
| request.json, designs.tsv | Exact benchmark plan and environment settings |
| raw/*.json | Original JMH results, including raw data |
| runtime_iterations.csv | Every measured fork/iteration |
| runtime_summary.csv | One row per unique construction or pruning benchmark |
| runtime_comparison.csv | Per group/workload: observed pruning, mean/median/SD of construction and pruning, keys/s, ns/query, queries/s and ratios to optimized Bloom |
| complete.json | Written only after the full requested benchmark successfully completes |

Throughput is records per full-pass mean duration; ns/query is the mean pruning pass duration divided by the actual query occurrence count (10 million on each official workload). These are average operation-level costs, not latency percentiles and not end-to-end SQL performance. The ratio is measured method mean time divided by measured Bloom mean time on the same operation/workload (less than 1 is faster). The main frequency-compressed evaluator remains the source of pruning effectiveness and candidate-selection cost.

## 5. Storage

The main evaluator already measures the bitmap payload, actual serialized metadata bytes, shared header/schema bytes and actual BPK. No additional size sweep is needed. The fixed 512-byte per-partition payload is not the same as total serialized size or JVM heap use. The RQ3 results should distinguish one-time design costs, recurring construction costs, storage footprint and query-time processing. No claim is made about overall database query latency, peak heap or energy consumption.

## 6. Reproducibility

Use the same run directory for preparation measurement, ABC evaluation, runtime and reporting. Changes to build.gradle or the Java evaluation source invalidate the evaluation cache fingerprint. The current reproduction entry point leaves those inputs unchanged.

Offline test commands:

~~~bash
python3 -m unittest discover -s scripts -p 'test_abc.py' -v
./gradlew test
~~~

GitHub Actions also executes a synthetic preparation/selection/cache smoke test and a small JMH run with one fork, one warm-up and one measurement. Those fixture timings are not thesis results.
