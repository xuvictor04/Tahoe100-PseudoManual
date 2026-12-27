FROM: validate-genotype
TARGET FILE: tahoemap/validate.py, tahoemap/schema_parts/validate_genotype.py
OWNER PACKAGE: validate-genotype
STATUS: open
ROUND: 6 (standing; applied in the round-9 amendment step)
ITEM: VALIDATE-GENOTYPE-N01 (60-validate-genotype 2.18, 9.2)
CHANGE: once vault (round 6), map and lookups (round 7) and explorer-data / explorer-app (round 8) have landed and
  no legacy reader opens them: delete the header-only legacy units of 2.18 (validation/control_sets.csv,
  opposite_pairs.csv, module_enrichment.csv, module_labels.csv, drug_moa.csv, novel_edges.csv, novel_members.csv,
  line_controls.csv), their FileSpecs (`LEGACY_HEADERS`, `_legacy_specs`), `validate.LEGACY_FILES`,
  `validate.write_legacy_units`, the legacy names of SOURCE_IDENTIFIERS ('novel_edges.csv', 'novel_members.csv',
  'novel_edges', 'novel_members'), `validate.DEPRECATED`, `_LEGACY_VALUES`, `_RETIRED_CALLS`, `_retired_call` and the module `__getattr__`; delete the
  part option `--truth` once tests/run_tests.py no longer passes it.
TEST: integration: test_contract legacy_units lists no unit of validate-genotype; deprecated_unused passes with
  validate.DEPRECATED empty.
ANSWER:
