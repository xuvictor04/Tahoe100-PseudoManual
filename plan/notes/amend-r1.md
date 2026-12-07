# amend-r1 notes (amendment step after round 1)

- 02:11 started. Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r1, branch obj/amend-r1 from finalized ff5ed461.
- Open requests with a landed owner (contract, harness): harness--1 (contract: delete the test_windows::files retire
  entry); contract--final and harness--final (standing final requests, contract 8.3: open until round 9; deferred).
- 02:14 harness--1 applied (commit e1891e20 on obj/amend-r1): retire entry deleted; request STATUS set; contract delivery row noted. test_contract --static: 29 checks PASS 20 LEGACY 9 (retire_entries PASS, 2 entries). Full run_tests --seed 0 running (log scratchpad amend-logs/rt_wt.log).
- 02:20 worktree checks: run_tests --seed 0 279 PASS 0 FAIL 35 SKIP 1 WARN 14 LEGACY 2 RETIRED; --only test_windows::*
  13 PASS 1 SKIP (files PASS); test_contract fresh 43 checks PASS 23 SKIP 6 LEGACY 14; invariance 9 SKIP, inert 4 SKIP.
  Record plan/deliveries/amendments.md (commit 810717ff).
- Land: squash merge into finalized; land checks from the main checkout: static 29 (PASS 20 LEGACY 9); run_tests
  279 PASS 0 FAIL 2 RETIRED (352 s); test_contract fresh 43 (PASS 23 SKIP 6 LEGACY 14); test_windows 43/43;
  invariance 9 SKIP; inert 4 SKIP. contract--final and harness--final stay open (8.3: until round 9).
