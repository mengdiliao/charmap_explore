# Preliminary experiment protocol

[Read the results](../../results/preliminary/README.md) · [Run instructions](../../docs/reproduction.md)

## Reference design

A Joint Character Map stores one bitmap per partition. Choose one ordered tuple of positions for the entire column. Index from the left with 0, 1, … and from the right with −1, −2, … . An absent character contributes the distinct symbol 128. Positions can coincide on short strings. On the ASCII key `example.org`, the reference tuple `[0, 1, -2, -1]` extracts `e x r g`.

For each stored key, [hash the sequence](../../src/main/java/charmap/statistics/JointCharacterMap.java) with 64-bit FNV-1a, apply the shared [mix and unsigned modulo](../../src/main/java/charmap/hashing/HashUtils.java) once, and set that bit. On lookup, an unset bit excludes a partition. A set bit retains it for further examination. The same key always produces the same bit. Distinct keys can share a tuple, and distinct tuples can share a bit.

The position tuple determines the projection. The bitmap payload is a separate choice. For payload B bytes and partition capacity P, nominal bits per key are 8B/P. The serialized header and the final short partition affect actual storage per key. The optimized full-key [Bloom filter](../../src/main/java/charmap/statistics/BloomFilter.java) uses the same payload and chooses its hash count from 1–16 by the predicted false positive rate at each setting.

## Common measurement

- [Pinned Shalla files](../../docs/data-preparation.md), 2,926,705 unique stored keys, two workloads of 10,000,000 occurrences each. No query sampling.
- Seed 55, one deterministic shuffle, nested partitions, final partial partition retained. At P = 8,000 there are 366 partitions and 3.66 billion query–partition pairs per workload.
- Pruning rate = 100 × (1 − retained pairs / all pairs). Repeated queries retain their occurrence weights. An increase of 1 percentage point (pp) means one additional pair pruned per 100. This metric measures filtering effectiveness, independent of elapsed time.
- Both paths use `fnv1a-mix-v1` for bitmap scores. The earlier [legacy pilot and partition sweep](../../results/referenced_JCM/) remain historical records. The current report uses the corresponding unified-hash baselines. Only exact, hash-independent projection values and tuple counts come from the old profiler.
- [Analysis checks](analysis.py) reject incomplete or duplicate matrices, inconsistent counts, nonzero false negatives, mismatched positions, a changed anchor or impossible pruning ceilings.

## 1. Partition size and memory

Reuse the [original grid](../../scripts/position_budget_sensitivity.py). Cross P ∈ {500, 2,000, 8,000, 32,000, 128,000} with nominal bits/key ∈ {0.512, 1.024, 2.048, 4.096}. Also keep 256 bytes fixed across all five sizes. Two settings overlap, giving 23 distinct settings. Each setting has Oracle, OptimizedBloom and ReferenceJointCM rows for each workload. Only these three methods enter from the [archived sweep](../../results/joint_cm_sensitivity.csv). The figure displays the full primary grid. The CSV flags both subsets, including their overlap.

The study inspects a joint grid. It does not sequentially optimize partition size and BPK. The shared reference point of 8,000 rows and 512 bytes gives near parity on Uniform and a substantial deficit on Zipf. Keeping it fixed makes later comparisons interpretable.

## 2. Performance limits

At the reference point, compare exact full-key membership (Oracle), exact projected tuple membership, and actual bitmap pruning. The first two are unbudgeted diagnostics. Projection loss equals Oracle minus exact joint pruning. Hashing loss equals exact joint minus actual pruning. Bloom is a separate budget-matched comparator. The [unified evaluation](../../runs/experiment3_unified_hashing/results.csv) independently checks the anchor in the sweep.

## 3. Character selection

**Nested projections.** Use [partition profiles](../../results/joint_profile/partitions.csv) to compare exact membership for `[0, -1]` and `[0, 1, -2, -1]` on the same partitions. This comparison measures the effect of adding these particular positions. The exact diagnostic has no bitmap budget. The hashed pair scores from the historical profile are excluded.

**Fixed count.** Use every four-position Random control in [Experiment 3](../../runs/experiment3_unified_hashing/proposal_results.csv), with the original proposal IDs. The historical random pool was length-matched to an earlier proposal set. Its first eight draws all had length four. The [protocol](protocol.py) reproduces them directly with Python's random seed 155, sampling without replacement inside each tuple from 0…15 followed by −16…−1 and canonicalizing the result. It rejects duplicate tuples and the reference. The other three triples and one quintuple do not enter the comparison. No scores select these eight controls. No AI candidate scores, A1 pool or A3-96 responses enter the preliminary report.

The raw replay passes the original proposal IDs directly to the evaluator. Historical internal labels such as `CM_002` remain in the archive. Label length can alter serialized header size. Comparisons use payload, positions, pair counts and pruning, with no claims about identical header bytes.

## Reproduction paths

`report preliminary` reads the four archived sources above plus the Experiment 3 configuration and runtime metadata. `run preliminary` verifies all input hashes, compiles [Replay.java](Replay.java) with the shared Java sources, loads the data once for the 23 settings and runs [JointProfile](../../src/main/java/charmap/experiments/JointProfile.java) separately. It writes the settings, design lists, 23 raw evaluator CSVs, bitmaps, log and four profiling files under `preliminary/raw/`. Both paths build the same four [tables](../../results/preliminary/) and check them against the published values. The Java helper lives outside the ABC source set so adding it leaves the archived ABC cache fingerprint intact.
