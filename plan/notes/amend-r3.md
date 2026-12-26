# amend-r3 notes (amendment step after round 3)

- 00:23 started. Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r3, branch obj/amend-r3 from finalized bc0b8414.
- Landed: contract, harness, core, surfaces-base, tables, reference.
- Open requests with a landed owner: amend-r2--2 (surfaces-base), reference--1 (tables), reference--4 (contract),
  reference--5 (harness), reference--6 (surfaces-base), reference--7 (harness), tables--2..5, tables--7 (harness),
  tables--3 (surfaces-base), tables--6 (core); standing finals (deferred to round 9): contract--final, core--final,
  harness--final, reference--final, surfaces-base--final, tables--final. Not landed owners: core--4, tables--1
  (explorer-data), core--10 (docs).
- 00:26 committed reference--4 (schema "empty" dtype; reference._write keeps declared Arrow types for empty tables
  with list columns, pandas would write Arrow null), reference--7 + tables--7 (_helpers.status_pair; test_scale
  d5_block, test_invariance schema_complete_after; stub test OK).
- 00:40 committed reference--6 + tables--3 (test_surfaces_rules.legacy_and_converted: per-section source from
  source() and the landed parts; case (a) with a forced e1e107c tables stamp): PASS on the rt1 fixture (converted
  G2-G6, X1). reference--5 (compare_outputs: xref-sourced flag files and the flag-role columns of their part's files
  give XREF_LABEL in R/X; test_harness control 29). tables--2/-4/-5 (compare_outputs: Ctx.norm_runs, tie markers
  map_tie_labels/_tie_text, pair_cols without excluded roles; controls 30-32, non-vacuous). compare_controls 83 OK.
- rt1 (run_tests --seed 0, baseline with the first changes) running: log ../amend-r3-logs/rt1.log, work
  ../amend-r3-work. Left: tables--6 (core genes.csv label), reference--1 (tables retire lines), amend-r2--2
  (cellosaurus), then checks (static, run_tests, invariance/inert --to reference), amendments.md, land.
