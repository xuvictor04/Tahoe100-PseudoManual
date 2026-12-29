# Notes: explorer-app (round 8, build step)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/explorer-app (branch obj/explorer-app from finalized 50458251).
Work folder W: /tmp/claude-0/s/755430931814/scratchpad/work/explorer-app (fixture W/out_seed0 from
`run_tests.py --seed 0 --workdir W --only zz_none_zz`; site copies W/site0 by scratchpad/tools/mksite.sh).

## Status (update at each save)
- 08:55 started fresh (no worktree, branch or bundle). No open requests addressed to explorer-app.
- 09:30 the 14 JS files, index.html, app.css rewritten for the explorer-data layout; every route draws with no
  script error on the seed-0 fixture (smoke: scratchpad/tools/smoke.py over ~60 routes).
- Tooling: node 22 at /opt/node22/bin/node; `pip install playwright==1.63.0` (matches the preinstalled browsers of
  /opt/pw-browsers, revision 1243; 1.66 wanted 1260 and its bundled launch failed). A new container needs the same
  pip install (tests SKIP without it).

- 10:10 tests/test_explorer_app.py written: 10 static checks (node) + 18 browser checks + browser_modes/missing_part/
  browser_peak; all PASS on W/out_seed0 except browser_peak (SKIP: needs the real-width explorer of test_scale).
  schema_parts/explorer_app.py (marker), tests/retire/explorer-app.txt (17 test_explorer_browser blocks),
  docs/explorer.md rewritten. run_tests --seed 0 running in W/rt (log W/logs/run_tests_1.log).

- 10:00 requests filed: explorer-app--1 (explorer-data: GENE_TABS 'wells'), --2 (explorer-data: d/vault.js,
  d/keys.js lines_labels, d/core.js citation, t/ all-token vector files), --3 (harness: SKIP replacement -> SKIP),
  --4 (harness: test_explorer_browser::setup calls the removed explorer.write_app: FAIL wherever a browser exists,
  since explorer-data landed; not retirable: not in blocks.tsv).
- Background runs (W/logs): run_tests_1.log (run_tests --seed 0, workdir W/rt), invariance.log (test_invariance --to
  explorer --keep --workdir W; outputs kept in W/inv/<v>). Afterwards: page texts (test_explorer_app.py --page-texts
  W/inv/base/out W/inv/<v>/out --variant <v>), browser_suite on the K:options output, inert --to explorer.
- test_contract --static: 31 checks PASS 23, FAIL 1 (deprecated_unused: standing, not this package), LEGACY 7.

- 10:05 the first invariance/inert runs were stopped (inert --reuse-base rebuilt W/inv/base under the running
  invariance because HEAD had moved). Restarted from a frozen worktree
  /tmp/claude-0/s/755430931814/scratchpad/wt/explorer-app-frozen1 (detached at ea5a021a) by W/logs/long_runs.sh:
  invariance --to explorer --keep, then inert --to explorer --keep --reuse-base; done-marker W/logs/long_runs.done.
  Rule: never run --reuse-base from the moving worktree while a long run uses the same workdir.
- test_explorer_app on W/out_seed0: 29 PASS, 2 SKIP (browser_suite: needs the K:options output; browser_peak: needs the
  real-width explorer, deferred like explorer-data's test_scale).

- 10:30 run_tests_1 (code of ~09:40) FAILs so far: test_explorer_browser::setup (request --4), deprecated_unused
  (standing), lists_off_on:with_suite_lists (explorer-data--4, xref-owned), explorer_paths (2 path literals in JS
  messages: fixed in cd2c9583, PASS on W/out_seed0), compare_memory (explorer-data--3 time bound). A final run_tests
  from the final code is still to do (fresh workdir W/rt2).

- 10:50 page texts (test_explorer_app.py --page-texts BASE VAR --variant V [--inert], workdir W/pt): R PASS
  (53 SAME, 6 XREF_LABEL), inert blank PASS (53 SAME, 28 pages flag text changed). Pages now mark flag-role values
  tm-flag and run facts (file sizes) tm-runfact. Invariance R PASS (SAME 288,837, DIFF 0); inert blank PASS.

- 11:10 page texts by structure: R PASS (53 SAME, 6 XREF_LABEL), N PASS (53 SAME, 5 RULE xref blocks), inert blank
  PASS, random:1 PASS. Invariance R, N PASS; inert blank, random:1 PASS.

- 11:20 page texts inert extreme PASS (25 pages flag text changed). Ledger of results:
  /tmp/claude-0/s/755430931814/scratchpad/tools/ledger.txt; delivery generator scratchpad/tools/delivery.py
  (items.py, delivery_head.md, delivery_tail.md, results.md).

- 11:40 run_tests_1 done: 539 PASS, 14 FAIL, 6 SKIP, 12 LEGACY, 78 RETIRED. FAILs not of this package's code: browser
  setup (request --4; the 17 retired blocks are then not emitted at all), deprecated_unused, lists_off_on (explorer-
  data--4), compare_memory (explorer-data--3), tables phase_memory x2, test_docs generated_current (land step),
  xref_genotype planted_genotype, test_export::publish_ps1_end_to_end (SKIP replacement: request --3); caused by my
  edits during the run: explorer_paths (fixed), export_lists / release_assets and their 3 test_export blocks (the
  export refuses app files changed after the explorer ran). Final run_tests_2 started from frozen worktree
  /tmp/claude-0/s/755430931814/scratchpad/wt/explorer-app-frozen2 (ba86298a), workdir W/rt2, log W/logs/run_tests_2.log.
- Invariance R, N, K PASS; inert blank, random:1, extreme PASS; page texts R, N, K, blank, random:1, extreme PASS.

- 12:00 final code test_explorer_app: 29 PASS, 2 SKIP. Page texts (final code) R, N, K, P, blank, random:1,
  extreme PASS. Invariance P PASS. Waiting: D, S, X, K:options, chunks; inert min_cells and the options modes.

- 12:05 invariance D PASS (OPTION 52); page texts D PASS (7 OPTION), min_cells PASS (1 OPTION after the About
  stage options were marked tm-option). test_inert::min_cells FAIL only on stages/explorer.json info.run
  (request explorer-data--5, as in explorer-data's delivery).

- 14:15 inert extreme:options rerun PASS (10,863 changed, SAME 278,250); its page texts PASS (24). Delivery complete and committed. DONE except the structured result.
- 14:00 STATE: every item done (110, table in the delivery); delivery committed (78a61b52 on finalized via wip_save)
  with results, requests, limits. Final test_explorer_app with --options-out W/inv/base_options: 30 PASS, 1 SKIP
  (browser_peak). Invariance 10/10 PASS; page texts PASS in every required variant/mode. LEFT: inert
  extreme:options rerun (log W/logs/inert_extreme_options.log, from frozen1) + its page texts
  (`--page-texts W/inv/base_options W/inert/extreme_options/out --variant extreme:options --inert`), then fill
  EXTREME_OPTIONS_* in scratchpad/tools/results.md, `python3 scratchpad/tools/delivery.py`, commit, wip_save,
  return the structured result (requests_written explorer-app--1..--4).

## Design as built (pages)
- 20_load: d/paths.js (TM.path formats EXPLORER_PATHS patterns; Python // and 0Nd with sign), d/volumes.js (binary
  search on first paths per family), d/hosts.js (local ../<volume>/ by script, then the host by fetch); split files
  <path>.part<k>.js joined; moved web parts read from data volumes; run id check; LRU 300 MiB, meta pinned.
- 30_table: table with rank column (competition rank, "2=" ties), flag chips tm-flag, row marker tm-flagged, legend
  "Flags:" in tm-flag; TM.parts: generic part views (table rows of a key, array slices with block axis), docs from
  d/docs.js, key links + labels, q from log10 twin; TM.flagRender = flags.render with Python number formatting.
- Pages: gene (tabs overview, drugs, lines, corr (pooled r: reads every g bucket on click), partners, comparisons,
  baseline, wells, xref (+ genotype units from xr/g response arrays), downloads; sub-pages line/drug/dd), drug, dd,
  line, module, plate, set, unit, pair, browse (genes, drugs, drugdoses, lines, modules, plates, sets), files, about
  (run, counts, flags, validation), doc, downloads, search (labels; xref terms only when ticked).

## Known limits / deviations so far
- links.GENE_TABS lacks "wells" (spec 6.4 adds a Wells tab): the page has it; request explorer-app--1 to explorer-data.
- No G x K gene-vector file and no all-dd vector file in the layout: predicted z and the full cosine list of every
  token are not computed in the page (stored partners shown with k of N); pooled r reads every gene bucket on click.
- Module members need every gene bucket (graph/nodes rows are in g): button reads them.
- No citation record in d/core.js (common.CITATION not written by explorer-data).

## Left
- tests/test_explorer_app.py, tests/retire/explorer-app.txt, tahoemap/schema_parts/explorer_app.py, docs/explorer.md
- acceptance runs; delivery.

## Ledger (page texts and runs)
- page_texts R: PASS 0 DIFF, 53 SAME, cross-reference blocks 2 SAME, 6 XREF_LABEL
- page_texts N: PASS 0 DIFF, 53 SAME, cross-reference blocks 3 SAME, 5 RULE (published-list fits by symbol, ChEMBL names of the renamed cache, record digests, list enrichment)
- page_texts inert blank: PASS 0 DIFF, 53 SAME, 28 pages flag text changed
- page_texts inert random:1: PASS 0 DIFF, 53 SAME, 30 pages flag text changed
- page_texts inert extreme: PASS 0 DIFF, 53 SAME, 25 pages flag text changed
- page_texts K: PASS 0 DIFF, 53 SAME, cross-reference blocks 3 SAME, 5 RULE (lists matched by symbol, ChEMBL names, record digests, enrichment)
- page_texts P: PASS 0 DIFF, 53 SAME, cross-reference blocks 8 SAME
- inert min_cells (test_inert): FAIL only stages/explorer.json info.run (request explorer-data--5, contract-owned stamp FileSpec); DIFF 1 in each of the two runs
- page_texts inert min_cells (--min-cells 1 and 100000): PASS 0 DIFF, 53 SAME, 1 OPTION (About stage options), 3 pages flag text changed
- page_texts D: PASS 0 DIFF, 53 SAME, 7 OPTION (the tm-option vehicle line and stage options), cross-reference blocks 8 SAME
- page_texts S: PASS 0 DIFF, 53 SAME, cross-reference blocks 8 SAME
- browser_suite on W/inv/base_options (--with-suite-lists --with-tahoe-de --exclude-plates): PASS, 8 suite tables headed suite_list:<name>
- page_texts inert blank:options (base_options vs blank_options): PASS 0 DIFF, 53 SAME, 27 pages flag text changed
- page_texts X: 49 SAME, 5 DIFF, 8 XREF_LABEL; not required (contract 5.7: variant X compares the surfaces only by schema_complete); every DIFF follows --with-suite-lists of X: the file inventory (700 vs 676 files), About counts (371 vs 364 tables), flag entries (119 vs 109), stage options
- page_texts chunks:min: PASS 0 DIFF, 53 SAME, cross-reference blocks 8 SAME
- page_texts inert random:1:options: PASS 0 DIFF, 53 SAME, 30 pages flag text changed
- inert extreme:options first run: FAIL FileNotFoundError (W/inv/base_options/explorer/web/README.md): test_invariance's K:options was rebuilding the shared base_options at the same time (my two runs in one workdir); to be rerun after the invariance run
- invariance chunks:7 PASS (SAME 295779)
- invariance K:options PASS (SAME 320452, RULE 10439, 1195 s); all 10 variants PASS
- page_texts K:options (base_options vs K_options): PASS 0 DIFF, 53 SAME, cross-reference blocks 3 SAME, 5 RULE; first run had 1 DIFF: the About stage options hold the --exclude-plates plate label (plate1 vs its permuted plate4), now label-mapped like the page text; D rechecked: PASS 7 OPTION
- page_texts inert extreme:options: PASS 0 DIFF, 53 SAME, 24 pages flag text changed
- inert: 7 PASS (blank, random:1, extreme and the three :options), min_cells FAIL only info.run (explorer-data--5)

## Independent review
- 14:30 started (head d3d4ec29). Scratch: <scratch>/review/explorer-app. test_explorer_app rerun on W/out_seed0 with
  --options-out W/inv/base_options: 30 PASS, 1 SKIP (browser_peak), 121 s. no_words, one_definition_js PASS.
- Candidate findings (being checked): default 'Simple columns' presets show corrected values without their twins
  (81_drug.js:51 z/lfc without z_unscaled/lfc_W0; 82_dd.js:36 call without call_unscaled).
- 14:55 confirmed: (F1 major) no page shows the 69 t/ whole files, d/fdr.js, or d/embed.js parts components/contexts/
  broad_components (grep: no TM.load.file('t', ...); 'What is where' lists kind t with no route to open it).
  (F2 major) twins hidden in default views: dd Tokens tab Simple = call w/o call_unscaled; drug Tokens-by-dose
  Simple = z, lfc w/o z_unscaled, lfc_W0; gene overview gddList q w/o log10_q_*_unscaled; dd overview topList call
  and q w/o twins. (F3 major, scale) module 'list every member' keeps [g, i] refs: up to MAX_MODULE=300 decoded
  buckets (~3.4 MB each at real D) held beyond the 300 MiB cache. Checked OK: drug cosines 95/95, line cosines
  18/18 vs numpy; module pooled z (module ids 1-based, row m-1) equal.
- 15:15 (F4 major, scale) TM.sets.all() (dd Comparisons, line Comparisons, browse sets) and TM.units.all() (line
  xref) load every cs / xu file and keep them in a cached promise: at REAL_DIMS S = 20,060 sets -> 201 cs files,
  fixture decoded bytes (cs/000.js 22.97 MB for 86 sets, 84,449 response rows: 151 B/row, baseline 82 B/row,
  arrays ~134 B per set x dd) give ~27 MB per real cs file, ~5.4 GB decoded and ~3 GB downloaded, all retained.
  Explorer-data has no p 'cmp' part and no m 'members' part (spec 6.3); explorer-app filed no request for them.
  Running: page texts K and inert random:1 rerun (review/pt_K.log, pt_rnd.log).
- 14:30 (clock; earlier entries' times were estimates) F1 widened: the gene page draws no generic view of its x/g
  files: x parts embed.gene_vectors(+_unscaled, _with_broad), gene_unit(+halves, _with_broad), broad_gene_loading,
  component_gene_rank and the g flag record tables appear on no gene tab (review/tools/reach.py over the 10 tabs).
  Page texts rerun: K PASS (53 SAME, 5 RULE), inert random:1 PASS. Minor so far: top-k lists without the R4 tie note
  ('+t tied with row k'); capped stored tables without k of N (drug_line_top 'rows stored', graph edges); pooled r
  n >= 3 (corr tab) vs n >= 5 (pair page); control-set pages absent with --with-suite-lists (-210/-211).

### Findings (final, 14:27 UTC; full text: <scratch>/review/explorer-app/review.md, copied to plan/reviews/explorer-app.md by the fix step)
#### EA-R1: blocker: some data the explorer files hold is shown on no page
- Files and lines: `tahoemap/explorer_app/js/84_misc.js:411-430` (the files page), `js/80_gene.js` (the gene tabs),
  `js/20_load.js` (`TM.load.file` is never called with kind `t`; `TM.load.meta('fdr')` is never called).
- Rule: brief 1 ("An HTML explorer linking all information ... DO NOT HIDE INFO"); A4; 70-surfaces R19 as the page
  side of it; docs/explorer.md section 3 says "Every page draws the parts of the data files of its entity".
- Problem: the pages cannot show this data:
  (a) the 69 whole files of kind `t` (`data_1/t/*.js`: atlas build_info, the 21 atlas/pseudobulk group files,
  comparisons controls and 12 flag tables, the info.json files, embed components, context_vectors (+ twins),
  singular values, graph communities, relations fdr_curve, the *_parts.json, ...). The files page lists them with
  kind `t` and their part ("the explorer kind and part that show it") but gives no way to open them.
  (b) `d/fdr.js` (relations/fdr_curve) is never read.
  (c) `d/embed.js` parts `embed.components`, `embed.contexts`, `embed.broad_components`: only `embed.drugdoses` is drawn.
  (d) on the gene page, the token's x-file parts `embed.gene_vectors`, `_unscaled`, `_with_broad`, `embed.gene_unit`,
  `_half1`, `_half2`, `_with_broad`, `embed.broad_gene_loading`, `embed.component_gene_rank` and the g-file flag record
  tables (`*_record`) are on none of the 10 tabs. The dd, line, plate and module pages have an "Every part of this file"
  section; the gene page has none.
- Check: `grep -n "file('t'\|meta('fdr')\|embed.components\|gene_vectors\|gene_unit" tahoemap/explorer_app/js/*.js`
  finds nothing. `ls OUT/explorer/data_1/t | wc -l` gives 69. `tools/reach.py` opens the 10 gene tabs of col:0 and looks
  for every part name of `x/00/00000.js` and `g/00/0000.js`: 24 of 73 x parts and 8 of 21 g parts are not found. The
  plate page covers `plate_ratio_gene*`, `plate_scale_gene`, `slot_median`, and the token header covers the flag ids,
  which leaves (d).
- Fix: add one generic route `#/file/<kind>/<key or name>` that loads `TM.load.file(kind, key)` (or `TM.load.meta(name)`
  for `d/` names) and draws `TM.parts.fileView(sh, {open: () => true})`. Link every `d/files.js` row that has a kind to
  it from the files page. Add to the gene page (tab `downloads`, or a closed "Every part of this token's files" section
  in the overview) `TM.parts.fileView(x, {pos: <token slice>})` and `TM.parts.fileView(g, {key: col, keyCols: ['col',
  'col_a', 'col_b']})`, as the other entity pages do. Add a browser check `browser_reachable`: for every `d/files.js` row
  with a kind, open its route and find `[data-part="<part>"]`. FAIL when one is missing; print the counts by status.

#### EA-R2: major: default views show corrected values without their twins
- Files and lines: `js/82_dd.js:36` (the Tokens tab's Simple preset `['lfc', 'lfc_W0', 'z', 'z_unscaled', 'call']`:
  `call` without `call_unscaled`); `js/81_drug.js:51` (the Tokens by dose tab's Simple preset shows `z` and `lfc` of the
  highest dose without `z_unscaled` and `lfc_W0`); `js/80_gene.js:93-108` (the overview lists print q from
  `log10_q_up/down` without `log10_q_up/down_unscaled`); `js/82_dd.js:48-66` (the overview lists show q and `call`
  without `log10_q*_unscaled` and `call_unscaled`).
- Rule: D1; 70-surfaces R9 ("A corrected value is shown with its twin in the next column or after it in parentheses");
  docs/explorer.md ("a corrected value is shown with its uncorrected twin beside it"; drug `genes`: "z and lfc with twins").
- Check: `tools/peek.py "#/dd/dd:5/genes" "#/drug/drug:3/genes"` shows the header rows `rank col lfc lfc_W0 z z_unscaled
  call` ("15 of 21 columns hidden") and `rank col z 5 (dd:9) lfc 5 (dd:9)` ("10 of 13 columns hidden"). In the fixture,
  `tables/gene_dd.parquet` holds `log10_q_up_unscaled` and `log10_q_down_unscaled`, so the gene overview can show them.
- Fix: put the twins in the presets: `82_dd.js:36` add `'call_unscaled'`; `81_drug.js:51` `simple: top && ['z',
  'z_unscaled', 'lfc', 'lfc_W0'].indexOf(n) >= 0`. Add a column "q unscaled (from log10_q)" to `gddList` (from
  `log10_q_up_unscaled` / `log10_q_down_unscaled`) and to the dd `topList` (from `DD_log10_q{up,dn}_unscaled`), and add
  `call_unscaled` to `topList`. Add a check (node or browser): in every default column set, each shown column with a
  twin (schema `Col.twin_of`, or the R9 pairs) has its twin shown next to it.

#### EA-R3: major (scale): the module member list keeps every decoded gene bucket it reads
- File and lines: `js/84_misc.js:113-131` (`rows.push([g, i])`, then `rows[i][0].t.node...`).
- Rule: brief 2 (real size); 6.4 / LOOKUPS-EXPLORER-133 (the 300 MiB page cache budget); spec 6.3 (`m` file:
  "members (every token of the module by member_order)").
- Problem: every bucket that holds a member stays referenced by `rows`, outside the LRU cache. A module has up to
  `MAX_MODULE` = 300 members (graph info), so up to 300 buckets. The fixture bucket `g/00/0000.js` decodes to 1.14 MB:
  gdd 684 KB for 4,528 rows, level_pairs 130 KB, rel/relb 276 KB. At REAL_DIMS (D 1,132 against 283; about 293
  level pairs per token against 123) that is about 3.4 MB per bucket, so up to about 1.0 GB held beyond the 300 MiB
  budget. The `m` files hold no members part (tables `module` and one flag record only), so the page reads all
  G / 16 = 3,920 buckets for one module. explorer-app filed no request for the part.
- Check: `tools/gbytes.py` (decoded bytes by part in the browser); `tsf_reader.read_path(OUT/explorer, 'm', 1)` holds
  the tables `['graph.flags.module_covariate_abs_r_ge_record', 'module']`.
- Fix: in the batch callback, copy only the node rows of the module (each column value into plain arrays, or keep
  `g.t.node`, whose columns are separate buffers, never `g`). File a request to explorer-data for the `m` part
  `members` of spec 6.3 (graph/nodes rows of the module by member_order) and read it when present. Add the module
  page with "list every member" to `browser_peak`.

#### EA-R4: major (scale): line-set and genotype-unit pages load and keep every cs and xu file
- Files and lines: `js/84_misc.js:51-66` (`TM.sets.all`, `TM.units.all`: `Promise.all` of every file, cached in
  `TM.sets._p` / `TM.units._p` for the life of the page), used by `js/82_dd.js:203` (dd tab Comparisons),
  `js/83_line.js:111` (line tab Comparisons), `js/83_line.js:196` (line tab Cross-reference, units) and
  `js/84_misc.js:382` (browse sets). Each keeps `[cs, i]` references.
- Rule: brief 2 (real size); LOOKUPS-EXPLORER-133 / -195 (the cache budget, browser_peak).
- Problem: at REAL_DIMS, 40-comparisons 3.1 gives S0 = 20,000 low-count sets plus 60 random sets, which is 201 cs
  files, and R1 = 9.82 M set_tests_response rows. The fixture `cs/000.js` (86 sets) decodes to 22.97 MB:
  set_tests_response 12.75 MB for 84,449 rows (151 B a row), set_tests_baseline 6.92 MB (82 B a row), arrays 3.26 MB
  (about 134 B per set x dd). A real cs file of 100 sets (about 49 k rows of each table, 100 x 1,132 array cells) is
  then about 27 MB decoded. One click on the dd or line Comparisons tab, or on browse sets, loads all 201 files:
  about 5.4 GB decoded (about 3 GB of compressed text online), all kept. The tabs need only `comparisons/line_sets`
  rows (S rows) or the values at one dd. `browser_peak` opens none of these tabs (`tests/test_explorer_app.py:1310`
  covers the gene lines and wells tabs, dd genes and line drugs only).
- Check: `tools/gbytes.py` (cs/000.js: bytes and parts); `python3 -c "from tahoemap import tsf_reader as R; ..."`
  (`comparisons.set_tests_response` 84,449 rows and 42 columns in cs/000.js); 40-comparisons 3.1 (S0, R1).
- Fix: (1) request explorer-data for a small whole file of `comparisons/line_sets` rows (and of
  `xref/genotype/units` rows) and for the `p` part `cmp` of spec 6.3 (the cells and selectivity values at the dd);
  (2) until they exist, read cs and xu files with `TM.load.batch` behind a button that prints the file count and
  size, as the corr tab does; copy only the needed rows and values in the callback; keep no file reference and drop
  `TM.sets._p` / `TM.units._p` caching of whole files; (3) add the dd Comparisons, line Comparisons, line
  Cross-reference and browse sets routes to `browser_peak`.

#### EA-R5: minor: the top-k lists carry no tie note and no rank
- Files and lines: `js/80_gene.js:87-108` (`gddList`), `js/82_dd.js:48-66` (`topList`).
- Rule: 70-surfaces R4 ("Top-k selections ... print `(+t tied with row k)` when n_tied_beyond > 0. Rows equal on
  value share a rank ... printed `2=`").
- Problem: the 10-row lists cut at row 10 with no count of the rows tied with row 10, and print no rank. Tokens of a
  gene_key tie group (identical data) have equal z at every dd, so such a group can straddle row 10 of a dd list.
- Fix: after the cut, count the rows beyond k whose sort value equals row k's and print `(+t tied with row k)` in the
  k of N line; add the competition rank column (`2=`) as the tables do.

#### EA-R6: minor: stored capped tables shown without "k of N"; About caps picked by a name regex
- Files and lines: `js/80_gene.js:139-146` ("121 rows stored for this token" for tables/drug_line_top, a top-cells
  table of D x L cells); `js/80_gene.js:228-233` (graph edges, `K_EDGES` per node, "Graph edges (gedge, 301 rows)");
  `js/84_misc.js:497-503` (caps listed as `<stage> <name> = <value>` for parameters matching `/top|cap/i`).
- Rule: R3; LOOKUPS-EXPLORER-149 ("every remaining upstream cap (e.g. relations_top) as k of N").
- Problem: only relations is given as k of N. Caps whose names lack "top" or "cap" (graph `K_EDGES` = 15,
  `N_MOD_DRUGS`, `N_SPREAD_DD`) are not listed. A name pattern decides which caps are listed.
- Fix: print drug_line_top as `k of D x L cells (all: tab Lines)` and graph edges as `k of G - 1 (stored: K_EDGES
  per token)`. Build the About caps list from the stages' declared caps (FileSpec `rows` rules or a declared parameter
  kind), not from the parameter names, each as k of N with where all N are.

#### EA-R7: minor: one statistic, two minimum n
- Files and lines: `js/80_gene.js:325` (corr tab: r when n >= 3), `js/84_misc.js:258` (pair page: r when n >= 5).
- Rule: brief 1 ("mathematical (and done uniformly)").
- Problem: the pooled r of the same two tokens is a number in the corr list and NaN on the pair page when 3 <= n < 5.
  Both are page literals, not parameters from `d/core.js`.
- Fix: one constant for both (in 00_util, or a recorded display parameter), used by both pages and stated once in
  docs/explorer.md section 5.

#### EA-R8: minor: control-set pages are missing with --with-suite-lists, for a reason that does not hold
- Files: `js/84_misc.js` (no control-set page); delivery items LOOKUPS-EXPLORER-210, -211 and deviation 3.
- Rule: spec items LOOKUPS-EXPLORER-210 ("Control set pages exist only with `--with-suite-lists`") and -211 (member
  cosines in blocks, checked against numpy, a 500-member set timed).
- Problem: with the option, the suite tables appear only as tables in About and Validation; no set page lists
  members with their cosines. The delivery says the cosines need an all-token vector file. Member cosines need only
  the members' vectors, and each token's `embed.gene_unit` is in its x file (`tsf_reader.read_path(..., 'x', 0)`
  holds `embed.gene_unit`).
- Fix: with `with_suite_lists`, add a set page per suite gene list whose members are in the explorer data
  (`validation/sets`, kind xv). It reads the members' x files in blocks (count and size printed first) and computes
  member cosines from `embed.gene_unit`; add the numpy check of -211. If the member lists are not in the explorer
  data, record a deviation with that reason and file a request to explorer-data.

## Fix step (round 8)
- 14:30 UTC started. Review copied to plan/reviews/explorer-app.md (worktree). Plan: R2 (twins) and R7 (one min n)
  first (small), R5/R6 (tie note, k of N, caps), R1 (generic #/file route, gene 'Every part' section,
  browser_reachable), R3/R4 (memory: copy rows, no whole-file caches, requests to explorer-data), R8 (suite set pages).
- fix step progress: R1-R8 code done and committed (route #/file, gene downloads parts, twins (TM.twinOrder,
  presets), top-k ties/ranks, k of N caps (TM.CAPS), TM.R_MIN_N = 5, TM.blockRows/rowCopy (no whole-file caches),
  module members copied, #/list pages with member cosines). New checks: top_k, browser_twins, browser_reachable,
  browser_caps, set_page, browser_retained (all PASS on W/out_seed0), browser_suite (+ list pages) PASS on base_options.
  LEFT: requests explorer-app--5 (explorer-data: m members, whole line_sets/units files, p cmp) and --6 (declared
  caps), docs/explorer.md, review answers, delivery update, full test_explorer_app, test_contract --static, page texts.
- fix step: full test_explorer_app (head 4ad88bad + runfact fix): 36 PASS, 1 SKIP (browser_peak; its dry run with
  --scale-out W/out_seed0 PASS: cache peak 120 MiB). test_contract --static: PASS 23, FAIL 1 (deprecated_unused,
  standing), LEGACY 7. Page texts after the fixes: R, K, D, P PASS; inert blank/random:1/extreme FAILed on the unmarked
  source bytes of the new read buttons (fixed: tm-runfact), rerun running (log W/logs/pt_fix2.log). Reviewed-code
  reproduction: tools/repro.py on W/site_rev (worktree wt/ea-reviewed at d3d4ec29); tools/retain_probe.py (50 of 77
  buckets kept by the reviewed pattern). LEFT: review answers, delivery section 11, final save.
- fix step: page texts after the fixes PASS in every variant/mode (R N K K:options D P S chunks:min; inert blank
  random:1 extreme min_cells x2 and the 3 :options). Review answers + delivery section 11 committed. Final full
  test_explorer_app rerun running (W/logs/tea_fix2.log); then final save and the structured result.
- fix step DONE: final test_explorer_app 36 PASS, 1 SKIP (browser_peak); test_docs 17 PASS, 1 FAIL (generated_current,
  land step); delivery and review answers committed; reviewed-code worktree removed. Only the structured result left.
