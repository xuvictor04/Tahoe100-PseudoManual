FROM: comparisons
TARGET FILE: README.md, docs/DESIGN.md, docs/method.md, docs/quick-start.md
OWNER PACKAGE: docs
STATUS: applied in amend-r5
ROUND: 5
ITEM: REVIEW-DATA-DOCS-199, -200, -201, -203, -296, -301, -303, -308, -353, -370
CHANGE: Replace the direction text with the paragraphs of docs/comparisons.md (40-comparisons section 7) or a short
  form of them: README.md:93 (stage row: comparisons), README.md:404 (package row: comparisons.py,
  comparisons_view.py; tahoemap/direction.py and direction_view.py stay importable until explorer-export deletes them
  in round 8), README.md:244 (the generated test row of tests/test_direction.py: the file is deleted, its 27 blocks are
  retired in tests/retire/comparisons.txt; tests/test_comparisons.py is the package's test) and README.md:385 (the
  docs/direction.md row: the file is deleted); docs/DESIGN.md:332-408 (the section, without 355-357's control lists,
  which move to the xref suite-list text), :390 (comparisons_view is the reader), :402-405 (the row format of
  40-comparisons 6.1); docs/method.md:292-327, :356-359, :388; docs/quick-start.md:134-144. Every page that shows a
  parameter prints the value from comparisons/info.json["parameters"]. Names: the response clip is RESP_Z_CLIP and the
  level-pair row-group size PAIR_ROW_GROUP_GENES (Param names are global; embed and tables register Z_CLIP and
  ROW_GROUP_GENES).
  The generated blocks change with the comparisons stage: on obj/comparisons test_docs::generated_current FAILs with
  25 blocks that differ from their regeneration (README.md gen:outputs, gen:stages, gen:flags-index, gen:stages
  suite-lists, gen:test-commands, gen:sizes, gen:layout; docs/DESIGN.md gen:stages, gen:flags-index, gen:stages
  suite-lists, gen:stages comparisons, gen:stages direction-modules): regenerate them
  (python3 tests/test_docs.py --regenerate) when comparisons lands.
TEST: test_docs on the fixture: generated_current PASS; no reference to docs/direction.md or tests/test_direction.py;
  the comparisons rows present; no BANNED_WORDS.
ANSWER: amend-r5: the e1e107c direction text the request names was already gone: the docs package (round 4) rewrote
  README.md, docs/DESIGN.md, docs/method.md and docs/quick-start.md for the converted suite, and the comparisons and
  xref lands regenerated their blocks (README gen:stages row 8 comparisons and the layout rows of comparisons.py,
  comparisons_view.py, direction.py / direction_view.py importable until explorer-data; DESIGN section 8 the
  comparisons row read through comparisons_view.py with no arrow, grade or sign word, gen:stages comparisons and
  direction-modules; method.md 2.8 with the generated parameter table, RESP_Z_CLIP and PAIR_ROW_GROUP_GENES; no
  docs/direction.md row). Left, done here: `python3 tests/test_docs.py --regenerate` after comparisons--4 rewrote
  tests/retire/blocks.tsv: README.md and docs/quick-start.md gen:test-commands lose the tests/test_direction.py row
  (checks.py 93 -> 77 blocks, test_fix_back.py 19 -> 15). test_docs: 18 PASS (generated_current PASS, 70 blocks;
  no_banned_words PASS); no reference to docs/direction.md or tests/test_direction.py in README.md or docs/.
