# Notes: explorer-data (round 8)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/explorer-data (branch obj/explorer-data, from finalized b77debc8)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/explorer-data

## Progress log
- 18:32 UTC 2026-12-28: started fresh (no branch, no bundle); worktree created; reading spec.

## Items done

## Decisions

## Left

## Commands and counts
- 19:25: schema part tahoemap/schema_parts/explorer_data.py written (EXPLORER_PATHS + kind "t"; generic routes of
  every source FileSpec by entity of partition/key column or array axes; inner spec sets copied from the source
  FileSpecs, built lazily during schema merge with a re-entry guard). check_records: 0 problems; 705 routes.
  Fixture: W/data0 + W/out0 (seed 0, run --to map, 5.1 min).
- 18:57: explorer.py rewritten as a converted stage (VERSION 5): runs on the fixture copy W/x1 in 0.4 min; 2,044
  files (data_1 2,025, web 19), 672 source files, 602 parts, 9 listed (group*.npy, R, R_W0), self-check 29 files ok.
  links.py: key routes (col:<col> ...), GENE_TABS comparisons/xref, data_path from EXPLORER_PATHS; group deleted.
  tsf_reader.py: json column type, restore, read_path/read_part/volume_of.
- 19:06: export.py converted (FOLDERS with comparisons/reference/xref, review branch gone, split into .part<k> +
  .join.txt unless --no-split, skipped count, --hash, streaming scrub, version_unchecked; explorer export over
  volumes data_<k> with repos <repo>-data-<k>, pin VOLUME=SHA, publish scripts loop over volumes with
  -FromVolume/-FromPart, release tensor parts with --with-effects). direction.py, direction_view.py deleted.
  Self-compare of the explorer output (compare_outputs same): SAME 288,925, EXTRA only from meta 'parts' (fixed:
  parts.** pattern). Explorer export and results export (--max-file-mb 1: 18 parts of gene_dd) run on W/x1.
  NEXT: tests/test_explorer_rules.py, tests/retire/explorer-data.txt, docs/explorer-data.md, requests, acceptance.
- 19:22: HEAD a4ee9081 (rules test: all 37 checks PASS on W/x1 when run per group; retire file 31 entries; requests
  core--4, tables--1, map--1 answered "applied in obj/explorer-data"). Launched run_tests --seed 0 (log
  W/logs/run_tests.log; workdir /tmp/tahoemap_test_f2231055). Plan: invariance A (R,N,K) once the data cache exists,
  then B (P,D,S,X), C (chunks:min,chunks:7,K:options), inert (7 modes) with --reuse-base; NO commit in WT until
  their bases are built (base key holds HEAD).
- 19:33: runs restarted from a FROZEN worktree /tmp/claude-0/s/755430931814/scratchpad/wt/explorer-data-frozen
  (detached at a88e9be5; WT stays editable) with --workdir /tmp/tahoemap_test_f2231055: run_tests --seed 0
  (W/logs/run_tests.log) and invariance A R,N,K (W/logs/inv_A.log). Next: B (P,D,S,X), C (chunks:min,chunks:7,
  K:options), inert once inv/base.key exists.
- 19:55: fixes after the first runs: label-free run id (vehicle label -> drug key), stamp info within the stamp
  FileSpec (flat keys; request explorer-data--2 to contract for cli.explorer_status), d/files.js flag_rows
  (flag_tally), core.js rows without flag files, xr/search.js terms with label rules + row_rule xref, need() holds
  raised (fixture peak 655 MB; need 0.64 GB fixture, 1.62 GB REAL). Rules test 37/37 PASS on W/x1 (rules5/6 logs).
  run_tests relaunched from frozen worktree #2 (.../wt/explorer-data-frozen2 at 5af91054; log
  W/logs/run_tests2.log). Invariance A (old frozen code a88e9be5) still running R for diagnostics; B, C, inert
  stopped; relaunch all from frozen2 after R's report.
- 20:08: invariance R on a88e9be5: FAIL with DIFF 382 / EXTRA 102, all explained and fixed in bceb8db2 (twins of
  xref arrays kept role xref; xref flag record parts row_rule xref; search ensembl_id key_list; JSON legacy keys
  dropped; embed.js legacy columns dropped; core.js dotted keys; hosts.js {hosts:{}}; files.js xref_rows; stamp
  info flat). Relaunched from FROZEN #3 (.../wt/explorer-data-frozen3 at bceb8db2): inv3_A (R,N,K) now; inv3_B,
  inv3_C after inv/base.key, inert3 after inv/base_options.key (launcher W/start_rest.sh). run_tests2 (frozen2,
  5af91054) and test_scale (frozen2; W/logs/scale.log) keep running.
- 20:21: new base (frozen3) done 12.2 min; R, P running; base_options building; inert starts after it.
  W/summ.py prints the reports. Last WT commit 8f7c8790 (filtered projection reads; same output on the fixture).
- 21:21: test_scale --stages explorer --genes 62713 stopped: under load 15 the unmeasured prerequisites took
  effects 10.6 min, tensor 6.5 min, tables 51.6 min (generator PASS: peak 1.092 GB, need 1.392 GB); embed .. map
  would take hours more on the shared machine. Reported DEFERRED. Invariance R/P (frozen3) gave R DIFF 1 (files.js
  flag_rows of xref flags) and P DIFF 38 (certified build group files in t/): both fixed in 87930b23. A watcher
  (W/watch_outs.sh) keeps hard links of each finished variant/mode OUT in W/recheck/src; W/recheck.py reruns the
  explorer stage with the WT code on base and variant and compares the explorer files only.
- 21:56: recheck (explorer stage rerun with edeb23f8 on base_options and the K:options variant OUT, explorer files
  compared): K:options ok True, SAME 313,844, RULE 8,605, DIFF 0. Inert blank (frozen3): explorer SAME 243,204,
  EXCLUDED_FLAG 46,882, DIFF 0. N, D rechecks running.
- 22:06: FINAL runs launched from FROZEN #4 (.../wt/explorer-data-frozen4 at 11b7104d) in workdir
  /tmp/tahoemap_test_final with --keep: inv4_A (R,N,K,P), inv4_B (D,S,X) and inv4_C (K:options,chunks:min,
  chunks:7) after inv/base.key, inert4 (7 modes) after inv/base_options.key (launcher W/start_final.sh; logs
  W/logs/inv4_*.log, inert4.log). Frozen3 A/B/C still run (diagnostics); frozen3 inert stopped after blank (explorer
  DIFF 0). Rules test rerun on W/x1 with 11b7104d (W/logs/rules7.log).
- 22:35: rechecks with 11b7104d (explorer stage rerun on base and variant OUT of frozen3, explorer files compared):
  K:options ok (SAME 313,844 RULE 8,605), D ok (SAME 289,065 OPTION 11), N ok (SAME 284,203 RULE 4,853). frozen3
  chunks:min all SAME (294,543). Rules test 37/37 with dcf608ca (rows_complete fixed for legacy JSON keys).
- 23:22: FINAL (frozen4 11b7104d): invariance R PASS (SAME 287,494, XREF_LABEL 8,393), D PASS (SAME 294,380, OPTION
  52). Contract checks on the final base (WT a666db2d): 28 PASS, 11 LEGACY, 1 FAIL (deprecated_unused: the standing
  finals) so far; schema_complete PASS (4,154 files). test_export.py standalone (final base): 7 PASS, 5 FAIL (basic,
  review_copy, too_large, explorer_export, explorer_command_line: all retired in tests/retire/explorer-data.txt), 2
  SKIP. export DEST --explorer on the final base: exit 0 (site, data_1, publish scripts). Request explorer-data--3
  (harness compare_memory time bound). run_tests2 (frozen2 5af91054): 505 PASS, 8 FAIL, 20 SKIP, 11 LEGACY, 82
  RETIRED, 0 RETIRED_PENDING.
- 23:50: FINAL (frozen4): R, D, N (SAME 289,348 RULE 6,431), K:options (SAME 319,023 RULE 10,438) PASS; inert blank
  PASS (SAME 247,930 EXCLUDED_FLAG 47,456). S DIFF 2 (core.js rows and files.js rows of the certified pseudobulk build
  files): fixed in WT (rows of certified files only in their certified parts); recheck S running (W/recheck/S.log).
  docs generated_current FAIL on the branch is land-step (after --regenerate in a scratch copy all 18 test_docs PASS).
  Delivery section 7 drafted (FINAL_ROWS / CONTRACT_OUT placeholders to fill).
- 00:04: recheck S with 5960c46d-era code (explorer rerun on final base and S OUT): ok True, SAME 289,078, CERTIFIED
  21, DIFF 0. Requests explorer-data--3 (harness compare_memory) and --4 (xref suite-list source labels) filed.
  Delivery: section 7 table, sections 9 and 10 (deviations 8-11) written. Waiting: A (K, P), B (X), C (chunks:min,
  chunks:7), inert (6 modes after blank).
- 00:25: inert random:1 and extreme (frozen4) stopped at the explorer's A4 check: graph's covariate flag records name
  module 0, which graph/modules.parquet does not list (rows lost). Fixed (2ecb4c3c): every keyed kind with tables has a
  rest file (file key -1, e.g. m/-1/-001.js) written in every run, holding rows whose key no key table lists (inert:
  the inventory does not follow the rows); rules check rest_files added. Rules test on x1 (W/logs/rules9.log) and
  rechecks of random:1 and extreme (W/recheck/*.log) running. Final S DIFF 2 fixed earlier (recheck PASS).
- 00:36: rechecks with the rest files (explorer rerun with a7d387a4-era code on base and mode OUT): inert random:1 ok
  (SAME 238,955, EXCLUDED_FLAG 52,032, DIFF 0); extreme ok (SAME 242,107, EXCLUDED_FLAG 48,944, DIFF 0). FINAL
  chunks:7 PASS (SAME 294,435), chunks:min PASS (294,435), X PASS (SAME 2,066; explorer schema only), K PASS (SAME
  289,507 RULE 6,270). Rules test 38/38 (rules9 37 + paths rerun after a7d387a4). Waiting: P, inert min_cells and the
  :options modes.
- 01:05: P final (frozen4) DIFF 3 in xr/search.js (pair-table terms followed the pair's orientation): fixed in
  7fc4d497 (sided columns under their own side's key and one field name; distinct terms); recheck P ok (SAME 290,276).
  min_cells: only DIFF stages/explorer.json info.run (the run id follows options by design): request explorer-data--5
  (contract: info.run option_record). blank:options PASS (SAME 279,130). FINAL RERUN from FROZEN #5 (719d02cb) in
  /tmp/tahoemap_test_final5 (launcher W/start_final5.sh; logs W/logs/inv5_*.log, inert5.log; cleaner W/clean_ok5.sh).
- 02:05: final5: R PASS (SAME 288,801), P PASS (SAME 295,618), K:options PASS (SAME 320,387 RULE 10,438), inert
  random:1 PASS (SAME 243,757, EXCLUDED_FLAG 52,636). The :options inert modes run in a second workdir
  /tmp/tahoemap_test_final5b (hard links of base_options, same key; log W/logs/inert5b.log); driver 1 is stopped
  after min_cells by W/stop_inert1.sh (so the two never share a mode folder). Rules 38/38 on x1 with 7fc4d497.
- 02:21: final5 so far: R, N (SAME 290,655 RULE 6,431), P, D (SAME 295,688 OPTION 52), X, K:options PASS; inert
  random:1 and extreme (SAME 246,931, EXCLUDED_FLAG 49,521) PASS. Running: K, S, chunks:min, chunks:7, inert blank,
  min_cells, and in final5b the :options modes. Load 16-17.
- 02:49: final5: S PASS (SAME 295,743), K, chunks:min done or nearly; inert blank PASS, random:1:options PASS (SAME
  274,652). Left: one invariance variant, inert min_cells (request explorer-data--5 expected), extreme:options,
  blank:options.
- 03:25: FINAL5 complete: invariance R, N, K, P, D, S, X, K:options, chunks:min, chunks:7 all PASS; inert blank,
  extreme, random:1, blank:options, extreme:options, random:1:options PASS; min_cells FAIL only on the explorer
  stamp's info.run (request explorer-data--5). Delivery section 7 written from W/rows5.py. Next: final review of the
  delivery, cleanup of frozen worktrees and workdirs, StructuredOutput.
- 03:35: DONE. WT head 0104f045 (obj/explorer-data, 46 commits over finalized b77debc8). Delivery
  plan/deliveries/explorer-data.md complete (sections 1-10, final results in 7). Requests filed: explorer-data--1
  (contract, legacy --with-pooled-r), --2 (contract, cli.explorer_status), --3 (harness, compare_memory time bound),
  --4 (xref, suite-list source labels), --5 (contract, stamp info.run option_record). Applied: core--4, tables--1,
  map--1. Frozen worktrees and test workdirs removed; compressed final reports in W/reports, logs in W/logs.

## Independent review
- 03:45 UTC: review started (head 0104f045). Scratch /tmp/claude-0/s/755430931814/scratchpad/review/explorer-data. Explorer stage
  rerun on a hard-linked copy of the seed-0 fixture W/out0: exit 0, 0.6 min, peak RSS 657 MB (need 0.64 GB).
  602 sources: 366 arrays, 136 tables read whole per kind pass, 14 partitioned, 86 whole files. A G=5,000
  fixture pipeline is running (review/explorer-data/out5k) for the two-size memory/disk measurement. Findings so far: none confirmed.
- 03:36: rules test rerun on the review copy: 38/38 PASS. Own decoder (review/explorer-data/dec.py): x, p, g, xr/g parts
  of sample keys equal their sources bit for bit; results export split parts (59) join to the source sha256.
  Findings so far (to be written to review.md):
  F1 major: d/flags.js 'thresholds' None for the 14 xref flag ids (write_flags reads xref/info.json, the thresholds
  are in xref/<part>/info.json); d/core.js 'parameters' has no xref entry for the same reason (explorer.py
  write_flags ~1067, write_core ~977).
  F2 major: atlas/pseudobulk/group*.npy listed unconditionally (schema_parts/explorer_data.py routes(): any '*'
  npy -> listed) with real_bytes = NP x G x 4 (16.86 GB) per file; each group file at REAL_DIMS is ~4,800 x 62,713
  x 4 B = 1.20 GB < 4,500 MiB, so R19 requires them routed. The listed reason text of R.npy, R_W0.npy, group*.npy
  says "in the release assets of export --with-effects": false (RELEASE_FILES = atlas/effects/*.npy, RELEASE_TENSORS
  = DDL_lfc, DDL_z); the results README says tensor/ is "in the explorer's data volumes per token": false for R, R_W0.
  F3 major: disk_need not within 10 % + 1 MB on the fixture (est 475.8 MB, actual 292.2 MB; 9 of 22 keys outside);
  RATIO 0.95 never measured (test_scale deferred).
  F4 minor: console/CLI cuts without k of N: tsf_reader.py:264 and :274 (2000 characters, silent), export.py:798.
- 03:39: more findings (review.md in progress at review/explorer-data/review.md):
  F5 major: mem_need under-reports the xg pass: xref/crossref/drug_target_comparisons (rows n_tests x G, 62.5 M at
  REAL_DIMS per 50-reference-xref 5.7) is read whole (partition 'test' != route key 'col', not a projection, so not
  filtered); 35 B/row in pandas (simulated 12.5 M rows: 0.44 GB) -> ~2.2 GB held for the pass, need() counts 0.25 GB
  for "the whole tables of one kind".
  F6 major: twins (D1): y parts (LINE_DD lfc, z) and release tensors (DDL_lfc, DDL_z) carry no lfc_W0 / z_unscaled.
  F7 minor: d/files.js reason "text file (README, signatures, notes)" on legacy and run-fact data files (csv, npy,
  parquet, json); F8 minor: default hosts.js repo <repo>-data_1 vs export's <repo>-data-1; F9 minor: retire entries
  beyond spec 10 (publish e2e blocks; no test runs publish.sh now: my manual e2e with bare repos passed);
  F10 minor: validation/report.md not shown (6.1); swap fallback errors counted only, not per path (R14).
  Peaks: fixture default 657 MB, chunks min 469 MB (need 0.64 GB). G=5,000 fixture pipeline at vault.
- 03:5x: G=5,000 fixture (review/explorer-data/out5k, pipeline 17.4 min) explorer: default chunks peak RSS 1,536 MB, chunks min
  976 MB, need 0.680 GB (bound 1.10 x need + 0.10 = 0.85 GB: FAIL). Anonymous RSS per pass (chunks min), increment
  over the pass's start: xg +116 MB (G 1,222) / +288 MB (G 5,000) -> ~2.9 GB at G 62,713; cs +157 / +537 MB ->
  ~6.3 GB (random sets have G rows each in set_tests_response/baseline; all in one cs block); g +210 / +310; x, p flat.
  need(REAL_DIMS) 1.62 GB. Disk: est/actual 475.8/292.2 MB (G 1,222), 2,003.9/1,153.5 MB (G 5,000): 1.6-1.7x over.
