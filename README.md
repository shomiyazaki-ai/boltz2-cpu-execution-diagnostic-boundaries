# Boltz-2 CPU Execution and Diagnostic Boundaries: A Windows 11 Technical Record

**Sho Miyazaki** · Independent researcher, Tokyo, Japan  
**v1.1.0** · Candidate prepared 11 December 2026 (JST) · [Version history](CHANGELOG.md) · [Technical Supplement](docs/TECHNICAL_SUPPLEMENT.md) · [18 claims](data/claims.csv) · [Verification](verification/REPRODUCIBILITY.md)

## 1. At a Glance

Two 263-token CPU attempts stopped under memory monitoring. Two smaller nucleic-acid attempts returned coordinates, but each failed a different check. A fifth attempt stopped before model load. Together these records show why a prediction return, a complete set of output files and chemically usable coordinates require separate evidence.

| Fixed workload | Prediction and coordinates | Runtime output check | Subsequent assessment |
| --- | --- | --- | --- |
| November standard, 263 tokens | MEMORY_STOP, no recorded return or final structure | NOT_RUN | No coordinates to assess |
| November chunking enabled, 263 | MEMORY_STOP, no recorded return or final structure | NOT_RUN | No coordinates to assess |
| H_OH hybrid, 18 | Returned, [CIF](data/nucleic_acid/H/prediction.cif) | FAIL, five files under a three-file contract | Limited local chemical checks passed |
| Direct L-RNA, 16 | Returned, [CIF](data/nucleic_acid/L/prediction.cif) | File completeness PASS, chemistry FAIL | All 64 evaluated sugar signs inverted |
| L-RNA steering, 16 | BLOCKED before load, no prediction | Unreached | Steering effect and inference demand unevaluated |

Both saved prediction runs retain `REAL_OUTPUT_QC_FAILED`. Their coordinates are provided for diagnostic inspection. **Do not treat either file as a validated structure.** The historical NO-GO and STOP apply to the November campaign.

## 2. Research Scope and Technical Questions

