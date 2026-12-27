FROM: validate-genotype
TARGET FILE: tahoemap/surfaces.py
OWNER PACKAGE: surfaces-base
STATUS: open
ROUND: 6
ITEM: 70-surfaces 2.3, 2.4 (sections X10 of the drug-dose and of the line; FEASIBILITY-3)
CHANGE: the section id X10 serves two entities: `_xref_drug` calls `_run("X10", ..., out, dd, n)` and
  `line_sections` calls `_run("X10", ..., out, line, n)`, so the part's reader receives a key without its entity.
  Give the line section its own id (for example "X10L", with SECTION_STAGE and surface_parts/__init__.py PART_SECTIONS
  entries for validate-genotype) or pass the entity kind to the part reader. Until then
  tahoemap/surface_parts/validate_genotype.py tells the two calls apart by the calling function's name
  (inspect.stack: line_sections vs _xref_drug), which is fragile; the part changes to the new id when this is
  applied.
TEST: `python3 tests/test_validate_rules.py --only dossier_sections` and `python3 tests/test_surfaces_rules.py`.
ANSWER:
