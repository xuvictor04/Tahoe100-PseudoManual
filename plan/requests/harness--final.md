FROM: harness
TARGET FILE: tests/make_synthetic_tahoe.py (ground_truth.json); tests/test_harness.py; tests/checks.py
OWNER PACKAGE: harness
STATUS: open
ROUND: 1
ITEM: TESTS-04, TESTS-05, TESTS-06, HARNESS-DOCS-N13 (80-harness-docs 4.3, 13.1 step 1)
CHANGE: In the round-9 amendment step, once no legacy reader is left (legacy tahoemap/validate.py lines 1816, 2176,
  2287 and tahoemap/vault.py:3453 are deleted when validate-genotype and vault land; checks.py:509 reads
  `toxic_drug_doses`; the direction blocks go with comparisons--4), delete from ground_truth.json every e1e107c key
  that holds prose, so that `test_harness::truth_numbers_only` passes on the seed-0 truth. Found at round 1 (85
  strings; 86 when the sha1 of the generator holds a run of three letters): `planted_drug_effects_top_dose`
  (15 texts), `expression_facts` (14), `extra_not_in_panel_spec` (6),
  `method_v3.*.expected` (9), `direction.*.expected` and `direction.*.kind` (10), `neighbour_copy.expected`,
  `translation_inhibitor.expected`, `lineage_plant.expected`, `broad_twin.expected`, `toxic_drug_doses` (renamed
  `cell_number_drop_drug_doses`, 4.3), `generator_sha1`, and the codes `lines[].organ`, `lines[].tp53` (kept as
  codes the check knows, or replaced by booleans). The numbers of each section stay under `entities` and `plants`.
  Also decide the run codes of the new `generator` section (`file`, `argv`, `labels_of`): 4.3 requires them and
  truth_numbers_only counts them as prose; either the check treats the `generator` section as codes of the run, or
  the section keeps only numbers and an enumerated `labels_of`. Remove the legacy blocks' truth readers with them.
TEST: `python3 tests/test_harness.py --integration --only truth_numbers_only` PASS on the seed-0 data; run_tests
  --seed 0 --integration no FAIL.
ANSWER:
