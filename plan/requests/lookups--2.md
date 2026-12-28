FROM: lookups
TARGET FILE: tahoemap/surfaces.py (`to_console`)
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r7
ROUND: 7
ITEM: 70-surfaces 5.1 (output: `surfaces.to_console(sections, width, wide)`: a column dropped for width is named under
  the table; a cut text ends with `... (k of N characters)`), LOOKUPS-EXPLORER-07, -08; contract 5.6.4 (the text rules
  of md / txt / console text read pipe tables: `Flags` columns cut in inert modes, `Xref` columns in R / N / K / X,
  token_id mapped in P, tie-group rows as multisets)
CHANGE: `to_console` cuts every cell to max(8, width // n_columns - 2) characters with `... (k of N characters)` (a
  number of 9 characters prints as `-0.12345... (8 of 9 characters)`), drops no column and names none, and prints
  aligned columns without pipes, which the text comparison of contract 5.6.4 does not read as tables (so an inert mode
  that changes a flag id in a Flags cell, or variant P with a token_id cell, gives DIFF). No module calls it. The
  look-ups print `to_markdown` of the sections after `query._narrow(section, width)` on a terminal without --wide
  (the leading columns that fit, the first column and Flags always kept, a value and its twins kept or left out
  together as one unit (`query.twin_units`: FileSpec twin_of and the twin marks _unscaled, _uncorrected, _unclipped,
  _with_broad, _W0 of the names; R9, D1; review F2 of lookups); the others named on a note line `<d> of <c>
  columns left out for width: a, b; --wide shows them`; a text cell over CELL_MAX = 40 characters cut with `... (40 of
  N characters)`; numbers never cut). Requested: `to_console(sections, width, wide=False, out=None)` returns
  `to_markdown([narrow(s, width) for s in sections] if not wide else sections, out=out)` with that narrowing (move
  `query._narrow`, `query.twin_units`, TWIN_MARKS and CELL_MAX into surfaces), so the look-ups call
  `surfaces.to_console` as 5.1 names it and every console text keeps the pipe-table form the comparison rules read.
TEST: `python3 tests/test_lookups.py --only columns_named_when_dropped` with query calling `surfaces.to_console`;
  `test_surfaces_rules` unchanged (to_markdown unchanged).
ANSWER: applied in amend-r7 as written. tahoemap/surfaces.py: `to_console(sections, width, wide=False,
  out=None)` returns `to_markdown(sections if wide else [narrow(s, width) for s in sections], out=out)` (pipe tables);
  `narrow`, `twin_units`, TWIN_MARKS and CELL_MAX moved from query (query keeps its copies until lookups--final in
  round 9); the param record `console_cell_max` (module tahoemap.surfaces, attr CELL_MAX, display) in
  schema_parts/surfaces_base.py (`cell_max` of query stays until lookups--final deletes it). TEST: query.render
  through surfaces.to_console in memory (the lookups--final change, scratch only) on a seed-0 fixture:
  test_lookups columns_named_when_dropped, every_command, top_all PASS, 46 texts equal to query.render's;
  test_surfaces_rules: see amendments.md.
