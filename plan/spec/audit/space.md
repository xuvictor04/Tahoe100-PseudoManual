# Audit, group 'space': tahoemap/embed.py, tahoemap/relations.py, tahoemap/graph.py

Base: branch `finalized`, commit e1e107c (pre-plan code). Files read completely, line by line: `tahoemap/embed.py`
(854 lines, stage `embed`, VERSION 5), `tahoemap/relations.py` (777 lines, stage `relations`, VERSION 5),
`tahoemap/graph.py` (734 lines, stage `graph`, VERSION 7). Helpers they call were read where a computation depends on
them: `common.py` (ARTIFACT_FLAGS 45-46, has_artifact 68-70, cap_keep 340-350, marked_names 353-366, stable_seed
369-372, save_npy / write_parquet / write_csv / write_json 212-243, replace_file 167-, read_effects_index 256-),
`atlas_core.py` (LFC_MIN = log2(1.2) = 0.263034 at 48, Q_CUT = 0.10 at 51, NOISE_RNA_RE 99-100), `tlib.salt_base`
(587-591), `tables.flags_of_record` / `dd_flags_of_record` (989-1026), `mechanisms.class_text` / `drug_annotations`
(531-570), `reference.COMPARA`, `cli.py` 112-114 and 552-553 (embed options), and the consumers listed under
"Dependencies".

Real size used for every size statement (brief section 2): G = gK = 62,713 gene tokens, Dn = 1,132 drug-dose rows,
L = 50 lines, k = dims = 64. Contexts (drug-dose x line) at most Dn x L = 56,600. One float32 genes x contexts matrix
at full width = 62,713 x 56,600 x 4 B = 14.2 GB; tensor/DDL_z.npy (gK x Dn x L, float16) = 7.10 GB; one float32
Dn x gK array = 284 MB (568 MB in float64); relations rows = 100 x (genes in the space) = 6,271,300 at n = 62,713;
drug-dose pairs Dn x (Dn - 1) = 1,280,292.

Randomness and order. embed fits with scikit-learn `randomized_svd` (random_state = `stable_seed("embed", n_genes,
n_contexts)`, then +1 for the space and +10+h for the halves); relations draws one seeded sample (`stable_seed("lineage
null", n_restricted, 8000)`); graph runs Louvain (`stable_seed("louvain")`), t-SNE (`stable_seed("tsne")`) and a
permutation null (`stable_seed("module covariates")`). Every seed is built from constants and sizes except the
compound halves (`stable_seed("half", salt_base(drug))`, a drug name). Input orders: gene columns in genes.csv order
(token order, CORE-80), drug-doses in drugdose.csv order (sorted by drug name then dose, CORE-77), lines in lines.csv
order (cell_line_id text, CORE-78); every result of an order-sensitive step (randomized SVD, Louvain, t-SNE, ties)
inherits those label orders.

Notation: d = drug-dose row, g = gene column, l = line index, c = context (d, l). `DDL_z` = tensor/DDL_z.npy (gK x Dn x
L float16, per-line z; NaN where the line does not measure the gene, CORE-109/110). `DD_z`, `DD_qup`, `DD_qdn`,
`DD_lfc`, `DD_posunc` = atlas/effects pooled matrices (Dn x gK). "Flags of record" = `tables.dd_flags_of_record(out)`:
tables/drugdoses.parquet `flags` when the tables stamp is version >= 5 and the row count matches, else drugdose.csv
`flags` (atlas flags, then 'like a neighbouring well' / '(top dose)', then 'translation inhibitor' from
drug_classes.json). "Artifact" = `common.has_artifact`: a '; '-token in ARTIFACT_FLAGS = toxic, transcription drop,
cell-cycle shift, unreliable plate only, position not correctable, position correction uncertain, wells disagree,
like a neighbouring well. UNTRUSTED = ('unreliable plate only', 'position not correctable', 'wells disagree'),
matched as substrings of the flag string (embed.py:104, graph.py:112).

---

# Part 1. Analysis inventory

## A. tahoemap/embed.py (stage `embed`, VERSION 5; `run(out, dims=64, min_active=10, min_responsive=5, chunk=512, halves=True)`)

### EI-01 Inputs (run 529-545)
- `read_effects_index(atlas/effects)`: genes.csv (kind, symbol, label), drugdose.csv (drug, dose, conc, n_sig_genes,
  flags, and moa_fine / targets when present), lines.csv (cell_line_id, cell_name).
- gK = genes.csv rows with kind == 'gene'; Dn = drugdose.csv rows; L = lines.csv rows.
- Memory maps: tensor/DDL_z.npy (538); atlas DD_qup, DD_qdn, DD_lfc (577-579); DD_posunc (583, when present); DD_z
  (689; also 293 in the fallback of EI-17); atlas line_cpm.npy loaded whole (696).
- flags = flags of record (539-542); noise[g] = `NOISE_RNA_RE.match(symbol)` (545).
- Options: `--dims` 64, `--min-active` 10, `--min-responsive` 5 (cli.py:112-114, 552-553); `chunk` = 512 genes, fixed
  (not derived from `--memory-gb`).

### EI-02 Drug-dose trust and pooled activity (104, 543-544)
- trusted[d] = none of the UNTRUSTED words is a substring of flags[d].
- pooled_active[d] = trusted[d] and n_sig_genes[d] >= min_active (10). n_sig_genes is drugdose.csv's count (atlas).

### EI-03 Per-line hit counts and line activity (547-569)
- line_z = max(LINE_ACTIVE_Z = 5.0, tables/info.json `line_z_threshold`) (549-554); 5.0 when the file is missing.
- Gene chunks of 512: Z = |nan_to_num(DDL_z)| as float32 (NaN -> 0). hit[g, d] = number of lines with Z >= 3 (int16,
  gK x Dn, 142 MB); strong[g, d] = number of lines with Z >= line_z (int16); line_hits[d, l] += number of genes with
  Z >= 5.0 (int64, Dn x L).
- line_active[d] = trusted[d] and (number of lines with line_hits[d, l] >= min_active) >= 2.
- active = pooled_active or line_active; dsel = indices of active drug-doses (drugdose.csv order). When dsel has fewer
  than 5 entries: dsel = every trusted drug-dose (566-567).

### EI-04 Gene evidence (576-613; `_gene_level_overrides` 185-204)
- n_resp[g] = sum over d in dsel of hit[g, d] (int64): fit contexts with per-line |z| >= 3.
- Gene chunks of 4,096: sig3[d, g] = +1 when DD_qup < 0.10 and DD_lfc >= LFC_MIN; -1 when DD_qdn < 0.10 and DD_lfc <=
  -LFC_MIN; 0 otherwise (int8, Dn x gK). n_sig[g] = number of d with sig3 != 0.
- clean[d] = not has_artifact(flags[d]). cg[d, g] = clean[d] and not DD_posunc[d, g] (only when DD_posunc exists and
  has >= g1 columns); then for each tables/drug_effects.parquet row (dd, col) whose `clean` differs from clean[dd],
  cg[dd, col] = that `clean` (`_gene_level_overrides`: reads dd, col, clean whole, keeps rows in range, sorts by col
  with mergesort; returns None when the file or a column is missing).
- n_sig_clean[g] = number of d with sig3 != 0 and cg[d, g].
- line_resp[g] = some d with strong[g, d] >= 2 and trusted[d]; line_resp_clean[g] = some d with strong >= 2, trusted[d]
  and cg[d, g].
- sig = n_sig > 0; sig_clean = n_sig_clean > 0; evidence_ok = sig or line_resp; by_chance = n_resp >= min_responsive
  and not evidence_ok (a count only).

### EI-05 Gene set of the fit (611-613)
- gsel = genes with n_resp >= min_responsive (5) and evidence_ok and not noise, in column order.
- flagged_only[g] (for gsel) = not sig_clean and not line_resp_clean (genes.parquet evidence_flagged_only).

### EI-06 Contexts of the fit (615-620, 636-637)
- ctx_fin[c] = number of genes (all gK) with finite DDL_z at context c, contexts ordered d-major (dsel order) then line.
- cmask = ctx_fin >= max(10, 0.2 x gK) (12,543 at real size); cidx = indices; ctx_dd = repeat(dsel, L)[cidx];
  ctx_line = tile(0..L-1, |dsel|)[cidx].
- SystemExit when gsel or cidx has fewer than 10 entries (627-628).

### EI-07 Matrix X (630-635)
- X[i, j] = clip(DDL_z[gsel_i, ctx_dd_j, ctx_line_j], -8, +8) (Z_CLIP = 8.0), NaN -> 0; float32, n_genes x n_contexts,
  built in chunks of 512 genes (`DDL_z[gg][:, dsel, :]`).

### EI-08 Compound halves (639-644)
- base[d] = `tlib.salt_base(drug[d])` (trailing bracket suffix removed); half_of_dd[d] = `stable_seed("half", base[d])
  % 2` (blake2b of the text "half|<base>").
- Xh[h] = copy of the columns of X whose drug-dose has half h, taken before standardisation.

### EI-09 Standardisation (`_standardise` 214-222, 649)
- mu[i] = mean of row i over contexts (zeros from NaN included); X -= mu; sd[i] = sqrt(sum_j X_ij^2 / n_contexts);
  floor = median of sd over rows with sd > 0 (1.0 when none); sc[i] = max(sd[i], floor); X /= sc.
- mu, sc saved as gene_row_mean.npy, gene_row_scale.npy (float32, in gsel order).

### EI-10 Broad components (`_remove_broad` 237-260, `_svd` 207-211, `_top_drugdoses` 225-234)
- `_svd(X, k, seed)`: `randomized_svd(n_components = max(1, min(k, min(X.shape) - 1)), n_iter = 6, n_oversamples = 20,
  random_state = seed)` (scikit-learn default flip_sign = True); results float32. seed = `stable_seed("embed",
  n_genes, n_contexts)` (650).
- First SVD of the standardised X with min(10, min(X.shape) - 1) components; norms[i] = |X_i| (0 -> 1);
  need = max(BROAD_MIN = 200, BROAD_FRAC = 0.05 x n_genes); tot = sum of X^2.
- Component j: r_ij = U_ij S_j / norms_i (cosine between gene row i and the component); genes_following_j = number of
  genes with |r_ij| >= BROAD_R = 0.3; removed when j < BROAD_MAXPC = 3 (first three) and genes_following_j >= need;
  variance_pct_j = 100 S_j^2 / tot.
- `_top_drugdoses(Vt[j], ctx_dd, dlabel)`: per fit drug-dose the mean of Vt[j] over its contexts (bincount); top_pos =
  the BROAD_TOP_DD = 5 largest means, ties by drug-dose index ascending (`np.lexsort((u, -m))`); top_neg = the 5
  smallest; written as '; '-joined dlabel text ('drug dose µM' plus ' (⚠ <artifact flags>)').
- Removal: for each removed j, X -= U_j S_j V_j' in row blocks of 4,096 (`np.outer(...).astype(np.float32)`).
- Rows of broad_components.csv: fit ('all', 'half1', 'half2'), component (1-based), variance_pct, genes_following,
  removed, top_pos_drugdoses, top_neg_drugdoses.

### EI-11 The space (`_fit` 263-267, 651-660)
- remaining = sum of X^2 after removal (float64). U, S, Vt = `_svd(X, dims = 64, seed + 1)`; k = len(S).
- variance_captured_pct = 100 x sum S^2 / remaining (2 decimals).
- gvec = U S (gene vectors, principal coordinates); gnorm = |gvec_i|; rownorm = |X_i| after removal;
  represented_fraction = (gnorm / max(rownorm, 1e-12))^2 (NaN when rownorm = 0); unit = gvec / max(gnorm, 1e-12).

### EI-12 Saved vectors (662-671, 849-851)
- `full(rows, width)`: gK x width float32 filled with NaN; rows of gsel set.
- gene_vectors.npy = full(gvec, k); gene_unit.npy = full(unit, k); singular_values.npy = S (k, float32);
  context_vectors.npy = Vt' (n_contexts x k float32, rows in cidx order = contexts.parquet j); included_cols.npy = gsel
  (int64); gene_row_mean.npy, gene_row_scale.npy (n_genes float32).

### EI-13 Half spaces (673-686)
- Per half h (0, 1): `_standardise(Xh[h])`; `_fit` with seed + 10 + h on the half's contexts (broad removal repeated on
  the half; its rows added to broad_components.csv as 'half1' / 'half2'); gh = Uh Sh scaled to unit rows
  (max(norm, 1e-12)); gene_unit_half{h+1}.npy = full(gh, len(Sh)).

### EI-14 Drug-dose projection (688-694)
- P = U / S (n_genes x k). xd = (clip(nan_to_num(DD_z[:, gsel]), -8, 8) - mu) / sc for every drug-dose (Dn x n_genes).
- dvec = xd P (= S^-1 U' x per drug-dose; Dn x k float32) -> drugdose_vectors.npy; drugdoses.parquet vector_norm =
  |dvec_d| (float64).

### EI-15 Line baseline vectors (696-700)
- yb[l, i] = log2(line_cpm[l, gsel_i] + 1) - median over lines of the same; lb = (yb / sc) P (L x k float32) ->
  line_baseline_vectors.npy.

### EI-16 Line response sensitivity (702-720)
- V = Vt' (contexts x k). D_mean[d] = mean of V over the contexts of d (d in dsel, float64).
- For each line l with >= 5 fit contexts: ref_j = D_mean[ctx_dd_j]; sens[l, m] = sum_j V[j, m] ref_j[m] / sum_j
  ref_j[m]^2 over the line's contexts j (NaN when the denominator is 0); lines with < 5 contexts: NaN.
- line_response_vectors.npy (L x k float32).

### EI-17 Pooled signatures and cos_pooled (`pooled_signatures` 279-304, `_unit_rows` 271-276, `similarity_matrix` 318-327, 500)
- S[d, g] = z of the tables/drug_effects.parquet row (dd = d, col = g) (NaN -> 0); 0 for a pair without a row (the
  tables keep rule |z| >= 3 or q_up / q_down < 0.10, TABLES-05). Without that file: DD_z where |DD_z| >= SIM_KEEP_Z =
  3.0 or DD_qup < 0.10 or DD_qdn < 0.10, else 0 (gene chunks of 4,096). Then clip to [-10, 10] (SIM_CLIP); columns
  with noise = True set to 0. Dn x gK float32.
- cos_pooled = `similarity_matrix(S)`: rows scaled to unit length in float64 (`_unit_rows`); Sm = rows x rows'; rows and
  columns of drug-doses with an all-zero row set to NaN (Dn x Dn float64).

### EI-18 Context signatures and cos_contexts (`context_signatures` 307-315, 501-502)
- C[d, l, :] = V row of fit context (d, l); zeros for (d, l) not in the fit; reshaped Dn x (L k) float32; has[d] = d has
  >= 1 fit context. cos_contexts = `similarity_matrix(C, has)` (NaN where either drug-dose has no fit context).

### EI-19 Shared significant genes (`shared_sig_counts` 330-334, 498-499)
- sig3 with noise columns set to 0; up = (sig3 > 0), dn = (sig3 < 0) as float32; shared = rint(up up' + dn dn')
  (Dn x Dn int32): genes significant in the same direction in both drug-doses.

### EI-20 drug_similarity.parquet (`ranked_others` 337-347, `drug_similarity_table` 361-377, `_similarity` 481-526)
- meta per drug-dose: drug, dose, salt_base (tlib.salt_base), moa_fine (drugdose.csv, '' when absent), flags (flags of
  record), n_sig_genes; classes[drug] = `mechanisms.class_text(out, drug)` ('<label> (<source>)' of each class from
  reference/drug_classes.parquet, built from tahoemap/data/drug_classes.json; '; '-joined); chembl[drug] = reference
  drug_annotations chembl_mechanisms (488-496; on any exception both stay empty with one log line).
- `ranked_others`: per d the other drug-doses by cos_pooled descending (NaN as -inf, so last), ties by the other's dd
  ascending; the first min(SIM_TOP = 50, Dn - 1).
- Rows (Dn x 50): dd int32, drug, dose, rank int16 (1..50), other_dd int32, other_drug, other_dose, cos_pooled float32,
  cos_contexts float32, n_shared_sig int32, same_salt_base bool, other_moa_fine, other_classes, other_flags.
- info.json drug_similarity: rows, top, of_others (Dn - 1), pooled (text), contexts (text), drugdoses_with_contexts,
  resembles_rule (text), resembles_notes (count), resembles (list 'Drug dose µM: class (n)').

### EI-21 Unexpected-similarity note (`resembles` 402-438, `_similar_kept` 380-388, `_main_class` 391-399)
- kept[d]: the others by cos_pooled descending (ties by dd), skipping d and every drug-dose with the same salt_base, the
  first SIM_K = 10; of these, those with cos_pooled >= SIM_MIN_COS = 0.5, moa_fine.strip().lower() not in SIM_NO_CLASS
  = ('', 'unclear', 'unknown') and shared[d, j] >= SIM_MIN_SHARED = 10.
- `_main_class`: group kept by moa_fine; the class with the most members, ties by the larger summed cos_pooled, then
  the class name ascending.
- A note when that class has >= SIM_MIN_SHARE = 4 members and differs from moa_fine[d]: resembles_class = class,
  resembles_n = members (int16), resembles_drugdoses = 'Drug dose µM (cos, 2 decimals)' '; '-joined, resembles_note =
  "Its 10 most similar drug-doses of other compounds include <n> <class> drug-doses with cosine 0.5 or more (<list>).
  Its own annotation is <moa_fine or 'not given'> (Tahoe)[; ChEMBL: <text>]. It may act like them, or carry a signal
  from another well." plus " Its other doses do not resemble them." when no other dose of the same drug label has a
  kept neighbour of that class. Columns written into embed/drugdoses.parquet (758-759).

### EI-22 Salt-form comparison (`salt_form_alerts` 441-478)
- For each salt_base (sorted) with >= 2 drug labels (sorted), each pair (a, b) with a < b by name, each conc both have
  (sorted): ia, ib = first row of each; na, nb = n_sig_genes; cs = cos_pooled[ia, ib].
- 'signatures differ' when min(na, nb) >= SALT_MIN_SIG = 100, cs finite and cs < SALT_MAX_COS = 0.3; 'strength
  differs' when (max(na, nb) + 1) / (min(na, nb) + 1) >= SALT_RATIO = 10 and max(na, nb) >= SALT_MIN_MAX = 30.
- info.json salt_forms.judged: one record per pair-dose (salt_base, drug_a, drug_b, dose, n_sig_a, n_sig_b, cos_pooled
  to 4 decimals or None, alert); counts pair_doses, salt_bases, alerts, signatures_differ, strength_differs; rule text.
- drugs.parquet salt_form_alert: per drug the texts "Salt forms disagree at <dose> µM: <a> <na> significant genes, <b>
  <nb>, signature cosine <cs, 2 decimals, or 'not defined (a form changes no gene)'> (<reasons>)." joined by spaces.

### EI-23 genes.parquet (726-737)
- One row per gene column (gK): col, symbol, label, included (in gsel), n_responsive_contexts (n_resp, int64),
  vector_norm (gnorm; NaN outside gsel), represented_fraction, noise_rna, n_sig_drugdoses (n_sig),
  n_sig_drugdoses_clean, line_evidence (line_resp), line_evidence_clean, evidence_flagged_only.

### EI-24 contexts.parquet (738-743)
- One row per fit context: j (row of context_vectors), dd, line, drug, dose, cell_line_id, cell_name (cell_name, else
  cell_line_id), half (half_of_dd + 1).

### EI-25 drugdoses.parquet (745-766)
- One row per drug-dose: dd, drug, dose, conc, n_sig_genes, flags (flags of record), active_context (d in dsel),
  fit_status ('in the fit' / 'left out: technically untrustworthy (<UNTRUSTED words found>)' / 'not active (fewer than
  10 significant genes, pooled or in >= 2 single lines)'), half, vector_norm, resembles_class, resembles_n,
  resembles_drugdoses, resembles_note.
- info.json left_out_untrusted: dd, drug, dose, n_sig_genes, why, for every not-trusted drug-dose.

### EI-26 Drug vectors and drugs.parquet (768-784)
- Per drug label: drug-doses sorted by (drug asc, untrusted asc, n_sig_genes desc, conc desc); the first row per drug
  (the trusted dose with the most significant genes, then the higher conc; a drug without a trusted dose gets its
  untrusted best); rows then sorted by drug name.
- drug_vectors.npy = dvec[best dd] x S (= U' x; n_drugs x k float32), rows in drug-name order.
- drugs.parquet: drug, dose, dd, n_sig_genes, trusted, flags, moa_fine, targets (when in drugdose.csv), alert
  ('⚠ no trustworthy dose: this vector is of <dose> uM (<why>)', '⚠ this vector is of <dose> uM, which carries an
  artifact flag (<artifact flags>)' or ''), salt_form_alert (EI-22).

### EI-27 components.parquet (786-802, `capped` 167-177, `_artifact_text` 180-182)
- Per component j: variance_pct_of_space = 100 S_j^2 / sum S^2; o = argsort(U[:, j]) (quicksort); top_pos_genes =
  glabel of capped(o reversed, g_ok, 15); top_neg_genes = capped(o, g_ok, 15); od = argsort(dvec[:, j]) over every
  drug-dose; top_pos_drugdoses / top_neg_drugdoses = dlabel of capped(od reversed / od, d_ok, 10); most_sensitive_lines
  = cell names of the 8 lines with the largest sens[:, j] (NaN last).
- `capped(order, ok, n)`: the first n of the ranked order, plus the first n items with ok = True wherever they fall,
  in rank order.
- glabel = symbol + ' ⚠' when evidence_flagged_only; g_ok = not evidence_flagged_only. dlabel = 'drug dose µM' + ' (⚠
  <artifact flags>)' when the flags of record hold an artifact flag; d_ok = no artifact flag.

### EI-28 broad_components.csv, info.json and stamp (803-852)
- broad_components.csv: the rows of EI-10 for 'all', 'half1', 'half2'.
- info.json: version 5, dims (k), genes_included, genes_total (gK), contexts, drugdoses_active, drugdoses_total, lines,
  min_active, min_responsive, z_clip, drugdoses_active_pooled, drugdoses_active_lines_only, line_active_z,
  line_z_responsive, n_genes_significant_pooled (sig and not noise), n_genes_significant_pooled_clean,
  n_genes_line_responsive, n_genes_line_responsive_clean, n_genes_evidence_flagged_only, evidence_rule (text),
  gene_level_clean (text), n_genes_excluded_chance, drugdoses_left_out_untrusted, drugdoses_not_active, left_out_rule
  (text), left_out_untrusted (list), broad_removed (1-based), halves, variance_captured_pct, singular_values,
  drug_similarity (EI-20), salt_forms (EI-22), flags (text), minutes, model (text). `stamp_stage(out, "embed", 5,
  info)`.

## B. tahoemap/relations.py (stage `relations`, VERSION 5; `run(out, top=100)`)

### RI-01 Inputs (582-597)
- embed/gene_unit.npy (loaded whole), included_cols.npy (inc), genes.parquet (symbol, evidence_flagged_only);
  U = gene_unit[inc] (n x k float32); U1, U2 = gene_unit_half1/2[inc] when gene_unit_half1.npy exists.
- reference/annotations.parquet, gene_sets.parquet, string_pairs.parquet, paralogues.parquet, sources.json (when
  present); tables/genes.parquet pooled_cpm (else atlas genes.csv); tensor/line_measured.npy (else
  tables/line_effects.parquet `expressed`).

### RI-02 Top partners and robust scale (`_top_partners` 153-175, 598-605)
- Row blocks of 2,048: C = U_block U' (float32); C[i, i] = 0; a = |C|; the top = min(100, n - 1) columns with the
  largest a (`np.argpartition`), ordered by a descending (`np.argsort`, quicksort); val = C at those columns.
- med_i = median of row C_i (n values, the self 0 included); mad_i = 1.4826 x median |C_i - med_i|.
- Rows (gene a, partner b), a in inc order, then rank: col_a, symbol_a, col_b, symbol_b, rank (1..100), cos (float32),
  abs_cos; z_gene = (cos - med_a) / max(mad_a, 1e-6) (float32).

### RI-03 Half-space cosines (`_pair_cos` 178-179, 606-609)
- cos_half1 = U1_a . U1_b, cos_half2 = U2_a . U2_b (float32). Without halves: both NaN (float64), evidence 'not
  reproduced', fdr NaN (622-625).

### RI-04 Sign-concordance FDR curve (`_fdr_curve` 182-201, 610-611)
- For (A, B) = (U1, U2) and (U2, U1): every gene's top min(100, 50) = 50 partners by |cos| in A; s = |cos in B|; agree
  = sign(cos in B) == sign(cos in A). Both directions pooled.
- Grid t = 0.00, 0.01, ..., 1.00: n_ag(t) = agreeing pairs with s >= t; n_dis(t) = disagreeing pairs with s >= t;
  raw(t) = min(1, (n_dis + 1) / n_ag) (1 when n_ag = 0); fdr(t) = min over t' <= t of raw(t')
  (`np.minimum.accumulate`).
- relations/fdr_curve.csv: t, pairs_agree, pairs_disagree, fdr.

### RI-05 Pair fdr and evidence (612-626)
- fdr = interp(min(|h1|, |h2|); grid t, fdr(t)) where sign(h1) == sign(h2), else 1.0 (float32).
- 'both halves' = sign(h1) == sign(h2) == sign(cos) and min(|h1|, |h2|) >= REPRO_MIN = 0.2 and fdr <= REPRO_FDR = 0.10;
  'one half' = not 'both halves' and max(|h1|, |h2|) >= ONE_HALF = 0.5 and min(|h1|, |h2|) < 0.2; else 'not
  reproduced'. reproducible = (evidence == 'both halves').

### RI-06 Genomic columns (628-655)
- reference/annotations.parquet reindexed to col (chrom, start, end, strand): same_chrom = equal chrom, chrom not
  'nan' / 'None', both starts finite; gap = max(0, max(start_a, start_b) - min(end_a, end_b)); coords_known = both
  starts finite; distance_bp = gap where same_chrom (float64, else NaN); same_strand = same_chrom and equal strand;
  locus = same_chrom and gap <= LOCUS_BP = 50,000.
- readthrough_risk = same_strand and gap <= READTHROUGH_BP = 20,000 and cpm[5' gene] >= READTHROUGH_RATIO = 8 x
  max(cpm[3' gene], 1e-9); cpm = tables/genes.parquet pooled_cpm (else atlas genes.csv pooled_cpm); 5' gene: a when
  (strand_a == '+' and start_a < start_b) or (strand_a != '+' and end_a > end_b), else b.
- Without annotations: coords_known, same_chrom, same_strand, locus, readthrough_risk = False; distance_bp = NaN.

### RI-07 Gene sets and STRING (`_load_reference` 204-216, `_set_index` 219-236, 656-671)
- Per gene: HGNC groups (source 'hgnc_group'); pathways (source 'hallmark', or 'reactome' with <= PATHWAY_MAX = 300
  Tahoe member columns). shared_gene_group = the groups intersect; shared_pathway = set name of the smallest
  'source:set' key in the intersection ('' when none).
- string_score = reference/string_pairs.parquet score at (min col, max col) (first row per pair; NaN when absent; the
  reference stage keeps scores >= 400).

### RI-08 known and both_annotated (672-680)
- known = shared_gene_group or shared_pathway != '' or string_score present.
- both_annotated = annotations matched_by != 'none' for both genes (False without the column or without annotations).

### RI-09 Reverse rank, mutual rank, specificity (681-688)
- rank_ba, z_ba = rank and z_gene of the row (b, a) when a is among b's 100 (left merge; NaN otherwise).
- mutual_rank = max(rank, rank_ba with NaN -> inf); specificity = min(|z_gene|, |z_ba| with NaN -> 0).

### RI-10 Novel candidate (239-257, 690-696)
- blocked = ['reference stage not run'] without annotations; else the NOVEL_SOURCES groups (hgnc; ensembl;
  string_links; string_info; hallmark or reactome) without a 'cached' / 'downloaded' status in reference/sources.json
  (['reference/sources.json'] when it is missing).
- novel_candidate = not blocked and both_annotated and coords_known and reproducible and fdr <= NOVEL_FDR = 0.05 and
  abs_cos >= NOVEL_COS = 0.5 and not known and not locus and mutual_rank <= NOVEL_MUTUAL_RANK = 10 and specificity >=
  NOVEL_SPECIFICITY = 4.0.

### RI-11 Expressed lines and lineage columns (`expressed_mask` 261-282, `lineage_columns` 285-294, 701-717)
- E (genes x lines, bool) = tensor/line_measured.npy transposed (expr_mask and line_cpm >= 0.25 x pooled_cpm,
  CORE-109); else tables/line_effects.parquet `expressed` with L = largest line index + 1; else not assessed.
- n_lines_a, n_lines_b = row sums of E; lines_shared = |E_a and E_b| (blocks of 200,000 rows); lines_jaccard = shared /
  (n_a + n_b - shared) (0 when the union is empty). dtypes int16, int16, int16, float32.
- restricted gene = n_lines <= floor(LINEAGE_MAX_SHARE = 0.6 x L + 1e-9) (30 of 50); lineage_pair = both genes
  restricted and lines_jaccard >= LINEAGE_MIN_J = 0.5.
- Without E: n_lines_a = n_lines_b = lines_shared = -1, lines_jaccard NaN, lineage_pair False, lineage_p NaN.

### RI-12 Lineage null and lineage_p (`lineage_null` 297-340, `lineage_p_values` 343-357, `_floor` 360-362, `lineage_reason` 365-370, 707-729)
- Null genes = the restricted space genes (positions in inc order); when more than LINEAGE_NULL_MAX = 8,000: 8,000
  positions drawn without replacement, rng = `default_rng(stable_seed("lineage null", n_restricted, 8000))`, sorted.
- Every pair i < j of null genes (blocks of 1,024 rows): |cos| = |U_i . U_j|; Jaccard of their E rows (float32 matmul,
  rint). Bin edges LINEAGE_BINS = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0001) (`np.digitize` - 1). Pairs with J < 0.5: counted
  (below_n, and below_hit = those with |cos| >= 0.5). Per bin: sorted |cos| array and share = mean(|cos| >=
  LINEAGE_COS = 0.5).
- lineage_p per row = (1 + null pairs in the row's J bin with |cos| >= |cos_row| - 1e-6 (LINEAGE_TIE)) / (1 + pairs in
  the bin); NaN for J outside the bins; then NaN unless lineage_pair.
- Text per lineage pair (LINEAGE_TEXT): na, nb, L, shared, pct = 100 x bin share (1 decimal), beat = 100 (1 - p)
  floored (2 decimals when > 99, else integer).
- info.json lineage: source, max_share, min_jaccard, bins, cos, lines, max_lines, restricted_genes, null_genes,
  null_sampled, null_pairs, share_ge_0.5 per bin, pairs_per_bin, share_ge_0.5_below_min_jaccard, rows, pairs,
  novel_candidate_pairs, novel_candidate_pairs_lineage_p_ge_0.01.

### RI-13 Read-sharing pairs (`read_sharing_pairs` 391-474, `read_sharing_source` 477-499, `read_sharing_columns` 502-512, 737-742)
- 'paralogue': reference/paralogues.parquet rows with max(identity, homology_identity) >= READSHARE_PID = 95.0 (per
  pair the highest identity first).
- 'pseudogene': annotation rows with locus_type == 'pseudogene': for its symbols (Tahoe, then HGNC, upper case) the
  pattern ^(.+?)P[0-9]*$ with a stem that is another gene's symbol (parent); else the stem matches ^(.{5,}?)([0-9])$
  with a non-digit before the last digit: siblings stem[:-1] + d (d another digit) that are genes; the HGNC name
  ^(\S+) pseudogene\b names a parent. Pairs (pseudogene, parent) and every pair of pseudogenes of one parent.
- 'read-through': locus_type == 'readthrough' and '-' in the symbol: each '-' part that is another gene's symbol.
- s2c: symbol -> the first col with it (Tahoe symbols first, then HGNC). A pair matched by several rules keeps the
  first (paralogue, pseudogene, read-through).
- read_sharing = kind or ''; read_sharing_risk = kind != ''; the kind's text goes into the alert.
- read_sharing_source: 'Compara <release> + HGNC' / 'HGNC only (paralogues not loaded)' / 'Compara <release> only (HGNC
  not loaded)' / 'not assessed (...)'; release parsed from reference.COMPARA['url'], '112' when that fails.

### RI-14 Alerts (`pair_alerts` 516-544, 743-745)
- Reasons per row, in order: evidence 'one half' -> 'strong in one random half of the compounds only (not
  replicated)'; 'not reproduced' -> 'not reproduced in both random halves of the compounds' (without halves:
  'reproducibility not tested (no half spaces)'); readthrough_risk -> "read-through risk (neighbours on one strand, the
  5' gene far more expressed)"; locus and not readthrough_risk -> 'same locus (<= 50 kb apart: neighbours can
  correlate without regulation)'; the lineage text and the read-sharing text; for gene a, then gene b, with
  evidence_flagged_only: '<SYMBOL> is in the vector space only through drug-doses that carry an alert'.
- alert = '⚠ ' + the reasons '; '-joined, or ''.

### RI-15 gene_relations.parquet, counts, info.json (`COUNTS` 547-560, `count_info` 563-579, 746-776)
- gene_relations.parquet columns: col_a, symbol_a, col_b, symbol_b, rank, cos, abs_cos, z_gene, cos_half1, cos_half2,
  fdr, evidence, reproducible, coords_known, same_chrom, distance_bp, same_strand, locus, readthrough_risk,
  shared_gene_group, shared_pathway, string_score, known, both_annotated, rank_ba, z_ba, mutual_rank, specificity,
  novel_candidate, n_lines_a, n_lines_b, lines_shared, lines_jaccard, lineage_pair, lineage_p, read_sharing,
  read_sharing_risk, alert.
- count_info: units (text), rows_total, pairs_total (distinct unordered pairs), rows_<k> / pairs_<k> for k in
  both_halves, one_half, not_reproduced, fdr_le_0.05, known, locus, readthrough_risk, with_alert, novel_candidate,
  lineage, read_sharing (None when the column is absent); share_rows_both_halves (4 decimals).
- info.json: version 5, genes, top, the counts, rows_flagged_only_gene, pairs_flagged_only_gene, evidence_both_halves
  (text), lineage (RI-12), read_sharing_source, read_sharing (source, pid, pairs_among_genes, by_kind, rows, pairs,
  rows_without_another_alert, novel_candidate_pairs), reference, novel_assessed, novel_blocked_by, repro_fdr, minutes.
  `stamp_stage(out, "relations", 5, info)`.

## C. tahoemap/graph.py (stage `graph`, VERSION 7; `run(out, k_edges=15, resolution=1.0)`)

### GI-01 Inputs (515-533, 627-638, 680-691)
- embed included_cols.npy (inc), gene_unit.npy rows inc (U, n x k float32), genes.parquet (symbol,
  evidence_flagged_only); relations/gene_relations.parquet columns col_a, col_b, rank, cos, abs_cos, evidence.
- atlas effects index (drugdose, lines), tensor/DDL_z.npy and atlas DD_z.npy (memory maps), flags of record,
  tables/drugdoses.parquet covariate columns (else drugdose.csv).

### GI-02 Community graph (535-545)
- Candidate rows: abs_cos >= MIN_EDGE = 0.3 and (evidence == 'both halves' or (evidence == 'one half' and abs_cos >=
  ONE_HALF_EDGE = 0.5)); sorted by (col_a asc, abs_cos desc) (pandas quicksort); the first k_edges = 15 rows per col_a.
- Nodes = positions 0..n-1 in inc order. Edge (min pos, max pos); duplicates dropped (first kept); weight |cos|.

### GI-03 Louvain communities and refinement (`_refine` 172-194, `_within_abs_cos` 159-169, 546-552)
- comms = `louvain_communities(G, weight="weight", resolution=1.0, seed=stable_seed("louvain") % 2^31)`.
- `_refine`: a community is split by Louvain on its own subgraph (seed + depth) when it has > MAX_MODULE = 300 members,
  or > 2 x MIN_MODULE = 10 members and mean off-diagonal |cos| < LOOSE_COS = 0.3; at most SPLIT_DEPTH = 4 levels; kept
  whole when Louvain returns one part; LIFO stack.
- Modules = communities with >= MIN_MODULE = 5 members, sorted by (size desc, smallest member position), numbered
  1..nm; every other gene module 0.

### GI-04 Arms (553-583)
- Per module: M = U[members]; vt[0] = first right singular vector (`np.linalg.svd`); p = M vt[0]; p negated when
  #(p > 0) < #(p < 0); plus side p >= 0, minus side p < 0.
- mean_cos(A, B) = mean of U_A U_B' (off-diagonal when A = B; NaN when too small). opposite = |minus side| >= 5 and
  mean_cos(plus, minus) <= ARMS_OPPOSITE = -0.2. arm = '+' / '-' by side when opposite, else '+' for every member;
  axis_proj = p (float32).
- arm_stats: mean_cos_within_plus, mean_cos_within_minus, mean_cos_between_arms, arms_opposite; mod_axis = vt[0].

### GI-05 Layout neighbour lists (`_knn` 197-211)
- Row blocks of 2,048: C = U_block U'; diagonal 0 (nodal) or -inf (signed); S = |C| (nodal) or C (signed); the k =
  min(90, n - 1) largest per row (`np.argpartition`, unordered); distance = 1 - S.

### GI-06 t-SNE layouts (`_layout` 141-156, 585-594)
- init = first two left singular vectors of U - mean(U) (`np.linalg.svd`), scaled to standard deviation 1e-4 per axis;
  seed = `stable_seed("tsne") % 2^31`.
- D = sparse n x n of max(distance, 1e-6); perplexity = max(2, min(30, (min neighbours per row - 2) / 3)) (29.33 with
  90 neighbours); `TSNE(n_components=2, metric="precomputed", init, random_state=seed, learning_rate="auto",
  max_iter=1000)`. Nodal map (x, y): distance 1 - |cos|; signed map (xs, ys): distance 1 - cos.

### GI-07 Spread layouts (`spread_layout` 356-407 with `_block` 320-341, `_mds2` 222-251, `_pack` 298-317, `_collide` 254-285, `_mixing` 288-295, `_free_sim` 344-353; 596-615)
- Groups: nodal map = modules (group = module - 1); signed map = module arms (key = 2 module + (arm == '-'), numbered
  in `np.unique` order). Directions: nodal = mod_axis; signed = mean member unit vector, normalised.
- spacing = median nearest-neighbour distance on the t-SNE layout (1e-3 when 0).
- `_block`: islands = connected components of members within SPREAD_LINK = 3 x spacing; with > 1 island, island radius
  = max(max distance to the island centre, 0.5 spacing), island centres packed by `_pack` (gap 0.5 spacing, fill
  SPREAD_FILL_ISLANDS = 0.6); offsets centred by their median; block radius = max |offset| + 0.5 spacing.
- Anchors: Dm = 1 - |cos| (nodal) or 1 - cos (signed) between group directions, symmetrised, clipped to [0, 2],
  diagonal 0. `_mds2`: classical MDS (B = -0.5 J Dm^2 J; top two eigenvectors x sqrt(max(eigenvalue, 0)); each axis
  sign set so its largest-|entry| element is positive), plus 1e-6 x max(Dm) x (cos t, sin t) for point t, then SMACOF
  (Guttman transform) up to 300 iterations until the largest change <= 1e-7 x max |X|.
- Scale s = median over groups of (R + R[nearest anchor] + gap) / anchor distance, gap = SPREAD_GAP = 0.3 x median R;
  P = `_pack(anchors x s, R, gap, SPREAD_FILL = 0.4)`.
- `_collide` (up to 3,000 passes): every pair within 2 max R + gap that overlaps by more than 1e-3 gap is pushed apart
  by half the overlap, the share of each disc set by the other's area (R^2); coincident centres get the direction
  angle (7 a + 3 b) radians. `_pack`: collide; then up to 400 steps toward the area-weighted centre (factor 0.95,
  collide 80 passes) until the discs cover the fill share of their bounding circle or the bound shrinks by < 0.5 %;
  a final collide.
- Members: position = P[group] + offset. A gene without a group: among its SPREAD_NEAR = 5 nearest grouped genes on the
  t-SNE layout, the group with the largest summed similarity (|cos| nodal; max(cos, 0) signed; argmax, first on ties);
  it keeps its offset from the nearest member of that group.
- Stats per map: groups, mixing_tsne / mixing_spread (share of the 5 nearest grouped genes of every grouped gene that
  are in another group), free_genes, free_sim_tsne / free_sim_spread (mean |cos| or cos to the 5 nearest grouped
  genes; 4 decimals). Columns xm, ym (nodal) and xsm, ysm (signed).

### GI-08 nodes.parquet and edges.parquet (617-624)
- degree = number of edges per node. nodes.parquet: col, symbol, module (int64), arm, axis_proj (float32), x, y, xs,
  ys, degree, xm, ym, xsm, ysm (float32). edges.parquet: col_a, col_b, cos, sign (= sign(cos)).

### GI-09 Module scores (626-660)
- Per module: member cols sorted; Zm = DDL_z[member cols] as float32 (members x Dn x L); score[d, l] = nanmean over '+'
  members - nanmean over '-' members ('+' only in a single-armed module); pooled[d] likewise from DD_z[:, member cols].
- module_scores.npy (nm x Dn x L, saved as float16); module_pooled_z.npy (nm x Dn, float32).

### GI-10 Module drug lists and responsive lines (636-643, 661-666, 676-677)
- dlabel = drug + ' ' + dose + ' µM'; dflags = flags of record ('' for all when drugdose.csv has no flags column);
  dalert = has_artifact(dflags).
- o = argsort(-pooled with NaN -> 0) (quicksort); drugs_up = dlist(o); drugs_down = dlist(o reversed); dlist =
  '<label> (<pooled, +.1f>)' + ' (⚠ <flags of record>)' for artifact rows, over capped(order, dalert, N_MOD_DRUGS = 8),
  '; '-joined.
- strongest = the 8 drug-doses with the largest |pooled| (NaN -> 0); spread[l] = nanmean over them of |score[d, l]|;
  responsive_lines = cell names of the 8 lines with the largest spread (NaN -> -1).

### GI-11 Member lists (667-673, `capped` 214-219)
- plus / minus members sorted by -|axis_proj| (Python stable sort over member order); top_plus / top_minus = glab of
  capped(members, fo, 15): the first 15, plus any of the first 15 without evidence_flagged_only beyond them; glab =
  symbol + ' ⚠' when evidence_flagged_only.

### GI-12 Module covariates (`module_covariates` 429-474, `_pearson` 411-418, `_spearman` 421-426, 679-694)
- Covariates (tables/drugdoses.parquet when its row count equals Dn, else drugdose.csv; missing column -> NaN):
  umi_per_cell_log2_vs_plate, genes_per_cell_log2_vs_plate, cells_log2_vs_plate, composition_shift_log2 (kind
  'technical'); S_PHASE_lfc, G2M_PHASE_lfc (kind 'cell cycle').
- trusted[d] = none of the UNTRUSTED words in the flags of record; sel = trusted and the covariate finite.
- cov_<k>_r = Pearson r of the module's pooled score and the covariate over sel (finite pairs; NaN with < 3 pairs or no
  spread); cov_<k>_rho = Spearman (scipy rankdata, average ties); float32.
- covariate_tag = 'moves with <name> across drug-doses (r <r, +.2f>, rank r <rho, +.2f>)' for each covariate with
  min(|r|, |rho|) >= COV_MIN = 0.3 (NaN -> 0), '; '-joined; covariate_kinds = 'technical', 'cell cycle' or 'technical
  and cell cycle'.
- Null per covariate (when sel has >= 3 entries): Z = pooled[:, sel] centred by the row nanmean, NaN -> 0; COV_PERM =
  200 permutations of the centred covariate (rng = `default_rng(stable_seed("module covariates"))`); per permutation
  the largest over modules of |Z_m . x_perm| / max(|Z_m| |x|, 1e-12); covariate_null_max_r = COV_NULL_Q = 0.99
  quantile, 4 decimals.

### GI-13 modules.parquet (671-695)
- module, n_genes, n_plus, n_minus, top_plus, top_minus, x, y, xs, ys (mean member coordinates), drugs_up, drugs_down,
  responsive_lines, mean_cos_within_plus, mean_cos_within_minus, mean_cos_between_arms, arms_opposite, cov_<k>_r and
  cov_<k>_rho for the 6 covariates, covariate_kinds, covariate_tag.

### GI-14 modules.gmt (`write_gmt` 505-512, 698-705)
- Per module and arm with members: name 'module <m> +' / 'module <m> -', description 'graph module <m>, <arm> arm: <n>
  genes (by |projection|)', member symbols ordered by -|axis_proj|; written to '<path>.part' then `replace_file`.

### GI-15 Partner preservation (`partner_preservation` 478-502, 706)
- gene_relations rows with rank <= PRESERVE_TOP = 15 and both genes on the map; per layout (x,y; xs,ys; xm,ym;
  xsm,ysm): share of rows whose partner is among the gene's kk = min(PRESERVE_K = 50, n - 1) nearest genes (cKDTree,
  first neighbour dropped as the gene itself); chance = kk / (n - 1).

### GI-16 info.json (707-734)
- version 7, genes, modules, unassigned, modules_split, max_module, loose_cos, edges, k_edges, k_layout, resolution,
  min_edge, one_half_edge, min_module, arms_opposite_cos, split_depth, spread (GI-07 stats), covariates (source,
  columns, words, kinds, trusted_drugdoses, min_abs_r, rule text, modules_tagged, modules_per_covariate),
  covariate_null_max_r, covariate_null_rule, partner_preservation, gmt (file, sets), minutes.
  `stamp_stage(out, "graph", 7, info)`.

---

# Part 2. Items

Each item: Summary, Code (what the code does, key line quoted), Rule (request, A1-A6, D1-D5, brief lesson),
Disposition, Area (the area that owns the fix). A second category that also applies is named after "Also". Items run
in file order (embed.py, relations.py, graph.py), then the items that span the three files.

## A. tahoemap/embed.py

### SPACE-01 — C1 — tahoemap/embed.py:1-84
- Summary: module docstring reads meaning into numbers and cites drug names and real-data class results.
- Code: "the values of those drug-doses are technically unsound" (6-7), "has real evidence of a response" (12-13),
  "almost every expressed gene reaches a fixed count of |z| >= 3 contexts by chance alone" (14-15), "the broad
  components that make every gene look related (global toxicity / shutdown axes ...)" (24-25), "Sign matters in this
  space" (39), "On the real data the pooled signature finds drugs of the same Tahoe class better than chance (AUROC
  0.578, 18% ...)" (71-72), "'It may act like them, or carry a signal from another well'" (76-77), "It catches
  glucocorticoid-like wells ... (on the real data Phenylephrine 5 µM and Econazole 5 µM ...)" (78-79), the Docetaxel
  example (82-83).
- Rule: A5; objectivity request 1 ("The only interpretation allowed is mathematical"); brief lesson "No interpretation
  words in docstrings or README texts either".
- Disposition: NUMBERS-ONLY — the docstring becomes definitions (EI-01..EI-28: inputs, formulas, constants, outputs);
  no drug names, no real-data results, no evaluation against annotations (that belongs to the xref layer).
- Area: space

### SPACE-02 — C1 — tahoemap/embed.py:98-103, 130-163
- Summary: COLUMN_DOCS carry note/flag wording and are the only column definitions the explorer shows.
- Code: `"resembles_note": "the unexpected-similarity note in plain words (a note, not a flag); '' none"`,
  `"top_pos_drugdoses": "... (flagged ones with '(⚠ flags)')"`, `"other_moa_fine": "the other's Tahoe class
  (moa_fine)"`, `"other_classes": "... (tahoemap/data/drug_classes.json)"`; explorer.py:2524-2531 copies these strings.
- Rule: A5; contract 3.2 (one FileSpec per output file: columns, dtypes, keys, a role per column).
- Disposition: SCHEMA — a FileSpec for every embed output (gene_vectors, gene_unit, halves, context_vectors,
  drugdose_vectors, line_*_vectors, drug_vectors, genes, contexts, drugdoses, drugs, components, broad_components,
  drug_similarity, info.json) with definitions only; COLUMN_DOCS generated from schema.py; the explorer reads schema.py.
- Area: space

### SPACE-03 — C1 — tahoemap/embed.py:105, 180-182, 646-648, 789-791
- Summary: the alert sign and flag words are glued to drug and gene labels inside text cells.
- Code: `ALERT = "⚠"`; `dlabel = np.array([f"{a} {_fmt_dose(b)} {UM}" + (f" ({ALERT} {t})" if t else "") ...])`;
  `glabel = np.array([s + (f" {ALERT}" if f_ else "") ...])` (components.parquet, broad_components.csv).
- Rule: A5; A3 (flags only in flag columns); brief lesson "flag text never glues a label to a word".
- Disposition: NUMBERS-ONLY — label cells hold labels (or keys) only; flags go to flag-id / flag_text columns beside
  them (role flag / flag_text in the FileSpec).
- Area: space

### SPACE-04 — C2 — tahoemap/embed.py:106, 544, 555-565 (cli.py:112-113)
- Summary: only 'active' drug-doses (>= 10 significant genes, pooled or in >= 2 lines) get contexts and vectors.
- Code: `pooled_active = trusted & (dd["n_sig_genes"].to_numpy() >= min_active)`; `line_active = trusted &
  ((line_hits >= min_active).sum(axis=1) >= 2)`; `dsel = np.flatnonzero(active)`. Contexts of the other drug-doses
  have no vector, no cos_contexts, no part in line sensitivity; contexts.parquet lists fit contexts only. CORE-127
  handed the decision on --min-active / --min-responsive to this group.
- Rule: A4 ("Every token, drug-dose, line, well, pair and test is written"); request "Nothing should be excluded".
- Disposition: UNCAP — keep a numeric fit-set rule (uniform, label-free; recorded with "k of N": drugdoses_in_fit of
  Dn, with n_sig_genes and n_lines_active per drug-dose) and project every context of every drug-dose into the space,
  c = S^-1 U' x_c (x_c = the context's per-line z over the fit genes, clipped and standardised with mu and sc);
  contexts.parquet gets one row per (drug-dose, line) with in_fit; --min-active stays a recorded fit option.
- Area: space

### SPACE-05 — C4 — tahoemap/embed.py:104, 542-544, 563, 587, 606, 746-750
- Summary: three flags (UNTRUSTED) keep drug-doses out of the fit and out of gene selection.
- Code: `UNTRUSTED = ("unreliable plate only", "position not correctable", "wells disagree")`; `trusted =
  ~flags.apply(lambda f: any(u in f for u in UNTRUSTED)).to_numpy()`; trusted gates pooled_active, line_active,
  line_resp and fit_status, so these flags change X, every vector, relations and graph. 'unreliable plate only'
  follows the unreliable-plate list (plate13 by name by default, CORE-20/54). Substring match on the flag string.
  Also C3.
- Rule: A3 (flags inert); A4; request "If there is a reason to doubt, do not remove, rather alert"; A1 (plate name).
- Disposition: FLAG — the fit set comes from the numeric rule only (SPACE-04); the three tokens are flag ids in
  drugdoses.parquet flag columns (flags.py); an exclusion variant only as OPTION-OFF (`--space-exclude-flag <id>`,
  named in info.json and the README when on).
- Area: space

### SPACE-06 — C4 — tahoemap/embed.py:539-542, 580
- Summary: the numeric stage imports the tables stage's flag composition (incl. an AI-compiled list token).
- Code: `from .tables import dd_flags_of_record`; `flags = pd.Series(dd_flags_of_record(out), dtype=object)...`;
  `clean = ~flags.apply(has_artifact).to_numpy()`. The flags of record carry the neighbouring-well tier (tables
  thresholds) and 'translation inhibitor' (tahoemap/data/drug_classes.json). Also C6.
- Rule: A3; brief 3.3 (numeric stages read no flag or xref output); TABLES-31; brief 3.6 (AI-compiled lists off by
  default).
- Disposition: FLAG — embed computes numbers without flags; its flag columns (flags, evidence_flagged_only, alert
  texts) come from a flag pass through flags.py over finished numbers; no import of tables flag functions.
- Area: space

### SPACE-07 — C4 — tahoemap/embed.py:549-554
- Summary: the per-line evidence cut comes from the tables calibration, which reads flags and a position sample.
- Code: `line_z = max(line_z, float(json.load(fh).get("line_z_threshold", line_z) or line_z))`: strong counts,
  line_resp and gene selection use the tables stage's calibrated cut, computed on the flag-defined clean set
  (TABLES-37) and on genes chosen by column position (TABLES-36); 5.0 when tables/info.json is missing.
- Rule: A3, A1 (through TABLES-36 / -37).
- Disposition: FIX — use the calibrated cut only once TABLES-36 / -37 make it flag-free and label-free (else the
  constant LINE_ACTIVE_Z = 5.0); info.json records the value and its source.
- Area: space

### SPACE-08 — C9 — tahoemap/embed.py:566-567, 627-628
- Summary: the fit-set rule switches silently to "every trusted drug-dose" when fewer than 5 are active.
- Code: `if dsel.size < 5: dsel = np.flatnonzero(trusted)` (a log line only); `raise SystemExit("embed: too few
  responsive genes or contexts to build a vector space")`.
- Rule: C9 (silent rule change); A3 (the fallback uses trusted).
- Disposition: FIX — info.json `fit_set_rule` ('active' or 'every drug-dose: fewer than 5 active'); the fallback is
  every drug-dose, not every trusted one.
- Area: space

### SPACE-09 — C2 — tahoemap/embed.py:571-613, 662-665, 730-736
- Summary: genes outside the fit set get NaN vectors and vanish from relations and graph (D5).
- Code: `gsel = np.flatnonzero((n_resp >= min_responsive) & evidence_ok & ~noise)`; `arr = np.full((gK, width),
  np.nan, dtype=np.float32); arr[gsel] = rows_vals`. Every token with zero reads and every token below the count rule
  is absent from relations and graph; info.json counts only one of the reasons (n_genes_excluded_chance).
- Rule: D5 ("Every layer, every token"); A4.
- Disposition: UNCAP — keep a numeric gene rule for the fit (k of N recorded: genes_in_fit of G) and project every
  token: g = x_std V (principal coordinates, as U S = X V for fit genes; x_std = the token's context row, clipped,
  centred and scaled by max(its sd, floor)); an all-zero row gives a zero vector with the flag 'no reads in the
  source' (or 'no finite value'); genes.parquet in_fit; gene_unit, relations and graph cover every token.
- Area: space

