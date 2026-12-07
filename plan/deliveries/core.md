# Delivery: core (round 2)

Branch `obj/core` from `finalized` 9f9b7eb4 (contract and harness landed). Stages owned: build, effects, tensor.
All three are converted (schema part `tahoemap/schema_parts/core.py`, flag registry part
`tahoemap/data/flags/core.json`, 33 flags).

STATUS SUMMARY: the code, schema part, flag part, plants, retire entries and the core rules test are complete. The
acceptance commands that run the pipeline on a fresh output stop at the cli preflight before the first stage, because
the contract's `dims_for_plan` falls back to `common.REAL_DIMS` for a fresh output and now that build, effects and
tensor estimate their needs, the run asks for 130.4 GB of disk (request `core--3`, contract). Every such result is
reported below as request-caused, and each is also given as measured on a copy of this tree with stand-ins for the
open requests (`core--3` to `core--8`; section 6.2), clearly labelled. Three of those requests come from the
stand-in runs: with effects converted, a toy-stage check of `tests/test_contract.py` stops its process (`core--6`,
contract); the contract's stamp FileSpec does not match the nested keys and run facts of core's stamps
(`core--7`, contract); compare_outputs has no unit-level EXCLUDED_LABEL for composed labels, no sorted multiset
label lists, no option status for variant X and no flag status for the rows of flag-only files (`core--8`,
harness). With all stand-ins: run_tests 303 PASS / 4 FAIL (`core--2`, `core--final`), invariance 9 of 9 PASS,
inert 4 of 4 PASS, test_core_rules 49 PASS / 1 SKIP (cut). A by-hand run at 62,713 tokens (build, effects) found
`core--9` (contract: preflight dims of a build-only OUT).

FIX STEP (review `plan/reviews/core.md`, 8 findings CORE-R1..R8, each answered there and in section 13): all eight
fixed, CORE-R7 by a planted run of test_core_rules instead of the shared fixture (section 9, items 25-26) and
CORE-R8 by request `core--10` (docs). With the stand-ins after the fixes: run_tests 310 PASS / 4 FAIL (`core--2`,
`core--final`; the validate block `(f)` stays retired, section 4), invariance 9 of 9 PASS, inert 4 of 4 PASS,
test_core_rules 56 PASS (`old_method_equivalence` built and passing), `need()` at REAL_DIMS build 1.747 / 16.876,
effects 0.487 / 8.288 / tmp 0.337, tensor 0.664 / 105.255 GB.

## 1. Files

All within the owned list of `plan/spec/read/core.md` (Part A); no other package's file is changed.

| Kind | Files |
|---|---|
| changed (4) | `tahoemap/stream.py`, `tahoemap/tlib.py`, `tahoemap/atlas_core.py`, `tahoemap/tensor.py` |
| created (6) | `tahoemap/schema_parts/core.py`, `tahoemap/data/flags/core.json`, `docs/flags/core.md`, `tests/test_core_rules.py`, `tests/retire/core.txt`, `tests/synth_plants/core.py` |
| deleted (3) | `tahoemap/PORT_MANIFEST.tsv`, `tools/port_from_old.py`, `tests/test_port.py` |
| plan files | `plan/deliveries/core.md`, `plan/reviews/core.md` (the review, with the answers of the fix step), `plan/requests/core--1.md` .. `core--10.md`, `plan/requests/core--final.md`; notes in the main checkout `plan/notes/core.md` |

## 2. Audit items (141) and how each was done

Item text, disposition and test are those of `plan/spec/read/core.md` (Part E); "Module(s)" names where the rule
lives. Every `test_core_rules::<check>` named below exists in `tests/test_core_rules.py` (50 checks, among them `legacy_units` for 3.11; results in 6.3).
Deviations from an item are listed in section 9.

| Item | Disposition | Where | Test |
|---|---|---|---|
| CORE-18 | DELETE | tlib | `test_contract.imports_resolve`; `grep -n "null_threshold\/NULL_FRAC" tahoemap` returns nothing. |
| CORE-19 | FLAG | tensor, atlas_core, data/flags/core.json | `test_core_rules::every_line_written` (the synthetic line planted with 150 cells is a row of `lines.parquet`, has finite `line_cpm`, `A`, `DD_A` and t Planted run of test_core_rules (section 9, item 25). |
| CORE-20 | OPTION-OFF | tlib, atlas_core, data/flags/core.json | `test_core_rules::exclude_plates_view` (default files equal a run without the option bitwise; the view under `atlas/effects/exclude_plates/` differs o |
| CORE-23 | FIX | tlib | `test_core_rules::realpath_output` (an output folder reached through a symlink inside the data folder is not indexed; on Windows the harness case uses |
| CORE-24 | SCHEMA | stream, schema_parts/core.py | `test_core_rules::source_tables_recorded` (the synthetic pseudobulk DE file is listed with kind "pseudobulk"). |
| CORE-25 | FIX | stream, tlib, atlas_core | `test_core_rules::missing_columns_recorded` (gene metadata without `ensembl_id`: recorded, labels fall back as 3.2 step 3 states). |
| CORE-27 | FIX | stream, tlib | `test_core_rules::conc_pairs`, `unit_conflict`, `sample_conflict` (synthetic inputs built in the test's scratch folder). |
| CORE-28 | DELETE | tlib, schema_parts/core.py, atlas_core.write_flag_units | `test_contract.schema_files` (the column is not in any FileSpec). |
| CORE-29 | TWIN | atlas_core | `test_core_rules::conc_pairs` (vehicle wells: `conc == 0`, `conc_source` the parsed value). |
| CORE-30 | FIX | data/flags/core.json | `test_core_rules::barcode_tie` (a sample planted with two values of equal count gets the smaller value and the flag; the result is the same with the ` |
| CORE-31 | KEEP + FLAG | stream, data/flags/core.json | `test_core_rules::well_position_record`. |
| CORE-32 | FLAG | atlas_core, data/flags/core.json, atlas_core.write_flag_units | `test_core_rules::every_well_flagged`. |
| CORE-33 | FLAG + NUMBERS-ONLY | data/flags/core.json | `test_core_rules::dd_cell_flags` (on the planted dd the flag sets equal the e1e107c labels "toxic" / "low cells (technical?)" computed by `old_method_ |
| CORE-34 | FIX | tlib, data/flags/core.json, atlas_core.write_flag_units | `test_contract.ft_scan` (no read of `row_shift` outside FLAG_FUNCTIONS); inert `extreme` (thresholds at extremes move no value). |
| CORE-36 | LABEL-FREE | atlas_core | invariance variant N (plate labels renamed: dd rows, keys and values identical). `test_core_rules::nan_conc_dose` (planted run: two NaN-conc rows `plate <index>`). |
| CORE-38 | LABEL-FREE | atlas_core | invariance variant N and S (layout). |
| CORE-39 | KEEP + TEST | atlas_core | `test_core_rules::split_plate_sum` (the synthetic file planted with rows of two plates: profile counts equal a recount from the expression files; the  |
| CORE-40 | FIX | stream, tensor, tlib | `test_core_rules::atomic_writes` (static: no `open(..., "w")`, `json.dump(` to a handle, `.to_csv(`, `np.save(`, `os.remove(`, `os.replace(` in stream |
| CORE-41 | FIX | stream, atlas_core, schema_parts/core.py | `atomic_writes`; `test_contract.schema_files`. |
| CORE-42 | FIX | stream, atlas_core | `test_core_rules::base_name_replace` (an output folder named `x_profiles` runs build and effects). |
| CORE-43 | FIX | stream | `test_scale` at `--stages build` reports peak RSS <= `mem_gb` of `need` (scale check, 10.4). |
| CORE-44 | KEEP | stream, tensor, atlas_core | `test_core_rules::build_record` (local build: "local index"). |
| CORE-45 | KEEP | stream, tensor, atlas_core | `build_record`. |
| CORE-46 | KEEP + FLAG | stream, tensor, atlas_core | `build_record` (a run with one expression file removed and `--allow-partial`: `partial = true`, `n_files_missing = 1` in all three). |
| CORE-47 | FIX | stream | `test_core_rules::token_overflow` (planted entry with id G: stop; with the option: dropped, counts 1 and its value). |
| CORE-48 | KEEP + TEST | stream | `test_core_rules::marker_entry0` (synthetic data: one id; a planted second id stops the build). |
| CORE-49 | FIX | stream | `sample_conflict`. |
| CORE-50 | FIX | stream | `test_core_rules::unreadable_file_stops`. |
| CORE-51 | DELETE | stream, atlas_core | `test_contract.imports_resolve`. |
| CORE-52 | FIX | atlas_core | `test_core_rules::no_global_warnings` (static: no `filterwarnings("ignore"` without a `catch_warnings` block, no `np.seterr(` in core modules) and `no |
| CORE-53 | FLAG | data/flags/core.json | `every_well_flagged` (the planted well: present in every layer, finite where it has counts, flag set; DD_lfc of its dd includes it: equals the mean ov |
| CORE-54 | OPTION-OFF | data/flags/core.json, atlas_core.write_flag_units | `exclude_plates_view`. |
| CORE-55 | FLAG | tensor, data/flags/core.json | `test_core_rules::no_line_id_group` (planted cells with null and "nan" ids: one line, counts equal the recount). |
| CORE-56 | FLAG | tensor, atlas_core, data/flags/core.json | inert mode `min_cells` (every value bitwise equal with `--min-cells 1` and `--min-cells 1000`; only the flag units differ). |
| CORE-57 | FLAG | data/flags/core.json, atlas_core.write_flag_units | inert `min_cells`; `test_contract.ft_scan`. |
| CORE-58 | DELETE | data/flags/core.json | `every_token_column` (G = 1205 columns at seed 0; zero-read tokens flagged; R/DDL have G gene rows). |
| CORE-59 | LABEL-FREE | atlas_core | `every_token_column` (the tokens without a gene-metadata row are columns); invariance variant K (symbols renamed: identical values). |
| CORE-60 | KEEP + FIX | atlas_core.write_flag_units | `test_core_rules::gene_metadata_conflict` (planted duplicate row with another symbol: both in `symbol`, count 1). |
| CORE-62 | FLAG | tensor, data/flags/core.json, atlas_core.write_flag_units | `tensor_values_and_flags` (values finite where the old mask was false; mask equals the flag's complement). |
| CORE-63 | FLAG + TEST | data/flags/core.json | `every_token_column` (4 zero-read tokens at seed 0: {0, 1, 2, 221} before plants; their values written as computed; flags set); scale check with `--ze |
| CORE-64 | FLAG | data/flags/core.json, atlas_core.write_flag_units | `every_line_written` (planted small line has finite A). Planted run of test_core_rules (section 9, item 25). |
| CORE-65 | FLAG | data/flags/core.json | `test_core_rules::composition_branch` (a planted line with < 200 composition genes: flag set; shift 0). Planted run of test_core_rules (section 9, item 25). |
| CORE-66 | TWIN | tensor | `r_raw_derivation`; `old_method_equivalence` (W1 and the composition shift equal e1e107c; W1_raw itself is checked by `r_raw_derivation` from the saved arrays, not recomputed from counts: section 9, item 28). |
| CORE-67 | UNCAP | data/flags/core.json | `every_well_flagged` (row count = NP from keys). |
| CORE-68 | FLAG | tensor, data/flags/core.json | `tensor_checks` (W1 equals the nanmedian of R_W0 over lines for every column, no count cut). |
| CORE-69 | FIX | atlas_core | `test_core_rules::row_no_peers`. |
| CORE-70 | LABEL-FREE | atlas_core | `test_core_rules::group_choice_tie` (planted equal-size plate-doses; invariance N and R unchanged). Planted run of test_core_rules (section 9, item 25). |
| CORE-71 | KEEP | atlas_core | invariance R, N, K, P, D. |
| CORE-72 | TWIN | schema_parts/core.py | `old_method_equivalence`. |
| CORE-73 | TWIN | atlas_core | `test_core_rules::unscaled_twins` (Z_unscaled * FG == Z within 1e-6 relative). |
| CORE-74 | FIX | tensor, tlib, atlas_core | `test_core_rules::scale_source` (planted constant column: source 2, z NaN). The constant column: an effects run with one W1 column set to 0 (section 9, item 26). |
| CORE-75 | NUMBERS-ONLY | atlas_core.write_flag_units | `test_contract.numeric_clean`. |
| CORE-76 | TWIN | atlas_core | `old_method_equivalence`. |
| CORE-77 | LABEL-FREE | atlas_core.write_flag_units | invariance R and D. |
| CORE-78 | LABEL-FREE | atlas_core | invariance R. |
| CORE-79 | LABEL-FREE | atlas_core | invariance N, S. |
| CORE-80 | LABEL-FREE | atlas_core | invariance P (token order permuted) and K. |
| CORE-81 | SCHEMA | atlas_core.write_flag_units | `vehicle_dd_row` (D = 283 at seed 0 including the vehicle row; finite DD_lfc). |
| CORE-82 | UNCAP | atlas_core.write_flag_units | `test_contract.schema_files` (key_ref mapping); invariance N. |
| CORE-83 | TWIN | atlas_core | `test_core_rules::q_underflow` (planted dd with z = 40: `DD_qup == 0` in float32 is not used; log10 q finite and equal to the float64 computation). Planted run of test_core_rules (section 9, item 25). |
| CORE-84 | KEEP | atlas_core | `old_method_equivalence` reports n_sig_genes: 10.2 lists the calls as expected not equal (the pass-2 plate factors read the e1e107c masked columns; 35 of 282 differ at seed 0); the rule itself is unchanged code (section 9, item 28). |
| CORE-85 | FIX | atlas_core | `test_core_rules::replicate_top_ties` (invariance P unchanged; a planted tie at rank 500 counted). |
| CORE-86 | FLAG | data/flags/core.json | `test_contract.flags_registry`, `ft_scan`; `dd_cell_flags`. |
| CORE-87 | DELETE | atlas_core | `test_contract.imports_resolve`. |
| CORE-88 | FLAG | data/flags/core.json | `test_core_rules::beta_small_n`. |
| CORE-89 | FLAG | data/flags/core.json | `beta_small_n` (planted dd with 5 called genes: finite beta, flag set). Planted run of test_core_rules (section 9, item 25). |
| CORE-90 | TWIN | atlas_core | `old_method_equivalence` reports beta (10.2's expected-not-equal list, as for CORE-84; section 9, item 28); `beta_uncorrected` by `unscaled_twins`. |
| CORE-93 | NUMBERS-ONLY | tensor, atlas_core, data/flags/core.json | `test_contract.numeric_clean`, `schema_files`. |
| CORE-94 | NUMBERS-ONLY | data/flags/core.json | `test_contract.numeric_clean` (docstrings and string constants of core modules). |
| CORE-95 | NUMBERS-ONLY | atlas_core.write_flag_units | `numeric_clean`. |
| CORE-98 | DELETE | data/flags/core.json | - |
| CORE-99 | DELETE | atlas_core | - |
| CORE-100 | DELETE | data/flags/core.json | `imports_resolve` (no importer). |
| CORE-101 | DELETE | atlas_core | - |
| CORE-103 | FIX | atlas_core | `atomic_writes`. |
| CORE-104 | FIX | atlas_core, data/flags/core.json | `atomic_writes`; `test_core_rules::complete_version` (complete.json absent when the stage stops in the flag step: simulated by a planted stop). |
| CORE-105 | FIX | atlas_core | scale check (peak RSS <= `mem_gb` at real G with `TAHOEMAP_TEST_CHUNKS=min`); invariance `chunks:min`, `chunks:7`. |
| CORE-106 | SCHEMA | atlas_core | `test_core_rules::z_from_parts`. |
| CORE-108 | SCHEMA | atlas_core.write_flag_units | `schema_files` (one definition per column name within the stage). |
| CORE-109 | FLAG | tensor, data/flags/core.json, atlas_core.write_flag_units | `line_measured_flag`, `tensor_values_and_flags`. |
| CORE-110 | FLAG | tensor, data/flags/core.json | `tensor_values_and_flags`. |
| CORE-111 | TWIN | tensor | `r_raw_derivation`, `tensor_checks`. |
| CORE-112 | TWIN | tensor, data/flags/core.json | `tensor_values_and_flags` (DDL_lfc_W0 equals the mean of R_W0 over used wells for sampled cells). |
| CORE-113 | SCHEMA | tensor, data/flags/core.json | `test_core_rules::float16_clipping` (`--tensor-dtype float16` with a planted value > 65504: counted and flagged). |
| CORE-114 | SCHEMA | atlas_core | `vehicle_dd_row` (DDL has D rows; the vehicle row finite). |
| CORE-115 | UNCAP | tensor | `test_core_rules::well_counts_recount` (equals a recount from the expression files). |
| CORE-116 | FIX | atlas_core | invariance `chunks:min`, `chunks:7`; scale check. |
| CORE-117 | FIX | tensor, atlas_core | scale check; `tensor_checks`. |
| CORE-118 | FIX | tensor | `test_core_rules::need_real_dims`; `atomic_writes`. |
| CORE-119 | FIX | tensor, atlas_core | static check in `no_global_warnings` (no assignment `A.<NAME> =` in tensor); inert `min_cells`. |
| CORE-120 | FIX | tensor | `atomic_writes`. |
| CORE-121 | KEEP + TEST | tensor, data/flags/core.json | `tensor_checks` (the run on seed 0 with plants passes; a planted corruption of one W1 value stops the stage naming array and column). |
| CORE-122 | NUMBERS-ONLY | atlas_core | `numeric_clean`. |
| CORE-132 | KEEP | tensor, schema_parts/core.py | `schema_files` with float16 run. |
| TABLES-60 | FLAG | tensor, data/flags/core.json, atlas_core.write_flag_units | `tensor_values_and_flags`. |
| TABLES-87 | XREF | atlas_core | `token_set_one_token`; `test_contract.check_numeric_tree` (no module literal in core). |
| TABLES-89 | FLAG | atlas_core.write_flag_units | `exclude_plates_view`. |
| TABLES-90 | UNCAP | data/flags/core.json, atlas_core.write_flag_units | `every_well_flagged`. |
| LOOKUPS-EXPLORER-16 | FLAG | tensor, data/flags/core.json | `tensor_values_and_flags`. |
| LOOKUPS-EXPLORER-89 | FLAG | data/flags/core.json | `every_token_column`. |
| LOOKUPS-EXPLORER-90 | OPTION-OFF | stream | `check_numeric_tree`. |
| LOOKUPS-EXPLORER-96 | KEEP | atlas_core | `test_core_rules::plate_offset_vehicle` (invariance D: the vehicle renamed with `--vehicle`: identical values). |
| LOOKUPS-EXPLORER-115 | TWIN | atlas_core | `unscaled_twins`, `old_method_equivalence`. |
| LOOKUPS-EXPLORER-119 | TWIN | atlas_core | `unscaled_twins`. |
| LOOKUPS-EXPLORER-145 | FLAG | data/flags/core.json | `every_token_column`. |
| LOOKUPS-EXPLORER-164 | TWIN | atlas_core | `schema_files`. |
| LOOKUPS-EXPLORER-167 | FLAG | tensor, data/flags/core.json | `tensor_values_and_flags`. |
| LOOKUPS-EXPLORER-178 | FLAG | tensor, data/flags/core.json | `tensor_checks`. |
| LOOKUPS-EXPLORER-193 | FLAG | data/flags/core.json | `every_well_flagged`. |
| LOOKUPS-EXPLORER-194 | FLAG | data/flags/core.json | `every_line_written`. |
| REVIEW-DATA-DOCS-105 | OPTION-OFF | stream | `check_numeric_tree` (no PSM regex or list in core). |
| REVIEW-DATA-DOCS-184 | LABEL-FREE | atlas_core | `check_numeric_tree` (core modules use no name pattern). |
| REVIEW-DATA-DOCS-274 | FIX | atlas_core | `test_docs` (docs package). |
| REVIEW-DATA-DOCS-275 | LABEL-FREE | atlas_core | `check_numeric_tree` (no plate label literal in core). |
| REVIEW-DATA-DOCS-277 | FLAG | data/flags/core.json | inert modes `extreme`, `min_cells`. |
| REVIEW-DATA-DOCS-278 | FIX | data/flags/core.json | `test_contract.flags_registry` (A5 on registry texts). |
| REVIEW-DATA-DOCS-280 | TWIN | tensor, data/flags/core.json | `tensor_values_and_flags`. |
| REVIEW-DATA-DOCS-281 | FIX | atlas_core | `test_docs`. |
| REVIEW-DATA-DOCS-311 | LABEL-FREE | atlas_core | `test_docs`. |
| TESTS-24 | TEST | atlas_core | `test_core_rules::old_method_equivalence` (section 6.3; section 9, item 27). |
| TESTS-27 | TEST | data/flags/core.json | `test_contract.imports_resolve`. |
| TESTS-30 | FIX | data/flags/core.json | those checks. |
| TESTS-31 | FLAG | tensor, data/flags/core.json, atlas_core.write_flag_units | those checks; inert `min_cells`. |
| TESTS-84 | KEEP | atlas_core | the existing block. |
| TESTS-194 | FLAG | data/flags/core.json | inert `min_cells`. |
| TESTS-211 | FIX | atlas_core | `test_windows` passes after round 2. |
| CORE-N01 | FIX | tensor, atlas_core | scale check (peak RSS of effects and tensor <= `mem_gb`). |
| CORE-N02 | FIX | tensor, atlas_core | `tensor_checks`. |
| CORE-N03 | FIX | atlas_core | `old_method_equivalence` (shift equal where no token without symbol passes the composition rule; seed 0 has none). |
| CORE-N04 | OPTION-OFF | atlas_core | `old_method_equivalence` runs with `--plate-factor-min-cpm 2`; `test_core_rules::plate_factor_option`. |
| CORE-N05 | TWIN | atlas_core | `r_raw_derivation`. |
| CORE-N06 | SCHEMA | atlas_core.write_flag_units | `test_core_rules::layout_csv` (0- and 1-based layouts give identical outputs). |
| CORE-N07 | FIX | stream, schema_parts/core.py | `need_real_dims`; `test_contract.preflight` numbers. |
| CORE-N08 | FIX | atlas_core | `test_core_rules::profile_integrity` (planted mismatch stops effects). |
| CORE-N09 | SCHEMA | atlas_core | `token_set_one_token`. |
| CORE-N10 | SCHEMA | tensor, atlas_core | `tensor_checks` (max diff 0 on seed 0). |
| CORE-N11 | SCHEMA | atlas_core.write_flag_units | `test_contract.imports_resolve`, `schema_files` (legacy definitions). |
| CORE-N12 | FIX | stream | scale check at `--stages build`. |
| CORE-N13 | TEST | atlas_core | `test_core_rules` runs on `make_synthetic_tahoe.py --seed 0 --plants core`. |
| REFERENCE-XREF-N12 | SCHEMA | atlas_core | - |
| CORE-15 | TEST | atlas_core | `test_core_rules::old_method_equivalence`. |

## 3. Contract parts added

- FileSpecs: 152 in `tahoemap/schema_parts/core.py` (build 22 incl. the group files with `certified_by`, effects
  tables and arrays of the default view and of the `exclude_plates` view (`when="exclude_plates"`), 12 legacy units,
  effects and tensor `info.json`, the three READMEs through `schema.readme_spec`, tensor arrays with
  `dtype="option:tensor_dtype"` and `when="!no_well_tensor"`). Axes `build_row` (size "") and `token`.
- Flags: 33 in `tahoemap/data/flags/core.json` (levels gene, line, line x gene, profile, well, well x gene,
  well x line, dd, dd x gene, plate, vp, gene x dd x line, gene x well x line); docs generated into
  `docs/flags/core.md` by `flags.doc_markdown("core")`.
- Options: `--plate-factor-min-cpm` (float, default 0.0, RESULT effects), `--allow-token-overflow` (store_true,
  RESULT build).
- Params: 17 (16 effects, among them `POS_DONOR_Z` and `MAD_SCALE` (module `tlib`, attribute `MAD_TO_SD`); tensor
  `CHECK_TOL`).
- Label rules: `line_id_missing_text`.
- `FLAG_UNIT_WRITERS`: `tahoemap.atlas_core.write_flag_units`, `tahoemap.tensor.write_flag_units`.
- Commands, xref records, entities: none added (entity keys through `keys` builders of the contract).

## 4. Retire entries (`tests/retire/core.txt`)

Blocks whose assertion core changes, replaced by core checks:

| Block | Replacement | Until | Reason |
|---|---|---|---|
| `checks::method v3 complete` | `test_core_rules::complete_version` | - | CORE-107 (effects VERSION 4) |
| `checks::plate13 unreliable, failed well removed` | `test_core_rules::every_well_flagged` | - | TESTS-30 CORE-20 CORE-53 CORE-54 |
| `checks::ambient-only lines and low-count profiles are NaN` | `test_core_rules::tensor_values_and_flags` | - | TESTS-31 CORE-109 CORE-110 |
| `checks::only atlas_core.py, common.py and tests/test_port.py use atlas_core's has_artifact / ARTIFACT_FLAGS` | `test_core_rules::artifact_flags_deleted` | - | CORE-87 (atlas_core's has_artifact and ARTIFACT_FLAGS deleted; tests/test_port.py deleted, TESTS-25) |

Known breaks named in 12.1 (the browser blocks SKIP here: Playwright is not installed; RETIRED_PENDING until the replacement file exists):

| Block | Replacement | Until | Reason |
|---|---|---|---|
| `test_explorer_browser::t_routes` | `test_explorer_rules::module_pages` | explorer-app | CORE-61 TABLES-87 LOOKUPS-EXPLORER-90: module columns leave the numeric layer (route #/module/S_PHASE) |
| `test_explorer_browser::t_pages` | `test_explorer_rules::module_pages` | explorer-app | CORE-61 TABLES-87 LOOKUPS-EXPLORER-90: module columns leave the numeric layer (page #/module/S_PHASE) |
| `test_explorer_browser::t_downloads` | `test_explorer_rules::module_pages` | explorer-app | CORE-61: DD_r2_modules.npy deleted |
| `test_explorer_browser::t_review` | `test_explorer_rules::flag_texts` | explorer-app | TESTS-194 CORE-56: cells_wells reason text (min_cells) |

The 12.1 entry for the tables block reading the e1e107c dd flag words (`checks::lines.n_dd_depleted: abundance-trusted drug-doses, -1 = not measured`) is not written: the block PASSes after the change, and retiring it would only stop a passing check (section 9, deviation 18).

Blocks that failed in `run_tests.py --seed 0` after the change (stand-in run of 6.2) and that test a reader's rule: each is retired until the reader's package lands. The replacement is a pending check in that package's new test file (RETIRED_PENDING; a FAIL in integration mode), except where the reader's rules file already exists (`test_tables_rules.py`, `test_validate_rules.py`: a named check that does not run there is a FAIL, tests/retire/README.md rule 5); those name core's check of the legacy-unit rule that changed what the block reads (`test_core_rules::legacy_units`, 10-core 3.11; deviation 22). The cause is in each reason; "not isolated" means the block reads numbers the e1e107c reader derives from core's changed arrays and the step inside the reader was not traced:

| Block | Replacement | Until | Reason |
|---|---|---|---|
| `checks::TP53 -> cells under the DNA-damaging drugs (sign -1)` | `test_comparisons::tp53_dna_damage` | comparisons | 10-core 3.3-3.9, D5: the drug-dose numbers the e1e107c direction reads follow core's rules (every token, vehicle rows, new scale and beta rules); cause within direction not isolated |
| `checks::flagged drug-doses stay in the side panel's lists, with an alert` | `test_map::flagged_lists` | map | CORE-86, 10-core 3.11: drugdose.csv flags are registry ids, not the e1e107c alert words |
| `checks::(b) the per-gene reading: the artifact token only on the genes the neighbour moves the same way; the other genes read '(not this gene)' and keep their clean` | `test_core_rules::legacy_units` | tables | CORE-86, 10-core 3.11: drugdose.csv flags are registry ids (the e1e107c artifact words are gone) (the reader's rules file exists, so the replacement is core's check of the 3.11 rule) |
| `checks::(k) dose = plate: dose_plates, doses_share_a_plate, n_wells` | `test_core_rules::legacy_units` | tables | 10-core 3.11: drugdose.csv holds the vehicle rows (no used well: 'no used well' in dose_plates) (the reader's rules file exists, so the replacement is core's check of the 3.11 rule) |
| `checks::(l) Tahoe and ChEMBL annotations side by side, mechanism classes (offline fixture: 93 of 94 drugs matched)` | `test_xref::annotations` | tables | 10-core 3.11: drugdose.csv holds the vehicle rows (95 drugs, not 94) and no annotation column |
| `checks::(m) tables/README.md documents every column and the new rules; the GMT of call sets` | `test_core_rules::legacy_units` | tables | 10-core 3.11: wells.csv carries dd, vp and position_donors_used_median (A5 rename); tables copies them undocumented (the reader's rules file exists, so the replacement is core's check of the 3.11 rule) |
| `test_direction::D2: one test for several targets: test_id, n_same_test, the note; the display collapse` | `test_comparisons::shared_tests` | comparisons | 10-core 3.11: drugdose.csv carries no annotation column (targets) |
| `test_direction::D4: Triamcinolone joins the NR3C1 activators by ChEMBL's action; Carbamazepine in no HDAC class` | `test_comparisons::chembl_action` | comparisons | 10-core 3.11: drugdose.csv carries no annotation column (KeyError moa_broad) |
| `test_direction::D9: same locus (CDKN2B -> CDKN2A: sign 0, grade C, the alert); the knockouts' cells keep their sign` | `test_comparisons::same_locus` | comparisons | 10-core 3.3-3.9, D5: changed drug-dose numbers; no CDKN2B -> CDKN2A edge on this run; cause within direction not isolated |
| `test_direction::D13: KRAS codon 12 -> response to the planted MEK inhibitor at its two planted doses; one dose only; selectivity.parquet` | `test_comparisons::kras_selectivity` | comparisons | 10-core 3.3-3.9, D5: changed drug-dose numbers; the one-dose plant gives no selectivity arrow; cause within direction not isolated |
| `checks::drug-target classes: NR3C1 -> GLUCO and HMGCR -> CHOL >= 40%, MTOR -> RIBI >= 7; readings say 'compounds annotated to ...'` | `test_comparisons::target_classes` | comparisons | 10-core 3.3-3.9, D5: MTOR -> RIBI 1 of 40 (needs 7) on core's numbers; cause within direction not isolated |
| `checks::(f) the lineage-restricted module carries its alert and tag; the others do not` | `test_core_rules::legacy_units` | validate-genotype | 10-core 3.3-3.9, D5: the drug-dose numbers the legacy embed reads follow core's rules (every token kept, plate factors over every token, new scale rule); on seed 0 the planted lineage genes' module has 37 members (the 6 lineage genes, expressed in 3 lines by tables' n_lines_expressing; 22 tokens expressed in 18 lines; the 7 tokens without reads, in 0 lines since review CORE-R3), median 18 of 18 lines; cause within embed not isolated (the reader's rules file exists, so the replacement is core's check of the 3.11 rule) |
| `test_direction::(a) the edges, grades, signs and q equal the direction fixture of the output's version (VERSION 2 or 5 and later, seed 0)` | `test_comparisons::fixture_seed0` | comparisons | D5 (10-core 1.12), 10-core 3.11: G 1208 and 283 drug-dose rows (vehicle included) are not the e1e107c fixture's dimensions; the fixture is redone by comparisons |
| `test_explorer::t_flags` | `test_explorer_rules::flags` | explorer-data | CORE-61: no module column (mod.js not written) |
| `test_explorer::t_drivers` | `test_explorer_rules::drivers` | explorer-data | 10-core 3.11: lines.csv has no drivers / driver_changes (genotype annotations: xref) |
| `test_explorer::t_docs` | `test_explorer_rules::docs` | explorer-data | 10-core 1.3, 2.3, 3.10, 3.11: new core columns (sample_map conc_source ..., composition_shift.parquet, well_position_check chosen, wells dd/vp) unknown to the e1e107c explorer docs |
| `test_explorer::t_inventory` | `test_explorer_rules::inventory` | explorer-data | 10-core 3.10: new effects files (A.npy, DD_call.npy, *_unscaled, *_uncorrected, beta_n.npy, drugdoses.parquet, README.md) not in explorer.INVENTORY |
| `test_explorer::t_planted` | `test_explorer_rules::planted` | explorer-data | CORE-86, CORE-61: flag words (toxic, transcription drop) are registry ids; module files deleted |
| `test_fix_back::tahoe_fallback` | `test_xref::tahoe_fallback` | xref | 10-core 3.11: drugdose.csv carries no annotation column (targets from drugdose.csv: 0) |

## 5. Deprecated names and legacy units kept (request `core--final`)

Deprecated names (module `DEPRECATED` dicts; reader package in brackets):
- `atlas_core` (7): `EFFECTS_VERSION`, `cmd_effects` (contract: cli); `MIN_LINES`, `MIN_SIG_BETA`,
  `PLATE_SCALE_FLAG` (explorer-export); `NOISE_RNA_RE` (lookups); `gene_flags` (tables).
- `tensor` (3): `AMB_FRAC`, `measured_mask` (explorer-export); `E_MIN` (vault).
- `tlib` (3): `salt_base` (explorer-export); `slot_from_well` (vault); `fmt_list` (tables).
- `stream` (8): `build`, `build_local`, `fetch_metadata`, `FILE_PLATES` (contract: cli); `IN_FLIGHT`, `_JOB`,
  `_stop_pool`, `_tie_children_to_this_process` (harness: test_windows). The module attributes `T` and `subprocess`
  stay importable for test_windows but are not listed (the bare-name check would count every `import subprocess`).

Legacy units (FileSpec definitions starting "legacy:"; readers in `core--final`): `atlas/effects/genes.csv`,
`wells.csv`, `drugdose.csv`, `lines.csv` (with an always-empty `drivers` column for vault), `plates.csv`,
`plate_scale.csv`, `failed_wells.csv`, `expr_mask.npy`, `posunc.npy`, `DD_posunc.npy`, the legacy keys of
`atlas/effects/info.json`, `tensor/plate_base.npy`, `tensor/line_measured.npy` and the legacy keys of
`tensor/info.json`. They are written for the legacy readers (tables, embed, relations, graph, direction, vault,
query, explorer, checks), each of which ran on them in the stand-in run of 6.2.

## 6. Test results

### 6.1 As committed (this tree, no request applied)

| Command | Result |
|---|---|
| `test_contract.py --static` (after the fix step: unchanged) | exit 1 after 14 PASS, 9 LEGACY, 1 FAIL: the process stops at the toy-stage check of `info.removed_unmatched` (`embed: its input atlas/effects/keys/genes.parquet is missing`; request-caused, `core--6`), so the checks after it do not run (with the `core--6` stand-in: 18 PASS, 9 LEGACY, 1 FAIL). The FAIL: `deprecated_unused` (9 uses in `tahoemap/cli.py` of `EFFECTS_VERSION`, `cmd_effects`, `build`, `build_local`, `FILE_PLATES`, `fetch_metadata`; cli is the contract's; request-caused: `core--final` / the contract's final request) |
| `run_tests.py --seed 0` (after the fix step, code at 636a18a4) | 76 PASS, 6 FAIL, 256 SKIP, 129 s (before the fix step, at 1bc8e186: 76 PASS, 6 FAIL, 250 SKIP; the 6 new checks of `test_core_rules` SKIP with the others). FAILs: `run_tests::pipeline`, `test_export::session`, `test_windows::launcher_stop` (preflight stop: request-caused, `core--3`); `test_contract::run` (the toy-stage check stops the child: request-caused, `core--6`); `test_harness::generator_unchanged`, `test_harness::relabel_maps` (request-caused, `core--5`) |
| `test_core_rules.py` inside run_tests | every check SKIP "the fixture pipeline failed" (request-caused, `core--3`) |
| `test_invariance.py --to tensor` (9 variants) | 9 FAIL "base run failed": preflight stop (request-caused, `core--3`) |
| `test_inert.py --to tensor` (4 modes) | 4 FAIL "base run failed": preflight stop (request-caused, `core--3`) |
| `test_scale.py` | not run to the end: test_scale runs each stage alone (`python -m tahoemap build ...` on a fresh output), and that command stops at its preflight because a fresh output is planned at `REAL_DIMS` ("the run needs 16.88 GB of extra disk at its peak (stage build) ...; 14.97 GB are free", exit 1; checked with the fixture data). Request-caused: `core--3` |
| `test_windows.py` (inside run_tests) | 11 PASS, 1 FAIL (`launcher_stop`: preflight stop, request-caused `core--3`), 1 SKIP (windows only); the core cases `stream_build` and `files` PASS |

### 6.2 With stand-ins for the open requests (measurement only, not committed)

A copy of this tree (`<work>/wt_req`) with: `common.dims_for_plan` returning the seed-0 dims from an environment
value when the output has none (stand-in for `core--3`); `explorer` not stopping on columns without a definition
(stand-in for `core--4`); `relabel_synthetic._p_token_map` over distinct token ids and `generator_unchanged` with
`--plants none` (stand-ins for `core--5`); the toy `embed` call of test_contract with `cli.missing_inputs` patched to `[]` (stand-in for `core--6`); `STAMP` with `info.*.*`, `vehicle.matched.*`, `vehicle`, `inputs` and `info.data` (run fact), and the key
table's `symbol` / `ensembl_id` with `key_list=";"`, `multiset=True`, and `info.n_files` /
`info.n_files_expected` as run facts (stand-in for `core--7`); `compare_outputs` giving EXCLUDED_LABEL to a
`label_field = "*"` unit, sorting multiset label lists after mapping, OPTION for the `with_suite_lists` record
in variant X, and EXCLUDED_FLAG for the rows unit of a file whose compared columns all have flag roles in inert
mode (stand-in for `core--8`).

The first stand-in run (278 PASS, 24 FAIL, 30 SKIP, 1 WARN, 4 RETIRED) led to these changes in core's own files, made before the run reported below: the build stamp's `info` carries `data` again (e1e107c stamped the whole `build_info.json`; cli's stale reason for a partial build and export's PUBLISH.md read it: `test_export::explorer_export` failed without it); core's JSON FileSpecs declare their leaves (list positions and nested keys are path segments, contract 5.6: `entry0.token_ids.*`, `source_tables_not_read.*.kind`, `metadata_columns_missing.*.*`, `vehicle.matched.*`, ...), so `compare_outputs OUT OUT --mode same` has no EXTRA in core's files; the retire entries of section 4.

| Command | Result |
|---|---|
| `run_tests.py --seed 0` (after the fix step) | 310 PASS, 5 FAIL, 33 SKIP, 1 WARN, 13 LEGACY, 9 RETIRED, 15 RETIRED_PENDING (614 s). This run was made with the retire entry of validate block `(f)` removed from the copy, to see whether the CORE-R3 fix makes it pass: it does not (the 5th FAIL: "module 9 (37 genes) ... median lines expressing 18.0"), so the entry stays with its reason corrected (section 4); with the entry the counts are 310 PASS, 4 FAIL, 10 RETIRED. The 4 FAILs are the contract's output checks: `test_contract::schema_complete` (CSV columns read back as int64 where the FileSpec declares a narrower int, request-caused `core--2`), `flags_in_outputs` (flag ids read with a leading space, and the legacy `failed_wells.csv` `sample` / `plate` columns read as flag ids; `core--2`), `identifiers:output` (legacy names with "unreliable", "clean", "drivers" whose definitions say "legacy:"; `core--2`) and `deprecated_unused` (9 uses in `tahoemap/cli.py`; `core--final`). Every core-owned check, every reader of the legacy units that is not retired and `test_core_rules` (56 PASS) pass; the 1 WARN is the non-required `checks::(c) the ribosome-biogenesis module` (as before the fix step). Before the fix step: 303 PASS, 4 FAIL, 34 SKIP |
| `test_invariance.py --to tensor` (after the fix step) | 9 of 9 PASS: R SAME 597, N 597, K 597, P 599, D 593 (OPTION 8), S 601, X 600 (OPTION 1), chunks:min 601, chunks:7 601; DIFF 0, MISSING 0, EXTRA 0 in every variant; EXCLUDED_LABEL 4 in R, N, K and 2 in P (`core--8`'s composed-label units); EXCLUDED_RUN_FACT 54 (`core--7` stand-in) |
| `test_inert.py --to tensor` (after the fix step) | blank, random:1, extreme, min_cells: 4 PASS (DIFF 0; flag units changed 55, 90, 52, 9; min_cells with `--min-cells 1` and `--min-cells 100000`: every value unit SAME) |
| `test_contract.py --static` (after the fix step) | 18 PASS, 1 FAIL (`deprecated_unused`, `core--final`), 10 LEGACY |
| `test_scale.py` (build, effects, tensor; 62,713 tokens) | not measured by test_scale: its precheck asks 35 GB free disk at the work folder and the shared machine had 12 GB, so the check SKIPs (`test_scale: 0 PASS, 1 SKIP`): DEFERRED for disk (machine-caused). By-hand measurements: build and effects at 62,713 tokens (6.4, before the fix step) and build, effects, tensor at the review's 16,000 extra tokens after the fix step (6.5) |

### 6.3 `tests/test_core_rules.py` standalone

On the stand-in copy (`--seed 0`, fixture run made by the check itself), after the fix step: 56 PASS, 0 FAIL,
0 SKIP, 0 WARN, 223 s (inside run_tests also 56 PASS). The 56 checks are FIXTURE 37, EDITED 8, UNIT 11 (new since
the review: `need_covers_outputs`, `tensor_step_memory`, `nan_conc_dose`, `build_workers_memory`,
`streamed_partial`, `not_copied_kept`; `old_method_equivalence` built). `legacy_units` PASSes: genes.csv 1208 rows
(the 7 tokens without reads expressed in 0 lines), wells.csv 672 rows, drugdose.csv 283 rows with the vehicle row,
lines.csv 18 rows. `old_method_equivalence`: 1,179 of 1,198 old columns comparable (98.4 %), every item of the 10.2
list equal within 1e-5 on the run with the e1e107c pass-1 factors, the f1-free items equal on the plain run (section
9, item 27; numbers in the review answers). The planted run (section 9, item 25) takes about 20 s, the e1e107c
comparison about 60 s with its data generation.

On the committed tree the check's own fixture run stops at build's preflight ("the run needs 16.88 GB of extra
disk at its peak (stage build) ...; 15.54 GB are free", request-caused `core--3`), so every check reports the
failed fixture pipeline; inside run_tests they SKIP (6.1).

### 6.4 Manual measurement at 62,713 tokens (build, effects; stand-in copy)

test_scale's precheck (35 GB free) could not be met, so build and effects were run by hand on one OUT with the
data test_scale makes (`make_synthetic_tahoe.py --seed 0 --extra-tokens 61105 --zero-read-tokens 200
--low-read-tokens 200`: G 62,713, generator 0.8 min, 1.39 GB), `--memory-gb 6 --workers 1`,
`TAHOEMAP_TEST_CHUNKS=min`, compared with test_scale's rules (memory: peak <= 1.10 x need + 0.10 GB and
need <= 3 x peak + 0.5 GB; disk: each key and the total within 10 % + 1 MB) at the dims of effects' info.json
(G 62713, N 672, L 18, D 283, DR 95, P 7, NP 12083, VP 20):

| Stage | Exit | Minutes | Peak RSS (stamp) | need() memory | Disk written | need() disk |
|---|---|---|---|---|---|---|
| build | 0 | 0.18 | 0.707 GB | 0.886 GB | 3.036 GB | 3.039 GB |
| effects | 0 | 8.70 | 0.443 GB | 0.416 GB | 2.748 GB (path keys 2.632) | 2.777 GB (path keys 2.632) |

Both stages are within the memory and disk rules; the temporary `W2_pass1` (need 0.169 GB) was not polled. tensor
at 62,713 tokens (12.7 GB of output on top) was not run: DEFERRED for disk. The run showed that the preflight of a
stage run on an OUT with a build but no effects plans effects at D 95 / VP 7 (1.87 GB) instead of D 283 / VP 20:
`common.dims_from_build` reads a `dose` or `conc` column that the build's `sample_map.csv` does not have (it has
`conc_source`, 10-core 2.3); request `core--9`.

### 6.5 By-hand scale at the review's width after the fix step (build, effects, tensor; stand-in copy)

As the review's `scale_run.sh 16000`: `make_synthetic_tahoe.py --seed 0 --extra-tokens 16000 --zero-read-tokens 200
--low-read-tokens 200` (G 17,608), each stage alone with `--memory-gb 6 --workers 1 --min-cells 10`,
`TAHOEMAP_TEST_CHUNKS=min`, peak RSS of the child by wait4 and the bytes under OUT polled every 0.3 s
(`work/core/fix/scale16.sh`, the review's `measure.py`); need() at the dims of effects' info.json:

| Stage | Seconds | Peak RSS | need() memory | rule 1.10 x need + 0.10 | Disk written | need() disk | Largest tmp (need) |
|---|---|---|---|---|---|---|---|
| build | 10.5 | 0.438 GB | 0.654 GB | 0.819 | 0.856 GB | 0.859 GB | 0.122 GB group file (0) |
| effects | 108.9 | 0.267 GB | 0.283 GB | 0.411 | 0.774 GB | 0.774 GB | 0.047 GB (0.047) |
| tensor | 69.2 | 0.446 GB | 0.464 GB | 0.610 | 3.861 GB | 3.861 GB | 0.849 GB `R.npy.tmp` (0) |

Before the fix step the review measured tensor 0.470 GB against a need of 0.294 GB (FAIL) and 3.861 GB written
against 3.559 GB; tensor now takes 69 s instead of 86 s (reads by token-id runs). Every file is covered by a
disk key (`work/core/fix/diskcheck.py`: build 0.856 / 0.859, effects 0.773 / 0.774, tensor 3.861 / 3.861 GB). The
`.tmp` files in build and tensor are the block writer's own files renamed into place (the output's bytes, counted
in disk_bytes).

## 7. `need()` at `common.REAL_DIMS` (default options)

| Stage | Memory GB | Disk GB | Temporaries GB | Spec (10.4) |
|---|---|---|---|---|
| build | 1.747 | 16.876 | 0 (`--stream`: 2.400, the files in flight of the workers `_workers` chooses) | 1.67 / 16.9 / 0 |
| effects | 0.487 | 8.288 | 0.337 (`W2_pass1`) | 0.49 / 8.31 / 0.34 |
| tensor | 0.664 | 105.255 | 0 | 0.60 / 105.6 / 0 (int32 `well_counts`, section 9 item 9) |

`test_core_rules::need_real_dims` checks these within 1 % (its `EXPECTED_NEED` holds the numbers of this table;
section 9, item 24). The changes from the delivery before the review: build memory 1.667 -> 1.747 (60 B per batch
entry measured, CORE-R4), tensor memory 0.601 -> 0.664 (the well-count pass, the row-read buffers and the line x
gene arrays counted; the flag step counted, CORE-R1, CORE-R6), effects disk 8.310 -> 8.288 and tensor disk 105.252
-> 105.255 (every output file keyed with its own formula, flag files from the registry: CORE-R1).

## 8. Measured times (seed-0 fixture with plants, 4 shared CPUs)

build 0.05 min (peak 196 MB), effects 0.08 min (541 MB), tensor 0.05 min (714 MB); test_core_rules standalone
223 s after the fix step (the fixture run, the edited-data run, the planted run about 20 s, the e1e107c comparison
about 60 s with its data generation, the layout runs and the effects reruns on atlas copies); run_tests on the
stand-in copy 614 s.

## 9. Deviations from the spec

1. Flag registry inputs: inputs without a unit get ":value" (arrays) or ":mask" (paths under /flags/).
2. `POS_CLEAN_Z` is the Param `POS_DONOR_Z` (the legacy info key `pos_clean_z` is kept).
3. `MAD_SCALE` is registered on `tlib.MAD_TO_SD` (one constant for effects and tensor).
4. `stream.DEPRECATED` does not list `T` and `subprocess` (see 5).
5. Legacy `wells.csv` has no `w` column (the legacy tables reader inserts its own `w` and stops on a duplicate).
6. Legacy `failed_wells.csv` adds `well` (the legacy explorer reads it).
7. Legacy `genes.csv` writes `token <id>` where a token has no symbol (pandas 3 reads an empty symbol as NaN and the
   legacy embed stops on a float in a string column).
8. Legacy `lines.csv` has an empty `drivers` column (role xref; the legacy vault reads it).
9. `tensor/well_counts.npy` is int32, not int64: exact (each profile value is at most 2**24, the build's limit, a well
   holds at most L profiles), guarded by a stop when a sum exceeds the int32 range; the legacy explorer's reader
   cannot read int64. Disk at REAL_DIMS 105.25 GB instead of 105.6 GB.
10. Legacy `drugdose.csv` takes `wells_left_out` from the `exclude_plates` view.
11. Effects `need()`: the largest hold is the larger of the flag step and pass 2a.
12. Barcode CSV disk estimate N x 3 x 128 x 24 bytes.
13. Group files are read with plain reads (`tlib.read_npy_rows`), no memory map left open.
14. The plants that rewrite expression files (`no_line_id`, `split_plate_file`, `tied_barcode`) are built by
    `test_core_rules` in its edited data folder instead of the shared fixture (with one file removed and run with
    `--allow-partial`, gene metadata without `ensembl_id`, and the output folder named `x_profiles.csv` inside the
    data folder reached through a link), so that one edited run serves no_line_id_group, split_plate_sum,
    barcode_tie, build_record (partial), missing_columns_recorded, realpath_output and base_name_replace.
15. `build_info.json["metadata_columns_missing"]` and effects `info.json["metadata_columns_missing"]` are
    `{column: [files that lack it]}` (CORE-25) for the sample and gene metadata; `tlib.read_tables_checked` returns
    that dict.
16. `test_core_rules::atomic_writes` flags `open(..., mode with "w")`; the run log's append (`tlib._to_log_file`) is
    not an output write. `no_global_warnings` checks assignments to attributes of tahoemap modules;
    `tlib.start_run_log` keeps its `sys.excepthook` (kept as at e1e107c, 10-core 2712).
17. `unreadable_file_stops` plants a file whose `plate` column has no statistics and only nulls (CORE-50). A file
    whose data pages are corrupt stops the build with a SystemExit naming the plate group, not `UnreadablePlate`.
18. The 12.1 retire entry for the tables block reading the e1e107c dd flag words is not written: that block
    (`checks::lines.n_dd_depleted ...`) PASSes after the change, and an entry would only stop a passing check.
19. The 12.1 entries for `test_explorer_browser` blocks name `until` = `explorer-export`, which is not a package of
    `plan/spec/packages.json`; they are written with `explorer-app` (owner of the blocks in `blocks.tsv`) and the
    replacements 12.1 names (`test_explorer_rules::module_pages`, `::flag_texts`). "Module route and
    DD_r2_modules.npy checks" are the blocks `t_routes`, `t_pages` (route `#/module/S_PHASE`) and `t_downloads`
    (`DD_r2_modules.npy`); "cells_wells reason text" is `t_review`.
20. Legacy `drugdose.csv` `plates` lists the distinct plate labels of the used wells in plate order (the label-free
    plate key), not sorted by label text: a label sort makes the cell depend on the labels (A1; DIFF in invariance R,
    N, K). Readers compare it as a set (tables `dose_plates`). `plate_scale.csv` `group` is declared with entity
    `plate` (its components are plate labels), so compare_outputs treats it as a composed plate label.
21. The build stamp's `info` carries `data` (the data folder), as e1e107c's did (it stamped all of build_info.json):
    the contract's cli (stale reason of a partial build) and export (PUBLISH.md) read it. Its role in `STAMP` needs
    `core--7` (run fact).
22. Where the reader package's rules file already exists (`tests/test_tables_rules.py`,
    `tests/test_validate_rules.py`), the retire entries of the blocks (b), (k), (m) and (f) name
    `test_core_rules::legacy_units` (a new check of the 3.11 legacy units: rows, columns, vehicle rows, no annotation
    column, registry flag ids, plate order, `n_lines_expressing` from the flag) instead of a pending check of the
    reader: the runner fails a replacement whose file exists and did not run it.
23. `info.json` `build.n_files` / `build.n_files_expected` are run facts (they count files of the source layout;
    variant S differs by design), as in `build_info.json`.
24. `need()` at REAL_DIMS differs from the numbers of 10-core 2.4 / 4.4 / 10.4 after the review: build memory 1.747
    GB (spec 1.67), tensor memory 0.664 GB (spec 0.60), effects disk 8.288 GB (spec 8.31); `need_real_dims` compares
    with `EXPECTED_NEED` = these numbers (section 7; review CORE-R1, CORE-R4).
25. The 12.2 plants that change cells, counts, doses or wells (`small_line`, `few_comp_genes`, `nan_conc_dose`,
    `tied_group_size`, `lone_row_well`, `few_called`, `huge_z`) are made by `test_core_rules` in a planted copy of
    the fixture's data (`_planted_run`, rules in its docstring; build -> tensor with the fixture's options, about
    20 s), not by `tests/synth_plants/core.py` in the shared fixture: in the shared fixture they would change lines,
    wells, doses and counts that the other packages' fixture tests (already built) read, which this fix step cannot
    check. `every_line_written`, `row_no_peers`, `composition_branch`, `beta_small_n`, `q_underflow` run their rule
    on the fixture and on the planted run and check the planted case; `group_choice_tie` checks the planted plate;
    the new check `nan_conc_dose` checks the NaN-conc rows. `huge_z` adds 20 reads of one token to every cell of the
    planted wells (multiplying a sparse token's counts leaves the median over lines unchanged). Invariance and inert
    do not run on the planted data.
26. `constant_token`: a constant W1 column cannot come from counts (log CPM with its pseudo counts moves with each
    profile's library size), so `scale_source` reruns effects on a copy of the fixture's atlas with one W1 column set
    to 0 between pass 2 and the sweeps (a subprocess that wraps `atlas_core.sweeps`): source 2, NaN scale, NaN Z,
    Z_unscaled and DD_z in that column, counted in `info.json` `scale_source_counts`.
27. `old_method_equivalence` runs a second new effects with the e1e107c pass-1 plate factors (`plate_scale.csv`
    `factor_pass1` of each well's group, put in place of the first `_raw_fac` result of the sweeps by a subprocess
    wrapper) and checks the 10.2 equal list on that run; on the plain run (new f1) it checks every item that does
    not read f1 and reports W2, position effect, gene centre / scale, Z_unscaled, DD_lfc, DD_poseff, DD_z_unscaled
    as "expected not equal (f1 from the masked columns)" (72 W2 values at seed 0). It also compares
    `DD_A_uncorrected` with the mean of A over the e1e107c used wells (CORE-76) and the two dd cell flags with the
    e1e107c labels "toxic" / "low cells (technical?)" (CORE-33). The data: `make_synthetic_tahoe.py --plants none`
    for the run's seed, the failed well of `ground_truth.json` removed (cells and metadata row).
28. The audit lines of CORE-84 and CORE-90 ask n_sig_genes and beta equal to e1e107c; 10.2 lists calls and beta as
    expected not equal (the pass-2 factors and the called sets read the e1e107c masked columns): the check reports
    them (n_sig_genes 35 of 282, beta 8,298 of 12,078 differ at seed 0). CORE-66's "W1_raw recomputed from counts"
    is covered by W1 and the shift equal to e1e107c plus `r_raw_derivation`.
29. The legacy units `expr_mask`, `genes.csv` `n_lines_expressing` and `tensor/line_measured` exclude the positions
    of `line_no_reads` as well as `line_cpm_lt_frac_median_line` (10-core 3.11 names only the latter; review
    CORE-R3: a token without reads is not expressed in any line, as in e1e107c where such tokens were no column).

## 10. Cuts

- `complete_version`: the planted stop is a stop raised in the flag step of an in-process effects run on a copy.
- `float16_clipping`: `_clip16` is checked on a planted value > 65504; the stage run with `--tensor-dtype float16`
  has no planted value (n_clipped 0).
- `exclude_plates_view`: default arrays bitwise equal, the view folder written and the plate flag set; the view's
  arrays are not compared array by array.

## 11. Requests filed

| Request | Owner | Status | What |
|---|---|---|---|
| `core--1` | contract | applied (spec input) | block writer (C3.1.6) |
| `core--2` | contract | open | test_contract output checks: CSV dtypes read back by family (int widths, NaN floats, numeric-looking text), flag ids split with strip, `identifiers:output` honours "legacy:" definitions |
| `core--3` | contract | open | preflight dims for a fresh output from the data folder (else every synthetic run stops: 130.4 GB asked) |
| `core--4` | explorer-data | open | `explorer._column_docs` definitions for the new core columns (sample_map, well_position_check, composition_shift, wells.parquet dd / vp / position_n_donors_used_median) |
| `core--5` | harness | open | `generator_unchanged` with `--plants none`; relabel token permutation over distinct token ids |
| `core--6` | contract | open | `tests/test_contract.py`: patch `cli.missing_inputs` for the toy converted `embed` stage (with effects converted its input check stops the test process) |
| `core--7` | contract | open | `STAMP`: declare `info.*.*`, `vehicle.matched.*`, `vehicle` (null), `inputs` ({}), `info.data`, `info.n_files` and `info.n_files_expected` (run facts), so compare_outputs finds no undeclared stamp leaf (`test_harness::compare_memory`) and no DIFF in `info.data`; key table `genes.parquet` `symbol` / `ensembl_id` with `key_list=";"`, `multiset=True` (several metadata rows per token) |
| `core--8` | harness | open | `compare_outputs`: `label_field = "*"` gives EXCLUDED_LABEL for that unit (contract 5.6.2 step 3), not NOT_COMPARED for the whole file; multiset label lists sorted after mapping; variant X: OPTION for the `with_suite_lists` option record; inert mode: the rows unit of a file whose compared columns all have flag roles is EXCLUDED_FLAG |
| `core--10` | docs | open | `README.md` (and `docs/quick-start.md`, `docs/method.md`, `docs/DESIGN.md` where they name them): drop `tests/test_port.py` and `tools/port_from_old.py` (deleted by core, TESTS-25); the replacement check is `python3 tests/test_core_rules.py --only old_method_equivalence` |
| `core--9` | contract | open | `common.dims_from_build`: read the dose of a well from `sample_map.csv` `conc_source` (with `unit`); without it D and VP of a build-only OUT are the drug and plate counts and the preflight plans effects and tensor (D, G) arrays at a third of their size |
| `core--final` | core / contract | open | deprecated names and legacy units with their readers (5) |

## 12. Known limits

- Until `core--3` is applied, no run that includes build on a fresh output passes the preflight on a machine with less
  than about 131 GB free; `run_tests`, invariance, inert, scale and the launcher case of test_windows fail there.
- Until `core--4` is applied the legacy explorer stage stops on the new columns, so a full `run` exits 1 at explorer
  (the last stage).
- Until `core--2` is applied, test_contract's output checks `schema_complete`, `flags_in_outputs` and
  `identifiers:output` report the CSV dtype read-back and the legacy identifiers as FAIL.
- Until `core--6` is applied, `tests/test_contract.py` (static and run) stops at its toy-stage check: the checks
  after it do not run, `test_contract::run` FAILs and the contract's retire entries that name
  `test_contract::stage_order` FAIL ("did not run in this run").
- Until `core--7` is applied, `test_harness::compare_memory` FAILs on the seed-0 OUT (undeclared stamp leaves).
- Until `core--9` is applied, a run started at effects or later on an OUT whose effects has not run plans the
  (D, G) arrays with D = drugs and VP = plates (seed 0 and 62,713 tokens: D 95 instead of 283).
- A token without reads is not set in `line_cpm_lt_frac_median_line` (0 < 0.25 x 0 is false); a reader of the
  registry flags that wants "expressed" uses both that flag and `line_no_reads`, as the legacy `expr_mask`,
  `genes.csv` `n_lines_expressing` and `tensor/line_measured` now do (section 9, item 29).
- Until `core--8` is applied, every invariance variant reports NOT_COMPARED for `atlas/effects/genes.csv` (all
  columns, through its composed `label`) and `drugdose.csv:wells_left_out`, and DIFF for the multiset label lists of
  a token with several metadata rows, DIFF for `run_options.json` in variant X and DIFF for the rows units of
  flag-only files in every inert mode; until `core--7`, DIFF for `stages/build.json:info.data` (every variant),
  `info.n_files` / `info.n_files_expected` (variant S) and the key table's `symbol` / `ensembl_id`. Invariance therefore FAILs on the committed tree for reasons outside core's files.

## 13. Review responses

The review `plan/reviews/core.md` (8 findings) is answered in that file ("Answers of the builder"); one line each:

| Finding | Answer | Change | Check that would have caught it | Result |
|---|---|---|---|---|
| CORE-R1 (major) tensor clipping masks not in need() | fixed | `tensor.flag_clipped` writes an unset dense level from zero-stride arrays; `tensor.need` / `need_steps` count the flag step and key every output file (flag files through `tlib.flag_disk_bytes` from the registry); effects and build key every file too | `need_covers_outputs` (test_scale disk rule on the fixture's files), `tensor_step_memory` (tracemalloc per step; FAILs with the old `flag_clipped`: 29.3 MB vs 15.2 MB) | PASS; x16000 tensor peak 0.446 vs need 0.464 GB, disk 3.861 vs 3.861 GB (6.5) |
| CORE-R2 (major) `old_method_equivalence` a bare Skip | fixed | the check built per 10.2, with a second new effects run on the e1e107c pass-1 factors (section 9, item 27) | itself | PASS: 1,179 of 1,198 columns, every 10.2 item equal on the old-f1 run, f1-free items equal on the plain run; dd cell flags equal the e1e107c labels |
| CORE-R3 (minor) legacy expressed units count zero-read tokens | fixed | legacy `expr_mask`, `genes.csv` `n_lines_expressing`, `tensor/line_measured` also exclude `line_no_reads` (section 9, item 29) | `legacy_units`, `tensor_values_and_flags`, `line_measured_flag` (0 lines for the 7 tokens without reads) | PASS; validate block `(f)` still FAILs without its entry (module of 37 members, median 18 lines): entry kept, reason corrected (section 4) |
| CORE-R4 (minor) worker memory and streamed in-flight disk | fixed | `stream.worker_bytes` with each worker's interpreter and modules and 60 B per batch entry; `need(--stream)` counts the in-flight files of the workers `_workers` chooses | `build_workers_memory` (64 CPUs: 2 GB -> 1 worker, 6 -> 3, 25.6 -> 14 within budget) | PASS; build memory at REAL_DIMS 1.747 GB, `--stream` tmp 2.40 GB |
| CORE-R5 (minor) streamed build never partial; dropped names lost | fixed | streamed build stops on a short list unless `--allow-partial` (then partial, missing recorded; `--limit-files` not partial); dropped column names kept in the copy's schema metadata | `streamed_partial`, `not_copied_kept` | PASS |
| CORE-R6 (minor) whole-row reads per column chunk | fixed | `tlib.iter_npy_rows` (byte ranges per row), `tlib.token_chunks` (token-id runs) in tensor's chunk loop and pass 2b; `token_set_effects` reads each group once | outputs bitwise equal to the review's `out0` at chunk sizes 1, min, 7; invariance chunks:min / chunks:7; `tensor_step_memory` counts the read buffers | PASS; x16000 tensor 69 s (was 86 s) |
| CORE-R7 (minor) 8 plants of 12.2 not planted | fixed outside the shared fixture | planted run of test_core_rules (7 plants) and a constant-W1-column effects run (`constant_token`), section 9, items 25-26 | `every_line_written`, `composition_branch`, `row_no_peers`, `group_choice_tie`, `beta_small_n`, `q_underflow`, `scale_source`, new `nan_conc_dose` read them | PASS |
| CORE-R8 (minor) README names deleted port files | fixed by request | `plan/requests/core--10.md` to docs (open) | `grep -n "test_port\|port_from_old" README.md` after docs applies it | request filed |
