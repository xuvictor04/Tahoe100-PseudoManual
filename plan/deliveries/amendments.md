# Amendments (contract 8.1 step 8)

## amend-r1 (after round 1; landed packages: contract, harness)

Branch `obj/amend-r1` from `finalized` ff5ed461; worktree checks on synthetic data seed 0 with
`TAHOEMAP_TEST_MEMORY_GB=6`.

### Requests

| Request | Owner | Status | Change |
|---|---|---|---|
| `plan/requests/harness--1.md` | contract | applied in amend-r1 | `tests/retire/contract.txt`: the entry `test_windows::files` (replacement `test_contract::in_use_text`, until `-`, CORE-11) deleted; the harness rewrote the block's FileInUse line in its land repair 1, so the block runs again. 2 entries remain (`checks::stage order ...`, `test_export::basic`). `plan/deliveries/contract.md` retire table: the row notes the deletion. |
| `plan/requests/contract--final.md` | contract | open (deferred) | Standing final request (contract 8.3: STATUS open until round 9); its own text sets it for the round-9 amendment step, once every reader of the deprecated names and legacy units has converted (13 legacy modules still read them). Not applied, not rejected. |
| `plan/requests/harness--final.md` | harness | open (deferred) | Standing final request (contract 8.3: open until round 9); it waits for the legacy truth readers (validate, vault, checks.py, the direction blocks) to go. Not applied, not rejected. |

Requests not counted: `contract--1` (rejected earlier; owner plan tooling, not a package), `contract--2`, `contract--3`
(applied by the harness in its land repair 1).

Precondition of harness--1 (before the change, `finalized` ff5ed461): `python3 tests/test_windows.py`: 43 checks,
43 passed, 0 failed; `test_windows::files` PASS (5 lines).

### Checks (worktree, after the change)

Files changed by the amendment: `tests/retire/contract.txt` (contract), `plan/requests/harness--1.md`,
`plan/deliveries/contract.md`, this file. Landed package whose files changed: contract.

