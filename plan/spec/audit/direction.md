# Audit, group 'direction'

Files read completely, line by line, at commit e9ae868 (= e1e107c plus plan/): `tahoemap/direction.py` (5548 lines),
`tahoemap/direction_view.py` (1211) and `docs/direction.md` (955). Line numbers below are those of that commit.
Consumers were read where they import these modules (query.py, vault.py, html_map.py, validate.py, explorer.py,
review/dossier.py, export.py, cli.py, links.py, tests).

Symbols used for sizes: G = gene tokens (~62,713 at real size); gK = gene columns the stage tests (rows of
`atlas/effects/genes.csv` with kind "gene"; today the effects stage keeps only tokens with pooled CPM >= 2 and a
usable symbol, after the core rebuild every token, so gK = G); Dn = drug-dose rows of `drugdose.csv` (drug wells,
~1,131); L = cell lines (50); K = K_DD = 10 drug-doses per gene; P = permutations (200); nG = genotype groups
(gene-level and allele groups, order 100 at real size); nN = expression-null line sets; nC = compounds (distinct
`molecule_key` of the salt names, ~379).

The stage is the "direction" stage: it turns group comparisons, level correlations and drug annotations into
"edges" with a source, a target, a grade (A/B/C), a sign and a sentence. Brief 3.5 replaces `direction.py` and
`direction_view.py` by `comparisons.py` / `comparisons_view.py` (no arrows, signs or grades; genotype and drug-target
comparisons in xref tables). This inventory is therefore also the list of computations the replacement must keep,
twin, move to xref or drop.

# Part 1 - Analysis inventory

Every computation the files perform, in pipeline order. "Outputs" names the file and its columns, or the in-memory
array with shape and dtype when nothing is written. Constants are given with their values and where they are
defined (all in direction.py unless said otherwise).

## AN-01 Inputs and the arrays held - direction.py:855-1030, 1033-1054
- Inputs: `OUT/atlas/effects/genes.csv` (symbol, label, kind, pooled_cpm), `drugdose.csv` (drug, dose, plates,
  wells, flags, targets and Tahoe's moa columns), `lines.csv` (cell_line_id, cell_name, Organ, in_growth_analysis,
  drivers), `line_cpm.npy` and `expr_mask.npy` (lines x columns, sliced `[:, :gK]`), `DD_z.npy`, `DD_lfc.npy`,
  `DD_qup.npy`, `DD_qdn.npy` (Dn x columns, sliced), `DD_A.npy`, `DD_Az.npy` (Dn x L); `OUT/tensor/DDL_z.npy`,
  `DDL_lfc.npy` (gK x Dn x L, read in gene chunks by `_NpyRows`, plain file reads, Fortran order -> SystemExit),
  `tensor/line_measured.npy`; `OUT/tables/drugdoses.parquet` column salt_base; the flags of record
  (`tables.dd_flags_of_record`, fallback drugdose.csv flags); `OUT/relations/gene_relations.parquet` (col_a, col_b,
  cos); the cell-line metadata (META_COLS, direction.py:418-419) from `--data` (globs `cell_line_metadata*.parquet`,
  `metadata/...`, `*/...`) else the files `atlas/file_index.json` lists under "cell_line".
- Computation: gK = number of genes.csv rows with kind == "gene". `c.sym` = symbol, else label. `c.col_of` =
  {SYMBOL.upper(): first col}. measured (L x gK bool) = tensor/line_measured.npy, else expr_mask & line_cpm >=
  AMB_FRAC x pooled_cpm. null = ~measured & line_cpm < AMB_FRAC x pooled_cpm. Zp = DD_z, lfc_p = DD_lfc (float32);
  sig_up = (DD_qup < Q_SIG) & (DD_lfc >= LFC_MIN); sig_dn = (DD_qdn < Q_SIG) & (DD_lfc <= -LFC_MIN). Aab = DD_A,
  Az = DD_Az, both set NaN in lines whose `in_growth_analysis` is not true/1. B = log2(max(line_cpm, 0) + 1)^T
  (gK x L float64, the baseline level). organ = lines.csv Organ, else the metadata's Organ matched by
  Cell_ID_Cellosaur or upper-case cell_name; a line without an organ gets "unknown:{i}" (its own stratum).
  salt = tables/drugdoses.parquet salt_base when its length is Dn, else `tlib.salt_base(drug)`. dd_art =
  `common.has_artifact(flags of record)`. n_wells = drugdose.csv n_wells, else the number of ','-separated wells,
  -1 when unknown. partners = symmetric 0/1 CSR
  (gK x gK) of the relations pairs with col_a != col_b, both < gK.
- Constants: Q_SIG = 0.10 (289), LFC_MIN = log2(1.2) = 0.263 (290), AMB_FRAC = 0.25 (tensor.py).
- Outputs: in memory. Sizes at gK = G = 62,713: Zp and lfc_p float32 Dn x G 284 MB each (DD_qup, DD_qdn another
  284 MB each while loading), sig_up / sig_dn bool 71 MB each, line_cpm and B float64 25 MB each.

## AN-02 Annotation inputs - direction.py:1057-1154
- `_load_mechanisms`: `mechanisms.classes_by_drug(out)`, `drug_classes(out)`, `drug_mechanisms(out)` (reference
  stage files `reference/drug_classes.parquet`, `drug_mechanisms.parquet`; classes from the code constants and
  `tahoemap/data/drug_classes.json`); `cls_src[(drug, class)]` = source text; `ti_dd[d]` = the drug has a class whose
  `class_info(...)["effect"] == "translation"`; `ti_src_by_drug` = "label, source" text.
- `_load_coords`: `reference/annotations.parquet` (col, chrom, start, end, location) per gene col;
  `reference/gene_coords.parquet` (symbol, chrom, start, end) per upper-case symbol (first wins).
- `_load_selectivity`: `tables/drug_line_response.parquet` (dd, line, measured, n_genes, rel_log2, sel_z, selective)
  -> Rsel (Dn x L rel_log2, NaN where not measured), Nsel (n_genes, -1 absent), sel_line (selective & measured),
  Ssel (sel_z); in_growth from lines.csv.
- Every loader catches any exception, logs one line and continues with empty inputs.

## AN-03 Each gene's K drug-doses and its per-line responses - direction.py:1203-1270
- Inputs: Zp, sig_up, sig_dn, DDL_z and DDL_lfc in chunks, measured.
- Computation: az = |nan_to_num(Zp)|^T (gK x Dn); `sel = np.argpartition(-az, k - 1, axis=1)[:, :k]` then a stable
  argsort by -|z|: each gene's k = min(K_DD, Dn) strongest drug-doses by pooled |z|, strongest first. sgn = -1 where
  the pooled z < 0, else +1 (z = 0 and NaN -> +1). sig = sig_up | sig_dn | |Zp| >= Z_SIG; sel_sig = sig at the
  selected. rise_all = sum |z| [sgn > 0] / sum |z| over the selected significant drug-doses (all k when none is).
  Per chunk of genes: Z = DDL_z where measured else NaN, clipped to +-Z_CLIP; Rz[g, k, l] = Z[g, sel[g,k], l] x
  sgn[g,k]; Rl[g, k, l] = DDL_lfc (where measured, not clipped) x sgn. chunk = max(1, min(gK, mem_gb 1e9 /
  (Dn L 4 3))); mem_gb = 1.0 (run default) gives ~1,473 genes at Dn 1,131, L 50.
- Constants: K_DD = 10 (287), Z_CLIP = 10.0 (288), Z_SIG = 3.0 (291).
- Outputs: memory: sel (gK x k int64), sgn, sel_sig, rise_all, Rz, Rl (gK x k x L float32, 125 MB each at G).
  Written only as the `rise_share` of level edges and inside the texts `top_drugdoses` / `drugdoses_all`.

## AN-04 Global-sensitivity reference and correction - direction.py:1225-1238, 1271-1355
- Reference members: per drug-dose d the genes with sig; when more than REF_MAX, the REF_MAX largest |Zp| (stable
  argsort: ties by col); member sign ms = sign of Zp (0 -> +1); refv[member, l] = clipped per-line z x ms.
- REF[(g, k), l] = (sum over the members of d = sel[g,k] of refv - the sum over members that are g or a relations
  partner of g) / n, n = finite members in line l minus the excluded ones; NaN where n < REF_MIN_GENES.
- rbar = nanmean over lines of REF; b = nanmean over lines of Rz[g, k, :]; own = (REF finite in > 0.5 of the lines)
  & rbar >= REF_MEAN_MIN & b finite; adj_kind = 2 (own), else 1 when the line-wide responsiveness (AN-05) is used,
  else 0; 0 where b is not finite. S = REF / rbar (kind 2), wline (kind 1), NaN (kind 0). ADJ = b (S - 1), 0 where S
  is NaN. Ra = Rz - ADJ. R = nanmean over k of Ra (gK x L); R_raw = nanmean over k of Rz; M = measured & any finite
  Rz over k (gK x L bool).
- Constants: REF_MAX = 500 (306), REF_MIN_GENES = 50 (307), REF_MEAN_MIN = 0.5 (308), the 0.5 share of lines
  (literal, 1316).
- Outputs: memory (REF, S, ADJ, Ra float32 gK x k x L; refv float32 up to Dn x 500 x L = 113 MB); info.json
  `global_sensitivity_correction` {drug_specific, line_wide, none, line_wide_from_drugdoses, line_wide_check}.
  adj_kind and S per (gene, drug-dose) are not written.

## AN-05 Line-wide responsiveness - direction.py:1290-1306, 1157-1199
- Per drug-dose with >= REF_LINE_GENES members: md = nanmean over members of refv (per line); mbar = nanmean(md)
  when md is finite in > 0.5 of the lines; kept when mbar >= REF_MEAN_MIN, as the row md / mbar.
- w = nanmedian over the kept rows, divided by its mean; sd = nanstd(w). Compounds = `c.salt` of the kept
  drug-doses, uc = np.unique (sorted names); half = compounds `uc[rng.permutation(uc.size)[:uc.size // 2]]`, rng
  seeded `stable_seed("line-wide", L, n kept)`; r = Pearson correlation across lines of the two halves' nanmedians
  (>= 3 finite lines, nonzero SD).
- Used when n kept >= REF_LINE_DD and compounds >= REF_LINE_COMPOUNDS and (sd < 0.1 or r >= REF_LINE_R).
- Constants: REF_LINE_GENES = 10, REF_LINE_DD = 20, REF_LINE_COMPOUNDS = 20, REF_LINE_R = 0.5 (309-312); sd cut
  0.1 (literal, 1192).
- Outputs: wline (L float32) or None; info.json `global_sensitivity_correction.line_wide_check` {drugdoses,
  compounds, sd, split_half_r, used, why}.

## AN-06 Selectivity input - direction.py:1125-1154, 1358-1386
- From tables/drug_line_response.parquet (AN-02); when it is missing, during AN-03: per (d, l) the count of genes
  with |clipped per-line z| >= the line cut (`tables/info.json` line_z_threshold, else 3.0), then
  `tables.line_selectivity(n_genes, measured)` -> rel_log2, sel_z and `tables.selective_mask(sel_z, n_genes)`.
- Rsel is NaN outside the growth-analysis lines; sel_line = selective & in_growth & finite; sel_dd = drug-doses with
  at least one selective line (the only drug-doses tested for selectivity, AN-16).
- Outputs: memory; info.json `selectivity_input` {from, drugdoses_with_a_selective_line, selective_line_cells}.

## AN-07 Permutation plan - direction.py:1390-1424, 1500-1520, 2176-2201
- A group = altered lines `alt` and intact lines `inn`; idx = lines on either side; lab = 1 on the altered.
- Strata = organs when any line's organ is known and the product over organs of C(n_organ, n_altered_organ)
  (stopped above 1e9) is >= MIN_ARRANGEMENTS; else none. n_arr = that product, or C(|idx|, n_alt).
- `_perm_labels`: P x |idx| labels, within each stratum (strata visited in `np.unique(strata)` order) a random
  permutation per row (argsort of uniform draws); a one-line stratum keeps its label; rows equal to the observed
  labels are redrawn up to 20 times. `_design`: alt / inn indicators L x (1 + P), column 0 observed.
- `_row_arrangements`: per target, the number of distinct label arrangements over the group lines where it is
  usable (within strata), from log-binomials, capped at 1e12.
- Constants: MIN_ARRANGEMENTS = 100 (299), PERMS = 200 (295), PERMS_NULL = 200 (298), redraws 20 (literal).

## AN-08 Two-sample contrast - direction.py:1427-1476
- Per row of V (targets x lines) and per design column: na, ni = usable lines on each side; ma, mi = side means;
  D = mi - ma (intact minus altered); pooled variance sp2 = max(ss / max(nu, 1), VAR_FLOOR x vrow), ss = within-side
  sums of squares, nu = na + ni - 2, vrow = the row's variance over the group's lines; t^2 = D^2 / (sp2 (1/na +
  1/ni)); z^2 = max(nu - 0.5, 0.5) ln(1 + t^2 / max(nu, 1)); z = sign(D) sqrt(z^2) (or z^2 when square). NaN when
  na < 2 or ni < 2 or not finite. Sums are matrix products with the designs (float32).
- Constants: VAR_FLOOR = 0.1 (331); blocks 4096 rows (2048 in the response test).
- Outputs: D of the observed labels (float32), z (targets x (1 + P) float32), na, ni (int32).

## AN-09 Standardisation - direction.py:1479-1490
- Per row: mu, sd = nanmean, nanstd over the P permutation columns; sd <= 1e-9 -> NaN; Tobs = (z_obs - mu) / sd;
  Tp = (z_perm - mu) / sd.

## AN-10 Group record, organ plan and organ enrichment - direction.py:1511-1587, 1493-1497
- `_group_common`: idx, lab, strata (AN-07), n_arr; organs holding lines of both sides (n_alt_mixed, n_inn_mixed);
  organ counts text (`_counts`: by count, ties by organ name); `sign_factor` = {LoF: 1, null: 1, GoF: -1} else 0;
  `col` = col_of[gene.upper()]; tissue = not stratified & organ known & organ-enrichment p < TISSUE_P; alert texts
  ("few lines" when a side < FULL_SIDE, "tissue-confounded ... cannot separate the gene from the tissue", "compared
  across organs", "compared within organs: ...").
- `_organ_enrichment` (only when not stratified): over the group's lines of known organ (>= 4, both sides present),
  chi-square statistic of the organ x side table; Monte Carlo p = (1 + #perm >= obs - 1e-9) / (1 + TISSUE_PERMS)
  with rng seeded `stable_seed("tissue", gid)`; the top organ = argmax of (altered share - intact share), ties by
  organ-name order.
- Constants: TISSUE_P = 0.05 (316), TISSUE_PERMS = 2000 (317), FULL_SIDE = 5 (294).
- Outputs: groups.parquet columns organs_altered, organs_intact, stratified, n_arrangements, n_*_shared_organs,
  organ_enrichment_p, tissue_confounded, alerts.

## AN-11 Genotype records and gene-level groups - direction.py:1590-1627, 1689-1695, 1801-1857
- `_records`: metadata rows with Driver_Gene_Symbol matched to lines by Cell_ID_Cellosaur, else upper-case
  cell_name; record = (Driver_Mech_InferDM if LoF/GoF else "?", Driver_VarType, Driver_ProtEffect_or_CdnaEffect);
  `recorded` = lines with any record. Fallback: lines.csv `drivers` text "GENE(type); ..." (mechanism "?").
- n_driver_genes per line; heavy = n >= HYPERMUT_MIN_GENES.
- For each gene in `sorted(rec)`: inn = recorded lines without a record of the gene (skipped when < MIN_SIDE);
  candidate groups LoF, GoF (>= MIN_SIDE lines each), and "any" (>= MIN_SIDE, not identical to LoF or GoF); gid
  "genotype:{GENE}:{mech}"; desc text; variants = value_counts of variant types; alerts for unknown or mixed
  mechanisms and for missense-heavy LoF groups (HOTSPOTS citation); `deleted` = lines with a Deletion record.
- Constants: MIN_SIDE = 3 (293), HYPERMUT_MIN_GENES = 15 (344), HOTSPOTS (362-366: PIK3CA E542K, E545K, H1047R,
  H1047L, Samuels 2004; TP53 codons R175, G245, R248, R249, R273, R282, Baugh 2018), TRUNCATING (368).
- Outputs: groups.parquet rows of kind "genotype"; info.json `cell_line_genetics`, `lines_with_genetics_record`,
  `heavily_mutated_lines` ({line name: n driver genes}).

## AN-12 Allele groups - direction.py:1630-1798
- `allele_change` parses "p.X123Y"-like changes (`_RX_SUB`); groups per gene by exact change, by codon, by hotspot
  codon set (HOTSPOTS) and amplification ("Gain" records), each with >= MIN_SIDE altered lines; a group whose line
  set equals an already added group is not added (its composition merged into the other's description); fewer than
  MIN_SIDE amplified lines -> a "not testable" text. Intact side = recorded lines without any record of the gene.
- Outputs: groups.parquet rows with `allele`; info.json `groups_tested.genotype_by_allele`,
  `allele_groups_not_testable`.

## AN-13 Co-occurrence, anti-occurrence, heavy lines, target loss - direction.py:1858-1935
- Per pair of groups of different genes: Jaccard of altered sets >= JACCARD_CO -> co-occurs; phi over the lines both
  compare <= -JACCARD_CO with >= 6 lines -> anti-occurs (`seen` keeps the best per gene, sorted by value then gene
  name). x_lost: altered lines where the group's own gene is not measured; alert "(deletion or silencing)" when the
  intact lines keep it in >= 0.5. x_base_diff = baseline log2 difference of the gene itself.
- `_heavy_alerts`: ka = heavily mutated altered lines, ki = heavily mutated intact; ka >= 2 and ka/na >= 2 ki/ni ->
  `heavy_alert` (blocks grade A), text names the lines.
- Constants: JACCARD_CO = 0.5 (315), 6 lines (literal), 0.5 kept share (literal), factor 2 (literal).
- Outputs: groups.parquet cooccurs_with, anti_occurs_with, n_heavily_mutated_altered / _intact,
  x_not_expressed_in_altered, x_baseline_log2_diff, alerts.

## AN-14 Expression-null line sets - direction.py:1938-2021, 1991-1993
- Candidates: gene cols with >= MIN_SIDE null lines and >= MIN_SIDE measured lines. Key = bytes of (null column,
  measured column); genes with the same key share one group (dict in col order); representative x0 = the first
  (lowest col); gid "null:{symbol of x0}"; desc "{name} not expressed (n lines) vs expressed (m)".
- level_ratio = median over the null lines of (mean line_cpm of the set's genes / max(mean pooled_cpm, 1e-9)).
- cooccur = genotype groups whose altered set has Jaccard >= JACCARD_CO with the null lines.
- null_co: other sets with Jaccard >= JACCARD_CO (blocks of 2000 sets, float32 products), ordered by Jaccard desc
  then index; all named when <= NOTE_COABSENT_SETS, else the 3 closest; null_co_n = count.
- `_null_gene_alerts`: other genes of the set ("any of them could be the cause"), recorded deletions of the gene
  (genotype records, Jaccard >= 0.5: "genotype evidence too"), co-occurring genotype groups, overlapping sets,
  level_ratio > 0.15 (literal): "maybe low rather than absent".
- Constants: NOTE_COABSENT_SETS = 10 (409), 0.15 (literal, 2017).
- Outputs: groups.parquet rows of kind "null" (genes_same_lines, overlapping_line_sets, ...); info.json
  `groups_tested.expression_null_*`.

## AN-15 Pseudo-groups (negative controls) - direction.py:2024-2076
- Sizes: the real groups' (n_alt, n_inn) sorted, N_PSEUDO picks at evenly spaced quantiles. rng seeded
  `stable_seed("pseudo", L)`; per pseudo-group 200 random draws of disjoint alt / inn line sets; score =
  max(|phi| to any genotype group / PSEUDO_PHI, |phi| to any null set with >= FULL_SIDE per side / PSEUDO_PHI_NULL);
  the first draw with score < 1, else the smallest score. gid "pseudo:{i}".
- Constants: N_PSEUDO = 60 (333), PSEUDO_PHI = 0.3 (334), PSEUDO_PHI_NULL = 0.5 (335).
- Outputs: groups.parquet rows of kind "pseudo" (max_phi_genotype, max_phi_null); counts in controls.json.

## AN-16 Per-group tests - direction.py:2080-2207
- Labels: `_perm_labels(lab, strata, P, stable_seed(g["gid"]))`.
- response (one-sided): for each target y and each of its k drug-doses, z^2 of the contrast of Ra[y, k, :]
  restricted to M[y] (blocks of RESP_BLOCK genes, THREADS threads); S = sum over k of z^2 per design column; Tobs,
  Tp = standardised S. Also per target: z0 = signed observed z per k; zr = observed z on Rz (uncorrected); dominant
  direction dirn = sign(sum z0 |z0|); opp = share of sum z0^2 against dirn; raw_share = sum zr^2 (with dirn) / sum
  z0^2 (with dirn); rise = share of that evidence from drug-doses where y rises; sh_none / sh_line = share from
  drug-doses with adj_kind 0 / 1; n_carry = drug-doses with z0^2 >= 1.0 (literal); kbest = argmax |z0| with dirn
  (ties: first k). D, na, ni = contrast of R (mean over k); D_raw on R_raw; retained_fraction ret = mean R_raw
  altered / mean R_raw intact where the latter > 0. ok = na >= MIN_SIDE & ni >= MIN_SIDE & finite & dirn != 0.
- baseline (two-sided): contrast z of B over all targets; T standardised.
- sensitivity (two-sided): contrast of Aab rows over the drug-doses of dd_mask (all for genotype groups; the
  variable drug-doses, AN-21, for null sets).
- selectivity (two-sided): contrast of Rsel rows over sel_dd (AN-06).
- n_arr per target (AN-07).
- Constants: RESP_BLOCK = 256 (296), THREADS = 4 (297), MIN_SIDE = 3.
- Outputs: per kind arrays t, T, Tp, D, na, ni, n_arr (+ the response extras), in memory.

## AN-17 Inflation factor and pooled null with a fitted tail - direction.py:2210-2238, 458-505, 555-561
- `_inflation`: lam = max(1, IQR(Tobs) / IQR(Tp subsample of 200,000, seed 17)); 1 with < GC_MIN finite values.
- `_finish` per kind of one genotype or pseudo group: null = `_Null(_subsample(Tp, NULL_MAX, stable_seed(gid, 1)))`;
  p = guarded null.p(T / lam) (AN-18); T replaced by T / lam; lambda stored in the group.
- `_Null.p`: empirical p = (1 + #null >= t) / (1 + n) (|t| when two-sided). When n >= 4 TAIL_N: u = the
  (n - TAIL_N - 1)-th sorted value; excesses > 0 of the TAIL_N largest (>= 50 needed) fit a generalized Pareto with
  loc 0 (`stats.genpareto.fit`); a failed fit or shape < 0 -> exponential (shape 0, scale = mean excess); shape
  capped at 1; where fewer than TAIL_MIN_COUNT null values reach t and t > u: p = min(empirical, max(pu sf(t - u),
  1e-300)), pu = #excesses / (n + 1).
- Constants: GC_MIN = 200 (338), NULL_MAX = 2,000,000 (300), TAIL_N = 250 (301), TAIL_MIN_COUNT = 10 (302).
- Outputs: groups.parquet `inflation` (lambda per kind); info.json `null_tail` {values, tail_from, tail_shape,
  tail_scale} per null kind.

## AN-18 Per-target guard - direction.py:508-552, 2241-2251
- `_guarded`: only targets with p < 2 Q_SIG: own k = #own permutation values >= Tobs (before the lam division;
  tolerance 1e-9 relative), n finite, nd distinct (tolerance 1e-7 relative).
- `_guard_p`: own p = (1 + k) / (1 + n); contra = binom.sf(k - 1, n, p_pooled) < OWN_ALPHA; few = nd < DISTINCT_MIN n
  or 0 < n_arr < FEW_ARRANGEMENTS; when (contra or few) and own p > pooled p, p = own p; when few, p >= 1 / n_arr.
- Constants: OWN_ALPHA = 0.01 (303), DISTINCT_MIN = 0.5 (304), FEW_ARRANGEMENTS = 1000 (305).
- Outputs: p (the pooled p is overwritten), own_used (memory only).

## AN-19 Candidates, BH families and the written cut - direction.py:425-455, 2578-2583, 3813-3841, 3965-4003
- `_bh(p, m)`: Benjamini-Hochberg with family size m (stable argsort, cumulative minimum from the top, capped at 1);
  `_bh_cut`: largest p with q < Q_SIG.
- `_trim`: m = number of finite p; keep only p < Q_SIG ("no other can reach q < Q_SIG").
- Genotype: q per kind over every genotype group (one family, m = sum of m); q_group = BH within the group.
- `_hits`: rows written where q_group < Q_SIG (genotype; "within the group") else q < Q_SIG; `_table_check`: an
  edge with q >= Q_SIG over the table but q_group < Q_SIG is written with grade C and an alert.
- Outputs: edges.parquet q, q_group; info.json `tests.genotype`, `genotype_p_cut`.

## AN-20 Pseudo-group counts, false rates and expected false shares - direction.py:4004-4024, 4365-4418, 3844-3874
- Pseudo-groups are tested like genotype groups (AN-16/17); per pseudo-group and kind: ng = q_group < Q_SIG within
  the group, nr = those also at the real family's p cut; pseudo_group_rate[kind] = mean ng.
- `_false_rates`: per kind and group size bin the pseudo-groups' mean edge counts; `_false_shares`: per real group
  and kind expected = rate x tests / n written; false_share_upper from `_poisson_upper(k) = chi2.ppf(0.95,
  2(k + 1)) / 2`; `_pct_alert`: share >= FALSE_SHARE_ALERT (on the printed, rounded percentage) -> alert, grade A ->
  B.
- Constants: FALSE_SHARE_ALERT = 0.2 (343).
- Outputs: edges.parquet expected_false_group, group_edges, false_share, false_share_upper; controls.json negative.

## AN-21 Null sets: variable drug-doses, partners, families - direction.py:3280-3285, 4048-4147
- `_variable_dd`: per drug-dose n = finite Az lines (>= 2 MIN_SIDE = 6), chi = sum Az^2, p = chi2.sf(chi, n);
  variable = p < VAR_P.
- Per null set: targets = relations partners of its genes minus the set's genes; kinds = all four when the set is
  stratified or not tissue-confounded, else only sensitivity and selectivity (`partners_withheld`); test with
  PERMS_NULL and dd_mask = variable drug-doses; pooled null per kind over all sets (each set's Tp subsampled to
  max(500, NULL_MAX // nN) with seed `stable_seed(gid, kind)`); own counts for every target (distinct values
  counted only where |T| > 1); p guarded (AN-18) without the 2 Q_SIG restriction of `_guarded`.
- BH per kind separately for stratified and across-organ sets (`_family_q`); rows per gene of the set; response /
  baseline only for that gene's own partners; coab = Jaccard(target absent lines, set lines) >= JACCARD_CO.
- Constants: VAR_P = 0.05 (332), PERMS_NULL = 200.
- Outputs: edges rows of null_* kinds; info.json `variable_drugdoses`, `tests.expression_null`
  ({kind}_{within|across}_organs), `groups_tested.expression_null_line_sets_not_tested_partners`.

## AN-22 Null controls and the nonspecific share - direction.py:4487-4653
- `_null_controls`: rng `stable_seed("null-controls", gK, L)`; null sets binned by overlap count null_co_n (bins
  NULL_BINS); NULL_CONTROL_SETS sets drawn evenly over bins (40 per bin); per set NULL_CONTROL_GENES random
  non-partner genes matched to the partners' pooled-CPM deciles (log10), measured in >= 3 lines on each side
  (literal); tested like partners; rates of q < Q_SIG per bin. Then N_PSEUDO_NULL random line sets (|phi| < 0.5 to
  real null sets, 200 draws) tested for sensitivity and selectivity.
- `_nonspecific`: per null edge, expected = bin rate x tests; nonspecific_share = expected / written.
- Constants: NULL_CONTROL_SETS = 200 (355), NULL_CONTROL_GENES = 300 (356), N_PSEUDO_NULL = 60 (357), NULL_BINS =
  (10, 50, 200, 600) (358).
- Outputs: edges.parquet programme_sets, nonspecific_share; controls.json null controls; info.json
  `null_controls_minutes`.

## AN-23 Response rows - direction.py:2255-2365, 2426-2470, 2607-2734
- Per hit target y: sign = dirn x sign_factor (0 for "any" groups and for programmes, `_programme(g) >
  NOTE_COABSENT_SETS`); target == source gene skipped (2618); `_response_dd`: per k the contrast intact - altered of
  Rz, fold fi / fa = 2^(sgn x mean lfc) per side; `_top_dd_response`: TOP_DD drug-doses by contribution, reordered
  for mixed and main direction; `_response_all`: every drug-dose with its flags text, art_share (share of evidence
  from drug-doses with has_artifact flags, float32), ti_share (share from translation-inhibitor drug-doses);
  `_ref_ratio`: ratio of corrected to raw mean; `_correction_alerts`: alerts when ref ratio < 0.8 or > 1.25
  (literals), sh_line >= 0.5 (literal), blocks grade A when raw_share < RAW_SHARE_MIN or sh_none >= UNCHECKED_MAX;
  measured counts alert (NOTE_MEASURED_FRAC), MEASURED_A blocks A; baseline difference >= BASE_LOW alert; opposite
  share >= MIXED alert, >= BOTH_WAYS_A blocks A; reading "{lines} respond less/more ...", "X activity
  strengthens/weakens ...", "may ...".
- Constants: TOP_DD = 3 (336), MIXED = 0.25 (337), RAW_SHARE_MIN = 0.25 (313), UNCHECKED_MAX = 0.5 (314),
  BASE_LOW = 1.0 (318), BOTH_WAYS_A = 0.5 (341), MEASURED_A = 0.5 (342), NOTE_MEASURED_FRAC = 0.75 (402),
  NOTE_ART_SHARE = 0.5 (404), NOTE_TI_SHARE = 0.5 (360).
- Outputs: edges.parquet columns contrast (= D), D_raw, retained_fraction, raw_share, rise_share, top_drugdoses,
  drugdoses_all, art_share, ti_share, sign, grade, reading, alerts.

## AN-24 Baseline rows - direction.py:2497-2503, 2506-2513, 2737-2829
- sign = sign(D) x sign_factor; baseline_log2_diff = D; `_absence`: target not expressed in k of n lines per side;
  grade A blocked when the target is absent from more than BASE_ABSENT_A of a side's lines; co-absence (target
  absent from >= 0.5 of the altered lines): with coordinates within CODELETION_BP of the source on one chromosome
  -> grade C and "a shared deletion can explain it"; `_known_target` (P53_TARGETS / NRF2_TARGETS) adds a text.
- Constants: BASE_ABSENT_A = 0.25 (347), CODELETION_BP = 1,000,000 (351), NOTE_NOT_EXPRESSED_FRAC = 0.25 (411).
- Outputs: edges.parquet rows of genotype_baseline / null_baseline.

## AN-25 Sensitivity rows - direction.py:2832-2880
- Per hit drug-dose d: target "cells under {drug dose}", target_dd = d, contrast = D of Aab, mean Aab per side; an
  alert when the drug-dose's flags include 'unreliable plate only', 'position not correctable' or 'wells disagree'
  ("less trustworthy"); reading "X ... protects the cells / makes the cells more sensitive".
- Outputs: edges.parquet rows of genotype_sensitivity / null_sensitivity.

## AN-26 Selectivity rows - direction.py:2883-2979
- Per hit drug-dose d: the other doses of the same compound (`_sel_doses`: same c.salt, sorted by concentration)
  with their q ("also at"), doses_supporting, n_doses_supporting; median n_genes per side (Nsel); one dose only ->
  grade A blocked; reading "lines ... respond more/less strongly to ...".
- Outputs: edges.parquet rows of genotype_selectivity / null_selectivity (target "response to {drug dose}").

## AN-27 Grades, signs, readings and reason tiers - direction.py:684-822, 2368-2529, 2586-2598, 4754-4792
- `_grade_genotype`: A when q < Q_A, both sides >= FULL_SIDE and no block; B when q < Q_SIG; C otherwise;
  `_grade_null`: B or C; level, level_sensitivity: C; drug_target: B (C for trap classes).
- Readings and verbs: `_sides`, `_actor`, `_activity_words`, `_may`, `_rise_word`, `_mixed_alert`, `_changed_note`,
  `_blocked_note`, `_programme_alert`.
- Tiers: every reason text is classified by regular expressions on its own wording (`reason_tier`, `_RX_*`,
  709-788) into alerts / notes / caveats / support, with NOTE_* thresholds deciding alert vs note; `tier_columns`
  writes alerts, notes, caveats, support, alerts_all and n_alerts, n_notes, n_caveats, n_support.
- Outputs: edges.parquet grade, sign, reading, the tier columns; groups.parquet alerts, notes, alerts_all.

## AN-28 Level covariates, residuals and correlations - direction.py:3000-3060, 3145-3171
- `_covariates`: intercept; one indicator per organ with 2 <= lines < L (value_counts order); the top LEVEL_PCS
  principal components of B standardised over genes measured in every line (>= 10 such genes, else all genes).
- `_residualise`: per row, least squares on the covariates over its usable lines (NaN with < 3 lines).
- `_level_prep`: Xres = residuals of B over measured lines (genes with >= LEVEL_MIN_LINES), Yres = residuals of R
  over M. `_pair_corr`: masked correlations of (Xres[x], Yres[y]) in blocks of 50,000 pairs, dof = n - k_cov - 1
  (>= 3); `_r_to_t` with r clipped to +-0.999999.
- Constants: LEVEL_PCS = 3 (320), LEVEL_MIN_LINES = 8 (319).
- Outputs: info.json `level_covariates` (names).

## AN-29 Level calibration - direction.py:3063-3142
- `_fl_null`: Freedman-Lane permutations (residuals of the reduced model permuted, `_fl_permute`) for
  LEVEL_NULL_PAIRS random pairs x LEVEL_NULL_PERMS permutations; `_t_calibration`: with >= 1000 null values, lam =
  max(1, 99th percentile of |z| / 2.5758), else 1; `_t_pvalue`: z of the t (dof) divided by lam when lam > 1, p
  floored at 1e-300.
- Constants: LEVEL_NULL_PAIRS = 2000 (321), LEVEL_NULL_PERMS = 100 (322).
- Outputs: info.json `level_calibration`.

## AN-30 Level direction - direction.py:3174-3229
- For a written pair: r_f = corr(level x, response y), r_r = corr(level y, response x); bootstrap over lines
  (LEVEL_DIR_BOOT) of the two directions' error correlation (kappa); a selection-aware null: for each common
  strength in LEVEL_DIR_GRID, LEVEL_DIR_DRAWS truncated-normal draws (`_trunc_draws`) conditioned on the forward
  correlation passing the cut (`_r_cut`); p_direction = max over the grid of P(|r_f| - |r_r| >= observed); seed
  `stable_seed("level-dir", xi, yi)`. direction_clear = |r| > |r_reverse| and p_direction < LEVEL_DIR_P.
- Constants: LEVEL_DIR_BOOT = 1000 (326), LEVEL_DIR_DRAWS = 2000 (327), LEVEL_DIR_GRID = linspace(0, 0.95, 20)
  (328), LEVEL_DIR_P = 0.05 (329).
- Outputs: edges.parquet r, r_reverse, p_direction, direction_clear.

## AN-31 Level tests - direction.py:3232-3277, 4155-4192
- Pairs: every relations pair in both orientations (unique); t, p (calibrated), q = BH over all pairs; written when
  q < Q_SIG with the direction test; a permuted-level control (seed `stable_seed("level-ctrl", seed)`) counts edges.
- Rows: kind level, grade C, sign = sign(r), contrast = r, alerts TISSUE_ALERT, PRECISION_ALERT, mixed, direction
  unclear; reading "lines with more X (lineage-adjusted) show a stronger/weaker Y drug response".
- Outputs: edges rows; info.json `tests.level_pairs`; gene_tests rows.

## AN-32 Level sensitivity - direction.py:3288-3394, 4195-4225
- Ar = residualised Aab over the variable drug-doses; per gene with >= LEVEL_MIN_LINES: correlation of Xres[x] with
  Ar[d] for every variable d (`_corr_genes_dd`, blocks of LEVEL_BLOCK drug-doses); calibration from
  LEVEL_SENS_NULL_GENES random genes x LEVEL_SENS_NULL_DD drug-doses x LEVEL_SENS_NULL_PERMS permutations; only p <
  Q_SIG kept; q over all tests (m = all), q_group per drug-dose; written when q_group < Q_SIG; permuted-level control.
- Rows: kind level_sensitivity, grade C, target "cells under {dd}", note "(X is a listed target of the drug)" when
  the symbol is in Tahoe's targets of the drug.
- Constants: LEVEL_SENS_NULL_GENES = 400 (323), LEVEL_SENS_NULL_PERMS = 50 (324), LEVEL_SENS_NULL_DD = 50 (325),
  LEVEL_BLOCK = 64 (330).
- Outputs: edges rows; info.json `tests.level_sensitivity`.

## AN-33 Drug-target memberships and classes - direction.py:831-851, 3402-3547
- `_compounds`: compound = `molecule_key(c.salt[d])` (casefold, salt words removed), order of first appearance.
- `_memberships`: per compound and target symbol: Tahoe's `targets` (split on ',', ';', '|') with the action from
  `_moa_class` of moa_broad (inhibitor/antagonist/blocker -> inhibitor; activator/agonist/inducer -> activator),
  and ChEMBL mechanisms (target types CHEMBL_MEMBER_TYPES, action via `MX.action_direction`); disagreements as
  alerts.
- `_class_key`: (target, key) where key = the action, or a trap class (`MX.trap_class`, TRAP_NAMES / TRAP_CAUSE)
  or DESTAB_CLASS from the drug classes; `_class_effects`: 'dna' / 'translation' effects of the classes.
- Constants: CHEMBL_MEMBER_TYPES (385), TRAP_NAMES (370-372), TRAP_CAUSE (373-380), DESTAB_CLASS (381), DT_BH_ALL =
  False (3402), DT_DEDUP = False (3403).

## AN-34 Drug-target top-j test - direction.py:3550-3667
- E[dir][k, g] = compound k's largest pooled z (up) or -z (down) over its drug-doses; M = rankdata(-E, "max") over
  compounds (how many compounds move g at least as strongly); per class (target, key) with N >= 2 compounds and per
  direction: kk = class compounds significant that way; p = NaN where fewer than 2 compounds of the screen are
  significant that way; for kk >= 2: `topj_p`: for j = 2..kk, m_j = the j-th smallest M among the significant
  class compounds (nC + 1 for the others), p_j = hypergeom.sf(j - 1, nC, m_j, N); p = min(1, (N - 1) min_j p_j).
  BH over every finite p of every class and direction; hits q < Q_SIG & kk >= 2; a target whose symbol equals the
  class target is skipped.
- Outputs: info.json `tests.drug_target`, `drug_target_classes`.

## AN-35 Drug-target rows - direction.py:3670-3796
- Per hit: supporting compounds (class compounds significant that way) sorted by (M, position); contrast = median
  over the top j* supporting compounds of their largest (up) or smallest (down) pooled lfc; background_rate =
  K[dir][y] / nC; n_top = j*, m_top = m_j*; class_size = N; share_supporting; sign from the key (inhibitor or
  DESTAB_CLASS: -1 up, +1 down; activator: +1 up, -1 down; else 0); trap classes grade C; top drug-dose per
  supporting compound (argmax |z|, ties first); flagged share (has_artifact); reading "compounds annotated to inhibit
  X raise Y (X activity may lower it)" etc.; alerts DRUG_ALERT, shared targets, unclear actions, trap texts,
  DNA-damage class effects, "j == 2: shared chemistry".
- Outputs: edges.parquet drug_target rows (n_compounds, n_supporting, background_rate, compounds,
  compounds_supporting, drug_effect, mechanism_class, mechanism_source, compounds_source, n_top, m_top, class_size,
  share_supporting).

## AN-36 Same locus - direction.py:4421-4484
- For genotype / null response and baseline rows: source and target coordinates (`_coord`: by col, else by symbol
  in gene_coords); distance_bp = gap on one chromosome; same_locus = gap <= SAME_LOCUS_BP -> sign 0, grade C, reading
  changed, LOCUS_ENRICHMENT text.
- Outputs: edges.parquet distance_bp, same_locus; info.json `same_locus_check`.

## AN-37 Test ids - direction.py:4656-4701
- test_id = `groupby([...], sort=False).ngroup()` over kind, group text, compounds text, target, target_dd and
  repr(p); n_same_test = rows per id; names in notes sorted by `_natural_key`.
- Outputs: edges.parquet test_id, n_same_test; info.json `tests_written_by_kind`.

## AN-38 Selectivity table - direction.py:4704-4751
- Per drug-dose: selective lines (every one), selectivity = 3rd-largest sel_z, tested flag, organs enriched among
  the selective lines (one-sided Fisher per organ, listed when p < 0.05, literal), groups with a selectivity edge.
- Outputs: selectivity.parquet (dd, drug, dose, n_selective_lines, selective_lines, selectivity, tested,
  organs_enriched, n_groups, groups).

## AN-39 Gene tests - direction.py:3877-3962
- Per gene col, kind and role (source / target): n_tests, n_edges, n_edges_ab (grade A or B), family_tests; sorted
  by col, kind order, role, symbol.
- Outputs: gene_tests.parquet (col, symbol, kind, role, n_tests, n_edges, n_edges_ab, family_tests).

## AN-40 Controls - direction.py:4824-5038
- Positive: TP53 and KEAP1 genotype groups (by name) against P53_TARGETS / NRF2_TARGETS: ranks, recovered, "right
  sign" / "wrong sign", median rank of the targets among all; KRAS G12C lines against Adagrasib (drug name contains
  "ADAGRASIB"); DNA-damage drug-doses (`_dna_damage_dd`: DNA_DAMAGE_TARGETS and TOP1/TOP2/dna classes).
- Negative: pseudo-group counts (pseudo_at_or_above_real), expected false edges per kind with Poisson upper bounds;
  null controls; level and level_sensitivity permuted controls.
- Outputs: controls.json; info.json false_positive_rate, expected_false_edges.

## AN-41 Output files, order and schema - direction.py:2532-2575, 4241-4345, 4795-4821, 5042-5256
- edges.parquet: `_base_row` columns (61 + tier columns), INT_COLS int32, F32_COLS float32, n_same_test int16,
  direction_clear boolean; sorted by kind order, grade, q, -|contrast|, p, source, target (stable).
- groups.parquet (`_group_row`): group_id, kind, gene, gene_col, mechanism, allele, description, n_altered,
  n_intact, altered_lines, intact_lines (names), organs, stratified, n_arrangements, organ_enrichment_p,
  tissue_confounded, cooccurs_with, anti_occurs_with, heavy counts, variants, x_not_expressed_in_altered,
  x_baseline_log2_diff, genes_same_lines, overlapping_line_sets, max_phi_*, alerts, notes, alerts_all, inflation,
  note, n_edges_* per kind.
- selectivity.parquet, gene_tests.parquet, controls.json, info.json (keys listed in AN-01..40 plus version, genes,
  drugdoses, lines, k_drugdoses, chunk, permutations, minutes, peak_rss_mb, peak_rss_how), README.md.
- EDGE_DOCS, GROUP_DOCS, SELECTIVITY_DOCS, GENE_TESTS_DOCS: column descriptions (README; imported by explorer.py).

## AN-42 README and rule texts - direction.py:5259-5530
- `readme`: header "# direction/ - probable direction between genes", counts by kind and grade, controls, the
  tier rules (`tier_rules_lines`), the grade rules (`grade_lines`, with named-gene examples), the sign rules
  (`sign_lines`), column docs; returns the undocumented columns (logged as a warning).

## AN-43 Stage entry, threads, memory meter - direction.py:3800-3810, 5533-5545, 564-585, 608-681, 824-828
- `run(out, data=None, chunk=None, mem_gb=1.0, perms=PERMS, k=K_DD, n_pseudo=N_PSEUDO)`; cli.py passes only data.
  `main` has `--mem-gb` (default 1.0), `--chunk`, `--perms`, `--k`, `--pseudo`.
- `_parallel`: a thread pool of THREADS over blocks; each block writes its own slice (deterministic).
- `_PeakMeter`: writes "5" to /proc/self/clear_refs, samples RSS with psutil every 0.2 s; `_peak_rss_mb` fallback.
- `_write_text`: tmp file + `common.replace_file`. `stamp_stage("direction", VERSION)`.

## AN-44 direction_view: loading, collapse, merge - direction_view.py:737-989
- `load(out)`: cached per `os.path.abspath(out)` while edges.parquet (mtime_ns, size) is unchanged.
- `Direction.__init__`: reads edges.parquet (adds edge_id = row number), derives `compounds` and `drug_effect`
  ("lowers" when the reading contains " lowers ") for older tables, `_ensure_tiers` for older tables, has_alert,
  has_note; edges in `order`; groups.parquet, controls.json, info.json; `_drugdoses` (atlas/effects/drugdose.csv,
  regex fallback on target text); `_collapse`.
- `_collapse`: drug_target and null rows with the same test_id (older tables: the same kind, target, group,
  compounds, mechanism, effect, sign, counts and p) become one display row; its members sorted by `_natural(source)`;
  the first carries every source (`_merged`: alerts union, reading text replaced, "any of them could be the
  cause"); then `order`, order column, effect = |contrast|.

## AN-45 direction_view: order and cap - direction_view.py:82, 708-733
- `order`: stable mergesort by grade (A, B, C), q, -|contrast|, p, kind order, source text, target text.
- `cap(rows, n)`: `common.cap_keep(alert, n)`: the n first rows and also the first n rows without an alert beyond
  them; returns (shown, how many more, how many of those carry an alert).

## AN-46 direction_view: texts - direction_view.py:1-705
- Constants: KINDS, GRADES, ORDER text, SENSITIVITY, SELECTIVITY, RESPONSE, DRUGDOSE_TARGETS, MIXED = 0.25 (copy of
  direction.MIXED), TIERS, KIND_CAVEATS (copies), TIER_WORDS, CAVEAT_SHORT, CAVEAT, CAVEAT_LINES, GRADE_WORDS,
  GRADE_SHORT, KIND_SHORT, KIND_WORDS, MECH_WORDS, `_SHORT` (regex -> short label), SIGN_RESPONSE_NOTE, TRAP_WORDS,
  CONTROLS_CAVEAT.
- Functions: fmt_q (0 -> Q_ZERO "< 1e-45"; < 1e-3 as "%.0e"; else 3 decimals), arrow ("→" or "->"), source_text
  ("(+k more)"), edge_arrow, sign_word, sign_text (verbs by kind and sign; `_prog(row) > 10` literal), kind_text
  (regex parse of the group text), grade_legend, caveat_lines, reason splitters, caveat_header, `_short_label` (45
  characters + "..."), alert_short / long, notes, support, texts, q_text (0.10 literal), edge_line,
  expected_text, more_text, counts_text (grade counts).

## AN-47 direction_view: index and look-ups - direction_view.py:992-1211
- `_index`: positions by upper-case symbol and by col for sources and targets; drug keys (`_drug_keys`: name and
  `tlib.salt_base(name)`, upper-case); look-ups upstream, downstream, cells, for_drugdose, sensitivity,
  drug_targets, for_drug, gene_counts, members, group (matched by description text), control_alerts (by 'TP53' /
  'KEAP1' text), counts (by grade); `_ensure_tiers` (older tables); `_union`.

## AN-48 docs/direction.md - documentation of the above
- 1-28 intro; 30-69 running (stage order, reads, time, memory at 16,643 genes); 71-137 surfaces (order, cap,
  vault 12/15, map 8, map arrow styles, look-ups); 139-240 reading an arrow; 242-487 the kinds; 489-694 version 5
  and 6 rule changes with real-data examples; 696-713 grades; 715-808 tiers; 810-826 q families; 828-921 controls
  and synthetic results; 923-955 files.

# Part 2 - Items

One item per place that conflicts with the user's requests (brief section 1), the decisions D1-D5 or the rules
A1-A6, plus KEEP items where a rule is touched but the code is already objective. Each item: what the code does (key
line quoted), the rule, the proposed disposition and the owning area. Areas: comparisons (the replacement numeric
stage, comparisons.py), comparisons-view code belongs to surfaces, the genotype part of xref and the controls to
validate-genotype, drug annotations / ChEMBL / coordinates to reference-xref.

## direction.py - module text, constants, imports

### DIRECTION-01 — C1 — tahoemap/direction.py:1-255
- Code: the module docstring: "probable DIRECTION between genes (which one acts upstream of the other)", "directed
  edges SOURCE -> TARGET", "an evidence grade (A, B or C) and its alerts in plain words", "natural knockouts", the
  poison classes, the tiers of alerts.
- Rule: A5 (no "probable", no arrows, grades or mechanism words), brief 3.5.
- Disposition: NUMBERS-ONLY - comparisons.py's docstring defines each statistic (contrast, permutation null, BH
  family, correlation) and its inputs; no reading of causes. Area: comparisons.

### DIRECTION-02 — C1 — tahoemap/direction.py:278-283, 340, 346-354, 732, 2484-2494
- Code: `VERSION = 6` with a history comment; `CHANGED = "rule changed in direction version {v}"`; `_changed_note`,
  `_blocked_note` write "this arrow had sign +1 and grade B ... now sign 0 and grade C" notes into edge reasons;
  BASE_ABSENT_A / CODELETION_BP comments cite TP53 -> GRIN2C, ACTA2, EDA2R results of an earlier run.
- Rule: A5 (version-history prose and verdicts in outputs), A1 (rules chosen from named results).
- Disposition: DELETE - no version notes in rows; the stage version lives in the stamp and info.json only. Area:
  comparisons.

### DIRECTION-03 — C7 — tahoemap/direction.py:272-276
- Code: `from . import mechanisms as MX`; `from .common import ... has_artifact, ... stable_seed`;
  `from .mechanisms import SALT_WORDS, molecule_key`. The numeric stage imports the annotation module (which reads
  reference outputs) and the flag selector.
- Rule: A2, brief 3.3 (numeric stages never read reference or xref outputs), A3.
- Disposition: SCHEMA - comparisons.py imports common, keys, schema and flags (flag columns only); mechanisms is
  imported only by the xref parts; `xref_registry.check_numeric_tree` lists comparisons as numeric. Area: comparisons.

### DIRECTION-04 — C1 — tahoemap/direction.py:388-401, 420-421
- Code: `TISSUE_ALERT = "from natural expression differences between lines; tissue and other differences can mimic
  it"`, `DRUG_ALERT = "drugs can act on other proteins too"`, `PRECISION_ALERT`, `KIND_CAVEATS`, `MECH_WORDS
  {"LoF": "loss of function", ..., "null": "not expressed"}`.
- Rule: A5.
- Disposition: DELETE - kinds are named by their statistic ("group contrast of responses", "level-response
  correlation"); caveats, if any, are registry templates of numbers. Area: comparisons.

### DIRECTION-05 — C6 — tahoemap/direction.py:412-417, 2506-2513, 4824-4839
- Code: `P53_TARGETS` (40 symbols), `NRF2_TARGETS` (20), `DNA_DAMAGE_TARGETS = {"TOP1", "TOP2A", ...}` written in the
  code without a cited source; used by `_known_target` (baseline alerts "a p53 target"), `_controls` and
  `_dna_damage_dd` (with the drug classes' TOP1/TOP2/dna effects).
- Rule: brief 3.6 (compiled lists off by default; published lists are xref matched by symbol), A2, A1.
- Disposition: OPTION-OFF - moved to `tahoemap/data/` as suite lists, read only with `--with-suite-lists` by the
  validate / genotype xref part; no use in comparisons. Area: validate-genotype.

### DIRECTION-06 — C7 — tahoemap/direction.py:362-368, 1674-1686, 1727-1732
- Code: `HOTSPOTS = {"PIK3CA": {... "source": "Samuels Y et al. 2004 ..."}, "TP53": {"missense_codons": ["R175",
  ...], ...}}`, `TRUNCATING = ("Frameshift", "Stopgain", ...)`; hotspot allele groups and the missense alert.
- Rule: A2, D2 (genotype comparisons in a separate xref table).
- Disposition: XREF - published hotspot lists with their citation in the genotype xref part (a data file with
  source column), matched by symbol and change; listed as a name rule in the registry. Area: validate-genotype.

### DIRECTION-07 — C6 — tahoemap/direction.py:370-381, 3509-3547
- Code: `TRAP_NAMES`, `TRAP_CAUSE`, `DESTAB_CLASS = "inhibitor (microtubule destabiliser)"`; `_class_key` reads
  `MX.trap_class` of the drug classes (code constants and `tahoemap/data/drug_classes.json`); a trap class gets its
  own drug-target test family, sign 0, grade C and the reading "an effect of the DNA damage they cause, not of less X
  activity".
- Rule: brief 3.6 (drug_classes.json is a compiled list: off by default, xref only), A2, A5.
- Disposition: OPTION-OFF - class membership is a suite list column of the drug-target xref table with
  `--with-suite-lists`; it never splits a test family or changes a value. Area: reference-xref.

### DIRECTION-08 — C7 — tahoemap/direction.py:385-386
- Code: `CHEMBL_MEMBER_TYPES = ("SINGLE PROTEIN", "PROTEIN FAMILY", "CHIMERIC PROTEIN")`; `ADAGRASIB_REF = "Hallin J
  et al. 2020 ..."`.
- Rule: A2.
- Disposition: XREF - ChEMBL filtering rules and literature references belong to the crossref and validate parts.
  Area: reference-xref.

### DIRECTION-09 — C4 — tahoemap/direction.py:402-411, 360
- Code: `NOTE_MEASURED_FRAC = 0.75`, `NOTE_ART_SHARE = 0.5`, `NOTE_WITHIN_ORGAN_FRAC = 0.5`, `NOTE_COABSENT_SETS =
  10`, `NOTE_NOT_EXPRESSED_FRAC = 0.25`, `NOTE_TI_SHARE = 0.5`: thresholds that decide whether a reason is an
  "alert" (counted in n_alerts, used by the cap rule) or a "note". NOTE_COABSENT_SETS also sets sign 0 and grade C
  (`_programme`, 2614) and decides how many overlapping sets are named (1984).
- Rule: A3 (flag thresholds only inside flag functions; no value, row or order depends on them).
- Disposition: FLAG - each becomes a registry threshold of a flag id; the quantities (measured counts, art share,
  overlap counts) are value columns. Area: comparisons.

## direction.py - inputs

### DIRECTION-10 — C2 — tahoemap/direction.py:922-925
- Code: `gK = int((genes["kind"] == "gene").sum())` and every array sliced `[:, :gK]`: module columns and every token
  the effects stage did not keep as a gene column are never compared.
- Rule: D5 (every layer, every token), A4.
- Disposition: UNCAP - comparisons runs over all G tokens (zero-read tokens flagged, not dropped) once the core keeps
  every token; module columns are compared too or listed as not compared with the reason. Area: comparisons.

### DIRECTION-11 — C3 — tahoemap/direction.py:926-933
- Code: `c.sym = np.where(sym == "", lab, sym)`; `for i, s in enumerate(c.sym): c.col_of.setdefault(str(s).upper(),
  i)`: the first column of a symbol wins; col_of decides a group's own gene column (`_group_common`), the drug
  target self-skip and the controls.
- Rule: A1, A6 (no label decides a number or an order).
- Disposition: LABEL-FREE - comparisons keys genes by col / gene_key; symbol joins happen only in xref and return
  every col of a symbol. Area: comparisons.

### DIRECTION-12 — C3 — tahoemap/direction.py:942-951
- Code: `c.salt = salt if salt is not None else np.array([T.salt_base(d) for d in c.drug], dtype=object)`; the
  compound identity from drug-name text decides the line-wide split halves (1182-1188), REF_LINE_COMPOUNDS, the
  doses of one compound in selectivity rows (`_sel_doses`, 2889-2902).
- Rule: A1 (no name pattern influences a number).
- Disposition: LABEL-FREE - compounds come from the design (drug index of dd_key); merging salt forms by name is an
  xref name rule. Area: comparisons.

### DIRECTION-13 — C9 — tahoemap/direction.py:945-951
- Code: `except Exception: salt = None` with no log; the fallback `tlib.salt_base` may differ from the tables
  stage's salt_base.
- Rule: hazard: silent failure.
- Disposition: FIX - read inputs through one reader that fails loudly or records the fallback in info.json
  (`inputs_used`). Area: comparisons.

### DIRECTION-14 — C7 — tahoemap/direction.py:956-973
- Code: organ from lines.csv `Organ`, else the metadata's Organ joined by `Cell_ID_Cellosaur` or
  `str(c.line_name[i]).strip().upper()`; lines without an organ become `"unknown:{i}"`.
- Rule: A2 (organ is an annotation of a line, not the design), A1 (join by name).
- Disposition: XREF - the organ of a line is read by the genotype / line xref part, with the name join listed as a
  name rule; comparisons never reads it. Area: validate-genotype.

### DIRECTION-15 — C1 — tahoemap/direction.py:983-989, 420-421, 1952-1953
- Code: `c.null = ~c.measured & (lc < AMB_FRAC * c.pooled_cpm[None, :])  # lines x genes: reads ambient only`; groups
  described "{gene} not expressed (n lines) vs expressed (m)"; docs call them "natural knockouts".
- Rule: A5 ("not expressed", "knockout" read a biological state into a count threshold).
- Disposition: NUMBERS-ONLY - keep the set definition (line CPM < 0.25 x pooled CPM and not measured) and name it
  by that definition ("low-count line set"); AMB_FRAC recorded in info.json. Area: comparisons.

### DIRECTION-16 — C2 — tahoemap/direction.py:1004-1007, 1151-1153, 1383
- Code: `c.Aab[:, ~ga] = np.nan`, `c.Az[:, ~ga] = np.nan`, `c.Rsel[:, ~c.in_growth] = np.nan`: lines outside the
  growth analysis (tables / atlas ABUND_MIN_FRAC cut) are removed from the cell-number and selectivity tests.
- Rule: A4 (every line written), brief "tests carry no minimum-size filters", A3.
- Disposition: FLAG - every line enters every test; `in_growth_analysis` is a flag column and its count per test is
  a flag tally. Area: comparisons.

### DIRECTION-17 — C9 — tahoemap/direction.py:980, 986, 992-998
- Code: `np.asarray(np.load(..., mmap_mode="r")[:, :gK], dtype=np.float64)` for line_cpm, expr_mask, DD_*: the
  memory maps are never closed explicitly.
- Rule: Windows constraint (close memory maps before rename / delete; a later stage or a rerun replacing these
  files can fail while a map is alive).
- Disposition: FIX - open through a helper that copies the slice and closes the map (`del` the memmap and its
  `_mmap`). Area: comparisons.

### DIRECTION-18 — C9 — tahoemap/direction.py:1010-1017, 1024-1026
- Code: `except Exception as e: log(f"  relations not readable ({e}): expression-null and level evidence
  skipped")`; without relations the partners matrix is empty and the null response / baseline and level tests are
  silently empty (info.json `relations: false` only).
- Rule: hazard: silent failure; A4.
- Disposition: FIX - an unreadable required input stops the stage; a missing optional one is recorded in info.json
  `inputs_used` with the tests not run and why. Area: comparisons.

### DIRECTION-19 — C9 — tahoemap/direction.py:866-889
- Code: `_cell_line_meta` returns `(None, "none")` or, on any exception, `(None, "unreadable")` with one log line;
  genotype evidence then falls back to lines.csv drivers.
- Rule: hazard: silent failure.
- Disposition: FIX - the genotype xref part records the metadata file used (path, rows) or the failure in its info
  block. Area: validate-genotype.

### DIRECTION-20 — C9 — tahoemap/direction.py:870-881
- Code: metadata found by `glob.glob(os.path.join(data, pat))` or by the paths in `atlas/file_index.json`, kept when
  `os.path.exists(f)`: an index written on another machine (or with the other separator) silently finds nothing.
- Rule: Windows constraint (both separators; normcase / realpath compare).
- Disposition: FIX - resolve index paths relative to the recorded data folder, normalise with normcase / realpath,
  and report a missing file. Area: validate-genotype.

### DIRECTION-21 — C7 — tahoemap/direction.py:1057-1080
- Code: `_load_mechanisms`: `MX.classes_by_drug(out)`, `MX.drug_classes(out)`, `MX.drug_mechanisms(out)` (reference
  stage outputs, ChEMBL) loaded by the numeric stage; `c.ti_dd` from the "translation" class effect.
- Rule: A2, brief 3.3.
- Disposition: XREF - read only by the drug-target / crossref xref part. Area: reference-xref.

### DIRECTION-22 — C7 — tahoemap/direction.py:1083-1114
- Code: `_load_coords` reads `reference/annotations.parquet` and `reference/gene_coords.parquet`
  (`c.coord_sym.setdefault(str(sy).upper(), ...)`, first symbol wins).
- Rule: A2, brief 3.3; A6 (first by file order).
- Disposition: XREF - coordinates are joined in the crossref part (every coordinate of a symbol kept). Area:
  reference-xref.

### DIRECTION-23 — C9 — tahoemap/direction.py:1033-1043
- Code: `_flags_of_record`: on any exception from `tables.dd_flags_of_record`, "the atlas flags are used" (log
  only).
- Rule: hazard: silent failure; A3 (flags come from one registry).
- Disposition: FIX - flags are read from the flags tables through `flags.mask`; a missing table is an error. Area:
  comparisons.

### DIRECTION-24 — C9 — tahoemap/direction.py:1125-1151, 1242-1243, 1256-1259, 1358-1386
- Code: when `tables/drug_line_response.parquet` is missing or unreadable, selectivity is recomputed from the
  tensor with the line cut of `tables/info.json` or 3.0 (`_line_cut`), and the docstring notes "the tables stage
  also asks a 1.5x fold": the fallback does not reproduce the tables stage's definition.
- Rule: hazard: two definitions of one quantity; silent fallback.
- Disposition: FIX - comparisons reads the tables output only (stage order guarantees it); no second definition.
  Area: comparisons.

## direction.py - per-line responses and the global-sensitivity correction

### DIRECTION-25 — C2 — tahoemap/direction.py:287, 1207-1211
- Code: `K_DD = 10  # drug-doses per gene (its strongest by pooled |z|)`; `sel = np.argpartition(-az, k - 1,
  axis=1)[:, :k]`: the response test of a gene uses 10 of its ~1,131 drug-doses; which ones is not written.
- Rule: A4 ("k of N" and the full list saved), brief section 1 ("nothing excluded").
- Disposition: SCHEMA - write per gene the selected drug-dose keys and their pooled |z| ("10 of 1,131"); offer
  `--response-drugdoses all` (every drug-dose, memory permitting) as an option recorded in info.json. Area:
  comparisons.

### DIRECTION-26 — C8 — tahoemap/direction.py:1209-1211
- Code: `np.argpartition` is not stable: drug-doses tied at the K-th |z| are chosen by introselect internals; the
  following `np.argsort(..., kind="stable")` breaks ties by drug-dose row (file order).
- Rule: A6 (ties broken by keys or marked).
- Disposition: LABEL-FREE - order by (|z| desc, dd_key) with a full stable sort; mark a tie at the cut position.
  Area: comparisons.

### DIRECTION-27 — C8 — tahoemap/direction.py:1214, 1233
- Code: `sgn = np.where(zsel < 0, -1.0, 1.0)` and `ms = np.where(c.Zp[d, gg] < 0, -1.0, 1.0)`: a pooled z of exactly 0
  or NaN gets the sign +1.
- Rule: A6 (ties marked, not resolved by convention without a mark).
- Disposition: FLAG - sign 0 kept as 0 in the orientation column with a flag "pooled z = 0"; the response is then
  oriented by the documented convention and flagged. Area: comparisons.

### DIRECTION-28 — C5 — tahoemap/direction.py:288, 1254-1255, 1262-1263
- Code: `np.clip(Z, -Z_CLIP, Z_CLIP, out=Z)` before every mean (Rz, refv); the unclipped per-line z is not kept and
  the number of clipped values is not counted (Rl from DDL_lfc is not clipped).
- Rule: D1 (every corrected value keeps its uncorrected twin).
- Disposition: TWIN - n_clipped per (gene, group) and an unclipped contrast twin (D_unclipped) beside the clipped
  one. Area: comparisons.

### DIRECTION-29 — C5 — tahoemap/direction.py:1271-1355, 2080-2135
- Code: `c.Ra = Rz - ADJ` (ADJ = b (S - 1)); the response test statistic S, T and p use Ra only; the uncorrected
  responses enter only as `raw_share` (a ratio) and `D_raw`.
- Rule: D1 (twins: "response_uncorrected", "rz / R_raw").
- Disposition: TWIN - the same permutation test on Rz written beside (T_uncorrected, p_uncorrected, q_uncorrected)
  for every (group, target). Area: comparisons.

### DIRECTION-30 — C5 — tahoemap/direction.py:1314-1335
- Code: `kind = np.where(own, 2, 1 if c.wline is not None else 0)`; `c.S = S.reshape(gK, k, L)`: the correction
  kind and the factor s per (gene, drug-dose, line) are kept in memory and only counted in info.json.
- Rule: A4 (every value written), D1.
- Disposition: SCHEMA - write per (gene, selected drug-dose) adj_kind, rbar, b and per line s (an array file) so the
  correction can be re-derived. Area: comparisons.

### DIRECTION-31 — C5 — tahoemap/direction.py:306-312, 1316, 1192
- Code: REF_MAX 500, REF_MIN_GENES 50, REF_MEAN_MIN 0.5, the literal 0.5 share of lines, REF_LINE_* and the literal
  `sd < 0.1`: method parameters deciding whether and how the correction applies.
- Rule: D1 (corrections stay, with twins), A3 does not apply (no flag).
- Disposition: KEEP - as documented parameters (named constants in one place, recorded in info.json); the twin of
  DIRECTION-29 covers every case. Area: comparisons.

### DIRECTION-32 — C8 — tahoemap/direction.py:1182-1188
- Code: `uc = np.unique(comp)` (sorted names) and `half = np.isin(comp, uc[rng.permutation(uc.size)[:uc.size //
  2]])`: the seed is label-free, but the compounds it assigns to each half depend on their name order.
- Rule: A6, A1.
- Disposition: LABEL-FREE - `keys.compound_halves` (halves from compound keys). Area: comparisons.

### DIRECTION-33 — C8 — tahoemap/direction.py:1228-1231, 1983, 2134, 1585
- Code: REF members `np.argsort(-np.abs(c.Zp[d, gg]), kind="stable")[:REF_MAX]` (ties by col); `kbest =
  np.argmax(...)` (first k); null_co `hit[np.lexsort((hit, -jac))]` (ties by set index); `_organ_enrichment` top
  organ `np.argmax(...)` over `np.unique(org)` (ties by organ name).
- Rule: A6.
- Disposition: LABEL-FREE - ties broken by gene_key / dd_key / line-set key and marked in a tie column. Area:
  comparisons.

### DIRECTION-34 — C2 — tahoemap/direction.py:1383-1386, 2163-2172
- Code: `c.sel_dd = c.sel_line.any(axis=1)`; the selectivity tests use `np.flatnonzero(msk)`: only drug-doses with
  at least one "selective" line (tables' sel_z / n_genes thresholds) are tested.
- Rule: A4 (every test), A3 (a threshold decides which tests exist).
- Disposition: UNCAP - test every drug-dose; the selective count per drug-dose stays a column. Area: comparisons.

## direction.py - permutation machinery and groups

### DIRECTION-35 — C3 — tahoemap/direction.py:1390-1412
- Code: `groups = [...] [np.flatnonzero(strata == s) for s in np.unique(strata)]`; the random draws are consumed
  stratum by stratum in sorted organ-name order, and the lines within a stratum in line-index order: renaming organs
  or reordering lines changes every permutation and so every p.
- Rule: A1 (relabel invariance), A6.
- Disposition: LABEL-FREE - strata ordered by a key of their lines (smallest line_key), lines by line_key; the seed
  from `keys.label_free_seed` of the group's sizes. Area: comparisons.

### DIRECTION-36 — C8 — tahoemap/direction.py:1406-1411
- Code: `for _ in range(20): same = ...; draw(same)`: permutations equal to the observed labels are redrawn.
- Rule: A6 (seeds and draws label-free).
- Disposition: KEEP - label-free; recorded in the method text (the observed arrangement is counted once through
  the "+1" of the p). Area: comparisons.

### DIRECTION-37 — C5 — tahoemap/direction.py:331, 1427-1476
- Code: `sp2 = np.maximum(ss / np.maximum(nu, 1.0), np.float32(VAR_FLOOR) * vrow)`; z from t by `max(nu - 0.5, 0.5)
  ln(1 + t^2 / nu)`; NaN when a side has < 2 lines.
- Rule: D1 (a floor is a correction of the variance).
- Disposition: KEEP - part of the statistic's definition, label-free; written in the method text; the raw D is
  already a column (contrast). Area: comparisons.

### DIRECTION-38 — C8 — tahoemap/direction.py:1527, 2083, 3981, 4097
- Code: `stable_seed("tissue", gid)`, `stable_seed(g["gid"])`, `stable_seed(g["gid"], 1)`, `stable_seed(g["gid"],
  kk)` with gid = "genotype:TP53:LoF", "null:MTAP": seeds from gene names.
- Rule: A6 (seeds from constants and sizes), A1.
- Disposition: LABEL-FREE - `keys.label_free_seed` from (kind, group sizes, the group's line-set key). Area:
  comparisons.

### DIRECTION-39 — C7 — tahoemap/direction.py:1511-1531, 3825-3841, 4116-4121
- Code: `strat = known_any and narr_strat >= MIN_ARRANGEMENTS` (organ strata); `tissue = ... enrich_p < TISSUE_P`;
  null-set BH families split "within / across organs" (`bool(g["stratified"]) == st`).
- Rule: A1, A2 (organ is an annotation; it decides permutations, families and so every p and q).
- Disposition: XREF - comparisons permutes over all lines (one family per kind); organ-stratified variants and the
  organ-enrichment p are written by the xref layer beside, keyed by group. Area: comparisons.

### DIRECTION-40 — C2 — tahoemap/direction.py:4086-4094, 4110-4114
- Code: `kinds = GENO_KINDS if tg.size and across_ok else ("sensitivity", "selectivity")`; `g["partners_withheld"]`:
  a null set concentrated in organs (tissue p < 0.05) that cannot be stratified gets no response / baseline test,
  with the note "its absence cannot be told from the tissue".
- Rule: A4 (every test written), A3 (a threshold decides which tests exist), A5.
- Disposition: UNCAP - every set is tested for every kind; the organ-enrichment p is an xref column. Area:
  comparisons.

### DIRECTION-41 — C1 — tahoemap/direction.py:1531-1555
- Code: `"sign_factor": {"LoF": 1, "null": 1, "GoF": -1}.get(mech, 0)`; alerts "tissue-confounded: ... the
  comparison cannot separate the gene from the tissue", "compared within organs: ... (the comparison rests on
  those)".
- Rule: A5, D2 (no signs as verdicts).
- Disposition: DELETE - no sign factor; organ counts and the organ p as xref columns without prose. Area:
  validate-genotype.

### DIRECTION-42 — C3 — tahoemap/direction.py:1493-1497, 1857-1880
- Code: `_counts`: `np.lexsort((u, -n))` (ties by organ name) for the organs texts; co-occurrence lists `sorted(co,
  reverse=True)` (ties by gene name).
- Rule: A6.
- Disposition: LABEL-FREE - in the xref tables ties ordered by key and marked. Area: validate-genotype.

## direction.py - genotype groups (cross-reference)

### DIRECTION-43 — C7 — tahoemap/direction.py:1590-1627, 1801-1911, 3965-4046
- Code: `_records` reads Driver_Gene_Symbol, Driver_Mech_InferDM, Driver_VarType, Driver_ProtEffect_or_CdnaEffect;
  `_genotype_groups` builds LoF / GoF / any groups; `test_all(geno)` runs them in the numeric stage and writes
  genotype_* edges.
- Rule: D2 (genotype comparisons in a separate cross-reference table, no arrows, signs or grades), A2.
- Disposition: XREF - the genotype part of xref builds the groups and runs the same label-free permutation test on
  comparisons' arrays, writing `genotype_comparisons` (sorted kind, target, group; row groups never span two
  kinds). Area: validate-genotype.

### DIRECTION-44 — C3 — tahoemap/direction.py:1601-1604, 1617-1626
- Code: metadata rows matched to lines by `by_id.get(a, by_name.get(b.strip().upper(), -1))`; fallback parse of
  lines.csv `drivers` "GENE(type)".
- Rule: A1 (name joins).
- Disposition: XREF - a name rule of the genotype xref part, listed in the registry (variant K differences are
  rule-caused). Area: validate-genotype.

### DIRECTION-45 — C3 — tahoemap/direction.py:1814, 1707, 1717-1723
- Code: `for gene in sorted(rec):` (group order by gene name); alleles `sorted(by_change, key=lambda x:
  (int(re.sub(r"\D", "", x) or 0), x))`.
- Rule: A6 (lesson: "genotype gene order label-free").
- Disposition: LABEL-FREE - groups ordered by their line-set key (bit pattern over line_key order). Area:
  validate-genotype.

### DIRECTION-46 — C2 — tahoemap/direction.py:1822-1831, 1747-1760
- Code: `if inn.sum() < MIN_SIDE: continue`; LoF / GoF only with >= 3 lines; `"any"` added only when `not
  any(np.array_equal(anyl, x) ...)`; allele / codon groups with a line set equal to an existing group are not added
  (`if same: ... continue`); amplifications in < 3 lines only listed as "not testable".
- Rule: A4 (every comparison written; "k of N"), brief "no minimum-size filters".
- Disposition: UNCAP - one row per definition (gene, mechanism, allele, codon, hotspot, amplification) with a
  column naming the identical definition it shares a line set with; sizes < 3 written with a flag. Area:
  validate-genotype.

### DIRECTION-47 — C1 — tahoemap/direction.py:1689-1695, 1838-1857, 1771-1774
- Code: alerts "the sign of the gene's activity is not inferred", "loss of function is the metadata's inference;
  ... missense changes can also act dominant-negative or gain new functions"; desc "recorded as loss of function".
- Rule: A5.
- Disposition: NUMBERS-ONLY - counts of records by mechanism and variant type as columns. Area: validate-genotype.

### DIRECTION-48 — C4 — tahoemap/direction.py:1858-1911
- Code: co-occurrence (Jaccard >= JACCARD_CO) and anti-occurrence (phi <= -0.5, >= 6 lines) "both block grade A";
  `if lost and kept_i >= 0.5:` alert "... (deletion or silencing)"; x_base_diff.
- Rule: A3 (a threshold changes a grade), A5 ("deletion or silencing").
- Disposition: FLAG - overlap values (Jaccard, phi) and x_lost counts as xref columns; no grade. Area:
  validate-genotype.

### DIRECTION-49 — C4 — tahoemap/direction.py:344, 1808-1812, 1914-1935
- Code: `c.heavy = nd >= HYPERMUT_MIN_GENES`; `if ka >= 2 and na and (ki == 0 or ka / na >= 2.0 * ki / max(ni, 1)):`
  -> heavy_alert, which blocks grade A; text "mutation load itself could be the cause".
- Rule: A3, A5.
- Disposition: FLAG - n driver genes per line and the heavy counts per side as xref columns; registry flag
  without cause words. Area: validate-genotype.

## direction.py - low-count line sets ("expression-null")

### DIRECTION-50 — C3 — tahoemap/direction.py:1945-1955, 1991-1993
- Code: genes with identical masks share a set; `x0 = genes[0]` (lowest col) names the set (`f"null:{c.sym[x0]}"`,
  "MTAP (+2)") and is its source in the rows.
- Rule: A6 (no label or file order decides a representative), A1 (the gid seeds the permutations).
- Disposition: LABEL-FREE - a set is keyed by its line-set key; its genes are a key list (gene_key order); no
  representative. Area: comparisons.

### DIRECTION-51 — C7 — tahoemap/direction.py:1958-1966, 2004-2014
- Code: `for h in geno_groups: ... if inter / ... >= JACCARD_CO: co.append(...)`; `_null_gene_alerts` adds
  "carry a recorded loss of {gene} ...: genotype evidence too" from the metadata records.
- Rule: A2 (genotype inside numeric rows), A5.
- Disposition: XREF - overlap of a line set with genotype groups is an xref column. Area: validate-genotype.

### DIRECTION-52 — C2 — tahoemap/direction.py:1981-1985
- Code: `keep = hit if hit.size <= NOTE_COABSENT_SETS else hit[:3]`; text "(and N more line sets)": with more than 10
  overlapping sets only the 3 closest are named and the rest are not saved anywhere.
- Rule: A4 ("k of N" and the full list saved).
- Disposition: UNCAP - write the full set-overlap table (set key, set key, Jaccard) as its own file; texts state "3
  of N". Area: comparisons.

### DIRECTION-53 — C4 — tahoemap/direction.py:2017-2020
- Code: `if g.get("level_ratio", 0) > 0.15: al.append(... "(maybe low rather than absent)")`: a literal threshold
  outside any flag registry, and a reading.
- Rule: A3 (thresholds only in flag functions), A5.
- Disposition: FLAG - level_ratio is a value column of the set; a registry flag with its threshold. Area:
  comparisons.

### DIRECTION-54 — C1 — tahoemap/direction.py:1996-2003, 2015-2016, 4612-4653
- Code: "{n} other gene(s) are absent from exactly these lines (...): any of them could be the cause"; "other genes
  are absent from most of these lines too: ...: any of them could be the cause"; `_nonspecific` "would appear for
  any gene".
- Rule: A5 (cause words).
- Disposition: NUMBERS-ONLY - the set's genes (key list) and counts; nonspecific_share stays a number. Area:
  comparisons.

### DIRECTION-55 — C4 — tahoemap/direction.py:2520-2529, 2613-2614, 4299
- Code: `prog = prog_n if prog_n > NOTE_COABSENT_SETS else 0`; a set overlapping > 10 other sets gets sign 0, grade
  C and "belongs to an expression programme ...: which gene of it acts cannot be told".
- Rule: A3 (a threshold changes values), A5.
- Disposition: DELETE - no sign or grade; programme_sets (the overlap count) stays a value column. Area:
  comparisons.

## direction.py - pseudo-groups

### DIRECTION-56 — C7 — tahoemap/direction.py:2044-2076
- Code: pseudo line sets are rejected when `|phi|` to any genotype group >= PSEUDO_PHI: the numeric negative control
  depends on the genotype annotation; sizes copy the genotype groups' sizes.
- Rule: A1, A2.
- Disposition: LABEL-FREE - comparisons draws random line sets from sizes alone (seeded by sizes) and rejects by
  phi to its own low-count sets only; the genotype part computes its own pseudo-groups for its table. Area:
  comparisons.

### DIRECTION-57 — C8 — tahoemap/direction.py:2060-2071, 4530-4570, 3247-3249, 3319-3332
- Code: `rng.random((200, L))` over line positions (pseudo-groups), `rng.choice` of candidate genes by col position
  (null controls), `rng.choice(pick, size=LEVEL_NULL_PAIRS)` over pair positions (level null), random null genes
  for level_sensitivity: the draws are label-free only if line and gene positions follow keys.
- Rule: A6, A1 (relabel test permutes the order).
- Disposition: LABEL-FREE - draw over positions in line_key / gene_key order (lesson: arrays in key order), seeds
  from `keys.label_free_seed`. Area: comparisons.

## direction.py - tests, nulls and p values

### DIRECTION-58 — C2 — tahoemap/direction.py:293, 2137, 2154, 2168, 1943, 3025-3039, 3145-3163, 3280-3285, 4539
- Code: `ok = (na >= MIN_SIDE) & (ni >= MIN_SIDE) & np.isfinite(Tobs) & (dirn != 0)` (response; baseline,
  sensitivity, selectivity alike); null sets need >= 3 null and >= 3 measured lines; `_residualise` NaN with < 3
  lines; level genes need >= LEVEL_MIN_LINES = 8; level dof >= 3; `_variable_dd` n >= 6; null controls "measured in
  >= 3 lines on each side".
- Rule: brief section 1 default "tests carry no minimum-size filters", A4.
- Disposition: FLAG - a test is computed wherever it is defined (2 lines per side for a t, dof >= 1); n per side is
  a column and small n is a registry flag. Area: comparisons.

### DIRECTION-59 — C5 — tahoemap/direction.py:2210-2238
- Code: `lam = _inflation(r["T"], r["Tp"])`; `r["T"] = r["T"] / lam`; p from `null.p(r["T"] / lam)`: the statistic
  before the division is not written; lambda only in groups.parquet.
- Rule: D1 (twins of corrected values; "z_unscaled beside z").
- Disposition: TWIN - T_unscaled and p_unscaled beside T and p per (group, target). Area: comparisons.

### DIRECTION-60 — C5 — tahoemap/direction.py:532-552, 2241-2251
- Code: `use = (contra | few) & ok & (po > p); p[use] = po[use]`; `cand = np.flatnonzero(np.isfinite(p) & (p < 2 *
  Q_SIG))`: the pooled p is overwritten where the own permutations disagree, and only for p < 0.2 (targets above are
  not guarded at all).
- Rule: D1 (corrected and uncorrected), lesson "own-permutation p floor 1/(perms+1)".
- Disposition: TWIN - write p_pooled, p_own (with its floor 1/(perms+1) or exact enumeration when arrangements are
  few) and the guard flag for every test, not only p < 0.2. Area: comparisons.

### DIRECTION-61 — C5 — tahoemap/direction.py:458-505
- Code: `pe[tail] = np.minimum(pe[tail], np.maximum(pt, 1e-300))`: beyond the 10th-largest null value the
  generalized-Pareto tail replaces the empirical p; the empirical p is not kept.
- Rule: D1.
- Disposition: TWIN - p_empirical beside p; the tail fit (u, shape, scale) stays in info.json. Area: comparisons.

### DIRECTION-62 — C8 — tahoemap/direction.py:2216, 555-561
- Code: `_subsample(Tp, 200_000, 17)`; `_subsample` draws with `np.random.default_rng(seed)`.
- Rule: A6.
- Disposition: KEEP - a constant seed over values in a label-free order (once DIRECTION-35/38 hold). Area:
  comparisons.

### DIRECTION-63 — C2 — tahoemap/direction.py:3813-3822, 2578-2583
- Code: `keep = np.isfinite(p) & (p < Q_SIG)` ("no other can reach q < Q_SIG") drops every other test result;
  `_hits` writes only q_group < Q_SIG (genotype) or q < Q_SIG; level writes q < 0.10, level_sensitivity q_group <
  0.10, drug_target q < 0.10 and kk >= 2.
- Rule: A4 (every test written), brief section 1 ("nothing should be excluded").
- Disposition: UNCAP - every test of every kind is a row (T, p, q, n per side, the twins); the cut is a reading
  aid of the surfaces only. Area: comparisons.

### DIRECTION-64 — C9 — tahoemap/direction.py:3965-4345 (sizes when every test is written)
- Code: rows are Python dicts appended to one list and turned into a DataFrame at the end.
- Rule: hazard: memory and disk at real size. Writing every test (DIRECTION-63) means, at G = 62,713: response and
  baseline nG x G x 2 (~12.5 M rows at nG = 100), sensitivity and selectivity nG x 1,131 x 2, low-count sets
  (partners per set; thousands of sets), level pairs 18.4 M directed rows (lesson), level_sensitivity G x 1,131 (~71
  M (gene, drug-dose) tests).
- Disposition: FIX - memory-mapped columns written in blocks, BH via a sorted copy in blocks (~8 B per test),
  `mem_need` / `disk_need` counted from these sizes with temporaries listed. Area: comparisons.

### DIRECTION-65 — C8 — tahoemap/direction.py:425-455, 3825-3841
- Code: `_bh(p, m)` with a stable argsort; `_family_q` concatenates the groups' p in group order.
- Rule: A6.
- Disposition: KEEP - BH q does not depend on the order of tied p; the family is fixed by kind. Area: comparisons.

## direction.py - pseudo-group rates, false shares, null-set tests and controls

### DIRECTION-66 — C4 — tahoemap/direction.py:343, 3860-3874, 4384-4418
- Code: `_pct_alert(x)` compares the printed, rounded percentage with FALSE_SHARE_ALERT; at or above, an alert and
  "grade A -> B".
- Rule: A3 (a threshold changes a value), A5.
- Disposition: DELETE - no grade; expected_false_group, false_share and false_share_upper stay as numbers. Area:
  comparisons.

### DIRECTION-67 — C1 — tahoemap/direction.py:3844-3852, 4365-4381, 4842-5038
- Code: `EXPECTED_FALSE_HOW` and controls.json texts ("random comparison groups give about ... false edges per
  group"), `pseudo_at_or_above_real`, "right sign" / "wrong sign", "recovered".
- Rule: A5 (verdict words).
- Disposition: NUMBERS-ONLY - the counts, rates and Poisson upper bounds as numbers with definitions. Area:
  comparisons.

### DIRECTION-68 — C2 — tahoemap/direction.py:332, 3280-3285, 4057-4060, 3306-3320
- Code: `dvar = p < VAR_P` of a chi-square on sum Az^2: the low-count sets' sensitivity and level_sensitivity are
  tested only on drug-doses whose cell numbers vary between lines at p < 0.05.
- Rule: A4, A3.
- Disposition: UNCAP - every drug-dose is tested; the chi-square p per drug-dose is a statistic column. Area:
  comparisons.

### DIRECTION-69 — C2 — tahoemap/direction.py:4122-4147
- Code: `keep = np.isin(v["t"], list(px))`: a set is tested once on the union of its genes' partners, but each gene
  writes only its own partners; the tests of the other partners are computed and not written for it.
- Rule: A4.
- Disposition: SCHEMA - one row per (line set, target) with the set's genes as a key list and a column "partner of
  which genes of the set"; nothing computed is dropped. Area: comparisons.

### DIRECTION-70 — C8 — tahoemap/direction.py:4505-4609
- Code: `_null_controls`: `rng = np.random.default_rng(stable_seed("null-controls", c.gK, c.L))`; 40 sets per overlap
  bin; random non-partner genes matched to partners' log10 pooled-CPM deciles.
- Rule: A6.
- Disposition: KEEP - the seed is from sizes; the draws become label-free with DIRECTION-57. Area: comparisons.

## direction.py - edge rows: signs, grades, readings, reasons

### DIRECTION-71 — C1 — tahoemap/direction.py:2624-2625, 2737-2829, 2832-2880, 2905-2979, 4179, 4216
- Code: `sign = int(sgn_z * sf) if sf else 0` (response); `sign(D) x sign_factor` (baseline, sensitivity,
  selectivity); `int(np.sign(t.r))` (level kinds); edges.parquet column `sign` documented as "+1: the source's
  activity raises the target's level".
- Rule: D2 and A5 (no signs as verdicts), brief 3.5.
- Disposition: DELETE - the sign column goes; the contrast keeps its arithmetic sign (intact minus altered, or r)
  with its definition. Area: comparisons.

### DIRECTION-72 — C1 — tahoemap/direction.py:292-294, 2406-2423, 2516-2517, 2586-2598, 2722, 4179, 4214, 3780
- Code: `_grade_genotype`: A when q < Q_A (0.05) with both sides >= FULL_SIDE and no block, B when q < Q_SIG, else C;
  `_grade_null` B / C; level and level_sensitivity "C"; drug_target "B" (C for traps); `_table_check` "a lead, not a
  finding" with grade C.
- Rule: A5 (no grades), D2.
- Disposition: DELETE - q, q_group, n per side and the twins are the numbers; no grade column. Area: comparisons.

### DIRECTION-73 — C1 — tahoemap/direction.py:2368-2403, 2473-2481, 2686-2711, 2794-2806, 2858-2866, 2952-2960
- Code: `_sides` ("TP53-LoF lines", "lines without X"), `_activity_words` ("raises", "lowers", "strengthens",
  "weakens"), `_may` ("may protect the cells"), `_rise_word`, `_mixed_alert` ("not whether the source induces or
  represses it"); readings `f"{c.sym[y]} responds {verb} in the {alt_w} than in {inn_w}"` + "; TP53 activity
  strengthens CDKN1A's drug response", "{Y} is {fold} lower at baseline in the {alt_w} than in {inn_w}",
  drug-target readings 3703-3716.
- Rule: A5.
- Disposition: DELETE - the `reading` column goes; surfaces print numbers with their definitions. Area:
  comparisons.

### DIRECTION-74 — C2 — tahoemap/direction.py:2618, 2747
- Code: `if y == x_for_alerts: continue`: the comparison of a group's own gene (as a target) is tested and not
  written (response and baseline).
- Rule: A4 (every test written).
- Disposition: UNCAP - the row is written; a key column says target = the group's own gene (xref for genotype
  groups). Area: comparisons.

### DIRECTION-75 — C4 — tahoemap/direction.py:2632-2660, 313-318, 341-342
- Code: `if na < MEASURED_A * g["n_alt"] ...: why_a.append(...)`; `if np.isfinite(bd) and sgn_z > 0 and bd >=
  BASE_LOW` ("floor"); `if r["opp"][i] >= BOTH_WAYS_A`; mixed (MIXED); measured counts alert by NOTE_MEASURED_FRAC:
  each blocks grade A or moves a reason between alerts and notes.
- Rule: A3, A5.
- Disposition: SCHEMA - the quantities (n measured per side, baseline difference, opposite share, rise share)
  become value columns; no grade, no blocks; any flag from them through the registry. Area: comparisons.

### DIRECTION-76 — C4 — tahoemap/direction.py:2438-2470, 2117
- Code: `if np.isfinite(rr) and (rr < 0.8 or rr > 1.25):` alert; `if nl and sl >= 0.5:`; `carry = ev >= 1.0`; raw
  share < RAW_SHARE_MIN or sh_none >= UNCHECKED_MAX blocks A; texts "either those lines respond differently ... or
  most of those genes depend on X themselves".
- Rule: A3 (literal thresholds outside flag functions), A5.
- Disposition: FLAG - ref ratio, sh_line, sh_none, n_carry and raw_share are value columns; flags with registry
  thresholds; no cause text. Area: comparisons.

### DIRECTION-77 — C4 — tahoemap/direction.py:2281-2287, 2301-2342
- Code: `return f" [{'artifact flags' if c.dd_art[d] else 'flags'}: {f}]"`; `art_share` = share of the evidence from
  drug-doses where `has_artifact` is true; NOTE_ART_SHARE decides alert vs note.
- Rule: A3 (flag classes "artifact"; a flag threshold decides reason tiers), A5.
- Disposition: FLAG - art_share is a flag_tally column (role in schema.py) computed by flags.mask; the drug-dose
  list carries flag ids, not "artifact". Area: comparisons.

### DIRECTION-78 — C6 — tahoemap/direction.py:360, 2290-2298, 2301-2342, 3760-3770
- Code: `_ti_reason`: "drug-doses of translation inhibitors carry N% of the evidence ...: blocking translation
  stabilises short-lived mRNAs, so a rise there may not be more transcription"; `ti_share` column from `c.ti_dd`
  (drug_classes.json class effect "translation").
- Rule: brief 3.6 (drug_classes.json off by default, xref only), A5.
- Disposition: OPTION-OFF - with `--with-suite-lists` the xref layer writes the class membership per drug-dose; no
  share or text in comparisons. Area: reference-xref.

### DIRECTION-79 — C2 — tahoemap/direction.py:336, 2345-2365
- Code: `TOP_DD = 3`; `top_drugdoses` lists 3 drug-doses reordered for "mixed" and "main direction"; the full list is
  in `drugdoses_all`.
- Rule: A4 ("k of N" stated).
- Disposition: SCHEMA - the per-drug-dose contributions are their own long table (group, target, drug-dose key,
  contribution); a display list states "3 of K". Area: comparisons.

### DIRECTION-80 — C4 — tahoemap/direction.py:347-353, 2750-2811, 4048-4050, 4130-4132
- Code: `block_abs = k_a >= BASE_ABSENT_A * max(n_a, 1) or ...` blocks A; co-absence (`int((c.null[g["alt"],
  y]).sum()) >= JACCARD_CO * na_`) with `dist <= CODELETION_BP` -> grade C and "a shared deletion can explain it";
  "lineage, or the loss of X itself, can ..."; `_known_target` text.
- Rule: A3, A5, A2 (coordinates and the p53 / NRF2 lists change a grade).
- Disposition: SCHEMA - the absence counts per side and the co-absence Jaccard become value columns; no grade;
  distance and list membership in xref. Area: comparisons.

### DIRECTION-81 — C1 — tahoemap/direction.py:2842-2866
- Code: `bad` = flags 'unreliable plate only', 'position not correctable', 'wells disagree' -> "the drug-dose's cell
  counts are less trustworthy (...)"; reading "X activity protects the cells / makes the cells more sensitive".
- Rule: A5, A3 (a subset of flags singled out by name).
- Disposition: FLAG - the drug-dose's flag ids are flag columns of the row (registry text); no reading. Area:
  comparisons.

### DIRECTION-82 — C4 — tahoemap/direction.py:2905-2979
- Code: `al.append(f"one dose only: ...")` and `one` blocks grade A; other doses of the same compound (`_sel_doses`,
  by c.salt) with q < Q_SIG are "support" ("also at ...").
- Rule: A3 (the q cut of other rows changes this row's grade), A1 (compound by name).
- Disposition: SCHEMA - per row the other doses' q as numbers (doses_supporting, n_doses_supporting keyed by
  dd_key); no grade. Area: comparisons.

### DIRECTION-83 — C1 — tahoemap/direction.py:684-822, 4754-4792
- Code: `reason_tier(reason, art_share)` classifies every reason by regular expressions on its own wording
  (`_RX_SUPPORT`, `_RX_MEASURED`, `_RX_WITHIN`, `_RX_COABSENT`, `_RX_ART`, `_RX_FALSE`, `_RX_NONSPEC`, `_RX_TI`,
  ...) into alerts / notes / caveats / support; `tier_columns` writes alerts, notes, caveats, support, alerts_all,
  n_alerts ... ; groups get the same (`_add_group_tiers`).
- Rule: A3 (flags as flag columns from a registry), A5 ("alert" as a verdict), brief 3.2 (flags.py + registry).
- Disposition: DELETE - replaced by flag ids, flag_text from registry templates and flag tallies (schema roles);
  no text parsing. Area: comparisons.

## direction.py - level kinds

### DIRECTION-84 — C7 — tahoemap/direction.py:3000-3022
- Code: `_covariates`: an indicator per organ with 2 <= lines < L, then the top LEVEL_PCS PCs of B; the organ
  annotation enters every level and level_sensitivity residual.
- Rule: A1, A2.
- Disposition: LABEL-FREE - comparisons uses intercept + PCs (label-free); the organ-adjusted variant is an xref
  table beside, keyed by pair. Area: comparisons.

### DIRECTION-85 — C5 — tahoemap/direction.py:3094-3125
- Code: `lam = max(1.0, pct99(|z|) / 2.5758)` (`_t_calibration`); `_t_pvalue` divides z by lam when lam > 1; only
  the calibrated p is written.
- Rule: D1 ("unadjusted twins of adjusted level tests").
- Disposition: TWIN - p_uncalibrated beside p (and T before calibration). Area: comparisons.

### DIRECTION-86 — C8 — tahoemap/direction.py:3264-3266
- Code: `stable_seed("level-dir", int(xi[h]), int(yi[h]))`: the seed of the direction test is built from column
  indices, which follow the source token order.
- Rule: A6.
- Disposition: LABEL-FREE - seed from `keys.label_free_seed` of the pair's gene_key ranks. Area: comparisons.

### DIRECTION-87 — C1 — tahoemap/direction.py:4155-4225, 329
- Code: `clear = ... abs(t.r) > abs(rr) and pdir < LEVEL_DIR_P` -> `direction_clear`; alerts "the reverse ... is not
  clearly weaker ...: the direction is unclear"; readings "lines with more X (lineage-adjusted) show a stronger Y drug
  response", "have more cells under ..."; level_sensitivity "significant among the genes tested for this drug-dose
  ... : a lead".
- Rule: A5 (direction as a verdict), A3 (LEVEL_DIR_P decides a boolean).
- Disposition: FLAG - r, r_reverse and p_direction stay statistics; direction_clear becomes a registry flag or is
  dropped; no reading. Area: comparisons.

### DIRECTION-88 — C7 — tahoemap/direction.py:4197-4206
- Code: `note = f" ({c.sym[x]} is a listed target of the drug)" if str(c.sym[x]).upper() in tset[d] else ""` from
  drugdose.csv `targets` (Tahoe's drug annotation) inside a numeric row.
- Rule: A2.
- Disposition: XREF - target membership is an xref column joined by the crossref part. Area: reference-xref.

### DIRECTION-89 — C9 — tahoemap/direction.py:3154-3163, 3232-3262
- Code: `_pair_corr` returns r, n, dof, ok, Tv for every directed pair; `rrev = np.r_[r[nu:], r[:nu]]`, `drev`
  copies; p and q over all pairs: at 18.4 M directed pairs about 8 arrays x 18.4 M x 8 B = 1.2 GB at once.
- Rule: hazard: memory at real size (lesson: level_pairs 18.4 M rows).
- Disposition: FIX - block-wise computation into memory-mapped columns, BH via a sorted copy in blocks, counted by
  mem_need. Area: comparisons.

## direction.py - drug-target kind (cross-reference)

### DIRECTION-90 — C7 — tahoemap/direction.py:3398-3796
- Code: `_drug_target(c)`: classes of compounds by Tahoe's targets / moa and ChEMBL mechanisms, the top-j
  hypergeometric test per class and direction, BH over all, rows with sign, grade and reading.
- Rule: D2 (drug-target comparisons in a separate xref table without arrows, signs or grades), A2.
- Disposition: XREF - the crossref part writes `drug_target_comparisons` (class, direction, target gene key, kk, N,
  nC, j*, m_j*, p, q) from comparisons' pooled arrays; `topj_p` is kept as the statistic. Area: reference-xref.

### DIRECTION-91 — C3 — tahoemap/direction.py:831-851, 3455-3506
- Code: `_moa_class`: `"inhibitor" in s or "antagonist" in s or "blocker" in s` -> inhibitor, `"activator" ... "agonist"
  ... "inducer"` -> activator; `_split_targets` on ",", ";", "|"; a compound's action = its first non-unclear moa in
  file order.
- Rule: A1 (name patterns), A6 (file order decides).
- Disposition: XREF - word rules listed as name rules in the registry; ties of actions across a compound's rows
  kept as "several" rather than first by file order. Area: reference-xref.

### DIRECTION-92 — C2 — tahoemap/direction.py:3618-3667
- Code: classes with `N < 2` are not tested; `p[K[dr] < 2] = np.nan` ("a gene fewer than 2 compounds of the screen
  move that way: no test"); hits need `kk >= 2`; `if str(c.sym[y]).upper() == t: continue` (the target gene of the
  class itself is not written, by symbol match).
- Rule: A4, brief "no minimum-size filters", A1 (removal by a name match).
- Disposition: UNCAP - every (class, direction, gene) row written with its counts; the class-target row kept with a
  flag. Area: reference-xref.

### DIRECTION-93 — C9 — tahoemap/direction.py:3402-3403, 3640-3651
- Code: `DT_BH_ALL = False`, `DT_DEDUP = False  # True ...` and the DT_DEDUP branch: switches that are never set.
- Rule: hazard: dead code paths that tests never run.
- Disposition: DELETE. Area: reference-xref.

### DIRECTION-94 — C1 — tahoemap/direction.py:3670-3789
- Code: `if key in ("inhibitor", DESTAB_CLASS): sign = -1 if up else 1`; reading "compounds annotated to inhibit X
  raise Y (X activity may lower it)"; grade "B" / "C" (traps); alerts "j == 2: shared chemistry", "could be the cause
  instead".
- Rule: D2, A5.
- Disposition: DELETE - the xref table holds the class's annotated action as an xref text column, the direction of
  the test (up / down) and the numbers; no sign, grade or reading. Area: reference-xref.

### DIRECTION-95 — C3 — tahoemap/direction.py:3406-3421, 3792-3796
- Code: `_compounds`: compound = `_molecule_key(c.salt[d])` (casefold, salt words removed): drug-doses of
  differently named salts merge into one compound, which changes nC, M and every hypergeometric p.
- Rule: A1 (name patterns influence numbers).
- Disposition: XREF - in the drug-target xref table the compound merge is a listed name rule; comparisons' compound
  unit is the drug of the design. Area: reference-xref.

### DIRECTION-96 — C9 — tahoemap/direction.py:3602-3620, 3632-3637
- Code: `Zf`, `Zn` (Dn x G float32, 284 MB each), `E` up / down (nC x G float32), `rankdata(-E[dr], axis=0,
  method="max")` (float64 nC x G, 190 MB each before astype), and `tests` holding kk, p, bj, bm (G x 24 B) per class
  and direction (~0.5 GB for ~160 classes).
- Rule: hazard: memory at real size; lesson "never build a whole D x G float64 array".
- Disposition: FIX - gene blocks, ranks per block in int32, p streamed to columns; counted by mem_need. Area:
  reference-xref.

### DIRECTION-97 — C8 — tahoemap/direction.py:3680-3681, 3750-3760
- Code: `sup = sorted(sup, key=lambda k: (int(M[dr][k, y]), sup.index(k)))` (ties by compound order = first
  appearance in drugdose.csv); top drug-dose per compound by argmax |z| (ties first).
- Rule: A6.
- Disposition: LABEL-FREE - ties by dd_key and marked. Area: reference-xref.

## direction.py - same locus, test ids, tables, files

### DIRECTION-98 — C7 — tahoemap/direction.py:345, 4421-4484
- Code: `_same_locus`: with reference coordinates (`_coord`: by col, else by symbol) within SAME_LOCUS_BP on one
  chromosome, `r["sign"] = 0`, `r["grade"] = "C"`, reading "+ same locus: which acts on which cannot be told",
  reason "genes this close are deleted or gained together (...), so the difference can be a shared deletion, not
  regulation".
- Rule: A2 (coordinates change values), A3, A5.
- Disposition: XREF - distance_bp and same chromosome as xref columns keyed by (source, target); nothing in
  comparisons changes. Area: reference-xref.

### DIRECTION-99 — C1 — tahoemap/direction.py:4349-4351
- Code: `LOCUS_ENRICHMENT = ("in this screen, genes absent from the same lines are 3 to 109 times more often within
  1 Mb of each other than by chance")`: a figure of an earlier run written as fixed text into every same-locus row.
- Rule: A5, brief section 1 ("done by code", not re-added text).
- Disposition: DELETE. Area: comparisons.

### DIRECTION-100 — C3 — tahoemap/direction.py:4656-4697
- Code: `test_id = e.groupby([kind, group text, compounds text, target, target_dd, repr(p)], sort=False).ngroup()`:
  ids follow the row order (which ends in source / target name order) and identity rests on text.
- Rule: A6, A1.
- Disposition: LABEL-FREE - test ids from numeric keys (kind, group key, target key) in key order. Area: comparisons.

### DIRECTION-101 — C3 — tahoemap/direction.py:4241-4247
- Code: `edges.sort_values(["_k", "grade", "q", "_e", "p", "source", "target"], kind="stable")`: grade first, names
  last.
- Rule: A5 (grade decides order), A6 (names break ties).
- Disposition: LABEL-FREE - rows sorted by (kind, group key, target key); a q order is a view of the surfaces; ties
  marked. Area: comparisons.

### DIRECTION-102 — C1 — tahoemap/direction.py:3877-3953
- Code: gene_tests.parquet `n_edges_ab` (edges of grade A or B); `sort_values(["col", "_k", "role", "symbol"])`.
- Rule: A5 (grade counts).
- Disposition: SCHEMA - n_tests and the counts at the q cut only; key columns by gene_key; symbol in xref. Area:
  comparisons.

### DIRECTION-103 — C7 — tahoemap/direction.py:4704-4751
- Code: `organs_enriched` by one-sided Fisher per organ, listed only when `pv < 0.05` (literal);
  `selective_lines` as a ', '-joined list of line names; `groups` text with "one dose only".
- Rule: A2 (organ), A4 (only p < 0.05 listed), A6 (names in a key column).
- Disposition: XREF - organ enrichment p for every organ in an xref table; comparisons writes selective line keys
  and selectivity (3rd-largest sel_z) only. Area: comparisons.

### DIRECTION-104 — C1 — tahoemap/direction.py:4795-4821
- Code: groups.parquet: `group_id` "genotype:TP53:LoF", `mechanism` words, `description` prose, `altered_lines` /
  `intact_lines` as names, `tissue_confounded`, `cooccurs_with`, alerts, notes.
- Rule: A5, A6, D2.
- Disposition: SCHEMA - comparisons' group table holds line-set keys, sizes and line_key lists; genotype columns in
  the xref genotype table. Area: comparisons.

### DIRECTION-105 — C1 — tahoemap/direction.py:5042-5256
- Code: `EDGE_DOCS = {"source": "the upstream gene ...", "grade": ..., "sign": "+1: the source's activity raises
  ..."}`, `GROUP_DOCS`, `SELECTIVITY_DOCS`, `GENE_TESTS_DOCS` (imported by explorer.py:2512).
- Rule: A5; brief 3.2 (one FileSpec per output file in schema.py).
- Disposition: SCHEMA - column definitions in schema.py FileSpecs (numbers and definitions); explorer reads them
  from schema. Area: comparisons.

### DIRECTION-106 — C1 — tahoemap/direction.py:5259-5530
- Code: README "# direction/ - probable direction between genes", "most of these edges may be false; read them as
  leads"; `grade_lines` justifies rules with named genes ("ZMAT3, DDB2 ...", "POLE -> PSPC1", "would demote the core
  p53 targets CDKN1A, RRM2B and FDXR"); `sign_lines`, `tier_rules_lines`.
- Rule: A5; A1 (rules tuned on named genes).
- Disposition: DELETE - README generated from schema.py (columns, definitions, counts). Area: comparisons.

### DIRECTION-107 — C1 — tahoemap/direction.py:4278-4345
- Code: info.json `edges_by_kind_and_grade`, `grade_a_rules`, `reason_tiers` (thresholds of the tiers),
  `heavily_mutated_lines` keyed by line name, `false_positive_rate`.
- Rule: A5, A6.
- Disposition: SCHEMA - counts by kind and q cut, inputs_used, parameters; line-keyed values by line_key; genotype
  facts in the xref info block. Area: comparisons.

### DIRECTION-108 — C9 — tahoemap/direction.py:4321-4323, 4151
- Code: `info["peak_rss_mb"], info["peak_rss_how"]`, `"minutes"`, `"null_controls_minutes"`.
- Rule: lesson (volatile keys are exact names).
- Disposition: TEST - listed as exact volatile keys in compare_outputs. Area: harness-docs.

### DIRECTION-109 — C9 — tahoemap/direction.py:4342-4344, 5395-5530
- Code: `if undocumented: log(f"  WARNING: columns without a description in README.md: ...")`.
- Rule: hazard: a schema gap only logged.
- Disposition: TEST - `test_contract.schema_complete` fails on a column without a FileSpec entry. Area: contract.

### DIRECTION-110 — C9 — tahoemap/direction.py:608-681
- Code: `_PeakMeter` writes "5" to `/proc/self/clear_refs` and samples RSS with psutil every 0.2 s; fallback "the
  process's peak (it may include earlier stages of the same run)".
- Rule: Windows constraint; hazard (writing to /proc).
- Disposition: FIX - one common peak meter (psutil; no /proc writes), measured the same way in every stage. Area:
  comparisons.

### DIRECTION-111 — C9 — tahoemap/direction.py:3800-3810, 5533-5545; cli.py:554-557
- Code: `def run(out, data=None, chunk=None, mem_gb=1.0, ...)`; cli calls the stage with `{"data": a.data_in}` only;
  chunk = mem_gb 1e9 / (Dn L 12).
- Rule: brief 2 (memory targets set by `--memory-gb`), lesson (`common.chunk_size(memory_gb)`).
- Disposition: FIX - comparisons takes memory_gb from the cli and sizes every block with common.chunk_size;
  mem_need reports it. Area: comparisons.

### DIRECTION-112 — C9 — tahoemap/direction.py:991-998, 1208-1212, 1225-1238, 1240-1243, 1275-1296
- Code: whole Dn x gK arrays: Zp, lfc_p, DD_qup, DD_qdn (float32, 284 MB each at G), `az` (284 MB), `argpartition`
  int64 (568 MB), `sig` (71 MB); Rz, Rl, REF, S, ADJ, Ra (gK x K x L float32, 125 MB each); refv (113 MB); the DZ
  chunk and its copies (~1 GB at mem_gb 1). Peak at G = 62,713 is several GB, while docs say "the memory stays
  bounded whatever the number of genes".
- Rule: lesson ("never build a whole D x G float64 array; chunk by common.chunk_size"), mem_need.
- Disposition: FIX - gene blocks for every pass (selection, reference, tests), float32 only, mem_need counted from
  the arrays held at once. Area: comparisons.

### DIRECTION-113 — C3 — tahoemap/direction.py:3985-3989, 4842-5038
- Code: `if g["kind"] == "genotype" and g["gene"] in ("TP53", "KEAP1") and not g.get("allele"): g["res"] = ...`
  (full results kept for two named genes); `_controls`: TP53 / KEAP1 against P53_TARGETS / NRF2_TARGETS, KRAS G12C
  against `"ADAGRASIB" in molecule_key(...)`, "right sign" / "wrong sign", "recovered".
- Rule: A1 (names select computations), A5, A2.
- Disposition: XREF - positive controls are computed by validate from the xref genotype table (ranks, counts, q),
  without verdict words; nothing in comparisons depends on a name. Area: validate-genotype.

### DIRECTION-114 — C8 — tahoemap/direction.py:564-585
- Code: `_parallel`: THREADS threads over gene blocks, each writing its own slice.
- Rule: A6 (determinism).
- Disposition: KEEP - results do not depend on thread timing. Area: comparisons.

### DIRECTION-115 — C9 — tahoemap/direction.py:824-828, 892-911
- Code: `_write_text` (tmp + `replace_file`); `_NpyRows` (plain reads, no memory map kept).
- Rule: Windows constraint.
- Disposition: KEEP - atomic and map-free; reuse in comparisons. Area: comparisons.

## direction_view.py

### DIRECTION-116 — C1 — tahoemap/direction_view.py:1-55
- Code: docstring: "who probably acts on the gene", "PROBABLE", ORDER grade first, the cap rule, the collapse of
  rows of one test.
- Rule: A5, brief 3.5.
- Disposition: DELETE - comparisons_view.py documents look-ups of comparison rows by key, with numbers only. Area:
  surfaces.

### DIRECTION-117 — C9 — tahoemap/direction_view.py:66-76
- Code: `from . import direction_view as DV` at module top in five modules (query.py:99, vault.py:135,
  html_map.py:291, validate.py:2239, review/dossier.py:58) and `from .direction_view import _drug_keys` in
  explorer.py:2123, 2137; explorer.py:2512 imports `direction` for its *_DOCS.
- Rule: brief 3.5 lesson ("vault, html_map and query imported direction_view at module top and broke when
  comparisons landed").
- Disposition: SCHEMA - keep `direction_view` importable (a shim over comparisons_view returning empty results
  and the old names) until every consumer is converted in the same round; a contract test imports every module.
  Area: surfaces.

### DIRECTION-118 — C9 — tahoemap/direction_view.py:78-101, 87
- Code: `KINDS`, `GRADES`, `ORDER`, `MIXED = 0.25  # as direction.MIXED`, `TIERS`, `KIND_CAVEATS` (texts copied from
  direction.py), `TIER_WORDS`: duplicated constants that drift.
- Rule: hazard (two sources of one definition).
- Disposition: SCHEMA - kinds and column definitions come from schema.py; no copies. Area: surfaces.

### DIRECTION-119 — C1 — tahoemap/direction_view.py:104-156
- Code: `CAVEAT_SHORT = "probable direction, from the screen's cell lines ..."`, `CAVEAT`, `CAVEAT_LINES`,
  `GRADE_WORDS = {"A": "strong ...", "B": "worth taking seriously ...", "C": "a glimpse, a lead to check, not a
  finding"}`, `GRADE_SHORT`, `KIND_SHORT` ("mutation: response", "natural level"), `KIND_WORDS` ("natural
  knockouts"), `MECH_WORDS`.
- Rule: A5.
- Disposition: DELETE. Area: surfaces.

### DIRECTION-120 — C1 — tahoemap/direction_view.py:159-227
- Code: `_SHORT` regex -> short labels: "floor", "lower baseline (lost expression?)", "off-target possible",
  "poison: sign not inferred", "programme: direction not identifiable", "maybe low, not absent", "deletion recorded
  too", "a lead".
- Rule: A5, A3 (labels derived by parsing reason text).
- Disposition: DELETE - short labels are registry fields of flag ids (numbers and definitions). Area: surfaces.

### DIRECTION-121 — C9 — tahoemap/direction_view.py:249-262
- Code: `fmt_q`: `if x == 0: return Q_ZERO` ("< 1e-45"); "%.0e" below 1e-3.
- Rule: lesson ("q underflow: write log10_q beside q; print q via the log10 form").
- Disposition: FIX - print q from log10_q. Area: surfaces.

### DIRECTION-122 — C1 — tahoemap/direction_view.py:270-287
- Code: `arrow(source, target)` -> "TP53 → CDKN1A" (ARROW / ARROW_ASCII), `edge_arrow`.
- Rule: D2 (no arrows), A5.
- Disposition: DELETE - rows print group and target keys with names from xref. Area: surfaces.

### DIRECTION-123 — C2 — tahoemap/direction_view.py:275-281
- Code: `source_text(row, max_names)`: the first names and "(+k more)"; every member stays in `members`.
- Rule: A4 ("k of N" stated, full list kept).
- Disposition: KEEP - text states the count; the list is in the row. Area: surfaces.

### DIRECTION-124 — C1 — tahoemap/direction_view.py:289-400
- Code: `_sign`, `SIGN_RESPONSE_NOTE`, `sign_word` ("raises", "lowers", "strengthens", "weakens", "not inferred"),
  `TRAP_WORDS`, `sign_text` verbs ("may protect the cells", "makes them more sensitive"), `_prog(row) > 10` (a literal
  copy of NOTE_COABSENT_SETS).
- Rule: A5, D2, A3 (literal threshold).
- Disposition: DELETE. Area: surfaces.

### DIRECTION-125 — C3 — tahoemap/direction_view.py:403-462
- Code: `_RX_GENO`, `_RX_ALLELE` parse the group description text to rebuild "kind_text" ("mutation: response",
  "natural level ... (lineage-adjusted; a glimpse)").
- Rule: A5, A6 (identity by text).
- Disposition: DELETE - structured columns (kind, group key, sizes) replace parsing. Area: surfaces.

### DIRECTION-126 — C1 — tahoemap/direction_view.py:465-547
- Code: `grade_legend`, `caveat_lines`, `alert_reasons`, `note_reasons`, `caveat_reasons`, `support_reasons`,
  `all_reasons`, `kind_caveats`, `caveat_header` (texts stated once above a list).
- Rule: A5, A3.
- Disposition: DELETE - flag columns and registry texts. Area: surfaces.

### DIRECTION-127 — C2 — tahoemap/direction_view.py:550-569
- Code: `_short_label`: a reason without a short label is cut to 45 characters + "...".
- Rule: A4 (a cut without "k of N").
- Disposition: UNCAP - registry short texts; no truncation (or "45 of N characters" with the full text one click
  away). Area: surfaces.

### DIRECTION-128 — C1 — tahoemap/direction_view.py:572-638, 651-661
- Code: `alert_short`, `alert_long`, `notes_short`, `notes_long`, `support_short`, `support_long`, `texts`,
  `edge_line` ("TP53 → CDKN1A  [A]  TP53 activity raises ...  ⚠ ...").
- Rule: A5.
- Disposition: NUMBERS-ONLY - a comparison line prints group, target, contrast, T, p, q, n and flag ids. Area:
  surfaces.

### DIRECTION-129 — C9 — tahoemap/direction_view.py:641-648
- Code: `if np.isfinite(q) and q >= 0.10 and np.isfinite(qg) and qg < 0.10:` "q ... over the table, ... within its
  group": a literal copy of Q_SIG.
- Rule: hazard (duplicate constant), A3.
- Disposition: SCHEMA - the q cut is one constant in schema / common. Area: surfaces.

### DIRECTION-130 — C1 — tahoemap/direction_view.py:664-705, 1148-1153
- Code: `CONTROLS_CAVEAT` ("The estimate can be low when the real groups overlap other alterations, tissue programmes
  or each other"), `expected_text`, `more_text` ("12 more rows (5 of them with an alert ⚠)"), `counts_text` ("grade
  A 2, B 3, C 7"), `Direction.counts` by grade.
- Rule: A5.
- Disposition: NUMBERS-ONLY - counts by kind and q cut; "k of N shown". Area: surfaces.

### DIRECTION-131 — C4 — tahoemap/direction_view.py:708-718
- Code: `keep = cap_keep(alert, n)`: a capped list shows the n first rows and also the first n rows without an alert
  beyond them, so the alert flag decides which rows are shown.
- Rule: A3 (no row or order depends on a flag), A4.
- Disposition: UNCAP - a capped list shows the first n rows in the chosen numeric order and states "n of N"; the
  full list is one step away; flags never select rows. Area: surfaces.

### DIRECTION-132 — C3 — tahoemap/direction_view.py:82, 721-733
- Code: `order(df)`: mergesort by grade (A, B, C), q, -|contrast|, p, kind, `df["source"].astype(str)`,
  `df["target"].astype(str)`.
- Rule: A5 (grade first), A6 (names break ties).
- Disposition: LABEL-FREE - order by q (or |contrast|), then by group key and target key; ties marked. Area:
  surfaces.

### DIRECTION-133 — C9 — tahoemap/direction_view.py:737-760
- Code: `key = os.path.abspath(out)` for the cache.
- Rule: Windows constraint (normcase / realpath comparisons).
- Disposition: FIX - `os.path.normcase(os.path.realpath(out))`. Area: surfaces.

### DIRECTION-134 — C9 — tahoemap/direction_view.py:800-808, 1156-1188
- Code: older tables: `drug_effect = np.where(e.loc[miss, "reading"].str.contains(" lowers "), "lowers",
  "raises")`; `_ensure_tiers` re-tiers older tables; `_COABS` regex parses alert text.
- Rule: hazard (values derived by parsing prose), A5.
- Disposition: DELETE - comparisons_view reads one schema version; an older output gives a clear "rerun" message.
  Area: surfaces.

### DIRECTION-135 — C3 — tahoemap/direction_view.py:827-853
- Code: `_drugdoses`: target drug and dose taken from atlas/effects/drugdose.csv by target_dd, with a regex fallback
  on the target text "cells under DRUG DOSE".
- Rule: A6 (identity by text).
- Disposition: SCHEMA - target_dd (dd_key) is always present; no text fallback. Area: surfaces.

### DIRECTION-136 — C3 — tahoemap/direction_view.py:856-915, 771-772
- Code: `_collapse`: rows of one test merge into one display row; `pos = sorted(..., key=lambda j_:
  _natural(src[j_]))`: the first source by name carries source, source_col and reading of the merged row.
- Rule: A6.
- Disposition: LABEL-FREE - one row per (line set, target) already (DIRECTION-69); members listed in gene_key order.
  Area: surfaces.

### DIRECTION-137 — C1 — tahoemap/direction_view.py:918-989
- Code: `_merged`: alerts unioned and the reading rewritten, "any of them could be the cause".
- Rule: A5.
- Disposition: NUMBERS-ONLY. Area: surfaces.

### DIRECTION-138 — C1 — tahoemap/direction_view.py:1043-1107
- Code: look-ups `upstream` ("who probably acts on it"), `downstream`, `cells`, `for_drugdose`, `sensitivity`,
  `drug_targets`, `for_drug`, `gene_counts`.
- Rule: A5 ("upstream / downstream" read a direction into a comparison).
- Disposition: NUMBERS-ONLY - look-ups by gene as group member, as target, by drug-dose; names say what was
  compared. Area: surfaces.

### DIRECTION-139 — C3 — tahoemap/direction_view.py:1109-1115
- Code: `group(row)`: `self.groups[self.groups["description"] == _g(row, "group", "")]`: the group record is found
  by its description text.
- Rule: A6 (identity by text).
- Disposition: SCHEMA - join by group key. Area: surfaces.

### DIRECTION-140 — C3 — tahoemap/direction_view.py:1117-1146
- Code: `control_alerts`: for older controls.json, `self._edge_alert("genotype_response", "TP53", ...)` and source
  "KEAP1" by name.
- Rule: A1, A2.
- Disposition: XREF - control marks come from validate's control table only. Area: validate-genotype.

### DIRECTION-141 — C3 — tahoemap/direction_view.py:992-1041, 1191-1211
- Code: `_index`: positions by upper-case symbol and col; `_drug_keys(name)`: name and `tlib.salt_base(name)`
  upper-case.
- Rule: A1 does not apply (a search of finished rows by name, after the numbers).
- Disposition: KEEP - name search is a surface look-up; it never changes a value. Area: surfaces.

## docs/direction.md

### DIRECTION-142 — C1 — docs/direction.md:1-28
- Code: "# Direction: which gene probably acts on which"; grades "strong", "a glimpse"; "the strongest evidence ...
  recorded mutations".
- Rule: A5, brief 3.5.
- Disposition: DELETE - replaced by docs/comparisons.md (statistics and definitions). Area: harness-docs.

### DIRECTION-143 — C7 — docs/direction.md:30-45
- Code: "build → effects → tensor → reference → tables → embed → relations → graph → direction → validate ..."; "The
  direction stage reads the reference stage's drug classes and ChEMBL mechanisms ... and gene coordinates".
- Rule: brief 3.3 (comparisons runs before reference and xref; numeric stages never read them).
- Disposition: SCHEMA - the stage order and reads of brief 3.3. Area: harness-docs.

### DIRECTION-144 — C9 — docs/direction.md:46-63
- Code: "3.3 minutes and a 1.7 GB peak ... at direction version 2", "about 6-7 minutes and 1.3-1.8 GB ... version
  4", "the memory stays bounded whatever the number of genes", "well under 0.1 GB of disk", all at 16,643 genes.
- Rule: hazard (numbers for another width and version; false with all G tokens and every test written).
- Disposition: FIX - figures measured at G = 62,713 by test_scale, filled in by the integration round. Area:
  harness-docs.

### DIRECTION-145 — C9 — docs/direction.md:52-56
- Code: "Without the metadata (or without relations, drug targets or cell numbers) the kinds of evidence that need
  it have nothing to test, and the stage still finishes."
- Rule: hazard (documents silent skips).
- Disposition: FIX - document info.json `inputs_used` and the failures (DIRECTION-18/19). Area: harness-docs.

### DIRECTION-146 — C4 — docs/direction.md:71-137
- Code: "ORDER grade first"; the cap rule ("the N strongest and any of the N strongest without an alert beyond");
  vault caps 12 / 15, map 8; map arrow styles "grade A thick, B thin, C dashed", heads by sign; neighbourhood 3,000
  pairs chosen by the cap rule; look-ups 10 rows.
- Rule: A3, A5, D2.
- Disposition: DELETE - the surfaces section of docs/comparisons.md describes numeric orders and "k of N". Area:
  surfaces.

### DIRECTION-147 — C6 — docs/direction.md:71-137 (review dossiers)
- Code: the review dossiers listed among the places that show arrows.
- Rule: D3 (the review layer is deleted).
- Disposition: DELETE. Area: harness-docs.

### DIRECTION-148 — C1 — docs/direction.md:139-240
- Code: "How to read an arrow", "What 'direction' means here", "What an arrow does not say" (worked line with
  grade, sign words, alerts; "KMT2D, CTNNB1 ... could be the cause").
- Rule: A5.
- Disposition: DELETE. Area: harness-docs.

### DIRECTION-149 — C1 — docs/direction.md:242-363
- Code: the genotype section: allele groups, null / inflation, "TP53-mutant lines resist DNA damage", "most
  KRAS-mutant lines are pancreatic", other alterations "X could be the cause", false shares, examples.
- Rule: A5, D2.
- Disposition: NUMBERS-ONLY - docs of the genotype xref table (definitions of groups, the test, the columns).
  Area: validate-genotype.

### DIRECTION-150 — C1 — docs/direction.md:335-342
- Code: "genes absent from the same lines are 109 times more often within 50 kb ... 1.7 times": figures from an
  earlier run stated as fact.
- Rule: A5, brief section 1 ("done by code").
- Disposition: DELETE. Area: harness-docs.

### DIRECTION-151 — C1 — docs/direction.md:365-407
- Code: "Natural knockouts" section.
- Rule: A5.
- Disposition: NUMBERS-ONLY - "low-count line sets": definition, test, columns. Area: harness-docs.

### DIRECTION-152 — C7 — docs/direction.md:409-456
- Code: "Drug targets" section (classes, poisons, ChEMBL, top-j, grades).
- Rule: D2, brief 3.6.
- Disposition: XREF - docs of the drug-target xref table; the suite lists documented as off by default. Area:
  reference-xref.

### DIRECTION-153 — C1 — docs/direction.md:458-487
- Code: "Natural levels ... a glimpse": level and level_sensitivity.
- Rule: A5.
- Disposition: NUMBERS-ONLY - definitions of the correlations, covariates, calibration and its twin. Area:
  harness-docs.

### DIRECTION-154 — C6 — docs/direction.md:489-652
- Code: "What changed in version 5": "Two independent reviews of the real results found readings, signs and grades
  the evidence did not support"; D1 trap classes from drug_classes.json; D3 justified by FKBP5 and MAP2K1 ("TAK-733
  inactive"); D5 grade A rules from ZMAT3, DDB2, GRIN2C ("would demote the core p53 targets CDKN1A, RRM2B and FDXR");
  D7 named lines; D10 "15.2% vs 2.6%"; D17 translation-inhibitor class from drug_classes.json.
- Rule: brief section 1 ("I do not want an AI to be re-adding things"), A1 (rules tuned on named results), A5, 3.6.
- Disposition: DELETE. Area: harness-docs.

### DIRECTION-155 — C3 — docs/direction.md:654-694
- Code: "What changed in version 6": TP53 -> GRIN2C, ACTA2, EDA2R as the reasons for BASE_ABSENT_A and
  CODELETION_BP; "a reader who saw the earlier published arrows".
- Rule: A1, A5.
- Disposition: DELETE. Area: harness-docs.

### DIRECTION-156 — C1 — docs/direction.md:696-808
- Code: "How to read a grade" ("strong", "worth taking seriously", "a glimpse", "A lead to check, not a finding")
  and the tiers table (alerts, notes, caveats, support).
- Rule: A5, A3.
- Disposition: DELETE - docs/flags.md is generated from the registry. Area: harness-docs.

### DIRECTION-157 — C5 — docs/direction.md:810-826
- Code: "How many tests, and which q": the BH families per kind, q_group within a group.
- Rule: D1 (twins should be documented beside).
- Disposition: KEEP - rewritten for comparisons' families (one per kind, every test written), with the twins.
  Area: harness-docs.

### DIRECTION-158 — C3 — docs/direction.md:828-921
- Code: "Controls: how much to trust it": TP53 / KEAP1 / Adagrasib named controls, "right sign", and the results of
  the synthetic data (plants recovered).
- Rule: A1, A5.
- Disposition: XREF - controls documented in docs/validate.md as xref computations with numbers; synthetic
  results come from the test harness, not prose. Area: validate-genotype.

### DIRECTION-159 — C9 — docs/direction.md:923-955
- Code: "The files": a hand-written list of every column of edges.parquet, groups.parquet, selectivity.parquet,
  gene_tests.parquet, controls.json, info.json.
- Rule: brief 3.2 (one FileSpec per file; docs generated).
- Disposition: SCHEMA - generated from schema.py. Area: harness-docs.

### DIRECTION-160 — C9 — tests/test_direction.py:1-2124
- Code: tests/test_direction.py, tests/fixtures/direction_v6_seed0.tsv and tests/checks.py (direction_checks,
  vault_direction, map_direction): the stage's tests compare grades, signs, readings and tiers against a fixture
  TSV (v2, v5, v6 fixtures present) and check the vault / map arrow pages.
- Rule: brief 3.7 (each package has its rules test: test_comparisons), 3.5.
- Disposition: TEST - replaced by tests/test_comparisons.py (relabel invariance, every test written, twins, schema)
  and the xref tests; the direction fixtures are deleted with the module. Area: harness-docs.

# Dependencies

## What direction.py and direction_view.py import
- direction.py: `mechanisms` (as MX: `classes_by_drug`, `drug_classes`, `drug_mechanisms`, `class_info`,
  `trap_class`, `DESTAB`, `action_direction`, `_targets_match` (private), `CLASS_COLUMNS`, `MECH_COLUMNS`;
  `SALT_WORDS`, `molecule_key`); `tlib` (as T: `salt_base`, `read_tables`); `common` (`folder`, `has_artifact`,
  `log`, `replace_file`, `stable_seed`, `stamp_stage`, `write_json`, `write_parquet`); `tensor.AMB_FRAC`; `tables`
  (`dd_flags_of_record`, `line_selectivity`, `selective_mask`, imported inside functions); third party: numpy,
  pandas, scipy (sparse, stats, special.gammaln, stats.rankdata), pyarrow.parquet, threadpoolctl (optional), psutil
  (optional), resource (POSIX).
- direction_view.py: `tlib` (`salt_base`), `common` (`ALERT`, `ALERT_ASCII`, `ARROW`, `ARROW_ASCII`, `Q_ZERO`,
  `ascii_signs`, `cap_keep`, `printable`).
- Comparisons needs from the contract: `keys` (gene_key, line_key, dd_key, label_free_seed, compound_halves),
  `common.chunk_size` / `mem_need` / `disk_need`, `flags` (mask, registry ids for in_growth_analysis, small n, pooled
  z = 0, the response-correction flags), `schema` (FileSpecs of every comparisons file). It must not import
  mechanisms or read reference/ or xref/ (DIRECTION-03, -21, -22).

## Names other modules import from direction / direction_view
- query.py:99 (`DV`): CAVEAT, CAVEAT_SHORT, GRADES, KINDS, KIND_SHORT, ORDER, SIGN_RESPONSE_NOTE, alert_long,
  alert_short, arrow, ascii_signs, cap, caveat_header, counts_text, edge_line, grade_legend, kind_text, load,
  more_text, notes_long, notes_short, sign_text, sign_word, support_long, support_short.
- vault.py:135 (`DV`): CAVEAT, CAVEAT_SHORT, CONTROLS_CAVEAT, DRUGDOSE_TARGETS, GRADES, KINDS, KIND_SHORT,
  KIND_WORDS, MIXED, SELECTIVITY, _labels, alert_reasons, alert_short, cap, caveat_header, caveat_lines,
  counts_text, grade_legend, kind_text, load, more_text, note_reasons, notes_short, q_text, sign_text, source_text,
  support_reasons, support_short.
- html_map.py:291 (`DV`): CAVEAT, CAVEAT_SHORT, GRADES, GRADE_SHORT, GRADE_WORDS, KINDS, KIND_SHORT, KIND_WORDS,
  ORDER, RESPONSE, SENSITIVITY, _sign, alert_short, caveat_header, caveat_lines, kind_text, load, note_reasons,
  notes_short, q_text, sign_text, sign_word, source_text; its JavaScript mirrors the cap rule and the arrow styles.
- validate.py:2239 (`_direction_section`, 2232): CAVEAT, CONTROLS_CAVEAT, GRADES, expected_text, load; DIR_GRADES
  (2151); reads direction/controls.json; its truth set 'direction'.
- review/dossier.py:58 (deleted with the review layer, D3): ARROW, CAVEAT, CAVEAT_SHORT, RESPONSE,
  SIGN_RESPONSE_NOTE, alert_reasons, alert_short, arrow, cap, caveat_header, counts_text, edge_line, grade_legend,
  more_text, note_reasons, notes_short, support_reasons, texts. review/fake.py and review/verify.py name the stage.
- explorer.py: `from . import direction as Dm` (2512: EDGE_DOCS, GROUP_DOCS, SELECTIVITY_DOCS, GENE_TESTS_DOCS);
  `from .direction_view import _drug_keys` (2123, 2137); `Direction` (2148); file plan lines 302-311 and the reads
  at 1177, 1305-1371 (groups.js, dtest / dtestx, direction_controls).
- tests/test_direction.py (as Dm): VERSION, KINDS, Q_SIG, FULL_SIDE, LEVEL_DIR_P, FALSE_SHARE_ALERT, the NOTE_*
  thresholds, TIER_COLS, TRAP_NAMES, DRUG_ALERT, TISSUE_ALERT, PRECISION_ALERT, `_bh`, `_bh_cut`, `_dd_label`,
  `_drug_target`, `_gap`, `_join`, `_level_direction`, `_load`, `_masked_corr`, `_molecule_key`, `_r_cut`,
  `_r_to_t`, `_split_targets`, `allele_change`, `reason_tier`, `topj_p`; (as DV) load, all_reasons, alert_reasons,
  cap, sign_text, texts, edge_line, counts_text, caveat_header, ascii_signs.

## Files the stage writes and who reads them
- direction/edges.parquet: direction_view (all surfaces through it), explorer (d/g dir, d/dg edges, d/dr dir),
  query, vault, html_map, validate (through DV.load), tests (checks.direction_checks, test_direction,
  test_explorer, test_explorer_browser, test_surfaces, test_fix_back, test_review).
- direction/groups.parquet: direction_view, explorer (groups.js, d/dg groups, d/l grp), vault, query.
- direction/gene_tests.parquet: explorer (g.dtest, groups.dtestx), query.py:1185, vault.py:2975.
- direction/selectivity.parquet: explorer (d/dr sel), query.py:2006, vault.py:2982.
- direction/controls.json: direction_view, validate, explorer (direction_controls), vault.
- direction/info.json: direction_view, query.py:2414 and vault.py:4597 (heavily_mutated_lines), explorer
  (core.js meta; explorer_app/js/80_gene.js:1780 reads `tests`), export.
- direction/README.md: explorer (docs.js), export.
- stages/direction.json (stamp): cli (stage plan), export, tests (test_export, test_windows).
- Other code naming the stage: common.STAGES (33) and its comment (25), cli.STAGE_MODULE (44), cli stage call
  (554-557), cli.HARDLINK_DIRS (648), export.FOLDERS (63) and its text (116-120) and stage map (551), links.GENE_TABS
  "direction" (34) and the group page (158), explorer DOC_FILES (365) and info list (368).

## What comparisons and the xref parts must provide instead
- comparisons (numeric, before reference): group comparisons over low-count line sets and random line sets
  (response with its uncorrected twin, baseline, cell numbers, response strength), level correlations (adjusted and
  unadjusted twins) and level-cell-number correlations; every test written with keys, n per side, T, p (pooled,
  own, empirical twins), q, log10_q; the per-gene selected drug-doses; the correction factors; the set-overlap
  table; the null-control and pseudo-set counts; info.json with inputs_used.
- xref genotype part (validate-genotype): `genotype_comparisons` from the cell-line metadata (groups, alleles,
  hotspots with citations, co-occurrence, heavy lines, organ strata and enrichment) using comparisons' arrays and
  test function; positive controls with numbers only.
- xref crossref part (reference-xref): `drug_target_comparisons` (classes from Tahoe's targets and ChEMBL, the top-j
  statistic), gene coordinates and distances, listed-target membership, suite lists (drug classes, p53 / NRF2 /
  DNA-damage lists) only with `--with-suite-lists`.

## Order of changes
- The contract (keys, flags registry, schema, chunk_size, mem_need) comes first; comparisons cannot be label-free
  without keys (DIRECTION-26, -32, -33, -35, -38, -57, -86, -100, -101).
- The core must keep every token and write arrays in gene_key / line_key order before comparisons can test all G
  tokens with position-based draws (DIRECTION-10, -57).
- comparisons.py and the xref parts land in one round (round 5); in the same round `direction_view` stays importable
  as a shim (DIRECTION-117) or query, vault, html_map, validate and explorer are converted together; review/dossier
  is deleted (D3) before or with it.
- After comparisons lands: remove "direction" from common.STAGES, cli.STAGE_MODULE, cli.HARDLINK_DIRS,
  export.FOLDERS, links.GENE_TABS (or rename the tab) and explorer's file plan, in the rounds of their owners
  (contract, surfaces, explorer-export), with requests filed in plan/requests/.
- tests/test_direction.py and the direction fixtures are removed when tests/test_comparisons.py lands (harness).
