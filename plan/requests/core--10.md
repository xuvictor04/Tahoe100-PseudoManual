FROM: core
TARGET FILE: README.md (also docs/quick-start.md, docs/method.md, docs/DESIGN.md)
OWNER PACKAGE: docs
STATUS: applied in obj/docs
ROUND: 2
ITEM: C8.3 (another owner's file); contract 7.3 (core deletes `tools/port_from_old.py`, `tests/test_port.py`,
  `tahoemap/PORT_MANIFEST.tsv`, TESTS-25); review CORE-R8
CHANGE: core deleted `tools/port_from_old.py`, `tests/test_port.py` and `tahoemap/PORT_MANIFEST.tsv` in round 2; the
  docs still name them. Remove or replace these lines (`grep -n "test_port\|port_from_old\|PORT_MANIFEST"` on the
  e1e107c-era texts):
  - `README.md` 293 ("copied function by function by syntax tree (`tools/port_from_old.py`)"), 297 ("`tests/test_port.py`
    proves the ported code is the old code"), 308 (`python3 tests/test_port.py      # the port is verbatim` in the
    Testing block), 411 (the `tools/port_from_old.py` row of the file table);
  - `docs/quick-start.md` 267 (`tests\test_port.py` on Windows) and 281 (`test_port.py` needs git);
  - `docs/method.md` 398 (`tools/port_from_old.py`, manifest `tahoemap/PORT_MANIFEST.tsv`);
  - `docs/DESIGN.md` 71 (`tests/test_port.py`).
  The check that replaces the port test is `python3 tests/test_core_rules.py --only old_method_equivalence` (the
  e1e107c build and effects, extracted with `git archive e1e107c`, against this code on the seed-0 data; 10-core 10.2):
  the Testing block can name it in place of line 308, and the "What was carried over" section can say that the method
  is checked against e1e107c by that test rather than kept verbatim.
TEST: `grep -rn "test_port\|port_from_old\|PORT_MANIFEST" README.md docs/` returns nothing (or only text that says
  they were removed); `test_docs` passes.
ANSWER: applied. README.md, docs/quick-start.md, docs/method.md and docs/DESIGN.md were rewritten in round 4 and
  name none of the three removed files; `grep -rn "test_port\|port_from_old\|PORT_MANIFEST" README.md docs/`
  returns nothing, and `test_docs::no_deleted_names` now also refuses the three names in docs-owned files. The
  README Tests section and the method.md Provenance section name the replacement check
  `python3 tests/test_core_rules.py --only old_method_equivalence`. test_docs: 13 PASS.
