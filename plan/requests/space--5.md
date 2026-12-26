FROM: space
TARGET FILE: tests/test_contract.py (`c_twins`)
OWNER PACKAGE: contract
STATUS: open
ROUND: 4
ITEM: contract D1 (twins), 4.1 (`FileSpec.when`, `required`); 30-space 2.5.1 / 2.4.12 (the `*_refit_unscaled` arrays:
  role twin, `when = "space_uncorrected"`, required false, written only with --space-uncorrected)
CHANGE: test_contract::twins reports 5 problems on a run without --space-uncorrected: "embed/gene_vectors_refit_
  unscaled.npy: twin and corrected unit not both present" (and gene_unit, singular_values, context_vectors,
  drugdose_vectors). The npy branch of c_twins requires both files of every twin unit, also when the twin's FileSpec
  has a `when` that the run did not meet and `required=False`. Requested: in c_twins skip the existence comparison
  when the twin file is absent and its FileSpec has `when` (or required False), as c_schema_complete does with
  `cli._when_met(ns, s.when)`; the shape comparison stays when both exist.
TEST: test_contract::twins on the run_tests fixture (no --space-uncorrected): 0 problems; on a run with
  --space-uncorrected the 5 refit twins are compared by shape (one removed refit file: 1 problem).
ANSWER:
