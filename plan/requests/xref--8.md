FROM: xref
TARGET FILE: tests/test_invariance.py (variant `K:options`: the `--exclude-plates` value given to the variant run)
OWNER PACKAGE: harness
STATUS: applied in amend-r5
ROUND: 5
ITEM: contract 5.7 (K:options: "as K", options `--with-suite-lists --with-tahoe-de --exclude-plates <label of plate
  index 0>` on both sides; "SAME except RULE (every stage, xref and surfaces included)"), OBJECTIVITY-5
CHANGE: `run` computes `plate0 = _plate0(data)` from the base data and passes the same `opts` to the option base and
  to the variant. In K the plate labels are permuted, so in the variant data that label names another plate: the
  two runs exclude different plates. Measured: `test_invariance.py --to xref --variants K:options` (seed 0, the
  fixture with the xref plants, obj/xref a1e18c6a): FAIL, DIFF 125: `atlas/effects/complete.json` and
  `atlas/effects/info.json` `exclude_plates.0` 'plate1' vs 'plate3' (the variant's label mapped back), 89 units of
  `atlas/effects/` (exclude_plates/DD_*.npy, drugdoses, wells, plates, vps ...), tables/plates and wells flags, and
  downstream xref counts (`stages/xref.json` rows of drug_target_members 265 vs 318). Change: give the variant run
  the variant's label of the same plate (the K relabel map applied to the base's plate-index-0 label), so both runs
  exclude one plate; the option base unchanged.
TEST: `python3 tests/test_invariance.py --to xref --variants K:options`: no DIFF in `atlas/effects/`; the remaining
  units SAME or RULE (with requests xref--4 and xref--5 applied).
ANSWER: amend-r5: (1) as requested: tests/test_invariance.py `variant_options(opts, relabel)`, called by `run_variant`
  for every variant: the value of `--exclude-plates` (comma-separated labels) is mapped through the variant's relabel
  map (`maps.plate.plate_label`), so in K:options the variant excludes the plate the option base excludes; the option
  base and every variant without a plate map are unchanged. Measured after it: no DIFF in `atlas/effects/`, but DIFF 4
  left: the plate label itself in `run_options.json` and `stages/effects.json` (options.exclude_plates,
  info.exclude_plates.0: 'plate1' vs 'plate4', the same plate) and `stages/xref.json`
  info.rows.crossref/drug_target_members 272 vs 325 (the table's rows are RULE: the suite-list classes follow the drug
  names). (2) so that the TEST holds, tests/compare_outputs.py: `_plate_option_value` maps the plate labels of
  `--exclude-plates` (and its legacy alias) in option records and stage records variant -> base when the variant has a
  plate map; `_rows_follow`: a stamp's differing `info.rows.<file>` counts take the status of that file's rows unit
  when it is RULE or XREF_LABEL (the stamps are compared after the stage's files); control 37 of test_harness (15
  cases; without the plate mapping 3 wrong, without the row rule 2 wrong); docs/testing.md states the three amend-r5
  rules. Check: plan/deliveries/amendments.md, amend-r5.
