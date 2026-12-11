# Technical Supplement

**Boltz-2 CPU Execution and Diagnostic Boundaries: A Windows 11 Technical Record**  
Sho Miyazaki · v1.1.0 · [Main record](../README.md) · [Claim index](../data/claims.csv) · [Execution guide](../verification/REPRODUCIBILITY.md)

The public tables separate measurements of saved coordinates from historical events and decisions. Reference means an input conformer unless an experimental coordinate set is explicitly named. All distances use ångströms. Angles are in degrees except for the potential dihedral and its buffer, which use radians.

## S1. Campaigns and Frozen Inputs

**November, CD01–CD10.** The two configurations targeted the same 263-residue protein pair. The standard and chunking reports record prediction entry without a successful return. Real-model stage tracing was a separate proposed measurement, never run. For the exact MSA denominators see [dataset QC](../evidence/cpu_run_records/msa_dataset_qc.json). The per-chain cap precedes combined feature construction. It cannot be used as the combined row count.

**December, NA01–NA08.** The H_OH input has nine RNA residues on A and nine DNA residues on B. In the L-only duplex M and N each have eight RNA residues. The YAML specifies substitutions residue by residue. [H settings](../evidence/nucleic_acid/H/settings.json) and [L settings](../evidence/nucleic_acid/L/settings.json) preserve the original input hashes. The steering candidate has the same L input hash. Preparation specified one preprocessing thread, no MSA server, no templates or added constraints and zero data-loader workers. The two CPU intra-op threads and one inter-op thread belong to model runtime settings. The three attempts used a fixed one-attempt policy with no automatic retry. No archived prediction in this series is a D-only inference.

The historical source comparison used [v2.2.1](https://github.com/jwohlwend/boltz/tree/v2.2.1), commit `cb04aeccdd480fd4db707f0bbafde538397fa2ac`. Across four overlapping source inventories, 8 + 11 + 11 + 15 registrations resolved to 20 distinct paths. Sixteen archived files matched Git blob identifiers on raw bytes. For `data/mol.py`, `data/tokenize/boltz2.py`, `model/modules/encoders.py` and `model/modules/utils.py` only historical SHA-256 values were compared with the pinned upstream bytes. The [identity table](SOURCE_IDENTITY.csv) contains upstream locations. No claim is made for a complete runtime image.

## S2. Output Qualification and Recovery

### H_OH

1. The original writer contract expected the coordinate CIF, confidence JSON and pLDDT NPZ. A five-file directory also contained PAE and PDE. The [runtime validator](../evidence/nucleic_acid/H/runtime_qc.json) stopped at the file-set mismatch before chemistry.
2. The exported three-file subset passed a [replay of the narrower check](../evidence/nucleic_acid/H/core_replay.json). Its saved eligibility flag applies to that check only. Replay did not run prediction.
3. A later export matched the CIF, JSON and pLDDT byte for byte. PAE and PDE are 18 × 18 finite arrays from this later recovery. Their export hashes cannot date them to the original run. Compare the two source rows per core file in the [register](PUBLIC_PROVENANCE.csv).
4. The geometric assessment in S3 used the actual prediction CIF. The selection of local checks and incomplete component coverage limit its interpretation.

Both H and L specified `write_full_pae=false` and `write_full_pde=false`. The fixed [model output branch](https://github.com/jwohlwend/boltz/blob/cb04aeccdd480fd4db707f0bbafde538397fa2ac/src/boltz/model/models/boltz2.py#L1081-L1106) can return conditional fields. The [writer](https://github.com/jwohlwend/boltz/blob/cb04aeccdd480fd4db707f0bbafde538397fa2ac/src/boltz/data/write/writer.py#L231-L247) handles available keys. This static reading is consistent with extra files. Execution of every branch has not been reconstructed.

### Direct L and confidence

The [direct-L validator](../evidence/nucleic_acid/L/runtime_qc.json) accepted the technical file set, including 16 × 16 matrices, and separately failed geometry. Both sets of per-token pLDDT values have finite float32 means matching their JSON values (0.9859480262 and 0.8744299412). Multiply by 100 for the main table. These statistics are distinct from the combined confidence score. Saved pTM and ipTM are descriptive. No logits, confidence calibration, corrected score or general prediction-accuracy test is provided.

## S3. Coordinate-Level Chemical Assessment

### Identity and ordered signs

The verifier reads one CIF model with unique (chain, residue number, atom name) keys, full occupancy and no alternate sites. It checks component identity and atomic number against the feature map. There are 374 H and 344 L mapped atoms, with 384 and 352 rows in their padded reference arrays. Only mapped rows enter the atom analysis. The fixed and runtime conformers are checked separately. Equality of their signs does not imply equality of all Cartesian coordinates.

For center $k$ take vectors $a,b,c$ from the center to the three neighbors in the order below. Evaluate

$$
s=\frac{a\cdot(b\times c)}{\lVert a\rVert\,\lVert b\rVert\,\lVert c\rVert}.
$$

| Sugar center | Neighbor 1 | Neighbor 2 | Neighbor 3 |
| --- | --- | --- | --- |
| C1′ | O4′ | C2′ | N9 if present, otherwise N1 |
| C2′ | C1′ | C3′ | O2′ where present |
| C3′ | C2′ | C4′ | O3′ |
| C4′ | C3′ | O4′ | C5′ |

All named atoms must be present. This gives four centers per RNA sugar and three per DNA sugar. With fixed expected sign $e$ in $\{-1,1\}$, agreement requires $es>0.001$, inversion requires $es<-0.001$ and the interval between them is degenerate. The minimum absolute output statistic was 0.737603 for H and 0.734313 for L. Both fixed and runtime references agreed at every tested center. The results depend on this ordering. CIP priority assignment is outside the calculation.

The [D–L mapping](../data/nucleic_acid/D/mirror_map.csv) identifies 344 common named atoms and the corresponding feature indices. V2 evaluates the D fixture's own `ref_pos` at those keys, without transforming the prediction. All 64 D signs oppose the expected L signs and match the L prediction's signs. This result alone establishes neither a correct D structure nor a mirror relationship for all coordinates.

### Graph, distances, angles and contacts

The code constructs a graph from named sugar and base cycles, glycosidic links, side groups, phosphate connections and O3′ to next-residue P within each chain. It never selects a bond by proximity. Compare the actual edge set with the stored bond rows and all unordered neighbor pairs around each center with the angle rows. The bond lengths use Euclidean distance. The angle uses $\operatorname{atan2}(\lVert u\times v\rVert,u\cdot v)$ for outgoing vectors. Intra-residue distances and angles also have monomer reference values. Blank inter-residue reference fields are intentional.

For direct L, 368 explicit [structure-table edges](../data/nucleic_acid/L/intra_edges.json) plus 14 implicit links recover all 382 bonds. The separate [component test](../data/nucleic_acid/ccd_comparison.csv) restricts saved heavy-atom edges to present atom names and requires an exact component-code match. It covers 6/18 H and 16/16 L residues. The other 12 H residues lack that table. No substitute CCD code, universal bond-length distribution or exhaustive bond-order test was used.

| Measurement | H_OH | Direct L |
| --- | ---: | ---: |
| Bond rows / angle rows | 417 / 645 | 382 / 592 |
| Inter-residue O3′–P range (Å) | 1.532129–1.640098 | 1.540073–1.682492 |
| Stored nonbonded rows | 328 | 306 |
| Overlap >0.4 Å, three bonds apart / other | 74 / 0 | 78 / 1 |
| Retained pairs under 2 Å after exclusions | 0 | 0 |
| Specified inter-base distances | 22 | 22 |
| Plane residual rows | 36 | 32 |

Breadth-first search excludes 1–2 and 1–3 neighbors. The 1–4 class has shortest graph path of three edges. Other pairs include more distant and disconnected atoms. For C, N, O and P use radii 1.70, 1.55, 1.52 and 1.80 Å in this simple contact diagnostic. Keep pairs with $d<2$ Å or positive $r_i+r_j-d$. Count overlaps strictly above 0.4 Å separately. This screening statistic is exploratory. The very short N1 covalent bond is excluded from this nonbonded calculation.

For H, match A residue $n$ to B residue $10-n$. For L, match M residue $n$ to N residue $9-n$. Use G O6–C N4, G N1–C N3 and G N2–C O2 for GC pairs. Use A N6–T O4 and A N1–T N3 for the hybrid's AT positions, and G O6–U N3 and G N1–U O2 for GU positions. The specified distances do not test hydrogen-bond angles or pairing accuracy. For each sugar (C1′ through C4′ and O4′) and base (N1, C2, N3, C4, C5, C6, plus N9, C8, N7 for purines), center the coordinates in $X$ and take the square root of the smallest eigenvalue of $X^\mathsf{T}X/n$, clipped at zero for rounding. This is the RMS distance from a best-fit plane.

### Local reference checks

The [experimental crosswalk](../data/nucleic_acid/experimental_crosswalk.csv) supplies already matched atoms. H uses 9K7R, 9K8Z, 9KKZ and 9KL1 (374 atoms each). L uses 2G32, 2GPM, 2GQ4, 2GQ5, 2GQ6 and 2GQ7 (338 each). The six L terminal P, OP1 and OP2 atoms at M1 and N1 are input-only. These experimental records therefore cannot directly validate the N1 P–OP2 bond. All 636 ordered reference-center checks agree with the expected signs. No raw PDB remapping, comparative fitting or environmental grouping is performed.

Two previously selected H descriptors exclude the first residue in each chain. Medians use 16 predictions, 16 fixed monomer observations and a pool of 64 experimental observations per descriptor.

| Descriptor | Prediction | Fixed monomers | Experimental pool |
| --- | ---: | ---: | ---: |
| P–OP2 (Å) | 1.485129 | 1.693014 | 1.482018 |
| P–O5′–C5′ (°) | 120.977441 | 108.459759 | 120.553154 |

Both predicted ranges lie inside the respective pooled ranges. These selected descriptors supply local context only. For L, the N1 P–OP2 fixed input length is 1.693077 Å. Additional predicted terminal values include N1 P–OP1 at 1.337299 Å and M1 O5′–P–OP1 at 153.792710°. The failed eligibility decision does not depend on inferring a mechanism.

## S4. Target-Specific Potential Diagnostics

The [target arrays](../data/nucleic_acid/L/potential_arrays.json) contain nine named numeric or Boolean arrays. Each column of `chiral_atom_index` identifies three neighbors followed by a center. V2 checks each center and the set of its neighbors against the atom map, then uses the feature order for the dihedral. The official dihedral differs from the normalized sign statistic in S3.

For ordered positions $a,b,c,d$ define $u=a-b$, $v=c-b$, $w=c-d$, $n=u\times v$ and $m=v\times w$. With orientation $o=+1$ for a true orientation flag and $-1$ otherwise,

$$
\phi=\operatorname{atan2}\left(\frac{v\cdot(n\times m)}{\lVert v\rVert},n\cdot m\right),
\qquad E_\chi=\sum_i\max(0,0.52360-o_i\phi_i).
$$

Nonnegative margin $o_i\phi_i-0.52360$ means satisfied. For separated references the calculation adds $20\,\mathrm{ref\_space\_uid}$ Å to each x coordinate, then negates x to create the artificial mirror. The output calculation substitutes the actual prediction at mapped indices. See [64 ordered constraints](../data/nucleic_acid/L/expected_constraints.csv).

The N1 P–OP2 pair has bond mask true and angle mask false. For the raw interval $[l,u]$ use

$$
L=0.875l,\qquad U=\min(1.125u,\ 0.35+(1.95+1.55)/2),\qquad E_d=\max(0,L-d,d-U).
$$

The P and O radii here are the fixed potential's parameters. They differ from the contact-screen radii. Raw bounds 1.6808742285 and 1.7008742094 Å yield 1.4707649499 and 1.9134834856 Å in float64. The saved float32 endpoints were 1.4707649946 and 1.9134835005 Å. These are target-specific potential settings.

### Isolated numerical controls

A separate float32 reference construction places OP2 at P plus (0.626991, 0, 0) Å after the x offset. Float32 rounding gives 0.6269836426 Å. The actual CIF gives 0.6269911377 Å. The isolated descent uses the artificial coordinates only.

| Quantity | Independent calculation | Saved isolated result |
| --- | ---: | ---: |
| Correct L chiral penalty | 0 | 0 |
| Artificial mirror penalty | 70.696165934 | 70.696166992 |
| Mirror gradient norm | 11.080069826 | 11.080073357 |
| Mirror directional finite difference | −11.080069355 | −11.093139648 |
| Compressed pair penalty | 0.843781307 | 0.843781352 |
| Pair gradient norm | 1.414213562 | 1.414213538 |
| Pair directional finite difference | −1.414213562 | −1.419067383 |

The independent mirror gradient uses central differences of step 10⁻⁵ Å on active coordinates. For the distance hinge use opposing unit vectors at the two endpoints. With $p=-g/\lVert g\rVert$ and $\epsilon=0.002$ Å, compute $[E(q+\epsilon p)-E(q-\epsilon p)]/(2\epsilon)$. One such step lowers the mirror energy to 70.674005867 and increases the compressed distance to 0.629812070 Å. The two local controls say nothing about diffusion trajectories, competing energies, resampling or final prediction quality.

## S5. Steering Configuration Qualification

Compare [direct L](../evidence/nucleic_acid/L/runtime_settings.json) with the [steering plan](../evidence/nucleic_acid/steering/runtime_settings.json) and the respective `settings.json` files. The scientific changes are the top-level `use_potentials` and the two nested `steering_args` fields `fk_steering` and `physical_guidance_update`, all false to true. Both retain `contact_guidance_update=true`, three configured particles, FK lambda 4, resampling interval 3 and 20 gradient steps. The contact flag alone establishes neither populated contacts nor active guidance. The fixed [entry point](https://github.com/jwohlwend/boltz/blob/cb04aeccdd480fd4db707f0bbafde538397fa2ac/src/boltz/main.py) connects the official option to these settings.

The 78 arrays came from prepared Windows validation exports, compared by key, shape, dtype and value. Public hashes cover C-order array bytes. They support inspection of the comparison without distributing complete feature packages. Configuration equality outside the three changes is limited to the compared scientific settings. Harness files also changed. Counts of passed tests include shared cases. These records cannot establish application by a loaded steering model.

## S6. Protected Pre-Load Termination

The [fixed limits](../evidence/nucleic_acid/steering/limits.json) specify Gate A before load, Gate B before prediction, a separate polling stop and a Job limit. At a gate, the smaller of available physical RAM and commit headroom must meet the threshold. The worker uses its own system reading. The last error identifies the load boundary, where a check precedes `LOAD_ENTER` and a recheck follows it. No load-entry event is present. The [control-flow index](../evidence/nucleic_acid/steering/source_order.csv) gives the relevant author-harness lines and digests.

| Relative seconds | Source | Evidence |
| ---: | --- | --- |
| 0.000 | Supervisor | First retained measurement |
| 0.032 | Supervisor | SUSPENDED and LOAD share a timestamp |
| 0.407 | Worker | CLAIMED |
| 8.891 | Supervisor | Last retained measurement |
| 9.000 | Worker | WORKER_EXCEPTION with pre-load denial |

Times subtract the first saved supervisor monotonic value from the two logs. They describe event recording, with no interpolation. The 60 supervisor rows labeled LOAD denote a monitoring stage. They do not document entry into the model API. A nominal 150 ms poll period yielded 61 intervals up to 156 ms, including a zero interval. The 33 low physical-RAM observations are consistent with the block. They cannot identify the exact values or which resource failed the worker's own check. The explicit policy exception named `MemoryError` is evidence of a preventive stop. There is no observed allocator failure or cap hit.

## S7. Evidence and Verification Boundaries

- **Custody.** The 52-item inventory includes five observed-only hashes (a historical deposit PDF, two sidecars and two protocol documents). The other 47 matched prior expected hashes. The environment inspection was supplied separately with its own sidecar. This resolved an earlier external reference. Its archive had no embedded manifest.
- **Partial source export.** Its included candidate manifest matched the full direct-L manifest. Only 26 entries were present in the partial copy, all matching, with 104 absent. External references in a separate terminal export are distinct from that partial-copy question.
- **Replay.** All 17 historical chemical CSV files matched their saved same-code replay. The H summary had one additional parent-archive hash in the original input inventory. The other summary content agreed. For direct L the summary matched. These observations concern custody, not independent experiments.
- **Numerical coverage.** V2 compares 1,511 H and 1,462 L rows. The 2,163 output-center, bond and angle rows plus 634 contacts, 44 inter-base distances, 68 plane residuals and 64 L input rows total 2,973. The other 94 rows (H 18 + 32, L 16 + 28) concern earlier residue and contact geometry kernels. Only historical same-code replay is documented for those. They are outside the public recalculation.
- **Tolerance.** V2 uses absolute 10⁻⁹ for the archived geometry and reference comparisons. Identity, sets and classes require agreement. V3 also checks against the archived independent float64 reference at 10⁻⁹. Separate comparisons with float32 allow 10⁻⁷ for bounds and single-pair quantities and 10⁻⁵ for the larger chiral sum and gradient norm. These limits reflect the different scales, accumulated rounding and measured precision deltas in S4. Directional checks use the original 3% relative criterion. The reported raw differences remain available.
- **Reading the register.** Each public object may have multiple source rows. Source identifiers are neutral aliases or repository-relative inputs. Archive and member hashes refer to those specific sources. New material without a prior archive uses N/A. The register itself is checked by the root manifest. The external ZIP digest protects the manifest. No file contains its own digest.
- **Public verification.** New code uses the same fixed maps and Gemmi reader family as the earlier independent arithmetic. Passing checks establish internal consistency with these inputs. They cannot authenticate absent originals, prove historical execution, replay all platform tests or provide independent peer review.

## S8. References

The [source register](REFERENCES.csv) records the scope of the frozen review. Its issue statuses refer to the review date. The following sources locate the technical claims.

1. [Boltz-2 paper](https://doi.org/10.1101/2025.06.14.659707), [fixed prediction documentation](https://github.com/jwohlwend/boltz/blob/v2.2.1/docs/prediction.md), [potential definitions](https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/model/potentials/potentials.py#L386-L422), [chiral term](https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/model/potentials/potentials.py#L553-L570), [schedules](https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/model/potentials/schedules.py) and [diffusion](https://github.com/jwohlwend/boltz/blob/v2.2.1/src/boltz/model/modules/diffusionv2.py). S4 evaluates selected existing terms.
2. [MODNAP](https://doi.org/10.1093/nar/gkag999), its [data repository](https://github.com/mcshanlab/Fu-et-al_MODNAP_2026) and [6ZW3](https://www.rcsb.org/structure/6ZW3). The entry contains the same CUGGGCGG / CCGCCUGG L pair with 0C, 0G and 0U. The deposited racemate contains both hands. The exact AF3 assembly, mapping and signs at these 64 centers were not verified. No model ranking follows.
3. [Issue 710](https://github.com/jwohlwend/boltz/issues/710) describes D-valine stereochemistry and backbone distortion in a cyclic hexapeptide under v2.2.0 on GPU. Related reports cover [modified-residue geometry](https://github.com/jwohlwend/boltz/issues/518), [CCD isoforms](https://github.com/jwohlwend/boltz/issues/589), [chirality](https://github.com/jwohlwend/boltz/issues/304) and [potential dtype](https://github.com/jwohlwend/boltz/issues/428). These are reports under different conditions.
4. [Issue 653](https://github.com/jwohlwend/boltz/issues/653), [issue 662](https://github.com/jwohlwend/boltz/issues/662) and [PR 670](https://github.com/jwohlwend/boltz/pull/670) address CPU distortion and mixed-precision behavior. A later main-branch device-specific autocast change cannot identify the cause here or prove inclusion in the fixed tag.
5. [RNA-Puzzles chemical checks](https://doi.org/10.1261/rna.078685.121), [CASP16 RNA assessment](https://doi.org/10.1002/prot.70052), [PoseBusters](https://doi.org/10.1039/D3SC04185A) and [stereochemical constraints](https://doi.org/10.1021/acsomega.5c07675) provide background on geometry assessment. The local diagnostics do not reproduce those benchmark protocols.
6. Microsoft [Job memory counters](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information) and [limit flags](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information). The API definitions leave the historical small-worker peak discrepancy unresolved.

