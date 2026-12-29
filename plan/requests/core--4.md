FROM: core
TARGET FILE: tahoemap/explorer.py (EXTRA_DOCS / _column_docs)
OWNER PACKAGE: explorer-data
STATUS: applied in obj/explorer-data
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
ANSWER: applied in obj/explorer-data by the conversion of the stage (70-surfaces 6.1, 6.3): the legacy
  _column_docs / EXTRA_DOCS and the step-G 'undocumented column' stop are deleted with the e1e107c explorer. Column
  docs are the FileSpec definitions: d/docs.js holds the definition of every unit of every source FileSpec (the
  columns of atlas/sample_map.csv, well_position_check.csv, atlas/effects/composition_shift.parquet and
  tables/wells.parquet included), and every part's columns are the source's stored columns with role, dtype and
  definition copied from schema (INNER_SPECS). TEST: the explorer stage finishes on the seed-0 output of the
  converted stages (W/x1: 0.4 min, 2,044 files); test_explorer_rules::docs (every part column has its definition
  in d/docs.js) PASS (numbers in plan/deliveries/explorer-data.md).
