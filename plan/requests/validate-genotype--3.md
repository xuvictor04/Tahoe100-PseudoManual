FROM: validate-genotype
TARGET FILE: docs/DESIGN.md, docs/method.md, docs/quick-start.md, README.md
OWNER PACKAGE: docs
STATUS: open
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
ANSWER:
