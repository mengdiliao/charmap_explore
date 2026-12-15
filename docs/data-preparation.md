# Shalla data and workloads

The preliminary and ABC studies use the dataset and query workloads derived from [How to Train Your Filter](https://arxiv.org/abs/2602.13484), using the authors' [pinned repository](https://github.com/saltsystemslab/How-to-Train-Your-Filter/tree/c970c3436465355e8b13c6d525bcc0dc72620312) and archive data/compressed/shalla.tar.gz (Git blob b1747b1229a5bc4041b7c28b829b0cb05182257a).

The script [prepare_shalla.py](../scripts/prepare_shalla.py) downloads the archive, verifies its Git blob hash and extracts shalla_combined.csv. Rows with label 1 become the stored keys; label 0 rows are nonmembers. The original candidate pool has 3,905,928 rows, of which 2,926,705 are stored and 979,223 are nonmembers. The benchmark uses 2,926,705 unique stored ASCII strings.

| Query workload | Occurrences | Globally positive | Globally negative |
| --- | ---: | ---: | ---: |
| Uniform | 10,000,000 | 7,493,560 (74.94%) | 2,506,440 |
| Zipfian (1.5) | 10,000,000 | 9,442,030 (94.42%) | 557,970 |

The original authors' C generator is compiled unchanged and used to produce the two query index streams locally. Zipf ranks are mapped with the authors' NumPy permutation (seed 0). The workload files are exported as text. These are generated with the authors' method, not newly downloaded query text files. No artificial positive/negative ratio, query subsampling, or loss of multiplicities is introduced. Stored keys are exported in source order; the Java benchmark subsequently uses its pinned seed-55 shuffle rather than sorting keys.

## Obtain the exact inputs

If you already have the three prepared text files, use them directly with `--data /path/to/shalla`. Otherwise regenerate them on **Linux with glibc**, Python 3.12, GCC and network access. The [preparation workflow](../.github/workflows/prepare-shalla.yml) also runs these steps on Ubuntu. You can download its artifact while available and extract it at the repository root. No particular Actions run needs to remain available.

```text
data/shalla/
├── dataset.txt
├── queries_uniform.txt
├── queries_zipf.txt
├── indices_uniform.npy
├── indices_zipf.npy
└── manifest.json
```

Run the following only when creating inputs in a fresh checkout. The script writes `data/shalla` and verifies the three text-file hashes.

```bash
python3 -m pip install -r requirements.txt
python3 scripts/prepare_shalla.py
```

On macOS, one option is to run the Linux generator with Docker from the repository root, then use the files with a local JDK. Start with an empty `data/shalla` directory. The source checkout is mounted read-only except for the data and download cache directories.

```bash
mkdir -p data .upstream
docker run --rm -v "$PWD:/repo:ro" -v "$PWD/data:/repo/data" \
  -v "$PWD/.upstream:/repo/.upstream" -w /repo python:3.12-bookworm \
  bash -ec 'python -m pip install -r requirements.txt && python scripts/prepare_shalla.py'
```

The C generator uses platform-dependent `rand()` for Uniform queries. Native macOS regeneration may produce different hashes. The upstream files are cached under .upstream/shalla. Input data are not tracked in Git.

## Verify inputs

From the repository root:

```bash
python3 -c "from scripts.experiment3 import verify; from pathlib import Path; print(verify(Path('data/shalla')))"
```

Expected SHA-256 (also recorded in the [published config](../runs/experiment3_unified_hashing/config.json)):

| File | SHA-256 |
| --- | --- |
| dataset.txt | `081bf7628046d046533f63ed2e049e4aff6bd21d3151b64a41c8cbfc584a4a2a` |
| queries_uniform.txt | `095d4cbd2cc6091bd6a660ad0826c203b00b8d70c364a0eb8319b86d49529fb8` |
| queries_zipf.txt | `7058cc63df718c76872a6788a35161a2d19156db739c4400f2a548799559cc52` |

Use --data /path/to/shalla on the Python evaluate command if the prepared data live elsewhere.
