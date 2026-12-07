FROM: core
TARGET FILE: tests/compare_outputs.py (`map_labels`, and the column loop that calls it)
OWNER PACKAGE: harness
STATUS: open
ROUND: 2
ITEM: contract 5.6.2 step 3 and the status list of 5.6.3 (core 11.4: `label_field = "*"` and EXCLUDED_LABEL);
  contract 5.1 `Col.multiset` ("list compared as a sorted multiset"); 10-core 3.11 (legacy units with composed
  labels), CORE-60 (several metadata rows per token)
CHANGE: `test_invariance.py --to tensor` (stand-in run, variants R, N, K) reports, besides core's own fixes:
  (1) every column of `atlas/effects/genes.csv` and `drugdose.csv:wells_left_out` NOT_COMPARED "label_field '*'
  (composed labels): the composing rule is not declared (core 11.4)". `map_labels` raises LookupError for a
  `label_field = "*"` column whose entity has relabelled labels, and the caller marks the whole file NOT_COMPARED (a
  failing status). Contract 5.6.2 step 3 says such a unit is mapped component by component by the rule its definition
  states, else it is EXCLUDED_LABEL (counted, listed, not failing), and only that unit. Change: give the unit
  EXCLUDED_LABEL (add the status to the counts and the report), and keep comparing the file's other columns.
  (2) `atlas/effects/genes.parquet` `symbol` / `ensembl_id` (declared `key_list=";"`, `multiset=True`): "1 of 1208
  rows differ; 'SYNTH0955;SYNTH0955B' vs 'SYNTH0955B;SYNTH0955'". `map_labels` maps each element but keeps the
  variant's order; for a multiset list the order is not part of the value (the base sorts by code point, so the
  order follows the labels). Change: when the Col has `multiset=True`, sort the mapped elements (code point) before
  joining, on both sides.
  (3) Variant X (`--with-suite-lists`): `run_options.json:*` DIFF "with_suite_lists: '<missing>' vs True". The
  variant gives the option by design, as D gives `--vehicle`; give option_record units whose option is
  `with_suite_lists` or `"*"` the status OPTION in variant X, as for `vehicle` in D (contract 5.6.3 table).
  (4) Inert modes (`test_inert.py --to tensor`, every mode): the only DIFF units are the `rows` units of files whose
  rows a flag chooses: the registry's `<flag>_record.parquet` files (one row per set position) and legacy
  `failed_wells.csv` (every column role flag). In inert mode the set positions change by design, so the row set of
  a file whose compared columns all have a flag role is a flag consequence: give that `rows` unit EXCLUDED_FLAG
  (counted as changed), not DIFF.
TEST: `python3 tests/test_invariance.py --to tensor --variants R,N,K`: no NOT_COMPARED for `genes.csv` or
  `wells_left_out` (EXCLUDED_LABEL counted instead), no DIFF for `genes.parquet:symbol` / `ensembl_id`; variant X
  no DIFF in `run_options.json`; `test_inert.py --to tensor`: no DIFF `rows` unit for flag record files and
  `failed_wells.csv`.
ANSWER:
