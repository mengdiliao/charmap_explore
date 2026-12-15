# Experiment ABC — protocol and reproducibility

## Fixed setup

Pinned Shalla files: dataset.txt (2,926,705 unique stored keys), queries_uniform.txt and queries_zipf.txt (10,000,000 occurrences each). See data-preparation.md for source, input hashes and provenance. All evaluation uses the same full input files, not samples. Fixed partition shuffle seed 55, 8,000 keys/partition, 366 partitions on full Shalla, 512-byte bitmap payload/partition, nominal 0.512 bits/key. The final partition may be smaller. Equality pruning only; zero false negatives. The structure is one Joint CM using one hash over the selected ASCII/MISSING tuple, shared FNV-1a/mix mapping. Legal indices: 0..15 and -16..-1; missing symbol 128. Canonical order: nonnegative indices ascending, then negative ascending. Distinct signed indices can refer to the same physical character on short strings. Exact diagnostics use lossless fixed-length base-129 tokens for k=1..8; deployed bitmap hashes are unchanged. The historical REF constant remains only for older experiments.

The range 1–8 is motivated by previous observations of high exact projected pruning with four carefully selected positions under this low-memory setting. It is an exploratory restriction, not a proof of optimality or evidence against larger counts. No new partition-size, BPK or character-count boundary sweep.

Basic prompt: task and qualitative domain description (URLs/domain names/IPv4 addresses), technical constraints, optimization and correctness requirements. No real curated keys, dataset name, workload label/exponent, global positive rate, reference positions, measured candidate scores or historical feedback. Profile and sample blocks are the only extra empirical information.

## Experiment A

Optional standalone [A3-96 extension and exact migration/run/replot commands](a3-96-migration.md) add eight new free-count calls without changing A3/B0/C0 or rerunning B/C. Historical totals below describe the unchanged original protocol.

Representation Search Space — primarily RQ2.

| Group | Method | Character count | Candidate budget | Calls | Workloads |
| --- | --- | --- | --- | --- | --- |
| A1 | Uniform random subsets, seed 42 | Fixed k=1..8 | 12 unique per k | 0 | both |
| A2 | AI Basic | Fixed k=1..8 | 12 per k | 8 | both |
| A3 | AI Basic | Free k=1..8 | 12 total | 1 | both |

A1/A2 are equal candidate-count comparisons at each fixed k. A3 uses a smaller total search budget than A2 (12 vs 96); maxima must not be interpreted as matched search budgets. One generation per condition, not 12 independent AI replicates. A3 is reused as B0 and C0. Reference positions are neither suggested nor excluded; if generated naturally they are ordinary candidates.

## Experiment B

Information Source — primarily RQ1/RQ2, with RQ3 overheads.

| Group | Basic | Characteristics | Raw observations |
| --- | --- | --- | --- |
| B0 | yes | no | no |
| B1 | yes | yes | no |
| B2 | yes | no | yes |
| B3 | yes | yes | yes |

B0 reuses A3. B1–B3 independently generate 12 candidates for each target workload (six calls total). B2 and B3 use identical prefix samples of 8,000 stored keys and 8,000 query occurrences (or the second configured sample size). B1/B3 share the same profiles. Uniform/Zipf names and exponent are never sent, even in enriched prompts; the target workload is represented by its empirical data.

Characteristics are the existing Experiment 4 definitions: dataset structural category distribution; length distribution and summary; top-five raw three-character prefixes; top-five raw three-character suffixes. Workload: structural category distribution; positive rate per category; top-ten query keys with occurrence shares and membership flags (including combined share); length distribution. Query percentages are occurrence-weighted. No standalone overall positive rate in any prompt. Internal membership counts remain necessary for diagnostics. The profile uses the complete files, not the sample. The six raw categories are inherited unchanged: ipv4, non_www_single_dot, non_www_multiple_dots, www_simple, www_complex, other; see historical profiling documentation for exact rules. Both workloads share identical length buckets; first bucket is 4–7 unless any key is shorter, in which case 0–7. The remaining buckets are 8–11, 12–15, 16–19, 20–23, 24–31, 32+.

Compare B1–B0, B2–B0, B3–B1, B3–B2, and interaction (B3–B2)–(B1–B0), separately for each workload. The factorial analysis is descriptive, not an inferential test; each condition has one AI response. B1 vs B2 compares practical information-provision strategies, not equal amounts of information.

## Experiment C

Information Quantity — primarily RQ1/RQ3.

| Group | Records per file | Total raw records | New calls |
| --- | ---: | ---: | ---: |
| C0 | 0 | 0 | 0 (B0) |
| C1 | 2,000 | 4,000 | 2 |
| C2 | 8,000 | 16,000 | 0 (B2) |
| C3 | 16,000 | 32,000 | 2 |
| C4 | 32,000 | 64,000 | 2 |

Raw sample sizes are record counts, not fixed token counts. The default levels are 2,000, 8,000, 16,000 and 32,000 per file. The previously planned 64,000-record level was removed after local token counting exceeded the input budget; the revised levels passed the user's local preflight. Each level uses the first n records of the original dataset.txt and the target query file in existing order, without shuffle, normalization, random subsampling or query deduplication. Dataset prefix is shared between workloads. Samples are nested. Compact JSON arrays of strings only; no membership labels or computed statistics. Raw observations are explicitly partial: absence from the sampled dataset is not a negative label. The original stored dataset uses source order, not a randomized order; prefix samples may be biased. Offline sample_representativeness.json compares categories and mean/median lengths with full-file profiles, plus dataset prefix/suffix top-five overlap. It is not sent to AI or used to silently change sampling. This is a fixed-prefix sensitivity study, not a random sampling or generalization study.

Token counting estimates complete input size before generation; the configured conservative cap is 800,000 input tokens, with 1,000,000 context and 128,000 maximum output tokens. Generation refuses an out-of-budget prompt. Model availability, account context limits, current API settings and data-use permissions must be checked before using real data. If a level exceeds budget, create a fresh run with four explicitly revised ascending sizes, consistent across both workloads; the second size remains B2/B3/C2. Do not truncate different workload samples independently. No calls are made automatically by preparation or evaluation.

## Commands

For the existing results, use the [offline reproduction guide](reproduction.md). The commands in this section are for a **new independent study** in a fresh directory. Generation is billable. The published run already includes all 29 responses.

From repository root, with Python 3.10+ and JDK 21:

~~~bash
./gradlew test
python3 -m unittest discover -s scripts -p 'test_abc*.py' -v
python3 scripts/experiment_abc.py prepare --out runs/abc-new
python3 scripts/experiment_abc.py list --out runs/abc-new
~~~

Prepare is offline and refuses an existing output directory. It verifies source hashes, extracts profiles/prefixes, freezes 96 random candidates and renders 21 prompts. Use --data for a relocated directory. Synthetic fixtures may use --allow-unpinned and small --sample-sizes; never present such results as full Shalla. Inspect sample_representativeness.json and all prompts locally. Run `python3 scripts/experiment_abc.py measure-preparation --out runs/abc-new` to measure the RQ3 preparation costs separately. It also works on an existing prepared run and does not alter frozen prompts, samples, config or token counts.

~~~bash
# For an already prepared, not-yet-generated run using the old 16K ceiling:
# python3 scripts/experiment_abc.py upgrade-output-budget --out runs/abc-new
# Set ANTHROPIC_API_KEY in the shell, never in the repo.
python3 scripts/experiment_abc.py count-tokens --out runs/abc-new --condition all
# Example if the largest level is too big (choose only after measuring):
# python3 scripts/experiment_abc.py prepare --out runs/abc-new_revised --sample-sizes 2000 8000 16000 24000
~~~

Default model is claude-opus-5-5, effort high, max output 128000, no explicit caching or iterative feedback. All model settings fixed at preparation. Override --model during prepare only if necessary, consistently for all conditions. Token counts are cached for the frozen prompt/model and rechecked against the current context/output limits; actual usage is recorded from generation. Existing prepared runs with no generation attempts can be explicitly upgraded using the command below without resampling. Thinking is adaptive and always on for Opus 5.5. Output tokens include billed internal thinking; when the provider supplies usage.output_tokens_details.thinking_tokens, generation.json and ai_overheads.csv record thinking_tokens and non_thinking_output_tokens (total output minus thinking). If unavailable, both subdivisions remain blank, not zero. Total output already includes thinking, so do not bill it twice. The count API does not produce candidate responses. Each generate command requests one paid response for one exact condition ID. Streaming SSE is preserved; generation failures and invalid/duplicate/missing proposals are recorded and not silently replaced. A failed transport attempt with no complete response may be archived and explicitly retried using --retry-failed; it may already have incurred charges, and is no longer a strict single-attempt experiment. A valid or invalid completed response cannot be regenerated in that run. Use a new run for a deliberately independent replicate.

~~~bash
# A1 can be benchmarked before any API generation.
python3 scripts/experiment_abc.py evaluate --out runs/abc-new --condition A1

# A2/A3: 9 paid calls, one per exact condition.
for k in 1 2 3 4 5 6 7 8; do
  python3 scripts/experiment_abc.py generate --out runs/abc-new --condition A2_k"$k" || break
done
python3 scripts/experiment_abc.py generate --out runs/abc-new --condition A3
python3 scripts/experiment_abc.py evaluate --out runs/abc-new --condition A

# B: 6 new paid calls (B0 already generated).
for g in B1 B2 B3; do
  for w in uniform zipf; do
    python3 scripts/experiment_abc.py generate --out runs/abc-new --condition "$g"_"$w" || exit 1
  done
done
python3 scripts/experiment_abc.py evaluate --out runs/abc-new --condition B

# C: 6 new paid calls (C0/C2 already generated).
for g in C1 C3 C4; do
  for w in uniform zipf; do
    python3 scripts/experiment_abc.py generate --out runs/abc-new --condition "$g"_"$w" || exit 1
  done
done
python3 scripts/experiment_abc.py evaluate --out runs/abc-new --condition C

# RQ3 runtime benchmark: no AI calls, after candidate evaluation.
python3 scripts/experiment_abc.py runtime --out runs/abc-new

# Report; optional PNGs require matplotlib.
python3 -m pip install -r requirements-abc.txt
python3 scripts/experiment_abc.py report --out runs/abc-new --plots
~~~

Exact conditions are listed by list; evaluate also supports A/B/C/all, A1 and A1_k1..A1_k8. To evaluate all, all AI conditions must have attempted generation. Failed conditions have no pruning scores. Evaluate does not call Claude. --heap 8g is default; memory/time depend on machine and distinct queries. Do not run multiple evaluate processes against one run. If interrupted and no process remains, remove the stale evaluate.lock directory in the cache fingerprint folder before retrying. Failed batch logs/files remain; only complete validated CSVs enter cache.

Report is safe after partial evaluation. Costs are not hard-coded: supply --input-usd-per-mtok and --output-usd-per-mtok for the actual model and account pricing, plus optional --cache-write-usd-per-mtok and --cache-read-usd-per-mtok when applicable. Cost is blank if usage or required pricing is unavailable. A cached result does not imply zero execution time or zero original cost.

## Artifacts

~~~text
runs/abc-new/             # ignored by Git
  config.json                    # conditions, input/prompt hashes, fixed parameters
  profiles/                      # internal full and compact prompt profiles
  samples/                       # nested prefix arrays and internal checks
  sample_manifest.json
  sample_representativeness.json
  random_candidates.json
  conditions/<ID>/
    prompt.txt
    token_count.json
    generation/
      request.json
      api_raw.sse
      response.txt
      generation.json
      validated.json
    failed_attempts/             # only explicitly archived failures
  evaluation/<fingerprint>/
    cache.json                   # canonical design/workload/config and Java-source fingerprint
    batch_<id>/designs.tsv
    batch_<id>/benchmark/results.csv
    batch_<id>/benchmark/*.bin
    batch_<id>/runtime.json
  preparation_benchmark/
    run_<id>/measurements.json
    latest.json
  runtime/jmh_<id>/
    targets.json
    designs.tsv
    request.json
    raw/*.json                   # JMH fork/iteration scores
    runtime_iterations.csv
    runtime_summary.csv
    runtime_comparison.csv
    complete.json
  report/
    candidate_results.csv
    baseline_results.csv
    condition_summary.csv
    condition_status.csv
    matched_random.csv
    factorial_effects.csv
    ai_overheads.csv
    failed_attempts.csv
    preparation_overheads.csv
    preparation_benchmark.csv
    design_overheads_conditions.csv
    design_overheads_workloads.csv
    report_metadata.json
    *.png                        # with --plots
~~~

Planned totals: 21 AI calls, 348 candidate proposals (96 random + 252 AI), 552 candidate–workload evaluations (408 A, 72 new B, 72 new C), excluding traditional baselines. Candidate output aliases A3→B0/C0, B2→C2 are intentionally represented in report rows but are not new evaluations/costs. Canonically identical positions across groups are evaluated once per workload and fingerprint. A design evaluated for both workloads in one batch shares construction and diagnostics; if added for a different workload later, it may be rebuilt. Timing fields must not be summed across reused rows.

## Metrics

Pruning rate = 100 × (query–partition pairs − retained pairs) / total pairs, weighted by original query occurrence counts. Positive/negative pruning are conditional on global membership; false negatives count wrongly pruned true partition occurrences. The evaluator also checks every stored key against its partition independent of query coverage. Oracle is exact full-key membership, not memory-matched. Optimized Bloom uses existing optimum k and identical payload. Exact Joint Pruning uses unbounded projected tuple membership as an offline diagnostic, not deployed metadata. Projection Loss = Oracle pruning − exact joint pruning; Hashing Loss = exact joint pruning − actual pruning (percentage points). Their sum with actual pruning equals Oracle pruning. Also record projected tuple NDV, bitmap saturation, single-hash collision excess. Actual serialized metadata includes bitmap payload and shared schema/header; actual BPK differs slightly from nominal BPK.

Construction time, compressed-query pruning time, exact diagnostics, stored-key correctness check, serialization, data load and partitioning are separately timed. Query timing is for the benchmark's distinct-key/frequency-compressed procedure, not database end-to-end execution or full occurrence-by-occurrence throughput. Java warmup and shared machine effects can affect timings. The independent [RQ3 measurement protocol](rq3-overheads.md) adds JMH timing of representative designs, separate profiling/sampling/prompt timing, and per-condition standalone design-time estimates. JMH evaluates every query occurrence in source order without frequency compression, checks the retained count against the main evaluator, and excludes setup, I/O, exact diagnostics and selection from the measured pruning operation. Profiling, prefix reading, sample preparation, prompt rendering, token counting, generation time and actual API usage are logged separately; offline checks and profile preparation should not be attributed to arms that did not consume them. Count shared preparation once when aggregating total overhead.

Report mean, median, observed best, standard deviation, valid/evaluated counts, and Best-of-12 only when 12 candidates have usable evaluations. Fixed-k comparison uses equal candidate budgets. Matched random analysis draws from the 12-per-k A1 pool 1,000 times according to the AI's observed k distribution, conditional on its k allocation; it cannot measure AI's autonomous k selection relative to a random free-k strategy. These are descriptive estimates, not independent LLM trials or population-level statistical inference.

## Limitations

One dataset, fixed partition layout/budget, two known workloads, fixed prefix samples, single AI response per condition. No holdout and no iterative feedback: evaluation measures in-sample optimization, not generalization. The fixed configuration is motivated by preliminary results, not globally optimal; the new experiments do not re-evaluate cross-budget transfer. No A0 boundary pilot, sampling strategy comparison, AI-defined profiling or new sensitivity sweep. Full dataset/profile and sample prompts may contain real strings; check the data-use license and provider terms before sending them. Do not publish raw samples, unreviewed API responses or credentials. All new results must be produced by running the code; no synthetic numbers are published as experiment outcomes.

### Incremental report figures

`report --plots` uses evaluated rows only for pruning figures and actual measured usage for AI overhead figures. Fixed-k and free-k figures are generated when their own data exist. B/C comparison figures are deferred until at least one non-baseline condition has relevant results; A3 aliases alone are not new B/C measurements. Unmeasured conditions are gaps, not zeros. Obsolete generated PNGs are removed by name; unrelated files are preserved. Reporting-only changes do not invalidate the Java evaluation cache or require another AI call.
