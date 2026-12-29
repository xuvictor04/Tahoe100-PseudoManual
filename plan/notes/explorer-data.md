# Notes: explorer-data (round 8)

Worktree: <scratchpad>/wt/explorer-data (branch obj/explorer-data, from finalized b77debc8)
Work folder: <scratchpad>/work/explorer-data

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
- 19:33: runs restarted from a FROZEN worktree <scratchpad>/wt/explorer-data-frozen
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
- 03:45 UTC: review started (head 0104f045). Scratch <scratchpad>/review/explorer-data. Explorer stage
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
- 03:54 UTC: review DONE. Final findings (full text: review/explorer-data/review.md, copied below):

  Summary: 5 major, 5 minor findings; no blocker. The routed data are exact where checked and every user rule on order,
  labels, flags and words holds in the code and outputs checked. The major findings are: missing thresholds and
  parameters of the xref parts in the meta files (ED-R1); the build's group arrays listed against R19 and a false
  "release assets" reason for the 9 listed files (ED-R2); memory at real width far above need() in the cs and xg passes
  (ED-R3, measured at G 1,222 and 5,000); disk_need 1.6-1.7 x the bytes written (ED-R4); per-line twins missing from
  the y parts and the release tensors (ED-R5).
  
  ## ED-R1 (major): the thresholds and parameters of the xref parts are missing from d/flags.js and d/core.js
  
  - File and line: `tahoemap/explorer.py` 1066-1070 (`Builder.write_flags`), 975-980 (`Builder.write_core`).
  - Rule: R5 / 70-surfaces 6.3 (`d/flags.js`: "thresholds in effect"), 6.3 (`d/core.js`: "parameters of every stage
    from info.json["parameters"]"); contract 4.5 (thresholds in effect are in each stage's info.json).
  - Problem: both read `<common.STAGE_DIRS[stage]>/info.json`. For stage xref that is `xref/info.json`, which holds only
    `version`, `parts_requested`, `parts_skipped`, `parts`; the thresholds and parameters are in
    `xref/effects/info.json`, `xref/crossref/info.json`, `xref/genotype/info.json` (contract 2.2: one folder per part).
  - Check: on `R/o1`, decoding `web/d/flags.js`: 109 ids, 14 of them with a registry threshold have `thresholds: null`,
    all of stage xref (dd_cc_module_lfc_abs_gt, dd_gene_cc_share_le_lfc_left_ge, dd_module_nb_partner_same_sign,
    geno_def_gene_low_in_alt_share_ge, geno_def_other_gene_jaccard_ge, geno_def_other_gene_phi_le,
    geno_unit_heavy_lines_ratio_ge, line_gene_records_ge, module_xref_covariate_abs_r_ge, pair_paralogue_identity_ge,
    pair_same_strand_within_bp_cpm_ratio_ge, pair_shares_set_with_n_present_le, pair_string_score_ge, pair_within_bp),
    while e.g. `xref/effects/info.json["flag_thresholds"]["dd_cc_module_lfc_abs_gt"]` =
    `{'lfc_abs_gt': 0.5, 'lfc_abs_gt_with_z': 0.25, 'z_abs_min': 4.0}`. `d/core.js` `parameters` keys: comparisons,
    effects, embed, graph, reference, relations, tables, tensor, validate (no xref; `xref/<part>/info.json` each have
    `parameters`).
  - Fix: for stage xref read every `xref/<part>/info.json` of `xref/info.json["parts"]` (or glob `xref/*/info.json`)
    and merge `flag_thresholds` per id; write `parameters["xref"] = {part: info["parameters"]}`. Add a rules check
    (`flags`): every id whose registry entry has thresholds has non-null `thresholds` in d/flags.js.
  
  ## ED-R2 (major): the build's group arrays are listed though each fits a volume, and the listed reason names release assets that do not exist
  
  - File and line: `tahoemap/schema_parts/explorer_data.py` 237-243 (`routes`: every npy FileSpec with `*` or `{` in its
    path becomes `listed`, without a size test); `tahoemap/explorer.py` 1036-1043 (`write_files`: `rb = NP x G x 4` for
    each `atlas/pseudobulk/` file; reason "... the file is in OUT and in the release assets of export
    --with-effects"); `tahoemap/export.py` 861-862 (`RELEASE_FILES = ("atlas/effects/*.npy",)`, `RELEASE_TENSORS =
    ("tensor/DDL_lfc.npy", "tensor/DDL_z.npy")`) and 86-87 (`DESCRIBE["tensor"]`: "in the explorer's data volumes per
    token and in its release assets").
  - Rule: R19 / brief 1 "DO NOT HIDE INFO" (a file not shown by a part is accepted only when its size is above
    `data_volume_max_mb`, with the option that would include it); A4.
  - Problem: (a) `atlas/pseudobulk/group<k>.npy` is one plate group (fixture: 7 files of 1,728 = 96 wells x 18 lines
    rows each); at REAL_DIMS a file is 4,800 x 62,713 x 4 B = 1.20 GB, below 4,500 MiB, so R19 does not allow listing
    it; files.js records `real_bytes` 16,857,254,400 for each of the files (the sum over all 14). (b) The reason text
    of all 9 listed files (7 group files, tensor/R.npy, tensor/R_W0.npy) says the file is in the release assets of
    `export --with-effects`; the release assets are atlas/effects/*.npy and DDL_lfc / DDL_z only, so R, R_W0 (about 34
    GB at real size, kept by brief 1 default) and the pseudobulk counts are published nowhere. The results export
    README says the same of `tensor/` ("in the explorer's data volumes per token"), which is false for R and R_W0.
  - Check: decoding `R/o1/explorer/web/d/files.js`: 9 rows with form `listed`, each with `real_bytes` 16857254400 and the
    reason above; `grep -n RELEASE_ export.py`; `np.load(group000.npy).shape` = (1728, 1222).
  - Fix: route the group files (per plate: kind `pl`, the rows of the plate's profiles, split by rows above
    `file_max_mb`; or by token into `x`), with `real_bytes` per file from the per-file row count; list only files whose
    own bytes at REAL_DIMS exceed `data_volume_max_mb`. For R and R_W0 either add them to `RELEASE_TENSORS` (cut per
    gene block below 2 GiB, as `_tensor_parts` does per drug-dose block) or give an option that routes their per-token
    slices (N x L x 4 B each) to `x`, and make the reason text and the export README state what is true.
  
  ## ED-R3 (major): mem_need under-reports the cs and xg passes, which grow with G (measured at two sizes)
  
  - File and line: `tahoemap/explorer.py` 1580-1600 (`need`: holds of steps B and C only; nothing for the cs pass and
    0.25 GB for "the whole tables of one kind"), 846-852 (`step_d`: `keyed_pass([kind], 8)`: 8 cs files = 800 sets per
    block), 650-654 (`keyed_pass`: a table not partitioned on the route key and not a projection above 64 MiB is read
    whole and held for the pass), 234-253 (`shard_texts`: a file above 95 MiB is encoded whole, then again per part).
  - Rule: brief 4 lessons "mem_need counted from the arrays held at once" (the first attempt needed 5-7.5 GB while
    reporting 1.6 GB) and "comparisons level_pairs ... mem_need must match"; 70-surfaces 6.7; acceptance 8.2 (RSS within
    1.10 x mem_need + 0.10 GB).
  - Problem: (a) cs: the random sets of comparisons have one row per token each in `set_tests_response` and
    `set_tests_baseline` (fixture: 60 sets x 1,222 rows; G = 5,000: 60 x 5,000); they sit in one cs block, so the pass
    holds both tables' rows of 60 x G tokens, the per-file copies and the encoded text of one file holding them (at
    REAL_DIMS 3.76 M rows per table). (b) xg: `xref/crossref/drug_target_comparisons.parquet` (rows n_tests x G, 62.5 M at
    REAL_DIMS by 50-reference-xref 5.7; partition `test`, route key `col`) is read whole for the xg pass.
  - Check: a G = 5,000 fixture (`make_synthetic_tahoe.py --seed 0 --extra-tokens 3778`, `run --to map`, R/out5k) beside
    the seed-0 fixture (G 1,222), TAHOEMAP_TEST_CHUNKS=min, `--memory-gb 6`:
  
    | | G 1,222 | G 5,000 | per token | at G 62,713 (D, L of the fixture) |
    |---|---|---|---|---|
    | peak RSS of the stage (ru_maxrss) | 469 MB | 976 MB | | |
    | need() of the run | 0.639 GB | 0.680 GB | | 1.62 GB at REAL_DIMS |
    | cs pass, anonymous RSS above its start (`R/prof2.py x cs 8`) | +157 MB | +537 MB | 100 KB | about 6.3 GB |
    | xg pass, same (`R/prof2.py x xg 16`) | +116 MB | +288 MB | 46 KB | about 2.9 GB |
    | g pass | +210 MB | +310 MB | 26 KB | about 1.8 GB |
    | x and p passes | +31 / +69 MB | +32 / +63 MB | 0 | flat |
  
    At G 5,000 the stage already exceeds the acceptance bound (976 MB > 1.10 x 0.680 + 0.10 = 0.848 GB); with default
    chunks its peak was 1,536 MB. drug_target_comparisons takes 35 B per row in pandas (simulated with 12.5 M rows,
    `R/simdt.py`: 0.44 GB), so 2.2 GB at REAL_DIMS for the table alone (n_tests at real size is about 5 x the
    fixture's 206).
  - Fix: (a) cut cs blocks by rows, not by 800 sets: read `set_tests_*` per file (100 sets) with `read_rows(key_range)`
    and write a file whose rows exceed a row budget in parts directly (encode each part from its row slice; never
    encode the whole file first); (b) read every table whose partition is not the route key per block with a pyarrow
    row filter on the key range (as `_filtered` does), whatever its size; (c) need() counts the cs block (60 x G rows x
    2 tables x bytes per row, plus one file's encoding) and the largest table held whole at REAL_DIMS; (d) run
    `test_scale --stages explorer` at G 62,713 (or at least a G 5,000 fixture in `size_projection`) and check RSS <=
    1.10 x need + 0.10 GB.
  
  ## ED-R4 (major): disk_need is 1.6-1.7 times the measured bytes; its ratio was never measured
  
  - File and line: `tahoemap/explorer.py` 1539-1540 (`RATIO = 0.95`, `BOUND = 1.40`, comment "measured by test_scale
    --stages explorer", which was deferred), 1574 (table bytes = parquet bytes x scale x 3).
  - Rule: acceptance 8.2 explorer-data ("measured bytes within 10 % + 1 MB of disk_bytes and <= disk_bound");
    contract 9 item 6.
  - Problem: the estimate is far above the output on both fixtures (safe for the preflight, but it reports about
    95.6 GB and 20 data volumes at REAL_DIMS where the measured ratio suggests about 55-60 GB and 13 volumes; the
    volume count drives how many GitHub repositories the user creates).
  - Check: `R/diskcmp.py` (need(dims_of(out), out=OUT) per disk key against the files written):
  
    | key | G 1,222 est / actual MB | G 5,000 est / actual MB |
    |---|---|---|
    | x/** | 138.9 / 118.0 | 586.2 / 497.5 |
    | g/** | 128.3 / 72.7 | 591.5 / 307.4 |
    | xr/g/** | 65.8 / 30.9 | 377.7 / 124.6 |
    | p/** | 60.0 / 33.1 | 218.6 / 117.3 |
    | cs/** | 40.2 / 13.3 | 145.9 / 45.3 |
    | total | 475.8 / 292.2 | 2,003.9 / 1,153.5 |
  
    9 of 22 keys (G 1,222) and 11 of 22 (G 5,000) are outside 10 % + 1 MB; `dr/**` at G 5,000 is above its bound
    (1.5 MB actual, bound 1.2 MB).
  - Fix: measure the bytes per raw byte per kind on the two fixtures (arrays and tables separately; float16 x parts
    apart), set the constants from them, scale tables by their row expression, and make `size_projection` fail when a
    key is outside 10 % + 1 MB or above its bound on the fixture.
  
  ## ED-R5 (major): corrected per-line values without their twins in the y parts and in the release tensors
  
  - File and line: `tahoemap/schema_parts/explorer_data.py` 79 (`LINE_DD = {"tensor/DDL_lfc.npy": "lfc",
    "tensor/DDL_z.npy": "z"}`); `tahoemap/export.py` 862 (`RELEASE_TENSORS = ("tensor/DDL_lfc.npy",
    "tensor/DDL_z.npy")`).
  - Rule: D1 (every corrected value keeps its uncorrected twin, saved beside it); R9.
  - Problem: the `--with-line-dd` y files hold the per-line lfc and z of a drug-dose (corrected) without lfc_W0 and
    z_unscaled; the release assets hold the exact float32 DDL_lfc and DDL_z, but not DDL_lfc_W0, DDL_lfc_raw or
    DDL_z_unscaled. The results export leaves `tensor/` out, so the exact uncorrected twins of the per-line tensor are
    published nowhere while the corrected ones are (the x parts hold all five, but as float16).
  - Check: `grep -n "LINE_DD =\|RELEASE_TENSORS =" tahoemap/schema_parts/explorer_data.py tahoemap/export.py`;
    `R/destx/RELEASE_ASSETS.txt` (export --explorer on R/o1) names no DDL_*_W0 / _unscaled file.
  - Fix: `LINE_DD` adds `tensor/DDL_lfc_W0.npy: lfc_W0` and `tensor/DDL_z_unscaled.npy: z_unscaled` (and lfc_raw if the
    x part keeps it), with need() step F and the y disk entry doubled; `RELEASE_TENSORS` adds DDL_lfc_W0, DDL_lfc_raw,
    DDL_z_unscaled. (If the spec's y list of two arrays is kept on purpose, record it as a deviation in the delivery and
    in docs/explorer-data.md.)
  
  ## ED-R6 (minor): d/files.js gives the reason "text file (README, signatures, notes)" for data files
  
  - File and line: `tahoemap/explorer.py` 1045-1047 (`write_files`, the rows of `self.text_files`), 455-458
    (`step_a`: every source file with no route goes to `text_files`).
  - Rule: R19 (each file not shown carries its true reason); A5 (outputs state facts).
  - Problem: files with no route because every unit is legacy (`definition` starting `legacy:`) or a run fact are
    listed with form `text` and the reason "text file (README, signatures, notes): no data unit". On the fixture these
    include atlas/effects/DD_posunc.npy, expr_mask.npy, posunc.npy, drugdose.csv, genes.csv, lines.csv, plates.csv,
    wells.csv, plate_scale.csv, failed_wells.csv, embed/gene_row_mean.npy, gene_row_scale.npy, included_cols.npy,
    broad_components.csv, graph/module_scores.npy, reference/annotations.parquet, drug_annotations.parquet,
    drug_classes.parquet, drug_mechanisms.parquet, gene_coords.parquet, gene_sets.parquet, string_pairs.parquet,
    atlas/file_index.json, atlas/pseudobulk/group*_build.json.
  - Check: decoding `R/o1/explorer/web/d/files.js`, rows with form `text` whose path does not end in .md/.txt/.gmt.
  - Fix: give each such row the reason that holds: "legacy units only (read by <readers of the definition>; written
    until integration)" for legacy FileSpecs, "run facts only" for files whose units are all run_fact, "text file" only
    for FileSpec kinds md/txt/html/js/css/canvas/bin; keep form values distinct (`legacy`, `run_fact`, `text`).
  
  ## ED-R7 (minor): lists cut without "k of N" in console text, a README command and tsf_reader
  
  - File and line: `tahoemap/tsf_reader.py` 264 (`meta` values cut at 100 characters with "..."), 274 (a part printed
    as JSON cut at 2,000 characters with no mark); `tahoemap/export.py` 797-798 (files over WARN_MB: first 5, then
    ", ..."; the full list is written nowhere), 733-734 (the README's check command prints `bad[:10]`), 480-481 and
    1226 (`clash[:10]` + ", ...").
  - Rule: A4 / R3 (a shown list is `k of N` and names where all N are; text cuts end with "... (k of N characters)" and
    the full text is one option away).
  - Problem: `python -m tahoemap.tsf_reader --root R kind key part` is the documented way to read one part in Python
    (docs/explorer-data.md); a part longer than 2,000 characters is cut silently, so the user sees fewer rows than the
    part holds and no sign of it.
  - Check: `sed -n 255,280p tahoemap/tsf_reader.py`; `sed -n 795,799p tahoemap/export.py`.
  - Fix: tsf_reader prints the whole part (or `--max-chars N` with "... (k of N characters)"); the export prints
    `k of N` and writes the full lists (large files, clashes) into README.md or the export record; the README command
    prints the count and every differing path.
  
  ## ED-R8 (minor): the stage's default d/hosts.js names repositories that export never creates
  
  - File and line: `tahoemap/explorer.py` 1263-1265 (`finish`: `https://raw.githubusercontent.com/<owner>/<repo>-<volume>/main/`,
    i.e. `<repo>-data_1`); `tahoemap/export.py` 890 (`DATA_REPO`: `<repo>-data-1`); `tahoemap/links.py` docstring
    ("repositories named <repo>-data_<k>").
  - Rule: 70-surfaces 6.2 / 6.8 (one naming of the data repositories; the two sections differ, so the code must pick
    one and use it everywhere).
  - Problem: OUT/explorer/web/d/hosts.js on the fixture points at `<owner>/<repo>-data_1`; export and
    the publish scripts create `...-data-1`. The output's own hosts.js is only right after `export --explorer` rewrites
    it (pages opened from OUT without the local data folders, or a site published another way, fetch from a
    repository name that never exists).
  - Check: `cat R/o1/explorer/web/d/hosts.js`; `R/exportx.log` ("<repo>-data-1").
  - Fix: build the default URL from `export.DATA_REPO` (or one helper in links.py used by both), and fix the links.py
    docstring.
  
  ## ED-R9 (minor): legacy test blocks retired beyond the spec's list; nothing runs the publish scripts any more
  
  - File and line: `tests/retire/explorer-data.txt` (entries test_export::too_large, explorer_export,
    explorer_command_line, publish_end_to_end, publish_ps1_end_to_end).
  - Rule: 70-surfaces 10 (explorer-data retires test_export.py:98-100, 135-151, 202-298 only) and section 14 items
    TESTS-206 / TESTS-207 (KEEP: test_export.py:650-655, 713-717, 774 and 328-367 must pass on the converted output);
    contract 8.6 (a replacement implements the fixed check).
  - Problem: the publish end-to-end blocks ran publish.sh / publish.ps1 twice against local bare repositories and
    checked the refs (nothing but `site` and the data `main` pushed, finalized and results untouched, one snapshot per
    branch). Their named replacement `test_explorer_rules::export_lists` only reads the script texts and the upload
    lists; no test executes the new multi-volume scripts. The KEEP blocks of TESTS-206/-207 lie inside retired blocks.
  - Check: `grep -n "publish\.sh\|subprocess" tests/test_explorer_rules.py` (no execution). My own run of the exported
    publish.sh against two bare repositories (R/e2e, remotes replaced as the old block did) passed with one volume:
    exit 0, refs finalized (unchanged), site, main; site d/hosts.js pinned to the data commit. Several volumes were not
    run.
  - Fix: add `test_explorer_rules::publish_end_to_end` (bash, and PowerShell when present: SKIP with reason otherwise)
    on an explorer cut into 2 data volumes (forced `data_volume_max_mb`), with the refs checks of the retired block,
    run twice; or file a request to harness to convert those test_export.py blocks instead of retiring them.
  
  ## ED-R10 (minor): unreasoned spec deviations (validation/report.md, comparisons_view, swap errors per path)
  
  - File and line: `tahoemap/explorer.py` 455-458 and 1045-1047 (`validation/report.md` goes to `text_files`);
    `tahoemap/explorer.py` (no `comparisons_view` import: the comparisons files are read as generic routes);
    `tahoemap/explorer.py` 1532 (`"swap_fallback_errors": len(swap["errors"])`).
  - Rule: 70-surfaces 6.1 (inputs: "`validation/report.md` (shown as text)"), R18 ("Comparisons are read only through
    comparisons_view"), R14 ("failures are counted per path in the stage info swap_fallback_errors").
  - Problem: report.md is in d/files.js only, not shown; comparisons are read without comparisons_view (no deviation
    entry; deviation 3 covers only the per-target projection); the in-place swap keeps the failing paths in
    `swap["errors"]` and drops them, and `manifest.json` says `complete: true` although some old files may remain.
  - Fix: copy validation/report.md into the web volume (d/docs.js texts or `docs/validation-report.md`); add a delivery
    deviation for reading comparisons by route (or read through comparisons_view); store the error list per path in the
    stage info and set `complete: false` in manifest.json when the in-place swap had errors (export already refuses an
    incomplete explorer).
  Scratch run folders deleted (scripts and logs kept in review/explorer-data/).

## Fix step (contract 8.1 step 6)
- 03:58 UTC 2026-12-29: fix step started from WT head 0104f045; review copied to plan/reviews/explorer-data.md in the WT.
  Order: ED-R1 (xref thresholds/parameters), R6, R8, R7, R10 (small), R5 (twins), R2 (group routing, release), R4
  (disk constants measured), R3 (memory: cs/xg blocks), R9 (publish e2e test).
- 03:59: ED-R1 fixed (explorer.stage_infos: xref/<part>/info.json per part; flags check counts null thresholds and
  core.js parameters per stage info file): x1 rebuilt (W/runx.sh out0 x1: peak 664 MB, 0.5 min); flags PASS: 80 of 80
  ids with registry thresholds have them, parameters of 12 stage info files. G 5,000 fixture building in background
  (W/make_5k.sh from frozen WT wt/explorer-data-gen; logs W/logs/pipe5k.log; out W/out5k).
- 04:08: ED-R6 (explorer.unrouted_reason: forms text 19 / legacy 34 / run_fact 12 on the fixture; inventory checks form
  and reason per FileSpec) and ED-R8 (links.data_repo / data_repo_suffix / data_volume_url shared with export; hosts.js
  default <repo>-data-1; links and volumes checks compare with export.DATA_REPO) fixed; 5 checks PASS on x1.
- 04:20: ED-R7 fixed: tsf_reader prints a part whole (_plain: numpy arrays as lists; --max-chars N with '... (N of M
  characters; --max-chars 0 prints all)'), meta values the same; export error lists print every path, the WARN_MB list
  'k of N (all: README.md of the export)' + README section, README check command prints count and every path; explorer
  error lists complete; schema part dup list and t/ definition uncut. New rules check text_cuts (static scan of
  [:n] and '...' in owned sources + tsf_reader run): PASS.
- 04:33: ED-R10 fixed in code: validation/report.md copied to web/validation/report.md (FileSpec = the source's at the
  web path, ED.COPIED_TEXTS; files.js form 'copy'); swap_in lists failures per path (errors, stale_not_removed lists
  of 'explorer/<path>: <Error>'), mark_incomplete sets manifest complete false + swap_fallback_errors; checks
  inventory (copy equal byte for byte) and swap_fallback (monkeypatched rename/replace/remove) PASS; schema_complete
  PASS (4,163 files). comparisons_view: deviation to write in the delivery (generic routes; CV is a display reader).
- 04:48: ED-R2 + ED-R5 fixed: group*.npy routed whole to t/atlas.pseudobulk/group<k>.js (ED.file_real_bytes: NP / P
  x G x 4 = 1.2 GB < 4,500 MiB; streamed through a memory map by write_shard: parts cut up front at PART_RATIO 1.40,
  each encoded alone; FileSpec t/atlas.pseudobulk/group*.js covers parts); listed now only R, R_W0 with their own
  real bytes and ED.listed_reason (release files); RELEASE_TENSORS (in ED, export uses it) = DDL_* x5 + R + R_W0, cut
  along axis 1; LINE_DD 5 arrays (y twins), need() step F / y disk x5; t/ parts FileSpecs for non-pattern names;
  tsf_reader.read_path finds each part's volume. Checks: rows_complete (whole parts joined), split_large (streamed
  group array 13 parts at 1 MiB), release_assets (7 tensors join bit for bit), line_dd (5 arrays), inventory,
  units_reachable (listed 2), schema_complete, schema: PASS.
- 04:41 (clock): ED-R3 in progress (WIP commit): peaks with TAHOEMAP_TEST_CHUNKS=min G 1,222 / 5,000: before 472 / 909
  MB; after NpyFile (slices by file reads, no maps: the xr/g genotype arrays made whole files resident), filtered
  tables by rows x mem_row_bytes > 32 MiB, cs one file per block, shards > 32 MiB raw written alone, pending pool
  bytes <= 96 MiB, pyarrow system pool + 1 thread + glibc mmap threshold 1 MB: 309 / 509 MB. Still +53 KB/token:
  profiling per phase (W/prof.py, prof2.py anon/file RSS, prof3.py tracemalloc). G 5,000 fixture W/out5k (16 min).
- 05:33: ED-R3 WIP commit: StreamTable (cs files' partitioned tables read part by part; rows counted from the key
  column), write_text (zlib stream + base64 in blocks, byte-identical to shard_text), scan_rows (batches of 131,072
  rows, key column first, row-group stats pruning) for every table not partitioned on its route key above 4 MiB in
  memory, filtered passes in blocks of >= nb/32 files up to 0.25 GB, xref_search by batches with needed columns,
  NpyFile for every whole npy, lazy parts <= 32 MiB raw, malloc_trim per block. Peaks (chunks min) G 1,222 / 5,000:
  314 / 475 MB (before the fix step 472 / 909); default chunks 477 / 1,072. Per phase at 5k: cs +255 (one part),
  copy_map +142 (map inline <= 20 MiB), g +136, xg +97, write_whole +75; ~80 MB retained after g (not per block:
  same with 16-token blocks). NEXT: need() from these holds; R4 disk constants; tests; R9.
- 06:10 (clock): need() rewritten (commit): memory = base 0.20 + keys G x 300 B + kept 0.075 GB + 13 KB/token + the
  largest pass (step B block x 3 by unit_bytes_at, step C, a lazy part 32 MiB x 10, map JSON <= 20 MiB x 9, xref terms,
  step F); disk = source_bytes (arrays: FileSpec axes at dims x array_ratio sampled from OUT's array at 6 keys in one
  zlib stream; tables: file bytes x TABLE_RATIO per kind x _scale_of entities; arrays the run did not write skipped)
  + HEAD_BYTES per file + web 1 MB + 80 B/token + map + report; FRESH_BYTES without OUT. Fixture G 1,222: 279.1 MB
  written vs 278.5 estimated, G 5,000: 1,073.1 vs 1,069.0, every key within 10 % + 1 MB and its bound. Memory
  (child, chunks min): peak 0.330 / 0.489 GB, need 0.707 / 0.757 GB (rule PASS both). need(REAL): 2.29 GB, 74-75 GB
  disk (16 volumes; 61 GB without OUT), --with-line-dd 3.95 GB / 113 GB. Checks size_projection, memory_need
  (TAHOEMAP_EXPLORER_BIG_OUT=W/x5 for the G 5,000 fixture). NEXT: R9 publish e2e test; full rules run; invariance.
- 06:25: ED-R9 fixed (commit): rules checks publish_end_to_end (publish.sh twice vs local bare repos, 2 data volumes:
  PASS), publish_ps1_end_to_end (SKIP: no PowerShell), explorer_command_line (CLI export + --pin-data data_2=SHA: PASS);
  retire entries point at them; request explorer-data--6 (harness: convert the five test_export.py blocks).
  NEXT: full rules run (bg), docs section memory/disk, delivery + review answers, invariance R/P/chunks:min + inert blank.
- 05:53 (clock): review answers appended to plan/reviews/explorer-data.md; delivery sections 1, 2, 3, 5, 8, 9, 10
  (deviations 13-16), 11 (review responses) written; section 7 waits for the runs. test_contract --static: PASS 23,
  FAIL 2 -> one_definition (MEM_BYTES clashed with reference: renamed ROW_DTYPE_BYTES; now LEGACY as before) and
  deprecated_unused (standing). test_export.py on x1f: 7 PASS, 5 FAIL (all retired), 2 SKIP (as delivered).
  Running (frozen WT wt/explorer-data-fz1 at 26b3d610; later commits: docs, plan, no_words xref cut, rename):
  invariance R,P,chunks:min (W/logs/invF_A.log), N,K,D,S (invF_B.log), inert blank,extreme,random:1 (inertF.log) in
  /tmp/tahoemap_test_fix (launcher W/start_fix.sh); rules test full on W/x1f with BIG_OUT W/x5 (W/logs/rulesF.log).
- 06:12 (clock): full rules run (frozen fz1) on x1f: 42 PASS, 1 FAIL (no_words: fixed after the freeze), 2 SKIP
  (planted: no --data; ps1: no PowerShell); memory_need had passed vacuously (ru_maxrss of the child carries the
  parent's over fork+exec): now VmHWM of the child; rerun with the WT code and --data: planted PASS, no_words PASS,
  memory_need PASS (fixture 0.327 / need 0.707 GB; G 5,000 0.495 / 0.757 GB).
- 06:23 (clock): fix runs (frozen fz1 26b3d610): invariance R PASS (SAME 288,837, XREF_LABEL 8,394, CERTIFIED 59,
  EXCLUDED_RUN_FACT 280, EXCLUDED_LABEL 111), N PASS (SAME 290,691, RULE 6,432), inert blank PASS (SAME 249,140,
  EXCLUDED_FLAG 47,590, flag units changed 5,930). Running: P, chunks:min; K, D, S; extreme, random:1 (about 24 min
  each at load 4-6). test_contract --out x1f running (W/logs/contract_outF.log).
- 06:46 (clock): inert extreme PASS (SAME 246,967, EXCLUDED_FLAG 49,521, changed 10,439). Waiting: P, chunks:min; K,
  D, S; random:1; test_contract --out x1f (lists_off_on LEGACY, lookups_write_nothing PASS so far).
- 07:08 (clock): P PASS (SAME 295,654), K PASS (SAME 290,850, RULE 6,271), inert random:1 PASS (SAME 243,793,
  EXCLUDED_FLAG 52,636, changed 31,008). test_contract --out x1f: PASS 31, LEGACY 12, FAIL 2 (standing, --4), --static
  head: PASS 23, LEGACY 7, FAIL 1 (standing). Waiting: chunks:min, D, S (load 7-9).
- 07:23 (clock): fix runs complete: invariance R, N, K, P, D, S, chunks:min PASS; inert blank, extreme, random:1 PASS
  (numbers in delivery 7.1). Next: cleanup (frozen WT fz1, /tmp/tahoemap_test_fix, W/x5p, x1p copies), final save.
- 07:26 (clock): fix step DONE. WT head 3a214940 (obj/explorer-data, 65 commits over finalized b77debc8). Review
  answered in plan/reviews/explorer-data.md (all 10 fixed); delivery sections 1-11 updated; request explorer-data--6
  filed. <scratchpad> stands for the session scratch folder (paths shortened in these notes: model-name patterns).
