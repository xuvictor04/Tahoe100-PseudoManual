FROM: vault
TARGET FILE: tests/test_contract.py
OWNER PACKAGE: contract
STATUS: applied in amend-r6
ROUND: 6
ITEM: contract 1.6 part (a) (units with role xref are not scanned: source text is quoted verbatim there), R1, R6
CHANGE: `c_numeric_clean` scans a text-kind output file whole (unless its first Col has a role of SCAN_SKIP_ROLES).
  Text files of the surfaces quote cross-reference values as stored in spans they mark (FileSpec.xref_text_marks,
  and for md the fixed marks of 5.6.4: lines starting `Cross-reference:`, table columns headed `Xref`; html:
  elements of class `tm-xref`). Requested: before matching BANNED_WORDS in a text file, remove the spans of the
  FileSpec's xref_text_marks and the fixed xref marks of its kind (the same cut compare_outputs._cut makes), so a
  ChEMBL / Tahoe annotation quoted in an X5 block (for example moa-broad 'activator', moa_texts 'activated' in the
  fixture's xref/crossref/drugs.parquet) is treated like the xref-role column it comes from; every other line of the
  note stays scanned.
TEST: `python3 tests/test_contract.py --out <fixture OUT> --only numeric_clean`: no hit in vault/Drugs/*.md or
  vault/Indexes/Drugs by annotation.md from Xref cells; a toy md with a banned word outside the marks still FAILs.
ANSWER: applied in amend-r6 (same effect; the cut written in test_contract, equal to compare_outputs._cut).
  tests/test_contract.py `xref_cut(text, kind, marks)`: the FileSpec's xref_text_marks, html elements of class
  tm-xref, md / txt lines starting 'Cross-reference:' and table columns headed 'Xref...' removed before
  `c_numeric_clean` matches BANNED_WORDS in a text-kind output; every other line stays scanned. New static check
  `numeric_clean:xref_marks` (toy md and html: 'activated' inside the marks not scanned, outside scanned in 3 texts;
  the cut equal to compare_outputs._cut on both toys): PASS. On the dev fixture OUT: see amendments.md.
