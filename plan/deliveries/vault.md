# Delivery: vault (round 6)

Branch `obj/vault` from `finalized` cd32a368 (contract, harness, core, surfaces-base, tables, reference, space, docs,
comparisons and xref landed; validate-genotype builds in parallel). The package converts stage `vault`
(`tahoemap/vault.py`, VERSION 10, CONTRACT 2.0.0; 70-surfaces 3), adds its schema part, rules test and retire file,
and deletes the review remainder and the written layer (D3). Every number below was measured with
`TAHOEMAP_TEST_MEMORY_GB=6`, seed 0, from the worktree root, on the shared 4-CPU machine (load 8-12 with the other
builder); logs are in the work folder W (named in `plan/notes/vault.md`) under `logs/`.

Fix step (contract 8.1 step 6): the review `plan/reviews/vault.md` (V-1 to V-6) is answered there, finding by finding;
section 11 below summarises the responses and section 7 holds the acceptance numbers after the fixes (logs under
`W/fix/logs`, reports under `W/fix/reports`).

## 1. Files

Changed: `tahoemap/vault.py` (rewritten: 5,863 lines at e1e107c, about 2,400 now).
Created: `tahoemap/schema_parts/vault.py`, `tests/test_vault.py`, `tests/retire/vault.txt`.
Deleted: `tahoemap/review/__init__.py`, `tahoemap/review/tools.py`, `tahoemap/review/verify.py` (the folder
`tahoemap/review/` is gone), `tahoemap/vault_seed/` (116 files).
This is the owned list of `plan/spec/packages.json` exactly. Plan files: `plan/requests/vault--1.md` .. `vault--7.md`,
`vault--final.md`, `plan/requests/docs--2.md` (STATUS and ANSWER), this file, `plan/reviews/vault.md` (the review with
the builder's answers), `plan/notes/vault.md`.

## 2. Design (70-surfaces 3) and where it is

| spec | done in | test (`tests/test_vault.py` unless named) |
|---|---|---|
| 3.1 interface: `run_stage`, `need`, VERSION 10, CONTRACT; options `site_url`, `memory_gb`; `with_suite_lists` only as recorded by xref / validate info | `vault.run_stage`, `Vault`, `need` | `suite_lists_off`, scale (section 7) |
| 3.1 inputs through the surfaces builders and readers; reference / xref through `xref_registry` (consumer `tahoemap.vault`); validation and genotype only through the validate-genotype surface part (X4, X8-X11: `0 of 0 rows: validate not converted` until it lands) | `Ctx`, `GeneNotes`, `Vault.drug_notes`, `line_notes`, `module_notes`; `schema_parts/vault.py` `XREF_USES` | `xref_reads`, `genotype_units_block` (SKIP until the genotype part lands) |
| 3.1 params (25 display `Param`s; e1e107c values kept; `vault_n_components`, `vault_n_comparisons` added for the L7 and C lists) | `VAULT_N_*`, `CANVAS_*`; `schema_parts/vault.py` `PARAMS` | `test_contract::one_definition` |
| 3.2 files (21 FileSpecs: md `labels_mapped` with flag / xref / option marks, canvas, json) | `schema_parts/vault.py` | `test_contract::schema_complete`, invariance, inert |
| 3.2 Home (stage versions and options of the stamps, note kinds from the FileSpecs, counts, flag tallies by stage on `Flags:` lines, largest modules k of N; no time, no absolute path) | `Vault.home` | `home` |
| 3.2 How to read (generated: per note kind the sections with the FileSpec definitions of their columns; list rules; value definitions from the schema; display parameters; `Vehicle:` line; legend of every registry id; suite class names only with the option) | `Vault.how_to`, `HOW_TO_SECTIONS` | `no_banned_words` |
| 3.2 gene notes `Genes/G<NN>/<title>.md` (tie size 1; a single zero-read token too, R17) and tie-group notes `Genes/tie groups/T<col>.md` (every member, then the sections of the first; frontmatter of the group; X1-X3 rows of every member) | `GeneNotes` (Phase B by the row groups of `tables/gene_dd_parts.json`) | `every_token` |
| 3.3 gene note: frontmatter (col, token_id, symbol, label, ensembl_id, reads_total, module, arm_code, n_dd_up, n_dd_down, `flags` id -> count over every flag file with a gene axis, `xref:` HGNC name / location / aliases, tags without flags); At a glance (G2, first 3 of G3, G4, partners, module link, first 3 single cells, each k of N); G1, G2-G7, predicted z (3.3.1), partners by sign of cos (G8, k of N), G9, G10, C, X1-X4, legend | `GeneNotes.note`, `_glance`, `_prediction`, `_x1`..`_x4` | `glance`, `values`, `orders`, `twins`, `xref_after_numbers`, `flag_text` |
| 3.2 drug notes: D1, D2, per dose a heading `Dose dd <dd>` with P1-P7 and C; X5-X7, the published list scores per dose (xref/effects/module_drugdoses, VAULT-126), X10 per dose; frontmatter numbers and `xref:`; the active-dose rule line (VAULT-125) | `Vault.drug_notes` (surfaces `_run` sections with the vault sizes), `_xref_list_scores`, `_active_rule` | `similarity_rows`, `paths_json`, `suite_lists_off` |
| 3.2 line notes: L1-L7, C, X8-X10 | `Vault.line_notes` | `paths_json` |
| 3.2 plate notes: tables/plates row, 8 x 12 slot grid (dd of the well, `(v)` vehicle well; slots with two wells and wells without a slot listed), every well (reads_total, umi_total, n_cells, medians over genes of W2 and its twin W1, flags), plate-dose groups (factor and twin factor_raw) | `Vault.plate_notes`, `_plate_medians` (per plate inside `surfaces.open_maps`) | `plates`, `no_mmaps_open` |
| 3.2 module notes and canvases (row, members per arm by member_order, pooled z both ways, lines by module_line_spread, X4, X11; canvas text nodes `col:<col>` on a grid, colour by side_code, NaN coordinates listed) | `Vault.module_notes`, `canvas` | `links`, invariance (canvas rule) |
| 3.2 indexes: Genes by col / A-Z (every token), Drugs, Cell lines, Plates, Modules, Drugs by annotation, Cell lines by organ (xref, headed `Cross-reference:`) | `Vault.indexes`, `_xref_indexes` | `every_token`, `certified_indexes` |
| 3.2 `.obsidian/app.json` (no ignore filter), `graph.json` (orphans shown), `.tahoemap-paths.json` (every key), `.tahoemap-manifest.json` (bytes, sha256, run_id) | `Vault.obsidian`, `paths_json`, `manifest` | `paths_json` |
| 3.4 names: titles in key order, uniqueness over the whole vault after `safe_filename` and casefold, every member of a clash with its key suffix (`common.unique_names`), clash keys in the stage info | `assign_names` | `names` |
| 3.5 phases A-D, memory and disk plan | `Ctx`, `GeneNotes`, `Vault.run`, `need` | section 7 |
| 3.6 Windows: OUT path length check, maps per plate, folder swap with the in-place fallback (old manifest's stale files removed one at a time, failures listed) | `Vault.run`, `swap_in`, `_in_place` | `stale_cleanup`, `no_mmaps_open` |
| R1-R19 | `section_lines`, `xref_lines`, `render_note`, `FlagIndex`, `pair_ids`, `_linked` | the checks above |
| R5 on every shown row (review V-2) | `G6_LEVELS`, `pair_ids` (G8 at (col, gene_b), both orientations), `_prediction`, `_module_sections`, `_pooled_sections`, `module_notes`, `_glance` | `row_flags` |
| R9 on every vault table (review V-1) | `G34_COLS`, `G5_COLS`, `G6_COLS`, `X3_COLS`, `_glance`, `_prediction` | `twins` (generic), `twins_surfaces` (drug and line notes: request vault--7) |
| R10 (review V-4, V-5) | `_Block` (empty rows of a present file: `all 0`), `required_columns`, `check_columns`, `read_checked`, `GENE_INPUTS`, `surfaces.read_json_strict` / `_info` | `not_run_lines`, `r10_columns` |
| 3.4 reserved titles (review V-6) | `reserved_titles`, `assign_names` | `names` |

## 3. Audit items (208)

| items | disposition | how |
|---|---|---|
| VAULT-01 | NUMBERS-ONLY | module docstring rewritten (inputs, note kinds, lists, params, one line per version) |
| VAULT-02, -03, REVIEW-DATA-DOCS-14, -372 | FIX / DELETE | no `direction_view` and no `review.verify` import; the review remainder deleted in the same commit as the import (cba0b9a4) |
| VAULT-04, -05, -29, -31..-41, -43, -44, -46, -49, -50, -180..-191, REVIEW-DATA-DOCS-01, -10..-13, -15..-19, -175, -177, -209, -240, -310, -327, -373, -374 | DELETE | written layer, literature and review code, direction loader / tables / concept note, seed folder, review remainder deleted; `test_vault::no_review_no_seed` |
| VAULT-06, -11, -15..-18, -51, -60, -66, -69, -71, -83, -84, -93, -97, -98, -111, -148, -153 | FLAG | ids only in `Flags` columns / `Flags:` lines (`FlagIndex`: stored ids joined with every registry flag at the row's keys) on every shown row of the vault's tables (G6, G8 pairs, predicted z (VAULT-60), members, pooled z included since the fix step); legend lines `Flags: id: rule; thresholds; level; stage`; no flag selects, caps or marks a row; P6 and C rows: requests vault--6, vault--3 (a); `flag_text`, `row_flags`, `orders` |
| VAULT-07, -10, -12..-14, -65, -72, -77, -88, -89, -95, -100, -104, -110, -125, -127, -129, -131, -133, -137, -144, -145, -147, -151, -157, -165, -166, -169..-171, -173, -174 | NUMBERS-ONLY | stored values with definitions; q from log10_q (`fmt_q`); headings by definition; per-line cut and chance count from tables/info.json; embed fit-set rule; How to read generated; `no_banned_words` |
| VAULT-09, -19, -105, -106, -113, -123, -150 (deviation, section 9), -160, -168 | KEEP | text cut at `vault_max_text` with k of N characters and the column of the whole text; 3 significant digits in notes; X1 / X5 as stored; alphabetical indexes |
| VAULT-18, -63, -74, -75, -82, -92, -94, -99, -118, -128, -134, -140..-143, -146 | UNCAP | every list = first n of its order with k of N and the file of all N (`_ordered`, `surfaces` sections) |
| VAULT-20, -21, -23, -57, -58, -61, -64, -76, -90, -112, -130, -132, CORE-12 | LABEL-FREE | orders by value then key (`surfaces.ordered`, `np.lexsort`), ties ranked `2=`, names by key order (`assign_names`) |
| VAULT-22, -52, -67, -73, -96, -102, -124, -136, -161 | XREF | xref values in blocks after the numbers, read through `xref_registry` (frontmatter `xref:`; gene folder by col) |
| VAULT-24, -25, -26, -53, -54, -55, -56, -59, -62, -70, -81, -108, -109, -149, -158, -159, -162..-164, -175..-177 | FIX | no assert; stale cleanup per file; R10 inputs; every token reachable; no fallback cuts; block reads; maps per plate; G6 always; z == 0 and NaN counted; wells without slot; `common.is_vehicle` columns; canvas search radius grows; NaN coordinates listed; Home without times and absolute path; Obsidian filters; no warnings filter |
| VAULT-28, -34 | SCHEMA | paths file with every key; stage info keys `counts`, `name_collisions`, `inputs_absent`, `nan_counts`, `files_total`, `swap`, `swap_fallback_errors`, `stale_not_removed` (`bytes_total` left out: section 9) |
| VAULT-107, -135 | TWIN | twins beside the values: G3 / G4 (each twin next to its value), G5 (incl. `best_*_unscaled_*`, `response_sd_W0`), G6 (`pooled_lfc_W0`, `pooled_z_unscaled`, `n_cells_passing_unscaled`), glance rows, predicted z (`z_unscaled`), X3, plates W1, factor_raw; P4 / L4-L6 and the drug row from surfaces: request vault--7; `twins`, `twins_surfaces` |
| VAULT-122, -126, -172 | NUMBERS-ONLY / OPTION-OFF | no class prose; published S / G2M list scores as xref; suite classes only with the option |
| VAULT-08, -47, -91, -103, -115, -117, -121, -138, -139, -152, -154..-156, -167, TESTS-137 (60-validate-genotype 11) | XREF / OPTION-OFF | through the validate-genotype surface part (X4, X8-X11) from the round-6 amendment step on; modules named `M<id>`; until then `0 of 0 rows: validate not converted` |
| REVIEW-DATA-DOCS-210, -239 | FIX / FLAG | comparisons through `comparisons_view` (C in gene, drug and line notes); no alert cap |
| TESTS-47, -57, -118, -135, -138, -140..-142 | DELETE / TEST / OPTION-OFF | retired (section 5) with replacements in `test_vault` |
| TESTS-94 | UNCAP | spec input already applied by space (30-space 8.1) |
| VAULT-178, -179 | TEST | `tests/test_vault.py` (28 checks since the fix step); retire file |
| SURFACES-N02 | FIX | tie-group notes; `every_token` |
| docs--2 (request) | applied | vault.py names no review document or command; ANSWER filled |

## 4. Contract parts added

`schema_parts/vault.py`: 21 FileSpecs (16 md, 1 canvas, 4 json; 3 md with `certified_by`), 25 display `Param`s, one
`XrefUse` (`tahoemap.vault`: xref/info.json, reference/genes, annotations, drug files, xref/crossref/*, xref/effects
genes, cc_share, modules, module_drugdoses, xref/genotype/*). No flag, option, command, axis, entity or label rule (11 of 70-surfaces).

## 5. Retire entries (`tests/retire/vault.txt`, 11)

| block | replacement |
|---|---|
| checks::a note per gene and no unresolved links | test_vault::links |
| checks::direction sections ... | `-` (TESTS-47: deleted feature) |
| checks::the translation inhibitor's drug note shows its class line ... | test_vault::suite_lists_off |
| test_fix_back::value_marks | test_vault::flag_text |
| test_fix_back::f1 | test_vault::glance |
| test_surfaces::vault_paths_checks | test_vault::paths_json |
| test_surfaces::vault_link_checks | test_vault::links |
| test_surfaces::vault_nosite_checks | test_vault::explorer_links |
| test_surfaces::vault_home_checks | test_vault::home |
| test_surfaces::vault_wave2_checks | test_vault::twins |
| test_surfaces::vault_wave3_checks | test_vault::similarity_rows |

`test_fix_back::selective_lines` (owner column vault in blocks.tsv) tests html_map and still passes: not retired.

## 6. Deprecated names and legacy units

`vault.DEPRECATED` (served by `__getattr__` with neutral values; listed in `vault--final`): `review_fingerprint`
(None), `review_connections` ([]), `verdict_label` (('', '')) for the legacy html_map until map lands (round 7);
`DIR_NOTE`, `DIR_NOT_RUN`, `direction_positions`, `N_DIRECTION`, `cap_keep`, `value_marks`, `after_value`,
`N_SIMILAR`, `fdmso`, `LK` read only by the retired legacy blocks (checks `vault_direction`, test_fix_back
`value_marks`, test_surfaces `vault_wave3_checks`, `vault_nosite_checks`) until harness--final deletes them
(`test_contract::imports_resolve` checks attribute uses through a module alias without the retire rule).
Legacy units: none (the vault writes no unit another stage reads besides `.tahoemap-paths.json`, keyed by key now:
the legacy explorer and html_map read drug paths by label and find none, which they handle as "no note").

## 7. Test results

### 7.1 After the review fixes (fix step)

All on the fix code (vault.py of 3e9d3bc9 for the outputs; the later commits change `need()` and plan files only).
The stages up to validate are unchanged by the fix (only `tahoemap/vault.py` and `tests/test_vault.py` changed), so
invariance and inert were re-checked by rerunning the vault stage alone in the kept outputs of the delivered runs
(`W/fix/tools/rerun.py`: base and variant outputs of `W/inv`, `W/inert`; each with its variant's environment) and
comparing the vault files with `compare_outputs.compare(base, variant, mode, relabel map, stages=["vault"])`
(reports `W/fix/reports/*.json`):
- `tests/test_vault.py` on `W/fix/out`: 26 PASS, 1 FAIL (`twins_surfaces`: request vault--7), 1 SKIP
  (`genotype_units_block`: validate-genotype not landed). New or changed checks: `twins` PASS, `row_flags` PASS,
  `not_run_lines` PASS, `r10_columns` PASS, `names` PASS. Negative control on the delivered output (`W/inv2/inv/base`):
  `twins` FAIL 21,449, `row_flags` FAIL 8,957, `not_run_lines` FAIL 818.
- `tests/test_contract.py --static` (head): PASS 20, FAIL 1 (`deprecated_unused`, pre-existing: cli / core names),
  LEGACY 9. `--out W/fix/out`: PASS 26, FAIL 4, SKIP 1, LEGACY 13; the FAILs are not vault-caused:
  `deprecated_unused` (pre-existing), `numeric_clean` 1 (ChEMBL text 'activated' in an X5 Xref cell: request vault--2),
  `lists_off_on` and `lists_off_on:with_suite_lists` (stages map / explorer: request tables--1).
- Vault stage on the fixture (G 1,222, D 283): 522 s beside two other vault runs (load 6-10), peak process-tree RSS
  0.502 GB against need 0.567 GB (1.10 x need + 0.10 = 0.72: PASS; need <= 3 x peak + 0.5: PASS); vault/ 59,150,259 B
  against disk need 59,754,140 B (PASS). The 23 vault runs of the re-check: peaks 0.481 to 0.546 GB.
- Invariance (vault files): R DIFF 0, MISSING 19 / 19 (vault--1 a); N DIFF 1 (M28.canvas: vault--1 d), MISSING 19 /
  19; K DIFF 19 (18 line notes: vault--1 a; M28.canvas), MISSING 1 / 1; P DIFF 1,214 (token_id lines and cells:
  vault--1 b; per-file differing line counts equal to the delivered P report, 3,645 lines); D PASS (OPTION 14); S
  PASS; chunks:min PASS; chunks:7 PASS; K:options (against its own options base) DIFF 20 (run_id: vault--5; 18 line
  notes; M28.canvas), MISSING 1 / 1; X: schema_complete on the variant output LEGACY 1 (validate legacy), no vault
  problem. Every count equals the delivered one: no new DIFF.
- Inert (vault files): blank, random:1, extreme, blank:options, random:1:options, extreme:options DIFF 0 each
  (EXCLUDED_FLAG 2, flag units changed 1); min_cells 1 and 100000 DIFF 0 (OPTION 3). Notes differing in bytes from
  the base (flag text only): blank 1,362, random:1 1,369 of 1,378.
- `run_tests --seed 0` was not rerun in full (about 4 h on this shared machine): the fix changes only the vault
  stage and its tests; the parts of run_tests that read the vault (test_vault, test_contract output checks) were
  rerun above on the fixture output.
- Scale: contract 9 item 6 FAIL (V-3). `need()` at REAL_DIMS 9.11 GB (8.35 GB comparisons term), disk 2.81 GB.

### 7.2 Delivered (before the review)

All on the worktree head of each run (named); W = the work folder of `plan/notes/vault.md`.

| check | result | numbers |
|---|---|---|
| `tests/test_contract.py --static` (head) | 1 FAIL (pre-existing) | PASS 20, FAIL 1 (`deprecated_unused`: cli / core names, 10 problems, as on finalized), LEGACY 9 (`imports_resolve` LEGACY: tests/test_windows.py:495 imports the deleted review package inside a retired block); `xref_uses`, `no_model_names`, `line_length` (vault files) PASS |
| `tests/run_tests.py --seed 0` (61275146; W/rt) | 10 FAIL, none vault-caused | 302 PASS, 10 FAIL, 212 SKIP, 12 LEGACY, 3 RETIRED. FAILs: `run_tests::pipeline`, `test_contract::schema_complete`, `lists_off_on` x2, `test_comparisons::legacy_without_direction` x2 (the explorer stage stops: request tables--1, open); `test_export::explorer_command_line`, `test_contract::deprecated_unused` (pre-existing); `test_contract::numeric_clean` (1 hit: ChEMBL moa text 'activated' in an Xref cell of an X5 block: request vault--2); `test_surfaces_rules::review_remainder_imports` (request vault--4); `test_docs::generated_current` (generated README blocks follow the new FileSpecs: the land step's `test_docs.py --regenerate`). The 12 blocks of tests/retire/vault.txt show SKIP "pipeline failed" (tables--1); `test_harness::retire_entries` PASS (75 entries, 0 problems) |
| `tests/test_vault.py` (in run_tests on 61275146; again on the head's invariance base W/inv2/inv/base) | PASS | 22 PASS, 1 SKIP (`genotype_units_block`: the genotype part has not landed), both runs; `frontmatter_values` (added after the K run showed a line note frontmatter printing a repeated label column) PASS on the head (17,723 frontmatter lines) and FAIL on the 61275146 output (18 line notes), its negative control; 1,378 notes = 1,213 gene + 2 tie-group + 95 drug + 18 line + 7 plate + 33 module + 8 index + Home + How to read; 196,733 links resolve; 672 of 672 wells listed |
| invariance R (61275146; again on the head: same counts) | FAIL, request-caused | SAME 4,109, DIFF 0, XREF_LABEL 1,478, CERTIFIED 31, EXCLUDED_LABEL 17, MISSING_BASE 19 / MISSING_VARIANT 19: the 18 line notes (file names by cell_name) and one gene note titled by a ';'-joined symbol run (vault--1 a) |
| invariance N (61275146; again on the head: same counts) | FAIL, request-caused | DIFF 1 (M28.canvas: a ';'-joined symbol run mapped in another part order: vault--1 d), RULE 1,415, MISSING 19 + 19 (vault--1 a) |
| invariance K (61275146; again on the head: same counts) | FAIL, request-caused | DIFF 19 (18 line notes paired by the cell_line_id map, vault--1 a; M28.canvas, vault--1 d), RULE 1,405, MISSING 1 + 1 (vault--1 a) |
| invariance P (88755e1c) | FAIL, request-caused | DIFF 1,214 (1,213 gene notes, Genes by col 1): every differing line checked: 1,211 `token_id:` lines and 2,424 table rows differ only by the token id (vault--1 b); 12 tie-member rows (vault--1 c) |
| invariance D (88755e1c) | PASS | SAME 4,229, DIFF 0, OPTION 35 (the Vehicle: lines, run_id, stamp options), CERTIFIED 31, EXCLUDED_LABEL 9 |
| invariance S (88755e1c) | PASS | SAME 4,263, DIFF 0, CERTIFIED 31 |
| invariance X (88755e1c) | PASS | numeric stages SAME 2,066, DIFF 0, OPTION 1; vault (with reference, xref) checked by schema_complete only (5.7): LEGACY 1 (validate legacy), no vault problem |
| invariance chunks:min (88755e1c) | PASS | SAME 4,263, DIFF 0 |
| invariance chunks:7 (88755e1c) | PASS | SAME 4,263, DIFF 0 |
| invariance K:options (88755e1c) | FAIL, request-caused | SAME 4,399, DIFF 20: manifest run_id (surfaces.run_id hashes the plate labels of --exclude-plates: vault--5), 18 line notes (vault--1 a), M28.canvas (vault--1 d); RULE 1,428, MISSING 1 + 1 (vault--1 a) |
| inert blank (61275146) | PASS | DIFF 0, EXCLUDED_FLAG 462 (changed 227) |
| inert random:1 (61275146) | PASS | DIFF 0, EXCLUDED_FLAG 489 (changed 318) |
| inert extreme (61275146) | PASS | DIFF 0, EXCLUDED_FLAG 465 (changed 241) |
| inert min_cells (88755e1c) | PASS | min-cells 1 and 100000: DIFF 0, OPTION 4 each (Home option lines, run_id), EXCLUDED_FLAG 424 (changed 11) |
| inert blank:options (88755e1c; --with-suite-lists --with-tahoe-de --exclude-plates) | PASS | DIFF 0, EXCLUDED_FLAG 492 (changed 247) |
| inert random:1:options (88755e1c) | PASS | DIFF 0, EXCLUDED_FLAG 522 (changed 340) |
| inert extreme:options (88755e1c) | PASS | DIFF 0, EXCLUDED_FLAG 494 (changed 249) |
| test_scale --stages vault --genes 6122 (61275146; W/scale6k) | memory FAIL with the delivered need of that head; PASS with the need of c9d0e1e4 | generator PASS (peak 1.018 GB, need 1.390); vault: peak 1.044 GB, need 0.389 GB then (rule 0.528), disk 0.230 GB against 0.235 GB PASS, 95.1 min; the extra memory is comparisons_view (one call holds 0.57 GB at G 6,128, 0.21 GB at G 1,222): need() now counts it (0.949 GB at G 6,128: rule 1.144 PASS; 0.567 GB at the fixture where the stage peaks at 0.464 GB); d5 LEGACY (validate legacy) |
| test_scale at 62,713 (contract 9 item 6) | FAIL (review V-3) | not passed: (1) the comparisons section of each gene note through `comparisons_view.dossier_section` (whole-file reads per call; review probe: +0.586 GB and 0.65 s per call at G 6,128, about 8.3 GB and 10.7 s at real width, about 187 h for 62,713 notes; need() at REAL_DIMS 9.11 GB): request vault--3 (b) to comparisons, which the vault uses per block once it exists (`GeneNotes._comparisons`, need term 0.02 GB); (2) this machine: the test's precheck asks 35 GB free disk, 14 GB free (the G 6,128 run's output was 2.7 GB). The land step does not count item 6 met until the run passes |


### need() at REAL_DIMS and measured times

| unit | need at REAL_DIMS | fixture (G 1,222, D 283): need / measured | G 6,128: need / measured |
|---|---|---|---|
| memory | 9.11 GB after the fix step (9.02 before): 0.77 GB of the stage's own holds (registry record keys of the Flags lookups 0.10 since the fix step, interpreter 0.25, shown partner pairs of gene_pairs 0.15, one plate's W2 and W1 rows 0.10, gene_dd block 0.035, ...) and 8.35 GB for one comparisons section through comparisons_view (whole-table reads per note; 0.02 GB once vault--3 b is applied) | 0.567 GB / 0.464 GB peak (vault stage alone, `TAHOEMAP_TEST_CHUNKS=min`) | 0.949 GB / 1.044 GB peak |
| disk | 2.81 GB after the fix step (vault/Genes 2.76: 62,713 notes x 44 kB; drugs 0.019; modules 0.012; manifest 0.010; indexes 0.007; paths 0.003); 2.43 GB before | fix step: 59.75 MB / 59.15 MB written (before: 52.17 / 52.01 MB) | 0.235 GB / 0.230 GB (before the fix step) |
| temporaries | `tmp:vault.old` = the previous vault/ folder until the swap (0 on a first run) | 52 MB on a rerun / not polled | 0 / 0 |
| time | gene note 0.06 s plus its comparisons section (0.15 s at G 1,222, 1.03 s at G 6,128: vault--3 b); drug note 0.55 s | 5-8 min on the loaded machine (load 10-23) | 95 min |

Constants of `need()` measured on the fixture (means rounded up to 1,000 B; fix step values): `B_GENE` 44,000 (mean
43,600 B with the twins and Flags columns of the fix step; 38,391 before; the spec's 12,000 assumed shorter tables),
`B_DRUG` 50,000 (49,503), `B_LINE` 25,000, `B_PLATE` 17,000, `B_MODULE` 8,000 (7,805; 4,621 before), Home 9,000,
canvases 1,000 + 160 B per member, indexes 55 B per row and file; comparisons_view: 0.15 GB + 300 B per level_pairs
row + 150 B per response / baseline test row (fit to the two widths above).

## 8. Requests filed

| file | to | what | status |
|---|---|---|---|
| `vault--1.md` | harness (`tests/compare_outputs.py`) | (a) placeholder values mapped through every label field of the entity and with a key suffix (line notes are titled by cell_name; clash suffixes); (b) token ids in Markdown columns `token_id` and lines `token_id: <n>` mapped in P; (c) rows of a table with a `gene_key_tie_group` column compared as a multiset per tie group | open |
| `vault--2.md` | contract (`tests/test_contract.py`) | `numeric_clean` leaves out the xref-marked spans of text files (source annotations quoted as stored, e.g. ChEMBL moa texts in X5) | open |
| `vault--3.md` | comparisons (`tahoemap/comparisons_view.py`) | (a) per C row a `Flags:` line with the registry ids at the row's position in its file (not a `flags` column; inert modes); (b) `dossier_sections(out, entity, keys, n)` reading each file once per block, text equal to `dossier_section` (the vault calls it per block when it exists; review V-3: contract 9 item 6); (c) the twins in the row text (`T_unscaled`, `T_uncorrected`, `r_unadjusted`, `r_resp_uncorrected`); extended in the fix step (review V-2, V-3) | open |
| `vault--4.md` | surfaces-base (`tests/test_surfaces_rules.py`) | `review_remainder_imports` checks that `tahoemap/review/` is absent once vault has landed | open |
| `vault--5.md` | surfaces-base (`tahoemap/surfaces.py`) | `surfaces.run_id` label-free for `--exclude-plates` (plate labels mapped to plate keys before hashing; invariance K:options) | open |
| `vault--6.md` | surfaces-base (`tahoemap/surfaces.py`) | (a) P6 rows: Flags with the registry ids at (dd, dd_b) in both orientations; (b) `_g8`: the gene-pair lookup at ("col", "gene_b") (its ("col", "col_b") matches no registry level); review V-2 | open |
| `vault--7.md` | surfaces-base (`tahoemap/surfaces.py`) | the twins of P4 / P5, L4 / L5 (drug_line_response), L6 (drug_line_top) and the drug row (tables/drugs) next to their values; review V-1 (`test_vault::twins_surfaces` FAILs until applied) | open |
| `vault--final.md` | vault (round 9) | delete `vault.DEPRECATED` and `__getattr__` with their neutral values | open |
| `docs--2.md` (received) | vault | vault.py names no review document or command | applied in obj/vault |

## 9. Deviations from the spec, with the reason

- Gene note titles: symbol, else `col <col>` (3.4 says label, else symbol, else col). The tables label of a token without
  a symbol is `token <token_id>`, built from the token id, which variant P permutes; the key form keeps the file name
  label-free. Every member of a title clash still gets ` (col <col>)` (`names`).
- Title uniqueness is checked over the whole vault, not per folder: Obsidian resolves `[[title]]` by file name over
  the vault, so two equal titles in two folders would make links ambiguous (a superset of the 3.4 rule).
- A single token with zero reads and gene_key_tie_size 1 gets its own note (3.2 lists notes for reads_total > 0 only;
  R17 requires every token reachable). The fixture's 7 zero-read tokens form one tie group (T1215).
- Plate grid cells print `dd <dd>` (and `(v)`), not the drug label cut to 10 characters (VAULT-150 kept the cut
  names): a cut label is not a whole label, so the comparison of variants cannot map it (A1); the full labels are in
  the note's well table.
- Partners (G8) are listed in two tables by the sign of cos (VAULT-100: headings by the sign of cos within the rank
  order), each the first `vault_n_partners` with k of N; N = the token's stored rows of that sign (the space part's N;
  of_n and relations_top are in the note).
- Tie-group notes: the frontmatter describes the group (col of the first member, n_members, flag counts summed over the
  members) and G1 is replaced by the member table; X1-X3 list the rows of every member (3.2 says "the sections 3.3 of
  the first member": the identity rows of one member would follow token_id order inside the group, which P permutes).
- Two display parameters added: `vault_n_components` (5, L7) and `vault_n_comparisons` (15, C); the drug note's P3
  uses `vault_n_mod_drugs`.
- `vault.DEPRECATED` serves ten names that only retired legacy test blocks read (section 6): `imports_resolve` checks
  attribute uses through a module alias without the retire rule.
- Flags (R5) shown in three marked forms, so that both the inert modes and the cross-reference rule of the variants
  find them: ids of the numeric stages in the `Flags` column and `Flags:` legend lines; ids of flags computed from
  cross-references (stages reference and xref, sources xref:* and suite_list:*; e.g. the published S / G2M list rule
  matched by symbol, which changes in R) on one `Cross-reference flags: row <n>: ids` line under each table and one
  `Cross-reference flags legend:` line, and in the frontmatter `xref_flags:`, inside both the flag and the xref marks;
  columns with a flag role in their FileSpec (e.g. `n_sig_dd_flagged`, `expressed`, `lines_shared`) headed
  `Flags <name>` (the inert modes leave out flag-derived numbers, contract 5.3).
- Key cells are `<key> [[<note>]]` (no `[[note|key]]` alias) and a `|` inside a value is written `&#124;`:
  compare_outputs splits a Markdown row at every `|`, so an escaped alias pipe moved the cells of the row.
- The stage info leaves out `bytes_total` (3.2 lists it): the bytes follow the flag text, so the stamp's info.* unit
  (a statistic) would differ in the inert modes; the manifest holds every file's bytes (role run_fact).

- Fix step (review): a token without rows in a file that exists gets its section with the file's header and the k-of-N
  line `all 0` plus a note naming the file (V-4; R10 keeps `0 of 0 rows: <stage> not run` for an absent file only).
- Fix step (review V-5): the columns a vault table shows that its FileSpec declares are the required columns of
  `surfaces.check_inputs` (R10 names "a missing required column" without a list; a shown column the FileSpec does
  not declare is shown when present).
- Fix step (review V-6): the titles of Home, How to read this vault and every index note are reserved: an entity with
  such a title gets its key suffix (3.4 lists the clash rule for entities only); the clash record names a reserved
  note `note:<slug>`.
- Fix step (review V-1): R9 "twin in the next column" holds for each value with one twin; a value with two twins
  (`best_up_z`: `best_up_z_unscaled` at the same dd, `best_up_unscaled_z` the best over the uncorrected values with
  its own dd and tie count) has the second twin's block right after the first twin.

## 10. Known limits

- The comparisons section (C) of each gene note costs 0.15-0.19 s on the fixture through `CV.dossier_section`, which
  reads whole comparisons files per call; at 62,713 tokens with the real comparisons files this dominates the stage
  (about 10.7 s and 8.3 GB per note: request vault--3 (b); contract 9 item 6 FAIL until then); the rest of a gene
  note costs 0.06 s.
- Drug and line notes: P6 rows show no Flags (vault--6), the surfaces sections P4 / P5, L4-L6 and the drug row miss
  twins (vault--7), C rows show no ids and some twins (vault--3 (a), (c)); `test_vault::twins_surfaces` FAILs until
  vault--7 is applied.
- Until validate-genotype lands, X4, X8-X11 print `0 of 0 rows: validate not converted` and the line suite blocks
  (VAULT-08, -115, -121, -167) and module x organ rows (VAULT-117) are absent; the vault uses that package's surface
  part from the round-6 amendment step on without a change of vault.py.
- Line notes keep the title cell_name: their files are MISSING in variants R, N and K until harness applies vault--1.


## 11. Review responses (plan/reviews/vault.md, fix step)

| finding | response | evidence |
|---|---|---|
| V-1 blocker: twins not shown in G5 and G6 | fixed (vault tables); request vault--7 for the surfaces sections of drug and line notes, vault--3 (c) for the C text | G5 adds `n_dd_*_unscaled` next to their values, `best_*_unscaled_dd / _n_tied / _z`, `response_sd_W0`; G6 adds `pooled_lfc_W0`, `pooled_z_unscaled`, `n_cells_passing_unscaled`; G3 / G4 `n_lines_*_unscaled` next; glance and predicted z rows `z_unscaled` (`lfc_W0`); X3 `_W0` next. `test_vault::twins` generic over every table of gene, tie-group, module and plate notes (FileSpec `twin_of`): FAIL 21,449 on the delivered output, PASS after (26,846 tables, 49,849 values); `twins_surfaces` FAIL (29 pairs, request vault--7) |
| V-2 blocker: flag ids not shown on rows that carry them | fixed (vault tables); requests vault--6 (P6, surfaces `_g8`), vault--3 (a) (C rows) | Flags on G6 ((dd, col), (dd, line), (line, col), (col, dd, line)), predicted z ((dd, col)), member lists (nodes ids + (col)), pooled z lists ((dd)), glance rows; G8 pairs now looked up at ("col", "gene_b") in both orientations (the delivered lookup at ("col", "col_b") matched no registry level: CASP1, HSPA1A, HSPA1B pair ids were hidden). New `test_vault::row_flags`: each shown row's Flags + cross-reference entry = stored ids + registry ids at its keys; FAIL 8,957 on the delivered output, PASS after (152,584 rows, 132,706 ids) |
| V-3 major: the stage cannot run at real size | accepted: request vault--3 (b) to comparisons (the root is `comparisons_view.dossier_section`); contract 9 item 6 listed FAIL (section 7) | reproduced with the review's probe: +0.247 GB, 0.19 s per call at G 1,222; need() at REAL_DIMS 9.11 GB (8.35 comparisons term); the vault already calls `dossier_sections` per block when it exists (term 0.02 GB). test_scale at 62,713 also needs 35 GB free disk (14 GB free here) |
| V-4 minor: "tables not run" printed when tables ran | fixed | `_Block`: a token without rows in a present file gets `all 0` with the file named; `test_vault::not_run_lines`: FAIL 818 on the delivered output, PASS after (0 such lines; 409 G6 sections `all 0`) |
| V-5 minor: R10 not applied to the vault's own reads | fixed | `check_columns` / `read_checked` on every table the vault reads itself (FileSpec-declared shown columns required), JSON through `read_json_strict` / `_info`; `test_vault::r10_columns` PASS (gene_dd without lfc_W0 stops with the R10 text; an unreadable parts file raises) |
| V-6 minor: a label can stop the stage; index titles outside the clash rule | fixed | `reserved_titles` in `assign_names` (never suffixed; clashing entities get their key suffix); `test_vault::names` PASS (drug `Home` -> `Home (drug 1)`, line `Plates` -> `Plates (line 2)`, reserved titles unchanged, stage not stopped) |
