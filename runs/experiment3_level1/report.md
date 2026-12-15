# Experiment 3 — Level 1 results

Full Shalla workload.
Unique joint maps: 25; proposal count: 24.

| Workload | Group | Call | N | Best % | Median % | Mean % | Above Bloom |
|---|---|---:|---:|---:|---:|---:|---:|
| uniform | AI | 1 | 12 | 18.3483 | 15.0239 | 14.8247 | 6 |
| uniform | Random | 1 | 12 | 19.0074 | 15.2359 | 14.9720 | 9 |

uniform: Bloom 14.1918%, reference 14.3437%.

| zipf | AI | 1 | 12 | 8.3219 | 5.6383 | 5.5169 | 0 |
| zipf | Random | 1 | 12 | 29.0410 | 10.4319 | 14.1194 | 5 |

zipf: Bloom 14.5583%, reference 4.5987%.


Full workload exploration, no held-out test. Best is selected post hoc, not independently validated. All repeated proposals retained in proposal_results.csv.
