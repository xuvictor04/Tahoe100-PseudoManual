FROM: reference
TARGET FILE: tahoemap/reference.py, tahoemap/schema_parts/reference.py
OWNER PACKAGE: reference
STATUS: open
ROUND: 3
ITEM: contract 7.2 (legacy units deleted once unused), 50-reference-xref 2.6, 8.3, 8.4
CHANGE: in round 9, once no legacy reader remains: delete the legacy units of 50-reference-xref 2.6
  (`reference/annotations.parquet`, `gene_sets.parquet`, `string_pairs.parquet`, `gene_coords.parquet`,
  `paralogues.parquet`, `drug_annotations.parquet`, `drug_mechanisms.parquet`, `drug_classes.parquet`; their
  FileSpecs with `legacy:` definitions and their `need` disk entries), `EMPTY_RULES`, `_legacy_gene_units`,
  `_write_legacy_drug_files` (and `LEGACY_WRITERS`), the e1e107c entry point `run`, and the names of
  `reference.DEPRECATED` (`tahoe_genes`, `tahoe_drugs`; waiting for integration).
TEST: integration: `test_contract::legacy_inventory` lists zero `legacy:` units of package reference;
  `deprecated_unused` passes with `reference.DEPRECATED` empty.
ANSWER:
