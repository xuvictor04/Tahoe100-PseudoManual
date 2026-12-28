FROM: lookups
TARGET FILE: tahoemap/query.py
OWNER PACKAGE: lookups
STATUS: open
ROUND: 7 (standing request, round 9)
ITEM: 70-surfaces 5.1 (output through `surfaces.to_console`), 5.4 (test_scale --lookups), R7; requests
  lookups--2, lookups--3, lookups--7; review F7
CHANGE: once surfaces-base has applied lookups--2: `query.render` calls `surfaces.to_console(sections, width, wide,
  out)`, and `query._narrow`, `query.twin_units`, `query.TWIN_MARKS`, `query.CELL_MAX` and the param `cell_max`
  (schema_parts/lookups.py) are deleted. Once
  surfaces-base has applied lookups--3: the dedup of the cached line frame in `query._frame` is deleted. Once contract
  has applied lookups--4: nothing in query.py changes (it reads both forms of `--lines`). Once contract has applied
  lookups--5: `query.DEPRECATED` and `query.__getattr__` (the names of the retired e1e107c test blocks) are deleted.
  In the integration round (review F7): `python3 tests/test_scale.py --lookups` runs on the 62,713-token pipeline
  output, after surfaces-base has applied lookups--7 (`_level_ids` on the shown keys only), so the converted readers
  (gene_dd row groups, `surface_parts`, `surfaces._level_ids`, `comparisons_view` rows) are measured at real size;
  this delivery measured only a legacy-layout output (gene, drug, line at D = 60; pair and signature at D = 1,132:
  test_lookups::peak_real_width), because test_scale --lookups needs 35 GB of free disk.
TEST: `python3 tests/test_lookups.py` PASS; `test_contract --static` one_definition and signatures PASS;
  `python3 tests/test_scale.py --lookups` (integration round): every look-up below 0.7 GB and 15 s at REAL_DIMS.
ANSWER:
