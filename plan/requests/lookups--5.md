FROM: lookups
TARGET FILE: tests/test_contract.py (`c_imports_resolve`)
OWNER PACKAGE: contract
STATUS: applied in amend-r7
ROUND: 7
ITEM: contract 7.2 (an import of a deleted name inside a retired legacy test block is RETIRED, not FAIL), 8.6
CHANGE: `c_imports_resolve` gives RETIRED (through `_retired_block_at`) only for `from tahoemap.x import name` inside
  a retired block; an attribute use `Q.name` of a module alias (`from tahoemap import query as Q` at file level, then
  `Q._sig_matrix(...)` inside a retired block) is a FAIL ("no such name in tahoemap.query"). The look-ups retire the
  blocks that call the e1e107c query functions (tests/retire/lookups.txt: checks.py, test_surfaces.py,
  test_windows.py), and query.py keeps the seven names (Out, _sig_matrix, signature_null, _similar_rows,
  _top_genes_table, _dmso, _where) in `DEPRECATED` served by `__getattr__` (each raises when called) only so this
  check passes; the vault did the same for its retired blocks (vault.DEPRECATED values "harness"). Requested: in the
  attribute loop, when `_retired_block_at(path, n.lineno)` names a block and not integration mode, count the use as
  RETIRED (listed like the from-imports) instead of a problem. The DEPRECATED names of query.py and vault.py can then
  go (lookups--final, vault--final).
TEST: with the seven names removed from query.DEPRECATED, `python3 tests/test_contract.py --static`: imports_resolve
  PASS with "RETIRED 12" naming the blocks of tests/retire/lookups.txt.
ANSWER: applied in amend-r7, extended with the same effect: tests/test_contract.py `c_imports_resolve`: an
  attribute use `Q.name` of a module alias that has no such name is RETIRED (outside integration mode) when its
  line is inside a retired block, and the from-imports and attribute uses inside a module-level function of the
  test file whose every use in the file lies inside a retired block (a block's helper; `_retired_scope_at`) count
  the same. Without the helper rule the use `Q.Out` at tests/checks.py:927 (in `lookup_direction`, called only by
  the retired block `checks::probable direction in gene / ...`) stays a FAIL once query.DEPRECATED goes. TEST with
  the seven names removed from query.DEPRECATED (scratch, not committed): imports_resolve LEGACY only (the known
  tests/test_windows.py:495 tahoemap.review case), RETIRED 17 in 4 blocks (checks::probable direction ...,
  test_surfaces::lookup_wave2_checks, ::lookup_wave3_checks, test_windows::query). The verdict names the blocks.
  query.DEPRECATED and vault.DEPRECATED go with lookups--final and vault--final.
