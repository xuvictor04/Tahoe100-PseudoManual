FROM: explorer-app
TARGET FILE: tahoemap/explorer.py, tahoemap/schema_parts/explorer_data.py (routes of graph/nodes, comparisons/line_sets, xref/genotype/units, comparisons set tests)
OWNER PACKAGE: explorer-data
STATUS: open
ROUND: 8
ITEM: 70-surfaces 6.3 (m file "members", p file "cmp"), LOOKUPS-EXPLORER-133 (page cache budget), brief 2 (real size); review findings EA-R3, EA-R4 of explorer-app
CHANGE: (a) m files: a part of the graph/nodes rows of the module, by member_order (projection of graph/nodes.parquet
  keyed by module; d/files.js row of graph/nodes.parquet with kind m). (b) a whole file of comparisons/line_sets rows
  (t/comparisons.line_sets.js, a projection; d/files.js row of comparisons/line_sets.parquet with kind t) and of
  xref/genotype/units rows (xr/v/xref.genotype.units.js, kind xv): S rows (20,060 at REAL_DIMS) and the units, without
  the response tables of the cs and xu files. (c) p files: the part "cmp" of 6.3: the set tests at the drug-dose
  (set_tests_cells and set_tests_selectivity values of every set at the dd, and the level_dd rows of the dd), parts
  whose source paths start comparisons/set_tests_cells, comparisons/set_tests_selectivity, comparisons/level_dd.
  The pages already read each when present: module members (84_misc.js: a table part of the m file whose source is
  graph/nodes.parquet), TM.blockRows (a d/files.js row of the source with kind t or xv), the dd tab comparisons (p
  parts with those sources). Without them the pages read every g, cs or xu file on request (G / 16 = 3,920 buckets for
  one module's members; 201 cs files of about 27 MB decoded each for the line sets) and keep only the rows shown.
TEST: test_explorer_app::browser_retained (0 files kept) and the module, dd comparisons, line comparisons, line xref and
  browse sets routes draw without a button (no [data-act=members], [data-act=read-cs], [data-act=read-xu]);
  test_explorer_rules::rows_complete for the new parts.
ANSWER:
