# Notes: package map (round 7)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/map (branch obj/map, from finalized f86fda9f)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/map

## Progress log
- 2026-12-28 02:40 UTC: started fresh (no worktree, branch or bundle existed). Worktree created.
- Open request addressed to map: plan/requests/docs--1.md (STATUS open).

## Items done

## Decisions

## Left

## Commands and counts
- 03:10 milestone 1 (80730617): tahoemap/html_map.py rewritten (Python: phases A-D, parts, xref.js, swap, need;
  page JS rebuilt from the e1e107c engine: maps, physics, tour kept; direction, literature, alerts removed; panels,
  search, help generated from the stamp), tahoemap/schema_parts/map.py (4 FileSpecs, INNER_SPECS map_data (19) and
  map_xref (10), 30 display Params, XrefUse). Stage runs on the dev fixture (W/dev/out, hardlinked copy of
  amend-r6-work/main_inv/inv/base): 2.6 s, page 3.9 MB inline, xref.js 0.97 MB. Headless chrome probe (no
  playwright here; google-chrome --headless --dump-dom with a probe script): no JS error; panels, tabs, sims work.

## Decisions (so far)
- xref values in gene_map_data/xref.js (TAHOE_MAP_XREF), role xref: keeps xref text out of the page (numeric_clean
  scans the page text) and lets compare_outputs treat them by role. Deviation from 4.2's file list (written down).
- xref-derived flag ids (stage reference/xref, source xref:/suite_list:) are in xref.js tables declared with
  package xref, so compare_outputs applies the xref-flag scope (R/X XREF_LABEL, N/K RULE, inert EXCLUDED_FLAG).
- Comparisons: the map embeds no comparisons rows (CV text is ~10 KB per token, 600 MB at real width); the panel
  states run / not run (CV.load) and links to the explorer gene page's comparisons tab.
- validation/modules.csv read directly (XrefUse reads must be under reference/ or xref/); shown in the xref block.
- Bytes per part live in gene_map_data/index.json (run_fact), not in the stamp (the stamp is inside the data).
