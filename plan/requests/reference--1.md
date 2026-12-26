FROM: reference
TARGET FILE: tests/retire/tables.txt
OWNER PACKAGE: tables
STATUS: applied in amend-r3
ROUND: 3
ITEM: TESTS-64, TESTS-65, TESTS-112 (50-reference-xref 8.6, request reference--1)
CHANGE: the legacy blocks broken by tables C2 that test cross-reference content get retire lines whose replacements
  are checks of `tests/test_xref.py` (written by package xref, round 5; RETIRED_PENDING in rounds 3-4):
  `checks::(l) Tahoe and ChEMBL annotations side by side, mechanism classes (offline fixture: 93 of 94 drugs matched)`
  -> `test_xref::drug_annotation_view`, until `-`, reasons "TESTS-64: Tahoe and ChEMBL annotations are xref tables
  (xref/crossref/drugs.parquet)";
  `checks::(n) drugdoses carries the drug's chembl_mechanisms and annotation_alert (= tables/drugs by drug), documented; the validation README's words for the top-dose tier`
  -> `test_xref::dd_annotation_flags`, until `-`, reasons "TESTS-65: drug-dose annotation columns are xref columns";
  `test_fix_back::f2` and `test_fix_back::per_line_rise` -> `test_xref::translation_flags`, until `-`, reasons
  "TESTS-112: the translation class is a suite list read by xref" (only if these two blocks fail on tables' output).
  Since round 3 the reference stage writes no class and no annotation prose (`reference/drug_classes.parquet` has no
  rows; `drug_annotations.parquet` `annotation_status` / `annotation_alert` / `annotation_note` are empty strings), so
  blocks that read those words cannot pass on the converted output.
TEST: `python3 tests/run_tests.py --seed 0`: the four blocks are RETIRED_PENDING (replacement file test_xref.py not
  written yet) in rounds 3-4 and RETIRED from round 5; `test_harness::retire_entries` passes.
ANSWER: No file change was needed: `tests/retire/tables.txt` already holds the three entries as written
  (`checks::(l) ...` -> `test_xref::drug_annotation_view`, `checks::(n) ...` -> `test_xref::dd_annotation_flags`,
  `test_fix_back::f2` -> `test_xref::translation_flags`, until `-`), added by the tables package in its build with
  reasons citing this request. `test_fix_back::per_line_rise` gets no entry: the request asks for it only if it
  fails on tables' output, and the block (a unit block on `tables.flag_strings`) passes ("pooled sign [rise, rise];
  each cell's own sign [rise, '']"). `test_harness::retire_entries`: PASS (tests/retire: 63 entries, 0 problems). In
  the plain `run_tests.py --seed 0` the four blocks SKIP ("pipeline failed": request core--4 stops the last stage).
