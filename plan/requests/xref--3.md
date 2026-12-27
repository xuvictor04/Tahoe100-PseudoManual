FROM: xref
TARGET FILE: README.md, docs/DESIGN.md
OWNER PACKAGE: docs
STATUS: applied in amend-r5
ROUND: 5 (a check in the amendment step after round 5; 80-harness-docs 11.4)
ITEM: 50-reference-xref 8.6 (xref--3), 9 (docs/xref.md); REVIEW-DATA-DOCS-181, -205, -359, -371
CHANGE: the class and annotation-comparison text of README.md (e1e107c README.md:232-239, :405, :407: the
  cross-reference paragraph and the data-file rows of `drug_classes.json` / `control_sets.json`) and of
  docs/DESIGN.md (e1e107c :98-124, :421-422: the xref section) is replaced by one paragraph pointing to
  `docs/xref.md` (written by this package): Tahoe and ChEMBL annotations are xref tables joined after the numbers
  (`xref/crossref/drugs.parquet`, `dds.parquet`); `control_sets.json` and `drug_classes.json` are suite lists read
  only with `--with-suite-lists`; the annotation comparison is flag ids (docs/flags/xref.md). The generated blocks
  (gen:stages, gen:tests) change on their own with `test_docs --regenerate` now that tahoemap/xref.py exists and
  tests/test_mechanisms.py is deleted (status line of stage xref; the legacy script list).
TEST: `python3 tests/test_docs.py`: generated_current passes after `--regenerate`; the docs scan finds no class
  wording (TOP2_POISON, GR_AGONIST, ...) outside the pointer paragraph and docs/xref.md.
ANSWER: amend-r5: README.md section 7 and docs/DESIGN.md section 7 already held the pointer paragraph (docs package,
  round 4); made exact: the annotation tables are named (`xref/crossref/drugs.parquet`, `xref/crossref/dds.parquet`,
  'joined after the numbers'), the flag ids point to docs/flags/xref.md, README's paragraph ends with the link to
  docs/xref.md. The e1e107c class text and the data-file rows of drug_classes.json / control_sets.json are not in
  README.md or docs/ (a scan of the 16 class keys of drug_classes.json over README.md, docs/*.md, docs/flags/*.md: 0
  hits). `test_docs --regenerate`: gen:stages and gen:test-commands current; test_docs 18 PASS.
