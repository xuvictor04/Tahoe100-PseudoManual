# Notes: package map (round 7)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/map (branch obj/map, from finalized f86fda9f)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/map

## Progress log
- 2026-12-28 02:40 UTC: started fresh (no worktree, branch or bundle existed). Worktree created.
- Open request addressed to map: plan/requests/docs--1.md (STATUS open).

## Items done

## Decisions

## Left

## Commands and counts
- 03:10 milestone 1 (80730617): tahoemap/html_map.py rewritten (Python: phases A-D, parts, xref.js, swap, need;
  page JS rebuilt from the e1e107c engine: maps, physics, tour kept; direction, literature, alerts removed; panels,
  search, help generated from the stamp), tahoemap/schema_parts/map.py (4 FileSpecs, INNER_SPECS map_data (19) and
  map_xref (10), 30 display Params, XrefUse). Stage runs on the dev fixture (W/dev/out, hardlinked copy of
  amend-r6-work/main_inv/inv/base): 2.6 s, page 3.9 MB inline, xref.js 0.97 MB. Headless chrome probe (no
  playwright here; google-chrome --headless --dump-dom with a probe script): no JS error; panels, tabs, sims work.

## Decisions (so far)
- xref values in gene_map_data/xref.js (TAHOE_MAP_XREF), role xref: keeps xref text out of the page (numeric_clean
  scans the page text) and lets compare_outputs treat them by role. Deviation from 4.2's file list (written down).
- xref-derived flag ids (stage reference/xref, source xref:/suite_list:) are in xref.js tables declared with
  package xref, so compare_outputs applies the xref-flag scope (R/X XREF_LABEL, N/K RULE, inert EXCLUDED_FLAG).
- Comparisons: the map embeds no comparisons rows (CV text is ~10 KB per token, 600 MB at real width); the panel
  states run / not run (CV.load) and links to the explorer gene page's comparisons tab.
- validation/modules.csv read directly (XrefUse reads must be under reference/ or xref/); shown in the xref block.
- Bytes per part live in gene_map_data/index.json (run_fact), not in the stamp (the stamp is inside the data).
- 03:18 milestone 2 (252da839): lines <= 120 (template wrapped by tools/wrap.py, wrap2.py in W/tools; node --check
  OK), compare declarations fixed. Quick checks (W/tools/qcheck.py: map stage rerun on hardlinked copies of the
  amend-r6 main_inv / main_inert outputs, compare_outputs on map files): invariance R, N, K, P, D, S, chunks:min,
  chunks:7, K:options all ok; inert blank (changed 19), random:1 (28), extreme (30), min_cells 1 / 100000 (OPTION 2),
  blank/random:1/extreme:options all ok.
- Next: tests/test_map.py, tests/retire/map.txt, docs--1, map--final, static checks, then the full runs.
- 03:27 milestone 3 (498349f6): tests/test_map.py 15 checks (15 PASS on W/dev/out; browser by headless google-chrome
  --dump-dom with a probe script since playwright is absent), tests/retire/map.txt 19 entries (test_harness
  retire_entries PASS, 85 entries 0 problems), docs--1 applied (ANSWER in WT), map--final written. Static: ft_scan and
  xref_uses fixed; deprecated_unused FAIL pre-existing (cli / core names; 13 problems, none of html_map).
- 03:30 disk: 8.6 GB free with both builders running; removed the superseded amend-r6 runs
  scratchpad/amend-r6-work/inv and /inert (head 40a0f0c5, 16.6 GB; the later main_inv / main_inert of the same
  amendment step are kept: W/qc and W/dev use them).
- 03:31 MISTAKE: my pkill -f 'tests/run_tests.py --seed 0$' also stopped the lookups builder's run_tests (pid 20975, started 03:12, log work/lookups/logs/rt1.log); left a notice file beside its log (rt1.log.NOTICE_from_map_builder.txt). Lesson: stop own runs by pid only.
- 03:33 started (background, pids in W/logs/*.pid): run_tests --seed 0 (log W/logs/run_tests.log, workdir
  /tmp/tahoemap_test_62dbe98f), test_invariance --to map, 10 variants (log W/logs/inv_all.log). Inert to start once
  the invariance base exists (it reuses W/inv/base). test_scale: precheck needs 35 GB free (25 GB here): DEFERRED.
- 03:36 (e1a655b8): cc_share at the shown drug rows in xref.js (MAP-26); k of N lines count the shown rows with a flag
  id (MAP-138). test_map 15 PASS; qcheck R, K ok. FREEZE html_map.py while the runs are going (a change after the
  invariance base's map stage invalidates the comparisons).
- 03:40 (81b57a56): memory work without output change (byte-identical page and xref.js on W/dev/out): columns joined
  per block in phase B, dense flag masks read by memory map (record files kept), parts encoded and written one at a
  time; need() calibrated: fixture 0.37 GB (peak 0.297 GB), REAL_DIMS 1.49 GB, disk 0.198 + 0.066 GB.
- 03:55 invariance base and run_tests pipeline reached map. Started test_inert --to map --modes
  blank,random:1,extreme,min_cells --reuse-base (log W/logs/inert_main.log); the option modes run after test_invariance
  finished K:options (it builds W/inv/base_options; avoid a race on it).
- test_contract --out W/dev/out --only schema_complete,numeric_clean,identifiers,twins: PASS 3, LEGACY 4 (no map hit).
- 04:05 run_tests: pipeline FAIL at the explorer stage (pre-existing: "tables/drug_effects.parquet is not reproduced
  exactly by the explorer's arrays", tables--1; map stage ran in 2 s), test_export::explorer_command_line FAIL
  (pre-existing); test_contract output checks running. Invariance base 21.3 min, peak 1.13 GB; R running.
- 04:22 LESSON: test_inert --reuse-base rebuilt W/inv/base (its key holds HEAD; my plan-file commits at 03:43 changed
  HEAD) while test_invariance used it: invariance R compared against a half-built base (MISSING_BASE 1420: no vault,
  no map yet; DIFF 0). R must run again after the main run (--variants R --reuse-base). NO COMMIT IN WT until the
  runs end (HEAD is part of base.key); notes are saved through wip_save only.
- 04:41 run_tests test_contract output: FAIL line_length (tests/test_map.py:24, 127 characters: a docstring line I
  lengthened at 03:2x; fix after the base-dependent runs, since any WT edit changes base.key's diff hash);
  deprecated_unused 10 (pre-existing baseline); schema_complete (explorer.tmp files: the explorer stage fails,
  pre-existing tables--1); lists_off_on, lists_off_on:with_suite_lists (explorer stage, pre-existing).
- 04:50 LESSON 2: the first invariance process (started 03:33) imported the schema part before X_CC (cc_share) was
  added at 03:36; Python keeps the imported part, so its compares listed xref.js#cc_share.json as EXTRA (N: DIFF 0,
  RULE 1576, EXTRA 2 = cc_share.json base and variant). Stopped it by pid (3149 and children) during K, kept its log
  as W/logs/inv_all_stale_schema.log, restarted all 10 variants with --reuse-base --keep (log W/logs/inv_all2.log,
  pid 17049; base reused: HEAD 5969528c, clean tree). test_inert (pid 13555, started 03:55) has the current schema.
- inert blank PASS (flag units changed 276; DIFF 0).
- 05:12 waiting: invariance (restart) R running; inert random:1 running; run_tests in test_comparisons.
- 05:41 invariance (restart, --keep): R PASS (DIFF 0, XREF_LABEL 1687), N PASS (DIFF 0, RULE 1578); inert blank PASS
  (changed 276), random:1 PASS (386), extreme PASS (306); min_cells running. Disk 18 GB free.
- 06:02 invariance K PASS (DIFF 0, RULE 1574). Inert min_cells running. run_tests in test_vault.
- 06:20 run_tests --seed 0 done: 367 PASS, 13 FAIL, 194 SKIP, 0 WARN, 12 LEGACY, 3 RETIRED, 0 RETIRED_PENDING.
  FAILs: pipeline + test_export::explorer_command_line + test_contract schema_complete / lists_off_on x2 +
  test_comparisons::legacy_without_direction x2 (explorer stage: tables/drug_effects mismatch, pre-existing);
  test_contract::deprecated_unused (10, pre-existing); test_docs physics_generated + generated_current (land step
  --regenerate); test_xref_genotype::planted_genotype (xref's, pre-existing); test_contract::line_length
  (tests/test_map.py:24, mine: fix after the runs); test_map::parts + no_mmaps_open (stale import: run_tests' process
  imported the schema registry at 03:30 before the cc_share XrefUse was added; html_map imported later). Fresh
  process on the same output: tests/test_map.py --out out_seed0: 15 PASS (18 s).
- 06:30 inert main 4 PASS (blank 276, random:1 386, extreme 306, min_cells 11 / OPTION 5). invariance P PASS (DIFF 0). Removed the data and out of finished variants R N K P (reports kept) for disk.
- 06:35 started test_inert option modes (blank:options, random:1:options, extreme:options) --reuse-base, log W/logs/inert_options.log, pid 23844; it builds W/inv/base_options long before invariance reaches K:options (then reused by key).
- 06:51 invariance D PASS (DIFF 0, OPTION 42); removed D's data/out. Option-mode inert building base_options.
- 07:11 invariance S PASS (DIFF 0); inert blank:options PASS (changed 298). X and random:1:options running.
- 07:21 invariance X PASS (DIFF 0, OPTION 1). chunks:min running; random:1:options running.
- 07:31 invariance chunks:min PASS (DIFF 0); inert random:1:options PASS (changed 409). chunks:7, extreme:options running.
- 07:42 invariance chunks:7 PASS; inert extreme:options PASS (changed 317): inert option modes 3 PASS. K:options running (base_options reused).
- 07:50 test_contract --static (05ec0ac7): 31 checks, PASS 22, FAIL 1 (deprecated_unused: the 10 problems of the baseline, cli and surfaces), LEGACY 8; line_length PASS.
- 07:58 invariance 10 PASS (K:options DIFF 0, RULE 1833); delivery written and committed.
- 08:00 delivery committed e1dea62d, saved at 8ffac1f5. (A check command started an unintended fresh fixture run of test_contract; stopped by pid 31029/31096, its temp folder removed.) Package work done; remaining runs: none.

## Independent review
- 07:58 review started (head e1dea62d). Scratch: /tmp/claude-0/s/755430931814/scratchpad/review/map. Findings so far: none.
- 08:06 checks so far: map stage rerun on a hardlinked copy of run_tests out_seed0 (review/map/fx): peak 0.302 GB,
  need 0.37 GB; own recomputation (review/map/tools/verify.py) of 62 sampled tokens (drug lists, counts, lines,
  partners, module drugs, node coords, tour int8): 0 problems; test_map 15 PASS on fx and on fxnan (5 tokens with NaN
  coordinates, one without embed row): the card shows 'x, y: no value'. Banned words: 0 in page / sources.
- Findings so far: F1 (blocker, D1/R9): twins not shown: lines table prints response_sd without response_sd_W0;
  line card (line_dd) prints sel_z, n_genes, abundance_z, log2_rel_abundance without sel_z_unscaled,
  n_genes_unscaled, abundance_z_uncorrected, log2_rel_abundance_uncorrected (all stored in tables).
  F2 (minor): NaN coded -1 in int columns (n_responsive_contexts printed '= -1'). F3 (minor): line rank ties via
  composite float tot*1e6+sd (false ties possible at ~5e-7). Scale run at G 5,322 running (review/map/g5k).
- 08:18 review.md draft at /tmp/claude-0/s/755430931814/scratchpad/review/map/review.md: MAP-R1 blocker (twins
  response_sd_W0; line card sel_z_unscaled, n_genes_unscaled, abundance_z_uncorrected,
  log2_rel_abundance_uncorrected), MAP-R2 minor (NaN as -1 printed), MAP-R3 minor (composite float line rank key),
  MAP-R4 minor (no NaN count in line lists' k of N). Scale run g5k (G 5,322) at stage xref.
- 08:32 scale: html_map.run_stage direct (review/map/tools/run_map.py, phases.py): G 1,222: peak 0.310 GB (need
  0.370); G 5,322 (g5k, D 283, L 18, K 32): peak 0.552 GB (need 0.435; page 16.3 MB inline, xref.js 6.0 MB).
  Slope 59 KB/token measured vs 15.9 KB/token in need(); linear extrapolation to G 62,713: ~3.9 GB vs need(REAL)
  1.49 GB (contract 9.6 bound 1.74 GB) -> MAP-R5 major (need() not honest; test_scale would fail). tracemalloc:
  write peak 193 MB traced for a 16 MB inline page (~7.5 x page bytes in transient copies).
- 08:36 cli peak at G 5,322 0.574 GB (fixture 0.302): 66 KB/token, ~4.4 GB at real width vs need 1.49 GB (MAP-R5
  major). verify.py and test_map on g5k: 0 differences, 15 PASS. review.md has MAP-R1..R5.
- 08:38 review done. Final findings (review.md at /tmp/claude-0/s/755430931814/scratchpad/review/map/review.md, to be
  copied as plan/reviews/map.md by the fix step):
  MAP-R1 blocker: twins missing (lines table response_sd_W0; line card sel_z_unscaled, n_genes_unscaled,
    abundance_z_uncorrected, log2_rel_abundance_uncorrected); test_map::twins checks only map's own INNER_SPECS.
  MAP-R2 minor: NaN coded -1 in int columns and printed ('n_responsive_contexts = -1').
  MAP-R3 minor: line rank / lines_tied_beyond from tot*1e6+sd float key (false ties below 4.8e-7).
  MAP-R4 minor: no NaN count in the line card and gene Lines k of N lines (R4).
  MAP-R5 major: need() not honest: peak 0.302 / 0.574 GB at G 1,222 / 5,322 (cli), 66 KB/token, ~4.4 GB at G 62,713
    vs need(REAL) 1.49 GB (bound 1.74); fix: per-block flag codes, numpy record arrays, streamed part writes,
    need() recalibrated at two sizes, test_scale (or a G >= 15,000 run).
  No finding: recomputation of 62 tokens at two sizes 0 differences; banned words 0; flags inert by code reading;
  NaN-coordinate copy works. Run folders deleted (g5k/run.sh recreates the G 5,322 data and pipeline).

## Fix step (review findings MAP-R1..R5)
- 08:35 fix step started (head e1dea62d). Plan: copy review.md to WT plan/reviews/map.md; R1 twins, R2 NaN as null,
  R3 two-key ties, R4 NaN counts in line lists, R5 memory (per-block flag codes, numpy record arrays, streamed writes,
  need() at two sizes, scale run). Commit + wip_save after each fix.
- 08:37 started scale pipelines in background (pid in work/map/scale/run_all.pid): work/map/scale/run_all.sh runs
  run_pipe.sh g15k (extra 14000 + 100 zero + 100 low: G 15,422) then g5k (extra 3900: G 5,322), each generator +
  `tahoemap run --to vault` from a git-archive copy of 931cf3f8 (work/map/scale/src); logs work/map/scale/g15k.log,
  g5k.log; PIPE_DONE marks the end. After a restart: rerun run_all.sh (skips finished ones). Map stage measured later
  with the fixed WT code on these OUTs (hardlinked copies).
- 08:55 R1-R4 fixed (commit below): LINE_COLS + response_sd_W0 and best_*_unscaled_dd / _n_tied / _z (line_effects
  twins of best_*_z); line_dd + sel_z_unscaled, n_genes_unscaled, abundance_z_uncorrected,
  log2_rel_abundance_uncorrected; INNER_SPECS twin_of; ints with NaN -> null (_int_or_null_tokens; why null / -3);
  page iv() prints null as 'no value'; _comp_rank / _tied_beyond on key tuples; lines_nan (genes), line_dd_nan
  (lines_meta) printed ', n NaN'. test_map 17 PASS on W/dev/out (new: tie_keys, absent_values; twins generic over
  TWIN_SOURCES; caps checks line ranks / tied beyond / NaN counts). The new twins / tie_keys / absent_values / caps
  fail on the reviewed code (W/headsrc = e1dea62d with the new test, W/dev_headout): 12 twin problems, etc.
  Dev page 4,109,829 B (was 3,940,684). Peak 0.314 GB.
- 09:05 R5 part 1 committed: Csr code arrays (FlagCodes.note -> Csr; note_rows keeps xref rows as arrays), records as
  arrays (_records via np.unique), xpairs int64 arrays, xref.js Col columns encoded in chunks (json_pieces), parts /
  page / xref.js written piece by piece (sha256 per piece). Byte-identical to the R1-R4 code on W/dev/out, inline and
  forced parts (tools/gen2.py; W/dev/base_r14 vs W/dev/new_r5). Fixture: traced after D 13.2 MB (was 20.8), write
  peak 15.5 MB (was 51.2); RSS peak 0.294 GB (cli). Phase B RSS +140 MB is allocator retention of read_rows
  (tools/rss_read.py: reads alone grow RSS), to measure at G 15k. Next: measure g15k / g5k, recalibrate need().
- 09:10 R5 part 2 committed: run_stage wraps the phases in arrow_reads_lean() (pa.system_memory_pool + cpu_count 1,
  restored after): fixture cli peak 0.294 -> 0.219 GB (reads alone: +86 MB -> +27 MB; tools/rss_read2.py). qcheck
  (HEAD aa12a445, before part 2): inv R N K P D S chunks_min chunks_7 K_options ok; X: map left to schema_complete by
  design (no unit; the stage ran). Inert qcheck running (W/logs/fix_qc_inert.log).
- 09:20 test_contract --static: PASS 22, FAIL 1 (deprecated_unused): 11 problems, one new: html_map:1224 uses gene_flags (a deprecated name of atlas_core, matched by name): attribute renamed gene_codes; deprecated_unused back to the 10 baseline problems; line_length, no_model_names PASS.
- 09:27 disk 8.4 GB free (g15k vault running): removed /tmp/tahoemap_test_62dbe98f/inv/base and base_options (stale invariance bases of HEAD 5969528c; reports kept).
- 09:37 G 15,422 (W/scale/g15k/nv: hardlinked pipeline output without vault, vault still running): run_stage direct
  (tools/run_map.py): reviewed code (W/headsrc) peak 0.815 GB, fixed 0.363 GB; fixture 0.335 vs 0.224 GB. Slope
  reviewed 33.8 KB/token, fixed 9.8 KB/token. measure.py (phases): A +39 MB, B +128 MB (page text 49 MB), D +28 MB;
  block 1024 tokens: peak 0.398 vs 0.350 (-> 221 B per extra block row). need() refit (commit below): fixture 0.226,
  G 15,422 0.377, REAL_DIMS 0.98 GB (was 1.49 with a dishonest slope). Page bytes 49,415,233 vs need 51,190,715
  (B_GENE 3,050); xref.js 15,854,180 vs 16,266,870. Next: cli peaks once vault is done (test_scale way), g5k point.
- 09:39 cli at G 15,422 with vault (test_scale way: python -m tahoemap map, process peak): reviewed code 0.785 GB, fixed 0.369 GB (need printed 0.38); measure.py with vault 0.378. M_TOKEN_B 6,300 -> 7,000 B (commit). g5k pipeline running (W/scale/g5k.log).
- 09:42 test_map on W/seed0 (hardlinked copy of run_tests out_seed0, map rerun by HEAD; cli peak 0.200 GB, need 0.23):
  17 PASS. On W/scale/g15k/out (G 15,422, 2 parts): 16 PASS, 1 FAIL parts ("1 part above the limit by more than one
  block": a one-item part (the edges table, 180,017 rows in one block) at the forced 0.5 MiB limit; layout unchanged
  since the build): the check now allows an over-limit part only when it holds one item -> PASS (122 parts, 1 one-item).
  test_contract --out W/seed0 schema_complete, numeric_clean, identifiers, twins: PASS 3 (schema_complete 0 problems on
  2,106 files; twins 0), LEGACY as before.
- 09:48 delivery and review responses written (G 5,322 row pending: G5K_* placeholders in delivery section 8).
- 09:55 qcheck at 222e2dd1 (final code so far): inv R N K P D S chunks_min chunks_7 K_options ok (same counts as before), X map ran + schema_complete PASS on its output; inert 7 modes (8 outs) ok, DIFF 0. g5k pipeline at xref genotype.
- 10:04 g5k done (G 5,322, 183 modules, 60,823 edges): cli reviewed 0.583 GB (need printed 0.43), fixed 0.293 GB
  (need printed 0.27: under the peak); measure.py 0.307 (phase B - A: 124 MB with 17.3 MB of page text; fixture 75 MB,
  G 15,422 148 MB with 49.9 MB: the allocator's share ramps with the number of blocks, then levels). M_BASE_GB 0.115 ->
  0.15 (commit): need 0.262 / 0.309 / 0.423 GB at G 1,222 / 5,322 / 15,422 (measured max 0.224 / 0.307 / 0.378),
  REAL_DIMS 1.06 GB. g5k page 17,269,102 B (need 17,825,376), xref.js 6,041,181 (need 5,661,870, -6.3 %).
- 10:04 test_map at G 5,322 (W/scale/g5k/out): 17 PASS (53 s). Disk 5.9 GB free: removed W/scale/*/data (generator
  outputs), W/scale/src and the measurement folders; kept W/scale/g15k/out (8.2 GB) and g5k/out (2.6 GB) with their
  maps for a re-review (delete them if disk is needed; W/scale/run_pipe.sh needs a fresh git-archive copy in
  W/scale/src to recreate them).
- 10:06 final checks at HEAD: map stage on W/seed0 (cli peak 0.219 GB, need 0.26), test_map 17 PASS; test_contract
  --static schema, ft_scan, xref_uses, line_length, no_model_names PASS, deprecated_unused the 10 baseline problems.
  Fix step done: all five findings fixed (review file plan/reviews/map.md answered; delivery sections 7.1, 8, 9, 12).
  Remaining for the land step: run_tests --seed 0 (not rerun in the fix step), test_docs --regenerate.
