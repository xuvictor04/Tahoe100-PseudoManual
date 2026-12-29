FROM: explorer-data
TARGET FILE: tahoemap/schema_parts/xref.py and the xref writer of xref/crossref/suite_class_index.parquet and
  xref/crossref/line_controls.parquet (or, if the contract prefers, tests/test_contract.py `lists_off_on`)
OWNER PACKAGE: xref
STATUS: open
ROUND: 8
ITEM: contract 9 (lists_off_on:with_suite_lists), D5 (suite lists labelled by their list)
CHANGE: with the explorer stage converted, `test_contract::lists_off_on:with_suite_lists` runs to its end and fails
  on two xref files only (final fixture run of obj/explorer-data, 12.8 min rerun): the check reads a `source` column
  of every when='with_suite_lists' file as the list label and wants `suite_list:<list>`, but in
  xref/crossref/suite_class_index.parquet `source` is "the file's citation text" (values such as
  'ChEMBL mechanism on HMGCR; WHO ATC C10AA') and in xref/crossref/line_controls.parquet "source as given" (values
  such as 'Bollag G et al. 2010, Nature 467:596 (doi:10.1038/nature09454, PMID 20823850)'). Either keep the
  citation under another name (`citation`) and write `source` = `suite_list:<list>` in both files, or ask the
  contract to name the label column differently. This branch changes no xref file; the failure was listed as
  "(explorer)" in the amendments baseline because the legacy explorer stage stopped the run before the check read
  the files.
TEST: `python3 tests/test_contract.py --out <a seed-0 OUT>`: lists_off_on:with_suite_lists PASS.
ANSWER:
