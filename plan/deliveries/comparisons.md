# Delivery: comparisons (round 5)

Branch `obj/comparisons` from `finalized` c9f98272 (contract, harness, core, surfaces-base, tables, reference, space and
docs landed). Stage owned: `comparisons` (VERSION 1, CONTRACT "2.0.0"), converted, in the place of the legacy
`direction` stage in `common.active_stages()` (build, effects, tensor, tables, embed, relations, graph, comparisons,
reference, validate, vault, map, explorer). Schema part `tahoemap/schema_parts/comparisons.py` (81 FileSpecs, 60
Params, 1 option, 6 axes, 1 entity), flag registry part `tahoemap/data/flags/comparisons.json` (21 flags F1-F21),
reader `tahoemap/comparisons_view.py`, tests `tests/test_comparisons.py` (34 checks).

STATUS SUMMARY: every item of `plan/spec/read/comparisons.md` is implemented in the owned files (deviations in
section 9). Fix step (review `plan/reviews/comparisons.md`, answers there and in section 12): CMP-R1 to CMP-R7 fixed,
each with a check that fails on the delivered code; the fixture is rewritten (3 family rows). Acceptance after the
fix: test_comparisons 33 of 34 PASS on a fresh seed-0 run (`legacy_without_direction` request-caused, `tables--1`);
run_tests seed 0 251 PASS, 8 FAIL (all request-caused or standing); invariance P, R, chunks:min, chunks:7 PASS with
DIFF 0; need() confirmed on two tiled sizes (section 8); test_contract --static has no FAIL of this package. The
real-width scale run is DEFERRED (disk).
Land repair 1 (section 13): the round-5 land stopped on 3 paths outside the owned list (reference-cache sidecars a
test run wrote into `tests/fixtures/reference_cache/`); they are removed, test_comparisons no longer passes the
fixture folder to a run, and `legacy_without_direction` checks that the folder is unchanged. run_tests seed 0 at the
repair head: 251 PASS, 8 FAIL (the same 8 request-caused or standing FAILs, every block's status unchanged).

## 1. Files

All within the owned list of the reading file; no file of another package is changed.

| Kind | Files |
|---|---|
| created (10) | `tahoemap/comparisons.py`, `tahoemap/comparisons_view.py`, `tahoemap/schema_parts/comparisons.py`, `tahoemap/data/flags/comparisons.json`, `docs/flags/comparisons.md` (= `flags.doc_markdown("comparisons")`), `docs/comparisons.md` (section 7 paragraphs), `tests/test_comparisons.py`, `tests/fixtures/comparisons_seed0.tsv`, `tests/retire/comparisons.txt`, `tests/synth_plants/comparisons.py` |
| deleted (5) | `tests/test_direction.py`, `tests/fixtures/direction_v2_seed0.tsv`, `direction_v5_seed0.tsv`, `direction_v6_seed0.tsv`, `docs/direction.md` |
| changed | none |
| removed in land repair 1 | `tests/fixtures/reference_cache/Homo_sapiens.GRCh38.112.gtf.gz.meta.json`, `chembl_drugs.json.meta.json`, `gtf_genes.parquet.meta.json` (added by commit 05a599d0, written by a test run; not owned; the diff `finalized...obj/comparisons` no longer holds them) |
| plan files | `plan/deliveries/comparisons.md`, `plan/reviews/comparisons.md` (fix step), `plan/requests/comparisons--1.md` (applied, spec input), `comparisons--2.md` (docs, open), `comparisons--4.md` (harness, open), `comparisons--5.md`, `comparisons--6.md` (plan, open; fix step); notes in the main checkout `plan/notes/comparisons.md` |

`tahoemap/direction.py` and `tahoemap/direction_view.py` are not edited (explorer-export deletes them in round 8); they
import (check `legacy_imports`).

## 2. Audit items (145) and how each was done

One row per entry of the reading file's dispositions (130 in 40-comparisons, 15 in 80-harness-docs). "What was done"
is the entry's rule (its first sentence; the full text is the reading file's entry, implemented as written unless
section 9 names a deviation); "Where" is the owned file that holds the rule; "Shown by" names the check.

| Item | Disposition | What was done (the entry's rule, first sentence) | Where | Shown by |
|---|---|---|---|---|
| DIRECTION-01 | NUMBERS-ONLY | The `comparisons.py` docstring states the inputs (1.1), phases (1.3), the formulas of section 2 and the constants of 1.4 by name; | tahoemap/comparisons.py | test_contract numeric_clean, identifiers; test_comparisons::no_interpretation_columns |
| DIRECTION-02 | DELETE | No version history comment, `CHANGED`, `_changed_note` or `_blocked_note`; | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-03 | SCHEMA | comparisons imports `common`, `keys`, `schema` and `flags` only (section 0); | tahoemap/schema_parts/comparisons.py; tahoemap/data/flags/comparisons.json | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-04 | DELETE | `TISSUE_ALERT`, `DRUG_ALERT`, `PRECISION_ALERT`, `KIND_CAVEATS` and `TIERS` are not carried over; | docs/comparisons.md | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-09 | FLAG | `NOTE_MEASURED_FRAC` -> F10 `used_frac`, `NOTE_ART_SHARE` -> F6 `share_min`, `NOTE_COABSENT_SETS` -> F13 `n_max` (registry thresholds, section 5); | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| DIRECTION-10 | UNCAP | Every token of the G axis is selected, streamed and tested (2.2 step 1): rows of `genes.parquet`, slots and gene_line arrays for all G; | tahoemap/comparisons.py | test_comparisons::every_test_written, row_counts |
| DIRECTION-11 | LABEL-FREE | Genes are keyed by `col` everywhere; | tahoemap/comparisons_view.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-12 | LABEL-FREE | A drug is its design key `drug_rank` from `dds.parquet`; | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-13 | FIX | One input reader (1.1): a missing or unreadable required input stops the stage with the file and the stage that writes it; | tahoemap/comparisons.py | test_comparisons |
| DIRECTION-15 | NUMBERS-ONLY | The set definition is kept as a rule on counts and named by it: low side `line_cpm < LOW_FRAC x pooled_cpm`, other side `not low and line_cpm >= OT... | tahoemap/comparisons.py; docs/comparisons.md; tahoemap/schema_parts/comparisons.py | test_contract numeric_clean, identifiers; test_comparisons::no_interpretation_columns |
| DIRECTION-16 | FLAG | Every line enters every test (cells on `DD_A` of every line, selectivity on every line; | tahoemap/comparisons.py | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| DIRECTION-17 | FIX | Large arrays are read in row blocks with `np.fromfile` (`_NpyBlockReader`); | tahoemap/comparisons.py | test_comparisons::no_large_memmap |
| DIRECTION-18 | FIX | `relations/gene_relations.parquet` is a required input (1.1): unreadable -> the stage stops; | tahoemap/comparisons.py | test_comparisons |
| DIRECTION-23 | FIX | Upstream flags are read with `flags.read_mask` in the flag functions only (5); | tahoemap/comparisons.py | test_comparisons |
| DIRECTION-24 | FIX | Selectivity values come from `tables/drug_line_response.parquet` only (1.1); | tahoemap/comparisons.py | test_comparisons |
| DIRECTION-25 | SCHEMA | `slots/selected_dd.npy` and `selected_z.npy` give each gene's K drug-doses with N in `genes.selected_n` ("K of N"; | tahoemap/comparisons.py | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-26 | LABEL-FREE | `keys.top_k` with key `dd`: abs(z) descending, dd ascending, a full stable order; | tahoemap/comparisons.py | test_comparisons::selection_ties |
| DIRECTION-27 | FLAG | `selected_sign` keeps 0 for a pooled z of 0 or NaN; | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| DIRECTION-28 | TWIN | `slots/resp_z_unclipped.npy`, `slots/n_clipped.npy`, `gene_line/resp_mean_unclipped.npy` and, per row, `D_unclipped` and `n_clipped` (2.2, 2.7). | tahoemap/comparisons.py | test_comparisons::twins_present |
| DIRECTION-29 | TWIN | The response test is run again on `resp_z` with the same arrangements and its own lambda: `D_uncorrected`, `T_uncorrected`, `log10_p_uncorrected`, ... | tahoemap/comparisons.py | test_comparisons::twins_present |
| DIRECTION-30 | SCHEMA | Per (gene, slot) `adj_kind`, `adj_rbar`, `adj_b`; | tahoemap/comparisons.py | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-31 | KEEP | REF_MAX, REF_MIN_GENES, REF_MEAN_MIN, REF_OWN_SHARE (the literal 0.5 named), REF_LINE_GENES, REF_LINE_FINITE_SHARE, REF_LINE_DD, REF_LINE_DRUGS, RE... | tahoemap/comparisons.py | test_comparisons (unit checks) |
| DIRECTION-32 | LABEL-FREE | The two halves of the drugs are `dds.parquet` `half` from `keys.compound_halves` (2.2 step 5); | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-33 | LABEL-FREE | Reference members by (abs(DD_z) desc, col asc) with `drugdoses.ref_n_tied_beyond`; | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-34 | UNCAP | Every (set, drug-dose) cell is tested for cells and selectivity (2.9); | tahoemap/comparisons.py | test_comparisons::every_test_written, row_counts |
| DIRECTION-35 | LABEL-FREE | run_stage uses no strata; | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-36 | KEEP | Random arrangements equal to the observed labels are redrawn (up to REDRAW_MAX rounds; | tahoemap/comparisons.py; docs/comparisons.md | test_comparisons (unit checks) |
| DIRECTION-37 | KEEP | VAR_FLOOR and the t-to-z conversion are part of the statistic (2.6 step 2, section 7); | tahoemap/comparisons.py; docs/comparisons.md | test_comparisons (unit checks) |
| DIRECTION-38 | LABEL-FREE | Every seed is `keys.label_free_seed` with a literal purpose and integer parts (2.1 seeds table) or `GC_SEED`. | tahoemap/comparisons.py | test_comparisons::seeds_label_free |
| DIRECTION-39 | XREF | One family per kind and set class over all lines (2.1); | tahoemap/comparisons.py | spec input xref / validate-genotype (9.3); test_comparisons::test_groups_api |
| DIRECTION-40 | UNCAP | Every set is tested on every kind (2.6-2.9); | tahoemap/comparisons.py | test_comparisons::every_test_written, row_counts |
| DIRECTION-50 | LABEL-FREE | A set is keyed by `cset`, ordered by sizes and sorted line-key lists (2.5); | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-52 | UNCAP | `set_overlaps.parquet` holds every overlapping pair with `n_shared` and `jaccard` (2.5); | tahoemap/comparisons.py; tahoemap/comparisons_view.py | test_comparisons::every_test_written, row_counts |
| DIRECTION-53 | FLAG | `line_sets.level_ratio` is a statistic (2.5); | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| DIRECTION-54 | NUMBERS-ONLY | The set's genes (`genes`, `n_genes`) and the control-target rates with `nonspecific_share` (2.10) are numbers; | tahoemap/comparisons.py | test_contract numeric_clean, identifiers; test_comparisons::no_interpretation_columns |
| DIRECTION-55 | DELETE | No sign or grade is set from overlaps; | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-56 | LABEL-FREE | Random sets take sizes from the low-count sets' positions and are drawn from a seed of sizes; | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-57 | LABEL-FREE | All draws are over positions in key order (2.1): lines in line order, genes in col order within pooled-CPM deciles (2.10), sets in cset order. | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-58 | FLAG | A test is computed wherever it is defined (2 lines per side, nu >= 1; | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| DIRECTION-59 | TWIN | `T_unscaled` and `log10_p_unscaled` beside `T` and `log10_p` (2.6 steps 5 and 8); | tahoemap/comparisons.py | test_comparisons::twins_present |
| DIRECTION-60 | TWIN | `log10_p_pooled`, `log10_p_own`, `own_used` and `log10_n_arr` beside `log10_p` (2.6 step 7); | tahoemap/comparisons.py | test_comparisons::twins_present |
| DIRECTION-61 | TWIN | `log10_p_empirical` beside `log10_p_pooled` (2.6 step 6); | tahoemap/comparisons.py | test_comparisons::twins_present |
| DIRECTION-62 | KEEP | `GC_SEED` (17) subsamples the null values for lambda, in target-then-column order of key-ordered targets (2.6 step 5). | tahoemap/comparisons.py | test_comparisons (unit checks) |
| DIRECTION-63 | UNCAP | Every test of every kind is written (section 0; | tahoemap/comparisons.py | test_comparisons::every_test_written, row_counts |
| DIRECTION-64 | FIX | Rows are produced in key order into column temporaries and written with `common.PartWriter`; | tahoemap/comparisons.py | test_comparisons |
| DIRECTION-65 | KEEP | BH over fixed families (2.1); | tahoemap/comparisons.py | test_comparisons::bh_blocked_equal, families |
| DIRECTION-66 | DELETE | `_pct_alert` and `FALSE_SHARE_ALERT` are not carried over; | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-67 | NUMBERS-ONLY | `controls.json` holds counts, rates and Poisson 95 % upper bounds with their definitions (2.10); | tahoemap/comparisons.py | test_contract numeric_clean, identifiers; test_comparisons::no_interpretation_columns |
| DIRECTION-68 | UNCAP | Every drug-dose is tested in `set_tests_cells/` (2.9) and `level_dd/` (2.12); | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_comparisons::every_test_written, row_counts |
| DIRECTION-69 | SCHEMA | One row per (set, target) with `partner_of` (the set's genes that list the target, a key list) and `target_role` (2.7). | tahoemap/comparisons.py | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-70 | KEEP | Control sets and targets are drawn with `label_free_seed("comparisons.null_controls", G, L, S0)` over positions in key order (2.10). | tahoemap/comparisons.py | test_comparisons (unit checks) |
| DIRECTION-71 | DELETE | No sign column; | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-72 | DELETE | No grade column; | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-73 | DELETE | No `reading` column, `_sides` or `_activity_words`; | tahoemap/comparisons_view.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-74 | UNCAP | The set's own genes are rows with `target_role` 1 (2.7); | tahoemap/comparisons.py | test_comparisons::every_test_written, row_counts |
| DIRECTION-75 | SCHEMA | `n_low_used`, `n_other_used`, `base_D`, `opp_share`, `rise_share` are columns (2.7); | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-76 | FLAG | `ref_ratio_best`, `sh_line`, `sh_none`, `n_carry`, `n_carry_none`, `n_carry_line` and `raw_share` are columns (2.7); | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| DIRECTION-77 | FLAG | `flagged_dd_share` is a flag_tally column computed in `flag_resp_tests` from `flags.read_mask` of the dd-level flags of core and tables (2.7); | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| DIRECTION-79 | SCHEMA | The per-drug-dose contributions are `set_tests_response_slots/z.npy` (cmp_resp_test x kslot), with the drug-dose of each slot in `slots/selected_dd... | tahoemap/comparisons.py; tahoemap/comparisons_view.py | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-80 | SCHEMA | `n_low_target_low`, `n_other_target_low` and `coabsent_jaccard` are columns of both set-test tables (2.7, 2.8); | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-81 | FLAG | The drug-dose's core and tables flags are shown by id and registry template through `flags.render` in comparisons_view for cells and selectivity ro... | tahoemap/comparisons_view.py; tahoemap/data/flags/comparisons.json | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| DIRECTION-82 | SCHEMA | `set_tests_cells/other_doses_n_q_lt.npy` and `set_tests_selectivity/other_doses_n_q_lt.npy` (2.9) with `drugdoses.n_other_doses` (2.4), the drug by... | tahoemap/comparisons.py; tahoemap/comparisons_view.py | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-83 | DELETE | `reason_tier` and its regular expressions are not carried over; | tahoemap/data/flags/comparisons.json | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-84 | LABEL-FREE | Covariates are an intercept and the first LEVEL_PCS principal components of the baseline levels, each PC's sign fixed by its largest entry (2.11); | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-85 | TWIN | `log10_p_uncalibrated` beside `log10_p` in `level_pairs.parquet` and `level_dd/` (2.11, 2.12); | tahoemap/comparisons.py | test_comparisons::twins_present |
| DIRECTION-86 | LABEL-FREE | The seed of `log10_p_r_diff` is `label_free_seed("comparisons.level_r_diff", col_x, col_y)` from the gene keys (2.11). | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-87 | FLAG | `r`, `r_swapped`, `log10_p_r_diff` and `kappa` are statistics (2.11); | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| DIRECTION-89 | FIX | Pairs are computed in blocks of LEVEL_PAIR_BLOCK into column temporaries, BH by the blocked sorted copy, the swapped r read from the CSR position o... | tahoemap/comparisons.py | test_comparisons |
| DIRECTION-99 | DELETE | `LOCUS_ENRICHMENT` and every `LOCUS_*` constant are not carried over; | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-100 | LABEL-FREE | No test id column; | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-101 | LABEL-FREE | Every file is sorted by its keys (2.1); | tahoemap/comparisons.py; tahoemap/comparisons_view.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-102 | SCHEMA | `genes.parquet` (2.13): sides, selection and correction counts, test counts as target and as level-pair gene, the counts at the q cut; | tahoemap/comparisons.py | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-103 | XREF | Organ enrichment of any line group is an xref genotype-part table (9.3); | tahoemap/comparisons.py; tahoemap/comparisons_view.py | spec input xref / validate-genotype (9.3); test_comparisons::test_groups_api |
| DIRECTION-104 | SCHEMA | `line_sets.parquet` (2.5) holds set keys, sizes and line-key lists; | tahoemap/comparisons.py | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-105 | SCHEMA | Every column definition is in the FileSpecs of `tahoemap/schema_parts/comparisons.py` (section 2); | tahoemap/schema_parts/comparisons.py | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-106 | DELETE | `comparisons/README.md` is `schema.readme("comparisons")` (2.15); | tahoemap/comparisons.py; tahoemap/schema_parts/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-107 | SCHEMA | `info.json` (2.14): dims, counts per family and q cut, inputs_used, parameters, flag thresholds and tallies; | tahoemap/comparisons.py | test_contract schema_complete; test_comparisons::row_counts |
| DIRECTION-110 | FIX | Peak memory is `common.peak_rss_mb()` as in every stage; | tahoemap/comparisons.py | test_comparisons |
| DIRECTION-111 | FIX | `run_stage(out, opts)` reads `opts.memory_gb` (I/O blocks through `common.chunk_size`) and is called by cli like every converted stage (1.2); | tahoemap/comparisons.py | test_comparisons |
| DIRECTION-112 | FIX | Selection reads dd rows and gene column blocks; | tahoemap/comparisons.py | test_comparisons |
| DIRECTION-114 | KEEP | THREADS workers over fixed compute units with one writer in key order (1.2). | tahoemap/comparisons.py | test_comparisons (unit checks) |
| DIRECTION-115 | KEEP | Text and JSON through the common writers (tmp file and `replace_file`); | tahoemap/comparisons.py | test_comparisons (unit checks) |
| VAULT-42 | LABEL-FREE | `line_sets.lines_low` and `lines_other` are `list<int32>` key_ref columns of line keys (2.5); | tahoemap/comparisons.py; tahoemap/comparisons_view.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| REVIEW-DATA-DOCS-94 | FIX | `review/dossier.py` is deleted by surfaces-base (round 2); | tahoemap/comparisons_view.py | test_comparisons |
| REVIEW-DATA-DOCS-95 | FIX | No arrow, grade or sign text: `comparisons_view.row_text` gives numbers and column names only (6.1); | tahoemap/comparisons_view.py | test_comparisons |
| REVIEW-DATA-DOCS-96 | FLAG | No `cap_keep`: comparisons_view orders by log10_q, log10_p, keys and shows the first n with `common.cap_rows` and `common.k_of_n` (6.1); | tahoemap/comparisons_view.py | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| REVIEW-DATA-DOCS-97 | FIX | Every block lists rows of every q with "k of N tests" (N from `genes.parquet`, `drugdoses.parquet`, `lines.parquet` or the file) and the path of th... | tahoemap/comparisons_view.py | test_comparisons |
| REVIEW-DATA-DOCS-134 | FIX | The unmeasured-source and pair tails are replaced by the gene and pair blocks of comparisons_view (6.1), numbers only; | tahoemap/comparisons_view.py | test_comparisons |
| REVIEW-DATA-DOCS-217 | FIX | `docs/direction.md` is deleted; | docs/comparisons.md | test_comparisons |
| REVIEW-DATA-DOCS-218 | FIX | `docs/comparisons.md` has no grades or tiers; | docs/comparisons.md | test_comparisons |
| REVIEW-DATA-DOCS-223 | FIX | No reading guide and no sign words; | docs/comparisons.md | test_comparisons |
| REVIEW-DATA-DOCS-224 | FIX | No text about what a result means; | docs/comparisons.md | test_comparisons |
| REVIEW-DATA-DOCS-227 | TEST | Arrangement, subsample and control seeds are `label_free_seed` of keys and sizes (2.1); | tahoemap/comparisons.py; tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::seeds_label_free |
| REVIEW-DATA-DOCS-228 | TWIN | Every response test has its uncorrected twin test (2.6 step 8; | tahoemap/comparisons.py; docs/comparisons.md | test_comparisons::twins_present |
| REVIEW-DATA-DOCS-229 | FIX | No sign column in any comparisons file and no sign text in `docs/comparisons.md`; | docs/comparisons.md | test_comparisons |
| REVIEW-DATA-DOCS-230 | FIX | No heavily-mutated-line handling, expected-false-share alert or same-locus constant: every line and row is kept, with counts and k of N (2.5-2.10). | tahoemap/comparisons.py | test_comparisons |
| REVIEW-DATA-DOCS-231 | FIX | No synthetic example with a reading; | docs/comparisons.md | test_comparisons |
| REVIEW-DATA-DOCS-232 | FIX | The low-count set paragraph of section 7 defines the sets by the count rule; | docs/comparisons.md; tahoemap/data/flags/comparisons.json | test_comparisons |
| REVIEW-DATA-DOCS-234 | NUMBERS-ONLY | `r_swapped`, `log10_p_r_diff` and `kappa` are kept (2.11); | tahoemap/comparisons.py; tahoemap/data/flags/comparisons.json | test_contract numeric_clean, identifiers; test_comparisons::no_interpretation_columns |
| REVIEW-DATA-DOCS-237 | FIX | No grade wording anywhere in comparisons files, docs or view texts (`no_interpretation_columns`). | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns |
| REVIEW-DATA-DOCS-238 | FLAG | `flagged_dd_share` is a flag_tally and F6 `resp_test_flagged_dd_share_ge` a registry flag (5); | tahoemap/data/flags/comparisons.json | test_comparisons::flags_registry_part, flags_inert_toy; test_inert |
| REVIEW-DATA-DOCS-241 | FIX | Every tested row is written with `log10_q` and `log10_q_set`; | tahoemap/comparisons.py | test_comparisons |
| REVIEW-DATA-DOCS-243 | FIX | No results text in the docs; | tahoemap/comparisons.py | test_comparisons |
| REVIEW-DATA-DOCS-244 | SCHEMA | No comparisons file has a grade, sign or reading column (`no_interpretation_columns`, 8.1); | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns |
| TESTS-07 | NUMBERS-ONLY | `tests/synth_plants/comparisons.py` declares the plants the checks use under a truth section `comparisons` with numbers only (gene, lines, factors); | tests/test_comparisons.py, tests/retire/comparisons.txt | test_contract numeric_clean, identifiers; test_comparisons::no_interpretation_columns |
| TESTS-44 | DELETE | `checks::lookup_direction` is retired (8.4) with replacement `test_comparisons::view_rows` (numbers, keys, k of N) and deleted by the harness (requ... | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::view_rows |
| TESTS-45 | DELETE | `checks::map_direction` (which wrote beside OUT/map) is retired with replacement `-` (8.4) and deleted by the harness; | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| TESTS-46 | DELETE | The `direction_checks` blocks are retired (8.4) with the replacements named there and deleted by the harness; | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| TESTS-55 | DELETE | The drug-dose list block (`_flags_text`, 'artifact flags') is retired with `-` and deleted (8.4). | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| TESTS-66 | DELETE | The drug-target class block is retired with `-` and deleted (8.4); | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| TESTS-80 | DELETE | The section-10 p53 counting block is retired with `-` and deleted (8.4); | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| TESTS-113 | DELETE | `test_fix_back::baseline_absent`, `coabsent_distance`, `changed_notes` and the output check `direction_notes` are retired with `-` and deleted (8.4). | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| TESTS-121 | DELETE | `tests/test_direction.py` is deleted; | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| TESTS-122 | FIX | `test_scale --stages comparisons --genes 62713` measures the stage at full width against `need()` (8.2 step 7); | tahoemap/comparisons.py | test_comparisons |
| TESTS-123 | TEST | Toy inputs come from the harness toy fixture writer, which writes the real file set with `_parts.json` and closes its memory maps (8.1); | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::row_groups_fixed |
| TESTS-126 | TEST | Planted genes and lines are read from the truth file and mapped to keys through the key tables (8.1 output checks); | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons |
| TESTS-128 | TEST | `seeds_label_free` (8.1) and invariance variant P (8.2 step 5). | tahoemap/comparisons.py; tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::seeds_label_free |
| TESTS-130 | DELETE | `tests/fixtures/direction_v2_seed0.tsv`, `direction_v5_seed0.tsv`, `direction_v6_seed0.tsv` are deleted; | tahoemap/comparisons.py; tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons::fixture_rows |
| COMPARISONS-N01 | FIX | Plain-file block I/O. | tahoemap/comparisons.py | test_comparisons::no_large_memmap |
| COMPARISONS-N02 | FIX | Exact enumeration of arrangements. | tahoemap/comparisons.py | test_comparisons::exact_enumeration |
| COMPARISONS-N03 | FIX | log10 p and q without a floor. | tahoemap/comparisons.py | test_comparisons::no_p_floor |
| COMPARISONS-N04 | FIX | Random sets tested on every kind. | tahoemap/comparisons.py | test_comparisons |
| COMPARISONS-N05 | FIX | Own BH families for controls and random sets. | tahoemap/comparisons.py | test_comparisons::families |
| COMPARISONS-N06 | FIX | Fixed compute units. | tahoemap/comparisons.py | test_comparisons::row_groups_fixed |
| COMPARISONS-N07 | TWIN | Level twins. | tahoemap/comparisons.py | test_comparisons::twins_present |
| COMPARISONS-N08 | SCHEMA | `comparisons.test_groups`. | tahoemap/comparisons.py | test_comparisons::test_groups_api |
| COMPARISONS-N09 | SCHEMA | `comparisons_view`. | tahoemap/comparisons_view.py | test_comparisons::view_rows |
| COMPARISONS-N10 | FIX | Legacy direction modules and old outputs. | tahoemap/comparisons.py | test_comparisons::legacy_imports, legacy_without_direction |
| COMPARISONS-N11 | FIX | `need()` counted from the inputs. | tahoemap/comparisons.py | test_comparisons |
| COMPARISONS-N12 | LABEL-FREE | Random set sizes and acceptance rule. | tahoemap/comparisons.py | test_invariance R, N, K, P; test_comparisons::seeds_label_free |
| DIRECTION-142 | DELETE | `docs/direction.md` is deleted in round 5 (C7.3) and replaced by `docs/comparisons.md` (40-comparisons 7); | docs/comparisons.md | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-145 | FIX | `docs/comparisons.md` documents `info.json["inputs_used"]` and the stops of DIRECTION-18/-19 (40-comparisons 7). | docs/comparisons.md | test_comparisons |
| DIRECTION-147 | DELETE | The review dossiers are not a place that shows comparisons (D3); | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-148 | DELETE | "How to read an arrow" and its worked readings go with `docs/direction.md` (A5). | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-150 | DELETE | Run figures stated as facts go with `docs/direction.md`; | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-151 | NUMBERS-ONLY | Replaced by the paragraph "Low-count line sets" of 40-comparisons 7 (definition, test, columns). | docs/comparisons.md | test_contract numeric_clean, identifiers; test_comparisons::no_interpretation_columns |
| DIRECTION-153 | NUMBERS-ONLY | Replaced by "Level and cells" of 40-comparisons 7 (correlations, covariates, calibration, twin). | docs/comparisons.md | test_contract numeric_clean, identifiers; test_comparisons::no_interpretation_columns |
| DIRECTION-154 | DELETE | The version history tuned on named results goes with the file (brief 1, A1, A5). | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-155 | DELETE | As DIRECTION-154. | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-156 | DELETE | Grades and tiers go; | tahoemap/data/flags/comparisons.json | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| DIRECTION-157 | KEEP | Rewritten as "Families and q" of 40-comparisons 7 (one family per kind, every test written, twins beside). | docs/comparisons.md | test_comparisons (unit checks) |
| DIRECTION-160 | TEST | `tests/test_direction.py` and its fixtures are deleted with direction (C7.3 comparisons); | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons |
| REVIEW-DATA-DOCS-222 | DELETE | The line goes with `docs/direction.md`. | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| REVIEW-DATA-DOCS-235 | DELETE | The version history driven by reviews goes with `docs/direction.md`; | tahoemap/comparisons.py | test_comparisons::no_interpretation_columns; test_contract numeric_clean |
| TESTS-125 | FIX | `tests/test_direction.py` is deleted in round 5; | tests/test_comparisons.py, tests/retire/comparisons.txt | test_comparisons |

## 3. Contract parts added

- FileSpecs (81, `tahoemap/schema_parts/comparisons.py`): `comparisons/slots/*` (selection, orientation, clipped and
  unclipped responses, correction kind / rbar / b / s, adjusted responses, n_clipped), `gene_line/*` (side,
  line_used, resp_mean and its twins, level residuals), `lines.parquet`, `drugdoses.parquet`, `line_sets.parquet` (48
  per-kind columns and 6 twins), `set_overlaps.parquet`, `set_tests_response.parquet` (+ `_parts.json`),
  `set_tests_response_slots/z.npy`, `set_tests_baseline.parquet` (+ `_parts.json`), 19 arrays each of
  `set_tests_cells/` and `set_tests_selectivity/`, `controls.json`, `level_covariates.npy`, `level_pairs.parquet` (+
  `_parts.json`), `level_dd/*` (8 units), `genes.parquet`, `info.json`, `README.md` (= `schema.readme`); flag files
  from the registry part. List key_ref columns (`lines_low`, `lines_other`, `genes`, `partner_of`) are `list<int32>`
  multisets.
- Axes: `kslot` (info.json parameters.response_drugdoses_used), `cset` (entity, rows of line_sets), `cov`
  (info.json level.n_covariates), `cmp_resp_test`, `cmp_base_test`, `cmp_level_pair` (rows of their tables).
  Entity: `cset`.
- Params: 60 (module tahoemap.comparisons; section 1.4 of the reading file), two renamed (section 9).
- Option: `--response-drugdoses N|all` (default 10; recorded in info.json `options` and
  `parameters.response_drugdoses_used`).
- Flags: 21 (F1 slot_pooled_z_zero_or_nan; F2-F11 resp_test_*; F12 base_test_target_low_share_gt; F13-F15 set_*;
  F16 cells_test_side_lines_lt, F17 sel_test_side_lines_lt; F18 dd_cells_var_p_ge; F19 level_pair_n_lt, F20
  level_pair_abs_r_gt_swapped_p_lt; F21 level_dd_n_lt), thresholds read only in the nine flag functions; flag unit
  readers / writers `FLAG_UNIT_WRITERS = (_flag_mask, _flag_ids, flag_lines)`.
- Public functions: `run_stage(out, opts)`, `need(dims, opts)`, `test_groups(out, groups, kinds, targets, strata,
  seed_parts, perms)`, `r_diff`, `lowcount_sets`, `random_sets`; `comparisons_view` (6.1 API).

## 4. Retire entries (`tests/retire/comparisons.txt`, 46 entries)

| Block | Replacement | Reason |
|---|---|---|
| checks::stage stamp and outputs (edges, groups, controls, info, README with every column) | test_comparisons::row_counts | TESTS-46 |
| checks::every edge has p, q, grade, kind, sign and alerts ... | test_comparisons::no_interpretation_columns | TESTS-46 |
| checks::rise or fall: rise_share, the mixed alert, ... | test_comparisons::slot_shares | TESTS-46 |
| checks::a gene's natural level -> its partners' response (NFE2L2 -> NRF2 targets; ...) | test_comparisons::planted_level_pairs | TESTS-46, TESTS-07 |
| checks::a natural knockout -> its partners respond less (null_response, ...) | test_comparisons::planted_lowcount_set | TESTS-46 |
| checks::negative controls (random pseudo-groups, permuted levels) ... | test_comparisons::random_controls | TESTS-46 |
| checks::direction_view: every edge in one display row, ... | test_comparisons::view_rows | TESTS-46 |
| checks::registered after graph: a finished older output runs direction, validate, vault, map, explorer | test_comparisons::legacy_without_direction | TESTS-46 |
| checks::TP53 -> CDKN1A ..., checks::TP53 -> cells ..., checks::validation report: the Direction section ..., checks::the direction drug-dose lists ..., checks::the VERSION 5 rules ..., checks::drug-target classes ..., checks::section 10: the p53 control counts ..., checks::tests/test_direction.py check(out) | - | D3 (deleted direction feature): TESTS-46, -55, -66, -80, -121 |
| test_fix_back::baseline_absent, coabsent_distance, changed_notes, direction_notes | - | TESTS-113, D3 |
| the 27 blocks of tests/test_direction.py (file deleted) | - | D3: tests/test_direction.py deleted |

`checks::lookup_direction` and `checks::map_direction` of the 8.4 table are not block ids of `blocks.tsv` (an entry
matching no block is a FAIL of `retire_entries`), so they have no entry. The direction blocks of other owners stay
theirs: `checks::direction sections: gene, drug and line notes ...` (vault), `checks::probable direction: side-panel
lists ...` and `test_surfaces::map_direction_checks` (map), `checks::probable direction in gene / drug / line / pair
...` (lookups); they read `direction_view`, which returns None on a fresh OUT. In the seed-0 run_tests they are SKIP
(the fixture pipeline stops at explorer, `tables--1`), so no evidence shows them failing for want of `direction/`;
none is retired here.

## 5. Deprecated names kept

None added. The legacy `tahoemap/direction.py` and `direction_view.py` keep importing `common` deprecated names
(`ARROW`, `ARROW_ASCII`, `ALERT`, `ALERT_ASCII`, `Q_ZERO`, `cap_keep`, `has_artifact`, `stable_seed`), `tlib`,
`tensor.AMB_FRAC`, `mechanisms.SALT_WORDS` and `mechanisms.molecule_key`; they wait for explorer-export (round 8, which
deletes the two modules) and `contract--final` (round 9).

## 6. Legacy units kept and their readers

An OUT that still holds `direction/` from an older run keeps it (comparisons deletes nothing outside
`comparisons/`); its readers are the legacy `direction_view` (vault round 6, map and look-ups round 7, explorer round
8). A fresh run writes no `direction/`; `direction_view.load(out)` returns None there.

## 7. Test results

All runs with `TAHOEMAP_TEST_MEMORY_GB=6` (and `--memory-gb 6`) on a machine shared with one other builder (load
11-19 during the runs). Fix step rows first; the rows after them are the build's runs (delivered code), kept for the
checks the fix step did not rerun.

| Command (land repair 1, head 9a6a8c6a, machine shared but lightly loaded) | Result |
|---|---|
| `git diff --name-only finalized...obj/comparisons` | 15 paths outside `plan/`, every one in the owned list; 0 outside it |
| `python3 tests/test_contract.py --static` | 30 checks: 18 PASS, 1 FAIL (`deprecated_unused`, the standing finals, as on `finalized`), 11 LEGACY (`line_length`, `no_model_names`: hits only in legacy `html_map.py`, `review/`) |
| `python3 tests/run_tests.py --seed 0` (W/rt4, 28.7 min) | 251 PASS, 8 FAIL, 260 SKIP, 0 WARN, 15 LEGACY, 3 RETIRED, 0 RETIRED_PENDING; the status of every block equals the fix step's run (the same 8 FAILs, causes in the table below); `tests/fixtures/reference_cache/` unchanged after the run (3 tracked files, nothing untracked) |
| `python3 tests/test_comparisons.py` (standalone, default work folder `<tempdir>/tahoemap_test_<hash>/comparisons`, fresh seed-0 run, 14.2 min) | 33 PASS, 1 FAIL `legacy_without_direction` (request-caused, `tables--1`; no fixture-cache message); repository clean after the run |
| `legacy_without_direction`, negative control (scratch worktree, the fixture folder passed as `--reference-cache` as before the repair) | FAIL: "tests/fixtures/reference_cache changed by the run: 5 files written" (the 3 sidecars, `gtf_genes.parquet`, `gtf_proteins.parquet`) |
| `python3 tests/test_docs.py --regenerate`, then `test_docs` (scratch worktree at the repair head; the docs owner's standing action of 8.5 item 5, not committed: the 5 files are docs-owned) | 5 files regenerated (README.md, docs/DESIGN.md, docs/method.md, docs/quick-start.md, docs/files.md); `generated_current` PASS (70 blocks), test_docs 18 PASS |
| line length, model names (the 22 paths of the branch diff, 17 of them present (5 are deletions), and the notes) | 0 Python lines over 120 characters, 0 `MODEL_NAME_PATTERNS` hits |

| Command (fix step) | Result |
|---|---|
| `python3 tests/test_comparisons.py` (fresh seed-0 data and pipeline run, 34 checks, 22 min) | 33 PASS, 1 FAIL: `legacy_without_direction` (request-caused, `tables--1`: run --from comparisons finishes comparisons, reference, validate, vault, map and stops in the legacy explorer on tables/drug_effects). New checks: `n_arr_rows` (169,006 gene rows, 48,676 cells), `ref_ratio_used_lines` (83,137 rows), `phase_memory` (traced vs holds: E 204 vs 292 MB, F 71 vs 74, G level_dd 109 vs 123); `planted_level_pairs` 29 of 40 (deviation 7); `fixture_rows` 69 rows equal (fixture rewritten) |
| the new and changed checks on the delivered code (80739da1) or its seed-0 output | FAIL: `n_arr_rows`, `ref_ratio_used_lines`, `guard_rule`, `test_groups_api` (order), `view_rows` (capped list), `phase_memory`, `row_groups_fixed` (stage log warning) |
| stage reruns on the fixture's inputs (`out1` R1/R3 fixed; `out3`, `out4` with every R4 change) | 105 files byte-identical among the reruns (`info.json` run facts differ); `row_groups_fixed` chunks 1 and 7 byte-identical |
| memory on the tiles x10 / x40 (section 8) | peak RSS 1.207 / 1.213 GB vs need 1.174 / 1.240 GB: within 1.10 x need + 0.10 |
| `python3 tests/test_contract.py --static` | 30 checks: 18 PASS, 1 FAIL (`deprecated_unused`, the standing finals, as on `finalized`), 11 LEGACY |
| line length, model names (owned files, plan files of the package, notes) | 0 Python lines over 120 characters, 0 `MODEL_NAME_PATTERNS` hits |
| `python3 tests/run_tests.py --seed 0` (fix step) | 251 PASS, 8 FAIL, 260 SKIP, 0 WARN, 15 LEGACY, 3 RETIRED, 0 RETIRED_PENDING. test_comparisons 33 PASS, 1 FAIL (`legacy_without_direction`); the 8 FAILs are request-caused or standing: `run_tests::pipeline`, `test_export::explorer_command_line`, `test_contract::schema_complete` (explorer.tmp only), `::lists_off_on`, `test_comparisons::legacy_without_direction` (all `tables--1`), `test_contract::deprecated_unused` (standing finals), `test_harness::blocks_inventory` (`comparisons--4`), `test_docs::generated_current` (`comparisons--2`). The build's `planted_level_pairs` and two `numeric_clean` FAILs are gone |
| `python3 tests/test_invariance.py --to comparisons --variants P,R,chunks:min,chunks:7` (fix step) | 4 PASS, 0 FAIL: P SAME 2063, R 2055, chunks:min 2067, chunks:7 2067; DIFF 0, RULE 0, MISSING 0 in every variant (base 9.8 min under load 12-15) |
| test_inert, invariance N, K, D, S, X (fix step) | not rerun: the fix changes no flag rule (`flags_inert_toy` PASS) and no option path; the build's runs below |

| Command (build, delivered code) | Result |
|---|---|
| `python3 tests/test_comparisons.py --units` | 12 PASS (unit checks on toy arrays; `bh_blocked_equal` 1,000,000 tests, tracemalloc peak 8.50 MB against 9.05 MB; `no_p_floor` log10 p -927) |
| `test_comparisons` in run_tests (31 checks on the seed-0 fixture) | 29 PASS, 2 FAIL: `planted_level_pairs` (rule-caused, section 11), `legacy_without_direction` (request-caused, `tables--1`) |
| `python3 tests/run_tests.py --seed 0` | 247 PASS, 11 FAIL, 260 SKIP, 0 WARN, 13 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (table below) |
| `python3 tests/test_contract.py --static` (after the A5 fix) | 30 checks: 18 PASS, 1 FAIL (`deprecated_unused`, the standing finals: 53 deprecated names used by legacy modules, as on `finalized`), 11 LEGACY |
| `python3 tests/test_contract.py --out <run_tests OUT> --only numeric_clean,identifiers:output,flags_in_outputs` (after the A5 fix) | 4 LEGACY (hits in legacy code and units only), 0 FAIL |
| `python3 tests/test_invariance.py --to comparisons --variants R,N,K,P,D,S,X,chunks:min,chunks:7` | 9 PASS, 0 FAIL: R SAME 2055, N 2055, K 2055, P 2063, D 2043 (OPTION 18), S 2067, X 2066 (OPTION 1), chunks:min 2067, chunks:7 2067; DIFF 0, RULE 0, MISSING 0 in every variant (base run 5.3 min; 145 min in all under load) |
| `python3 tests/test_inert.py --to comparisons --modes blank,random:1,extreme,min_cells` | 4 PASS, 0 FAIL: blank (193 flag units changed), random:1 (250), extreme (197), min_cells (11; min-cells 1, OPTION 2); DIFF 0 in every mode (base run 18.5 min under load 18-22) |
| `test_scale --stages comparisons --genes 62713` | DEFERRED (section 11) |
| line length, model names | 0 Python lines over 120 characters and 0 `MODEL_NAME_PATTERNS` hits in the owned files and plan files of the package; test_contract `line_length` and `no_model_names` LEGACY with hits only in legacy modules (`html_map.py`, `review/`) |

run_tests seed 0, per file: test_comparisons 29 PASS, 2 FAIL; test_contract 23 PASS, 5 FAIL, 3 SKIP, 13 LEGACY;
test_docs 17 PASS, 1 FAIL; test_harness 18 PASS, 1 FAIL, 2 SKIP; test_export 10 PASS, 1 FAIL, 2 SKIP, 1 RETIRED;
test_reference 26, test_relations_rules 46, test_tables_rules 29, test_surfaces_rules 16, test_validate_rules 12,
test_mechanisms 11 (1 SKIP), test_windows 10 (2 RETIRED, 1 SKIP) PASS; checks 93, test_core_rules 56, test_direction
26, test_explorer 19, test_explorer_browser 17, test_fix_back 19, test_surfaces 21 SKIP (the fixture pipeline exits 1
at the legacy explorer).

| FAIL | Cause |
|---|---|
| `run_tests::pipeline` (exit 1 at explorer: "tables/drug_effects.parquet is not reproduced exactly by the explorer's arrays") | request-caused: `tables--1` (open, owner explorer-data), as at every land since tables; comparisons and every stage before it finish (comparisons 2.0 min) |
| `test_export::explorer_command_line` | request-caused: `tables--1` (no explorer written), as on `finalized` |
| `test_contract::schema_complete` | request-caused: `tables--1` (1,520 problems, all under the leftover `explorer.tmp/`; 0 elsewhere, every comparisons file declared) |
| `test_contract::lists_off_on` | request-caused: `tables--1` (no explorer stamp) |
| `test_contract::deprecated_unused` | pre-existing standing finals (`contract--final`), as on `finalized` |
| `test_contract::numeric_clean`, `::numeric_clean:code` | fixed after the run: the word 'upstream' in a docstring of `_flag_mask` (commit "no A5 word"); `--static` and the output rerun above have no comparisons hit |
| `test_harness::blocks_inventory` (223 rows in blocks.tsv, 196 found: the 27 rows of the deleted tests/test_direction.py) | request-caused: `comparisons--4` (harness rewrites blocks.tsv; the retire entries must stay while the rows exist) |
| `test_docs::generated_current` (25 generated blocks of README.md and docs/DESIGN.md differ: the stage list now names comparisons) | request-caused: `comparisons--2` (docs regenerates them) |
| `test_comparisons::planted_level_pairs` | rule-caused (section 11) |
| `test_comparisons::legacy_without_direction` (run --from comparisons exits 1 in explorer; `gene NFE2L2` passes; no direction/) | request-caused: `tables--1` (the legacy explorer stage stops on tables/drug_effects, not on direction) |

## 8. need() at REAL_DIMS and measured times

(Fix step, CMP-R4.) `need()` = INTERPRETER_GB + the largest phase of `_holds(G, D, L, K, S0, T_r, R2)`: each phase's
arrays at chunk 1 and a `modules imported` hold (MODULES_GB 0.18), with per-unit costs measured under tracemalloc
(deviation 8). `need(common.REAL_DIMS)` (G 62,713, D 1,132, L 50, K 10; estimates S0 = round(0.319 G) = 20,005, T_r =
300 S0, R2 = 2 G min(100, G - 1) = 12,542,600): `mem_gb` 2.236 GB (peak phase F families 2.156 GB; the other phases:
load 0.946, A 0.389, B 0.649, C 0.938, D 1.259, E 2.113, G pairs 1.091, G level_dd 1.727 GB), disk 9.291 GB, largest
temporary 1.405 GB (`tmp:comparisons/_tmp/set_tests_response`; `..._baseline` 0.727, `..._level_pairs` 0.652 GB).

Measured peak RSS against need() on the review's tiles of the seed-0 inputs (final code; chunks min, `--memory-gb 6`;
the rule of test_scale is peak <= 1.10 x mem_need + 0.10 GB):

| Tile | Peak RSS (sampled / ru_maxrss) | mem_need | Bound | Delivered code (review) |
|---|---|---|---|---|
| x10: G 12,220, R2 1.51 M, all constants (18.1 min) | 1.185 / 1.207 GB | 1.174 GB | 1.391 | 1.412 GB vs 0.615 |
| x40: G 48,880, R2 6.06 M, PERMS 10, N_RANDOM 2, NULL_CONTROL_SETS 5 (14.2 min) | 1.165 / 1.213 GB | 1.240 GB | 1.464 | 2.22 GB vs 1.053 |

Measured on the seed-0 fixture (G 1,222, D 283, L 18): 1.0 min alone; 26 low-count sets, 60 random sets, 26 control
sets, 84,503 rows per gene-target file, 151,470 level pairs, level lambda 1.004; need() `mem_gb` 0.552 GB (phase E:
four threads of `_contrast` temporaries).

## 9. Deviations

1. Param names: `Z_CLIP` is `RESP_Z_CLIP` and `ROW_GROUP_GENES` is `PAIR_ROW_GROUP_GENES`: Param names are global and
   embed registers `Z_CLIP`, tables `ROW_GROUP_GENES` (`schema.check_records` refuses a duplicate). Values unchanged
   (10, as specified). docs/comparisons.md names `RESP_Z_CLIP`; request comparisons--2 tells docs.
2. (Fix step, CMP-R4: withdrawn.) The level pairs are now as designed: computed per LEVEL_PAIR_BLOCK rows into column
   temporaries (`comparisons/_tmp/level_pairs`, 52 B per row, in `need().tmp_bytes`), BH in blocks from the temporary,
   rows written per row group; `_level_pairs` returns before `_level_dd` starts.
3. Toy inputs: the harness has no toy writer for the full atlas / tensor / tables / relations file set
   (`tests/_helpers.py` has `toy_tables` and `write_toy_parts` only). The unit checks build toy arrays and call the
   stage's functions; the checks that need a stage run (`test_groups_api`, `no_large_memmap`, `row_groups_fixed`,
   `flags_inert_toy`) rerun the stage on a hard-linked copy of the fixture's inputs (folders of the stages before
   comparisons linked, `reference/` and the stamps copied, so no write reaches the fixture). The permuted-keys
   part of `seeds_label_free` is test_invariance P.
4. `slot_shares` recomputes `n_slots`, `z2_signed_sum`, `k_best` / `z_best` from `set_tests_response_slots/z.npy`
   (not `opp_share`, `rise_share`, `raw_share`, `sh_*`, `n_carry*`, which need the slot arrays of the target).
5. `--write-fixture` writes the table to the work folder, prints the diff against `tests/fixtures/` and replaces the
   fixture (8.1 and TESTS-125 together).
6. `flags_inert_toy` compares whole files: files that hold a flag-role column are left out of the byte comparison
   (the column-level comparison is test_inert's).
7. (Fix step, CMP-R5) `planted_level_pairs` on the seed-0 fixture applies the rule restated by request
   `comparisons--5`: at least half of the (NFE2L2, truth target) rows with r > 0 and log10_p_uncalibrated <
   log10(0.001), each with abs(r_swapped) < abs(r); the q count is reported in the detail. The q rule of 8.1 stays
   for a real-width run.
8. (Fix step, CMP-R4) need() holds differ from the table of 3.1 where measurement showed more: `_holds()` gives each
   phase's arrays from traced per-step costs (module constants E_COPIES, E_DD_COPIES, F_ROW_BYTES,
   F_GROUP_ROW_BYTES, CAL_VALUE_BYTES, A_GENE_COL_BYTES, MODULES_GB; section 8) and a `modules imported` hold. The
   largest gaps to the design: a set test holds about 10 float64 arrays of targets x (PERMS + 1) (a random set: every
   gene) and 16 x RESP_BLOCK K (PERMS + 1) float64 of `_contrast` temporaries per thread; the families read whole
   columns of a gene kind (110 B per row); a row group of `set_tests_response` costs about 850 B per row while it is
   written; the level calibrations hold their null values (1,000,000 for level_dd). `mem_gb` at REAL_DIMS is
   2.236 GB instead of the designed 0.76 GB (within the 6 GB budget). Request `comparisons--6` asks the plan to
   restate the table.
9. (Fix step, CMP-R2) `test_groups` seeds its pooled-null subsample with the purpose `comparisons.test_groups_null`
   (caller's seed parts, n_low, n_other, kind code), a purpose not in the seed table of 2.6 (which names
   `comparisons.null_subsample` with the set's cset for `run_stage` only).

## 10. Requests filed

- `comparisons--1` (contract, applied as spec input 3.6): HARDLINK_DIRS from `active_stages()`.
- `comparisons--2` (docs, open): README rows (stage, package, the test_direction row, the docs/direction.md row),
  DESIGN.md, method.md, quick-start.md direction text replaced by docs/comparisons.md.
- `comparisons--4` (harness, open): delete the retired blocks and their entries; drop the `expected` texts of the
  truth section `direction`; the plants plug-in is already loaded with `--plants all`.
- `comparisons--5` (plan, the spec owner, open; fix step, CMP-R5): restate `planted_level_pairs` for the seed-0
  fixture (deviation 7); keep the q criterion for a real-width run.
- `comparisons--6` (plan, the spec owner, open; fix step, CMP-R4): replace the holds table of 3.1 by the measured
  holds of `_holds()` (deviation 8); `mem_need` at REAL_DIMS 2.236 GB.

## 11. Known limits

- `planted_level_pairs` (fix step): of the 40 (NFE2L2, NRF2 target) rows of the seed-0 fixture, 39 have r > 0 but
  10 reach q < Q_CUT (dof 10-13; the family holds every directed relations pair, 145,116 tested rows, BH cut log10 p
  -5.272); 29 have r > 0 and log10_p_uncalibrated < -3, each with abs(r_swapped) < abs(r). The check applies the
  rule of request `comparisons--5` (deviation 7) and PASSes; the q rule is for a real-width run.
- The fixture pipeline stops in the legacy explorer on tables/drug_effects (request `tables--1`, as on
  `finalized`); comparisons and the stages before it finish.
- `test_scale --stages comparisons --genes 62713` was not run: the test's precheck asks for 35 GB of free disk and
  the shared disk had 31-34 GB free during this build (24-27 GB in the fix step). need() at REAL_DIMS is in section
  8, confirmed on two tiled sizes (x10, x40). At the fixture size the stage alone peaks at 0.52 GB RSS against need()
  `mem_gb` 0.552 GB. On both tiles the RSS stays at 0.67-0.70 GB from phase F to the end (freed heap kept by the
  allocator, 0.3-0.4 GB above the stage base); the phases after F peak within their holds above that floor, and the
  stage peak is phase F's.
  The scale run belongs to the land or integration step.

## 12. Review responses (fix step, contract 8.1 step 6)

The review `plan/reviews/comparisons.md` holds the findings and the full answers ("Answers of the builder"). Every
check named below, except `planted_level_pairs` (CMP-R5 is about the rule itself), FAILs on the delivered code
(80739da1) or its seed-0 output, and PASSes now.

| Finding | Answer | Fix | Check that would have caught it |
|---|---|---|---|
| CMP-R1 (major) arrangement count C(2 nl + no, nl) | fixed | `_n_arr_vec(n_low_used, n_other_used)` = C(nl + no, nl); fixture rewritten (3 family rows: baseline lowcount cut -2.517 -> -2.549, n_q_lt 112 -> 99; response lowcount cut -4.548 -> -4.727, n_q_lt 11 -> 10, uncorrected 11 -> 10). Rerun on the same inputs: log10_p changes in 9,446 response, 8,525 baseline rows, 1,885 cells; worst row baseline cset 25 target 1211: -6.59 -> -2.18 = log10(1/153) | `n_arr_rows` (every row of the four kinds), `guard_rule` through `_test_set` |
| CMP-R2 (major) test_groups null seed by list position | fixed | seed purpose `comparisons.test_groups_null` with the caller's seed parts, n_low, n_other, kind code (deviation 9) | `test_groups_api`: two groups in both orders, NULL_MAX lowered so the null is subsampled: identical rows |
| CMP-R4 (major) need() about half of the peak | fixed | level pairs into column temporaries and returned before level_dd; arrays released after their phase; phase A chunk by measured bytes; D sets and E blocks; need() from `_holds()` with measured costs (deviation 8) | `phase_memory` (traced peak per phase <= holds); tiles x10 / x40 peak RSS 1.207 / 1.213 GB vs need 1.174 / 1.240 GB (section 8) |
| CMP-R3 (minor) ref_ratio_best over every finite line | fixed | `_resp_stats` masks both sides with the target's used lines (1,478 of 83,137 rows change) | `ref_ratio_used_lines` |
| CMP-R5 (minor) planted_level_pairs fails by construction | fixed by request | request `comparisons--5` to the plan; the check applies the restated fixture rule (deviation 7) and reports the q count: 29 of 40 rows (half 20), q count 10 | `planted_level_pairs` |
| CMP-R6 (minor) RuntimeWarning in every stage log | fixed | `np.diff` inside `np.errstate` in `_own_counts` | `guard_rule` (warnings as errors on NaN rows), `row_groups_fixed` (no "Warning" in a stage log) |
| CMP-R7 (minor) capped set gene list without its file | fixed | `_set_head` passes `comparisons/line_sets.parquet` to `common.k_of_n` | `view_rows` (every capped "k of N" names its file; a set with more than 5 genes) |

## 13. Land repair 1 (round 5)

Why the land stopped: step 2 of the land found 3 paths of `finalized...obj/comparisons` outside the owned list,
`tests/fixtures/reference_cache/{Homo_sapiens.GRCh38.112.gtf.gz,chembl_drugs.json,gtf_genes.parquet}.meta.json`,
added by commit 05a599d0. Root cause (owned file): `tests/test_comparisons.py` passed the fixture folder itself as
`--reference-cache` (in `legacy_without_direction` and in the standalone pipeline run of `main`); the reference stage
writes its sidecars and derived tables (`gtf_genes.parquet`, `gtf_proteins.parquet`, ignored by `.gitignore`) into
its cache folder, so a test run wrote into the repository.

| Commit | Change |
|---|---|
| 23fc974b | merge of `finalized` (only work-in-progress saves since c9f98272; no conflict) |
| 39e30321 | `git rm` of the 3 sidecars; `_cache_copy(workdir, name)` gives each run a fresh copy of the fixture folder in the work folder (as `run_tests.fresh_cache` does); `legacy_without_direction` FAILs when the fixture folder changes |
| 9a6a8c6a | the check compares (bytes, mtime) of every file of the fixture folder before and after its run (a rewritten file is caught too); the standalone default `--work` is `<harness work folder>/comparisons` (contract 8.2), no longer `tests/_work_comparisons` inside the repository |

Requests: no open request is addressed to comparisons; no new request (the other tests that use the fixture folder
copy it, `tests/relabel_synthetic.py` only reads it). The stage code (`tahoemap/`) is unchanged since the fix step
(ac4c0ebf), so the fix step's invariance (P, R, chunks:min, chunks:7), the build's inert and invariance runs and the
tiled memory runs of section 8 stand. Land checks at the repair head: section 7, first table.

## 14. Amendment amend-r5: fixture rewrite (request xref--10)

`tests/fixtures/comparisons_seed0.tsv` rewritten by `python3 tests/test_comparisons.py --write-fixture` on the seed-0
data of `run_tests.py --seed 0` (every plug-in, xref's included; `TAHOEMAP_TEST_MEMORY_GB=6`). No comparisons code
changed. Diff reviewed: 60 of the 69 rows change, as request xref--10 measured: the 9 set_tests_response rows of the
gluco partners (e.g. SYNTH0881|SYNTH0313 D 1.841 -> 1.861, T 14.45 -> 14.24, log10_q -6.366 -> -6.607), the 40
level_pairs rows of NFE2L2 (e.g. NFE2L2|SYNTH0956 r 0.9 -> 0.9026, log10_p -5.272 -> -5.368) and 11 family rows (m,
log10_p cut and n_q_lt; level_pairs|pairs m 145116 -> 144682); the 9 rows of level_dd, set_tests_baseline|random,
set_tests_cells and set_tests_response|random(_uncorrected) are unchanged. The written table equals the expected table
of the request line for line. `test_comparisons::fixture_rows`: PASS, 69 fixture rows equal.
