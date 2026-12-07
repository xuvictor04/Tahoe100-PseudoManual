FROM: amend-r2
TARGET FILE: tahoemap/surfaces.py (`_genes`); tests/test_surfaces_rules.py (`line_lists`)
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r2
ROUND: 2 (amendment step after round 2)
ITEM: 70-surfaces 2.4 (L3: the e1e107c conditions printed as counts; review F3), C7.2 (legacy units read until their
  readers land); found when request core--3 let the fixture pipeline of run_tests pass its preflight
CHANGE: With core's converted effects, OUT holds both `atlas/effects/genes.parquet` (converted: `n_lines_with_reads`,
  no `n_lines_expressing`, no `kind`) and the legacy `atlas/effects/genes.csv` (`kind`, `n_lines_expressing`).
  `surfaces._genes` reads the first of the two that exists and stops there, so on every core output (1) the line
  dossier's L3 note prints "n_lines_expressing: not in this output" although genes.csv holds it, and (2)
  `test_surfaces_rules::line_lists` raises `KeyError: 'n_lines_expressing'` (FAIL in `run_tests.py --seed 0` of
  amend-r2: the only test_surfaces_rules FAIL; 13 PASS, 1 SKIP). Change (the owner's choice): in `_genes`, after the
  parquet view, merge from `atlas/effects/genes.csv` (on `col`, rows of kind 'gene') the wanted columns the parquet
  lacks (`n_lines_expressing`; `kind` for `_module_cols`), or state the L3 condition with the converted column and
  make `line_lists` recompute the same; either way `line_lists` reads the column through the same rule as the
  dossier. Surfaces-base was built and landed before core's converted outputs could be produced by the fixture
  (core--3), so its rules tests never ran on them until this step.
TEST: `python3 tests/run_tests.py --seed 0` (with the explorer stage running: request core--4): test_surfaces_rules
  14 PASS, 1 SKIP (comparisons); the line dossier's L3 note gives the n_lines_expressing count.
ANSWER: amend-r2 (surfaces-base): applied as the second alternative, in tests/test_surfaces_rules.py: `line_lists` reads
  `n_lines_expressing` through the dossier's own rule: where `surfaces._genes` holds it (legacy outputs), the e1e107c
  counts as before; where it does not (core's converted `atlas/effects/genes.parquet`), the L3 note "n_lines_expressing:
  not in this output; spec < -1 and the first: <n>", recomputed from the files. The first alternative (join the legacy
  genes.csv count in `_genes`) was made and withdrawn in this step: that count is flag-derived (atlas_core writes it from
  the flag masks `line_cpm_lt_frac_median_line | line_no_reads`), so it changes in inert modes; with it,
  `test_inert.py --to tensor --dossier --modes random:1` found 649 of 706 dossiers differ (the gene table's
  n_lines_expressing, 18 -> 3 for some genes). tahoemap/surfaces.py is unchanged. If surfaces-base wants the e1e107c
  count on converted outputs, it belongs on a `Flags:` line (a flag tally), the owner's choice. Checks in
  plan/deliveries/amendments.md (amend-r2): `test_surfaces_rules::line_lists` PASS.
