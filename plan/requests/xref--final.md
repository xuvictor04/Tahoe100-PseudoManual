FROM: xref
TARGET FILE: tahoemap/mechanisms_legacy.py, tahoemap/mechanisms.py (`DEPRECATED`, `__getattr__`),
  tahoemap/data/drug_classes.json (`verb`, `why`), tahoemap/data/control_sets.json (keys read only by legacy modules)
OWNER PACKAGE: xref
STATUS: open
ROUND: 9
ITEM: contract 7.2 (legacy code deleted once unused); 50-reference-xref 6, 8.6 (xref--final); REVIEW-DATA-DOCS-150
CHANGE: in round 9, once no legacy reader remains (vault, map, lookups, explorer-app, validate, direction,
  tables_legacy and query use xref_registry and mechanisms.drug_name_keys): delete tahoemap/mechanisms_legacy.py,
  the names of `mechanisms.DEPRECATED` and the module `__getattr__` that serves them, the `verb` and `why` fields of
  the classes of drug_classes.json, and the keys of control_sets.json that only legacy modules read at that round
  (at this build `opposite_pairs`, read by tahoemap/validate.py only, unless validate-genotype's genotype part reads
  it; `sets`, `line_controls` and `name_patterns` are read by tahoemap/xref_parts); the XrefUse entry of
  mechanisms_legacy goes with the module.
TEST: integration: `test_contract::deprecated_unused` passes with `mechanisms.DEPRECATED` empty;
  `test_contract::legacy_inventory` lists no legacy unit of package xref; `test_xref` passes without
  legacy_readers and cache_keys_normcase (retired with the module).
ANSWER:
