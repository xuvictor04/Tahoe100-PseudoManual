FROM: surfaces-base
TARGET FILE: tests/test_invariance.py; tests/test_inert.py
OWNER PACKAGE: harness
STATUS: applied in amend-r2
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
ANSWER: amend-r2 (harness): applied. (1) tests/test_invariance.py: a planted gene (ident = base token id) is named in each
  folder by its token id as text (`str(pl.token(ident))`; `surfaces.resolve` accepts a token id, unique where a symbol
  may not be) for the dossier and `similar` commands, and by its symbol in that folder's key table (new `_gene_symbol`:
  the first ';'-joined symbol of the token's row, legacy atlas/effects/genes.csv; the token id when the row has none)
  for the look-ups, `pair` and `signature`. (2) tests/test_inert.py: `--dossier` and `--lookups` with the
  surface_compare of test_invariance in mode "inert" (`surface_compare_inert`: variant = the mode, the base texts cached
  once per run), blocks `test_inert::dossier:<mode>` / `lookups:<mode>`; SKIP with the reason when the mode changes no
  flag unit, FAIL when the base run failed. Two fixes of tests/compare_outputs.py found by the TEST: `numbers_equal`
  raised OverflowError on the digits of a hex digest read as e-notation (`data_digest` "...9e4083..." -> 10.0 ** 4083);
  such tokens now compare as text. In inert mode the cut of `Flags:` lines left a placeholder line, so a `Flags:`
  paragraph present only in the mode's text shifted every later line (705 of 706 dossiers differed); new
  `_drop_cut_lines` drops the lines a cut empties and collapses blank-line runs (equal texts stay equal).
  TEST, seed 0, `--to tensor`: `test_invariance.py --dossier --variants R --force-run`: all 706 planted dossier
  commands ran (649 genes), no TypeError; variant R PASS; block dossier:R FAIL: 18 differ, every one a line dossier, and
  only in the `cellosaurus_id` column and the `Cellosaurus:` link line (the variant's random line ids fail the
  Cellosaurus id pattern of surfaces): request amend-r2--2 to surfaces-base. `test_inert.py --dossier --modes random:1
  --force-run`: mode random:1 PASS (flag units changed 90); block dossier:random:1 PASS: 706 commands, 0 differ.
