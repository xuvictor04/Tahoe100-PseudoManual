# amend-r4 notes (amendment step after round 4)

- 11:40 started. Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r4, branch obj/amend-r4 from finalized 036940f7.
- Landed: contract, harness, core, surfaces-base, tables, reference, space, docs.
- Open requests with a landed owner: docs--3 (contract, cli --stream help), space--1 (core, zero-read z),
  space--2, space--3 (harness, compare_outputs), space--5, space--8 (contract, test_contract c_twins /
  check_unit_file), space--6 (surfaces-base, test_surfaces_rules), space--9 (space, SVD_ITER decision);
  standing finals (deferred to round 9): contract, core, harness, reference, space, surfaces-base, tables.
  Not landed owners: core--4, tables--1 (explorer-data), docs--1 (map), docs--2 (vault).
- 11:37 committed docs--3 (638e36e2): cli --stream help ~340 GB; docs regenerated (quick-start gen:options); test_docs download_sources, generated_current PASS.
