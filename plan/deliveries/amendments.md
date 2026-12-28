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

## amend-r4 (after round 4; landed packages: contract, harness, core, surfaces-base, tables, reference, space, docs)

Branch `obj/amend-r4` from `finalized` 036940f7; worktree checks on synthetic data seed 0 with
`TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6` (logs and scratch tools in the session scratchpad, not committed).

### Requests

| Request | Owner | Status | Change |
|---|---|---|---|
| `docs--3` | contract | applied in amend-r4 | `tahoemap/cli.py`: the `--stream` help says "no ~340 GB download", the launcher's figure (`tahoe`: "the download needs ~340 GB"); `docs/quick-start.md` gen:options regenerated. `test_docs --only download_sources,generated_current`: 2 PASS, "launcher 340 GB" with no docs--3 note. |
| `space--1` | core | applied in amend-r4 (second alternative) | Core keeps the computed z of zero-read tokens by design: 10-core CORE-63 ("values computed by the same formulas", flagged `no_reads_in_source` / `line_no_reads`) and the user's D5 (every token in every layer, zero-read tokens flagged) and A3/A4 (a flag changes no value). `tahoemap/atlas_core.py` and `tahoemap/tensor.py` unchanged. With this answer the zero-vector clause of `test_relations_rules::every_token` is dropped (the fit clause stays; the zero-vector count is reported) and the sentence of `plan/spec/30-space.md` 8.1 (and `plan/spec/read/space.md`) amended. Fixture: every_token PASS (zero-read tokens 7, in the fit set 0); before FAIL. |
| `space--2` | harness | applied in amend-r4 | `tests/compare_outputs.py`: `_compound` (a label unit of the gene symbol whose `key_list` is not ';'), `_map_part` (a ';'-joined label the inverse map does not hold whole is split at ';', each part mapped, the parts sorted and joined with ';'), `_norm_compound` (the parts sorted); used by `map_labels` (every element path), `_sorted_multiset` (both sides, multiset or not) and `_tie_label_map` / `map_tie_labels`. `tests/test_harness.py` control 33 (3 cases). |
| `space--3` | harness | applied in amend-r4 | `tests/compare_outputs.py` `map_labels`: the variant side of a '*' label unit returns `_sorted_multiset(col, a)` like the base side (relabel variants still give EXCLUDED_LABEL through decide()). Control 34 (2 cases). |
| `space--5` | contract | applied in amend-r4 | `tests/test_contract.py` `c_twins` / `_twin_due`: an absent twin file beside a present corrected unit is no problem when its FileSpec's `when` is not met by the run's options (`cli._when_met`, as schema_complete) or it has no `when` and required False; counted in the detail. A twin whose `when` is met stays required; the shape comparison is unchanged. |
| `space--6` | surfaces-base | applied in amend-r4 | `tests/test_surfaces_rules.py` `line_lists`: for an embed that `surfaces.source` gives as converted, every token (N = G), path `embed/component_gene_rank.npy`, the descending order of component_gene_rank and its column shown as stored; else the legacy expectation. `notes`: the smallest module size under ('min_module_size', 'MIN_MODULE', 'min_module') as `surfaces._min_module`. |
| `space--8` | contract | applied in amend-r4 (deviation with the same effect: a contract-owned helper added) | `tests/test_contract.py`: `check_unit_file` reads parquet by record batch (`parquet_problems`: dtypes per batch combined by `combine_dtypes` into the name `schema.dtype_of_series` gives the whole column, nulls and the declared order per batch with the last row of the batch before, rows from the metadata; batches of `PARQUET_BATCH_ROWS` 65,536); CSV / TSV whole as before. `tahoemap/schema.py`: `validate_columns` (validate_frame's messages from column names, dtypes and nulls; `validate_frame` calls it, unchanged behaviour). New static check `parquet_batches` (11 toy files, batches of 1, 2, 3, 5 and the default against the whole-frame rule). |
| `space--9` | space | applied in amend-r4 (SVD_ITER 24) | Decided: `tahoemap/embed.py` `SVD_ITER = 24` and `VERSION = 7` (a method change: embed and the stages after it are redone). Spec 30-space (and read/space.md) 0.2, 2.1, 2.6, 2.4.5 and item 15; `docs/vector-space-and-nodal-map.md` sections 5 and 15; `tests/test_relations_rules.py` graph_tables version check (embed 7); docs/method.md and docs/files.md regenerated. Reason and measurements: below. |
| `space--final` | space | open (deferred), NOTE added | Standing final request; NOTE: embed VERSION is 7 since space--9, so the final bump of embed is to 8. |
| `contract--final`, `core--final`, `harness--final`, `reference--final`, `surfaces-base--final`, `tables--final` | their packages | open (deferred) | Standing final requests (contract 8.3: STATUS open until round 9; their readers have not landed). Not applied, not rejected. |
| `core--4`, `tables--1` | explorer-data | open (owner not landed) | Not in this step. |
| `docs--1` | map | open (owner not landed) | Not in this step. |
| `docs--2` | vault | open (owner not landed) | Not in this step. |

No request was rejected. No request was filed by this step.

space--9, the decision: the gene vectors are defined as the principal coordinates of the SVD of the standardised fit
matrix (doc section 5), and the user's rules ask for numbers that follow their mathematical definition. Measured with
the stage's own `BlockOperator` and `krylov_svd` against `numpy.linalg.svd` of the same matrix (run_tests fixture seed
0, fit 955 x 1,944, k 32, no broad component removed), per iteration count: largest relative singular-value error;
residual |X v_j - s_j u_j| / s_j of components 1-10 / 11-22 / 23-32; unit-vector cosines of every pair of fit tokens
against the exact ones (median / 99th percentile / largest); squared-norm relation of `output_relations`:

| SVD_ITER | singular values | residuals | cosines | norms | passes per step |
|---|---|---|---|---|---|
| 6 | 8.5e-3 | 1.5e-3 / 3.1e-2 / 6.5e-2 | 0.011 / 0.080 / 0.21 | 4.2e-4 (FAIL at 1e-4) | 14 |
| 12 | 8.9e-4 | 5.7e-6 / 3.0e-3 / 1.7e-2 | 0.0023 / 0.018 / 0.066 | 1.6e-5 | 26 |
| 24 | 1.1e-5 | 8.3e-11 / 3.1e-5 / 2.0e-3 | 0.00016 / 0.0013 / 0.0036 | 1.0e-7 | 50 |
| 36 | 6.1e-8 | 4.9e-15 / 2.6e-7 / 1.6e-4 | 0.000011 / 0.000087 / 0.00028 | 5.8e-10 | 74 |

At 12 the cosines that relations ranks still differ by up to 0.066; at 24 by at most 0.0036. Memory does not change;
the cost is time: 36 more passes of the main step than at 6 (4.5 min per lockstep pass at the real size in the
request's benchmark: about +2.7 h) and of the broad step. The per-component residuals stay written in
`embed/components.parquet` and `embed/info.json`, so the accuracy of every run is stated.

### Checks (worktree, after the changes; code at 20fe8125, answers after it)

Landed packages whose files changed: contract (`tahoemap/cli.py`, `tahoemap/schema.py`, `tests/test_contract.py`),
harness (`tests/compare_outputs.py`, `tests/test_harness.py`), space (`tahoemap/embed.py`,
`tests/test_relations_rules.py`, `docs/vector-space-and-nodal-map.md`), surfaces-base (`tests/test_surfaces_rules.py`),
docs (`docs/quick-start.md`, `docs/method.md`, `docs/files.md`: generated blocks only). Core's files did not change
(space--1 answered by its owner with no change).

| Command | Result |
|---|---|
| `python3 tests/test_contract.py --static` | 30 checks: PASS 18, FAIL 1, LEGACY 11 (docs land: 29 checks, PASS 17, FAIL 1, LEGACY 11). New `parquet_batches` PASS (11 toy files, 9 with planted problems, 55 batched reads equal to the whole-frame rule; with `combine_dtypes` reduced to "first batch with a value" or without the carried last row: FAIL 4 each). FAIL `deprecated_unused`: the same 10 uses in cli as on `finalized` (the standing finals). `line_length`, `no_model_names` LEGACY only (legacy files of packages not landed). |
| `python3 tests/run_tests.py --seed 0` | 218 PASS, 5 FAIL, 261 SKIP, 0 WARN, 16 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (docs land: 212 PASS, 10 FAIL). Gone: `test_contract::twins` (space--5), `test_surfaces_rules::line_lists` and `::notes` (space--6), `test_relations_rules::every_token` (space--1) and `::output_relations` 'norms' (space--9, rel err 6.8e-08). Left: `run_tests::pipeline` (the explorer stage stops: core--4, tables--1), `test_export::explorer_command_line`, `test_contract::schema_complete` (1520 problems, all under the leftover `explorer.tmp/`; 0 elsewhere), `test_contract::lists_off_on` (no explorer stamp), `test_contract::deprecated_unused` (the standing finals). Per file: test_contract 22 PASS, 3 FAIL, 3 SKIP, 16 LEGACY; test_harness 19 PASS, 2 SKIP (`compare_controls` 88 controls, numbers 0-34, 0 wrong); test_surfaces_rules 15 PASS, 1 SKIP; test_relations_rules 92 PASS (toy and fixture parts); test_docs 18 PASS; test_reference 26 PASS; test_tables_rules 58 PASS; test_core_rules 56 SKIP (the fixture pipeline exits 1 at explorer, as at every land since core). |
| `python3 tests/test_invariance.py --to graph --seed 0` | 9 of 9 PASS, DIFF 0 in every variant (space land: R FAIL DIFF 1, `top_plus`). R: SAME 1987, XREF_LABEL 48, EXCLUDED_LABEL 12; N: SAME 2017, RULE 15, EXCLUDED_LABEL 12; K: SAME 2017, RULE 15, EXCLUDED_LABEL 12; P: SAME 2040, EXCLUDED_LABEL 4; D: SAME 2020, OPTION 18, EXCLUDED_LABEL 6; S: SAME 2044; X: SAME 1683, OPTION 1, schema_complete (batched) PASS 0 problems, 372 files; chunks:min, chunks:7: SAME 2044 (CERTIFIED 28, EXCLUDED_RUN_FACT 109 or 94 everywhere). `graph/modules.parquet` `top_plus` / `top_minus` SAME in R, N, K (the base holds 'SYNTH0955;SYNTH0955B' in module 7); the six '*' units SAME in P. |
| `python3 tests/test_inert.py --to graph --seed 0` | 4 of 4 PASS, DIFF 0: blank changed 173 (SAME 1722, EXCLUDED_FLAG 350), random:1 changed 240 (SAME 1704, EXCLUDED_FLAG 368), extreme changed 189 (SAME 1715, EXCLUDED_FLAG 355), min_cells changed 11 (SAME 1720, OPTION 2, EXCLUDED_FLAG 323); CERTIFIED 28, EXCLUDED_RUN_FACT 109 each (space land: random:1 changed 240, SAME 1704). |
| `python3 tests/test_docs.py --regenerate` and `generated_current` | 8.5 step 5, first time (docs landed in round 4): the step's own regenerations changed docs/quick-start.md (docs--3) and docs/method.md, docs/files.md (space--9); afterwards 0 files changed; `generated_current` PASS (70 generated blocks); `download_sources` PASS (launcher 340 GB). |
| space--5 TEST | run_tests fixture (no --space-uncorrected): twins PASS, 0 problems, 5 optional twin files not written (finalized: FAIL, 5 problems). A copy of that OUT with embed rerun with --space-uncorrected: PASS, the 5 refit twins compared by shape; one refit file removed: FAIL, 1 problem. |
| space--6 TEST | `test_surfaces_rules --only line_lists,notes` on the fixture: both PASS, 0 problems (the finalized file on the same OUT: 120 and 1 problems). A copy of the OUT with a legacy embed stamp (version 5) and no component_gene_rank.npy: line_lists PASS with the legacy expectation (N 955 included tokens). |
| space--8, fixture | scratchpad tool eq_parquet.py: the 112 parquet files of the fixture OUT that a FileSpec declares, checked whole (the finalized rule) and by batch (65,536, 1,000 and 7 rows; 1 row for files under 200 kB): 0 problems either way, 0 differences. `schema_complete` on the fixture: 0 problems outside the leftover `explorer.tmp/`, as before. |
| line length and model names | `line_length`, `no_model_names` LEGACY only (unchanged legacy files); the added lines (421): 0 Python lines over 120 characters, 0 model-name hits. |
| `ulimit -v 8000000; test_scale --stages embed,relations,graph --genes 62713 --memory-gb 6` (space--8 TEST; G 62,719, D 283, L 18, k 32) | 5 PASS, 0 FAIL in 155.7 min (input stages 56.3 min, under a load of 8-11 from the other builder). generator PASS; embed PASS: peak 0.505 GB, need 0.505 GB, disk 0.077 against 0.080 GB, 57.8 min (space land, SVD_ITER 6: 4.0 min; 50 instead of 14 reads of the matrix, and the machine shared), SVD residual largest 1.4e-2; relations PASS: peak 1.597 GB, need 1.711 GB, disk 0.494 against 0.473 GB, 12.6 min; graph PASS: peak 1.579 GB, need 1.731 GB, disk 0.015 against 0.015 GB, 23.6 min; d5_tokens PASS: 61,511 added tokens, schema_complete PASS 0 problems (370 files, 370 checked), 200 zero-read tokens, 0 without no_reads_in_source; report.json written (space land: the d5_tokens block ran out of address space after graph). |

### Land

`git merge --squash obj/amend-r4` into a clean `finalized` (with `plan/wip/amend-r4.bundle` deleted); the checks ran
from `/home/user/Tahoe100-PseudoManual` on the staged tree of the branch's code (5bf291f6; after it only files under
plan/ changed, and the squash was staged again for the commit): `py_compile` of the 81 tracked Python files outside
plan/: 0 errors. `test_contract --static`: 30 checks, PASS 18, FAIL 1 (`deprecated_unused`, the standing finals),
LEGACY 11. `run_tests --seed 0`: 218 PASS, 5 FAIL, 261 SKIP, 0 WARN, 16 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (the same
5 FAILs as in the worktree). `test_invariance --to graph --seed 0`: 9 of 9 PASS, DIFF 0 (R SAME 1987, N and K SAME
2017 RULE 15, P 2040, D 2020 OPTION 18, S 2044, X 1683 OPTION 1, chunks:min and chunks:7 2044). `test_inert --to graph
--seed 0`: 4 of 4 PASS, DIFF 0 (changed 173 / 240 / 189 / 11). `test_docs --regenerate`: 0 files changed;
`generated_current` PASS. Added lines: 0 Python lines over 120 characters, 0 model-name hits.

## amend-r5 (after round 5; landed packages: contract, harness, core, surfaces-base, tables, reference, space, docs, comparisons, xref)

Branch `obj/amend-r5` from `finalized` 4d997744; worktree checks on synthetic data seed 0 with
`TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6` (logs and work folders in the session scratchpad, not committed).

### Requests

| Request | Owner | Status | Change |
|---|---|---|---|
| `comparisons--4` | harness | applied in amend-r5 | `tests/checks.py`: `direction_checks` (11 blocks) with `_table_wide`, `DNA_DAMAGE_5UM`, `NFE2L2_MIN` and its call; `nb_direction` (the direction drug-dose lists); the direction VERSION 5 block (`test_direction.v5_checks`) and `dt_classes`; `p53_counting` (validation section 10); the test_direction part of `package_checks` (16 blocks in all). `tests/test_fix_back.py`: `_toy_direction`, `baseline_absent`, `coabsent_distance`, `changed_notes`, `direction_notes` (4 blocks). `tests/retire/comparisons.txt` deleted (its 46 entries named only these blocks and the 27 rows of the deleted `tests/test_direction.py`); the entries of other owners that named only deleted blocks (their `until` comparisons has landed, so the runner ignored them) deleted with them: 7 of `tests/retire/core.txt`, 3 and their comment line of `tests/retire/reference.txt` (otherwise `test_harness::retire_entries` FAILs: 10 entries matching 0 blocks). `tests/retire/blocks.tsv` rewritten (`run_tests.py --list-blocks --write`): 223 -> 176 rows (16 checks, 4 test_fix_back, 27 test_direction rows left). `tests/make_synthetic_tahoe.py`: the `expected` texts of the 8 records of the truth's `direction` section deleted; the keys read by blocks and modules still running stay (`source`, `kind`, `sign`, genes, lines, drugs, doses, folds; legacy validate reads `expected` with the default ''). `tests/retire/README.md` no longer names test_direction.py. Consequence in the owner's own check: `tests/test_harness.py` `SPEC_CHANGED_KEYS` adds `direction` (it must equal the e1e107c section with every `expected` removed); `generator_unchanged` FAILed with 'direction' changed before. |
| `xref--4` | harness | applied in amend-r5 | `tests/compare_outputs.py`: `XREF_FLAG_SOURCES` (R, X: `xref:`; N, K: `xref:`, `suite_list:`); `_xref_flag_scope` gives the 'file' scope (a flag file of such a source) and the 'flag' scope (the flag-role columns of a file of a package with such flags) in N and K too, with `ctx.xref_flag_rule` (the flag id, or the package's flags); `decide` gives RULE with that rule in N and K (XREF_LABEL in R and X as before), record rows on one side only too. P, D, S, chunks and the inert modes unchanged. `tests/test_harness.py`: control 29's N case is a P case (DIFF); control 35 (`rule_flag_controls`, 28 cases: xref and suite_list flags RULE in N and K with the flag id as rule; numeric flags DIFF; a value column DIFF; D DIFF). Without the change 20 of the 28 cases are wrong. |
| `xref--6` | harness | applied in amend-r5 (first alternative) | `tests/compare_outputs.py` `_tied_key_rows`, `compare_table`: in invariance mode an xref-role column whose differing rows all have a mapped gene key that is (in either run) the representative of a gene tie group of more than one token is EXCLUDED_LABEL (counted, listed, not failing; the detail names the tie groups, their sizes and the request); a difference in any other row keeps DIFF; decide()'s XREF_LABEL / RULE come first. EXCLUDED_LABEL is the non-failing status the request names (contract 5.6.3 defines it for composed labels; this second use is stated in the unit's detail). Control 36 (`tied_pair_controls`, 6 cases); without the change 3 are wrong (DIFF, report not ok). |
| `xref--8` | harness | applied in amend-r5 (as written, and two comparison rules so that its TEST holds) | `tests/test_invariance.py` `variant_options(opts, relabel)` in `run_variant`: the `--exclude-plates` labels mapped through the variant's relabel map (`maps.plate.plate_label`), so the K:options variant excludes the plate the option base excludes; the option base and variants without a plate map unchanged. Measured with that alone: no DIFF in `atlas/effects/`, DIFF 4 left (the plate label itself, 'plate1' vs 'plate4', in `run_options.json`, `stages/effects.json` options and info; `stages/xref.json` info.rows.crossref/drug_target_members 272 vs 325, a count of rows that are RULE). Added in `tests/compare_outputs.py`: `_plate_option_value` (with a plate map, the plate labels of `--exclude-plates` and its legacy alias in option and stage records compared mapped variant -> base) and `_rows_follow` (a stamp's differing `info.rows.<file>` counts take the status of that file's rows unit when it is RULE or XREF_LABEL; stamps compared after the stage's files); control 37 (15 cases; without the plate mapping 3 wrong, without the row rule 2 wrong). `docs/testing.md` (harness) states the three amend-r5 comparison rules (xref--4, xref--6, xref--8). |
| `xref--10` | comparisons | applied in amend-r5 | `tests/fixtures/comparisons_seed0.tsv` rewritten by `test_comparisons.py --write-fixture` on the seed-0 run (every plug-in): equal line for line to the request's expected table; 60 of 69 rows changed (9 set_tests_response, 40 level_pairs, 11 family); diff reviewed in `plan/deliveries/comparisons.md` section 14. |
| `xref--5` | reference | applied in amend-r5 | `tahoemap/schema_parts/reference.py`: helper `_rec` (an xref Col with `label_rule=_DRUG_NAME_RULES`) for the 13 record-content columns of `TARGETS` (mec_id, moa_text, action_type, target_chembl_id, target_pref_name, target_type, target_organism, human, accessions, direct_interaction, binding_site, refs, n_refs). |
| `xref--9` | reference | applied in amend-r5 (same effect, one definition) | `tahoemap/reference.py`: `PSEUDOGENE_RULE` and `suite_rules()`: `reference/sources.json["suite_rules"]` holds `SUITE_RULES` and the record `pseudogene_name_stem` (kind regex, e1e107c_source as requested) whose value is read from `xref_parts.crossref.PSEUDOGENE_NAME_STEM` when the file is written. A copy of the tuple in reference.py failed `test_contract::one_definition` (re-declares the parameter of crossref); reference cannot import crossref at module level (crossref imports reference). Reference VERSION stays 4 (a metadata record). |
| `comparisons--2` | docs | applied in amend-r5 | The e1e107c direction text the request names was already replaced (docs package, round 4; the comparisons and xref lands regenerated the blocks: stage row, layout rows, DESIGN section 8 row through comparisons_view.py, method.md 2.8 with RESP_Z_CLIP and PAIR_ROW_GROUP_GENES, no docs/direction.md row). Done here: `test_docs.py --regenerate` after comparisons--4: README.md and docs/quick-start.md gen:test-commands without the tests/test_direction.py row (checks.py 93 -> 77 blocks, test_fix_back.py 19 -> 15). |
| `xref--3` | docs | applied in amend-r5 | README.md section 7 and docs/DESIGN.md section 7 already held the pointer paragraph (docs package); made exact: the tables `xref/crossref/drugs.parquet`, `xref/crossref/dds.parquet` ("joined after the numbers"), the flag ids pointing to docs/flags/xref.md, README's paragraph ending with docs/xref.md. The 16 class keys of drug_classes.json: 0 hits in README.md, docs/*.md, docs/flags/*.md. |
| `contract--final`, `core--final`, `harness--final`, `reference--final`, `space--final`, `surfaces-base--final`, `tables--final`, `xref--final` | their packages | open (deferred) | Standing final requests (contract 8.3: STATUS open until round 9; their readers have not landed). Not applied, not rejected. |
| `core--4`, `tables--1` | explorer-data | open (owner not landed) | Not in this step. |
| `docs--1` | map | open (owner not landed) | Not in this step. |
| `docs--2` | vault | open (owner not landed) | Not in this step. |
| `comparisons--5`, `comparisons--6` | plan (the spec owner) | open (owner not a landed package) | Not in this step. |

No request was rejected. No request was filed by this step.

### Checks (worktree, after the changes; code at 787df9b6, the xref--8 rules at 34aa4730)

Landed packages whose files changed: harness (`tests/compare_outputs.py`, `tests/test_harness.py`,
`tests/test_invariance.py`, `tests/make_synthetic_tahoe.py`, `tests/checks.py`, `tests/test_fix_back.py`,
`tests/retire/`), reference (`tahoemap/reference.py`, `tahoemap/schema_parts/reference.py`), comparisons
(`tests/fixtures/comparisons_seed0.tsv`), docs (`README.md`, `docs/DESIGN.md`, `docs/quick-start.md`), core
(`tests/retire/core.txt`: retire entries only). Their unit checks run inside `run_tests`; the latest landed stage
is xref.

| Command | Result |
|---|---|
| `python3 tests/test_contract.py --static` | 30 checks: PASS 18, FAIL 1, LEGACY 11 (xref land: the same). FAIL `deprecated_unused`: the 10 uses in cli of the standing finals, as on `finalized`. `one_definition` PASS after xref--9 was made to read crossref's parameter (a copy of the tuple in reference.py: FAIL, 're-declares the parameter of tahoemap.xref_parts.crossref'). `line_length`, `no_model_names` LEGACY only (legacy files of packages not landed). |
| `python3 tests/run_tests.py --seed 0` | 279 PASS, 8 FAIL, 211 SKIP, 0 WARN, 15 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (xref land: 277 PASS, 10 FAIL, 257 SKIP; 46 SKIP fewer: the 47 deleted legacy blocks). Gone: `test_harness::blocks_inventory` (176 rows, 176 found), `test_comparisons::fixture_rows` (69 rows equal), `test_docs::generated_current` (70 blocks). Left, known: `run_tests::pipeline`, `test_export::explorer_command_line`, `test_contract::schema_complete` (1520 problems, all under the leftover `explorer.tmp/`), `test_contract::lists_off_on` and `:with_suite_lists`, `test_comparisons::legacy_without_direction` (the explorer stage stops: tables--1, core--4), `test_contract::deprecated_unused` (the standing finals). New and fixed in this step: `test_harness::generator_unchanged` ('direction' changed, comparisons--4; this run loaded test_harness before the fix): with `SPEC_CHANGED_KEYS` `direction` PASS standalone (29 of 32 truth keys by value, 0 changed; 3 keys against their new definition, each True). Per file: test_harness 18 PASS (`compare_controls`: 125 controls, numbers 0-36, 0 wrong; `retire_entries`: tests/retire 64 entries, 0 problems), 1 FAIL (that one), 2 SKIP; test_contract 24 PASS, 4 FAIL, 1 SKIP, 15 LEGACY; test_reference 26 PASS; test_xref 37 PASS (`suite_rules_listed`: pseudogene_name_stem listed in reference/sources.json with crossref's two expressions); test_comparisons 33 PASS, 1 FAIL; test_docs 18 PASS; test_tables_rules 29 PASS; test_relations_rules 46 PASS; test_surfaces_rules 16 PASS; test_validate_rules 12 PASS; test_core_rules 56 SKIP (the fixture pipeline exits 1 at explorer, as at every land since core); checks.py 77 SKIP, test_fix_back.py 15 SKIP (legacy). |
| `python3 tests/test_harness.py --only blocks_inventory,retire_entries,compare_controls,generator_unchanged,texts_numbers_only` and mutations | blocks_inventory PASS (176 rows), retire_entries PASS (64 entries, 0 problems), compare_controls PASS (140 controls, numbers 0-37, 0 wrong; 125 before control 37), generator_unchanged PASS, texts_numbers_only PASS (24 files, 0 hits; the first wording of `_plate_option_value`'s docstring named the legacy option and hit a banned word). With `_xref_flag_scope` / `decide` as on `finalized` (xref--4 undone): 20 of the 28 cases of control 35 wrong; without the tie rule (xref--6 undone): 3 of the 6 cases of control 36 wrong; without `_plate_option_value`: 3 of the 15 cases of control 37 wrong, without `_rows_follow`: 2. |
| `python3 tests/test_invariance.py --to xref --seed 0` | 10 of 10 PASS, DIFF 0 (xref land: R, D, S, X, chunks PASS; N FAIL DIFF 16, K FAIL DIFF 20, P FAIL DIFF 8, K:options FAIL DIFF 123). R: SAME 2611, XREF_LABEL 169, EXCLUDED_LABEL 12; N: SAME 2671, RULE 106 (xref--4); K: SAME 2681, RULE 96 (xref--4, xref--5); P: SAME 2771, EXCLUDED_LABEL 12 (the 8 sided coordinate units of `xref/crossref/gene_pairs.parquet` in rows of the tie group of token 1215, xref--6, and the 4 composed-label units); D: SAME 2755, OPTION 22, EXCLUDED_LABEL 6; S: SAME 2783; X: SAME 2066, OPTION 1, schema_complete of reference and xref PASS (0 problems, 563 files); chunks:min and chunks:7: SAME 2783; K:options: with xref--8 as written FAIL, DIFF 4 (no DIFF in `atlas/effects/`; the plate label in `run_options.json` and `stages/effects.json`, the row count of drug_target_members in `stages/xref.json`), after `_plate_option_value` and `_rows_follow` PASS: SAME 2885, RULE 119 (the stamp's count: RULE 'rows of xref/crossref/drug_target_members.parquet'), EXCLUDED_LABEL 12. CERTIFIED 28 and EXCLUDED_RUN_FACT 143 (K:options 144, X 105) everywhere. Base 7.3 min, peak 1.12 GB; each variant 6-8 min. |
| `python3 tests/test_inert.py --to xref --seed 0` | 7 of 7 PASS, DIFF 0 (xref land: the same): blank changed 226 (SAME 2362, EXCLUDED_FLAG 460), random:1 changed 317 (SAME 2335), extreme changed 240 (SAME 2354), min_cells changed 11 (SAME 2360, OPTION 2), blank:options changed 246 (SAME 2557), random:1:options changed 339 (SAME 2527), extreme:options changed 248 (SAME 2549); CERTIFIED 28, EXCLUDED_RUN_FACT 143 (144 with options), DIFF 0 each. |
| `python3 tests/test_docs.py --regenerate` and `generated_current` | the regeneration changed README.md and docs/quick-start.md (gen:test-commands: no tests/test_direction.py row; checks.py 77 blocks, test_fix_back.py 15); afterwards 0 files changed; test_docs 18 PASS. |
| xref--10 TEST | `test_comparisons.py --write-fixture` on the seed-0 run: the written file equals the request's table line for line; `fixture_rows` PASS (69 rows equal to 4 significant digits). |
| line length and model names | the added lines (572 in 28 files, this section excluded): 0 Python lines over 120 characters, 0 model-name hits; `py_compile` of the 93 tracked Python files outside plan/: 0 errors. |

### Land

`git merge --squash obj/amend-r5` into a clean `finalized` (with `plan/wip/amend-r5.bundle` deleted); the checks ran
from `/home/user/Tahoe100-PseudoManual` on the staged tree of the branch's code (f2bd1515; after it only this
section changed, and the squash was staged again for the commit). A container restart stopped the first runs from
the main checkout (R, N, K, P and blank, random:1, extreme had passed); `run_tests` was run again from the start and
the other variants and modes on the same kept bases (`--reuse-base`: same data key, options, HEAD and diff).
`py_compile` of the 93 tracked Python files outside plan/: 0 errors. `test_contract --static`: 30 checks, PASS 18,
FAIL 1 (`deprecated_unused`, the standing finals), LEGACY 11. `run_tests --seed 0`: 280 PASS, 7 FAIL, 211 SKIP,
0 WARN, 15 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (51 min; the 7 known FAILs of the worktree run: `run_tests::pipeline`,
`test_export::explorer_command_line`, `test_contract::deprecated_unused`, `::schema_complete`, `::lists_off_on`,
`::lists_off_on:with_suite_lists`, `test_comparisons::legacy_without_direction`; `test_harness::generator_unchanged`
PASS, `compare_controls` 140 controls 0 wrong, `blocks_inventory` 176 rows, `fixture_rows` PASS).
`test_invariance --to xref --seed 0`: 10 of 10 PASS, DIFF 0 (R SAME 2611 XREF_LABEL 169 EXCLUDED_LABEL 12; N 2671
RULE 106; K 2681 RULE 96; P 2771 EXCLUDED_LABEL 12; D 2755 OPTION 22 EXCLUDED_LABEL 6; S 2783; X 2066 OPTION 1,
schema_complete of reference and xref PASS; chunks:min and chunks:7 2783; K:options 2885 RULE 119 EXCLUDED_LABEL 12).
`test_inert --to xref --seed 0`: 7 of 7 PASS, DIFF 0 (changed blank 226, random:1 317, extreme 240, min_cells 11,
blank:options 246, random:1:options 339, extreme:options 248). `test_docs --regenerate`: 0 files changed;
`generated_current` PASS (70 blocks). Added lines (572, this section excluded): 0 Python lines over 120 characters,
0 model-name hits.

## amend-r6 (after round 6; landed packages: contract, harness, core, surfaces-base, tables, reference, space, docs, comparisons, xref, validate-genotype, vault)

Branch `obj/amend-r6` from `finalized` 9902acf9; worktree checks on synthetic data seed 0 with
`TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6` (logs and work folders in the session scratchpad, not committed).

### Requests

| Request | Owner | Status | Change |
|---|---|---|---|
| `vault--4` | surfaces-base | applied in amend-r6 | `tests/test_surfaces_rules.py` `review_remainder_imports`: with vault landed, PASS when `tahoemap/review/` is absent (`_review_absent`: only `__pycache__` counts as absent) and `imports_resolve` lists no hit under it. PASS; with `tahoemap/review/tools.py` present FAIL; with only a `__pycache__` file PASS. |
| `vault--5` | surfaces-base | applied in amend-r6 | `tahoemap/surfaces.py` `run_id`: the plate labels of the stamp options `exclude_plates` / `unreliable_plates` replaced by `plate:<index>` of the plate key table before hashing (`_plate_keys_value`, `_label_free_options`). |
| `vault--6` | surfaces-base | applied in amend-r6 | `tahoemap/surfaces.py` `_level_ids`, `_pair_flag_column` (stored ids + registry ids at (a, b) and (b, a)); legacy `_p6` at (dd, dd_b), `_g8` at (col, gene_b); the converted readers `tahoemap/surface_parts/space.py` `p6`, `g8` call the same helper. New check `test_surfaces_rules::pair_flags`. |
| `vault--7` | surfaces-base | applied in amend-r6 (one helper, same effect) | `tahoemap/surfaces.py` `with_twins(columns, rel, out)`: each column followed by its FileSpec twins; legacy `_d1`, `_p4`, `_p5`, `_l45`, `_l6`; converted `tahoemap/surface_parts/tables.py` `_dlr_rows` (P4, P5), `_l45` (L4, L5), `l6`, `d1`, `g5`, `g6`, `_g34`. New check `test_surfaces_rules::twins_all_kinds`. |
| `validate-genotype--6` | surfaces-base | applied in amend-r6 (first alternative) | Section id `X10L` for the line (SECTION_STAGE, `surface_parts` SERVED, `line_sections`); `tahoemap/surface_parts/validate_genotype.py` `section_x10l`, `section_x10` for a drug-dose only, the `inspect.stack` test deleted; `tahoemap/vault.py` line notes use X10L (with X10 they got the drug-dose reading of the line key); the vault FileSpec description; spec 70-surfaces 2.4 / 3.2 and `plan/spec/read/*.md`. `test_validate_rules::dossier_sections` checks X10L. |
| `vault--2` | contract | applied in amend-r6 (cut written in test_contract, equal to compare_outputs._cut) | `tests/test_contract.py` `xref_cut` before the BANNED_WORDS match of a text-kind output in `c_numeric_clean`; new static check `numeric_clean:xref_marks` (toy md and html). |
| `validate-genotype--7` | comparisons | applied in amend-r6 | `tahoemap/comparisons.py` `test_context(out)`, `test_groups(..., ctx=None)`; `tahoemap/xref_parts/genotype.py` `_run_tests` reads the context once per run. `test_xref_genotype::test_groups_rows` compares the rows with and without ctx. |
| `vault--3` | comparisons | applied in amend-r6 (choices stated in the answer) | `tahoemap/comparisons_view.py`: (a) `row_text` numbers only, `Flags: <ids>` lines under the rows from the comparisons flags at the row's key (test-row positions, (cset, dd), (col, dd), dd); (b) `dossier_sections` with per-run target index and cset runs, positional reads of only the row groups and columns needed, level_pairs by col_x groups and one col_y pass, per-run caches; `dossier_section` of a gene = the block of one key; (c) twins in parentheses (D, T, p, q, r), p shown in every row kind. `tahoemap/comparisons.py` ROW_GROUP_ROWS 250,000. `tahoemap/vault.py` `_comparisons_hold` with the index (REAL 0.31 GB). New checks `test_comparisons::view_blocks`, `::view_flags_twins`. |
| `vault--1` | harness | applied in amend-r6 | `tests/compare_outputs.py`: (a) `_placeholder_value` / `_map_rel(..., side)` (every label field, key suffix, ';' runs sorted on both sides); (b) `_map_token_ids`; (c) `_tie_rows`; (d) `_compare_canvas` normalised texts. `tests/test_harness.py` controls 38-41 (12 cases). `docs/testing.md` states the rules. |
| `validate-genotype--2` | harness | applied in amend-r6 | The 17 legacy blocks of `tests/retire/validate-genotype.txt` deleted (`tests/checks.py`, `tests/test_fix_back.py`, `tests/test_surfaces.py`, `tests/test_explorer.py`) with their entries; 7 entries of core, reference and tables that named only those blocks deleted too; `tests/retire/blocks.tsv` 176 -> 159 rows. |
| `validate-genotype--5` | harness | applied in amend-r6 | `tests/test_scale.py` block `xref_genotype_minutes` (phase minutes under inputs_used, tests minutes per unit x U_g 460, PASS at most 60 min); `xref_minutes` reads the phase minutes there too. |
| `validate-genotype--3` | docs | applied in amend-r6 | The texts were already in place (docs package, later regenerations); `docs/quick-start.md` example class text ('Glucocorticoid receptor agonist'); `test_docs --regenerate` removed the deleted block names. |
| `contract--final`, `core--final`, `harness--final`, `reference--final`, `space--final`, `surfaces-base--final`, `tables--final`, `xref--final`, `validate-genotype--final`, `vault--final` | their packages | open (deferred) | Standing final requests (contract 8.3: STATUS open until round 9). Not applied, not rejected. |
| `core--4`, `tables--1` | explorer-data | open (owner not landed) | Not in this step. |
| `docs--1` | map | open (owner not landed) | Not in this step. |
| `comparisons--5`, `comparisons--6`, `validate-genotype--8`, `validate-genotype--9` | plan (the spec owner) | open (owner not a landed package) | Not in this step. |

No request was rejected. No request was filed by this step.

Found by this step's own checks and fixed in it (owners vault, surfaces-base, harness):
- `test_inert --to vault` blank, first run: DIFF 1,310 vault notes, every one the `all N` line of the comparisons
  section (N counted the new `Flags:` lines, so a flag changed a count). `tahoemap/surfaces.py`
  `comparisons_lines_count` (the section's lines without its `Flags:` lines), used by `surfaces._c` and
  `vault.GeneNotes._comparisons`. Rerun: PASS, DIFF 0.
- `test_invariance --to vault` R, first run: DIFF 134 (132 gene notes, 2 module notes): the X4 section (lists
  overlapping the module, from validation/modules.csv, landed with validate-genotype) holds 1 row in the base and 0
  in R; the cut of its Xref columns left `||` table lines and its `all N` line outside the marks. `tahoemap/vault.py`
  `xref_lines` prints the count line as `Cross-reference: <k of N>`; `tests/compare_outputs.py` `_md_columns` removes
  a table whose every column is cut; control 42 (2 cases; with `_md_columns` as on finalized 1 wrong). Rerun: PASS.
- `run_tests` worktree run: `test_harness::warn_list` FAIL: `tests/_helpers.py` NON_REQUIRED_WARN named the deleted
  block `checks::(c) the ribosome-biogenesis module ...` (validate-genotype--2). The list is empty now; the
  `status_mapping` check uses a toy entry. `test_harness` rerun: 19 PASS, 0 FAIL, 2 SKIP.

### Checks (worktree, code at 8975d50c; invariance, inert and run_tests on 40a0f0c5, the harness fix after)

Landed packages whose files changed: surfaces-base (`tahoemap/surfaces.py`, `tahoemap/surface_parts/__init__.py`,
`tests/test_surfaces_rules.py`), space (`tahoemap/surface_parts/space.py`), tables (`tahoemap/surface_parts/tables.py`),
validate-genotype (`tahoemap/surface_parts/validate_genotype.py`, `tahoemap/xref_parts/genotype.py`,
`tests/test_validate_rules.py`, `tests/test_xref_genotype.py`), vault (`tahoemap/vault.py`,
`tahoemap/schema_parts/vault.py`), comparisons (`tahoemap/comparisons.py`, `tahoemap/comparisons_view.py`,
`tests/test_comparisons.py`), contract (`tests/test_contract.py`), harness (`tests/compare_outputs.py`,
`tests/test_harness.py`, `tests/_helpers.py`, `tests/test_scale.py`, `tests/checks.py`, `tests/test_fix_back.py`,
`tests/test_surfaces.py`, `tests/test_explorer.py`, `tests/retire/`), docs (`README.md`, `docs/quick-start.md`,
`docs/method.md`, `docs/files.md`, `docs/testing.md`), core, reference, tables (`tests/retire/<package>.txt` entries
only). The latest landed stage is vault.

| Command | Result |
|---|---|
| `python3 tests/test_contract.py --static` | 31 checks (new: `numeric_clean:xref_marks`, PASS): PASS 21, FAIL 1, LEGACY 9 (vault land: 30 checks, PASS 21, FAIL 1, LEGACY 8). `imports_resolve` is LEGACY here (vault land: PASS): `tests/test_windows.py:495` (legacy case `signals`) imports `tahoemap.review`, which the vault land deleted; the land's checkout still held a `tahoemap/review/__pycache__` folder through which the import resolved. FAIL `deprecated_unused`: the 10 uses of the standing finals, as on `finalized` (a first run showed 13: the cache helper of comparisons_view named its builder `build`, a deprecated name; renamed). `line_length` LEGACY only (tahoemap/html_map.py); `no_model_names` PASS. |
| `python3 tests/run_tests.py --seed 0` | 355 PASS, 9 FAIL, 194 SKIP, 0 WARN, 13 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (vault land: 350 PASS, 11 FAIL, 211 SKIP, 11 LEGACY). Gone: `test_contract::numeric_clean` (vault--2), `test_surfaces_rules::review_remainder_imports` (vault--4), `test_vault::twins_surfaces` (vault--7); 17 legacy blocks deleted (validate-genotype--2: SKIP 211 -> 194; WARN 1 -> 0). Left, known: `run_tests::pipeline`, `test_export::explorer_command_line`, `test_contract::schema_complete` (1,520 problems, all under the leftover `explorer.tmp/`), `::lists_off_on`, `::lists_off_on:with_suite_lists`, `test_comparisons::legacy_without_direction` (the explorer stage stops at step D: tables--1, core--4), `test_contract::deprecated_unused` (the standing finals), `test_xref_genotype::planted_genotype` (rule-caused, as delivered by validate-genotype; validate-genotype--8); and `test_harness::warn_list` (fixed after, above). Per file: test_comparisons 35 PASS 1 FAIL (`view_blocks`: 1,222 genes in 5 blocks equal to the single-key texts; `view_flags_twins`: 145,698 row lines, 60,073 Flags lines, sampled ids equal to the masks); test_contract 27 PASS 4 FAIL 1 SKIP 13 LEGACY; test_harness 18 PASS 1 FAIL 2 SKIP (rerun after the fix: 19 PASS, 2 SKIP; `compare_controls` 154 controls, numbers 0-42, 0 wrong; `blocks_inventory` 159 rows; `retire_entries` 66 entries, 0 problems); test_surfaces_rules 18 PASS (`pair_flags`, `twins_all_kinds` new); test_vault 28 PASS; test_validate_rules 36 PASS; test_xref_genotype 17 PASS 1 FAIL; test_xref 37; test_reference 26; test_relations_rules 46; test_tables_rules 29; test_docs 18; test_core_rules 56 SKIP (the fixture pipeline exits 1 at explorer); checks.py 65 SKIP, test_fix_back 12 SKIP, test_surfaces 20 SKIP, test_explorer 18 SKIP, test_explorer_browser 17 SKIP (legacy). |
| `python3 tests/test_invariance.py --to vault --seed 0` | 10 of 10 PASS, DIFF 0 (two processes on one base: R, N, K, P and K:options, D, X, S, chunks:min, chunks:7; the base and each variant run to vault, 17-34 min each on the shared machine). P: SAME 4987, EXCLUDED_LABEL 13 (vault--1 (b), (c): no token_id line or tie-group row DIFF; vault land: DIFF 1,214); R: SAME 4710, XREF_LABEL 1663, EXCLUDED_LABEL 17, no MISSING (vault--1 (a): the 18 line notes and the ';' gene note paired; vault land: MISSING 19/19); N: SAME 4806, RULE 1561 (vault land: DIFF 1, M28.canvas: vault--1 (d)); K: SAME 4809, RULE 1556; K:options: SAME 4836, RULE 1807, EXCLUDED_LABEL 17, `vault/.tahoemap-manifest.json` run_id SAME (vault--5) and the 18 line notes SAME (vault land: DIFF 20 + MISSING 1/1); D: SAME 4964, OPTION 37, EXCLUDED_LABEL 9; X: SAME 2066, OPTION 1, schema_complete of reference, xref, validate, vault PASS (0 problems, 2126 files); S, chunks:min, chunks:7: SAME 5000. CERTIFIED 31 and EXCLUDED_RUN_FACT 166 (K:options 167, X 105) everywhere. |
| `python3 tests/test_inert.py --to vault --seed 0` | 7 of 7 PASS, DIFF 0: blank changed 257 (SAME 4524, EXCLUDED_FLAG 520), random:1 changed 358 (SAME 4493), extreme changed 276 (SAME 4515), min_cells changed 11 (SAME 4530, OPTION 4; 1 and 100000), blank:options changed 279 (SAME 4760), random:1:options changed 381 (SAME 4727), extreme:options changed 287 (SAME 4751); CERTIFIED 31, EXCLUDED_RUN_FACT 166 (167 with options). The `Flags:` lines of the comparisons sections and the new Flags of P6 and G8 rows are cut as flag text (contract 5.6.4). |
| Dev fixture (a seed-0 run to vault on the final surfaces and comparisons code; scratchpad) | `test_vault` 28 PASS (`twins_surfaces` PASS: 3,814 drug and line note tables, 9,369 values with declared twins followed by them; `row_flags` 152,584 rows; vault land: twins_surfaces FAIL). `test_contract --out <dev OUT> --only numeric_clean`: LEGACY only, 2,102 output files scanned (vault land: FAIL, 'activated' in an X5 Xref cell). `test_surfaces_rules`: `pair_flags` PASS (P6 2,830 rows, G8 1,375 rows, 1,036 ids), `twins_all_kinds` PASS (81 dossiers, 667 sections, 2,523 values), `review_remainder_imports` PASS. `test_validate_rules --only dossier_sections` PASS (X10L: line 0, organ 0, 310 rows; line_sections gives X10L). `test_xref_genotype --only test_groups_rows` PASS (rows with ctx equal). Vault stage 3.2 min (vault land: 8.7 min; dossier_sections). `test_scale.genotype_minutes_block` on it: tests 2.969 min / 284 units x 460 = 4.8 min, PASS (machine loaded). Comparisons view against the module of `finalized` (its row text): 1,222 genes, 283 drug-doses, 18 lines, 0 differ; blocks of 256 genes 26.2 s against 157.3 s of single calls. |
| `python3 tests/test_docs.py --regenerate`, `generated_current` | the regeneration changed README.md, docs/quick-start.md (gen:test-commands: the deleted legacy blocks; checks.py 77 -> 65 blocks, test_fix_back.py 15 -> 12, test_surfaces.py 21 -> 20, test_explorer.py 19 -> 18), docs/method.md and docs/files.md (ROW_GROUP_ROWS 250000; the vault line note's description); afterwards 0 files changed; test_docs 18 PASS. |
| line length and model names | the added lines (1,565 in 59 files before this section): 0 Python lines over 120 characters, 0 model-name hits; `py_compile` of the 97 tracked Python files outside plan/: 0 errors. |
| not run | `test_scale` at 62,713 tokens (the real-width parts of the TESTs of vault--3 and validate-genotype--5): hours per run on this shared machine; contract 9 item 6 runs it in integration. |

### Land

`git merge --squash obj/amend-r6` into a clean `finalized` (06b13c7f, notes and work-in-progress commits after it;
with `plan/wip/amend-r6.bundle` deleted in the land commit); the checks ran from `/home/user/Tahoe100-PseudoManual`
on the staged tree of the branch's code (8975d50c; after it only plan/ files changed, staged again for the commit).
`py_compile` of the 97 tracked Python files outside plan/: 0 errors. `test_contract --static`: 31 checks, PASS 21,
FAIL 1 (`deprecated_unused`, the standing finals), LEGACY 9 (as in the worktree). `run_tests --seed 0`: 356 PASS,
8 FAIL, 194 SKIP, 0 WARN, 13 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (the 8 known FAILs of the worktree run:
`run_tests::pipeline`, `test_export::explorer_command_line`, `test_contract::deprecated_unused`, `::schema_complete`,
`::lists_off_on`, `::lists_off_on:with_suite_lists`, `test_comparisons::legacy_without_direction`,
`test_xref_genotype::planted_genotype`; test_harness 19 PASS 2 SKIP, `compare_controls` 154 controls 0 wrong,
`blocks_inventory` 159 rows; test_vault 28 PASS; test_surfaces_rules 18 PASS; test_comparisons 35 PASS 1 FAIL).
`test_invariance --to vault --seed 0`: 10 of 10 PASS, DIFF 0 (R SAME 4710 XREF_LABEL 1663 EXCLUDED_LABEL 17; N 4806
RULE 1561; K 4809 RULE 1556; P 4987 EXCLUDED_LABEL 13; K:options 4836 RULE 1807; D 4964 OPTION 37 EXCLUDED_LABEL 9;
X 2066 OPTION 1, schema_complete of reference, xref, validate, vault PASS; S, chunks:min, chunks:7 5000).
`test_inert --to vault --seed 0`: 7 of 7 PASS, DIFF 0 (changed blank 257, random:1 358, extreme 276, min_cells 11,
blank:options 279, random:1:options 381, extreme:options 287). `test_docs --regenerate`: 0 files changed;
`generated_current` PASS (test_docs 18 PASS in run_tests). Added lines (1,565 in 59 files, the plan/ files of this
step excluded): 0 Python lines over 120 characters, 0 model-name hits.

## amend-r7 (after round 7; landed packages: contract, harness, core, surfaces-base, tables, reference, space, docs, comparisons, xref, validate-genotype, vault, map, lookups)

Branch `obj/amend-r7` from `finalized` cb9fcfb7; worktree checks on synthetic data seed 0 with
`TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6` (logs and work folders in the session scratchpad, not committed).

### Requests

| Request | Owner | Status | Change |
|---|---|---|---|
| `lookups--3` | surfaces-base | applied in amend-r7 | `tahoemap/surfaces.py` `_lines`: `Cell_ID_DepMap` renamed to `depmap_id` only when the file has no `depmap_id` (else dropped; a repeated column name dropped), so the line frame holds each column once. `dossier line NOPE` on a seed-0 output: `no line matches 'NOPE'`, exit 1 (finalized: AttributeError traceback); `dossier line hct116` builds. |
| `lookups--7` | surfaces-base | applied in amend-r7 | `tahoemap/surfaces.py` `_level_ids`: the record rows of the shown first keys only (`_scan_rows`: row-group statistics, key column first) and vectorised membership (`_keys_in`: key columns packed into one int64, `np.isin`; `np.unique` codes when the packing does not fit). amend-r6 inert random:1 output: `gene MTAP` 18.7 s -> 1.6 s, CDKN1A 17.9 -> 1.6, NQO1 18.1 -> 1.6, `dossier gene MTAP` 17.4 -> 1.6 (base output 1.4 s); texts byte-identical to finalized's on random:1 and the base (gene x 3, line, drug, pair, dossier gene). |
| `lookups--2` | surfaces-base | applied in amend-r7 | `tahoemap/surfaces.py` `to_console(sections, width, wide=False, out=None)` = `to_markdown` of the sections narrowed for width (`narrow`, `twin_units`, `TWIN_MARKS`, `CELL_MAX` moved from query; query keeps its copies until lookups--final, round 9); param `console_cell_max` (display, `tahoemap/schema_parts/surfaces_base.py`). With query.render through `surfaces.to_console` in memory (scratch): test_lookups `columns_named_when_dropped`, `every_command`, `top_all` PASS, 46 texts equal to query.render's. |
| `lookups--4` | contract | applied in amend-r7 | `tahoemap/cli.py`: docstring lines 7-9, `--top` and `--lines` help by definitions; `--lines` nargs='?' const=True default=False (`--lines L1,L2` prints the per-line sections of those lines: all 10 = 2 x 5; bare `--lines` every line: all 90 = 18 x 5); `main` calls `query.main(a)` directly when query is converted (`_legacy_call` only for an unconverted one). Docs regenerated (options table); `tests/test_docs.py` `_option_default` shows `off` for a False default (docs, consequence). |
| `lookups--5` | contract | applied in amend-r7 (extended, same effect) | `tests/test_contract.py` `c_imports_resolve`: an attribute use of a deleted name through a module alias is RETIRED inside a retired block, and uses (from-imports and attributes) inside a module-level helper used only from retired blocks count the same (`_retired_scope_at`; without it `Q.Out` at tests/checks.py:927 in `lookup_direction` stays a FAIL); the verdict names the blocks. With query.DEPRECATED emptied (scratch): LEGACY only (the known test_windows.py:495 case), RETIRED 17 in 4 blocks. |
| `lookups--6` | harness | applied in amend-r7 | `tests/compare_outputs.py`: (1) `_cut_flag_ids` (R, X, N, K; md/txt texts): ids of flags with source `xref:` / `suite_list:` out of `Flags` / `Flags <name>` cells and `Flags:` lines (legend lines whole), unit `xref flag ids` XREF_LABEL (R, X) / RULE (N, K); (2) `test_invariance.surface_compare` passes the label rules of `xref_registry`; (3) `_tie_rows(text, order_heads)`: order-role columns (`Ctx.order_heads`: rank, rank_ba, mutual_rank, member_order, component_gene_rank, component_dd_rank, component_line_rank) relaxed inside a tie-group run; (4) `compare_text(..., outs=(base, var))`, passed by `surface_compare` and `test_inert.surface_compare_inert`. Controls 43-44 (`test_harness.lookup_text_controls`, 11 cases); `docs/testing.md` states the rules. |
| `contract--final`, `core--final`, `harness--final`, `reference--final`, `space--final`, `surfaces-base--final`, `tables--final`, `xref--final`, `validate-genotype--final`, `vault--final`, `map--final`, `lookups--final` | their packages | open (deferred) | Standing final requests (contract 8.3: STATUS open until round 9). Not applied, not rejected. |
| `core--4`, `tables--1`, `map--1` | explorer-data | open (owner not landed) | Not in this step. |
| `comparisons--5`, `comparisons--6`, `validate-genotype--8`, `validate-genotype--9` | plan (the spec owner) | open (owner not a landed package) | Not in this step. |

No request was rejected. No request was filed by this step.

Found by this step's own checks and fixed in it (owners contract, docs): the static `line_length` check of the
worktree FAILed on the new `CELL_MAX` comment of `tahoemap/surfaces.py` (124 characters; shortened). The `--lines`
option with `default=False` printed `False` in the generated options table: `tests/test_docs.py` `_option_default`
shows `off` for a False default (docs-owned generator; the table regenerated). The first invariance run was
restarted: a second process with `--reuse-base` found another git HEAD in the base key (a commit made in the worktree
after the first process started) and ran the shared base again under the first one's variant R; both were stopped
and the runs restarted with no commit in the worktree until every process had passed its base step.

### Checks (worktree; code at 25361f56, the code commits of the requests and their answers; inert on dd38714d, the same code before a comment and the answers)

Landed packages whose files changed: surfaces-base (`tahoemap/surfaces.py`, `tahoemap/schema_parts/surfaces_base.py`),
contract (`tahoemap/cli.py`, `tests/test_contract.py`), harness (`tests/compare_outputs.py`, `tests/test_harness.py`,
`tests/test_invariance.py`, `tests/test_inert.py`), docs (`tests/test_docs.py`, `docs/testing.md`, `docs/method.md`,
`docs/quick-start.md`). Consumers of the changed surfaces functions: lookups, vault, map. The latest landed stage is
map.

| Command | Result |
|---|---|
| `python3 tests/test_contract.py --static` | 31 checks: PASS 22, FAIL 1, LEGACY 8, the same set as `finalized` (after the `line_length` fix above): FAIL `deprecated_unused` (the 10 uses of the standing finals); `imports_resolve` LEGACY (the known tests/test_windows.py:495 case), RETIRED 0 while query.DEPRECATED serves the names; `cli`, `line_length`, `no_model_names` PASS. |
| `python3 tests/run_tests.py --seed 0` | 392 PASS, 8 FAIL, 194 SKIP, 0 WARN, 12 LEGACY, 4 RETIRED, 0 RETIRED_PENDING (150 min at load 12-19). The 8 FAILs are the known ones of `finalized`: `run_tests::pipeline` and `test_export::explorer_command_line` (explorer stage: tables--1, core--4), `test_contract::deprecated_unused` (standing finals), `::schema_complete` (1,520 problems, all under the leftover `explorer.tmp/`), `::lists_off_on`, `::lists_off_on:with_suite_lists` (explorer), `test_comparisons::legacy_without_direction` (explorer), `test_xref_genotype::planted_genotype` (validate-genotype--8). Per file: test_harness 19 PASS 2 SKIP (`compare_controls` 165 controls, numbers 0-44, 0 wrong; `blocks_inventory` 159 rows; `retire_entries` 92 entries, 0 problems); test_surfaces_rules 18 PASS (`pair_flags`: P6 2,830 rows, G8 1,375 rows, 1,036 ids); test_docs 18 PASS (`generated_current` 70 blocks, 0 problems); test_lookups 19 PASS (`columns_named_when_dropped` 139 columns named, 524 twin cases); test_vault 28 PASS; test_map 17 PASS; test_contract 28 PASS 4 FAIL 1 SKIP 12 LEGACY (`cli` PASS: 28 commands, 63 option strings; `lookups_write_nothing` PASS: 13 look-ups, 3,690 paths unchanged). |
| `python3 tests/test_invariance.py --to map --seed 0 --lookups` (R, N, K, P, X) and `--to map` (D, S, K:options, chunks:min, chunks:7) | 15 of 15 PASS, DIFF 0 (three processes on one base; base 12.6 min). R: SAME 5043, XREF_LABEL 1687, EXCLUDED_LABEL 22; N: SAME 5146, RULE 1578, EXCLUDED_LABEL 22; K: SAME 5148, RULE 1574, EXCLUDED_LABEL 22; P: SAME 5343, EXCLUDED_LABEL 15; X: SAME 2066, OPTION 1 (to xref; CERTIFIED 28, EXCLUDED_RUN_FACT 105); D: SAME 5315, OPTION 42, EXCLUDED_LABEL 11; S, chunks:min, chunks:7: SAME 5358; K:options: SAME 5180, RULE 1833, EXCLUDED_LABEL 22; CERTIFIED 31 and EXCLUDED_RUN_FACT 177 (K:options 178) elsewhere; MISSING 0, EXTRA 0, NOT_COMPARED 0 in each. Look-up texts (request lookups--6 TEST): `lookups:R`, `:N`, `:K`, `:P`, `:X` PASS, 745 commands each, 0 differ (the lookups delivery, harness of `finalized`: R 685, X 94, P 49 commands differing). The map units are 13 more than in the map delivery's numbers in every variant (S: map 340 vs 327): a finalized-code run of the map stage gives the same output (row below), so the count is not caused by this step. |
| `python3 tests/test_inert.py --to map --seed 0` | 7 of 7 PASS, DIFF 0: blank changed 276 (SAME 4834), random:1 changed 386 (SAME 4803), extreme changed 306 (SAME 4825), min_cells changed 11 (SAME 4839, OPTION 5), blank:options changed 298 (SAME 5082), random:1:options changed 409 (SAME 5049), extreme:options changed 317 (SAME 5073); CERTIFIED 31, EXCLUDED_RUN_FACT 177 (178 with options). |
| Outputs unchanged by the surfaces changes (lookups--3, --7) | the inert base output (code dd38714d) copied, stages vault and map run again there with `finalized`'s code (main checkout): `compare_outputs.compare(..., "same", stages=["vault", "map"])`: SAME 1839, CERTIFIED 3, EXCLUDED_RUN_FACT 20, DIFF 0, MISSING 0, EXTRA 0. |
| Look-up timings (lookups--7 TEST) | amend-r6 inert random:1 output of seed 0: `gene MTAP` 18.7 s -> 1.6 s, `gene CDKN1A` 17.9 -> 1.6, `gene NQO1` 18.1 -> 1.6, `dossier gene MTAP` 17.4 -> 1.6 (base output 1.4 s); texts byte-identical to finalized's on random:1 and the base (gene x 3, line, drug, pair, dossier gene). |
| Look-ups through `surfaces.to_console` (lookups--2 TEST, scratch) | query.render with its numeric part through `surfaces.to_console` (in memory) on a seed-0 fixture: test_lookups `columns_named_when_dropped` (18 sections at width 70, 139 columns named), `every_command` (34 commands), `top_all` (154 lists) PASS; 46 rendered texts equal to query.render's. |
| `imports_resolve` without query.DEPRECATED (lookups--5 TEST, scratch) | LEGACY only (tests/test_windows.py:495), RETIRED 17 in 4 blocks (checks::probable direction in gene / drug / line / pair ..., test_surfaces::lookup_wave2_checks, ::lookup_wave3_checks, test_windows::query); with the helper rule left out, 1 FAIL (tests/checks.py:927 `Q.Out` in `lookup_direction`). |
| `signature --lines` (lookups--4 TEST) | `signature --up MTAP,CDKN1A --lines A549,HCT116`: per-line sections all 10 (2 lines x 5 each way); bare `--lines`: all 90 (18 lines x 5). |
| `python3 tests/test_docs.py --regenerate` | changed docs/method.md (param `console_cell_max`; 105 display parameters) and docs/quick-start.md (options table: `--top`, `--lines`); afterwards 0 files changed. |
| line length and model names | the added lines of the code and docs (387 in 12 files): 0 Python lines over 120 characters, 0 model-name hits; `py_compile` of the 101 tracked Python files outside plan/: 0 errors. |
| not run | `test_inert --lookups` (the look-up texts of the inert modes; 745 commands per mode): its comparison changed only by the OUT folders passed (lookups--6 (4)); `test_scale --lookups` (real size: lookups--final, integration round). |

### Land

`git merge --squash obj/amend-r7` into a clean `finalized` (1600f141, notes and work-in-progress commits after it;
with `plan/wip/amend-r7.bundle` deleted in the land commit); the checks ran from `/home/user/Tahoe100-PseudoManual` on
the staged tree of the branch's code (equal to the branch outside plan/; after it only plan/ files changed, staged
again for the commit). `py_compile` of the 101 tracked Python files outside plan/: 0 errors. `test_contract --static`:
31 checks, PASS 22, FAIL 1 (`deprecated_unused`, the standing finals), LEGACY 8 (as on `finalized`). `run_tests --seed
0`: 392 PASS, 8 FAIL, 194 SKIP, 0 WARN, 12 LEGACY, 4 RETIRED, 0 RETIRED_PENDING (the known 8 FAILs of the worktree
run; test_harness 19 PASS 2 SKIP, `compare_controls` 165 controls 0 wrong, `blocks_inventory` 159 rows,
`retire_entries` 92 entries 0 problems; test_surfaces_rules 18, test_docs 18, test_lookups 19, test_vault 28, test_map
17 PASS). `test_invariance --to map --seed 0` (three processes, each its own base): 10 of 10 PASS, DIFF 0, every count
equal to the worktree run (R SAME 5043 XREF_LABEL 1687; N 5146 RULE 1578; K 5148 RULE 1574; P 5343; X 2066 OPTION 1; D
5315 OPTION 42; S, chunks:min, chunks:7 5358; K:options 5180 RULE 1833). `test_inert --to map --seed 0`: 7 of 7 PASS,
DIFF 0, equal to the worktree run (changed: blank 276, random:1 386, extreme 306, min_cells 11, blank:options 298,
random:1:options 409, extreme:options 317). `test_docs --regenerate`: 0 files changed; `generated_current` PASS. Added
lines (387 in 12 files, the plan/ files of this step excluded): 0 Python lines over 120 characters, 0 model-name hits.
