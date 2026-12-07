FROM: core
TARGET FILE: tahoemap/explorer.py (EXTRA_DOCS / _column_docs)
OWNER PACKAGE: explorer-data
STATUS: open
ROUND: 2
ITEM: C7.2 (legacy readers keep working until they land); 10-core 2.3, 3.10, 3.11
CHANGE: The legacy explorer stops when a column it shows has no definition (undocumented(), step G). The columns
  that core adds by its spec have none: atlas/sample_map.csv conc_source, n_conc_pairs, conc_pairs, slot_top_n,
  slot_second_n, slot_top_tied; atlas/well_position_check.csv chosen; atlas/effects/composition_shift.parquet
  profile, w, line, n_cells, total_counts, n_genes, flags; tables/wells.parquet (copied from wells.csv by the legacy
  tables) dd, vp, position_donors_used_median. Change: in _column_docs, after the existing sources, add for every
  shown source whose FileSpec exists (schema.spec_for(rel)) the definitions of its Cols that are not documented yet
  (`docs.setdefault(rel, {"intro": "", "cols": {}})["cols"].setdefault(c.name, c.definition)`), and for
  tables/wells.parquet the Cols of atlas/effects/wells.csv. Until then the run stops at the explorer stage (the last
  stage); every stage before it passes.
TEST: `python3 tests/run_tests.py --seed 0`: the explorer stage finishes; explorer step G names no undocumented
  column.
ANSWER:
