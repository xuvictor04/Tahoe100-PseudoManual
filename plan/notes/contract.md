# Notes: package contract (round 1)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/contract (branch obj/contract, from finalized cfecd526)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/contract

## Status
- 2026-12-06 22:47 started; worktree created; spec read (brief, read/contract.md).
- No open requests addressed to contract.
- 23:05 milestones 1, 2, 4 written (common.py, flags.py + registry header, schema.py, keys.py); keys checked
  bit-exact against a brute-force digest; committed and saved.

## Plan (milestones)
1. common.py (constants, stages, Dims, vehicle, chunks/Need, writers, stamps, q/p, caps, parameters; deprecated kept)
2. flags.py + data/flags_registry.json
3. schema.py + schema_parts/__init__.py + schema_parts/contract.py
4. keys.py
5. xref_registry.py
6. cli.py (options as lists, active_stages, preflight, converted dispatch, status, review removed)
7. tahoe launcher, __init__, requirements, .gitignore, .gitattributes
8. tests/test_contract.py (static + output), tests/retire/contract.txt
9. docs/flags.md, docs/contract.md
10. acceptance runs, delivery

## Decisions
- common.write_json is strict (NaN/inf -> null, TypeError names the key path); watch legacy stages.
- CERT_HINT keeps the word 'truststore' (package name): listed in contract SOURCE_IDENTIFIERS.
- Deprecated names kept in common.DEPRECATED (all -> explorer-app).
- STAGES = new list (2.1); legacy consumers that test the old order are retired (contract.txt).

## Done (item ids)

## Commands that pass

## Left
