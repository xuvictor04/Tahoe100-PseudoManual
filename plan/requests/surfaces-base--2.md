FROM: surfaces-base
TARGET FILE: tests/test_contract.py
OWNER PACKAGE: contract
STATUS: open
ROUND: 2
ITEM: contract 7.2 (unresolved imports in legacy code; FEASIBILITY-1, -2); 70-surfaces 2.6 (REVIEW-DATA-DOCS-01..-05)
CHANGE: `c_imports_resolve` gives LEGACY / RETIRED only when the imported module itself fails to import
  (`_tahoemap_module(base)` returns None). A `from <package> import <name>` whose package still imports but whose
  submodule <name> was deleted by a landed package goes to the `_has_name` branch and is a FAIL. After surfaces-base
  deletes tahoemap/review/{dossier,runner,fake,keys,history,definitions}.py (D3), `imports_resolve` reports 2 FAIL:
  `tahoemap/review/tools.py:701 from tahoemap.review import dossier: no such name` (function body of a legacy module,
  named in contract 7.2 as LEGACY) and `tests/test_windows.py:495 from tahoemap.review import runner: no such name`
  (inside the legacy block test_windows::signals, retired by tests/retire/surfaces-base.txt: contract 7.2 says
  RETIRED). Apply the 7.2 rule to the `_has_name` branch too: when `<name>` is not an attribute of the module and
  `<base>.<name>` names no module, and the import node sits inside a function body (`_function_level`) of a module
  without CONTRACT, append to `legacy` (status LEGACY, "file:line base.name: deleted"); when it sits in a tests/ file
  inside a block with a retire entry in force (run_tests' retire matching, or the block's line range of
  tests/retire/blocks.tsv), count it as RETIRED (named in the detail, not a problem). A module-level import stays a
  FAIL, and integration mode keeps FAIL (7.2).
TEST: on obj/surfaces-base: `python3 tests/test_contract.py --static --only imports_resolve` gives LEGACY naming
  tahoemap/review/tools.py:701 and no FAIL; a toy module with a module-level `from tahoemap.review import dossier` is
  a FAIL (negative control); `python3 tests/test_surfaces_rules.py --only review_remainder_imports` PASS.
ANSWER:
