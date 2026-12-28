FROM: vault
TARGET FILE: tahoemap/surfaces.py
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r6
ROUND: 6
ITEM: R5 (ids of a row in its Flags column), brief 1 ("DO NOT HIDE INFO"; "rather alert"), review finding V-2 of
  plan/reviews/vault.md (P6 rows of the drug notes; G8 of the dossier and explorer)
CHANGE: (a) `_p6` (drug-dose similarity rows, used by the vault drug notes per dose, the dossier and the explorer)
  builds its Section without `_flag_column`: the registry ids at (dd, dd_b) are not shown. On the vault review's
  fixture, of 2,264 shown P6 rows: `dd_pair_same_tahoe_moa_fine` 633, `dd_pair_shared_tahoe_target` 163,
  `nb_touching_resembles` 15, `nb_touching_partner_doses_below` 13, `nb_touching_no_higher_dose_lower_below` 9, two
  more. Requested: the Flags column of the ids at the pair level (`dd`, `dd_b`) for the row (dd = the note's dd,
  dd_b = other_dd) in both orientations (dd, other_dd) and (other_dd, dd), joined with a stored `flag_ids` of
  embed/drug_similarity.parquet when the file has one. `_flag_column` matches a registry level by its key column
  names, so the lookup needs columns named `dd` and `dd_b` (the table's `dd` is dropped before display and
  `other_dd` is not a level key column): e.g. a helper `_pair_flag_column(sec, out, rows_a, rows_b, ("dd",
  "dd_b"))` that looks up both orientations and adds `Flags` as `_flag_column` does.
  (b) `_g8` (partners of a gene; dossier, explorer) calls `_flag_column(sec, out, ("col", "col_b"))`: the registry
  level of the gene pair flags is ("gene", "gene_b") with key columns ("col", "gene_b") (`flags.key_columns`), so no
  pair id is ever matched (`pair_within_bp`, `pair_same_strand_within_bp_cpm_ratio_ge`, `pair_string_score_ge`, ...
  are set at shown partner rows on the fixture, e.g. CASP1, HSPA1A, HSPA1B). Requested: the lookup at ("col",
  "gene_b") with gene_b = col_b, both orientations, as in (a). The vault does this for its own G8 (vault.pair_ids).
TEST: test_surfaces_rules: for every shown P6 row and G8 row of the fixture, the Flags cell (with the row's
  cross-reference ids) equals the stored ids plus the registry ids at (dd, dd_b) / (col, gene_b) in both
  orientations (as test_vault::row_flags does for the vault's own tables); the vault drug notes then show them
  (test_vault::row_flags can add P6 once this is applied).
ANSWER: applied in amend-r6 (the helper in surfaces, used by both readers of each section). tahoemap/surfaces.py:
  `_level_ids` (the registry lookup of `_flag_column`, by key arrays) and `_pair_flag_column(sec, out, a, b, level)`:
  Flags = the stored flag_ids joined with the registry ids at (a, b) and at (b, a) of the pair level; `_p6` (legacy:
  also reads a stored flag_ids) at ("dd", "dd_b") with the note's dd and other_dd, `_g8` at ("col", "gene_b") with
  the note's col and col_b. The converted readers of the fixture are in tahoemap/surface_parts/space.py: `p6` and `g8`
  call the same helper. tests/test_surfaces_rules.py `pair_flags`: every shown P6 row of every drug-dose and the G8
  rows of the tokens with a pair flag set (and the first 40 tokens): Flags = stored + registry ids in both
  orientations (flags.read_set): PASS (P6 2,830 rows, G8 1,375 rows, 1,036 ids on the dev fixture).