In November, could the standard path or a local adapter selecting official chunking branches finish one MPC2–MPC1L prediction? Could synthetic tracing and small Windows workers justify model-stage diagnostics? The target comprised MPC2 (O95563, A) and MPC1L (P0DKB6, B). The [separate structural comparison](https://doi.org/10.5281/zenodo.23910491) used a fixed Atlas v2.1.1 prediction. It contributes no predicted structure to these v2.2.1 runs.

In December, which stages did two fixed nucleic-acid inputs reach? Did saved coordinates retain expected local geometry? Did the existing potential cover the affected atoms, and did a protected run reach sampling? The cases differ in chemistry, inputs and execution controls. They are individual observations without matched controls or a seed cohort.

[MODNAP](https://doi.org/10.1093/nar/gkag999) includes an AlphaFold 3 evaluation of [6ZW3](https://www.rcsb.org/structure/6ZW3), a racemic entry containing the same L sequences and component codes. Exact input assembly equivalence remains unverified. [Boltz issue 710](https://github.com/jwohlwend/boltz/issues/710) reports a related stereochemical problem in a cyclic peptide. These precedents motivate explicit chemical checks. Neither establishes a common cause or a performance comparison. [Supplement S8](docs/TECHNICAL_SUPPLEMENT.md#s8-references) describes the reference scope.

## 3. Principal Findings

### November execution record

**Table 1. Saved outcomes of the two November attempts.** Gate B is a separate post-load report snapshot. The terminal numbers are the last saved polling observations. [Full table](data/execution_summary.csv)

| Metric | Standard | Chunking enabled |
| --- | ---: | ---: |
| Monitor samples | 271 | 305 |
| Gate B commit headroom (GiB) | 5.39557 | 5.25733 |
| Terminal commit headroom (GiB) | 0.45690 | 0.38760 |
| Terminal available physical RAM (GiB) | 2.22477 | 1.87646 |
| Terminal process-tree RSS (MiB) | 8515.270 | 8678.559 |
| Terminal process-tree Private Bytes (MiB) | 10881.168 | 10875.980 |
| Last sample elapsed time (s) | 46.750 | 53.000 |
| Outcome | MEMORY_STOP | MEMORY_STOP |
| Recorded final structure or confidence | None | None |

Both reports have `prediction_success=false`, no `TRAINER_PREDICT_RETURNED` event and output QC `NOT_RUN`. The [standard QC record](evidence/cpu_run_records/standard_output_qc.json) gives `NO_SUCCESSFUL_PREDICT_RETURN`. The archive supports this conclusion from retained files. It cannot establish a complete census of the original computer.

![Figure 1. November execution, isolated checks and STOP decision](figures/figure1_evidence_boundary.png)

**Figure 1.** The November [evidence map](figures/figure1_states.json) separates real attempts from operator checks, synthetic tracing and small workers. None identifies a limiting allocation. The original diagnostic decision stands.

### December outputs

![Figure 3. Five fixed attempts classified by stage](figures/figure3_outcomes.png)

**Figure 3.** Each row represents one attempt. The contract column concerns technical file completeness. The H_OH chemical assessment was retrospective. [Outcome table](data/campaign_outcomes.csv)

| Measurement | H_OH | Direct L |
| --- | ---: | ---: |
| Tokens / heavy atoms | 18 / 374 | 16 / 344 |
| Expected sugar signs, fixed and runtime references separately | 63/63 each | 64/64 each |
| Expected signs in output | 63/63 | 0/64 |
| Shortest evaluated bond (Å) | 1.210963 | 0.626991 |
| Saved complex pLDDT × 100 | 98.59 | 87.44 |
| Saved pTM / ipTM | 0.164903 / 0.136663 | 0.106275 / 0.074613 |

**H_OH.** The shortest bond was B2 C2–O2. All 16 O3′–P links fell within the fixed 1.3–1.9 Å criterion. The 22 specified inter-base distances spanned 2.731441–3.077450 Å. Only 6/18 residues had an exact-name component bond table available, and 74 pairs separated by three bonds showed overlap above 0.4 Å. This supports limited post-hoc qualification of the measured local features. Full chemistry, assembly and predictive accuracy remain undetermined.

**Direct L.** All 64 nondegenerate signs were opposite to the L input convention. All 64 agreed with a fixed D-type input fixture. No D prediction was made. Chain N residue 1 (N1) had a P–OP2 distance of **0.6269911377 Å**. M1 P–OP1 measured 1.239716 Å and M1 OP1–P–OP2 measured 66.611391°. These findings exclude the output from chemical use in this assessment despite its reported confidence. The signs describe ordered neighbors. They cannot assign universal R/S labels.

![Figure 4. Sign agreement and actual versus artificial N1 distances](figures/figure4_chemistry.png)

**Figure 4.** Panel A counts ordered signs. Panel B shows the actual prediction and a separately compressed artificial control on distinct rows. The interval belongs to the mapped Boltz-2 potential. [Numerical landmarks](data/chemical_landmarks.csv) · [Definitions and controls](docs/TECHNICAL_SUPPLEMENT.md#s3-coordinate-level-chemical-assessment)

## 4. Frozen Environment and Inputs

**November.** Personal Windows 11 computer, CPU only, approximately 16 GiB RAM. The [frozen environment](data/frozen_environment.json) and [two configurations](evidence/cpu_run_records) identify the run conditions.

| Setting | November values |
| --- | --- |
| Model / precision / seed / threads | Boltz-2 v2.2.1 / `32-true` / 101 / 4 |
| Recycles / sampling steps / samples / step scale | 3 / 200 / 1 / 1.5 |
| Original MSA rows, A / B | 8,116 / 7,149 before parsing and deduplication |
| Per-chain preprocessing cap | 4,096 |
| Combined prediction dataset | 6,634 × 263, including 2,539 fully paired rows |
| Step 4 environment observation | Python 3.10.11, PyTorch 2.14.1+cpu |

The [MSA rescue](evidence/cpu_run_records/msa_rescue_qc.json) and [dataset inspection](evidence/cpu_run_records/msa_dataset_qc.json) use different denominators. A synthetic cap scan cannot replace the real dataset observation.

**December.** The Windows CPU settings below describe the prepared configurations. In particular, the blocked steering case has no effective model settings readback.

| Parameter | H_OH | Direct L and L steering |
| --- | --- | --- |
| Input | [A RNA GAAGAAGAG, B DNA CTCTTCTTC](data/nucleic_acid/H/input.yaml) | [M CUGGGCGG, N CCGCCUGG](data/nucleic_acid/L/input.yaml) |
| CCD substitutions | A1 GMP, B1 MCY, B9 5CM | All positions use 0C, 0G or 0U |
| Seed / intra-op / inter-op / precision | 42 / 2 / 1 / `32-true` | Same |
| Recycles / steps / samples / step scale | 3 / 200 / 1 / 1.5 | Same |
| Job limit / Gate A / Gate B / runtime stop (GiB) | 6 / 9 / 4 / 2 | Same |

The expected [checkpoint SHA-256](evidence/cpu_run_records/checkpoint_metadata.json) is `090e82ac8c92f5e943fa1b39e7410a44027bea7243c0bbb3caa67a77fc1428e1`. No checkpoint bytes are included or rehashed. The [v2.2.1 commit](https://github.com/jwohlwend/boltz/commit/cb04aeccdd480fd4db707f0bbafde538397fa2ac) comparison covered 16 archived source blobs and four additional historical hash matches. It cannot establish the full installation, imports or dtype of every operation. [Source identities](docs/SOURCE_IDENTITY.csv)

## 5. CPU Execution and Memory Observations

### November polling

The [supervisor rule](evidence/isolated_operator_tests/memory_stop_rule_excerpt.json) requested STOP when available RAM or system commit headroom fell below 2 GiB. Both reports say `memory_guard_os_hard_limit=false`. Earlier saved commit values were at least 2 GiB. The preceding observations were 2.12656 GiB at 46.562 s and 2.01932 GiB at 52.813 s. Each terminal sample is the first observed commit breach. Only the chunking attempt also had terminal physical RAM below 2 GiB.

![Figure 2. Sampled November system commit headroom](figures/figure2_commit_headroom.png)

**Figure 2.** The two panels show all [576 samples](data/memory_samples_curated.csv), including load and prediction periods, with common axes. Open circles mark last samples. No interpolation, peak reconstruction or exact stop time is implied.

The first `GATE_B_PASS` monitor values were 5.39563 and 5.25620 GiB. The supervisor used separate snapshots for approval, which account for the distinct Table 1 values. The [standard](evidence/cpu_run_records/standard_report.json) and [chunking](evidence/cpu_run_records/chunking_report.json) timestamps document report times. Neither report confirms an allocator out-of-memory exception.

### December Job accounting

| Job record | Limit (bytes) | Peak Job memory (bytes) | Final active / terminated by limit |
| --- | ---: | ---: | ---: |
| [H_OH](data/nucleic_acid/H/run_summary.json) | 6,442,450,944 | 5,726,195,712 | 0 / 0 |
| [Direct L](data/nucleic_acid/L/run_summary.json) | 6,442,450,944 | 5,725,646,848 | 0 / 0 |
| [L steering](data/nucleic_acid/steering/run_summary.json) | 6,442,450,944 | 459,288,576 | 0 / 0 |

RSS counts resident pages. Private Bytes measures process-private committed memory. Job accounting covers committed memory for the Job. System headroom also reflects other activity. These quantities and workloads cannot support a cross-campaign estimate of memory savings.

![Figure 5. Supervisor RAM, commit headroom and logged worker exception](figures/figure5_preload.png)

**Figure 5.** In [62 steering supervisor records](data/nucleic_acid/steering/memory_relative.json), 33 available-RAM observations and zero commit-headroom observations fell below 9 GiB. Minimum and last available RAM were 8.883259 and 8.887039 GiB. The largest interval was 156 ms. The dotted line marks the [logged exception](data/nucleic_acid/steering/worker_events.json). The worker's own deciding sample was never retained. The Job peak covers only the period reached before load.

## 6. Official Chunking and Isolated Tests

The November adapter selected existing Transition hidden chunk 32 and OuterProductMean projected chunk 4. Application preceded checkpoint load. Actual entry into the patched MSA boundary during the real attempt was untraced. [Source fingerprints](docs/SOURCE_PROVENANCE.md)

**Table 2. Scope of November checks.** The [evidence-level table](data/table2_verification_levels.csv) and [operator summary](data/isolated_test_summary.csv) distinguish real attempts, isolated tests and diagnostics. Sixteen Step 3 child records completed. Standard controls reached 1,536 × 263. Only chunked cases tested 3,072 × 263 and 6,634 × 263. The aggregate monitor followed the launcher. Child end RSS may reflect allocator retention and provides no peak measurement.

Step 3 zero outputs follow final-projection initialization. Step 4 used nonzero test-only weights without a checkpoint. [Six comparisons](evidence/isolated_operator_tests/step4_results.json) recorded equal shapes, finite values, unchanged RNG states and allclose at absolute and relative tolerances of 10⁻⁵. Three probes covered 64, 263 and 385 tokens. Retained flags cannot substitute for the missing tensors or demonstrate whole-model equivalence.

### Target-specific potential checks

The existing `ChiralAtomPotential` covered all 64 mapped centers. All 64 reference constraints were satisfied. All 64 artificial-mirror and all 64 post-hoc output constraints were violated. Independent reference and mirror penalties were 0 and 70.696166. For N1 P–OP2, zero-based feature indices **175 and 177**, raw bounds 1.680874–1.700874 Å gave an effective interval of **1.470765–1.913484 Å**. This interval describes that potential only.

The isolated negative gradient increased the artificial 0.626984 Å separation to 0.629812 Å in a small test displacement. [Linux](evidence/nucleic_acid/potential_linux.json) and [Windows](evidence/nucleic_acid/potential_windows.json) each recorded 60/60 non-inference cases without failures. The independent calculation tests selected energies and directions. It leaves the platform suites and full sampling unexecuted. [Equations and finite differences](docs/TECHNICAL_SUPPLEMENT.md#s4-target-specific-potential-diagnostics)

## 7. Diagnostic Instrumentation and Windows Job Tests

The [synthetic trace](evidence/diagnostic_tests/synthetic_events.jsonl) has 26 events, balanced calls, four MSA and four Pairformer entries and `TRACE_COMPLETE`. An exception produced `TRACE_INCOMPLETE`. The abrupt trace contains one unmatched entry. These synthetic event contracts reveal no real-model timing.

In [final S3 v1.2](evidence/diagnostic_tests/s3_final_summary.json), the Windows Job tests confirmed membership before resume and read back a 100,663,296-byte (96 MiB) limit. Normal and unlimited controls ended `NORMAL_COMPLETE` with exit 0. Over-limit and injected exceptions ended `MEMORY_ERROR_OBSERVED`/42 and `WORKER_EXCEPTION`/1. After parent termination the record reports child cleanup and controller exit 1. The over-limit peak counter read 101,978,112 bytes, above the configured value. That discrepancy remains unresolved. [Case evidence](evidence/diagnostic_tests/s3_final) · [Summary](data/diagnostic_test_summary.csv)

For H_OH the original [file check](evidence/nucleic_acid/H/runtime_qc.json) rejected two extra matrices. The [three-file replay](evidence/nucleic_acid/H/core_replay.json) passed on its smaller input. Subsequent coordinate checks provide a separate, limited assessment. For direct L, [technical completeness passed and chemistry failed](evidence/nucleic_acid/L/runtime_qc.json).

The steering candidate enabled `use_potentials`, `fk_steering` and `physical_guidance_update`. Contact guidance was enabled in both L configurations. All [78 prepared arrays](evidence/nucleic_acid/steering/feature_comparison.csv) matched across the two validation exports. Final non-inference Windows records show [176/176](evidence/nucleic_acid/H/windows_validation.json), [192/192](evidence/nucleic_acid/L/windows_validation.json) and [199/199](evidence/nucleic_acid/steering/windows_validation.json) passes for H_OH, L and steering. They count registered tests.

The real steering attempt was consumed. `CLAIMED` was followed by `WORKER_EXCEPTION` with `PILOT_GATE_A_DENIED_BEFORE_LOAD` and no `LOAD_ENTER`. The [source order](evidence/nucleic_acid/steering/source_order.csv) and [terminal error](evidence/nucleic_acid/steering/exception.json) support preventive denial. Neither model load nor prediction was observed.

## 8. Evidence, Provenance, and Verification

**Table 3. Claim routes.** The [November table](data/table3_claim_evidence_crosswalk.csv) retains CD01–CD10. The [integrated crosswalk](data/claims.csv) links each of the 18 claims to public evidence and limits.

| Claims | Direct evidence | Independent work possible here |
| --- | --- | --- |
| CD01–CD04 | [CPU records](evidence/cpu_run_records) | Reconcile outcomes, denominators and sampled metrics |
| CD05–CD06 | [Isolated checks](evidence/isolated_operator_tests) | Inspect child summaries, flags and probes |
| CD07–CD10 | [Diagnostic tests](evidence/diagnostic_tests), [decisions](evidence/stop_decisions) | Reconstruct saved event and exit contradictions |
| NA01–NA03 | [Outputs and atom mappings](data/nucleic_acid), [checks](evidence/nucleic_acid) | Recompute 2,973 rows and D-fixture signs |
| NA04–NA05 | [Constraint features](data/nucleic_acid/L/potential_arrays.json), [reference values](data/potential_reference.json) | Map centers and bounds, optionally calculate penalties and slopes |
| NA06–NA08 | [Configuration evidence](evidence/nucleic_acid/steering), [events and samples](data/nucleic_acid/steering) | Compare settings and recorded hashes, recount samples and identify the last reached stage |

The [November records](docs/EVIDENCE_MANIFEST.csv) and the reproducibility fields in the frozen environment file describe v1.0.0. The six small prediction NPZs are specific to the added cases. The [provenance register](docs/PUBLIC_PROVENANCE.csv) distinguishes original bytes from extracts and generated material. Of 52 earlier input items, 47 had expected hashes and five had only observed hashes. A later H_OH export matched the original three files byte for byte. The recovered PAE and PDE lack independent contemporaneous hashes. A partial source export, a parent-hash difference and the separate environment record are explained in [Supplement S7](docs/TECHNICAL_SUPPLEMENT.md#s7-evidence-and-verification-boundaries).

## 9. Failed and Superseded Checks

Step 6 recorded normal PASS alongside child exit 1. Earlier S3 normal and unlimited PASS labels coexist with `WORKER_EXCEPTION` and exit 0. The final S3 observations supersede only the affected normal-path claim. Original labels and contradictory observations remain available in the [correction history](docs/SUPERSEDED_CHECKS.md).

The H_OH runtime chemistry field stays `NOT_ASSESSED`. The reduced replay, later recovery and post-hoc checks do not erase the contract failure. Direct L remains chemically ineligible. Historical `science_review=PENDING` fields describe the time of capture. The steering block records a protective decision, with no evidence of a model OOM, Job-limit termination or ineffective steering.

## 10. Limitations, NO-GO, and STOP

The [B1 NO-GO and research STOP](evidence/stop_decisions/b1_decision.json) closed the November 263-token diagnostic campaign. Real-model stage diagnostics remained **NOT RUN**. The two later returns leave that decision intact. No further real-model attempts remain in these campaigns.

These fixed observations cannot determine a general success rate, minimum RAM, safe cap, limiting operation, whole-model memory reduction or numerical parity. They establish neither complete chemical validity nor structural accuracy. The L sign reversal has no identified causal mechanism. CPU or precision causation remains unproven. The exact worker gate sample is missing. Steering efficacy and inference cost remain unknown. Verification uses archived data and does not reproduce inference.

## 11. Repository Contents and Reproducibility

Start with [methods and references](docs/TECHNICAL_SUPPLEMENT.md), [verification instructions](verification/REPRODUCIBILITY.md) and [figure captions](figures/CAPTIONS.md). The `data` tree holds tables, coordinates and mapped arrays. The `evidence` tree holds historical records and selected fields. [SHA256SUMS.txt](SHA256SUMS.txt) covers every other distribution file.

**V0** is inspection. **V1** needs only standard Python. **V2** recalculates coordinate geometry with Gemmi and NumPy. Optional **V3** also evaluates selected non-inference controls. Run from the extracted root with new output paths outside it.

```shell
python -B verification/verify_record.py
python -B verification/recompute.py --output-dir ../coordinate-check
python -B verification/recompute.py --v3 --output-dir ../potential-check
```

No network, weights, GPU or Boltz installation is needed for these checks once dependencies are installed. The [coverage table](data/coordinate_coverage.csv) separates 94 prior same-code replay rows from the independent 2,973. The public code does not recalculate those 94 rows.

## 12. Rights, AI Disclosure, and Citation

No specific funding was received for this independent study. The author declares no competing interests. The work used a personal computer and represents independent work by the author.

[License scope](LICENSE_SCOPE.md) assigns CC BY 4.0 to author prose, figures and curation, including generated coordinates within the author's rights, and MIT to author code. [Source terms](docs/RIGHTS_AND_ATTRIBUTION.md) remain applicable. AI assisted with planning, coding, interpretation, editing, figures and production checks. The author retains responsibility. [Disclosure](docs/AI_DISCLOSURE.md)

Cite Sho Miyazaki, *Boltz-2 CPU Execution and Diagnostic Boundaries: A Windows 11 Technical Record*, v1.1.0, with the version DOI shown on its published record when available. At preparation, the new version DOI, tag, commit and tree were unassigned. [Citation file](CITATION.cff) · [Repository](https://github.com/shomiyazaki-ai/boltz2-cpu-execution-diagnostic-boundaries) · [All versions](https://doi.org/10.5281/zenodo.23934897) · [Historical v1.0.0](https://doi.org/10.5281/zenodo.23934898)

