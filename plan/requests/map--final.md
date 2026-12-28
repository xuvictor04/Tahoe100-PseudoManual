FROM: map
TARGET FILE: tahoemap/html_map.py
OWNER PACKAGE: map
STATUS: open
ROUND: 7
ITEM: contract 7.2 (import compatibility), 70-surfaces 12.2
CHANGE: in round 9, once harness--final has deleted the legacy test blocks that tests/retire/map.txt retires
  (tests/checks.py map blocks and `map: probable direction`, tests/test_fix_back.py `map_page` and `selective_lines`,
  tests/test_surfaces.py `map_*_checks`), delete `html_map.DEPRECATED`, `html_map.__getattr__` and the neutral values
  they serve: selective_by_line ({}), _snippet (the cut text of `_snippet_cut`), FN_CHARS (MAP_FN_CHARS), N_DIR (0),
  _validation_labels ({}), dir_missing ({}); and `_no_rows`, `_legacy_snippet`. (`render(data)` stays: the page
  text with a data object inline.)
TEST: `python3 tests/test_contract.py --static --only deprecated_unused,imports_resolve,legacy_inventory`: no html_map
  DEPRECATED name.
ANSWER:
