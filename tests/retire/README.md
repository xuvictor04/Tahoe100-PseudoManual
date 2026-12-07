# tests/retire: retiring legacy test blocks

The legacy test files (`tests/checks.py`, `test_fix_back.py`, `test_direction.py`, `test_surfaces.py`,
`test_explorer.py`, `test_explorer_browser.py`, `test_export.py`, `test_windows.py`) run as blocks. Every block id is
listed in `blocks.tsv` (written by `python3 tests/run_tests.py --list-blocks --write`; `test_harness::blocks_inventory`
keeps it equal to the code). A package that changes what a block asserts retires the block here and replaces it with a
check of its own tests.

## Format (contract 8.6)

One file per package, `tests/retire/<package>.txt`. One entry per line, four tab-separated fields:

    block id <TAB> replacement <TAB> until <TAB> reasons

- `block id`: a block id of `blocks.tsv` (`<file stem>::<name>`), one of its aliases, or a prefix of exactly one block
  id or alias with at least 20 characters after `::`.
- `replacement`: `<test file stem>::<check>` of a discovered test that asserts the rule now, or `-`.
- `until`: a package name (the entry is ignored once that package has landed: the block runs again), or `-`.
- `reasons`: free text naming the spec items (for `-` replacements: D3, a direction item or a deleted feature).

Lines starting with `#` and blank lines are skipped. A malformed line is a FAIL of `test_harness::retire_entries`.

## Matching and statuses (80-harness-docs 8.5)

1. An entry matches a block when its id equals the block id or an alias, or is a prefix of exactly one block id or
   alias with at least 20 characters after `::`. Zero or several matches: FAIL naming the entry and its file.
2. An entry whose `until` package has landed is ignored.
3. A retired block is not run. Its status is RETIRED when the replacement is `-` (allowed only when `reasons` names
   D3, a direction item or a deleted feature; else FAIL) or names a check that passed in the same run; FAIL when the
   replacement ran and did not pass; RETIRED_PENDING when the replacement's test file does not exist yet.
4. When an owner deletes a legacy file, every block of that file in `blocks.tsv` needs an entry, else FAIL
   `harness::orphan_blocks`.
5. A replacement whose test file exists but did not run that check in this run is a FAIL.

## Example

    checks::per-line |z| cut is calibrated and used	test_tables::line_cut	-	TABLES-12: the cut is a registered parameter
    test_export::review_copy	-	-	D3: the review folder is deleted
