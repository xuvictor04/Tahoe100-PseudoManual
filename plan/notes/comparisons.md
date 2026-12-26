# Notes: package comparisons (round 5)

Worktree: WT (the worktree path the build step names; branch obj/comparisons, from finalized c9f98272)
Work folder: W (the work folder the build step names; synthetic data, runs, logs)

## Log
- 2026-12-26 14:41 start; worktree created fresh from finalized c9f98272 (no branch, no bundle before). No open
  request addressed to comparisons (grep 'OWNER PACKAGE: comparisons' in plan/requests: none). Read brief and
  plan/spec/read/comparisons.md in full.
- 14:5x registry part (21 flags F1-F21, npy inputs ':value'), docs/flags/comparisons.md, schema part
  (check_records clean). Renames: Z_CLIP -> RESP_Z_CLIP, ROW_GROUP_GENES -> PAIR_ROW_GROUP_GENES (Param names
  global; embed / tables register the spec names) = deviation.
- 15:09 comparisons.py all phases A-J; first full run on W/out0 (seed 0): 0.7 min, 26 low-count sets, 60 random,
  26 control, 84,503 rows per gene-target file, 151,470 level pairs, level lambda 1.004.
- 15:14 ft_scan clean (FLAG_UNIT_WRITERS: _mask_if_exists, _flag_ids, flag_lines). test_contract --out W/out0:
  only FAILs deprecated_unused (pre-existing on finalized: cli EFFECTS_VERSION etc.) and lists_off_on (offline
  run: reference/validate/... without stamps).

## Status
- items done: 1.x constants, 2.1-2.12 phases, 3 need, 4 schema part, 5 flags part, test_groups.
- left: comparisons_view.py (6.1), docs/comparisons.md (7), tests/test_comparisons.py + fixture, retire list,
  synth_plants/comparisons.py, delete direction tests/fixtures/docs, requests comparisons--1/2/4, acceptance runs
  (run_tests, invariance, inert, scale), delivery file.
- Commands: W/out0 built with `python3 -m tahoemap run --redo --data W/data0 --out W/out0 --min-cells 10 --offline
  --dims 32 --reference-cache W/refcache0 --memory-gb 6`; stage alone: `python3 -m tahoemap comparisons --out
  W/out0 --memory-gb 6`.
run_tests started 15:39
15:42 started run_tests (W/rt, log W/logs/run_tests0.log) and test_invariance (W/inv, log W/logs/invariance.log)
- 16:10 invariance R, N PASS (2055 SAME, 0 DIFF); run_tests in progress: pipeline exit 1 in legacy explorer (tables--1, as on finalized); comparisons stage OK in the fixture run; fixed A5 word 'upstream' in a docstring
- 16:37 run_tests seed 0: 247 PASS, 11 FAIL, 260 SKIP, 13 LEGACY, 3 RETIRED; FAILs: known 5 (pipeline explorer, explorer_command_line, deprecated_unused, schema_complete explorer.tmp, lists_off_on) + numeric_clean x2 (fixed after) + blocks_inventory (comparisons--4) + generated_current (comparisons--2) + planted_level_pairs (rule-caused) + legacy_without_direction (explorer). inert started (W/inert).
- 16:50 invariance R N K P D PASS (DIFF 0); inert running; static contract: 18 PASS, 1 FAIL deprecated_unused (pre-existing), 11 LEGACY; numeric_clean on rt fixture: LEGACY only
- 17:20 invariance R N K P D S PASS; inert blank PASS (193 flag units changed, DIFF 0); scale deferred (disk 34 GB < 35 GB precheck, load 18-22 from two builders)
- 17:40 invariance X PASS; inert random:1 PASS (250 flag units changed)
- 17:55 invariance chunks:min PASS; inert extreme PASS (197 flag units changed)
- 18:20 invariance 9/9 PASS; inert 4/4 PASS; delivery written; scale DEFERRED (disk 31 GB < 35 GB precheck)
- 18:25 BUILD DONE: head 80739da1 (obj/comparisons). Delivery plan/deliveries/comparisons.md. Acceptance: units 12/12;
  test_comparisons in run_tests 29 PASS, 2 FAIL (planted_level_pairs rule-caused; legacy_without_direction tables--1);
  run_tests 247 PASS 11 FAIL (all request-caused / pre-existing / fixed after); invariance 9/9 PASS; inert 4/4 PASS;
  static contract no package FAIL; scale DEFERRED (disk). Requests open: comparisons--2 (docs), comparisons--4 (harness).

## Independent review
- 18:19 review started (head 80739da1, branch obj/comparisons). Scratch: review/comparisons/ in the session scratchpad.
  Read brief, reading file sections 1-8, delivery. Mechanical scans: 0 lines > 120, 0 model names in owned files;
  BANNED_WORDS hits only 'because' (substring of 'cause'; docs/comparisons.md:60) and retire block ids. Next: rerun
  the stage on a copy of the seed-0 inputs, recompute samples, measure memory at two tiled sizes.
- 18:36 recomputed on a rerun of the seed-0 inputs (head 80739da1): selection, sides, line_used, low-count sets,
  target rule, partner_of, D / base_D, cells_chi2, BH of every family and log10_q_set, exact-set T and log10_p_own,
  covariates, residuals, level-pair r / p / r_swapped all equal (max err <= 3e-7).
- FINDING CMP-R1 (major): `_log10_n_arr` (comparisons.py ~1412) passes (nl + no, nl) to `_n_arr_vec(n_used,
  n_low_used)`, which computes C(a + b, a) with a = n_low, b = n_used: log10_n_arr = log10 C(2 n_low + n_other,
  n_low) instead of C(n_low + n_other, n_low). Shown: seed-0 baseline file, 84,503 rows: 100 % match the wrong
  formula, 0 % the right one; true n_arr < 1000 in 25,728 rows, stored < 1000 in 8,647. It feeds the guard's
  `few` rule and the floor -log10(n_arr_t) of 2.6 step 7, so log10_p / own_used are wrong. Fix: `n =
  _n_arr_vec(np.asarray(nl) + np.asarray(no), nl)` -> call with the argument order the helper expects (or rewrite
  _n_arr_vec to take (n_low, n_other)); add a unit check log10_n_arr == log10 C(n_low_used + n_other_used,
  n_low_used).
- memory: tiled OUTs (gene axis x10 / x30 of the seed-0 inputs) running; suspect `_phase_level` keeps ~15 R2-length
  arrays alive while `_level_dd` runs (called from inside it), not counted by need() (phases counted apart).
- 18:45 CMP-R1 impact (rerun with a patched copy, seed-0 inputs): response 9,446 / 84,503 rows change log10_p
  (own_used 9,444), baseline 8,525, cells 1,885 of 24,338; log10_q of ~97 % of rows change. Worst: baseline cset 25
  target 1211 (n_low 16, n_other 2; C(18,16) = 153 arrangements): built log10_p -6.59 (pooled tail), stored
  log10_n_arr 9.34; fixed -2.18 = log10(1/153).
- FINDING CMP-R2 (major): test_groups seeds its pooled-null subsample with the group's position in the caller's list
  (label_free_seed("comparisons.null_subsample", gi, kind)); spec 1.2 says label_free_seed("comparisons.test_groups",
  *seed_parts, n_low, n_other). Same group at position 0 vs 1 (NULL_MAX lowered to 1e5 to stand for the real size,
  where G x 200 = 12.5 M > NULL_MAX): 1,208 / 1,222 rows change log10_p_pooled (max 0.073). Fix: seed the subsample
  with label_free_seed("comparisons.test_groups_null", *seed_parts, n_low, n_other, KIND_CODE[kind]).
- FINDING CMP-R3 (minor): ref_ratio_best uses every set line with a finite s, not the target's used lines (2.7):
  1,478 / 83,137 rows differ on seed 0. Fix: mask with c.used[t, W] in _resp_stats.
- memory runs: x10 tile (G 12,220) running with full constants; x40 tile (G 48,880, R2 6.06 M) with PERMS 10 /
  N_RANDOM 2 (phase G only). _overlaps alone at S0 20,000: 1.29 GB traced (phase D, absent from need()).
- 18:55 FINDING CMP-R4 (major): need() under-counts the level phase. x40 tile (G 48,880, R2 6,058,800; PERMS 10 /
  N_RANDOM 2 so E is short; phase G unchanged): peak RSS 2.22 GB (info peak_rss_mb 2280) vs need() mem_gb 1.053
  (rule peak <= 1.10 need + 0.10 = 1.26: FAIL). RSS timeline: 0.59 GB before G, 2.20 during the pairs (266 B per
  R2 row; need counts 128), 1.74 kept through level_dd (190 B per R2 row still held: _phase_level calls _level_dd
  with ~17 R2-length locals alive - xi, rr_unc, r_un, n_un, dof, elig, m_unc, Tunc, lp_unc, _Tun, lp_un, key, sw,
  has_sw, r_sw, lprd, kap - plus bh and masks). Extrapolated to REAL_DIMS (R2 12.54 M): pairs ~3.3 GB + base,
  level_dd ~2.4 GB held + ~1.5 GB own -> ~5 GB vs reported 2.314. Phase A block 45 B per element (declared D*12 per
  gene column; whole G in one block at --memory-gb 3..6: ~3.2 GB at REAL_DIMS). Phase D (_overlaps) absent from
  need(): 1.29 GB traced at S0 20,000.
- 19:00 x10 tile full constants: peak RSS 1.412 GB vs need 0.615 (FAIL of the scale rule); phase E 16.4 min of 17.1
  (735 sets + 60 random, 1.05 M rows, load ~14). review.md drafted with CMP-R1..R4 (review/comparisons/review.md in
  the session scratchpad).
- 19:05 FINAL independent review (full text: review.md in the session scratchpad review/comparisons/):
  CMP-R1 major: _log10_n_arr computes C(2 n_low + n_other, n_low) (comparisons.py 1412 via _n_arr_vec 388): wrong
    log10_n_arr in every row, wrong few-rule / floor in _guard; 9,446 response / 8,525 baseline / 1,885 cells
    log10_p change when fixed. Fix: C(n_low + n_other, n_low) + unit check on every row + rewrite fixture.
  CMP-R2 major: test_groups null subsample seeded by group position gi (2958); reversing the group list changes
    log10_p_pooled in 1,208 / 1,222 rows when the null exceeds NULL_MAX (real size). Fix: seed from seed_parts,
    n_low, n_other, KIND_CODE.
  CMP-R3 minor: ref_ratio_best ignores the target's line_used (1343); 1,478 / 83,137 rows differ. Fix: & c.used[t, W].
  CMP-R4 major: mem_need about half the peak: x10 tile 1.41 GB vs 0.615; x40 tile 2.22 GB vs 1.053 (rule bound 1.26);
    _phase_level keeps ~17 R2 arrays alive through _level_dd; phase A block 45 B/element (whole G in one block);
    phase D _overlaps (1.29 GB at S0 20k) not in need(). REAL_DIMS estimate 4.5-5 GB vs 2.314 reported.
    Fix: split level pairs / level_dd, blocked pair columns, real phase-A bytes, add D sets, recalibrate.
  CMP-R5 minor: planted_level_pairs fails by construction on the seed-0 fixture (10 of 40 rows q < 0.1; 29 of 40
    r > 0 with log10_p_uncalibrated < -3). Fix: ask the plan; test uncalibrated p on the fixture.
  CMP-R6 minor: np.diff in _own_counts outside errstate -> RuntimeWarning every run.
  CMP-R7 minor: comparisons_view _set_head k_of_n without the file path.
  Scratch run folders deleted (and a stray out_t10/ the reviewer's first relative-path run left in the worktree).

## Fix step (review CMP-R1..R7)
- 19:00 fix step started; review copied to plan/reviews/comparisons.md in the worktree. Head before: 80739da1.
- 19:20 e7bae5f6: R1 (_n_arr_vec(n_low, n_other) = C(nl + no, nl) from a table), R2 (test_groups null seed
  "comparisons.test_groups_null", *seed_parts, n_low, n_other, kind), R3 (ref_ratio_best masks c.used), R6 (np.diff
  inside errstate), R7 (_set_head k_of_n names comparisons/line_sets.parquet). Checks: guard_rule through _test_set +
  no warning of _own_counts; new n_arr_rows, ref_ratio_used_lines; test_groups_api order check (NULL_MAX lowered);
  view_rows capped lists name the file; row_groups_fixed: no Warning in the stage logs. Negative controls: every new
  check FAILs on the old code / old out0 run (n_arr_rows 84,503 / 84,503 baseline rows; ref_ratio 1,478 / 83,137;
  order: log10_p_pooled differs; view: set 22 heading; guard: warning + log10_n_arr 1.92 vs 1.30).
- Next: R5 request (comparisons--5 to the plan), R4 memory restructure (phase G split, phase A bytes, D sets in
  need), then rerun fixture W/out1, --write-fixture, run_tests, invariance, inert, tiled memory runs.
- 19:25 R5: request plan/requests/comparisons--5.md (to the plan) + planted_level_pairs fixture rule (29 of 40 rows
  r > 0 and log10_p_uncalibrated < -3, all with abs(r_swapped) < abs(r); q count 10 reported). W/out1 = stage rerun
  with R1/R3 (diff vs out0: response log10_p 9,446, own_used 9,444, log10_q 81,420; baseline 8,525; cells 1,885;
  selectivity 4; ref_ratio_best 1,478 = the review's numbers; cset 25 target 1211 log10_p -6.59 -> -2.18).
- 19:40 R4 code: _phase_level = _level_resid + _level_pairs (3 passes over LEVEL_PAIR_BLOCK blocks, _Cols temp
  comparisons/_tmp/level_pairs 52 B/row, blocked BH; swapped r recomputed in the block) + _level_dd(c);
  _target_counts at end of F releases fam_rows/target_rows; resp_adj/z/s/clipped released after E; _overlaps
  float64 jaccard by _OVL_ROWS 256 rows of the SET_BLOCK product; phase A A_GENE_COL_BYTES 48 / A_DD_ROW_BYTES 24.
  W/out2 (new code) byte-identical to W/out1 in all 105 files except info.json run facts. Next: need() rewrite,
  tiles x10 / x40 memory runs (reviewer's tools in review/comparisons/tools: tile.py, memrun.py, need.py).

### fix step 19:45
- abd9cf22 (saved): phase E blocks (_contrast_rows, _standardise/_own_counts by _CONTRAST_ROWS rows; null sorted in
  place), level_dd q arrays one at a time, _holds()/need() per phase, phase_memory check (tests). out3 = out1 bytes.
- phase_memory on fixture (abd9cf22): FAIL E 189 MB traced vs 47.8 holds, F 71 vs 43, G level_dd 109 vs 21 (load 12.4
  vs 9.2). Delivered code (negative control, tools/traced_old.py + mem/pkg_old with _holds extracted): E 228 vs 53,
  F 80 vs 44, G pairs 144 vs 24, G level_dd 144 vs 15 -> check catches R4.
- E per-set (tools/prof_e2.py): _contrast temporaries 16 x rows x C x 8 (rows <= RESP_BLOCK K = 2560: 66 MB per
  thread); per-set arrays ~9 x targets x C x 8 (E_COPIES 10); dd ~12 D C 8. E holds rewritten: max(THREADS x (blk +
  ...t_low), blk + random set + null subsample).
- uncommitted: lean _partner_csr (sort in place + first-of-run; equal to np.unique on out1 and t10), flag_resp_tests
  by _FLAG_ROWS sub-blocks, E holds. Running: prof_fg (F/G snapshots) and out4 identity rerun.
- x40 tile (pkg40 before E blocks): peak 1.267 GB; phases load 1.014 A 0.926 B .38 C .425 D .425 E .737 F 1.225
  G 1.077; need(new, pkg40) 0.873 -> need must rise (load, F).

### fix step 19:47
- 7cd1f1a0 saved: lean partner CSR (= np.unique result), flag_resp_tests sub-blocks (_FLAG_ROWS), E/F/G holds from
  traced per-step costs (E_COPIES 10, E_DD_COPIES 12, F_ROW_BYTES 110, F_GROUP_ROW_BYTES 850, CAL_VALUE_BYTES 120).
  out4 (that code) = out1 bytes. f74e3d7b saved: fixture rewritten (3 family rows), "phase G-level_dd" log line.
- phase_memory PASS on fixture now (E 244 vs 292, F 71 vs 74, G level_dd 109 vs 123 MB).
- need: fixture 0.552 GB (E), REAL 2.236 GB (F 2.156, E 2.113).
- running: mem2_t10 (pkg10 = worktree code) and mem2_t40 (pkg40 reduced consts) memrun2 chunks=min since 19:42;
  tc_full (fresh seed-0 pipeline + all checks) since 19:47. logs in work/comparisons/logs.

### fix step 20:05
- tiles with final code (memrun2 chunks=min): x10 peak 1.185 sampled / 1.207 ru_maxrss vs need 1.174 (bound 1.391)
  PASS; x40 (pkg40) 1.165 / 1.213 vs need 1.240 (bound 1.464) PASS. Peak phase F at both. RSS floor after F 0.67-0.70.
- fixture rewritten (f74e3d7b). tc_full (fresh pipeline, all checks): 31 PASS so far, waiting for flags_inert_toy,
  legacy_without_direction, fixture_rows. R4 answer written in plan/reviews/comparisons.md.
- next: delivery sections 7/8/12 + status; run_tests --seed 0; invariance subset; final save + StructuredOutput.

### fix step 20:22
- tc_full (fresh seed-0 pipeline, 34 checks): 33 PASS, 1 FAIL legacy_without_direction (tables--1). fixture_rows PASS.
- delivery updated (status, 7, 8, 9 dev 2/7/8/9, 10 with --5/--6, 11, 12 review responses); answers in
  plan/reviews/comparisons.md for R1-R7; request comparisons--6 (need holds table). Saved 9bd72b1c.
- running since 20:05: run_tests --seed 0 (W/rt2, logs/run_tests_fix.log), invariance P,R,chunks:min,chunks:7
  (W/inv2, logs/invariance_fix.log; base 9.8 min done). After: fill section 7 rows, StructuredOutput.
- 20:45 invariance P PASS (SAME 2063, DIFF 0); R running; run_tests at test_surfaces_rules.
- 21:03 invariance R PASS (SAME 2055, DIFF 0); chunks:min running; run_tests in test_comparisons.
- 21:22 run_tests seed 0: 251 PASS 8 FAIL (request-caused/standing); invariance P,R,chunks:min,chunks:7 4 PASS DIFF 0. delivery final.
- 21:30 LAND round 5 NOT DONE: diff finalized...obj/comparisons has 3 paths outside owns, added by commit 05a599d0
  (reference cache sidecars written by a test run): tests/fixtures/reference_cache/{Homo_sapiens.GRCh38.112.gtf.gz,
  chembl_drugs.json,gtf_genes.parquet}.meta.json. Fix: git rm them on obj/comparisons, then land again.

## Land repair 1 (round 5)
- 21:29 merged finalized (only WIP saves since c9f98272) -> 23fc974b. No open request addressed to comparisons.
- 21:30 39e30321: git rm the 3 reference_cache/*.meta.json; root cause: test_comparisons passed
  tests/fixtures/reference_cache itself as --reference-cache (legacy_without_direction and main's pipeline), so the
  reference stage wrote sidecars + gtf_genes/gtf_proteins.parquet into the repo. Now _cache_copy() gives a fresh copy
  in the work folder; legacy_without_direction FAILs when a file appears in the fixture folder. Untracked
  gtf_*.parquet leftovers removed from the worktree fixture folder. Saved be42af21.
- 21:30 running: run_tests --seed 0 (W/rt3, W/logs/run_tests_land1.log). rt2 deleted (results kept in
  W/logs/rt2_test_results.json). Next: test_contract --static, line length / model names, test_docs --regenerate +
  generated_current, delivery 'Land repair 1', commit, wip_save.
- 21:52 run_tests seed 0 at 39e30321 (W/rt3, 21 min, unloaded): 251 PASS 8 FAIL 260 SKIP 15 LEGACY 3 RETIRED, the
  same status for every block as rt2; fixture folder untouched. test_contract --static: 18 PASS 1 FAIL
  (deprecated_unused, standing) 11 LEGACY. test_docs in a scratch worktree after --regenerate (5 docs files):
  generated_current PASS, 18 PASS (the land step's standing action; not committed here, files not owned).
- 21:54 9a6a8c6a: _dir_state (size, mtime) check of the fixture folder; negative control (fixture folder passed
  directly, scratch worktree): FAIL "5 files written" (3 sidecars + gtf_genes/gtf_proteins.parquet); default --work
  now <harness work folder>/comparisons. Saved e2c3439a.
- 21:55 running: run_tests seed 0 at 9a6a8c6a (W/rt4, logs/run_tests_land1b.log); test_comparisons standalone
  default work (logs/tc_land1_full.log). Then delivery 'Land repair 1', commit, save, StructuredOutput.
- 22:26 land checks at 9a6a8c6a: run_tests seed 0 (W/rt4, 28.7 min) 251 PASS 8 FAIL 260 SKIP 15 LEGACY 3 RETIRED,
  every block's status = rt3 = rt2; test_comparisons standalone (default work /tmp/tahoemap_test_<hash>/comparisons)
  33 PASS 1 FAIL legacy_without_direction (tables--1); static 18 PASS 1 FAIL (standing) 11 LEGACY; 0 long lines,
  0 model-name hits; diff finalized...obj/comparisons: 22 paths, 0 outside owns + plan files. Repo clean after runs.
- 22:28 delivery: 'Land repair 1' = section 13, land-check table at the top of section 7, status summary. Committed.
  LAND REPAIR 1 DONE; ready for the land step.
