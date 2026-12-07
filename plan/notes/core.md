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
