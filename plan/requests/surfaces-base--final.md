FROM: surfaces-base
TARGET FILE: tahoemap/surfaces.py; tahoemap/surface_parts/__init__.py; tests/test_surfaces_rules.py
OWNER PACKAGE: surfaces-base
STATUS: open
ROUND: 2
ITEM: REVIEW-DATA-DOCS-380 (70-surfaces 1.2, 12.3)
CHANGE: In the round-9 amendment step, after tables--final, space--final, reference--final and
  validate-genotype--final are applied (every surface part of 1.2 exists and its package has landed): delete the
  legacy readers of tahoemap/surfaces.py (the legacy column of the 1.2 table: the bodies of _g2 .. _g10, _d1, _d2,
  _p3 .. _p7, _l1 .. _l7, _x1, _x5 and their legacy-only helpers: the atlas/effects CSV fallbacks of _genes, _dds,
  _drugs, _lines, the tables/drug_effects merge of _gene_dd_side, the legacy-only q columns q_up / q_down of
  _DD_ARRAYS, the legacy notes "this output has no of_n column", "legacy: no member_order column"),
  `surfaces.source` and STAGE_PACKAGE / SECTION_STAGE; `surfaces._run` then calls the part's reader only (a section
  whose part is absent is a FAIL, not a fallback). The X-section placeholders "validate not converted" go with
  validate-genotype's part.
TEST: `python3 tests/test_surfaces_rules.py` with `legacy_and_converted` reduced to the converted path (every
  section of 2.2-2.4 served by a part); `python3 tests/run_tests.py --seed 0` no FAIL;
  `tests/test_invariance.py --dossier` on every variant.
ANSWER:
