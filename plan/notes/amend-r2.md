# amend-r2 notes (amendment step after round 2)

- 06:32 started. Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r2, branch obj/amend-r2 from finalized 07fc9543.
- Open requests with a landed owner (contract, harness, core, surfaces-base): contract--final, core--2, core--3,
  core--5, core--6, core--7, core--8, core--9, core--final, harness--final, surfaces-base--2, surfaces-base--3,
  surfaces-base--final. Not landed owners: core--4 (explorer-data), core--10 (docs).
- Deferred (standing final requests, contract 8.3, round 9): contract--final, core--final, harness--final,
  surfaces-base--final. Not landed owners: core--4 (explorer-data: the explorer stage stops on undocumented columns,
  so every full fixture run exits 1 at explorer, the last stage), core--10 (docs).
- 07:00 committed on obj/amend-r2: core--3 + core--9 (dims_from_data, dims_from_build conc_source), core--6,
  core--7, core--5, core--2, surfaces-base--2. Uncommitted: core--8 (compare_outputs; needs invariance/inert to test).
  Left: surfaces-base--3 (test_invariance gene names; test_inert --dossier). Then checks: static, run_tests,
  invariance/inert --to tensor, rules tests; amendments.md; land.
- Checks so far: static 29 (PASS 17, FAIL 2 before surfaces-base--2); fixture OUT /tmp/tahoemap_contract_v105dm6s
  (pipeline exit 1 at explorer, core--4): schema_complete 0 problems outside explorer.tmp (old check 41);
  compare_outputs OUT OUT --mode same EXTRA 0 ok (old EXTRA 30); imports_resolve LEGACY 1 RETIRED 1.
