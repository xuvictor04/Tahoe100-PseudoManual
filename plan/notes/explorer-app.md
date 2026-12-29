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
