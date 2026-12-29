# Review: explorer-app (independent review of obj/explorer-app at d3d4ec29)

Scope: plan/brief.md, plan/spec/read/explorer-app.md, contract 1, 8, 9, plan/deliveries/explorer-app.md and
`git diff finalized...obj/explorer-app`. Every run used `TAHOEMAP_TEST_MEMORY_GB=6`. Scratch: `<scratch>/review/explorer-app`
(`<scratch>` is this session's scratch folder; helper scripts in `tools/`).

Re-run here:
- `python3 tests/test_explorer_app.py --workdir <scratch>/review/explorer-app/tea --out W/out_seed0 --options-out W/inv/base_options`:
  30 PASS, 1 SKIP (browser_peak: no real-width explorer), 121 s. W is the builder's work folder.
- `--page-texts W/inv/base W/inv/K/out --variant K`: PASS (53 SAME, 5 RULE). `--page-texts W/inv/base W/inert/random_1/out
  --variant random:1 --inert`: PASS (53 SAME, 30 pages with flag text changed).
- My own recomputation (`tools/chk.py`, browser plus numpy): drug cosines of drug:3 against 95 drugs (cos and
  cos_unscaled), line cosines of line:2 against 18 lines (response and baseline vectors): 0 differences at 1e-9;
  module pooled z of module 1 (283 values) equals `graph/module_pooled_z.npy[0]` bit for bit (module ids start at 1).
- Model names and keys in the 5,503 added lines: 0 hits. No CRLF. Finalized has no code change since the branch point.

Findings are ranked by severity.

## EA-R1: blocker: some data the explorer files hold is shown on no page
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

## EA-R2: major: default views show corrected values without their twins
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

## EA-R3: major (scale): the module member list keeps every decoded gene bucket it reads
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

## EA-R4: major (scale): line-set and genotype-unit pages load and keep every cs and xu file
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

## EA-R5: minor: the top-k lists carry no tie note and no rank
- Files and lines: `js/80_gene.js:87-108` (`gddList`), `js/82_dd.js:48-66` (`topList`).
- Rule: 70-surfaces R4 ("Top-k selections ... print `(+t tied with row k)` when n_tied_beyond > 0. Rows equal on
  value share a rank ... printed `2=`").
- Problem: the 10-row lists cut at row 10 with no count of the rows tied with row 10, and print no rank. Tokens of a
  gene_key tie group (identical data) have equal z at every dd, so such a group can straddle row 10 of a dd list.
- Fix: after the cut, count the rows beyond k whose sort value equals row k's and print `(+t tied with row k)` in the
  k of N line; add the competition rank column (`2=`) as the tables do.

## EA-R6: minor: stored capped tables shown without "k of N"; About caps picked by a name regex
- Files and lines: `js/80_gene.js:139-146` ("121 rows stored for this token" for tables/drug_line_top, a top-cells
  table of D x L cells); `js/80_gene.js:228-233` (graph edges, `K_EDGES` per node, "Graph edges (gedge, 301 rows)");
  `js/84_misc.js:497-503` (caps listed as `<stage> <name> = <value>` for parameters matching `/top|cap/i`).
- Rule: R3; LOOKUPS-EXPLORER-149 ("every remaining upstream cap (e.g. relations_top) as k of N").
- Problem: only relations is given as k of N. Caps whose names lack "top" or "cap" (graph `K_EDGES` = 15,
  `N_MOD_DRUGS`, `N_SPREAD_DD`) are not listed. A name pattern decides which caps are listed.
- Fix: print drug_line_top as `k of D x L cells (all: tab Lines)` and graph edges as `k of G - 1 (stored: K_EDGES
  per token)`. Build the About caps list from the stages' declared caps (FileSpec `rows` rules or a declared parameter
  kind), not from the parameter names, each as k of N with where all N are.

## EA-R7: minor: one statistic, two minimum n
- Files and lines: `js/80_gene.js:325` (corr tab: r when n >= 3), `js/84_misc.js:258` (pair page: r when n >= 5).
- Rule: brief 1 ("mathematical (and done uniformly)").
- Problem: the pooled r of the same two tokens is a number in the corr list and NaN on the pair page when 3 <= n < 5.
  Both are page literals, not parameters from `d/core.js`.
- Fix: one constant for both (in 00_util, or a recorded display parameter), used by both pages and stated once in
  docs/explorer.md section 5.

## EA-R8: minor: control-set pages are missing with --with-suite-lists, for a reason that does not hold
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

## Answers of the builder (fix step, contract 8.1 step 6)

Every finding was reproduced first on the reviewed code (d3d4ec29: a detached copy of the worktree and a site built
from it, `<scratch>/tools/repro.py`, `<scratch>/tools/retain_probe.py`), then fixed in the package's own files, with a
check of `tests/test_explorer_app.py` that fails on the reviewed code: the head test file run against the reviewed page
files (`--only top_k,browser_twins,browser_reachable,browser_caps,set_page,browser_retained`) gives 6 FAIL (top_k: no
TM.topK; browser_twins: 42 problems, tables without their shown and stored names; browser_reachable: no route;
browser_caps: no caps list; set_page: no list page; browser_retained: no hooks), and the head 6 PASS. All runs with `TAHOEMAP_TEST_MEMORY_GB=6` on the
seed-0 fixture (W/out_seed0) and the K:options base (W/inv/base_options). After the fixes: test_explorer_app 36 PASS,
1 SKIP (browser_peak: no real-width explorer; its dry run on the fixture PASS); test_contract --static unchanged (PASS
23, FAIL 1 deprecated_unused standing, LEGACY 7); page texts PASS in the variants and modes rerun (delivery section 4).

### EA-R1 - fixed
Reproduced: the reviewed pages hold no reader of a `t` file (`#/file/t/comparisons.info` answers "No page called
file"), of `d/fdr.js` or of the embed parts components, contexts, broad_components; the gene tabs miss 24 x parts and
8 g parts. Fix: (a) one generic route `#/file/<kind>/<key or name>[?part=]` (84_misc.js `TM.pages.file`): any file of a
kind of d/paths.js (t, xv, xs and meta by name, the keyed kinds by key with previous/next file links), every part drawn
by `TM.parts.fileView` (the asked part open and scrolled to), a JSON source stored as the file's meta printed as
stored; the build's group arrays found in `t/<folder>/<file>.js` (explorer-data's whole_name); a file whose source is
above the page cache (300 MiB) is read on request with its size printed. The files page (`#/files`) has a column "data
file" linking every d/files.js row with a kind (`TM.fileHref`; the first file of a keyed kind) and lists the `d/` page
files. (b) `d/fdr.js`: `#/file/meta/fdr`, linked from the gene tab Partners and the files page. (c) `d/embed.js`: the
other parts (components, contexts, broad_components) closed under browse drug-doses, and `#/file/meta/embed`. (d) The
gene tab Downloads ends with "Every part of this token's files": the x file whole and the token's rows and slices of
the g bucket (key columns col, col_a, col_b, col_x, col_y), closed. New gene list pages `#/list/<vlist>` (EA-R8) also
link from the `vlist` columns. Check `browser_reachable`: every d/files.js row with a kind (610 on the fixture) is
linked on `#/files` (610) and its data file holds the part (132 data files opened: 610 shown, 0 missing, 0 error); the
gene tab Downloads of col:0 holds 94 of 94 parts of its x and g files. On the reviewed code it fails (no route `file`,
no `TM.fileHref`).

### EA-R2 - fixed
Reproduced (repro.py on the reviewed site): `#/dd/67/genes` default header `rank col lfc lfc_W0 z z_unscaled call`
("15 of 21 columns hidden"), `#/drug/drug:3/genes` `rank col z@9 lfc@9` ("10 of 13"); the gene overview list header
`dd lfc lfc_W0 z z_unscaled q (from log10_q) call call_unscaled flag_ids`, the dd overview list `col lfc lfc_W0 z
z_unscaled q (from log10_q) call`. Fix at the root, in the table (30_table.js): `TM.twinOrder` puts each R9 twin (the
stored name with `_W0`, `_unscaled`, `_uncorrected`, `_unclipped`, `_with_broad`; `z_unscaled@9` for `z@9`) in the
column after its original in every table, and the Simple preset never drops the twin of a column it shows; the
presets also name them (82_dd.js `call_unscaled`, 81_drug.js z, z_unscaled, lfc, lfc_W0). The top lists of the gene
and dd overviews show q and "q unscaled" (from `log10_q_<side>` and `log10_q_<side>_unscaled`, `DD_log10_q<side>` and
`_unscaled`) and call_unscaled. Now: dd genes `... z z_unscaled call call_unscaled` (14 of 21 hidden), drug genes
`z@9 z_unscaled@9 lfc@9 lfc_W0@9`, both lists with every twin. Check `browser_twins`: every table and top list marks
its shown stored names and the names its source holds (`data-cols`, `data-avail`); over the 56 routes, 133 shown
(value, twin) pairs in 75 default column sets, each twin shown after its value with only its other twins between;
a table without the marks fails it.

### EA-R3 - fixed
Reproduced: the reviewed module page keeps `[g, i]` for every member. `retain_probe.py` runs the reviewed pattern
(`rows.push([g, i])` in a TM.load.batch callback) with the cache set to 1 MiB: 50 of the 77 fixture buckets stay
alive after garbage collection beyond the cache, 0 once the list is dropped. Fix (84_misc.js): the module page reads
the m part of graph/nodes rows (spec 6.3 'members') when the m file holds one; else the button (which names the bucket
count) reads every bucket and copies the module's rows into plain arrays (`TM.rowCopy`), keeping no bucket. Request
`explorer-app--5` (a) asks explorer-data for the m part. Checks: `browser_retained` (test hooks `TM.load.budget`,
`track`, `retained`; DevTools garbage collection): 0 decoded files kept after the members list; `browser_peak` now
opens the largest module's members (dry run on the fixture: PASS; at real width DEFERRED with the rest of
browser_peak).

### EA-R4 - fixed
Reproduced: `TM.sets.all` / `TM.units.all` (reviewed 84_misc.js:51-66) cached a Promise.all of every cs / xu file for
the life of the page. Fix: both are gone; `TM.blockRows` reads the rows of a source spread over a block kind: from a
whole file of the source when d/files.js routes one (kind t or xv; requested), else on request: the button prints the
file count, their first and last paths and the bytes of the sources they hold (d/files.js), the files are read with
`TM.load.batch` and only the rows the list shows are copied (`TM.rowCopy`) with their tag (side of the line). Users:
browse sets, line Comparisons, line Cross-reference (units). The dd Comparisons tab reads the p part of the set tests
(spec 6.3 'cmp') when present, else on request copies the values at its drug-dose from each cs file. Request
`explorer-app--5` (b), (c) asks explorer-data for the whole line_sets and units files and the p part. Checks:
`browser_retained`: 0 files kept after each of dd Comparisons, line Comparisons, line Cross-reference, browse sets
and the gene pooled r; `browser_peak` opens these four pages too.

### EA-R5 - fixed
Fix: `TM.topK` (00_util.js) cuts an ordered list at k, counts the rows beyond k equal to row k on the sort value and
gives competition ranks ("2=" when a value is shared, over the whole list); `TM.topKText` prints "k of N (all: tab)
(+t tied with row k)". The gene and dd overview lists use them and show a rank column. Check `top_k` (node): 5 cases
(e.g. 9, 7, 7, 7, 7, 3 at k 2: ranks 1, 2=, "+3 tied with row 2"; 5, 5, 5 at k 1: 1=, "+2 tied with row 1").

### EA-R6 - fixed (the declared caps: request)
Fix: the token's drug_line_top rows print "k of D x L cells (all: tab Lines)" with TOP_CELLS; its graph edges "k of
G - 1 token pairs" with K_EDGES and MIN_EDGE as recorded in d/core.js. About, Rows and caps: the name pattern is gone;
a table of the 11 caps of the stages (`TM.CAPS`: relations TOP, FDR_TOP; graph K_EDGES, N_MOD_DRUGS, N_SPREAD_DD;
tables TOP_CELLS, TOP_GENES; comparisons REF_MAX; embed COMPONENT_TOP_GENES, _DD, _LINES), each with its value in the
run, what it cuts, its source, the rows stored of the rows possible (k of N from d/files.js and the dims) and where
all N are. The stages declare no caps today (no FileSpec rows rule or Param kind for them: checked over
`schema.specs_for_stage` and `schema.load().params`), so the list is the page's own; request `explorer-app--6`
(contract, explorer-data) declares them (`Param.kind = "cap"` with the source and N) and puts them in d/core.js,
which the page will list instead. Check `browser_caps` (both k of N lines; the 11 caps with K_EDGES, N_MOD_DRUGS,
N_SPREAD_DD; no `/top|cap/` pattern left in the JS).

### EA-R7 - fixed
Fix: one constant `TM.R_MIN_N = 5` (00_util.js; the n >= 5 of 70-surfaces 5(d)) and one computation
(`TM.pearson`, `TM.rFromSums`, `TM.sumsAdd`) for the corr list, the pair page's pooled r and the per-line agreement;
docs/explorer.md section 5 states the minimum once. Check `top_k`: r at n 6 equals numpy, at n 4 is NaN, R_MIN_N is
5, no page file computes an r elsewhere (`Math.sqrt(va * vb)` only in 00_util.js), docs state "n >= 5" and no other
minimum; browser_corr compares the corr tab, the pooled r and the per-line r with numpy at R_MIN_N.

### EA-R8 - fixed
The delivery's reason was wrong: member cosines need only the members' vectors, and each token's `embed.gene_unit`
is in its x file. Fix (84_misc.js): gene list pages `#/list/<vlist>` for every row of validation/sets (published
lists; with `--with-suite-lists` also the suite lists, headed `suite_list:<source>` with class tm-suite, so they exist
only with the option: LOOKUPS-EXPLORER-210), with the validation/sets record, the members (xref/effects/list_members
rows of the list_id) and the member cosines (`TM.memberCosines`): on request (the button names the token files read
and the vectors kept), the members' x files read with TM.load.batch and their `embed.gene_unit` copied, cosines by
blocks of 64 members, per member the mean and max over the other members and n, the mean over the pairs beside the
stored mean_cos; `#/list/cols/<a-b,c,...>` gives the same for any tokens. Checks: `set_page` (G2M_PHASE, 54 members:
mean, max and n of every member equal numpy on embed/gene_unit.npy at 1e-9; the mean over 1,431 pairs 0.894768098
against the stored mean_cos 0.8947681; a 500-member set in 1.8 s, the cosines 17 ms), `browser_suite` on the
K:options base (20 suite gene list pages headed `suite_list:control_sets ...`).
