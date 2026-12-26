FROM: space
TARGET FILE: tests/test_contract.py (`c_twins`)
OWNER PACKAGE: contract
STATUS: applied in amend-r4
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
ANSWER: amend-r4 (as written, with the request's own exception made exact): tests/test_contract.py c_twins (new helper `_twin_due`): when the twin file is absent and its corrected unit present, the pair is not a problem if the twin's FileSpec has a `when` that the run's options (read_options: stamps and run_options.json) do not meet (`cli._when_met`, as schema_complete), or no `when` and required False; such files are counted in the detail ("optional twin files not written"). A twin whose `when` is met stays required (the request's TEST: a removed refit file is 1 problem), and the shape comparison is unchanged when both exist. run_tests fixture (seed 0, no --space-uncorrected): twins PASS, 0 problems, 15 TWIN_NAMES units due, 143 twin units declared, 5 optional twin files not written (before: FAIL, the 5 refit problems). A copy of that OUT with embed rerun with --space-uncorrected: PASS, 0 problems, the 5 refit twins compared by shape; one refit file removed (gene_unit_refit_unscaled.npy): FAIL, 1 problem.
