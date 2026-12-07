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
