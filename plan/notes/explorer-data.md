# Notes: explorer-data (round 8)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/explorer-data (branch obj/explorer-data, from finalized b77debc8)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/explorer-data

## Progress log
- 18:32 UTC 2026-12-28: started fresh (no branch, no bundle); worktree created; reading spec.

## Items done

## Decisions

## Left

## Commands and counts
- 19:25: schema part tahoemap/schema_parts/explorer_data.py written (EXPLORER_PATHS + kind "t"; generic routes of
  every source FileSpec by entity of partition/key column or array axes; inner spec sets copied from the source
  FileSpecs, built lazily during schema merge with a re-entry guard). check_records: 0 problems; 705 routes.
  Fixture: W/data0 + W/out0 (seed 0, run --to map, 5.1 min).
