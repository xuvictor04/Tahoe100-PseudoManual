# 90 - Critique revision: findings and contract changes applied

One line per critique finding (`critique/completeness.md`, `critique/feasibility.md`, `critique/objectivity.md`) and
per contract change the area specs asked for. Status `applied` means the text named under "where" now holds the
change; no item was rejected (none conflicts with the user's requests or the decisions of `plan/brief.md` section 1).
"C<n>" is a section of `01-contract.md`; other places are `<area file> <section>`.

## Findings (40)

| id | status | where | what |
|---|---|---|---|
| COMPLETENESS-1 | applied | 70 6.1, 6.3 (`x`, `p`), 6.4, 6.7, 8.1; 80 13.3 | x part gains `lfc_W0`, `lfc_raw`, per-well `w1`, `w1_raw`, `w2`, `position_effect`, `z_well`, `z_well_unscaled`, `position_n_donors_used`, `counts`, `plate_base`, `plate_offset`, line centre / scale; p part gains `lfc_raw`, unscaled q, `call_unscaled`, p values, `poseff`; gene page tab "Wells"; bytes (+10.4 GB estimate, +17.3 GB bound) and memory (0.96 GB) in need(); test `test_explorer_rules::x_part_units` |
| COMPLETENESS-2 | applied | 70 R19, 6.2, 6.3, 6.4, 6.7, 8.1 | parts `ddrow`, `ddpairs`, `wrows`, `wpairs`, the `l` well x line arrays, kinds `xu` and `xv`, `xg` / `xm` / `xd` additions, meta `embed.js` and `fdr.js`; `files.js` reason rule; rule R19; test `test_explorer_rules::units_reachable` |
| COMPLETENESS-3 | applied | 70 2.2-2.4 (X9, X10, X11), 1.2, 3.1, 3.2, 6.3, 6.4, 8.1, 13.1, 14.9; 60 9.3 | dossier / vault sections X9 (genotype definitions and units of a line), X10 (organ tables), X11 (arm tokens x lists); explorer `xu` and the gene-page "Genotype units" block; the 18 distinct ids the finding names listed in 70 14.9 as "(disposed in 60-validate-genotype 11; designed here in <section>)"; tests `test_vault::genotype_units_block`, `test_explorer_rules::genotype_parts`, `test_explorer_app::browser_units` |
| COMPLETENESS-4 | applied | 30 3.1; 10 3.12; 50 4.2.3, 4.3, 4.4, 8.6; 60 9.1, 9.2; 70 13.1 | `relations.pair_cos`, `relations.fdr_at` (test `pair_equals_table`); `atlas_core.token_set_need` (test `token_set_need_bound`); `xref/effects/cc_pred_W0.npy` (283,956,364 B, test `test_xref::cc_pred_w0`); request rows marked "STATUS: applied (spec input)" |
| COMPLETENESS-5 | applied | 10 9; 80 12.2, 11.3 | core analysis text gains replicate agreement, well context, position check, keys (and uncorrected abundance z); effects rows of the inventory; `test_docs::analysis_inventory` checks every build / effects / tensor Param is named |
| COMPLETENESS-6 | applied | C2.2, C7.3 (contract part); 10 2.3 item 2a; 80 18.4 (HD-C12) | FileSpecs for `hf/metadata/*.parquet` (`Col("*")`, `when="stream"`), `atlas/reused_from.json`, `.not_tahoe_input`, `run.log`, `console.log`, `.job.pid`, `.pipeline.lock`; `RUN_REPORT.md` dropped |
| COMPLETENESS-7 | applied | 50 2.5, 4.3; 60 3.7 | `cols_matched_by`, `n_low_gene_record_by_type`, `n_other_gene_record_by_type` declared `list<int32>` (no new dtype) |
| COMPLETENESS-8 | applied | C5.1, C5.6.4; 60 10 (CV5) | `FileSpec.text_label_rules: tuple[str, ...] = ()` (LabelRule names, text kinds; checked by `test_contract.schema`) |
| COMPLETENESS-9 | applied | 60 9.3, 11.7 (REVIEW-DATA-DOCS-58, -77, -115, -119, -120) | the numeric dossier moves to `tahoemap/surfaces.py`; its genotype text is shown as X8 / X9 after the numbers through `surface_parts/validate_genotype.py` |
| COMPLETENESS-10 | applied | C8.1 step 1; 40 11 (REVIEW-DATA-DOCS-200) | a package's spec input includes every disposition naming it in any area file (copied by the split step); REVIEW-DATA-DOCS-200 moved to package docs |
| FEASIBILITY-1 | applied | C7.2 (`imports_resolve`); 70 0.1, 2.6 | an unresolved function-level import in legacy code is LEGACY outside integration mode; `review/tools.py:701` reported LEGACY until vault deletes it; `review_remainder_imports` checks it |
| FEASIBILITY-2 | applied | C7.2; 40 6.2, 9.3; 70 9, 13.1, 14 (DIRECTION entry) | `test_comparisons.legacy_imports` imports `direction*` through `importlib` only before explorer-data lands, else SKIP; request `explorer-export--1` deleted; imports in retired legacy test blocks are RETIRED |
| FEASIBILITY-3 | applied | C6.2, C7.3; 70 0.1, 1.2, 3.1; 20 11; 30 11; 50 0.1, 8.7; 60 0.1, 8.1, 9.3 | converted dossier readers move to `tahoemap/surface_parts/<pkg>.py` owned by each source package (tables G2-G6, D1-D2, P4-P5, P7, L1-L6; space G7-G10, P3, P6, L7; reference X1; xref X2, X3, X5-X7; validate-genotype X4, X8-X11), each with `dossier_sections`; vault reads validation and genotype files through them from its round-6 amendment |
| FEASIBILITY-4 | applied | C8.2; 80 0.3, 1.2, 8.1, 9.3 | one work folder per worktree (`default_workdir`), machine-wide `heavy_lock` for real-width runs, `--memory-gb` from `TAHOEMAP_TEST_MEMORY_GB` (default 6); rules in `docs/testing.md` |
| FEASIBILITY-5 | applied | C2.8, C3.1.1 (`SWAP_STAGES`); 10 11 (11.8); 70 R14, 3.5, 4.4, 6.7; 80 13.3 | peak formula `max_k (sum_{j<=k} d_j + tmp_k)`; swap stages keep previous outputs with `tmp:<folder>.old`; first-run preflight recomputed (192.4 GB with the COMPLETENESS-1/-2 explorer; graph bound 198.9 GB; `--line-dd` 207.6 GB) and the rerun note (+35.4 GB old explorer) |
| FEASIBILITY-6 | applied | C3.1.5; 30 11 (CS2); 40 3.2 | `disk_bytes` holds the estimate, `disk_bound` the bound of the same key; the preflight refuses on estimates and warns on bounds |
| FEASIBILITY-7 | applied | C2.6, C2.8; 10 11 (11.8); 80 13.2 | cli removes files of a stage folder that no FileSpec matches before `run_stage` and records them in `info.removed_unmatched`; `status` lists them; `test_upgrade` step 4 checks none remain |
| FEASIBILITY-8 | applied | C3.7; 50 2.6, 6.3, 10.1 | `LEGACY_WRITERS` exempts `reference._write_legacy_drug_files` from `deprecated_unused`; reference added to the importers of `assign_classes`; test `test_reference::legacy_writers` |
| FEASIBILITY-9 | applied | C6.3; 10 3.12, 11; 30 3.1, 7, 8.1, 11; 40 9.3; 50 4.3, 8.6; 60 9.2; 70 13.1 | requests to packages that have not started are folded into the target spec and marked "STATUS: applied (spec input)": `xref--1`, `validate-genotype--1`, `lookups--1`, `validate-genotype--4`, `map--1`, `vault--1`, `core--1`, `comparisons--1`; `comparisons--3` and `reference--3` deleted as duplicates |
| FEASIBILITY-10 | applied | C7.1, C7.3, C7.4; 70 title, 0, 0.1, 6, 8.1, 8.2, 10, 12.1, 12.2, 14; headings in 20, 40, 60, 80 | explorer-export split into explorer-data (lands first) and explorer-app; 244 disposition headings relabelled by the file the finding cites (explorer-data 134, explorer-app 110) |
| FEASIBILITY-11 | applied | 70 8.2 | explorer acceptance runs `test_scale --stages explorer --genes 62713 --zero-read-tokens 200 --low-read-tokens 200`, default and `--line-dd`; the 2,000-token cut and extrapolation removed |
| FEASIBILITY-12 | applied | C1.10 | timing of `test_contract.deleted` stated per owner's land; vault owns the removal of `tahoemap/review/` |
| FEASIBILITY-13 | applied | C1.3 | `xref_writes` excludes the OUT-top run_fact files and compares `run_options.json` by content |
| FEASIBILITY-14 | applied | 70 R14, 3.6 | folder swap with fallback to the in-place update when the first rename raises `OSError` (`swap_fallback_errors`); 3.6 describes the fallback only |
| FEASIBILITY-15 | applied | C4.6; 80 6 step 6 | random mode draws float32 per block of at most `2**24` positions, sparse levels over `evaluated` only; random inert runs at fixture width only |
| OBJECTIVITY-1 | applied | C3.3.8, C5.7 (row R); 80 2.7 (control 17), 3.2, 3.3 | `cell_line_id` and `cellosaurus_id` are one label written to `cell_line_id` and `Cell_ID_Cellosaur`; `relabel_maps` asserts equal maps; negative control with the join broken |
| OBJECTIVITY-2 | applied | C2.5, C5.1, C5.3, C5.6.3, C5.6.4, C5.7 (row D); 10 3.10; 70 R16, 8.2; 80 2.7 (controls 19-20), 6, 18.4 (HD-C4) | role `option_record` (`Col.option`), status OPTION in D and inert `min_cells`; `Vehicle:` line / `tm-option` element as `option_text_marks`; 8.2 expects the `Vehicle:` line OPTION in D |
| OBJECTIVITY-3 | applied | C5.8; 70 R5, 3.2, 4.2 (`stamp.thresholds`), 6.3 (`flags.js`); 80 2.7 (control 18), 6 | README thresholds section `## Flag thresholds in effect` with header `| Flags: flag id | threshold | value | option |` as `flag_text_marks`; legend lines start `Flags:`; map stamp thresholds and explorer `flags.js` role `flag_record` |
| OBJECTIVITY-4 | applied | C5.1 (`Col.option = "*"`), C5.3, C5.6.3; 70 R13, 3.2, 14.8 (SURFACES-N12) | `run_id` role `option_record` (SAME in R, N, K, P, S, chunks; OPTION in D and inert `min_cells`); manifest `bytes`, `sha256` run_fact; manifest `path` label with `label_field = "*"` |
| OBJECTIVITY-5 | applied | C1.4, C4.2, C5.7, C9; 80 0.3, 5.1, 5.2 step 4a, 6 step 5, 13.1 | inert option base (`OPTION_BASE`: `--with-suite-lists --with-tahoe-de --exclude-plates <plate 0>`) with modes blank, random:1, extreme; invariance variant `K:options`; both required from xref on |
| OBJECTIVITY-6 | applied | C1.8 (`TWIN_NAMES`) | table of every corrected unit and its twin name, including `zA_uncorrected` and `DD_Az_uncorrected` |
| OBJECTIVITY-7 | applied | C1.6, C3.1.1, C6.1 (`SOURCE_IDENTIFIERS`); 80 11.3 | identifier spans skipped before matching; `BANNED_WORDS` gains `presum\w*`, `wild[- ]type`, `knock-?out`, `raised by`, `lowered by`; `test_contract.identifiers` |
| OBJECTIVITY-8 | applied | C7.2 exception (a); 20 6.2, 6.4, 11 (C2); 30 3.5.1 | legacy `pattern_up` / `pattern_down` role flag with value ""; `evidence` holds "half_rule_code <code>" or "" |
| OBJECTIVITY-9 | applied | 80 11.1, 11.2 (`gen:physics`), 11.3 (`physics_generated`), 19.2 (REVIEW-DATA-DOCS-161) | `docs/DESIGN-physics.md` generated from 70-surfaces 4.3 (tabs, forces, parameters, sign switch rule); no copied text; checks for deleted features and `%` numbers |
| OBJECTIVITY-10 | applied | 80 12.3 | rows rewritten: "expression values that co-vary with the well's cell number (no term for it in the model)"; "variance of a line beyond its per-line scale" |
| OBJECTIVITY-11 | applied | C1.8; 10 3.7, 3.10, 9; 20 2.5 | `zA_uncorrected` and `DD_Az_uncorrected` written; `abundance_z_uncorrected` from `DD_Az_uncorrected` |
| OBJECTIVITY-12 | applied | C3.2 (`flags.mask` / `flags.write` with `evaluated`), C4.4, C4.6; 30 11 (CS6) | sparse levels store and draw over the evaluated positions only |
| OBJECTIVITY-13 | applied | C1.4, C4.7 | `ft_scan` covers mask reads; reads restricted to FLAG_FUNCTIONS and FLAG_UNIT_WRITERS; surface modules exempt; LEGACY_MODULES scanned as legacy |
| OBJECTIVITY-14 | applied | C2.7; 10 3.1, 3.10, 11 | `complete.json` uses `exclude_plates` and holds no `unreliable_plates` key; the `--unreliable-plates` alias is deleted by `contract--final` |
| OBJECTIVITY-15 | applied | C4.2 (`suite_list:name_rules`); 50 1.2, 1.3, 2.5, 5.1, 5.3, 5.6, 7.2, 10.2, 12.3, 14 (CORE-35, SPACE-29, -38, -74, VALIDATE-REFERENCE-55, VAULT-120, MAP-42, REVIEW-DATA-DOCS-98); 60 2.12; 70 2.2 (X2); 80 15 | pseudogene rule 2, read-through rule, drug-pair name columns, `same_molecule` code 1 and the three name-rule flags move behind `--with-suite-lists` (files `suite_name_rule_gene_pairs.parquet`, `suite_drug_pairs.parquet`); `reference/sources.json["suite_rules"]` lists the default-on matching rules; defaults line in 80 15 |

## Contract changes asked by the area specs (59)

| id | status | where | what |
|---|---|---|---|
| core-11.1 | applied | C5.1, C5.6.2 step 1 | `FileSpec.certified_by` and status CERTIFIED |
| core-11.2 | applied | C3.1.6 | `common.open_array(..., blocks=True)` and `BlockWriter` (request `core--1` folded in) |
| core-11.3 | applied | C5.1, C5.2 | `Col.dtype = "option:<dest>"` |
| core-11.4 | applied | C5.1, C5.6.2 step 3 | `Col.label_field = "*"` and status EXCLUDED_LABEL |
| core-11.5 | applied | C2.5, C2.6, C3.1.7 | build record `inputs.build` in every later stamp; printed by `status` |
| core-11.6 | applied | C5.1, C5.4 | `Axis.size = ""` |
| core-11.7 | applied | C5.1 | negated `FileSpec.when` (`"!no_well_tensor"`) |
| core-11.8 | applied | C2.8, C3.6 | cli removes previous outputs before `run_stage`; exceptions `SWAP_STAGES`, the reference cache, xref parts not run, `RESUMABLE` stages; unmatched files removed and recorded |
| core-11.9 | applied | C7.3 (harness spec input); 80 18.2 | test_windows FileInUse text, the core plant plug-in, build measured with one worker |
| core-11.10 | applied | C2.3 | `STAGE_READS["effects"]` gains the cell-line label columns |
| core-11.11 | applied | C3.6 | no process-wide warnings filter in cli |
| tables-C1 | applied | C3.5, C3.7, C4.7, C5.9, C6.1, C7.3 | `tahoemap/tables_legacy.py` in `LEGACY_MODULES`, legacy scanning, deletion at integration |
| tables-C2 | applied | C7.2 exception (a) | legacy units that would break A1, A2 or A5 are not written; flag consequences keep the name with the flag-free meaning |
| tables-C3 | applied | C3.3.8, C5.3, C5.6.2 step 3 | labels mapped in every unit with `label_field`; line labels `cell_name`, `depmap_id`, `cellosaurus_id` (one label with `cell_line_id`) |
| tables-C4 | applied | C3.2 (`read_set`), C4.4 | key columns of two-axis flag records (`dd`, `dd_b`; `plate`, `plate_b`) |
| tables-C5 | applied | C3.7, C7.2 | `__getattr__` + `DEPRECATED` accepted by `imports_resolve` |
| tables-C6 | applied | C5.6.2 step 4 | `list<int32>` key_ref columns mapped element by element |
| space-CS1 | applied | C6.1, C7.3 | `tahoemap/space_legacy.py` in `LEGACY_MODULES` |
| space-CS2 | applied | C2.8, C3.1.5 | `Need.disk_bound` (estimate in `disk_bytes`, bound in `disk_bound`; FEASIBILITY-6) |
| space-CS3 | applied | C3.3.4 | `keys.tie_rep` for every entity with a tie column; identity otherwise |
| space-CS4 | applied | C3.1.3, C5.2 | `dims_of` takes K from `embed/info.json`; axes of size "" checked between files |
| space-CS5 | applied | C5.6.2 step 6 | rows of one tie group compared as multisets after `tie_rep` |
| space-CS6 | applied | C3.2, C4.4, C4.6 | sparse (gene, gene_b) flag records with `evaluated` (OBJECTIVITY-12) |
| space-CS7 | applied | C1.6 | `numeric_clean` skips `DEPRECATED` keys (identifier spans) |
| comparisons-C1 | applied | C3.2, C3.4, C4.4, C5.1 | axis sizes `"rows:<table>"` and `"json:<file>:<key>"`, `schema.axis_size`, dense mask length |
| comparisons-C2 | applied | C3.6 | `cli.HARDLINK_DIRS` from the numeric stages of `active_stages()` (request `comparisons--1` folded in) |
| RX-C1 | applied | C4.2, C7.3 | reference owns `data/flags/reference.json`, `docs/flags/reference.md`; flag source `xref:reference` |
| RX-C2 | applied | C3.5, C3.7, C6.1, C7.3 | `tahoemap/mechanisms_legacy.py` in `LEGACY_MODULES` of the xref part |
| RX-C3 | applied | C1.6, C6.1 | identifier spans skipped before `BANNED_WORDS`; `SOURCE_IDENTIFIERS`; `test_contract.identifiers` |
| RX-C4 | applied | C5.1, C5.6.2 step 7 | `FileSpec.row_rule` (row presence differences RULE in N, K; XREF_LABEL in R) |
| RX-C5 | applied | C5.6.2 | xref columns with an `entity` mapped through the key map and `keys.tie_rep`, lists as sorted sets |
| RX-C6 | applied | C5.1, C5.2 | `Col("*")` verbatim copies of source tables (presence and row count checked) |
| RX-C7 | applied | C3.2, C4.4 | flags of stage xref under `xref/<part>/flags/` |
| RX-C8 | applied | C2.8 | `cache:<file>` disk keys checked against the cache folder's free disk |
| RX-C9 | applied | C5.1 | `KINDS` gains `"bin"` |
| RX-C10 | applied | C2.3 | `STAGE_READS["reference"]` adds `atlas/file_index.json` |
| CV1 | applied | C5.6.3, C5.7 (row R) | variant R compares validate's xref-role units as SAME or XREF_LABEL |
| CV2 | applied | C3.3.4 | `tie_rep` identity for `vlist`, `vclass`, `geno_unit`, `organ`; smallest `geno_def` of its `def_tie` group |
| CV3 | applied | C7.2 | legacy units with the e1e107c header and zero rows ("header only") |
| CV4 | applied | C5.1, C5.6.3 | `Col.label_rule` accepts a tuple of rule names of one family |
| CV5 | applied | C5.1, C5.6.4 | `text_label_rules`: spans inside `xref_text_marks` are RULE in N and K (COMPLETENESS-8) |
| S1 | applied | C3.1.6 | `common.safe_filename(name, max_len=80)` and `common.unique_names(titles, keys)` |
| S2 | applied | C5.6.4 | compare rules for the surface kinds md, canvas, html, js parts, tsf; a surface file without one is a FAIL |
| S3 | applied | C5.1, C5.9 | `Param.kind = "display"` for display parameters of non-stage modules |
| S4 | applied | C3.6 | cli's explorer stale check reads `surfaces.run_id` through `explorer.run_id` |
| S5 | applied | C10 (CORE-134), C11 | `lookups_write_nothing` covers `dossier` with every KIND and `--json`, on a read-only copy of OUT |
| S6 | applied | C2.7, C5.1 | `Option.commands`: one option record for several commands (`--json`) |
| HD-C1 | applied | C7.3 | harness owns `tests/test_harness.py`, `tests/retire/blocks.tsv`, `tests/requirements-test.txt` |
| HD-C2 | applied | C7.3 | docs owns `docs/surfaces.md`, `docs/files.md`; `docs/DESIGN-physics.md` generated |
| HD-C3 | applied | C5.6.1 | `compare(..., specs=, inner_specs=)`, `Report.flag_units_changed`, `Report.legacy_stages`, `compare_text` |
| HD-C4 | applied (in part) | C2.5, C5.3, C5.6.3; 80 6, 18.4 | `flags_mode.*` role flag as asked; `options.min_cells` and `run_options.json` `min_cells` are role `option_record` (dest `min_cells`) instead of flag, per OBJECTIVITY-2: OPTION in inert `min_cells`, compared elsewhere |
| HD-C5 | applied | C6.2, C8.6 | platform-conditional SKIP with `TEST["platform"]` |
| HD-C6 | applied | C7.3, C8.6 | `tests/retire/blocks.tsv` inventory and retire-entry matching |
| HD-C7 | applied | C8.5 | generated docs blocks regenerated in the land and amendment steps; `test_docs::generated_current` |
| HD-C8 | applied | C7.3 | `tahoe update` pulls only when the remote delivery reads `STATUS: PASS`; `--force` |
| HD-C9 | applied | C2.6 | `status` lists leftover folders and unmatched files per stage folder |
| HD-C10 | applied | C8.6 | round-1 SKIP of `test_invariance` / `test_inert` outside integration mode |
| HD-C11 | applied | C3.1.5 | `chunk_size` floor under `TAHOEMAP_TEST_CHUNKS=min` |
| HD-C12 | applied (replaced by the COMPLETENESS-6 list) | C2.2, C5.2, C7.3; 10 2.3; 80 18.4 | FileSpecs for the OUT-top files cli and the launcher write; `RUN_REPORT.md` dropped |

Rejected: none.
