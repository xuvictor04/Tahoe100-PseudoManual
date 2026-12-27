FROM: vault
TARGET FILE: tests/test_contract.py
OWNER PACKAGE: contract
STATUS: open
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
ANSWER:
