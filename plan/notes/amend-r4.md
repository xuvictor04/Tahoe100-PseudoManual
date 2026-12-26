# amend-r4 notes (amendment step after round 4)

- 11:40 started. Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r4, branch obj/amend-r4 from finalized 036940f7.
- Landed: contract, harness, core, surfaces-base, tables, reference, space, docs.
- Open requests with a landed owner: docs--3 (contract, cli --stream help), space--1 (core, zero-read z),
  space--2, space--3 (harness, compare_outputs), space--5, space--8 (contract, test_contract c_twins /
  check_unit_file), space--6 (surfaces-base, test_surfaces_rules), space--9 (space, SVD_ITER decision);
  standing finals (deferred to round 9): contract, core, harness, reference, space, surfaces-base, tables.
  Not landed owners: core--4, tables--1 (explorer-data), docs--1 (map), docs--2 (vault).
- 11:37 committed docs--3 (638e36e2): cli --stream help ~340 GB; docs regenerated (quick-start gen:options); test_docs download_sources, generated_current PASS.
- 11:47 committed space--1 (da531d2e: answer, core keeps computed z per CORE-63; every_token zero-vector clause dropped; spec 30-space 8.1 + read/space.md amended; every_token PASS on rt0 OUT) and space--2/-3 (compare_outputs _compound/_map_part/_norm_compound, '*' multiset sorted; controls 33-34, 88 controls 0 wrong; vacuity: old code gives DIFF on the 3 SAME cases). Uncommitted: space--5 (c_twins _twin_due), space--8 (parquet_problems by batch; schema.validate_columns). rt0 = run_tests baseline in ../amend-r4-work (log ../amend-r4-logs/rt0.log). eq_parquet.py (tools) running.
- 11:56 committed space--6 (088ecc9d; line_lists/notes PASS, before 120/1 problems) and space--9 (e25d20b4; SVD_ITER 24, embed VERSION 7; krylov_acc.py numbers in the answer; out_24 relations_rules 46 PASS, norms 6.8e-8). rt0 (mixed tree, edits during the run): 213 PASS 9 FAIL. Uncommitted: space--5 (c_twins; verified 0 problems / --space-uncorrected 0 / removed refit 1), space--8 (parquet_problems; eq_parquet.py running, log ../amend-r4-logs/eq_parquet.log). Then: test_scale for space--8, full checks, amendments.md, land.
- 12:02 committed space--5 + space--8 (5d77b583). eq_parquet: 112 parquet files with a FileSpec, 0 problems old rule, 0 differences (batches 65536/1000/7/1). New static check parquet_batches PASS (11 toy files, 55 reads; vacuity: broken combine / no boundary carry -> FAIL 4). inv1 (invariance --to graph, all variants) running: log ../amend-r4-logs/inv1.log, workdir ../amend-r4-inv. Next: test_scale (space--8 TEST), answers space--5/-8, inert, run_tests, amendments.md, land.
