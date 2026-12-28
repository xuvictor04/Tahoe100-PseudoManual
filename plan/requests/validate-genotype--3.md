FROM: validate-genotype
TARGET FILE: docs/DESIGN.md, docs/method.md, docs/quick-start.md, README.md
OWNER PACKAGE: docs
STATUS: applied in amend-r6
ROUND: 6 (amendment step after validate-genotype lands)
ITEM: REVIEW-DATA-DOCS-188, -204, -207, -208, -211, -287, -298, -299, -313, -354, -362, -367 (60-validate-genotype
  7, 9.2; 80-harness-docs 11.4)
CHANGE: replace the module-label, compiled-list, genotype-status and cause texts named by the items with the
  definitions of 60-validate-genotype section 7 (the text of docs/validation.md, owned by validate-genotype) and a link
  to docs/validation.md: modules are named M<id>; the list with the smallest overlap p per source is a cross-reference
  column of validation/modules.csv; the lists compiled for this suite (control_sets.json, drug_classes.json) are suite
  lists read only with --with-suite-lists (source suite_list:control_sets / suite_list:drug_classes); the genotype
  part of the xref stage writes the records as recorded and 'no record' for a line without one; the test example of
  quick-start uses a class text of the Tahoe metadata (for example 'Glucocorticoid receptor agonist').
TEST: test_contract docs scan and test_docs: no BANNED_WORDS (no 'presumed', 'wild type', 'driver'), the link
  docs/validation.md present in DESIGN.md, method.md and README.md.
ANSWER: applied in amend-r6. The texts the items name were already replaced by the docs package
  (round 4) and the regenerations of the comparisons, xref, validate-genotype and vault lands: DESIGN.md (modules
  named `M<id>`, the list with the smallest overlap p per source a column of validation/modules.csv, the suite lists
  read only with --with-suite-lists, the genotype part with a link to validation.md), method.md ('Modules are named
  M<id>; list overlaps are xref columns of validation/modules.csv', links to validation.md), README.md section 7
  (suite lists with their source suite_list:<list>, genotype records 'no record', link docs/validation.md). Done here:
  docs/quick-start.md's test example names a class text of the Tahoe metadata ('Glucocorticoid receptor agonist',
  'inhibitor/antagonist'); `test_docs --regenerate` after validate-genotype--2 removed the deleted block names
  (`t_drivers`, `class_plural`, `report_words`, `report`, `validation_full_checks`) from the gen:test-commands of
  README.md and quick-start.md. BANNED_WORDS 'presumed', 'wild type', 'driver': 0 hits in README.md, DESIGN.md,
  method.md, quick-start.md; the link to docs/validation.md is in all three named files.