### SPACE-10 — C3 — tahoemap/embed.py:545, 611, 303, 498-499, 622-623, 732, 810-813
- Summary: a symbol name pattern (noise-class RNAs) removes tokens from the space and zeroes them in similarities.
- Code: `noise = genes["symbol"].astype(str).str.match(A.NOISE_RNA_RE).to_numpy()[:gK]`; `gsel = ... & ~noise`;
  `S[:, np.asarray(noise[:gK], dtype=bool)] = 0.0`; `sig3[:, np.asarray(noise[:gK], dtype=bool)] = 0`; counts
  `int((sig & ~noise).sum())`. Prefixes 7SK, RNU, SNOR, MT-, RP[LS]..P, histone, ENSG decide presence and values.
  Also C7, C2.
- Rule: A1 (relabelling changes the numbers); A2; D5.
- Disposition: LABEL-FREE — no name pattern in embed; 'noise-class RNA (name rule)' is an xref flag (listed as a
  rule-caused difference in variant K); genes.parquet noise_rna moves to the xref layer.
- Area: space

### SPACE-11 — C4 — tahoemap/embed.py:580-613
- Summary: gene selection reads `trusted`; *_clean tallies and evidence_flagged_only are flags written beside values.
- Code: `cg = np.repeat(clean[:, None], g1 - g0, axis=1)`; `cg &= ~np.asarray(posunc[:, g0:g1], dtype=bool)`;
  `cg[over[0][i0:i1], over[1][i0:i1] - g0] = over[2][i0:i1]` (tables drug_effects `clean`, which includes the
  cell-cycle rule thresholds); `line_resp = ((strong >= 2) & trusted[None, :]).any(axis=1)` enters `evidence_ok` and
  so gsel.
- Rule: A3 (no row or cut depends on a flag; flag tallies only in flag columns).
- Disposition: FLAG — line_resp over every drug-dose (no trusted mask); n_sig_drugdoses_clean, line_evidence_clean and
  evidence_flagged_only are computed in the flag pass (flags.py; roles flag_tally / flag) from finished numbers; no
  numeric path reads them.
- Area: space

### SPACE-12 — C9 — tahoemap/embed.py:185-204, 279-290
- Summary: embed reads tables/drug_effects.parquet whole; after TABLES-05 (all 71 M rows) this costs ~2.5 GB.
- Code: `t = pd.read_parquet(p, columns=["dd", "col", "clean"])` and `t = pd.read_parquet(p, columns=["dd", "col",
  "z"])`, then int64 conversions of every row. With TABLES-05 (every one of the 70,991,116 pairs written) each read is
  ~1.2 GB of int64 indices plus pandas copies (~2.5 GB peak); it also makes the numeric stage read a tables flag
  column (`clean`) and depend on a tables row rule. Also C4.
- Rule: brief 2 (memory targets); lesson "Readers of partitioned tables must filter rows"; A3.
- Disposition: FIX — pooled values from the atlas DD_z / DD_qup / DD_qdn memory maps in gene chunks (no tables file);
  gene-level flags only in the flag pass.
- Area: space

### SPACE-13 — C8 — tahoemap/embed.py:207-211, 630-637, 650-651, 666, 678
- Summary: randomized SVD on X in label order: a permutation of genes, drugs or lines changes the space.
- Code: `randomized_svd(X, n_components=k, n_iter=6, n_oversamples=20, random_state=seed)`; X rows follow genes.csv
  column order, columns follow drugdose.csv (drug-name) x lines.csv order. The random test matrix is drawn in column
  order, so a permuted input gives another approximation; vectors of near-equal singular values differ well beyond
  relative 1e-6. The seeds are constants and sizes (A6 met). Also C3.
- Rule: A1 (variant P: identical up to relabelling, relative 1e-6), A6.
- Disposition: LABEL-FREE — rows in keys.gene_key order and contexts in (dd_key, line_key) order before every SVD (the
  core writes arrays in key order, CORE-77 / -78 / -80; embed asserts it); a tie group has identical rows, so its
  internal order does not change X. Option: exact truncated SVD (Lanczos with a start vector from
  keys.label_free_seed); signs by the largest-|entry| rule.
- Area: space

### SPACE-14 — C3 — tahoemap/embed.py:639-644, 674-686, 742, 756
- Summary: the two compound halves are a hash of drug names, grouped by a salt-form name rule.
- Code: `base = dd["drug"].astype(str).map(T.salt_base).to_numpy()`; `half_of_dd = np.array([stable_seed("half", b) %
  2 for b in base])`. The halves decide gene_unit_half1/2, relations cos_half1/2, fdr, evidence, the graph edges and
  modules, and the `half` columns.
- Rule: A1; A6 (seeds never from names); brief 3.2 (`keys.compound_halves`); CORE-10.
- Disposition: LABEL-FREE — halves from keys.compound_halves (every dose of one drug in one half; drugs dealt by a
  label-free key); grouping salt forms needs names, so it is only an xref flag ('same salt base (name rule)').
- Area: space

### SPACE-15 — C2 — tahoemap/embed.py:107, 634-635, 691
- Summary: per-line z clipped to +-8 and NaN set to 0 in the fit input and the projections.
- Code: `np.clip(Z, -Z_CLIP, Z_CLIP, out=Z)`; `X[i0:i0 + len(gg)] = np.nan_to_num(Z, nan=0.0)`; `xd =
  np.clip(np.nan_to_num(..., nan=0.0), -Z_CLIP, Z_CLIP)`.
- Rule: request "Nothing should be excluded changed or modified beyond the initial mathematical sorting"; A4.
- Disposition: KEEP — a uniform, label-free transform of the fit input only (tensor/DDL_z and atlas DD_z keep every
  value); info.json adds n_values_clipped and n_values_nan_as_zero; the schema defines Z_CLIP.
- Area: space

### SPACE-16 — C2 — tahoemap/embed.py:615-620
- Summary: contexts with finite z for fewer than 20% of genes are left out of the space.
- Code: `cmask = ctx_fin >= max(10, 0.2 * gK)`: a (drug-dose, line) context with finite per-line z for fewer than
  12,543 genes (real size) has no row in X and no vector.
- Rule: A4; D5 (per-line values exist for every token once CORE-109 / -110 keep them).
- Disposition: UNCAP — every context is fitted or projected (SPACE-04); contexts.parquet gains n_finite_genes; a
  minimum kept as a fit-set rule is numeric and recorded with "k of N".
- Area: space

### SPACE-17 — C2 — tahoemap/embed.py:214-222
- Summary: rows scaled by max(sd, median sd) before the fit.
- Code: `floor = float(np.median(sd[sd > 0]))`; `sc = np.maximum(sd, floor)`; rows centred by their mean over contexts
  (zeros from NaN included).
- Rule: request "the initial mathematical sorting and organization".
- Disposition: KEEP — uniform, label-free scaling of the fit input; mu and sc are saved (gene_row_mean.npy,
  gene_row_scale.npy) so the scaling is reversible; definition in the schema.
- Area: space

### SPACE-18 — C5 — tahoemap/embed.py:108-111, 237-260, 263-267
- Summary: up to 3 broad components are removed before the fit; the removed parts and an unremoved space are not kept.
- Code: `broad = j < BROAD_MAXPC and n_follow >= need`; `X[r0:r0 + 4096] -= np.outer(u[r0:r0 + 4096] * s,
  v).astype(np.float32)`; `rows, removed, first = _remove_broad(...)` (`first`, the SVD of the unremoved X, is unused).
  Every written vector is of the corrected X.
- Rule: D1 (keep corrections; save the uncorrected value beside each corrected one).
- Disposition: TWIN — write the removed components (S_j, U_j S_j per gene, V_j per context:
  embed/broad_components.npz) and a twin space fitted without the removal (gene_unit_with_broad.npy,
  gene_vectors_with_broad.npy, drugdose_vectors_with_broad.npy); relations adds cos_with_broad beside cos.
- Area: space

### SPACE-19 — C2 — tahoemap/embed.py:112, 225-234, 250-253
- Summary: broad_components.csv names 5 drug-doses per component as glued label text, ties by name order.
- Code: `o = np.lexsort((u, -m))` ... `return "; ".join(dlabel[u[o[:n]]]), "; ".join(dlabel[u[p[:n]]])` (BROAD_TOP_DD
  = 5): text with '(⚠ flags)', ties by drug-dose index (drugdose.csv = drug-name order, CORE-77), no "k of N"; the
  per-drug-dose loadings are not saved. Also C3, C1.
- Rule: A4, A5, A6.
- Disposition: UNCAP — save per tested component the mean loading of every drug-dose (broad_components_dd.parquet:
  fit, component, dd, mean_loading, n_contexts); any top list by rank with "k of N", ties by dd_key and marked; labels
  and flags in their own columns.
- Area: space

### SPACE-20 — C9 — tahoemap/embed.py:555-562, 615-637, 644, 256-259, 689-691
- Summary: X (up to 14.2 GB) plus a full copy for the halves; nothing sized by --memory-gb.
- Code: `X = np.empty((gsel.size, cidx.size), dtype=np.float32)`; `Xh = [X[:, half_of_dd[ctx_dd] == h].copy() for h in
  (0, 1)]`; `np.outer(u[r0:r0 + 4096] * s, v).astype(np.float32)`; `chunk=512` fixed. At real size X is up to 62,713 x
  56,600 x 4 B = 14.2 GB (6.8 GB at 30,000 genes); Xh holds the same again during the full fit; each removal block
  makes two 0.93 GB temporaries; randomized_svd adds n x (k + 20) and (k + 20) x contexts arrays; hit and strong are
  142 MB each. No mem_need or disk_need; with SPACE-09 (every token) X is at the 14.2 GB end.
- Rule: brief 2 (memory targets set by --memory-gb); lessons "mem_need counted from the arrays held at once", "Krylov
  SVD memory estimates include the Rayleigh-Ritz copies".
- Disposition: FIX — `embed.mem_need(dims, memory_gb)` and `disk_need` (X as a memory-mapped float32 temporary listed
  as 'tmp:'); block matrix products on the map for the SVD; halves as column subsets of the map (no copies); removal
  applied blockwise in place; the map closed before it is deleted (Windows).
- Area: space

### SPACE-21 — C9 — tahoemap/embed.py:531
- Summary: RuntimeWarnings silenced for the whole process, never restored.
- Code: `warnings.filterwarnings("ignore", category=RuntimeWarning)`: divide-by-zero and invalid-value warnings of this
  and every later stage in the same process are hidden.
- Rule: C9 (silent failures).
- Disposition: FIX — `np.errstate` / `warnings.catch_warnings()` around the operations that expect NaN; a count of
  numeric warnings in info.json.
- Area: space

### SPACE-22 — C9 — tahoemap/embed.py:293-295, 538, 577-579, 583, 689
- Summary: memory maps of atlas and tensor arrays are never closed.
- Code: `np.load(..., mmap_mode="r")` for DDL_z, DD_qup, DD_qdn, DD_lfc, DD_posunc, DD_z; none is closed, and an
  exception's traceback keeps them mapped.
- Rule: brief 2 (Windows: memory-mapped files closed before a rename or delete); lesson "Close memory maps before
  os.replace/delete".
- Disposition: FIX — open through a helper that closes each map in `finally` (drop the reference and close the mmap),
  so a redo of tensor or effects in the same process can replace the files on Windows.
- Area: space

### SPACE-23 — C9 — tahoemap/embed.py:582-583, 599-600
- Summary: a missing or narrower DD_posunc is skipped without a record.
- Code: `posunc = np.load(pu_path, mmap_mode="r") if os.path.exists(pu_path) else None`; `if posunc is not None and
  posunc.shape[1] >= g1:`.
- Rule: C9.
- Disposition: FIX — info.json records whether DD_posunc was read and its shape; with SPACE-11 the read moves to
  the flag pass.
- Area: space

### SPACE-24 — C1 — tahoemap/embed.py:584-594
- Summary: the significance call (q < 0.10 and |lfc| >= log2 1.2) is a uniform rule.
- Code: `u = (np.asarray(qup[:, g0:g1]) < A.Q_CUT) & (np.asarray(lfc[:, g0:g1]) >= A.LFC_MIN)`; `d_ = (... qdn ... <
  A.Q_CUT) & (... lfc ... <= -A.LFC_MIN)` behind n_sig, n_shared_sig and the gene evidence.
- Rule: objectivity request 1 (uniform mathematical rules allowed); A5.
- Disposition: KEEP — uniform, label-free call; constants defined in the schema; the uncorrected twin call
  (call_unscaled, D1, from core) gives n_shared_sig_unscaled beside n_shared_sig.
- Area: space

### SPACE-25 — C5 — tahoemap/embed.py:538, 559, 633, 689-694
- Summary: the space and every projection read corrected z only; no uncorrected twins.
- Code: the fit reads tensor/DDL_z (plate factor and well-position correction applied) and the projections read atlas
  `DD_z` (corrected); drugdose_vectors, cos_pooled and the drug vectors have no uncorrected twin.
- Rule: D1; brief 3.4 (core writes z_unscaled, R_W0, DDL_lfc_W0).
- Disposition: TWIN — project the core's uncorrected pooled twin with the same P (drugdose_vectors_unscaled.npy) and
  write cos_pooled_unscaled beside cos_pooled; a whole space fitted on the uncorrected tensor is OPTION-OFF
  (`--space-uncorrected`, written to embed_W0/, labelled); info.json names the corrected inputs.
- Area: space

### SPACE-26 — C2 — tahoemap/embed.py:713-716
- Summary: lines with fewer than 5 fit contexts get NaN sensitivity (a min-size filter).
- Code: `if jj.size < 5: continue`.
- Rule: A4; brief 1 ("no minimum-size filters").
- Disposition: UNCAP — the slope for every line with >= 1 context (contexts of every drug-dose, SPACE-04), with
  n_contexts per line written (lines table or line_response_n.npy).
- Area: space

### SPACE-27 — C7 — tahoemap/embed.py:484-497, 375-376, 143-144
- Summary: drug_similarity carries Tahoe moa_fine, ChEMBL and AI-compiled drug classes inside the numeric stage.
- Code: `from . import mechanisms as M`; `classes = {x: M.class_text(out, x) for x in sorted(set(meta["drug"]))}`; `an =
  M.drug_annotations(out)`; meta moa_fine from drugdose.csv -> columns other_moa_fine, other_classes. Also C6
  (drug_classes.json).
- Rule: A2; brief 3.3; brief 3.6 (AI-compiled lists off by default, xref only).
- Disposition: XREF — drug_similarity keeps numbers only (dd, other_dd, rank, cos_pooled, cos_contexts,
  n_shared_sig); the xref part 'effects' joins Tahoe moa_fine / targets and ChEMBL by dd; drug_classes.json only with
  --with-suite-lists, labelled as a suite list.
- Area: reference-xref

### SPACE-28 — C9 — tahoemap/embed.py:495-496
- Summary: any failure reading drug classes is swallowed (one log line).
- Code: `except Exception as e:  # noqa: BLE001` / `log(f"  drug classes not read (...); other_classes left empty")`;
  info.json does not record it.
- Rule: C9.
- Disposition: FIX — the xref part records the read status of each source in its info.json (the code leaves embed with
  SPACE-27).
- Area: reference-xref

### SPACE-29 — C3 — tahoemap/embed.py:368, 374, 485
- Summary: same_salt_base, a drug-name bracket rule, is a column of the numeric similarity table.
- Code: `"salt_base": [T.salt_base(x) for x in dd["drug"].astype(str)]`; `"same_salt_base": sb[d] == sb[o]`.
- Rule: A1, A2.
- Disposition: XREF — 'same salt base (name rule)' is an xref column keyed by (dd, other_dd), listed as a rule-caused
  difference in variant K.
- Area: reference-xref

### SPACE-30 — C2 — tahoemap/embed.py:115, 337-347, 361-377, 505-506
- Summary: drug_similarity keeps 50 of 1,131 others per drug-dose; the full matrices are not saved.
- Code: `out[d] = o[o != d][:top]` (SIM_TOP = 50): 56,600 of 1,280,292 ordered pairs; no "k of N" column; Sp, Sc and
  shared are discarded.
- Rule: A4 ("Capped lists state 'k of N' and the full list is saved elsewhere").
- Disposition: UNCAP — write every ordered pair (1,280,292 rows, tens of MB) with the rank over all others and of_n =
  Dn - 1 (or save cos_pooled, cos_contexts and n_shared_sig as Dn x Dn arrays and keep a capped view stating k of N).
- Area: space

### SPACE-31 — C3 — tahoemap/embed.py:338-346, 384-385
- Summary: ties in cos_pooled are broken by drug-dose index (drug-name order) and not marked.
- Code: `o = np.lexsort((idx, -key[d]))  # cos descending, then dd ascending`; NaN rows (no signature) ranked last in
  that order.
- Rule: A6.
- Disposition: LABEL-FREE — ties by dd_key, marked (rank_tie_group); NaN rows flagged 'no signature'.
- Area: space

### SPACE-32 — C2 — tahoemap/embed.py:116-117, 279-304
- Summary: pooled signatures zero every value below the keep rule; the rule lives in a tables file.
- Code: `S[d_[ok], c_[ok]] = np.nan_to_num(t["z"]...)` on the tables/drug_effects rows (keep rule |z| >= 3 or q <
  0.10, TABLES-05); else `keep = (np.abs(zz) >= SIM_KEEP_Z) | (... < A.Q_CUT) | (... < A.Q_CUT)` on the atlas
  matrices; then `np.clip(S, -SIM_CLIP, SIM_CLIP, out=S)`. Which source was used is not recorded; once TABLES-05 writes
  every pair, the rule disappears silently.
- Rule: request "Nothing should be ... changed or modified beyond the initial mathematical sorting"; A4.
- Disposition: TWIN — compute from atlas DD_z / DD_q only, the keep rule as a defined transform (cos_pooled), and write
  cos_pooled_all (every gene, clipped to +-10) beside it; info.json records the inputs.
- Area: space

### SPACE-33 — C9 — tahoemap/embed.py:271-276, 330-334, 500, 504
- Summary: a whole drug-dose x gene float64 array (568 MB, twice) for the cosines.
- Code: `M = np.asarray(M, dtype=np.float64)`; `return M / np.where(has, nr, 1.0)[:, None], has` on the Dn x gK pooled
  signatures (two 568 MB arrays at once); `up = (sig3 > 0).astype(np.float32)`, `dn = ...` (284 MB each).
- Rule: lesson "Never build a whole D x G float64 array; chunk by common.chunk_size(memory_gb)".
- Disposition: FIX — accumulate the Dn x Dn Gram matrices (float64) over gene chunks of float32 data; norms from the
  diagonal; counted in embed.mem_need.
- Area: space

### SPACE-34 — C4 — tahoemap/embed.py:307-315, 501-502
- Summary: cos_contexts is NaN for drug-doses that the flags or the activity rule kept out of the fit.
- Code: `C[ctx_dd, ctx_line] = V`; `has[np.unique(ctx_dd)] = True`; `Sc = similarity_matrix(C, has)`.
- Rule: A3 (a value's presence depends on a flag); A4.
- Disposition: UNCAP — vectors for every context (SPACE-04, SPACE-05), so cos_contexts exists for every pair
  with data; NaN only where a drug-dose has no finite value.
- Area: space

### SPACE-35 — C1 — tahoemap/embed.py:118-123, 402-438, 507, 509-522, 758-759
- Summary: the 'unexpected-similarity' note: prose verdicts built from annotations, a name rule and thresholds.
- Code: `txt = (f"Its {k} most similar drug-doses of other compounds include ... Its own annotation is {own} (Tahoe)" +
  (f"; ChEMBL: {ch}" if ch else "") + ". It may act like them, or carry a signal from another well.")`; `txt += " Its
  other doses do not resemble them."`; columns resembles_class, resembles_n, resembles_drugdoses, resembles_note;
  info.json `resembles` with drug names. Inputs: Tahoe moa_fine and ChEMBL text (C7), salt_base (C3), SIM_K 10,
  SIM_MIN_COS 0.5, SIM_MIN_SHARE 4, SIM_MIN_SHARED 10.
- Rule: A5; A2; objectivity request 2 ("there should be no subjective interpretation").
- Disposition: DELETE — the note, its four columns and info.json entries leave embed. Numbers only, if wanted, in the
  xref layer: per drug-dose and annotation class, how many of its k nearest (k and N stated) carry that class.
- Area: space

### SPACE-36 — C3 — tahoemap/embed.py:124, 387, 427
- Summary: annotation words ('unclear', 'unknown') decide which neighbours count.
- Code: `SIM_NO_CLASS = ("", "unclear", "unknown")`; `moa[j].strip().lower() not in SIM_NO_CLASS`; `own =
  moa[d].strip() or "not given"`.
- Rule: A1, A2.
- Disposition: DELETE — with SPACE-35.
- Area: space

### SPACE-37 — C3 — tahoemap/embed.py:391-399
- Summary: ties between classes are broken by class name.
- Code: `best = sorted(cls.items(), key=lambda kv: (-len(kv[1]), -sum(Sp[d, j] for j in kv[1]), kv[0]))[0]`.
- Rule: A6.
- Disposition: DELETE — with SPACE-35.
- Area: space

### SPACE-38 — C1 — tahoemap/embed.py:125-128, 441-478, 508, 783, 832-841
- Summary: salt-form 'disagree' verdicts with thresholds outside the registry, on pairs found by a name rule.
- Code: `why.append("signatures differ")`, `why.append("strength differs")`; `t = (f"Salt forms disagree at
  {_fmt_dose(dose[ia])} {UM}: {a} {na} significant genes, {b} {nb}, signature cosine {cos_t} ({' and '.join(why)}).")`
  -> drugs.parquet salt_form_alert and info.json salt_forms; SALT_MIN_SIG 100, SALT_MAX_COS 0.3, SALT_RATIO 10,
  SALT_MIN_MAX 30 read outside FLAG_FUNCTIONS; pairs from the salt_base name rule. Also C3, C7.
- Rule: A5; A2; A3 (flag thresholds read only inside FLAG_FUNCTIONS).
- Disposition: XREF — the xref part writes, for drug pairs with the same salt base (name rule, labelled), per shared
  dose: n_sig_a, n_sig_b, cos_pooled, (max + 1) / (min + 1); registry flag ids for the two thresholds; no prose.
- Area: reference-xref

### SPACE-39 — C3 — tahoemap/embed.py:452-459
- Summary: salt-form pairs and their order follow drug names.
- Code: `for base in sorted(set(sb))`; `dr = sorted(set(drug[sb == base]))`; pair (a, b) with a < b by name: the order
  of info.json salt_forms.judged and which drug is 'a' follow names.
- Rule: A6.
- Disposition: LABEL-FREE — pairs keyed and ordered by dd_key in the xref table of SPACE-38.
- Area: reference-xref

### SPACE-40 — C1 — tahoemap/embed.py:745-750, 755
- Summary: fit_status writes verdict words ("technically untrustworthy").
- Code: `status = np.where(used, "in the fit", np.where(~trusted, ... f"left out: technically untrustworthy ({w})" ...,
  f"not active (fewer than {min_active} significant genes, pooled or in >= 2 single lines)"))`.
- Rule: A5.
- Disposition: NUMBERS-ONLY — in_fit (bool) and the rule's numbers (n_sig_genes, n_lines_active); flag ids in flag
  columns; definitions in the schema.
- Area: space

### SPACE-41 — C4 — tahoemap/embed.py:768-775
- Summary: the flag decides which dose's vector becomes the drug's vector; one dose per drug is written.
- Code: `best = dd2.sort_values(["drug", "untrusted", "n_sig_genes", "conc_num"], ascending=[True, True, False,
  False]).drop_duplicates("drug")`; `save_npy(... "drug_vectors.npy", (dvec[best["dd"].to_numpy()] * S[None,
  :]))`. Also C2.
- Rule: A3; A4.
- Disposition: FLAG + UNCAP — principal-coordinate vectors for every drug-dose (drugdose_vectors_principal.npy = S d,
  Dn x k); per drug a pointer to the dose with the most significant genes (ties: higher conc, then dd_key, marked),
  without flags; flags in flag columns.
- Area: space

### SPACE-42 — C3 — tahoemap/embed.py:773-778
- Summary: drugs.parquet and drug_vectors.npy rows are in drug-name order.
- Code: `.drop_duplicates("drug").sort_values("drug")`.
- Rule: A6; A1 (relabelling reorders a numeric array).
- Disposition: LABEL-FREE — rows in drug key order (keys.py: the drug's first dd_key); the label is a column.
- Area: space

### SPACE-43 — C7 — tahoemap/embed.py:776-777
- Summary: Tahoe drug annotations (moa_fine, targets) copied into a numeric-layer table.
- Code: `cols_ = [c for c in ("drug", "dose", "dd", "n_sig_genes", "trusted", "flags", "moa_fine", "targets") if c in
  best.columns]`.
- Rule: A2.
- Disposition: XREF — annotations joined in the xref layer by drug key.
- Area: reference-xref

### SPACE-44 — C1 — tahoemap/embed.py:779-782
- Summary: drugs.parquet alert texts ("no trustworthy dose"), with 'uM' where every other output writes µM.
- Code: `f"{ALERT} no trustworthy dose: this vector is of {d} uM ({untrusted_why[int(i)]})"`, `f"{ALERT} this vector is
  of {d} uM, which carries an artifact flag ({a})"`.
- Rule: A5; A3.
- Disposition: FLAG — flag ids of the chosen dose in a flag column; text from the flags.py templates; no verdict words.
- Area: space

### SPACE-45 — C4 — tahoemap/embed.py:167-177
- Summary: the cap rule lets flags decide which items a capped list holds.
- Code: `keep[np.flatnonzero(ok[order])[:n]] = True`: the n strongest plus the n strongest without an alert wherever
  they fall; used by components.parquet and imported by validate.py:81 (lists at 551, 558, 1981, 2114, 2646). The same
  rule is graph.capped and common.cap_keep / marked_names (CORE-09).
- Rule: A3 ("No numeric value, row, order, cut or file depends on a flag"); A4.
- Disposition: UNCAP — lists cut by rank only, stating "k of N", with the full ranking saved (SPACE-46); one
  shared helper in common.py without a flag argument; validate converts in the same round.
- Area: space

### SPACE-46 — C2 — tahoemap/embed.py:786-801
- Summary: components.parquet keeps 15 genes, 10 drug-doses and 8 lines per component as text, without "k of N".
- Code: `"top_pos_genes": ", ".join(glabel[capped(o[::-1], g_ok, 15)])`, `"top_pos_drugdoses": "; ".join(dlabel[capped(
  od[::-1], d_ok, 10)])`, `"most_sensitive_lines": ", ".join(cell[oline[:8]])`. Also C1 (marks), C4 (capped).
- Rule: A4; A5.
- Disposition: UNCAP — the loadings are already arrays (gene_vectors, drugdose_vectors, line_response_vectors) and are
  named as the full sets; components.parquet becomes a long table (component, entity kind, key, loading, rank) or
  states k of N per list, cut by rank only, with keys instead of glued text.
- Area: space

### SPACE-47 — C8 — tahoemap/embed.py:793-795
- Summary: unstable argsort: ties in components follow array position and are not marked.
- Code: `o = np.argsort(U[:, j])`, `od = np.argsort(dvec[:, j])`, `oline = np.argsort(-np.nan_to_num(sens[:, j],
  nan=-np.inf))` (default quicksort): ties follow genes.csv / drugdose.csv / lines.csv positions; identical-data tokens
  (one gene_key tie group) always tie.
- Rule: A6; brief "ties are broken by data (keys) or marked as ties".
- Disposition: LABEL-FREE — stable sort by (value, key); tie groups marked.
- Area: space

### SPACE-48 — C9 — tahoemap/embed.py:803, 848-851
- Summary: broad_components.csv is written in place with platform line endings; included_cols.npy is written after
  the vectors and info.json.
- Code: `pd.DataFrame(broad_rows).to_csv(os.path.join(ed, "broad_components.csv"), index=False)` (no temporary file and
  replace_file, as common.write_csv does; os.linesep line endings, so the file differs between Windows and Linux);
  `save_npy(os.path.join(ed, "included_cols.npy"), ...)` after `write_json(info, ...)` (a stop between the two leaves
  new gene_unit rows beside an old included_cols until the stage reruns).
- Rule: C9; brief 2 (Windows rules).
- Disposition: FIX — common.write_csv (temporary file, then replace_file) with '\n' line endings (write_csv itself
  uses the pandas default os.linesep: a request to core); included_cols, gene_row_mean and gene_row_scale written with
  the vectors, before info.json and the stamp.
- Area: space

### SPACE-49 — C1 — tahoemap/embed.py:804-848
- Summary: info.json holds verdict prose ("technically untrustworthy", "shown with an alert", "chance").
- Code: `"evidence_rule": "... (genes.parquet evidence_flagged_only; shown with an alert)"`, `"left_out_rule": "...
  are technically untrustworthy and stay out of the fit ..."`, `"n_genes_excluded_chance"`, `"flags": "... only the
  three technical flags keep a drug-dose out of the fit"`.
- Rule: A5; contract 3.2.
- Disposition: NUMBERS-ONLY — info.json keys and numbers defined in the schema (rule ids, constants, counts with k of
  N); no verdict words.
- Area: space

### SPACE-50 — C1 — tahoemap/embed.py:568-575, 621-626, 654-655, 765-766, 853
- Summary: comments and log lines read meaning into the counts.
- Code: "a gene enters the space only if it really responds", "a fixed count of |z| >= 3 contexts is reached by chance
  by almost every expressed gene", "technically untrustworthy drug-doses left out of the fit", "... only through
  drug-doses that carry an alert for them ... (marked)".
- Rule: A5; brief lesson on docstrings and README texts.
- Disposition: NUMBERS-ONLY — logs state counts and rule ids.
- Area: space


## B. tahoemap/relations.py

### SPACE-51 — C1 — tahoemap/relations.py:1-75
- Summary: module docstring reads meaning into cosines ("how sure we are", "real relations", "novel").
- Code: "which genes move with each gene, which move opposite, and how sure we are" (1), "+ : they go up and down
  together; - : opposite" (6), "98% of the top-100 partners pass it on the real data" (17), "Often a response driven by
  a single compound" (20), "transcription running past the 5' gene is counted as the 3' gene's mRNA, so the pair
  correlates without any regulation" (23-24), "so specificity tracks real relations" (31), novel_candidate (32-37),
  real-data shares by Jaccard bin (41-43), "such genes correlate without any regulation" (56-57).
- Rule: A5; brief lesson on docstrings.
- Disposition: NUMBERS-ONLY — definitions (RI-01..RI-15) only.
- Area: space

### SPACE-52 — C1 — tahoemap/relations.py:91-94, 116-121, 125-149
- Summary: text constants with causal readings and a stored real-data result, imported by surfaces.
- Code: `READSHARE_TEXT` ("reads can be counted for either gene"); `SAME_SIGN_NOTE = ("the halves share the lines and
  plates, so this guards against single-compound effects, not against everything; 98% of the top-100 partners pass
  it")`; COLUMN_DOCS ("such genes often move together whatever their regulation (an alert)"). query.py:105, vault.py
  and explorer.py import SAME_SIGN / SAME_SIGN_NOTE.
- Rule: A5; contract 3.2 (definitions in the FileSpecs).
- Disposition: NUMBERS-ONLY + SCHEMA — definitions in schema.py FileSpecs; no measured results in constants; consumers
  converted in the same round (or shims kept).
- Area: space

### SPACE-53 — C2 — tahoemap/relations.py:95, 153-175, 598-604
- Summary: each gene keeps its 100 strongest partners of n - 1, without "k of N".
- Code: `TOP = 100`; `part = np.argpartition(-a, top - 1, axis=1)[:, :top]`.
- Rule: A4 ("Capped lists state 'k of N' and the full list is saved elsewhere").
- Disposition: UNCAP — column of_n = n - 1; README and schema name embed/gene_unit.npy as the full set (every cosine
  is the dot product of two rows); `--relations-top all` writes every pair in row groups by gene (n^2 = 3.9e9 pairs at
  real size, ~16 GB in float32: off by default, stated by disk_need).
- Area: space

### SPACE-54 — C8 — tahoemap/relations.py:166-171, 604
- Summary: ties at the 100th place and in rank are broken by column position and not marked.
- Code: `np.argpartition(-a, top - 1, axis=1)`; `order = np.argsort(-pv, axis=1)` (quicksort). Identical-data tokens
  (cos 1 with each other and equal cos with every gene) and zero vectors (D5 zero-read tokens: |cos| 0 with all)
  always tie.
- Rule: A6; A1; brief lessons on tie groups.
- Disposition: LABEL-FREE — order by (|cos| desc, partner gene_key), rank_tie_group column; rows tied at the cut all
  written (or marked 'tied at the cut'); zero-vector tokens get no partners and the flag 'no reads in the source'.
- Area: space

### SPACE-55 — C9 — tahoemap/relations.py:164, 172-174
- Summary: the gene's own zero is one of the values of its median and MAD.
- Code: `C[np.arange(r1 - r0), np.arange(r0, r1)] = 0.0` before `m = np.median(C, axis=1)` and `mad = 1.4826 *
  np.median(np.abs(C - m[:, None]), axis=1)`.
- Rule: C9 (a silent bias in a statistic; small at real size, visible in toy runs).
- Disposition: FIX — median and MAD over the n - 1 other genes; definition in the schema.
- Area: space

### SPACE-56 — C3 — tahoemap/relations.py:593-596, 606-610
- Summary: half cosines, the FDR and evidence come from halves split by drug names.
- Code: `U1 = np.load(os.path.join(ed, "gene_unit_half1.npy"))[inc].astype(np.float32)`; cos_half1 / cos_half2,
  fdr_curve.csv, fdr and evidence follow the name-hash halves (SPACE-14).
- Rule: A1; A6.
- Disposition: LABEL-FREE — follows SPACE-14 (keys.compound_halves); test_invariance variants R and K compare
  cos_half*, fdr and the curve.
- Area: space

### SPACE-57 — C1 — tahoemap/relations.py:617-626
- Summary: evidence and reproducible are words ("not reproduced") in a numeric table.
- Code: `rel["evidence"] = np.where(both, "both halves", np.where(one, "one half", "not reproduced"))`;
  `rel["reproducible"] = rel["evidence"] == "both halves"`; graph, vault, query, html_map and explorer read the words.
- Rule: A5 (numbers and their definitions only).
- Disposition: NUMBERS-ONLY — same_sign_halves (sign h1 = sign h2 = sign cos), min_abs_half_cos, max_abs_half_cos, fdr
  and an integer half_rule_code (2: same sign, min >= 0.2, fdr <= 0.10; 1: max >= 0.5 and min < 0.2; 0: other)
  defined in the schema; consumers read the numbers.
- Area: space

### SPACE-58 — C1 — tahoemap/relations.py:182-201, 610-615
- Summary: the sign-concordance FDR is a uniform statistic.
- Code: `raw = np.minimum(1.0, np.where(n_ag > 0, (n_dis + 1) / np.maximum(n_ag, 1), 1.0))`; `fdr =
  np.minimum.accumulate(raw)`; pair fdr = `np.interp(t, curve["t"], curve["fdr"])` at t = min(|h1|, |h2|), 1.0 when
  the half signs differ.
- Rule: objectivity request 1 (mathematical, uniform).
- Disposition: KEEP — label-free target-decoy statistic (+1 in the numerator, monotone in t), written with its
  definition; fdr_curve.csv kept whole.
- Area: space

### SPACE-59 — C2 — tahoemap/relations.py:683-688
- Summary: rank_ba / z_ba exist only inside the partner's top 100; specificity then becomes 0.
- Code: `rel = rel.merge(rev, on=["col_a", "col_b"], how="left")`; `rel["mutual_rank"] = np.maximum(rel["rank"],
  rel["rank_ba"].fillna(np.inf))`; `rel["specificity"] = np.minimum(rel["z_gene"].abs(),
  rel["z_ba"].abs().fillna(0.0))`. z_ba = (cos - med_b) / max(mad_b, 1e-6) is computable for every row; rank_ba by
  counting b's partners with a larger |cos|.
- Rule: A4 (a value present only inside a cap).
- Disposition: FIX — z_ba and rank_ba for every row in the blocked pass (the rank of a in b's full row); mutual_rank and
  specificity without fills.
- Area: space

### SPACE-60 — C7 — tahoemap/relations.py:204-216, 628-655
- Summary: Ensembl coordinates (chromosome, distance, strand, locus) in the numeric table.
- Code: `ann = pd.read_parquet(p).set_index("col").reindex(np.arange(gK))` (reference/annotations.parquet);
  coords_known, same_chrom, distance_bp, same_strand, locus.
- Rule: A2; brief 3.3.
- Disposition: XREF — the xref part 'crossref' writes a pair table keyed by (col_a, col_b) with chrom_lo / chrom_hi
  sided with the gene pair (brief lesson); relations reads nothing under reference/.
- Area: reference-xref

### SPACE-61 — C1 — tahoemap/relations.py:103-105, 642, 646-651
- Summary: locus and readthrough_risk: a "risk" word and a mechanism reading from thresholds outside the registry.
- Code: `rel["locus"] = same & (gap <= LOCUS_BP)`; `rel["readthrough_risk"] = rel["same_strand"].to_numpy() & (gap <=
  READTHROUGH_BP) & (cpm[up] >= READTHROUGH_RATIO * np.maximum(cpm[dn], 1e-9))` (50 kb, 20 kb, 8x); equal starts make
  b the 5' gene. Also C7.
- Rule: A5; A3 (thresholds only inside FLAG_FUNCTIONS).
- Disposition: FLAG — xref flags 'within 50 kb' and 'same strand within 20 kb, 5' pooled CPM >= 8x' from the registry,
  with distance_bp and the CPM ratio as numbers; the equal-start tie marked.
- Area: reference-xref

### SPACE-62 — C9 — tahoemap/relations.py:643-645
- Summary: pooled_cpm read from tables or atlas without recording which; no length check.
- Code: `cpm = pd.read_parquet(os.path.join(out, "tables", "genes.parquet"))["pooled_cpm"].to_numpy() if
  os.path.exists(...) else pd.read_csv(os.path.join(out, "atlas", "effects", "genes.csv"))["pooled_cpm"]...`.
- Rule: C9.
- Disposition: FIX — read atlas genes.csv pooled_cpm (the source), assert the length, record the source.
- Area: reference-xref

### SPACE-63 — C7 — tahoemap/relations.py:219-236, 656-671
- Summary: published gene sets and STRING scores in the numeric table.
- Code: `_set_index(sets, gK)` (HGNC groups, Hallmark, Reactome); `rel["string_score"] = key.reindex(...)`.
- Rule: A2.
- Disposition: XREF — xref pair columns shared_gene_group, shared_sets, string_score.
- Area: reference-xref

### SPACE-64 — C2 — tahoemap/relations.py:106, 232-233, 659-661
- Summary: large Reactome pathways are dropped and only one shared set (alphabetically first) is written.
- Code: `((s["source"] == "reactome") & (size <= PATHWAY_MAX))`; `shared_p.append(names.get(min(s), "") if s else "")`.
  Also C3.
- Rule: A4; A6.
- Disposition: UNCAP — every shared set listed (n_shared_sets, set ids in a key order), the set size as a number, the
  300 cut only as a flag; in the xref layer.
- Area: reference-xref

### SPACE-65 — C7 — tahoemap/relations.py:672-680
- Summary: 'known' and 'both_annotated' are annotation verdicts in the numeric table.
- Code: `rel["known"] = rel["shared_gene_group"] | (rel["shared_pathway"] != "") | rel["string_score"].notna()`;
  `both_annotated` from annotations matched_by. Also C1 ("known").
- Rule: A2; A5.
- Disposition: XREF — xref columns any_shared_annotation (named by its rule) and both_in_registry; no word "known".
- Area: reference-xref

### SPACE-66 — C1 — tahoemap/relations.py:99-102, 239-257, 690-696
- Summary: novel_candidate: a verdict word from numbers and annotations, gated by which sources loaded.
- Code: `rel["novel_candidate"] = (not blocked) & both_recorded & rel["coords_known"] & rel["reproducible"] &
  (rel["fdr"] <= NOVEL_FDR) & (rel["abs_cos"] >= NOVEL_COS) & ~rel["known"] & ~rel["locus"] & (rel["mutual_rank"] <=
  NOVEL_MUTUAL_RANK) & (rel["specificity"] >= NOVEL_SPECIFICITY)`. Also C7.
- Rule: A5 (the word "novel" is named in A5); A2; request "no subjective interpretation".
- Disposition: DELETE — the column, NOVEL_* constants, NOVEL_SOURCES / `_missing_sources` and the novel counts;
  mutual_rank and specificity stay as numbers; the xref annotation columns stand alone.
- Area: space

### SPACE-67 — C9 — tahoemap/relations.py:242-248
- Summary: an unreadable sources.json reads as "no source loaded".
- Code: `except (OSError, ValueError): return {}`.
- Rule: C9.
- Disposition: FIX — the read error recorded in info.json (the code moves to xref with SPACE-60..SPACE-66).
- Area: reference-xref

### SPACE-68 — C2 — tahoemap/relations.py:587-592, 597
- Summary: only genes of the embed fit get partners (D5).
- Code: `U = U_all[inc].astype(np.float32)`: every other token is absent from gene_relations.parquet.
- Rule: D5; A4.
- Disposition: UNCAP — follows SPACE-09 (every token projected; zero vectors flagged, given no partners, of_n stated).
- Area: space

### SPACE-69 — C4 — tahoemap/relations.py:261-294, 701-717, 731-735
- Summary: lineage columns are tallies of a flag array, lineage_pair a flag with thresholds outside the registry.
- Code: `return np.ascontiguousarray(np.asarray(m[:, :gK], dtype=bool).T), "tensor/line_measured.npy"`; `lp =
  restricted[ca] & restricted[cb] & (J >= LINEAGE_MIN_J)`. n_lines_a / b, lines_shared and lines_jaccard count the
  measured mask (CORE-109: a flag array from AMB_FRAC 0.25 and expr_mask); LINEAGE_MAX_SHARE 0.6 and LINEAGE_MIN_J 0.5.
- Rule: A3 (flag thresholds read only in FLAG_FUNCTIONS; tallies are flag_tally columns).
- Disposition: FLAG — computed in the flag pass with registry thresholds; roles flag_tally / flag in the schema.
- Area: space

### SPACE-70 — C4 — tahoemap/relations.py:108-110, 343-357, 710-712
- Summary: lineage_p exists only for rows the lineage flag marks; J < 0.5 has no bin.
- Code: `p_ = np.where(lp, p_, np.nan)`; `LINEAGE_BINS = (0.5, 0.6, 0.7, 0.8, 0.9, 1.0001)`.
- Rule: A3 (a statistic's presence depends on a flag threshold); A4.
- Disposition: UNCAP — a null over every pair of space genes binned by J over [0, 1] (10 bins) and lineage_p for every
  row; the lineage flag reads it.
- Area: space

### SPACE-71 — C3 — tahoemap/relations.py:111, 305-312
- Summary: the lineage null samples positions in genes.csv order, so a permutation changes lineage_p.
- Code: `rng = np.random.default_rng(stable_seed("lineage null", int(ri.size), int(null_max)))`; `ri =
  np.sort(rng.choice(ri, size=null_max, replace=False))`: the seed is label-free, the positions are in column order.
  Also C2 (a sample).
- Rule: A1; A6.
- Disposition: LABEL-FREE — every gene (about 32 M pairs at 8,000 genes, 200 M at 20,000: 0.8 GB float32, streamed by
  bin), or a sample of positions in gene_key order.
- Area: space

### SPACE-72 — C1 — tahoemap/relations.py:122-124, 360-370, 713-714
- Summary: the lineage alert text states a cause ("whatever their regulation").
- Code: `LINEAGE_TEXT = ("lineage: both genes are expressed in few lines, mostly the same (...): such genes often move
  together whatever their regulation ({pct}% of such pairs reach |cos| >= {cos:g} here, and this pair is stronger than
  {beat}% of them)")`.
- Rule: A5; brief "Registry texts and templates avoid interpretation words".
- Disposition: NUMBERS-ONLY — a registry template with n_lines_a, n_lines_b, lines_shared, lines_jaccard, the bin share
  and lineage_p, without causal words.
- Area: space

### SPACE-73 — C9 — tahoemap/relations.py:270-281
- Summary: in the line_effects fallback, the number of lines is the largest index present + 1.
- Code: `L = int(ln.max()) + 1 if len(ln) else 0`: missing trailing lines shrink L and the restricted cut silently.
- Rule: C9.
- Disposition: FIX — L from atlas lines.csv; source and L recorded.
- Area: space

### SPACE-74 — C3 — tahoemap/relations.py:374-474
- Summary: read-sharing pairs come from symbol regexes, HGNC locus types and Compara identities.
- Code: `_PSEUDO_STEM = re.compile(r"^(.+?)P[0-9]*$")`, `_ONE_DIGIT = re.compile(r"^(.{5,}?)([0-9])$")`, `_PSEUDO_NAME =
  re.compile(r"^(\S+) pseudogene\b", re.I)`, read-through parts by `sym[i].split("-")`, `pid >= READSHARE_PID` (95).
  Also C7.
- Rule: A1; A2.
- Disposition: XREF — xref pair columns with each rule named; the name rules listed as rule-caused differences in
  variant K (brief lesson).
- Area: reference-xref

### SPACE-75 — C3 — tahoemap/relations.py:409, 412, 423-426, 462-463, 472
- Summary: duplicate symbols resolve by file order; a pair matched by two rules shows only the first.
- Code: `s2c.setdefault(s_.upper(), int(c))` (first column per symbol, Tahoe symbol before HGNC); `if k not in res` /
  `res.setdefault(k, ...)` (paralogue, then pseudogene, then read-through). Also C2.
- Rule: A6; A4.
- Disposition: XREF — one column per rule (every match recorded); ambiguous symbols listed, not resolved by order.
- Area: reference-xref

### SPACE-76 — C9 — tahoemap/relations.py:477-499
- Summary: the Compara release falls back to a hard-coded '112' under a bare except.
- Code: `rel_ = "112"` ... `except Exception:  # noqa: BLE001` / `pass`.
- Rule: C9.
- Disposition: FIX — the release from reference/sources.json (the record of the downloaded file); a failure recorded.
- Area: reference-xref

### SPACE-77 — C1 — tahoemap/relations.py:516-544, 743-745
- Summary: pair alerts are prose with causal readings and gene symbols glued to words.
- Code: "strong in one random half of the compounds only (not replicated)", "read-through risk (neighbours on one
  strand, the 5' gene far more expressed)", "same locus (<= 50 kb apart: neighbours can correlate without
  regulation)"; `t = f"{sym[c[i]]} is in the vector space only through drug-doses that carry an alert"`; `f"{ALERT}
  {t}"`.
- Rule: A5; A3; brief lesson "flag text never glues a label to a word".
- Disposition: FLAG — per-row flag ids (registry) in flag columns; flag text from templates without labels or causal
  words; xref flags in the xref table.
- Area: space

### SPACE-78 — C1 — tahoemap/relations.py:547-579, 748-769
- Summary: info.json counts keyed by words; texts and novel counts.
- Code: `COUNTS` keyed by both_halves, not_reproduced, known, novel_candidate ...; `"evidence_both_halves":
  f"{SAME_SIGN} ({SAME_SIGN_NOTE})"`, `"novel_assessed"`, `"novel_blocked_by"`.
- Rule: A5; contract 3.2.
- Disposition: SCHEMA — counts keyed by numeric rules (half_rule_code values) and flag ids (flag_tally keys), both
  units kept; xref counts in the xref info.json.
- Area: space

### SPACE-79 — C1 — tahoemap/relations.py:597, 674, 681-682, 695-696, 727-729, 771-776
- Summary: comments and logs with verdict words ("novel candidates", "only means something").
- Code: "'not known' only means something for two genes the registries actually describe", "a candidate must also be
  specific", "novel candidates not assessed", `f"{counts['pairs_novel_candidate']:,} novel candidate pairs"`.
- Rule: A5.
- Disposition: NUMBERS-ONLY — counts and rule ids.
- Area: space

### SPACE-80 — C9 — tahoemap/relations.py:584
- Summary: RuntimeWarnings silenced for the whole process.
- Code: `warnings.filterwarnings("ignore", category=RuntimeWarning)` (never restored).
- Rule: C9.
- Disposition: FIX — local errstate; numeric warning counts in info.json.
- Area: space

### SPACE-81 — C9 — tahoemap/relations.py:153-175, 598-616, 657-663, 683-685, 743
- Summary: ~3.6 GB per partner block, 1.6 GB gathers and a multi-GB string frame at real width; no --memory-gb.
- Code: blocks of 2,048 rows: `C = U[r0:r1] @ U.T`, `a = np.abs(C)`, `np.argpartition(-a, ...)` (int64),
  `np.median(C, axis=1)`, `np.abs(C - m[:, None])`: at n = 62,713 about 0.51 GB per float32 block array and 1.03 GB
  for the int64 partition (~3.6 GB at once); `_pair_cos(U1[a], U1[b])` gathers 6,271,300 x 64 float32 rows (1.6 GB
  each, two at once per half); the frame of 6.27 M rows with object string columns (symbol_a / b, evidence,
  shared_pathway, read_sharing, alert) and its `merge` copy take several GB; Python loops over 6.27 M rows (657,
  659-661, 743).
- Rule: brief 2; lessons on mem_need.
- Disposition: FIX — block size from common.chunk_size(memory_gb); pair cosines in row blocks; labels joined at
  display time (no per-row string columns); flag ids as small integers; `relations.mem_need`.
- Area: space


## C. tahoemap/graph.py

### SPACE-82 — C1 — tahoemap/graph.py:1-77
- Summary: module docstring reads meaning into the maps and stores real-data results.
- Code: "two real, opposite arms" (14-16 with constant 101), "the + arm and the - arm move opposite to each other under
  the same drugs" (16-17), "may be partly that measure" (29-30), "A note, not an alert: a cell-cycle module is expected
  to move with the cell-cycle shift" (35-36), "(about 0.12-0.16 on the real data), so 0.3 is well above chance"
  (37-38), "On the real data 0.358 (nodal), 0.357 (signed), 0.314 (nodal spread) and 0.310 (signed spread) ... far more
  than chance but far from all. Read the partner lists" (42-44), "how alike the genes they are drawn next to are" (70).
- Rule: A5; brief lesson on docstrings (no interpretation words, no stored real-data results).
- Disposition: NUMBERS-ONLY — definitions (GI-01..GI-16); measured values only in info.json.
- Area: space

### SPACE-83 — C1 — tahoemap/graph.py:89-95, 100-105, 113-138
- Summary: version history and constant comments carry readings; COLUMN_DOCS and FILE_DOCS hold column definitions in
  a module.
- Code: `ARMS_OPPOSITE = -0.2     # ... two real, opposite arms`; COLUMN_DOCS "covariate_tag": "... a note, not an
  alert; '' none"; VERSION comments 4-7 (89-95); explorer.py:2525 reads COLUMN_DOCS, vault.py:136 reads GR constants.
- Rule: A5; contract 3.2 (column definitions and roles in schema.py FileSpecs).
- Disposition: SCHEMA — definitions move to the FileSpecs of graph/nodes, edges, modules, module_scores,
  module_pooled_z, modules.gmt and info.json; version history to the changelog; consumers read the schema.
- Area: space

### SPACE-84 — C9 — tahoemap/graph.py:518
- Summary: RuntimeWarnings silenced for the whole process.
- Code: `warnings.filterwarnings("ignore", category=RuntimeWarning)` (never restored; later stages in the same process
  inherit it).
- Rule: C9.
- Disposition: FIX — local `np.errstate`; counts of NaN-producing cases (empty arm means, all-NaN scores) in info.json.
- Area: space

### SPACE-85 — C2 — tahoemap/graph.py:521-533
- Summary: only the genes of the embed fit are on the maps and in modules (D5).
- Code: `inc = np.load(os.path.join(ed, "included_cols.npy"))`; `U = np.load(...)[inc]`; nodes.parquet has n = len(inc)
  rows; every other token has no row.
- Rule: D5 ("Every layer, every token"); A4.
- Disposition: UNCAP — follows SPACE-09: every projected token is a node (kNN, Louvain, t-SNE, spread); a token with a
  zero vector (zero reads) keeps its row with NaN coordinates, module 0, degree 0 and the flag 'no reads in the
  source'; nodes.parquet states k of N (tokens laid out of gK).
- Area: space

### SPACE-86 — C2 — tahoemap/graph.py:96-100, 531-544
- Summary: graph edges: each gene's 15 strongest top-100 partners with |cos| >= 0.3 and evidence "both halves", or
  "one half" with |cos| >= 0.5; the edge rule reads evidence words.
- Code: `e = rel[(rel["abs_cos"] >= MIN_EDGE) & ((rel["evidence"] == "both halves") | ((rel["evidence"] == "one half")
  & (rel["abs_cos"] >= ONE_HALF_EDGE)))]`; `.groupby("col_a").head(k_edges)`; `edges = pd.DataFrame({"i": lo, "j": hi,
  "cos": ...}).drop_duplicates(["i", "j"])` (an edge kept from either end).
- Rule: objectivity request 1 (uniform numeric rules may stay); A5 (word-coded inputs).
- Disposition: KEEP + SCHEMA — the rule stays (uniform, label-free parameters recorded in info.json); it reads
  half_rule_code and abs_cos (SPACE-57), not words; edges.parquet adds the rule each edge met (code) and from which
  end it was selected (a, b or both).
- Area: space

### SPACE-87 — C8 — tahoemap/graph.py:538
- Summary: equal |cos| at the 15th edge is broken by row order; the sort is not stable.
- Code: `e.sort_values(["col_a", "abs_cos"], ascending=[True, False]).groupby("col_a").head(k_edges)` (default
  quicksort: rows with equal abs_cos come out in an arbitrary order and head(15) keeps whichever came first).
  Identical-data tokens give equal |cos| to every partner.
- Rule: A6 (ties broken by label-free keys); A1.
- Disposition: LABEL-FREE — stable sort by (col_a, abs_cos desc, partner gene_key); every row tied at the 15th place is
  kept, the count of such rows in info.json.
- Area: space

### SPACE-88 — C3 — tahoemap/graph.py:539-548, 586-594
- Summary: node ids are positions in genes.csv token order; Louvain, the t-SNE start and t-SNE itself depend on that
  order.
- Code: `pos = {c: i for i, c in enumerate(inc)}`; `G.add_nodes_from(range(n))`; `nx.community.louvain_communities(G,
  ..., seed=seed_l)` (node visiting order = insertion order shuffled by the seed); `init =
  np.linalg.svd(U - U.mean(axis=0), ...)[0][:, :2]`; `_knn(U, ...)` and `TSNE(...).fit_transform(D)` read rows in
  that order. Variant P (permuted order) and R (random labels: a different token order) give different modules and
  maps.
- Rule: A1 (relative 1e-6 under relabelling); A6; CORE-80 (arrays in gene_key order).
- Disposition: LABEL-FREE — build the graph, the kNN lists, the SVD start and t-SNE in gene_key order; write nodes in
  gene_key order with the col column; test_invariance variants R, N, K, P compare nodes, edges (unordered pairs) and
  modules (as sets of gene_keys).
- Area: space

### SPACE-89 — C8 — tahoemap/graph.py:586-594, 617-620
- Summary: tokens with identical data have identical unit vectors; t-SNE and kNN treat them as separate points whose
  placement depends on their order.
- Code: `D = csr_matrix((np.maximum(dist, 1e-6), (rows, cols)), shape=(n, n))` (141-156: equal vectors at distance
  1e-6); `_knn` fills each member's neighbour slots with the other members first; which member lands where follows
  row order.
- Rule: A6; brief lesson "Tokens with identical data (one gene_key tie group) are paired by a data order".
- Disposition: FIX — one representative row per gene_key tie group in kNN, t-SNE and the spread layouts; every member
  gets the representative's coordinates; nodes.parquet adds tie_group and tie_group_size.
- Area: space

### SPACE-90 — C8 — tahoemap/graph.py:172-194
- Summary: large or loose modules are split again by Louvain with seed + depth; stack order follows the input order.
- Code: `loose = len(c) > MAX_MODULE or (len(c) > 2 * MIN_MODULE and _within_abs_cos(U, c) < LOOSE_COS)`;
  `nx.community.louvain_communities(G.subgraph(c), ..., seed=seed + depth)`; `parts = [sorted(p) for p in parts]`.
- Rule: objectivity request 1 (uniform rules); A6 (seed from constants).
- Disposition: KEEP — uniform numeric rule with a constant seed; label-free once nodes are in gene_key order
  (SPACE-88); MAX_MODULE, LOOSE_COS, SPLIT_DEPTH and the modules left at depth 4 recorded in info.json.
- Area: space

### SPACE-91 — C2 — tahoemap/graph.py:98, 177, 549-552
- Summary: communities of fewer than 5 genes are dissolved into module 0 ("unassigned").
- Code: `comms = sorted([c for c in comms if len(c) >= MIN_MODULE], key=lambda c: (-len(c), c[0]))`; `module =
  np.zeros(n, dtype=np.int64)`; pieces < 5 from `_refine` also go to 0. The community a gene belonged to is lost.
- Rule: A4 ("nothing removed"); request "Nothing should be excluded".
- Disposition: UNCAP — every community keeps its id (community column, all sizes) and n_genes; module (size >= 5)
  stays as a defined subset with "k of N" (modules of communities); the size cut is a uniform parameter recorded in
  info.json.
- Area: space

### SPACE-92 — C3 — tahoemap/graph.py:549
- Summary: module numbers order equal-sized modules by their smallest member's column position.
- Code: `key=lambda c: (-len(c), c[0])` (c[0] = smallest index in genes.csv order).
- Rule: A1; A6.
- Disposition: LABEL-FREE — order by (size desc, smallest member gene_key); follows SPACE-88.
- Area: space

### SPACE-93 — C1 — tahoemap/graph.py:101, 556-580
- Summary: the arm rule (minus side >= 5 genes and mean cosine between sides <= -0.2) is uniform; its comment reads
  "two real, opposite arms"; single-armed modules lose the side of each member.
- Code: `opposite = len(cm) >= MIN_MODULE and np.isfinite(between) and between <= ARMS_OPPOSITE`; `arm[c] =
  np.where(p >= 0, "+", "-") if opposite else "+"`; module scores subtract the - arm only when opposite.
- Rule: objectivity request 1; A5 (the word "real").
- Disposition: KEEP + SCHEMA — the rule stays with its definition; nodes.parquet adds side (sign of axis_proj, +1/-1)
  for every member; mean_cos_between_arms and arms_opposite stay numbers; the comment loses "real".
- Area: space

### SPACE-94 — C8 — tahoemap/graph.py:566-571
- Summary: the "+" side is the larger side; with equal sides the sign comes from the SVD, which depends on member
  order.
- Code: `_, _, vt = np.linalg.svd(M, full_matrices=False)`; `p = M @ vt[0]`; `if (p > 0).sum() < (p < 0).sum(): p =
  -p` (no rule for equal counts; zero projections count on neither side but land in "+").
- Rule: A6 (label-free ties); A1.
- Disposition: FIX — after the count rule, ties broken by the sign of the sum of p, then by the sign of p at the
  member with the smallest gene_key; the rule written in the schema.
- Area: space

### SPACE-95 — C8 — tahoemap/graph.py:586-587
- Summary: the t-SNE start is the first two left singular vectors, whose signs are not fixed.
- Code: `init = np.linalg.svd(U - U.mean(axis=0), full_matrices=False)[0][:, :2]`. The map can come out mirrored
  between runs on another LAPACK build or row order. `_mds2` (232-234) already fixes its signs.
- Rule: A6; A1.
- Disposition: FIX — fix each column's sign (largest |entry| positive, ties by gene_key) as `_mds2` does.
- Area: space

### SPACE-96 — C3 — tahoemap/graph.py:222-251, 254-285, 320-341, 356-408
- Summary: the spread layouts break ties and coincident points by index (module number, member position).
- Code: `t = np.arange(n, dtype=np.float64)` offsets coincident MDS points by index (241-242); `ang = (a[z] * 7 + b[z] *
  3)` picks a push direction from disc indices (274-276); `connected_components` labels islands by member position
  (330-331); `np.argmax(score, axis=1)` and `np.argmax(tj == best[:, None], axis=1)` take the first group or anchor on
  equal scores (401-402).
- Rule: A1; A6.
- Disposition: LABEL-FREE — indices follow label-free module numbers (SPACE-92) and gene_key order
  (SPACE-88); argmax ties broken by gene_key; the spread layouts stay deterministic (no draws).
- Area: space

### SPACE-97 — C4 — tahoemap/graph.py:112, 637-639, 680-681
- Summary: flags decide which drug-doses enter the covariate correlations and the module drug lists.
- Code: `UNTRUSTED = ("unreliable plate only", "position not correctable", "wells disagree")`; `trusted =
  np.array([not any(u in f for u in UNTRUSTED) for f in dflags], dtype=bool)` (substring match on flag strings);
  `dalert = np.array([has_artifact(f) for f in dflags], dtype=bool)`. The flags of record include 'translation
  inhibitor' from drug_classes.json (a suite list) and 'like a neighbouring well'. Also C6.
- Rule: A3 ("No numeric value, row, order, cut or file depends on a flag"); brief 3.6 (suite lists off by default).
- Disposition: FLAG — cov_<k>_r / _rho over every drug-dose with a value (n_drugdoses_used recorded); the flag pass
  counts, per module and flag id, the drug-doses among the strongest that carry the flag (flag_tally columns); flag
  ids read from flags.py, not substrings.
- Area: space

### SPACE-98 — C4 — tahoemap/graph.py:214-219
- Summary: graph.capped lets alerts decide which items a capped list holds (a copy of embed.capped).
- Code: `keep = set(order[:k]) | set([i for i in order if not alert[i]][:k])`; used for drugs_up / drugs_down (alert =
  artifact flag) and top_plus / top_minus (alert = evidence_flagged_only).
- Rule: A3; A4.
- Disposition: UNCAP — follows SPACE-45: one helper without a flag argument; lists cut by rank with "k of N" and the
  full ranking in files (SPACE-99, SPACE-100).
- Area: space

### SPACE-99 — C2 — tahoemap/graph.py:105, 636, 641-643, 661, 676
- Summary: drugs_up / drugs_down are text lists of the 8 strongest pooled module z with labels and flag words glued.
- Code: `dlabel = (dd["drug"].astype(str) + " " + dd["dose"].astype(str) + " µM")`; `f"{dlabel[i]}
  ({pooled[m - 1, i]:+.1f})" + (f" (⚠ {dflags[i]})" if dalert[i] else "")`; `o = np.argsort(-np.nan_to_num(pooled[m -
  1], nan=0.0))` (NaN as 0, quicksort ties). Also C1, C8.
- Rule: A4 ("k of N"); A3; brief lesson "flag text never glues a label to a word"; A6.
- Disposition: UNCAP — the full ranking is module_pooled_z.npy (modules x Dn, dd_key order); modules.parquet keeps
  n_drugdoses (of Dn) and, if a short list is kept, top dd_keys by a stable (z desc, dd_key) order with "8 of N"; names
  joined at display time; flags as flag ids in flag columns.
- Area: space

### SPACE-100 — C2 — tahoemap/graph.py:667-673, 698-705
- Summary: top_plus / top_minus keep 15 symbols per arm (plus unflagged ones beyond) as text; modules.gmt holds every
  member.
- Code: `"top_plus": ", ".join(glab[capped(plus, fo, 15)])`; `write_gmt(...)` with all members by |projection|. The
  15-cut has no "k of N"; the lists are symbols (labels) in a numeric table.
- Rule: A4; A2 (symbols are labels for display); CORE-09 (marked_names parses these strings).
- Disposition: UNCAP — membership is nodes.parquet (module, arm, axis_proj for every gene); modules.parquet gives
  n_plus / n_minus and no symbol strings; display code builds the lists; modules.gmt keeps every member with the
  member count in the description.
- Area: space

### SPACE-101 — C4 — tahoemap/graph.py:523-529, 672-673
- Summary: a gene in the space only through flagged drug-doses is written 'SYMBOL ⚠' inside the member lists.
- Code: `fo_all = eg["evidence_flagged_only"]...`; `glab = np.array([s_ + (f" {ALERT}" if f_ else "") ...])`; the flag
  also changes which genes `capped` keeps. Also C1.
- Rule: A3; brief lesson "flag text never glues a label to a word".
- Disposition: FLAG — evidence_flagged_only stays a flag column (nodes.parquet, by flag id); no marks in label strings.
- Area: space

### SPACE-102 — C8 — tahoemap/graph.py:669-670, 701
- Summary: members with equal |projection| keep their column order (Python sort is stable over column order).
- Code: `plus = sorted(plus, key=lambda i: -abs(axis_proj[i]))`; `mem = sorted(..., key=lambda i: -abs(axis_proj[i]))`
  (modules.gmt order). Identical-data tokens always tie.
- Rule: A6; A1.
- Disposition: LABEL-FREE — order by (|axis_proj| desc, gene_key).
- Area: space

### SPACE-103 — C2 — tahoemap/graph.py:662-666, 677
- Summary: responsive_lines: the 8 lines with the largest mean |score| over the module's 8 strongest drug-doses, as
  names.
- Code: `strongest = np.argsort(-np.abs(np.nan_to_num(pooled[m - 1], nan=0.0)))[:8]`; `spread =
  np.nanmean(np.abs(scores[m - 1][strongest]), axis=0)`; `", ".join(cell[ol[:8]])` (cell names; ties by line order;
  NaN as -1). Also C8.
- Rule: A4 ("k of N"); A6; A5 ("responsive").
- Disposition: UNCAP — graph/module_line_spread.npy (modules x L, line_key order, the mean |score| over the 8
  strongest drug-doses) holds every line; modules.parquet keeps n_lines_with_score; the column name loses
  "responsive"; ties ordered by line_key.
- Area: space

### SPACE-104 — C7 — tahoemap/graph.py:113-119, 679-694
- Summary: the cell-cycle covariates are scores from published S / G2M gene lists matched by symbol.
- Code: `("S_phase", "S_PHASE_lfc", "the S-phase shift", "cell cycle")`, `("G2M_phase", "G2M_PHASE_lfc", ...)`:
  columns of tables/drugdoses.parquet computed from the Tirosh 2016 lists (brief 3.6: cross-references matched by
  symbol).
- Rule: A2 (cross-references only in the xref layer); brief 3.6.
- Disposition: XREF — cov_S_phase_* and cov_G2M_phase_* move to an xref table keyed by module (graph/xref or
  xref/module_covariates.parquet); the four technical covariates stay in modules.parquet.
- Area: reference-xref

### SPACE-105 — C1 — tahoemap/graph.py:120, 123, 449-453, 470-473
- Summary: covariate_tag / covariate_kinds are sentences and words from a threshold read outside the flag registry.
- Code: `COV_TEXT = "moves with {name} across drug-doses (r {r:+.2f}, rank r {rho:+.2f})"`; `hit =
  np.minimum(np.abs(np.nan_to_num(r)), np.abs(np.nan_to_num(rho))) >= COV_MIN`; `df["covariate_kinds"] = [" and
  ".join(...)]`. Also C4.
- Rule: A5; A3 (flag thresholds only inside FLAG_FUNCTIONS); brief lesson "Registry texts avoid interpretation
  words".
- Disposition: FLAG — a registry flag per covariate (min(|r|, |rho|) >= 0.3, threshold in flags.py) as flag ids;
  r and rho stay numbers; kinds come from the schema (column role), not a text column.
- Area: space

### SPACE-106 — C3 — tahoemap/graph.py:439, 454-467
- Summary: the permutation null shuffles the covariate in drug-dose file order (sorted by drug name).
- Code: `rng = np.random.default_rng(stable_seed("module covariates") ...)`; `xp = rng.permutation(xs)`: the seed is a
  constant, the result depends on the order of `xs` (drugdose.csv order, CORE-77).
- Rule: A1; A6.
- Disposition: LABEL-FREE — values in dd_key order before shuffling; covariate_null_max_r compared in variants R, N,
  K, P.
- Area: space

### SPACE-107 — C9 — tahoemap/graph.py:638, 682-691
- Summary: silent fallbacks: no flags column gives all-empty flags; a row-count mismatch switches the covariate source.
- Code: `dflags = ... if "flags" in dd else np.array([""] * Dn, dtype=object)`; `if len(tdd) == Dn:` ... else `cov =
  {... pd.to_numeric(dd[c], ...) if c in dd else np.full(Dn, np.nan)}`; `cov_src = "atlas/effects/drugdose.csv"`
  (the reason is not recorded; a missing column gives all-NaN r without a note).
- Rule: C9.
- Disposition: FIX — read the tables of record; fail on a row-count or dd_key mismatch; record each missing column in
  info.json.
- Area: space

### SPACE-108 — C9 — tahoemap/graph.py:197-211, 556-564, 630-660
- Summary: kNN blocks, the module tensor gathers and the scores array are sized without a memory budget.
- Code: `_knn`: `C = U[r0:r1] @ U.T` plus `np.abs(C)` and int64 `argpartition` (2,048 x 62,713: 0.51 GB float32 each,
  1.03 GB int64; run twice); `scores = np.zeros((nm, Dn, L), dtype=np.float32)` (226 KB per module); `Zm =
  np.asarray(DDL_z[cols[order]], dtype=np.float32)` (226 KB per member: a 5,000-gene module left at depth 4 = 1.13 GB);
  `mean_cos` builds U[A] @ U[B].T whole; t-SNE on n points with 90 neighbours each.
- Rule: brief 2; lessons on mem_need.
- Disposition: FIX — `graph.mem_need`; block sizes from common.chunk_size(memory_gb); module scores accumulated over
  member chunks; mean_cos blocked.
- Area: space

### SPACE-109 — C9 — tahoemap/graph.py:696
- Summary: module_scores.npy is saved as float16.
- Code: `save_npy(os.path.join(gd, "module_scores.npy"), scores.astype(np.float16))` (about 3 significant digits; a
  float32 rounding difference from member order can change the float16 value by 1e-3 relative, beyond the 1e-6
  tolerance of A1).
- Rule: A1 (relative 1e-6 under relabelling).
- Disposition: FIX — float32 (226 KB per module); size in disk_need.
- Area: space

### SPACE-110 — C5 — tahoemap/graph.py:630-660
- Summary: module scores read corrected z only.
- Code: `DDL_z = np.load(os.path.join(out, "tensor", "DDL_z.npy"), mmap_mode="r")`; `DD_z = np.load(os.path.join(fxd,
  "DD_z.npy"), mmap_mode="r")`: plate-factor and well-position corrected; no uncorrected module score.
- Rule: D1; brief 3.4 (core writes the uncorrected twins).
- Disposition: TWIN — module_pooled_z_unscaled.npy and module_scores_unscaled.npy from the core's uncorrected twins
  with the same arms.
- Area: space

### SPACE-111 — C1 — tahoemap/graph.py:617-624
- Summary: edges.parquet stores sign = sign(cos); nodes.parquet stores degree.
- Code: `"sign": np.sign(edges["cos"].to_numpy())`; `deg = np.bincount(np.concatenate([edges["i"], edges["j"]]),
  minlength=n)`.
- Rule: objectivity request 1 (numbers with definitions).
- Disposition: KEEP — numeric, defined in the schema.
- Area: space

### SPACE-112 — C8 — tahoemap/graph.py:478-502
- Summary: partner preservation drops the first neighbour assuming it is the gene itself.
- Code: `_, nn = cKDTree(P).query(P, k=kk + 1)`; `nn = nn[:, 1:]  # the gene itself first (distinct positions)`:
  with coincident points (tie groups, SPACE-89) the first neighbour can be another gene and the gene itself is kept
  as its own neighbour; ties among equal distances follow row order.
- Rule: A6; C9.
- Disposition: KEEP + FIX — the statistic stays (uniform); the self row is removed by index, not by position, and
  tied distances at the k-th place are counted as a tie group.
- Area: space

### SPACE-113 — C1 — tahoemap/graph.py:581-583, 609-615, 708-713
- Summary: log lines with readings ("move with a technical or cell-cycle covariate", "genes unassigned").
- Code: `f"  module covariates: {n_tag} of {nm} modules move with a technical or cell-cycle covariate ..."`;
  `log(f"  {len(comms)} modules of >= {MIN_MODULE} genes ... {int((module == 0).sum()):,} genes unassigned")`.
- Rule: A5.
- Disposition: NUMBERS-ONLY — counts and rule ids.
- Area: space

### SPACE-114 — C1 — tahoemap/graph.py:714-733
- Summary: info.json holds rule texts with words ("a note, not an alert") and the covariate words and kinds.
- Code: `"rule": f"tagged when min(|r|, |rank r|) >= {COV_MIN:g} ... ; a note, not an alert"`; `"words": {k: w ...}`,
  `"kinds": {k: t ...}`.
- Rule: A5; contract 3.2.
- Disposition: SCHEMA — rule definitions in the schema; info.json keeps parameters, counts (k of N) and flag tallies.
- Area: space

## D. Items across the three files

### SPACE-115 — C8 — tahoemap/embed.py:650, 678; tahoemap/relations.py:311; tahoemap/graph.py:439, 546, 588
- Summary: every seed except the halves is built from constants and sizes.
- Code: `stable_seed("embed", ...)`, `stable_seed("lineage null", int(ri.size), int(null_max))`,
  `stable_seed("louvain")`, `stable_seed("tsne")`, `stable_seed("module covariates")`; the halves seed is
  SPACE-14.
- Rule: A6; CORE-10 (stable_seed callers convert to keys.label_free_seed).
- Disposition: KEEP — label-free; callers move to keys.label_free_seed with the same inputs.
- Area: space

### SPACE-116 — C6 — tahoemap/embed.py:46, 101, 377, 539-542, 752, 776, 843; tahoemap/graph.py:637-643
- Summary: the flags of record carry the 'translation inhibitor' token, made from drug_classes.json (a suite list), into
  space outputs by default.
- Code: `from .tables import dd_flags_of_record` (embed 539, graph 637): flags of record = atlas flags, then 'like a
  neighbouring well' / '(top dose)', then 'translation inhibitor' from drug_classes.json; written as
  drugdoses.parquet `flags` (752), drugs.parquet `flags` (776), drug_similarity `other_flags` (377) and inside graph
  drugs_up / drugs_down (`f" (⚠ {dflags[i]})"`, 642). Also C7.
- Rule: brief 3.6 (AI-compiled lists off by default; with `--with-suite-lists` only in the xref layer, labelled as a
  suite list); A2.
- Disposition: OPTION-OFF — the space writes no flag text; flag ids come from flags.py, and the suite-list token exists
  only with `--with-suite-lists` in the xref layer.
- Area: reference-xref

### SPACE-117 — C9 — tahoemap/embed.py:207-211; tahoemap/graph.py:141-156, 187, 547
- Summary: the space depends on library algorithms whose output changes between versions; no version is recorded.
- Code: `randomized_svd(X, n_components=k, n_iter=6, n_oversamples=20, random_state=seed)` (scikit-learn;
  flip_sign default), `TSNE(max_iter=1000, ...)` with `except TypeError: TSNE(n_iter=1000, ...)` for scikit-learn <
  1.5, `nx.community.louvain_communities(...)` (networkx), LAPACK through numpy / scipy. Two machines with different
  versions give different vectors, modules and maps without a note.
- Rule: C9; A1 (comparisons between runs).
- Disposition: FIX — info.json of each space stage records numpy, scipy, scikit-learn and networkx versions and the
  t-SNE argument used; test_invariance compares runs made with one environment.
- Area: space

### SPACE-118 — C8 — tahoemap/embed.py, relations.py, graph.py run(); tests/test_relations_rules.py
- Summary: the rules test covers helpers (resembles, salt forms, lineage, read sharing, covariates, preservation) but
  not invariance or inertness of the space outputs.
- Code: tests/test_relations_rules.py checks `resembles_note`, `salt_forms`, `similarity_table`, `covariates`,
  `preservation`, `lineage_rank`, `read_sharing`; the deleted and moved items (SPACE-35, SPACE-38,
  SPACE-66, SPACE-74) change what it tests.
- Rule: brief 3.7 (each package has its own rules test); A1; A3.
- Disposition: TEST — test_relations_rules covers the kept rules (half rule code, FDR curve, z_ba for every row,
  median without the diagonal, edge rule, arm tie rule, float32 scores, every token in every layer); helpers moved to
  xref get tests in test_xref.
- Area: space

### SPACE-119 — C8 — tests/compare_outputs.py (to be written); embed/, relations/, graph/ files
- Summary: the space files need comparison rules that relax only label-free ties.
- Code: gene_relations rank within a tie group; edges as unordered pairs; modules as sets of gene_keys; nodes
  coordinates under a tie group; included-column lists as sorted multisets; key-holding arrays (included_cols,
  col_a / col_b) after mapping.
- Rule: brief 4 lessons on compare_outputs; brief 3.7.
- Disposition: TEST — the space FileSpecs give each column its role (key, order, tie_group, value) for compare_outputs.
- Area: harness-docs


---

# Dependencies

## What the space modules import today
- embed.py: numpy, pandas; `atlas_core` (A.Q_CUT at 299, A.NOISE_RNA_RE at 545, A.LFC_MIN at 591); `tlib.salt_base`
  (485, 640); `common` (ARTIFACT_FLAGS, folder, has_artifact, log, read_effects_index, save_npy, stable_seed,
  stamp_stage, write_json, write_parquet; 95-96); inside functions: pyarrow.parquet (193),
  sklearn.utils.extmath.randomized_svd (208), `mechanisms` class_text / drug_annotations (490-492, reads
  reference/drug_classes.parquet and the ChEMBL annotations), `tables.dd_flags_of_record` (539), json (552).
- relations.py: numpy, pandas, json, re; `common` (folder, log, stable_seed, stamp_stage, write_csv, write_json,
  write_parquet; 87); inside functions: pyarrow.parquet (272), `reference.COMPARA` (488).
- graph.py: numpy, pandas; `common` (folder, has_artifact, log, read_effects_index, replace_file, save_npy,
  stable_seed, stamp_stage, write_json, write_parquet; 86-87); inside functions: networkx (Louvain), sklearn.manifold
  TSNE (143), scipy.sparse csr_matrix / coo_matrix, scipy.sparse.csgraph.connected_components, scipy.linalg.eigh,
  scipy.spatial.cKDTree, scipy.stats.rankdata; `tables.dd_flags_of_record` (637).
- After the items above: `keys` (gene_key, dd_key, line_key, gene_key_tie_group, compound_halves, label_free_seed),
  `flags` (FLAG_FUNCTIONS, registry ids and thresholds), `schema` (FileSpecs of every space file), `common`
  (chunk_size, mem_need, disk_need, write_csv, the vehicle rule). The space modules no longer import `mechanisms`,
  `reference`, `tlib.salt_base` or read anything under reference/ or xref/ (brief 3.3: numeric stages never read
  them); those parts move to the xref layer (SPACE-27, SPACE-38, SPACE-60, SPACE-74, SPACE-104).

## Files the space stages read today
- embed: atlas/effects genes.csv, drugdose.csv, lines.csv (read_effects_index); tensor/DDL_z.npy (gK x Dn x L
  float16, memory map); atlas/effects DD_z, DD_qup, DD_qdn, DD_lfc (Dn x gK float32, memory maps), DD_posunc.npy (bool,
  when present), line_cpm.npy (L x gK, loaded whole); tables/info.json line_z_threshold; tables/drug_effects.parquet
  (dd, col, clean; dd, col, z); tables/drugdoses.parquet flags (through dd_flags_of_record); reference/
  drug_classes.parquet and drug annotations (through mechanisms).
- relations: embed/gene_unit.npy, gene_unit_half1.npy, gene_unit_half2.npy (gK x k float32, NaN rows outside the
  fit), included_cols.npy (int64), genes.parquet (symbol, evidence_flagged_only); tensor/line_measured.npy (bool, L x
  gK) or tables/line_effects.parquet (col, line, expressed); tables/genes.parquet pooled_cpm or atlas genes.csv;
  reference/annotations.parquet, gene_sets.parquet, string_pairs.parquet, paralogues.parquet, sources.json.
- graph: embed/included_cols.npy, gene_unit.npy, genes.parquet (symbol, evidence_flagged_only);
  relations/gene_relations.parquet (col_a, col_b, rank, cos, abs_cos, evidence); tensor/DDL_z.npy; atlas/effects
  DD_z.npy, drugdose.csv, lines.csv; tables/drugdoses.parquet (flags, covariate columns).
- Upstream changes the space must absorb when it is rebuilt:
  - CORE-77 / CORE-78 / CORE-80: drug-dose, line and gene arrays in dd_key, line_key and gene_key order; the space
    keeps that order in every array and writes the key columns (dd_key, line_key, gene_key) beside col / dd / line.
  - CORE-81 and D4: the vehicle drug-dose row (identified by the 'DMSO' prefix rule in common) is present in the
    arrays; the fit and projections take it like any drug-dose; no name test in the space code.
  - CORE-109 / CORE-110: line_measured becomes a flag array and DDL_z keeps values where it was NaN; SPACE-04,
    the context finiteness count (EI-06) and SPACE-69 read finite values, not the flag.
  - CORE-10: stable_seed callers convert to keys.label_free_seed (SPACE-115); CORE-09: marked_names goes with
    SPACE-100.
  - TABLES-05: tables/drug_effects.parquet holds all 70,991,116 (dd, col) pairs: pooled_signatures and
    _gene_level_overrides read it in row groups, not whole (SPACE-20).
  - TABLES-31: flags of record come from flags.py (embed 539, graph 637 stop importing tables.dd_flags_of_record).
  - TABLES-36 / TABLES-37: the line_z calibration in tables/info.json is a flag threshold (SPACE-07).
  - D5: zero-read and low-read tokens are present in every array with the flag 'no reads in the source'
    (SPACE-09, SPACE-68, SPACE-85).
  - brief 3.4: the core writes the uncorrected twins (z_unscaled, DDL_lfc_W0, DD_lfc_W0) that SPACE-25 and
    SPACE-110 project.

## Files the space stages write today (column, dtype)
- embed/ (VERSION 5): gene_vectors.npy, gene_unit.npy (gK x k float32, NaN outside the fit), gene_unit_half1.npy,
  gene_unit_half2.npy (gK x k_h float32), singular_values.npy (k float32), context_vectors.npy (contexts x k float32),
  drugdose_vectors.npy (Dn x k float32), drug_vectors.npy (drugs x k float32, drug-name order),
  line_baseline_vectors.npy, line_response_vectors.npy (L x k float32), gene_row_mean.npy, gene_row_scale.npy (fit
  genes, float32), included_cols.npy (int64); genes.parquet (col, symbol, label, included, n_responsive_contexts,
  vector_norm, represented_fraction, noise_rna, n_sig_drugdoses, n_sig_drugdoses_clean, line_evidence,
  line_evidence_clean, evidence_flagged_only); contexts.parquet (j, dd, line, drug, dose, cell_line_id, cell_name,
  half); drugdoses.parquet (dd, drug, dose, conc, n_sig_genes, flags, active_context, fit_status, half, vector_norm,
  resembles_class, resembles_n, resembles_drugdoses, resembles_note); drugs.parquet (drug, dose, dd, n_sig_genes,
  trusted, flags, moa_fine, targets, alert, salt_form_alert); drug_similarity.parquet (dd int32, drug, dose, rank
  int16, other_dd int32, other_drug, other_dose, cos_pooled float32, cos_contexts float32, n_shared_sig int32,
  same_salt_base bool, other_moa_fine, other_classes, other_flags); components.parquet (component,
  variance_pct_of_space, top_pos_genes, top_neg_genes, top_pos_drugdoses, top_neg_drugdoses, most_sensitive_lines);
  broad_components.csv (fit, component, variance_pct, genes_following, removed, top_pos_drugdoses, top_neg_drugdoses);
  info.json; stamp.
- relations/ (VERSION 5): gene_relations.parquet (39 columns, RI-15), fdr_curve.csv (t, pairs_agree,
  pairs_disagree, fdr), info.json; stamp.
- graph/ (VERSION 7): nodes.parquet (col, symbol, module int64, arm, axis_proj, x, y, xs, ys, degree, xm, ym, xsm, ysm
  float32), edges.parquet (col_a, col_b, cos, sign), modules.parquet (GI-13), module_scores.npy (nm x Dn x L
  float16), module_pooled_z.npy (nm x Dn float32), modules.gmt, info.json; stamp.
- New or changed files from the items (to be fixed in the space FileSpecs): embed/broad_components.npz and the
  *_with_broad twins (SPACE-18), *_unscaled projections (SPACE-25), the full component rankings
  (SPACE-46); relations of_n, rank_tie_group, half_rule_code, min/max_abs_half_cos, z_ba / rank_ba for every row
  (SPACE-53, SPACE-54, SPACE-57, SPACE-59); graph community, side, tie_group, module_line_spread.npy,
  module_*_unscaled.npy, float32 module_scores (SPACE-91, SPACE-93, SPACE-89, SPACE-103, SPACE-110, SPACE-109);
  the xref tables that take the moved columns (area reference-xref).

## Later code that imports the space modules (convert in the same round or keep the names importable)
- validate.py:81 `from .embed import capped` (used at 551, 558, 1981, 2114, 2646): SPACE-45 removes the flag
  argument; validate converts in round 4 or embed keeps a compatible capped until round 6.
- validate.py:1238 `from .relations import expressed_mask, read_sharing_pairs, read_sharing_source`: read_sharing_*
  move to the xref layer (SPACE-74); expressed_mask follows SPACE-69.
- vault.py:136, 139 module-top `from . import graph as GR`, `from . import relations as REL`: reads GR.ARMS_OPPOSITE,
  GR.MIN_MODULE, REL.REPRO_FDR, REL.REPRO_MIN, REL.ONE_HALF, REL.SAME_SIGN, REL.SAME_SIGN_NOTE, REL.NOVEL_FDR,
  REL.NOVEL_COS. SPACE-66 deletes NOVEL_*; SPACE-52 moves the texts to the schema.
- query.py:105 module-top `from .relations import REPRO_FDR, SAME_SIGN, SAME_SIGN_NOTE`; query.py:2612 `from
  .relations import ONE_HALF, REPRO_MIN`; query.py:2617-2630 recomputes the evidence words from gene_unit, the halves
  and fdr_curve.csv (must follow SPACE-57).
- explorer.py:2525 `from . import embed as EMx, graph as GRx, relations as RLx` (COLUMN_DOCS); explorer.py:2641
  `from . import relations as REL` (REPRO_MIN, REPRO_FDR, ONE_HALF, TOP).
- tests/test_relations_rules.py:26-28 (EM.resembles / salt_form_alerts / drug_similarity_table, GR.COVARIATES /
  module_covariates / partner_preservation, RL lineage, read sharing, count_info, pair_alerts, UNITS);
  tests/checks.py:2167 (EM, GR, RL VERSION).
- Brief 3.5 lesson: vault, html_map and query imported direction_view at module top and broke when it changed. A
  module-top import of a removed name (vault.py:136-139, query.py:105) fails at import time for every stage and
  look-up; the space package keeps the old names importable (values unchanged, marked deprecated) until the consumer
  packages land, or converts the consumers in its own round.

## Later code that reads the space files
- embed/gene_unit.npy, gene_unit_half1/2.npy, included_cols.npy: query (look-ups), validate._Space (325-360),
  html_map tour (627), explorer (explorer.py:269-272, 2989-2990: web d/space/u.js, h1.js, h2.js), tests/checks.py
  235-265 (planted sets by name).
- embed/drug_similarity.parquet, drugdoses.parquet, drugs.parquet: vault 4035-4045, query, explorer, html_map 1387
  (resembles_note), tests/checks.py 2128-2135.
- embed/components.parquet: html_map tour axis labels; explorer. embed/broad_components.csv: explorer, checks.
  embed/genes.parquet: vault 1420, validate, explorer, relations, graph.
- relations/gene_relations.parquet: direction.py:1011 (col_a, col_b, cos; comparisons after the rebuild),
  validate:1339 (novel edges: follows SPACE-66), vault, query, html_map, explorer, graph.
- relations/fdr_curve.csv: query, explorer.
- graph/nodes, modules, module_pooled_z, module_scores, modules.gmt: validate 1272-1302 and the module checks (925,
  1235, 2061, 2810, 2876-2877), html_map, explorer, vault, query, export; common.marked_names parses top_plus /
  top_minus (SPACE-100).
- export.py:63 FOLDERS and cli.py:648 HARDLINK_DIRS list embed, relations and graph; cli.py:43-45 STAGE_MODULE and
  common.py:33 STAGES run reference before tables and the space (brief 3.3 moves reference after comparisons, which
  needs SPACE-60, SPACE-63, SPACE-74 and SPACE-27 moved first).
- cli.py:56 RESULT_OPTIONS records only embed's dims, min_active, min_responsive; relations top, graph k_edges and
  resolution, and the new `--relations-top` and `--memory-gb` need entries.

## Ownership summary (generated from the items above)

- Items: 119 (SPACE-01 to SPACE-119).
- By area: space 100, reference-xref 18, harness-docs 1.
- By category: C1 27, C2 20, C3 16, C4 12, C5 3, C6 1, C7 6, C8 13, C9 21.
- By disposition: FIX 26, UNCAP 19, LABEL-FREE 16, NUMBERS-ONLY 11, FLAG 10, XREF 10, KEEP 7, DELETE 4, SCHEMA 4, TWIN
  4, KEEP + SCHEMA 2, TEST 2, FLAG + UNCAP 1, KEEP + FIX 1, NUMBERS-ONLY + SCHEMA 1, OPTION-OFF 1.
- space: SPACE-01, SPACE-02, SPACE-03, SPACE-04, SPACE-05, SPACE-06, SPACE-07, SPACE-08, SPACE-09, SPACE-10, SPACE-11,
  SPACE-12, SPACE-13, SPACE-14, SPACE-15, SPACE-16, SPACE-17, SPACE-18, SPACE-19, SPACE-20, SPACE-21, SPACE-22,
  SPACE-23, SPACE-24, SPACE-25, SPACE-26, SPACE-30, SPACE-31, SPACE-32, SPACE-33, SPACE-34, SPACE-35, SPACE-36,
  SPACE-37, SPACE-40, SPACE-41, SPACE-42, SPACE-44, SPACE-45, SPACE-46, SPACE-47, SPACE-48, SPACE-49, SPACE-50,
  SPACE-51, SPACE-52, SPACE-53, SPACE-54, SPACE-55, SPACE-56, SPACE-57, SPACE-58, SPACE-59, SPACE-66, SPACE-68,
  SPACE-69, SPACE-70, SPACE-71, SPACE-72, SPACE-73, SPACE-77, SPACE-78, SPACE-79, SPACE-80, SPACE-81, SPACE-82,
  SPACE-83, SPACE-84, SPACE-85, SPACE-86, SPACE-87, SPACE-88, SPACE-89, SPACE-90, SPACE-91, SPACE-92, SPACE-93,
  SPACE-94, SPACE-95, SPACE-96, SPACE-97, SPACE-98, SPACE-99, SPACE-100, SPACE-101, SPACE-102, SPACE-103, SPACE-105,
  SPACE-106, SPACE-107, SPACE-108, SPACE-109, SPACE-110, SPACE-111, SPACE-112, SPACE-113, SPACE-114, SPACE-115,
  SPACE-117, SPACE-118.
- reference-xref: SPACE-27, SPACE-28, SPACE-29, SPACE-38, SPACE-39, SPACE-43, SPACE-60, SPACE-61, SPACE-62, SPACE-63,
  SPACE-64, SPACE-65, SPACE-67, SPACE-74, SPACE-75, SPACE-76, SPACE-104, SPACE-116.
- harness-docs: SPACE-119.
