FROM: surfaces-base
TARGET FILE: tests/test_invariance.py; tests/test_inert.py
OWNER PACKAGE: harness
STATUS: open
ROUND: 2
ITEM: 70-surfaces 8.2 (acceptance rows "surfaces-base invariance" and "surfaces-base inert"); 80-harness-docs 13.2
  (request surfaces-base--1 as applied in round 1)
CHANGE: 1. tests/test_invariance.py `_name(pl, "gene", ident)` returns `[pl.symbol(ident)]` with `ident` the base
  token id (an int: `planted_entities` reads `entities[*].genes` as token ids), so `surface_commands` builds argv
  `["dossier", "gene", 10]` and `_console` raises `TypeError: expected str, bytes or os.PathLike object, not int`
  (subprocess) for every gene under `--dossier --force-run` (and `--lookups`): 649 of the 706 planted dossier
  commands of seed 0. Name a gene by its symbol in that folder: the index of the token through
  `pl.index("gene", ident)` and the symbol of that row of the folder's key table (legacy: atlas/effects/genes.csv),
  or pass the token id as text (`str(pl.token(ident))`; `surfaces.resolve` accepts a token id after label and
  symbol). 2. tests/test_inert.py has no `--dossier` mode, so the inert acceptance of the dossier (the texts of every
  planted entity in modes blank, random:1, extreme, min_cells compared with mode "inert", Flags columns and `Flags:`
  lines cut; `Vehicle:` line by design in min_cells) cannot run. Add `--dossier` (and `--lookups` for the lookups
  package) to test_inert with the surface_compare of test_invariance (mode "inert", variant = the mode, the base
  texts cached), blocks `test_inert::dossier:<mode>`; SKIP with the reason while no flag unit exists.
TEST: `TAHOEMAP_TEST_MEMORY_GB=6 python3 tests/test_invariance.py --dossier --variants R --force-run` runs every
  planted dossier command (no TypeError) and reports block dossier:R; `python3 tests/test_inert.py --dossier --modes
  random:1 --force-run` reports block dossier:random:1.
ANSWER:
