FROM: tables
TARGET FILE: tests/compare_outputs.py (label units with `key_list` in `map_labels` / the label comparison, and the
  text comparison of rule `labels_mapped`)
OWNER PACKAGE: harness
STATUS: applied in amend-r3
ROUND: 3
ITEM: contract 5.6 (key tie groups: `keys.tie_rep`, the `gene_key_tie_group` column of the key table) and 5.7
  (variant P: "every key and order is a keys.py key, token ids map"); A1, A6; 20-tables 2.7 (drugdoses
  `top_up_cols` ordered by z, then the token key), 2.17 (GMT members in the same order), 6.2 (legacy `top_up` /
  `top_down`: the symbols of `top_*_cols`)
CHANGE: `python3 tests/test_invariance.py --to tables --variants P` (seed 0) reports 3 DIFF units:
  `tables/drugdose_signatures.gmt` text (20 lines), `tables/drugdose_signatures_unscaled.gmt` text (22 lines) and
  `tables/drugdoses.parquet:top_up` (legacy label list, 19 of 283 rows), e.g. dd 186: "ABCG2; CASP5; NLRP3; AIM2; ; ;
  ; TRIM72; ZEROREAD1; ZEROREAD2; ZEROREAD3; IL1B; ..." against "...; AIM2; ; ; ; ZEROREAD2; ZEROREAD3; ZEROREAD1;
  TRIM72; ...". The seven zero-read tokens of the fixture (token ids 0, 1, 2, 221 and the three ZEROREAD tokens) have
  identical data and form one key tie group (`gene_key_tie_group` 1201, size 7), so they carry the same z in every
  drug-dose; their relative order is the col order inside the tie group, which follows the input order (no
  content can order identical data) and is permuted by variant P. The key-list unit `top_up_cols` of the same rows
  is SAME, because `map_keys` replaces every key by its `tie_rep`; the label list and the GMT text hold the same
  tokens as labels (symbols, "token <id>" for an empty symbol), which no step maps to the tie group. Ordering the tied
  members by label instead would break variants R, N and K (A1), so tables cannot write an order that survives P.
  Change: in the label comparison of a `key_list` label unit and in the `labels_mapped` text comparison, replace each
  label of a token that belongs to a key tie group by a group marker (e.g. "<tie g>" with g = the tie_rep of the
  token, through the run's own label -> key map of the entity) on both sides before comparing, as `map_keys` does for
  keys; a run of such markers then compares equal whatever the order of the tied tokens.
TEST: `python3 tests/test_invariance.py --to tables --variants P` (seed 0): the three units SAME; a unit test with a
  toy tie group of two tokens whose labels swap places in a ';'-separated label list and in a GMT line gives SAME, and
  the same swap between two untied tokens gives DIFF (negative control).
ANSWER: `tests/compare_outputs.py`: `_tie_label_map` ({label: '<tie g>'} of one run: labels that belong only to gene
  tokens of one key tie group of two or more tokens, g = tie_rep, from the run's own key table symbol and
  tables/genes.parquet label; the variant's labels through the same map as its values: ctx.text_map for texts, the
  field's inverse map for label units), `map_tie_labels` (key_list label units of the gene entity, after map_labels,
  both sides; multiset units sorted again) and `_tie_text` (labels_mapped texts, both sides, after the run
  normalisation of tables--2). Toy outputs give their labels by `compare(..., gene_labels=)`.
  `tests/test_harness.py` control 31: two tied tokens swapped in a '; '-list and in a GMT line: SAME (P); two untied
  tokens swapped: DIFF (negative control); both DIFF without the markers. `test_invariance.py --to reference --seed
  0`: P PASS, DIFF 0 (before: 3 DIFF units).
