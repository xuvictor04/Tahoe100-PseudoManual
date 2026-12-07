# Notes: package tables (round 3)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/tables (branch obj/tables, from finalized ee668e8d)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/tables

## Log
- 2026-12-07 07:48 start; worktree created fresh from finalized. No open request addressed to tables.
  Read brief, reading file plan/spec/read/tables.md in full.

## Status
- items done: none yet
- next: study core outputs (schema_parts/core.py), contract APIs, e1e107c tables.py; plan the implementation.
- 2026-12-07 08:06 commit 89e4adf2: schema part (all FileSpecs incl. legacy units, params, axes dd_b/plate_b,
  LEGACY_MODULES), flag part tables.json (spec JSON; npy inputs given ':value' / ':mask' suffix because
  flags.check_entry requires '<file>:<unit>' - deviation from the spec's literal JSON), tables.py phases A, B0, C, D1
  and the four flag functions, tables_legacy.py generated from e1e107c lines 144-1437 with the 6.3 substitutions.
  Decisions: sums of floats over genes accumulated gene by gene (chunk-invariant bits); count matrices float32 matmul
  (exact ints); top lists of drugdoses and GMT from z / call rows in phase E; legacy flag strings from
  tables_legacy.flag_strings with inputs from one inner function (flag_input_cols) shared with gene_flag_inputs.
  Next: phase B gene pass + legacy units, phase E views, F text, need(); then run on seed-0 fixture.
