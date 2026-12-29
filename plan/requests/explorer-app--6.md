FROM: explorer-app
TARGET FILE: tahoemap/schema.py (Param), the stage parameter records of relations, graph, tables, comparisons, embed; tahoemap/explorer.py (d/core.js)
OWNER PACKAGE: contract (Param), explorer-data (d/core.js)
STATUS: open
ROUND: 8
ITEM: 70-surfaces R3 (k of N), LOOKUPS-EXPLORER-149 ("every remaining upstream cap ... as k of N"); review finding EA-R6 of explorer-app
CHANGE: Caps become declared: `schema.Param.kind = "cap"` for every parameter that cuts a stored list (relations TOP,
  FDR_TOP; graph K_EDGES, N_MOD_DRUGS, N_SPREAD_DD; tables TOP_CELLS, TOP_GENES; comparisons REF_MAX; embed
  COMPONENT_TOP_GENES, COMPONENT_TOP_DD, COMPONENT_TOP_LINES) with two new Param fields: `caps` (the source path of the
  list it cuts) and `of` (the number possible as a dims expression, e.g. "G*(G-1)", "G*D*L", "D", or the column that
  holds N, e.g. "n_genes_up"). explorer-data writes them to d/core.js as `caps: [{stage, name, value, source, of,
  definition}]`. Today the explorer lists the caps from its own table TM.CAPS (84_misc.js), which names the same 11
  parameters; with `caps` in d/core.js the page lists those instead (and TM.CAPS goes).
TEST: test_contract::params (every kind "cap" has caps and of); test_explorer_app::browser_caps reads the list from
  d/core.js (no TM.CAPS) and prints each as k of N.
ANSWER:
