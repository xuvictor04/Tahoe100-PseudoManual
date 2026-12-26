# amend-r3 notes (amendment step after round 3)

- 00:23 started. Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r3, branch obj/amend-r3 from finalized bc0b8414.
- Landed: contract, harness, core, surfaces-base, tables, reference.
- Open requests with a landed owner: amend-r2--2 (surfaces-base), reference--1 (tables), reference--4 (contract),
  reference--5 (harness), reference--6 (surfaces-base), reference--7 (harness), tables--2..5, tables--7 (harness),
  tables--3 (surfaces-base), tables--6 (core); standing finals (deferred to round 9): contract--final, core--final,
  harness--final, reference--final, surfaces-base--final, tables--final. Not landed owners: core--4, tables--1
  (explorer-data), core--10 (docs).
- 00:45 committed reference--4 (schema "empty" dtype; reference._write keeps declared Arrow types for empty tables
  with list columns, pandas would write Arrow null), reference--7 + tables--7 (_helpers.status_pair; test_scale
  d5_block, test_invariance schema_complete_after; stub test OK).
