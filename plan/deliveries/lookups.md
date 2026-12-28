# Delivery: lookups (round 7)

Branch `obj/lookups` from `finalized` f86fda9f (contract, harness, core, surfaces-base, tables, reference, space, docs,
comparisons, xref, validate-genotype and vault landed; map builds in parallel). The package converts the look-ups
(`tahoemap/query.py`, CONTRACT 2.0.0; 70-surfaces 5), adds its schema part, rules test and retire file. It owns no
stage. Every number below was measured with `TAHOEMAP_TEST_MEMORY_GB=6`, seed 0, from the worktree root, on the shared
4-CPU machine (load 12-15 while the comparisons ran); logs are in the work folder W (named in `plan/notes/lookups.md`)
under `logs/`, the comparison tools under `tools/`.

## 1. Files

Changed: `tahoemap/query.py` (rewritten: 3,557 lines at e1e107c, 1,474 now).
Created: `tahoemap/schema_parts/lookups.py`, `tests/test_lookups.py`, `tests/retire/lookups.txt`.
Deleted: none. This is the owned list of `plan/spec/packages.json` exactly.
Plan files: `plan/requests/lookups--2.md` .. `lookups--7.md`, `lookups--final.md` (lookups--1 is the spec input to
space, applied before round 1), this file, `plan/notes/lookups.md` (on finalized).

## 2. Design (70-surfaces 5) and where it is

| spec | done in | test (`tests/test_lookups.py` unless named) |
|---|---|---|
| 5.1 commands `gene`, `drug`, `line`, `pair`, `module`, `similar`, `signature`; `query.main(opts)` from cli `LOOKUPS`; exit 0 report, 1 no match or missing input, 2 several matches or usage | `query.main`, `run`, `COMMANDS`, `Stop` | `every_command` |
| 5.1 options: `--top N\|all` (default 15 for every list; CORE-128), `--wide` (no column left out, no text cut; implied when stdout is not a terminal), `--single-lines`, `--json` (surfaces-base's record) | `schema_parts/lookups.py` `OPTIONS`; `query._top`, `_sizes`, `run` | `top_all`, `json_output` |
| 5.1 output; a column left out for width is named under its table, a value and its twins kept or left out together (R9), a cut text ends `... (k of N characters)` | `query.render`, `_narrow` and `twin_units` (on a terminal without --wide), `surfaces.to_markdown` (pipe tables) | `columns_named_when_dropped` |
| 5.1 params `specific_min_cpm` 10.0 (a count in L2), `n_similar` 10, `sig_null` 1000, `sig_clip` 10.0, `sig_show` 25, `sig_p` 0.01, `sig_lines_top` 5, `pair_min_n` 5; added display params `top_default` 15, `module0_shown` 60, `unknown_shown` 20, `cell_max` 40; read with `schema.param` | `schema_parts/lookups.py` `PARAMS`; `query.param` | `test_contract::one_definition`, `signatures` |
| 5.1 removed: `PAIR_Z`, `DEPLETE_Z`, `LINE_Z_FALLBACK`, `SHORT_POOLED`, `UNTRUSTED`, `SET_SOURCES`, `DMSO_MIN`, `N_DIRECTION`, `NOISE_RNA_RE` use, `_capped`, `cap_keep`, every alert / arrow / caveat text, the direction blocks | `query.py` rewritten | `no_banned_words`, `test_contract::ft_scan`, `deprecated_unused` |
| 5.2 gene: G1-G5, G7-G10, X1-X4, X11, C (surfaces.gene_sections, every list n = top); G6 only with `--single-lines` (an absent line `0 of 0 rows: shown with --single-lines` otherwise); the per-line cut of `tables/info.json` `line_z_threshold` under G3, G4, G5 (`per-line cut: not recorded (tables/info.json)` when absent); several tokens: every match (col, token_id, label, symbol, reads_total) k of N, exit 2 | `cmd_gene`, `_line_cut_note`, `resolve_one`, `_candidates_text` | `every_command`, `values_exact`, `caps` |
| 5.2 drug: D1, D2, per dose P1-P7 (+ lines by response_strength both ways with the beta definition, LOOKUPS-EXPLORER-48), X5-X7, the drugs with the same `salt_words_removed` (xref, LOOKUPS-EXPLORER-41), C per dose; `drug NAME CONC` and `drug dd:N` give one drug-dose | `cmd_drug`, `_with_dose_extras`, `_response_strength`, `_salt_forms` | `every_command`, `values_exact` |
| 5.2 line: L1-L7, X8, X9, X10L, C; an unknown line lists the lines by key (`20 of N`, all with --top all) and the close labels | `cmd_line`, `_no_match` | `every_command`, `line_sel_z` |
| 5.2 pair: the relations rows of (a, b) and (b, a) as stored; an unstored pair by `relations.pair_cos` and `relations._half_values` (cos, halves, fdr, same_sign_halves, half_rule_code), rank_among_a = 1 + tokens with a larger abs cos (n_tied), of_n; per-line Pearson r of DDL_lfc rows over every drug-dose with both values (n >= pair_min_n) and over embed's fit set, with the `_W0` twin; pooled r of DD_lfc the same way; drug-doses where both tokens have call != 0 with each token's gene_dd flag ids (not recomputed); X2; C = `comparisons_view.pair_rows` | `cmd_pair`, `_pair_rows`, `_computed_pair`, `_agreement`, `_shared_calls`, `_pair_xref`, `_pair_comparisons` | `pair_equals_relations` |
| 5.2 module: the modules row, members of each arm by member_order then col (k of the arm; module 0: 60 of N unless --top), module pooled z both ways (+ _unscaled), lines by module_line_spread, by mean abs module_line_z over every drug-dose and over embed's fit set (+ _unscaled), X4 | `cmd_module`, `_module_lines`, `_module_x4` | `ties`, `top_all` |
| 5.2 similar: P6 by stored rank for a drug-dose or each dose of a drug, n = n_similar unless --top; `embed not run` when absent; `stored order (no signature given)` when every cos_pooled is NaN | `cmd_similar` | `similar` |
| 5.3 signature: s = mean clipped z over the measured up tokens minus the down tokens; deciles of pooled_cpm (ties by col); pools without the query tokens; members drawn without replacement (per decile pool the positions of the smallest of uniform randoms, found by a partition: equal to the first columns of a stable argsort; no retry); seed `label_free_seed("query.signature", *sorted(U), -1, *sorted(W))`; null on one float32 clipped copy of the needed DD_z columns (read in blocks of rows, one memory map per block: `_array_part`), the null set members gathered one drug-dose row at a time; a set short of its query size (a decile pool smaller than its query tokens) gives a NaN null; p = (1 + nulls >= s) / (1 + finite nulls) for s > 0, <= for s < 0, NaN without a finite null; lists by (p, s, dd) both ways, first sig_show, k of N (computed on display: no file named, `--top all lists every row`), count of p <= sig_p; per row s, p, n_null_finite, n_up / n_down measured and called, each with its `_unscaled` twin (DD_z_unscaled with the same null sets, read after the first copy is freed; DD_call_unscaled); --lines: the score on DDL_z per line (s_line) and on DDL_z_unscaled (s_line_unscaled), first sig_lines_top per line both ways; no DD_z: `signature: needs atlas/effects/DD_z.npy (effects not run)`, exit 2 | `cmd_signature`, `deciles`, `null_sets`, `_smallest_k`, `null_scores`, `_finite_mean`, `p_values`, `_array_part`, `_signature_lines` | `signature_null`, `ties`, `computed_lists`, `peak_real_width` |
| 5.4 memory, time, Windows: one row group per partitioned table per entity (surfaces readers), maps closed (`surfaces.array_rows`), np.errstate local with NaN counts on the last line, console replacement count, EPIPE / EINVAL end quietly | `query._emit`, `NAN_COUNTS` | `peak_real_width`, `no_mmaps_open`, `console_replace`, `pipe_closed` |
| R1 cross-references last, every line of a block starting `Cross-reference: `, table headers `Xref`; R5 flags as ids (`Flags` column, `Flags:` legend: one line per id shown, the ids of comparisons rows and of cross-reference blocks included, printed after the comparisons); flag-role columns headed `Flags <name>` (their FileSpec role); R7 names by `surfaces.resolve`; R16 `Vehicle:` line; tie groups of tokens shown beside col (`gene_key_tie_group`) | `query._xref_text`, `_ids_beyond_legend`, `render`, `_flag_headers`, `_tie_groups`, `_vehicle_line` | `legend_complete`, `test_invariance --lookups`, `test_inert --lookups` (section 7) |
| R3 k of N names the file that holds all N rows; a list computed on display (pair per-line r, module mean abs z, signature lists and per-line scores) names none and says `--top all lists every row` | `query._computed` | `computed_lists`, `pipe_closed` |
| column definitions: one `Definitions:` line per column shown, from its FileSpec (LOOKUPS-EXPLORER-44) | `query._definitions` | `no_banned_words` |
| writes nothing (CORE-134) | `query.run` | `writes_nothing`, `test_contract::lookups_write_nothing` |

## 3. Audit items (77)

| item | disposition | how (query.py unless named) | test |
|---|---|---|---|
| CORE-128 | UNCAP | every list n = --top (default 15), --top all shows all, k of N on every list (`_sizes`, surfaces sections) | `top_all` |
| CORE-129 | NUMBERS-ONLY | query docstring and part help state definitions; the cli help lines are contract-owned: request lookups--4 | `no_banned_words` |
| LOOKUPS-EXPLORER-01 | NUMBERS-ONLY | module docstring: commands, sections, orders, caps, params by definition | `no_banned_words` |
| -02 | FIX | no `direction_view` import; comparisons through surfaces (`_c`, lazy `comparisons_view`) and `_pair_comparisons` | `every_command` |
| -05 | DELETE | no re-derived active set; `similar` without embed: `0 of 0 rows: embed not run` (surfaces `_run` P6) | `similar` |
| -06 | FIX | q printed from `log10_q*` (surfaces `_display_frame`, R8) | `values_exact` |
| -07 | FIX | `_narrow`: columns left out for width named `<d> of <c> columns left out for width: ...; --wide shows them` | `columns_named_when_dropped` |
| -08 | FIX | text cells over CELL_MAX cut with `... (k of N characters)`; --wide and non-terminal output cut nothing | `columns_named_when_dropped` |
| -09 | NUMBERS-ONLY | flags as ids, one legend of the registry rules with the thresholds in effect (surfaces `flag_legend`) | `no_banned_words` |
| -10 | NUMBERS-ONLY | `lfc_vs_dmso` and `lfc_vs_dmso_W0` under their names with their FileSpec definitions (`Definitions:`) | `values_exact` |
| -11, -12 | UNCAP | every list = `surfaces.cap(order, n)`; no `ok` argument, no `cap_keep` | `caps` |
| -13 | FIX | reads through `surfaces._table` / `check_inputs`: a missing column stops naming file and column | `test_surfaces_rules` (shared readers) |
| -14 | NUMBERS-ONLY | `_line_cut_note`: the cut from tables/info.json or `not recorded (tables/info.json)` | `every_command` |
| -15 | NUMBERS-ONLY | module arms as the modules row numbers (n_plus, n_minus, mean_cos_between_arms, arms_opposite) | `ties` |
| -18 | FIX | `_candidates_text`: every match with k of N, all with --top all, exit 2 | `every_command` |
| -19 | FIX | `_no_match`: lines by key `20 of N` (all with --top all) and close labels | `every_command` |
| -20 | KEEP | names resolved by `surfaces.resolve` (navigation) | `every_command` |
| -21 | XREF | partner rows numbers only (G8); STRING, groups in X2 after the numbers | `every_command` |
| -22 | NUMBERS-ONLY | no NOVEL / readthrough / evidence words; `half_rule_code`, `same_sign_halves`, `fdr`, flag ids | `no_banned_words` |
| -24 | UNCAP | G6 = drug_line_top rows by stored rank, first top, with `--single-lines` | `every_command` (`gene --single-lines`) |
| -25, -40, -53, -61 | DELETE | direction rows replaced by comparisons_view (C sections, `pair_rows`) | `every_command` |
| -26 | KEEP | absent comparisons: `0 of 0 rows: comparisons not run`; an unreadable file stops with its error | surfaces `_c` |
| -27 | NUMBERS-ONLY | X1 `hgnc_matched_by` as stored | surfaces X1 |
| -28 | XREF | G1 first; HGNC, UniProt text in X1 after the numbers | `every_command` |
| -29 | NUMBERS-ONLY | X3 prints corr_with_s, corr_with_g2m (+ _W0) for every gene, no cut | xref part X3 |
| -30 | NUMBERS-ONLY | module numbers only; labels and lists in X4 | `no_banned_words` |
| -31 | FIX | arm member lists `k of n_plus / n_minus` by member_order; --top all all | `top_all` |
| -32 | UNCAP | G3 / G4 first top by z over every drug-dose; G6 only with --single-lines | `caps` |
| -34 | NUMBERS-ONLY | counts: D2 wells and plates, the per-line cut with its source, the stored call | `every_command` |
| -35 | FIX | G5 by (n_dd_up + n_dd_down desc, line), ties ranked `4=` (the dossier's G5; deviation 9.1) | `ties` |
| -36 | UNCAP | every line by the declared order, k of L; no clean rows | `top_all` |
| -41 | XREF | `_salt_forms`: drugs with the same `salt_words_removed` (xref/crossref/drugs.parquet) after X5 | `every_command` |
| -42 | XREF | approval, ChEMBL, targets in X5 / X6; the comparison as xref flag ids | xref part X5 |
| -44 | NUMBERS-ONLY | `Definitions:` lines from the FileSpecs (cc_share included) | `every_command` |
| -45 | FIX | every order stable with the key last (`np.lexsort`, surfaces `ordered`) | `ties` |
| -46 | NUMBERS-ONLY | P6 rows: embed numbers and flag ids | `similar` |
| -47 | NUMBERS-ONLY | P5 `Lines, by abundance_z ascending`; `dl_abundance_z_le` by id with its threshold | `every_command` |
| -48 | FIX | `_response_strength`: lines by response_strength both ways, k of L, the beta definition | `every_command` |
| -49 | NUMBERS-ONLY | per-dose texts deleted; numbers and flag ids | `no_banned_words` |
| -52 | KEEP | `stored order (no signature given)` note when every cos_pooled of the drug-dose is NaN | `similar` |
| -54 | XREF | line genotype as recorded in X8 / X9 / X10L (validate-genotype part) | `every_command` |
| -55 | LABEL-FREE | no NOISE_RNA_RE; L2 every token by spec; specific_min_cpm as a count | `every_command` |
| -56, -57 | NUMBERS-ONLY | L3, P4 headings by definition | `no_banned_words` |
| -59 | TEST | stored pairs as read; unstored by relations' functions | `pair_equals_relations` |
| -60 | DELETE | `_gene_flags_at` gone; gene_dd flag_ids of both tokens | `pair_equals_relations` |
| -62 | XREF | X2 row as stored; no reading words, no cuts | `every_command` |
| -63 | TWIN | per-line r over every drug-dose and over the fit set, with W0 | `ties` |
| -64 | FIX | module 0 `60 of N`, all with --top all | `top_all` |
| -65 | XREF | validation labels only in X4 | `every_command` |
| -66 | TWIN | lines by module_line_spread and by mean abs module_line_z over every drug-dose and over the fit set | `ties` |
| -67 | FIX | needed DD_z columns only, read in blocks of rows into one float32 clipped copy; null members gathered per drug-dose row | `peak_real_width` (200 up + 200 down tokens with --lines at G 62,713, D 1,132: 0.490 GB, 6.1 s) |
| -68 | FIX | draws without replacement per decile pool, no retry | `signature_null` |
| -69 | FIX | NaN left out of the means; n_up_measured / n_down_measured per row (+ `_unscaled`); a null set short of its query size NaN | `signature_null` |
| -70 | NUMBERS-ONLY | no drug_effects fallback: exit 2 naming DD_z | `every_command` |
| -71 | NUMBERS-ONLY | headings `score > 0` / `score < 0` with the definition | `no_banned_words` |
| -72 | KEEP | seed from the sorted keys; rows by (p, s, dd) | `signature_null`, `ties` |
| -73 | FIX | no process-wide filter in query; np.errstate local; NaN counts last; cli's `_legacy_call` wrapper: request lookups--4 (4) | `test_contract::cli` |
| -74 | KEEP | console replacement with the count last | `console_replace` |
| REVIEW-DATA-DOCS-216 | FIX | help by definitions (query docstring, part help); cli text: lookups--4; DESIGN.md has no look-up wording left (docs) | `no_banned_words` |
| -221 | FLAG | comparison rows: CV's first n with k of N | surfaces `_c` |
| -305, -306, -307 | FIX | no `probable`, no mechanism guess, xref after the numbers | `no_banned_words` |
| TESTS-43 | TEST | retired; `every_command` takes keys from the truth file | `every_command` |
| TESTS-116 | FIX | retired; `line_sel_z` reads drug_line_response directly | `line_sel_z` |
| TESTS-136 | NUMBERS-ONLY | retired; `top_all` PASS / FAIL | `top_all` |
| TESTS-143 | OPTION-OFF | retired; planted drug-doses by key | `similar` |
| TESTS-144, -149 | KEEP | harness files unchanged; the look-up's own seed and ties | `signature_null`, `ties` |
| TESTS-227, -228 | FIX | caps by value only | `caps` |
| SURFACES-N08 | FIX | `relations.pair_cos`, `fdr_at` (and `_half_values`) used | `pair_equals_relations` |

## 4. Contract parts added

`tahoemap/schema_parts/lookups.py`: no FileSpec (writes nothing); OPTIONS `--wide` (dest `wide`), `--single-lines`
(dest `single_lines`), result () and recorded () (commands: the look-ups); PARAMS 12 display / method parameters of
section 2 (`stage ""`, module `tahoemap.query`); XREF_USES `tahoemap.query` reads `xref/crossref/gene_pairs.parquet`,
`xref/crossref/drugs.parquet`. No flags, axes, entities, label rules, commands.

## 5. Retire entries (`tests/retire/lookups.txt`, 7)

| block | replacement | items |
|---|---|---|
| `checks::tahoe gene HMOX1 answers the question` | `test_lookups::every_command` | TESTS-43 |
| `checks::probable direction in gene / drug / line / pair: ...` | `test_lookups::caps` | TESTS-228, LOOKUPS-EXPLORER-25, -40, -53, -61 |
| `test_surfaces::query_checks` | `test_lookups::top_all` | TESTS-136 |
| `test_surfaces::lookup_wave2_checks` | `test_lookups::signature_null` | TESTS-143, -144 |
| `test_surfaces::lookup_wave3_checks` | `test_lookups::similar` | TESTS-147, -148 (space.txt retired it until lookups) |
| `test_fix_back::selective_lines` | `test_lookups::line_sel_z` | TESTS-116 |
| `test_windows::query` | `test_lookups::pipe_closed` | WIN-QUERY-1, -3, LOOKUPS-EXPLORER-74 |

`test_windows::second_wave` keeps running: `query._gene_list` keeps its e1e107c name and behaviour (an @FILE in
UTF-16 or UTF-8 with a BOM, CRLF).

## 6. Deprecated names and legacy units

`query.DEPRECATED` = Out, _sig_matrix, signature_null, _similar_rows, _top_genes_table, _dmso, _where (value
"harness"), served by `__getattr__` (each raises when called): attribute uses of the retired legacy blocks, which
`test_contract.imports_resolve` does not count as RETIRED (request lookups--5; vault did the same). `parse_top` stays
(cli imports it). No legacy unit; the package releases core's `NOISE_RNA_RE` (query does not read it).

## 7. Test results

Contract 9 acceptance (commands from the worktree root; `TAHOEMAP_TEST_MEMORY_GB=6`):

| check | result | numbers |
|---|---|---|
| 1. `python3 tests/test_contract.py --static` (rerun after the review fixes: the same) | PASS 21, FAIL 1, LEGACY 9 (31 checks) | FAIL: deprecated_unused 10 (cli / core names, pre-existing, the standing finals); imports_resolve LEGACY 1 (test_windows.py:495 tahoemap.review, pre-existing); line_length LEGACY (html_map, map's round); xref_uses, signatures, cli, ft_scan, seeds, one_definition PASS / LEGACY only for legacy modules |
| 2. `python3 tests/run_tests.py --seed 0` (rt2) | stopped by the 2 h background limit of this machine inside test_comparisons (pipeline 26 min at load 15); the test files after it were run one by one on its fixture | FAIL: run_tests::pipeline (explorer stage, tables--1, pre-existing), test_export::explorer_command_line (pre-existing), test_contract::deprecated_unused 10, schema_complete (explorer.tmp, tables--1), lists_off_on x2 (explorer, tables--1), test_docs::generated_current 14 (the generated blocks that change when lookups lands: look-ups status, display params, test commands, layout; regenerated by the land step, contract 8.5 item 5). PASS: test_contract::lookups_write_nothing (13 look-ups, 3,687 paths unchanged), retire_entries; test_harness (retire_entries 73 entries 0 problems, blocks_inventory 159 = 159); test_windows::second_wave (query._gene_list); test_surfaces_rules, test_reference, test_tables_rules, test_relations_rules, test_core_rules (as before); then test_lookups 17 PASS, test_validate_rules 36 PASS, test_vault 28 PASS, test_xref 37 PASS, test_xref_genotype 17 PASS 1 FAIL (planted_genotype, known since amend-r6) |
| 3. `python3 tests/test_lookups.py` (rt2 fixture, after the review fixes) | 19 PASS (212 s) | every_command 34 commands; values_exact 225 values; pair_equals_relations 600 stored rows reproduced; signature_null 200 sets + 24 rows recomputed (s, p, s_unscaled, p_unscaled, s_line, s_line_unscaled), undersized pool NaN; columns_named_when_dropped 139 columns named, 524 (value, twin) cases of 11 commands at widths 70 and 120 kept together; ties 165 rows; writes_nothing 22 commands; top_all 154 lists; caps (with --inert: 20 lists same keys on random:1); computed_lists 7 lists; similar; line_sel_z; console_replace; pipe_closed (91 paths); no_banned_words (1,070 literals, 11 texts); legend_complete 34 texts, 241 (text, id); json_output; no_mmaps_open; peak_real_width (row 6) |
| 4. `tests/test_invariance.py --lookups` (blocks `lookups:<v>`, harness `surface_compare` on the kept outputs, 745 commands each; after the review fixes again on a sample of 146) | PASS D, S, chunks:min, chunks:7; FAIL R, N, K, P, X request-caused (lookups--6): every differing text is SAME after the four requested rules (both runs) | see the tables below |
| 5. `tests/test_inert.py --lookups` (blocks `lookups:<mode>`, harness `surface_compare_inert`) | PASS in every mode (blank, blank:options: 745 commands; the other five on a sample of 146); after the review fixes every mode again on the sample of 146 | see the tables below |
| 6. `python3 tests/test_scale.py --lookups` | SKIP (precheck: 24 GB free < 35 GB); recorded for the integration round in `lookups--final` (after lookups--7) | stand-in, not the real-size measurement: test_lookups::peak_real_width on synthetic LEGACY-layout outputs (atlas/effects csv tables and arrays; none of the converted tables gene_dd, line_effects, comparisons): gene, drug, line at G = 62,713, L = 50, D = 60 (not 1,132): gene 0.180 GB 1.0 s, drug 0.172 GB 1.4 s, line 0.213 GB 6.5 s; pair and signature at G = 62,713, L = 50, D = 1,132: pair 0.442 GB 1.2 s, signature 3 + 1 tokens 0.256 GB 1.4 s, signature 200 up + 200 down tokens with --lines (every line) 0.490 GB 6.1 s (bounds 0.7 GB, 15 s). The converted readers (gene_dd row groups, `surface_parts`, `surfaces._level_ids`, `comparisons_view` rows) are not measured at real size here |
| 7. line length, model names, banned words | PASS | owned files <= 120; no model name; no_banned_words 1,070 literals of the owned sources and 11 texts |
| 8. imports | PASS / LEGACY pre-existing | imports_resolve: the retired blocks' attribute uses resolve through query.DEPRECATED (lookups--5) |

Code compared: the comparisons ran on the query.py of 225e24d6 (rendering final), rt2 on 95998073 (a comment and an
unused constant removed); after them query.py changed only where no compared command reaches: the unknown-line list
size reads its parameter `unknown_shown` unless `--top` (a67b5f8c) and `signature --lines` follows `--top`
(c2f26787); test_lookups' affected checks (every_command, signature_null, ties, top_all, writes_nothing) PASS after
those changes. The re-run after the review used query.py of 24989061 (every fix); later commits change only
test_lookups' result text, the requests and this file.

Invariance of the look-up texts (745 commands per variant: gene for the 649 planted genes, drug 36, line 18, similar
drug 36 and dd 3, pair, signature, module 1; compare_text labels_mapped):

| variant | harness result | after the rules requested in lookups--6 (W/tools/classify.py: the harness's `_text_units` with an OUT-aware Ctx, every label rule, xref-source flag ids and tie-group order cells relaxed, on the logged texts) |
|---|---|---|
| R | FAIL 685 of 745 differ | 0 remain (every difference: xref-source flag ids in Flags cells / legend, XREF_LABEL spans) |
| N | FAIL 699 of 745 | 0 remain |
| K | FAIL 701 of 745 | 0 remain |
| P | FAIL 49 of 745 | 0 remain (the identical tokens IDENTICAL_A / B and the zero-read group: tie labels and order cells) |
| D | PASS 745, 0 differ (OPTION on the `Vehicle:` line) | - |
| S | PASS 745, 0 differ | - |
| X | FAIL 94 of 745 | 0 remain |
| chunks:min | PASS 745, 0 differ | - |
| chunks:7 | PASS 745, 0 differ | - |
| K:options | not run by the harness for surface texts (its hook runs the option base only for files) | - |

Inert modes of the look-up texts:

| mode | result |
|---|---|
| blank | PASS 745 commands, 0 differ |
| blank:options | PASS 745 commands, 0 differ |
| extreme | PASS 146 commands (sample), 0 differ |
| extreme:options | PASS 146 commands (sample), 0 differ |
| min_cells | PASS: min-cells 1 and min-cells 100000, 146 commands each (sample), 0 differ |
| random:1 | PASS 146 commands (sample), 0 differ |
| random:1:options | PASS 146 commands (sample), 0 differ |

The sample (W/tools/surf_cmp.py with SURF_SAMPLE=13): every command except `gene`, and the gene look-ups of every
13th planted gene in the harness's order (50 genes): 146 commands. On the outputs of these modes most positions of the
pair levels are flagged, and one look-up takes about 18 s instead of 1 s (surfaces `_level_ids`, request
lookups--7), so the 745 commands of one mode take about 6 h; blank and blank:options ran in full. Flag-change counts
of the modes are those of the harness file comparisons (amend-r6). `test_lookups::caps` with `--inert` (the random:1
output): G3, G4, G5, G8 of 5 planted genes hold the same keys in the same order as on the base (20 lists).

Re-run after the review (query.py of 24989061, every fix F1-F6 in; W/tools/surf_cmp.py with SURF_SAMPLE=13: every command
except `gene`, and the gene look-ups of every 13th planted gene: 146 commands per variant and mode; the earlier logs
kept as `lookups.build.log`; R, N, K, X, P classified by W/tools/classify.py with TIE_OUTS=1):

| variant / mode | result on the 146 commands |
|---|---|
| R | FAIL 86 differ: 0 remain after the lookups--6 rules |
| N | FAIL 100 differ: 0 remain |
| K | FAIL 102 differ: 0 remain |
| P | FAIL 20 differ: 0 remain |
| X | FAIL 19 differ: 0 remain |
| D, S, chunks:min, chunks:7 | PASS, 0 differ each |
| inert blank, blank:options, extreme, extreme:options | PASS, 0 differ each |
| inert min_cells (min-cells 1 and 100000) | PASS, 0 differ each |
| inert random:1, random:1:options | PASS, 0 differ each |

## 8. Requests filed

| request | owner | what | effect on this delivery |
|---|---|---|---|
| lookups--2 | surfaces-base | `to_console` = to_markdown of the sections narrowed for width (query's `_narrow`), so 5.1's `surfaces.to_console` keeps pipe tables | query renders through `to_markdown` + `_narrow` meanwhile |
| lookups--3 | surfaces-base | `_lines` makes duplicate `depmap_id` columns; resolve of an unknown or case-folded line name crashes (`dossier line NOPE` too) | query dedups the cached frame meanwhile |
| lookups--4 | contract | cli help lines 7-9 and `--lines` / `--top` help by definition; `--lines [L1,...]`; no `_legacy_call` around the converted look-ups | query reads both `--lines` forms |
| lookups--5 | contract | `imports_resolve`: attribute uses inside retired blocks RETIRED | the DEPRECATED names of section 6 |
| lookups--6 | harness | `compare_text`: (1) ids of xref-source flags in Flags cells / lines as xref spans (R, X, N, K); (2) label rules for the dossier and look-up texts; (3) tie-group runs relax order columns; (4) the OUT folders passed so the labels of tied tokens map to their group | invariance R, N, K, X, P of the look-up texts (section 7) |
| lookups--7 | surfaces-base | `_level_ids`: read the record rows of the shown keys only and test membership vectorised (a gene look-up on the random:1 output: 18 s, 16.5 s in `_level_ids`) | the inert modes with dense flags ran on a sample |
| lookups--final | lookups | remove `_narrow`, the frame dedup and `DEPRECATED` once lookups--2, --3, --5 are applied | - |

## 9. Deviations from the spec, with the reason

1. Output through `surfaces.to_markdown` (+ `query._narrow` on a terminal), not `surfaces.to_console` (5.1):
   `to_console` cuts every cell to `width // columns` characters (a 9-character number prints as `-0.12345... (8 of 9
   characters)`), names no column left out, and prints aligned columns that the text rules of contract 5.6.4 do not
   read as tables (Flags columns could not be cut in inert modes, token_id not mapped in P). Request lookups--2.
2. Cross-reference blocks are printed by query with every line starting `Cross-reference: ` (R1's console form) after
   the comparisons section, instead of to_markdown's `## title` heading and an unmarked k-of-N line: those two lines
   differed in K and X (`15 of 34` vs `all 0`; `## suite_list:name_rules`) outside every xref mark.
3. Flag-role columns (FileSpec role flag / flag_tally / ...: `n_lines_expressing`, `expressed`, `n_dd_sel_flag`,
   `lines_shared`, `lineage_p` ...) are headed `Flags <name>` with their values unchanged (vault's rule), so inert
   modes treat them as flag text; and token tables gain `gene_key_tie_group` beside col (tied tokens marked, R4).
4. The gene report keeps X11 (the dossier's list) beside 5.2's X1-X4; the line report keeps X9 and X10L; the drug
   report adds the lines by response_strength (LOOKUPS-EXPLORER-48) and the salt-form block (-41).
5. G5 orders by (n_dd_up + n_dd_down desc, line) with ties marked, the dossier's section; -35's second value (max abs
   z) is not applied (R4: one value, then the key).
6. Signature p uses the finite nulls as denominator (`n_null_finite` printed per row): equal to 5.3's (1 + sig_null)
   whenever no null set is all-NaN at the drug-dose; a null set short of its query size (a decile pool smaller than
   its query tokens) is NaN, and p is NaN when no null is finite. The query tokens are left out of the decile pools
   (e1e107c rule). Beyond 5.3's row fields, every signature value has its `_unscaled` twin (D1): s, p (the same null
   sets on DD_z_unscaled), n_null_finite, n_up / n_down measured (DD_z_unscaled) and called (DD_call_unscaled), and
   s_line_unscaled on tensor/DDL_z_unscaled beside s_line.
7. `--lines` is a switch in cli (contract-owned): a bare `--lines` gives every line; a value is read once lookups--4
   is applied.
8. `test_invariance --lookups` / `test_inert --lookups` were run as their blocks: the harness's own
   `surface_compare` / `surface_compare_inert` on the kept amend-r6 outputs (base, 9 variants, 7 inert modes; stage
   code of finalized f86fda9f, which this package does not change), not by rerunning ten pipelines (section 7); the
   look-up commands ran in the comparing process (`query.run` on the namespace of `cli.make_parser()` for the same
   argv: the cli's text, checked equal for 7 commands) instead of one child process per command; the inert modes
   with dense flags ran on a sample of 146 of the 745 commands (lookups--7).
9. The legend lines of the flag ids shown on comparisons rows and in cross-reference blocks follow the comparisons
   section (surfaces.to_markdown's legend covers the numeric sections only); each id shown has one legend line.

## 10. Known limits

- `test_scale --lookups` at 62,713 tokens needs 35 GB free disk (precheck SKIP: 24 GB free); it runs in the
  integration round after lookups--7 (`plan/requests/lookups--final.md`). The real-width numbers of this delivery are
  `test_lookups::peak_real_width` on synthetic legacy-layout outputs: gene, drug and line at D = 60, pair and
  signature at D = 1,132 (section 7 row 6); the converted readers are not measured at real size.
- Ties cut by a cap: when a tie group of identical tokens is cut by k, the shown members follow col (token_id inside
  the group); the `(+t tied with row k)` note says so.

## 11. Review responses

The independent review (`plan/reviews/lookups.md`, 7 findings, answered there in full) and what was done; each fix
has a check that fails on the code of 3241bf08 and passes now.

| finding | answer | evidence |
|---|---|---|
| F1 major: signature memory at real width (200 + 200 tokens 0.98 GB) | fixed: needed DD_z columns read in blocks of rows into one float32 array (`_array_part`, one memory map per block), null members gathered per drug-dose row, draws by partition (`_smallest_k`, equal to the stable argsort) | review's synthetic OUT (G 62,713, D 1,132): 3 + 1 tokens 0.453 -> 0.249 GB; 200 + 200 0.980 GB 11.2 s -> 0.479 GB 7.2 s; 500 up 1.191 -> 0.484 GB; values equal to the old code on the fixture (283 drug-doses); `peak_real_width` 200 + 200 with --lines 0.490 GB 6.1 s (old code 1.006 GB FAIL) |
| F2 major: `_narrow` kept a value without its twin | fixed: `twin_units` (FileSpec twin_of + twin marks of the names); a unit kept or left out whole | `columns_named_when_dropped`: 524 (value, twin) cases, 11 commands, widths 70 and 120: 0 split (old code 98); a real 120-column tty: z / z_unscaled, call / call_unscaled left out together |
| F3 major: no s_line_unscaled, no p_unscaled | fixed: every signature value with its `_unscaled` twin (p_unscaled with the same null sets on DD_z_unscaled, read after the DD_z copy is freed); `--lines` s_line_unscaled on DDL_z_unscaled | `signature_null`: 24 rows recomputed (s, p, s_unscaled, p_unscaled, s_line, s_line_unscaled), 0 differ (old code FAIL) |
| F4 minor: ids of comparisons rows and xref blocks without a legend line | fixed: `render` prints `flag_legend` for those ids after the comparisons | new `legend_complete`: 34 texts, 241 (text, id), 0 without a line (old code: 26 texts); review battery 0 of 20 (was 11) |
| F5 minor: undersized decile pool gave smaller, finite null sets | fixed: a set pair with a -1 member is NaN; p NaN without a finite null | `signature_null` toy case: every null NaN, p NaN (old code: 20 finite nulls, p 0.167) |
| F6 minor: computed lists named an input array as the file of all N rows | fixed: `_computed`: no file named, `--top all lists every row (computed on display: ...)` | new `computed_lists`: 7 lists at --top 3, 0 problems (old code 12) |
| F7 minor: real-width stand-in not described; test_scale --lookups not run | fixed in the delivery (section 7 row 6, section 10: legacy layout, D = 60 / 1,132) and `lookups--final` (test_scale --lookups in the integration round after lookups--7) | `peak_real_width` names the layout in its result |

Acceptance re-run after the fixes: `test_contract --static` as before (PASS 21, FAIL 1 deprecated_unused 10
pre-existing, LEGACY 9); `test_lookups` 19 PASS; the look-up comparisons of every invariance variant and inert mode on
the sample of 146 commands (section 7, `Re-run after the review`).
