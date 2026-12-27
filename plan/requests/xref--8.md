FROM: xref
TARGET FILE: tests/test_invariance.py (variant `K:options`: the `--exclude-plates` value given to the variant run)
OWNER PACKAGE: harness
STATUS: open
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
ANSWER:
