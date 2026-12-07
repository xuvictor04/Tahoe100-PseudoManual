FROM: amend-r2
TARGET FILE: tahoemap/surfaces.py (line dossier: the `cellosaurus_id` column of the line row and the `Cellosaurus:`
  link line)
OWNER PACKAGE: surfaces-base
STATUS: open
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
ANSWER:
