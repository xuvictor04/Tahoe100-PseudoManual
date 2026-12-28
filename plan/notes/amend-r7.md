# amend-r7 notes (amendment step after round 7)

Worktree /tmp/claude-0/s/755430931814/scratchpad/wt/amend-r7, branch obj/amend-r7 from finalized cb9fcfb7.
Logs: /tmp/claude-0/s/755430931814/scratchpad/amend-r7-logs, work folders amend-r7-work (not committed).
Restore: git fetch plan/wip/amend-r7.bundle obj/amend-r7:obj/amend-r7

Open requests with landed owners: lookups--2, -3, -7 (surfaces-base), lookups--4, -5 (contract), lookups--6 (harness).
Standing finals (contract, core, harness, reference, space, surfaces-base, tables, xref, validate-genotype, vault,
map, lookups): deferred to round 9 (contract 8.3). Not landed owners: comparisons--5, -6, validate-genotype--8, -9
(plan), core--4, tables--1, map--1 (explorer-data).

## Progress
- 12:16 worktree created.
- 12:40 lookups--3 applied (2f77ee1d): dossier line NOPE on the amend-r6 dev OUT: finalized AttributeError traceback,
  now 'no line matches' exit 1; dossier line hct116 builds (706 lines).
- 12:50 lookups--7 applied: surfaces._level_ids through _scan_rows (first keys shown) + _keys_in (packed int64 isin,
  np.unique fallback). On amend-r6 main_inert random_1 OUT: gene MTAP 18.7 s -> 1.6 s, CDKN1A 17.9 -> 1.6, NQO1 18.1
  -> 1.6, dossier gene MTAP 17.4 -> 1.6; texts byte-identical old/new on random_1 and base (gene x3, line, drug, pair,
  dossier). Logs amend-r7-logs/l7.
- 13:05 lookups--5 applied (bace9571): attribute uses inside retired blocks, and inside module-level helpers used only
  from retired blocks (checks.lookup_direction: Q.Out at checks.py:927), are RETIRED. With query.DEPRECATED emptied
  (temporary, not committed): imports_resolve LEGACY only (the known test_windows.py:495 tahoemap.review), RETIRED 17
  in 4 blocks; without the helper rule 1 FAIL (checks.py:927).
- 13:10 lookups--4 applied: cli docstring lines, --top / --lines help, --lines nargs='?' const=True, query.main called
  directly when converted. signature --up MTAP,CDKN1A --lines A549,HCT116 on dev OUT: per-line sections 'all 10'
  (2 lines x 5); bare --lines 'all 90' (18 lines). cli, line_length, no_model_names PASS. Docs regenerate pending.
- 13:30 lookups--2 applied: surfaces.to_console(sections, width, wide=False, out=None) = to_markdown of narrow(s, width)
  (narrow, twin_units, TWIN_MARKS, CELL_MAX moved from query into surfaces; param console_cell_max in
  schema_parts/surfaces_base.py; query keeps its copies until lookups--final, round 9). Scratch check
  amend-r7-tools/tl_console.py (query.render through S.to_console in memory) on dev OUT: test_lookups
  columns_named_when_dropped, every_command, top_all PASS; 46 texts, 0 differ from query.render.
- next: lookups--6 (harness compare_text).
