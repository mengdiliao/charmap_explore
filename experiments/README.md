# Experiment code map

Start at [the command dispatcher](__main__.py). It has three operations, `check`, `report` and `run`. Only `run` loads raw Shalla inputs. Each study has its own output directory.

| Layer | Responsibility |
| --- | --- |
| [Preliminary protocol](preliminary/protocol.py) | Reuse the partition grid and reconstruct the eight historical four-position controls from seed 155. |
| [Preliminary evaluation](preliminary/replay.py) and [Java driver](preliminary/Replay.java) | Check inputs, compile the existing evaluator, reuse the shuffled layout, run JointProfile and retain raw outputs. |
| [Preliminary analysis](preliminary/analysis.py) | Normalize either source, check completeness and invariants, compute four tables and compare to published values. |
| [Preliminary figures](preliminary/figures.py) | Render the same tables as PNG and PDF without reading prompts or choosing winners. |
| [ABC reproduction](abc.py) | Stage the saved candidates and prompt provenance, call only evaluation or reporting, and check deterministic metrics. |
| [ABC research tools](../scripts/README.md) | Detailed per-condition preparation, validation, optional API use, evaluation, reports and runtime benchmarks. |
| [Shared Java components](../src/main/java/charmap/) | Data, encoding, hashing, statistics, serialization, evaluation and experiment entry points. |
| [Reproduction tests](tests/) | Check coverage, frozen controls, failure cases, protection of published files and alias reuse. |

The two older directories [position_budget_sensitivity](position_budget_sensitivity/) and [joint_cm_sensitivity](joint_cm_sensitivity/) contain frozen plans for historical winner sweeps. Their selected candidates do not enter the preliminary comparison. Existing paths under `scripts/`, `results/` and `runs/` stay stable so scripts, links, archived configurations and the ABC build fingerprint continue to work.

See the [preliminary protocol](preliminary/README.md) and [reproduction commands](../docs/reproduction.md).
