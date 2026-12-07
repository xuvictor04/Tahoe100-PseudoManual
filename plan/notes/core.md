# Notes: package core (round 2)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/core (branch obj/core, from finalized 9f9b7eb4)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/core

## Status
- 2026-12-07 02:29 started; worktree created from finalized; brief and plan/spec/read/core.md read in full.
- No open requests with OWNER PACKAGE: core.

- 03:02 effects/tensor rewritten, committed ce1a7323 (wip saved). 03:35 schema part, registry, docs/flags/core.md
  written; static contract checks pass except deprecated_unused on cli (contract-owned names, core--final).

## Decisions
- Registry inputs naming arrays get ':value' (array Col name) or ':mask' (flag masks): the format needs ':'.
- POS_CLEAN_Z -> Param POS_DONOR_Z (identifier check bans the word); legacy info key pos_clean_z kept.
- stream.DEPRECATED leaves out T and subprocess (bare-name check would hit every import subprocess); still importable.

## Done (item ids)

## Left

## Commands that pass (TAHOEMAP_TEST_MEMORY_GB=6)
