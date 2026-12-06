# Audit, group 'core'

Files read completely, line by line, at commit e9ae868 (= e1e107c plus plan/): `tahoemap/stream.py` (521 lines),
`tahoemap/tlib.py` (674), `tahoemap/tsf_reader.py` (107), `tahoemap/atlas_core.py` (1417), `tahoemap/tensor.py`
(260), `tahoemap/common.py` (692), `tahoemap/cli.py` (914), `tahoemap/__main__.py` (13), `tahoemap/links.py` (218)
and the launcher `tahoe` (bash, 472 lines). Line numbers below are those of that commit.

Symbols used for sizes: G = number of gene tokens (max token_id + 1 of Tahoe's gene metadata; ~62,713 at real size),
gK = gene columns kept by the effects stage (tokens with pooled CPM >= 2 and a usable symbol), K = gK + 3 (three
module columns), N = wells after the failed-well removal (<= 14 x 96 = 1,344), L = cell lines kept (50 at real size),
Dn = drug-dose rows (drug wells only, no vehicle row; ~1,131 at real size), P = plates (14), W = wells of one plate
(<= 96).

# Part 1 - Analysis inventory

Every computation the files perform, in pipeline order. "Outputs" names the file and its columns or array shape and
dtype. Constants are given with their values and where they are defined.

## AN-01 Source indexing - tlib.py:278-340 (data_parquets, discover)
- Inputs: every `*.parquet` under the data folder (`--data`, or `OUT/hf` for a streamed build), except files under
  `OUT` and under any folder (other than the data folder itself) that holds `file_index.json` or `.not_tahoe_input`
  (paths compared as `os.path.normcase(os.path.abspath(p))`).
- Computation: each file is classified by the column names of its parquet schema, first match wins:
  `expression` if {genes, expressions, sample, cell_line_id} ⊆ columns; `pseudobulk` (Tahoe's own DE tables) if
  {gene_name, log2FoldChange, drug, plate}; `gene` if {token_id, gene_symbol}; `per_cell_metadata` if
  BARCODE_SUB_LIB_ID; `sample` if {sample, drugname_drugconc}; `cell_line` if {Cell_ID_Cellosaur, Organ}; `drug` if
  {drug, targets}; else `other`; a file whose schema cannot be read goes to `unreadable` (logged). Cached; re-indexed
  when files appear or vanish or `--reindex`.
- Constants: INDEX_VERSION = 2 (tlib.py:96).
- Outputs: `OUT/atlas/file_index.json` (keys version, data_dir, expression, pseudobulk, gene, sample, cell_line, drug,
  per_cell_metadata, other, unreadable). Only expression, gene, sample, cell_line and drug files are read by any
  stage; `pseudobulk`, `per_cell_metadata` and `other` are indexed and never read.

## AN-02 File list, plate of each file, completeness - stream.py:73-88, 140-159, 325-335; atlas_core.py:439-444
- Streamed: `list_files` pages the Hugging Face tree API (`API`, stream.py:43) for `*.parquet` paths; on any error the
  fallback is `data/train-{i:05d}-of-03388.parquet` for i = 0..3387. `plate_of(rel)` reads the parquet footer over
  HTTP range requests (`RangeFile`, last 65,536 bytes first) and takes the plate as the smallest string among the
  row-group statistics min/max of column `plate`; when a row group has no statistics, the plate of the file's first
  row. 5 tries with 2^k s back-off. 24 threads.
- Local: `_file_plate(path)` = plate of the file's first row; any exception gives the plate name "unknown". 16 threads.
- Completeness (local): `expected_files` parses `-(\d+)-of-(\d+)\.parquet$` (OF_RE, stream.py:49) from each file
  name; total = largest TOTAL seen, missing = total - number of distinct indices with that TOTAL.
- Outputs: `OUT/hf/file_plates.json` ({relative path: plate}) for a streamed build.

## AN-03 Plate groups and workers - stream.py:253-310, 393-433, 449-491; tlib.py:404-410
- Plates sorted by `(len(name), name)`; group id gid = position in that order; one job per plate
  `(gid, plate, files, G, OUT/atlas/pseudobulk, batch_size)`; jobs run largest number of files first.
- G = max(token_id) + 1 of the gene metadata (stream.py:265, 471).
- Workers: `min(--workers or auto_workers(), n_jobs)`, then `max(1, min(workers, floor(mem_available_gb /
  per_worker)))` with per_worker = 5000 x G x 4 / 1e9 x 1.3 + 1.0 GB (2.63 GB at G = 62,713).
  auto_workers = min(max(1, cpus - 1), max(1, floor(mem_available_gb / 3)), 48).
- `check_extra_groups`: the build stops when `pseudobulk/` holds group files with gid >= n_jobs.
- `--limit-files N`: only the first N files (sorted names) are used. `--allow-partial`: a local build continues when
  files are missing (recorded as `partial`).

## AN-04 Pseudobulk sum - atlas_core.py:447-547 (_build_group)
- Inputs: the plate's expression files, columns BUILD_COLS = genes, expressions, BARCODE_SUB_LIB_ID, sample, plate,
  drug, cell_line_id (atlas_core.py:66); batches of `--batch-size` rows (default 20,000).
- Computation, per cell row i: profile key = `sample + "\t" + cell_line_id` (row index in first-seen order);
  `acc[row, genes[i][j]] += expressions[i][j]` for j = 1 .. len-1 (entry 0 is skipped as a marker token); token ids
  < 0 or >= G are replaced by token 0 with value 0 before the sum; `n_cells[row] += 1`;
  `n_genes[row] += len(genes[i]) - 1`. Barcode: the BARCODE_SUB_LIB_ID string up to the first '-', split at '_';
  for each of the first three fields k = 0, 1, 2 the field parsed as a number; cells counted per (sample, k, value).
  Sample metadata: the first (plate, drug) seen per sample. acc is float32, starts with 5,000 rows and grows to
  max(rows + 256, 1.5 x capacity) by concatenation.
- Resume rule: a group whose `.npy`, `_profiles.csv`, `_barcodes.csv`, `_samples.csv` exist and whose `_files.txt`
  equals the newline-joined file list is not recomputed.
- Outputs (OUT/atlas/pseudobulk): `groupNNN.npy` (profiles x G, float32, summed counts);
  `groupNNN_profiles.csv` (row, sample, cell_line_id, n_cells int64, n_genes float64, total_counts float64 = row
  sum of acc); `groupNNN_barcodes.csv` (sample, field 0-2, value float, n); `groupNNN_samples.csv` (sample, plate,
  drug); `groupNNN_files.txt`.

## AN-05 Sample map and well positions - tlib.py:413-500; stream.py:494-516
- Inputs: all `_samples.csv` (deduplicated on sample, first group wins), all `_barcodes.csv`, cells per sample
  (sum of n_cells over profiles), Tahoe sample metadata (`drugname_drugconc`, `mean_gene_count`, `mean_tscp_count`,
  `mean_pcnt_mito`; first row per sample), optional `--layout` CSV (sample, slot or well).
- Computation: `is_dmso = drug.upper().startswith("DMSO")` (DMSO_PREFIX, tlib.py:31);
  `plate_num` = first digit run of the plate label; `conc, unit` = first match of
  `,\s*([-+0-9.eE]+)\s*,\s*['"]([^'"]*)['"]` in drugname_drugconc (parse_conc); conc of vehicle wells set to 0.0.
  Well position without a layout: for each barcode field f in {0, 1, 2}: per sample the value with the largest cell
  count (pandas `sort_values("n", ascending=False).drop_duplicates("sample")`), purity = top count / all counts of
  the sample, dup = number of duplicated (plate, slot) pairs, score = median(purity) - 0.01 x dup; the field with the
  largest score (first field on a tie) gives the slot; slot + 1 when the smallest slot is 0; a log warning when the
  median purity < 0.9. With a layout: slot from the file (`slot_from_well`: row letter A-H, column 1-12 ->
  row x 12 + column), slot_purity = 1.0. `well = well_name(slot)`: slots 1-96 -> A1..H12 row-major
  (`ROWS[(s-1)//12]` + `(s-1)%12+1`), other slots -> `slot<s>`.
- Outputs: `OUT/atlas/sample_map.csv` (sample, plate, drug, n_cells, is_dmso, plate_num, conc, unit,
  mean_gene_count, mean_tscp_count, mean_pcnt_mito, slot, slot_purity, well); `OUT/atlas/well_position_check.csv`
  (barcode_field (1-based), median_purity, min_purity, distinct_values, max_value,
  duplicate_positions_within_plate); `OUT/atlas/build_info.json` (G, groups, cells, profiles, well_position_source,
  limit_files, how, data, n_files, n_files_expected, partial).

## AN-06 Failed wells - tlib.py:663-674; atlas_core.py:860-861, 865, 1185
- Inputs: sample_map (n_cells, plate, drug, conc, is_dmso).
- Computation: med_p = median n_cells over the non-vehicle wells of plate p; `cells_log2_vs_plate =
  log2(n_cells / med_p)`; a well is "failed" when its value < -3 and another well (different sample) with the same
  drug label and conc >= its conc has a value > -1. Vehicle wells are tested too (other vehicle wells have conc 0).
- Output: `effects/failed_wells.csv` (sample_map columns + cells_log2_vs_plate). The failed wells are then removed
  from the sample map and from the profiles before every later computation.

## AN-07 Dose key and excluded plates - tlib.py:532-551, 594-597; atlas_core.py:773-777, 862-863
- `dose = f"{conc:.6g}"`, or `"plate:<plate>"` when conc is not finite.
- Excluded ("unreliable") plates: `--unreliable-plates` comma list (plate names, any case, or digits matching the
  digits of a plate name), `none`/`no` for none; default UNRELIABLE_PLATES = ("plate13",) (tlib.py:55) when present.

## AN-08 Profiles and lines kept, min cells - atlas_core.py:864-871, 715-726
- Profiles of removed wells dropped; profiles whose `cell_line_id.strip().lower()` is in BAD_IDS = {"", "none",
  "nan", "<na>", "null"} (atlas_core.py:69) dropped.
- Lines: cell_line_ids with total n_cells >= MIN_LINE_CELLS = 200 (tlib.py:43), sorted by label; the others are
  dropped (count logged).
- MIN_CELLS (atlas_core.py:36 = 30; module global): `--min-cells` when given; else when the median cells per (sample,
  line) profile < 4 x 30 = 120: MIN_CELLS = max(3, floor(median / 4)). Written to `effects/info.json`
  {min_cells, median_cells_per_profile}.

## AN-09 Line levels, gene columns, expression mask - atlas_core.py:872-900, 625-645
- `line_sum[l, t]` = sum of counts over the line's profiles (float64, L x G); `line_tot[l]` = sum of total_counts;
  `line_cells[l]` = sum of n_cells.
- `pooled[t] = 1e6 x sum_l line_sum[l, t] / max(sum_l line_tot[l], 1)`; gene columns `keep` = tokens with
  pooled >= MIN_CPM = 2.0 (atlas_core.py:42), in ascending token id, and with a gene_symbol whose lower case is not
  in BAD_IDS. symbol = first gene-metadata row per token; label = `"SYMBOL (ensembl_id)"` when the symbol occurs
  twice among kept columns, else the symbol.
- Module columns (summed token sets): S_PHASE = tokens whose symbol is in T.S_GENES (tlib.py:79-81, 44 symbols),
  G2M_PHASE = in T.G2M_GENES (tlib.py:84-87, 56 symbols), PROTEASOME = symbols matching PROTEASOME_RE
  `^(PSMA[1-7]|PSMB[1-7]|PSMC[1-6]|PSMD[1-9]|PSMD1[0-4])$` minus PROTEASOME_EXCLUDE {PSMD5, PSMD9, PSMD10}
  (tlib.py:90-93). K = gK + 3.
- `line_cpm[l, k] = 1e6 x line_sum[l, keep_k] / line_tot[l]` (float32, L x K; module column = sum over its tokens);
  `med[k]` = median over lines; `expr_mask[l, k] = line_cpm[l, k] >= EXPR_FRAC x med[k]`, EXPR_FRAC = 0.25
  (atlas_core.py:45); module columns all True. For a token read in fewer than half of the lines, med = 0 and every
  line passes.
- `comp_mask = expr_mask[:, :gK] & (line_cpm[:, :gK] >= COMP_MIN_CPM)`, COMP_MIN_CPM = 10.0 (atlas_core.py:75).

## AN-10 Line table - atlas_core.py:902-910, 729-748, 1177-1178; tlib.py:617-635
- Tahoe cell-line metadata per Cell_ID_Cellosaur: cell_name, Cell_ID_DepMap, Organ (first row), drivers = sorted set
  of `"Driver_Gene_Symbol(Driver_VarType)"` joined by "; "; driver_changes = sorted set of `"SYMBOL p.X"` from the
  column whose name contains "ProtEffect", where a value matching `^[A-Z][a-z]{0,2}\d+[A-Za-z*]` gets a "p." prefix
  and only values starting "p.", longer than 3 characters and without a space are kept.
- `in_growth_analysis = line_cells >= ABUND_MIN_FRAC x median(line_cells)`, ABUND_MIN_FRAC = 0.02
  (atlas_core.py:60). `wells_usable[l]` = number of wells with n_cells(w, l) >= MIN_CELLS;
  `pct_wells_usable = 100 x wells_usable / number of wells in the sample map`.

## AN-11 Per-plate counts and log CPM - atlas_core.py:648-694, 916-924
- Plates in `(len(name), name)` order; wells of a plate in sample-map order. For one plate: counts (W x L x K,
  float32) = profiles summed into (well, line) (gene columns `keep`, module columns = sums of their tokens), tot
  (W x L) = total_counts, nc = n_cells, ng = n_genes.
- `Y[w, l, k] = log2((counts + 0.5) / (tot + 1.0) x 1e6)` where nc[w, l] >= MIN_CELLS, else NaN; NaN where
  `expr_mask[l, k]` is False.
- `base[l, k]` = nanmedian of Y over the plate's non-vehicle wells; `r1 = Y - base`.

## AN-12 Composition shift - atlas_core.py:697-712, 925-932, 956
- For each line: cols = comp_mask[line]; if fewer than COMP_MIN_GENES = 200 (atlas_core.py:78) columns, shift = 0;
  else `shift[w, l] = nanmedian over cols of r1[w, l, cols]` when >= 200 of them are finite, else 0.
- `r1 -= shift[:, :, None]` (every gene and module column). Per well `composition_shift_log2 = nanmedian over lines
  with nc >= MIN_CELLS of shift`.
- Output: `effects/composition_shift.parquet` (sample, cell_line_id, shift_log2 float32) for profiles with
  nc >= MIN_CELLS.

## AN-13 Well effect before position correction (W1) - atlas_core.py:933-935, 975
- `W1[w, k] = nanmedian over lines of r1[w, l, k]`, NaN where fewer than MIN_LINES = 5 lines (tlib.py:49) are
  finite. Output `effects/W1.npy` (N x K, float32).

## AN-14 Vehicle plate offset - atlas_core.py:936-947
- Over the plate's vehicle wells: dc[l, k] = summed counts, dt[l] = summed totals, dn[l] = summed cells,
  kv[l] = max(number of vehicle wells with tot > 0, 1); `dy = log2((dc + 0.5 kv) / (dt + kv) x 1e6)` where
  dn >= MIN_CELLS, NaN where expr_mask is False; `offset[k] = nanmedian over lines of (base - dy)`.
- Output `effects/plate_offset.npy` (P x K, float32; NaN row for a plate without vehicle wells).

## AN-15 Well context: cells, UMI, genes per cell, plate-row medians - atlas_core.py:948-955, 780-794; tlib.py:577-584
- cells = sum over lines of nc; umi_per_cell = sum tot / max(cells, 1); genes_per_cell = sum ng / max(cells, 1);
  for each: `X_log2_vs_plate = log2(max(X, 1e-9) / median of X over the plate's non-vehicle wells)`.
- Row medians: row = first character of `well`; for each well, the median over the other non-vehicle wells of the
  same plate and row with a finite value of cells_log2_vs_plate, umi_per_cell_log2_vs_plate,
  genes_per_cell_log2_vs_plate -> row_cells_log2, row_umi_per_cell_log2, row_genes_per_cell_log2 (0 when there is
  none).
- `cells_log2_beyond_row = max(c, c - row)` where |row| > ROW_SHIFT = 0.8 (tlib.py:70), else c (NaN row -> 0).

## AN-16 Relative abundance - atlas_core.py:957-964
- Lines with in_growth_analysis only. ncl = nc[:, those lines]; frac = ncl / max(row sum, 1);
  eps = 0.5 / max(median over the plate's wells of the row sums, 1); ref = median of frac over non-vehicle wells;
  `A = log2((frac + eps) / (ref + eps))`; `VA = 1 / ((ncl + 0.5) x ln(2)^2)`; other lines NaN.

## AN-17 Plate-and-dose groups - atlas_core.py:274-300, 989
- Drug-well counts per (plate, dose). Groups: every (plate, dose) with >= PLATE_SCALE_MIN_WELLS = 20 drug wells
  (tlib.py:61); a plate with no such group gets its (plate, dose) of most drug wells (`idxmax`, first in sorted
  label order on a tie). Every other (plate, dose) (incl. the vehicle's) uses its plate's group with the most drug
  wells (first in key order on a tie). Group ids in key order (sorted (plate, dose) labels). Wells of no group: -1.

## AN-18 Position effect, pass 1 - atlas_core.py:999-1009, 235-271
- `slot_median[s, k]` = nanmedian of W1 over non-vehicle wells at slot s (all plates). Output `slot_median.npy`
  (96 x K, float32).
- `loo_effect(W1, slot, drug, use=non-vehicle)`: for every (slot, drug label) the donors are the non-vehicle wells at
  the same slot (any plate) holding a different drug label; if fewer than MIN_SLOT_WELLS = 3 (tlib.py:46) donors:
  eff = 0; else per column `eff = median of the donors' finite values` (nanmedian0: mean of the two middle values
  for an even count) when >= 3 are finite, else 0. n_total = donors per well.
- `W2 = W1 - eff`; `c, s = robust_cols(W2, ref)` with ref = non-vehicle wells on non-excluded plates (all
  non-vehicle wells when that set is empty): c = nanmedian, s = 1.4826 x nanmedian|W2 - c|, else nanstd when > 0,
  else 1.0.

## AN-19 Plate factors - atlas_core.py:303-328, 1007-1008; tlib.py:568-574
- `mad[g, k] = 1.4826 x nanmedian over the group's non-vehicle wells of |W2 - c|`; peers of g = groups with the same
  dose string on other non-excluded plates; `ratio[g, k] = mad[g, k] / nanmedian over peers of mad[peer, k]`
  (NaN when that is <= 0); `raw[g]` = median of the finite ratios over gene columns; `factor[g] = max(1, raw[g])`;
  no peers: factor 1.
- Per-gene divisor `FG[g, k] = max(factor[g], ratio[g, k] / PLATE_SCALE_BAND)` where ratio is finite,
  PLATE_SCALE_BAND = 1.3 (tlib.py:67).

## AN-20 Position effect pass 2, well z - atlas_core.py:1009-1034
- Pass-1 factor f1 per well; donors allowed per column: `|(W2 - c) / (s x f1)| < POS_CLEAN_Z = 3.0` (tlib.py:58).
- `loo_effect(W1, ..., clean)` again (donors per column: allowed and finite; >= 3 needed) -> eff, n_clean.
- `W2 = W1 - eff`; c, s again; plate factors again (raw2, fac2, npeer, ratio2); FG.
- `Z = (W2 - c) / s / FG[group of the well]` (wells of no group are not divided).
- position_not_correctable = n_total < 3; posunc = (not position_not_correctable) & n_clean < 3 & W1 finite.
- Outputs: `W2.npy`, `Z.npy` (N x K, float32), `posunc.npy` (N x K, bool), `plate_scale_gene.npy` (groups x K,
  float32); wells.csv columns position_wells_used (n_total), position_clean_donors_median (median over gene columns
  of n_clean), position_not_correctable, plate_scale_group ("plate dose"), plate_scale_group_id, plate_scale_pass1,
  plate_scale; `r2_modules.npy` = module residuals r1[:, :, modules] - eff (N x L x 3, float32).
- `plate_scale.csv` (plate, dose, n_wells, factor_raw, factor, conc, group, group_n_wells, n_peer_groups,
  factor_raw_pass1, factor_pass1, unreliable_plate), sorted by plate order then conc.

## AN-21 Abundance position correction and z - atlas_core.py:1059-1065
- `effA` = loo_effect (pass 1 only, all donors) on A; `A2 = A - effA`; cA, sA = robust_cols(A2, ref);
  cvar = nanmedian of VA over ref wells; `wellvar = max(sA^2 - cvar, (0.25 sA)^2)`;
  `zA = (A2 - cA) / sqrt(wellvar + VA)`. Outputs `A2.npy`, `zA.npy`, `VA.npy` (N x L, float32).

## AN-22 Drug-dose pooling - atlas_core.py:1067-1122, 797-807
- Drug-dose rows: non-vehicle wells grouped by (drug label, dose string), rows in sorted (drug, dose) order. Used
  wells ii = the group's wells on non-excluded plates, or all its wells when none is on such a plate.
- `DD_lfc = nanmean(W2[ii])`; `DD_z = nansum(Z[ii]) / sqrt(k)` (k = finite count; Stouffer); `DD_A = nanmean(A2[ii])`;
  `DD_Az = nansum(zA[ii]) / sqrt(kA)`; `DD_r2_modules = nanmean(r2m[ii])`; `DD_posunc = any(posunc[ii])`;
  `DD_poseff = nanmean(eff[ii])`.
- drugdose.csv per row: drug, dose, conc, n_wells (used), n_wells_all, wells (sorted set of well names),
  plates (sorted set), wells_left_out ("plate:well"), unreliable_plate_only, means over used wells of
  cells/umi/genes _log2_vs_plate and the three row_* values and composition_shift_log2, cells_log2_best_well = max of
  cells_log2_beyond_row, plate_scale = mean factor, position_wells_used = mean n_total, position_not_correctable =
  any; `<module>_lfc`, `<module>_z`; cells_log2_best_higher_dose = max cells_log2_vs_plate of the same drug label at a
  higher conc (NaN when none).

## AN-23 Tests and calls - atlas_core.py:1123-1132, 121-137, 180-194
- One-sided p: `norm_sf(DD_z)` (up), `norm_sf(-DD_z)` (down) (scipy `ndtr(-z)`; erfc fallback).
- BH within each column (gene) over drug-doses: sort finite p ascending (stable), `q = p x m / rank`, cumulative
  minimum from the largest rank, capped at 1; NaN stays NaN. Outputs `DD_qup.npy`, `DD_qdn.npy` (Dn x K, float32).
- Calls: up = q_up < Q_CUT = 0.10 (atlas_core.py:51) and DD_lfc >= LFC_MIN = log2(1.2) = 0.263 (atlas_core.py:48);
  down = q_dn < 0.10 and DD_lfc <= -0.263; module columns never called. drugdose.csv n_genes_up, n_genes_down,
  n_sig_genes.

## AN-24 Replicate agreement - atlas_core.py:810-828, 96
- Per drug-dose with >= 2 used wells: cols = the DISAGREE_TOP = 500 gene columns with largest |DD_z| (finite;
  `np.argsort(-|z|)`); for each pair of used wells the Pearson r of their Z over cols with >= 10 finite pairs and
  non-zero spread; `replicate_r` = mean of those r. Column of drugdose.csv.

## AN-25 Drug-dose flags - atlas_core.py:380-412; tlib.py:652-660
- String of "; "-joined words per row (column `flags`, inserted before n_genes_up):
  "toxic" when cells_log2_vs_plate < -1, cells_beyond_row(cells, row_cells_log2) < -1, no higher dose has
  cells_log2_vs_plate >= -1, and not (cells_log2_best_well finite and >= TOXIC_BEST_WELL = -0.5), else
  "low cells (technical?)" when cells_log2_vs_plate < -1; "plate-row cell shift" when |row_cells_log2| > 0.8 or
  row_umi_per_cell_log2 < -0.4; "transcription drop" when (genes_per_cell < -0.3 and genes_per_cell - row < -0.3)
  or (umi_per_cell < -0.5 and umi_per_cell - row < -0.5); "cell-cycle shift" when for S_PHASE or G2M_PHASE
  |lfc| > 0.5 or (|lfc| > 0.25 and |z| >= 4); "composition shift" when |composition_shift_log2| >= 0.2
  (COMPOSITION_FLAG, tlib.py:76); "noisy plate (z scaled)" when max(plate_scale, plate_scale_gene) > 1.2
  (NOISY_PLATE, tlib.py:64); "unreliable plate only"; "position not correctable"; "wells disagree" when n_wells >= 2,
  n_sig_genes >= 100 and replicate_r < 0.1 (DISAGREE_R, DISAGREE_MIN_SIG).
- ARTIFACT_FLAGS (atlas_core.py:103-104) = toxic, transcription drop, cell-cycle shift, unreliable plate only,
  position not correctable, position correction uncertain, wells disagree.

## AN-26 Drug annotations joined - atlas_core.py:1135-1136; tlib.py:638-649
- Tahoe drug metadata (all columns read), first row per drug: targets, moa_fine (moa-fine), moa_broad (moa-broad),
  approved (human-approved), list values joined by ", "; left-joined on drug into drugdose.csv.

## AN-27 Per-line slope on the drug-dose profile - atlas_core.py:1144-1168, 331-345
- For each used well whose drug-dose has n_sig_genes >= MIN_SIG_BETA = 20 (atlas_core.py:63): r1 recomputed for the
  plate, minus shift; X = r1[well][:, called cols] - eff[well, called cols] (lines x genes); y = DD_lfc[d, called
  cols]. `line_fit`: per line, over finite pairs, `beta = sum(x y) / sum(y^2)` and Pearson r; NaN with fewer than
  10 pairs.
- `DD_beta`, `DD_rcor` = nanmean over used wells. Outputs `beta.npy`, `rcor.npy` (N x L), `DD_beta.npy`,
  `DD_rcor.npy` (Dn x L), float32.

## AN-28 Effects outputs - atlas_core.py:1170-1208
- `genes.csv` (col, kind gene/module, token (-1 for modules), symbol, label, pooled_cpm (modules: median line CPM),
  median_line_cpm, n_lines_expressing = sum of expr_mask over lines); `lines.csv` (AN-10); `wells.csv` (sample-map
  columns + dose + AN-15 columns + unreliable_plate + AN-20 columns + drugdose_row + used_in_drugdose); `drugdose.csv`
  (AN-22..AN-26); `plate_scale.csv`; `failed_wells.csv`; `plates.csv` (plate, in plate order);
  `composition_shift.parquet`; arrays W1, W2, Z, slot_median, plate_offset, DD_lfc, DD_z, DD_qup, DD_qdn, line_cpm,
  expr_mask, posunc, DD_posunc, DD_poseff, plate_scale_gene, A2, zA, VA, DD_A, DD_Az, r2_modules, DD_r2_modules, beta,
  rcor, DD_beta, DD_rcor; `modules.json` ({module: [token ids]}); `README_effects.md`; `info.json` (min_cells,
  median_cells_per_profile, unreliable_plates, comp_min_cpm, comp_min_genes, pos_clean_z, plate_scale_min_wells,
  method_version); `complete.json` ({version: 3, unreliable_plates}) written last.

## AN-29 Defined in atlas_core / tlib, not run by the effects stage
- `dose_shape(zs, thr=2.0)` (atlas_core.py:348-363): words from per-dose z (thresholds 2.0, 1.0, 0.75 x thr, 0.5);
  re-implemented as codes by tables.dose_shape_codes.
- `gene_flags` (415-430): drug-dose flags + "noisy plate (z scaled)" (gene factor > 1.2), "position not
  correctable", "position correction uncertain", "position effect removed" (|DD_poseff| > 0.2); used by tables.
- `position_flag` (1383-1390), `gene_flag_col` (1393-1401), `signif` (1404-1410), `drug_best_dose` (1413-1417),
  class `FX` (1264-1380, incl. `svd()`), `robust_z` (207-210), `spearman` (213-222, needs >= 6 pairs), `t_sf`
  (128-177), `cmd_build` (550-610), constants TOP = 25 and N_PCS = 3: not called by any stage.
- tlib: `null_threshold` (604-614: largest log2 gap >= 0.4 with geometric midpoint in [0.15, 0.5], else
  NULL_FRAC = 0.30), `bh` (503-517), `fmt_list`, `dose_text`, `mark_unreliable`: not called by these stages.
- `salt_base` (tlib.py:587-591, regex `\s*\((?:[^()]|\([^()]*\))*\)\s*$` removed) and NOISE_RNA_RE
  (atlas_core.py:99-100) are used by tables, embed, query, explorer, direction, validate, vault, reference,
  mechanisms.

## AN-30 Tensor: per-line layer - tensor.py:62-259
- `measured[l, g] = expr_mask[l, g] & line_cpm[l, g] >= AMB_FRAC x pooled_cpm[g]`, AMB_FRAC = 0.25 (tensor.py:58).
- Position effect re-derived from W1 exactly as AN-18..AN-20 (`_position_effect`); check: max |(W1 - eff) - W2|
  over finite values <= 1e-4, else stop.
- Per plate (plates.csv order): `r1` and composition shift as AN-11/AN-12; check: nanmedian over lines (NaN under
  5 lines) reproduces W1 (same finite pattern; max difference <= 1e-4), else stop.
  `R[g, w, l] = r1[w, l, g] - eff[w, g]`; NaN where not measured; NaN where
  `line_cpm[l, g] < E_MIN x 1e6 / tot[w, l]` (expected count line_cpm x tot / 1e6 < E_MIN = 2.0, tensor.py:59).
- `well_counts[w, g]` = counts summed over the kept lines (gene columns only); `well_umi[w]` = sum of tot;
  `well_line_cells` = nc; `well_line_umi` = tot; `plate_base[p, l, g]` = base.
- In gene chunks of 384: per (gene, line) over the reference wells c = nanmedian R, s = 1.4826 x nanmedian|R - c|,
  else nanstd > 0, else NaN; `Z = (R - c) / s / fw[w, g]` (fw = plate_scale_gene row of the well's group, 1 when
  none); `DDL_lfc[g, d, l]` = mean of finite R over the used wells of d; `DDL_z[g, d, l]` = sum of finite Z /
  sqrt(count); DDL_z clipped to [-6e4, 6e4]; both stored float16.
- Outputs (OUT/tensor): `R.npy` (gK x N x L, float32 or float16 by `--tensor-dtype`; removed by
  `--no-well-tensor`), `DDL_lfc.npy`, `DDL_z.npy` (gK x Dn x L, float16), `line_measured.npy` (L x gK, bool),
  `line_center.npy`, `line_scale.npy` (gK x L, float32), `plate_base.npy` (P x L x gK, float32), `well_counts.npy`
  (N x gK, float32), `well_umi.npy` (N, float64), `well_line_cells.npy`, `well_line_umi.npy` (N x L, float32),
  `info.json` (version 2, sizes, plates, R_dtype, layout, min_cells, unreliable_plates, amb_frac, e_min,
  n_measured_line_gene_pairs, n_ambient_line_gene_pairs, n_low_count_values, check_W1_max_diff, check_W2_max_diff,
  minutes); stage stamp `stages/tensor.json`.

## AN-31 Presentation helpers (common.py, links.py, tsf_reader.py) - not analysis, listed for completeness
- `cap_keep(alert, n)` (common.py:342-352): positions shown when a ranked list is capped at n = the first n plus the
  first n positions without an alert. `marked_names(txt, n, exclude)` (355-366): the same on ', '-joined names whose
  alert is a trailing ' ⚠'.
- `fmt_q` (78-89): '' for None/NaN, "< 1e-45" for exactly 0, else `"{:.0e}"`.
- `stable_seed(*parts)` (369-372): blake2b (8-byte digest) of '|'-joined str(parts), little-endian integer mod 2^32.
- `safe_filename(name, maxlen=120)` (289-295): `[\\/:*?"<>|#^\[\]]` -> '_', whitespace runs -> ' ', trailing dots
  removed, Windows reserved names prefixed '_', truncated to 120.
- links.py: hash routes `#/gene/<label>[/<tab>|/line|drug|dd/<x>]`, `#/drug/<name>`, `#/dd/<row>`, `#/line/<name>`,
  `#/module/<m>`, `#/group/<id>`, `#/pair/<a>/<b>`, `#/browse/<what>`, `#/search/<text>`, `#/files`; every segment
  `urllib.parse.quote(s, safe='')`; data file paths `x/{col//1000:02d}/{col:05d}.js`, `p/{dd//100:02d}/{dd:04d}.js`;
  site URL `https://<owner>.github.io/<repo>/` and data URL `https://raw.githubusercontent.com/<owner>/<repo>-data/
  main/` from `git remote get-url origin`.
- tsf_reader.py: decodes `TAHOE_SHARD("<id>","<base64 zlib>");` -> `TSF1` container: uint32 LE header length,
  UTF-8 JSON header, blobs from offset 8 + header length rounded up to 8; "sh": 1 = byte-planar storage (bytes
  transposed back); table columns numeric, "str" (values in the header) or "dict" (codes into a value list).

## AN-32 Pipeline control (cli.py, common.py, tahoe) - not analysis
- Stage order `common.STAGES` (common.py:33-34): build, effects, tensor, reference, tables, embed, relations, graph,
  direction, validate, vault, map, explorer. `plan` runs from the first stage whose stamp is missing, whose
  module VERSION changed, whose result options (RESULT_OPTIONS, cli.py:55-58) differ, whose build file count grew
  (`--allow-partial`), whose review fingerprint changed (vault, map), whose reference sources failed, or whose
  explorer run id / asset hash changed; every later stage follows. Result options given once are remembered in
  `OUT/run_options.json` and reused by later runs.
- `PipelineLock` (`OUT/.pipeline.lock`: pid, host, start, command, worker pids): one computing command per output.
- `duplicate`: hard links `*.npy|*.npz|*.parquet` under atlas, tensor, tables, embed, relations, graph, direction.
- `tahoe` launcher: folder resolution (`--data`, `$TAHOE_DATA`, `~/Tahoe-100M`; `--out`, `$TAHOE_OUT`,
  `<data>/tahoemap`), background jobs (`setsid nohup`, `OUT/.job.pid`, `OUT/console.log`), download with `hf
  download` (3 tries), stop (TERM, then KILL after 15 s, 90 s for a review), status, log, setup (venv, pip), test,
  update (`git pull --ff-only`), open.

# Part 2 - Items

One item per place that conflicts with the user's requests (brief section 1), the decisions D1-D5 or the rules
A1-A6, plus KEEP items where a rule is touched but the code is already objective. Each item: what the code does (key
line quoted), the rule, the proposed disposition and the owning area. `tsf_reader.py` has no item (it decodes the
explorer's file format; it reads no label and computes no value).

## common.py

### CORE-01 — C7 — tahoemap/common.py:21-34
- Code: `STAGES = ["build", "effects", "tensor", "reference", "tables", "embed", "relations", "graph", "direction", ...`;
  comment lines 31-32: "reference runs right after tensor (it reads atlas/ only): tables and every later stage show
  Tahoe's and ChEMBL's drug annotations side by side and use the drug mechanism classes"; line 25: "<out>/direction
  probable direction between genes (which acts on which; from the cell lines)".
- Rule: A2 (cross-references only after the numbers), brief 3.3 (numeric stages up to comparisons never read
  reference or xref outputs), A5 ("probable").
- Disposition: SCHEMA - STAGES = build, effects, tensor, tables, embed, relations, graph, comparisons, reference, xref,
  validate, vault, map, explorer; comments rewritten without "probable" / "acts on". Area: contract.

### CORE-02 — C1 — tahoemap/common.py:36-48
- Code: `ARTIFACT_FLAGS = ("toxic", "transcription drop", "cell-cycle shift", "unreliable plate only", "position not
  correctable", "position correction uncertain", "wells disagree", NB_FLAG)`; `CAVEAT_FLAGS = (NB_TOP, NB_CLEARED,
  TL_DD, TL_RISE)` "# soft tokens: shown as caveats next to the value, never counted as artifact flags".
- Rule: A5 (a verdict class "artifact" vs "caveat" over flags; words "toxic", "unreliable"), A3.
- Disposition: FLAG - every flag becomes an id in `tahoemap/data/flags_registry.json` with rule, source, level and a
  template of numbers; no "artifact"/"caveat" class. Area: contract.

### CORE-03 — C4 — tahoemap/common.py:68-70
- Code: `def has_artifact(flags): return any(t in ARTIFACT_FLAGS for t in str(flags or "").split("; "))`. Imported by
  tables, embed, graph, direction, validate, html_map, vault, explorer, query; tables uses it for `clean`
  (tables.py:295) and "best clean" values, so a flag decides which value or row is shown or used.
- Rule: A3 (flags inert: no value, row, order or cut depends on a flag).
- Disposition: FLAG - remove has_artifact as a selector; consumers write every row and value, and flags only as flag
  columns and tallies. Area: contract (consumers convert in their areas).

### CORE-04 — C1 — tahoemap/common.py:40-42, 50-59
- Code: FLAG_TEXT[NB_FLAG] "The signal may have come from that well (carried over, or a local problem on that part
  of the plate) ... Artifact flag for these genes."; NB_CLEARED "so this value is not under that suspicion";
  NB_TOP "the data cannot tell a carried-over signal from a real effect".
- Rule: A5 (prose reading a cause into numbers).
- Disposition: NUMBERS-ONLY - registry template naming the neighbour well, the shared-gene count and fraction and the
  thresholds; no cause, no "artifact". Area: tables (computes the neighbouring-well flag).

### CORE-05 — C6 — tahoemap/common.py:43-44, 60-64
- Code: `TL_DD: "The drug stops protein synthesis (tahoemap/data/drug_classes.json). Not an artifact flag."`;
  TL_RISE "Read it as possible mRNA stabilisation, not as activation of the gene's pathway".
- Rule: brief 3.6 (drug_classes.json is an AI-compiled list: off by default), A2, A5 ("mechanism" prose).
- Disposition: OPTION-OFF - only with `--with-suite-lists`, in the xref layer, labelled as a suite list; text
  NUMBERS-ONLY (list name and membership only). Area: reference-xref.

### CORE-06 — C9 — tahoemap/common.py:73-89
- Code: `Q_ZERO = "< 1e-45"`; `fmt_q` prints exactly 0 as "< 1e-45" because q is stored as float32 (DD_qup/DD_qdn,
  tables) and underflows to 0.
- Rule: brief lesson "q underflow: write log10_q beside q; print q via the log10 form"; A4 (a value lost).
- Disposition: SCHEMA - every q (and p) has a `log10_q` (`log10_p`) twin computed in float64 before the cast; fmt_q
  prints from log10. Area: contract.

### CORE-07 — C1 — tahoemap/common.py:298-313
- Code: `ARROW = "→"                 # a probable direction: SOURCE → TARGET (direction stage)`, ARROW_ASCII,
  ASCII_FALLBACK entry.
- Rule: D2 and A5 (no arrows).
- Disposition: DELETE once comparisons and its views land; the names stay importable until direction_view, query,
  vault and html_map are converted (brief 3.5 lesson). Area: comparisons.

### CORE-08 — C4 — tahoemap/common.py:342-352
- Code: `cap_keep(alert, n)`: `keep[:max(0, int(n))] = True; keep[np.flatnonzero(~alert)[:max(0, int(n))]] = True` -
  the rows shown depend on the alert flags, and the cap states no "k of N". Used by query, direction_view, html_map
  (`cap_rule`), vault.
- Rule: A3 (a flag changes which rows are written), A4 (cap without "k of N" and a full list elsewhere).
- Disposition: UNCAP - rows shown are the first n by rank only, with "k of N" and the path of the full list; the
  alert rule is deleted. Area: surfaces.

### CORE-09 — C4 — tahoemap/common.py:355-366
- Code: `marked_names`: `clean = [i for i, x in enumerate(names) if not x.endswith(ALERT)]; keep = set(range(n)) |
  set(clean[:n])`; `exclude` removes a name; names carry ' ⚠' glued to the label.
- Rule: A3, A4, brief lesson "flag text never glues a label to a word".
- Disposition: UNCAP - cut by rank only with "k of N"; flags in their own column, not appended to names. Area:
  surfaces.

### CORE-10 — C8 — tahoemap/common.py:369-372
- Code: `h = hashlib.blake2b("|".join(str(p) for p in parts).encode(), digest_size=8).digest()`. Callers pass labels:
  query.py:3385 `CM.stable_seed("signature", *sorted(up), "|", *sorted(dn))` (gene names), embed.py:641
  `stable_seed("half", b) % 2 for b in base` (salt_base drug names decide a split), validate.py:1845 (`e["name"]`),
  direction.py:2083, 3984, 4098 (group ids).
- Rule: A6 (seeds come from constants and sizes, never names), A1.
- Disposition: LABEL-FREE - `keys.label_free_seed(*constants_and_sizes)`; stable_seed refuses non-numeric parts other
  than fixed constant strings. Area: contract (callers convert in space, comparisons, validate-genotype, surfaces).

### CORE-11 — C6 — tahoemap/common.py:153-164, 595-598
- Code: in_use_text "Likely holders: a review run, a look-up or a Python / Jupyter session ..."; lock_state docstring
  "(review/.run.lock, OUT/.pipeline.lock)".
- Rule: D3 (the literature-review layer is removed).
- Disposition: DELETE the review wording and the review-lock case. Area: contract.

### CORE-12 — C9 — tahoemap/common.py:285-295
- Code: `s = _BAD.sub("_", str(name)).strip().rstrip(".")` ... `return s[:maxlen] or "_"` - "A/B" and "A_B", or two
  names equal in their first 120 characters, give one file name: the second note silently replaces the first.
- Rule: A4 (an entity's page omitted), brief "DO NOT HIDE INFO".
- Disposition: FIX - detect collisions; disambiguate with a label-free key suffix; list them in the stage info. Area:
  surfaces.

### CORE-13 — C9 — tahoemap/common.py:239-253
- Code: `json.dump(obj, fh, indent=1, default=_json_default)` where `_json_default` ends `return str(o)`: any object of
  an unexpected type is written as its repr text without an error.
- Rule: brief 2 (no silent failures).
- Disposition: FIX - raise on types other than numpy scalars/arrays (and explicit date strings). Area: contract.

### CORE-14 — C9 — tahoemap/common.py:1-692
- Code: no `chunk_size(memory_gb)`, no `TAHOEMAP_TEST_CHUNKS`, no `mem_need` / `disk_need` (temporaries separate), no
  vehicle rule function (D4 `--vehicle`), no dims record; atomic writers exist (save_npy, write_parquet, write_csv,
  write_json) but atlas_core, tensor and stream do not use them.
- Rule: brief 3.2 (contract module), lessons "Never build a whole D x G float64 array; chunk by
  common.chunk_size(memory_gb)", "mem_need counted from the arrays held at once".
- Disposition: SCHEMA - add the contract functions listed in brief 3.2. Area: contract.

## tlib.py

### CORE-15 — C9 — tahoemap/tlib.py:1-6 (also atlas_core.py:1-8, tahoemap/PORT_MANIFEST.tsv, tools/port_from_old.py)
- Code: "Ported verbatim ... Do not edit the copied bodies by hand: tests/test_port.py checks that they still match
  the method they came from." test_port.py also requires `common.ARTIFACT_FLAGS[:7] == atlas_core.ARTIFACT_FLAGS`.
- Rule: every conversion item in tlib.py and atlas_core.py edits a ported body; test_port.py then fails.
- Disposition: TEST - retire the verbatim check; replace it by an equivalence test: on synthetic data with every
  option at its old value, the unchanged quantities (W1, W2, Z, DD_lfc, ... of kept columns) equal those of commit
  e1e107c. Area: harness-docs.

### CORE-16 — C3 — tahoemap/tlib.py:31, 446
- Code: `DMSO_PREFIX = "DMSO"`; `sm["is_dmso"] = sm["drug"].str.upper().str.startswith(DMSO_PREFIX)`.
- Rule: D4 allows the 'DMSO' prefix but requires an option to name the vehicle.
- Disposition: KEEP the prefix rule as the default + SCHEMA: `--vehicle NAME` through one function in common.py,
  recorded in build_info.json and every stamp; the relabel test variant D covers it. Area: contract.

### CORE-17 — C9 — tahoemap/tlib.py:34-76; atlas_core.py:36-96
- Code: MIN_CELLS = 30 and LFC_MIN = log2(1.2) defined in both modules; atlas_core reads
  `getattr(T, "COMP_MIN_CPM", 10.0)`, `getattr(T, "COMP_MIN_GENES", 200)` for names tlib does not define (the
  fallback is used silently); flag thresholds (NOISY_PLATE, ROW_SHIFT, TOXIC_BEST_WELL, COMPOSITION_FLAG,
  DISAGREE_*) are module constants read outside a flag function.
- Rule: brief lesson "flag thresholds are read only inside FLAG_FUNCTIONS (no literal thresholds elsewhere)"; one
  definition per constant.
- Disposition: FIX - numeric parameters defined once (common.py / schema), flag thresholds only in
  flags_registry.json and read by flag functions. Area: contract.

### CORE-18 — C1 — tahoemap/tlib.py:40, 604-614
- Code: `NULL_FRAC = 0.30  # MTAP-null fallback cut`; null_threshold docstring "MTAP-deleted lines keep only background
  RNA from the other lines pooled in the well". Not called by any stage.
- Rule: A5 (genotype verdict from a level), D3 spirit (project-specific interpretation).
- Disposition: DELETE. Area: core.

### CORE-19 — C2 — tahoemap/tlib.py:43; atlas_core.py:867-870, 877-878
- Code: `lines = sorted(by_line.index[by_line >= T.MIN_LINE_CELLS])`; dropped ids only logged ("left out {n} ids with
  < 200 cells"), absent from lines.csv and every array.
- Rule: A4 (every line written), "Nothing should be removed. At most things can be flagged."
- Disposition: FLAG - every cell_line_id is a line; flag 'line cells < 200'. Area: core.

### CORE-20 — C3 — tahoemap/tlib.py:55, 532-551
- Code: `UNRELIABLE_PLATES = ("plate13",)  # default --unreliable-plates (when present)`; matching by name or
  `num = {re.sub(r"\D", "", p): p for p in plates}` (digits of the plate name).
- Rule: A1 (a plate chosen by its name changes numbers: see CORE-54), C2, the user: exclusion on a judgement is
  subjective.
- Disposition: OPTION-OFF - default none; plates named by the user are labelled as such in every output; the digit
  matching is replaced by exact labels or plate_rank. Area: core.

### CORE-21 — C7 — tahoemap/tlib.py:79-87
- Code: `S_GENES = """MCM5 PCNA ... MLF1IP CENPU ...`, `G2M_GENES = """... FAM64A PIMREG ... HN1 JPT1 ...` - the
  Tirosh 2016 lists with the later renamed symbols added beside the old ones (a hand-made union), matched by symbol
  in atlas_core.gene_columns.
- Rule: A1 (numbers depend on symbols), A2, brief 3.6 (published lists are cross-references matched by symbol).
- Disposition: XREF - lists move to `tahoemap/data/gene_set_lists.json` with their source and the renamed symbols
  recorded as additions; used only by the xref layer. Area: reference-xref.

### CORE-22 — C6 — tahoemap/tlib.py:90-93
- Code: `PROTEASOME_RE = re.compile(r"^(PSMA[1-7]|PSMB[1-7]|PSMC[1-6]|PSMD[1-9]|PSMD1[0-4])$")`;
  `PROTEASOME_EXCLUDE = {"PSMD5", "PSMD9", "PSMD10"}  # assembly chaperones; PSMD10 is Gankyrin itself`.
- Rule: brief 3.6 ("the proteasome rule" is a suite list: off by default), A1.
- Disposition: OPTION-OFF - `--with-suite-lists` only, xref layer, labelled suite list. Area: reference-xref.

### CORE-23 — C9 — tahoemap/tlib.py:278-292
- Code: `def norm(p): return os.path.normcase(os.path.abspath(p))` - an output folder reached through a junction or
  symlink is not recognised as an output and its parquet files are indexed as source data.
- Rule: brief 2 (Windows: paths compared with normcase/realpath).
- Disposition: FIX - compare `normcase(realpath(p))`. Area: core.

### CORE-24 — C2 — tahoemap/tlib.py:321-336
- Code: `elif {"gene_name", "log2FoldChange", "drug", "plate"} <= names: idx["pseudobulk"].append(f)` and
  `idx["per_cell_metadata"]`: indexed, never read, and not named in any output.
- Rule: brief 3.5 (source tables no stage reads are listed in build_info.json `source_tables_not_read` and named in
  method.md; `--with-tahoe-de` copies the DE table verbatim).
- Disposition: SCHEMA - build_info.json `source_tables_not_read` (kind, files, reason); the copy under
  `xref/effects/tahoe_pseudobulk_de/` belongs to reference-xref. Area: core.

### CORE-25 — C9 — tahoemap/tlib.py:343-353
- Code: `cols = [c for c in columns if c in have]` - a requested column that a file lacks is dropped without notice
  (e.g. `ensembl_id`, then labels fall back to token ids).
- Rule: brief 2 (silent failures); brief lesson "readers of partitioned tables must filter rows even when the caller's
  columns leave out the key columns".
- Disposition: FIX - return the missing column names; callers record them in build_info / info.json. Area: core.

### CORE-26 — C6 — tahoemap/tlib.py:638-649
- Code: `dm = read_tables(idx["drug"])` reads every column of Tahoe's drug metadata, including 'gpt-notes-approval'
  (AI-written text; column list in tests/tahoe_meta_snapshot.py:246).
- Rule: brief 3.5 ("'gpt-notes-approval' is never read or copied; sources.json records why"), D3.
- Disposition: FIX - read an explicit column list without that column; record the reason in sources.json; the drug
  annotations themselves move to xref (CORE-92). Area: reference-xref.

### CORE-27 — C2 — tahoemap/tlib.py:413-423, 449-458
- Code: `m = re.search(r",\s*([-+0-9.eE]+)\s*,\s*['\"]([^'\"]*)['\"]", str(s))` - only the first (conc, unit) pair
  of `drugname_drugconc` is read; `unit` is never compared across wells although conc is compared numerically
  (find_failed_wells, best_higher_dose, dose strings); `smd.drop_duplicates("sample")` keeps the first metadata row
  per sample in file order.
- Rule: A4 (values dropped silently), brief 2 (silent failures), A6 (file order).
- Disposition: FIX - parse every pair and record their count; stop (or flag) when units differ within a drug or when
  duplicate sample rows disagree. Area: core.

### CORE-28 — C3 — tahoemap/tlib.py:447
- Code: `sm["plate_num"] = sm["plate"].str.extract(r"(\d+)", expand=False)` - a value column made from the plate name
  (sample_map.csv, wells.csv; shown by tables and explorer).
- Rule: A1 (a number derived from a label).
- Disposition: DELETE (plate identity by label; order by keys.plate_rank). Area: core.

### CORE-29 — C5 — tahoemap/tlib.py:461
- Code: `sm.loc[sm.is_dmso, "conc"] = 0.0` - the vehicle's parsed concentration is overwritten.
- Rule: D1 (a changed value keeps its source twin), "Nothing should be ... changed or modified".
- Disposition: TWIN - `conc_source` (parsed value) beside `conc`. Area: core.

### CORE-30 — C8 — tahoemap/tlib.py:477
- Code: `top = g.sort_values("n", ascending=False).drop_duplicates("sample").set_index("sample")` - two barcode values
  with equal cell counts are resolved by the default (unstable) sort over the concatenated _barcodes.csv row order.
- Rule: A6 (ties broken by data keys or marked), C8.
- Disposition: FIX - stable sort by (n desc, value asc); flag samples whose top count is tied ('well position tie').
  Area: core.

### CORE-31 — C9 — tahoemap/tlib.py:485-498
- Code: `score = float(purity.median()) - 0.01 * dup`; `if slot.min() == 0: slot = slot + 1`;
  `log("  WARNING: no barcode field identifies the sample well cleanly; consider --layout")` - the purity check
  exists only as a log line.
- Rule: brief 1 ("If there is a reason to doubt, do not remove, rather alert"): the alert must reach the outputs.
- Disposition: KEEP the rule (data only, no label) + FLAG - build_info.json records the chosen field, its median
  purity and the warning; slot_purity stays per sample. Area: core.

### CORE-32 — C1 — tahoemap/tlib.py:663-674
- Code: `for _, r in s[s["cells_log2_vs_plate"] < -3].iterrows(): ... if (other["cells_log2_vs_plate"] > -1).any():
  failed.append(r["sample"])`; docstring "Treated as technical failures and excluded from every analysis."
- Rule: A5 ("technical failures"), A4 (removal: CORE-53).
- Disposition: FLAG - flag id with the numeric rule (cells_log2_vs_plate < -3 and a same-drug well at >= conc with
  > -1); NUMBERS-ONLY docstring. Area: core.

### CORE-33 — C1 — tahoemap/tlib.py:73, 652-660
- Code: `is_toxic`: `if not cells < -1 or not float(cells_beyond_row(cells, row)) < -1 or higher_keeps: return False;
  return not (math.isfinite(best_well) and best_well >= TOXIC_BEST_WELL)`, TOXIC_BEST_WELL = -0.5.
- Rule: A5 ("toxic" is a verdict).
- Disposition: FLAG + NUMBERS-ONLY - the four inequalities become one flag id whose text states them. Area: core.

### CORE-34 — C4 — tahoemap/tlib.py:70, 577-584
- Code: `return np.where(np.abs(r) > ROW_SHIFT, np.maximum(c, c - r), c)` (ROW_SHIFT = 0.8): the written value
  `cells_log2_beyond_row` (wells.csv) and `cells_log2_best_well` (drugdose.csv) switch formula at a flag threshold;
  docstring "a row of toxic neighbours at a high dose is no reason to subtract their loss".
- Rule: A3 (a flag threshold changes a value), A5.
- Disposition: FIX - write `cells_log2_vs_plate` and `cells_log2_minus_row = c - row` as plain values; the 0.8 switch
  only inside the flag function; NUMBERS-ONLY docstring. Area: core.

### CORE-35 — C3 — tahoemap/tlib.py:587-591
- Code: `return re.sub(r"\s*\((?:[^()]|\([^()]*\))*\)\s*$", "", str(name)).strip()` - merges drugs by a name pattern;
  used by tables, embed (seeded halves), direction, direction_view, validate, query, vault, html_map, explorer,
  reference, mechanisms.
- Rule: A1 (a name pattern decides grouping), brief 3.6 (NAME_PATTERN rules are suite lists).
- Disposition: XREF - salt grouping only as a cross-reference after the numbers (labelled as a name rule, listed in
  variant K as rule-caused); numeric stages use drug identity only. Area: reference-xref.

### CORE-36 — C3 — tahoemap/tlib.py:594-597
- Code: `f"{c:.6g}" if np.isfinite(c) else f"plate:{p}"` - an unknown dose is keyed by the plate's name.
- Rule: A1, A6.
- Disposition: LABEL-FREE - fallback key from keys.plate_rank. Area: core.

### CORE-37 — C7 — tahoemap/tlib.py:617-635; atlas_core.py:902-905
- Code: `drivers.append(f"{sym}({vt})" if vt else sym)`; `lines_df = lines_df.join(cl, on="cell_line_id")` - cell_name,
  Cell_ID_DepMap, Organ, drivers in effects/lines.csv (numeric layer); the column name uses "driver".
- Rule: A2, D2 (genotype in a separate cross-reference table), A5 ("driver").
- Disposition: XREF - lines.csv keeps the key and numbers; annotations go to the xref genotype part with the source
  column names. Area: validate-genotype.

## stream.py

### CORE-38 — C3 — tahoemap/stream.py:281-286, 478-479 (also atlas_core.py:568-569)
- Code: `plates = sorted(by_plate, key=lambda p: (len(p), p))`; `jobs = [(gid, p, by_plate[p], ...) for gid, p in
  enumerate(plates)]` - group ids, the groupNNN file names and the row order of sample_map.csv follow the plate
  names.
- Rule: A6 (orders from data keys, never names).
- Disposition: LABEL-FREE - plate order by keys.plate_rank (data); group files keyed by a run-local index recorded
  beside the plate label. Area: core.

### CORE-39 — C3 — tahoemap/stream.py:140-159
- Code: `v = sorted(vals)[0]` - a file spanning two plates is assigned to the smaller plate name.
- Rule: A1. Values do not depend on it: profiles are keyed by sample and summed across groups (atlas_core.py:658-671).
- Disposition: KEEP + TEST (a test that splitting a plate's files across groups leaves every profile sum unchanged).
  Area: core.

### CORE-40 — C9 — tahoemap/stream.py:268-277
- Code: `pmap = json.load(open(pmap_path, encoding="utf-8")) if os.path.exists(pmap_path) else {}` (handle not
  closed); `with open(pmap_path, "w", encoding="utf-8") as fh: json.dump(pmap, fh, indent=0)` (in place: an
  interrupted write leaves invalid JSON and the next streamed build stops at json.load).
- Rule: brief 2 (Windows, hazards).
- Disposition: FIX - read with a context manager; write with common.write_json. Area: core.

### CORE-41 — C9 — tahoemap/stream.py:508-513
- Code: `with open(os.path.join(args.out, "build_info.json"), "w", encoding="utf-8") as fh: json.dump({...}, fh)` and
  `sm.to_csv(...)`, `checks.to_csv(...)` in place.
- Rule: brief 2 (atomic writes).
- Disposition: FIX - common.write_json / write_csv; build_info gains `source_tables_not_read` (CORE-24),
  `file_list_source` (CORE-44), vehicle rule (CORE-16), dropped-token counts (CORE-47). Area: core.

### CORE-42 — C9 — tahoemap/stream.py:497-503 (also atlas_core.py:593-599)
- Code: `pd.read_csv(m.replace("_profiles", "_barcodes"), ...)`, `m.replace("_profiles", "_samples")` on the whole
  path: an output folder whose path contains "_profiles" yields wrong file names.
- Rule: brief 2 (paths on the user's PC).
- Disposition: FIX - replace in the base name only. Area: core.

### CORE-43 — C9 — tahoemap/stream.py:290-293, 482-485; atlas_core.py:462-496
- Code: `per_worker = 5000 * G * 4 / 1e9 * 1.3 + 1.0` (2.63 GB at G = 62,713); acc grows by
  `acc = np.concatenate([acc, np.zeros((new - cap, G), dtype=np.float32)])`, holding old and new arrays at once
  (~3.1 GB for one step above 5,000 profiles); no `--memory-gb`, no mem_need.
- Rule: brief 2 (memory targets set by `--memory-gb`), brief lesson on mem_need.
- Disposition: FIX - worker count from common.mem_need and `--memory-gb`; acc sized from the plate's profile count
  (known from the files' key sets) instead of growth by concatenation. Area: core.

### CORE-44 — C9 — tahoemap/stream.py:73-88
- Code: `log(f"  could not list the files ({e}); using the known naming of 3,388 files")` - the build continues on
  an assumed file list; the fact is only in the log.
- Rule: brief 1 ("rather alert").
- Disposition: KEEP + record `file_list_source` ("api" / "assumed naming") in build_info.json. Area: core.

### CORE-45 — C4 — tahoemap/stream.py:267, 466-467 (cli.py:100)
- Code: `rels = names[:args.limit_files] if args.limit_files else names`; `exprs = exprs[:args.limit_files]`.
- Rule: A4 (files left out). It is a trial option, off by default, recorded as `limit_files` in build_info.json and
  the build stamp.
- Disposition: KEEP (labelled trial option; every later stamp inherits `limit_files`). Area: core.

### CORE-46 — C4 — tahoemap/stream.py:456-465 (cli.py:101-102)
- Code: `partial = bool(missing) and not args.limit_files`; with `--allow-partial` the build uses the files present.
- Rule: A4; brief 1 ("rather alert").
- Disposition: KEEP + FLAG - `partial` and the missing count recorded in build_info and carried into every stage
  stamp and the explorer header. Area: core.

## atlas_core.py - build

### CORE-47 — C2 — tahoemap/atlas_core.py:499-505
- Code: `bad = (vals < 0) | (vals >= G); if bad.any(): vals = np.where(bad, 0, vals); ex[bad] = 0.0` - entries with
  a token id outside [0, G) are dropped with no count.
- Rule: A4, D5 ("every token"), brief 2 (silent failures).
- Disposition: FIX - count dropped entries and their summed value per group (`_profiles` side file) and in
  build_info.json; stop when the count is above 0 unless an option accepts it. Area: core.

### CORE-48 — C2 — tahoemap/atlas_core.py:508-512
- Code: `for i in range(n):              # first entry of each row is a marker token: skipped` /
  `s, e = offs[i] + 1, offs[i + 1]`.
- Rule: D5 / A4 (an entry of every cell is not summed). It is the source format (entry 0 of each cell list is a
  marker, not a gene read).
- Disposition: KEEP + TEST - build_info.json records the distinct token ids and value range seen at entry 0; the
  build stops if entry 0 is not that marker id. Area: core.

### CORE-49 — C9 — tahoemap/atlas_core.py:522-527
- Code: `smeta.setdefault(s_, (p_, d_))` - a sample seen with two plates or two drugs keeps the first, silently.
- Rule: brief 2 (silent failures), A6 (file order decides).
- Disposition: FIX - record conflicting (sample, plate, drug) rows and stop. Area: core.

### CORE-50 — C9 — tahoemap/atlas_core.py:439-444
- Code: `except Exception: return path, "unknown"` - unreadable files form a plate group named "unknown" whose build
  then fails without naming the file or the error.
- Rule: brief 2 (silent failures).
- Disposition: FIX - stop naming the file and the exception. Area: core.

### CORE-51 — C9 — tahoemap/atlas_core.py:550-610
- Code: `cmd_build` (not called: cli uses stream.build_local) deletes groups: `if gid >= len(jobs): for f in
  glob.glob(old.replace("_profiles.csv", "*")): os.remove(f)` - contrary to stream.check_extra_groups.
- Rule: A4 (finished plates deleted), brief 2.
- Disposition: DELETE. Area: core.

## atlas_core.py - effects

### CORE-52 — C9 — tahoemap/atlas_core.py:115-118, 845 (also cli.py:840)
- Code: `warnings.filterwarnings("ignore", category=RuntimeWarning); np.seterr(all="ignore")` for the whole run.
- Rule: brief 2 (silent failures: divisions by zero and invalid values are never reported).
- Disposition: FIX - silence only the all-NaN slice warnings at their call sites; count NaN/inf produced per output
  array in info.json. Area: core.

### CORE-53 — C2 — tahoemap/atlas_core.py:860-861, 865, 1185
- Code: `failed = T.find_failed_wells(sm)`; `sm = sm[~sm["sample"].isin(failed["sample"])].reset_index(drop=True)`;
  `prof = prof[prof["sample"].isin(sm["sample"])]` - failed wells are absent from wells.csv, W1 ... DD_*, tensor;
  listed only in failed_wells.csv.
- Rule: A4 ("Every token, drug-dose, line, well ... is written"), "Nothing should be removed. At most things can be
  flagged."
- Disposition: FLAG - every well in every array; the rule of CORE-32 as a flag column. Area: core.

### CORE-54 — C4 — tahoemap/atlas_core.py:863, 986-990, 1084-1106 (tensor.py:75-78, 195-198)
- Code: `ref = drug & reliable if (drug & reliable).any() else drug`; plate-factor peers `p2 in reliable_plates`;
  `ii = ii_all[rel] if rel.any() else ii_all       # reliable wells only, unless there are none`; columns
  `unreliable_plate`, `unreliable_plate_only`, `wells_left_out`.
- Rule: A3 (a per-well status changes centres, scales, plate factors and pooled values), A1 (default by plate name,
  CORE-20), A4 (wells left out of a drug-dose), A5 ("unreliable").
- Disposition: OPTION-OFF - default: no plate excluded; when the user names plates, the excluded-plate values are
  written beside the default values and labelled; columns renamed by rule (e.g. `plate_excluded_by_option`). Area:
  core.

### CORE-55 — C2 — tahoemap/atlas_core.py:69, 866
- Code: `prof = prof[~prof["cell_line_id"].astype(str).str.strip().str.lower().isin(BAD_IDS)]` - cells without a
  cell-line id are absent from every output, including the well totals.
- Rule: A4, D5.
- Disposition: FLAG - one line entry for them (keyed by line_key), flag 'no cell line id in the source'; their counts
  in the well raw totals. Area: core.

### CORE-56 — C2 — tahoemap/atlas_core.py:36, 676-682 (also 927, 941-943; tensor.py:156)
- Code: `ok = nc >= MIN_CELLS; Y[ok] = np.log2(...)` - a profile with fewer than MIN_CELLS cells has no value (NaN):
  absent from base, W1, composition shift, offsets, R, DDL_*.
- Rule: A4 (a threshold decides presence), brief 1 defaults ("tests carry no minimum-size filters"), A3.
- Disposition: FLAG - log CPM computed for every profile with >= 1 cell; 'profile cells < min_cells' is a flag; the
  pooled statistics use every finite value; `--min-cells` changes only the flag (inert test variant min_cells). Area:
  core.

### CORE-57 — C4 — tahoemap/atlas_core.py:715-726
- Code: `elif med < 4 * MIN_CELLS: MIN_CELLS = max(3, int(med // 4))` and `if args.min_cells: MIN_CELLS =
  args.min_cells` - a module global set from the data or an option decides which profiles exist.
- Rule: A3 (once a flag threshold, it must not change values).
- Disposition: FLAG (with CORE-56: the value is recorded as the flag threshold in info.json and the registry). Area:
  core.

### CORE-58 — C2 — tahoemap/atlas_core.py:42, 625-628, 892
- Code: `keep = np.flatnonzero(pooled >= MIN_CPM)` (MIN_CPM = 2.0) - tokens below 2 CPM pooled are not columns of
  genes.csv, line_cpm, W1, W2, Z, DD_*, tensor.
- Rule: D5 ("every gene token is kept in every layer"), A4.
- Disposition: DELETE the filter - every token 0..G-1 is a column; tokens with zero reads flagged 'no reads in the
  source'. Area: core.

### CORE-59 — C3 — tahoemap/atlas_core.py:629-634
- Code: `keep = np.array([t for t in keep if t in sym.index and sym[t].lower() not in BAD_IDS], dtype=np.int64)` - a
  token whose symbol is missing, "", "none", "nan", "<na>" or "null" is dropped.
- Rule: A1 (a label decides presence), D5.
- Disposition: LABEL-FREE - presence by token id only; the symbol is a label column (empty allowed). Area: core.

### CORE-60 — C3 — tahoemap/atlas_core.py:629-637
- Code: `sym = sym[~sym.index.duplicated()]` (first gene-metadata row per token, file order);
  `labels = [f"{s} ({ens.get(t, t)})" if d else s ...]`.
- Rule: A6 (file order decides a label). Labels are not used by numbers here.
- Disposition: KEEP (label column, schema role label) + FIX - count tokens with conflicting metadata rows and record
  them. Area: core.

### CORE-61 — C7 — tahoemap/atlas_core.py:638-644, 893-899, 919, 969, 1035, 1077, 1096, 1119-1121, 1175, 1197, 1200-1201
- Code: `modules = {"S_PHASE": np.flatnonzero(allsym.isin(T.S_GENES).values), "G2M_PHASE": ..., "PROTEASOME": ...}`
  appended to every gene matrix (K = gK + 3); `pooled_cpm` of a module = `np.median(line_cpm[:, gK:], axis=0)`
  (another definition than for genes); module lfc/z in drugdose.csv; r2_modules / DD_r2_modules; modules.json.
- Rule: A1 (columns defined by symbols), A2 (cross-reference inside the numeric matrices), brief 3.6.
- Disposition: XREF - module columns leave the numeric matrices; the xref layer sums the listed tokens and runs the
  same core functions; PROTEASOME only with `--with-suite-lists`. Gene columns do not depend on the module columns
  (plate factors, centres, BH are per column over gene columns), so this changes no gene value. Area: reference-xref.

### CORE-62 — C2 — tahoemap/atlas_core.py:45, 681, 897-899, 1176
- Code: `expr_mask = line_cpm >= EXPR_FRAC * med[None, :]` (EXPR_FRAC = 0.25); `Y[:, ~expr_mask] = np.nan`;
  genes.csv `n_lines_expressing`; README "'expressed' flag". When half or more of the lines have no reads, med = 0
  and every line passes.
- Rule: A4 (a threshold decides presence), A5 ("expressing").
- Disposition: FLAG - values for every (line, gene); `expr_mask` written as a flag array named by its rule
  (line_cpm >= 0.25 x median line); NUMBERS-ONLY names. Area: core.

### CORE-63 — C9 — tahoemap/atlas_core.py:679 (with D5)
- Code: `Y[ok] = np.log2((counts[ok] + 0.5) / (tot[ok][:, None] + 1.0) * 1e6)` - for a token with no reads Y =
  log2(0.5 / (tot + 1) x 1e6), so r1 = -(log2(tot + 1) - its plate median): once every token is a column (D5),
  zero-read tokens get finite W1, Z and q driven only by library size and can pass the call rule.
- Rule: D5 (tokens with zero reads are flagged 'no reads in the source'), A3.
- Disposition: FLAG + TEST - per token and per profile 'no reads in the source'; all zero-read tokens form one
  gene_key_tie_group; the scale test (`--zero`) and the inert test include them; the spec states that their values
  are written as computed. Area: core.

### CORE-64 — C2 — tahoemap/atlas_core.py:60, 909-910, 957-964
- Code: `abund_ok = line_cells >= ABUND_MIN_FRAC * np.median(line_cells)` (0.02); `A[:, abund_ok] = ...`, other lines
  NaN in A, A2, zA, VA, DD_A, DD_Az; column `in_growth_analysis`.
- Rule: A4, A5 ("growth" reads relative abundance as growth).
- Disposition: FLAG - abundance for every line; flag 'line cells < 0.02 x median line'; column renamed by rule.
  Area: core.

### CORE-65 — C2 — tahoemap/atlas_core.py:78, 697-712
- Code: `if cols.size < min_genes: continue` (shift stays 0); `s[:, line] = np.where(k >= min_genes, v, 0.0)` - no
  composition correction (value 0) with no mark.
- Rule: brief 1 ("rather alert"), A4.
- Disposition: FLAG - 'composition shift not computed (< 200 genes)' per profile; the uncorrected twin (CORE-66)
  covers the value. Area: core.

### CORE-66 — C5 — tahoemap/atlas_core.py:925-926 (also 1156; tensor.py:157-158)
- Code: `r1 -= shift[:, :, None]                     # r1c: every gene (and module) relative to the profile's shift`
  - W1, W2, Z, DD_lfc, DD_z, q, beta and tensor R / DDL_* exist only after the composition correction.
- Rule: D1 (every corrected value keeps its uncorrected twin).
- Disposition: TWIN - values without the composition shift (R_raw / rz and the pooled twins named in the spec). Area:
  core.

### CORE-67 — C2 — tahoemap/atlas_core.py:927-932
- Code: `wi, lj = np.nonzero(ok)` - composition_shift.parquet holds only profiles with nc >= MIN_CELLS.
- Rule: A4.
- Disposition: UNCAP - every profile, with the min-cells flag column. Area: core.

### CORE-68 — C2 — tahoemap/tlib.py:49; atlas_core.py:933-935 (tensor.py:162)
- Code: `W1[cnt < MIN_LINES] = np.nan` (MIN_LINES = 5).
- Rule: A4 (a minimum count decides presence).
- Disposition: FLAG - W1 for every well-gene with >= 1 finite line; flag 'fewer than 5 lines'; n_lines written.
  Area: core.

### CORE-69 — C9 — tahoemap/atlas_core.py:780-794
- Code: `out = np.zeros(len(v))` ... `if rowl[i] and m.any(): out[i] = float(np.median(v[m]))` - a well with no other
  drug well in its plate row (or no well name) gets row value 0, not NaN; wells named `slot<s>` share row "s".
- Rule: brief 2 (silent defaults), A4.
- Disposition: FIX - NaN when there is no peer; count of row peers written. Area: core.

### CORE-70 — C8 — tahoemap/atlas_core.py:283-291
- Code: `keys.append(sub.idxmax())` (first (plate, dose) in label order on a tie);
  `if k[0] not in largest or n.get(k, 0) > n.get(largest[k[0]], 0)` (first key in label order on a tie) - which
  group a small (plate, dose) joins, and so its plate factor, depends on label order when sizes tie.
- Rule: A6, A1.
- Disposition: LABEL-FREE - ties broken by a data key (vp_key) or marked as ties in plate_scale.csv. Area: core.

### CORE-71 — C3 — tahoemap/atlas_core.py:253-255, 797-807, 1069; tlib.py:671; atlas_core.py:317
- Code: donors `m = jj[use[jj] & (drug[jj] != d)]`; same-drug tests in find_failed_wells and best_higher_dose;
  drug-dose grouping by (drug, dose); plate-factor peers by `d2 == d`.
- Rule: A1. These read labels only as identities of the experimental design (same / different drug, dose, plate,
  slot): consistent relabelling gives the same numbers.
- Disposition: KEEP (design identities; covered by invariance variants R, N, K, P). Area: core.

### CORE-72 — C5 — tahoemap/atlas_core.py:1004-1006, 1011-1013, 1090, 1092
- Code: `DD_lfc[d] = np.nanmean(W2[ii], axis=0)`; Z, DD_z, q from W2 - the pooled values exist only after the
  well-position correction (W1 is saved per well, but no pooled twin).
- Rule: D1 (DD_lfc_W0 beside DD_lfc).
- Disposition: TWIN - DD_lfc_W0 = nanmean(W1[ii]); z/q twins per the spec. Area: core.

### CORE-73 — C5 — tahoemap/atlas_core.py:1018-1023, 327; tlib.py:568-574
- Code: `Z[rows] /= FG[g][None, :]` with `fac[g] = max(1.0, raw[g])` and FG = max(factor, ratio / 1.3); DD_z, DD_qup,
  DD_qdn, calls, replicate_r follow; docstring "a noisy plate is only ever widened, a quiet one never narrowed".
- Rule: D1 (z_unscaled beside z, q unscaled, call_unscaled), A5 ("noisy", "quiet").
- Disposition: TWIN - Z_unscaled, DD_z_unscaled, q_unscaled, call_unscaled; NUMBERS-ONLY docstring. Area: core.

### CORE-74 — C9 — tahoemap/atlas_core.py:197-204 (tensor.py:215)
- Code: `s = np.where((s > 0) & np.isfinite(s), s, np.where(sd > 0, sd, 1.0))` - zero spread gives s = 1 silently;
  tensor uses NaN for the same case.
- Rule: brief 2 (silent defaults); one rule for one quantity.
- Disposition: FIX - one rule for both; the scale source (mad / sd / none) recorded per column. Area: core.

### CORE-75 — C1 — tahoemap/atlas_core.py:93, 237-238, 1009-1012, 1029
- Code: `wells_df["position_clean_donors_median"] = ...`; `log(f"  pass 2: clean donors only (|pass-1 z| < ...")`.
- Rule: A5 ("clean" in an output column and log).
- Disposition: NUMBERS-ONLY - name by the rule (e.g. `position_donors_absz_lt3_median`). Area: core.

### CORE-76 — C5 — tahoemap/atlas_core.py:1059-1065, 1093
- Code: `effA, _ = loo_matrix(A, slot, dname, drug); A2 = A - effA` - only A2 and zA are saved; DD_A from A2.
- Rule: D1 (abundance_uncorrected).
- Disposition: TWIN - save A and DD_A_uncorrected (nanmean of A over used wells). Area: core.

### CORE-77 — C3 — tahoemap/atlas_core.py:1069-1070
- Code: `groups = wd.groupby(["drug", "dose"], sort=True).indices; keys = sorted(groups)` - drug-dose row order (DD_*,
  drugdose.csv, explorer `p/NN/DDDD.js`) follows drug names.
- Rule: A6.
- Disposition: LABEL-FREE - rows in keys.dd_key order (ties marked). Area: core.

### CORE-78 — C3 — tahoemap/atlas_core.py:868
- Code: `lines = sorted(by_line.index[by_line >= T.MIN_LINE_CELLS])` - the line axis of every array follows the
  cell_line_id text.
- Rule: A6.
- Disposition: LABEL-FREE - keys.line_key order. Area: core.

### CORE-79 — C3 — tahoemap/atlas_core.py:916, 920-922, 1048-1049, 1186
- Code: `plates = sorted(sm["plate"].unique(), key=lambda p: (len(p), p))`; wells of a plate in sample-map (file
  first-seen) order - rows of wells.csv, W1 ..., plates.csv, plate_offset.npy, plate_scale.csv.
- Rule: A6.
- Disposition: LABEL-FREE - keys.plate_rank and keys.well_key (tied plates' wells marked). Area: core.

### CORE-80 — C3 — tahoemap/atlas_core.py:628, 1170-1176
- Code: `keep = np.flatnonzero(pooled >= MIN_CPM)` - gene columns in ascending token id (the source's numbering).
- Rule: A6, A1 (variant P permutes token order).
- Disposition: LABEL-FREE - columns in keys.gene_key order (reads_total desc, data_digest); identical-data tokens in a
  gene_key_tie_group. Area: core.

### CORE-81 — C2 — tahoemap/atlas_core.py:1068-1069 (tensor.py:196-198)
- Code: `wd = wells_df[drug]; groups = wd.groupby(["drug", "dose"], sort=True).indices` - vehicle wells have W1/W2/Z
  rows but no drug-dose row: no DD_lfc, DD_z, q, DD_A, DD_beta, DDL_*.
- Rule: A4 (every drug-dose written; brief 2 counts 1,132 rows incl. the vehicle).
- Disposition: SCHEMA - vehicle drug-dose row(s) pooled by the same rules (flagged as vehicle). Area: core.

### CORE-82 — C2 — tahoemap/atlas_core.py:1103-1104
- Code: `"wells": ",".join(sorted(set(w["well"].astype(str))))`, `"plates": ",".join(sorted(set(...)))` - two used
  wells at the same position on two plates appear once; the plate of each well is lost.
- Rule: A4.
- Disposition: UNCAP - `used_wells` as "plate:well" for every used well (as wells_left_out already is). Area: core.

### CORE-83 — C5 — tahoemap/atlas_core.py:1124-1125, 1193
- Code: `q_up = bh_columns(norm_sf(DD_z)).astype(np.float32)` - the p values are not saved; q is float32 and
  underflows to 0.
- Rule: D1 ("unadjusted twins of adjusted ... tests"), brief lesson q underflow.
- Disposition: TWIN - p_up, p_dn (or log10 p) and log10_q in float64-derived form. Area: core.

### CORE-84 — C4 — tahoemap/atlas_core.py:48, 51, 1126-1132
- Code: `sig_up = (q_up < Q_CUT) & (DD_lfc >= LFC_MIN)` (0.10, log2 1.2); n_genes_up / down / n_sig_genes.
- Rule: A3 if read as a flag; it is a stated numeric rule applied uniformly (a call), and feeds the beta gene set
  (CORE-88) and 'wells disagree'.
- Disposition: KEEP - schema role statistic with its definition; call_unscaled twin (CORE-73). Area: core.

### CORE-85 — C8 — tahoemap/atlas_core.py:96, 810-828
- Code: `cols = fin[np.argsort(-zz[fin])[:top]]` (top = 500, default quicksort) - genes tied at rank 500 are chosen
  by column position (token order); `ok.sum() >= 10 and X[a, ok].std() > 0` otherwise skipped.
- Rule: A6 (unmarked tie, order from labels).
- Disposition: FIX - stable order by (|z| desc, gene_key); ties at the cut marked; number of genes and pairs used
  written. Area: core.

### CORE-86 — C1 — tahoemap/atlas_core.py:380-412
- Code: `f.append("toxic" if T.is_toxic(...) else "low cells (technical?)")`, "plate-row cell shift", "transcription
  drop", "cell-cycle shift" (from S_PHASE/G2M_PHASE module values), "composition shift", "noisy plate (z scaled)",
  "unreliable plate only", "position not correctable", "wells disagree"; literal thresholds -1, 0.8, -0.4, -0.3,
  -0.5, 0.5, 0.25, 4, 0.2, 1.2, 100, 0.1.
- Rule: A5 (verdict words), A3 / lesson (flag thresholds only in flag functions), A2 ('cell-cycle shift' reads
  published-list modules).
- Disposition: FLAG - flag ids in flags_registry.json (rule, source, level, numeric template); 'cell-cycle shift'
  computed in xref from the module values. Area: core.

### CORE-87 — C1 — tahoemap/atlas_core.py:103-104, 433-436
- Code: `ARTIFACT_FLAGS = ("toxic", ...)`; `def has_artifact(flags)` - atlas_core's copy (read only by
  tests/test_port.py).
- Rule: A5, A3 (as CORE-02/03).
- Disposition: DELETE (the registry replaces it). Area: core.

### CORE-88 — C2 — tahoemap/atlas_core.py:63, 1153
- Code: `todo = [j for j in range(Wp) if used[off + j] and n_sig[dd_of_well[off + j]] >= MIN_SIG_BETA]` (20) - beta,
  rcor, DD_beta, DD_rcor are NaN for drug-doses with fewer than 20 called genes.
- Rule: A4 (a minimum size decides presence).
- Disposition: FLAG - compute wherever the fit is defined; n genes used written; flag '< 20 called genes'. Area:
  core.

### CORE-89 — C2 — tahoemap/atlas_core.py:331-345
- Code: `beta[n < min_n] = np.nan; r[n < min_n] = np.nan` (min_n = 10).
- Rule: A4.
- Disposition: FLAG - slope for n >= 2, correlation for n >= 3; n written; flag n < 10. Area: core.

### CORE-90 — C5 — tahoemap/atlas_core.py:1155-1161
- Code: `X = r1[j][:, cols] - eff[off + j, cols][None, :]` (r1 already minus the composition shift).
- Rule: D1 (response_uncorrected).
- Disposition: TWIN - beta and rcor from residuals without the position effect (and without the shift, per CORE-66).
  Area: core.

### CORE-91 — C7 — tahoemap/atlas_core.py:729-748, 906-908
- Code: `if re.match(r"^[A-Z][a-z]{0,2}\d+[A-Za-z*]", ch): ch = "p." + ch`;
  `if sym and ch.startswith("p.") and len(ch) > 3 and " " not in ch: items.add(f"{sym} {ch}")` - genotype in
  lines.csv; other variant descriptions dropped; values rewritten with "p.".
- Rule: A2, D2, A4.
- Disposition: XREF + UNCAP - every source value verbatim in the xref genotype part. Area: validate-genotype.

### CORE-92 — C7 — tahoemap/atlas_core.py:1135-1136
- Code: `drugs_meta = T.load_drugs(idx); dd = dd.join(drugs_meta, on="drug")` - targets, moa_fine, moa_broad,
  approved in drugdose.csv.
- Rule: A2 (annotations in the numeric layer).
- Disposition: XREF. Area: reference-xref.

### CORE-93 — C1 — tahoemap/atlas_core.py:1211-1261
- Code (README_effects.md): "how strongly each line shows the drug's consensus response ... (1 = typical line, 0 = no
  response)"; "DD_A ... (negative = line depleted vs the others)"; "plate_offset ... how far the plate's DMSO wells
  sit below its drug median"; "'expressed' flag"; "unreliable plates kept out of pooled drug-doses"; "a gene noisier
  on one plate ... is widened further (never narrowed)"; "'toxic' needs it < -0.5".
- Rule: A5 (signs and words as meaning); lesson "No interpretation words in docstrings or README texts".
- Disposition: NUMBERS-ONLY - generated from schema.py definitions (formula and constants per file). Area: core.

### CORE-94 — C1 — tahoemap/atlas_core.py:724, 972-973, 996-997, 1024-1025, 1053-1057, 1059, 1139-1142, 1144
- Code (run.log): "(trial run?)"; "Unreliable plates (kept out of pooled drug-doses, centres and plate-factor
  peers)"; "plate factors (z widened on noisy plates)"; "Growth (relative abundance) ..."; "drug-doses flagged: toxic
  ..., low cells (technical?) ..."; "Pass 3: how strongly each cell line shows each drug's consensus response".
- Rule: A5.
- Disposition: NUMBERS-ONLY. Area: core.

### CORE-95 — C1 — tahoemap/atlas_core.py:306, 332, 383-388, 697-701, 780-782, 797-798, 1114, 1122
- Code: docstrings "a noisy plate is only ever widened, a quiet one never narrowed", "(the consensus effect)", "A
  drug that makes a few genes take a large share of the counts lowers every other gene's CPM by this much",
  "Recovery and depth shift by whole plate rows on some plates", "the best (highest) cells_log2_vs_plate"; columns
  `cells_log2_best_well`, `cells_log2_best_higher_dose`.
- Rule: A5 ("best", mechanism statements).
- Disposition: NUMBERS-ONLY - columns renamed by rule (`cells_log2_max_used_well`,
  `cells_log2_max_higher_dose`); docstrings state formulas. Area: core.

### CORE-96 — C1 — tahoemap/atlas_core.py:348-363
- Code: `dose_shape` returns "none", "single dose", "all doses, stronger at high dose", "all doses, flat", "top dose
  only", "rises with dose", "two highest doses", "inconsistent across doses" (thresholds 2.0, 1.0, 0.75 x thr, 0.5);
  tables.dose_shape_codes reproduces it as columns.
- Rule: A5 (words for a pattern).
- Disposition: NUMBERS-ONLY - tables writes the per-dose z values (and, if kept, numeric codes defined by their
  inequalities); the function here is deleted. Area: tables.

### CORE-97 — C1 — tahoemap/atlas_core.py:415-430
- Code: `gene_flags`: adds "noisy plate (z scaled)" when `pscale > PLATE_SCALE_FLAG`, "position correction
  uncertain", "position effect removed" when `abs(poseff) > 0.2`; used by tables.py:282 and query.
- Rule: A5, A3 lesson (thresholds in flag functions only).
- Disposition: FLAG - per-gene flag ids in the registry. Area: tables.

### CORE-98 — C1 — tahoemap/atlas_core.py:1383-1390
- Code: `position_flag`: `"not correctable" if a else "uncertain" if b else (f"removed {2 ** e:.2f}x" if abs(e) > 0.2
  else "")` - not called.
- Rule: A5.
- Disposition: DELETE. Area: core.

### CORE-99 — C1 — tahoemap/atlas_core.py:1413-1417
- Code: `drug_best_dose`: "Row of each drug's strongest dose (most significant genes; ties -> higher dose)" - not
  called.
- Rule: A5 ("strongest"), A4 (one dose per drug).
- Disposition: DELETE. Area: core.

### CORE-100 — C9 — tahoemap/atlas_core.py:1264-1380, 1393-1410
- Code: class `FX` (not used by any stage): caches memory maps in `self._c` (Windows: files cannot be replaced while
  mapped); `col_of` returns the first symbol/label match; `svd()` builds the whole N x gK float64 matrix with
  `np.nan_to_num` (NaN -> 0); `gene_flag_col`, `signif` unused.
- Rule: brief 2 (Windows maps), A1 (lookup by symbol), A4 (NaN changed to 0).
- Disposition: DELETE. Area: core.

### CORE-101 — C2 — tahoemap/atlas_core.py:54, 57
- Code: `N_PCS = 3  # broad components removed before co-regulation`, `TOP = 25  # top genes per drug, drugs per
  gene, etc.` - unused constants of the old method (a top-N cap and a component removal).
- Rule: A4 (top-N without "k of N").
- Disposition: DELETE. Area: core.

### CORE-102 — C3 — tahoemap/atlas_core.py:99-100
- Code: `NOISE_RNA_RE = re.compile(r"^(7SK|RN7SK|RNU|SNOR|SCARNA|MT-|MTND|MTCO|MTATP|MTCY|RP[LS]\d+[A-Z]*P\d|H1-\d|
  H[2-4]C\d|H2[AB]C\d|ENSG)")  # RULEBOOK rule 7` - used by tables.py:1498, embed.py:545, query.py:2440 to treat
  genes by name.
- Rule: A1 (a name pattern), brief 3.6 (NAME_PATTERN rules off by default).
- Disposition: OPTION-OFF - a suite name rule in the xref layer, `--with-suite-lists` only, flag only. Area:
  reference-xref.

### CORE-103 — C9 — tahoemap/atlas_core.py:760-770
- Code: `save_npy`: `except PermissionError: os.remove(tmp); sys.exit(...)` - no retry (common.replace_file retries
  ~3 s on Windows and raises FileInUse naming the holders).
- Rule: brief 2 (Windows).
- Disposition: FIX - use common.save_npy. Area: core.

### CORE-104 — C9 — tahoemap/atlas_core.py:725-726, 831-841, 1180-1190, 1200-1207
- Code: `genes_df.to_csv(...)`, `lines_df.to_csv(...)`, `wells_df.to_csv(...)`, `dd.to_csv(...)`, info.json,
  modules.json, README, complete.json written in place.
- Rule: brief 2 (atomic writes; an interrupted run leaves half-written tables beside complete arrays).
- Disposition: FIX - common atomic writers; complete.json still last. Area: core.

### CORE-105 — C9 — tahoemap/atlas_core.py:648-694, 1124-1125, 180-194
- Code: per plate `counts`, `Y`, `r1` (96 x 50 x K float32 = 1.2 GB each at K = 62,716); log_cpm promotes to float64
  (`/ (tot[ok][:, None] + 1.0)`: 2.4 GB per temporary); `np.nanmedian(Y[drug], axis=0)` copies; `bh_columns` on
  Dn x K float64 (0.57 GB per array, about seven at once); none chunked, no mem_need.
- Rule: brief 2 (`--memory-gb`), lesson "Never build a whole D x G float64 array; chunk by common.chunk_size".
- Disposition: FIX - chunk by gene columns from common.chunk_size(memory_gb); float32 arithmetic in log_cpm; BH per
  column block; mem_need from the arrays held at once. Area: core.

### CORE-106 — C9 — tahoemap/atlas_core.py:1006, 1014, 1191-1199
- Code: `c, s = robust_cols(W2, ref)` and the per-well `eff` of pass 2 are not saved; Z cannot be recomputed from the
  saved files.
- Rule: brief 1 ("raw ... accessible"); D1 (twins need the parts).
- Disposition: SCHEMA - save `gene_center`, `gene_scale` (K) and the scale source; eff = W1 - W2 documented (or
  saved where W1 is NaN). Area: core.

### CORE-107 — C9 — tahoemap/atlas_core.py:72; cli.py:436-446
- Code: `EFFECTS_VERSION = 3`; `adopt_reused`: `if read_stamp(a.out, "effects") is None and effects_complete(a.out):
  stamp_stage(...)` - with `--reuse-atlas`, effects of the old method are adopted when their complete.json says 3.
- Rule: hazard: unconverted numbers adopted as current.
- Also: build and effects share one version number (`stage_version`: `if stage in ("build", "effects"): return
  A.EFFECTS_VERSION`, cli.py:294-296; stamps at cli.py:443, 539): bumping it for an effects change marks the
  multi-day build out of date, and a build change cannot be versioned alone.
- Disposition: FIX - a separate BUILD_VERSION (bumped by CORE-47/48/49 changes) and a bumped EFFECTS_VERSION;
  `--reuse-atlas` adopts builds only. Area: contract.

### CORE-108 — C9 — tahoemap/tlib.py:667-668; atlas_core.py:952-954
- Code: failed_wells.csv `cells_log2_vs_plate = log2(n_cells / median)` from sample-map cells (all lines) vs
  wells.csv `cells_log2_vs_plate` from cells summed over kept lines (median over drug wells): one name, two
  definitions.
- Rule: schema clarity (numbers with their definitions).
- Disposition: SCHEMA - distinct column names with their definitions. Area: core.

## tensor.py

### CORE-109 — C2 — tahoemap/tensor.py:20-25, 58, 62-67, 120-125, 173
- Code: `AMB_FRAC = 0.25`; `return np.asarray(expr_mask, dtype=bool) & (lc >= AMB_FRAC * pc[None, :])`;
  `r2[:, ~measured] = np.nan` - (line, gene) pairs below 0.25 x the gene's pooled CPM are NaN in R, DDL_lfc, DDL_z.
  measured_mask is also called by tables.py; AMB_FRAC is read by tables.py, direction.py, vault.py.
- Rule: A4 (a threshold decides presence), A3, A5 (docstring "ambient-only", "truly expresses").
- Disposition: FLAG - values for every (well, line, gene); `line_measured.npy` kept as a flag array named by its rule
  (expr_mask and line_cpm >= 0.25 x pooled_cpm). Area: core.

### CORE-110 — C2 — tahoemap/tensor.py:26-29, 59, 174-177
- Code: `cpm_min = np.where(tot > 0, E_MIN * 1e6 / np.maximum(tot, 1.0), np.inf)`; `low = (lcpm[None, :, :] <
  cpm_min[:, :, None]) & np.isfinite(r2)`; `r2[low] = np.nan` (E_MIN = 2.0 expected counts).
- Rule: A4, A3.
- Disposition: FLAG - the expected count line_cpm x profile UMI / 1e6 written (or derivable from saved
  well_line_umi and line_cpm) and 'expected count < 2' as a flag; values kept. Area: core.

### CORE-111 — C5 — tahoemap/tensor.py:156-158, 171
- Code: `r1 -= shift[:, :, None]`; `r2 = r1[:, :, :gK] - eff[rows][:, None, :gK]` - R holds only the doubly corrected
  value.
- Rule: D1 ("R_W0 beside R", "rz / R_raw").
- Disposition: TWIN - R_W0 (r1 after the shift, before eff) and R_raw (log2 CPM minus the line baseline, no shift);
  disk sized by common.disk_need (each 16.86 GB float32 at G = 62,713). Area: core.

### CORE-112 — C5 — tahoemap/tensor.py:199-201, 217-229
- Code: `Z = (X - c[:, None, :]) / s[:, None, :] / fw[:, g0:g1].T[:, :, None]`; `lfc = ... (agg @ Xf) /
  np.maximum(n_x, 1)`; `zz = ... (agg @ Zf) / np.sqrt(np.maximum(n_z, 1))` - DDL_lfc from R (after eff), DDL_z divided
  by the plate factor FG.
- Rule: D1 (DDL_lfc_W0; z_unscaled).
- Disposition: TWIN - DDL_lfc_W0 (pooled R_W0) and DDL_z_unscaled (no `fw` divisor). Area: core.

### CORE-113 — C2 — tahoemap/tensor.py:202-203, 228-229
- Code: `open_memmap(... "DDL_lfc.npy.tmp"), (gK, Dn, L), np.float16)`; `np.clip(zz, -6e4, 6e4)...astype(np.float16)`
  - DDL_* are always float16 (relative rounding up to 2^-11 = 4.9e-4); |z| above 6e4 is clipped with no count.
- Rule: A4 (a value changed without a mark), brief 2 sizes (DDL float16 7.1 GB, float32 14.2 GB).
- Disposition: SCHEMA - dtype per array in schema.py (float16 default with an option for float32); the number of
  clipped values written to info.json and flagged. Area: core.

### CORE-114 — C2 — tahoemap/tensor.py:72-76, 195-198
- Code: `ref = drug & reliable if (drug & reliable).any() else drug`; `used = wells["used_in_drugdose"]`;
  `m = used & (ddr >= 0)` - DDL pools only wells used by effects (no excluded plates, no vehicle drug-dose row).
- Rule: A4, A3 (same as CORE-54, CORE-81).
- Disposition: SCHEMA - follows CORE-54 (default: every plate) and CORE-81 (vehicle rows). Area: core.

### CORE-115 — C2 — tahoemap/tensor.py:42, 118, 144, 184
- Code: `keep = genes["token"].to_numpy()[:gK]`; `well_counts = np.zeros((N, gK), dtype=np.float32)`;
  `well_counts[rows] = counts[:, :, :gK].sum(axis=1)` - "the raw layer, per well" holds kept tokens (CORE-58),
  kept lines (CORE-55, MIN_LINE_CELLS) and kept wells (CORE-53) only; float32 holds integers exactly only up to
  16,777,216.
- Rule: brief 1 ("raw ... accessible"), A4, D5.
- Disposition: UNCAP - every well x every token (G), counts over all cells of the well (with and without line id), an
  integer or float64 dtype. Area: core.

### CORE-116 — C9 — tahoemap/tensor.py:94, 207-231
- Code: `def run(out, dtype="float32", keep_well=True, chunk=384, check=True)`; per chunk X, sub, Z, Xf, Ff, Zf, Fz
  (each cg x N x L float32, 103 MB at 384) and agg products (Dn x cg*L).
- Rule: lesson "chunk by common.chunk_size"; brief 2 (`--memory-gb`).
- Disposition: FIX - chunk from common.chunk_size(memory_gb, bytes per gene). Area: core.

### CORE-117 — C9 — tahoemap/tensor.py:143-190
- Code: per plate `A.plate_residuals(...)` (counts, Y, r1: 96 x 50 x K float32, 1.2 GB each at K = 62,716; float64
  temporaries in log_cpm 2.4 GB), `r2` (1.2 GB), `low` (0.3 GB), held beside W1, eff, well_counts (0.34 GB each) and
  plate_base (14 x 50 x gK float32, 0.18 GB); no mem_need.
- Rule: brief 2 (`--memory-gb`), CORE-105.
- Disposition: FIX - plate residuals per gene block; mem_need checked before the stage. Area: core.

### CORE-118 — C9 — tahoemap/tensor.py:143, 235-242
- Code: `R = open_memmap(os.path.join(td, "R.npy.tmp"), (gK, N, L), ...)` is written in full also with
  `--no-well-tensor` and removed at the end (`os.remove(tmp)`): 16.86 GB float32 (8.4 GB float16) of temporary disk.
- Rule: brief 2 (disk need, common.disk_need).
- Disposition: FIX - disk_need counts the temporary; `os.remove` replaced by common.remove_file (Windows retry). Area:
  core.

### CORE-119 — C9 — tahoemap/tensor.py:107
- Code: `A.MIN_CELLS = int(info.get("min_cells", A.MIN_CELLS))        # log_cpm reads the module global` - a stage
  sets another module's global; a later call in the same process inherits it.
- Rule: brief 2 (hazards); A3 (min_cells as a flag threshold must not change values).
- Disposition: FIX - min_cells passed as an argument (and, per CORE-56, no longer deciding values). Area: core.

### CORE-120 — C9 — tahoemap/tensor.py:238, 255-256
- Code: `os.remove(tmp)`; `with open(os.path.join(td, "info.json"), "w", encoding="utf-8") as fh: json.dump(meta, fh,
  indent=1)` - in place, no retry.
- Rule: brief 2 (atomic writes, Windows).
- Disposition: FIX - common.write_json, common.remove_file. Area: core.

### CORE-121 — C9 — tahoemap/tensor.py:127-135, 159-170
- Code: `if check and dev > 1e-4: raise SystemExit(...)`; `if (np.isfinite(a) != np.isfinite(b)).any(): raise
  SystemExit(...)` - the tensor re-derives eff and W1 and stops on a difference.
- Rule: tests (the checks pin tensor to effects; every effects change of this plan - CORE-53/56/58/62/66 - must keep
  them true).
- Disposition: KEEP + TEST - the checks stay on by default; tests run them on the synthetic data with zero-read tokens
  and failed wells. Area: core.

### CORE-122 — C1 — tahoemap/tensor.py:1-45, 58-59, 63-64, 71, 123-125
- Code: docstring and comments "the line truly expresses the gene", "their 'responses' are then the well's ambient RNA
  moving", "large false rises of low-level genes", "makes their z over-confident", "clean donors", "reliable plates";
  log "the atlas counts as expressed".
- Rule: A5, lesson "No interpretation words in docstrings or README texts".
- Disposition: NUMBERS-ONLY - formulas and thresholds only. Area: core.

## cli.py

### CORE-123 — C6 — tahoemap/cli.py:10-11, 49, 79-81, 91-92, 150-189, 684-688, 850-863
- Code: `review plan|run|status|tables|stop   the literature-review agents`; `EXTRA_COMMANDS = ("review",
  "duplicate", "export")`; options `--kinds`, `--only`, `--limit`, `--max-usd`, `--per-entity-usd`, `--no-cap`,
  `--concurrency`, `--model`, `--effort`, `--verify`, `--web`, `--no-web`, `--web-max-uses`, `--keys-file`,
  `--no-prompt`, `--dry-run`, `--fake`, `--retry-failed`, `--recheck`, `--tables`; `if a.command == "review": from
  .review import runner`.
- Rule: D3 (tahoemap/review deleted), A5/brief 1 (no AI-written content), brief constraints on API keys.
- Disposition: DELETE - the command, its options and help; `duplicate` stays without the review wording. Area:
  contract.

### CORE-124 — C6 — tahoemap/cli.py:336-341
- Code: `from .vault import review_fingerprint`; `if (info.get("review") or None) != now_fp: return ("the literature
  reviews (review/) changed since it ran" ...)` - vault and map are out of date when review/ changes.
- Rule: D3.
- Disposition: DELETE. Area: contract.

### CORE-125 — C7 — tahoemap/cli.py:43-45, 554-557, 648
- Code: `STAGE_MODULE = {... "direction": "direction", ...}`; `elif stage == "direction": # the cell lines' genetics:
  the Tahoe metadata ... kw = {"data": a.data_in}`; `HARDLINK_DIRS = (..., "direction")`.
- Rule: A2 (a numeric stage reads genotype data), brief 3.3 (comparisons replaces direction; numeric stages never
  read reference or xref outputs).
- Disposition: XREF - comparisons gets no data folder argument; genotype tables go to xref part genotype; STAGE_MODULE
  and HARDLINK_DIRS follow common.STAGES. Area: comparisons.

### CORE-126 — C4 — tahoemap/cli.py:55-58, 104-105
- Code: `RESULT_OPTIONS = {"build": ("layout",), "effects": ("min_cells", "unreliable_plates"), ...}`;
  `--unreliable-plates ... (default plate13)`; `--min-cells ... (default 30)`.
- Rule: A3 (once min_cells is a flag threshold it changes no value but still changes flags: the stamp must say which),
  CORE-20/54 (plate13 default).
- Disposition: FLAG / OPTION-OFF - `min_cells` stays a recorded option of the flag layer; `--unreliable-plates`
  default none; help text without "unreliable". Area: contract.

### CORE-127 — C2 — tahoemap/cli.py:112-114
- Code: `--min-active ... default=10, help="embed: significant genes a drug-dose needs"`; `--min-responsive ...
  default=5, help="embed: contexts with |z| >= 3 a gene needs"` (embed.py:544, 563, 610-611 select drug-doses and genes
  for the space by these counts).
- Rule: A4 (minimum counts decide presence).
- Disposition: FLAG - the space group decides; here the options become flag thresholds or selection options recorded
  with "k of N". Area: space.

### CORE-128 — C2 — tahoemap/cli.py:115-117
- Code: `--top ... help="look-ups: rows per table (default 15; the probable-direction lists show 10 unless --top is
  given); --top all (or 0) shows every row"`.
- Rule: A4 ("k of N" when a list is cut), A5 ("probable-direction").
- Disposition: UNCAP - every cut list prints "k of N"; default all rows or a stated cut; the direction lists go with
  comparisons. Area: surfaces.

### CORE-129 — C1 — tahoemap/cli.py:7-9, 118-122
- Code: `signature --up A,B [--down C,D] [--lines]     which drug-doses mimic or reverse a gene signature`;
  `--lines ... "also the cell lines that show the strongest mimics most"`.
- Rule: A5 ("mimic", "reverse", "strongest").
- Disposition: NUMBERS-ONLY - "drug-doses ranked by the signature score (formula), with its null p". Area: surfaces.

### CORE-130 — C2 — tahoemap/cli.py:199-201
- Code: `--max-file-mb ... default=95.0, help="export: files larger than this many MiB are not copied"`.
- Rule: A4 (files left out of the export).
- Disposition: UNCAP - export splits large files or lists every file left out ("k of N files", their sizes) in
  MANIFEST.tsv and the export README. Area: surfaces.

### CORE-131 — C9 — tahoemap/cli.py:75-214
- Code: the parser has no `--vehicle`, `--with-suite-lists`, `--with-tahoe-de`, `--xref-parts`, `--memory-gb`,
  `--skip`; `choices=["run", "status"] + STAGES + ...` follows common.STAGES (no comparisons, no xref yet).
- Rule: brief 3.2 (cli options), 3.3 (stage order), D4 (`--vehicle`).
- Disposition: SCHEMA - add the options, each recorded in RESULT_OPTIONS of the stages it changes (`--vehicle`:
  effects and later; `--with-suite-lists`, `--with-tahoe-de`, `--xref-parts`: xref only; `--memory-gb`: none). Area:
  contract.

### CORE-132 — C4 — tahoemap/cli.py:107-108
- Code: `--tensor-dtype ... choices=["float32", "float16"], default="float32"` - storage of R; rounding changes the
  stored values.
- Rule: A3 (an option that changes values must be a recorded result option - it is, RESULT_OPTIONS["tensor"]).
- Disposition: KEEP - recorded; the dtype written in the schema entry and info.json. Area: core.

### CORE-133 — C4 — tahoemap/cli.py:52-63, 241-258
- Code: `remember_options`: `elif k in rem: setattr(a, k, rem[k])` - result options given once stay in force for the
  output folder (run_options.json); `earlier` notes printed.
- Rule: A3 (the run's options must be visible with its outputs).
- Disposition: KEEP - every stage stamp records the options in force; the explorer header and method.md list them.
  Area: contract.

## __main__.py

### CORE-134 — C9 — tahoemap/__main__.py:6-13
- Code: `if cli.LOOKUP_DONE: ... sys.stdout.flush(); sys.stderr.flush(); os._exit(0)` - after a look-up the process
  ends without atexit handlers or closing files.
- Rule: brief 2 (hazards: a look-up that writes a file loses unflushed data).
- Disposition: KEEP + TEST - a test that look-ups write no files, or that each closes its files before returning.
  Area: contract.

## links.py

### CORE-135 — C1 — tahoemap/links.py:34, 157-159, 167-169
- Code: `GENE_TABS = (..., "direction", ...)`; `def group(site, gid): """A direction group's page
  (direction/groups.parquet group_id)"""`; `browse`: `#/browse/<genes|drugs|drugdoses|lines|modules|groups|arrows>`.
- Rule: A5 ("direction", "arrows"), brief 3.5 (comparisons replaces direction: no arrows, signs or grades).
- Disposition: NUMBERS-ONLY - routes renamed to the comparisons tables; "arrows" and "groups" routes removed with
  direction. Area: surfaces.

### CORE-136 — C3 — tahoemap/links.py:209-218
- Code: `return f"x/{col // 1000:02d}/{col:05d}.js"` (gene column index); `return f"p/{dd_ // 100:02d}/{dd_:04d}.js"`
  (drug-dose row) - data file names follow the column and row order of the effects tables.
- Rule: A6 (orders from keys; follows CORE-77/80).
- Disposition: LABEL-FREE - paths from the gene_key / dd_key rank; explorer JS and tsf_reader tests read the same
  rule. Area: surfaces.

### CORE-137 — C3 — tahoemap/links.py:117-185
- Code: `u = f"{site}#/gene/{q(label)}"`; `#/drug/{q(name)}`; `#/line/{q(cell_name)}` - routes by label.
- Rule: A1 (labels for navigation only; numbers unaffected). With CORE-59 (empty symbols allowed) a label can be empty
  or shared.
- Disposition: KEEP + FIX - a route accepts the gene_key or token id when the label is empty or not unique. Area:
  surfaces.

## tahoe (launcher)

### CORE-138 — C6 — tahoe:54, 129, 313-315
- Code: `PKGS="numpy pandas pyarrow scipy scikit-learn networkx psutil huggingface_hub hf_xet brotli>=1.2.0 <API client
  of the review layer>"`; `cmd_review` checks that this client imports before `review run`.
- Rule: D3 (review deleted); brief constraints (no calls to that API).
- Disposition: DELETE - the package leaves PKGS. Area: contract.

### CORE-139 — C6 — tahoe:8, 164, 179-189, 274-302, 304-336, 462
- Code: `tahoe review ...   literature-review agents`; `job_is_review`; `review_lock_pid`; `not_a_key` (refuses
  values that look like API keys); `abs_paths` (`--keys-file`, `--fake`); `cmd_review` (background runs need a keys
  file or the API key environment variables); `review) cmd_review "$@" ;;`.
- Rule: D3, brief constraints on API keys.
- Disposition: DELETE (keep `abs_paths` for `--repo` of duplicate). Area: contract.

### CORE-140 — C6 — tahoe:110, 166-177, 191-236, 238-261
- Code: `grep -qs "Run done\|...\|Nothing to review\|...\|Review run:"`; `review) f="$OUT/review/review.log"`;
  `*"tahoemap review"*) kind=review; ... wait=90`; `*"tahoemap review"*) say "Literature review running ..."`.
- Rule: D3.
- Disposition: DELETE the review branches. Area: contract.

### CORE-141 — C6 — tahoe:263-272
- Code: `"$PY" tests/test_review.py --out "$wd/out_seed0"`; `"$PY" tests/test_port.py` after run_tests.py.
- Rule: D3 (test_review goes with review); CORE-15 (test_port pins the code this plan changes).
- Disposition: TEST - cmd_test runs run_tests.py and the converted test list. Area: harness-docs.

### CORE-142 — C1 — tahoe:7-8, 404-446
- Code: `tahoe gene MDM2    which drugs raise / lower MDM2`; `gene SYMBOL   drugs that raise / lower it, ... genes
  that move with / opposite it, what probably acts on it and what it probably acts on (probable direction)`;
  `signature ... which drug-doses mimic or reverse a gene signature`; `review plan   AI literature-review agents`.
- Rule: A5.
- Disposition: NUMBERS-ONLY - help states what each command prints (columns, sort key). Area: harness-docs.

### CORE-143 — C2 — tahoe:142-162
- Code: `hf download ... --include "data/*.parquet" --include "metadata/gene_metadata.parquet" --include
  "metadata/sample_metadata.parquet" --include "metadata/cell_line_metadata.parquet" --include
  "metadata/drug_metadata.parquet"`; messages "~338 GB" (comment) and "the download needs ~340 GB".
- Rule: brief 3.5 (`--with-tahoe-de` copies Tahoe's pseudobulk DE table; `source_tables_not_read` lists the tables
  not read), A4.
- Disposition: SCHEMA - one list of source files (read / not read / optional DE table) shared by download, stream and
  build_info; download fetches the DE table when asked; disk figures from common.disk_need. Area: reference-xref.

### CORE-144 — C9 — tahoe:398-402
- Code: `git -C "$REPO" pull --ff-only` - pulls whatever branch is checked out.
- Rule: brief 2 ("The user's PC must not pull `finalized` until the integration round passes").
- Disposition: FIX - `tahoe update` prints the branch and the incoming commits and pulls only the branch the docs
  name for the PC. Area: harness-docs.

### CORE-145 — C9 — tahoe:15, 439-440, 466
- Code: help `build effects tensor reference tables embed relations graph direction validate vault map explorer`;
  `build|effects|tensor|tables|embed|reference|relations|graph|direction|validate|vault|map|explorer)` - a second,
  hard-coded stage list (no comparisons, no xref; direction present); "Windows has no wrapper: see
  docs/quick-start.md".
- Rule: brief 3.3 (stage order).
- Disposition: SCHEMA - the launcher passes any stage name to `python -m tahoemap` (cli validates against
  common.STAGES); help lists stages from cli; docs/quick-start.md lists the Windows commands for the new stages and
  options. Area: harness-docs.

# Dependencies

## Names other modules import from the core files
- atlas_core (as A):
  - `A.LFC_MIN`, `A.Q_CUT`: dossier.py, embed.py, query.py, tables.py, vault.py.
  - `A.NOISE_RNA_RE`: embed.py, query.py, tables.py (CORE-102).
  - `A.PLATE_SCALE_FLAG`: explorer.py, tables.py. `A.MIN_LINES`: explorer.py, tensor.py. `A.MIN_SIG_BETA`:
    explorer.py. `A.gene_flags`: tables.py (CORE-97).
  - tensor.py: `plate_residuals`, `composition_shift`, `loo_effect`, `plate_groups`, `plate_factors`, `robust_cols`,
    `load_profiles`, `POS_CLEAN_Z`, `COMP_MIN_CPM`, `MIN_CELLS`, `MIN_LINES` (any change to these functions must be
    made in tensor's re-derivation too; CORE-121 checks it).
  - stream.py: `_build_group`, `_file_plate`, `pq`, `dirs`. cli.py: `EFFECTS_VERSION`, `cmd_effects`.
  - tests/test_port.py: `ARTIFACT_FLAGS` and the verbatim port check of atlas_core and tlib (CORE-15, CORE-87).
- tlib (as T): `T.salt_base` (11 modules: direction, direction_view, dossier, embed, mechanisms, query, reference,
  tables, validate, vault, tests); `T.read_tables` (atlas_core, direction, explorer, stream, tables, vault);
  `T.slot_from_well` (tables, vault); `T.fmt_list` (atlas_core, tables); `log`, `safe_console`, `keep_awake`,
  `start_run_log`, `log_exit` (cli).
- common: `has_artifact` (atlas_core, checks, direction, embed, explorer, graph, html_map, query, tables, validate,
  vault, tests); `ARTIFACT_FLAGS` (13 modules); `FLAG_TEXT`, `NB_*`, `TL_*` (checks, dossier, explorer, html_map,
  query, tables, validate, vault, tests incl. make_synthetic_tahoe); `cap_keep` (checks, direction_view, dossier,
  html_map, query, vault, test_review); `marked_names` (html_map, query, validate); `ARROW` (direction_view, dossier,
  html_map, query); `stable_seed` (direction, embed, graph, query, relations, validate); `STAGES` (checks, cli,
  export, vault, tests); `read_effects_index` (12 modules).
- tensor: `AMB_FRAC` (direction, tables, vault), `measured_mask` (tables), `E_MIN` (direction, relations, tables,
  vault - some read their own E_MIN).
- links: cli, export, html_map, query, validate, vault, tests/test_surfaces.py.
- tsf_reader: explorer, vault, tests/test_explorer.py, tests/test_explorer_browser.py.
- cli: `_inside`, `stage_version` imported by export.py and tests (test_export, test_windows).

## Files the core writes and who reads them
- atlas/pseudobulk/groupNNN_profiles.csv, _barcodes, _samples (build): atlas_core, tensor, checks,
  make_synthetic_tahoe. CORE-38 changes the group numbering; CORE-47/48 add counts.
- atlas/sample_map.csv, well_position_check.csv, build_info.json: atlas_core, cli, explorer, vault.
- atlas/file_index.json: cli, direction, explorer, reference, tables, vault, tests.
- hf/file_plates.json: stream only.
- atlas/effects/*: genes.csv, wells.csv, lines.csv, drugdose.csv, plates.csv, failed_wells.csv, W1, W2, Z, A2, zA,
  DD_*, line_cpm, expr_mask, composition_shift.parquet, plate_scale*.csv/npy, plate_offset, modules.json, info.json,
  complete.json: read through common.read_effects_index by tables, embed, relations, graph, direction, reference,
  validate, vault, query, explorer, export. New twins (CORE-66/72/73/76/83/90), all tokens (CORE-58), every well
  (CORE-53), vehicle rows (CORE-81) and label-free orders (CORE-77..80) change every reader's shapes and row maps.
- tensor/*: R, DDL_lfc, DDL_z (float16), line_measured, line_center, line_scale, plate_base, well_counts, well_umi,
  well_line_cells, well_line_umi, info.json: checks, direction, embed, explorer, export, graph, query, relations,
  tables, validate, vault.
- stages/*.json stamps (volatile keys `finished`, `minutes`), run_options.json, .pipeline.lock: cli, explorer, export,
  stream, tests.
- Explorer data files: TSF1 shards (tsf_reader) at paths from links.data_gene_path / data_dd_path, read by the
  explorer's JS through hash routes (CORE-135..137).

## Tests that depend on these files
- tests/test_port.py (verbatim port and ARTIFACT_FLAGS): must change in the same round as CORE-15/17/87.
- tests/checks.py (has_artifact, cap_keep, ARTIFACT_FLAGS, expr_mask, line_measured, effects and tensor files).
- tests/make_synthetic_tahoe.py: must write every token including zero-read tokens and tokens without a symbol,
  failed wells, cells without a line id, a plate whose files span two groups, and ties for every key (CORE-39, 55, 59,
  63, 70, 85).
- tests/run_tests.py, tests/pipeline_with_fixtures.py, test_export.py, test_windows.py (STAGES, stamps, TSF1).

## Order of changes
- The contract modules (common helpers, flags.py, schema.py, keys.py, xref_registry.py) come first: CORE-01/02/03/10/
  14/16/17 are their inputs.
- Old names (`has_artifact`, `ARTIFACT_FLAGS`, `cap_keep`, `ARROW`, `stable_seed`, `NOISE_RNA_RE`, `gene_flags`,
  `AMB_FRAC`, `measured_mask`) stay importable until every consumer listed above is converted.
- Effects changes (CORE-53..108) and the tensor re-derivation (CORE-109..121) land together, or the tensor
  self-checks stop the run.
- A build change (CORE-38, 40-50) needs the separate BUILD_VERSION of CORE-107 so effects-only changes do not redo
  the build.
