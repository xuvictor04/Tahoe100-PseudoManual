FROM: xref
TARGET FILE: tests/compare_outputs.py (row alignment and `PairRule` swaps of pair tables whose keys hold tied tokens)
OWNER PACKAGE: harness
STATUS: open
ROUND: 5
ITEM: contract 5.6 (keys mapped to their tie representative; rows of coinciding ids compared as whole-row multisets),
  5.7 (P: "reference, xref: all SAME"); 50-reference-xref 5.1 (gene_pairs: one row per pair of the pair sources, the
  sided columns `chrom_lo/hi`, `start_lo/hi`, `end_lo/hi`, `strand_lo/hi`, `pooled_cpm_lo/hi`)
CHANGE: the fixture's gene tie group {1215..1221} (seven zero-read tokens: three plug-in tokens without a symbol,
  TRIM72 and ZEROREAD1-3; `keys.tie_rep` maps all to 1215) holds one token with a genome position (TRIM72, chr16)
  and six without. Under P the cols of these tokens change order, so (1) inside the tie group the lo/hi order of a
  pair follows the new cols while both keys map to 1215 (`_greater` cannot decide the swap), and (2) the relations
  pair set picks among tied partners by col (space declares `rank_tie_group` for its own pair table), so a token x
  is paired with another member of the tie group. Numeric columns are SAME; the sided xref columns, which carry one
  member's identity (TRIM72's position), are not. Measured: `test_invariance.py --to xref --variants P` (seed 0, the
  fixture with the xref plants, snapshot 9e59ef5b): FAIL, DIFF 8, all in `xref/crossref/gene_pairs.parquet`:
  `chrom_lo`, `start_lo`, `end_lo`, `strand_lo` 3 of 76,839 rows (key (1215, 1215)), `chrom_hi`, `start_hi`,
  `end_hi`, `strand_hi` 14 rows (keys (x, 1215)); `pooled_cpm_lo/hi`, `same_chrom`, `distance_bp` and every other
  unit SAME. Change: a row whose keys hold the representative of a gene tie group of more than one token compares
  its xref-role columns as a tie-ambiguous unit (counted under a status that does not fail, as CERTIFIED or
  EXCLUDED_LABEL do, with the tie group named), or the swap of such a row orders its sided columns canonically on both
  sides before the multiset alignment; non-xref columns as now.
TEST: `python3 tests/test_invariance.py --to xref --variants P`: `Report.ok()`; `test_harness` control: a toy pair
  table with a three-token tie group, one member with a sided label value, shuffled cols: no DIFF; the same with
  untied tokens: a changed sided value stays DIFF.
ANSWER:
