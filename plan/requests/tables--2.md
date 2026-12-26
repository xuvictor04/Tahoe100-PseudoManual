FROM: tables
TARGET FILE: tests/compare_outputs.py (`TextMapper`, `text_lines_compare` / `_text_units` for text_rule
  `labels_mapped`)
OWNER PACKAGE: harness
STATUS: applied in amend-r3
ROUND: 3
ITEM: contract 5.6.4 (text units, rule `labels_mapped`), 5.1 `Col.multiset`; A1/A6 (relabel invariance); CORE-60 (a
  token with several gene metadata rows holds the distinct symbols ';'-joined in code-point order); requests core--7
  and core--8 (the same order question for parquet cells, applied in amend-r2)
CHANGE: `python3 tests/test_invariance.py --to tables --variants N` (seed 0) reports one DIFF in a text file:
  `tables/drugdose_signatures_unscaled.gmt` text: "line 103: 'dd00051_up\tNimesulide | 5 uM | call +1 | 28
  tokens\t...SYNTH0955;SYNTH0955B...' vs '...SYNTH0955B;SYNTH0955...'" (after mapping). The GMT member is the
  genes.parquet `label` of the token (20-tables 2.17), which for the planted `duplicate_gene_row` token is core's
  symbol `SYNTH0955;SYNTH0955B`: the distinct symbols in code-point order, so after relabelling (SNS4, SKM2) the
  variant writes `SKM2;SNS4`, and `TextMapper` maps each part in place to `SYNTH0955B;SYNTH0955`. The parquet
  comparison sorts such multiset cells after mapping (core--8 (2)); the text comparison has no such step, so the
  unit is DIFF in R, N and K whenever a GMT set (or any labels_mapped text) holds that token and the relabelled
  parts sort in the other order (seed 0: N and K yes, R no; on the planted fixture of round 3 the line is 103, set
  dd00051_up, in both N and K). No order of the parts
  is label-free, so tables cannot write one that survives relabelling. Change: in `labels_mapped` comparison under
  invariance, after `TextMapper` maps the variant text, normalise on both sides every maximal run
  `L1;L2[;...]` (parts separated by ';' with no space, each part a whole-token match of a base label of the gene
  entity's symbol or ensembl_id map) by sorting its parts (code point), as `_sorted_multiset` does for cells.
TEST: `python3 tests/test_invariance.py --to tables --variants R,N,K` (seed 0): no DIFF for
  `tables/drugdose_signatures.gmt` / `tables/drugdose_signatures_unscaled.gmt`; a unit test of `compare_text` with
  base 'a\tSYNTH0955;SYNTH0955B' and variant 'a\tSKM2;SNS4' under that relabel map gives SAME.
ANSWER: `tests/compare_outputs.py`: `Ctx.norm_runs(text)` sorts (code point) the parts of every maximal run
  `L1;L2[;...]` of two or more whole-token base labels of the gene symbol / ensembl_id maps (`_label_runs_regex`,
  built on the new `_trie_body`); `_text_units` applies it to both sides after `TextMapper` for text rule
  labels_mapped in invariance mode. `tests/test_harness.py` control 30: compare_text 'a	SYNTH0955;SYNTH0955B'
  against 'a	SKM2;SNS4' under that relabel map (N): SAME; another symbol in the run: DIFF (and DIFF without the
  normalisation). `test_invariance.py --to reference --seed 0`: N and K PASS with DIFF 0 (before:
  drugdose_signatures_unscaled.gmt DIFF).
