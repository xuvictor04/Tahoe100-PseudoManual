# Delivery: explorer-app (round 8)

Branch `obj/explorer-app` from `finalized` 50458251 (explorer-data landed), worktree `<scratch>/wt/explorer-app`.
Checks ran with `TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6` on the seed-0 fixture of `tests/run_tests.py` (work
folder W = `<scratch>/work/explorer-app`; `<scratch>` is this session's scratch folder). Browser: Playwright 1.63.0
(pip) with its preinstalled Chromium (revision 1243 under /opt/pw-browsers); node 22 for the static JavaScript checks.

## 1. Files

| file | action | owned (contract 7.3) |
|---|---|---|
| `tahoemap/explorer_app/index.html` | rewritten (nav, banner, boot) | yes |
| `tahoemap/explorer_app/app.css` | changed: flag colour classes removed; tm-flag, tm-flagged, tm-vehicle, tm-xref, tm-suite, tm-option, tabs, parts, plate grids, tiled heatmaps; wide content scrolls in its box | yes |
| `tahoemap/explorer_app/js/*.js` (14 files, same names) | rewritten for the explorer-data layout (4,581 lines against 9,388) | yes |
| `docs/explorer.md` | rewritten (6.6) | yes |
| `tahoemap/schema_parts/explorer_app.py` | new: marker (PACKAGE only; 12.1) | yes |
| `tests/test_explorer_app.py` | new: 10 static checks, 21 browser checks, `--page-texts` | yes |
| `tests/retire/explorer-app.txt` | new: 17 entries (every block of test_explorer_browser.py) | yes |
| `plan/requests/explorer-app--1.md` .. `--6.md` | new requests (explorer-data 1, 2, 5; harness 3, 4; contract and explorer-data 6) | plan files |
| `plan/reviews/explorer-app.md` | the review with the builder's answers (fix step) | plan file |
| `plan/deliveries/explorer-app.md` | this file | plan file |

No file of another package changed. No open request was addressed to explorer-app.

## 2. Design as built

- **One data model from the d/ files.** Boot reads `d/paths.js`, `d/volumes.js`, `d/hosts.js` (call files) and the
  meta shards `d/core.js` (dims, run id, stages, parameters, modules, rows, vehicle rule), `d/flags.js` (registry
  entries of the run's ids with the thresholds in effect), `d/keys.js` (labels by key), `d/docs.js` (column and file
  definitions, docs texts), then the label shards `d/search/<k>.js`. A missing record of `d/core.js` gives an error box
  naming it (no fallback constant).
- **Loader (20_load).** `TM.path(kind, key)` formats the EXPLORER_PATHS patterns of `d/paths.js` (Python floor
  division and zero-padded widths with the sign, the key definitions `b = col // 16`, `k = col // 4096`); no path or
  bucket size is written in the pages (`TM.load.per(kind)` reads the divisor). The volume of a path by binary search on
  `d/volumes.js`; sources: the local folder `../<volume>/` (script tag), then the `d/hosts.js` address (fetch of the
  text). Split files `<path>.part<k>.js` read and joined (tables by rows, arrays on axis 0). Web parts moved by the size
  guard read from data_1. Run id checked on every file. Cache 300 MiB LRU, meta pinned, peak recorded. Batch reads
  (`TM.load.batch`, four at a time) keep going after a failure and list every failed file ("k of N files").
- **Parts (30_table `TM.parts`).** Every page shows the parts of its files generically: a table part as the rows of
  the page's key (key columns `col`, `col_a`, ... per part), an array part as the slice of the key (the block axis of a
  file of several keys found by its length = the file's `keys`), each with its source path, the file definition and
  every column definition of `d/docs.js`; key columns link to their entity pages with the label joined at display
  time; q columns print the text of their stored log10 twin; flag-role id columns as `tm-flag` chips; flag record
  parts with their rendered texts. Parts of a file that are not the subject of a tab are listed closed below it.
- **Table (30_table `TM.table`).** Rank column (competition rank of the order shown, `2=` for ties), key order for
  ties, filters with the "k of N rows hidden by" banner, hidden columns counted, row drawer with every field and its
  definition, CSV of the rows shown and of all rows (exact text), one neutral marker `tm-flagged`, a `Flags:` legend
  (class tm-flag) of the ids shown with rules and thresholds in effect.
- **Flag texts.** `TM.flagRender` fills the registry template exactly as `flags.render` does (Python `str.format`
  of floats and ints, the registry's format specs `.Nf`, `+.Nf`, `.Ng`), checked against `flags.render` for every
  registry entry.
- **Text marks.** Labels shown as values carry class `tm-label`, token ids `tm-token`, option texts `tm-option`
  (the `Vehicle:` line, the stage options in force), flag texts `tm-flag`, cross-reference blocks `tm-xref`, suite
  lists `tm-suite`, run facts (sizes, times) `tm-runfact`. The page-text comparison of the invariance variants
  (`--page-texts`) maps labels and token ids through them and takes option, flag, cross-reference and run-fact texts
  apart, as compare_outputs does for files.
- **Pages.** gene (10 tabs: links.GENE_TABS and `wells`; sub-pages line, drug, dd), drug (5), drug-dose (10), line (7),
  module, plate, set, unit, pair, browse (7 lists), files, about (run, counts, flags, validation), doc, downloads,
  search. Section 3 of docs/explorer.md lists what each shows.

## 3. Audit items (110) and how each was done

| item | disposition | how (file, function; check) |
|---|---|---|
| LOOKUPS-EXPLORER-128 | FIX | 00_util `TM.q` / `TM.fmt.qlog` print q from the stored log10_q ('3.16e-52'); 30_table: a q column shows the text of its log10 twin, the CSV keeps the float32; 82_dd the same for DD_q* arrays (test_explorer_app::q_text equals common.fmt_q(log10_q=...)) |
| LOOKUPS-EXPLORER-130 | KEEP | 00_util `TM.fmt.num`: exact shortest text by default; 'short numbers' opt-in in the top bar and announced under each table; fold = 2^lfc in `TM.fmt.fold` |
| LOOKUPS-EXPLORER-131 | KEEP | 00_util error banner with 'copy diagnostics' (page, run, data sources, hosts, errors, log); every failed step lands there (test_explorer_app::browser_routes: no error on 54 routes) |
| LOOKUPS-EXPLORER-132 | KEEP | 10_tsf kept (un-shuffle, float16 table, raw bits) and extended: 'json' columns, int64 arrays, part headers (test_explorer_app::tsf_js: 1,967 arrays and columns of one file per kind equal tsf_reader bit for bit) |
| LOOKUPS-EXPLORER-133 | TEST | 20_load cache 300 MiB (`CACHE_MB`), meta files pinned, peak recorded (`TM.load.stats().peak`); test_explorer_app::browser_peak on the real-width explorer (SKIP without it: see section 7; it also opens the pages that read many files on request); pages that read many files copy the rows they show and keep no file (`TM.rowCopy`, `TM.blockRows`; test_explorer_app::browser_retained: 0 files kept beyond a 1 MiB cache after module members, dd and line comparisons, line units, browse sets, pooled r); docs/explorer.md states the budget |
| LOOKUPS-EXPLORER-134 | FIX | 20_load: d/hosts.js failure kept (`rec.hostsError`) and written in every data error box with every source tried (test_explorer_app::browser_modes: unreachable host and hosts.js missing) |
| LOOKUPS-EXPLORER-135 | KEEP | 20_load `checkRun`: every file's run id against d/core.js (test_explorer_app::browser_modes: another run refused with both ids) |
| LOOKUPS-EXPLORER-136 | TEST | 20_load reads a moved web part from data_1; a missing one gives its error box (`TM.dataError`, data-errbox = path) (test_explorer_app::missing_part: d/files.js moved by a forced web limit, deleted, error box on #/files) |
| LOOKUPS-EXPLORER-137 | FIX | 30_table: rank column (competition rank, ties written '2=', data-tie); ties keep the stored key order (test_explorer_app::browser_routes renders it; docs/explorer.md section 4) |
| LOOKUPS-EXPLORER-138 | KEEP | 30_table: filters off until chosen, banner 'Showing k of N rows; m of N rows hidden by', hidden columns counted, CSV of all rows (test_explorer_app::browser_filters) |
| LOOKUPS-EXPLORER-139 | FIX | 30_table `TM.flagCell` id chips (class tm-flag), one neutral row marker tm-flagged (grey left border), legend lines 'Flags:' with the rule and thresholds; no per-kind colour, no alert sign, no heatmap flag bar |
| LOOKUPS-EXPLORER-140 | NUMBERS-ONLY | 40_heat legend 'blue < 0, grey = 0, red > 0; values beyond +-clip drawn at the clip' (test_explorer_app::browser_heat) |
| LOOKUPS-EXPLORER-141 | FIX | 40_heat: canvases of at most 16,384 px (`TILE_PX`), ceil(columns x zoom / 16,384) tiles (test_explorer_app::browser_heat: 40,000 columns in 3 canvases) |
| LOOKUPS-EXPLORER-142 | FIX | 50_plot axis ranges by `TM.extent` (a loop), no apply over G arguments |
| LOOKUPS-EXPLORER-143 | DELETE | 60_search has no group type (test_explorer_app::no_legacy, ::routes_static) |
| LOOKUPS-EXPLORER-144 | XREF | 60_search: numeric entities by label and key; xref terms from xr/search.js only when ticked, under 'Cross-reference:'; no disagreement sign (test_explorer_app::browser_search) |
| LOOKUPS-EXPLORER-146 | KEEP | 60_search drop-down: 5 per kind with 'k of N shown - all N on the results page' |
| LOOKUPS-EXPLORER-147 | KEEP | 60_search `find`: tier (whole, start, inside), text length, text, key; suggestions within two edits |
| LOOKUPS-EXPLORER-148 | FIX | 83_line `resolve`: lines by key; cell_line_id, cell name and DepMap id map to every matching line (candidate list); 60_search lists every match (test_explorer_app::browser_routes) |
| LOOKUPS-EXPLORER-150 | NUMBERS-ONLY | 70_route home text describes pages and files by definition; no flag or direction sentence |
| LOOKUPS-EXPLORER-151 | DELETE | no Direction groups, arrows or direction/README.md links (test_explorer_app::no_legacy) |
| LOOKUPS-EXPLORER-152 | KEEP | 70_route `TM.vaultLink(kind, key)` from d/vault.js (the vault's .tahoemap-paths.json and the results base) on token, drug, drug-dose and line pages; the explorer stage does not write d/vault.js yet: request explorer-app--2 (a) |
| LOOKUPS-EXPLORER-153 | OPTION-OFF | no fixed S phase / G2M / proteasome lists in the pages; suite tables appear only from xr/suite (About, Validation; with --with-suite-lists) |
| LOOKUPS-EXPLORER-155 | DELETE | REL_DOCS deleted; every column definition from d/docs.js (`TM.colDoc`) (test_explorer_app::no_legacy) |
| LOOKUPS-EXPLORER-156 | TEST | 80_gene shows the stored call / call_unscaled of tables/gene_dd; nothing recomputed (test_explorer_app::browser_values: 2,830 values of 283 rows bit for bit, call included) |
| LOOKUPS-EXPLORER-158 | DELETE | 80_gene: no arrow counts, no acts-on card; tab Comparisons lists the stored comparisons rows of the token |
| LOOKUPS-EXPLORER-159 | DELETE | alert regexes and GRADE_SHORT deleted (test_explorer_app::no_legacy) |
| LOOKUPS-EXPLORER-160 | DELETE | Direction tab deleted; tab Comparisons sortable by any column, default log10_q ascending |
| LOOKUPS-EXPLORER-161 | NUMBERS-ONLY | the reading sentence is gone; predicted z is not computed: the layout holds no all-token gene vector file (request explorer-app--2 (d)); deviation 3 |
| LOOKUPS-EXPLORER-162 | NUMBERS-ONLY | lfc_vs_dmso and lfc_vs_dmso_W0 under their stored names with the FileSpec definitions; the vehicle line beside the table; no 'rough' or 'sign check' |
| LOOKUPS-EXPLORER-165 | XREF | the token x drug-dose table holds the gene_dd columns (numbers, flag ids); annotations in the Cross-reference tabs (test_explorer_app::browser_xref: no xref column in it) |
| LOOKUPS-EXPLORER-166 | OPTION-OFF | no class filter in the pages |
| LOOKUPS-EXPLORER-168 | KEEP | 80_gene overview: 10 drug-doses with z > 0 and 10 with z < 0 with 'k of N (all: tab Drug-doses)' and a link to all rows |
| LOOKUPS-EXPLORER-169 | KEEP | partners tab: stored rows labelled 'k of N (of_n of relations/genes ...)'; the cosine with every token is not computed (no all-token vector file: request explorer-app--2 (d)); the pooled r with every token is (tab corr) (test_explorer_app::page_equals_relations) |
| LOOKUPS-EXPLORER-170 | XREF | partners tab: relations rows (numbers, flag ids); STRING, pathways, sets and pair records only in the Cross-reference tab (xr/g gene_pairs) (test_explorer_app::page_equals_relations) |
| LOOKUPS-EXPLORER-171 | XREF | validation module rows only in the module page's Cross-reference section (xr/m.js) |
| LOOKUPS-EXPLORER-173 | TEST | the page computes no robust z: the stored z_gene of every stored pair is shown (test_explorer_app::page_equals_relations: 100 rows equal relations/gene_relations) |
| LOOKUPS-EXPLORER-174 | FIX | 80_gene tab corr: pooled r from the gene buckets (gene_dd lfc), the file count and size printed before the reader clicks; no G x D file (test_explorer_app::browser_corr: corr tab rows against numpy) |
| LOOKUPS-EXPLORER-175 | KEEP | 80_gene tab Drug-doses states that fold changes are against the plate's drug-well median of the line, not the vehicle |
| LOOKUPS-EXPLORER-176 | NUMBERS-ONLY | 80_gene tab Baseline: expressed with its tables/line_effects definition, line_scale and line_center with their FileSpec definitions |
| LOOKUPS-EXPLORER-177 | KEEP | 80_gene tab Wells: w1, w1_raw, w2, position_effect, z_well, z_well_unscaled, position_n_donors_used, counts per well (test_explorer_app::browser_wells) |
| LOOKUPS-EXPLORER-179 | NUMBERS-ONLY | 82_dd tab Lines: DD_A, DD_Az, DD_beta, DD_rcor and their uncorrected twins with FileSpec definitions; the (dd, line) flag ids (dl_abundance_z_le, ...) in flag_ids |
| LOOKUPS-EXPLORER-180 | OPTION-OFF | no control-set list on drug pages; suite tables only from xr/suite |
| LOOKUPS-EXPLORER-183 | XREF | 81_drug tab Cross-reference: xr/dr parts (Tahoe and ChEMBL rows side by side, as stored); no disagreement sign, no class block (test_explorer_app::browser_xref) |
| LOOKUPS-EXPLORER-184 | XREF | 81_drug header: drug label and drug_rank; salt words are the stored reference/drugs and xref/crossref columns in the Cross-reference tab |
| LOOKUPS-EXPLORER-186 | KEEP | 81_drug tab genes: Simple shows the highest dose's z and lfc, the other columns counted as hidden |
| LOOKUPS-EXPLORER-187 | NUMBERS-ONLY | flag ids only; no trust words |
| LOOKUPS-EXPLORER-188 | FIX | 30_table: tm-flagged set by flag ids only (columns of role flag) |
| LOOKUPS-EXPLORER-189 | NUMBERS-ONLY | 82_dd tab Similar: cos_pooled is the cosine of the pooled drug-dose vectors, from -1 to 1; no reading words |
| LOOKUPS-EXPLORER-190 | DELETE | no Direction tabs on drug or drug-dose pages |
| LOOKUPS-EXPLORER-191 | KEEP | drug cosines with every drug and line cosines with every line computed in the page (81_drug, 83_line tab similar); drug-dose cosines with every drug-dose are the stored D - 1 rows of embed/drug_similarity (test_explorer_app::browser_similar) |
| LOOKUPS-EXPLORER-192 | FIX | 82_dd volcano: -log10 q from the stored DD_log10_q*, no clamp (50_plot) |
| LOOKUPS-EXPLORER-195 | TEST | 82_dd tab perline: the G x L table of the y file read per table page (sizes up to 16,384 rows), CSV built in blocks of 5,000 rows; browser_peak measures at real width (SKIP without the real-width output) |
| LOOKUPS-EXPLORER-196 | FIX | 20_load `batch` keeps reading after a failure; `TM.batchFailures` lists every failed file with 'k of N files' (corr, baseline, module members, line cosines) |
| LOOKUPS-EXPLORER-197 | NUMBERS-ONLY | 82_dd tab Lines: dl_sel_z_ge_and_n_genes_ge by id in flag_ids; no star, no row colour |
| LOOKUPS-EXPLORER-198 | OPTION-OFF | no positive-control list on drug-dose pages |
| LOOKUPS-EXPLORER-200 | XREF | similar drug-doses hold the embed/drug_similarity columns only; annotations of pairs in the Cross-reference tab (xref/crossref/drug_pairs) |
| LOOKUPS-EXPLORER-201 | KEEP | 82_dd tab Similar: without a pooled signature (every cos_pooled empty) the page says the stored rows are listed in row order |
| LOOKUPS-EXPLORER-203 | KEEP | line page lists hold every row (test_explorer_app::browser_line: 283 of 283) |
| LOOKUPS-EXPLORER-205 | NUMBERS-ONLY | module page: graph/modules row, pooled z, line z, members; no novel members, no map sentence |
| LOOKUPS-EXPLORER-206 | DELETE | no group page, pair arrows, pairDirection, arrows browse or About direction paragraph (test_explorer_app::no_legacy, ::routes_static) |
| LOOKUPS-EXPLORER-207 | TWIN | 84_misc pair page: per-line r over every drug-dose and over the fit set (embed/drugdoses in_fit), side by side (test_explorer_app::browser_corr) |
| LOOKUPS-EXPLORER-208 | KEEP | 84_misc pair page: pooled r over every drug-dose and over the fit set (test_explorer_app::browser_corr) |
| LOOKUPS-EXPLORER-209 | NUMBERS-ONLY | 84_misc pair page: expressed of both tokens in each line (tables/line_effects) |
| LOOKUPS-EXPLORER-210 | OPTION-OFF | 84_misc `TM.pages.list`: a gene list page per row of validation/sets; the suite lists' rows (and so their pages, headed `suite_list:<source>`, class tm-suite) exist only with `--with-suite-lists`; no question text (test_explorer_app::browser_suite: 20 suite list pages on the K:options base) |
| LOOKUPS-EXPLORER-211 | TEST | 84_misc `TM.memberCosines`: the members' embed/gene_unit from their x files (read on request), cosines by blocks of 64 members, per member mean, max and n, the mean over the pairs beside the stored mean_cos (test_explorer_app::set_page: 54 members equal numpy at 1e-9; a 500-member set in 1.8 s) |
| LOOKUPS-EXPLORER-212 | XREF | browse tables hold key tables and numbers (keys, tables/lines, embed/drugdoses, comparisons/line_sets); MoA, classes, ChEMBL in Cross-reference tabs |
| LOOKUPS-EXPLORER-215 | KEEP | 84_misc `#/doc/<name>`: docs texts of d/docs.js and validation/report.md as written |
| LOOKUPS-EXPLORER-216 | FIX | 90_csv `fname`: names above 72 characters cut and suffixed '-<8 hex of sha256(name)>' (test_explorer_app::csv_names) |
| LOOKUPS-EXPLORER-217 | KEEP | 90_csv f32 / f16 shortest exact text kept (test_explorer_app::browser_values, ::browser_perline) |
| REVIEW-DATA-DOCS-255 | FIX | docs/explorer.md rewritten: stage numbers, comparisons rows and cross-references; no arrows |
| REVIEW-DATA-DOCS-257 | NUMBERS-ONLY | docs/explorer.md: numbers by definition, flags as ids with rules |
| REVIEW-DATA-DOCS-258 | OPTION-OFF | docs/explorer.md section 2: cross-reference terms only when ticked; suite lists only with the option |
| REVIEW-DATA-DOCS-259 | FIX | docs/explorer.md: genotype records as recorded, 'no record' otherwise |
| REVIEW-DATA-DOCS-260 | FIX | docs/explorer.md: expressed by its rule (tables/line_effects definition) |
| REVIEW-DATA-DOCS-261 | FIX | no such word in docs/explorer.md (test_explorer_app::no_words) |
| REVIEW-DATA-DOCS-262 | XREF | docs/explorer.md names the Cross-reference tabs; numeric tables hold no xref column |
| REVIEW-DATA-DOCS-263 | XREF | docs/explorer.md: genotype in the line page's Cross-reference tab |
| REVIEW-DATA-DOCS-264 | FIX | docs/explorer.md: no arrow pages |
| REVIEW-DATA-DOCS-265 | FIX | no judgement word (test_explorer_app::no_words) |
| REVIEW-DATA-DOCS-267 | FIX | docs/explorer.md states what each value is |
| REVIEW-DATA-DOCS-268 | FIX | no class-match wording |
| REVIEW-DATA-DOCS-269 | XREF | docs/explorer.md: modules named M<id>; lists and classes in the module's Cross-reference section |
| REVIEW-DATA-DOCS-270 | OPTION-OFF | suite tables only with --with-suite-lists (xr/suite) |
| REVIEW-DATA-DOCS-271 | DELETE | no review or direction document in the docs list (d/docs.js texts are DOC_FILES of explorer.py) or in docs/explorer.md |
| REVIEW-DATA-DOCS-272 | TEST | tables show rows in the stored key order and break sort ties by it (30_table); test_explorer_rules::ties_label_free (explorer-data) checks the stored order; the page-text comparison of variants (--page-texts) shows the same rows |
| REVIEW-DATA-DOCS-273 | FIX | no arrow table helper in 84_misc or the doc |
| TESTS-159 | FIX | no literal bucket size: `TM.load.per(kind)` reads the divisor of d/paths.js; the tests use links.data_path and EXPLORER_PATHS (test_explorer_app::paths_js) |
| TESTS-175 | FIX | test_explorer_app::browser_links: the site's data volumes hard-linked (2,042 files, 0 copied); a copy above 1 GB is refused (SKIP) |
| TESTS-177 | FIX | test_explorer_app::browser_values, ::browser_perline, ::browser_units, ::browser_wells read arrays with mmap_mode='r' (one token's slab) |
| TESTS-178 | TEST | test_explorer_app::picks: token, drug-dose, drug, line, plate by key or by data (largest reads_total / n_cells), the zero-read token by reads_total == 0 |
| TESTS-179 | FIX | test_explorer_app: file URLs by pathlib.Path(p).as_uri() |
| TESTS-181 | FIX | test_explorer_app::browser_search: the zero-read token found and shown with no_reads_in_source |
| TESTS-182 | DELETE | test_explorer_app::browser_routes (54 routes, back, forward, unknown names), ::routes_static (links.GENE_TABS are gene tabs; no direction, arrows, group pages) |
| TESTS-183 | KEEP | test_explorer_app::browser_values (complete views, exact CSV), ::browser_filters |
| TESTS-184 | KEEP | test_explorer_app::browser_corr: pooled r, per-line r and the corr tab against numpy (1e-9 / 1e-6) |
| TESTS-187 | DELETE | test_explorer_app::browser_line: genetics from xr/l.js records as stored; every drug-dose with 'All N rows' |
| TESTS-188 | OPTION-OFF | test_explorer_app::browser_xref: no suite part without the option; annotations in the Cross-reference tab; lines by stored sel_z |
| TESTS-191 | NUMBERS-ONLY | test_explorer_app::browser_similar: cos values and ranks as stored; no 'most like', alert or tier text |
| TESTS-192 | FIX | test_explorer_app::browser_perline: per-token slab DDL_*[col], no argwhere over the whole tensor |
| TESTS-193 | FIX | test_explorer_app: every wait is on the readiness flag (`TM.ready`), no fixed sleep |
| TESTS-196 | DELETE | the Direction tab is deleted; its block (test_explorer_browser::t_review) is retired to test_explorer_app::browser_similar |
| TESTS-197 | KEEP | test_explorer_app::browser_timings: targets kept (boot 2 s, pages 3 s), FAIL beyond 3 x |
| REVIEW-DATA-DOCS-256 | FIX | docs/explorer.md: lfc_vs_dmso defined as stored (lfc plus the mean plate offset of the vehicle wells) |
| REVIEW-DATA-DOCS-266 | LABEL-FREE | docs/explorer.md: the neighbouring-well and annotation-comparison results are flag ids with rules, not tiers |
| LOOKUPS-EXPLORER-129 | XREF | 80_gene tab xref: the genotype records whose cols hold the token, as recorded, else 'no record'; 83_line tab xref the same per line (test_explorer_app::browser_line) |
| LOOKUPS-EXPLORER-172 | XREF | 80_gene tab xref 'Genotype units': every unit's D, D_uncorrected, T, T_unscaled, log10_p, log10_q at the token from xr/g (xref/genotype/response), by log10_q then geno_unit; no group mean (test_explorer_app::browser_units) |
| LOOKUPS-EXPLORER-202 | XREF | 83_line tab xref: records, genotype lines row, definitions and units with the line on a side, with their numbers; no natural-knockout column |
| TESTS-195 | XREF | test_explorer_app::browser_units reads xref/genotype/response at the token (replaces the heatmap group contrast) |
| LOOKUPS-EXPLORER-149 | FIX | 84_misc About, tab counts: every source table with rows in source and rows shown ('all N', or 0 of N with the listed reason), and the caps the stages applied (`TM.CAPS`: 11 parameters, each with its value, what it cuts, rows stored of rows possible as k of N, where all N are; request explorer-app--6 to declare them); the token's drug_line_top cells as k of D x L and its graph edges as k of G - 1 (test_explorer_app::browser_caps) |

## 4. Test results

All runs with `TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6` on the shared machine (load 7 to 11 while the long runs
went on in parallel). The pipeline runs of invariance and inert ran from a frozen copy of the branch at ea5a021a (the
page files are copied into explorer/web by the explorer stage of explorer-data; this package owns no stage); the page
texts of every kept output were then compared with the final page files (`--page-texts`, which writes the head's app
into a test copy of each output).

| check | status | numbers |
|---|---|---|
| `tests/test_explorer_app.py` (fix-step head, seed-0 OUT, `--options-out` the K:options base) | PASS 36, SKIP 1 | 11 static and 25 browser checks PASS (139 s); the review checks: top_k (5 top-k cases with the tie note and ranks; r at n 6 against numpy, NaN at n 4; R_MIN_N 5 in the pages and the docs), browser_twins (133 shown (value, twin) pairs in 75 default column sets of 56 routes, every table marked), browser_reachable (610 d/files.js rows with a kind linked on #/files; 132 data files opened, 610 parts shown; gene tab downloads 94 of 94 parts of x and g), browser_caps (k of D x L and k of G - 1; 11 caps in About), set_page (54 members of G2M_PHASE against numpy at 1e-9; mean over 1,431 pairs 0.894768098 against the stored mean_cos 0.8947681; a 500-member set in 1.8 s), browser_retained (0 decoded files kept after 6 pages that read many files, cache set to 1 MiB), browser_suite (8 suite tables and 20 suite gene list pages on the K:options base); routes 56 of 56; browser_timings boot 139 ms, token page 37 ms. SKIP browser_peak (DEFERRED; its dry run with `--scale-out` the seed-0 OUT, the 4 heavy pages and the 5 pages that read many files on request: PASS, cache peak 120.2 MiB of 300). The same 6 review checks run with the head test file against the reviewed page files (d3d4ec29): 6 FAIL |
| `tests/test_explorer_app.py` (reviewed head d3d4ec29, seed-0 OUT, `--options-out` the K:options base) | PASS 30, SKIP 1 | 10 static and 20 browser checks PASS (137 s): one_definition_js 4,581 lines of 14 JS files against 631 parameter and threshold names; no_words 3,825 texts of 19 files; paths_js 222 of 222 paths over 19 kinds equal links.data_path, d/paths.js equals EXPLORER_PATHS; tsf_js 1,967 of 1,967 arrays and columns of 24 files equal tsf_reader; flag_texts 357 of 357 renders over 119 registry entries equal flags.render; q_text 13 of 13 equal common.fmt_q; csv_names 4 of 4; browser_links 20 of 20 home links (2,042 data files hard-linked, 0 copied); browser_routes 56 of 56 routes, back, forward, unknown names; browser_search (zero-read token col:1218 found and flagged, key forms, cross-reference search only with ?xref=1); browser_line (27 genotype records as stored, 283 of 283 drug-doses); browser_xref (31 gene x drug-dose columns, none of role xref); browser_similar 282 rows in stored order; browser_wells 672 of 672 wells, 14 vehicle marks; browser_units 284 units in declared order; browser_values 2,830 of 2,830 values of 283 rows bit for bit; browser_filters (banner "Showing 0 of 283 rows; 283 of 283 rows hidden by"); browser_corr (pooled r 0.0276323605 over 283 drug-doses, per-line r of 18 lines and 40 corr-tab rows against numpy); page_equals_relations 100 rows; browser_heat 40,000 columns in 3 canvases [16384, 16384, 7232]; browser_map (map copy from file://, explorer_base '../'); browser_perline 25,470 cells against tensor/DDL_*; browser_layout 6 of 6; browser_timings boot 142 ms, token page 13 ms, drug-dose page 57 ms, line page 21 ms (targets 2,000 / 3,000 ms); browser_modes 4 of 4 (raw-like host, unreachable host, d/hosts.js missing, another run refused); missing_part (d/files.js moved at a web limit of 5.99 MiB, deleted: its error box); browser_suite 8 suite tables headed `suite_list:<name>` (K:options base). SKIP browser_peak: needs the real-width explorer (DEFERRED to integration, as explorer-data's test_scale of the explorer; at fixture width cache peak 5.2 MiB of 300 MiB, JS heap 22 MiB) |
| `tests/test_docs.py` (fix-step head) | PASS 17, FAIL 1 | FAIL generated_current only (README.md and docs/quick-start.md gen:test-commands gain the line of tests/test_explorer_app.py: the land step's regeneration, 8.5 item 5); docs/explorer.md passes every check |
| `tests/run_tests.py --seed 0` in the fix step | not rerun | the fixes change the page files, docs/explorer.md and this package's test file only; their checks ran above (test_explorer_app, test_contract --static, test_docs, page texts); the land step reruns run_tests (8.5) |
| `tests/test_contract.py --static` (fix-step head; the same before) | PASS 23, FAIL 1, LEGACY 7 | 31 checks; FAIL deprecated_unused (standing: tahoemap.cli uses EFFECTS_VERSION, ...; not this package's files); line_length 0 problems (120 files); no_model_names 0 problems (179 files); retire_entries 0 problems |
| `tests/run_tests.py --seed 0` (frozen ba86298a, workdir W/rt2) | 542 PASS, 8 FAIL, 6 SKIP, 0 WARN, 12 LEGACY, 81 RETIRED, 0 RETIRED_PENDING | test_explorer_app in it: 29 PASS, 2 SKIP (browser_suite: no options output in run_tests; browser_peak). FAILs, none in this package's files: `test_explorer_browser::setup` (calls the removed `explorer.write_app` before any block: request explorer-app--4; its 17 blocks are retired to this package's checks and are not emitted); `test_contract::deprecated_unused` (standing); `test_contract::lists_off_on:with_suite_lists` (xref/crossref/suite_class_index values not labelled: xref-owned, explorer-data--4); `test_harness::compare_memory` (time bound at load 9: explorer-data--3); `test_tables_rules::phase_memory` x2 (tables-owned trace bounds); `test_docs::generated_current` (land step 8.5 item 5: README.md and docs/quick-start.md gen:test-commands gain the line of tests/test_explorer_app.py; a regeneration in a scratch checkout of the head changes only these two lines); `test_xref_genotype::planted_genotype` (xref-owned); `test_export::publish_ps1_end_to_end` (its replacement is SKIP for PowerShell missing and the runner turns a SKIP replacement into FAIL: request explorer-app--3). The earlier run_tests_1 (code of 09:40) also failed explorer_paths (two 'xr/l.js' / 'xr/m.js' literals in messages, fixed: PASS) and export_lists / release_assets (the export refuses page files changed while it ran: my edits during that run; PASS in run_tests_2) |
| invariance `--to explorer` (base 11.3 min, peak 1.18 GB) | 10 PASS of 10 | R SAME 288,837, XREF_LABEL 8,394; N SAME 290,691, RULE 6,432; K SAME 290,850, RULE 6,271; K:options SAME 320,452, RULE 10,439; P SAME 295,654; D SAME 295,724, OPTION 52; S SAME 295,779; X SAME 2,066, OPTION 1 (schema_complete only, by design); chunks:min SAME 295,779; chunks:7 SAME 295,779; DIFF 0 in every variant (1,195 to 1,500 s each) |
| inert `--to explorer` | 7 PASS, 1 FAIL (request-caused) | blank PASS (flag units changed 5,930, SAME 249,140); random:1 PASS (31,008; 243,793); extreme PASS (10,439; 246,967); blank:options PASS (6,520; 280,423); random:1:options PASS (32,685; 274,717); min_cells FAIL: DIFF 1 in each of its two runs, `stages/explorer.json` info.run (the run id of the explorer stamp: request explorer-data--5, as in explorer-data's delivery; OPTION 2,057, flag units changed 36); extreme:options PASS (10,863; 278,250) in its rerun (its first run read the options base while test_invariance's K:options rebuilt it in the same work folder: FileNotFoundError, not a comparison) |
| page texts after the review fixes (fix-step head) | PASS in every required variant and mode | R 53 SAME, 6 XREF_LABEL; N 53 SAME, 5 RULE; K 53 SAME, 5 RULE; K:options 53 SAME, 5 RULE; D 53 SAME, 7 OPTION; P 53 SAME; S 53 SAME; chunks:min 53 SAME; inert blank (26 pages with flag text changed), random:1 (29), extreme (23), min_cells 1 and 100000 (1 OPTION, 3), blank:options (25), random:1:options (29), extreme:options (22): 0 DIFF everywhere. A first rerun of the inert modes found 2 DIFF: the source bytes printed in the new read buttons (run facts), now marked tm-runfact |
| page texts (`--page-texts`, 53 pages: home, every gene tab, drug, drug-dose, line, module, plate, set, unit, pair, browse, files, about, doc) | PASS in every required variant and mode | R: 0 DIFF, 53 SAME, cross-reference blocks 2 SAME, 6 XREF_LABEL (3,265 labels mapped); N: 53 SAME, 3 SAME + 5 RULE (published-list fits by symbol, ChEMBL names of the renamed cache, record digests, list enrichment); K: 53 SAME, 3 + 5 RULE; K:options: 53 SAME, 3 + 5 RULE; P: 53 SAME (token ids mapped through `tm-token`), 8 SAME; D: 53 SAME, 7 OPTION (the `tm-option` vehicle line and the stage options in force); S: 53 SAME; chunks:min: 53 SAME; inert blank 53 SAME (28 pages with flag text changed), random:1 (30), extreme (25), min_cells --min-cells 1 and 100000 (53 SAME, 1 OPTION, 3), blank:options (27), random:1:options (30), extreme:options (24). X (not required: surfaces compared by schema_complete only): 49 SAME, 5 DIFF, all from its `--with-suite-lists` (file inventory 700 against 676 files, About counts 371 against 364 tables, 119 against 109 flag entries, the stage options) |
| scale (contract 9 item 6) | not applicable | the package owns no stage; the page memory is bounded by the 300 MiB cache (browser_peak above) |
| static (rule checks over the changed files) | PASS | 27 files changed against finalized; 0 Python lines over 120 characters; 0 model-name hits in code and docs; 0 key-like strings; no file of another package changed |

Measured times (seed-0 fixture, load 7 to 11): page boot 142 to 245 ms; a token page 13 to 72 ms; a drug-dose page
55 to 80 ms; a line page 21 to 39 ms; the whole package test 122 to 137 s; a page-text comparison of 53 pages about
4 min.

## 5. Contract parts added

`tahoemap/schema_parts/explorer_app.py`: `PACKAGE = "explorer-app"` only (70-surfaces 12.1: the page files are
FileSpecs of `schema_parts/explorer_data.py` by pattern, written by the explorer stage). No FileSpec, flag, option,
parameter, command, xref use, axis, entity or label rule.

## 6. Retire entries (tests/retire/explorer-app.txt)

| block | replacement | reason |
|---|---|---|
| test_explorer_browser::t_modes | test_explorer_app::browser_modes | LOOKUPS-EXPLORER-134, -135, TESTS-179 |
| test_explorer_browser::t_search | test_explorer_app::browser_search | TESTS-181, LOOKUPS-EXPLORER-144 |
| test_explorer_browser::t_alias | test_explorer_app::browser_search | LOOKUPS-EXPLORER-144 |
| test_explorer_browser::t_routes | test_explorer_app::browser_routes | TESTS-182, CORE-61 |
| test_explorer_browser::t_complete | test_explorer_app::browser_values | TESTS-183, -177 |
| test_explorer_browser::t_downloads | test_explorer_app::browser_values | TESTS-183, CORE-61 |
| test_explorer_browser::t_filters | test_explorer_app::browser_filters | TESTS-183 |
| test_explorer_browser::t_corr | test_explorer_app::browser_corr | TESTS-184 |
| test_explorer_browser::t_mg53 | test_explorer_app::browser_search | TESTS-181, -178 |
| test_explorer_browser::t_moved | test_explorer_app::missing_part | LOOKUPS-EXPLORER-136 |
| test_explorer_browser::t_map | test_explorer_app::browser_map | request map--1 |
| test_explorer_browser::t_perline | test_explorer_app::browser_perline | TESTS-192, -177 |
| test_explorer_browser::t_pages | test_explorer_app::browser_line | TESTS-187, -178, CORE-61 |
| test_explorer_browser::t_wave2 | test_explorer_app::browser_xref | TESTS-188 |
| test_explorer_browser::t_review | test_explorer_app::browser_similar | TESTS-191, -194, -196, LOOKUPS-EXPLORER-128 |
| test_explorer_browser::t_layout | test_explorer_app::browser_layout | layout with the new pages |
| test_explorer_browser::t_timings | test_explorer_app::browser_timings | TESTS-197, -193 |

`until` is `-` for every entry. The four entries of tests/retire/core.txt for test_explorer_browser blocks (until
explorer-app) end with this package's landing; the entries above cover those blocks.

## 7. Deprecated names, legacy units

None kept or added (the pages are not imported by any module).

## 8. need() at REAL_DIMS

The package owns no stage (contract 9 item 6 does not apply). The pages' memory: the page cache is bounded at 300 MiB
(`TM.load.CACHE_MB`); `test_explorer_app::browser_peak` measures the cache and heap peak on the real-width explorer
(DEFERRED: section 4).

## 9. Requests filed (open)

| request | owner | what | effect while open |
|---|---|---|---|
| `explorer-app--1` | explorer-data | `links.GENE_TABS` gains "wells" | the gene page has the Wells tab; links built by `links.gene` cannot name it; routes_static reports it |
| `explorer-app--2` | explorer-data | (a) `d/vault.js` TAHOE_VAULT({base, paths}); (b) `d/keys.js` lines_labels; (c) `d/core.js` citation; (d) `t/embed.gene_unit_all.js` and `t/embed.drugdose_vectors_all.js` (all-token vectors); (e) EXPLORER_PATHS kind "xsearch" for `xr/search.js` | the pages already read each when present; today: no vault links, lines found by cell name only after the line files are read, no "How to cite" block, predicted z (LOOKUPS-EXPLORER-161), the cosine with every token (-169) and set-member cosines (-211) not computed, cross-reference search read from the fixed path |
| `explorer-app--3` | harness | `run_tests.retired_status`: a SKIP replacement gives SKIP, not FAIL | test_export::publish_ps1_end_to_end FAILs where PowerShell is missing |
| `explorer-app--4` | harness | `test_explorer_browser::setup` calls the removed `explorer.write_app` | one FAIL wherever Playwright is installed, although all 17 blocks are retired |
| `explorer-app--5` | explorer-data | (a) m part of the module's graph/nodes rows (spec 6.3 members); (b) whole files of comparisons/line_sets (t) and xref/genotype/units (xv) rows; (c) p part of the set tests at the dd (spec 6.3 cmp) | the pages read each when present; today the module members, line sets, units and set tests at a dd are read from every g, cs or xu file on request (button with the count), keeping only the rows shown |
| `explorer-app--6` | contract, explorer-data | caps declared (`Param.kind = "cap"` with the source and N) and written to d/core.js | About lists the caps from the page's table TM.CAPS (11 parameters) |

No request was addressed to explorer-app (plan/requests in the main checkout and in the worktree: none with
`OWNER PACKAGE: explorer-app`).

## 10. Deviations and known limits

1. `links.GENE_TABS` lacks "wells" (request --1): the page has 10 tabs, the link module 9.
2. Vault links, line look-up labels, the citation block and the xsearch kind wait for request --2 (a), (b), (c), (e);
   the code that reads them is in place (`TM.vaultLink`, `TM.setupData` lines_labels, home citation,
   `TM.loadSearch`).
3. Values that need every token's vector are not computed (request --2 (d)): predicted z and the full cosine list of
   a token. The stored partner rows (relations) are shown with their k of N. Set-member cosines need only the members'
   vectors (each token's x file holds embed.gene_unit): the gene list pages compute them (review EA-R8).
8. The pages that read many files (module members, line sets, genotype units, set tests at a drug-dose, pooled r) read
   them on request with the count printed and keep only the rows shown, until explorer-data writes the parts of
   request --5; at REAL_DIMS a module's members read 3,920 gene buckets and the line sets 201 set files.
9. The caps list of About is the page's own table (TM.CAPS) until the stages declare their caps (request --6).
4. browser_peak at real width is DEFERRED to integration (needs the 62,713-token explorer of tests/test_scale.py).
5. The per-target projection of comparisons is not in the explorer-data layout (explorer-data known limit 3); the
   comparisons tabs show the stored set rows.
6. A run without the optional `d/vault.js` logs one console error for the absent script tag (the page itself shows
   no error and no vault link).
7. The inert `min_cells` mode fails on one unit outside this package (stages/explorer.json info.run, request
   explorer-data--5).

## 11. Review responses (fix step, contract 8.1 step 6; full answers in plan/reviews/explorer-app.md)

Each finding was reproduced on the reviewed code (d3d4ec29) before the fix; the 6 new checks fail on the reviewed page
files and pass on the head.

| finding | answer | the check that would have caught it |
|---|---|---|
| EA-R1 (blocker) data shown on no page | fixed: route `#/file/<kind>/<key or name>` (every part of any data file; JSON sources printed as stored; large files on request), linked from every d/files.js row with a kind and the d/ page files; `d/fdr.js` linked from the Partners tab; the other `d/embed.js` parts under browse drug-doses; the gene tab Downloads holds every part of the token's x and g files | `browser_reachable` (610 of 610 rows shown; 94 of 94 parts of x and g) |
| EA-R2 (major) twins hidden in default views | fixed at the root: `TM.twinOrder` puts every R9 twin after its value in every table and Simple presets keep the twins; dd and drug presets name them; the top lists show q unscaled and call_unscaled | `browser_twins` (133 pairs in 75 default column sets; tables without marks fail) |
| EA-R3 (major) module members keep decoded buckets | fixed: module's rows copied (`TM.rowCopy`), no bucket kept; the m part 'members' read when present (request explorer-app--5 (a)) | `browser_retained` (0 kept; the reviewed pattern keeps 50 of 77 buckets), `browser_peak` opens the members |
| EA-R4 (major) every cs / xu file loaded and kept | fixed: `TM.sets.all` / `TM.units.all` gone; `TM.blockRows` reads a whole source file when routed, else every file on request (count and source bytes printed) copying the rows shown; dd comparisons copy the values at the dd or read the p part (request explorer-app--5 (b), (c)) | `browser_retained` (0 kept after 5 pages), `browser_peak` opens the 4 pages |
| EA-R5 (minor) top-k lists without tie note and rank | fixed: `TM.topK` / `TM.topKText` ("(+t tied with row k)", "2=") in the gene and dd overview lists | `top_k` (5 cases) |
| EA-R6 (minor) capped tables without k of N; caps by name pattern | fixed: drug_line_top k of D x L, graph edges k of G - 1 with K_EDGES; About caps from the table TM.CAPS (11 caps with value, k of N, where all N are), no pattern; declared caps requested (explorer-app--6) | `browser_caps` |
| EA-R7 (minor) two minimum n for one r | fixed: `TM.R_MIN_N = 5` and one computation (`TM.pearson`, `TM.rFromSums`) for every r; docs section 5 states it once | `top_k` (r against numpy, NaN below 5, no r computed elsewhere, docs), `browser_corr` |
| EA-R8 (minor) no control-set pages; wrong reason | fixed: gene list pages `#/list/<vlist>` (suite lists only with the option, headed suite_list:) with members and member cosines by blocks from the members' x files; `#/list/cols/...` for any tokens; deviation 3 corrected | `set_page` (numpy, 500 members timed), `browser_suite` (20 suite list pages) |

