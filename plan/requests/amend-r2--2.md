FROM: amend-r2
TARGET FILE: tahoemap/surfaces.py (line dossier: the `cellosaurus_id` column of the line row and the `Cellosaurus:`
  link line)
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r3
ROUND: 2 (amendment step after round 2)
ITEM: A1 / A2 (70-surfaces 8.2 acceptance row "surfaces-base invariance"; contract 5.6.4: xref-derived text marked
  with `Cross-reference:` lines or `Xref` table columns); REVIEW-DATA-DOCS cellosaurus link (`test_surfaces_rules::
  cellosaurus_link`); found once request surfaces-base--3 let `test_invariance --dossier` run
CHANGE: `TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/test_invariance.py --to tensor --dossier --variants R --force-run`
  (amend-r2, seed 0): variant R PASS, block `dossier:R` FAIL: 706 commands, 18 differ, every one a line dossier and
  nothing else in them: the base prints `cellosaurus_id` CVCL_0023 in the line row and a line
  `Cellosaurus: https://www.cellosaurus.org/CVCL_0023`; the variant (random labels: Cell_ID_Cellosaur relabelled
  CVCL_R000000) prints an empty `cellosaurus_id` and no Cellosaurus line, because the id is kept only when the label
  matches the Cellosaurus id pattern (a name rule on the label). The text is neither a label mapped one-to-one nor
  marked as cross-reference, so compare_text reports DIFF. Change (the owner's choice): mark the link line as a
  cross-reference line (`Cross-reference: Cellosaurus ...`) and the id column with an `Xref` header (compared as
  XREF_LABEL in R and X, RULE in N and K with the rule named in the FileSpec's `text_label_rules`), or print the id
  as the source label without the pattern rule (then mapped like any label).
TEST: `python3 tests/test_invariance.py --to tensor --dossier --variants R,N,K --force-run`: blocks dossier:R,
  dossier:N, dossier:K PASS; `test_surfaces_rules::cellosaurus_link` PASS.
ANSWER: Second alternative (the id printed as the source label, mapped like any label). Since tables landed the L1
  section comes from the tables part, which prints tables/lines.parquet `cellosaurus_id` (the metadata
  Cell_ID_Cellosaur, no pattern rule). The legacy reader's frame (`tahoemap/surfaces.py` `_lines`, used when tables
  is legacy or not run) now takes `cellosaurus_id` as the line's `cell_line_id` as given ('' without one) instead of
  keeping it only when it matches `CELLOSAURUS_RE` (core joins the cell-line metadata on Cell_ID_Cellosaur =
  cell_line_id); `CELLOSAURUS_RE` stays for the test's selection of lines. `test_invariance.py --to tensor --dossier
  --variants R,N,K --force-run` (seed 0, with amend-r3--1): blocks dossier:R, dossier:N, dossier:K PASS (706
  commands each, 0 differ; amend-r2: dossier:R 18 line dossiers differ); `--to reference --dossier --variants R` (L1
  through the tables part): dossier:R 706 commands, 0 differ; `test_surfaces_rules::cellosaurus_link` PASS (3 lines
  with an id, 0 problems).
