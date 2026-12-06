# Audit, group 'tables': tahoemap/tables.py and tahoemap/mechanisms.py

Base: branch `finalized`, commit e1e107c (pre-plan code). Files read completely, line by line:
`tahoemap/tables.py` (2,746 lines, stage `tables`, VERSION 7) and `tahoemap/mechanisms.py` (570 lines, library used
by `reference`, `tables` and later stages). Helpers they call were read where a computation depends on them
(`common.py` flag constants and file helpers, `atlas_core.gene_flags` / `dose_shape` / `NOISE_RNA_RE`,
`tlib.salt_base` / `NOISY_PLATE` / `UNRELIABLE_PLATES`, `tensor.AMB_FRAC` / `measured_mask`,
`tahoemap/data/drug_classes.json`).

Real size used for every size statement (brief section 2): G = 62,713 gene tokens (gK = gene columns), Dn = 1,132
drug-dose rows, L = 50 lines, 14 plates x 96 wells = 1,344 wells. One float32 drug-dose x gene array = 62,713 x 1,132 x
4 B = 284 MB; one bool array = 71 MB; one per-line tensor (genes x drug-doses x lines) = 7.10 GB in float16, 14.2 GB in
float32.

Neither file uses a random number generator: every output is deterministic for a given input order. Where the input
order is a label order (gene column order of `atlas/effects/genes.csv`, drug-dose row order of `drugdose.csv`, which the
atlas sorts by drug name, line order of `lines.csv`, plate order of `plates.csv`), the items below say so.

---

# Part 1. Analysis inventory

Notation: `DD_x` = `atlas/effects/DD_x.npy` (drug-doses x columns; only the first gK gene columns are read), `DDL_x` =
`tensor/DDL_x.npy` (genes x drug-doses x lines). d = drug-dose row, g = gene column, l = line index, w = well row.
"Flags of record" = the drug-dose flag string after the tables stage's additions (TI-07). Constants are given with
their values; `LFC_MIN = log2(1.2) = 0.263034`, `STRONG_LFC = log2(1.5) = 0.584963`, `Q_CUT = 0.10`.

## A. tahoemap/tables.py

### TI-01 Inputs and index vectors (`_run`, tables.py:1450-1500)
- Inputs: `read_effects_index(atlas/effects)` -> genes.csv, wells.csv, drugdose.csv, lines.csv, plates.csv,
  info.json; `atlas/file_index.json` (`_file_index`, 1368-1376); `tensor/DDL_z.npy`, `tensor/DDL_lfc.npy` (memory
  maps, shape checked (gK, Dn, L), else SystemExit); `atlas/effects/line_cpm.npy`, `expr_mask.npy` (memory maps);
  `tensor/line_measured.npy` (L x gK bool) or, when missing, `tensor.measured_mask(expr, line_cpm, pooled_cpm)`.
- gK = number of genes.csv rows with kind == 'gene' (gene columns precede module columns, atlas_core.py:1171).
- `symbol` = genes.csv symbol, '' replaced by label; `line_name` = lines.csv cell_name, '' replaced by cell_line_id.
- `drug_grid(dd_drug, dd_conc)` (923-935): drugs in first-seen order of drugdose.csv; each drug's rows sorted by
  ascending conc (stable); grid drugs x doses (-1 = none).
- `salt` = `tlib.salt_base(drug)` (regex `\s*\((?:[^()]|\([^()]*\))*\)\s*$` removed); `comp_of_dd` = index of the
  salt_base in first-seen order.
- `noise` = `atlas_core.NOISE_RNA_RE.match(symbol)` (prefixes 7SK, RN7SK, RNU, SNOR, SCARNA, MT-, MTND, MTCO, MTATP,
  MTCY, RP[LS]\d+[A-Z]*P\d, H1-\d, H[2-4]C\d, H2[AB]C\d, ENSG).
- `classes = mechanisms.classes_by_drug(out)` (reads reference/ or computes the constant-only classes, MI-09).
- `unreliable` = info.json unreliable_plates (atlas default list `tlib.UNRELIABLE_PLATES = ("plate13",)`).

### TI-02 Pooled values and significance calls (tables.py:1503-1507)
- Inputs: `DD_lfc`, `DD_z`, `DD_qup`, `DD_qdn` (float32, Dn x gK, loaded whole by `_load_pooled`, 956-958).
- `sig_up[d,g] = DD_qup < 0.10 and DD_lfc >= LFC_MIN`; `sig_dn[d,g] = DD_qdn < 0.10 and DD_lfc <= -LFC_MIN`.
- Used by: genes n_dd_up / n_dd_down, the neighbour rule, top_up / top_down, drugdose_signatures.gmt, the
  cell-cycle summary, signature_r_between_doses gene set.

### TI-03 Per-(drug-dose, gene) flag inputs (`_flag_parts` 961-974, `_dd_gene_scale` 1236-1256)
- poseff = `DD_poseff` (zeros when the file is missing); posunc = `DD_posunc` (False when missing).
- pscale[d,g] = (1 / nw_d) * sum over used wells w of d of F[gid_w, g], F = `plate_scale_gene.npy` (groups x genes),
  F row = 1 for wells with plate_scale_group_id < 0; without the file: wells.csv plate_scale repeated over genes;
  nw_d = 0 -> 1.0. Used wells: wells.csv used_in_drugdose and drugdose_row >= 0. Sparse (Dn x N) averaging matrix.
- Flag thresholds read in `flag_strings` through `atlas_core.gene_flags`: 'noisy plate (z scaled)' when pscale >
  `PLATE_SCALE_FLAG` = `tlib.NOISY_PLATE` = 1.2; 'position correction uncertain' when posunc; 'position effect
  removed' when |poseff| > 0.2.

### TI-04 Cell-cycle slopes, share and rule (`cell_cycle_share` 323-405, `cc_rule` 309-320, `cc_cleared` 299-306, `cc_pct` 893-897, `_module_cols` 847-863, `_cc_summary` 866-890)
- Inputs: DD_lfc; S = drugdose.csv `S_PHASE_lfc`, G = drugdose.csv `G2M_PHASE_lfc` (the atlas module columns: sums of
  the Tirosh 2016 S / G2M gene lists `tlib.S_GENES` / `tlib.G2M_GENES` matched by symbol, atlas_core.py:640-641); the
  ATLAS flags (not the flags of record); posunc.
- cc[d] = 'cell-cycle shift' is a token of the atlas flags.
- Fit rows: fit[d] = (tokens of d intersect ARTIFACT_FLAGS) is a subset of {'cell-cycle shift'} and S_d, G_d finite.
  nf = number of fit rows; nothing is computed when nf < CC_MIN_FIT (20) or no cc row.
- Per gene (chunks of 4,096 genes): X = [1, S, G] over the fit rows; ok = finite lfc and not posunc; W = ok.
  Pass 1 (OLS): B = (X'WX + 1e-9 I)^-1 X'Wy. Residuals R = y - XB; sc = 1.4826 x median over ok rows of |R| (1 when
  not finite or 0). Pass 2: W = ok x min(1, CC_HUBER x sc / max(|R|, 1e-12)), CC_HUBER = 2.5; B solved again (one
  Huber reweighting). B = NaN for genes with n_ok < CC_MIN_FIT (20). bS = B[1], bG = B[2] (float32; genes.parquet
  cc_slope_S, cc_slope_G2M).
- Prediction at every cc row with finite S, G: pred[d,g] = S_d bS_g + G_d bG_g. Leave-one-out for a cc row that is a
  fit row with weight w > 0: A1 = A - w x_k x_k', r1 = rhs - w y_k x_k (Huber weights of the full fit kept),
  B1 = A1^-1 r1, pred = S_d B1[1] + G_d B1[2]; NaN when n_ok minus this row < 20.
- `cc_rule`: same = sign(pred) == sign(lfc) and lfc != 0; share = min(|pred| / |lfc|, 1) when same, else 0; NaN when
  lfc or pred is not finite. `cc_cleared(lfc, share, safety=CC_SAFETY)`: finite(share) and CC_SAFETY x share <
  CC_SHARE_MAX and |lfc| x (1 - CC_SAFETY x share) >= LFC_MIN, with CC_SAFETY = 2.0, CC_SHARE_MAX = 0.5.
- `cc_pct` = round(100 x share) where cleared, else -1 (feeds the flag text 'cell-cycle shift (explains ~N% here)').
- Outputs: share (Dn x gK float32; NaN outside cc rows), cleared (bool), bS, bG, nf; drug_effects / drug_line_top
  `cc_share`, line_effects `best_*_cc_share_all`, genes `cc_slope_S`, `cc_slope_G2M`; `clean` (TI-08).
- `_cc_summary` (info.json `cell_cycle_rule`): flag, gene_level_text, safety_factor, share_max, lfc_floor, modules,
  drugdoses_flagged = sum cc, drugdoses_cc_only = drug-doses whose atlas artifact tokens are exactly
  {'cell-cycle shift'}, drugdoses_fitted = nf, genes_with_slopes, significant_at_cc_only (sig_up | sig_dn at cc_only
  rows), cleared_at_cc_only, cleared_at_cc_only_x1 (the same rule with safety 1), significant_at_flagged,
  cleared_at_flagged; module_genes per S_PHASE / G2M_PHASE (gene columns from `atlas/effects/modules.json` token
  lists mapped through genes.csv token): genes, significant_at_cc, cleared, median_slope_S, median_slope_G2M.

### TI-05 Neighbouring-well rule (`neighbour_wells` 617-844 with `well_pairs` 435-482, `well_rc` 417-422, `_orient` 425-432, `same_mechanism` 490-506, `_target_set` 485-487, `nb_gene_mask` 528-542, `parse_partners` 509-525, `nb_alert` 573-614, `_chance_text` 562-570)
- Wells used: is_dmso False, used_in_drugdose True, drugdose_row >= 0, unreliable_plate False, well name parsed as
  row letter A-H plus column digits (`well_rc`). Per plate (plates in plates.csv order, then by name length and name):
  every ordered pair (x, y) of wells with different drug-dose rows and different salt_base. dr, dc = row and column
  distance; cheb = max(dr, dc); orient = 4 '3+ apart' (max >= 3), 3 'two apart' (max = 2), 0 'side by side' (dr = 0),
  1 'above/below' (dc = 0), 2 'diagonal'. Per drug-dose pair (a, b) the row with the smallest (cheb, orient, plate
  index) is kept; places = every touching placement 'plate10 F1 next to G1'; plates = their plates.
- sig3 = sig_up - sig_dn as int8 with noise-RNA columns set to 0 (tables.py:1510-1511); zz = DD_z with NaN -> 0;
  s3 = sign(zz) where |zz| >= NB_Z (3.0), else 0; nsig[d] = number of g with sig3 != 0.
- For every drug-dose b with nsig >= NB_MIN_SIG (30): top_b = its NB_TOPK (30) significant genes with the largest
  |zz| (stable argsort, ties by gene column), ntop[b] = |top_b|. SH[a, b] = number of a's significant genes that b
  moves the same way at |z| >= 3 (float32 matrix product); TM[a, b] = number of top_b genes that a moves the same way
  at |z| >= 3.
- Judged pairs: nsig[a] >= 30 and nsig[b] >= nsig[a] and ntop[b] >= 10 (literal). shared = SH[a, b]; share J =
  shared / nsig[a]; top_share T = TM[a, b] / ntop[b]; resembles = shared >= NB_MIN_SHARED (10) and J >= NB_SHARE
  (0.5) and T >= NB_TOP_SHARE (0.3).
- usable[d] = 'unreliable plate only' (T_UNREL) is not an atlas flag token of d; top_dose[d] = conc_d >= max conc of
  the drug's usable rows (and d itself).
- For each resembling pair: sh = a's significant genes moved the same way by b; share(y) = mean over sh of
  [s3[y] == sig3[a]]. a's other usable doses (conc differs): hi (higher conc) and lo (lower). comp = hi if any, else
  lo. r_other = max share(y) over comp (0 if none); r_own = max share(y) over b's other usable doses (0 if none).
  If r_other < NB_OTHER (0.2): tier 'artifact' when hi exists; else 'same mechanism' when `same_mechanism` finds a
  match (Tahoe moa_fine equal and not '' / 'unclear' / 'nan' / 'none'; else a common Tahoe target after splitting on
  ',' and ';' and upper-casing; else a common class of `classes`); else, when lo exists, top = the NB_DOSE_TOPK (10)
  genes of sh with the largest |zz[a]| and dose_k = max over lo of the number of top genes with s3[y] == sig3[a]
  (first maximum in ascending conc); 'dose response' when dose_k >= NB_DOSE_MIN (3), else 'top dose'.
  partner_tier = r_own < 0.2 and tier != 'dose response'.
- Per drug-dose records: touching pairs (cheb == 1) with a tier give the judged drug-dose a record (role 'judged') and,
  when partner_tier, the partner one (role 'partner', statistics SH[b, a], TM[b, a] / ntop[a]). Records sorted by
  (NB_TIERS index, -J, partner row); the first is the main record (tier, partner_dd, partner 'drug dose µM', where,
  shared, share, top_share, other_share, partner_own_share); partners = every partner, main first.
- mask = `nb_gene_mask(DD_z, partners, NB_GENE_Z = 2.0)`: gene g of drug-dose d is marked when sign(z[d,g]) != 0 and
  some partner p has sign(z[p,g]) == sign(z[d,g]) and |z[p,g]| >= 2.0. genes[d] = row count of mask when the main
  tier is 'artifact' or 'top dose', else 0.
- Chance rate: near = cheb == 1, far = orient == 4; passing[t] = number of near pairs with tier t; expected[t] =
  round(far pairs with tier t / n_far x n_near, 2) (None without far pairs).
- Orientation table: per orient index: judged, resembling, share = resembling / judged, x_far_share = share / share
  of resembling far pairs.
- `nb_alert`: per drug-dose one sentence from per-tier templates (percentages rounded), plus 'It is also like k other
  neighbouring wells: ...' for further partners; the top-dose template appends the chance text (`_chance_text`).
- Outputs: drugdoses.parquet nb_tier, nb_partner_dd, nb_partner, nb_where, nb_partners, nb_n_sig, nb_shared, nb_share,
  nb_top_share, nb_other_doses_share, nb_partner_own_share, nb_genes, nb_alert; the flags of record (TI-07); the
  gene-level token reading (TI-08); info.json neighbour_rule (constants, pairs_judged, pairs_passing, drugdoses per
  tier, expected_passes, expected_passes_rule, far_pairs_judged, orientation, tier_drugdoses). The judged-pair table
  (`res["pairs"]`) is returned but not written.

### TI-06 Translation-inhibitor caveat (`translation_members` 977-986, `_not_members_tl` 1160-1166, tables.py:1515-1516)
- members = drugs with a class whose `drug_classes.json` effect is 'translation' (class TRANSLATION_ELONGATION),
  from `mechanisms.classes_by_drug`. tl_dd[d] = drug of d is a member.
- Outputs: token 'translation inhibitor' (TL_DD) in the flags of record; per gene 'rise under a translation
  inhibitor' (TL_RISE) where the item's lfc > 0, token removed where lfc <= 0 (TI-08); info.json
  translation_inhibitors (class_effect, members, drugdoses, drug_effects_rows_rise = drug_effects rows of member
  drug-doses whose flags read TL_RISE, class_text, not_members from drug_classes.json not_members of the translation
  classes).

### TI-07 Flags of record (`flags_of_record` 989-1001, `dd_flags_of_record` 1018-1026, `_tables_v5` 1004-1015, `gene_flag_inputs` 1029-1056)
- flags of record[d] = atlas flag tokens of drugdose.csv (verbatim), then 'like a neighbouring well' (NB_FLAG) when
  the tier is 'artifact' or 'like a neighbouring well (top dose)' (NB_TOP) when 'top dose', then 'translation
  inhibitor' when tl_dd; '; '-joined. Written to drugdoses.parquet flags (atlas_flags keeps the atlas string).
- `dd_flags_of_record(out)`: for later stages: tables/drugdoses.parquet flags when the tables stamp version >= 5 and
  the row count equals drugdose.csv's; else drugdose.csv flags.
- `gene_flag_inputs(out, lfc)`: recomputes every input of `flag_strings` for a finished run (dd_flags, posunc,
  poseff, pscale, cc_share, cc_cleared, nb = nb_gene_mask over drugdoses.parquet nb_partners and DD_z, rise =
  DD_lfc > 0, cc_dd, gK).

### TI-08 Gene-level flag strings and `clean` (`flag_strings` 252-296; clean matrix tables.py:1518-1526; consistency check 1689, 1811, 1834, 1842-1844)
- Per (d, g) item: `atlas_core.gene_flags(base[d], posunc, poseff, pscale)` inserts 'noisy plate (z scaled)' when
  pscale > 1.2 (before the first of 'unreliable plate only', 'position not correctable', 'wells disagree'), appends
  'position correction uncertain' when posunc and 'position effect removed' when |poseff| > 0.2. Then: cc_pct >= 0
  -> token 'cell-cycle shift' becomes 'cell-cycle shift (explains ~N% here)'; nb False -> NB_FLAG / NB_TOP become
  'like a neighbouring well (not this gene)'; rise True -> TL_DD becomes TL_RISE; rise False -> TL_DD removed.
  Formatting is done once per distinct key ((((d x 102 + pct + 1) x 8 + noisy x 4 + posunc x 2 + moved) x 3 + nb) x 3
  + rise). clean = no token of `common.ARTIFACT_FLAGS` ('toxic', 'transcription drop', 'cell-cycle shift', 'unreliable
  plate only', 'position not correctable', 'position correction uncertain', 'wells disagree', 'like a neighbouring
  well').
- Clean matrix (Dn x gK bool): clean = ~posunc & ~other_art[d] & (~cc[d] | cc_cleared) & (~nb_art[d] | ~nb_mask),
  other_art[d] = flags of record hold an artifact token other than 'cell-cycle shift' and NB_FLAG; nb_art[d] = tier
  'artifact'. art_dd[d] = `has_artifact(flags of record)`.
- Every written `clean` / `*_clean_*` value is checked against the matrix; a difference raises SystemExit.

### TI-09 Dose patterns (`dose_shape_codes` 222-249, `dose_patterns` 938-953)
- Per (drug, gene): V = DD_z at the drug's rows by ascending conc (NaN where the grid has no row); up codes from V,
  down codes from -V; thr = 2.0. NaN doses dropped first (order kept); n = remaining doses; first, last, sec = first,
  last, second-last remaining values.
- Codes (first rule that holds): 0 'none' (n = 0 or max < 2); 1 'single dose' (n = 1); 2 'all doses, stronger at high
  dose' (min >= 2 and last - first >= 1.0); 3 'all doses, flat' (min >= 2); 4 'top dose only' (last >= 2 and max of
  the others < 0.75 x 2 = 1.5); 5 'rises with dose' (last >= 2 and every step >= previous - 0.5); 6 'two highest doses'
  (n >= 3 and min(sec, last) >= 2); 7 'inconsistent across doses'.
- Outputs: drug_effects pattern_up / pattern_down (words), genes best_clean_up_pattern / best_clean_down_pattern.

### TI-10 genes.parquet (tables.py:1566-1626, 1766-1777; `_corr_with` 1215-1233; `_z_gap` 1309-1320)
- One row per gene column g: col (int32), symbol, label, ensembl_id (Tahoe gene metadata `ensembl_id` joined on
  token through `atlas/file_index.json`; '' when absent), token (int64), pooled_cpm, median_line_cpm (genes.csv),
  n_lines_expressing = sum over lines of line_measured (int32), noise_rna (TI-01).
- corr_with_S / corr_with_G2M: Pearson r over the non-DMSO wells of W2[:, g] (`atlas/effects/W2.npy`, the corrected
  well effect) with W2[:, module column] (module column found by its symbol 'S_PHASE' / 'G2M_PHASE'); pairwise
  complete; NaN with < 3 pairs or zero variance; float32.
- n_dd_up / n_dd_down = sum over d of sig_up / sig_dn (int32); n_dd_up_clean / n_dd_down_clean = the same over clean.
- best_up = argmax over d of z (finite); best_down = argmax of -z; best_clean_up / best_clean_down = the same over
  clean and finite (first index on ties, `np.argmax`); -1 when none. Per prefix: _dd, _drug, _dose, _fold = 2^lfc,
  _z, _q (q_up for up, q_down for down), _flags (`flag_strings`, translation token read from the pooled sign).
  best_clean_up_n_lines_up / best_clean_down_n_lines_down = n_lines_up / n_lines_down (TI-12) at that drug-dose
  (-1 none); best_clean_*_pattern = the dose pattern of that drug for the gene.
- up_specificity_z_gap / down_specificity_z_gap: drug-doses grouped by salt_base compound; M_c = max over the group
  of z (or -z) over clean, finite items; gap = largest M_c minus second-largest M_c (`np.partition`); NaN unless two
  compounds have a finite value.
- cc_slope_S, cc_slope_G2M (TI-04).

### TI-11 Per-line |z| cut calibration (`calibrate_line_z` 1259-1306)
- Gene sample: gsel = unique(round(linspace(0, gK - 1, min(gK, CAL_MAX_GENES = 3000)))) (evenly spaced columns).
- Null cells: per sampled gene, (d, l) with clean[d, g] and |DD_z[d, g]| < NULL_POOLED_Z (2.0) and
  line_measured[l, g] and finite DDL_z. Histograms of |z| in bins of CAL_STEP (0.05) up to CAL_Z_MAX (50; values
  above share the last bin), separately for z >= 0 and z < 0. n = number of null values.
- n_clean = median over all genes of the number of clean drug-doses.
- tail(k) = P(|z| >= grid_k) from the reversed cumulative histogram; t = smallest grid value >= LINE_Z_FLOOR (4.0)
  with tail x n_clean <= LINE_CHANCE_MAX (0.05); when none: the last grid value (50.0); when n = 0: 4.0.
- Outputs (info.json, README): line_z_threshold = t, line_fold_min = STRONG_LFC, line_z_expected_chance =
  tail(t) x n_clean, line_z_expected_chance_all = tail(t) x Dn, line_z_method (text), line_z_n_clean_drugdoses,
  line_z_null_values, line_z_null_genes, line_z_null_tail / _up / _down at 2, 3, 4, 5, 6, 8, 10,
  lines_up_chance_rate = P(z >= 2), lines_down_chance_rate = P(z <= -2), lines_up_rule (text).

### TI-12 Per-line tensor pass (tables.py:1628-1682, `line_counts` 900-920)
- chunk = max(1, min(gK, int(mem_gb x 1e9 / (48 x Dn x L)))) genes (552 at mem_gb = 1.5, real size).
- Per chunk: Z = DDL_z, X = DDL_lfc as float32, set to NaN where line_measured is False.
- Masks: fin = finite Z; up2 = Z >= LINE_Z (2.0) and X >= LFC_MIN; dn2 = Z <= -2 and X <= -LFC_MIN; upT = Z >= t and
  X >= STRONG_LFC; dnT = -Z >= t and -X >= STRONG_LFC.
- n_lines_measured, n_lines_up, n_lines_down per (g, d) = sums over lines of fin, up2, dn2 (int16).
- drug_line_response accumulators per (d, l): rl_n += number of genes with a value; rl_ss += sum of clip(z, -10, 10)^2
  (RMS_CLIP = 10); rl_up += number of genes with z >= t; rl_dn += number with z <= -t (no fold condition).

### TI-13 drug_effects.parquet (tables.py:1636, 1684-1713, schema 1427-1434, `_line_lists` 1323-1333)
- Rows: (g, d) with |DD_z| >= KEEP_Z (3.0) or DD_qup < 0.10 or DD_qdn < 0.10 (`keep`), streamed per chunk through a
  `pyarrow.ParquetWriter` to `drug_effects.parquet.tmp`, then `replace_file`.
- Columns (DRUG_EFFECTS_SCHEMA): col int32, symbol, dd int32, drug, dose, conc float64, lfc float32 (DD_lfc), fold
  float32 = 2^lfc, z float32 (DD_z), q_up, q_down float32, flags (TI-08, pooled sign), clean bool,
  n_lines_measured / n_lines_up / n_lines_down int16 (TI-12), lines_up / lines_down (line names where up2 / dn2 holds,
  strongest per-line z first (stable argsort), at most MAX_LINES_LISTED = 12, ', '-joined), pattern_up / pattern_down
  (TI-09 words), cc_share float32, n_wells int8 (drugdose.csv n_wells, else the count of used wells), lfc_vs_dmso
  float32 = lfc + off[d, g] (TI-14).
- Row order: by col, then z descending (`np.lexsort((-z, g))`); equal z keep drug-dose row order.
- DMSO sign check (info.json dmso_sign_changes): flip = finite(lfc_vs_dmso) and sign(lfc) != sign(lfc_vs_dmso) and
  |lfc_vs_dmso| >= LFC_MIN; per drug-dose counts of rows, flips and NaN; per plate the sums over drug-doses with a used
  well on the plate.

### TI-14 DMSO offset (`_dmso_offset` 1069-1094, `_used_wells` 1059-1066)
- off[d, g] = (1 / nw_d) x sum over used wells of d of `plate_offset.npy`[plate index of the well, g] (plate_offset:
  how far the plate's DMSO wells sit below its drug-well median, atlas); NaN when nw_d = 0, when plate_offset.npy is
  missing or its rows differ from plates.csv (logged).
- Also returns n_wells (drugdose.csv n_wells, else used-well counts) and the plate indices of each drug-dose's used
  wells. The vehicle is the atlas's is_dmso (drug label with the 'DMSO' prefix, tlib.py:31, 446).

### TI-15 line_effects.parquet (tables.py:1716-1738, 1779-1823; `_nanmedian_last` 1206-1212)
- One row per (g, l), all genes x all lines (3,135,650 rows at real size), order g then l.
- baseline_cpm = line_cpm[l, g]; expressed = line_measured[l, g].
- response_sd[g, l] = 1.4826 x median over clean d with a value of |X - median X| (X = per-line lfc); NaN with fewer
  than MIN_SD_DD (10) values.
- Counts: n_dd_up = number of clean d with upT; n_dd_down with dnT; n_dd_up_all / n_dd_down_all over every d.
- best_up_* / best_down_*: among the counted clean d, the one with the largest sign x z (`argmax`, first index on
  ties): _dd, _drug, _dose, _lfc, _z, _flags (translation token read from the per-line sign X > 0). The *_all variants
  over every d add _clean_all and _cc_share_all.

### TI-16 drug_line_top.parquet (tables.py:1739-1757, 1825-1841; `_top_k` 1336-1342)
- Per gene and sign s: F[(d, l)] = s x Z where s x Z >= t, else -inf. The TOP_CELLS (15) largest F (argpartition, then
  stable argsort) get rank 1..15. Then the 15 largest F over clean d; those not already kept are added with rank =
  max(16, 1 + number of cells with F strictly larger).
- Columns: col, symbol, direction ('up' / 'down'), rank, dd, drug, dose, line, cell_name, lfc (per-line), z (per-line),
  pooled_lfc, pooled_z, flags (translation token from the per-line sign), clean, cc_share. Sorted by (col, up first,
  rank).

### TI-17 drug_line_response.parquet (tables.py:1846-1865, 1966-1983; `line_selectivity` 1107-1123, `selective_mask` 1126-1130)
- One row per (d, l) (56,600 rows). measured = rl_n > 0; n_genes = rl_up + rl_dn (-1 not measured); n_up, n_down
  (-1 not measured); rms_z = sqrt(rl_ss / rl_n) (NaN not measured).
- rel_log2[d, l] = log2((n_genes + 1) / (median over measured d of n_genes in line l + 1)); sel_z[d, l] = (rel_log2 -
  median over the measured lines of d) / max(1.4826 x MAD over those lines, SEL_MAD_FLOOR = 0.25); selective = sel_z
  >= SEL_Z (3.0) and n_genes >= SEL_MIN_GENES (20) and measured.
- From the atlas (`dl_mat`, NaN arrays when a file is missing or mis-shaped): log2_rel_abundance = DD_A,
  abundance_z = DD_Az, response_strength = DD_beta, response_r = DD_rcor (Dn x L).
- in_growth_analysis = lines.csv in_growth_analysis and any finite DD_Az in the line; depleted = DD_Az <= DEPLETE_Z
  (-3.0), NaN -> False; abundance_trusted = flags of record hold none of ABUNDANCE_UNTRUSTED ('unreliable plate only',
  'position not correctable', 'wells disagree'); flags = flags of record; clean = not art_dd.

### TI-18 drugdoses.parquet (tables.py:1867-1895, 1949-1952)
- drugdose.csv (every column, `dd.copy()`) plus dd, salt_base, atlas_flags, flags (of record).
- top_up / top_down: per d, up to TOP_GENES (15) genes with sig and finite z, by z descending (up) / ascending (down)
  (`_top_k`), written as 'LABEL (2^lfc formatted .2f x)', '; '-joined.
- nb_* columns (TI-05); mechanism_classes = `mechanisms.class_text(out, drug)`; n_selective_lines = number of lines
  with selective; selective_lines = 'cell_name (sel_z .1f)' of every selective line by sel_z descending (stable);
  chembl_mechanisms, annotation_alert copied from drugs.parquet by drug name (DD_FROM_DRUGS).

### TI-19 drugs.parquet (tables.py:1897-1946; `_lowest_active` 1412-1423; `dose_plates_text` 1097-1104; `_well_key` 1356-1358)
- One row per drug, rows in alphabetical order of the drug name (`sorted(drugs)`); doses by ascending conc.
- targets, moa_fine, moa_broad, approved = drugdose.csv values of the drug's first dose row; n_doses; doses
  (' / '-joined); n_sig_by_dose = drugdose.csv n_sig_genes (else sig_up | sig_dn counts); max_sig; best_dose / best_dd
  = the dose with the most significant genes, ties -> higher conc.
- lowest_active_dose: act = n_sig >= MIN_ACTIVE_GENES (10); '' when no dose is active; 'low dose only (noise?)' when
  the top dose is not active; else the lowest dose k such that doses k..top are all active.
- flags_by_dose = flags of record per dose ('-' = none), ' / '-joined.
- signature_r_between_doses: resp = genes with sig_up | sig_dn in >= RESPONSIVE_MIN_DD (3) drug-doses (all genes when
  fewer than 50); zr = DD_z[:, resp] with NaN -> 0; cosine(zr[a], zr[b]) for consecutive doses (low-mid, mid-high),
  `tlib.fmt_list` '%.2f' ' / '-joined.
- dose_plates: per dose its used wells 'plate well' sorted by (drug-dose, plate index, slot), 'no used well' when none;
  doses_share_a_plate = two doses have a used well on the same plate.
- mechanism_classes (class_text), chembl_id, chembl_name, chembl_mechanisms, chembl_actions, chembl_targets,
  chembl_matched_by, annotation_status (NOT_LOADED when empty), annotation_alert, annotation_note: copied from
  `mechanisms.drug_annotations(out)` by drug name.

### TI-20 lines.parquet (tables.py:1954-1964; `_tp53_status` 1394-1409)
- lines.csv (every column) plus line (int16), tp53_status, n_dd_depleted, n_dd_depleted_clean, median_response.
- tp53_status: Tahoe cell-line metadata (`Cell_ID_Cellosaur`, `Driver_Gene_Symbol`): 'altered' when a row of the line
  has Driver_Gene_Symbol == 'TP53'; 'not recorded' when the line is in the metadata without such a row; 'unknown'
  when absent; without the metadata: lines.csv drivers matched by regex `(?:^|; )TP53\(`.
- n_dd_depleted[l] = number of d with depleted and abundance_trusted (-1 when the line is not measured: not in growth
  analysis or no finite DD_Az); n_dd_depleted_clean = number of d with depleted and not art_dd; median_response =
  nanmedian over d of DD_beta[:, l].

### TI-21 plates.parquet (tables.py:1985-2006)
- One row per plate in plates.csv order: n_wells (wells.csv rows of the plate: analysed wells, failed wells not
  included), n_drug_wells, doses (dose keys of non-DMSO wells, by conc), unreliable (plate in info.json
  unreliable_plates or any well unreliable_plate), plate_factor = max of `plate_scale.csv` factor rows of the plate,
  dmso_wells (names sorted by slot), n_dmso_wells, failed_wells / n_failed_wells (`failed_wells.csv`),
  median_cells_per_well = median n_cells.

### TI-22 wells.parquet (tables.py:2008-2014)
- wells.csv (every column) plus w (int32) and umi_total = `tensor/well_umi.npy` (NaN when missing or of another length).

### TI-23 drugdose_signatures.gmt (`write_gmt` 1184-1202)
- Per d two sets '<drug> <dose> µM up' / 'down': symbols of genes with sig_up / sig_dn in column order, duplicates of
  a symbol and empty symbols dropped; description 'dd <d>: <n> genes with q < 0.1 and fold >= 1.2 ...; flags: <flags
  of record>'; sets with no gene not written. info.json gmt: sets = 2 x Dn, written, empty_not_written.

### TI-24 info.json (tables.py:2019-2048, 2061-2075; `replicate_plates` 1169-1181; `annotation_counts` 1146-1157; `chembl_release` 1133-1143)
- version, genes, drugdoses, lines, wells, chunk, rows per file, drug_effects_clean (rows with clean), tp53_source,
  tp53_counts, genes_with_clean_inducer = genes with best_clean_up_q < 0.10 and best_clean_up_fold >= 1.2,
  genes_with_clean_repressor (down analogue), n_measured_line_gene_pairs = sum of line_measured, cell_cycle_rule
  (TI-04), the calibration keys (TI-11), neighbour_rule (TI-05), translation_inhibitors (TI-06), dmso_sign_changes
  (TI-13), dose_and_plate (n_wells histogram, drugs, three_dose_drugs, three_dose_drugs_on_3_plus_plates,
  drugs_with_doses_sharing_a_plate, replicate_plates = plate pairs whose shared drug-doses k >= 0.5 x min(size of
  either plate's set)), annotations (annotation_counts: drugs, chembl_matched, with_chembl_mechanism,
  with_mechanism_class, alerts, notes, status word counts), chembl_release ('ChEMBL <release>' from
  reference/sources.json), drug_line_response (rows, measured, selective, drugdoses_with_a_selective_line, SEL_Z,
  SEL_MIN_GENES, SEL_MAD_FLOOR, RMS_CLIP, line_z_threshold), gmt, undocumented_columns, minutes.

### TI-25 README.md (`readme` 2680-2746 and `_calibration_text`, `_cell_cycle_text`, `_neighbour_text`, `_classes_text`, `_annotation_text`, `_dose_plate_section`, DOCS 2163-2472)
- Prose sections with this run's numbers, the flag words of `common.FLAG_TEXT`, and one column table per written file;
  columns without a DOCS entry are listed in info.json undocumented_columns and logged as a WARNING.

### TI-26 Stage driver, numeric warnings and resources (`run` 1438-1447, `_write_text` 1361-1365)
- `run` wraps `_run` in `np.errstate(invalid="ignore", divide="ignore", over="ignore")` and ignores RuntimeWarning;
  `gene_flag_inputs` does the same (1050-1051). Writes are tmp + `replace_file`; the stamp is `stamp_stage(out,
  "tables", 7, info)`.
- Memory at real size, held during the per-line pass: lfc, z, qu, qd, pe, ps, cc_share, off (8 float32 arrays x 284 MB
  = 2.27 GB); pu, cc_clear, sig_up, sig_dn, nb_mask, clean, finz, keep (8 bool x 71 MB = 0.57 GB); P_up, P_dn (379
  drugs x gK int8, 48 MB) = about 2.9 GB, plus the chunk working set sized from mem_gb (the 48 B per (gene,
  drug-dose, line) cell in the chunk formula). `neighbour_wells` adds up to ~2.0 GB at once (zz 284 MB, s3 71 MB, Pf,
  Nf, P3, N3, TopP, TopN 6 x 284 MB). `_dd_gene_scale` adds 2 x 337 MB (N x gK float32). line_effects is built as one
  DataFrame of 3,135,650 rows x 45 columns.
- Disk at real size: drug_effects.parquet grows with the rows kept (up to 70,991,116 rows if every pair were kept);
  line_effects.parquet 3,135,650 rows; drug_line_top.parquet up to 62,713 x 2 x 30 = 3,762,780 rows.

## B. tahoemap/mechanisms.py

### MI-01 Rules file (`load_rules` 77-83, `class_info` 86-88, `class_order` 91-93)
- Reads `tahoemap/data/drug_classes.json` once per absolute path: `_about`, 16 classes (label, effect in {trap, dna,
  translation, none}, poison, targets (symbol list or regex), verb, why, source), action_direction (up / down action
  type lists), 20 mechanism_rules, 16 atc_rules, 40 molecule_classes, not_members, 9 tahoe_moa_classes, 4
  linked_targets.

### MI-02 Text tests and name keys (`known_mechanism` 96-103, `molecule_key` 106-115, `_split` 254-256, `_release` 259-262, `_targets_text` / `_targets_match` 126-136)
- known_mechanism: any '; '-separated text that, without a trailing '(...)', is non-empty and not 'unknown'
  (UNKNOWN_MECHANISMS).
- molecule_key: tlib.salt_base, then trailing words in SALT_WORDS (34 words) removed while more than one word is left,
  Greek letters spelt out (GREEK), upper case.
- _split: split on ',', ';', '|', upper-case, drop 'NAN', 'NONE', 'NA', '-'.
- _targets_match: symbol in the listed targets, or `re.search(regex, symbol)` when targets is a string.

### MI-03 Directions (`action_direction` 118-123, `_tahoe_direction` 244-251)
- action_direction: ChEMBL action type upper-cased -> 'up' / 'down' / '' from drug_classes.json action_direction.
- _tahoe_direction: moa_fine lower-cased matches `\bagonist|activator|inducer` (and not 'antagonist') -> 'up';
  `inhibitor|antagonist|blocker` -> 'down'; else moa_broad containing 'activator' -> 'up', 'inhibitor' -> 'down';
  else 'unclear'.

### MI-04 Trap class (`trap_class` 139-146)
- The first class key with effect 'trap' whose targets match the symbol (used by direction.py).

### MI-05 ChEMBL molecule choice (`_choose` 150-212)
- Combination drugs: each part's first hit (NAME_RULES order: name, salt_base, cation_first, molecule_key; pref_name
  before synonym), parents sorted by id, named parents preferred; all parts resolved -> 'name of each part'.
- Single drugs: S = parents of the structure ids (PubChem -> InChIKey), N = parents of the first name hit; when either
  has several, only the single named one is kept, else none (a note names the count). s == n -> 'structure and name';
  only one side -> that side; both differ: 'weak' = name rule molecule_key / cation_first or a synonym hit; pick the
  structure when it is named and (weak or the name hit is unnamed), else the name; same first 14 InChIKey characters
  -> stereo note; weak name -> loose-match note; else the alert 'Identity unsure. ...'.

### MI-06 Mechanism rule matching (`_rule_hits` 215-234)
- A rule matches a ChEMBL mechanism when: human target or any_species; genes_any intersects; genes_regex matches a
  gene; action in actions; target_name_regex; text_regex on the mechanism text; target_types / target_types_not;
  not exclude_regex on 'target name + text'; no except_molecules name.

### MI-07 Classes and annotation comparison (`assign_classes` 274-499)
- Per Tahoe drug (drug, targets, moa_fine, moa_broad, pubchem_cid, tahoe_note): constant classes by molecule_key of
  the Tahoe name (molecule_classes); without a ChEMBL record: status 'ChEMBL not loaded', notes, classes.
- With a record: molecules by `_choose`; mechanisms sorted by (text, target); human target genes (UniProt accession ->
  HGNC symbol when HGNC is given, else ChEMBL gene symbol) form C; mechanism_rules give classes ('ChEMBL <release>:
  <text> (<id>)'); a TUBULIN_STABILISER hit removes TUBULIN_DESTABILISER from that mechanism; ATC prefixes give
  classes ('WHO ATC <code> (via ChEMBL)'); constant classes also by molecule_key of the ChEMBL pref_name.
- Status words and texts: 'identity unsure' (alert), 'not found in ChEMBL', 'no ChEMBL mechanism', 'no ChEMBL
  mechanism (ChEMBL: Unknown)'; targets: T = Tahoe targets, C = ChEMBL human target genes: disjoint and a linked_targets
  entry -> 'targets linked' (note); disjoint -> 'targets differ' (+ ', same family' when HGNC gene groups intersect;
  alert 'Targets differ ...'); T proper subset of C -> 'ChEMBL lists more targets'; partial overlap -> 'targets
  overlap'; no T -> 'only ChEMBL lists targets'. 'mechanism differs' (alert) when tahoe_moa_classes maps moa_fine to
  classes and none is assigned; 'only ChEMBL gives a mechanism' when moa_fine is '' / 'unclear'; 'action differs'
  (alert) when the Tahoe direction (MI-03) is up/down, the ChEMBL mechanisms on the overlapping targets have one
  direction and it differs, and no link; 'agree' when no status and a known mechanism. A drug with both tubulin
  classes keeps TUBULIN_STABILISER only (`finish`). Not-member notes from not_members.
- Texts are shortened by `_short` (237-241): at most SHORT_LIST (8) items, then 'and N more (all N: ChEMBL mechanism
  table)'.
- Outputs: annotations (DRUG_COLUMNS), mechanisms (MECH_COLUMNS incl. 'direction' = 'activates' / 'inhibits' / ''),
  classes (CLASS_COLUMNS: label, effect, poison, targets, verb (trap classes only), source), stats.

### MI-08 Readers (`_tables` 503-528, `drug_annotations` 531-533, `drug_mechanisms` 536-538, `drug_classes` 541-543, `members` 546-549, `classes_by_drug` 552-559, `class_text` 562-570)
- reference/drug_annotations.parquet, drug_mechanisms.parquet, drug_classes.parquet when all three exist; else the
  constant-only result of `assign_classes(tahoe_drugs(out), None)`; cached by (abspath(out), mtimes).
- classes_by_drug: {drug: class keys in json order}; class_text: '{label} ({sources})' '; '-joined in json order;
  members: sorted drug names of a class.

---

# Part 2. Items

Each item: Code (what the code does, key line quoted), Rule (request, A1-A6, D1-D5, brief lesson), Disposition, Area
(the area that owns the fix). Where a second category also applies it is named after "Also". Items run in file order
(tables.py, then the common.py constants the tables stage writes, then mechanisms.py).

### TABLES-01 — C1 — tahoemap/tables.py:1-123
- Code: the module docstring reads meaning into numbers: "which drugs raise it, in which lines, how cleanly?" (5-6),
  "e.g. a p53 response in the TP53-wild-type lines only" (19-20), "the typical treated well: most drugs leave most genes
  alone" (37-38), "e.g. Citalopram 0.05 uM next to Clobetasol propionate on plate10" (62-63), the TRIM72 /
  idarubicin / panobinostat example and "classic cycle genes ... keep the flag at a real shift" (84-87).
- Rule: A5; objectivity request 1 ("The only interpretation allowed is mathematical"); brief lesson "No
  interpretation words in docstrings or README texts either".
- Disposition: NUMBERS-ONLY — rewrite as definitions (inputs, formula, constants, outputs); drop examples with names.
- Area: tables

### TABLES-02 — C9 — tahoemap/tables.py:120-122, 1629-1630
- Code: "the pooled drug-dose x gene matrices are held in memory (~75 MB each at full scale); the per-line tensor
  (~1.9 GB per array in float16) ... the peak stays near mem_gb + ~1 GB"; `chunk = max(1, min(gK, int(mem_gb * 1e9 /
  (48.0 * Dn * L))))`. At G = 62,713 one float32 Dn x gK array is 284 MB, DDL_z is 7.10 GB (float16) / 14.2 GB
  (float32), and about 2.9 GB of Dn x gK arrays are held during the chunk loop (TI-26); `neighbour_wells` adds ~2.0 GB
  at once. The chunk formula ignores the held arrays, so the real peak is about mem_gb + 2.9 GB, not mem_gb + 1 GB.
- Rule: brief section 2 (memory targets set by `--memory-gb`) and lesson "mem_need counted from the arrays held at once
  with the smallest chunks"; "Never build a whole D x G float64 array".
- Disposition: FIX — `tables.mem_need(dims, memory_gb)` from `common.mem_need` listing every held array and the chunk
  working set; chunk sized from memory_gb minus the held arrays; docstring numbers generated, not hard-coded.
- Area: tables

### TABLES-03 — C7 — tahoemap/tables.py:137-138, 1500, 1515, 1887, 1909-1910, 2027, 2043 (and 1133-1143)
- Code: `from . import mechanisms as M`; `classes = M.classes_by_drug(out)`; `ann = M.drug_annotations(out)`;
  `cls_text = {d: M.class_text(out, d) for d in drugs}`; `chembl_release(out)` opens `reference/sources.json`. The
  numeric stage reads the reference stage's outputs (ChEMBL annotations, drug classes) and the AI-compiled class file.
- Rule: A2 (cross-references applied only after the numbers, in the xref layer); brief 3.3 "The numeric stages (up to
  comparisons) never read reference or xref outputs".
- Disposition: XREF — tables.py imports nothing from mechanisms and reads nothing under reference/; every annotation
  column moves to the xref layer (see TABLES-77, -78, -83 .. -87, -109). `check_numeric_tree` enforces it.
- Area: tables

### TABLES-04 — C1 — tahoemap/tables.py:157-167 (calls at 1506-1507, 916-917)
- Code: significance and count rules `sig_up = (qu < Q_CUT) & (lfc >= LFC_MIN)` (Q_CUT 0.10, LFC_MIN log2 1.2), per-line
  rules LINE_Z 2.0, STRONG_LFC log2 1.5, calibrated t. Boolean calls with fixed thresholds.
- Rule: objectivity request 1 allows mathematical interpretation done uniformly; A5 (no verdict words).
- Disposition: KEEP — uniform, label-free mathematical rules applied to every gene and drug-dose; keep the constants
  in the schema and README as definitions; the unscaled twin of the call is TABLES-47.
- Area: tables

### TABLES-05 — C2 — tahoemap/tables.py:159, 1636-1637
- Code: `keep = (np.abs(z) >= KEEP_Z) | (qu < Q_CUT) | (qd < Q_CUT)` (KEEP_Z = 3.0): drug_effects.parquet holds only these
  (gene, drug-dose) pairs of the 70,991,116 at real size; no "k of N" in the file; consumers (embed.py:282-288 builds a
  gene x drug-dose matrix from these rows only, zero elsewhere; explorer, query, vault read KEEP_Z).
- Rule: A4 (every pair written; capped lists state "k of N" with the full list elsewhere); request "Nothing should be
  excluded".
- Disposition: UNCAP — write every (gene, drug-dose) pair, streamed in row groups by gene (`_parts.json`
  row_group_genes format); the keep rule becomes an inert flag column; if a row cap is ever optional, write "k of N"
  and name atlas/effects/DD_*.npy as the full set. Consumers read every row.
- Area: tables

### TABLES-06 — C1 — tahoemap/tables.py:186-188, 222-249, 951-952, 1700, 1772
- Code: `PATTERNS = ("none", "single dose", "all doses, stronger at high dose", "all doses, flat", "top dose only",
  "rises with dose", "two highest doses", "inconsistent across doses")` written as words into drug_effects
  pattern_up / pattern_down and genes best_clean_*_pattern.
- Rule: A5 (labels / grades over numbers); request "numbers and their definitions only".
- Disposition: NUMBERS-ONLY — write the drug's pooled z per dose (ascending conc, NaN where absent) and an integer
  pattern code 0-7 whose rule (thr 2.0, 1.0, 0.75 x thr, 0.5) is defined in the schema; no words in cells.
- Area: tables

### TABLES-07 — C4 — tahoemap/tables.py:252-296
- Code: `flag_strings` builds the flag text of each (drug-dose, gene) item and returns `clean = np.array([not
  has_artifact(s) for s in strs], dtype=bool)`; the stage then uses `clean` (TABLES-52) for counts, bests, the per-line
  cut, response_sd and rows; `mismatch` raises SystemExit when the text and the matrix disagree.
- Rule: A3 (flags inert: written only into flag columns; no number, row, order or cut depends on them).
- Disposition: FLAG — move the flag composition into `tahoemap/flags.py` (registry ids, levels, templates); tables
  writes flag ids / flag text columns with role flag / flag_text; no numeric code path reads the result.
- Area: tables

### TABLES-08 — C2 — tahoemap/tables.py:289-292
- Code: `toks = [TL_RISE if x == TL_DD else x for x in toks]` where the gene rises; `toks = [x for x in toks if x !=
  TL_DD]` where it does not: the drug-dose's 'translation inhibitor' token is removed from items with lfc <= 0.
  Also C6 (the token comes from drug_classes.json, TABLES-29).
- Rule: A4 / "If there is a reason to doubt, do not remove, rather alert"; A3 (flag records complete).
- Disposition: FLAG — the drug-dose flag stays on every item; the per-item sign is a separate numeric column (sign of
  lfc), never a rewrite of the flag; the whole token is OPTION-OFF (suite list) by default.
- Area: tables

### TABLES-09 — C1 — tahoemap/tables.py:172-174, 285-286
- Code: `CC_CLEARED = "cell-cycle shift (explains ~{pct}% here)"` replaces the token 'cell-cycle shift' per item; the
  word "explains" states a cause.
- Rule: A5; flag text must not read meaning into numbers (brief: "Registry texts and templates avoid interpretation
  words").
- Disposition: NUMBERS-ONLY — the share is the number `cc_share` (xref, TABLES-11); the flag id stays 'cell-cycle
  shift' on every item of a flagged drug-dose; no per-item rewrite.
- Area: tables

### TABLES-10 — C4 — tahoemap/tables.py:175-177, 299-320, 1526
- Code: `return np.isfinite(share) & (safety * share < CC_SHARE_MAX) & (lfc * (1.0 - safety * share) >= LFC_MIN)`
  (CC_SAFETY 2.0 "doubled ... to be safe", CC_SHARE_MAX 0.5); `clean = ... & (~cc_dd[:, None] | cc_clear) & ...`. A
  flag threshold decides whether the artifact token counts, which changes `clean` and through it n_dd_*_clean,
  best_clean_*, the z gaps, the per-line cut, response_sd, line_effects counts and drug_line_top rows.
  Also C1 (CC_SAFETY is a judgement factor: "to be safe").
- Rule: A3 (no value, row or cut depends on a flag threshold); test_inert 'extreme'.
- Disposition: FLAG — the cleared / not-cleared result becomes an inert flag (registry threshold, read only inside
  FLAG_FUNCTIONS); nothing numeric reads it.
- Area: tables

### TABLES-11 — C7 — tahoemap/tables.py:180, 323-405, 847-863, 970-973
- Code: `CC_MODULES = ("S_PHASE", "G2M_PHASE")`; slopes are fitted on drugdose.csv `S_PHASE_lfc` / `G2M_PHASE_lfc`, the
  atlas modules built from the Tirosh 2016 symbol lists (`"S_PHASE": np.flatnonzero(allsym.isin(T.S_GENES).values)`,
  atlas_core.py:640); `_module_cols` maps modules.json token lists. cc_slope_S / cc_slope_G2M (genes.parquet) and
  cc_share (drug_effects, drug_line_top, line_effects) are numbers that exist only through a published gene list
  matched by symbol. Also C3 (symbol match).
- Rule: A1 (no curated list or name influences a number in the numeric core); A2; brief 3.6 "Published lists (e.g.
  Tirosh 2016 S / G2M genes ...) are cross-references matched by symbol".
- Disposition: XREF — compute slopes and shares in the xref 'effects' part from finished pooled lfc and the list in
  `tahoemap/data/gene_set_lists.json`; numeric tables carry no cc_* column.
- Area: reference-xref

### TABLES-12 — C4 — tahoemap/tables.py:342-347, 364-365
- Code: `fit = np.array([(t & set(ARTIFACT_FLAGS)) <= {CC_FLAG} for t in toks], dtype=bool) & np.isfinite(S) &
  np.isfinite(G)` and `ok &= ~np.asarray(posunc[fi, g0:g1], dtype=bool)`: atlas flags and the per-gene
  'position correction uncertain' flag choose the rows of the regression, so the slopes change with the flags.
- Rule: A3.
- Disposition: XREF — in the xref part fit over every drug-dose with a value (flag-free); if a flag-restricted fit is
  wanted it is a second, labelled column computed in the flag layer.
- Area: reference-xref

### TABLES-13 — C2 — tahoemap/tables.py:179, 353, 367, 381, 400
- Code: `if nf < CC_MIN_FIT or not cc.any(): return ...` and `B[~enough] = np.nan` with `enough = n_ok >= CC_MIN_FIT`
  (20): slopes are hidden (NaN) below 20 fitted drug-doses; the leave-one-out value too (`p1[(n_ok - ok[k]) <
  CC_MIN_FIT] = np.nan`); nothing is computed at all when no drug-dose is cell-cycle flagged.
- Rule: A4; brief 1 defaults "tests carry no minimum-size filters".
- Disposition: UNCAP — write the slope whenever the 3 x 3 system is solvable (n >= 3, non-singular) with `n_fit`
  beside it; slopes do not depend on whether any drug-dose is flagged.
- Area: reference-xref

### TABLES-14 — C2 — tahoemap/tables.py:417-422, 443-450
- Code: `ok = ~_as_bool(w["is_dmso"]) & _as_bool(w["used_in_drugdose"]) & (... >= 0)`; `ok &= ~_as_bool(w["unreliable_plate"])`;
  `keep = rc[:, 0] >= 0` (wells whose name does not parse as A-H + digits are dropped silently). Wells on the
  unreliable plate (default list by plate name, TABLES-89) never enter the neighbour test. Also C3.
- Rule: A4 (every well and pair written); A1 (plate name list); C9 silent drop.
- Disposition: FLAG — judge every pair of used wells on every plate; 'unreliable plate' becomes a flag on the pair;
  unparsable well names raise an error naming the well.
- Area: tables

### TABLES-15 — C3 — tahoemap/tables.py:454-455, 474-478
- Code: `plates = sorted(set(pl), key=lambda p: (order.get(p, len(order)), len(p), p))`; `F = F.sort_values(["a", "b",
  "cheb", "orient", "pi"], kind="stable")` then `drop_duplicates(["a", "b"], keep="first")`: the placement reported
  for a pair on several plates with equal (cheb, orient), and the order of `places`, follow plates.csv order and plate
  names. Also C8 (unmarked tie).
- Rule: A6 (ties broken by data keys or marked, never by names); A1.
- Disposition: LABEL-FREE — order plates by `keys.plate_rank`; keep every placement (all plates) and mark ties.
- Area: tables

### TABLES-16 — C3 — tahoemap/tables.py:463, 657
- Code: `salt = np.array([T.salt_base(x) for x in drug], dtype=object)`; pairs need `salt[d[x]] != salt[d[y]]`: "different
  compounds" is decided by a name pattern (bracketed salt suffix). Relabelling drugs changes which pairs are judged.
- Rule: A1; user: "even if drugs ... were labeled different ... things would be analyzed similarly".
- Disposition: LABEL-FREE — compound = the design drug key (`keys.dd_key` drug part); salt-form grouping only as an
  xref name rule.
- Area: tables

### TABLES-17 — C7 — tahoemap/tables.py:485-506, 715-729, 756
- Code: `same_mechanism(a, b, moa, tgt, drug, classes)` compares Tahoe `moa_fine`, Tahoe `targets` and drug classes
  (`drug_classes.json` via `M.class_info(k).get("label", k)`); a match turns tier 'top dose' (token NB_TOP in the
  flags of record) into 'same mechanism' (no token), sets nb_genes to 0 and changes nb_alert. Also C3 (text match of
  annotations), C6 (AI-compiled classes).
- Rule: A1, A2, A3; brief 3.6 (suite lists off by default).
- Disposition: XREF — the neighbour flag rule uses no annotation; an xref column beside the pair record says whether
  the two drugs share a Tahoe moa_fine / target / suite class (suite class only with `--with-suite-lists`).
- Area: tables

### TABLES-18 — C1 — tahoemap/tables.py:562-614
- Code: `nb_alert` prose: "The signal probably came from the neighbouring well." (591), "Probably a local problem on this
  part of ..." (594), "The data cannot tell a carried-over signal from a real effect" (601-602, 604-605), "Probably a
  real effect, not a carried-over signal. Not flagged." (610), "probably a real class effect" (613); glues drug labels
  into sentences; nb_where / places glue plate and well labels to words (`f"{p} {wl[u]} next to {wl[v]}"`, 469).
- Rule: A5; brief "flag text never glues a label to a word".
- Disposition: NUMBERS-ONLY — flag text from registry templates holding only numbers and definitions (k of n shared
  genes, J, T, other-dose share, partner own share, cheb, orient, plate); labels in their own columns.
- Area: tables

### TABLES-19 — C2 — tahoemap/tables.py:192, 664, 683
- Code: `judged = (nsig[a_] >= NB_MIN_SIG) & (nsig[b_] >= nsig[a_]) & (ntop[b_] >= 10)` (NB_MIN_SIG 30): pairs below the
  sizes are never scored and leave no record; drug-doses with < 30 significant genes cannot be flagged.
- Rule: A4 (every pair and test written); A3 (flag thresholds read only in FLAG_FUNCTIONS).
- Disposition: FLAG — score every touching / far pair; the size conditions become registry thresholds of the inert
  flag; the pair record states why a pair has no tier.
- Area: tables

### TABLES-20 — C9 — tahoemap/tables.py:683
- Code: literal `(ntop[b_] >= 10)` — a flag threshold with no name, not listed in info.json `constants`.
- Rule: brief lesson "flag thresholds are read only inside FLAG_FUNCTIONS (no literal thresholds elsewhere)"; ft_scan.
- Disposition: FIX — named registry constant (e.g. NB_MIN_TOP = 10) in `flags_registry.json`, read by the flag
  function only.
- Area: tables

### TABLES-21 — C8 — tahoemap/tables.py:672, 723
- Code: `t = s[np.argsort(-np.abs(zz[b, s]), kind="stable")][:NB_TOPK]` and the same for NB_DOSE_TOPK: genes tied at the
  30th / 10th |z| are chosen by gene column order (a label order), which changes TM, top_share and dose_k. Also C3.
- Rule: A6.
- Disposition: LABEL-FREE — break ties by `keys.gene_key` (reads_total desc, data_digest) or include every tied gene
  and record the tie.
- Area: tables

### TABLES-22 — C4 — tahoemap/tables.py:692-696, 707, 712
- Code: `usable = np.array([T_UNREL not in str(f).split("; ") for f in aflags], dtype=bool)`: the atlas flag 'unreliable
  plate only' decides which other doses are compared and which dose is the top dose.
- Rule: A3 (a flag may be computed from another flag only inside the flag layer).
- Disposition: KEEP — acceptable once the neighbour rule is an inert flag (TABLES-07, TABLES-28); registry lists the
  dependency.
- Area: tables

### TABLES-23 — C1 — tahoemap/tables.py:207-210, 716-729, 1877
- Code: `NB_TIERS = ("artifact", "top dose", "same mechanism", "dose response")` written to drugdoses.parquet nb_tier and
  info.json; 'artifact' is a verdict on the data; tiers are grades ("strongest first").
- Rule: A5 (no grades or tiers); A3.
- Disposition: NUMBERS-ONLY — flag ids from the registry (e.g. nb_higher_doses_lack, nb_top_dose) with the numeric
  statistics that define them; no grade order in cells.
- Area: tables

### TABLES-24 — C8 — tahoemap/tables.py:773
- Code: `rs.sort(key=lambda r: (rank[r["tier"]], -r["J"], r["p"]))`: ties in J are broken by the partner's drug-dose row
  (drugdose.csv order = drug-name order); the main partner fills nb_partner_dd, nb_partner, nb_where, nb_shared,
  nb_share, nb_alert. Also C3.
- Rule: A6.
- Disposition: LABEL-FREE — tie-break by `keys.dd_key`, tie marked; every partner gets its own record (TABLES-25).
- Area: tables

### TABLES-25 — C2 — tahoemap/tables.py:764-788, 829
- Code: per drug-dose only the main record's statistics are written (`r = rs[0]` ...); other partners appear only as
  row numbers in nb_partners and in prose; the judged-pair table `res["pairs"] = J` (every judged pair at every
  distance with shared, share, top_share, other_share, partner_own_share, cheb, orient) is returned and never written.
- Rule: A4 ("every pair ... and test is written").
- Disposition: UNCAP — write the full pair table as a flag-record file (e.g. `flags/neighbour_pairs.parquet`, one row
  per ordered pair judged or not, with the reason).
- Area: tables

### TABLES-26 — C1 — tahoemap/tables.py:836-838
- Code: info.json `expected_passes_rule`: "an upper bound of the chance passes, since far pairs include real class
  copies" — a claim about causes, not a computed bound.
- Rule: A5.
- Disposition: NUMBERS-ONLY — state the formula (far passes / far pairs x near pairs) only.
- Area: tables

### TABLES-27 — C9 — tahoemap/tables.py:1442-1443, 1050-1051
- Code: `with warnings.catch_warnings(), np.errstate(invalid="ignore", divide="ignore", over="ignore"):
  warnings.simplefilter("ignore", RuntimeWarning)` around the whole stage: every invalid / divide / overflow event
  turns silently into NaN or inf in the outputs.
- Rule: brief section 3.1 C9 (silent failures); request "DO NOT HIDE INFO".
- Disposition: FIX — keep local errstate only where NaN is the defined result; count NaN / inf per output column and
  write the counts with their reasons in info.json.
- Area: tables

### TABLES-28 — C4 — tahoemap/tables.py:989-1001 (with common.py:45-46)
- Code: `if t in NB_TOKEN: toks.append(NB_TOKEN[t])` adds 'like a neighbouring well' to the flags of record, and
  `ARTIFACT_FLAGS` contains NB_FLAG, so the flag makes items unclean (`(~nb_art[:, None] | ~nb_mask)`, 1526) and changes
  every clean-based number.
- Rule: A3.
- Disposition: FLAG — the neighbour flag is an inert flag id; flags of record are flag columns only.
- Area: tables

### TABLES-29 — C6 — tahoemap/tables.py:977-986, 1160-1166, 1515-1517, 2030-2034
- Code: `tl = [k for k in ks if M.class_info(k).get("effect") == "translation"]`; `tl_dd = np.array([d in tl_members for d
  in dd_drug], dtype=bool)`; `flags_of_record(atlas_flags, nb["tier"], tl_dd)` and info.json translation_inhibitors
  with `_not_members_tl()`: membership comes from the AI-compiled `drug_classes.json` and is applied by default.
- Rule: brief 3.6 (AI-compiled lists off by default; on only with `--with-suite-lists`, labelled, xref only); A2.
- Disposition: OPTION-OFF — no translation token in the numeric layer; with `--with-suite-lists` the xref layer writes a
  labelled suite-list flag per drug-dose.
- Area: reference-xref

### TABLES-30 — C9 — tahoemap/tables.py:1004-1026
- Code: `_tables_v5` returns None when the stamp version < 5 or row counts differ; `dd_flags_of_record` then silently
  returns drugdose.csv flags (`return base if t is None else ...`), so later stages get different flags with no log.
- Rule: C9 silent failure; A3 (readers of flags).
- Disposition: FIX — the flags layer reads its own versioned file; a missing or stale file is an error naming the
  stage to rerun.
- Area: tables

### TABLES-31 — C4 — tahoemap/tables.py:1018-1056
- Code: `dd_flags_of_record` / `gene_flag_inputs` give later stages the flags of record and gene-level flag inputs;
  numeric stages call them: embed.py:539, graph.py:637, direction.py:1037, validate.py:481 and 1287; embed.py:186-196
  also reads drug_effects `clean` into its numbers.
- Rule: A3; brief 3.3 (numeric stages read no flag outputs).
- Disposition: FLAG — move both functions to `tahoemap/flags.py`; numeric stages (embed, relations, graph,
  comparisons) never import them; surfaces read them for display only.
- Area: tables

### TABLES-32 — C5 — tahoemap/tables.py:1069-1094, 1702
- Code: `"lfc_vs_dmso": (lf + off[di, g]).astype(np.float32)`: the corrected lfc (composition shift and well-position
  removed) plus an uncorrected DMSO offset; no uncorrected twin of lfc_vs_dmso.
- Rule: D1 (every corrected value keeps its uncorrected twin); D4 (vehicle by 'DMSO' prefix: allowed).
- Disposition: TWIN — add lfc_vs_dmso_W0 = DD_lfc_W0 + offset; keep the sign-check counts for both.
- Area: tables

### TABLES-33 — C1 — tahoemap/tables.py:213-215, 1126-1130, 1852, 1889-1895
- Code: `selective = selective_mask(sel_z, n_genes) & rl_meas` (sel_z >= 3 and n_genes >= 20) written as the word-like
  boolean 'selective', n_selective_lines and selective_lines (a list of only the selective lines). Also C4 (a threshold
  decides which lines are listed).
- Rule: A5; A3 (threshold results are flags); A4.
- Disposition: FLAG — 'selective' becomes an inert flag with its registry thresholds; n_selective_lines a flag tally;
  sel_z and rel_log2 stay as numbers for every (drug-dose, line).
- Area: tables

### TABLES-34 — C2 — tahoemap/tables.py:1169-1181
- Code: `if k and k >= 0.5 * min(len(si), len(sets[j])):` only plate pairs sharing at least half of one plate's
  drug-doses are listed in info.json replicate_plates.
- Rule: A4 (every pair written).
- Disposition: UNCAP — write all 91 plate pairs with shared and per-plate drug-dose counts; the 0.5 rule becomes a
  flag column.
- Area: tables

### TABLES-35 — C2 — tahoemap/tables.py:1184-1202
- Code: `genes = list(dict.fromkeys(str(symbol[i]) for i in g if str(symbol[i])))` merges tokens that share a symbol
  (and drops empty symbols); `if not g.size: n_empty += 1; continue` omits empty sets; the description glues the flags
  of record into the set text. Also C3 (symbol as the set member).
- Rule: A4 / D5 (every token kept); A3 (flags only in flag fields).
- Disposition: FIX — members are the unique `label` per token (one entry per token); the file header or a companion
  json lists sets without members ("k of N" sets written); flags move to a companion flag record.
- Area: tables

### TABLES-36 — C3 — tahoemap/tables.py:1265
- Code: `gsel = np.unique(np.linspace(0, gK - 1, min(gK, CAL_MAX_GENES)).round().astype(np.int64))`: the 3,000 genes of
  the null are chosen by position in genes.csv column order; permuting gene columns changes the null and t, and t
  changes line_effects, drug_line_top and drug_line_response. Also C2 (subsample).
- Rule: A1 (relabel / permute test: outputs identical); A6.
- Disposition: LABEL-FREE — use every gene (streamed histogram), or a sample by rank of `keys.gene_key` with a seed
  from `keys.label_free_seed`.
- Area: tables

### TABLES-37 — C4 — tahoemap/tables.py:1272, 1279
- Code: `null = (clean[:, gs] & (np.abs(z[:, gs]) < NULL_POOLED_Z)).T[:, :, None] & ...` and `n_clean =
  int(np.median(clean.sum(axis=0)))`: the null and the chance count use the flag-defined clean set, so flags move t.
- Rule: A3.
- Disposition: FIX — null over every drug-dose with pooled |z| < 2 and a per-line value; the count is the drug-doses
  with a value (flag-free).
- Area: tables

### TABLES-38 — C9 — tahoemap/tables.py:1286-1290
- Code: `k = int(ok[0]) if ok.size else nb - 1`: when no grid value meets the rule, t silently becomes 50.0 (the grid
  end) and almost nothing passes; when the null is empty t = 4.0. No warning.
- Rule: C9 silent failure.
- Disposition: FIX — record 'calibration_reached_grid_end' / 'null_empty' in info.json and log a WARNING; keep the
  LINE_Z_FLOOR (4.0) as a documented constant.
- Area: tables

### TABLES-39 — C3 — tahoemap/tables.py:1309-1320, 1495-1497, 1600-1606
- Code: `comp_ix = {c: i for i, c in enumerate(dict.fromkeys(salt))}`; `Zc_up = np.where(finz & clean, z, -np.inf)`;
  `up_gap = _z_gap(Zc_up, comp_of_dd)`: up/down_specificity_z_gap groups drug-doses by a name pattern (salt_base) and
  uses only clean items. Also C4.
- Rule: A1, A3.
- Disposition: LABEL-FREE — group by the design drug key, over every drug-dose with a value; a gap over unflagged items,
  if wanted, is a flag-layer column.
- Area: tables

### TABLES-40 — C2 — tahoemap/tables.py:181, 1323-1333, 1698-1699
- Code: `MAX_LINES_LISTED = 12`; `_line_lists` keeps at most 12 names (`o = np.argsort(-S, axis=1,
  kind="stable")[:, :k]`), with no "k of N" in the cell; ties in per-line z ordered by line index (lines.csv order).
  Also C8.
- Rule: A4; A6.
- Disposition: UNCAP — L = 50, so write every line (line keys, not only names) ordered by z with ties by
  `keys.line_key`; n_lines_up is N.
- Area: tables

### TABLES-41 — C8 — tahoemap/tables.py:1336-1342
- Code: `part = np.argpartition(-S, k - 1, axis=1)[:, :k]` then a stable argsort of the k values: which of several cells
  tied at the k-th value is kept, and the order of tied cells, follow the flat (drug-dose, line) position, i.e.
  drugdose.csv and lines.csv order. Used by drug_line_top (TOP_CELLS) and drugdoses top_up / top_down (TOP_GENES).
  Also C3.
- Rule: A6.
- Disposition: LABEL-FREE — select with a full sort on (value desc, `keys.dd_key`, `keys.line_key` / `keys.gene_key`);
  write a tie column (cells tied with the k-th value included or counted).
- Area: tables

### TABLES-42 — C9 — tahoemap/tables.py:1368-1387, 849-856, 1133-1143, 1090-1093, 1854-1861
- Code: silent fallbacks: `_file_index` returns {} on any read error; `_read_meta` catches every exception (`except
  Exception as e:  # noqa: BLE001  (metadata is optional: log and go on)`) -> ensembl_id '' and TP53 from lines.csv;
  `_module_cols` returns {} on any error; `chembl_release` returns 'ChEMBL'; `_dmso_offset` leaves lfc_vs_dmso NaN;
  `dl_mat` returns NaN arrays for DD_A / DD_Az / DD_beta / DD_rcor when missing or mis-shaped. Each is at most a log line.
- Rule: C9 silent failure; request "DO NOT HIDE INFO".
- Disposition: FIX — info.json `missing_inputs` lists each missing file and the columns it leaves empty; a mis-shaped
  numeric input is an error; README states it.
- Area: tables

### TABLES-43 — C7 — tahoemap/tables.py:1390-1409, 1955-1958, 2065
- Code: `altered = set(cid[cl["Driver_Gene_Symbol"].astype(str).str.strip().str.upper() == "TP53"])`;
  `lt["tp53_status"] = tp53` with words 'altered' / 'not recorded' / 'unknown' (TP53_NOT_RECORDED comment "presumed wild
  type"); info.json tp53_source, tp53_counts. A genotype annotation, matched by a gene symbol, in the numeric
  lines.parquet. Also C1 ("presumed wild type").
- Rule: D2 (genotype comparisons in a separate cross-reference table, no grades); A2; A5.
- Disposition: XREF — the genotype part of xref writes the line's TP53 metadata rows verbatim (source columns, no
  status words); lines.parquet has no tp53 column.
- Area: validate-genotype

### TABLES-44 — C1 — tahoemap/tables.py:184, 1412-1423, 1934
- Code: `if not act[-1]: return "low dose only (noise?)"` — an interpretation ("noise?") written into
  drugs.parquet lowest_active_dose; the value mixes dose keys and words.
- Rule: A5.
- Disposition: NUMBERS-ONLY — write n_sig per dose (already n_sig_by_dose) and the index of the lowest dose from which
  every higher dose has >= MIN_ACTIVE_GENES (10) significant genes (-1 none), with the rule in the schema.
- Area: tables

### TABLES-45 — C9 — tahoemap/tables.py:1433, 1701
- Code: `("n_wells", pa.int8())`, `dd_n_wells[di].astype(np.int8)`: values above 127 wrap silently.
- Rule: C9 silent failure (design with more wells per drug-dose, or the vehicle if ever included).
- Disposition: SCHEMA — int16 in the FileSpec; dtype checked by the schema test.
- Area: tables

### TABLES-46 — C5 — tahoemap/tables.py:1427-1434, 1693-1697
- Code: drug_effects `lfc` / `fold` are DD_lfc (log2 CPM minus the line's plate median, minus the composition shift,
  minus the well-position effect); no DD_lfc_W0 (without the well-position correction) or fold_W0 column.
- Rule: D1; brief 3.4 (DD_lfc_W0).
- Disposition: TWIN — add lfc_W0, fold_W0 (role twin) from atlas DD_lfc_W0.
- Area: tables

### TABLES-47 — C5 — tahoemap/tables.py:1429-1430, 1506-1507, 1696
- Code: `z` is DD_z divided by the gene's plate factor ("widened on noisy plates"); `q_up` / `q_down` are BH q of those
  z; `sig_up = (qu < Q_CUT) & (lfc >= LFC_MIN)` builds every call (n_dd_up / n_dd_down, gmt, top_up, neighbour rule)
  from the scaled values; no z_unscaled, q unscaled or call_unscaled anywhere in the tables.
- Rule: D1; brief 3.4 (z_unscaled, call_unscaled, q unscaled).
- Disposition: TWIN — z_unscaled, q_up_unscaled, q_down_unscaled (from the atlas twins), n_dd_up_unscaled /
  n_dd_down_unscaled and unscaled call sets.
- Area: tables

### TABLES-48 — C9 — tahoemap/tables.py:1430, 1616, 1696
- Code: `("q_up", pa.float32())`, best_*_q float32: q below ~1e-45 is stored as 0 (common.Q_ZERO note), so order among
  the strongest results is lost.
- Rule: brief lesson "q underflow: write log10_q beside q; print q via the log10 form".
- Disposition: SCHEMA — add log10_q_up / log10_q_down (float64 or float32 of the log) beside q in drug_effects and
  genes; README prints q via the log10 form.
- Area: tables

### TABLES-49 — C9 — tahoemap/tables.py:1473-1479
- Code: when `tensor/line_measured.npy` is missing, `measured = measured_mask(expr[:, :gK], line_cpm[:, :gK], ...)`
  is recomputed without the tensor's low-count rule ("low-count profiles are not - rerun 'tensor'"), a logged
  compatibility path giving different results.
- Rule: C9 (silent difference); the rebuild reruns from build.
- Disposition: FIX — require the file (error naming the stage); no compatibility path.
- Area: tables

### TABLES-50 — C3 — tahoemap/tables.py:1498, 1581
- Code: `noise = np.array([bool(A.NOISE_RNA_RE.match(s)) for s in symbol], dtype=bool)`; `gtab["noise_rna"] = noise`: a
  name-pattern class (7SK, snoRNA, MT-, RP pseudogenes, histones, ENSG-only names) in the numeric genes table.
- Rule: A1, A2 (name patterns are cross-references, applied as flags only).
- Disposition: XREF — the xref layer writes 'symbol matches NOISE_RNA_RE' as a name-rule flag (rule-caused difference
  in variant K).
- Area: tables

### TABLES-51 — C3 — tahoemap/tables.py:1510-1511
- Code: `sig3[:, noise] = 0` before `neighbour_wells`: noise-class genes by name are not counted in nb_n_sig, shared,
  share, top_share, so the neighbour flags change when genes are renamed.
- Rule: A1.
- Disposition: LABEL-FREE — the neighbour flag rule counts every gene; no name pattern.
- Area: tables

### TABLES-52 — C4 — tahoemap/tables.py:1518-1526
- Code: `clean = ~pu & ~other_art[:, None] & (~cc_dd[:, None] | cc_clear) & (~nb_art[:, None] | ~nb_mask)` (Dn x gK
  bool): one matrix of flag results that selects rows and values in genes, line_effects, drug_line_top, the per-line
  cut and response_sd (TABLES-10, -37, -39, -54, -56, -62, -64, -66).
- Rule: A3.
- Disposition: FLAG — the matrix lives only in the flag layer (flag ids per item); numeric code does not receive it.
- Area: tables

### TABLES-53 — C1 — tahoemap/tables.py:1430, 1591-1592, 1767-1772, 1818, 1840, 1962, 1979, 2062, 2066-2069
- Code: output names with the word 'clean': drug_effects `clean`, genes `n_dd_up_clean`, `n_dd_down_clean`,
  `best_clean_up_*`, `best_clean_down_*`, line_effects `best_up_clean_all`, `best_down_clean_all`, drug_line_top `clean`,
  lines `n_dd_depleted_clean`, drug_line_response `clean`, info.json `drug_effects_clean`, `genes_with_clean_inducer`.
- Rule: A5 lists "clean" by name.
- Disposition: NUMBERS-ONLY — flag columns named by what they count (e.g. `n_artifact_level_flags`, `flag_ids`);
  no 'clean' in any output.
- Area: tables

### TABLES-54 — C4 — tahoemap/tables.py:1589-1592
- Code: `gtab["n_dd_up_clean"] = (sig_up & clean).sum(axis=0).astype(np.int32)` (and down): counts over a flag-defined
  subset in the numeric genes table.
- Rule: A3 (flag tallies only in flag columns).
- Disposition: FLAG — keep as a flag tally column (role flag_tally) in the flag layer; genes.parquet keeps n_dd_up /
  n_dd_down over every drug-dose.
- Area: tables

### TABLES-55 — C8 — tahoemap/tables.py:1594-1599
- Code: `b = np.argmax(S, axis=0)` picks the first maximum: genes best_up_* / best_down_* tie-break by drug-dose row
  (drug-name order). Also C3.
- Rule: A6.
- Disposition: LABEL-FREE — ties by `keys.dd_key`; a `best_up_tied` count column.
- Area: tables

### TABLES-56 — C4 — tahoemap/tables.py:1600-1607, 1766-1772
- Code: `Zc_up = np.where(finz & clean, z, -np.inf)`; `bcu = best(Zc_up)`; best_clean_up_* / best_clean_down_* (dd, drug,
  dose, fold, z, q, flags, n_lines_up / n_lines_down, pattern): a row chosen because of flags.
- Rule: A3.
- Disposition: FLAG — move to a flag-record file ("best among items without an artifact-level flag"), or DELETE; the
  numeric genes table keeps best_up / best_down over every drug-dose.
- Area: tables

### TABLES-57 — C5 — tahoemap/tables.py:1609-1624, 1589-1590
- Code: genes.parquet best_up_* / best_down_* fold, z, q and n_dd_up / n_dd_down come from DD_lfc, DD_z (scaled),
  DD_qup / DD_qdn; no fold_W0, z_unscaled, q unscaled or unscaled counts.
- Rule: D1.
- Disposition: TWIN — add the twins beside each value; the unscaled best (argmax of z_unscaled) as its own columns.
- Area: tables

### TABLES-58 — C2 — tahoemap/tables.py:1566-1581
- Code: genes.parquet rows are the gene columns the atlas kept (`gK = int((genes["kind"] == "gene").sum())`; the atlas
  keeps tokens with pooled CPM >= MIN_CPM = 2.0, atlas_core.py:42, 890) with col,
  symbol, label, ensembl_id, token, pooled_cpm, ...; no `reads_total`, no 'no reads in the source' flag, no `gene_key`,
  `data_digest` or `gene_key_tie_group`.
- Rule: D5 ("every gene token is kept in every layer"; zero-read tokens flagged 'no reads in the source'); brief 3.2
  keys.py.
- Disposition: SCHEMA — genes.parquet has one row per token of the source vocabulary (G), with reads_total, gene_key,
  data_digest, tie group, and the zero-read flag in the flag layer.
- Area: tables

### TABLES-59 — C7 — tahoemap/tables.py:1582-1588
- Code: `mod_col = {s: int(c) for s, c, k in zip(genes["symbol"], genes["col"], genes["kind"]) if k == "module"}`;
  `gtab[name] = _corr_with(Wd[:, :gK], Wd[:, mod_col[mod]])` for 'S_PHASE' / 'G2M_PHASE': correlation with a module
  defined by a published symbol list, found by its symbol. Also C3.
- Rule: A1, A2, brief 3.6.
- Disposition: XREF — corr_with_S / corr_with_G2M computed in the xref effects part.
- Area: reference-xref

### TABLES-60 — C2 — tahoemap/tables.py:1665-1669 (mask from tensor.py AMB_FRAC = 0.25)
- Code: `Z = np.where(meas, Z, np.nan)`, `X = np.where(meas, X, np.nan)`: per-line values of lines below 25% of the gene's
  pooled CPM (or outside the atlas expr_mask) are hidden in every per-line output (the tensor stage already writes NaN
  there).
- Rule: A4, D5 (every token in every layer), request "DO NOT HIDE INFO".
- Disposition: FLAG — the tensor writes the per-line values; `expressed` becomes a flag column; tables stops re-masking.
- Area: core

### TABLES-61 — C2 — tahoemap/tables.py:216, 1675
- Code: `rl_ss += np.square(np.clip(np.where(fin, Z, 0.0), -RMS_CLIP, RMS_CLIP)).sum(...)` (RMS_CLIP = 10): rms_z is
  computed from capped values.
- Rule: A4 (no value capped without the uncapped one).
- Disposition: TWIN — write rms_z_unclipped beside rms_z (role twin, definition in the schema).
- Area: tables

### TABLES-62 — C4 — tahoemap/tables.py:1716-1722
- Code: `Xc = np.where(cl, X, np.nan).transpose(0, 2, 1)`: line_effects response_sd uses only clean drug-doses.
- Rule: A3.
- Disposition: FIX — response_sd over every drug-dose with a value (flag-free), with `response_sd_n`.
- Area: tables

### TABLES-63 — C2 — tahoemap/tables.py:171, 1722
- Code: `sd_l[g0:g1] = np.where(k >= MIN_SD_DD, 1.4826 * mad, np.nan)` (MIN_SD_DD = 10): a minimum-size filter hides the
  value.
- Rule: A4; brief 1 "tests carry no minimum-size filters".
- Disposition: UNCAP — write the value for k >= 2 with k beside it.
- Area: tables

### TABLES-64 — C4 — tahoemap/tables.py:1724-1738, 1786-1800
- Code: `for scope, Mh in (("all", hit), ("clean", hit & cl))`; the un-suffixed line_effects columns `n_dd_up`,
  `n_dd_down`, `best_up_*`, `best_down_*` are the clean scope; the '_all' columns are every drug-dose.
- Rule: A3.
- Disposition: FLAG — the un-suffixed counts and bests are over every drug-dose; clean-scope counts move to flag-tally
  columns and clean-scope bests to a flag-record file.
- Area: tables

### TABLES-65 — C8 — tahoemap/tables.py:1732
- Code: `b = S.argmax(axis=1)` per (gene, line): ties in per-line z pick the first drug-dose row. Also C3.
- Rule: A6.
- Disposition: LABEL-FREE — ties by `keys.dd_key`, tie count column.
- Area: tables

### TABLES-66 — C4 — tahoemap/tables.py:1743-1756
- Code: `idc, vlc = _top_k(np.where(passz & cl, sZ, -np.inf).reshape(c, Dn * L), TOP_CELLS)`; `new = np.isfinite(vlc) &
  ~(idc[:, :, None] == idx[:, None, :]).any(axis=2)`: drug_line_top gains rows because they are clean.
- Rule: A3 (no row depends on a flag).
- Disposition: FLAG — these rows move to a flag-record file; drug_line_top rows depend on values only (TABLES-67).
- Area: tables

### TABLES-67 — C2 — tahoemap/tables.py:182, 1741-1742
- Code: `idx, vals = _top_k(F, TOP_CELLS)` (15 per gene and direction); the number of cells beyond the cut is not
  written and the full list is not saved (only the tensor holds it).
- Rule: A4 ("Capped lists state 'k of N' and the full list is saved elsewhere").
- Disposition: UNCAP — add n_cells_beyond_cut (N) per gene and direction; name tensor DDL_z / DDL_lfc (or a partitioned
  full-cell file) as the full list in the schema and README.
- Area: tables

### TABLES-68 — C8 — tahoemap/tables.py:1746-1749, 1755
- Code: in-top rows get positional ranks `k_ + 1` (tied z get different ranks by partition order); extra rows get
  `np.maximum(idx.shape[1] + 1, 1 + (F[m] > vlc[m, j][:, None]).sum(axis=1))` (tied z share a rank): two tie rules in
  one rank column, ties not marked.
- Rule: A6.
- Disposition: TEST — one rank rule (competition rank on value, ties marked by a `rank_tied` column); test_invariance P
  checks it.
- Area: tables

### TABLES-69 — C5 — tahoemap/tables.py:1798, 1815, 1838-1839
- Code: line_effects best_*_lfc / best_*_z and drug_line_top lfc, z, pooled_lfc, pooled_z come from DDL_lfc, DDL_z,
  DD_lfc, DD_z (corrected and scaled); no DDL_lfc_W0, unscaled z or DD_lfc_W0 twins.
- Rule: D1; brief 3.4 (DDL_lfc_W0).
- Disposition: TWIN — add lfc_W0, z_unscaled, pooled_lfc_W0, pooled_z_unscaled.
- Area: tables

### TABLES-70 — C1 — tahoemap/tables.py:1836
- Code: `"direction": np.where(ts > 0, "up", "down")`: the sign of the per-line z the cell was ranked by.
- Rule: A5 (signs as verdicts).
- Disposition: KEEP — it states which sign of the number was ranked, not a verdict; the schema defines it as sign(z).
- Area: tables

### TABLES-71 — C4 — tahoemap/tables.py:169-170, 1864, 1961, 1978
- Code: `untrusted = np.array([any(u in set(f.split("; ")) for u in ABUNDANCE_UNTRUSTED) for f in dd_flags], ...)`;
  `lt["n_dd_depleted"] = np.where(meas_l, (depleted & ~untrusted[:, None]).sum(axis=0), -1)`: flags remove drug-doses
  from a numeric count; abundance_trusted is a flag-derived column in the numeric table.
- Rule: A3.
- Disposition: FLAG — abundance_trusted is a flag column; n_dd_depleted counts every drug-dose; the trusted-only count
  is a flag tally.
- Area: tables

### TABLES-72 — C4 — tahoemap/tables.py:1518, 1962, 1979
- Code: `lt["n_dd_depleted_clean"] = np.where(meas_l, (depleted & ~art_dd[:, None]).sum(axis=0), -1)` and
  drug_line_response `"clean": np.repeat(~art_dd, L)`.
- Rule: A3, A5.
- Disposition: FLAG — flag tally / flag column in the flag layer.
- Area: tables

### TABLES-73 — C1 — tahoemap/tables.py:168, 1865, 1977
- Code: `depleted = np.nan_to_num(DAz, nan=np.inf) <= DEPLETE_Z` (-3.0): the word 'depleted' as a boolean verdict in
  drug_line_response and the basis of lines.n_dd_depleted. Also C4.
- Rule: A5, A3.
- Disposition: FLAG — an inert flag with its registry threshold; abundance_z stays as the number; lines carries
  n_abundance_z_le_minus3 as a flag tally.
- Area: tables

### TABLES-74 — C5 — tahoemap/tables.py:1862, 1963, 1977-1978
- Code: `DA, DAz, DB, DR = (dl_mat(n) for n in ("DD_A", "DD_Az", "DD_beta", "DD_rcor"))` copied into
  drug_line_response (log2_rel_abundance, abundance_z, response_strength, response_r) and lines.median_response with
  no uncorrected twins.
- Rule: D1; brief 3.4 (abundance_uncorrected, response_uncorrected).
- Disposition: TWIN — copy the atlas twins (abundance_uncorrected, response_uncorrected) beside each.
- Area: tables

### TABLES-75 — C6 — tahoemap/tables.py:1868
- Code: `ddt = dd.copy()`: every drugdose.csv column passes into drugdoses.parquet, with no column list; any source column
  the atlas copies (annotation columns now, a column such as 'gpt-notes-approval' if a source change ever brought it)
  would be published by the numeric stage. Also C7.
- Rule: brief 3.5 ('gpt-notes-approval' never read or copied); A2; schema FileSpec per file.
- Disposition: SCHEMA — drugdoses.parquet columns come from an explicit FileSpec list; the schema test fails on an
  unlisted column.
- Area: tables

### TABLES-76 — C2 — tahoemap/tables.py:183, 1873-1876
- Code: `idx, vals = _top_k(np.where(sig & finz, sign * z, -np.inf), TOP_GENES)` and `ddt[name] = ["; ".join(f"{label[g]}
  ({2.0 ** float(lfc[d, g]):.2f}x)" ...)]`: 15 gene labels with a formatted fold in one text cell, no "k of N"; ties by
  column order (TABLES-41).
- Rule: A4; A6.
- Disposition: UNCAP — state "k of N" (N = n_genes_up / n_genes_down) in a count column; the full list is drug_effects
  (all rows after TABLES-05) and the gmt; gene keys rather than formatted text.
- Area: tables

### TABLES-77 — C3 — tahoemap/tables.py:1495, 1870, 1929
- Code: `ddt.insert(3, "salt_base", salt)` and `"salt_base": T.salt_base(name)`: a name-rule column in the numeric
  drugdoses / drugs tables (direction.py:942 reads it from drugdoses.parquet).
- Rule: A1, A2 (name rules belong to xref).
- Disposition: XREF — salt_base is an xref name-rule column; numeric consumers use the design drug key.
- Area: tables

### TABLES-78 — C6 — tahoemap/tables.py:1887-1888, 1938
- Code: `cls_text = {d: M.class_text(out, d) for d in drugs}`; drugdoses / drugs `mechanism_classes`: classes from
  drug_classes.json constants, ChEMBL rules and ATC rules (AI-compiled), with the word 'mechanism'. Also C7, C1.
- Rule: brief 3.6; A2; A5.
- Disposition: OPTION-OFF — off by default; with `--with-suite-lists` written in the xref layer, labelled as suite
  lists.
- Area: reference-xref

### TABLES-79 — C2 — tahoemap/tables.py:1898-1903
- Code: `resp = np.flatnonzero((sig_up | sig_dn).sum(axis=0) >= RESPONSIVE_MIN_DD)` (3); `if resp.size < 50: resp = cols`;
  `zr = np.nan_to_num(z[:, resp].astype(np.float64))`: a threshold decides the gene set of signature_r_between_doses,
  a size switch replaces it, and missing z are set to 0.
- Rule: A4 (thresholds that decide presence); C9 (imputation not stated).
- Disposition: UNCAP — cosine over every gene with a value at both doses (pairwise complete), with n_genes used; a
  second column over the responsive set if wanted, with its definition.
- Area: tables

### TABLES-80 — C3 — tahoemap/tables.py:1917
- Code: `for name in sorted(drugs):` drugs.parquet rows in alphabetical order of the drug name.
- Rule: A6 (orders by label-free keys).
- Disposition: LABEL-FREE — rows ordered by the drug key from keys.py (the name stays a label column).
- Area: tables

### TABLES-81 — C8 — tahoemap/tables.py:1920
- Code: `bi = r[np.lexsort((-dd_conc[r], -ns))[0]]`: best_dose = most significant genes, tie -> higher concentration.
- Rule: A6 (ties by data or marked).
- Disposition: KEEP — the tie-break uses the design (conc), not a label; add `best_dose_tied` (number of doses with the
  same count).
- Area: tables

### TABLES-82 — C2 — tahoemap/tables.py:1921
- Code: `sim = [float(zr[a] @ zr[b] / (nrm[a] * nrm[b])) for a, b in zip(r[:-1], r[1:])]`: only consecutive dose pairs
  (low-mid, mid-high); the low-high pair is never written.
- Rule: A4 (every pair written).
- Disposition: UNCAP — write every dose pair of the drug (3 pairs for 3 doses) with the dose keys of each pair, in a
  long table (drug, dose_a, dose_b, r, n_genes).
- Area: tables

### TABLES-83 — C7 — tahoemap/tables.py:1929-1931, 1868
- Code: drugs.parquet `"targets": meta("targets", r[0]), "moa_fine": ..., "moa_broad": ..., "approved": ...` and the same
  drugdose.csv columns in drugdoses.parquet (via `dd.copy()`): Tahoe drug annotations in the numeric tables.
- Rule: A2.
- Disposition: XREF — the xref layer shows Tahoe's annotation verbatim; numeric tables hold design and numbers only.
- Area: reference-xref

### TABLES-84 — C7 — tahoemap/tables.py:1909-1910, 1940-1943, 1146-1157, 2027, 2043
- Code: `ann = M.drug_annotations(out)`; `**{c: av(c) for c in ("chembl_id", "chembl_name", "chembl_mechanisms",
  "chembl_actions", "chembl_targets", "chembl_matched_by")}`, annotation_status / annotation_alert / annotation_note;
  info.json annotations and chembl_release.
- Rule: A2; brief 3.3.
- Disposition: XREF — these columns and counts are written by the xref layer only.
- Area: reference-xref

### TABLES-85 — C7 — tahoemap/tables.py:155, 1949-1951
- Code: `DD_FROM_DRUGS = ("chembl_mechanisms", "annotation_alert")`; `ddt[c] = [by.get(str(x), "") for x in dd_drug]`:
  ChEMBL text copied onto every drug-dose row of the numeric table, joined by drug name.
- Rule: A2.
- Disposition: XREF — the xref drug-dose view carries them; DD_FROM_DRUGS removed (tests/checks.py reads it).
- Area: tables

### TABLES-86 — C7 — tahoemap/tables.py:1956
- Code: `lt = lines.copy()`: lines.parquet carries lines.csv annotation columns (Organ, drivers, driver_changes,
  Cell_ID_DepMap) beside the numbers; 'driver' is an A5 word.
- Rule: A2, A5.
- Disposition: XREF — annotation columns move to the xref line view under their source column names; lines.parquet
  keeps line key, design and counts.
- Area: tables

### TABLES-87 — C7 — tahoemap/tables.py:1868 (columns S_PHASE_lfc, S_PHASE_z, G2M_PHASE_lfc, G2M_PHASE_z, PROTEASOME_lfc, PROTEASOME_z; documented 2292-2295)
- Code: drugdoses.parquet copies the atlas module columns: S / G2M from the Tirosh symbol lists, PROTEASOME from
  `tlib.PROTEASOME_RE` (`^(PSMA[1-7]|PSMB[1-7]|PSMC[1-6]|PSMD[1-9]|PSMD1[0-4])$`) minus PROTEASOME_EXCLUDE
  (atlas_core.py:640-643). Also C3.
- Rule: A1, A2, brief 3.6 (the proteasome rule is a suite list, off by default).
- Disposition: XREF — module scores are computed in xref (published lists by symbol; the proteasome rule only with
  `--with-suite-lists`).
- Area: core

### TABLES-88 — C2 — tahoemap/tables.py:1995, 1999
- Code: `"plate_factor": float(fac.max()) if fac.notna().any() else np.nan`: plates.parquet keeps only the largest of the
  plate's group factors.
- Rule: A4 (values not hidden by a summary).
- Disposition: UNCAP — write one row per (plate, plate-scale group) with its factor (or name atlas plate_scale.csv as
  the full list and add n_groups); the max stays as a labelled summary.
- Area: tables

### TABLES-89 — C3 — tahoemap/tables.py:1461, 1998 (source tlib.py:55 `UNRELIABLE_PLATES = ("plate13",)`)
- Code: `unreliable = list(ix["info"].get("unreliable_plates", []))`; plates.parquet `unreliable`; wells on these plates
  are left out of pooled drug-doses (atlas) and of the neighbour test (TABLES-14). The default list names a plate.
- Rule: A1 (no name or curated list influences a number); A3.
- Disposition: FLAG — an unreliable plate is a flag decided from data or a user option, never a default name list;
  pooled values computed with every plate, the twin without the flagged plate if wanted.
- Area: core

### TABLES-90 — C2 — tahoemap/tables.py:1988-2003, 2009
- Code: failed wells (`failed_wells.csv`) are named in plates.parquet failed_wells but are not rows of wells.parquet
  (wells.csv holds analysed wells only); plates n_wells "failed wells excluded".
- Rule: A4 ("Every ... well ... is written").
- Disposition: UNCAP — wells.parquet has every well of every plate with a 'failed' flag; owner of the exclusion is the
  atlas.
- Area: core

### TABLES-91 — C9 — tahoemap/tables.py:1998
- Code: `bool(w["unreliable_plate"].any())` raises KeyError when wells.csv has no unreliable_plate column
  (`read_effects_index` converts it only when present; `well_pairs` checks `if "unreliable_plate" in w`).
- Rule: C9.
- Disposition: FIX — the schema makes the column required (or the code checks it as well_pairs does).
- Area: tables

### TABLES-92 — C9 — tahoemap/tables.py:2011-2013
- Code: `wt["umi_total"] = umi if umi is not None and len(umi) == N else np.nan`: a missing or mis-sized
  tensor/well_umi.npy gives NaN with no log.
- Rule: C9.
- Disposition: FIX — error on a length mismatch; record a missing file in info.json missing_inputs.
- Area: tables

### TABLES-93 — C1 — tahoemap/tables.py:2066-2069
- Code: info.json `"genes_with_clean_inducer"` / `"genes_with_clean_repressor"`: verdict words 'inducer' / 'repressor'
  and a flag-based count. Also C4.
- Rule: A5, A3.
- Disposition: NUMBERS-ONLY — `n_genes_with_sig_up_dd` / `n_genes_with_sig_down_dd` over every drug-dose; flag-based
  variants as flag tallies.
- Area: tables

### TABLES-94 — C9 — tahoemap/tables.py:2056-2059
- Code: `if undocumented: log(f"  WARNING: columns without a description in README.md: ...")`: a column without a
  definition ships anyway.
- Rule: brief 3.2 (schema: one FileSpec per file with every column); A5 (numbers with definitions).
- Disposition: TEST — test_contract schema_complete fails on any written column without a FileSpec entry and definition.
- Area: tables

### TABLES-95 — C3 — tahoemap/tables.py:1568, 1691, 1780-1781, 1831, 1967-1968, 1190 (row orders)
- Code: genes.parquet in col order, drug_effects by (col, z desc) with ties in drug-dose row order (`order =
  np.lexsort((-z[di, g], g))`), line_effects by (col, line), drug_line_top by (col, direction, rank),
  drug_line_response by (dd, line), gmt by dd: col, dd and line orders are genes.csv / drugdose.csv (sorted by drug
  name) / lines.csv (sorted by line id) orders, i.e. label orders. Also C8.
- Rule: A6; A1 (P variant: permuted order gives identical output up to relabelling).
- Disposition: LABEL-FREE — add gene_key / dd_key / line_key columns and sort by them (ties marked); col / dd / line
  stay as join keys.
- Area: tables

### TABLES-96 — C1 — tahoemap/tables.py:2079-2118
- Code: shared doc strings: `_FC` / README "(the typical treated well; most drugs leave most genes alone)"; DMSO_DOC
  "A sign check, not a replacement: when most drugs on a plate raise a gene, lfc reads lower than lfc_vs_dmso";
  FLAGS_DOC / CLEAN_DOC (the 'clean' and 'artifact' vocabulary); `_BEST` flags text.
- Rule: A5; brief lesson on README texts.
- Disposition: NUMBERS-ONLY — definitions (formula, baseline, units) only.
- Area: tables

### TABLES-97 — C9 — tahoemap/tables.py:2093-2095
- Code: DMSO_DOC states "DMSO wells are always H11/H12, plate13 B11/B12" as fixed text in every run's README; it is not
  computed from the wells table and names a plate. Also C3.
- Rule: C9 (stale or wrong on other data); A1.
- Disposition: FIX — generate the vehicle well positions per plate from wells.parquet (is_dmso) or drop the sentence
  (plates.parquet dmso_wells holds them).
- Area: tables

### TABLES-98 — C1 — tahoemap/tables.py:2121-2160
- Code: `_gene_docs`: corr_with_S "near 1 = the gene moves with the S-phase share of cells"; noise_rna "read their drug
  responses with care"; up_specificity_z_gap "large = one compound stands out"; cc_slope_S "how much of a cell-cycle
  shift reaches the gene (~1: it moves like the module; ~0: unaffected)".
- Rule: A5.
- Disposition: NUMBERS-ONLY — formulas and units only.
- Area: tables

### TABLES-99 — C1 — tahoemap/tables.py:2173-2271
- Code: DOCS drug_effects / line_effects / drug_line_top: n_lines_up "where the pooled effect shows up"; drug_line_top
  "Responses confined to a few lines, which the pooled tables miss, show up here" and "so that flagged cells never push
  the clean ones out"; best_up_flags "clean, so only caveats".
- Rule: A5.
- Disposition: NUMBERS-ONLY.
- Area: tables

### TABLES-100 — C1 — tahoemap/tables.py:2272-2345
- Code: DOCS drugdoses: replicate_r "(wells agree?)"; cells_log2_best_well "('toxic' needs it < -0.5)"; flags "a class
  caveat, not a technical or artifact flag"; nb_tier "probably a real class effect"; nb_alert "the rule's finding in
  plain words"; annotation_alert "where Tahoe's and ChEMBL's annotations of the drug disagree".
- Rule: A5; A2 (annotation docs belong to xref).
- Disposition: NUMBERS-ONLY — definitions; annotation columns documented in the xref README.
- Area: tables

### TABLES-101 — C1 — tahoemap/tables.py:2346-2376
- Code: DOCS drugs: signature_r_between_doses "near 1 = the same response growing with dose"; lowest_active_dose "'low
  dose only (noise?)'"; doses_share_a_plate "(usually False: each dose sits on its own plate)"; annotation_status /
  alert word lists.
- Rule: A5.
- Disposition: NUMBERS-ONLY.
- Area: tables

### TABLES-102 — C1 — tahoemap/tables.py:2377-2398
- Code: DOCS lines: tp53_status "presumed wild type, not confirmed"; n_dd_depleted "(depletion is what makes them
  toxic)"; median_response "1 = a typical line, 0 = no response"; drivers "driver genes".
- Rule: A5, D2.
- Disposition: NUMBERS-ONLY — definitions; genotype text only in the xref genotype README.
- Area: tables

### TABLES-103 — C1 — tahoemap/tables.py:2399-2436
- Code: DOCS drug_line_response: log2_rel_abundance "compositional (when one line dies the others rise); short for
  cytostatic drugs"; sel_z "how far this line stands out"; selective; depleted "the line is depleted against the
  others"; abundance_trusted "cell counts can be trusted".
- Rule: A5.
- Disposition: NUMBERS-ONLY.
- Area: tables

### TABLES-104 — C1 — tahoemap/tables.py:2437-2471
- Code: DOCS plates / wells: failed_wells "excluded as technical failures (< 1/8 of the plate's typical cells while the
  drug did fine elsewhere)"; unreliable "plates named unreliable"; position_not_correctable "no position correction".
- Rule: A5.
- Disposition: NUMBERS-ONLY — the numeric rule (cells < 1/8 of the plate median, and the condition on other wells of the
  drug) without "technical failures" / "did fine".
- Area: tables

### TABLES-105 — C1 — tahoemap/tables.py:2479-2509
- Code: `_calibration_text`: "(e.g. a p53 response in the TP53-wild-type lines only)" — a genotype and a biological
  response quoted in the numeric README; "low counts make the lower tail heavier" (a cause).
- Rule: A5, D2.
- Disposition: NUMBERS-ONLY — the calibration formula, constants and this run's tails only.
- Area: tables

### TABLES-106 — C1 — tahoemap/tables.py:2512-2551
- Code: `_cell_cycle_text`: "the rule doubles them to be safe"; "the shift is what moves them, so few should be
  cleared"; hard-coded example "TRIM72 (MG53) has slopes bS +0.50, ... Idarubicin 5 uM raises it 12.2x ... Classic
  cell-cycle genes ... Over the 46 drug-doses ... clears 131,683 of 193,346" printed in every run's README whatever the
  data. Also C9 (fixed numbers from one past run).
- Rule: A5; C9.
- Disposition: DELETE — the example paragraph; the rest becomes the xref cell-cycle definition (TABLES-11).
- Area: tables

### TABLES-107 — C1 — tahoemap/tables.py:2563-2614
- Code: `_neighbour_text`: "can share a signal: liquid carried over, or a local problem"; "A real drug effect shows at
  the drug's higher doses"; "it is probably a real class effect"; the RMC-6236 / Trametinib / ETV5 example; "(an upper
  bound: far pairs include real class copies)"; the Citalopram / Clobetasol example.
- Rule: A5.
- Disposition: NUMBERS-ONLY — the flag rule as definitions in docs/flags.md (generated from the registry); DELETE the
  examples.
- Area: tables

### TABLES-108 — C6 — tahoemap/tables.py:2617-2643
- Code: `_classes_text` prints drug_classes.json class 'why' and 'source' text, not_members reasons and
  `FLAG_TEXT[TL_RISE]` into the numeric README ("Some rules need a drug's mechanism class").
- Rule: brief 3.6; D3 spirit (AI-written prose not published as suite text); A5.
- Disposition: DELETE — from the tables README; with `--with-suite-lists` the xref README lists the suite lists as
  labelled data.
- Area: tables

### TABLES-109 — C7 — tahoemap/tables.py:2646-2661
- Code: `_annotation_text`: the Tahoe / ChEMBL annotation section with this run's ChEMBL counts in the tables README.
- Rule: A2.
- Disposition: XREF — moves to the xref README.
- Area: reference-xref

### TABLES-110 — C1 — tahoemap/tables.py:2664-2677, 2089-2092
- Code: `_dose_plate_section` / DOSE_PLATE: "Each dose of a drug sits on its own plate ... so the pattern compares plates
  as much as doses. A change between doses can be a plate difference", with this run's counts.
- Rule: A5; request "If there is a reason to doubt, do not remove, rather alert".
- Disposition: KEEP — a design fact computed from the wells table (dose and plate confounded), stated with counts; keep
  the counts, drop "can be" wording if the reviewer asks.
- Area: tables

### TABLES-111 — C1 — tahoemap/tables.py:2690-2722
- Code: `readme` header: "**Clean** = no artifact flag ...", "Soft caveats that do not make a value unclean",
  "**Flagged values are kept**: ... only estimates (the per-line |z| calibration, response_sd, the cell-cycle slopes)
  leave artifact-flagged drug-doses out".
- Rule: A5; A3 (the text documents flag impact).
- Disposition: NUMBERS-ONLY — after TABLES-37, -62, -12 no estimate leaves rows out; the header states keys, baseline
  and units only.
- Area: tables

### TABLES-112 — C1 — tahoemap/common.py:50-66 (written by tables.py:2688, 2640)
- Code: `FLAG_TEXT` entries quoted in the tables README: NB_FLAG "The signal may have come from that well (carried over,
  or a local problem ...)"; NB_CLEARED "this value is not under that suspicion"; TL_RISE "Read it as possible mRNA
  stabilisation, not as activation of the gene's pathway".
- Rule: A5; brief "Registry texts and templates avoid interpretation words".
- Disposition: NUMBERS-ONLY — flag texts move to `flags_registry.json` templates with numbers and definitions only.
- Area: contract

### TABLES-113 — C1 — tahoemap/common.py:37-48, 68-70
- Code: `ARTIFACT_FLAGS = ("toxic", "transcription drop", "cell-cycle shift", ..., NB_FLAG)` and `CAVEAT_FLAGS`: a split
  into 'artifact' (makes a value unclean) and 'caveat' — a grade of flags, with 'artifact' and 'toxic' as verdict words;
  `has_artifact` drives every clean value in tables.
- Rule: A5 (grades), A3.
- Disposition: FLAG — the registry gives each flag an id, rule, source and level as data; no code path outside the flag
  layer reads levels.
- Area: contract

### TABLES-114 — C7 — tahoemap/common.py:33
- Code: `STAGES = ["build", "effects", "tensor", "reference", "tables", ...]`: reference runs before tables so that tables
  can read it.
- Rule: brief 3.3 (order build, effects, tensor, tables, embed, relations, graph, comparisons, then reference, xref);
  A2.
- Disposition: XREF — new stage order in `cli.py` / `common.py`; `xref_registry.check_numeric_tree` checks that tables
  reads no reference/ or xref/ path.
- Area: contract

### TABLES-115 — C6 — tahoemap/mechanisms.py:40, 77-93
- Code: `DATA = os.path.join(..., "data", "drug_classes.json")`; `load_rules` reads the AI-compiled class file (16
  classes, 40 molecule_classes, 20 mechanism_rules, 16 atc_rules, not_members, 9 tahoe_moa_classes, 4 linked_targets,
  action_direction) and every reader applies it by default. Also C1 (the column name `mechanism_classes`, DRUG_COLUMNS
  54-57, uses an A5 word).
- Rule: brief 3.6 (off by default; `--with-suite-lists`, labelled, xref only); A5.
- Disposition: OPTION-OFF — `assign_classes` uses drug_classes.json only when the option is on; output columns named
  `suite_list_classes` with a 'suite list' label.
- Area: reference-xref

### TABLES-116 — C3 — tahoemap/mechanisms.py:41-53, 106-115
- Code: SALT_WORDS (34 words), CATIONS, GREEK, NAME_RULES and `molecule_key` (salt_base, trailing salt words removed,
  Greek spelt out, upper case) match drug names to ChEMBL and to the class constants; direction.py imports SALT_WORDS
  and molecule_key.
- Rule: A1 (no name rule in the numeric core); A2 (allowed in xref); brief lesson on variant K rule-caused differences.
- Disposition: KEEP — xref-only name rules, listed in the registry so test_invariance K reports them as rule-caused;
  no numeric module imports them.
- Area: reference-xref

### TABLES-117 — C1 — tahoemap/mechanisms.py:58, 118-123, 387, 395-396
- Code: `"direction": {"up": "activates", "down": "inhibits"}.get(dr, "")` in drug_mechanisms.parquet, derived from
  ChEMBL action types through drug_classes.json action_direction; `action_direction()` serves direction.py.
- Rule: D2 (no arrows or signs); A5; C6 (the lists are AI-compiled).
- Disposition: DELETE — keep ChEMBL `action_type` verbatim; no derived direction column.
- Area: reference-xref

### TABLES-118 — C1 — tahoemap/mechanisms.py:61, 139-146, 339-341
- Code: `trap_class` ("if info.get("effect") == "trap" and _targets_match(...)"), CLASS_COLUMNS `effect`, `poison`,
  `verb` (e.g. a class 'traps' its target) used by direction.py to read mechanisms into gene results. Also C6.
- Rule: A5; D2; D3 (direction layer replaced).
- Disposition: DELETE — with direction.py; if a suite list keeps them they are labelled suite-list fields with no
  consumer in comparisons.
- Area: reference-xref

### TABLES-119 — C8 — tahoemap/mechanisms.py:150-212
- Code: `_choose`: hits sorted by NAME_RULES index and field, parents `sorted(...)` by ChEMBL id string; `S = S if len(S)
  <= 1 else [p for p in S if named(p)][:1] if sum(map(named, S)) == 1 else []` drops every candidate when several are
  named; precedence rules ('weak' name rules prefer the structure). Also C2 (candidates dropped), C3.
- Rule: A4 (nothing removed; alert instead); A6 (no label sort as a silent choice).
- Disposition: UNCAP — write every candidate ChEMBL id per drug with the route that found it (structure, name rule,
  field); the chosen one is marked by its rule; multiple candidates are a flag, not a drop.
- Area: reference-xref

### TABLES-120 — C1 — tahoemap/mechanisms.py:198-212
- Code: the alert `f"Identity unsure. The {'name' if pick == n else 'PubChem id'} points to {pick} ({pn}); ..."` and the
  status word 'identity unsure'.
- Rule: A5.
- Disposition: NUMBERS-ONLY — flag id `xref_identity_two_candidates` with the two ids and their routes in columns.
- Area: reference-xref

### TABLES-121 — C6 — tahoemap/mechanisms.py:215-234, 283-284, 388, 401-406
- Code: `hit = [x["class"] for x in mrules if _rule_hits(...)]` (regex rules on ChEMBL genes, actions, target names and
  mechanism text) and `if code.startswith(x["prefix"])` (ATC prefixes) assign classes from AI-compiled rules.
- Rule: brief 3.6.
- Disposition: OPTION-OFF — applied only with `--with-suite-lists`, labelled.
- Area: reference-xref

### TABLES-122 — C2 — tahoemap/mechanisms.py:53, 237-241
- Code: `return ", ".join(xs[:SHORT_LIST]) + f" and {len(xs) - SHORT_LIST} more (all {len(xs)}: {what})"` (SHORT_LIST 8).
- Rule: A4.
- Disposition: KEEP — already "k of N" with the full list in drug_mechanisms.parquet; in the xref rebuild the full sets
  are also columns.
- Area: reference-xref

### TABLES-123 — C1 — tahoemap/mechanisms.py:244-251, 454-459
- Code: `_tahoe_direction`: `if re.search(r"\bagonist|activator|inducer", s) and "antagonist" not in s: return "up", fine`
  ... `("unclear", "")`; the 'Action differs' alert compares this parsed direction with ChEMBL's.
- Rule: D2 (no arrows or signs); A5.
- Disposition: DELETE — show Tahoe moa text and ChEMBL action_type verbatim side by side; no parsed direction or
  'Action differs' verdict.
- Area: reference-xref

### TABLES-124 — C2 — tahoemap/mechanisms.py:16-17, 328-335, 389-390
- Code: `if STAB in hit: hit = [x for x in hit if x != DESTAB]` and in `finish`: `dst = list(dict.fromkeys(cls.pop(DESTAB)))`
  — a drug matching both tubulin rules loses its destabiliser membership and the mechanism rows' classes are edited.
  Also C6.
- Rule: A4 ("Nothing should be removed. At most things can be flagged").
- Disposition: OPTION-OFF — with the suite lists on, keep both memberships and add a flag 'both tubulin rules matched'.
- Area: reference-xref

### TABLES-125 — C6 — tahoemap/mechanisms.py:286-287, 319-326
- Code: `notm = {c: {...} for c, x in (rules.get("not_members") or {}).items() ...}`; notes "Not counted as a <label>:
  <reason> (tahoemap/data/drug_classes.json, not_members)": curated exclusions with AI-written reasons. Also C2.
- Rule: brief 3.6; user: "exclusion on the basis that it may be involved in another system is highly subjective".
- Disposition: OPTION-OFF — only with `--with-suite-lists`, as a labelled note; never an exclusion.
- Area: reference-xref

### TABLES-126 — C2 — tahoemap/mechanisms.py:289, 425-432
- Code: `link = [x for x in linked if C & set(x["chembl"]) and T_ & set(x["tahoe"])]`; `if link: status.append("targets
  linked")` replaces the 'Targets differ' alert with a note citing a curated pair list. Also C6.
- Rule: request "If there is a reason to doubt, do not remove, rather alert"; brief 3.6.
- Disposition: OPTION-OFF — the target-set comparison is always written; a linked-target note (suite list) sits
  beside it, never replacing it.
- Area: reference-xref

### TABLES-127 — C6 — tahoemap/mechanisms.py:288, 446-449
- Code: `tc = tahoe_cls.get(r.moa_fine)`; `if tc is not None and known and not tc & set(cls): status.append("mechanism
  differs")`: an AI-compiled map from Tahoe moa text to classes decides an alert.
- Rule: brief 3.6; A5.
- Disposition: OPTION-OFF — only with the suite lists; default output shows both texts verbatim.
- Area: reference-xref

### TABLES-128 — C1 — tahoemap/mechanisms.py:411-461
- Code: status words 'agree', 'targets differ', 'targets differ, same family', 'targets linked', 'ChEMBL lists more
  targets', 'targets overlap', 'only ChEMBL lists targets', 'mechanism differs', 'only ChEMBL gives a mechanism',
  'action differs'; alerts 'Targets differ ...', 'Mechanism differs ...'; notes in prose.
- Rule: A5; D2 (no grades).
- Disposition: NUMBERS-ONLY — set columns (tahoe_targets, chembl_targets, n_both, n_tahoe_only, n_chembl_only,
  shared HGNC groups) and flag ids for the comparisons; prose removed.
- Area: reference-xref

### TABLES-129 — C2 — tahoemap/mechanisms.py:67-68, 96-103, 375
- Code: `UNKNOWN_MECHANISMS = ("unknown",)`: a ChEMBL mechanism text 'Unknown' counts as no mechanism; the row stays in
  drug_mechanisms.
- Rule: A4.
- Disposition: KEEP — ChEMBL's own text is kept verbatim; only a count definition.
- Area: reference-xref

### TABLES-130 — C7 — tahoemap/mechanisms.py:290-297, 307-311, 427
- Code: HGNC UniProt accession -> approved symbol (`acc2sym.setdefault(acc, sym)`) and gene groups
  (`groups[sym.upper()] = set(gg.split("|"))`) for the target comparison.
- Rule: A2 (published references in xref).
- Disposition: KEEP — xref-only use of a published table.
- Area: reference-xref

### TABLES-131 — C3 — tahoemap/mechanisms.py:91-93, 337, 552-559, 562-570
- Code: class lists and class_text in drug_classes.json key order (`sorted(cls, key=lambda k: order.get(k, len(order)))`);
  members sorted by drug name.
- Rule: A6 (orders); xref display only.
- Disposition: KEEP — display order inside the xref layer (suite lists only); no number depends on it.
- Area: reference-xref

### TABLES-132 — C9 — tahoemap/mechanisms.py:503-528
- Code: when reference/drug_*.parquet are missing, `_tables` silently computes `res = assign_classes(drugs, None)[:3]`
  (the constant classes from drug_classes.json) for any caller, so tables, embed, validate, query and vault apply
  the AI-compiled list without the reference stage and without a log. Also C6.
- Rule: C9; brief 3.6.
- Disposition: FIX — readers return empty tables (with a reason) when reference/ is missing; the constant classes
  appear only with `--with-suite-lists` in the xref stage.
- Area: reference-xref

### TABLES-133 — C9 — tahoemap/mechanisms.py:79-82, 514
- Code: `key = os.path.abspath(path)` and `key = (os.path.abspath(out), tuple(stamp(p) for p in paths))`: cache keys
  without normcase / realpath; on Windows one folder spelt with another case or separator gets a second entry.
- Rule: brief section 2 (paths compared with normcase / realpath).
- Disposition: FIX — `os.path.normcase(os.path.realpath(...))` keys.
- Area: reference-xref

### TABLES-134 — C9 — tahoemap/mechanisms.py:522
- Code: `from .reference import tahoe_drugs  # reference imports this module`: a function-level import to break a
  reference <-> mechanisms cycle.
- Rule: brief lesson (modules imported at top by consumers broke when replaced).
- Disposition: KEEP — keep the lazy import; record the cycle so the xref rebuild moves `tahoe_drugs` or this reader
  together with reference.py.
- Area: reference-xref

### TABLES-135 — C2 — tahoemap/mechanisms.py:307-311, 378-381, 476
- Code: `return t, gs, t.get("organism") == "Homo sapiens"` and `if human: C |= g`: chembl_targets and the target-set
  comparison (statuses and alerts) use human target genes only; non-human target genes appear only in
  drug_mechanisms.parquet target_genes, with no count in drug_annotations.
- Rule: A4 (nothing omitted without "k of N").
- Disposition: UNCAP — write chembl_targets_all (every target gene with its organism) and n_nonhuman_targets beside the
  human set; the comparison states which set it used.
- Area: reference-xref

---

# Dependencies

## What tahoemap/tables.py imports
- `atlas_core` (as A): LFC_MIN, Q_CUT, PLATE_SCALE_FLAG, gene_flags, NOISE_RNA_RE; `dose_shape_codes` mirrors
  `atlas_core.dose_shape` (tests compare the two).
- `mechanisms` (as M): classes_by_drug, class_info, class_text, drug_annotations, known_mechanism, load_rules,
  NOT_LOADED (TABLES-03 removes this import).
- `tlib` (as T): salt_base, slot_from_well, fmt_list, read_tables.
- `common`: ARTIFACT_FLAGS, FLAG_TEXT, NB_CLEARED, NB_FLAG, NB_TOP, TL_DD, TL_RISE, has_artifact, log,
  read_effects_index, read_stamp, replace_file, stamp_stage, write_json, write_parquet.
- `tensor`: AMB_FRAC, measured_mask.

## Files tables reads
- atlas/effects: genes.csv, wells.csv, drugdose.csv, lines.csv, plates.csv, info.json, DD_lfc.npy, DD_z.npy,
  DD_qup.npy, DD_qdn.npy, DD_poseff.npy, DD_posunc.npy, plate_scale_gene.npy, plate_offset.npy, line_cpm.npy,
  expr_mask.npy, W2.npy, modules.json, DD_A.npy, DD_Az.npy, DD_beta.npy, DD_rcor.npy, plate_scale.csv,
  failed_wells.csv; atlas/file_index.json (Tahoe gene and cell-line metadata files).
- tensor: DDL_z.npy, DDL_lfc.npy (float16 at e1e107c), line_measured.npy, well_umi.npy.
- reference: drug_annotations.parquet, drug_mechanisms.parquet, drug_classes.parquet (through mechanisms),
  sources.json (TABLES-03, TABLES-114 remove these reads).
- tahoemap/data/drug_classes.json (through mechanisms).
- stages stamp of 'tables' itself (`_tables_v5`).

## Files tables writes (OUT/tables/, stamp version 7)
- genes.parquet (key col int32), drug_effects.parquet (col int32, dd int32; DRUG_EFFECTS_SCHEMA), line_effects.parquet
  (col int32, line int16), drug_line_top.parquet (col, direction, rank, dd, line), drugdoses.parquet (dd int32),
  drugs.parquet (drug), lines.parquet (line int16), drug_line_response.parquet (dd int32, line int16), plates.parquet
  (plate), wells.parquet (w int32), drugdose_signatures.gmt, README.md, info.json.

## Later code that imports tahoemap/tables.py
- explorer.py: ABUNDANCE_UNTRUSTED, CC_CLEARED, DEPLETE_Z, DOCS, KEEP_Z, LFC_MIN, LINE_Z, LINE_Z_FLOOR,
  MAX_LINES_LISTED, PATTERNS, Q_CUT, STRONG_LFC, TOP_CELLS, _dd_gene_scale, _dmso_offset, _line_lists, _tables_v5,
  cc_pct, dose_patterns, drug_grid, flag_strings, gene_flag_inputs, line_counts, nb_gene_mask, parse_partners
  (module-top import `from . import tables as TB`, explorer.py:54).
- query.py (module top, 102): CC_FLAG, KEEP_Z, cc_pct, cc_rule, dd_flags_of_record, flag_strings, nb_gene_mask,
  parse_partners.
- vault.py (module top, 140): KEEP_Z.
- direction.py: dd_flags_of_record (1037), line_selectivity and selective_mask (1375); validate.py: cc_rule (460),
  dd_flags_of_record (481, 1287); graph.py: dd_flags_of_record (637); embed.py: dd_flags_of_record (539).
- tests: tests/test_tables_rules.py, tests/test_fix_back.py, tests/test_explorer.py, tests/checks.py use flag_strings,
  neighbour_wells, nb_gene_mask, cc_pct, flags_of_record, gene_flag_inputs, dd_flags_of_record, selective_mask,
  line_selectivity, line_counts, dose_plates_text, _tp53_status, _dd_gene_scale, DD_FROM_DRUGS, VERSION, SEL_Z,
  SEL_MIN_GENES, SEL_MAD_FLOOR, NB_SHARE, NB_TIERS, KEEP_Z, PATTERNS, Q_CUT.
- Lesson (brief 3.5): consumers import at module top; when constants or functions move (flags to flags.py, KEEP_Z,
  PATTERNS, DD_FROM_DRUGS, clean columns removed), convert explorer, query, vault, embed, graph, direction /
  comparisons, validate and tests/checks.py in the same round or keep importable shims.

## Later code that reads tables/ files
- embed.py:186-196 reads drug_effects (dd, col, clean) into its numbers (flag impact, TABLES-31); embed.py:282-288
  builds a gene x drug-dose matrix from drug_effects (dd, col, z) with 0 outside the keep rule (TABLES-05);
  embed.py:548-553 reads info.json line_z_threshold.
- direction.py:942 reads drugdoses.parquet salt_base (name rule, TABLES-77); direction.py:1132 reads
  drug_line_response.parquet (dd, line, measured, n_genes, rel_log2, sel_z, selective); direction.py:1358-1366 reads
  info.json line_z_threshold.
- relations.py:270-281 falls back to line_effects.parquet expressed; relations.py:643 reads genes.parquet pooled_cpm.
- explorer.py, vault.py, query.py, html_map.py read most tables and README DOCS; export.py copies tables/ (FOLDERS).
- tahoemap/review/dossier.py reads mechanisms.drug_annotations (deleted with the review layer, D3).
- tests/checks.py checks tables outputs by names and genotype: "CDKN1A best clean raiser is a DNA-damage drug" (147),
  "HMOX1 best clean raiser is an NRF2 / proteotoxic drug" (150), "FTH1 / FTL lowered by ciclopirox" (158),
  "per-line p53 response is in drug_line_top, TP53-WT lines only" (202), "lines.n_dd_depleted:
  abundance-trusted drug-doses" (232): these depend on labels, annotations and clean; the harness replaces them with
  planted-signal checks keyed by keys.py.

## Later code that imports tahoemap/mechanisms.py
- reference.py (module top, 84): assign_classes, FILES, SALT_WORDS, CATIONS, GREEK; writes reference/
  drug_annotations.parquet (DRUG_COLUMNS), drug_mechanisms.parquet (MECH_COLUMNS), drug_classes.parquet
  (CLASS_COLUMNS).
- direction.py (module top, 272-275): CLASS_COLUMNS, MECH_COLUMNS, DESTAB, _targets_match, action_direction,
  class_info, classes_by_drug, drug_classes, drug_mechanisms, trap_class, SALT_WORDS, molecule_key.
- validate.py (function level): NOT_LOADED, class_info, class_order, drug_annotations, drug_classes,
  drug_mechanisms, load_rules, members, molecule_key.
- query.py (module top, 101): NOT_LOADED, assign_classes, class_info, classes_by_drug, drug_annotations.
- vault.py (module top, 138): NOT_LOADED, class_info, classes_by_drug, drug_annotations.
- html_map.py:1418 class_text; embed.py:490-492 class_text, drug_annotations; review/dossier.py:353
  drug_annotations (deleted, D3).
- tests: tests/test_mechanisms.py (load_rules, molecule_key, action_direction, assign_classes, trap_class, STAB, DESTAB,
  classes_by_drug, members, class_text, drug_classes, NOT_LOADED), tests/test_fix_back.py, tests/test_surfaces.py.
- mechanisms imports `reference.tahoe_drugs` at function level (TABLES-134).

## Ownership summary of the items
- tables: TABLES-01..10, 14..28, 30..42, 44..58, 61..77, 79..82, 85, 86, 88, 91..108, 110, 111.
- reference-xref: TABLES-11..13, 29, 59, 78, 83, 84, 109, 115..135.
- validate-genotype: TABLES-43. core: TABLES-60, 87, 89, 90. contract: TABLES-112..114.
