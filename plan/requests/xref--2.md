FROM: xref
TARGET FILE: tahoemap/xref_parts/crossref.py (`PAIR_SOURCES`, `pair_keys`), tahoemap/schema_parts/xref.py
  (`xref/crossref/gene_pairs.parquet` column `in_pair_source`)
OWNER PACKAGE: xref
STATUS: applied
ROUND: 5 (amendment step, once comparisons and xref have both landed)
ITEM: 50-reference-xref 5.1 (gene pairs: the union of the relations pairs and the pair tables of PAIR_SOURCES),
  8.6 (xref--2); SPACE-60
CHANGE: `PAIR_SOURCES` adds comparisons' gene-pair table (`comparisons/level_pairs.parquet`, keys of 40-comparisons)
  as bit 1 of `in_pair_source`; `pair_keys` reads its two token columns through `xref_registry.read` (an XrefUse
  of tahoemap.xref_parts.crossref for `comparisons/level_pairs.parquet`), adds each unordered distinct pair to the
  key set and sets bit 1 on it; the column definition of `in_pair_source` names bit 1. At this build comparisons
  has not landed (the table and its keys do not exist on finalized), so `PAIR_SOURCES` holds the relations table
  (bit 0) only.
TEST: `python3 tests/test_xref.py --only pairs_unordered,output_fixture` on the fixture: gene_pairs rows = distinct
  unordered pairs of relations plus level_pairs; `in_pair_source & 2` set exactly on the level_pairs rows.
ANSWER: applied by xref in its land repair 1 (round 5, comparisons landed at 7740d3ca), commit e38eb798.
  `PAIR_SOURCES` = relations (bit 0) and ("comparisons", "comparisons/level_pairs.parquet", "col_x", "col_y")
  (bit 1); `pair_keys` reads the tables one after the other by row groups: a pair already held gets the table's
  bit in place, new pairs are merged once the table is read (the held keys plus one table's new keys in memory).
  The table is read the way relations is read (pyarrow, row groups) and is declared in the crossref XrefPart's
  `reads` (`_CR_READS`), not through `xref_registry.read`: contract 3.5 gives `read` and `XrefUse` to reference/
  and xref/ files only, and comparisons/ is a numeric folder xref reads by `STAGE_READS`. level_pairs holds every
  ordered relations pair (40-comparisons 2.11), so it adds no pair: gene_pairs rows are unchanged and bit 1 is set
  on every row whose pair is in level_pairs. `_n_pairs` (need) counts the relations rows only. The FileSpec
  definitions of gene_pairs and `in_pair_source` name bit 1. Test: `test_xref::pairs_unordered` (rows = distinct
  unordered pairs of both tables; bit 0 exactly on the relations pairs, bit 1 exactly on the level_pairs pairs, no
  other bit) and `::output_fixture` (gene_pairs rows = distinct pairs of both tables).
