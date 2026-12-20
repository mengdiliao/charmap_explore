# Preliminary Experiment — competitiveness, performance limits and character selection of Joint Character Maps

This report develops three layers of evidence before introducing AI-assisted design.

| Layer | Research question | Evidence |
| --- | --- | --- |
| [1. Competitiveness](#layer-1--where-can-joint-cm-outperform-bloom) | Where can a Joint Character Map outperform Optimized Bloom? | Figure 1: the full relative-performance heatmap |
| [2. Performance mechanisms](#layer-2--why-does-joint-cm-win-or-lose) | Why does it win or lose, and what limits its performance? | Figures 2–5: loss decomposition, memory and partition-size sensitivity, NDV and saturation |
| [3. Character selection](#layer-3--how-do-character-count-and-position-selection-affect-pruning) | Do the number and positions of retained characters affect pruning? | Figures 6–7: count and position selection |

[Original benchmark CSV](position_budget_sensitivity.csv) · [Historical full report (includes AI)](position_budget_sensitivity.md) · [Derived mechanism data (40 rows)](figures/performance_limits.csv) · [Reproduction](#reproduction)

## Experimental setup

Figures 1–5 and 7 use the archived Java benchmark of Shalla (2,926,705 unique stored keys, 10 million query occurrences per workload, seed 55, shared fnv1a-mix-v1 mapping). A fixed four-character projection was selected by actual pruning at the original 8,000-row/512-byte setting separately for each workload. The two maps are then frozen, not reselected for individual cells.

| Workload | Fixed random winner | Original ID |
| --- | --- | --- |
| Uniform | `[1, 3, 5, 11]` | R1_02 |
| Zipfian | `[6, 7, -10, -5]` | R1_06 |

Compare each map on its matching workload with the full-key Optimized Bloom filter. Five partition sizes (500, 2,000, 8,000, 32,000, 128,000) and four BPK levels (0.512, 1.024, 2.048, 4.096) form the primary grid. BPK is bitmap payload bits divided by configured rows per partition; serialized overhead is excluded. The three supplemental fixed-256-byte settings remain in the original CSV. Pruning is the percentage of all query–partition pairs skipped; losses and differences are percentage points (pp), not relative percentages. All benchmark rows have zero observed false negatives. The two selected maps are illustrative workload-specific winners, not claims of global optimality. Figure 6 uses archived hash-independent exact projection profiles. Figure 7 additionally uses the full historical set of eight four-position random controls. No AI-generated design is used in this preliminary report.

## Layer 1 — Where can Joint CM outperform Bloom?

### Figure 1. Pruning advantage across partition sizes and memory budgets

![Pruning advantage of random-selected Joint Character Maps](figures/random_selected_pruning_advantage.svg)

Positive blue cells indicate better pruning than Bloom, negative red cells indicate worse pruning. The heatmap uses one scale for both workloads and shows all 40 primary-grid comparisons, without emphasizing a preferred configuration.

**Findings.** At 0.512 BPK, the Uniform winner outperforms Bloom at all five sizes; the Zipfian winner does so at three. Zipfian Joint CM also wins in three cells at 1.024 BPK and two at 2.048 BPK. Neither selected map wins at 4.096 BPK. The largest observed advantage is +17.09 pp at Zipfian, 32,000 rows, 0.512 BPK. Optimized Bloom uses k = 1 for the first three BPK levels and k = 3 at 4.096 BPK at every partition size; the Joint CM uses a single hash. The change in k is confounded with the larger bitmap budget, so this is not an isolated comparison of hash counts.

**Transition.** The heatmap establishes conditional competitiveness but does not explain why a lossy representation can outperform a full-key filter or why that advantage changes with memory and partition size. The next layer addresses these questions.

## Layer 2 — Why does Joint CM win or lose?

### Definitions and analytical framework

- **Oracle (O):** exact full-key membership pruning, without a bitmap budget.
- **Joint CM ceiling (C):** exact membership pruning over the chosen character tuple, without hash collisions. It is an upper bound for that projection, not for all Joint CMs.
- **Actual Joint CM (J):** pruning using the budgeted single-hash bitmap.
- **Optimized Bloom (B):** actual pruning by the budget-matched full-key Bloom filter.

Projection loss = O − C. Joint CM hashing loss = C − J. Bloom hashing loss = O − B. Both hashing losses quantify pruning lost due to approximate bitmap membership; Bloom operates on full keys and therefore has no character-projection loss.

Thus J = O − projection loss − Joint CM hashing loss, and **J − B = Bloom hashing loss − (projection loss + Joint CM hashing loss)**. A Joint CM wins precisely when its combined losses are smaller than Bloom's observed loss. This decomposition is an accounting identity, not an independent causal test. Hashing loss measures lost pruning, not the percentage of tuples that collide.

### Figure 2. Decomposition of pruning performance

![Decomposition of pruning performance](figures/performance_decomposition.svg)

At the original selection setting (8,000 rows, 0.512 BPK), each stacked bar ends at Oracle. Joint CM pruning plus hashing loss gives the exact ceiling; Bloom has no character-projection loss. The same orange color denotes hashing loss for both filters.

| Workload | Oracle (%) | Joint CM ceiling (%) | Actual Joint CM (%) | Bloom (%) | Projection loss (pp) | Hashing loss (pp) | Bloom hashing loss (pp) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Uniform | 99.80 | 62.32 | 19.03 | 14.15 | 37.48 | 43.29 | 85.64 |
| Zipfian | 99.74 | 89.35 | 22.10 | 14.52 | 10.39 | 67.26 | 85.22 |

**Finding.** Joint CM sacrifices discrimination but loses less pruning overall than Bloom at this constrained budget: +4.88 pp (Uniform) and +7.58 pp (Zipfian). A plausible mechanism is lower projected cardinality reducing bitmap encoding pressure (Figure 5). This does not imply that lower cardinality alone guarantees better pruning.

### Figure 3. Pruning performance and theoretical limits as memory increases

![Pruning performance and theoretical limits](figures/memory_budget_performance_limits.svg)

At fixed partition size 8,000, Oracle and the ceiling are independent of bitmap budget. The upper shaded area is projection loss; the lower shaded area between ceiling and actual Joint CM is hashing loss. Both actual filters improve as BPK increases, but their gains differ.

**Finding.** Uniform's fixed projection has a ceiling of 62.32%. At 4.096 BPK, Bloom reaches 85.84%, above that ceiling: removing hashing loss alone cannot close the gap. Zipfian has a higher ceiling (89.35%), above Bloom at 83.47%, but actual Joint CM reaches only 78.68%, leaving 10.67 pp of hashing loss. Eliminating enough of that loss could close the gap in principle; this is not evidence that it is possible at the same budget. These two examples distinguish a representation ceiling from a remaining hashing-related limitation.

### Figure 4. Projection and hashing loss across partition sizes

![Projection and hashing loss across partition sizes](figures/partition_size_information_loss.svg)

At fixed 0.512 BPK, each stacked bar ends at the relevant Oracle; Oracle itself changes as the number of partitions changes. The dashed Bloom line provides the same-budget comparison.

| Zipfian partition size | Projection loss (pp) | Hashing loss (pp) | Actual Joint CM (%) | Bloom (%) |
| ---: | ---: | ---: | ---: | ---: |
| 500 | 0.99 | 85.40 | 13.59 | 14.21 |
| 2,000 | 3.60 | 84.37 | 11.96 | 13.75 |
| 8,000 | 10.39 | 67.26 | 22.10 | 14.52 |
| 32,000 | 20.76 | 46.15 | 32.06 | 14.97 |
| 128,000 | 36.20 | 33.32 | 26.38 | 18.00 |

**Finding.** For both selected maps, projection loss increases and hashing loss decreases across the tested partition sizes. Larger partitions provide more opportunities for matching projected tuples, while at fixed BPK the bitmap grows with the partition capacity. The balance of the two losses, along with changing Oracle, explains the non-monotonic observed Joint CM performance. For Zipfian, 32,000 rows give the highest actual pruning among the five measured sizes at this BPK, not a proven optimum beyond the grid.

### Figure 5. Projected cardinality and bitmap saturation

![Projected cardinality and bitmap saturation](figures/projected_ndv_bitmap_saturation.svg)

The left panel shows the ratio of mean projected NDV to mean full-key NDV across partitions. The right shows mean occupied bitmap bits as a percentage of bitmap capacity. These are dataset-side measurements; the labels identify which workload originally selected each projection, not workload weighting.

**Finding.** At 0.512 BPK, the Uniform-selected map's NDV ratio falls from about 85.9% to 36.0%, and its saturation from 81.3% to 50.3%, as partition size increases. The Zipfian-selected map's NDV ratio falls from 99.2% to 52.9%, with saturation declining from 85.6% to 64.2%. Bloom saturation remains approximately 85.5–85.9%. This is evidence consistent with lower relative projected cardinality relieving bitmap pressure; saturation is not a direct measure of query-weighted pruning and does not determine it uniquely.

## Layer 3 — How do character count and position selection affect pruning?

The first two layers established that Joint CM can be competitive and that its performance is constrained by projection and hashing losses. This layer examines two design choices, without introducing AI-generated candidates.

### Figure 6. Impact of character count on the Joint CM ceiling

![Impact of character count on the Joint CM ceiling](figures/character_count_ceiling.svg)

Compare two nested reference projections, `[0, -1]` and `[0, 1, -2, -1]`, on the same five partition sizes and both workloads. The four-character projection retains the same two positions and adds the second and penultimate characters. These measurements come from [the archived exact projection profiles](joint_profile/partitions.csv); they are collision-free, independent of bitmap budget, and not measurements of actual hashed pruning.

| Metric at 8,000 rows per partition | 2 characters | 4 characters |
| --- | ---: | ---: |
| Mean distinct projected tuples per partition | 455.30 | 2,250.61 |
| Uniform ceiling | 2.24% | 25.01% |
| Zipfian ceiling | 0.75% | 8.24% |

**Finding.** Adding these two positions raises the exact pruning ceiling on both workloads at all five sizes. At 8,000 rows, the mean projected cardinality also increases by approximately 4.94 times. More retained characters can therefore reduce projection loss while increasing potential bitmap encoding pressure. This does not establish that all four-character projections outperform two-character projections, or that more characters necessarily improve actual pruning at a fixed budget.

### Figure 7. Impact of character position selection

![Impact of character position selection](figures/character_position_selection.svg)

Fix the character count at four, partition size at 8,000 and bitmap budget at 512 bytes (0.512 BPK). Compare the reference projection with **all eight four-position random controls** in [the archived candidate-level benchmark](../runs/experiment3_unified_hashing/proposal_results.csv). Each combination is evaluated on both workloads using the same stored data, partition layout, budget and shared hash mapping. The dashed lines indicate the corresponding Optimized Bloom baselines; the two panels show the candidates in the same order. No AI-generated candidate or random candidate of another character count enters this comparison.

**Finding.** All eight random four-position candidates outperform Bloom on Uniform, but only one does on Zipfian. The Uniform winner `[1, 3, 5, 11]` achieves 19.03% on Uniform and 12.94% on Zipfian; the Zipfian winner `[6, 7, -10, -5]` achieves 14.52% and 22.10%, respectively. Holding the character count constant does not make the designs equally effective, and the best observed position set changes with the workload. These are exploratory observations from a fixed historical pool, not estimates of general random-search success probabilities. The workloads also differ in positive-query rate, so the comparison does not isolate skewness alone.

**Transition.** The count and positions retained in a Joint CM both matter, and the best observed projection depends on the workload. This motivates the main experiments: can AI use data and workload information to choose useful character counts and position combinations more effectively than random search?

## Synthesis and transition to the next study

Layer 1 establishes that the two selected Joint CMs can outperform generic Bloom under certain resource configurations. Layer 2 explains the performance limits and the competing losses. A useful character projection balances discrimination (low projection loss) against encoding pressure (low hashing loss). Layer 3 establishes that character count and position selection affect representation and actual pruning, and that position performance is workload-dependent. The main study can now investigate whether AI improves this search.

All results are descriptive on Shalla and the two known workloads, with a single frozen partition seed and post-hoc winner selection at the original setting. They do not establish held-out generalization, superiority over all Bloom variants, or an optimal partition size. The figures use the same bitmap payload but not necessarily exactly identical serialized metadata size.

## Reproduction

From the repository root, use Node.js 18+ (no additional packages, new model requests, or Java benchmark runs):

```bash
node scripts/plot_random_selected_advantage.mjs
node scripts/plot_preliminary_performance_limits.mjs
node scripts/plot_preliminary_character_selection.mjs
```

All figures are SVG vector files under `results/figures/`. The second script also regenerates `performance_limits.csv`, containing all 40 primary-grid measurements and derived diagnostics. The original 322-row benchmark is never rewritten. The charts use the historical archived scores or exact projection profiles, not predicted scores.
