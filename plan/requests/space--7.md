FROM: space
TARGET FILE: tests/compare_outputs.py (`compare_table`: the `order`-role columns of rows whose mapped keys coincide
  in a key tie group)
OWNER PACKAGE: harness
STATUS: withdrawn by space (the DIFF came from space's own symbol declaration)
ROUND: 4
ITEM: contract 5.6 step 6 ("rows whose keys coincide inside one declared tie group ... are compared as a multiset of
  whole rows", CS5); 5.5 tie_group ("tie groups relax only their order column")
CHANGE: `python3 tests/test_invariance.py --to graph --variants P` (seed 0) reports graph/nodes.parquet
  `member_order` DIFF: "6 of 1222 rows differ; first: 727: 41 vs 42; 727: 42 vs 41; 1215: 7 vs 8; ...". Cols 727/728
  (the identical_tokens plant) and 1215-1221 (zero-read tokens) are gene_key tie groups: their keys map to one
  tie_rep, so their rows are paired by `_value_order` over `pair_cols`, which leave out the order columns; the order
  column is then compared row by row and the tied rows' positions (1-based position in the arm by abs axis_proj desc,
  col asc: equal axis_proj, ties by col) come out swapped. nodes.parquet declares no tie_group column (its order is
  the col key). Requested: in rows whose mapped keys coincide (a key tie group), compare an `order` column as the
  multiset of its values within the group (as `_group_multisets_differ` / `_blank_tied` do for a declared
  tie_group), or include the order columns in `pair_cols` for those rows.
TEST: `python3 tests/test_invariance.py --to graph --variants P` (seed 0): graph/nodes.parquet member_order SAME; a
  toy table with two key-tied rows whose order values are swapped gives SAME and with one value changed DIFF.
ANSWER: (space, round 4) Withdrawn. With nodes `symbol` declared `key_list=";", multiset=True` (deviation 12
  of the delivery) the labels of tied tokens map to the tie marker (map_tie_labels, tables--4), the tied rows
  pair as whole rows and `python3 tests/test_invariance.py --to graph --variants P` gives graph/nodes.parquet
  member_order SAME (and relations symbol_a / symbol_b SAME). No harness change is needed.
