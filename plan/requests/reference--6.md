FROM: reference
TARGET FILE: tests/test_surfaces_rules.py (`legacy_and_converted`)
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r3
ROUND: 3
ITEM: contract 6.2 (a surface part is used once its module exists, its package has landed and the output's stage is
  converted); 50-reference-xref 8.7 (`tahoemap/surface_parts/reference.py`, section X1), FEASIBILITY-3
CHANGE: `legacy_and_converted` requires every section of the fixture dossier to come from a legacy reader
  (`src == {"legacy"} and not conv_sids`). That held in round 2, when no surface part existed. From round 3 the
  reference part serves X1: on the seed-0 fixture run (reference converted, VERSION 4, its schema part present)
  `surfaces.source(out, "X1")` is "converted" and the section is built by `surface_parts.reference.section_x1`, as
  contract 6.2 says. Measured: `run_tests.py --seed 0` on obj/reference: FAIL "fixture: sources ['converted',
  'legacy'] (18 sections)", every other part of the check true. Change: the fixture condition expects, for each
  section, `surfaces.source(out, sid) == "converted"` exactly when `surface_parts.section(sid)` returns a reader
  (the part module exists and its package has landed), and "legacy" for the others; the toy-part cases (a) to (c)
  stay as they are. The same holds for the tables part (G3 and the other tables sections) when tables lands.
TEST: `python3 tests/run_tests.py --seed 0` on a tree with the reference part: `test_surfaces_rules::
  legacy_and_converted` PASS with "fixture: sources ['converted', 'legacy']" and X1 among the converted sections.
ANSWER: `tests/test_surfaces_rules.py` `legacy_and_converted` (together with tables--3): on the fixture every
  section must come from the part of its package exactly when `surfaces.source(out, sid)` is "converted" and
  `surface_parts.section(sid)` returns a reader (an absent input: legacy), else from its legacy reader; the toy-part
  cases (b) and (c) unchanged. On the seed-0 fixture: PASS, "fixture: sources ['converted', 'legacy'] (18 sections),
  converted ['G2', 'G3', 'G4', 'G5', 'G6', 'X1'], 0 sections against source() and the landed parts".
