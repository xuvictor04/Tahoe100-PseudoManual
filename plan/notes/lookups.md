# Notes: package lookups (round 7)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/lookups (branch obj/lookups, from finalized f86fda9f)
Work folder W: /tmp/claude-0/s/755430931814/scratchpad/work/lookups (logs W/logs, tools W/tools)
Restore: git fetch plan/wip/lookups.bundle obj/lookups:obj/lookups

## Status
- 02:40 UTC 2026-12-28: fresh start (no branch, no bundle). No open requests addressed to lookups.
- Dev fixture: W/ref = hard links of amend-r6-work/main_inv and main_inert (finalized f86fda9f stage code; base +
  variants R N K P D S X chunks K:options to vault; inert modes). query.py is not a stage, so these outputs equal what
  this branch's stages write: the look-up blocks run on them with the harness's own functions (W/tools/surf_cmp.py).
- 03:12 commits 9a0ee6ab (query.py rewrite, schema part), next (test_lookups, retire file, computed pair).
- 03:13 run_tests --seed 0 started in background (log W/logs/rt1.log, work /tmp/tahoemap_test_5c588e41).
- 03:15 surf_cmp inv R started (W/tools/surf_cmp.py WT W/ref inv R).

## Design (done)
- query.py: sections from surfaces builders (gene/drug/dd/line_sections, _run P6, X4 part) + own pair, module,
  signature, similar; output = surfaces.to_markdown (pipe tables; the text rules of contract 5.6.4 read them);
  terminal without --wide: query._narrow drops columns that do not fit and names them, cuts text > CELL_MAX
  (surfaces.to_console cuts every cell to 8 chars and names nothing; nobody uses it: request lookups--2).
- Definitions: lines (FileSpec definition of each column shown), NaN results line, replaced characters line.
- pair: stored relations rows; unstored pair by relations.pair_cos + relations._half_values (reproduces 600 stored
  rows exactly); per-line r and pooled r with fit-set and W0 twins; shared nonzero calls with gene_dd flag ids.
- signature: deciles by (pooled_cpm, col); pools without the query tokens; draws per decile by argsort of uniform
  randoms (no repeat, no retry); p over the finite nulls; s_unscaled twin; --lines = every line (cli store_true).
- Workaround: surfaces._lines makes duplicate depmap_id columns (legacy Cell_ID_DepMap renamed beside depmap_id):
  resolve of an unknown or case-folded line name crashed (also `dossier line NOPE`): query dedups the cached frame;
  request lookups--3 to surfaces-base.

## Left
- requests lookups--2 (surfaces-base to_console), --3 (surfaces-base _lines dup), --4 (contract cli help/--lines)
- acceptance: static, run_tests, invariance lookups (R..chunks), inert lookups, test_lookups incl. peak_real_width,
  test_scale --lookups (needs a 62,713 pipeline: 35 GB disk; 9.7 GB free), delivery.

## Commands that pass
- test_lookups on W/ref/inv/inv/base (dev): 15 checks PASS (peak_real_width not yet run).
