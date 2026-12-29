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
