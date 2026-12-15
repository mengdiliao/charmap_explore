# Joint Character Maps — preliminary results

[Design and protocol](../../experiments/preliminary/README.md) · [Reproduce these results](../../docs/reproduction.md) · [Continue to experiments A, B and C](../../docs/experiment-abc.md)

The reference map hashes the first two and last two characters of each key into a bitmap. The following three comparisons use the same stored keys and two known query workloads. Higher pruning rates mean fewer query–partition pairs survive the filter.

## 1. Partition size and memory

![Reference Joint CM minus optimized Bloom pruning for the two workloads at five partition sizes and four nominal bit budgets](01_sensitivity.png)

[Full table with the fixed 256-byte sweep](01_sensitivity.csv) · [Vector PDF](01_sensitivity.pdf)

At 0.512 bits/key the reference map leads Bloom on Uniform by 3.74 pp at 500 rows, 2.42 pp at 2,000 and 0.25 pp at 8,000. It trails at the two larger sizes. On Zipf, it trails Bloom throughout the primary grid. The supplemental 256-byte settings are flagged separately in the CSV.

**Why use 8,000 rows and 512 bytes?** This setting gives near parity on Uniform and a 9.87 pp deficit on Zipf. It lets us investigate both a competitive case and a difficult case with a common budget. The grid establishes no global optimum.

## 2. Performance limits

![Actual pruning, hashing loss and projection loss add up to full-key Oracle pruning](02_losses.png)

[Loss table](02_losses.csv) · [Vector PDF](02_losses.pdf)

On Zipf, the exact four-character projection prunes 8.24% of pairs. Bitmap collisions reduce actual pruning to 4.65%. Even a collision-free representation of these same four positions falls short of Bloom at 14.52%. Improving only the hash cannot close this gap. What happens if we change the projection?

## 3. Character selection

### Adding the second and penultimate characters

| Positions | Mean distinct tuples per partition | Uniform exact pruning | Zipf exact pruning |
| --- | ---: | ---: | ---: |
| `[0, -1]` | 455.30 | 2.24% | 0.75% |
| `[0, 1, -2, -1]` | 2,250.61 | 25.01% | 8.24% |

[Exact projection table](03a_count.csv)

Adding these two characters separates more keys. This result concerns two nested projections. It cannot establish an optimal character count or guarantee an improvement after hashing into a fixed bitmap.

### Moving four positions at a fixed budget

![Reference map and all eight randomly sampled four-position maps, with a dashed optimized Bloom baseline on each workload](03b_positions.png)

[All positions and scores](03b_positions.csv) · [Vector PDF](03b_positions.pdf)

All eight random sets beat Bloom on Uniform. On Zipf, all eight exceed the **original projection's** 8.24% ceiling, yet only one beats Bloom. The highest observed Uniform rate is 19.03% for `[1, 3, 5, 11]`. On Zipf the highest is 22.10% for `[6, 7, -10, -5]`. These are descriptive maxima from one random seed on known workloads.

This motivates the next question. Can a search procedure choose useful positions, and how much information about the data and workload does it need? [Experiment A](../../docs/experiment-abc.md#experiment-a) expands the search to one through eight positions. B and C vary the information given to the model.
