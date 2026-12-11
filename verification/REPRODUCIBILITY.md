# Offline verification

[Technical Record](../README.md) · [Methods](../docs/TECHNICAL_SUPPLEMENT.md) · [Claim paths](../data/claims.csv)

Extract the archive to a clean directory. Keep all files, including `.zenodo.json` and `.gitattributes`. Run the following commands from that directory. Choose a fresh sibling path for each output. On Windows the same arguments work with `py -3.12` in place of `python`. Use a short extraction root and preserve original bytes. Production testing used Linux x86-64 and CPython 3.12.16. No native Windows rerun of the verification scripts was made.

| Level | Dependencies tested | What is checked |
| --- | --- | --- |
| V0 | Any text and image reader | Inspect paths, statuses, scope, tables and figures |
| V1 | Python standard library | Full hashes and coverage, history, 18 routes, snapshots, arithmetic, statuses, saved scalars, metadata fields and links |
| V2 | Gemmi 0.7.4 and NumPy 2.3.5 | Geometry, D fixture, reference crosswalk, saved arrays, chiral coverage, target distances and bounds |
| V3, optional | Same as V2 | All V2 checks plus artificial controls, penalties and derivatives |
| Figures | Matplotlib 3.10.8, NumPy 2.3.5, Pillow 13.0.0 | Rebuild five PNG/SVG pairs and two supplementary tables |

For example, in a separate environment with access to those packages install `python -m pip install gemmi==0.7.4 numpy==2.3.5 matplotlib==3.10.8 pillow==13.0.0`. Installation is separate from offline verification. No model software, GPU or checkpoint is used. Avoid optimization flags. Output paths for V2, V3 and the added figures must not already exist.

```shell
python -B verification/verify_record.py
python -B verification/recompute.py --output-dir ../coordinate-check
python -B verification/recompute.py --v3 --output-dir ../potential-check
python -B figures/make_figures.py --output-dir ../november-figures
python -B figures/make_added.py --output-dir ../added-figures
```

V1 prints JSON. Expect `PASS WITH EXPLICIT LIMITATIONS` and exit 0. Start with the public ZIP digest obtained separately. An internally consistent checksum list alone provides no signature. The manifest covers every regular file except itself. Local Git administrative files are outside the distribution. Generated files, including Python caches, belong outside it. The inventory reconstructs the historical root tree from archived blob identifiers and rehashes retained originals. It cannot recover omitted bytes. To execute the exact earlier verifier, extract the [v1.0.0 deposit](https://doi.org/10.5281/zenodo.23934898) and run the first command inside its repository payload.

V2 and V3 write `results.json`, `comparison.csv`, recomputed per-row tables and auxiliary checks. Expect 13 tables, 2,973 comparison rows and zero errors above 10⁻⁹. Each row maximum includes applicable reference fields. The 94 historical replay rows are excluded. Nonzero exit or an exception means the output is incomplete. Do not interpret a partially populated directory as success. V2 compares membership, classifications and numerical values. It does not repeat inference. [Tolerance and control details](../docs/TECHNICAL_SUPPLEMENT.md#s7-evidence-and-verification-boundaries)

The first figure command rebuilds Figures 1 and 2. The second rebuilds Figures 3–5 plus `campaign_outcomes.csv` and `chemical_landmarks.csv`. Compare tables against `data`, images against `figures`. Fonts, rasterization and library versions can affect image hashes. For interpretation use [captions](../figures/CAPTIONS.md). All scripts read paths relative to their own location. Private inputs and network requests are unnecessary.

