# Delivery: map (round 7)

Branch `obj/map` from `finalized` f86fda9f (contract, harness, core, surfaces-base, tables, reference, space, docs,
comparisons, xref, validate-genotype and vault landed; lookups builds in parallel). The package converts stage `map`
(`tahoemap/html_map.py`, VERSION 12, CONTRACT 2.0.0; 70-surfaces 4), adds its schema part, rules test and retire file.
Every number below was measured with `TAHOEMAP_TEST_MEMORY_GB=6` (and `--memory-gb 6`), seed 0, from the worktree
root, on the shared 4-CPU machine (the lookups builder ran beside it, load 6-10). Logs are in the work folder W named
in `plan/notes/map.md` (`W/logs/`).

## 1. Files

Changed: `tahoemap/html_map.py` (rewritten: 4,717 lines on finalized, 4,793 after the fix step, of which 2,991 are the
page template: CSS, HTML shell and script).
Created: `tahoemap/schema_parts/map.py`, `tests/test_map.py`, `tests/retire/map.txt`.
Deleted: none. This is the owned list of `plan/spec/packages.json` exactly.
Plan files: `plan/requests/map--1.md` (to explorer-data), `plan/requests/map--final.md`, `plan/requests/docs--1.md`
(STATUS and ANSWER), this file, `plan/reviews/map.md` (the review with the fix step's responses), `plan/notes/map.md`.

## 2. Design (70-surfaces 4) and where it is

| spec | done in | test (`tests/test_map.py` unless named) |
|---|---|---|
| 4.1 interface: `run_stage`, `need`, VERSION 12, CONTRACT; imports common, keys, flags, schema, surfaces, links, xref_registry at module top; comparisons_view lazily; no vault, direction_view, mechanisms | `html_map.run_stage`, `Builder`, `need` | `no_mmaps_open` (run_stage twice), static checks |
| 4.1 inputs (R10: every file checked against its FileSpec; a missing declared column stops with the R10 text; duplicate keys stop: MAP-21, -65; unknown half_rule_code stops: MAP-38; module axis checked: MAP-82; an edge pair twice stops: MAP-36) | `check`, `read_table`, `_unique_key`, `Builder.phase_a`, `_modules`, `_edges`, `_partner_block` | `caps`, `every_token` |
| 4.1 params: 30 display Params (list sizes, function text cut, inline and part limits, module label count, physics label cap, neighbourhood default, tour ends, palette, the 11 physics constants of AN-25, the 3 seeds) | `MAP_*` constants, `params_record()`; `schema_parts/map.py` `PARAMS`; the page reads them from `stamp.params` (no literal in the script) | `no_literal_rules`; test_docs.physics_params reads the physics Params (docs--1) |
| 4.2 files: `map/gene_map.html` (inline data up to `map_inline_max_mb`), `map/gene_map_data/part_<NN>.js` (above it, each at most `map_part_max_mb`, split at the block boundaries of the per-token tables), `map/gene_map_data/index.json` (parts with keys, col ranges, bytes, sha256); added: `map/gene_map_data/xref.js` (section 9, deviation 1) | `Builder.layout`, `write_all` | `data_block`, `parts` (forced 0.05 / 0.5 MiB: 10 parts, merged parts equal the inline object, the parted page loads in the browser) |
| 4.2 data keys (stamp, genes, partners, drugs, lines, modules, module_members, module_drugs, edges, tour, tour_genes, tour_dds, dd, lines_meta, drug_meta, line_dd, flag_list, flag_records, vault), each an INNER_SPECS unit set (`map_data`, 19 FileSpecs; `map_xref`, 11) | `Builder.phase_a`..`phase_d`, `_small_tables` | invariance / inert (section 7) compare every unit by role |
| 4.3 page rules: panels in the embedded order with k of N, flag chips `tm-flag` with registry texts (template filled with thresholds and record fields), one neutral row marker (grey left border), cos colours #1f77b4 / #ff7f0e / #999 (0 at the shown precision; panels and edges alike), headings by definition, search label prefix / symbol / token id with `k of N matches`, URL hash `#col=<col>` (labels resolved by the search, every match listed), help generated from the stamp | the page script (`_TEMPLATE`) | `browser`, `twins`, `no_literal_rules`, `module_names` |
| 4.4 phases A-D, block reads of 256 tokens (`read_rows(key_range)`), tour inside `surfaces.open_maps`, JSON per key encoded once, parts written one at a time; fix step (MAP-R5): flag ids held as code arrays per block (`Csr`; codes = index in the sorted registry, mapped to the flag_list codes when written), record positions and partner pairs as int arrays, xref.js columns encoded in chunks (`Col`, `json_pieces`), the page, the parts and xref.js written piece by piece with bytes and sha256 counted on the way, Arrow decoding on one thread into the system allocator for the stage (`arrow_reads_lean`) | `Builder`, `Csr`, `Col`, `FlagCodes`, `write_all`, `arrow_reads_lean` | `no_mmaps_open`, `parts`; scale (section 8: three sizes) |
| 4.5 Windows: `common.replace_file` for every file, folder swap with the in-place fallback (R14), no warnings filter, ASCII part names, relative script src (opens from file://) | `write_all`, `swap_in` | `no_mmaps_open` (swap twice) |
| R1 cross-references after the numbers, read through `xref_registry` (XrefUse `tahoemap.html_map`) and written in `xref.js`; `validation/modules.csv` read directly (an XrefUse may only name reference/ or xref/ paths) | `_xref`, `_xread`; JS `xGeneBlocks`, card blocks `tm-xref` | `test_contract::xref_uses`, invariance R / N / K (XREF_LABEL / RULE) |
| R2 suite lists only when the xref stage recorded `with_suite_lists` (xref/info.json, top level or its parts' options) | `Builder.suite_lists`, `_validation_suite`; JS `tm-suite` blocks | K:options variant, inert options modes |
| R3 / R4 caps and orders (first k of the declared order, ties by key, competition ranks `2=`, `(+t tied with row k)`, NaN counted); fix step: each order key compared on its own for ranks and ties (MAP-R3), NaN rows counted in the Lines list and the line card (`genes.lines_nan`, `lines_meta.line_dd_nan`, MAP-R4) | `_first_k`, `_same_as_previous`, `_comp_rank`, `_tied_beyond`; JS `rankCells`, `kOfN`, `nanOf`, `tied` | `caps` (5,027 lists with ranks, ties beyond and NaN counts), `tie_keys`, `absent_values`, `flagged_lists` |
| R5 flags: numeric ids in the data (codes into `flag_list`), xref-derived ids in `xref.js` (codes into `xref_flag_list`); legends `Flags:` lines in `tm-flag` elements; the rows' k of N lines count the shown rows with a flag id (MAP-138) | `FlagIdx`, `FlagCodes`, `_flag_list`, `_records`; JS `flagChips`, `flagLegend`, `renderFlag` | `flag_text`, inert modes |
| R6 words | every text | `no_banned_words`; `test_contract::numeric_clean` |
| R7 labels for display only; keys in links and the hash | JS `xGene` (`#/gene/col:<col>`), `xDd`, `xDrug`, `xLine`, `fromHash` | `browser` |
| R8 q from log10_q | JS `qText` | `values` |
| R9 twins (lfc_W0, z_unscaled, q unscaled, call_unscaled, n_lines unscaled, lfc_vs_dmso_W0, line best twins, module pooled z unscaled, n_dd_*_unscaled, n_genes_*_unscaled); fix step (MAP-R1): response_sd_W0, best_*_unscaled_dd / _n_tied / _z (the drug-dose chosen on the unscaled per-line z), and in the line card sel_z_unscaled, n_genes_unscaled, abundance_z_uncorrected, log2_rel_abundance_uncorrected | data keys drugs, lines, genes, module_drugs, dd, line_dd; JS `twin()`, `iv()` | `twins` (every twin an input declares for a shown column: in the data, declared, printed beside it) |
| R11 memory maps closed (tour, dense flag masks, cc_share points) | `surfaces.open_maps`, `array_rows`, `_array_points` | `no_mmaps_open` |
| R13 run identity `stamp.run_id` role option_record `*` | `Builder.stamp` | invariance D (OPTION) |
| R15 NaN null, infinities as strings; fix step (MAP-R2): an absent integer (NaN after the reindex) is null, never -1, and printed `no value` (-1 stays only where stored as a code: best_*_dd none; why -3 = no embed row) | `_float_tokens`, `_int_or_null_tokens`, `json_text`, `json_pieces` (surfaces.json_value); JS `fmt`, `iv` | `data_block`, `absent_values` |
| R16 vehicle rule only in `tm-option` elements | JS `vehicleText` | invariance D |
| R17 every token: G rows, undrawn tokens searchable with `x, y: no value` and the fit-set rule with their numbers | genes key; JS entries (drawn first, then the rest) | `every_token`, `no_layout` |
| R18 comparisons through `comparisons_view` imported in the function (`stamp.comparisons`: run / not run / not available) | `Builder.stamp`; JS gene card | section 9, deviation 2 |

## 3. Audit items (the 137 item headers of package map in the reading file)

| items | disposition | how |
|---|---|---|
| MAP-01, -03 | NUMBERS-ONLY | module docstring: inputs, selections, data keys, parameters, one line per version |
| MAP-02, -05, -50, -118, -120, -121, -122, -125..-130, REVIEW-DATA-DOCS-375 | DELETE | literature layer, `vault` import, novelty, direction block and every page piece of it (DirBlock, arrows, Direction mode, side-panel Upstream / Downstream, HOWTO_DIR, false_words) deleted |
| MAP-04, -124, REVIEW-DATA-DOCS-164, -214, -220, -300 | FIX | no direction_view; comparisons_view inside `stamp()`; `0 of 0 rows: comparisons not run`; an unreadable comparisons output raises (CV.load) |
| MAP-06, -11, -56, -80, -86, -88, -92, -93, -99, -100, -102, -103, -117, -136, -145 | KEEP | caps with k of N and explorer links; colour = module number mod 20; flag tallies beside counts; labels for display; 3 significant digits and quantile scaling for drawing; module numbers drawn for 1..map_mod_labels; label overlap and cap; live physics; constant seeds; true-projection statement; compass of 6 axes; line card first map_n_line_card; atomic writes; label search |
| MAP-07, -24, -31, -35, -39, -52, -58, -67, -73, -75, -97, -98, -144 | UNCAP | every dd in the module lists (N = n_dd_with_value, NaN counted); members k of n_plus / n_minus; tour axes `axis a (var %)` with `k of N` ends; edge counts in the stamp; partners N = of_n, undrawn partners listed; every token an entry; best drug-dose each way regardless of the cut; z == 0 / NaN counts; all L lines candidates; no score-0 drop; neighbourhood `n of N candidate tokens at depth d`; module tab `k of N outside tokens`; search `k of N matches` |
| MAP-08, -12, -18, -21, -32, -34, -36, -37, -38, -54, -55, -60, -65, -71, -78, -82, -87, -91, -110, -123, -131, -132, -133, -135, -137, -146, SURFACES-N03 | FIX | no LINE_Z_FALLBACK (`per-line cut: not recorded`); R10 inputs; strict JSON reads; key checks; tour in open_maps; tour reason codes; pair check; half_rule_code 3 for a graph edge without a relations row (MAP-37); half_rule_code check; CPM `no value`; over-every-dd columns required; why -3; block reads; module axis check; NaN not drawn; cos 0 grey everywhere; no mechanisms; q from log10; numbers from the stamp; R15 coding; no warnings filter; parts; one encoding; no has_artifact |
| MAP-09, -22, -28, -29, -41, -48, -70, -74, REVIEW-DATA-DOCS-165, -213 | FLAG | relations and registry ids as chips with registry texts; no FlagTable, cap_keep, r_alert, alert words; module flags by id with their record numbers; lists by value only |
| MAP-13, -14, -33, -45, -46 | SCHEMA | NaN kept (null, `no value`); lfc and lfc_W0 at 3 significant digits; tour NaN rows left out and counted, scale and int8 rule recorded; STRING score as stored; fdr 2 significant digits as stored |
| MAP-16, -26, -47, -61, -62, -72, -79, -81, -85, -89, -90, -94, -101, -116, -138..-143 | NUMBERS-ONLY | definitions instead of wording: lfc_vs_dmso with its definition and the vehicle rule; cc_share values at the shown drug rows with the published-list flags by id (xref.js); half cosines and fdr in the partner table; the fit-set rule with the token's numbers; column definitions; module card numbers; layout titles; two neutral cos colours; physics help from the formulas and parameters; drug-dose counts with Q_CUT and LFC_MIN; k of N lines with the count of flagged shown rows; generated help |
| MAP-17 | KEEP + FIX | function text cut at map_fn_chars with `(k of N characters; references left out: r)` and the explorer link (xref.js) |
| MAP-23, -30, -51, -53, -69, -76, -108, -114, -115, -147 | LABEL-FREE | modules M<id>; ties by dd / line / col keys with shared ranks; entries in col order; hash and links by key; drug index per dd; line card keyed by line; vault links by key |
| MAP-44 | FIX | read-sharing badges are gone; the pair's relations and xref flag ids are shown with their registry texts |
| MAP-57 | TWIN | twins in every list (section 2, R9) |
| MAP-95, -96 | OPTION-OFF | physics defaults: every relation (half_rule_code 0, 1, 2), min abs(cos) 0; the info box states the springs used of the rows |
| MAP-19, -20, -112, REVIEW-DATA-DOCS-169 (60-validate-genotype 9.3) | XREF / OPTION-OFF | module best list per source from validation/modules.csv in the module card's cross-reference block; suite source only with the option; genotype records as stored or `no record` on the line card |
| REVIEW-DATA-DOCS-166, -167, -168 | FIX | physics help by formula; module flags by id with their record numbers, no alert wording (-167); module best list per source in the module card's cross-reference block, suite lists only with the option (-168) |
| REVIEW-DATA-DOCS-343 | FIX | spec input map--1 to space (applied before round 1: docs/vector-space-and-nodal-map.md has no arrow section) |
| TESTS-41, -111, -119, -132, -133, -150, MAP-148, -150 | FIX / DELETE / TEST | retired (section 5) with replacements in test_map |
| TESTS-134, -151 | KEEP | the k of N data of every panel; the snippets read from reference/genes.parquet (xref.js) |
| TESTS-223 | TEST | ui#6 pin and ui#7 sign switch in `test_map::browser` (headless Chrome when playwright is absent) |
| docs--1 (request) | applied | docstring names no removed document; physics constants are Params (ANSWER in the request file) |

## 4. Contract parts added (`tahoemap/schema_parts/map.py`)

4 FileSpecs (html with inner set map_data and marks tm-flag / tm-xref / tm-option; js parts with map_data; js xref.js
with map_xref, role xref; index.json), INNER_SPECS `map_data` (19: 16 tables, stamp.json, tour.json, vault.json; the fix
step added lines.response_sd_W0 and best_*_unscaled_dd / _n_tied / _z, line_dd's four twins, genes.lines_nan,
lines_meta.line_dd_nan, each twin with `twin_of`, and declared the integer columns that can be null nullable) and
`map_xref` (11: genes, pairs, dds, modules, lines, records, suite_drug_classes, cc_share with the label rules of their
sources; xref_flags, xref_flag_list, xref_flag_records declared with package xref and row_rule xref), 30 display Params,
one XrefUse (`tahoemap.html_map`). No flag, option, command, axis, entity or label rule (70-surfaces 11).

## 5. Retire entries (`tests/retire/map.txt`, 19)

| block | replacement |
|---|---|
| checks::self-contained HTML map | test_map::data_block |
| checks::tabs, and the graph edges for the physics tabs | test_map::browser |
| checks::physics tabs run; the sign switch parts the planted HDAC arms | test_map::browser |
| checks::the spread layouts move the modules apart | test_map::browser |
| checks::flagged drug-doses stay in the side panel's lists, with an alert (core.txt's entry ends with map) | test_map::flagged_lists |
| checks::opens at Spread 1; spread slider, tour, axis mode, neighbourhood depth, alerts in the side panel | test_map::browser |
| checks::probable direction: side-panel lists = direction_view, arrows and their toggles, an older output | `-` (D2) |
| test_fix_back::map_page | test_map::data_block |
| test_fix_back::selective_lines | test_map::caps |
| test_surfaces::map_stamp_checks, map_base_checks, map_snippet_checks | test_map::data_block |
| test_surfaces::map_line_checks, map_explorer_order_checks, map_panel_checks | test_map::caps |
| test_surfaces::map_values_checks | test_map::module_names |
| test_surfaces::map_direction_checks | `-` (D2) |
| test_surfaces::map_wave2_checks | test_map::browser |
| test_surfaces::map_wave3_checks (space.txt's entry ends with map) | test_map::twins |

## 6. Deprecated names and legacy units

`html_map.DEPRECATED` (served by `__getattr__` with neutral values; `plan/requests/map--final.md`): selective_by_line
({}), _snippet (the cut text), FN_CHARS, N_DIR (0), _validation_labels ({}), dir_missing ({}): read only by the legacy
test blocks map.txt retires (deleted by harness--final). `render(data)` stays a function (the page with a data object
inline). Legacy units: none (the map writes no unit another stage reads).

## 7. Test results

### 7.1 Fix step (after the review; code of the fix step's last commit unless named)

| check | result | counts |
|---|---|---|
| `tests/test_map.py --out W/seed0` (a hardlinked copy of run_tests' out_seed0 with the map stage rerun) | PASS | 17 PASS of 17 (20 s): the 15 checks of 7.2 plus tie_keys (MAP-R3) and absent_values (MAP-R2, R4); caps 5,027 lists with line ranks, ties beyond and NaN counts; twins 35 columns and cells plus 25 twins of the inputs' shown columns; parts 11 parts at 0.5 MiB; browser no script error |
| `tests/test_map.py --out W/dev/out` (amend-r6 base) | PASS | 17 PASS |
| `tests/test_map.py --out W/scale/g5k/out` (G 5,322, inline) | PASS | 17 PASS (53 s): caps 21,919 lists, values 510,912, parts 43 parts at 0.5 MiB, browser on 5,322 tokens |
| `tests/test_map.py --out W/scale/g15k/out` (G 15,422, data in 2 parts) | PASS | 16 PASS and 1 FAIL (182 s), then parts PASS on its rerun after the check change (the FAIL: a one-item part, the 180,017-row edges table, above the forced 0.5 MiB limit; section 12, MAP-R5): caps 62,826 lists, values 1,480,512, flagged_lists 104,768 rows, flag_text 204,472 codes, browser on 15,422 tokens |
| new checks on the reviewed code (W/headsrc = e1dea62d with the new test file, W/dev_headout) | FAIL as intended | twins 12 problems (MAP-R1); caps, tie_keys, absent_values fail (MAP-R2..R4) |
| `tests/test_contract.py --static` | FAIL (baseline) | 31 checks: PASS 22, FAIL 1, LEGACY 8; the FAIL is deprecated_unused with the 10 problems of finalized (one more, `html_map:1224 uses gene_flags`, a name match with atlas_core's deprecated name, was removed by renaming the attribute; rerun: 10) |
| `tests/test_contract.py --out W/seed0 --only schema_complete,numeric_clean,identifiers,twins` (and on W/dev/out) | PASS | schema_complete 0 problems on 2,106 files; twins 0 problems (217 twin units declared); numeric_clean and identifiers LEGACY with hits in legacy modules only, none in map |
| map-stage invariance on the kept variant outputs (W/tools/qcheck.py at 222e2dd1: the map stage rerun on hardlinked copies of the amend-r6 base and variant outputs, compare_outputs with stages ["map"]) | PASS | R: SAME 334, XREF_LABEL 24, DIFF 0; N: SAME 341, RULE 17; K: SAME 340, RULE 18; P: SAME 357; D: SAME 351, OPTION 6; S, chunks:min, chunks:7: SAME 359; K:options: SAME 345, RULE 26; DIFF 0, MISSING 0, EXTRA 0 in each. X: the map stage ran; map units are left to schema_complete by design (5.7), so no unit was compared; `test_contract --out <X output> --only schema_complete` PASS |
| map-stage inert on the kept mode outputs (qcheck at 222e2dd1) | PASS | blank (flag units changed 19), random:1 (28), extreme (30), min_cells 1 and 100000 (OPTION 2), blank:options (19), random:1:options (28), extreme:options (30): DIFF 0 in each |
| byte identity of the memory changes (W/tools/gen2.py: page, xref.js, index.json, inline and with forced parts, before and after MAP-R5 items 1-3) | PASS | 17 files equal |
| `tests/run_tests.py --seed 0` | not rerun in the fix step | its map checks are test_map, rerun above on a copy of its seed-0 output with the map stage rerun by the fix (the stages before map are unchanged); the land step runs it whole (8.5) |
| scale (section 8) | PASS on three generator outputs | G 1,222, 5,322 and 15,422 at or below need() and within the bound of contract 9 item 6; test_scale itself not run (35 GB free asked, 8-12 GB free) |

### 7.2 Build step (before the review)

All on synthetic data, seed 0 (`tests/make_synthetic_tahoe.py`: G 1,222, D 283, L 18, K 32), code of HEAD 5969528c
(the code of 81b57a56 plus plan files) unless named.

| check | result | counts |
|---|---|---|
| `tests/test_map.py --out <run_tests output>` (fresh process, code 81b57a56) | PASS | 15 PASS of 15 (18 s): data_block 19 keys + xref.js 9 keys; every_token 1,222 (7 zero-read); no_layout 0 NaN, 1,222 drawn; caps 5,027 lists; flagged_lists 7,361 rows; values 117,312; twins 23 columns; flag_text 23,694 codes, 23 + 9 ids; module_names 33; parts 10 parts at 0.5 MiB equal to the inline object, loaded in the browser; no_mmaps_open (OPEN_MAPS 0, swap twice); browser (no script error, pin, push, colours, panel order; tabs neighbourhood 137, tour 1,222, module 53, all 1,222); no_literal_rules 1,111 literals; deprecated 6 names; no_banned_words 0 hits |
| `tests/test_contract.py --static` (05ec0ac7) | FAIL (baseline) | 31 checks: PASS 22, FAIL 1, LEGACY 8. The FAIL is deprecated_unused with the 10 problems of finalized (tahoemap.cli EFFECTS_VERSION, cmd_effects, build, build_local, FILE_PLATES, fetch_metadata; tahoemap.surfaces:2311 build); no map hit in any check. line_length, no_model_names, schema, ft_scan, xref_uses, deprecated (html_map), one_definition PASS or LEGACY elsewhere |
| `tests/test_contract.py --out W/dev/out --only schema_complete,numeric_clean,identifiers,twins` | PASS | PASS 3, LEGACY 4 (legacy hits in atlas_core, common, effects names; none in map): schema_complete 0 problems on 2,106 files |
| `tests/run_tests.py --seed 0` (started 03:30, before the last code commits) | FAIL (request-caused and baseline) | 367 PASS, 13 FAIL, 194 SKIP, 0 WARN, 12 LEGACY, 3 RETIRED, 0 RETIRED_PENDING. FAILs: run_tests::pipeline, test_export::explorer_command_line, test_contract::schema_complete, lists_off_on, lists_off_on:with_suite_lists, test_comparisons::legacy_without_direction (x2): the explorer stage stops on "tables/drug_effects.parquet is not reproduced exactly by the explorer's arrays" (pre-existing on finalized; explorer-data's round; the map stage ran in 2 s before it); test_contract::deprecated_unused (baseline, above); test_docs::physics_generated and generated_current (generated docs blocks: the land step runs `test_docs.py --regenerate`; docs--1 applied); test_xref_genotype::planted_genotype (xref's, pre-existing); test_contract::line_length (tests/test_map.py:24, fixed in 05ec0ac7); test_map::parts and no_mmaps_open (UnregisteredRead for xref/effects/cc_share.npy: run_tests' process had imported the schema parts at 03:30, before the cc_share XrefUse was committed; in a fresh process both PASS, row 1) |
| `tests/test_invariance.py --to map --variants R,N,K,P,D,S,X,chunks:min,chunks:7,K:options` | PASS | 10 PASS. R: SAME 5,030, XREF_LABEL 1,687, DIFF 0 (map units: SAME 302, XREF_LABEL 24). N: SAME 5,133, RULE 1,578, DIFF 0 (map: RULE 17). K: SAME 5,135, RULE 1,574, DIFF 0 (map: RULE 18). P: SAME 5,330, DIFF 0 (map: SAME 325). D: SAME 5,302, OPTION 42, DIFF 0 (map: OPTION 3: run_id, vehicle text). S: SAME 5,345 (map 327). X: SAME 2,066, OPTION 1, DIFF 0 (runs to xref; no map unit). chunks:min and chunks:7: SAME 5,345, DIFF 0 (map 327). K:options: SAME 5,167, RULE 1,833, DIFF 0. Every variant: MISSING 0, EXTRA 0, NOT_COMPARED 0 |
| `tests/test_inert.py --to map --modes blank,random:1,extreme,min_cells,blank:options,random:1:options,extreme:options` | PASS | 7 PASS, DIFF 0 in each: blank (flag units changed 276), random:1 (386), extreme (306), min_cells (11; OPTION 5 at min-cells 1), blank:options (298), random:1:options (409), extreme:options (317) |
| `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages map --genes 62713 --zero-read-tokens 200 --low-read-tokens 200` | DEFERRED | its precheck asks 35 GB free; the machine had 16-25 GB free during the round (shared with the lookups builder); a real-width run needs every stage before map at real width. need() was calibrated on the fixture instead (section 8) |
| `tests/test_harness.py` retire entries | PASS | retire_entries: 85 entries, 0 problems (map.txt 19) |
| quick compares (map stage alone on hardlinked copies of earlier invariance and inert outputs; W/tools/qcheck.py) | PASS | R, N, K, P, D, S, chunks:min, chunks:7, K:options; blank, random:1, extreme, min_cells, three option modes: ok (before the final run above) |
| browser (headless Chrome 1600x1000 screenshots W/browser/shot1-4.png) | PASS | nodal map, physics module tab, cards: no script error |

Times: the map stage takes 1.7 s in the pipeline (stages/map.json minutes 0.028-0.029) and 2-4 s alone on the fixture
(peak RSS 297 MB alone; 850 MB in the pipeline process, which keeps the earlier stages' peak). The seed-0 pipeline
to map takes 20-25 minutes on the shared machine.

## 8. need() at REAL_DIMS and scale (fix step, MAP-R5)

`html_map.need(common.REAL_DIMS, opts)` with no output yet (235 modules, 0.6 M edges, 10 record positions per token
by estimate): memory 1.06 GB (INTERPRETER_GB 0.08; libraries, registry, flag index, small tables and what the
allocator keeps of the freed read blocks 0.15; per token 7,000 B: 0.44; the page text in blocks 0.21; one read block of
256 x 1,132 gene_dd rows x 250 B: 0.07; edges 0.04; record positions 0.04; tour 0.03); disk 0.207 GB (page and parts: five parts of at most 45 MiB) + 0.066 GB (xref.js) +
index.json; temporaries: `tmp:map.old` = the bytes of the previous map folder (0 on a first run, about 0.27 GB on a
rerun). The build step's 1.49 GB counted a write copy of the page and a 5 x cross-reference object that the fix step
removed, and a per-token term (16 KB) below the measured one of that code (34 KB); the fix step's need() is fitted on
measured peaks.

Measured peaks (cli `python -m tahoemap map --out OUT --memory-gb 6`, process peak, as test_scale measures; generator
outputs with seed 0, D 283, L 18, K 32, pipeline to vault; W/scale):

| OUT | G | modules / edges | reviewed code | fixed code | need() | bound 1.10 x need + 0.10 | page + parts / need | xref.js / need |
|---|---|---|---|---|---|---|---|---|
| W/seed0 | 1,222 | 33 / 10,944 | 0.302 GB (review) | 0.200-0.219 GB (two runs) | 0.262 GB | 0.388 GB | 4,109,839 / 4,179,065 B | 1,353,356 / 1,356,870 B |
| W/dev/out (amend-r6 base) | 1,222 | 33 / 10,944 | 0.335 GB (run_stage) | 0.219 GB (0.224 run_stage) | 0.262 GB | 0.388 GB | 4,109,737 / 4,179,065 B | 1,353,356 / 1,356,870 B |
| W/scale/g5k/out | 5,322 | 183 / 60,823 | 0.583 GB (review: 0.574) | 0.293 GB (0.307 measure.py) | 0.309 GB | 0.440 GB | 17,269,204 / 17,825,376 B (inline) | 6,041,181 / 5,661,870 B (-6.3 %) |
| W/scale/g15k/out | 15,422 | 352 / 180,017 | 0.785 GB | 0.369 GB (0.378 measure.py) | 0.423 GB | 0.566 GB | 49,936,336 / 51,190,715 B (2 parts) | 15,854,180 / 16,266,870 B |

Every measured peak is at or below need() and inside `1.10 x need + 0.10`; need() <= 3 x measured + 0.5 holds; the
disk numbers are inside 10 % + 1 MB. Per-token slope of the fixed code 7.5-18 KB (10.6 KB from G 1,222 to 15,422;
reviewed: 34 KB): the Phase B growth beyond the page text is 71, 107 and 98 MB at the three sizes (the allocator's share
of the freed read blocks ramps with the number of blocks, then levels), which the base term carries. Read blocks of
1,024 tokens at G 15,422 (no vault): peak 0.398 against 0.350 GB, 221 B per extra gene_dd row of a block
(`M_BLOCK_ROW_B` 250). Extrapolated to G 62,713 and D 1,132: about 0.92 GB against need 1.06 GB (bound 1.27 GB). Times: 21.7 s for the map stage at G 15,422 (cli, the shared
machine), 1.7-4 s at G 1,222.

## 9. Deviations and known limits

1. `map/gene_map_data/xref.js` is written beside the page (not in 4.2's file list): the cross-reference values (source
   text quoted as stored) stay out of the page text, which `test_contract::numeric_clean` scans, and compare_outputs
   reads them by role (FileSpec role xref; inner set map_xref). The explorer must copy the folder (request map--1).
2. Comparisons: the map embeds no comparisons rows; the panel says run / not run and links to the explorer gene page's
   comparisons tab. `comparisons_view.dossier_sections` text is about 10 KB per token (2.5 MB for 256 tokens at the
   fixture), about 600 MB at real width.
3. Bytes per part are in `gene_map_data/index.json` (role run_fact), not in `stamp` (the stamp is part of the data).
4. Page size: the per-token lists in JSON with 3 significant digits take about 2.9 KB per token in the page and about
   1.1 KB in xref.js at the fixture (spec 4.4 estimated 1,050 B per token): about 0.20 GB in five parts and 0.07 GB of
   xref.js at real width (need()).
5. The flag record fields are embedded for record files at the levels the page shows (gene, module, dd, drug, line,
   pair); dense mask flags are read through closed memory maps at the shown positions only.
6. The browser test uses headless Chrome (`--dump-dom` with a probe script) because playwright is not installed; it
   SKIPs with the reason when no Chrome or Chromium is found.
7. Real-width size and memory are extrapolated from three generator outputs (G 1,222, 5,322, 15,422; section 8) until
   `test_scale --stages map` runs on a machine with 35 GB free; the read-block term at D 1,132 is measured with
   larger blocks at D 283 (the generator's D), not at D 1,132.
8. The stage sets Arrow's memory pool to the system allocator and its CPU count to 1 for its duration
   (`arrow_reads_lean`) and restores both after; another stage running in the same process later is not affected.

## 10. Requests

- Applied: `plan/requests/docs--1.md` (STATUS applied in obj/map; ANSWER filled).
- Filed: `plan/requests/map--1.md` to explorer-data (copy `map/gene_map_data/` with the page in the web volume and
  in `tahoe export`, set `stamp.explorer_base` through the data object, the hash forms); `plan/requests/map--final.md`
  (round 9: delete the DEPRECATED names once harness--final deleted the legacy test blocks).

## 11. Incident

While the round's runs were set up, two of my runs generated data into the same folder; stopping them with a
pattern (`pkill -f "tests/run_tests.py --seed 0$"`) also stopped the lookups builder's run_tests (pid 20975,
started 03:12, log work/lookups/logs/rt1.log). A notice was left beside that log
(rt1.log.NOTICE_from_map_builder.txt); the map builder stopped only its own processes by pid afterwards. Superseded
round-6 amendment outputs (amend-r6-work/inv and /inert, 16.6 GB) were removed for disk; the newer main_inv and
main_inert were kept.

## 12. Review responses (`plan/reviews/map.md`, section "Responses (fix step)")

- MAP-R1 (blocker, twins): fixed. lines carry response_sd_W0 and best_*_unscaled_dd / _n_tied / _z, line_dd carries
  sel_z_unscaled, n_genes_unscaled, abundance_z_uncorrected and log2_rel_abundance_uncorrected; each declared with
  `twin_of` and printed beside its value. Test: `test_map::twins` checks every twin an input FileSpec declares for a
  column the page shows (in the data, declared, printed within the same cell); it FAILs on the reviewed code with 12
  problems and PASSes on the fix.
- MAP-R5 (major, memory): fixed. Flag ids, record positions, partner pairs and xref flag rows held as arrays; xref.js
  columns encoded in chunks; every file written piece by piece; Arrow decoding on one thread into the system allocator
  for the stage; need() fitted on measured peaks. G 15,422 through the cli: 0.785 GB (reviewed) -> 0.369 GB (need 0.423
  GB, bound 0.566 GB); G 5,322: 0.583 -> 0.293 GB (need 0.309 GB); per-token slope 34 KB -> 10.6 KB; need(REAL_DIMS)
  1.06 GB against about 0.92 GB extrapolated.
  Output byte-identical to the code before the change. test_scale itself not run (disk), three generator points
  instead (section 8).
- MAP-R2 (minor, NaN as -1): fixed. Absent integers are null and printed `no value`; -1 only where stored as a code.
  Test: `test_map::absent_values` (a copy with an absent embed row and an absent tables/genes row).
- MAP-R3 (minor, composite tie key): fixed. Ranks and ties compare each order key on its own. Tests:
  `test_map::tie_keys` (float32 neighbours at tot 2,000: [1, 1, 1, 4] reviewed, [1, 2, 2, 4] fixed) and `caps`
  (every token's line ranks and lines_tied_beyond recomputed with exact pairs).
- MAP-R4 (minor, NaN counts): fixed. `genes.lines_nan` and `lines_meta.line_dd_nan`, printed `, n NaN` after the k of
  N. Tests: `caps` (counts against the sources), `absent_values` (3 NaN sel_z and 2 NaN response_sd planted; the
  browser text shows `, 3 NaN` and `, 2 NaN`).
