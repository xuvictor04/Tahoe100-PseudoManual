FROM: lookups
TARGET FILE: tests/test_contract.py (`c_imports_resolve`)
OWNER PACKAGE: contract
STATUS: open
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
ANSWER:
