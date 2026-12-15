# Standalone free-count search: 8 × 12 new proposals

This opt-in extension adds group `A3-96` and exact call IDs `A3-96_r01` through
`A3-96_r08`. It does not rename any historical group, condition, candidate,
filename, or alias. Original `A3` still has 12 slots and remains the only source
of `B0`/`C0`. `B2` still supplies `C2`. The old default `prepare` protocol stays
at 21 calls; apply `add-a3-96` to either an existing complete run or a fresh
prepared run to opt in (29 planned calls in total).

Each of the eight new calls receives the original frozen Basic/free-k prompt
byte-for-byte, the same model/settings, and an independent one-message request.
No old response, other replicate, score or feedback is sent. The old A3 response
is **not** one of these eight. Independence here means separate requests without
shared conversation; it does not guarantee statistically independent model outputs.

## Existing local run: migrate offline

Run from your existing repository root. Keep uncommitted local work safe before
switching branches. Do not copy the repository's CSV-only archive over your full
local run. The complete run must contain `config.json`, `random_candidates.json`,
all frozen prompts and its evaluation cache. Migration reads no full data files,
makes no API calls, and preserves all historical files except for adding eight
condition entries to `config.json`. It saves the original as
`config.before_a3_96.json`. Repeating a completed migration is a no-op; an
interrupted migration refuses to overwrite leftover files and needs inspection.
Do not migrate while another process is writing to the run.

```bash
git fetch origin
git switch --track origin/experiment/a3-96-descriptive-plots
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-abc.txt
python scripts/experiment_abc.py add-a3-96 --out runs/experiment_abc
python scripts/experiment_abc.py list --out runs/experiment_abc
```

If already on the branch, use `git switch experiment/a3-96-descriptive-plots`.
Do **not** rerun `prepare` on an existing directory or upgrade model/output
settings after completed experiments. Migration keeps the original settings.
The Java evaluation fingerprint is unchanged by these Python/reporting changes.
Existing preparation timing remains valid for the old prompts; new prompt timing
and full design-cost estimates remain blank until measured separately, never zero.
No new JMH measurement is required or automatically added to the old runtime groups.

## User-run generation: eight new paid responses

The commands below are for you to run after reviewing the new prompts and setting
`ANTHROPIC_API_KEY` in your shell. Token counting contacts the provider but does not
generate proposals. Generation is the paid step; stop on any failure and inspect
its artifacts before deciding whether to retry. Completed responses cannot be
regenerated. Existing retry rules apply only to failed transport attempts, may
incur additional charges, and weaken the strict eight-attempt interpretation.

```bash
python scripts/experiment_abc.py count-tokens --out runs/experiment_abc --condition A3-96
for i in 01 02 03 04 05 06 07 08; do
  python scripts/experiment_abc.py generate --out runs/experiment_abc --condition "A3-96_r$i" || break
done
```

## Validate, evaluate only the extension, and report offline

Python 3.10+ and JDK 21 are required. The original full input files must match the
frozen hashes. Validation uses only saved responses. If generation stopped early,
inspect it first: evaluating the entire new group requires an attempted response
for each call (failed/invalid calls are recorded as gaps). To evaluate an available
replicate alone, replace `A3-96` with its exact `A3-96_rNN` ID.

```bash
for i in 01 02 03 04 05 06 07 08; do
  python scripts/experiment_abc.py validate --out runs/experiment_abc --condition "A3-96_r$i" || break
done
python scripts/experiment_abc.py evaluate --out runs/experiment_abc --condition A3-96 --data data/shalla --heap 8g
python scripts/experiment_abc.py report --out runs/experiment_abc --plots
```

Use your actual input directory for `--data`. The evaluator requests only the new
valid designs on both workloads, plus any missing traditional baseline. Canonical
design/workload cache hits, including designs previously evaluated in B/C, are
reused. It does not request existing B/C candidates. Do not use `evaluate all` or
`runtime` for this extension. Report reads existing cache/results and never calls
AI or runs Java. Omit `--plots` to regenerate CSVs only. For cost reporting, retain
your prior explicit pricing arguments; costs remain blank without them.

## Relabel existing figures using CSVs only

This also works on the archive committed to GitHub, which has report CSVs and
responses but no complete prepared-run config, random pool or evaluation cache.
It neither rewrites CSVs nor requires full inputs, credentials, migration or Java.

```bash
python scripts/experiment_abc.py replot --out runs/experiment_abc
```

Figure titles/legends describe uniform random search, Basic AI, profile/raw input,
raw records per file, and workloads. Internal CSV IDs and legacy PNG filenames
remain stable. Missing results are gaps. Generated stale figures are cleaned up
only by known filenames; unrelated images are preserved. The archived 18 available
figures were regenerated from their existing CSVs. No A3-96 outcome is fabricated
or published before its eight new responses and evaluation exist.

## Reading the new results

- `condition_status.csv`: validation status for each exact new call, including
  failed, partial and not-generated calls.
- `a3_96_call_summary.csv`: per-call, per-workload counts, mean and Best-of-12.
- `condition_summary.csv`: pooled `A3-96` rows with a requested budget of 96,
  valid/evaluated slots, completed calls, unique valid designs, cross-call duplicate
  slots, and Best-of-96 **only** when all 96 slots have valid evaluations. Partial
  runs still report descriptive observed means/maxima, explicitly with their counts.
- `candidate_results.csv`: original proposal provenance, separate from aliases.
  Eight responses are eight replicates; 96 proposals are not 96 independent trials.
- `A3_96_free_k_<workload>.png`: selected-count histogram, including valid
  cross-call repetitions, annotated with current counts. The two workload histograms
  are the same proposal pool, not independent workload-specific generations.
- `A3_96_performance_<workload>.png`: new free-count proposals beside the existing
  96 fixed-count random and 96 fixed-count AI slots. Point/mean summaries are
  proposal-weighted; cross-call repeated designs reuse scores and count as slots.

Within a response, duplicate combinations are invalid under the unchanged
validator. Across independent responses, repeats remain valid proposal slots:
record them, never silently replace or globally deduplicate them. A 96-slot budget
can yield fewer than 96 unique designs. Missing or invalid slots are never filled
by extra paid calls. The histogram describes valid proposals, including valid
proposals not yet evaluated; performance uses evaluated proposals only.

The existing matched-random analysis remains unchanged for old 12-slot conditions.
For A3-96 it emits an explicit not-computed note: the frozen A1 pool has only 12
unique designs per k. Concentrated allocations can exceed that pool. No silent
sampling with replacement, enlarged random pool or new random results are added.
An optional future matched control would need a separate frozen, adequate per-k
pool and an explicit sampling protocol. It would remain conditional on AI's chosen
k allocation and would not evaluate autonomous free-k selection. Equal total
proposal slots also do not imply equal unique designs or independent trials.

## Tests (no real API calls)

```bash
python -m unittest discover -s scripts -p 'test_abc*.py' -v
./gradlew test --console=plain
```

Regression coverage includes unchanged old files/aliases/cache fingerprints,
idempotent migration, preparation provenance, pooled and per-call accounting,
within-/cross-call duplicates, partial/failed calls, reuse of cached designs,
selection of only missing extension designs, and CSV-only redraw without CSV edits.

Validation for this change: all 10 Python ABC tests and all 12 Java tests passed.
A temporary four-key synthetic run also passed the real Java `evaluate A3-96`,
report and CSV-only replot paths (96 proposal slots across eight saved fixture
responses, 12 unique designs). Synthetic artifacts stay outside the repository.
The archived real CSVs/responses, Java sources and cache fingerprint inputs were
unchanged. No real A3-96 generation or full-data extension evaluation was performed.
