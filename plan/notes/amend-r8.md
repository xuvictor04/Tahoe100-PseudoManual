# amend-r8 notes (amendment step after round 8)

Worktree <session scratchpad>/wt/amend-r8, branch obj/amend-r8 from finalized 44e53cb4.
Logs: <session scratchpad>/amend-r8-logs, work folders amend-r8-work (not committed).
Restore: git fetch plan/wip/amend-r8.bundle obj/amend-r8:obj/amend-r8

Open requests with landed owners (round 8): explorer-app--1, -2, -5 (explorer-data), explorer-app--3, -4 (harness),
explorer-app--6 (contract Param + explorer-data d/core.js), explorer-data--1, -2, -5 (contract), explorer-data--3, -6
(harness), explorer-data--4 (xref).
Standing finals (contract, core, harness, reference, space, surfaces-base, tables, xref, validate-genotype, vault,
map, lookups): deferred to round 9 (contract 8.3). Not landed owners: comparisons--5, -6, validate-genotype--8, -9
(plan).

## Progress
- 17:00 worktree created.
- 17:01 dev OUT (seed 0, worktree code at the start) in amend-r8-work/dev/out_seed0 (out_fin: hard-link copy of it
  as made, explorer of finalized code).
- 17:05 explorer-app--3 (9d51bfe5), explorer-app--4 (6404d3cb), explorer-data--3 (64be0ba6), explorer-data--1/-2
  (6f0dd6ef), explorer-data--5 (50400d6e), explorer-data--4 (xref suite tables source/citation), explorer-app--1.
- 17:15 explorer-app--2, -5, -6 committed: routes (m members, p cmp parts of set_tests_* and level_dd, whole t/xv
  projections), d/vault.js, keys lines_labels, core citation + caps (Param.caps/of/where_all, kind stays method:
  better change, same effect), EXPLORER_PATHS xsearch; pages read caps from d/core.js and the xsearch kind; explorer
  VERSION 6. Dev explorer rerun: status OK, 605 sources, self-check 0.
- 17:20 explorer-data--6: test_export too_large / explorer_export / explorer_command_line / publish e2e converted to
  the volume layout, 5 retire entries removed. Found: the explorer volumes lacked .gitattributes and web/.nojekyll
  (e1e107c wrote them; export docstring and the KEEP check expect them): restored in explorer._readme + FileSpecs.
  test_explorer_app on dev OUT: 34 PASS 1 FAIL (tsf_js read d/vault.js: excluded) 2 SKIP.
