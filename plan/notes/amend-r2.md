# amend-r2 notes (amendment step after round 2)

- 06:32 started. Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r2, branch obj/amend-r2 from finalized 07fc9543.
- Open requests with a landed owner (contract, harness, core, surfaces-base): contract--final, core--2, core--3,
  core--5, core--6, core--7, core--8, core--9, core--final, harness--final, surfaces-base--2, surfaces-base--3,
  surfaces-base--final. Not landed owners: core--4 (explorer-data), core--10 (docs).
- Deferred (standing final requests, contract 8.3, round 9): contract--final, core--final, harness--final,
  surfaces-base--final. Not landed owners: core--4 (explorer-data: the explorer stage stops on undocumented columns,
  so every full fixture run exits 1 at explorer, the last stage), core--10 (docs).
- 06:44 committed on obj/amend-r2: core--3 + core--9 (dims_from_data, dims_from_build conc_source), core--6,
  core--7, core--5, core--2, surfaces-base--2. Uncommitted: core--8 (compare_outputs; needs invariance/inert to test).
  Left: surfaces-base--3 (test_invariance gene names; test_inert --dossier). Then checks: static, run_tests,
  invariance/inert --to tensor, rules tests; amendments.md; land.
- Checks so far: static 29 (PASS 17, FAIL 2 before surfaces-base--2); fixture OUT /tmp/tahoemap_contract_v105dm6s
  (pipeline exit 1 at explorer, core--4): schema_complete 0 problems outside explorer.tmp (old check 41);
  compare_outputs OUT OUT --mode same EXTRA 0 ok (old EXTRA 30); imports_resolve LEGACY 1 RETIRED 1.
- 06:46-07:07 worktree checks (logs /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r2-logs): invariance --to tensor 9/9 PASS
  (R/N/K SAME 597 EXCL_LABEL 4; P 599/2; D 593 OPTION 8; S 601; X 600 OPTION 1; chunks 601); inert 4/4 PASS (changed
  55/90/52/9). run_tests --seed 0: 124 PASS, 6 FAIL, 262 SKIP, 15 LEGACY, 2 RETIRED (pipeline exit 1 at explorer:
  core--4; FAILs: run_tests::pipeline, test_export::explorer_command_line, schema_complete (explorer.tmp), lists_off_on
  (explorer stamp) -- all core--4; deprecated_unused (deferred finals); test_surfaces_rules::line_lists (new request
  amend-r2--1 to surfaces-base: _genes reads genes.parquet only, n_lines_expressing is in legacy genes.csv)).
  Stand-in copy (core--4 patch, measurement only, worktree amend-r2-standin): 322 PASS, 2 FAIL (deprecated_unused,
  line_lists), 34 SKIP, 1 WARN, 17 LEGACY, 11 RETIRED, 15 RETIRED_PENDING; test_core_rules 56 PASS.
  dims_from_build == dims_of on seed 0 (D 283, VP 20; old code D 95, VP 7). Running: invariance --dossier R, inert
  --dossier random:1 (chainA).
- 07:07 invariance --dossier R: 706 commands, no TypeError; block dossier:R FAIL: 18 line dossiers differ only in the
  Cellosaurus link line and cellosaurus_id column (variant R relabels Cell_ID_Cellosaur CVCL_R000000, which fails
  CELLOSAURUS_RE, a name rule on the label) -> request amend-r2--2 to surfaces-base (open; owner's design choice).
- 07:12 inert --dossier random:1: OverflowError in compare_outputs.numbers_equal (10.0 ** e of a hex digest read as
  e-notation) -> guarded (ValueError, OverflowError -> text equality); rerun running.
- 07:14 amend-r2--1 applied (surfaces._genes joins genes.csv numbers beside genes.parquet; commit dcfed42f):
  run_tests --reuse --only test_surfaces_rules::* 15 PASS 1 SKIP, line_lists PASS; line dossier L3 prints the count.
  static (worktree): 29 checks PASS 17, FAIL 1 (deprecated_unused, same on finalized), LEGACY 11.
- 07:24 committed surfaces-base--3 answer (inert dossier result to fill), amendments.md section (ea2867d2); stand-in
  worktree to remove. Next: land (squash, py_compile, static, run_tests, invariance, inert from main).
- 07:21 squash merged into main; py_compile 68 files OK; land static 29 (PASS 17, FAIL 1 deprecated_unused, LEGACY 11);
  land invariance first SKIP 9 (disk 2.5 GB free): deleted my scratch runs (rts, rtw, tahoemap_contract_v105dm6s);
  rerun 9/9 PASS (same numbers); land inert 4/4 PASS (55/90/52/9). Stand-in worktree removed.
- 07:30 inert --dossier random:1 (after the overflow guard): 705 of 706 differ. Causes: (a) the inert cut of Flags:
  lines left placeholder lines, shifting every later line -> compare_outputs._drop_cut_lines; (b) amend-r2--1's
  genes.csv n_lines_expressing is flag-derived (atlas_core: line_cpm_lt_frac_median_line | line_no_reads) -> not
  inert (649 gene dossiers). Withdrew the _genes join (surfaces.py back to finalized); applied amend-r2--1's second
  alternative (line_lists follows the dossier's rule). Offline recheck on the logged texts: 0 of 706 differ once
  n_lines_expressing is left out. Killed the land run_tests; main index updated from obj/amend-r2 (5fa9010f,
  b2bb01b0); land checks rerun (land4) and worktree inert dossier rerun (wt5) started 07:33.
- 07:47 final checks on the staged land state: static 29 (PASS 17, FAIL 1, LEGACY 11); run_tests 125 PASS, 5 FAIL
  (core--4 x4, deprecated_unused), 262 SKIP, 15 LEGACY, 2 RETIRED (test_surfaces_rules 15 PASS 1 SKIP, line_lists PASS);
  invariance 9/9 PASS; inert 4/4 PASS; worktree inert --dossier random:1: 706 commands, 0 differ (PASS). Land commit.
