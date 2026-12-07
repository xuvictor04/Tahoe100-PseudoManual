FROM: tables
TARGET FILE: tahoemap/tables.py, tahoemap/tables_legacy.py, tahoemap/schema_parts/tables.py,
  tahoemap/surface_parts/tables.py, tests/retire/tables.txt, docs/flags/tables.md
OWNER PACKAGE: tables
STATUS: open
ROUND: 3
ITEM: contract 7.2 (legacy units and deprecated names end in round 9), 8.3 (standing final request); 20-tables 6.1,
  6.2, 6.5, 6.6
CHANGE: Applied in the round-9 amendment step, once explorer-export (the last importer of the deprecated names and the
  last reader of the legacy units: explorer, query, validate, graph, embed, direction, vault, tests/checks.py,
  tests/test_fix_back.py, tests/test_explorer.py) has landed:
  - delete `tahoemap/tables_legacy.py`;
  - in `tahoemap/tables.py` delete `DEPRECATED` (34 names, all waiting for explorer-export), the module
    `__getattr__`, the legacy branch of `run_stage` (`ctx.legacy`, `_legacy_dd`), `_legacy_chunk`, every
    `_legacy_*` helper and every legacy component in phases B and E (the units whose definition starts "legacy:"),
    and the legacy file `tables/drug_effects.parquet`;
  - in `tahoemap/schema_parts/tables.py` delete every Col whose definition starts "legacy:" (including the neutral
    legacy units of 20-tables 6.4 written as "" / NaN: drugdoses `salt_base`, lines `drivers`, `tp53_status`,
    drug_effects `pattern_up` / `pattern_down` and the others), the FileSpecs of `tables/drug_effects.parquet`,
    `LEGACY_MODULES`, and the legacy-unit writers of `FLAG_UNIT_WRITERS`;
  - in `tahoemap/surface_parts/tables.py` keep only reads of non-legacy units (they already read none);
  - delete the entries of `tests/retire/tables.txt` whose blocks the harness's final request deleted (the file goes
    when it is empty);
  - regenerate `docs/flags/tables.md` and `tables/README.md` (the README lists no legacy unit), and bump `VERSION`
    to 9 so every OUT is redone.
TEST: `python3 tests/test_contract.py --static` (no LEGACY hit of tables_legacy, deprecated_unused PASS for tables);
  `python3 tests/run_tests.py --seed 0` PASS with no legacy unit in tables/; `python3 tests/test_tables_rules.py`
  PASS (legacy_equal is removed with the legacy units); `grep -rn "tables_legacy\|drug_effects.parquet" tahoemap
  tests` finds nothing.
ANSWER:
