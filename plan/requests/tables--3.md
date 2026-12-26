FROM: tables
TARGET FILE: tests/test_surfaces_rules.py (`legacy_and_converted`)
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r3
ROUND: 3
ITEM: 70-surfaces 1.2 and 8 (`legacy_and_converted`: "on the round-2 fixture the legacy readers run"; `source()`
  returns the converted reader when the stage's stamp carries the contract key and its package has landed); 20-tables
  11 (the tables surface part serves G2-G6, D1-D2, P4-P5, P7, L1-L6)
CHANGE: With tables landed, `python3 tests/run_tests.py --seed 0` reports `test_surfaces_rules::legacy_and_converted`
  FAIL: "fixture: sources ['converted', 'legacy'] (18 sections); toy part landed with the e1e107c tables stamp: G3
  source converted, rows equal to the legacy reader False; with a converted stamp: G3 source converted, rows [1, 2,
  3], titles equal True, q text True, flag id shown True; source() rule over 9 stages: 0 problems []". The check was
  written for the round-2 fixture, whose tables stage was the e1e107c one; from round 3 on the fixture's tables stamp
  is the converted one (version 8, contract 2.0.0), so (1) `src == {"legacy"}` and `not conv_sids` no longer hold
  (the tables sections are rightly served by the tables part), and (2) case (a) copies the OUT's own tables stamp
  (`tstamp = old_stamp(out, "tables")`), which is now a converted stamp, so `source()` correctly answers "converted"
  and `legacy_kept` compares the part's G3 with the fixture's (also converted) G3 instead of the legacy reader.
  Change: (1) expect, per section, the source that `surfaces.source` gives for the section's stage on this OUT (legacy
  for stages whose package has not landed or whose stamp has no contract key, converted otherwise), instead of the
  fixed {"legacy"}; (2) in case (a) force an e1e107c stamp for tables (`dict(tstamp, version=E1E107C_VERSION["tables"],
  contract=common.CONTRACT)` through `common.read_stamp`) both for the reference sections `legacy` and for
  `part_legacy`, so that the legacy reader is compared with the legacy reader. The converted-path cases (b) and (c)
  already pass and need no change.
TEST: `python3 tests/test_surfaces_rules.py --only legacy_and_converted` on the run_tests fixture with tables landed
  (and on a round-2 fixture): PASS.
ANSWER: `tests/test_surfaces_rules.py` `legacy_and_converted` (with reference--6): (1) the per-section source
  expected from `surfaces.source` and the landed parts instead of the fixed {"legacy"}; (2) the reference sections
  `legacy` and case (a) `part_legacy` are built with an e1e107c tables stamp (`dict(tstamp,
  version=E1E107C_VERSION["tables"], contract=common.CONTRACT)` through `common.read_stamp`), so the legacy reader
  is compared with the legacy reader; cases (b), (c) unchanged; the real tables part module is put back after the
  toy part. Seed-0 fixture (tables landed): PASS, "toy part landed with an e1e107c tables stamp: G3 source legacy,
  rows equal to the legacy reader True".
