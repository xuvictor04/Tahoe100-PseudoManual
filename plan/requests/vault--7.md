FROM: vault
TARGET FILE: tahoemap/surfaces.py
OWNER PACKAGE: surfaces-base
STATUS: applied in amend-r6
ROUND: 6
ITEM: D1 (every corrected value with its uncorrected twin, "beside each corrected one"), R9 (twin in the next column),
  VAULT-107, -135; review finding V-1 of plan/reviews/vault.md ("in every section of every note")
CHANGE: sections the surfaces builders make for the vault's drug and line notes (and the dossier and explorer) show
  corrected values whose FileSpecs declare twins without them. Found by `test_vault::twins_surfaces` on the fixture
  (every drug and line note; the FileSpec twins, role twin or a twin_of):
  - P4 / P5 (`_p4`, `_p5`, `_DLR_COLS`; tables/drug_line_response.parquet), 283 dose sections each: `n_up` without
    `n_up_unscaled`, `n_down` without `n_down_unscaled`, `rel_log2` without `rel_log2_unscaled`, `sel_z` without
    `sel_z_unscaled`, `log2_rel_abundance` without `log2_rel_abundance_uncorrected`, `abundance_z` without
    `abundance_z_uncorrected`, `response_strength` without `response_strength_uncorrected`, `response_r` without
    `response_r_uncorrected` (and `n_genes` without `n_genes_unscaled`);
  - L4 / L5 (`_l45`; the same file), 18 line notes each: `sel_z`, `abundance_z`, `log2_rel_abundance`,
    `response_strength` (and `n_genes`) without their twins;
  - L6 (`_l6`; tables/drug_line_top.parquet): `lfc` without `lfc_W0`, `pooled_z` without `pooled_z_unscaled` (and
    `pooled_lfc` / `pooled_lfc_W0`, `n_cells_passing` / `_unscaled` if shown);
  - the drug row (`_d1` / tables/drugs.parquet), 95 drug notes: `max_called` without `max_called_unscaled`,
    `n_doses_active` without `n_doses_active_unscaled`, `lowest_active_dose_index` without
    `lowest_active_dose_index_unscaled`.
  Requested: each of these sections reads the declared twins with the values (`want` lists) and shows each twin in
  the column after its value (R9), as the vault does for G3-G6 (vault.G34_COLS, G5_COLS, G6_COLS).
TEST: `python3 tests/test_vault.py --only twins_surfaces` PASS on the fixture (every drug and line note table: each
  shown value with declared twins followed by them); test_surfaces_rules: the same over the dossier kinds.
ANSWER: applied in amend-r6 (same effect, one helper). tahoemap/surfaces.py `with_twins(columns, rel, out)`:
  each column followed by the twins its FileSpec declares (twin_of, FileSpec order; with out only twins the file
  holds). Used by the legacy readers `_d1`, `_p4`, `_p5` (the columns read in that order), `_l45`, `_l6`, and by the
  converted readers of tahoemap/surface_parts/tables.py: `_dlr_rows` (P4, P5), `_l45` (L4, L5), `l6`, `d1`, `g5`,
  `g6`, `_g34`. tests/test_surfaces_rules.py `twins_all_kinds` (the first 30 planted keys of each kind, every
  non-xref section: each value with twins every FileSpec holding it declares is followed by them): PASS (81 dossiers,
  667 sections, 2,523 values). test_vault::twins_surfaces on the dev fixture: see amendments.md.
