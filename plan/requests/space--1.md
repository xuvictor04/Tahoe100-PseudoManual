FROM: space
TARGET FILE: tahoemap/atlas_core.py (pooled DD_z, DD_z_unscaled) and tahoemap/tensor.py (DDL_z, DDL_z_unscaled)
OWNER PACKAGE: core
STATUS: open
ROUND: 4
ITEM: 30-space 2.4.2 ("Zero-read tokens never pass (no finite hit)"), 30-space 8.1 every_token ("every zero-read
  token is among the zero-vector tokens"); 10-core zero-read tokens ("written as computed")
CHANGE: On the fixture (seed 0, W/data1) the 7 tokens with reads_total == 0 (keys/genes cols 1215-1221, one gene_key
  tie group) have a finite z at every drug-dose and context: DDL_z in [-2.79, 9.33] at all 5,094 contexts, DD_z in
  [-2.44, 8.72]; 195 contexts reach abs z >= HIT_Z. Since the review fix (SP-R1) embed applies the 2.4.2 sentence
  itself: in_fit requires reads_total > 0 (count data of the keys), so these tokens are no longer fitted (fit 955 of
  1,222; info.json fit.n_genes_zero_reads 7, n_genes_zero_reads_hit_rule 7). Like every token they are still
  projected (2.4.7): vector_norm 41.3, represented_fraction 0.88, and graph puts the tie group in a module (module 10,
  arm -1). The part that remains for core: the every_token clause "every zero-read token is among the zero-vector
  tokens" (30-space 8.1) holds only if their z is not a number. Requested: the z (pooled and per line, corrected and
  unscaled) of a token with reads_total == 0 is NaN (no read: no measured value), or, if core keeps the computed
  value by design (10-core CORE-63 "written as computed"), an answer stating so, after which the zero-vector clause
  of every_token is dropped (the land step or the spec owner; the fit clause stays). space applies no work-around to
  the projected values: the numbers are written as computed from the inputs.
TEST: test_relations_rules::every_token on the run_tests fixture: zero-read tokens 7, of them in the fit set 0 (holds
  now), of them zero-vector 7 (today 0).
ANSWER:
