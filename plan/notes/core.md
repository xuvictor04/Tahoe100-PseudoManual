# Notes: package core (round 2)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/core (branch obj/core, from finalized 9f9b7eb4)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/core

## Status
- 2026-12-07 02:29 started; worktree created from finalized; brief and plan/spec/read/core.md read in full.
- No open requests with OWNER PACKAGE: core.

- 03:02 effects/tensor rewritten, committed ce1a7323 (wip saved). 03:35 schema part, registry, docs/flags/core.md
  written; static contract checks pass except deprecated_unused on cli (contract-owned names, core--final).

## Decisions
- Registry inputs naming arrays get ':value' (array Col name) or ':mask' (flag masks): the format needs ':'.
- POS_CLEAN_Z -> Param POS_DONOR_Z (identifier check bans the word); legacy info key pos_clean_z kept.
- stream.DEPRECATED leaves out T and subprocess (bare-name check would hit every import subprocess); still importable.

## Done (item ids)

## Left

## Commands that pass (TAHOEMAP_TEST_MEMORY_GB=6)

## 03:50 UTC (build step round 2, continued)
- Committed e8acb2ee / 7a8db796 (test_core_rules with 48 checks, synth_plants/core.py with 3 metadata plants,
  atomic text writes via tlib.write_text_atomic, quiet_block via catch_warnings + np.errstate, TokenOverflow names
  ids and file, metadata_columns_missing as {column: [files]}). wip_save done 03:42.
- test_core_rules standalone on W/tcr (data_p0 + outp): all PASS except old_method_equivalence SKIP (cut).
- test_contract --static: 14 PASS, 9 LEGACY, 1 FAIL deprecated_unused (cli uses; request core--final).
- run_tests --seed 0 running in W/rt (expect preflight stop: request core--3).

## 04:08 UTC status (build step, round 2)
- First stand-in run_tests (wt_req, stand-ins core--3/4/5): 278 PASS, 24 FAIL, 30 SKIP, 1 WARN, 4 RETIRED.
- Fixed in core: build stamp info carries `data` again (export PUBLISH.md, cli partial-build reason); core JSON
  FileSpecs declare leaves (compare_outputs EXTRA in core files 0). Tried a `w` column in legacy wells.csv (spec 3.11)
  and reverted it (deviation 5: legacy tables inserts its own w).
- New requests: core--6 (contract: test_contract toy embed stage stops on missing_inputs), core--7 (contract: STAMP
  leaves info.*.*, vehicle.matched.*, vehicle null, inputs {}). core--4 owner corrected to explorer-data.
- Retire: 4 spec known breaks (browser blocks, until explorer-app) + 19 failing reader blocks with pending
  replacements; the tables n_dd_depleted block PASSes so it is not retired (deviation 18).
- Commits 20b601f5, c2620a72; wip_save at 04:06. Second stand-in run_tests (W/rtq, log W/logs/run_tests_req2.log)
  and worktree run_tests (W/rt, log run_tests_wt2.log) running.

## 04:30 UTC status
- Stand-in run 2 (core--3..8 stand-ins): run_tests 302 PASS / 8 FAIL (4 = core--2/core--final contract output checks,
  4 = retire replacements in existing reader rules files -> now test_core_rules::legacy_units); invariance 7/9 PASS
  (S: build n_files now run facts in core + core--7; X: run_options option -> core--8); inert 4 FAIL, all `rows` units
  of flag-chosen files (core--8 item 4).
- Commits 3b289de8 (plates in plate order, A1), 54e4bf53 (legacy_units check, n_files run facts); wip_save eb3b9ed2.
- Final stand-in suite running (tools/run_req_all.sh): run_tests || invariance, inert, test_core_rules, scale
  (build,effects only: tensor at 62,713 tokens needs 12.7 GB, disk ~17 GB free shared).

## 04:45 UTC status
- Final stand-in suite: run_tests 303 PASS, 4 FAIL (core--2 x3, core--final), 34 SKIP, 1 WARN, 13 LEGACY, 10 RETIRED,
  15 RETIRED_PENDING. Invariance R N K P D X chunks:min chunks:7 PASS; S PASS in a rerun with the core--7 n_files
  stand-in (SAME 601, DIFF 0). Inert blank, random:1, extreme, min_cells PASS.
- Pending: stand-in test_core_rules (W/logs/tcr_req.log), scale build,effects (W/logs/scale_req.log); then delivery
  commit + wip_save.

## 05:10 UTC status
- Stand-in test_core_rules: 49 PASS, 1 SKIP (cut). test_scale SKIPs (precheck 35 GB free, machine has 17 GB):
  by-hand build+effects at 62,713 tokens on wt_req: build 0.18 min, peak 0.707 GB (need 0.886), disk 3.036 (3.039);
  effects 8.7 min, peak 0.443 GB (need 0.416; rule 1.1x+0.1 ok), disk 2.748 (2.777). Tensor at scale DEFERRED (disk).
- Found: contract's dims_from_build reads dose/conc, sample_map has conc_source -> D 95 / VP 7 instead of 283 / 20;
  request core--9 (contract).
- Commit 1bc8e186 (delivery + core--9); wip_save 18258e41. Worktree run_tests at HEAD rerunning (logs/run_tests_wt3.log).
- 05:25 UTC: worktree run_tests at 1bc8e186: 76 PASS, 6 FAIL (core--3 x3, core--6, core--5 x2), 250 SKIP. Commit 02d019ba, wip_save 497c3e1c. Build step done.

## Fix step (review plan/reviews/core.md, 8 findings CORE-R1..R8)
- 05:30 UTC: started; review copied to the worktree plan/reviews/core.md. Order: R1, R3, R8, R5, R4, R6, R2, R7,
  then acceptance reruns on the stand-in copy (work/core/wt_req refreshed from HEAD + stand-ins).
- 05:40 UTC: R1 + R6 + R3 code done (commit in worktree). tensor need: every file keyed (tlib.flag_disk_bytes from the
  registry), steps chunk/wells/flag (tensor.need_steps); REAL_DIMS tensor mem 0.664 (was 0.601), effects disk 8.288.
  New checks test_core_rules::need_covers_outputs (test_scale disk rule on fixture files), tensor_step_memory
  (tracemalloc per step); old flag_clipped gives flag step 29.3 MB vs need 15.2 MB (FAIL) -> fixed 14.7 MB.
  tensor/effects outputs bitwise equal to review out0 at chunks 1, min, 7 (work/core/fix/cmp_tree.py).
- 05:45 UTC: R4, R5, R8 done (worktree commit). build need REAL_DIMS mem 1.747 (60 B/entry). New UNIT checks
  build_workers_memory, streamed_partial, not_copied_kept PASS on wt_req. Request core--10 (docs: README etc.).
  Next: R2 old_method_equivalence (inject old f1 via monkeypatch of atlas_core._raw_fac first call), then R7 plants.
- 05:57 UTC: R2 done (worktree commit): old_method_equivalence PASS on wt_req (work/core/tcrf/core_rules/old_eq):
  1179/1198 comparable columns; every 10.2 item equal with the e1e107c f1 injected (subprocess patches
  atlas_core._raw_fac first call per sweeps); plain run f1 items differ (W2 72 values etc., reported); dd cell flags
  equal old 'toxic' 2/2 and 'low cells (technical?)' 13/13. Next: R7 plants.
- 06:00 UTC: R7 done (worktree commit): planted run in test_core_rules (work tcrf/core_rules/planted, build->tensor
  19 s): small_line 150 cells flagged; few_comp 149 comp genes flagged; NaN dose rows 'plate 4'/'plate 5'; tied
  plate4 vp 12 marked; lone row well n_row_peers 0; few_called 6 calls, beta_n 6, flags; huge_z (20 reads/cell
  added; multiplying sparse counts does not move the median over lines) DD_z 41.3, q 0, log10 q -369.6;
  constant_token via W1 column 0 set to 0 before sweeps (0.25 gave source 1: position effect). All 8 checks PASS.
  Next: acceptance reruns on refreshed wt_req (make_req.sh + run_req_all.sh), then delivery/review answers.
- 06:25 UTC: acceptance on refreshed stand-in (wt_req from 1b1dde8a; (f) entry removed in the copy only):
  run_tests 310 PASS / 5 FAIL ((f) + core--2 x3 + core--final) / 33 SKIP / 1 WARN / 13 LEGACY / 9 RETIRED / 15 RP;
  (f) still FAILs (lineage module 37 members, median 18) -> entry kept, reason corrected. Invariance 9/9 PASS,
  inert 4/4 PASS, test_core_rules standalone 56 PASS (223 s), test_contract --static 18 PASS 1 FAIL 10 LEGACY,
  test_scale SKIP (disk). By-hand x16000 (work/core/scale16): build 0.438/0.654 GB, effects 0.267/0.283,
  tensor 0.446/0.464 GB, disk 3.861/3.861. Review answers + delivery committed. Worktree run_tests as committed
  running (logs/run_tests_wt_final.log) for 6.1.
- 06:28 UTC: worktree run_tests as committed (code 636a18a4): 76 PASS / 6 FAIL (core--3 x3, core--6, core--5 x2) /
  256 SKIP. Delivery 6.1 updated, committed. FIX STEP DONE: all 8 findings answered (fixed; R7 outside the shared
  fixture, R8 by request core--10).