| Command | Result |
|---|---|
| `python3 tests/test_contract.py --static` | 29 checks: PASS 20, LEGACY 9, 0 FAIL; `retire_entries` PASS (0 problems; 2 entries) |
| `python3 tests/test_contract.py` (fresh fixture run, seed 0) | 43 checks: PASS 23, SKIP 6, LEGACY 14, 0 FAIL (107 s); SKIP: twins, keys:output, xref_writes, numeric_beside_xref, lists_off_on:with_suite_lists, explorer_paths (stages of packages not landed); `in_use_text` PASS |
| `python3 tests/run_tests.py --seed 0` | 279 PASS, 0 FAIL, 35 SKIP, 1 WARN, 14 LEGACY, 2 RETIRED, 0 RETIRED_PENDING, exit 0, summary printed (harness land: 278 PASS, 3 RETIRED; `test_windows::files` moves from RETIRED to PASS). RETIRED: `checks::stage order ...` and `test_export::basic` (test_contract::stage_order PASS). `test_contract::in_use_text` PASS; `test_harness::retire_entries` PASS (tests/retire: 2 entries, 0 problems) |
| `python3 tests/run_tests.py --seed 0 --reuse --only "test_windows::*"` (the request's TEST) | 13 PASS, 0 FAIL, 1 SKIP (`real_os`, platform), 0 RETIRED; `test_windows::files` PASS |
| `python3 tests/test_invariance.py --to explorer --seed 0` | 9 SKIP (R, N, K, P, D, S, X, chunks:min, chunks:7): no converted stage up to explorer (HD-C10, round 1) |
| `python3 tests/test_inert.py --to explorer --seed 0` | 4 SKIP (blank, random:1, extreme, min_cells): no flag unit |
| line length and model names (`test_contract::line_length`, `no_model_names`) | LEGACY only: 3 line-length hits and 19 model-name hits, all in legacy files of packages not landed (README.md, docs/*, tahoemap/review/*, atlas_core, html_map, tools/port_from_old.py), unchanged by this step; added lines of the amendment: 0 model-name hits, no Python file changed |
| docs regeneration (8.5 step 5) | not run: docs has not landed |

### Land (from the main checkout, `finalized` def155f4 + `git merge --squash obj/amend-r1`)

`py_compile` of the 70 tracked Python files outside `plan/`: OK. `test_contract.py --static`: 29 checks, PASS 20,
LEGACY 9, 0 FAIL (`retire_entries` 2 entries, 0 problems). `run_tests.py --seed 0`: 279 PASS, 0 FAIL, 35 SKIP,
1 WARN, 14 LEGACY, 2 RETIRED, 0 RETIRED_PENDING, exit 0 (352 s; `test_windows::files` PASS,
`test_contract::in_use_text` PASS). `test_contract.py` (fresh fixture run): 43 checks, PASS 23, SKIP 6, LEGACY 14,
0 FAIL. `test_windows.py`: 43 checks, 43 passed. `test_invariance.py --to explorer --seed 0`: 9 SKIP;
`test_inert.py --to explorer --seed 0`: 4 SKIP (round 1: no converted stage). `plan/wip/amend-r1.bundle` deleted.

## amend-r2 (after round 2; landed packages: contract, harness, core, surfaces-base)

Branch `obj/amend-r2` from `finalized` 07fc9543; worktree checks on synthetic data seed 0 with
`TAHOEMAP_TEST_MEMORY_GB=6` (logs in the session scratchpad, not committed).

### Requests

| Request | Owner | Status | Change |
|---|---|---|---|
| `core--2` | contract | applied in amend-r2 | `tests/test_contract.py`: `check_unit_file` reads CSV / TSV by declared type (`read_text_table`) and compares dtypes by family (`text_dtype_ok`); `c_flags_in_outputs` strips ids, reads CSV flag columns as text, skips flag-role columns with `label_field` (labels, not ids) and counts unknown ids of legacy units as LEGACY; `c_identifiers_out` counts hits in legacy units as LEGACY (`_json_unit_col`, `_legacy_unit`). The two flag-column additions are deviations with the same effect, found on the fixture. |
| `core--3` | contract | applied in amend-r2 (first alternative) | `tahoemap/common.py`: new `dims_from_data(data, out=None)` (metadata of the data folder: G, N, P, DR, D and VP by (drug, dose) and (plate, dose), L = distinct line ids + 1, NP = N x L; writes nothing) and `dims_for_plan(out, data=None)` (dims_of, then dims_from_build, then dims_from_data, then REAL_DIMS); `tahoemap/cli.py` `preflight_report` passes the data folder. Deviation, same effect: L counts distinct Cell_ID_Cellosaur, not rows (one metadata row per driver mutation). |
| `core--5` | harness | applied in amend-r2 | `tests/test_harness.py` `generator_unchanged` generates its own data with `--plants none` unless `ctx.data` was made at the defaults with no plug-in (`_no_plugin_defaults`); `tests/relabel_synthetic.py` permutes the distinct token ids. |
| `core--6` | contract | applied in amend-r2 | `tests/test_contract.py` `c_preflight_peak`: the toy converted `embed` call also patches `cli.missing_inputs`; a SystemExit of the toy call is a problem of the check and a missing stamp a FAIL (addition with the same aim). |
| `core--7` | contract | applied in amend-r2 (as written) | `tahoemap/schema_parts/contract.py`: STAMP declares `info.*.*`, `info.data`, `info.n_files`, `info.n_files_expected`, `vehicle.matched.*`, `vehicle`, `inputs`; key table `atlas/effects/keys/genes.parquet` `symbol` and `ensembl_id` are `key_list=";"`, `multiset=True`. |
| `core--8` | harness | applied in amend-r2 | `tests/compare_outputs.py`: `composed_excluded` gives EXCLUDED_LABEL to a `label_field "*"` unit of an invariance variant whose maps change its entity (counted and listed in the report); multiset key lists sorted after mapping (`_sorted_multiset`); variant X: option `with_suite_lists` / "*" units are OPTION; inert modes: the `rows` unit of a file whose compared non-key columns are all flag roles is EXCLUDED_FLAG. |
| `core--9` | contract | applied in amend-r2 | `tahoemap/common.py` `dims_from_build`: dose from `dose`, else `conc`, else `conc_source` with `unit` (`_dose_key`); an empty `conc_source` counts once per plate (as effects groups it). |
| `surfaces-base--2` | contract | applied in amend-r2 | `tests/test_contract.py` `c_imports_resolve`: an import of a deleted module inside a function body of a legacy tahoemap module is LEGACY; inside a legacy test block with a retire entry in force it is RETIRED (run_tests' own retire rule, block ranges of the current file: deviation, same effect); module level and integration mode stay FAIL. |
| `surfaces-base--3` | harness | applied in amend-r2 | `tests/test_invariance.py`: a gene is named by its token id in the folder (`str(pl.token(ident))`) for dossier / similar commands and by its symbol in the folder's key table for look-ups, pair and signature (`_gene_symbol`). `tests/test_inert.py`: `--dossier` and `--lookups` with `surface_compare_inert` (mode "inert", the base texts cached), blocks `test_inert::dossier:<mode>` / `lookups:<mode>` (SKIP without a flag unit). Found by its TEST, in `tests/compare_outputs.py`: `numbers_equal` raised OverflowError on the digits of a hex digest read as e-notation (now compared as text); in inert mode a `Flags:` paragraph present on one side only shifted every later line (new `_drop_cut_lines`: the lines a cut empties are dropped, blank-line runs collapsed). |
| `amend-r2--1` (new) | surfaces-base | applied in amend-r2 (second alternative) | Filed by this step and applied in it (owner landed). `test_surfaces_rules::line_lists` raised KeyError n_lines_expressing on core's converted outputs; it now reads the column through the dossier's own rule (the e1e107c counts where `_genes` holds it, else the note "n_lines_expressing: not in this output"). The first alternative (join the legacy `genes.csv` count in `surfaces._genes`) was made and withdrawn: that count is derived from the flag masks `line_cpm_lt_frac_median_line \| line_no_reads`, so `test_inert --dossier --modes random:1` found 649 of 706 dossiers differ (gene table n_lines_expressing). `tahoemap/surfaces.py` is unchanged. |
| `amend-r2--2` (new) | surfaces-base | open | Filed by this step: under variant R the line dossier's `cellosaurus_id` column and `Cellosaurus:` link line come from a name rule on the label (`CELLOSAURUS_RE`); 18 line dossiers differ in `test_invariance --dossier` (block dossier:R). The owner chooses between marking the text as cross-reference (contract 5.6.4) and printing the id as a mapped label. Left for the owner (a design choice of the surface). |
| `contract--final`, `harness--final`, `core--final`, `surfaces-base--final` | their packages | open (deferred) | Standing final requests (contract 8.3: STATUS open until round 9). Not applied, not rejected. |
| `core--4` | explorer-data | open (owner not landed) | Not in this step. Its effect on the checks: the explorer stage (the last) stops on undocumented columns, so every full fixture pipeline exits 1 at explorer (FAILs listed below). |
| `core--10` | docs | open (owner not landed) | Not in this step. |

No request was rejected.

### Checks (worktree, after the changes)

Landed packages whose files changed: contract (`tahoemap/common.py`, `tahoemap/cli.py`,
`tahoemap/schema_parts/contract.py`, `tests/test_contract.py`), harness (`tests/compare_outputs.py`,
`tests/test_harness.py`, `tests/relabel_synthetic.py`, `tests/test_invariance.py`, `tests/test_inert.py`),
surfaces-base (`tests/test_surfaces_rules.py`). Core's files did not change.

| Command | Result |
|---|---|
| `python3 tests/test_contract.py --static` | 29 checks: PASS 17, FAIL 1, LEGACY 11. FAIL `deprecated_unused` (10 uses in cli / surfaces of names core deprecated: EFFECTS_VERSION, cmd_effects, build, build_local, FILE_PLATES, fetch_metadata; the same 10 on `finalized` before this step; the standing finals). `imports_resolve` LEGACY 1 (tahoemap/review/tools.py:701), RETIRED 1 (tests/test_windows.py:495, block test_windows::signals); before surfaces-base--2: FAIL 2. `preflight_peak` PASS. `line_length` and `no_model_names` LEGACY only (legacy files of packages not landed). |
| `python3 tests/run_tests.py --seed 0` | 124 PASS, 6 FAIL, 262 SKIP, 0 WARN, 15 LEGACY, 2 RETIRED, 0 RETIRED_PENDING (core's land, same core--4 cause: 76 PASS, 6 FAIL, 256 SKIP). The pipeline now passes its preflight (core--3) and stops at explorer (core--4). FAILs: `run_tests::pipeline`, `test_export::explorer_command_line`, `test_contract::schema_complete` (leftover `explorer.tmp/`), `test_contract::lists_off_on` (no explorer stamp): core--4; `test_contract::deprecated_unused`: deferred finals; `test_surfaces_rules::line_lists` (KeyError n_lines_expressing): fixed by amend-r2--1 (below). `test_harness` all PASS (`generator_unchanged`, `relabel_maps`, `compare_memory`: seed-0 OUT ok). |
| `python3 tests/run_tests.py --seed 0 --reuse --only "test_surfaces_rules::*"` (with the withdrawn first alternative of amend-r2--1) | 15 PASS, 1 SKIP (comparisons, round 5), 0 FAIL; the final rule is checked in the land run below |
| stand-in copy (measurement only, not committed: explorer's undocumented-column stop switched off as core--4 asks), `run_tests.py --seed 0` | 322 PASS, 2 FAIL (`deprecated_unused`; `line_lists` before amend-r2--1), 34 SKIP, 1 WARN (`checks::(c)`), 17 LEGACY, 11 RETIRED, 15 RETIRED_PENDING; `test_core_rules` 56 PASS |
| `python3 tests/test_invariance.py --to tensor --seed 0` | 9 of 9 PASS; DIFF 0, NOT_COMPARED 0, MISSING 0, EXTRA 0 in every variant. R, N, K: SAME 597, EXCLUDED_LABEL 4; P: SAME 599, EXCLUDED_LABEL 2; D: SAME 593, OPTION 8; S: SAME 601; X: SAME 600, OPTION 1; chunks:min, chunks:7: SAME 601 |
| `python3 tests/test_inert.py --to tensor --seed 0` | 4 of 4 PASS, DIFF 0: blank changed 55, random:1 90, extreme 52, min_cells 9 (flag units) |
| `python3 tests/test_invariance.py --to tensor --dossier --variants R --force-run` (surfaces-base--3 TEST) | variant R PASS; block `dossier:R`: 706 planted dossier commands ran (649 of them genes), no TypeError; FAIL: 18 differ, all line dossiers, only the Cellosaurus link line and `cellosaurus_id` (request amend-r2--2) |
| `python3 tests/test_inert.py --to tensor --dossier --modes random:1 --force-run` (surfaces-base--3 TEST) | mode random:1 PASS (flag units changed 90); block `dossier:random:1` PASS: 706 commands, 0 differ. Before the two compare fixes of surfaces-base--3: OverflowError, then 705 of 706 differ (placeholder lines of cut `Flags:` lines); with the withdrawn first alternative of amend-r2--1: 649 differ (flag-derived n_lines_expressing) |
| `compare_outputs.py OUT OUT --mode same` (seed-0 fixture OUT) | SAME 601, EXTRA 0, ok (before core--7: EXTRA 30) |
| core--9: `dims_from_build(OUT)` against `dims_of(OUT)` (seed 0) | equal in every field (D 283, VP 20; old code D 95, VP 7) |
| core--3: `dims_from_data(<seed-0 data>)` | G 1205, N 672, L 19, D 283, DR 95, P 7, NP 12768, VP 20 in 0.03 s; negative control (metadata-only folder at real size: 62,713 tokens, 1,344 samples, 14 plates, 380 drugs, 50 lines): `run` refuses, "133.26 GB ... 14.08 GB are free" |
| core--2: `schema_complete` on the seed-0 fixture OUT | 0 problems outside `explorer.tmp/` (old check: 41: 34 int widths, 4 NaN floats, 3 numeric texts) |
| line length and model names | `line_length`, `no_model_names` LEGACY only (unchanged legacy files); the added lines: 0 lines over 120 characters, 0 model-name hits |
| docs regeneration (8.5 step 5) | not run: docs has not landed |

### Land (from the main checkout)

`finalized` c9de183d + `git merge --squash obj/amend-r2`; after the inert dossier finding the staged files were
updated from `obj/amend-r2` (5fa9010f, b2bb01b0) and every check below was run again on that state.
`py_compile` of the 68 tracked Python files outside `plan/`: OK. `test_contract.py --static`: 29 checks, PASS 17,
FAIL 1 (`deprecated_unused`, the same 10 uses as on `finalized`), LEGACY 11. `run_tests.py --seed 0` (fresh workdir,
8 min): 125 PASS, 5 FAIL, 262 SKIP, 0 WARN, 15 LEGACY, 2 RETIRED, 0 RETIRED_PENDING. FAILs: `run_tests::pipeline`
(exit 1 at explorer), `test_export::explorer_command_line`, `test_contract::schema_complete` (leftover `explorer.tmp/`
only), `test_contract::lists_off_on` (no explorer stamp): all request core--4 (explorer-data, not landed); and
`test_contract::deprecated_unused` (the standing final requests). `test_surfaces_rules` 15 PASS, 1 SKIP (`line_lists`
PASS); `test_harness` 19 PASS, 2 SKIP; `test_contract` 21 PASS, 15 LEGACY, 4 SKIP, 3 FAIL (above); `test_core_rules`
56 SKIP (the fixture pipeline failed: core--4). `test_invariance.py --to tensor --seed 0`: 9 of 9 PASS with the
worktree's numbers (R, N, K: SAME 597, EXCLUDED_LABEL 4; P: 599 / 2; D: 593, OPTION 8; S: 601; X: 600, OPTION 1;
chunks:min, chunks:7: 601; DIFF 0 everywhere); a first try reported 9 SKIP for disk (2.5 GB free, 5.4 GB needed) until
this step's scratch runs were deleted. `test_inert.py --to tensor --seed 0`: 4 of 4 PASS (changed 55, 90, 52, 9;
DIFF 0). `plan/wip/amend-r2.bundle` deleted.

## amend-r3 (after round 3; landed packages: contract, harness, core, surfaces-base, tables, reference)

Branch `obj/amend-r3` from `finalized` bc0b8414; worktree checks on synthetic data seed 0 with
`TAHOEMAP_TEST_MEMORY_GB=6` (logs in the session scratchpad, not committed).

### Requests

| Request | Owner | Status | Change |
|---|---|---|---|
| `reference--4` | contract | applied in amend-r3 | `tahoemap/schema.py`: `dtype_of_series` gives "empty" for an object column with no non-null value; `_dtype_ok(want, "empty")` true for a declared string, json or list<...>. `tahoemap/reference.py` `_write` (deviation, same effect): the work-around stays in a shorter form, because pandas writes an empty object column as Arrow null; an empty table with a declared list column is checked by `validate_frame` as it is and written with the declared Arrow types. |
| `reference--5` | harness | applied in amend-r3 | `tests/compare_outputs.py`: `Ctx.flag_sources` (the registry's source and part per flag id; `compare(flag_sources=)` for toy outputs), `_xref_flag_scope` per file: in R and X every unit of a flag file whose source starts with "xref:" (mask, record columns, rows) and the flag-role columns of its part's files give XREF_LABEL on difference. `tests/test_harness.py` control 29 (10 cases, negative controls: source numeric, variant N, a value column). |
| `reference--6`, `tables--3` | surfaces-base | applied in amend-r3 | `tests/test_surfaces_rules.py` `legacy_and_converted`: each fixture section from the part of its package exactly when `source()` gives "converted" and `surface_parts.section` returns a reader, else legacy; case (a) and its reference sections with a forced e1e107c tables stamp; the real tables part module put back after the toy part. |
| `reference--7`, `tables--7` | harness | applied in amend-r3 | New `tests/_helpers.py` `status_pair`: test_contract's (status, detail) pair as it is, LEGACY a FAIL in integration mode; used by `tests/test_scale.py` `d5_block` and `tests/test_invariance.py` `schema_complete_after` (both take the integration flag). |
| `tables--2` | harness | applied in amend-r3 | `tests/compare_outputs.py` `Ctx.norm_runs`: maximal runs `L1;L2[;...]` of base gene symbols / Ensembl ids in labels_mapped texts sorted on both sides (invariance); `_trie_body` / `_label_runs_regex`. Control 30. |
| `tables--4` | harness | applied in amend-r3 | `tests/compare_outputs.py` `_tie_label_map`, `map_tie_labels` (key_list label units of the gene entity), `_tie_text` (labels_mapped texts): a label that belongs only to tokens of one key tie group of two or more tokens is replaced by `<tie g>` (g = tie_rep) on both sides, each run through its own key table (and tables/genes.parquet labels); `compare(gene_labels=)` for toy outputs. Control 31 (negative control: two untied tokens swapped stay DIFF). |
| `tables--5` | harness | applied in amend-r3 | `tests/compare_outputs.py` `compare_table`: the rows of one id are paired by the compared columns without the units excluded by role (`_excluded_by_role`: run_fact; flag roles in inert mode). Control 32. |
| `tables--6` | core | applied in amend-r3 (as written) | `tahoemap/atlas_core.py` `write_flag_units`: the legacy `atlas/effects/genes.csv` `symbol` and `label` (and the ensembl_id of its "symbol (ensembl_id)" form) from the key table's whole ';'-joined values, as tables' label; `_first` deleted. `tahoemap/schema_parts/core.py`: the two definitions. |
| `reference--1` | tables | applied in amend-r3 (no file change) | `tests/retire/tables.txt` already holds the entries `checks::(l)`, `checks::(n)` and `test_fix_back::f2` as written (the tables package added them with this request named); `test_fix_back::per_line_rise` gets none, as the request says, because it passes (a unit block on `tables.flag_strings`). |
| `amend-r2--2` | surfaces-base | applied in amend-r3 (second alternative) | The L1 section of a converted tables output comes from the tables part, which prints tables/lines.parquet `cellosaurus_id` (metadata Cell_ID_Cellosaur, no pattern rule). The legacy frame (`tahoemap/surfaces.py` `_lines`) takes `cellosaurus_id` as the line's `cell_line_id` as given instead of keeping it only when it matches `CELLOSAURUS_RE`; the pattern stays for the test's choice of lines. |
| `amend-r3--1` (new) | harness | applied in amend-r3 | Filed by this step and applied in it (owner landed): `tests/test_invariance.py` `surface_compare` names the variant's planted entities through its relabel_map.json whatever its truth's `labels_of` (`pv.mapping = pv.relabel is not None`). Found by the TEST of amend-r2--2: block dossier:N had 56 of 706 commands asking the variant for base drug, drug-dose and line names ("no drug matches"). |
| `contract--final`, `harness--final`, `core--final`, `surfaces-base--final`, `tables--final`, `reference--final` | their packages | open (deferred) | Standing final requests (contract 8.3: STATUS open until round 9; each names the round-9 amendment step and readers that have not landed). Not applied, not rejected. |
| `core--4`, `tables--1` | explorer-data | open (owner not landed) | Not in this step. core--4 still stops the explorer stage (the last), so every full fixture pipeline exits 1 there. |
| `core--10` | docs | open (owner not landed) | Not in this step. |

No request was rejected. Requests filed by this step: `amend-r3--1` (applied in it).

### Checks (worktree, after the changes; HEAD 6a0c0255, the dossier rows on 6b8b9647 with amend-r3--1)

Landed packages whose files changed: contract (`tahoemap/schema.py`), harness (`tests/_helpers.py`,
`tests/compare_outputs.py`, `tests/test_harness.py`, `tests/test_invariance.py`, `tests/test_scale.py`), core
(`tahoemap/atlas_core.py`, `tahoemap/schema_parts/core.py`), surfaces-base (`tahoemap/surfaces.py`,
`tests/test_surfaces_rules.py`), reference (`tahoemap/reference.py`). Tables' files did not change.

| Command | Result |
|---|---|
| `python3 tests/test_contract.py --static` | 29 checks: PASS 17, FAIL 1, LEGACY 11. FAIL `deprecated_unused`: the same 10 uses in cli of names core deprecated as at the reference land (the standing finals). `line_length` and `no_model_names` LEGACY only (legacy files of packages not landed). |
| `python3 tests/run_tests.py --seed 0` | 166 PASS, 5 FAIL, 261 SKIP, 0 WARN, 16 LEGACY, 2 RETIRED, 0 RETIRED_PENDING (reference land: 164 PASS, 7 FAIL). FAILs: `run_tests::pipeline`, `test_export::explorer_command_line`, `test_contract::schema_complete` (only the leftover `explorer.tmp/`: 0 problems elsewhere; before reference--4 also the 6 empty list<int32> columns), `test_contract::lists_off_on` (no explorer stamp): request core--4; `test_contract::deprecated_unused`: the standing finals. Gone: `test_reference::output_fixture` (reference--4) and `test_surfaces_rules::legacy_and_converted` (reference--6, tables--3). Per file: test_reference 26 PASS; test_harness 19 PASS, 2 SKIP (`compare_controls`: 83 controls, numbers 0-32, 0 wrong); test_tables_rules 29 PASS (`label_rule`: col 182 core label 'SYNTH0955;SYNTH0955B' = tables label, tables--6); test_surfaces_rules 15 PASS, 1 SKIP (comparisons, round 5; `cellosaurus_link` PASS); test_contract 21 PASS, 16 LEGACY, 3 SKIP, 3 FAIL (above); test_core_rules 56 SKIP (fixture pipeline failed: core--4). |
| `python3 tests/test_invariance.py --to reference --seed 0` | 9 of 9 PASS, DIFF 0 in every variant (reference land: R FAIL DIFF 1, X FAIL). R: SAME 912, XREF_LABEL 48, EXCLUDED_LABEL 4; N: SAME 943, RULE 14, EXCLUDED_LABEL 4; K: SAME 942, RULE 15, EXCLUDED_LABEL 4; P: SAME 959, EXCLUDED_LABEL 2; D: SAME 951, OPTION 10; S: SAME 961; X: SAME 600, OPTION 1, "schema_complete: PASS 0 problems; 254 files, 254 checked against FileSpecs"; chunks:min, chunks:7: SAME 961 (CERTIFIED 28 everywhere) |
| `python3 tests/test_inert.py --to reference --seed 0` | 4 of 4 PASS, DIFF 0: blank changed 63, random:1 114, extreme 75, min_cells 9 (tables' land: random:1 FAIL, tables--5) |
| `python3 tests/test_invariance.py --to tensor --dossier --variants R,N,K --force-run` (amend-r2--2 TEST) | 6 of 6 PASS (with amend-r3--1): R, N, K SAME 597, EXCLUDED_LABEL 4, DIFF 0; dossier:R, dossier:N, dossier:K 706 commands each (649 genes, 36 drugs, 3 drug-doses, 18 lines), 0 differ. amend-r2: dossier:R 18 line dossiers differ. Before amend-r3--1: dossier:N 56 of 706 differ, exit 0 / 1 (base names asked of the variant) |
| `python3 tests/test_invariance.py --to reference --dossier --variants R` (the L1 section through the tables part) | 2 of 2 PASS: R SAME 912, XREF_LABEL 48, DIFF 0; dossier:R 706 commands, 0 differ |
| stand-in probes (measurement only, not committed: explorer's undocumented-column stop switched off as core--4 asks; `finalized` and `obj/amend-r3`), `run_tests.py --seed 0` | finalized: 308 PASS, 21 FAIL, 32 SKIP, 1 WARN, 16 LEGACY, 28 RETIRED, 18 RETIRED_PENDING; obj/amend-r3: 310 PASS, 19 FAIL, the rest equal. The only status changes: `test_reference::output_fixture` and `test_surfaces_rules::legacy_and_converted` FAIL -> PASS; `test_tables_rules::label_rule` col 182 core label 'SYNTH0955' -> 'SYNTH0955;SYNTH0955B'. The 19 FAILs are the same in both (legacy direction and map blocks, the explorer blocks of core--4, `deprecated_unused`). The pipeline itself also stops at explorer step D (request `tables--1`), so the stand-in had every block run on the output through map. |
| stubs of `test_contract.schema_complete` (reference--7, tables--7) | ("PASS", "0 problems"): `schema_complete_after` "PASS 0 problems", `d5_block` PASS; ("FAIL", "1 problem(s): x"): FAIL in both; ("LEGACY", ...): LEGACY, FAIL in integration mode. `test_scale` itself not run (it asks 35 GB free at real width). |
| controls 29-32 without the changes (vacuity check) | the 6 required SAME / XREF_LABEL cases become DIFF; the negative controls stay DIFF |
| line length and model names | `line_length`, `no_model_names` LEGACY only (unchanged legacy files); the 399 added lines: 0 over 120 characters, 0 model-name hits |
| docs regeneration (8.5 step 5) | not run: docs has not landed |

### Land (from the main checkout)

`finalized` eb0aaa5c + `git merge --squash obj/amend-r3`; `plan/wip/amend-r3.bundle` deleted. `py_compile` of the
75 tracked Python files outside `plan/`: OK. Staged diff: 574 added lines, 0 Python lines over 120 characters, 0
model-name hits. `test_contract.py --static`: 29 checks, PASS 17, FAIL 1 (`deprecated_unused`, the same 10 uses as on
`finalized`), LEGACY 11. `run_tests.py --seed 0` (fresh workdir): 166 PASS, 5 FAIL, 261 SKIP, 0 WARN, 16 LEGACY,
2 RETIRED, 0 RETIRED_PENDING; the FAILs are those of the worktree run (`run_tests::pipeline`,
`test_export::explorer_command_line`, `test_contract::schema_complete` with 1506 problems all under the leftover
`explorer.tmp/` and 0 elsewhere, `test_contract::lists_off_on`: request core--4; `test_contract::deprecated_unused`:
the standing finals); test_reference 26 PASS, test_harness 19 PASS 2 SKIP (83 controls, 0 wrong), test_tables_rules
29 PASS, test_surfaces_rules 15 PASS 1 SKIP. `test_invariance.py --to reference --seed 0`: 9 of 9 PASS with the
worktree's numbers (R: SAME 912, XREF_LABEL 48, EXCLUDED_LABEL 4; N: 943, RULE 14; K: 942, RULE 15; P: 959,
EXCLUDED_LABEL 2; D: 951, OPTION 10; S: 961; X: 600, OPTION 1, schema_complete PASS 0 problems, 254 files;
chunks:min, chunks:7: 961; DIFF 0 everywhere). `test_inert.py --to reference --seed 0`: 4 of 4 PASS (changed 63,
114, 75, 9; DIFF 0). Docs regeneration not run (docs has not landed).
