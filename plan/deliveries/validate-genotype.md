# Delivery: validate-genotype (round 6)

Branch `obj/validate-genotype` from `finalized` cd32a368 (contract, harness, core, surfaces-base, tables, reference,
space, docs, comparisons and xref landed, amendments r1-r5 applied). The package converts the `validate` stage
(`tahoemap/validate.py`, VERSION 10, CONTRACT 2.0.0) and adds the `genotype` part of the `xref` stage
(`tahoemap/xref_parts/genotype.py`, PART_VERSION 1, CONTRACT 2.0.0, order 3), with its schema part, flag registry
part, surface part (dossier sections X4, X8, X9, X10, X11), two rules tests, plant declarations, retire file and
docs. Every number below was measured with `TAHOEMAP_TEST_MEMORY_GB=6`, seed 0, from the worktree root, on the
shared 4-CPU 15-GB machine (the other builder running vault at the same time); logs are under the work folder W
named in `plan/notes/validate-genotype.md`.

## 1. Files

Changed (2): `tahoemap/validate.py` (rewritten: 3,157 lines at e1e107c -> 2,550 after the fix step),
`tests/test_validate_rules.py` (rewritten: 1,232 lines). Created: `xref_parts/genotype.py` 1,286,
`schema_parts/validate_genotype.py` 1,091, `surface_parts/validate_genotype.py` 205, `tests/test_xref_genotype.py` 625,
`tests/synth_plants/validate_genotype.py` 66, `data/flags/validate_genotype.json` 352, `docs/flags/validate-genotype.md`
209, `docs/validation.md` 1,632, `tests/retire/validate-genotype.txt` 19 lines.
Created (9): `tahoemap/xref_parts/genotype.py`, `tahoemap/schema_parts/validate_genotype.py`,
`tahoemap/surface_parts/validate_genotype.py`, `tahoemap/data/flags/validate_genotype.json`,
`docs/flags/validate-genotype.md`, `docs/validation.md`, `tests/test_xref_genotype.py`,
`tests/retire/validate-genotype.txt`, `tests/synth_plants/validate_genotype.py`.
Deleted: none.
This is the owned list of `plan/spec/packages.json` exactly. Plan files: `plan/notes/validate-genotype.md`, this
delivery, `plan/reviews/validate-genotype.md` (the review with the builder's answers), `plan/requests/validate-genotype--2.md`,
`--3.md`, `--5.md`, `--6.md`, `--7.md`, `--8.md`, `--9.md`, `--final.md` (`--1` and `--4` were applied as spec input before
round 1).

## 2. Spec items and how each was done

| item | done in | test |
|---|---|---|
| 1.1, 1.2 inputs (every input through `common` readers or `xref_registry.read`; a missing optional input recorded, a missing required one raised) | `validate.INPUTS`, `genotype.INPUTS`, `_xread`, `_Info.miss` | `inputs_missing_recorded`, `test_contract::xref_uses` |
| 1.3 interfaces (`run_stage`, `need`, `collect_lists`, `auroc`, `list_stats`, `pair_stats`, `map_mixing`, `line_auroc_test`; `locate_metadata`, `join_lines`, `change_codon`, `definitions`, `units`, `pseudo_units`, `run_part`, `need_part`) | both modules | the checks named per item below |
| 1.4 parameters (20 validate, 8 genotype as `Param`; `JACCARD_CO`, `PERMS`, `Q_CUT`, `min_active` read from the producing stage's info) | `schema_parts/validate_genotype.py` `PARAMS`, `validate.run_stage`, `genotype.read_parameters` | `test_contract::one_definition`, `metrics_cuts` |
| 1.5 options (`--with-suite-lists`; `--truth` redeclared with `result = ()`, `recorded = ()`) | `schema_parts/validate_genotype.py` `OPTIONS` | `test_contract::cli` |
| 2.1 conventions (entity and axis `vlist`, `vclass`, `organ`, `geno_unit`, `geno_def`; `members_digest`; roles; NaN counts; `log10_q` only; `k_of_n`) | schema part `AXES`, `ENTITIES`; `validate._digest`, `_Info` | `list_collection`, `metrics_cuts`, `report_marks` |
| 2.2 list collection (every list of every source, no minimum size, duplicates counted) | `validate.collect_lists` | `list_collection`, `vlist_order_label_free` |
| 2.3 background and random-set null (label-free seeds, ties 1/2) | `validate.background`, `null_aurocs`, `auroc` | `background_seeds`, `auroc_ties` |
| 2.4 `sets.parquet` | `validate.sets_table` | `top_dd_ties`, `nan_vectors_left_out`, `row_counts` |
| 2.5 list x drug-dose arrays and the cell-cycle share | `validate.set_dd_arrays`, `cc_share` | `set_dd_means_chunks`, `cc_share_formula` |
| 2.6 `set_pairs.parquet` from per-list sums (no cross-cosine block held) | `validate.set_pairs` | `pair_sums_equal_direct` |
| 2.7 `listed_pairs.parquet` (suite) with the distribution statistics and map mixing | `validate.listed_pairs`, `pair_stats`, `map_mixing` | `map_mixing_ties` |
| 2.8 `enrichment.parquet` (every unit x list with overlap >= 1, BH over all entries, read-sharing groups) | `validate.enrichment`, `_union_groups` | `enrichment_rows` |
| 2.9 `arm_gene_list_cos.parquet` (rows through the column temporaries `validation/_tmp/arm_gene_list_cos/`) | `validate.arm_gene_list_cos`, `_ColTemps`, `_arm_unit_rows` | `arm_rows_blocks`, `phase_memory`, `need_counts`, `dossier_sections` |
| 2.10 `modules.csv` and `module_organs.parquet` (no label columns; best list per source; lineage counts; chrY) | `validate.modules_table`, `module_organs` | `modules_no_labels`, `lineage_numbers` |
| 2.11 `unit_list_tests.parquet` (genotype units x lists, two BH families) | `validate.unit_list_tests` | `row_counts`, `test_xref_genotype::families` |
| 2.12 classes, module x class, drug-class check | `validate.classes_table`, `module_classes`, `drug_class_check` | `module_classes_every_class`, `drug_class_check_pairs`, `planted_classes` |
| 2.13 `line_controls.parquet` (suite; recorded line groups only, exact or Monte Carlo p) | `validate.line_controls`, `_control_groups`, `line_auroc_test` | `line_auroc_exact` |
| 2.14 `metrics.json` ({cut, k, n} objects) | `validate.metrics_record` | `metrics_cuts` |
| 2.15 `report.md` (sections 1-10, Design facts, Files; xref and flag marks; section 9 every value of `comparisons/controls.json` and of the four count records of `comparisons/info.json`) | `validate.write_report`, `report_flag_cells`, `_json_leaves` | `report_marks`, `report_order`, `report_neighbour_section`, `report_comparisons_complete` |
| 2.16 `info.json`, generated `README.md` | `validate.run_stage`, `schema.readme` | `test_contract::schema_complete` |
| 2.17 validate flags (V1-V4) | `validate.flag_modules`, `flag_list_dd`, `copy_flag_ids`, `write_flag_columns` | `cc_share_formula`, `lineage_numbers`, `test_inert` |
| 2.18 legacy units (8 files, e1e107c header, zero rows) | `validate.write_legacy_units`, schema part `LEGACY_HEADERS` | `legacy_units_header_only`, `test_contract::legacy_units` |
| 3.1 locating the metadata (both separators, re-rooting, normcase/realpath, statuses) | `genotype.locate_metadata`, `read_metadata` | `locate_paths` |
| 3.2 records and the line join (every row, fields as recorded, `line_metadata_join`) | `genotype.records_table`, `join_lines` | `records_verbatim` |
| 3.3 lines and organs (organ code by smallest line key) | `genotype.lines_table` | `lines_no_record`, `organ_tables` |
| 3.4 definitions (8 kinds, codon rule, co-occurrence, token shares, heavy lines) | `genotype.definitions`, `change_codon`, `cooccurrence`, `phi`, `phi_vec`, `token_shares` | `definitions_all_values`, `definition_order_label_free`, `cooccurrence_values` |
| 3.5 units and pseudo units | `genotype.units`, `pseudo_units`, `_cset_jaccard` | `pseudo_units`, `test_groups_rows` |
| 3.6 test arrays through `comparisons.test_groups` (plain and organ-stratified), q per family | `genotype._run_tests`, `_scatter`, `_q_families` | `test_groups_rows`, `families` |
| 3.7 organ tables and `cset_records` | `genotype.organ_groups`, `organ_group_rows`, `_chi2`, `cset_records`, `organ_dd`, `mann_whitney` | `organ_tables`, `cset_records` |
| 3.8 part info and README | `genotype.run_part` (`info_base` / `info_finish`), `schema.readme("xref")` | `test_contract::schema_complete` |
| 3.9 genotype flags (G1-G5) | `genotype.flag_lines`, `flag_units`, `flag_definitions`, `write_flag_columns` | `heavy_lines_flag`, `cooccurrence_values` |
| 4.1-4.3 memory and disk | `validate.need`, `_holds`, `_count_rows`, `genotype.need_part` (phase T reads comparisons' phase E from `comparisons.need`) | `need_formula`, `need_counts`, `need_raises`, `phase_memory`, `q_family_memory`; section 7 |
| 5 Windows hazards | `_load` (map closed after each read), `common.open_array(blocks=True)`, `common.write_table` / `write_json` / `tl.write_text_atomic`, `locate_metadata` normcase | `test_windows` blocks, `set_dd_means_chunks` |
| 6 flags (9 entries, thresholds only in the registry) | `tahoemap/data/flags/validate_genotype.json`, `docs/flags/validate-genotype.md` | `test_contract::flags_registry`, `flags_doc`, `ft_scan` |
| 7 analysis description | `docs/validation.md` (the spec's paragraphs, then the generated README sections) | `test_contract::numeric_clean` |
| 8.5 retired blocks (17 entries) | `tests/retire/validate-genotype.txt` | `run_tests` statuses |
| 9.3 surface part (X4, X8, X9, X10, X11) | `tahoemap/surface_parts/validate_genotype.py` | `dossier_sections` |

## 3. Contract parts added

- `tahoemap/schema_parts/validate_genotype.py`: 5 axes (`vlist`, `vclass`, `organ`, `geno_unit`, `geno_def`, each
  sized `rows:<its key table>`), 5 entities (the same names; `geno_def` with tie column `def_tie`), 86 FileSpecs
  (17 of the validate stage, 8 header-only legacy units of 2.18, 61 of `xref/genotype/`: 9 tables and sidecars plus
  the 82 test arrays of 3.6), 38 `Param` records (29 validate, 9 genotype; the fix step added ARM_BLOCK_ROWS, ARM_GROUP_ROWS,
  ARM_BLOCK_BYTES, ARM_GROUP_BYTES, ARM_FILE_ROW_BYTES, X_ROWS_PER_TOKEN, ENR_CELL_BYTES, ENR_ROW_BYTES,
  ENR_TABLE_ROW_BYTES, ULT_CELL_BYTES and Q_BH_BYTES), 1 `Option` (`--truth` redeclared,
  `result = ()`, `recorded = ()`), 1 `XrefPart` (`genotype`, order 3), 3 `XrefUse` records
  (`tahoemap.xref_parts.genotype`, `tahoemap.validate`, `tahoemap.surface_parts.validate_genotype`), 2 `LabelRule`
  records (`line_metadata_join`, `line_name_exact`), `FLAG_UNIT_WRITERS` (5 functions) and `SOURCE_IDENTIFIERS`
  (the six metadata column names, the suite rule name `driver_change` and the four e1e107c legacy-file names).
- `tahoemap/data/flags/validate_genotype.json` (part name `validate-genotype`): the 9 entries of section 6 (V1-V4
  at levels `module` and `vlist, dd`, stage validate; G1-G5 at levels `line`, `geno_unit`, `geno_def`, stage xref,
  written under `xref/genotype/flags/`), with `docs/flags/validate-genotype.md` generated by
  `flags.doc_markdown("validate-genotype")`.
- `tahoemap/surface_parts/validate_genotype.py`: `SECTIONS` for X4, X8, X9, X10, X11.
- `tests/retire/validate-genotype.txt`: 17 entries (13 `checks` blocks, 3 `test_fix_back` blocks,
  `test_surfaces::validation_full_checks`, `test_explorer::t_drivers`), every one with a replacement check of this
  package's tests.
- `tests/synth_plants/validate_genotype.py`: 4 plant declarations (no hook touches cells; the truth section
  `plants.validate_genotype` names the KRAS codon-12 lines and drug-doses, the lines without a TP53 record and the
  translation-inhibitor doses, the glucocorticoid class and its tokens, and the two published cell-cycle lists).

## 4. Deprecated names and legacy units kept

- `validate.DEPRECATED`: `README` (explorer-app), `TL_WORDS`, `DRIVER_MIN_Z`, `LINEAGE_MAX_SHARE` (harness: the
  legacy check blocks) and `class_plural`, `_read_sharing_words`, `_um`, `_enrichment_table` (harness: the names the
  blocks retired by `tests/retire/validate-genotype.txt` call; contract 7.2 keeps them importable until the harness
  deletes those blocks with request `validate-genotype--2`). The four retired calls raise `NotImplementedError`
  naming the retire entry: a retired block never runs, and computing a module label again would break A5.
- Legacy units (contract 7.2 (b), CV3): the 8 e1e107c files of 2.18 with their e1e107c header and zero rows
  (`validation/control_sets.csv` 25 columns, `opposite_pairs.csv` 23, `module_enrichment.csv` 13,
  `module_labels.csv` 43, `drug_moa.csv` 11, `novel_edges.csv` 27, `novel_members.csv` 17, `line_controls.csv` 15;
  the headers are copied from the e1e107c stage run of the same fixture, see W/legacy). Their readers (vault, map,
  lookups, explorer) run on them in every fixture run. `validate-genotype--final` deletes them in round 9.

## 5. Test results

All on the seed-0 fixture of `tests/run_tests.py` with every plug-in (the four plant declarations of this package
included), `TAHOEMAP_TEST_MEMORY_GB=6`, on the shared machine (load 10-20 with the other builder's vault runs).

- Fix step (review answered, section 12): `python3 tests/run_tests.py --seed 0` (15:15-16:45 under load, head
  f06c8914 code; the own test files as they stood at its end): **318 PASS, 10 FAIL, 211 SKIP, 0 WARN, 15 LEGACY,
  3 RETIRED, 0 RETIRED_PENDING**; `test_validate_rules` 35 PASS, `test_xref_genotype` 17 PASS + `planted_genotype`
  (rule-caused). Of the 10 FAILs, `test_xref::stage_memory` was this package's (the delivery had it as pre-existing):
  need_part listed the part's tables, JSON files and flag units under a descriptive key that matched no file, so
  "outputs not covered by need()"; fixed after the run (02ad7d63: tables, JSON and flag globs; validate's own
  "other files" key likewise) and rerun standalone: PASS (peak 0.329 GB against need 0.557 GB, disk 0.077 against
  0.082 GB, problems none); `test_validate_rules::need_covers_outputs` checks it. The other 9: the 8 pre-existing
  ones of `finalized` listed below and `planted_genotype`. `python3 tests/test_contract.py --static` (fix step):
  30 checks, PASS 18, FAIL 1 (`deprecated_unused`, pre-existing), LEGACY 11.
- Delivered (before the fix step): `python3 tests/test_contract.py --static` (rerun after every fix, 08:36): 30 checks, PASS 18, FAIL 1, LEGACY 11. The FAIL is `deprecated_unused` (`tahoemap.cli` / `surfaces` use names deprecated by core and contract:
  requests `core--final`, `contract--final`; the same on `finalized`). `ft_scan`, `flags_registry`, `flags_doc`,
  `schema`, `xref_uses`, `retire_entries`, `keys`, `cli`, `one_definition` PASS; `imports_resolve` LEGACY
  (`tahoemap/review/tools.py:701` only, vault's to delete).
- Delivered: `python3 tests/run_tests.py --seed 0` (61 min, HEAD 2e31df22, clean tree): 310 PASS, 10 FAIL, 211 SKIP,
  0 WARN, 15 LEGACY, 3 RETIRED, 0 RETIRED_PENDING. `test_validate_rules` 30 PASS / 0 FAIL, `test_xref_genotype` 14 PASS /
  1 FAIL (`planted_genotype`, rule-caused, below), `test_contract` 24 PASS / 4 FAIL / 15 LEGACY / 1 SKIP,
  `test_surfaces_rules` 16 PASS, `test_harness` 19 PASS / 2 SKIP, `test_xref` 36 PASS / 1 FAIL. The 17 retired blocks
  of this package report RETIRED with their replacements (the three RETIRED rows are the blocks of other packages that
  the runner reports; this package's entries are counted inside the files they retire). The other 9 FAILs are
  pre-existing on `finalized`: `run_tests::pipeline`, `test_export::explorer_command_line`,
  `test_contract::schema_complete` (1,518 of its 1,520 problems are `explorer.tmp/**`),
  `test_contract::lists_off_on` (1 problem: "stages without a stamp: ['explorer']"),
  `lists_off_on:with_suite_lists`, `test_comparisons::legacy_without_direction` (all: the explorer stops at step D,
  request `tables--1`), `test_contract::deprecated_unused` (`core--final`, `contract--final`),
  `test_docs::generated_current` (the land step's `test_docs --regenerate`) and `test_xref::stage_memory` (fix step:
  this package's, see above; fixed).
  An earlier run (05:09-07:19, before the fixes of section 9) gave 305 PASS, 16 FAIL: the extra FAILs were
  `test_validate_rules::report_marks` (a return-value bug of the check), three static checks already fixed when that
  run ended (`ft_scan`, `one_definition`, `imports_resolve`), `test_harness::compare_memory` and
  `test_surfaces_rules::review_remainder_imports` (both reran `imports_resolve`), and `lists_off_on` with three
  problems of this package's column wording.
- `python3 tests/test_validate_rules.py` on the fixture (fix step): 36 checks, 36 PASS (30 before the fix step; new:
  `arm_rows_blocks`, `phase_memory`, `need_raises`, `need_counts`, `need_covers_outputs`,
  `report_comparisons_complete`).
- `python3 tests/test_xref_genotype.py` on the fixture (fix step): 18 checks, 17 PASS, 1 FAIL (`planted_genotype`,
  rule-caused; new: `pseudo_phi_floor`, `q_family_memory`, `unit_time_model`). Numbers: 234 records, all joined by Cellosaurus id; 18
  recorded lines; 52 genes; 599 definitions (52 any-record, 43 inferred effect, 86 variant type, 62 zygosity, 185
  change, 119 codon, 52 gene type, 0 hotspot without the option / 2 with it); 224 definition units (100 testable) +
  60 pseudo units (60 testable): 160 testable units in all; 0 pseudo units accepted (max_abs_phi median 0.429; see
  D7); organ_groups 1,240 rows = (284 + 26) x 4 organs; pseudo family 0 of 171,582 tests with q < 0.1.
- Output relations of 8.3 step 4 on the fixture run: `sets` 2 rows (published S_PHASE and G2M_PHASE; 22 with
  `--with-suite-lists`), `n_in_space + n_no_vector = n_tokens` for every list, `set_pairs` 1 = S(S-1)/2,
  `enrichment` 4 + `info.counts.enrichment_overlap_0` 150 = 77 units x 2 lists, `module_classes` 2,838 = 33 modules
  x 86 classes with a drug-dose, `unit_list_tests` 568 = 284 units x 2 lists, `records` 234 = metadata rows, every
  definition's `geno_unit` has its alt and cmp lines, `organ_groups` 1,240 = (284 + 26) x 4, the 8 legacy units have
  zero rows.

## 6. Acceptance of contract 9 and of 8.3

| check | result | numbers |
|---|---|---|
| 1. `test_contract.py --static` | PASS with one pre-existing FAIL | fix step: 30 checks: PASS 18, FAIL 1 (`deprecated_unused`, requests `core--final` / `contract--final`), LEGACY 11 |
| 2. `run_tests.py --seed 0` | fix step: 10 FAIL: 8 pre-existing on `finalized`, 1 rule-caused, 1 this package's (`test_xref::stage_memory`, fixed after the run, rerun PASS) | 318 PASS, 10 FAIL, 211 SKIP, 15 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (section 5) |
| 3. own rules tests | `test_validate_rules` PASS; `test_xref_genotype` 1 rule-caused FAIL | fix step: 36 PASS; 17 PASS + `planted_genotype` |
| 4. `test_invariance.py --to validate --variants R,N,K,P,D,S,X,chunks:min,chunks:7,K:options` | PASS | 10 variants at delivery; fix step rerun of R, N, K, P, chunks:min, K:options: 6 PASS (section 10) |
| 5. `test_inert.py --to validate --modes blank,random:1,extreme,min_cells,blank:options,random:1:options,extreme:options` | PASS | 7 modes at delivery; fix step rerun of blank, random:1, extreme: 3 PASS (section 10a) |
| 6. `test_scale.py --stages validate,xref --xref-parts genotype --genes 62713 --zero-read-tokens 200 --low-read-tokens 200` | DEFERRED (memory, disk); VALIDATE-GENOTYPE-N06 time bound: FAIL by measurement | the scale run needs a real-width pipeline from build to validate (not run: the xref build measured about 155 min for space's run alone, and the machine is shared). Instead (fix step, section 7): each phase measured at real dims on synthetic inputs against its hold, need() counts checked on the fixture, every output covered by a disk key. N06: 0.475 ms per gene target per unit on one CPU (G 12,220 tile), about 4.5 h for 460 units at REAL_DIMS against the 60-minute bound: not met; request `validate-genotype--8` |
| 7. line length <= 120, model names, BANNED_WORDS | PASS | `line_length` LEGACY (html_map only, map's to fix); `no_model_names` LEGACY (the review layer, vault's to delete); no hit in any file of this package. `numeric_clean` scans the outputs: no problem of `validation/` or `xref/genotype/` |
| 8. import and file compatibility | PASS | `imports_resolve` LEGACY (`review/tools.py` only); `legacy_units` lists the 8 header-only units of 2.18 |
| 9. docs | PASS | `docs/flags/validate-genotype.md` equals `flags.doc_markdown("validate-genotype")`; `validation/README.md` and the genotype sections of `xref/README.md` are generated by `schema.readme` |
| 10. delivery | this file | |
| 8.3 step 4 output relations | PASS | section 5 |
| 8.3 step 10 legacy surfaces on the header-only units | PASS | vault and map ran on the fixture output and read the 8 zero-row files without error (the explorer stops at step D for request `tables--1`, unrelated to these files) |

### The rule-caused failure

`test_xref_genotype::planted_genotype` expects (spec 8.2) `log10_q < log10(Q_CUT)` in `selectivity/` at the planted
drug-doses of the KRAS codon-12 unit. Measured: the unit's alt side is exactly the 6 planted lines; its `T` at the
two planted drug-doses is the largest and the second largest of all 283 (|T| ranks 1 and 2); `log10_p` is
-2.303 at both, which is the floor `log10(1 / (PERMS + 1))` of the own-arrangement p with comparisons' `PERMS = 200`
(C(14, 6) = 3,003 arrangements, so the test is a Monte Carlo one); the BH q over the definition family
(224 units x 283 drug-doses = 63,392 tests) is therefore 1 (`log10_q` 0.0) and `log10_q_unit` is -0.414 (q = 0.39).
The planted answer is found by the statistic but cannot reach the q cut with the landed `PERMS` at fixture width.
No threshold was tuned and nothing was hidden: the check reports the ranks and the floor. The response half of the
check (the TP53 any-record unit at the three planted tokens) gives `log10_p` -3.0, -0.2, -0.08 and `log10_q` -0.34,
0.0, 0.0: the same floor (the unit's 10 vs 8 lines give C(18, 10) = 43,758 arrangements, p >= 1/201).

## 7. Memory, disk and times

(Rewritten in the fix step: review findings VG-R1, VG-R2, VG-R3.) `need()` at `common.REAL_DIMS` (G = 62,713,
D = 1,132, L = 50, K = 64), without inputs to count (the estimates S = 4,100, M = 235, A = 705, U_g = 460, n_max =
2,500, n_arm = 2,000, E_rows = A S / 4 = 722,625, X_rows = X_ROWS_PER_TOKEN G = 25,085,200; U_d = 400 + 60 pseudo
units, Q = 25, S0 = 20,005); with the inputs of a run, S, M, A, n_arm, E_rows, X_rows, U_g, U_d, Q and S0 are counted
(`validate._count_rows`; checked on the fixture by `need_counts`). Checked by `test_validate_rules::need_formula`.

| stage | memory | phase holds (each with the base held through the stage) | disk | temporaries |
|---|---|---|---|---|
| validate | 1.052 GB (`INTERPRETER_GB` + the peak phase E) | base 0.278 GB (modules imported 0.180, space 0.052, lists and token matrix 0.006, list tables and the set_dd pair 0.040); A 0.278, B 0.328, D 0.432, P 0.416, **E 0.972** (overlap, log10_p, BH copies, log10_q 0.116; row frames 0.578), R 0.534, C 0.528, U 0.750, L 0.546 GB | 1.359 GB (5.477 GB with the bounds of `enrichment.parquet` and `arm_gene_list_cos.parquet`): set_pairs 0.538, arm_gene_list_cos 0.426 (bound G S x 17 = 4.371), set_dd arrays 0.130, unit_list_tests 0.132, enrichment 0.058 (bound 0.231), flags 0.061, module_classes 0.011, other 0.003 GB | `tmp:validation/_tmp/arm_gene_list_cos` 0.677 GB (X_rows x 27 B) |
| xref part genotype | 2.419 GB | R records and definitions 0.184, **T tests (one block of 8 units) 2.339**, Q families 1.028, O organ tables 0.201 GB (R, Q, O with the modules hold 0.180; T holds them through comparisons' phase E) | 4.326 GB: response 2.337, baseline 1.875, cells and selectivity 0.089, organ_groups 0.020, tables and flags 0.005 GB | none |

The phase holds come from the arrays the code keeps, with per-row and per-cell costs measured (deviation D8): the
spec's 4.1 table had no imported-modules hold, no base held through the stage and no row frames, and the delivered
code held every arm row in memory (VG-R1); with the estimate E_rows = A S / 4 the enrichment row frames make E the
peak (a counted run has fewer rows: the review's synthetic lists give 138,047 rows at A = 549, 0.25 A S / 4).

Measured on synthetic inputs at real dims (the review's generators; `TAHOEMAP_TEST_MEMORY_GB=6`; extra RSS of the
call over the process before it; scripts under the work folder `fix/scripts/`):

| function | inputs | before the fix step | after | phase hold (need) |
|---|---|---|---|---|
| `arm_gene_list_cos` | G 62,713, S 4,100, M 235, n_v 40,000, 149,052 memberships: 20,796,312 rows | +2,661 MB, 87 s | +100 MB, 11 s; parquet 332 MB (16.0 B per row); temporaries removed | n_arm 1,547: 0.080 GB (one row group of 262,144 rows at 300 B) |
| `arm_gene_list_cos` | quarter size (G 15,678, S 1,025): 2,827,033 rows | +415 MB, 16 s | +75 MB, 2 s; 49 MB (17.3 B per row) | |
| `unit_list_tests` | U_g 460, S 4,100, G 62,713 | +379 MB | +230 MB | 0.236 GB + T block |
| `enrichment` | A 549, S 4,100: 138,047 rows | +215 MB | +207 MB | 0.090 + 0.110 GB |
| genotype `_q_families` | U_g 460 (U_d 400), G 62,713 | +1,142 MB | +837 MB | 0.848 GB |

On the fixture: need() 0.279 GB; the validate stage alone peaked at 239 MB (bound 1.10 x 0.279 + 0.10 = 0.41 GB);
tracemalloc checks of the phases at two sizes are `phase_memory` and `q_family_memory` (section 5). The scale run
(item 6) stays DEFERRED.

Times measured at fixture width (G = 1,222, D = 283, L = 18, 234 metadata records, 284 units):

| run | time | peak |
|---|---|---|
| `xref --xref-parts genotype` alone | 2.5 min (`phase_minutes`: records and definitions 0.002, tests 2.459, q 0.004, organ_groups 0.010, organ_dd 0.006); 3.7 min in the fix-step rerun under load | the stage's `peak_rss_mb` 0.33 GB in the run_tests pipeline |
| `validate` | 0.1 min | 239 MB alone (fix step) |
| the whole fixture pipeline (`run_tests`) | 6.8 min, peak 1,182 MB | |

**Genotype time and VALIDATE-GENOTYPE-N06 (review VG-R2): not met.** A unit costs two `comparisons.test_groups`
calls (plain and organ-stratified) over every gene (response, baseline) and every drug-dose, each with PERMS + 1 =
201 arrangements when C(n_alt + n_cmp, n_alt) > 201, which holds for nearly every unit at L = 50. Measured on one CPU
of the test machine (single-thread BLAS, `fix/scripts/time_unit_g.py`, `time_unit_l.py`):

| measurement | result |
|---|---|
| one Monte Carlo unit, both calls, four kinds, every gene, fixture (G 1,222) | 0.79 s (6 units) |
| the same on the fixture's comparisons arrays tiled 10 x along the genes (G 12,220) | 5.80 s (3 units): 0.475 ms per gene target |
| targets 100 / 305 / 611 / 900 / 1,222 (the review, one call) | 0.145 / 0.473 / 0.579 / 0.726 / 1.421 s: linear in the targets |
| lines tripled (L 54, sides tripled) | 1.17 x the time at L 18 |
| profile of a call | 70 % in `comparisons._contrast` (targets x K rows x 201 arrangements); the comparisons arrays load 0.016 s per call |
| 8 units in 4 / 2 spawned processes (one unit block each, single-thread BLAS) | 2.1 x / 1.8 x faster than one process; threads 1.25-1.38 x |

At REAL_DIMS: 0.475 ms x 62,713 targets x 1.17 = about 35 s per unit; x U_g 460 = **about 4.5 h on one CPU** of the
4-CPU test machine (the delivered extrapolation, 4.0 min, divided the fixture's run time by the units and left out
the 51 x gene factor). Parallel unit blocks would give about 2.1 x with 4 processes, but each process holds
comparisons' phase E (2.11 GB at REAL_DIMS), so `--memory-gb 6` allows 2 (about 2.5 h). N06 (<= 60 min) is
recorded as not met (section 6); request `validate-genotype--8` asks the plan to set the bound or the design
(options there). The comparisons reloads (request `validate-genotype--7`) are not the cause: 0.016 s per call at
fixture width, minutes in all at REAL_DIMS.

## 8. Requests filed

| file | to | content |
|---|---|---|
| `validate-genotype--2.md` | harness (round 6 amendment) | delete the 17 retired blocks and their helpers, then the entries of `tests/retire/validate-genotype.txt` and rewrite `blocks.tsv` |
| `validate-genotype--3.md` | docs (round 6 amendment) | replace the module-label, compiled-list, genotype-status and cause texts of DESIGN, method, quick-start and README with the definitions of section 7 of the spec (the text of `docs/validation.md`) and a link to it |
| `validate-genotype--5.md` | harness (round 6 amendment) | `test_scale.py --xref-parts LIST`; print the part's `phase_minutes` and the extrapolation of 8.3 step 7 |
| `validate-genotype--6.md` | surfaces-base | give the line section of X10 its own id (or pass the entity kind to the part reader): one id now serves a drug-dose and a line, and this package's part tells them apart by the calling function |
| `validate-genotype--7.md` | comparisons (round 6 amendment) | `test_context(out)` and a `ctx=` keyword for `test_groups`, so the genotype part loads the comparisons arrays once per run instead of once per call (4.3); fix step: its cost claim corrected (0.016 s per load at fixture width, not the part's run time) |
| `validate-genotype--8.md` | plan (spec owner) | fix step, VG-R2: VALIDATE-GENOTYPE-N06 cannot be met by the design of 3.6 on the test machine (about 4.5 h on one CPU at REAL_DIMS, measured per gene target); options: the measured bound, parallel unit blocks with a workers x phase-T memory rule, fewer targets, fewer arrangements |
| `validate-genotype--9.md` | plan (spec owner) | fix step, VG-R4: pseudo units cannot reach `accepted` while 2-4-line definition units cover the recorded lines; keep the rule, or compare phi only with units of both sides >= PSEUDO_CSET_SIDE, or draw sizes from every testable unit |
| `validate-genotype--final.md` | validate-genotype (round 9) | delete the 8 header-only legacy units, their FileSpecs, `DEPRECATED`, `_RETIRED_CALLS` and the `--truth` option record |

Received as spec input (applied before round 1, no amendment): `validate-genotype--1` (xref's `cc_pred_W0.npy`, used
by `set_dd_cc_share_w0`) and `validate-genotype--4` (space's `docs/vector-space-and-nodal-map.md` text).

## 9. Deviations from the spec, with reasons

- D1 (report role): `validation/report.md` declares its single `Col` with role `xref` instead of `text`. The report
  quotes list, class and record texts (the spec's sections 1, 3, 5, 8 require them in `Xref` columns), and
  `test_contract.numeric_clean` can only skip a text file as a whole, by that role (contract 1.6 exempts units of
  role `xref`: "source text is quoted verbatim there"). A5 is still checked on the suite's own words by
  `test_validate_rules::report_marks`, which removes the `Cross-reference:` lines and the `Xref` columns before
  matching `BANNED_WORDS` (the same spans contract 5.6.4 uses).
- D2 (part info keys): the metadata record of 3.1, `inputs_missing` and `phase_minutes` sit under the part block's
  `inputs_used` key, because the xref stage's FileSpec (owned by xref) declares the part keys and a new key would
  need a change to another package's file. Their content is the spec's.
- D3 (`line_controls` keys): the FileSpec declares keys `(control, col, dd)`, not `(control, dd)`: rule
  `baseline_high` writes one row per matched token (2.13), so `(control, dd)` is not unique and contract 5.5 requires
  the keys to identify a row.
- D4 (`modules.csv` list columns): `top_plus`, `top_minus` and `core_lines` are `';'`-joined strings with
  `key_list = ";"`, as the csv kind needs (the contract's own key tables use the same form for `symbol`).
- D5 (genotype memory): `need_part` reports 2.419 GB at `REAL_DIMS` instead of the spec's 0.85 GB, because it reads
  the set test's holds from `comparisons.need` (phase E, 2.113 GB as landed) instead of the spec's 0.550 GB.
- D6 (`row_rule`): six validate files declare `row_rule` (section 3), which the spec does not list. Their row set is
  decided by a symbol or drug-name match (the lists of `data/gene_set_lists.json` are not relabelled by the
  variants), so without it every variant would compare rows present on one side only as DIFF instead of RULE / XREF_LABEL
  (contract 5.6.2 step 7).
- D7 (pseudo units never accepted; corrected in the fix step, review VG-R4): none of the 60 pseudo units is
  `accepted`, at fixture width (18 lines; `max_abs_phi` median 0.429) and at real size: the pseudo sizes are those of
  the first testable units (2 alt lines), and a 2-line draw sharing one line with a testable 2-line definition unit
  over R recorded lines has phi = (R - 4) / (2 (R - 2)) (0.478 at R = 47; above PSEUDO_PHI 0.3 for every R >= 8; one
  line shared with a 3-line unit gives 0.376, with a 4-line unit 0.31). Simulated metadata of 50 lines (3 seeds,
  270-280 testable units): 0 of 60 accepted each, `max_abs_phi` min 0.375-0.476, median 0.477-0.478. The spec's
  fallback (the draw with the smallest max abs(phi), `accepted` False) is what happens; the delivered sentence "at
  real size (50 lines) draws below the cut exist" was wrong. Whether a usable acceptance rule is wanted is request
  `validate-genotype--9`. No number changes.
- D8 (validate memory, fix step, VG-R1 / VG-R3): `need()` gives 1.052 GB at REAL_DIMS (estimates) instead of the
  spec's 0.31 GB. The spec's 4.1 table has no imported-modules hold (0.18 GB, as comparisons), no arrays held through
  the stage (space, lists, the set_dd pair, the enrichment table) and no row frames of the enrichment table (E_rows x
  800 B measured); with the estimate E_rows = A S / 4 the enrichment phase is the peak. Per-row and per-cell costs
  are parameters (ARM_BLOCK_BYTES, ARM_GROUP_BYTES, ENR_CELL_BYTES, ENR_ROW_BYTES, ENR_TABLE_ROW_BYTES,
  ULT_CELL_BYTES; section 7).
- D9 (arm_gene_list_cos disk and temporaries, fix step, VG-R1): disk X_rows x 17 B (measured 16.0-17.3 B per row;
  the spec says 24) with X_rows counted from the inputs; without inputs the estimate is X_ROWS_PER_TOKEN (400) x G
  (the spec's 50 G is 7 x below the review's real-size synthetic lists: 20.8 M rows = 332 G) and the bound G S x 17;
  `tmp:validation/_tmp/arm_gene_list_cos` is X_rows x 27 B (the raw column widths; the spec says 24).
- D10 (genotype memory per phase, fix step, VG-R3): phase Q is U_g G (8 + 4) + U_d G x Q_BH_BYTES (20) + the modules
  (1.028 GB at REAL_DIMS; the spec's 0.602 GB left out P, Q and the modules); R and O add the modules hold. The peak
  stays phase T (2.419 GB, deviation D5).

## 10. Invariance (contract 9 item 4): PASS

`TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/test_invariance.py --to validate --variants R,N,K,P,D,S,X,chunks:min,chunks:7,K:options`: every variant `Report.ok()`. Seven variants ran in one invocation (09:19-12:16) and
N, K and K:options were rerun (12:20-12:59) after the label rules of section 9 were declared; a label rule changes no
output, only the status a difference gets, so the seven earlier results stand (they had DIFF 0 already).

| variant | SAME | DIFF | RULE | XREF_LABEL | OPTION | other |
|---|---|---|---|---|---|---|
| R (random labels) | 3,215 | 0 | 0 | 309 | 0 | CERTIFIED 28, EXCLUDED_RUN_FACT 159, EXCLUDED_LABEL 12 |
| N (new names) | 3,311 | 0 | 207 | 0 | 0 | the RULE units are the list, class, genotype and record units of the rules below |
| K (names permuted) | 3,319 | 0 | 197 | 0 | 0 | |
| P (ids, rows and files permuted) | 3,506 | 0 | 0 | 0 | 0 | |
| D (vehicle renamed, `--vehicle`) | 3,488 | 0 | 0 | 0 | 24 | the option_record units of dest vehicle |
| S (other file layout) | 3,518 | 0 | 0 | 0 | 0 | |
| X (reference cache emptied, `--with-suite-lists`) | 2,066 | 0 | 0 | 0 | 1 | |
| chunks:min | 3,518 | 0 | 0 | 0 | 0 | |
| chunks:7 | 3,518 | 0 | 0 | 0 | 0 | |
| K:options (`--with-suite-lists --with-tahoe-de --exclude-plates`) | 3,348 | 0 | 446 | 0 | 0 | |

Fix step: `TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/test_invariance.py --to validate --variants
R,N,K,P,chunks:min,K:options` on the fix-step code (head f06c8914; 15:15-16:45, base 12.1 min under load, peak
1.14 GB): **6 PASS, 0 FAIL**. The variants left out (D, S, X, chunks:7) test the vehicle option, the file layout,
the empty reference cache and a second chunk size, which the fix step does not touch (the arm blocks and the
unit_list_tests blocks are fixed sizes, not chunk sizes; chunks:min covers them).

| variant (fix step) | SAME | DIFF | RULE | XREF_LABEL | other |
|---|---|---|---|---|---|
| R | 3,217 | 0 | 0 | 309 | CERTIFIED 28, EXCLUDED_RUN_FACT 159, EXCLUDED_LABEL 12 |
| N | 3,313 | 0 | 207 | 0 | |
| K | 3,321 | 0 | 197 | 0 | |
| P | 3,508 | 0 | 0 | 0 | |
| chunks:min | 3,520 | 0 | 0 | 0 | |
| K:options | 3,351 | 0 | 445 | 0 | |

The SAME counts are 2 above the delivered run's in every variant (the new declared `metrics.json` keys of
`comparisons_info`); K:options has 3 more SAME and 1 fewer RULE unit (445 against 446). DIFF is 0 everywhere.

In R every unit of `validation/` and `xref/genotype/` whose value follows a cross-reference match is XREF_LABEL (309
units: the list, class and genotype-record units, the `_parts.json` row counts of the tables whose row set the match
decides, and the report's xref spans); every other unit is SAME after mapping. In N and K the differences are RULE
and each is listed with its rule: `symbol_tokens`, `symbol_match_published_list`, `proteasome_name_pattern` (the list
match), `line_metadata_join` (the record join), `drug_name_keys` with `name_without_bracket_suffix` (the suite drug
classes) and `genotype_hotspot_names` (the suite hotspot definitions, with the option only). The genotype part's
records, definitions, units and tests are SAME in N and K except those RULE units: the metadata is relabelled with
the data, so the join and the line groups hold.

## 10a. Inert (contract 9 item 5): PASS

`TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/test_inert.py --to validate --modes blank,random:1,extreme,min_cells,blank:options,random:1:options,extreme:options`: **7 PASS, 0 FAIL** (base 1,432,784 set flag positions in 609 flag
units; the option base 1,441,012 in 654).

| mode | SAME | DIFF | flag units changed | other |
|---|---|---|---|---|
| blank | 3,044 | 0 | 256 | EXCLUDED_FLAG 518, EXCLUDED_RUN_FACT 159 |
| random:1 | 3,013 | 0 | 357 | EXCLUDED_FLAG 549 |
| extreme | 3,035 | 0 | 275 | EXCLUDED_FLAG 522 |
| min_cells | 3,042 | 0 | 11 | OPTION 2 (the units whose option dest is min_cells), EXCLUDED_FLAG 475 |
| blank:options | 3,280 | 0 | 278 | EXCLUDED_FLAG 550, EXCLUDED_RUN_FACT 160 |
| random:1:options | 3,247 | 0 | 380 | EXCLUDED_FLAG 583 |
| extreme:options | 3,271 | 0 | 286 | EXCLUDED_FLAG 553 |

No non-flag unit of `validation/` or `xref/genotype/` changes in any mode, and the flag layer changes in every mode
(A3).

Fix step: `test_inert.py --to validate --modes blank,random:1,extreme` on the fix-step code: **3 PASS, 0 FAIL**
(SAME 3,046 / 3,015 / 3,037, DIFF 0, flag units changed 256 / 357 / 275; base 12.1 min, peak 1.15 GB). The fix step
changes no flag function, threshold or flag column.

## 10b. Known limits

- (Fix step) The report-section-9 limit of the delivery is fixed (VG-R5): every value of
  `comparisons/controls.json` and of the records sets, families, level, level_dd of `comparisons/info.json` is printed,
  and `metrics.json` holds the latter as `comparisons_info`.
- `line_controls.parquet` has zero rows on the fixture: xref resolves none of the five suite controls' drug names to
  a design drug (`info.counts.line_controls_no_drug` 5), so `line_auroc_test` is exercised by the unit check only.
- No pseudo unit is accepted, at fixture width and at real size (deviation D7; request `validate-genotype--9`).
- The genotype part needs about 4.5 h on one CPU of the test machine at REAL_DIMS: VALIDATE-GENOTYPE-N06 (60 min) is
  not met (section 7; request `validate-genotype--8`).
- The scale run is DEFERRED (section 6); `need()` is checked by formula, by its counts on the fixture and by traced
  and RSS measurements of the phases at two sizes (section 7).
- The genotype part reloads the comparisons arrays per `test_groups` call (request `validate-genotype--7`); 0.016 s
  per call at fixture width.

## 11. How the acceptance was reached

The build ran the suites four times; each failure was a declaration or a report-structure problem, never a tuned
threshold or a hidden value. In order: (1) the `_parts.json` and JSON key declarations and the roles of the units a
cross-reference decides (variant R: 23 DIFF, 74 EXTRA); (2) the report's fixed block structure and the xref span of
the flag tally line (variant R: 1 DIFF over 58 lines); (3) the label rules of the `set_dd_*` arrays (N, K: 6-7 DIFF);
(4) the suite hotspot rule and the suite drug-class rules (K:options: 142 DIFF). Every change is a FileSpec
declaration or report text; the numbers the stage computes were not touched after the first full fixture run, and a
self-comparison of the output (`compare_outputs` mode `same`) gives 1,093 SAME, 0 DIFF, 0 EXTRA.

The fix step (section 12) changed how arm_gene_list_cos, unit_list_tests, enrichment and the genotype q families
hold their arrays and what need() counts, not what they compute: on the fixture every output of `xref/genotype/`
and of `validation/` is identical to the delivered run except arm_gene_list_cos mean_cos (within one float32 step),
its `_parts.json` row groups, the report's section 9 and design facts, and the new `metrics.json` key
`comparisons_info`. The suites were then rerun on the fix-step code (sections 5, 10, 10a); one FAIL of run_tests
(`test_xref::stage_memory`) turned out to be this package's and was fixed.

## 12. Review responses (fix step)

The review (`plan/reviews/validate-genotype.md`, head 29926ff6) found 7 problems; each is answered there in full
(reproduction, fix, measurement, check). In short:

| finding | answer | fix | check |
|---|---|---|---|
| VG-R1 (major) arm_gene_list_cos held every row; need() and disk far below the real size | fixed | 2.9 as written: rows per arm unit and token block by array operations into the column temporaries `validation/_tmp/arm_gene_list_cos/`, each token's rows contiguous, the file written in col order by gathering row groups; temporaries removed in `finally` (`temporaries_left` otherwise); report rows kept while computing; need() counts X_rows, E_rows, A, n_arm from the inputs, phase R from measured per-row costs, disk X_rows x 17, `tmp:` entry X_rows x 27. Real size: +100 MB (was +2,661), 11 s (was 87) | `arm_rows_blocks`, `phase_memory`, `need_counts` |
| VG-R2 (major) genotype time at real size; delivered extrapolation dropped the gene factor | fixed in the delivery; N06 recorded as not met; spec request | section 7: 0.475 ms per (unit, gene target) at G 12,220, 1.17 x for L 54, about 4.5 h at REAL_DIMS on one CPU; parallel blocks measured (2.1 x with 4 processes, 2 processes fit `--memory-gb 6`), not built; request `validate-genotype--8`; request --7's cost claim corrected | `unit_time_model`; section 7 measurements (scripts under the work folder) |
| VG-R3 (major) phase holds under-counted; no modules hold | fixed | holds recounted from the arrays kept (`validate._holds`: base held through the stage incl. modules imported; E, R, U per measured costs; genotype Q = U_g G 12 + U_d G 20 + modules); unit_list_tests holds float32 / int32 values; enrichment overlap int32; set_dd arrays freed after sets_table; `_q_families` Q float32 and family slices; outputs bit-identical | `phase_memory`, `q_family_memory`, `need_formula` |
| VG-R4 (minor) pseudo units can never be accepted; delivery claim wrong | fixed (delivery D7, 10b); spec question | phi formula and simulated distribution stated; request `validate-genotype--9` | `pseudo_phi_floor` |
| VG-R5 (minor) report section 9 cut with an ellipsis; comparisons/info.json counts absent | fixed | every leaf of controls.json and of sets, families, level, level_dd of comparisons/info.json as (key, value) rows with k-of-N lines; `metrics.json` `comparisons_info` | `report_comparisons_complete` |
| VG-R6 (minor) delivery unit counts | fixed | "224 definition units (100 testable) + 60 pseudo units (60 testable)" (section 5) | units.parquet of the fixture |
| VG-R7 (minor) need() caught every Exception | fixed | no `except Exception` in either need(); an error of comparisons.need propagates, a missing "E set tests" note raises, a missing input means the estimate (noted), an unreadable one raises | `need_raises` |

Outputs after the fix step on the seed-0 fixture (xref genotype part and validate rerun with the fix code against
the delivered run): `xref/genotype/` 101 of 102 files identical (info.json run facts); `validation/` tables identical
except `arm_gene_list_cos.parquet` (same rows, keys and values, mean_cos within one float32 step, 6e-8) and its
`_parts.json` (one row group instead of 55 on the fixture), `metrics.json` (new key `comparisons_info`), `report.md`
(section 9 and the new parameters among the design facts) and `info.json` (parameters, run facts).

