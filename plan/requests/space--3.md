FROM: space
TARGET FILE: tests/compare_outputs.py (`map_labels`: the variant side of a label unit with label_field '*')
OWNER PACKAGE: harness
STATUS: applied in amend-r4
ROUND: 4
ITEM: contract 5.6.3 (label units; `multiset` key_list units compare as multisets), 5.7 variant P; A1, A6
CHANGE: `python3 tests/test_invariance.py --to graph --variants P` (seed 0) reports DIFF on six '*' label units that
  space declares `key_list="; ", multiset=True`: embed/components.parquet `top_pos_drugdoses`, `top_neg_drugdoses`,
  embed/broad_components.csv the same two, graph/modules.parquet `drugs_up`, `drugs_down` (every row, e.g. module 1
  base 'Belinostat 0.5 µM (+3.7); Belinostat 5 µM (+7.9); Panobinos...' against variant 'Belinostat 5 µM (+7.9);
  Panobinostat 5 µM (+7.8); Tucidinos...'). The two sides hold the same elements: in `map_labels` the base side
  returns `_sorted_multiset(col, a)` (first branch: side != 'var'), while the variant side of a '*' unit returns `a`
  unsorted (`if lf == "*": return a`). Requested: return `_sorted_multiset(col, a)` there too (both sides sorted for
  a multiset unit; non-multiset units unchanged), so that a multiset '*' unit is SAME when the variant holds the same
  elements and DIFF otherwise (relabel modes still give EXCLUDED_LABEL through decide()).
NOTE (space, later in round 4): space now declares these ordered lists without `multiset` (the reading file
  gives them no multiset; they are ordered by a rank), so no space check depends on this request any more; the
  asymmetry remains for any '*' label unit declared `multiset` (it gives DIFF in every non-relabel variant).
TEST: `python3 tests/test_invariance.py --to graph --variants P` (seed 0): the six units SAME; a toy '*' multiset
  unit with the same elements in another order gives SAME and with one element changed gives DIFF.
ANSWER: amend-r4 (as written): tests/compare_outputs.py `map_labels`: the variant side of a '*' label unit returns `_sorted_multiset(col, a)` like the base side (a multiset unit sorted on both sides; other units unchanged; relabel variants still give EXCLUDED_LABEL through decide()). tests/test_harness.py control 34: a '*' multiset unit with the same elements in another order SAME (P), one element changed DIFF; the finalized compare_outputs gives DIFF for the SAME case (non-vacuous). As the NOTE says, the merged schema now declares no '*' multiset unit (space declares the ordered lists without multiset), so on the fixture the six units are compared in order: `test_invariance.py --to graph --variants P` (seed 0, all variants run): P PASS SAME 2040, DIFF 0, EXCLUDED_LABEL 4; embed/components.parquet, embed/broad_components.csv `top_pos_drugdoses`, `top_neg_drugdoses` and graph/modules.parquet `drugs_up`, `drugs_down` SAME.
