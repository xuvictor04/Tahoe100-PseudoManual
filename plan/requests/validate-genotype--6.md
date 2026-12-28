FROM: validate-genotype
TARGET FILE: tahoemap/surfaces.py
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r6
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
ANSWER: applied in amend-r6 (first alternative). The line section has its own id X10L:
  tahoemap/surfaces.py SECTION_STAGE["X10L"] = "validate", line_sections calls _run("X10L", ...), the module
  docstring table; tahoemap/surface_parts/__init__.py SERVED validate-genotype adds X10L;
  tahoemap/surface_parts/validate_genotype.py: `section_x10l` (organ_groups rows of the line's organ) and
  `section_x10` (organ_dd rows of a drug-dose only), SECTIONS["X10L"]; the inspect.stack test `_called_for_line`
  and the `inspect` import deleted. tahoemap/vault.py (its line notes call the section directly; with X10 they got
  the drug-dose reading of a line key: the stack walk never met `line_sections`): "X10L";
  tahoemap/schema_parts/vault.py the line note's description; plan/spec/70-surfaces.md 2.4 and 3.2 and the copies
  in plan/spec/read/*.md name X10L. tests/test_validate_rules.py `dossier_sections`: X10L equals the organ_groups
  rows of the line's organ, line_sections gives X10L (not X10) for a line, X10 has sid X10.
