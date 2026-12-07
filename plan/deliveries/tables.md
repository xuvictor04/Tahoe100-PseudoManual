# Delivery: tables (round 3)

Branch `obj/tables` from `finalized` ee668e8d (contract, harness, core and surfaces-base landed). Stage owned:
tables, converted (CONTRACT "2.0.0", VERSION 8): schema part `tahoemap/schema_parts/tables.py` (25 FileSpecs, 17
Params, axes `dd_b` and `plate_b`), flag registry part `tahoemap/data/flags/tables.json` (12 flags F1-F12), the
legacy names and units served by `tahoemap/tables_legacy.py` (LEGACY_MODULES) until round 9.

STATUS SUMMARY (after the review's fix step, section 12): every item of `plan/spec/read/tables.md` is implemented in
the owned files; `test_tables_rules` 29 of 29 PASS on its planted fixture, and inside `run_tests.py` too, although the
shared pipeline stops at the explorer stage (after tables, vault and map passed) because the legacy explorer's
`d_verify` compares `tables/drug_effects.parquet` with its own float32 recomputation and with the e1e107c dose-pattern
words (request `tables--1`, explorer-data; core's open `core--4` stops the same stage); the legacy blocks were run one
by one on a finished output (section 6.3). Review findings: TABLES-R1 (memory holds) fixed: every held item counted
and the large ones removed (need at REAL_DIMS 0.427 GB, peak phase E), test_scale PASS at 2,500 and 4,000 genes
with `TAHOEMAP_TEST_CHUNKS=min`, phase benches at real D within the holds; TABLES-R2 (uncorrected twins) fixed with 20
twin columns; TABLES-R3 (own rules skipped) fixed; TABLES-R4 (gene label) answered as not a problem in tables, with
request `tables--6` to core. Invariance: R, D, S, X, chunks:min and chunks:7 PASS; N and K FAIL on one GMT text line
(harness text comparison of a label multiset, request `tables--2`), P FAIL on tie-group members inside label lists
and text (request `tables--4`). Inert: blank, extreme and min_cells PASS; random:1 FAILs on one label unit that is
identical in both files (the harness pairs tied rows by flag-role values, request `tables--5`).
`test_surfaces_rules::legacy_and_converted` FAILs on its own round-2 fixture assumption (request `tables--3`,
surfaces-base). Scale at real width stays DEFERRED (35 GB free disk needed; 3 to 8 GB free). Deviations from the
spec are listed in section 9.


## 1. Files

All within the owned list of the reading file (Part A); no file of another package is changed.

| Kind | Files |
|---|---|
| changed (2) | `tahoemap/tables.py` (converted module), `tests/test_tables_rules.py` (rewritten, 9.1) |
| created (7) | `tahoemap/tables_legacy.py`, `tahoemap/schema_parts/tables.py`, `tahoemap/surface_parts/tables.py`, `tahoemap/data/flags/tables.json`, `docs/flags/tables.md` (= `flags.doc_markdown("tables")`), `tests/synth_plants/tables.py`, `tests/retire/tables.txt` |
| deleted | none |
| plan files | `plan/deliveries/tables.md`, `plan/requests/tables--1.md`, `tables--2.md`, `tables--3.md`, `tables--4.md`, `tables--5.md`, `tables--6.md`, `tables--7.md` (fix step), `tables--final.md`; `plan/reviews/tables.md` (the review with the builder's answers); notes in the main checkout `plan/notes/tables.md` |

## 2. Audit items (153) and how each was done

Item text and disposition are those of `plan/spec/read/tables.md` Part E; "Where" names the owned file (and the
function or phase) that holds the rule, "Test" the check that shows it (`test_tables_rules::<check>` exists in
`tests/test_tables_rules.py`, 29 checks after the fix step; `test_contract::<check>` of the static or output run;
invariance and inert variants of section 6). Deviations are in section 9.

| Item | Disposition | Where | Test |
|---|---|---|---|
| TABLES-01 | NUMBERS-ONLY | tables.py docstring | test_contract A5 scans (static) |
| TABLES-02 | FIX | tables.py need, `_holds` (every held item, TABLES-R1), phase chunk sizes | test_scale (2,500 and 4,000 genes); test_tables_rules::phase_memory; test_contract::preflight_peak |
| TABLES-03 | XREF | tables.py imports and INPUTS | test_contract::xref_uses, numeric_tree |
| TABLES-04 | KEEP | tables.py phase B (call copied), Params LINE_Z, STRONG_LFC | test_tables_rules::calls_copied, calibration |
| TABLES-05 | UNCAP | tables.py phase B, schema_parts/tables.py GENE_DD | test_tables_rules::row_counts, row_groups_fixed, legacy_equal |
| TABLES-06 | NUMBERS-ONLY | tables.py drugs.dds, drug_dose_pairs; legacy pattern_* '' | test_tables_rules::row_counts; schema_complete |
| TABLES-07 | FLAG | data/flags/tables.json, tables.py flag functions | test_tables_rules::flags_registry_part, nb_values_blank; test_inert |
| TABLES-08 | FLAG | tables.py (no token written) | retire/tables.txt (g), f2; test_inert |
| TABLES-09 | NUMBERS-ONLY | tables_legacy.py (CC_CLEARED importable) | test_contract::imports_resolve |
| TABLES-10 | FLAG | not computed in tables (xref, round 5) | test_contract::xref_uses |
| TABLES-14 | FLAG | tables.py phase C well_pairs, dd_pairs | test_tables_rules::output_relations, nb_toy |
| TABLES-15 | LABEL-FREE | tables.py phase C placement | test_tables_rules::nb_toy; invariance P |
| TABLES-16 | LABEL-FREE | tables.py same_drug from drug_rank | test_tables_rules::nb_toy |
| TABLES-17 | XREF | data/flags/tables.json F7-F11 (no annotation input) | test_tables_rules::nb_toy |
| TABLES-18 | NUMBERS-ONLY | data/flags/tables.json templates | test_tables_rules::nb_toy, flags_registry_part |
| TABLES-19 | FLAG | tables.py dd_pairs (every pair), data/flags/tables.json thresholds | test_tables_rules::nb_toy, nb_tallies |
| TABLES-20 | FIX | data/flags/tables.json ntop_min read in flag_neighbour | test_tables_rules::nb_toy; test_contract::ft_scan |
| TABLES-21 | LABEL-FREE | tables.py keys.top_k | test_tables_rules::top_k_cells, best_ties |
| TABLES-22 | KEEP | data/flags/tables.json inputs of F4, F8-F11 | test_tables_rules::flags_registry_part |
| TABLES-23 | NUMBERS-ONLY | data/flags/tables.json F8-F10; tables_legacy.py nb_tier = id | test_tables_rules::nb_planted_copy, nb_top_dose, nb_dose_k |
| TABLES-24 | LABEL-FREE | tables.py dd_pairs rows; tables_legacy.py main record order | test_tables_rules::nb_planted_copy, legacy_equal |
| TABLES-25 | UNCAP | tables.py dd_pairs | test_tables_rules::nb_tallies, output_relations |
| TABLES-26 | NUMBERS-ONLY | tables.py flag_neighbour expected_from_far | test_tables_rules::nb_tallies |
| TABLES-27 | FIX | tables.py local errstate, info nan_counts | test_contract::numeric_clean, schema_complete |
| TABLES-28 | FLAG | data/flags/tables.json F4, F7-F11; legacy clean, nb_* role flag | test_tables_rules::nb_values_blank; test_inert |
| TABLES-30 | FIX | tables.py flags.read_mask; tables_legacy.py _tables_v5 | test_contract::imports_resolve |
| TABLES-31 | FLAG | tables_legacy.py dd_flags_of_record, gene_flag_inputs | test_contract::legacy_inventory |
| TABLES-32 | TWIN | tables.py lfc_vs_dmso_W0; F3 by_plate tally | test_tables_rules::lfc_vs_dmso_rule; test_contract::twins |
| TABLES-33 | FLAG | data/flags/tables.json F5; tables.py sel_z every row | test_tables_rules::selectivity_rule, selectivity_planted |
| TABLES-34 | UNCAP | tables.py plate_pairs; data/flags/tables.json F12 | test_tables_rules::row_counts, output_relations |
| TABLES-35 | FIX | tables.py phase E GMT, gmt_sets | test_tables_rules::calls_copied |
| TABLES-36 | LABEL-FREE | tables.py phase A histograms | test_tables_rules::calibration; invariance chunks |
| TABLES-37 | FIX | tables.py phase A null | test_tables_rules::calibration |
| TABLES-38 | FIX | tables.py calibration keys, WARNING line | test_tables_rules::calibration, output_relations |
| TABLES-39 | LABEL-FREE | tables.py z gaps by drug_rank | test_contract::schema_complete; invariance R, N |
| TABLES-40 | UNCAP | tables.py lines_up_keys | test_tables_rules::top_k_cells |
| TABLES-41 | LABEL-FREE | tables.py keys.top_k, competition ranks | test_tables_rules::top_k_cells, drug_line_top_k_of_n |
| TABLES-42 | FIX | tables.py _require, info missing_inputs | test_contract::schema_complete |
| TABLES-44 | NUMBERS-ONLY | tables.py drugs lowest_active_dose_index | test_tables_rules::row_counts; schema_complete |
| TABLES-45 | SCHEMA | schema_parts/tables.py int16 | test_contract::schema_complete |
| TABLES-46 | TWIN | tables.py lfc_W0, fold_W0 | test_contract::twins |
| TABLES-47 | TWIN | tables.py unscaled twins (counts, bests, key lists, top lists, drug summaries: TABLES-R2), unscaled GMT | test_contract::twins; test_tables_rules::calls_copied, unscaled_twins |
| TABLES-48 | SCHEMA | tables.py log10 q copied, schema_parts/tables.py | test_contract::twins, schema_complete |
| TABLES-49 | FIX | tables.py LINE_FLAGS (core's line flags) | test_tables_rules::line_counts_unmasked; block 'expressed' PASS |
| TABLES-50 | XREF | not written (6.4) | test_contract::schema_complete |
| TABLES-51 | LABEL-FREE | tables.py phase C over every token | test_tables_rules::nb_toy |
| TABLES-52 | FLAG | tables.py (no clean matrix); tables_legacy.py clean | test_tables_rules::nb_values_blank; test_inert |
| TABLES-53 | NUMBERS-ONLY | schema_parts/tables.py column names | test_contract::schema_complete |
| TABLES-54 | FLAG | tables.py genes counts, info flag_tallies | test_tables_rules::calls_copied, nb_tallies |
| TABLES-55 | LABEL-FREE | tables.py _best | test_tables_rules::best_ties |
| TABLES-56 | DELETE | tables.py (no subset best); tables_legacy.py best_clean_* neutral | test_tables_rules::planted_best_raiser |
| TABLES-57 | TWIN | tables.py genes W0 / unscaled bests | test_contract::twins; test_tables_rules::best_ties, unscaled_twins |
| TABLES-58 | SCHEMA | tables.py genes G rows | test_tables_rules::row_counts |
| TABLES-61 | TWIN | tables.py rms_z_unclipped | test_contract::twins |
| TABLES-62 | FIX | tables.py _robust_sd | test_tables_rules::line_counts_unmasked |
| TABLES-63 | UNCAP | tables.py response_sd_n | test_contract::schema_complete |
| TABLES-64 | FLAG | tables.py line_effects over every drug-dose | test_tables_rules::line_counts_unmasked |
| TABLES-65 | LABEL-FREE | tables.py _best per (token, line) | test_tables_rules::best_ties |
| TABLES-66 | FLAG | tables.py drug_line_top value-only | test_tables_rules::drug_line_top_k_of_n |
| TABLES-67 | UNCAP | tables.py n_cells_passing | test_tables_rules::drug_line_top_k_of_n |
| TABLES-68 | TEST | test_tables_rules | test_tables_rules::top_k_cells; invariance P, chunks |
| TABLES-69 | TWIN | tables.py twins | test_contract::twins |
| TABLES-70 | KEEP | schema_parts/tables.py direction | test_contract::schema_complete |
| TABLES-71 | FLAG | tables_legacy.py abundance_trusted; tables.py n_dd_abundance_flag | test_tables_rules::abundance_flag_counts |
| TABLES-72 | FLAG | tables_legacy.py n_dd_depleted_clean | test_tables_rules::abundance_flag_counts |
| TABLES-73 | FLAG | data/flags/tables.json F6 | test_tables_rules::abundance_flag_counts |
| TABLES-74 | TWIN | tables.py drug_line_response twins | test_contract::twins |
| TABLES-75 | SCHEMA | schema_parts/tables.py _COPY_ROLES from core's FileSpec | test_contract::schema_complete |
| TABLES-76 | UNCAP | tables.py top_up_cols / top_down_cols | test_tables_rules::top_k_cells |
| TABLES-77 | XREF | not written; neutral legacy '' (6.4 fallback, section 9) | test_contract::legacy_units |
| TABLES-79 | UNCAP | tables.py drug_dose_pairs | test_tables_rules::row_counts |
| TABLES-80 | LABEL-FREE | tables.py drugs in drug_rank order | invariance R, N, P |
| TABLES-81 | KEEP | tables.py best_dd, best_dd_n_tied | test_tables_rules::best_ties |
| TABLES-82 | UNCAP | tables.py drug_dose_pairs | test_tables_rules::row_counts |
| TABLES-85 | XREF | tables_legacy.py DD_FROM_DRUGS importable; not written | test_contract::imports_resolve |
| TABLES-86 | XREF | tables.py lines copy; drivers neutral legacy '' (6.4 fallback) | test_contract::legacy_units |
| TABLES-88 | UNCAP | tables.py plate_dose_groups | test_tables_rules::row_counts |
| TABLES-91 | FIX | tables.py _require | test_contract::schema_complete |
| TABLES-92 | FIX | tables.py well_umi length check, missing_inputs | test_contract::schema_complete |
| TABLES-93 | NUMBERS-ONLY | tables.py info counts | test_contract::schema_complete |
| TABLES-94 | TEST | schema_parts/tables.py | test_contract::schema_complete |
| TABLES-95 | LABEL-FREE | schema_parts/tables.py Col.order | invariance P |
| TABLES-96 | NUMBERS-ONLY | schema_parts/tables.py definitions; tables_legacy.py DOCS | test_contract::schema_complete |
| TABLES-97 | FIX | tables.py plates.vehicle_wells, wells slots | test_tables_rules::dose_plate_design |
| TABLES-98 | NUMBERS-ONLY | schema_parts/tables.py GENES | test_contract::schema_complete, A5 scans |
| TABLES-99 | NUMBERS-ONLY | schema_parts/tables.py GENE_DD, LINE_EFFECTS, DRUG_LINE_TOP | test_contract::schema_complete, A5 scans |
| TABLES-100 | NUMBERS-ONLY | schema_parts/tables.py DRUGDOSES | test_contract::schema_complete, A5 scans |
| TABLES-101 | NUMBERS-ONLY | schema_parts/tables.py DRUGS | test_contract::schema_complete, A5 scans |
| TABLES-102 | NUMBERS-ONLY | schema_parts/tables.py LINES | test_contract::schema_complete, A5 scans |
| TABLES-103 | NUMBERS-ONLY | schema_parts/tables.py DRUG_LINE_RESPONSE | test_contract::schema_complete, A5 scans |
| TABLES-104 | NUMBERS-ONLY | schema_parts/tables.py PLATES, WELLS | test_contract::schema_complete, A5 scans |
| TABLES-105 | NUMBERS-ONLY | tables.py info calibration; schema.readme | test_tables_rules::calibration |
| TABLES-106 | DELETE | deleted (README is schema.readme) | test_contract::schema_complete |
| TABLES-107 | NUMBERS-ONLY | data/flags/tables.json; docs/flags/tables.md | test_contract::flags_doc |
| TABLES-108 | DELETE | deleted (no classes text) | - |
| TABLES-110 | KEEP | tables.py info dose_and_plate, drugs.doses_share_a_plate | test_tables_rules::dose_plate_design |
| TABLES-111 | NUMBERS-ONLY | schema.readme header | test_contract A5 scans |
| CORE-04 | NUMBERS-ONLY | data/flags/tables.json F4, F7-F11 templates | test_tables_rules::nb_toy, flags_registry_part |
| CORE-96 | NUMBERS-ONLY | tables.py per-dose rows, drug_dose_pairs | test_tables_rules::row_counts |
| CORE-97 | FLAG | data/flags/tables.json F1, F2; tables_legacy.py gene_flags | test_tables_rules::flags_registry_part, legacy_equal |
| VAULT-27 | SCHEMA | tables.py drugdoses.wells / plates, wells.parquet | test_tables_rules::dose_plate_design |
| VAULT-80 | UNCAP | tables.py gene_dd | test_tables_rules::row_counts |
| VAULT-85 | UNCAP | tables.py lines_up_keys | test_tables_rules::top_k_cells |
| VAULT-86 | NUMBERS-ONLY | tables.py drugs.dds | test_tables_rules::dose_plate_design |
| VAULT-87 | FLAG | tables.py dd_pairs, data/flags/tables.json F7-F11 | test_tables_rules::nb_toy |
| MAP-15 | FLAG | data/flags/tables.json F3 lfc_abs_min | test_tables_rules::lfc_vs_dmso_rule |
| MAP-27 | XREF | tables_legacy.py cc_share NaN (legacy) | test_contract::legacy_units |
| MAP-68 | UNCAP | tables.py gene_dd | test_tables_rules::row_counts |
| MAP-77 | FLAG | tables.py line_effects bests | test_tables_rules::line_counts_unmasked, best_ties |
| MAP-104 | LABEL-FREE | tables.py top_*_cols | test_tables_rules::top_k_cells |
| MAP-105 | LABEL-FREE | tables.py top_*_cols; tables_legacy.py top_up symbols only | test_tables_rules::top_k_cells, legacy_equal |
| MAP-106 | FLAG | tables.py dd_pairs, data/flags/tables.json F7-F11 | test_tables_rules::nb_toy |
| MAP-113 | UNCAP | tables.py sel_z every row | test_tables_rules::selectivity_rule |
| LOOKUPS-EXPLORER-33 | UNCAP | tables.py gene_dd | test_tables_rules::row_counts |
| LOOKUPS-EXPLORER-58 | UNCAP | tables.py drug_line_top n_cells_passing | test_tables_rules::drug_line_top_k_of_n |
| LOOKUPS-EXPLORER-98 | UNCAP | tables.py gene_dd counts and key lists | test_tables_rules::top_k_cells |
| LOOKUPS-EXPLORER-101 | DELETE | tables_legacy.py (legacy clean only); tables--final | test_contract::legacy_units |
| LOOKUPS-EXPLORER-163 | KEEP | tables_legacy.py legacy drug_effects rows | test_tables_rules::legacy_equal |
| LOOKUPS-EXPLORER-181 | LABEL-FREE | data/flags/tables.json F7-F11 | test_tables_rules::nb_toy |
| LOOKUPS-EXPLORER-213 | DELETE | tables_legacy.py best_clean_* neutral | test_contract::legacy_units |
| REVIEW-DATA-DOCS-76 | FLAG | tables.py drug_line_top | test_tables_rules::drug_line_top_k_of_n |
| REVIEW-DATA-DOCS-107 | LABEL-FREE | data/flags/tables.json F7-F11 | test_tables_rules::nb_toy |
| TESTS-32 | FIX | retire/tables.txt | test_tables_rules::planted_best_raiser |
| TESTS-33 | FIX | test_tables_rules (block still passes, kept) | test_tables_rules::planted_lowered_rank |
| TESTS-34 | FIX | test_tables_rules (block still passes, kept) | test_tables_rules::row_counts |
| TESTS-35 | TEST | retire/tables.txt | test_tables_rules::drug_line_top_k_of_n, calibration |
| TESTS-37 | FIX | test_tables_rules (block still passes, kept) | test_tables_rules::abundance_flag_counts |
| TESTS-51 | DELETE | block still passes, kept (6.5) | test_inert |
| TESTS-52 | FIX | retire/tables.txt | test_tables_rules::nb_planted_copy, nb_gene_flag, nb_top_dose, nb_tallies |
| TESTS-59 | KEEP | retire/tables.txt (h): deviation, section 9 | test_tables_rules::lfc_vs_dmso_rule |
| TESTS-60 | FIX | test_tables_rules | test_tables_rules::selectivity_rule, selectivity_planted |
| TESTS-61 | TEST | test_tables_rules | test_tables_rules::selectivity_planted |
| TESTS-63 | FIX | retire/tables.txt | test_tables_rules::dose_plate_design |
| TESTS-89 | XREF | test_tables_rules | test_tables_rules::nb_toy |
| TESTS-90 | NUMBERS-ONLY | test_tables_rules | test_tables_rules::nb_toy |
| TESTS-91 | FIX | test_tables_rules | test_tables_rules::flags_registry_part |
| TESTS-92 | FLAG | test_tables_rules | test_tables_rules::selectivity_rule |
| TESTS-114 | FIX | test_tables_rules; synth_plants/tables.py nb_dose_k | test_tables_rules::nb_dose_k |
| TABLES-N01 | FIX | tables_legacy.py, tables.py __getattr__ / DEPRECATED (34 names) | test_contract::imports_resolve, legacy_inventory |
| TABLES-N02 | FIX | tables.py counts over finite values | test_tables_rules::line_counts_unmasked |
| TABLES-N03 | FIX | tables.py phase C | test_tables_rules::nb_toy, output_relations |
| TABLES-N04 | FIX | tables.py wells slot -1 | test_tables_rules::output_relations |
| TABLES-N05 | FIX | tables.py ROW_GROUP_GENES | test_tables_rules::row_groups_fixed; invariance chunks |
| TABLES-N06 | FIX | tables.py _mask_cols, close_memmap per chunk | test_scale |
| TABLES-N07 | TWIN | tables.py unscaled GMT, gmt_sets | test_tables_rules::calls_copied |
| TABLES-N08 | KEEP | tables.py flag_ids lists core's flag | test_tables_rules::legacy_equal |
| TABLES-N09 | FIX | tables.py gene_dd; tables_legacy.py legacy drug_effects | test_tables_rules::legacy_equal, output_relations |
| TABLES-N10 | FIX | tables.py call from DD_call | test_tables_rules::calls_copied |
| TABLES-N11 | FLAG | tables.py LINE_FLAGS (three core flags: section 9) | test_tables_rules::row_counts; block 'expressed' PASS |
| TABLES-N12 | KEEP | tables.py drug_line_top | test_tables_rules::drug_line_top_k_of_n |
| TABLES-N13 | FIX | tables.py run_stage phase order | test_tables_rules::row_groups_fixed |
| TABLES-N14 | NUMBERS-ONLY | tables_legacy.py neutral legacy units | test_tables_rules::legacy_equal; A5 scans |
| REFERENCE-XREF-N10 | TEST | retire/tables.txt (l), (n), f2 | run_tests: RETIRED_PENDING (test_xref) |


## 3. Contract parts added

| Part | Content |
|---|---|
| FileSpecs (25) | `tables/gene_dd.parquet` (+ `_parts.json`), `line_effects.parquet` (+ parts), `drug_line_top.parquet` (+ parts), `drug_line_response.parquet`, `genes.parquet`, `drugdoses.parquet`, `drugs.parquet`, `drug_dose_pairs.parquet`, `lines.parquet`, `plates.parquet`, `plate_dose_groups.parquet`, `plate_pairs.parquet`, `wells.parquet`, `well_pairs.parquet`, `dd_pairs.parquet`, the legacy `drug_effects.parquet` (+ parts), `drugdose_signatures.gmt`, `drugdose_signatures_unscaled.gmt`, `gmt_sets.parquet`, `info.json`, `README.md` (= `schema.readme("tables")`) |
| flags (12) | F1 `dd_gene_plate_scale_mean_gt`, F2 `dd_gene_position_effect_abs_gt`, F3 `dd_gene_vehicle_ref_sign_differs`, F4 `dd_gene_nb_partner_same_sign`, F5 `dl_sel_z_ge_and_n_genes_ge`, F6 `dl_abundance_z_le`, F7 `nb_touching_resembles`, F8 `nb_touching_higher_doses_below`, F9 `nb_touching_no_higher_dose_lower_below`, F10 `nb_touching_no_higher_dose_dose_k_ge`, F11 `nb_touching_partner_doses_below`, F12 `plate_pair_shared_dd_share_ge`; flag functions `flag_dd_gene`, `flag_dd_line`, `flag_neighbour`, `flag_plate_pairs`; doc `docs/flags/tables.md` |
| params (17) | LINE_Z, STRONG_LFC, NULL_POOLED_Z, LINE_Z_FLOOR, LINE_CHANCE_MAX, CAL_STEP, CAL_Z_MAX, RMS_CLIP, SEL_MAD_FLOOR, TOP_CELLS, TOP_GENES, MIN_ACTIVE_GENES, NB_Z, NB_TOPK, NB_DOSE_TOPK, ROW_GROUP_GENES, MAX_LINES_LISTED |
| axes (2) | `dd_b` (the second drug-dose of a pair), `plate_b` (the second plate of a pair) |
| flag-unit writers | `tables._flag_units_dd`, `_flag_units_plates`, `_flag_units_plate_pairs`, `_level_ids`, `_mask_cols` (FLAG_UNIT_WRITERS) |
| options, commands, xref records, entities, label rules | none (20-tables adds none) |
| LEGACY_MODULES | `tahoemap.tables_legacy` |
| surface part | `tahoemap/surface_parts/tables.py` (G2-G6, D1-D2, P4-P5, P7, L1-L6: the readers' column lists of 70-surfaces) |
| plants | `tests/synth_plants/tables.py`: `nb_dose_k` (stream 2100, hooks design / well / truth; truth at `truth["plants"]["tables"]`), and the generator's plants `nb_copy`, `kras_line_drug`, `raiser_lowering` declared by name |

## 4. Retire entries (`tests/retire/tables.txt`, 20)

The legacy blocks were run one by one on a finished fixture output (seed 0 with the plants, run through `map`;
`run_tests.py` SKIPs every legacy block while its pipeline stops at the explorer). Every block of the 6.5 list that
fails is retired with the listed replacement and `until`; the 6.5 blocks that still pass keep running (FTH1 / FTL,
line_effects every gene x line, per-line p53 in drug_line_top, n_dd_depleted, clean == not has_artifact, (e), (i)
drug_line_response, (i) KRAS, `test_fix_back::dose_response_tier`); "neighbouring wells: planted answers" and
"second-wave tables" only run on data without the plants or without drug_line_response and did not run. Six entries
are not in the 6.5 list (marked *; section 9 item 3). The three `test_xref` replacements are those of request
`reference--1` (REFERENCE-XREF-N10): RETIRED_PENDING until xref lands.

| Block | Replacement | until |
|---|---|---|
| `checks::CDKN1A best clean raiser is a DNA-damage drug` | `test_tables_rules::planted_best_raiser` | - |
| `checks::HMOX1 best clean raiser is an NRF2 / proteotoxic drug` | `test_tables_rules::planted_best_raiser` | - |
| `checks::per-line \|z\| cut is calibrated and used` | `test_tables_rules::calibration` | - |
| `checks::(a) neighbouring wells: the planted copy is tier 'artifact' with its partner, w...` | `test_tables_rules::nb_planted_copy` | - |
| `checks::(b) the per-gene reading: the artifact token only on the genes the neighbour mo...` | `test_tables_rules::nb_gene_flag` | - |
| `checks::(c) a copy at the drug's top dose is tier 'top dose': a caveat token, the rows ...` | `test_tables_rules::nb_top_dose` | - |
| `checks::(d) the source well and the copy's other doses have no tier; no other artifact ...` | `test_tables_rules::nb_planted_copy` | - |
| `checks::(f) tables VERSION 5: info.json neighbour_rule names the same tiers, partners a...` | `test_tables_rules::nb_tallies` | - |
| `checks::section 4 (neighbouring wells): the planted artifact and top-dose tiers, one ro...` | `test_tables_rules::nb_tallies` | validate-genotype |
| `checks::(g) translation inhibitor: the drug-dose token, 'rise under a translation inhib...` | - (deleted feature) | - |
| `checks::the translation inhibitor's drug note shows its class line with the source, and...` | - (deleted feature) | vault |
| `checks::sections 1 and 9: the translation-inhibitor caveat words and the raisers withou...` | - (deleted feature) | validate-genotype |
| `checks::(j) TP53 'not recorded' (never 'wild type')` | - (deleted feature) | validate-genotype |
| `checks::(k) dose = plate: dose_plates, doses_share_a_plate, n_wells` | `test_tables_rules::dose_plate_design` | - |
| `checks::(h) the rough DMSO-referenced fold change: lfc_vs_dmso = lfc + the plates' DMSO...` * | `test_tables_rules::lfc_vs_dmso_rule` | - |
| `checks::(l) Tahoe and ChEMBL annotations side by side, mechanism classes (offline fixtu...` * | `test_xref::drug_annotation_view` | - |
| `checks::(m) tables/README.md documents every column and the new rules; the GMT of call ...` * | `test_tables_rules::calls_copied` | - |
| `checks::(n) drugdoses carries the drug's chembl_mechanisms and annotation_alert (= tabl...` * | `test_xref::dd_annotation_flags` | - |
| `checks::section 8: line-selective positive controls (KRAS plant by sel_z, TP53 by respo...` * | `test_tables_rules::selectivity_planted` | validate-genotype |
| `test_fix_back::f2` * | `test_xref::translation_flags` | - |


## 5. Deprecated names kept

34 names, served by `tables.__getattr__` from `tahoemap/tables_legacy.py` through `tables.DEPRECATED`, every one
waiting for explorer-export (the last importer; round 8): ABUNDANCE_UNTRUSTED, CC_CLEARED, CC_FLAG, DD_FROM_DRUGS,
DEPLETE_Z, DOCS, KEEP_Z, LFC_MIN, NB_SHARE, NB_TIERS, PATTERNS, Q_CUT, SEL_MIN_GENES, SEL_Z, _dd_gene_scale,
_dmso_offset, _line_lists, _tables_v5, _tp53_status, cc_pct, cc_rule, dd_flags_of_record, dose_patterns,
dose_plates_text, drug_grid, flag_strings, flags_of_record, gene_flag_inputs, line_counts, line_selectivity,
nb_gene_mask, neighbour_wells, parse_partners, selective_mask. `test_contract::imports_resolve` resolves every one
(LEGACY only for other packages' hits); `deprecated_unused` names no tables name (its 10 problems are core's names
used by cli.py and surfaces.py, the same 10 on `finalized`). They are deleted by `tables--final` (round 9).

## 6. Legacy units kept and their readers

158 units whose definition starts "legacy:" (contract 7.2; 20-tables 6.2); each Col names its readers in the
schema part. Per file: line_effects 27 (labels, the e1e107c `_all` bests and counts, flags, clean, cc_share; vault,
map, explorer, query), drug_line_top 7 (labels, flags, clean, cc_share; query, vault, explorer), drug_line_response
11 (labels, selective, depleted, abundance_trusted, in_growth_analysis, flags, clean; validate, vault, explorer),
genes 34 (token, kind, best_* labels and q, `n_dd_*_clean`, `best_clean_*`, specificity gaps; embed, graph,
direction, vault, map, explorer, query), drugdoses 13 (flags, atlas_flags, top_up / top_down symbol lists, nb_*,
selective lines, salt_base; vault, map, explorer, validate), drugs 8 (doses, n_sig_by_dose, best_dose,
flags_by_dose, dose_plates, ...), lines 9 (Cell_ID_DepMap, wells_usable, tp53_status, drivers, n_dd_depleted(_clean),
...), plates 8, wells 16, info.json 2 (line_fold_min, line_z_expected_chance), and the whole legacy file
`tables/drug_effects.parquet` (23 units: the e1e107c rows abs(z) >= 3 or q < Q_CUT, values bit-identical to gene_dd;
explorer, query, vault, map, direction, validate, graph). Neutral values per contract 7.2 (a) and 20-tables 6.4:
pattern_up / pattern_down "", nb_tier = registry id, nb_alert = rendered template, best_clean_* NaN / -1, dose_plates
"", tp53_status "", and the two neutral units added by the 6.4 fallback (section 9 item 5): drugdoses `salt_base` ""
and lines `drivers` "" (both read by the legacy vault). All are deleted by `tables--final` (round 9).

## 7. Test results

After the fix step: on HEAD of `obj/tables` after the last code commit (0e947577), seed 0,
`TAHOEMAP_TEST_MEMORY_GB=6` (invariance, inert and test_scale on a snapshot of that commit). The delivered figures
(on 46c6948c) are kept in the notes; the unit counts grew by the twin columns of TABLES-R2.

| Test | Counts | Notes |
|---|---|---|
| `tests/test_contract.py --static` | 29 checks: PASS 17, FAIL 1, LEGACY 11 | FAIL `deprecated_unused`: core's 10 names used by `cli.py` / `surfaces.py`, the same 10 on `finalized`; no tables name. `ft_scan` PASS; `line_length`, `no_model_names`, `imports_resolve` LEGACY (hits only in other packages' legacy files: `html_map.py`, `README.md`, `docs/DESIGN-review-and-physics.md`) |
| `tests/run_tests.py --seed 0` | 139 PASS, 6 FAIL, 261 SKIP, 0 WARN, 16 LEGACY, 2 RETIRED, 0 RETIRED_PENDING (983 s) | FAILs: `run_tests::pipeline` (legacy explorer `d_verify`: fold 853, lfc_vs_dmso 220, pattern_up / pattern_down 3,908 rows; request-caused, `tables--1`, with core's `core--4`); `test_export::explorer_command_line` (fails on `finalized` too); `test_contract::deprecated_unused` (as above); `test_contract::schema_complete` (1,506 problems, every one an `explorer.tmp/*` file left by the stopped explorer; `tables--1`); `test_contract::lists_off_on` (explorer has no stamp; `tables--1`); `test_surfaces_rules::legacy_and_converted` (the check's round-2 fixture assumption; `tables--3`). The 29 `test_tables_rules` checks RUN and PASS although the pipeline stopped at the explorer (TABLES-R3; the delivered run SKIPped them) |
| `tests/test_tables_rules.py --seed 0` (fresh, own fixture) | 29 PASS, 0 FAIL, 0 SKIP (233 s) | every check of 9.1 plus `stage_gate`, `unscaled_twins`, `label_rule`, `phase_memory` |
| legacy blocks one by one on a fixture run through `map` | 16 PASS; every failing block retired (section 4) or retired by core.txt (D13) | log of the delivery's build step |
| `test_invariance` R | PASS: SAME 1265, DIFF 0, CERTIFIED 28, EXCLUDED_RUN_FACT 65, EXCLUDED_LABEL 5 | |
| `test_invariance` N | FAIL: SAME 1264, DIFF 1, CERTIFIED 28, EXCLUDED_RUN_FACT 65, EXCLUDED_LABEL 5 | the unscaled GMT, line 103 (set dd00051_up): a `;`-joined label multiset whose relabelled parts sort the other way; request-caused, `tables--2` |
| `test_invariance` K | FAIL: SAME 1264, DIFF 1, CERTIFIED 28, EXCLUDED_RUN_FACT 65, EXCLUDED_LABEL 5 | the same line; `tables--2` |
| `test_invariance` P | FAIL: SAME 1264, DIFF 3, CERTIFIED 28, EXCLUDED_RUN_FACT 65, EXCLUDED_LABEL 3 | the two GMT texts (20 and 22 lines) and drugdoses `top_up` (19 of 283 rows): tie-group members (the 7 zero-read tokens) inside label lists and text; request-caused, `tables--4` |
| `test_invariance` D | PASS: SAME 1260, DIFF 0, OPTION 10, CERTIFIED 28, EXCLUDED_RUN_FACT 65 | |
| `test_invariance` S | PASS: SAME 1270, DIFF 0, CERTIFIED 28, EXCLUDED_RUN_FACT 65 | |
| `test_invariance` X | PASS: SAME 1269, DIFF 0, OPTION 1, CERTIFIED 28, EXCLUDED_RUN_FACT 65 | stages left to schema_complete: none |
| `test_invariance` chunks:min | PASS: SAME 1270, DIFF 0, CERTIFIED 28, EXCLUDED_RUN_FACT 65 | |
| `test_invariance` chunks:7 | PASS: SAME 1270, DIFF 0, CERTIFIED 28, EXCLUDED_RUN_FACT 65 | |
| `test_inert` blank | PASS: flag units changed 128; SAME 1038, DIFF 0, CERTIFIED 28, EXCLUDED_FLAG 255, EXCLUDED_RUN_FACT 65 | base: 364,389 set flag positions in 303 flag units |
| `test_inert` random:1 | FAIL: flag units changed 170; SAME 1028, DIFF 1, CERTIFIED 28, EXCLUDED_FLAG 264, EXCLUDED_RUN_FACT 65 | line_effects `symbol` (26 of 21,744 rows, tie group 1201): the harness pairs the tied rows by values that include flag-role columns; request-caused, `tables--5` |
| `test_inert` extreme | PASS: flag units changed 127; SAME 1038, DIFF 0, CERTIFIED 28, EXCLUDED_FLAG 253, EXCLUDED_RUN_FACT 65 | |
| `test_inert` min_cells | PASS: flag units changed 11; min-cells 1: SAME 1036, DIFF 0, OPTION 2, EXCLUDED_FLAG 233; min-cells 100000 likewise | |
| `test_scale --stages tables --genes 2500` (chunks min) | `test_scale::tables` PASS: peak 0.213 GB, need 0.173 GB; disk 0.043 GB against 0.049 GB | through `scripts/scale_run.py` (free-disk precheck lowered); `test_scale::d5_tokens` FAIL on the harness's mapping of a LEGACY head (`tables--7`) |
| `test_scale --stages tables --genes 4000` (chunks min) | `test_scale::tables` PASS: peak 0.220 GB, need 0.175 GB; disk 0.074 GB against 0.078 GB | as above |
| `test_scale --stages tables --genes 62713` | DEFERRED (35 GB free disk needed; 3 to 8 GB free) | phase benches at real D and G in section 8 |
| model-name check, line length | own files: no hit (the static checks' hits are other packages' legacy files) | the delivery, review answers and request texts were checked by the same pattern list |

Before the fixes of section 9 items 9 and 10 the inert run gave blank FAIL and extreme FAIL (DIFF 2: drugdoses
`nb_partners` 8 and `nb_partner_dd` 6 of 283 rows, declared `key_ref`) and random:1 FAIL (the stage stopped: KeyError
in the legacy alert).

## 8. need() at common.REAL_DIMS and measured times

`tables.need(common.REAL_DIMS, opts)` after the fix step (G 62,713, N 1,344, L 50, D 1,132, DR 380, P 14, VP 42;
opts without an OUT, so the kept-row and GMT counts take their fallbacks):

| Stage | Memory | Disk | Temporaries |
|---|---|---|---|
| tables | 0.427 GB (INTERPRETER_GB 0.08 + holds 0.347 GB at peak phase E: runtime 0.06, genes_table 0.1568, gene_columns 0.0351, gmt_members 0.0289, context 0.0226, dd_rows 0.0181, small_tables 0.0104, legacy_imports 0.008, nb_masks 0.0064, z_row 0.001; the other phases: A 0.164, B0 0.236, C 0.336, D1 0.362, B 0.307) | 5.18 GB (5,177,362,330 B; 4.75 GB without the legacy `drug_effects.parquet` 0.43 GB; gene_dd 3.98 GB, line_effects 0.085 GB, drug_line_top 0.169 GB) | none |

The delivered figures were 0.313 GB and 6.54 GB: the memory then left out the items of review finding TABLES-R1,
and the disk constants were those of the dictionary-encoded float columns (section 9 item 14). `disk_bound`
(contract 3.1.5) holds 9 keys (0.293 GB): `drug_line_top.parquet` and the flag records.

Memory measured with `TAHOEMAP_TEST_CHUNKS=min` (the scale rule: peak <= 1.10 x need + 0.10 GB, need <= 3 x peak +
0.5 GB):

| What | Peak | need | Rule |
|---|---|---|---|
| tables stage alone, seed-0 fixture (G 1,208, D 283, L 18, N 672) | 196 MB (delivered code: 248 MB) | 0.172 GB (peak phase B) | PASS |
| `test_scale --stages tables --genes 2500` (G 2,506) | 0.213 GB | 0.173 GB | PASS; disk 0.043 GB written against 0.049 GB |
| `test_scale --stages tables --genes 4000` (G 4,006) | 0.220 GB | 0.175 GB | PASS; disk 0.074 GB against 0.078 GB (delivered constants: 0.107 GB, FAIL) |
| phase B bench at real D and L (G 520, chunk 1, legacy units off; `bench_b.py`) | 0.205 GB from a base of 0.114 (+0.091; delivered +0.231) | B holds at those dims 0.239 GB | within |
| D1 bench at real D and G (`bench_d1.py`) | `flag_neighbour` +0.160 GB (delivered +0.226), `flag_dd_gene` +0.138 GB, over bases of 0.156 / 0.167 | D1 holds 0.362 GB | within |
| phase A bench (`bench_a.py`, chunk 8) | 32.0 B per (drug-dose, line) cell | `BYTES_PER_GENE_A` 32 B per cell | equal |

The two test_scale runs used `scripts/scale_run.py` (the test with its 35 GB free-disk precheck lowered; the machine
has 3 to 8 GB free) on a snapshot of the fixed code; their `test_scale::d5_tokens` block FAILs on a harness mapping of
schema_complete's LEGACY head (request `tables--7`; every checked file conforms, every zero-read token flagged).

Bytes per row of the gene-partitioned files with the new encoding (fixture / 4,006 genes): gene_dd 54.4 / 55.2
(constant 56), line_effects 27.0 / 23.0 (27), legacy drug_effects 61.0 / 41.3 (60), drug_line_top 53.3 / 53.5
(bound 90).

| What | Time |
|---|---|
| tables stage, seed-0 fixture, `--memory-gb 6` | 0.09 min |
| tables stage, same fixture, `TAHOEMAP_TEST_CHUNKS=min` | 0.3 min |
| `tests/test_tables_rules.py` fresh (own fixture and re-runs, 29 checks) | 233 s |


## 9. Deviations from the spec

1. `expressed` (line_effects) and `n_lines_expressing` (genes) are set where none of core's THREE line x gene flags
   is set (`line_cpm_lt_frac_median_line`, `line_cpm_lt_frac_pooled_cpm`, `line_no_reads`; `tables.LINE_FLAGS`);
   20-tables 2.3 / 2.6 name the first two only. With two, a token without reads in every line (median and pooled CPM
   0, so neither CPM rule fires) reads `expressed` in every line, and the block "'expressed' is the tensor's
   line_measured", which 6.5 expects to pass, failed (126 of 21,744 (token, line) values: the 7 zero-read tokens x
   18 lines). The tensor's own `line_measured` is the complement of the three flags (`tensor.write_flag_units`). With
   three the block passes. Flag-role units only; no number changes.
2. `run_stage` returns `{"dims", "rows"}` (the stamp's `info`) without `minutes`: 20-tables 2.18 lists minutes among
   the info keys, but contract 2.5 makes `info.*` compared statistics and only the top-level `minutes` a run fact;
   with `info.minutes` the invariance comparison reported a DIFF in every variant. `tables/info.json` keeps
   `minutes` and `peak_rss_mb` (role run_fact there).
3. Retire entries beyond the 6.5 list (6 of 20; contract 8.6: a package that changes what a block asserts retires
   it): `(h)` (fails only on its third conjunct, info.json `dmso_sign_changes`, which 20-tables 2.18 deletes; its
   rule half passes, max |diff| 2.4e-07; the replacement `lfc_vs_dmso_rule` now also recounts the per-plate tally
   `flag_tallies.dd_gene_vehicle_ref_sign_differs.by_plate` from the mask), `(l)`, `(n)`, `test_fix_back::f2` (the
   lines of request `reference--1`, REFERENCE-XREF-N10, which is in this reading file), `(m)` (the e1e107c README
   words of the deleted neighbour tiers and translation-inhibitor token, and info.json `gmt.written`, now `gmt.<file>
   .sets`; replacement `calls_copied`, which now checks info.json gmt sets / members_total / sets_empty against the
   files) and `section 8` (validate-genotype's block: the legacy report finds no KRAS / TP53 group lines because
   lines `drivers` and `tp53_status` are "" (6.4); until validate-genotype; replacement `selectivity_planted`). 6.5
   says (h) "is expected to pass and is not retired"; it does not pass on the spec's own outputs.
4. The F10 plant (`tests/synth_plants/tables.py`, `nb_dose_k`) brings its own source drug Y instead of "a lower dose
   of the top-dose copy drug" (9.1): the generator's top-dose copy is F9 (no higher dose, lower doses below), and
   moving its lower dose would make it F10; F9 and F10 exclude each other (dose_k < 3 / >= 3), so the planted F9
   would be lost. No inert filler drug touches the neighbour source at 5 uM, so the plant picks two inert drugs by a
   fixed rule (no random draw; seed 0: X GSK1059615, Y Irinotecan, touching on plate6 F11 / F12).
5. Two neutral legacy units added by the 6.4 fallback ("if a legacy stage fails on a dropped unit, add it as a
   neutral legacy unit"): drugdoses `salt_base` "" and lines `drivers` "" (the legacy vault reads both; without them
   the vault stage stopped). Neither name is a `check_numeric_tree` literal.
6. Flag registry part: the npy inputs of the entries carry the unit suffix `:value` / `:mask`
   (`flags.check_entry` requires `<file>:<unit>`); the spec's JSON in 20-tables 5 writes bare file names.
7. `nb_planted_copy` checks the planted copy's source for the tiers F8-F10 only (the e1e107c tiers): at the pair
   (source, copy) F7 / F11 are set by their own rule on the source row as well, because the copy's nsig equals the
   source's (the detail lists them).
8. `RUNTIME_GB` = 0.06 GB, measured as 3.1 says (RSS after importing pyarrow and pandas and writing one gene_dd row
   group of 256 genes x 283 drug-doses: 0.133 GB, minus INTERPRETER_GB 0.08, rounded up), not the design value 0.10
   of 20-tables 3.2; need() at REAL_DIMS is therefore 0.313 GB, not the 0.353 GB of 9.2 step 7.
9. drugdoses `nb_partners` and `nb_partner_dd` are declared with role `flag` (entity `dd`, `key_list` ","), not
   `key_ref` as the 20-tables 6.2 unit table says: both are chosen by the pair flags F8-F11, so blank and extreme
   changed them and the first inert run FAILed on exactly these two units (blank: 8 and 6 of 283 rows). Contract 7.2
   ("a legacy unit derived from flags ... is declared with role `flag` (it is a flag consequence, excluded in inert
   mode)") and 9.2 step 6 (nb_* among the units that may differ) decide it.
10. `nb_alert` is rendered from the flag's own record (`flags.read_set`, one row per set position with the registry
   fields), inside the flag-unit writer `_flag_units_dd` (which now also writes `nb_shared`), not from the
   `dd_pairs` row: under `random:1` a set position need not be a `dd_pairs` record and the stage stopped with a
   KeyError. In normal mode the text is the same (checked column by column against the earlier base).
11. `need()` declares `disk_bound` (contract 3.1.5) for `drug_line_top.parquet` and the flag records, whose formulas
   are upper bounds.
12. Fix step (TABLES-R2): 20 twin columns the 20-tables unit tables do not list, declared with `_tw(...)` by 2.1's
   twin rules 1-3 (user decision D1): line_effects `best_{up,down}_unscaled_dd`, `_unscaled_n_tied`, `_unscaled_z`;
   drugdoses `top_{up,down}_z_unscaled`, `top_{up,down}_lfc_W0`, `top_{up,down}_unscaled_cols`, `_unscaled_z`,
   `_unscaled_n_tied_beyond`; drugs `max_called_unscaled`, `best_dd_unscaled`, `best_dd_unscaled_n_tied`,
   `n_doses_active_unscaled`, `lowest_active_dose_index_unscaled`; drug_line_top `n_cells_passing_unscaled`; gene_dd
   `lines_up_keys_unscaled`, `lines_down_keys_unscaled`. Columns now: gene_dd 31, line_effects 57, drug_line_top 24,
   drugdoses 76, drugs 27. The rows of drug_line_top stay the top cells by the scaled z (one row set per token and
   direction, as 2.5 defines the file); their twin is the count of passing cells.
13. Fix step (TABLES-R1): `well_pairs.parquet` and `dd_pairs.parquet` are written after phase D1 and the legacy
   drug-dose record (`_write_pairs`), not in the last phase, so their frames are not held through the gene pass; the
   GMT files are written line by line through a temporary file. Same bytes.
14. Fix step (TABLES-R1): the gene-partitioned files are written from the buffered column blocks (one arrow
   ChunkedArray per column, key lists as ListArrays from offsets) with dictionary pages for the non-float columns
   only; NaN is stored as null, as before. Values, row groups and the arrow tables are those of the delivered files
   (0 differing columns); the files are 14-18 % smaller (gene_dd 54.4 B per row on the fixture, was 66.1), so the
   bytes-per-row constants of 3.2 were re-measured (section 8): gene_dd 56, line_effects 27, legacy drug_effects 60,
   and genes 240, wells 240, well_pairs 2, dd_pairs 4, drug_line_response 70, README 100 kB.
15. Fix step (TABLES-R1): `_holds` names items 3.1 does not list (the context, the pair frames held through D1, the
   largest step of D1, the pair masks, the legacy imports, the row-group write, the genes table of phase E, ...), and
   `BYTES_PER_GENE_A` is 32 B per (drug-dose, line) cell (3.1: 24, measured 32.0). need() at REAL_DIMS is 0.427 GB
   (peak phase E), not the 0.353 GB of 9.2 step 7; phase E reads 16 drug-dose rows per step (`DD_ROWS`).
16. Fix step (TABLES-R4): genes `label` is built from core's key symbol (for a token with several symbols the
   `;`-joined set, `SYNTH0955;SYNTH0955B` on the fixture); 2.6 says "as core's genes.csv label", and core's legacy
   genes.csv takes the first part in code-point order (`SYNTH0955`), a choice by label text that changes under the N
   and K relabelling (A6). The 1,207 single-symbol tokens equal core's label (`label_rule`); request `tables--6` asks
   core for the same rule.

## 10. Requests filed

| Request | Owner | Target | What |
|---|---|---|---|
| `tables--1` | explorer-data | `tahoemap/explorer.py` `d_verify` | stop comparing `tables/drug_effects.parquet` `fold` / `lfc_vs_dmso` with a float32 recomputation at float32 tolerance against the e1e107c rule, and `pattern_up` / `pattern_down` with the e1e107c dose-pattern words (written "" per contract 7.2 (a)); the run_tests pipeline stops there (fold 853, lfc_vs_dmso 220, pattern 3,908 rows) |
| `tables--2` | harness | `tests/compare_outputs.py` text rule `labels_mapped` | a GMT member is the genes `label`; for the planted duplicate-gene-row token that is core's `SYNTH0955;SYNTH0955B` (distinct symbols in code-point order), whose relabelled parts sort the other way; the parquet comparison sorts such multiset cells after mapping (core--8), the text comparison does not: sort the `;`-joined label runs on both sides (N and K: line 103 of the unscaled GMT, set dd00051_up) |
| `tables--3` | surfaces-base | `tests/test_surfaces_rules.py::legacy_and_converted` | the check assumes a round-2 fixture (every section legacy); expect per-section sources from `surfaces.source`, and in case (a) force an e1e107c stamp for both the reference and the part |
| `tables--4` | harness | `tests/compare_outputs.py` label lists and `labels_mapped` text under variant P | tie-group members (the 7 zero-read tokens, tie group 1201) inside label lists and GMT text: replace them by a tie marker as `map_keys` does for keys |
| `tables--5` | harness | `tests/compare_outputs.py` `compare_table` / `_value_order` | in inert mode the rows of one id after the tie_rep mapping (the 7 zero-read tokens, tie group 1201) are paired by a value order that includes the flag-role columns; under `random:1` those differ inside the group, so line_effects `symbol` compares different tokens (26 of 21,744 rows) though both files are identical in every non-flag column: leave excluded units out of the pairing order |
| `tables--6` | core | `tahoemap/atlas_core.py` legacy `genes.csv` (`_first(symbol)`) | build the legacy genes.csv `symbol` / `label` from the key table's full `;`-joined symbol, as tables does (one label per token; the first part in code-point order is not label-free: under N SYNTH0955 -> SNS4 and SYNTH0955B -> SKM2, the first part becomes the relabelled SYNTH0955B); review TABLES-R4 |
| `tables--7` | harness | `tests/test_scale.py` `d5_block` | `schema_complete` returns ('LEGACY', detail) while the reference stage is legacy, and `H.to_status` turns that head into FAIL ('unrecognised first element of type str'): map it to LEGACY (or PASS with the detail); every checked file conforms and every zero-read token carries `no_reads_in_source` |
| `tables--final` | tables (round 9) | `tahoemap/tables.py`, `tables_legacy.py`, schema part | standing request: delete the deprecated names, the legacy units and `drug_effects.parquet` once their readers have landed |

## 11. Known limits

1. Scale at real width (9.2 step 7) is still DEFERRED: `tests/test_scale.py --genes 62713` needs 35 GB of free disk
   and the machine has 3 to 8 GB. The test ran at 2,500 and 4,000 genes (memory and disk PASS, section 8), and the
   phases were measured at real D and G with the review's benches; the bytes-per-row constants are those of the
   fixture-derived data at the fixture's D (54-55 B per gene_dd row; the review's random-valued bench writes about
   94 B per row, so real data that compresses less would exceed the constant).
2. The shared pipeline of `run_tests.py` stops at the legacy explorer (`tables--1`, `core--4`), so run_tests SKIPs
   the legacy blocks (run separately, section 7); since the fix step (TABLES-R3) `test_tables_rules` runs there.
3. `test_harness::truth_numbers_only` (integration-only, SKIP here) counts 87 strings against 86 on `finalized`: the
   extra one is the harness generator's `plants` list naming the package `tables` (not a tables output).
4. Invariance N, K and P FAIL on harness text and label-list comparisons (`tables--2`, `tables--4`), and inert
   `random:1` on the harness's pairing of tied rows (`tables--5`); every other unit of those runs is SAME.
5. `test_contract::deprecated_unused` FAILs on core's 10 names used by `cli.py` / `surfaces.py`, the same 10 on
   `finalized`; no tables name is among them.
6. 34 deprecated names, 158 legacy units and the legacy file `drug_effects.parquet` remain until round 9
   (`tables--final`).

## 12. Review responses (fix step; details and numbers in `plan/reviews/tables.md`, "Answers of the builder")

| Finding | Answer | Fix | Check that would have caught it |
|---|---|---|---|
| TABLES-R1 (major, scale holds) | fixed | s3 freed after phase C; pair-flag fields built per flag; pair files written before phase B; phase-B row groups from the buffered blocks as arrow ChunkedArrays (key lists as ListArrays from offsets, no concat or mask copies, dictionary pages for non-float columns, NaN as null); column-stepped means, 16-row drug-dose steps, int32 GMT members, GMT written line by line; `BYTES_PER_GENE_A` 32; `_holds` names every held item with measured per-row costs; disk constants re-measured | `test_tables_rules::phase_memory` (delivered code: D1 16.5 MB vs 0.7, B 64.7 vs 27.9 -> FAIL; fixed PASS); `test_scale --stages tables` at 2,500 and 4,000 genes with `TAHOEMAP_TEST_CHUNKS=min` PASS |
| TABLES-R2 (major, twins) | fixed | 20 twin columns (section 9 item 12) computed from the unscaled arrays | `test_tables_rules::unscaled_twins` (naming rule and recomputation; the twins differ from the scaled choice in 907 / 682 line_effects rows, 32,309 gene_dd rows, 1,610 drug_line_top rows, 43 drugdoses, 94 drugs) |
| TABLES-R3 (minor, own rules skipped) | fixed | `run()` skips the OUT checks only when `tables_state(out)` gives a reason (info.json missing, stamp of another VERSION / CONTRACT, or older than an input's stamp); toy checks always run | `test_tables_rules::stage_gate`; run_tests with the explorer stage failing runs the tables checks (section 7) |
| TABLES-R4 (minor, gene label) | not a problem in tables: core's first-symbol label is not label-free (under N the first part becomes the relabelled other symbol) | none in tables; request `tables--6` to core for one rule | `test_tables_rules::label_rule` (the rule on all 1,208 tokens; core's label equal on all 1,207 single-symbol tokens; the one several-symbol token listed) |
