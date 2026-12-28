FROM: lookups
TARGET FILE: tahoemap/surfaces.py (`_level_ids`)
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r7
ROUND: 7
ITEM: 70-surfaces 5.4 (each report reads at most one row group per partitioned table per entity; time below 15 s),
  2.5, R5 (flag ids of the pair levels, request vault--6), contract 4.6 (inert modes random:1 and extreme)
CHANGE: `_level_ids` reads every record file of a level whole and builds a Python set of all its key tuples, then tests
  each shown row: `have = set(map(tuple, s[list(kc)].astype(np.int64).to_numpy().tolist()))`. On the inert random:1
  output of the seed-0 fixture (amend-r6 main_inert) the gene-pair records hold most pairs, and one `gene` look-up
  takes 18.1 s, 16.5 s of it in `_level_ids` (12 calls; G8's `_pair_flag_column` and again through X2's
  `_g8_partners`), against 1.1 s on the base output; the 745 planted look-ups of one inert mode take about 6 h. A
  level with many set positions at real size (a gene-pair flag set on a share of 62,713 x relations_top pairs) gives
  the same cost per look-up. Requested: read only the record rows whose first key is among the row keys (pyarrow
  filter `k0 in keys`, or `common.read_rows` with keys when the record file is partitioned) and test membership
  vectorised (pack the key columns into one int64 per row and `np.isin`), so the cost follows the rows shown, not the
  record size. Output unchanged.
TEST: `gene col:<planted>` on the inert random:1 output below 3 s (test_surfaces_rules `pair_flags` unchanged);
  the same Flags cells as now on the base and random:1 outputs.
ANSWER: applied in amend-r7 as written. tahoemap/surfaces.py `_level_ids`: the record rows whose first key is
  among the shown rows' first keys are read through `_scan_rows` (row-group statistics, key column first), and
  membership is tested vectorised (`_keys_in`: the key columns packed into one int64 by mixed radix and np.isin;
  np.unique codes when the packing does not fit). TEST on the amend-r6 inert random:1 output of seed 0: `gene
  MTAP` 18.7 s -> 1.6 s, CDKN1A 17.9 -> 1.6, NQO1 18.1 -> 1.6, `dossier gene MTAP` 17.4 -> 1.6 (base output 1.4 s);
  the texts byte-identical to finalized's on random:1 and on the base (gene x 3, line, drug, pair, dossier gene);
  `_keys_in` equal to the tuple-set test on 600 rows (both paths). test_surfaces_rules pair_flags: see
  amendments.md.
