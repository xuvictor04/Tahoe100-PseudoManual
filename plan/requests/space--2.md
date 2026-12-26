FROM: space
TARGET FILE: tests/compare_outputs.py (`map_labels`, `map_tie_labels`, `_sorted_multiset`: elements of a `key_list`
  label unit of the gene entity)
OWNER PACKAGE: harness
STATUS: applied in amend-r4
ROUND: 4
ITEM: contract 5.6, 5.7 (variants R, N, K: label units map through the entity maps); core 3.3.7 (keys/genes
  `symbol` = the distinct symbols of a token, ';'-joined); 30-space 6.2 legacy `graph/modules.parquet` `top_plus`,
  `top_minus` ("symbols of the first 15 members of arm 1 / -1 by member_order", '; '-joined)
CHANGE: `python3 tests/test_invariance.py --to graph --variants R,N` (seed 0) reports `graph/modules.parquet:top_plus`
  DIFF (1 of 38 rows) besides the single-symbol units that space now declares with `key_list=";", multiset=True` as
  tables does. The fixture's duplicate gene row (one token, keys symbol 'SYNTH0955;SYNTH0955B') is a member of module
  36; its element of the '; '-joined list is itself a ';'-joined symbol, so `map_labels` looks 'G_000153;G_000229'
  (R) or 'VUXHZ9;XS76' (N) up as one label and finds no base label. Requested: for a label unit of entity gene and
  field symbol whose `key_list` is not ';', map each element of the list by splitting it again at ';', mapping each
  part through the inverse map, sorting the parts (multiset, as the key table joins distinct symbols) and joining with
  ';' (the same rule in `_sorted_multiset` and `map_tie_labels`). space cannot write another separator: the element
  is the key table's symbol as stored.
TEST: `python3 tests/test_invariance.py --to graph --variants R,N,K` (seed 0): `graph/modules.parquet:top_plus` and
  `top_minus` SAME; a toy unit of compare_outputs with a '; '-list holding an 'a;b' element relabelled to 'x;y' gives
  SAME, and 'x;z' gives DIFF (negative control).
ANSWER: amend-r4 (as written): tests/compare_outputs.py. `_compound(col)`: a label unit of entity gene and field symbol whose key_list is not ';' (also ""). `_map_part`: a ';'-joined element the inverse map does not hold whole is split at ';', each part mapped, the parts sorted and joined with ';'; `_norm_compound` sorts the parts. The same rule in `map_labels` (every element path, also list cells and single cells), `_sorted_multiset` (both sides of a compound unit, multiset or not) and the tie-label map (`_tie_label_map` for the symbol field, `map_tie_labels`). tests/test_harness.py control 33: a '; ' list holding an 'a;b' element relabelled to 'x;y' SAME (also with a map whose variant symbols sort the other way), 'x;z' DIFF; the finalized compare_outputs gives DIFF for the two SAME cases (non-vacuous); compare_controls 88 controls (0-34), 0 wrong. `test_invariance.py --to graph --seed 0` (SVD_ITER 24 tree): R PASS SAME 1987, DIFF 0; N PASS SAME 2017, RULE 15, DIFF 0; K PASS SAME 2017, RULE 15, DIFF 0; graph/modules.parquet `top_plus` and `top_minus` SAME in R, N and K (the base holds the element 'SYNTH0955;SYNTH0955B' in module 7's top_plus); at the space land R had DIFF 1 (top_plus).
