# Audit, group 'validate-reference': tahoemap/validate.py and tahoemap/reference.py

Base: branch `finalized`, commit e9ae868 (= e1e107c plus plan/). Files read completely, line by line:
`tahoemap/validate.py` (3,157 lines, stage `validate`, VERSION 9) and `tahoemap/reference.py` (1,472 lines, stage
`reference`, VERSION 3). Helpers they call were read where a computation depends on them: `common.py` (ARTIFACT_FLAGS,
has_artifact, marked_names, stable_seed, fmt_q, write_json, write_csv, replace_file), `embed.capped` (embed.py:167-177),
`tables.cc_rule` / `cc_cleared` / `dd_flags_of_record` (tables.py:299-320, 1018-1026; CC_SAFETY = 2.0, CC_SHARE_MAX =
0.5, LFC_MIN = log2(1.2) = 0.263034), `relations.expressed_mask` (relations.py:261-282), `tlib.salt_base`
(tlib.py:587-591), `graph.py` (module_pooled_z.npy, nodes.parquet columns), `tahoemap/data/control_sets.json`
(19 sets, 2 opposite pairs, 5 line controls). `mechanisms.py` (drug classes, ChEMBL matching rules) is audited in
`plan/spec/audit/tables.md` part B (MI-01..MI-08, TABLES-115..TABLES-135); items here refer to it where validate or
reference call it.

Symbols: n = genes in the vector space (`embed/included_cols.npy`), gK = gene columns of the effects stage (at
e1e107c the kept genes, pooled CPM >= 2 and a usable symbol; after the core conversion G = 62,713 tokens), Dn =
drug-dose rows of `atlas/effects/drugdose.csv` (~1,131, drug wells only), Dr = drugs (379), L = lines (50), M =
modules of the nodal map, S = gene sets collected by validate, U = n x k unit gene vectors (k = embed dims, 64 by
default). One float32 Dn x G array = 1,131 x 62,713 x 4 B = 284 MB.

Randomness: validate draws random gene pairs, random gene sets and label shuffles with numpy `default_rng` seeded by
`common.stable_seed` (blake2b of '|'-joined parts, 8 bytes). Seeds are built from constant strings and sizes except the
line-control seeds, which include a control's name (VALIDATE-REFERENCE-84). The draws are positions in the order of
`embed/included_cols.npy` (gene column order), so a reordering of genes changes the draws (VALIDATE-REFERENCE-14, -15).
reference.py uses no random numbers; its matching ties follow gene column order, GTF / HGNC file order or ChEMBL's
server answer order (items below).

---

# Part 1. Analysis inventory

Every computation the two files perform, in the order the stage runs it. "Outputs" names the file and its columns.
Constants are given with their values and where they are defined.

## A. tahoemap/validate.py (stage `validate`, VERSION 9)

Entry: `run(out, truth=None, n_random=20000, n_null=200, site_url=None)`.

Constants (validate.py:83-158): VERSION = 9; N_RANDOM = 20,000; N_NULL = 200; NULL_SOURCES = (control, hallmark,
synthetic); NULL_POOL = 4,000; MIN_SET = 5; LABEL_Q = 0.05; LABEL_MIN_OVERLAP = 3; LABEL_MAX_SET = 300; CURATED_FIRST =
True; LABEL_STRONG_Q = 0.01; LABEL_STRONG_FOLD = 5.0; LABEL_GENES = 5; DRIVER_TOP_DD = 10; DRIVER_MIN_Z = 3.0;
DRIVER_MIN_DRUGS = 3; DRIVER_MAX_SHARE = 0.25; READSHARE_MODULE_SHARE = 0.2; LINEAGE_MAX_SHARE = 0.6; LINEAGE_CORE =
0.5; ORGAN_P = 0.05; CHRY_ANY = 3; CHRY_MIN = 2; CHRY_SHARE = 0.1; TAG_READSHARE / TAG_LINEAGE / TAG_CHRY (texts);
TL_WORDS (text); TL_CANDIDATE = /protein synthesis|ribosom/i; TL_NOT = /bacteri/i; TL_TAHOE = 'Protein synthesis
inhibitor'; NB_TABLE_MAX = 200; LINE_PERM = 2,000; NOVEL_TOP = 25; NOVEL_LINEAGE (8 relations columns);
LINEAGE_P_STRONG = 0.01; GBA_Q = 0.01; GBA_COS = 0.5; GBA_MIN_ANNOT = 3; GBA_PER_GENE = 5; OPP_COS = -0.1; TOGETHER =
0.5; MIX_K = 5; MIX_APART = 0.25; ENRICH_KEEP_P = 0.05; TOP_DD = 5; ALERT = '⚠'; CC_FLAG = 'cell-cycle shift'; NO_MOA =
{'', 'nan', 'none', 'unclear', 'unknown'}; CONTROL_JSON = tahoemap/data/control_sets.json; SYNTH_OPPOSITE (3 planted
pairs); SOURCES_ORDER = {control: 0, synthetic: 1, hallmark: 2, reactome: 3}; PLURAL_NOUNS (36 words, 965-969);
SET_SOURCES = (control, hallmark, reactome); DIR_KIND_WORDS, DIR_GRADES (2140-2152).

### AV-01 Stage entry and the files read - validate.py:2967-2986; cli.py:558-563
- Called by the cli with `site_url` (and `truth` from `--truth`, tests only). Sets
  `warnings.filterwarnings("ignore", category=RuntimeWarning)` for the process (2972). Folder `OUT/validation/`.
- Reads: `embed/` included_cols.npy, genes.parquet (symbol, evidence_flagged_only), gene_unit.npy,
  gene_unit_half1.npy, gene_unit_half2.npy, drug_vectors.npy, drugs.parquet (drug, moa_fine, n_sig_genes, trusted,
  alert), info.json (min_active); `graph/` nodes.parquet (col, module, arm, axis_proj, x, y, xs, ys), modules.parquet
  (top_plus, top_minus, covariate_tag), module_pooled_z.npy; `atlas/effects/` drugdose.csv (via
  common.read_effects_index: drug, dose, flags, S_PHASE_lfc, G2M_PHASE_lfc, salt_base, moa_fine), DD_z.npy, DD_lfc.npy;
  `tables/` genes.parquet (col, cc_slope_S, cc_slope_G2M, n_lines_expressing), lines.parquet (line, cell_name, Organ,
  driver_changes, tp53_status), drugs.parquet, drugdoses.parquet (dd, drug, dose, flags, salt_base, moa_fine, nb_*),
  drug_line_response.parquet, line_effects.parquet (symbol, line, baseline_cpm), info.json (neighbour_rule,
  dmso_sign_changes); `tensor/line_measured.npy` (via relations.expressed_mask); `relations/` gene_relations.parquet,
  info.json (novel_blocked_by); `reference/` annotations.parquet (col, name, hgnc_symbol, prev_symbols, chrom),
  gene_sets.parquet (source, set, col, symbol, set_size), and through relations / mechanisms paralogues.parquet,
  drug_annotations.parquet, drug_mechanisms.parquet, drug_classes.parquet; `direction/` through direction_view.load;
  `tahoemap/data/control_sets.json`, `tahoemap/data/drug_classes.json` (through mechanisms); `truth`
  (ground_truth.json).

### AV-02 Gene name look-up - `_name_index` validate.py:240-265
- Inputs: embed/genes.parquet `symbol` (row = gene col 0..gK-1), reference/annotations.parquet `hgnc_symbol`,
  `prev_symbols` (reindexed to 0..gK-1), `included` (col in the space).
- Computation: three layers in precedence order, names upper-cased: (1) HGNC approved symbol -> col, (2) Tahoe symbol
  -> col, (3) every '|'-split previous symbol -> col, used only when the name maps to exactly one col. A name set by an
  earlier layer is not replaced. A name on several cols -> `(sorted included cols or sorted cols)[0]` (the lowest
  included col).
- Output: dict upper-case name -> one col (in memory).

### AV-03 Gene sets collected - `_collect_sets` validate.py:269-321
- control: `control_sets.json["sets"]` (19 sets: P53_TARGETS_UP, DREAM_G2M_DOWN, E2F_G1S, PROTEASOME,
  CHOLESTEROL_SYNTHESIS, UPR_ER, ISR_ATF4, HEAT_SHOCK, NRF2, MAPK_OUTPUT, INTERFERON, RIBOSOME_BIOGENESIS,
  IMMEDIATE_EARLY, GLUCOCORTICOID, AHR, METALLOTHIONEIN, HYPOXIA, NFKB, SREBP1_LIPOGENESIS): genes matched through
  AV-02; n_listed = listed genes, n_found = distinct matched cols, cols = matched cols in the space, names = listed
  names upper-cased; label = short_name(name). `opposite_pairs` (2: P53_TARGETS_UP / DREAM_G2M_DOWN, ISR_ATF4 /
  RIBOSOME_BIOGENESIS) with their notes.
- hallmark / reactome: rows of reference/gene_sets.parquet with source in {hallmark, reactome} (hgnc_group is not
  read), grouped by (source, set) in sorted order; cols = distinct cols in 0..gK-1; inc = cols in the space; the set
  is kept only when len(inc) >= MIN_SET = 5; n_listed = max(set_size) (genes listed at the source), n_found = len(cols);
  label = short_name(name, source) (Reactome names unchanged).
- synthetic (only with truth): ground_truth.json `extra_not_in_panel_spec["synthetic gene sets"]`, matched like the
  control sets; opposite pairs SYNTH_OPPOSITE when both arms exist.
- short_name (186-207): strips 'HALLMARK_', splits on '_', maps tokens through _TOKENS (16 entries), keeps tokens in
  _UPPER (27 entries) or with a digit and <= 6 characters, lower-cases the rest.
- Output: list of set dicts {key, source, set, label, note, n_listed, n_found, cols, names}; opposite list.

### AV-04 The vector space, map spread and background pairs - `_Space` validate.py:325-374
- U = embed/gene_unit.npy rows `inc` as float32, NaN replaced by 0 (340-341); U1, U2 = the two half spaces when
  gene_unit_half1/2.npy exist (342-347). Positions `pos[col]` = index in `inc` or -1.
- graph/nodes.parquet reindexed on inc: module (missing -> 0), arm (missing -> ''), axis_proj (missing -> 0), xy =
  (x, y), xys = (xs, ys).
- spread = sqrt(nansum(nanvar(xy, axis=0))) (population variance per axis); spread_s the same on xys.
- mod_share[m] = #genes in module m / n; p_same_module = sum over m >= 1 of mod_share[m]^2 (two random genes share a
  module, module 0 = unassigned excluded).
- Background pairs: rng = default_rng(stable_seed("validate", "random pairs")); a = rng.integers(0, n, N_RANDOM);
  b = (a + rng.integers(1, n, N_RANDOM)) mod n (b != a); c_i = U[a_i] . U[b_i] (float64); bg_cos = sort(c), bg_abs =
  sort(|c|). Pairs are drawn with replacement, positions in included_cols order.
- Memory: U n x k float32 (n = 62,713, k = 64: 16 MB).

### AV-05 AUROC, BH and the mean pair cosine - validate.py:162-183, 398-405
- `_auroc(pos, neg_sorted)` = (sum_i #{neg < pos_i} + 0.5 sum_i #{neg == pos_i}) / (|pos| |neg|); non-finite pos
  dropped; NaN when either side is empty (Mann-Whitney U / (n1 n2), ties 1/2).
- `_bh(p)`: o = mergesort order of p; r = p[o] n / (1..n); r = reverse cumulative minimum; q[o] = min(r, 1).
- `_mean_pair_cos(V)` = (|sum v|^2 - sum |v|^2) / (m (m - 1)) over the m rows (float64); NaN when m < 2.

### AV-06 Random-set null of a set's AUROC - `_Space.null` validate.py:376-395; used at 424-427
- pool = sorted(rng.choice(n, min(n, NULL_POOL), replace=False)) with rng seed stable_seed("validate", "null pool");
  Gp = U[pool] U[pool]^T float32 (4,000^2 x 4 B = 64 MB).
- Per set size s (cached): rng seed stable_seed("validate", "null", s); n_null draws of s pool members without
  replacement; a1[i] = AUROC(within-pair cos of the draw, bg_cos); a2[i] = AUROC(|cos|, bg_abs).
- p_random_sets_cos = (1 + #{a1 >= auroc_cos}) / (1 + n_null); p_random_sets_abs likewise. Computed only for sources in
  NULL_SOURCES (control, hallmark, synthetic) and when n_in_space <= min(n, NULL_POOL) // 2 (2,000); else NaN.
  Floor 1 / 201 = 0.004975.

### AV-07 Per-set metrics - `_set_metrics` validate.py:408-436; run 2988-2994
- p = positions of the set's cols in the space; n_in_space = |p|. When n_in_space >= 2: c = upper-triangle entries of
  U[p] U[p]^T (float64); mean_cos, median_cos; frac_pos = mean(c > 0); auroc_cos = AUROC(c, bg_cos); auroc_abs =
  AUROC(|c|, bg_abs); mean_cos_half1 / half2 = `_mean_pair_cos(U1[p])`, `(U2[p])`; p_random_sets_* (AV-06).
- Modules: m = module[p]; among members with m > 0: top_module = argmax of bincount (ties -> lowest module number);
  top_module_share = count(top) / n_in_space (module-0 members in the denominator); top_module_genome_share =
  mod_share[top]; top_module_arm_share = max(#'+', #'-') / #members in top.
- Defaults when n_in_space < 2: NaN statistics, top_module 0.

### AV-08 Set means over drug-doses and the best drug-doses - validate.py:439-444, 477-488, 491-561
- Functions: `_set_means` 439-444, `_flags_of_record` 477-488, `_best_drugdoses` 491-561.
- Inputs: atlas/effects/DD_z.npy[:, :gK] (Dn x gK, read through a memory map into a float32 array), drugdose.csv
  (drug, dose), the flags of record (tables.dd_flags_of_record: tables/drugdoses.parquet flags when tables >= 5, else
  drugdose.csv flags; on any exception drugdose.csv flags).
- M = sparse gK x S membership of the cols in the space. mean[s, d] = sum over finite Z[d, g], g in s / #finite (NaN
  when none): `(M^T X^T) / (M^T F^T)` with X = Z (NaN -> 0), F = isfinite(Z) as float32.
- Flag tokens = flags split on '; '; art = tokens in common.ARTIFACT_FLAGS (toxic, transcription drop, cell-cycle shift,
  unreliable plate only, position not correctable, position correction uncertain, wells disagree, like a neighbouring
  well); nbtop = 'like a neighbouring well (top dose)' (NB_TOP) present; tl = TL_DD (translation inhibitor) present; cc
  = 'cell-cycle shift' among art. alert[s, d] = (an art token other than cell-cycle shift) or (cc and not
  cleared[s, d]) (when AV-09 is unavailable: or cc).
- Order per set: finite drug-doses by mean descending (mergesort: ties keep drugdose.csv row order). up =
  `embed.capped(order, ~alert, TOP_DD)`, down = the same on the reversed order. capped(order, ok, n) = the first n items
  plus the first n items with ok True wherever they fall, in ranked order.
- Entry text: `'{drug} {dose} uM ({mean:+.1f}[, ⚠ ]{art tokens}[, cell-cycle shift, explains ~{round(100 share)}%
  of this change][, like a neighbouring well (top dose)][, translation inhibitor: rise may be mRNA stabilisation])'`
  (the last only in raise lists); entries '; '-joined.
- best_dd_up_n_alert / best_dd_down_n_alert = alerted entries shown. best_dd_up_without_tl: when a TL drug-dose is
  among the first TOP_DD of the up order, the capped list of the order without TL drug-doses; else ''.
- Memory: Z, F and the NaN-free copy: 3 x Dn x gK x 4 B (0.85 GB at gK = 62,713), not chunked.

### AV-09 Cell-cycle shares of a set's mean change - `_cc_shares` validate.py:447-474
- Runs when a drug-dose carries 'cell-cycle shift', tables/genes.parquet has col, cc_slope_S, cc_slope_G2M, drugdose.csv
  has S_PHASE_lfc and G2M_PHASE_lfc and tables.cc_rule imports; else None.
- mS[s], mG[s] = set means of cc_slope_S, cc_slope_G2M; for flagged rows d: S_d = S_PHASE_lfc, G_d = G2M_PHASE_lfc;
  Lm[s, d] = set mean of DD_lfc[d, :gK]; pred = mS S_d + mG G_d.
- cc_rule (tables.py:309-320): share = min(|pred| / |Lm|, 1) when sign(pred) = sign(Lm) and Lm != 0, else 0; NaN when
  either is missing. cleared = finite(share) and CC_SAFETY x share < CC_SHARE_MAX and |Lm| (1 - CC_SAFETY x share) >=
  LFC_MIN (2.0, 0.5, 0.263034).
- Outputs: share (S x Dn, NaN outside flagged rows), cleared (S x Dn bool); used in AV-08 texts and alerts only.

### AV-10 control_sets.csv - run validate.py:2988-3005
- One row per collected set: source, set, label, note, n_listed, n_found, n_in_space, mean_cos, median_cos, frac_pos,
  auroc_cos, auroc_abs, p_random_sets_cos, p_random_sets_abs, mean_cos_half1, mean_cos_half2, top_module,
  top_module_share, top_module_genome_share, top_module_arm_share, best_dd_up, best_dd_down, best_dd_up_n_alert,
  best_dd_down_n_alert, best_dd_up_without_tl.
- Row order: SOURCES_ORDER (control, synthetic, hallmark, reactome), then auroc_cos descending, NaN last (mergesort).

### AV-11 Opposite pairs - `_opposite` 589-622, `map_mixing` 565-586, `_reading` 625-659, run 3007-3023
- For each listed pair (a, b) whose two sets were collected: pa, pb = positions; genes in both are removed from both
  (n_shared_dropped). n_a, n_b.
- C = U[pa] U[pb]^T; mean_cross_cos, median_cross_cos; frac_cross_neg = mean(C < 0); auroc_anti = AUROC(-c, -bg_cos
  reversed) = P(cross cos < random-pair cos), ties 1/2; mean_cross_cos_half1/2 = (sum U1[pa]) . (sum U1[pb]) / (n_a
  n_b) (U2 likewise); within_cos_a/b = `_mean_pair_cos`; share_same_module = mean over cross pairs of (module equal and
  > 0); random_same_module = p_same_module; share_opposite_arms_in_same_module = mean over same-module cross pairs of
  (arm differs); nodal_centroid_dist = |mean xy[pa] - mean xy[pb]| / spread; signed_centroid_dist the same on xys /
  spread_s.
- map_mixing(xy, ia, ib, k = MIX_K = 5): rows with finite coordinates; NaN when a side has < 2; kk = min(k, n - 1);
  kk + 1 nearest neighbours (sklearn NearestNeighbors, Euclidean) among the union, the first (self) dropped; other =
  share of the kk neighbours from the other set; expect = |other set| / (n - 1); r = other / expect; result = (mean r
  over a + mean r over b) / 2. nodal_mixing on xy, signed_mixing on xys.
- `reading`: text by thresholds -0.1 (630, a literal), OPP_COS / 3 = -0.0333, OPP_COS = -0.1; together = centroid
  distance <= TOGETHER (0.5) and nodal_mixing > signed_mixing; apart = signed_mixing <= MIX_APART (0.25).
- Output opposite_pairs.csv: source, a, b, note, n_a, n_b, n_shared_dropped, mean_cross_cos, median_cross_cos,
  frac_cross_neg, auroc_anti, mean_cross_cos_half1, mean_cross_cos_half2, within_cos_a, within_cos_b,
  share_same_module, random_same_module, share_opposite_arms_in_same_module, nodal_centroid_dist, signed_centroid_dist,
  nodal_mixing, signed_mixing, reading.

### AV-12 Module enrichment - `_enrichment` 663-699, `_enrichment_table` 721-742; run 3026-3028
- Units: for m = 1..M with members: (m, 'all', members), (m, '+', + arm), (m, '-', - arm) when the arm has >= 2 genes.
- Tested sets: collected sets with >= MIN_SET = 5 genes in the space and source != synthetic.
- O = Au Bs (overlap counts; dense units x sets int64); P = 1 where O = 0, else hypergeom.sf(O - 1, n, n_set, n_unit)
  (P(X >= O), universe = the n genes in the space); Q = BH over every unit x set entry (P = 1 entries included).
- Rows kept: O >= 2 and (P <= ENRICH_KEEP_P = 0.05 or Q < LABEL_Q = 0.05). expected = n_unit n_set / n (rounded to 3
  decimals), fold = O / expected (3 decimals), genes = overlapping symbols by |axis_proj| descending; internal `_cols`
  and `_n_listed`. Rows sorted (module, arm all/+/-, p), mergesort.
- Output module_enrichment.csv: module, arm, n_unit, source, set, set_label, n_set, overlap, expected, fold, p, q,
  genes.
- Memory: O, P, Q dense: (3 M) x S x 8 B each (at M = 235 and S = 3,000: 705 units x 3,000 sets x 8 B = 16.9 MB
  each).

### AV-13 Read-sharing groups and independent overlap - validate.py:745-784, 1104-1110
- Pairs: relations.read_sharing_pairs (reference/paralogues.parquet identity >= READSHARE_PID = 95, HGNC pseudogene and
  parent, read-through parts; SPACE-74). Union-find over pairs whose two genes are both members; groups of >= 2,
  ordered by (-size, first col).
- independent_overlap(cols) = shared genes with each group counted once.
- module_readshare: read_sharing_genes ('A, B, C | D, E'), read_sharing_n (members in a group), n_genes, groups,
  group_of.

### AV-14 Set label candidates, strong / weak, the chosen set - validate.py:787-843
- label_candidates: enrichment rows with q < LABEL_Q (0.05) and overlap >= LABEL_MIN_OVERLAP (3); independent =
  AV-13; weak when q >= LABEL_STRONG_Q (0.01) or fold < LABEL_STRONG_FOLD (5.0) or independent < 3; weak_why texts
  (fmt_q).
- choose_set: when CURATED_FIRST and a control candidate is not weak, only control candidates; then rows with n_set <=
  LABEL_MAX_SET (300) when any; then sort by (p rounded to 4 significant digits, SOURCES_ORDER, n_set, n_listed (NaN ->
  1e9), -overlap, set name, arm all/+/-) and take the first.
- weak_text: 'weak: {short} ({overlap} of {n_set} genes, q {fmt_q(q)})'.

### AV-15 Drug classes per drug-dose - `drug_class_lists` 846-875, `_same_class` 878-886
- 'ChEMBL' source: the class labels of mechanisms.drug_classes(out) (reference/drug_classes.parquet: drug_classes.json
  rules, WHO ATC via ChEMBL, code constants), ordered by mechanisms.class_order(); a drug in no class gets its ChEMBL
  mechanism texts ('; '-split, entries in NO_MOA dropped). Source name 'ChEMBL' when the annotations loaded, else 'code
  constants'.
- 'Tahoe' source: [moa_fine] unless its lower-case text is in NO_MOA.
- _same_class(c, t): casefold equality, or drug_classes.json `tahoe_moa_classes[t]` lists a class whose label is c.

### AV-16 Classes of a module's strongest drug-doses - validate.py:889-1049
- Z = graph/module_pooled_z.npy (M x Dn; + arm mean pooled z minus - arm mean, graph.py:697).
- `_best_classes`: per module m and direction s in {+1 'up', -1 'down'}: v = s Z[m] (NaN -> -inf); top = first
  DRIVER_TOP_DD (10) of argsort(-v) (mergesort) with v >= DRIVER_MIN_Z (3.0). Per source and class: the top drug-doses
  of the class; compounds = distinct salt (salt_base of the drug name); classes sorted by (-#compounds, class name);
  the first with k >= DRIVER_MIN_DRUGS (3), or k >= 2 and k = the class's compounds in the screen, is the best: {class,
  drugs (first dose's name per compound; ' ⚠' when every counted dose has an artifact flag), k, size, z = strongest
  signed z}.
- `driving_classes`: leads[(source, class)] = modules it is best for; general = classes best for > DRIVER_MAX_SHARE
  (0.25) x M modules; a second pass without them; rows[m][direction][source] = {all, specific}.
- `module_drivers`: per direction: ChEMBL's specific class when present (+ Tahoe's when it qualifies and not
  _same_class; else source text 'ChEMBL; Tahoe agrees (...)'), else Tahoe's; plus a too-general class ('; too general to
  name a module'). Columns drivers_{up,down}_{class,drugs,source} ('; '-joined); label_drugs = '{raised|lowered} by
  {class_plural} ({drugs}; class from {source}[; a rise under a translation inhibitor may be mRNA stabilisation]; this
  class leads {k} of {M} modules[, too many to name a module])' joined by ' · '; drivers_class_modules; `_drug_label`.
- class_plural (972-990): drug_classes.json 'plural' of the class with that label; else the last word before a
  bracket in PLURAL_NOUNS + 's'; a word already plural kept; else "drugs with the mechanism '<name>'".
- _is_translation (993-997): a drug_classes.json class with effect 'translation' has this label.

### AV-17 Module lineage, organs and Y chromosome - `module_lineage` 1052-1101; `label_inputs` 1230-1295
- Inputs: nexp = tables/genes.parquet n_lines_expressing (else row sums of E); E = relations.expressed_mask (genes x
  lines bool: tensor/line_measured.npy, else tables/line_effects.parquet expressed); organ = tables/lines.parquet Organ
  in line order; chrom = reference/annotations.parquet chrom.
- median_lines_expressing = nanmedian(nexp[members]); lines_core = #lines whose mean of E over the members >=
  LINEAGE_CORE (0.5); lineage_organs: for each organ o (sorted) with k = #core lines of organ o >= 1, b = #lines of o,
  p = hypergeom.sf(k - 1, L, b, |core|), written when p <= ORGAN_P (0.05) and |core| < L, ordered (p, -k, o) as
  '{o} {k} of {b}'. Lineage alert when median < LINEAGE_MAX_SHARE (0.6) x L, with a lineage label text.
- chrY_genes = members with chrom 'Y' or 'chrY' (symbols sorted); alert when >= CHRY_ANY (3), or >= CHRY_MIN (2) and >=
  CHRY_SHARE (0.1) x members.

### AV-18 Read-sharing alert - `readshare_alert` validate.py:1113-1127
- named = the module's 5 genes with the largest |axis_proj| (`_strongest`, 1211-1215) plus, when the label is a set,
  its first 5 shared genes. Alert when >= 2 named genes are in read-sharing groups or read_sharing_n >=
  READSHARE_MODULE_SHARE (0.2) x n_genes.

### AV-19 Module labels - validate.py:1130-1208, 1218-1227, 1298-1334, 1997-2014
- Functions: `label_rows` 1130-1208, `_module_members` 1218-1227, `_labels` 1298-1334, `label_counts` 1997-2014.
- Per module: n_genes, n_plus, n_minus; top_plus / top_minus = graph/modules.parquet names through
  `common.marked_names(..., 8)` (fallback: arm genes by |axis_proj| with ' ⚠' for evidence_flagged_only); top_genes =
  marked_names cut 3 (+) and 2 (-); covariate_tag (graph/modules.parquet).
- Set label: choose_set over the module's candidates; per arm the same over that arm's rows.
- label = the first of: strong set label, `_drug_label` ('raised by ...' / 'lowered by ...'), weak set label, lineage
  label, 'genes: ' + top_genes; label_source = the set source, 'drug class', 'lineage' or 'top genes'; label_alert =
  alert texts '; '-joined; label_display = label + tags.
- Output module_labels.csv (43 columns): module, n_genes, n_plus, n_minus, label, label_source, label_display,
  label_alert, label_weak, label_weak_why, set_label, label_set, label_arm, label_overlap, label_independent_overlap,
  label_n_set, label_fold, label_p, label_q, plus_label, plus_set, plus_q, minus_label, minus_set, minus_q,
  label_drugs, drivers_up_class, drivers_up_drugs, drivers_up_source, drivers_down_class, drivers_down_drugs,
  drivers_down_source, drivers_class_modules, lineage_label, median_lines_expressing, lines_core, lineage_organs,
  chrY_genes, read_sharing_genes, read_sharing_n, covariate_tag, top_plus, top_minus.
- label_counts: strong_set, strong_set_by_source, drug_class, weak_set, lineage, top_genes, with_alert,
  read_sharing_alert, lineage_alert, chrY_alert, with_driving_class. label_info: read_sharing_source, expressed_from,
  lines, chembl_source, drug_classes, leads (sorted by (-count, name)), too_general.

### AV-20 Pairs without a listed link ('novel edges') - `_novel_edges` 1338-1387, `_gene_alert` 1390-1394
- Input: relations/gene_relations.parquet (col_a, col_b, cos, abs_cos, cos_half1, cos_half2, evidence, fdr,
  novel_candidate, locus, readthrough_risk, same_chrom, distance_bp, alert, NOVEL_LINEAGE columns). relations'
  novel_candidate = reproduced in both compound halves, fdr <= 0.05, |cos| >= 0.5, no shared HGNC group / pathway /
  STRING link (score >= 400), both annotated, coordinates known (SPACE-66).
- Rows kept: novel_candidate and not locus and not readthrough_risk. (col_a, col_b) -> (min, max); sorted by abs_cos
  descending (mergesort); the first row per unordered pair.
- Columns added: symbol_a/b, name_a/b (reference annotations name), module_a/b and arm_a/b (0 / '' outside the space),
  same_module = equal and > 0; lineage columns copied (defaults when relations is older); alert = relations alert, else
  `_gene_alert` ('⚠ ' + '<symbol> is in the vector space only through drug-doses that carry an alert').
- Output novel_edges.csv: col_a, symbol_a, name_a, module_a, arm_a, col_b, symbol_b, name_b, module_b, arm_b,
  same_module, cos, cos_half1, cos_half2, evidence, fdr, same_chrom, distance_bp, n_lines_a, n_lines_b, lines_shared,
  lines_jaccard, lineage_pair, lineage_p, read_sharing, read_sharing_risk, alert (row order: abs_cos descending).

### AV-21 Arm genes not listed by an enriched set ('novel members') - `_novel_members` 1397-1440; run 3046-3053
- For each arm unit i ('+' / '-') and tested set j with Q[i, j] < GBA_Q (0.01) and the set's cols in the space <=
  LABEL_MAX_SET (300): annot = arm ∩ set (needs >= GBA_MIN_ANNOT = 3); cand = arm genes not in the set and whose
  symbol (upper) is not among the set's listed names; Cm = U[cand] U[annot]^T; mean_cos = row mean, kept when >=
  GBA_COS (0.5); max_cos; mean_cos_half1/2 on U1, U2; n_reference_sets[g] = number of collected hallmark / reactome sets
  containing g (run 3046-3049); alert = `_gene_alert`.
- Per gene: rows sorted (col, set_q, -mean_cos), the first GBA_PER_GENE (5) kept; genes ordered by the mean_cos of
  their first row descending, then col, then set_q.
- Output novel_members.csv: col, symbol, name, module, arm, source, set, set_label, set_q, n_annotated_in_arm, n_arm,
  mean_cos, max_cos, mean_cos_half1, mean_cos_half2, n_reference_sets, alert.

### AV-22 Drug vectors against drug classes ('drug check') - `_class_check` 1444-1488, `_drug_check` 1491-1548
- Inputs: embed/drug_vectors.npy (one vector per drug: the dose embed picks, by trusted flag, n_sig_genes, conc;
  SPACE-41), embed/drugs.parquet (drug, moa_fine, n_sig_genes, trusted, alert), embed/info.json min_active (default
  10), classes (AV-15), ChEMBL ids (mechanisms.drug_annotations chembl_id).
- Un = V / max(|V|, 1e-12); Tahoe labels {moa_fine} unless in NO_MOA; ChEMBL labels; mol = ChEMBL id, else
  salt_base(drug name).
- has = labels non-empty and |V| > 0. For tag 'all' (has) and 'active' (has and n_sig_genes >= min_active), with >= 3
  drugs: pairs i < j of Un Un^T; same = share a class; keep = different molecule; auroc = AUROC(cos of same & keep, cos
  of ~same & keep); mean_cos_same, mean_cos_other; drugs, classes, pos_pairs, neg_pairs, drugs_no_trustworthy_dose =
  #(trusted False), drugs_flagged_dose = #(alert != '' or trusted False), min_active.
- Per class (sorted names) with >= 2 drugs (and >= 3 drugs with a class overall): within = cos of member pairs of
  different molecules; between = cos member x drugs with another class of the same source; auroc_within_vs_other;
  names with ' ⚠' when flagged.
- Output drug_moa.csv: class_source ('Tahoe', 'ChEMBL' or 'code constants'), class, moa_fine, n_drugs, drugs,
  n_drugs_flagged_dose, n_drugs_no_trustworthy_dose, n_pairs, mean_cos_within, mean_cos_to_other_classes,
  auroc_within_vs_other; sorted Tahoe rows first, then auroc_within_vs_other descending, n_drugs descending.
  metrics.json drug_check: all, active (Tahoe), tahoe, chembl, chembl_source, min_active.

### AV-23 Annotation agreement - `_annotation_agreement` validate.py:1551-1570
- Counts of '; '-split annotation_status tokens of mechanisms.drug_annotations; rows (drug, 'moa_fine; targets ...',
  ChEMBL mechanisms, annotation_alert) of drugs with an annotation_alert (TABLES-128 owns the rule).

### AV-24 Neighbouring-well section - `_neighbour_section` 1603-1674, `_split_where` 1589-1600
- Shows tables/info.json neighbour_rule (orientation rows: judged, resembling, share, x_far_share; pairs_passing,
  expected_passes and drugdoses per tier; pairs_judged, far_pairs_judged) and tables/drugdoses.parquet rows with an
  nb_tier (nb_share = J, nb_top_share = T, nb_where, nb_partner, nb_n_sig, nb_shared, nb_other_doses_share,
  nb_partner_own_share, nb_genes). No number is computed here.
- Rows: every drug-dose with a tier; when more than NB_TABLE_MAX (200), the 200 with the largest J ('200 of N'); ordered
  by tier rank (artifact, top dose, same mechanism, dose response) then J descending. `_split_where` splits the
  'plateX W next to V' text into the drug-dose's and the partner's wells.
- metrics.json neighbouring_wells: pairs_judged, pairs_passing, expected_passes, drugdoses, table_rows,
  drugdoses_with_tier.

### AV-25 Line-selective controls - validate.py:1678-1890
- Functions: `auroc_perm` 1678-1697, `_control_lines` 1700-1731, `_control_drugs` 1734-1771, `_line_controls`
  1774-1890.
- Entries: control_sets.json line_controls (5: KRAS p.G12C x Adagrasib; BRAF p.V600E x Vemurafenib / Dabrafenib /
  Encorafenib; NR3C1-high x class GR_AGONIST; BT-474 x targets_any ERBB2; TP53 'not recorded' x classes TOP1_POISON,
  TOP2_POISON). Line rules: driver_change (pattern among lines.parquet driver_changes ';'-split), line_names
  (cell_name), tp53 (tp53_status equal; 'not recorded' also matches 'wild type'), baseline_high (gene's baseline_cpm in
  tables/line_effects.parquet filtered symbol == gene, max per line, >= fold_of_median (1.5) x the median over lines).
  Drug rules: names (mechanisms.molecule_key equal), class (mechanisms.drug_classes rows), targets_any (Tahoe targets
  split on ',' / ';' and ChEMBL target_genes).
- With truth: 'KRAS codon-12 lines x Trametinib' (direction.kras_g12_selectivity) and 'tp53_wt lines x Doxorubicin /
  Topotecan 5 µM' (drugs picked by the name before ' (').
- Per entry, drug and (dd, dose, conc) of tables/drug_line_response.parquet: rows reindexed to lines; meas = measured
  and finite sel_z; auroc, p = auroc_perm(sel_z[meas], grp[meas], LINE_PERM, stable_seed("validate", "line control",
  name, dd)); the same on response_strength over lines with a finite value (seed "line control beta"); top_lines = the
  5 lines with the highest sel_z (measured), '*' for group lines; selective_lines = tables' selective and measured;
  flags = drugdoses.parquet flags, prefixed '⚠ ' when has_artifact.
- auroc_perm: a = AUROC(group, others); r = average ranks of x; per shuffle k positions without replacement; statistic
  (sum r - k (k + 1) / 2) / (k (n - k)) >= a - 1e-12 counts a hit; p = (1 + hits) / (1 + n_perm) (floor 1 / 2,001).
- Output line_controls.csv: control, dd, drug, dose, group_lines_measured, group_lines, auroc, p,
  auroc_response_strength, p_response_strength, group_lines_with_response_strength, top_lines, selective_lines, flags,
  note (a control with no drug in the screen keeps one row).

### AV-26 Translation-inhibitor candidates and counts - `_tl_candidates` 1894-1923, `_tl_counts` 1952-1961
- Candidates: drugs not in a drug_classes.json class with effect 'translation' whose Tahoe moa_fine equals TL_TAHOE or
  whose ChEMBL mechanism text matches TL_CANDIDATE and not TL_NOT; with the drug_classes.json not_members reason.
- _tl_counts: sets with a translation inhibitor among their TOP_DD raisers (best_dd_up_without_tl non-empty), and of
  them the sets where the first entry has TL_WORDS.

### AV-27 Direction section - `_direction_section` 2232-2464, `_planted_direction` 2173-2229
- Reads direction/ through direction_view (edges, rows, controls, info). Counts edges by grade A / B / C and with an
  alert; positive controls (per-gene ranks, counted / not counted with why; drug-dose controls; right / wrong sign);
  per kind the edges at q < 0.10 and q_group < 0.10 ('wide') or not, against expected_false / expected_nonspecific of
  controls.json; null-control rates; warning when expected_false >= 0.5 x edges; grade-A genotype arrows' false_share
  median and max, arrows with false_share >= 0.2; pseudo-group means; tests per kind; same-locus check; with truth the
  planted answers (target sets, signs, grades, direction_clear).
- metrics.json direction: edges, rows, by_grade, with_alert, positive, expected_false_edges, synthetic, kinds,
  grade_a_false_share, same_locus.

### AV-28 Report - validate.py:2491-2711
- Functions: `_report` 2491-2711 and helpers `_set_rows` 1932-1945, `_opp_table` 1964-1975, `_also_clean` 1978-1982,
  `_modules_section` 2022-2080, `_novel_section` 2083-2137, `_arm_names` 709-718, `_clip` 702-706, `_um` 1926-1929,
  `_f`, `_pct`, `_p_fmt`, `_md_table`, `_nw`, `_arm_tag`, `_read_sharing_words` 2467-2475, `_n_lines` 2478-2488.
- report.md sections 1-10, Caveats, Files. Section 1: control sets by auroc_cos (all rows), counts at auroc_cos >= 0.6
  and p <= 0.05; Hallmark: median auroc, counts, a table of 12 sets; Reactome: counts only. Section 2: opposite pairs
  table and readings. Section 3: drug check table, class table (Tahoe and ChEMBL classes paired by _same_class),
  annotation agreement. Section 4: AV-24. Section 5: label counts, 10 leading classes, the 20 largest modules, every
  module with an alert. Section 6: novel pairs, two tables (no lineage alert / lineage pairs) of NOVEL_TOP (25) with
  capped extras. Section 7: novel members, 25 genes with capped extras. Section 8: AV-25. Section 9: synthetic sets.
  Section 10: AV-27. Caveats include tables/info.json dmso_sign_changes per plate. A timestamp in the first paragraph.
- Written to report.md.tmp, then common.replace_file.

### AV-29 metrics.json, README.md, the stage stamp - run 3076-3155; README 2714-2963
- metrics.json: version, genes_in_space, dims, modules, random_pairs, random_pair_cos_sd = std(bg_cos), control_sets
  (n_sets, median_auroc_cos, median_auroc_abs, n_auroc_cos_ge_0.6, n_p_random_le_0.05, per_set), hallmark, reactome,
  opposite_pairs, drug_check, module_labels (modules, labelled, enrichment_tests, tests_q_lt_0.05, read_sharing_source,
  chembl_source, class_leads, label_counts keys), neighbouring_wells, line_controls, annotations (status, alerts), novel
  (edges, genes_with_novel_edge, member_rows, member_genes, edges_with_alert, member_genes_with_alert, edges_lineage,
  edges_lineage_p_ge_0.01, edges_read_sharing), genes_in_space_flagged_only, reference, synthetic (truth), direction.
  Written by common.write_json (NaN written as the token NaN).
- README.md: the fixed text README (2714-2963), parsed by explorer.validation_docs.
- stages/validate.json info: version, genes, sets, modules, modules_labelled, label_sources, modules_with_alert,
  control_median_auroc_cos, drug_moa_auroc, novel_edges, novel_member_genes, novel_edges_with_alert,
  novel_member_genes_with_alert, genes_in_space_flagged_only, truth, minutes.

## B. tahoemap/reference.py (stage `reference`, VERSION 3)

Entry: `run(out, offline=False, cache_dir=None, refresh=False, sources=None, min_string_score=400, tries=4,
timeout=120)`.

Constants (reference.py:89-134, 892-902): VERSION = 3; UA; PROGRESS_STEP = 10 MiB; UNIPROT_FIELDS, UNIPROT_QUERY
(organism 9606, reviewed); SOURCES (8: hgnc, ensembl GTF r112, uniprot (stream; paged fallback, 500 per page), ncbi
gene_summary, reactome (current), hallmark v2024.1, string_links v12.0, string_info v12.0); SET_MIN, SET_MAX = 3, 1000;
FUNCTION_MAX = 1200; PRIMARY_CHROMS = 1-22, X, Y, MT; ANN_COLUMNS (23), SET_COLUMNS (7), COORD_COLUMNS (7),
PARALOGUE_COLUMNS (7); COMPARA (Ensembl Compara 112 protein_default homologies of homo_sapiens); COMPARA_KEEP (5
columns); _NO_RETRY = (400, 401, 403, 404, 405, 410); CHEMBL_API; PUBCHEM_INCHIKEY; CHEMBL_FILE = chembl_drugs.json;
CHEMBL_BATCH = 50; CHEMBL_NAME_BATCH = 40; CHEMBL_MOL_ONLY; TAHOE_FROM_DRUGDOSE; NAME_ONLY = 'PubChem not reached'.

### AR-01 Downloads and the cache - reference.py:138-315, 1279-1318
- `fetch`: a cached file (non-empty) is used unless refresh (status 'cached'); offline without a file: 'offline, not
  cached'; else `_retry(_stream_to)` (tries 4, wait min(120, 10 x 2^k) s, a Retry-After header up to 300 s; HTTP 400,
  401, 403, 404, 405, 410 and certificate failures are final); `_stream_to` reads 1 MiB blocks, checks the length
  against Content-Length and that the first 512 bytes are not HTML. UniProt: one try of the stream endpoint (timeout
  180 s), then `_uniprot_paged` (search endpoint, 500 per page, cursor in the Link header; warns when the count differs
  from x-total-results). Writes `<file>` (tmp + replace_file) and `<file>.meta.json` (url, downloaded, last_modified,
  bytes). `_probe` (HEAD Content-Length, else a one-byte Range request) gives the sizes logged before downloading.
- Output: OUT/reference/downloads/ (or cache_dir) and sources.json records (url, file, status, date, last_modified,
  bytes, fetched_from, error, n_rows).

### AR-02 Tahoe genes - `tahoe_genes` reference.py:319-340
- atlas/effects/genes.csv rows with kind == 'gene' sorted by col: col, token, symbol, label. ensembl_id from the gene
  metadata files listed in atlas/file_index.json 'gene': token_id -> ensembl_id, first row per token_id (file order),
  version suffix '.N' removed; '' when unknown.

### AR-03 HGNC records and matching - reference.py:344-355, 500-539, 1212-1233
- Functions: `read_hgnc` 344-355, `_assign` 500-511, `match_hgnc` 514-539, `_add_hgnc` 1212-1233.
- read_hgnc: rows with status 'Approved'; 13 fields stripped; ensembl_gene_id version removed.
- match_hgnc: step 1 ensembl_id equal (pri 0 when the symbols agree, else 1); step 2 Tahoe symbol = approved symbol;
  step 3 Tahoe symbol = a previous symbol; step 4 = an alias. In steps 3-4 a name listed by two records, or equal to an
  approved symbol (step 4 also: to any previous symbol), is not used. `_assign`: candidates of unmatched tokens and
  untaken records, sorted (pri, i) stable, first per token then first per record (a record claimed by two tokens goes
  to the lower Tahoe row i = lower col).
- _add_hgnc copies hgnc_id, hgnc_symbol, name, locus_group, locus_type, location, aliases, prev_symbols, gene_groups,
  hgnc_ensembl, hgnc_uniprot, entrez_id (numeric), uniprot (HGNC's uniprot_ids); matched_by in {ensembl_id, symbol,
  prev_symbol, alias_symbol, none}; logs the share matched (genes with a symbol: not matching ^ENSG\d+).

### AR-04 Ensembl GTF, coordinates and chromosome - reference.py:361-401, 542-569, 720-733, 1349-1357
- Functions: `read_gtf` 361-401, `_coords` 542-563, `_chrom_from_location` 566-569, `gene_coords` 720-733; run
  1349-1357.
- read_gtf: streamed text; 'gene' rows -> gene_id, gene_name, gene_biotype, seqname, start, end, strand; 'CDS' rows ->
  protein_id -> gene_id (first seen); cached as `<gtf>.genes.parquet` / `.proteins.parquet` while newer than the GTF.
- _coords: GTF row (first per gene_id) found by Tahoe's Ensembl id, then HGNC's Ensembl id, then a gene_name unique
  among rows on PRIMARY_CHROMS matched by Tahoe symbol, then hgnc_symbol; fills chrom, start, end, strand, biotype.
- chrom from HGNC location where still empty: `^(\d{1,2}|X|Y)(?=[pqc ]|$)`, 'mitochondria...' -> MT.
- gene_coords.parquet: every GTF gene row on PRIMARY_CHROMS (ensembl_id, symbol, chrom, start int64, end int64,
  strand, biotype), GTF order.

### AR-05 UniProt - reference.py:404-454, 572-602
- Functions: `read_uniprot` 404-417, `_recommended_name` 420-432, `clean_function` 439-454, `_uniprot` 572-602.
- Reviewed entries; protein_name = text before the first ' (' or ' [' at bracket depth 0; function = FUNCTION text
  without 'FUNCTION:' labels, {ECO:...} tags and (PubMed:n / Ref.n) lists, whitespace collapsed, cut at FUNCTION_MAX
  (1,200) characters at the last '. ' when it lies in the second half, else 1,199 characters + '…'.
- _uniprot: by HGNC id (UniProt xref_hgnc), preferring an accession HGNC lists, then accession string order; else by a
  gene_primary name unique in UniProt equal to hgnc_symbol, then to Tahoe's symbol for tokens without an HGNC id whose
  symbol is not an approved symbol; fills uniprot, protein_name, function; entrez_id from the first UniProt GeneID
  where HGNC had none.

### AR-06 NCBI summaries - `read_ncbi` 457-472, `_add_ncbi` 1252-1257
- Rows starting '9606\t' of gene_summary.gz; GeneID -> Summary (first per GeneID); joined on entrez_id ->
  ncbi_summary.

### AR-07 Symbol to token for external lists - `symbol_to_col` 605-625
- symbol -> col: the approved symbol of matched tokens (first col in col order); then Tahoe's symbol (lowest col on
  repeats) unless it is another gene's approved symbol; then a previous symbol unique in HGNC, nobody's approved
  symbol, whose record is matched.

### AR-08 Gene sets - `read_gmt` 475-490, `_sets_long` 628-641, `_hgnc_groups` 644-663; run 1364-1385
- read_gmt: (name, id or url, genes with repeats removed) per GMT line (a .zip: its single .gmt).
- _sets_long: cols = sorted distinct symbol_to_col hits; kept when SET_MIN (3) <= cols <= SET_MAX (1,000); set_size =
  listed genes; n_present = cols.
- _hgnc_groups: HGNC gene_group and gene_group_id '|'-split pairwise (records with unequal counts skipped); set_size =
  distinct records of the group id; members = matched tokens; kept when 3 <= n_present <= 1,000; one row per (set_id,
  col).
- gene_sets.parquet: source (hallmark, reactome, hgnc_group) str, set str, col int64, symbol str (Tahoe symbol), set_id
  str, set_size int64, n_present int64.

### AR-09 STRING pairs - `string_pairs` reference.py:666-716
- Proteins -> col: ENSP (STRING id after the taxon) -> ENSG (GTF CDS rows) -> col (ens2col over hgnc_ensembl then
  ensembl_id; the later assignment wins); else STRING preferred_name -> symbol_to_col.
- links file read in 16 MiB blocks (pyarrow.csv); rows with combined_score >= min_score (400) and both proteins placed
  and different cols; (min col, max col, score); highest score per pair; sorted by (col_a, col_b).
- string_pairs.parquet: col_a int64, col_b int64, score int32; stats n_links_file, n_links_ge_min, proteins,
  proteins_by_ensembl, proteins_by_name.

### AR-10 Compara paralogues - reference.py:737-888
- `_compara_stream`: one GET of the 140 MB file, decompressed on the fly; `_compara_rows` keeps rows with
  homology_species 'homo_sapiens' and homology_type containing 'paralog', COMPARA_KEEP columns; all kept rows held in a
  list, then written gzipped to the cache `compara_human_paralogues.tsv.gz`; progress every 10 MiB (`_Counted`).
- read_compara: the cache as a DataFrame (identity, homology_identity float32).
- paralogue_pairs: both genes placed by Ensembl id (ens2col as AR-09); rows of the reverse direction swapped so that
  col_a < col_b and identity is gene a's side; self pairs dropped; per pair max identity, max homology_identity,
  homology_type of the first row after sorting by identity descending (stable); symbols from Tahoe's symbol.
- paralogues.parquet: col_a int64, col_b int64, symbol_a, symbol_b, identity float32, homology_identity float32,
  homology_type; removed when this run has no Compara data.

### AR-11 Tahoe drug annotation - `tahoe_drugs` reference.py:905-947
- Drugs = sorted distinct drugdose.csv drug names. Metadata = every listed drug metadata parquet read whole
  (`pd.read_parquet(p)`), concatenated, first row per drug; else targets / moa_fine / moa_broad from the first
  drugdose.csv row per drug with tahoe_note = TAHOE_FROM_DRUGDOSE. pubchem_cid as integer text or ''.
- Output (in memory, then mechanisms.assign_classes): drug, targets, moa_fine, moa_broad, pubchem_cid, tahoe_note.

### AR-12 ChEMBL records - reference.py:950-1208
- name_variants: (rule, text) for rules name, salt_base, cation_first ('Lactate (calcium)' -> 'calcium Lactate' when the
  bracket word is in mechanisms.CATIONS), molecule_key (salt_base then trailing SALT_WORDS removed), each also with
  Greek letters spelt out (mechanisms.GREEK); repeats (upper-case) dropped. combination_parts: '/'-split parts.
- _fetch: PubChem CIDs -> InChIKeys (one POST); ChEMBL molecules by InChIKey (batches of 50), by pref_name and
  synonyms (batches of 40 upper-case names; names with a comma one by one with iexact); parents; structures of
  molecules without an InChIKey; mechanisms of the parents (deduplicated on (parent, action_type,
  mechanism_of_action, target)), refs cut to 5; targets with components (accession, type, gene symbol); ChEMBL status
  (release, date). Per drug: inchikey, structure_ids, name hits (field, ids, rule, text), part hits.
- fetch_chembl: cached snapshot used when it covers every (drug, pubchem_cid) and was not made without PubChem (offline:
  any coverage); a snapshot made without PubChem gets status 'failed (PubChem not reached ...)' so a later run
  refetches. Writes chembl_drugs.json (tmp + replace_file) and its .meta.json.

### AR-13 Drug annotations and classes - run reference.py:1418-1430, 1445-1447 (mechanisms.assign_classes, MI-07)
- drug_annotations.parquet (one row per drug: Tahoe's annotation, the matched ChEMBL molecule, mechanisms, targets,
  ATC, annotation_status, annotation_alert), drug_mechanisms.parquet (every mechanism row), drug_classes.parquet (drug,
  class, label, source: drug_classes.json rules, WHO ATC via ChEMBL, code constants). On an exception: the
  constant-only result.

### AR-14 annotations.parquet, sources.json, the stamp - run reference.py:1334-1347, 1432-1472
- annotations.parquet: ANN_COLUMNS = col int64, symbol, ensembl_id, hgnc_id, hgnc_symbol, name, locus_group,
  locus_type, location, chrom, start Int64, end Int64, strand, biotype, aliases, prev_symbols, gene_groups, entrez_id
  Int64, uniprot, protein_name, function, ncbi_summary, matched_by (strings '' when empty). hgnc_ensembl, hgnc_uniprot
  and matched_j are internal and not written.
- sources.json: written, cache_dir, sources (per key), tahoe_annotation, summary (= the stamp info: version, genes,
  offline, cache_dir, hgnc_matched, matched_by, with_coordinates, with_chrom, with_uniprot_function,
  with_ncbi_summary, gene_sets, gene_set_memberships, string_pairs, string, gene_coords, paralogue_pairs, drugs,
  chembl_matched, chembl_with_mechanism, annotation_alerts, annotation_status, mechanism_classes, sources,
  tahoe_annotation, minutes).

---

# Part 2. Items

Each item: Summary, Code (what the code does, key line quoted), Rule (request, A1-A6, D1-D5, brief section or
lesson), Disposition, Area (the area that owns the fix). A second category that also applies is named after "Also".
Items run in file order (validate.py, then reference.py). Cross-references to other audits: CORE-xx (core.md),
TABLES-xx (tables.md), SPACE-xx (space.md), DIRECTION-xx (direction.md).

Placement assumed by the dispositions (brief 3.3): `reference` and `xref` run after the numeric stages; `validate`
runs after xref and is the layer that compares the numbers with outside lists. Its numbers that need no name (pair
cosines of gene groups given as cols, enrichment counts, drug-vector cosines of drug groups given as rows) stay
numbers; every choice made by a name rule, a curated list or a flag becomes an xref column, a flag column or an option.

## A. tahoemap/validate.py

### VALIDATE-REFERENCE-01 — C1 — tahoemap/validate.py:1-67
- Summary: the module docstring frames the stage as recovering "known biology" and finding what "is new".
- Code: `"""validate - does the vector space / nodal map recover known biology, and what in it is new?`; the docstring
  also describes "driving drug classes", "guilt by association" members, "the labels" of modules.
- Rule: A5 (no "novel", "driver", "mechanism"); lesson "No interpretation words in docstrings or README texts either".
- Disposition: NUMBERS-ONLY — docstring states what is computed (pair cosines of listed gene groups against random
  pairs, overlap tests, drug-vector cosines) and the files; no verdict words.
- Area: validate-genotype

### VALIDATE-REFERENCE-02 — C4 — tahoemap/validate.py:55-60
- Summary: the alert policy keeps flagged items in place but adds extra unflagged items to cut lists, so the list
  length depends on flags.
- Code: "A list cut at N (the report's top 25, the 5 best drug-doses) also keeps the N strongest items without an alert
  that the flagged ones would push below the cut (embed.capped)."
- Rule: A3 (no row, order, cut or file depends on a flag); A4 ("k of N", full list elsewhere).
- Disposition: FLAG — cuts by value only with "k of N"; the full ranked lists are written; flags are columns beside
  the rows. Same rule as SPACE-45 (embed.capped).
- Area: validate-genotype

### VALIDATE-REFERENCE-03 — C1 — tahoemap/validate.py:83-93
- Summary: version comments describe label rules and wording choices ("label priority", "drug-class labels as plural
  noun phrases", "'translation inhibitor' stays a caveat").
- Code: `VERSION = 9  # 3: flagged items stay ...; 7: label priority, weak labels, drug-class and lineage labels`.
- Rule: A5; lesson (no interpretation words in docstrings).
- Disposition: NUMBERS-ONLY — version history names the computations and columns that changed.
- Area: validate-genotype

### VALIDATE-REFERENCE-04 — C7 — tahoemap/validate.py:229-321, 846-886, 1230-1295, 1338-1387, 1551-1570, 1700-1771
- Summary: validate reads reference/, mechanisms (ChEMBL, drug_classes.json), relations' read-sharing pairs and
  relations' novel_candidate (which uses STRING, HGNC groups and pathways) with no registry entry.
- Code: `pd.read_parquet(os.path.join(out, "reference", "gene_sets.parquet"))`; `MC.drug_classes(out)`;
  `read_sharing_pairs(out)`; `rel["novel_candidate"]`.
- Rule: A2 (cross-references only in the xref layer, through `xref_registry.py`); brief 3.2 (`check_numeric_tree`).
- Disposition: SCHEMA — validate becomes a registered consumer: `xref_registry.py` lists each reference/xref file and
  column validate reads; schema FileSpecs give validate's outputs xref / statistic roles.
- Area: contract

### VALIDATE-REFERENCE-05 — C3 — tahoemap/validate.py:240-321, 1700-1771, 1805-1824
- Summary: several validate outputs are defined by name rules (gene symbols, HGNC previous symbols, drug names,
  cell_name), so a relabelling changes them by rule; no test lists which columns are rule-caused.
- Code: `_name_index` maps upper-case names to cols; `_control_drugs` matches `mechanisms.molecule_key` of names;
  `np.isin(cell, ks.get("lines", []))`.
- Rule: A1 test (relabel invariance); lesson "In variant K, xref columns that read label text by rule ... are
  rule-caused differences, listed beside the rule; every other K difference is a FAIL".
- Disposition: TEST — the invariance harness lists every validate column that reads label text by rule (sets matched
  by symbol, line rules, drug rules) and requires every other validate column to be identical up to relabelling.
- Area: harness-docs

### VALIDATE-REFERENCE-06 — C3 — tahoemap/validate.py:240-265
- Summary: a name that maps to several gene columns goes to the lowest included col, so which token stands for a
  repeated symbol depends on column order.
- Code: `cs = sorted(set(cs))`; `inc = [c for c in cs if included[c]]`; `return (inc or cs)[0]`;
  `lookup[name] = choose(cs)`.
- Rule: A6 (ties broken by data keys or marked, never by order of labels); D5 (every token).
- Disposition: LABEL-FREE — a symbol on several tokens matches all of them (one membership row per token, marked
  'symbol on k tokens'); no single token is chosen by col order.
- Area: validate-genotype

### VALIDATE-REFERENCE-07 — C3 — tahoemap/validate.py:240-265, 276, 312, 1413
- Summary: gene list members are found by symbol, HGNC approved symbol and unique previous symbol; the matching rule
  is in validate, not in the xref layer.
- Code: three layers `(hgnc_symbol), (Tahoe symbol), (prev_symbols, unique_only=True)`; `if name in lookup or
  (unique_only and len(set(cs)) > 1): continue`.
- Rule: A2; lesson (published lists are cross-references matched by symbol, listed as rule-caused).
- Disposition: XREF — one symbol-to-token matching in the xref layer (reference.symbol_to_col, AR-07), written as a
  membership table (list, listed name, token col, matched_by); validate reads that table.
- Area: reference-xref

### VALIDATE-REFERENCE-08 — C6 — tahoemap/validate.py:156, 272-282, 1797-1798
- Summary: the 19 curated control_sets.json lists (and its opposite pairs and line controls) are always read and are
  the first source of every table.
- Code: `CONTROL_JSON = os.path.join(..., "data", "control_sets.json")`; `for name, d in cj.get("sets",
  {}).items():`.
- Rule: brief 3.6 (the 19 control_sets.json lists and 5 line controls are off by default; `--with-suite-lists`
  turns them on, labelled as suite lists, in the xref layer only); request "I do not want an AI to be re-adding
  things".
- Disposition: OPTION-OFF — control sets, opposite pairs and line controls read only with `--with-suite-lists`;
  rows carry source 'suite list (AI-compiled)'.
- Area: validate-genotype

### VALIDATE-REFERENCE-09 — C1 — tahoemap/validate.py:186-207
- Summary: short_name rewrites set names into display labels with a hand-made token map and case rules.
- Code: `_TOKENS` (16 rewrites), `_UPPER` (27 tokens kept upper-case); `label = short_name(name, src)`.
- Rule: A5; request "Nothing should be ... changed or modified".
- Disposition: DELETE — sets are shown by their source name and id; no rewritten label column.
- Area: validate-genotype

### VALIDATE-REFERENCE-10 — C2 — tahoemap/validate.py:98, 296-297, 677
- Summary: Hallmark / Reactome sets with fewer than 5 genes in the space are not scored; synthetic sets are left out
  of the enrichment.
- Code: `if len(inc) < MIN_SET: continue`; `tsets = [j for j, st in enumerate(sets) if len(st["cols"]) >= MIN_SET and
  st["source"] != "synthetic"]`.
- Rule: A4 (every test written); brief defaults ("tests carry no minimum-size filters").
- Disposition: UNCAP — every set with >= 2 members in the space is scored (n_in_space written; statistics NaN below
  2); every set with >= 1 member is tested in the enrichment; synthetic sets tested in test runs.
- Area: validate-genotype

### VALIDATE-REFERENCE-11 — C2 — tahoemap/validate.py:288
- Summary: HGNC gene groups written by reference (source 'hgnc_group') are never tested by validate.
- Code: `gs = gs[gs["source"].isin(["hallmark", "reactome"])]`.
- Rule: A4 (every test written).
- Disposition: UNCAP — every source in gene_sets.parquet is scored and tested (source column kept).
- Area: validate-genotype

### VALIDATE-REFERENCE-12 — C3 — tahoemap/validate.py:158, 3001-3003
- Summary: control_sets.csv rows are ordered by a source priority (control, synthetic, hallmark, reactome), then
  auroc_cos; ties keep collection order (sorted set names).
- Code: `cs["_s"] = cs["source"].map(SOURCES_ORDER).fillna(9)`; `cs.sort_values(["_s", "auroc_cos"], ...,
  kind="mergesort")`.
- Rule: A6 (orders label-free; ties by keys or marked).
- Disposition: LABEL-FREE — rows sorted by auroc_cos descending, then n_in_space, then the set's member-key digest
  (sorted member gene_keys); exact ties marked in a tie column; source is a column, not a sort key.
- Area: validate-genotype

### VALIDATE-REFERENCE-13 — C9 — tahoemap/validate.py:340-347
- Summary: NaN entries of the unit vectors are replaced by 0, so a gene without a vector takes part in every cosine as
  a zero vector (cos 0) with no mark.
- Code: `self.U = np.nan_to_num(self.U)`; the same for `U1`, `U2`.
- Rule: A4 (nothing silently changed); silent failure (C9).
- Disposition: FIX — genes whose vector (or half vector) is not finite are left out of cosines and counted
  (n_no_vector per set; a flag 'no vector in half k').
- Area: validate-genotype

### VALIDATE-REFERENCE-14 — C3 — tahoemap/validate.py:94, 364-372
- Summary: the 20,000 background pairs are drawn as positions in included_cols order; a reordering of genes draws
  other pairs, so every AUROC changes under relabelling.
- Code: `a = rng.integers(0, n, n_random)`; `b = (a + rng.integers(1, n, n_random)) % n`.
- Rule: A1 (relabel invariance 1e-6); A6.
- Disposition: LABEL-FREE — positions taken in gene_key order (keys.gene_key: reads_total desc, data_digest); tie
  groups of identical-data tokens in data order.
- Area: validate-genotype

### VALIDATE-REFERENCE-15 — C3 — tahoemap/validate.py:95-97, 376-395
- Summary: the 4,000-gene null pool and the random sets are positions in included_cols order.
- Code: `pool = np.sort(rng.choice(self.n, min(self.n, NULL_POOL), replace=False))`; per size
  `s = rng.choice(len(G), size, replace=False)`.
- Rule: A1; A6.
- Disposition: LABEL-FREE — pool and draws over gene_key order (as -14).
- Area: validate-genotype

### VALIDATE-REFERENCE-16 — C8 — tahoemap/validate.py:364, 380, 385
- Summary: the background, pool and null seeds come from constant strings and the set size.
- Code: `stable_seed("validate", "random pairs")`, `stable_seed("validate", "null pool")`, `stable_seed("validate",
  "null", s)`.
- Rule: A6 (seeds from constants and sizes).
- Disposition: KEEP — conforms (move to keys.label_free_seed with the same parts).
- Area: validate-genotype

### VALIDATE-REFERENCE-17 — C8 — tahoemap/validate.py:162-170, 1686-1696
- Summary: AUROC ties count 1/2 (Mann-Whitney); auroc_perm uses average ranks.
- Code: `return float((lo.sum() + 0.5 * (hi - lo).sum()) / (len(pos) * len(neg_sorted)))`;
  `pd.Series(x).rank(method="average")`.
- Rule: A6 (ties handled by a stated rule, not by order).
- Disposition: KEEP — a uniform rule, stated in the README.
- Area: validate-genotype

### VALIDATE-REFERENCE-18 — C2 — tahoemap/validate.py:96, 424
- Summary: the random-set p is computed only for control, Hallmark and synthetic sets and only for sets with <= 2,000
  genes in the space; Reactome sets get NaN.
- Code: `if st["source"] in NULL_SOURCES and n_null and n <= min(sp.n, NULL_POOL) // 2:`.
- Rule: A4 (every test written); A2 (a source decides which test runs).
- Disposition: UNCAP — p_random_sets for every set (streamed by size; lesson "validate set_pairs streamed in
  blocks"); a set larger than the pool draws from a pool sized to it.
- Area: validate-genotype

### VALIDATE-REFERENCE-19 — C8 — tahoemap/validate.py:428-435
- Summary: top_module takes the lowest module number when two modules hold the same count, with no tie mark.
- Code: `cnt = np.bincount(m[m > 0])`; `top = int(cnt.argmax())`.
- Rule: A6 (ties by keys or marked).
- Disposition: LABEL-FREE — tie marked (top_module_tied = number of modules at the maximum); module numbers come from
  the graph's label-free order (SPACE items).
- Area: validate-genotype

### VALIDATE-REFERENCE-20 — C3 — tahoemap/validate.py:342-347, 421-423, 605-609, 1372, 1428-1429
- Summary: the half-space statistics (mean_cos_half1/2, cos_half1/2) use gene_unit_half1/2, whose halves are a hash of
  drug names.
- Code: `self.U1 = np.nan_to_num(np.load(... "gene_unit_half1.npy" ...))`; `r["mean_cos_half1"] =
  _mean_pair_cos(sp.U1[p])`.
- Rule: A1; A6; SPACE-14 (halves from keys.compound_halves).
- Disposition: LABEL-FREE — no change in validate; follows SPACE-14 (keys.compound_halves).
- Area: space

### VALIDATE-REFERENCE-21 — C2 — tahoemap/validate.py:152, 491-561, 2995-3000
- Summary: per set only the 5 strongest raising and lowering drug-doses are written, as text with means rounded to one
  decimal; the sets x drug-doses mean matrix is not written.
- Code: `TOP_DD = 5`; `shown = capped(order, ~alert, TOP_DD)`; `f"{lab[i]} ({mean[j, i]:+.1f}{body})"`.
- Rule: A4 (capped lists state "k of N"; full list saved elsewhere); request "DO NOT HIDE INFO".
- Disposition: UNCAP — write set_dd_means (sets x Dn float32, with n_finite) and per set the ranked drug-dose keys;
  the text column states "5 of N".
- Area: validate-genotype

### VALIDATE-REFERENCE-22 — C4 — tahoemap/validate.py:551, 558
- Summary: best_dd_up / best_dd_down are cut by embed.capped, so an artifact flag adds unflagged drug-doses past the
  fifth place.
- Code: `shown = capped(order, ~alert, TOP_DD)`; `capped(o2, ~alert, TOP_DD)`.
- Rule: A3; A4; SPACE-45.
- Disposition: UNCAP — the first TOP_DD by value with "k of N" and the full order in set_dd_means; alerts only in a
  flag column.
- Area: validate-genotype

### VALIDATE-REFERENCE-23 — C1 — tahoemap/validate.py:79, 509-513, 524, 547
- Summary: the alert for a drug-dose in a set list depends on which flags are "artifact" flags and on the cell-cycle
  clearance rule; the artifact class is a judgement.
- Code: `art = [[t for t in tk if t in ARTIFACT_FLAGS] for tk in toks]`; `alert = other | (cc & ~ccs[1][j])`.
- Rule: A3; A5 ("artifact" is a verdict word); TABLES items on ARTIFACT_FLAGS.
- Disposition: FLAG — validate copies flag ids of record per drug-dose; no artifact class and no alert computed here.
- Area: validate-genotype

### VALIDATE-REFERENCE-24 — C1 — tahoemap/validate.py:526-535
- Summary: the list entry glues the drug label to flag words and explanations ("translation inhibitor: rise may be
  mRNA stabilisation", "explains ~N% of this change").
- Code: `return f"{lab[i]} ({mean[j, i]:+.1f}{body})"`; `TL_WORDS = "translation inhibitor: rise may be mRNA
  stabilisation"`.
- Rule: A5 ("may be"); lesson "flag text never glues a label to a word".
- Disposition: NUMBERS-ONLY — separate columns: dd key, mean, flag ids; the explanation text is deleted.
- Area: validate-genotype

### VALIDATE-REFERENCE-25 — C4 — tahoemap/validate.py:447-474, 523, 529-531, 547
- Summary: the cell-cycle share of a set's change is computed only for drug-doses that carry 'cell-cycle shift', and
  its result decides the alert.
- Code: `if not cc.any() ...: return None`; `rows = np.flatnonzero(cc)`; `alert = other | (cc & ~ccs[1][j])`.
- Rule: A3 (no number depends on a flag); A1.
- Disposition: FLAG — the cell-cycle share is a number for every set x drug-dose (or none); cleared / not cleared is a
  flag computed from it by the flag registry.
- Area: validate-genotype

### VALIDATE-REFERENCE-26 — C5 — tahoemap/validate.py:520
- Summary: the set means over drug-doses use the corrected pooled z (DD_z) only; no uncorrected twin is scored.
- Code: `Z = np.asarray(np.load(os.path.join(fxd, "DD_z.npy"), mmap_mode="r")[:, :gK], dtype=np.float32)`.
- Rule: D1 (every corrected value keeps its uncorrected twin); brief 3.4 (z_unscaled beside z).
- Disposition: TWIN — set_dd_means and set_dd_means_unscaled (from the uncorrected z twin) side by side.
- Area: validate-genotype

### VALIDATE-REFERENCE-27 — C5 — tahoemap/validate.py:469-470
- Summary: the cell-cycle share uses the corrected DD_lfc only.
- Code: `lfc = np.asarray(np.load(os.path.join(fxd, "DD_lfc.npy"), mmap_mode="r")[rows, :gK], dtype=np.float32)`.
- Rule: D1; brief 3.4 (DD_lfc_W0 beside DD_lfc).
- Disposition: TWIN — the share computed on DD_lfc and on DD_lfc_W0.
- Area: validate-genotype

### VALIDATE-REFERENCE-28 — C6 — tahoemap/validate.py:130, 512, 532, 556-560
- Summary: drug-doses flagged 'translation inhibitor' (membership from drug_classes.json) get a caveat text in raise
  lists, and a second list is written with them removed.
- Code: `tl = np.array([TL_DD in tk for tk in toks], dtype=bool)`; `if tl[o[:TOP_DD]].any(): o2 = o[~tl[o]]`.
- Rule: brief 3.6 (drug_classes.json off by default); A3 (a flag removes rows from a list); A5 ("may be").
- Disposition: OPTION-OFF — the translation-inhibitor flag exists only with `--with-suite-lists`; no list without
  flagged rows (the flag column lets a reader filter); best_dd_up_without_tl deleted.
- Area: validate-genotype

### VALIDATE-REFERENCE-29 — C3 — tahoemap/validate.py:548
- Summary: drug-doses with equal set means keep drugdose.csv row order, which is the drug-name sort order.
- Code: `o = fin[np.argsort(-v[fin], kind="mergesort")]`.
- Rule: A6 (ties by keys, never names or file order).
- Disposition: LABEL-FREE — ties broken by dd_key (keys.py) and marked.
- Area: validate-genotype

### VALIDATE-REFERENCE-30 — C9 — tahoemap/validate.py:491-523
- Summary: the set means load the whole DD_z (Dn x gK float32) and make two more arrays of that size; at G = 62,713
  this is ~0.85 GB at once with no chunking and no memory estimate.
- Code: `Z = np.asarray(np.load(..."DD_z.npy"...)[:, :gK], dtype=np.float32)`; `_set_means(M, Z)` builds the NaN-free
  copy and the finite mask.
- Rule: lessons "Never build a whole D x G ... array; chunk by common.chunk_size(memory_gb)"; brief 3.2 (`mem_need`).
- Disposition: FIX — set means in gene-column chunks (common.chunk_size); validate reports mem_need / disk_need.
- Area: validate-genotype

### VALIDATE-REFERENCE-31 — C6 — tahoemap/validate.py:281-282
- Summary: the two opposite pairs (P53_TARGETS_UP / DREAM_G2M_DOWN, ISR_ATF4 / RIBOSOME_BIOGENESIS) come from the
  curated control_sets.json.
- Code: `for p in cj.get("opposite_pairs", []): opposite.append({"source": "control", "a": p["a"], ...})`.
- Rule: brief 3.6; request "I do not want an AI to be re-adding things".
- Disposition: OPTION-OFF — read only with `--with-suite-lists`.
- Area: validate-genotype

### VALIDATE-REFERENCE-32 — C2 — tahoemap/validate.py:590-593
- Summary: genes in both sets of an opposite pair are dropped from both before the cross cosines.
- Code: `shared = np.intersect1d(pa, pb)`; `pa = np.setdiff1d(pa, shared)`.
- Rule: A4.
- Disposition: KEEP — a defined statistic (a gene with itself would give cos 1); n_shared_dropped is written.
- Area: validate-genotype

### VALIDATE-REFERENCE-33 — C8 — tahoemap/validate.py:565-586
- Summary: map_mixing takes k nearest neighbours with sklearn; equal distances are resolved by row position, which
  follows gene col order.
- Code: `_, nbr = NearestNeighbors(n_neighbors=kk + 1).fit(pts).kneighbors(pts)`; `nbr = nbr[:, 1:]`.
- Rule: A6 (ties by keys or marked).
- Disposition: FIX — neighbours at the k-th distance shared fractionally (or ordered by gene_key) and the count of
  tied neighbours written.
- Area: validate-genotype

### VALIDATE-REFERENCE-34 — C1 — tahoemap/validate.py:146-150, 625-659, 3016
- Summary: each opposite pair gets a verdict text ("move in opposite directions", "NOT opposite in this data", "as
  intended") by thresholds, one of them a literal -0.1 beside OPP_COS.
- Code: `if mc <= -0.1:`; `s += " - together on the nodal map, apart on the signed map, as intended."`.
- Rule: A5 (no verdicts); request "The only interpretation allowed is mathematical".
- Disposition: DELETE — the `reading` column and OPP_COS / TOGETHER / MIX_APART go; the numbers stay.
- Area: validate-genotype

### VALIDATE-REFERENCE-35 — C2 — tahoemap/validate.py:3010-3013
- Summary: an opposite pair whose set was not collected is skipped with no row.
- Code: `if sa is None or sb is None: continue`.
- Rule: A4 (every pair and test written).
- Disposition: UNCAP — one row per listed pair; n_a / n_b = 0 and NaN statistics when a set is missing.
- Area: validate-genotype

### VALIDATE-REFERENCE-36 — C2 — tahoemap/validate.py:673-676
- Summary: a module arm with one gene is not a test unit.
- Code: `if len(ar) >= 2: units.append((m, a, ar))`.
- Rule: A4; brief defaults (no minimum-size filters).
- Disposition: UNCAP — every non-empty arm is a unit.
- Area: validate-genotype

### VALIDATE-REFERENCE-37 — C2 — tahoemap/validate.py:151, 723
- Summary: module_enrichment.csv keeps only tests with overlap >= 2 and p <= 0.05 or q < 0.05; the other tests are
  not written.
- Code: `i, j = np.nonzero((O >= 2) & ((P <= ENRICH_KEEP_P) | (Q < LABEL_Q)))`.
- Rule: A4 ("every ... test is written").
- Disposition: UNCAP — every unit x set test with overlap >= 1 written (a sparse long table); the count of tests
  with overlap 0 (p = 1) written in metrics.json; no p filter.
- Area: validate-genotype

### VALIDATE-REFERENCE-38 — C9 — tahoemap/validate.py:697-698, 731-733, 792
- Summary: hypergeometric p and BH q underflow to 0 for large overlaps; expected and fold are rounded to 3 decimals.
- Code: `P[i, j] = hypergeom.sf(O[i, j] - 1, sp.n, ns[j], nu[i])`; `"expected": round(exp, 3)`.
- Rule: lesson "q underflow: write log10_q beside q"; A4 (values not modified).
- Disposition: SCHEMA — log10_p and log10_q columns (hypergeom.logsf); expected and fold unrounded float64.
- Area: validate-genotype

### VALIDATE-REFERENCE-39 — C3 — tahoemap/validate.py:729, 741
- Summary: enrichment rows with equal p keep the collection order (source, then sorted set names); overlap genes with
  equal |axis_proj| keep col order.
- Code: `df.sort_values(["module", "_a", "p"], kind="mergesort")`; `ov[np.argsort(-np.abs(sp.axis_proj[ov]),
  kind="mergesort")]`.
- Rule: A6.
- Disposition: LABEL-FREE — ties by the set's member-key digest and gene_key; marked.
- Area: validate-genotype

### VALIDATE-REFERENCE-40 — C2 — tahoemap/validate.py:702-706
- Summary: report tables clip long names with '…'; the CSV holds them whole.
- Code: `return t if len(t) <= n else t[:n - 1].rstrip() + "…"`.
- Rule: A4 (full value saved elsewhere).
- Disposition: KEEP — the report states that the CSV holds the whole text.
- Area: validate-genotype

### VALIDATE-REFERENCE-41 — C1 — tahoemap/validate.py:99-117, 787-843, 1130-1208
- Summary: every module gets one "label" chosen by a precedence of set, drug class, weak set, lineage and top genes,
  graded strong / weak by q, fold and independent overlap.
- Code: `if b is not None and not rec["label_weak"]: label, source = rec["set_label"], ...` `elif
  dv.get("_drug_label"): ...`; `weak_reasons`: `q < LABEL_STRONG_Q`, `fold >= LABEL_STRONG_FOLD`.
- Rule: A5 (no grades); D2 (cross-reference tables with no grades); request "no subjective interpretation".
- Disposition: DELETE — label, label_source, label_display, label_weak, label_weak_why go; module_enrichment holds the
  tests (XREF table of module x list overlaps with numbers only).
- Area: validate-genotype

### VALIDATE-REFERENCE-42 — C3 — tahoemap/validate.py:103-105, 832-835
- Summary: a curated control set wins over Hallmark / Reactome when it is a candidate (CURATED_FIRST).
- Code: `ctl = c[(c["source"] == "control") & ~c["weak"].astype(bool)]`; `if len(ctl): c = ctl`.
- Rule: A2; A5; brief 3.6 (suite lists only in the xref layer, off by default).
- Disposition: DELETE — goes with the label (-41).
- Area: validate-genotype

### VALIDATE-REFERENCE-43 — C3 — tahoemap/validate.py:836-843
- Summary: the chosen set is broken by source priority, then the set name, then the arm.
- Code: `key = pd.DataFrame({"p": ..., "s": c["source"].map(SOURCES_ORDER)..., "set": c["set"].astype(str), ...})`.
- Rule: A6 (never by names).
- Disposition: DELETE — goes with the label (-41).
- Area: validate-genotype

### VALIDATE-REFERENCE-44 — C3 — tahoemap/validate.py:745-784, 787-798, 815-821
- Summary: read-sharing groups (Compara identity >= 95, HGNC pseudogene parents, read-through names) decide whether a
  set label is weak.
- Code: `k = independent_overlap(cols, group_of.get(int(m), {}))`; `if indep < LABEL_MIN_OVERLAP: why.append(...)`.
- Rule: A2 (cross-references only as flags); A3; SPACE-74 (read-sharing name rules).
- Disposition: XREF — independent_overlap is an xref column beside overlap; it decides nothing.
- Area: reference-xref

### VALIDATE-REFERENCE-45 — C1 — tahoemap/validate.py:118-119, 127, 1113-1127
- Summary: the read-sharing alert says co-movement "may be read counting, not regulation" and adds a tag to the label.
- Code: `f"... near-identical copies that can share sequencing reads ({...}): part of their co-movement may be read
  counting, not regulation"`; `TAG_READSHARE = "⚠ read-sharing copies"`.
- Rule: A5 ("may be", "regulation"); A3 (flags in flag columns only).
- Disposition: FLAG — a registry flag 'read_sharing_members' with the counts (read_sharing_n of n_genes); the text
  states the counts only.
- Area: validate-genotype

### VALIDATE-REFERENCE-46 — C3 — tahoemap/validate.py:770-771
- Summary: read-sharing groups are ordered by size, then by their first col.
- Code: `return sorted(out, key=lambda g: (-len(g), g[0]))`.
- Rule: A6.
- Disposition: LABEL-FREE — groups ordered by size, then the smallest gene_key of a member.
- Area: validate-genotype

### VALIDATE-REFERENCE-47 — C4 — tahoemap/validate.py:709-718, 1312-1322
- Summary: top_plus / top_minus / top_genes are cut by common.marked_names (8, and 3 + 2), where an alerted gene keeps
  its place but the cut is not stated as "k of N".
- Code: `"top_plus": ", ".join(marked_names(", ".join(tp), 8))`; `marked_names(", ".join(tp), 3) +
  marked_names(", ".join(tm), 2)`.
- Rule: A4 ("k of N"); CORE-09 (marked_names).
- Disposition: UNCAP — arm members are in graph nodes; the columns state "8 of N"; the alert mark moves to a flag
  column (CORE-09).
- Area: validate-genotype

### VALIDATE-REFERENCE-48 — C3 — tahoemap/validate.py:1211-1227
- Summary: the strongest genes and arm order break equal |axis_proj| by col order.
- Code: `cols[np.argsort(-pr, kind="mergesort")[:k]]`; `mem[np.argsort(-np.abs(sp.axis_proj[mem]), kind="mergesort")]`.
- Rule: A6.
- Disposition: LABEL-FREE — ties by gene_key, marked.
- Area: validate-genotype

### VALIDATE-REFERENCE-49 — C1 — tahoemap/validate.py:111-117, 889-1049, 2809-2823
- Summary: each module gets "driving" drug classes ("raised by glucocorticoid receptor agonists"), a "too general"
  verdict, and agreement text between ChEMBL and Tahoe.
- Code: `label_drugs` = `'{raised|lowered} by {class_plural} ({drugs}; class from {source}...)'`; `'; too general to
  name a module'`; `'ChEMBL; Tahoe agrees (...)'`.
- Rule: A5 ("driver", "mechanism"); D2 (drug-target comparisons in a cross-reference table without arrows or
  grades).
- Disposition: NUMBERS-ONLY — an xref table module x drug class: k compounds among the module's strongest drug-doses,
  class size, strongest z; no "raised by", "agrees", "too general" texts.
- Area: validate-genotype

### VALIDATE-REFERENCE-50 — C3 — tahoemap/validate.py:906, 1333
- Summary: classes with equal compound counts are ordered by class name; leads are sorted by name.
- Code: `sorted(per.items(), key=lambda kv: (-len({salt[i] for i in kv[1]}), kv[0]))`; `sorted(leads.items(),
  key=lambda kv: (-len(kv[1]), kv[0]))`.
- Rule: A6.
- Disposition: LABEL-FREE — ties marked (all tied classes listed); no name order decides a row.
- Area: validate-genotype

### VALIDATE-REFERENCE-51 — C2 — tahoemap/validate.py:111-115, 897, 911, 952
- Summary: only the 10 strongest drug-doses with z >= 3 count, a class needs >= 3 compounds, and a class leading > 25%
  of modules is left out of the second pass.
- Code: `top = [int(i) for i in np.argsort(-v, kind="mergesort")[:n_top] if v[i] >= min_z]`; `if k >= min_drugs or
  (k >= 2 and k == size[src].get(c, 0)):`; `general = {k for k, v in leads_all.items() if len(v) > max_share * ...}`.
- Rule: A4 (every test written); brief defaults (no minimum-size filters).
- Disposition: UNCAP — the module x class table holds every class with >= 1 compound among the strongest drug-doses
  (DRIVER_TOP_DD stated "10 of Dn"); no second pass.
- Area: validate-genotype

### VALIDATE-REFERENCE-52 — C6 — tahoemap/validate.py:846-886, 972-997, 1285, 1515
- Summary: drug classes, class plurals, translation membership and Tahoe-to-class matching come from the AI-compiled
  drug_classes.json (through mechanisms) by default.
- Code: `K = MC.drug_classes(out)`; `_same_class`: `drug_classes.json tahoe_moa_classes[t]`; `class_plural` reads
  'plural'.
- Rule: brief 3.6 (drug_classes.json off by default).
- Disposition: OPTION-OFF — validate uses drug_classes.json classes only with `--with-suite-lists`; by default the
  ChEMBL mechanism / ATC classes and Tahoe moa_fine only.
- Area: validate-genotype

### VALIDATE-REFERENCE-53 — C2 — tahoemap/validate.py:155, 870, 874, 1514
- Summary: Tahoe moa_fine values '', 'nan', 'none', 'unclear', 'unknown' are treated as no class and the drug leaves
  the drug check.
- Code: `NO_MOA = {"", "nan", "none", "unclear", "unknown"}`; `tahoe = [set() if m.lower() in NO_MOA else {m} ...]`.
- Rule: A4; A2 (a text rule decides a row).
- Disposition: UNCAP — empty only for '' and NaN; 'unclear' and 'unknown' are values of the column and form a class.
- Area: validate-genotype

### VALIDATE-REFERENCE-54 — C1 — tahoemap/validate.py:962-990
- Summary: class_plural builds English noun phrases from class names with a 36-word noun list.
- Code: `PLURAL_NOUNS = {...}`; `return f"drugs with the mechanism '{name}'"`.
- Rule: A5 ("mechanism"); request "Nothing should be ... changed or modified".
- Disposition: DELETE — classes shown by their source text.
- Area: validate-genotype

### VALIDATE-REFERENCE-55 — C3 — tahoemap/validate.py:1282-1283, 1517, 1525
- Summary: compound identity for counting distinct compounds and for never pairing a molecule with itself is the
  salt_base name rule (or the ChEMBL id).
- Code: `salt = np.array([T.salt_base(d) for d in drug])`; `mol = np.array([cid.get(d) or s for d, s in zip(drug,
  salt)])`.
- Rule: A1; A2; SPACE-14 (same rule for halves).
- Disposition: XREF — 'same molecule' is an xref column (ChEMBL parent id, else the name rule, with matched_by); the
  drug check reports pairs with and without that exclusion.
- Area: reference-xref

### VALIDATE-REFERENCE-56 — C4 — tahoemap/validate.py:912, 1237, 1291
- Summary: a driving class's drug names carry ' ⚠' when every counted dose has an artifact flag; the mark is glued to
  the name inside the drugs text.
- Code: `drugs = [names[ii[0]] + (f" {ALERT}" if alert[ii].all() else "") for ii in comp.values()]`;
  `res["dd_alert"] = np.array([has_artifact(f) for f in fl], dtype=bool)`.
- Rule: A3 (flags only in flag columns); lesson "flag text never glues a label to a word".
- Disposition: FLAG — a separate column with the count of flagged drug-doses per class row; names without marks.
- Area: validate-genotype

### VALIDATE-REFERENCE-57 — C1 — tahoemap/validate.py:120-129, 1052-1101, 2830-2836
- Summary: lineage and Y-chromosome alerts explain co-movement ("move together whatever their regulation", "the
  module partly marks line identity") and give the module a "lineage:" label.
- Code: `f"{ALERT} lineage-restricted: its median gene is expressed in {med:g} of {L} lines (genes expressed in the
  same lines often move together whatever their regulation)..."`; `"... so the module partly marks line identity"`.
- Rule: A5; A3 (alerts as flags with counts only).
- Disposition: FLAG — registry flags 'module_median_lines_below' and 'module_chrY_members' with their numbers
  (median_lines_expressing, lines_core, chrY count); explanation texts deleted; lineage_label deleted (-41).
- Area: validate-genotype

### VALIDATE-REFERENCE-58 — C2 — tahoemap/validate.py:123, 1071-1082
- Summary: lineage_organs lists only organs with hypergeometric p <= 0.05; organs are visited in name order and ties
  of (p, -k) are broken by the organ name.
- Code: `if p <= ORGAN_P: org.append((p, -k, o, k, b))`; `for o in sorted({x for x in o_all if x}):`.
- Rule: A4 (every test written); A6 (never by names).
- Disposition: UNCAP — a module x organ table with k, b, core size and p for every organ with k >= 1 (xref, Organ is
  line metadata); rows ordered by p then k, ties marked.
- Area: validate-genotype

### VALIDATE-REFERENCE-59 — C1 — tahoemap/validate.py:1130-1208, 1997-2080, 3100-3106, 3144-3147
- Summary: module_labels.csv, label_counts and the stage stamp count modules by label kind (strong set, drug class,
  weak, lineage, top genes) and "modules_labelled".
- Code: `rec.update(label=label, label_source=source, label_alert=..., label_display=...)`; `label_counts`:
  `strong_set`, `drug_class`, `weak_set`, `lineage`, `top_genes`.
- Rule: A5 (grades); request "Everything must be objective".
- Disposition: DELETE — module_labels.csv is replaced by numbers-only xref columns per module (best overlap per list
  source with p, q, overlap, fold; organ table; read-sharing counts; chrY count); label counts go.
- Area: validate-genotype

### VALIDATE-REFERENCE-60 — C1 — tahoemap/validate.py:1992-1994, 2039
- Summary: the report carries a rule-change note naming a real module "metallothionein module (113)" and the old
  label "hypoxia".
- Code: `RULE_CHANGE = ("Rule changed in validate version 7: a curated control set now wins over Hallmark and
  Reactome ...")`.
- Rule: A5; A1 (a module number of one run in code text).
- Disposition: DELETE — the text and constant go; nothing replaces them.
- Area: validate-genotype

### VALIDATE-REFERENCE-61 — C1 — tahoemap/validate.py:1338-1387, 2083-2137, 2898-2917
- Summary: gene pairs without a listed link are called "novel" (novel_edges.csv, report section 6, metrics "novel"),
  defined by the absence of STRING / HGNC / pathway links.
- Code: `keep = rel["novel_candidate"].fillna(False).astype(bool)`; report heading of section 6; metrics key
  `"novel"`.
- Rule: A5 ("novel" is named as a banned word); A2; SPACE-66.
- Disposition: XREF + NUMBERS-ONLY — no "novel" file, column or word; the pair numbers stay in relations' pair
  table, and the listed-link columns (string_score, shared_hgnc_group, shared_set_count) are xref columns beside it,
  so a reader filters pairs without a listed link; no selected-pair file is written by validate.
- Area: validate-genotype

### VALIDATE-REFERENCE-62 — C2 — tahoemap/validate.py:1352-1356
- Summary: same-locus and read-through pairs are dropped from the pair list.
- Code: `for c in ("locus", "readthrough_risk"): if c in rel: keep &= ~rel[c].fillna(False).astype(bool)`.
- Rule: A4 (nothing removed; at most flagged); request "Nothing should be removed. At most things can be flagged."
- Disposition: UNCAP — the rows stay with locus / readthrough_risk as flag columns.
- Area: validate-genotype

### VALIDATE-REFERENCE-63 — C8 — tahoemap/validate.py:1359-1362
- Summary: pairs listed twice keep the row with the larger abs_cos; equal abs_cos keep relations' row order.
- Code: `r.sort_values("abs_cos", ascending=False, kind="mergesort").drop_duplicates(["col_a", "col_b"])`.
- Rule: A4 (no silent drop); A6.
- Disposition: FIX — relations writes one row per unordered pair (SPACE items); validate asserts uniqueness instead of
  deduplicating; output order by abs_cos then the pair's gene_keys.
- Area: validate-genotype

### VALIDATE-REFERENCE-64 — C1 — tahoemap/validate.py:1390-1394
- Summary: the gene alert glues the gene symbol to a sentence.
- Code: `f"{ALERT} " + "; ".join(f"{g} is in the vector space only through drug-doses that carry an alert" ...)`.
- Rule: A3; lesson "flag text never glues a label to a word".
- Disposition: FLAG — boolean flag columns evidence_flagged_only_a / _b (registry id) with a template without labels.
- Area: validate-genotype

### VALIDATE-REFERENCE-65 — C1 — tahoemap/validate.py:1397-1440, 2632-2653, 2919-2933
- Summary: arm genes close to a set's members are reported as members "by association" of a set they are not on
  (novel_members.csv, report section 7).
- Code: `cand = np.setdiff1d(mem, sp_set)`; `ok = mc >= GBA_COS`; README section "novel_members.csv".
- Rule: A5 (assigns genes to lists by inference); request "The only interpretation allowed is mathematical".
- Disposition: NUMBERS-ONLY — a gene x list table of mean / max cosine to the list's members in the space (every gene,
  every list, or the k nearest with "k of N"), with no membership claim and no "novel".
- Area: validate-genotype

### VALIDATE-REFERENCE-66 — C2 — tahoemap/validate.py:142-145, 1404-1420, 1436
- Summary: candidates are kept only for q < 0.01, sets <= 300 genes, >= 3 annotated members, mean cos >= 0.5, and the
  first 5 sets per gene.
- Code: `for j in np.where(Q[i] < GBA_Q)[0]`; `if len(st["cols"]) > LABEL_MAX_SET: continue`; `ok = mc >= GBA_COS`;
  `df.groupby("col", sort=False).head(GBA_PER_GENE)`.
- Rule: A4; brief defaults (no minimum-size filters).
- Disposition: UNCAP — follows -65 (no thresholds; caps stated "k of N" with the full table written).
- Area: validate-genotype

### VALIDATE-REFERENCE-67 — C3 — tahoemap/validate.py:1413
- Summary: a candidate whose symbol is a listed name of the set is excluded by name.
- Code: `cand = np.array([k for k in cand if sp.sym[sp.inc[k]].upper() not in st["names"]], dtype=np.int64)`.
- Rule: A1; A2.
- Disposition: XREF — 'listed by name' is an xref column of the gene x list table.
- Area: reference-xref

### VALIDATE-REFERENCE-68 — C3 — tahoemap/validate.py:1435-1439
- Summary: rows are sorted by col, and genes with equal best mean_cos are ordered by col.
- Code: `df.sort_values(["_r", "col", "set_q"], ascending=[False, True, True], kind="mergesort")`.
- Rule: A6.
- Disposition: LABEL-FREE — ties by gene_key, marked.
- Area: validate-genotype

### VALIDATE-REFERENCE-69 — C1 — tahoemap/validate.py:140-141, 2097-2105, 3117-3122
- Summary: lineage pairs with lineage_p >= 0.01 are described as "no stronger than 1 in 100 pairs" and counted as
  edges_lineage_p_ge_0.01.
- Code: `LINEAGE_P_STRONG = 0.01  # a lineage pair with lineage_p >= this is no stronger than 1 in 100 pairs ...`.
- Rule: A5 (a verdict on a p); A4.
- Disposition: NUMBERS-ONLY — lineage_p is a column; no count at a fixed cut, no "stronger" text.
- Area: validate-genotype

### VALIDATE-REFERENCE-70 — C4 — tahoemap/validate.py:1449-1451, 1502, 1526-1531
- Summary: the drug check uses the drug vector embed chose by the trusted flag, and marks names with ' ⚠' by flags.
- Code: `V = np.nan_to_num(np.load(p).astype(np.float64))` (embed/drug_vectors.npy); `names = np.array([d + (f"
  {ALERT}" if u else "") ...])`.
- Rule: A3 (no value depends on a flag); SPACE-41.
- Disposition: FLAG — the drug check runs on drug-dose vectors (one row per drug-dose; per drug the dose with the most
  significant genes, SPACE-41); flag counts in columns; names unmarked.
- Area: validate-genotype

### VALIDATE-REFERENCE-71 — C2 — tahoemap/validate.py:1449, 1457, 1470, 1476
- Summary: drugs without a class or with a zero vector are left out; classes with one drug and checks with fewer than
  3 drugs get no row.
- Code: `has = np.array([bool(x) for x in labels]) & (np.linalg.norm(Un, axis=1) > 0)`; `if len(idx) >= 3:`;
  per class `if len(w) < 2: continue`.
- Rule: A4.
- Disposition: UNCAP — one row per class with n_drugs and NaN statistics when not computable; drugs with no class and
  zero vectors counted in metrics.
- Area: validate-genotype

### VALIDATE-REFERENCE-72 — C2 — tahoemap/validate.py:1504-1508, 1532
- Summary: an 'active' subset (n_sig_genes >= min_active) is computed beside 'all'.
- Code: `active = nsig >= min_active`; `for tag, sel in (("all", has), ("active", has & active)):`.
- Rule: A4.
- Disposition: KEEP — both sets are written; min_active is a stated parameter (embed/info.json).
- Area: validate-genotype

### VALIDATE-REFERENCE-73 — C1 — tahoemap/validate.py:1491-1497, 2568-2593
- Summary: the report's drug check reads the AUROC as whether drug vectors "recover" mechanisms.
- Code: section 3 text of `_report` and the `_drug_check` docstring.
- Rule: A5 ("mechanism"); request "numbers and their definitions only".
- Disposition: NUMBERS-ONLY — the section gives the AUROC definition and the numbers.
- Area: validate-genotype

### VALIDATE-REFERENCE-74 — C3 — tahoemap/validate.py:878-886, 1020-1023, 2599-2609
- Summary: Tahoe classes and ChEMBL classes are paired as "the same class" by casefold equality or by the curated
  drug_classes.json tahoe_moa_classes map.
- Code: `_same_class(c, t)`: `c.casefold() == t.casefold()` or `tahoe_moa_classes`.
- Rule: brief 3.6 (drug_classes.json off by default); A2.
- Disposition: OPTION-OFF — the pairing is read only with `--with-suite-lists`; by default each source is shown on its
  own.
- Area: validate-genotype

### VALIDATE-REFERENCE-75 — C3 — tahoemap/validate.py:1542-1546
- Summary: drug_moa.csv rows with equal AUROC and n_drugs keep the class-name order.
- Code: `tab.sort_values(["_s", "auroc_within_vs_other", "n_drugs"], ascending=[True, False, False],
  kind="mergesort")` (rows built in sorted class-name order, `for cl in sorted({c for x in lab for c in x})`).
- Rule: A6.
- Disposition: LABEL-FREE — ties marked; no name order.
- Area: validate-genotype

### VALIDATE-REFERENCE-76 — C1 — tahoemap/validate.py:1551-1570, 2614-2621
- Summary: drugs with an annotation_alert (Tahoe and ChEMBL disagree by mechanisms' rules) are listed with the alert
  text.
- Code: `for _, r in a[a["annotation_alert"].fillna("").astype(str) != ""].iterrows():`.
- Rule: A3; A5 (a disagreement verdict); TABLES-128.
- Disposition: FLAG — follows TABLES-128 (registry flag with its rule); validate shows counts by flag id.
- Area: validate-genotype

### VALIDATE-REFERENCE-77 — C1 — tahoemap/validate.py:1574-1578, 1626-1638
- Summary: the neighbouring-well text explains causes ("liquid carried from one well to the next") and tiers
  ("'artifact'", "'same mechanism'", "its own effect grows with the dose").
- Code: `NB_INTRO = ("Wells that touch on a plate ... can share signal: liquid carried from one well to the next, or
  a local problem on part of a plate. ...")`.
- Rule: A5; TABLES items on the neighbour rule.
- Disposition: NUMBERS-ONLY — the section shows the rule's definition and numbers; tier names follow the tables fix.
- Area: validate-genotype

### VALIDATE-REFERENCE-78 — C3 — tahoemap/validate.py:1579
- Summary: a caveat names one plate and row of the real run.
- Code: `NB_CAVEAT = "A same-row resemblance below significance (e.g. plate7 row C) is not tested here."`.
- Rule: A1 (a plate name in code); A5.
- Disposition: DELETE — the text and constant go; nothing replaces them.
- Area: validate-genotype

### VALIDATE-REFERENCE-79 — C4 — tahoemap/validate.py:1639-1668
- Summary: the report table orders drug-doses by neighbour tier (artifact, top dose, same mechanism, dose response),
  a flag class, then J; the 200-row cap states "200 of N".
- Code: `rank = {x: i for i, x in enumerate(("artifact", "top dose", "same mechanism", "dose response"))}`;
  `shown.sort_values(["_r", "_j"], ...)`.
- Rule: A3 (no order depends on a flag); A4 (the cap states k of N: conforms).
- Disposition: FLAG — rows ordered by J then dd_key; tier is a column.
- Area: validate-genotype

### VALIDATE-REFERENCE-80 — C9 — tahoemap/validate.py:1589-1600
- Summary: `_split_where` parses the 'plateX W next to V' text written by tables to get the two wells.
- Code: `_split_where(r.get("nb_where"))`.
- Rule: brief 3.2 (schema: one FileSpec per column); a text format read as data is a silent-failure point.
- Disposition: SCHEMA — tables writes nb_well and nb_partner_well columns; validate reads them.
- Area: validate-genotype

### VALIDATE-REFERENCE-81 — C6 — tahoemap/validate.py:43-46, 1774-1890, 2935-2952
- Summary: the 5 line controls (KRAS G12C x Adagrasib, BRAF V600E x three drugs, NR3C1-high x GR agonists, BT-474 x
  ERBB2, TP53 x TOP1/TOP2 poisons) come from control_sets.json and are always run.
- Code: `ctl = json.load(fh).get("line_controls", [])`.
- Rule: brief 3.6 (5 line controls off by default); D2 (genotype and drug-target comparisons in an xref table with
  no arrows, signs or grades).
- Disposition: OPTION-OFF — run only with `--with-suite-lists`; the general genotype x drug-dose table is xref
  genotype's (DIRECTION-113).
- Area: validate-genotype

### VALIDATE-REFERENCE-82 — C3 — tahoemap/validate.py:1700-1731
- Summary: line groups are chosen by text rules on line metadata (driver_changes pattern, cell_name, tp53_status with
  'not recorded' also matching 'wild type', baseline of a gene by symbol >= 1.5 x median).
- Code: `g = np.array([pat in [x.strip() for x in t.split(";")] for t in dc], dtype=bool)`; `same = {st} | ({"wild
  type"} if st == "not recorded" else set())`.
- Rule: A2 (genotype is a cross-reference); D2.
- Disposition: XREF — line groups come from the xref genotype part (one group definition per genotype value, by rule
  name); no special case that merges two statuses.
- Area: validate-genotype

### VALIDATE-REFERENCE-83 — C3 — tahoemap/validate.py:1734-1771
- Summary: control drugs are matched by molecule_key of names, by drug_classes.json classes, or by Tahoe / ChEMBL
  target gene text.
- Code: `want = {MC.molecule_key(x) for x in rule["names"]}`; `K = MC.drug_classes(out)`; `tah = {x.strip().upper()
  for x in re.split(r"[,;]", str(r.get("targets") or ""))}`.
- Rule: A2; D2 (drug-target comparisons in xref).
- Disposition: XREF — drug sets by name, class and target come from the xref drug tables with matched_by.
- Area: reference-xref

### VALIDATE-REFERENCE-84 — C8 — tahoemap/validate.py:1845-1850
- Summary: the permutation seeds include the control's name.
- Code: `stable_seed("validate", "line control", e["name"], int(dd_))`; `stable_seed("validate", "line control beta",
  e["name"], int(dd_))`.
- Rule: A6 (seeds from constants and sizes, never names); CORE-10.
- Disposition: LABEL-FREE — seed from constants, group size, line count and the dd_key (keys.label_free_seed).
- Area: validate-genotype

### VALIDATE-REFERENCE-85 — C8 — tahoemap/validate.py:1678-1697
- Summary: the line-control p is a Monte Carlo of 2,000 shuffles with floor 1/2,001, even when the number of
  arrangements C(n, k) is small enough to enumerate.
- Code: `for _ in range(int(n_perm)): idx = rng.choice(n, k, replace=False)`; `return float(a), float((1 + hits) /
  (1 + n_perm))`.
- Rule: lesson "own-permutation p has a floor of 1/(perms+1) (note: exact enumeration when the number of arrangements
  is small is uniform and removes the floor; decide in the spec)".
- Disposition: FIX — exact p by enumeration when C(n, k) <= LINE_PERM, else Monte Carlo; a column p_method ('exact' /
  'monte carlo') and n_perm.
- Area: validate-genotype

### VALIDATE-REFERENCE-86 — C5 — tahoemap/validate.py:1787-1790, 1842-1850
- Summary: the line-control AUROC uses sel_z and response_strength from tables (corrected values) with no uncorrected
  twin.
- Code: `r = pd.read_parquet(rp, columns=[... "sel_z", "selective", "response_strength" ...])`.
- Rule: D1; brief 3.4 (response_uncorrected).
- Disposition: TWIN — auroc and p also on the uncorrected twins (response_uncorrected and its sel_z twin).
- Area: validate-genotype

### VALIDATE-REFERENCE-87 — C2 — tahoemap/validate.py:1851-1854
- Summary: top_lines lists the 5 lines with the highest sel_z with no "5 of N".
- Code: `o = np.argsort(-np.nan_to_num(z, nan=-np.inf), kind="mergesort")[:5]`.
- Rule: A4.
- Disposition: UNCAP — "5 of N" stated; per-line values in tables/drug_line_response.parquet named; ties by line_key.
- Area: validate-genotype

### VALIDATE-REFERENCE-88 — C4 — tahoemap/validate.py:1855-1856
- Summary: the flags text gets a '⚠ ' prefix when has_artifact (the artifact class) is true.
- Code: `ftxt = ((f"{ALERT} " if has_artifact(fl) else "") + fl) if fl else ""`.
- Rule: A3; A5 ("artifact").
- Disposition: FLAG — flag ids copied as they are; no prefix.
- Area: validate-genotype

### VALIDATE-REFERENCE-89 — C3 — tahoemap/validate.py:307-320, 1805-1824, 2435-2463
- Summary: synthetic truth checks pick drugs and lines by name ('Doxorubicin', 'Topotecan', the generator's lines).
- Code: `pick = [d for d in drugs_tab["drug"].astype(str) if d.split(" (")[0] in ("Doxorubicin", "Topotecan")]`.
- Rule: brief 3.7 (test drivers in package `harness`); A1.
- Disposition: TEST — truth checks move to the harness (they read ground_truth.json keys by entity, mapped through the
  relabelling); validate has no truth argument.
- Area: harness-docs

### VALIDATE-REFERENCE-90 — C6 — tahoemap/validate.py:131-133, 1894-1923, 1952-1961, 2545-2550
- Summary: translation-inhibitor candidates are found by regex on ChEMBL mechanism text and a Tahoe moa_fine value,
  against drug_classes.json membership.
- Code: `TL_CANDIDATE = re.compile(r"protein synthesis|ribosom", re.I)`; `TL_NOT = re.compile(r"bacteri", re.I)`.
- Rule: brief 3.6 (drug_classes.json off by default; NAME_PATTERN_RE-like rules off by default); A2.
- Disposition: OPTION-OFF — runs only with `--with-suite-lists`.
- Area: validate-genotype

### VALIDATE-REFERENCE-91 — C1 — tahoemap/validate.py:2495-2527
- Summary: report section 1 asks "Do known programmes hang together", calls the control sets "literature, not Tahoe"
  (they are AI-compiled, brief 3.6), and explains translation inhibitors ("blocking translation stabilises
  short-lived mRNAs").
- Code: `"## 1. Do known programmes hang together in the vector space?"`; `"Curated control sets
  (tahoemap/data/control_sets.json; literature, not Tahoe)"`.
- Rule: A5; brief 3.6 (the lists are labelled as suite lists); request "I do not want an AI to be re-adding things".
- Disposition: NUMBERS-ONLY — the section states the statistic's definition and the list's source as 'suite list
  (AI-compiled)' when the option is on.
- Area: validate-genotype

### VALIDATE-REFERENCE-92 — C1 — tahoemap/validate.py:2513-2515, 2534-2538, 3078-3081
- Summary: the report and metrics count sets with auroc_cos >= 0.6 and p <= 0.05.
- Code: `int((tested['auroc_cos'] >= 0.6).sum())`; metrics `n_auroc_cos_ge_0.6`, `n_p_random_le_0.05`.
- Rule: A5 (counts at fixed cuts read as verdicts); request ("The only interpretation allowed is mathematical (and
  done uniformly)").
- Disposition: KEEP — counts at stated uniform cuts are mathematical; the key names carry the cut.
- Area: validate-genotype

### VALIDATE-REFERENCE-93 — C2 — tahoemap/validate.py:2541-2542
- Summary: the Hallmark table in the report shows 12 sets with no "12 of N".
- Code: `_set_rows(d.sort_values("auroc_cos", ascending=False), 12, n_null)`.
- Rule: A4 ("k of N"; full list elsewhere).
- Disposition: UNCAP — "12 of N; all in control_sets.csv".
- Area: validate-genotype

### VALIDATE-REFERENCE-94 — C1 — tahoemap/validate.py:2552-2561
- Summary: report section 2 states what opposite programmes "should" do on each map ("expected to move in opposite
  directions", "it should put them in the same module").
- Code: `"## 2. Opposite programmes: apart in the vector space, together on the nodal map"`.
- Rule: A5.
- Disposition: NUMBERS-ONLY — the section defines the statistics (cross cosine, centroid distance, mixing).
- Area: validate-genotype

### VALIDATE-REFERENCE-95 — C4 — tahoemap/validate.py:2083-2137
- Summary: report section 6 splits pairs into "no lineage alert" and "lineage" tables (a flag decides the table) and
  cuts each at NOVEL_TOP with embed.capped extras.
- Code: `shown = capped(np.arange(len(sub)), ~alert, NOVEL_TOP)`; `L += table(~lin, "Top pairs without a lineage
  alert")`; `L += table(lin, f"Top lineage pairs {ALERT}")`.
- Rule: A3 (no file / table / order depends on a flag); A4; SPACE-45.
- Disposition: UNCAP — one table by value, "25 of N", flags as columns (follows -61).
- Area: validate-genotype

### VALIDATE-REFERENCE-96 — C4 — tahoemap/validate.py:1978-1982, 2632-2653
- Summary: report section 7 shows 25 genes plus capped unflagged extras.
- Code: `top = top.iloc[capped(np.arange(len(top)), ~m_alert, 25)]`; `_also_clean` states how many unflagged items
  embed.capped added.
- Rule: A3; A4; SPACE-45.
- Disposition: UNCAP — follows -65 ("25 of N", flags as columns).
- Area: validate-genotype

### VALIDATE-REFERENCE-97 — C2 — tahoemap/validate.py:2059-2068
- Summary: report section 5 lists the 20 largest modules and states "20 of N; all in module_labels.csv".
- Code: `labels.sort_values("n_genes", ascending=False, kind="mergesort").head(20)`.
- Rule: A4 (conforms).
- Disposition: KEEP — the cap states k of N; ties of n_genes by module number (graph's label-free order).
- Area: validate-genotype

### VALIDATE-REFERENCE-98 — C1 — tahoemap/validate.py:2140-2170
- Summary: kinds are described with arrows ("recorded mutation -> a gene's drug response") and grades ("A: passes
  every check ...; C: a glimpse, a lead to check, not a finding").
- Code: `DIR_KIND_WORDS = {"genotype_response": "recorded mutation -> a gene's drug response", ...}`; `DIR_GRADES =
  ("A: passes every check listed in direction/README.md; B: read its alerts; C: a glimpse, ...")`.
- Rule: A5 (no arrows, grades); D2.
- Disposition: DELETE — the text and constant go; nothing replaces them.
- Area: validate-genotype

### VALIDATE-REFERENCE-99 — C1 — tahoemap/validate.py:2173-2229
- Summary: `_planted_direction` reads planted direction answers of the synthetic truth through direction's arrows.
- Code: `if name == "top2_poisons": genes = set(p.get("genes") or [])`.
- Rule: D2; brief 3.5 (direction.py replaced by comparisons.py); brief 3.7 (test drivers in harness).
- Disposition: DELETE — truth checks of comparisons move to the harness (-89).
- Area: validate-genotype

### VALIDATE-REFERENCE-100 — C1 — tahoemap/validate.py:2232-2464
- Summary: report section 10 ("which gene probably acts on which") and metrics "direction" summarise direction's
  edges by grade A / B / C, signs and arrows; it imports direction_view.
- Code: `from . import direction_view as DV`; `head = "## 10. Direction: which gene probably acts on which"`.
- Rule: A5 ("probably"); D2 (no arrows, signs or grades); brief 3.5 (keep consumers working when comparisons lands).
- Disposition: DELETE — rebuilt as numbers-only counts from comparisons (tests per kind, BH q counts, null-control
  rates) and the xref genotype table; no grades or arrows; imports comparisons_view.
- Area: validate-genotype

### VALIDATE-REFERENCE-101 — C1 — tahoemap/validate.py:2669-2696
- Summary: the caveats interpret the data ("Correlation is not mechanism", "may be co-regulation", "relations driven
  by mutated pathways ... may not hold in normal cells").
- Code: `"- Correlation is not mechanism: two genes with a high cosine respond alike ... that may be co-regulation, a
  shared upstream stress, or a shared cell-state change."`.
- Rule: A5 ("mechanism", "may be"); request "The actual analysis should be done and sent to appropriate experts".
- Disposition: NUMBERS-ONLY — the caveats state facts of the design (one time point, line count, the halves) and no
  readings.
- Area: validate-genotype

### VALIDATE-REFERENCE-102 — C9 — tahoemap/validate.py:2681-2682
- Summary: a run result is hard-coded in the report text: "98% of the top-100 partners pass it".
- Code: `"both halves guards against single-compound effects, not against everything; 98% of the top-100 partners
  pass it."`.
- Rule: A4 / silent error: a number that does not come from this run's data.
- Disposition: FIX — the share computed from relations' outputs of this run, or the sentence deleted.
- Area: validate-genotype

### VALIDATE-REFERENCE-103 — C1 — tahoemap/validate.py:2714-2963
- Summary: the README (parsed by the explorer) carries interpretation words ("does the vector space recover known
  biology, and what in it is new?", "candidate new gene-gene relations", "guilt by association") and states
  "version 7" while VERSION = 9.
- Code: `README = """# validation/ - does the vector space recover known biology, and what in it is new?`;
  `"(tahoemap/validate.py, version 7)"`; `## novel_edges.csv - candidate new gene-gene relations`.
- Rule: A5; lesson "No interpretation words in docstrings or README texts either".
- Disposition: NUMBERS-ONLY — README generated from the schema FileSpecs (column, dtype, definition) with the version
  from VERSION; the '## <file>.csv - <what>' and '| `col` | meaning |' format kept for explorer.validation_docs.
- Area: validate-genotype

### VALIDATE-REFERENCE-104 — C9 — tahoemap/validate.py:2972
- Summary: RuntimeWarnings are silenced for the whole process, so divide-by-zero and NaN warnings of every later stage
  in the same process are hidden.
- Code: `warnings.filterwarnings("ignore", category=RuntimeWarning)`.
- Rule: C9 (silent failures).
- Disposition: FIX — `with np.errstate(...)` around the computations that expect NaN; no process-wide filter.
- Area: validate-genotype

### VALIDATE-REFERENCE-105 — C9 — tahoemap/validate.py:3131; tahoemap/common.py:239-243
- Summary: metrics.json is written with Python's json defaults, so NaN values become the non-standard token NaN.
- Code: `write_json(metrics, os.path.join(vd, "metrics.json"))` (json.dump with allow_nan=True).
- Rule: brief 3.2 (contract: atomic writes, schema); C9 (a file other readers fail to parse).
- Disposition: FIX — common.write_json writes NaN as null (allow_nan=False after conversion); schema states it.
- Area: contract

### VALIDATE-REFERENCE-106 — C8 — tahoemap/validate.py:2496-2497, 3154
- Summary: report.md carries the write time and the stamp carries minutes; two runs on the same data differ.
- Code: `f"{time.strftime('%Y-%m-%d %H:%M')}. "`; `"minutes": round((time.time() - t0) / 60, 2)`.
- Rule: lesson "Volatile keys are exact names (... minutes ...)"; harness compare_outputs.
- Disposition: TEST — 'minutes' listed as a volatile key by exact name; the report timestamp moved to a run-facts
  line that the comparison skips by exact pattern (or removed from report.md).
- Area: harness-docs

### VALIDATE-REFERENCE-107 — C9 — tahoemap/validate.py:454-462, 480-488, 852-859, 1244, 1289, 1523, 1910, 3072
- Sites: 454-462, 480-488, 852-859, 1244-1245, 1289-1294, 1519-1524, 1557-1559, 1910-1911, 2485-2488, 3069-3073.
- Summary: missing or broken inputs change results without a record: no cell-cycle shares (alert by flag only),
  atlas flags instead of tables flags, no drug classes, no read-sharing groups, a silent `except Exception: pass` on
  ChEMBL ids (then every molecule is the name rule), an empty TL candidate list, no line count, no relations /
  tables info.
- Code: `except Exception:  # noqa: BLE001` / `pass` (1523-1524); `except Exception: return []` (1910-1911); `except
  (OSError, ValueError): pass` (3072-3073).
- Rule: C9 (silent failures); A4.
- Disposition: FIX — each fallback writes its reason to validation/info.json and stages/validate.json
  (inputs_missing: {name: reason}); exceptions other than a missing optional file are raised.
- Area: validate-genotype

## B. tahoemap/reference.py

### VALIDATE-REFERENCE-108 — C1 — tahoemap/reference.py:1-5
- Summary: the module docstring states the purpose as deciding whether a relation is "known or new".
- Code: `"""reference - public annotation for every Tahoe gene: ... so that a relation found in the data can be called
  known or new.`
- Rule: A5 ("novel" and similar); lesson (no interpretation words in docstrings).
- Disposition: NUMBERS-ONLY — docstring states which sources are fetched and which columns are written.
- Area: reference-xref

### VALIDATE-REFERENCE-109 — C7 — tahoemap/reference.py:57-60, 89, 1274
- Summary: the stage runs after tensor and before tables, and tables, embed, relations and direction read its outputs
  (annotations, gene_coords, paralogues, drug classes, sources.json), so cross-references reach numeric stages.
- Code: `Further sources (stage version 2; the stage runs right after tensor, before tables, as it reads atlas/
  only)`; `"""out = the tahoemap output folder. Writes out/reference/. Reads atlas/ only (so it runs before
  tables).`.
- Rule: A2; brief 3.3 ("then reference, xref ... The numeric stages (up to comparisons) never read reference or xref
  outputs").
- Disposition: XREF — reference moves after comparisons in cli STAGES; every numeric-stage read of reference/ is
  removed or moved into an xref part (registered in `xref_registry.py`, checked by `check_numeric_tree`).
- Area: reference-xref

### VALIDATE-REFERENCE-110 — C6 — tahoemap/reference.py:47-51, 1418-1430, 1445-1447
- Summary: drug_classes.parquet is built by default from the AI-compiled tahoemap/data/drug_classes.json rules
  (mechanisms.assign_classes) and the code constants.
- Code: `dA, dM, dK, cst = MECH.assign_classes(drugs, snap, hgnc=h)`; `write_parquet(dK, os.path.join(rd,
  MECH.FILES["classes"]))`.
- Rule: brief 3.6 (drug_classes.json off by default; `--with-suite-lists` in the xref layer only); TABLES-115..135.
- Disposition: OPTION-OFF — by default classes come from ChEMBL ATC / mechanism records only, source column says so;
  drug_classes.json classes added only with `--with-suite-lists`, source 'suite list (AI-compiled)'.
- Area: reference-xref

### VALIDATE-REFERENCE-111 — C1 — tahoemap/reference.py:1428-1430, 1460-1462
- Summary: the stage counts and logs "annotation alerts" (Tahoe and ChEMBL disagree by mechanisms' rules) and writes
  annotation_alerts into sources.json and the stamp.
- Code: `log(f"  drugs: {cst['drugs']} (... {cst['annotation_alerts']} with an annotation alert); classes: ...")`.
- Rule: A3; A5; TABLES-128.
- Disposition: FLAG — follows TABLES-128 (registry flag); the summary counts flags by id.
- Area: reference-xref

### VALIDATE-REFERENCE-112 — C6 — tahoemap/reference.py:924
- Summary: the drug metadata parquet is read with every column, which includes Tahoe's AI-written
  'gpt-notes-approval', and the frame is merged into the drug table.
- Code: `m = pd.concat([pd.read_parquet(p) for p in paths], ignore_index=True).drop_duplicates("drug")`; `d =
  d.merge(m, on="drug", how="left")`.
- Rule: brief 3.5 ("Tahoe's drug metadata column 'gpt-notes-approval' (AI-written text in the source) is never read or
  copied; `sources.json` records why"); request "I do not want an AI to be re-adding things".
- Disposition: FIX — `pd.read_parquet(p, columns=[...])` with the named columns (drug, targets, moa-fine, moa-broad,
  pubchem_cid and the other non-AI columns listed in code); sources.json `tahoe_annotation.columns_not_read` lists
  'gpt-notes-approval' with the reason; a test asserts the column name never appears in reference outputs.
- Area: reference-xref

### VALIDATE-REFERENCE-113 — C3 — tahoemap/reference.py:913, 924, 931
- Summary: drugs are the sorted drug names; when a drug appears in several metadata rows (or several drugdose.csv
  rows) the first row in file order is kept with no record of the others.
- Code: `names = sorted(set(dd["drug"].astype(str)))`; `.drop_duplicates("drug")` (924, 931).
- Rule: A6 (no file order decides); A4 (no silent drop); A3 (flag, do not choose).
- Disposition: LABEL-FREE + FLAG — rows in dd_key order of the drug's first drug-dose; repeated metadata rows kept in
  a long table (drug, row, value) and a flag 'metadata rows disagree' when their values differ.
- Area: reference-xref

### VALIDATE-REFERENCE-114 — C2 — tahoemap/reference.py:319-340
- Summary: only genes.csv rows with kind == 'gene' (the kept genes of the effects stage) are annotated.
- Code: `g = g[g["kind"] == "gene"].sort_values("col")`.
- Rule: D5 ("Every layer, every token"); A4.
- Disposition: UNCAP — one annotation row per token (G = 62,713) after the core conversion; tokens with zero reads
  carry the flag 'no reads in the source'.
- Area: reference-xref

### VALIDATE-REFERENCE-115 — C3 — tahoemap/reference.py:335-339
- Summary: a token listed twice in the gene metadata gets the Ensembl id of its first row (file order) with no record
  of a second id.
- Code: `gm = gm.drop_duplicates("token_id")`.
- Rule: A4; A6; A3.
- Disposition: FLAG — all ids kept ('|'-joined in ensembl_ids) and a flag 'token has k Ensembl ids'; matching uses
  each.
- Area: reference-xref

### VALIDATE-REFERENCE-116 — C2 — tahoemap/reference.py:349-350
- Summary: only HGNC records with status 'Approved' are read.
- Code: `h = h[h["status"].fillna("Approved") == "Approved"]`.
- Rule: A4.
- Disposition: KEEP — withdrawn records are not gene records; the count read and the count skipped are written to
  sources.json.
- Area: reference-xref

### VALIDATE-REFERENCE-117 — C3 — tahoemap/reference.py:500-511, 514-539
- Summary: HGNC matching is one-to-one; a record claimed by two tokens in one step goes to the lower Tahoe row (lower
  col), and the other token gets no record.
- Code: `cand.sort_values(["pri", "i"], kind="stable").drop_duplicates("i").drop_duplicates("j")`.
- Rule: A6 (ties never by order of labels); A4 (no silent drop).
- Disposition: LABEL-FREE + FLAG — every token whose rule hits a record gets it (many-to-one allowed), with
  matched_by and a flag 'HGNC record shared by k tokens'; no row-order tie-break.
- Area: reference-xref

### VALIDATE-REFERENCE-118 — C3 — tahoemap/reference.py:19-25, 520-539
- Summary: tokens are matched to HGNC by Ensembl id, then by symbol, previous symbol and alias (name rules); the
  docstring says alias matches should be treated "as tentative".
- Code: steps `ensembl_id`, `symbol`, `prev_symbol`, `alias_symbol`; `alias_symbol  Tahoe symbol = an alias of exactly
  one record (aliases are reused across genes: treat as tentative)`.
- Rule: A2 (name rules only in xref, rule-caused in variant K); A5 ("tentative").
- Disposition: XREF — conforms as an xref rule once reference runs after the numeric stages (-109); matched_by is the
  record of the rule; the word "tentative" deleted.
- Area: reference-xref

### VALIDATE-REFERENCE-119 — C3 — tahoemap/reference.py:542-563
- Summary: coordinates come from the first GTF row per gene_id, then by a unique gene_name matching the Tahoe or HGNC
  symbol.
- Code: `pos[miss] = ann.loc[miss, key].map(uniq).fillna(-1).astype(np.int64)`; `ann.loc[ok, "chrom"] =
  g["seqname"].to_numpy()[p]`.
- Rule: A2; A6.
- Disposition: XREF — a coords_matched_by column (ensembl_id, hgnc_ensembl, gene_name_symbol, gene_name_hgnc); a
  gene_id with several GTF gene rows flagged.
- Area: reference-xref

### VALIDATE-REFERENCE-120 — C2 — tahoemap/reference.py:122, 551, 727
- Summary: GTF genes on scaffolds and patches (not 1-22, X, Y, MT) are left out of gene_coords.parquet and of name
  matching.
- Code: `PRIMARY_CHROMS = {str(i) for i in range(1, 23)} | {"X", "Y", "MT"}`; gene_coords keeps rows on
  PRIMARY_CHROMS.
- Rule: A4.
- Disposition: UNCAP — every GTF gene row written with a column primary_chrom (bool).
- Area: reference-xref

### VALIDATE-REFERENCE-121 — C2 — tahoemap/reference.py:121, 439-454
- Summary: UniProt FUNCTION text is cut at 1,200 characters and its evidence tags and PubMed lists are removed.
- Code: `FUNCTION_MAX = 1200`; `s = _ECO.sub("", s)`; `s = _REFS.sub("", s)`; `s = s[:cut + 1] if cut >= maxlen // 2
  else s[:maxlen - 1].rstrip() + "…"`.
- Rule: A4 (capped text states k of N, full text elsewhere); request "Nothing should be ... changed or modified".
- Disposition: UNCAP — function_full (the source text as given) beside function; function_chars (length of the full
  text).
- Area: reference-xref

### VALIDATE-REFERENCE-122 — C2 — tahoemap/reference.py:420-432
- Summary: protein_name keeps the recommended name only; alternative names in brackets are dropped.
- Code: `_recommended_name`: text before the first ' (' or ' [' at bracket depth 0.
- Rule: A4.
- Disposition: UNCAP — protein_names_full (the UniProt field as given) beside protein_name.
- Area: reference-xref

### VALIDATE-REFERENCE-123 — C3 — tahoemap/reference.py:572-602
- Summary: UniProt entries are found by HGNC id (accession ties by accession string order), else by a gene_primary
  name unique in UniProt; names on two entries are dropped.
- Code: `c = c.sort_values(["pri", "acc"], kind="stable").drop_duplicates("i")`; `by_name =
  by_name[(by_name.index != "") & ~by_name.index.duplicated(keep=False)]`.
- Rule: A2; A4 (no silent drop).
- Disposition: XREF — every matching accession kept (uniprot_all), with uniprot_matched_by; the chosen one stays a
  column.
- Area: reference-xref

### VALIDATE-REFERENCE-124 — C2 — tahoemap/reference.py:123-125, 1221-1227
- Summary: HGNC's own Ensembl id (hgnc_ensembl) and UniProt ids (hgnc_uniprot) are kept in memory only; HGNC's
  uniprot_ids are overwritten by the reviewed entry.
- Code: `ann.loc[ok, "uniprot"] = h["uniprot_ids"].to_numpy()[j]  # replaced by the reviewed entry, if any`;
  ANN_COLUMNS has no hgnc_ensembl / hgnc_uniprot.
- Rule: A4 (nothing removed).
- Disposition: UNCAP — hgnc_ensembl and hgnc_uniprot written in annotations.parquet.
- Area: reference-xref

### VALIDATE-REFERENCE-125 — C3 — tahoemap/reference.py:596-601
- Summary: entrez_id is filled from the first UniProt GeneID cross-reference where HGNC had none.
- Code: `gid = u["xref_geneid"].str.split(";").str[0].str.strip().to_numpy()[p]`.
- Rule: A4; A6 (first in source order).
- Disposition: FLAG — all GeneIDs kept (entrez_ids) and a flag when there are several.
- Area: reference-xref

### VALIDATE-REFERENCE-126 — C3 — tahoemap/reference.py:605-625
- Summary: symbol_to_col gives each symbol one token: the first col with that approved symbol, else the lowest col
  with that Tahoe symbol; external lists therefore reach one token per symbol.
- Code: `if s and s not in m: m[s] = int(c)` over cols in col order.
- Rule: A6 (ties never by order); D5 (every token in every layer); A4.
- Disposition: LABEL-FREE + UNCAP — symbol -> all tokens (one membership row per token, marked 'symbol on k
  tokens').
- Area: reference-xref

### VALIDATE-REFERENCE-127 — C2 — tahoemap/reference.py:120, 628-641, 661
- Summary: gene sets with fewer than 3 or more than 1,000 placed genes are not written.
- Code: `SET_MIN, SET_MAX = 3, 1000`; `if SET_MIN <= len(cols) <= SET_MAX:`.
- Rule: A4; brief defaults ("tests carry no minimum-size filters").
- Disposition: UNCAP — every set written with n_present; size filters only in readers, stated.
- Area: reference-xref

### VALIDATE-REFERENCE-128 — C2 — tahoemap/reference.py:633
- Summary: set members whose symbol is not placed are dropped with no record; only set_size and n_present remain.
- Code: `cols = sorted({symmap[g] for g in genes if g in symmap})`.
- Rule: A4.
- Disposition: UNCAP — gene_set_members_unplaced (source, set, listed symbol) written.
- Area: reference-xref

### VALIDATE-REFERENCE-129 — C9 — tahoemap/reference.py:648-650
- Summary: HGNC records whose gene_group and gene_group_id lists have unequal lengths are skipped silently.
- Code: `ok = names.str.len() == ids.str.len()`.
- Rule: C9; A4.
- Disposition: FIX — the count of skipped records written to sources.json with the record ids.
- Area: reference-xref

### VALIDATE-REFERENCE-130 — C2 — tahoemap/reference.py:666, 697, 1272
- Summary: STRING links with combined_score < 400 are not written.
- Code: `b = b.filter(pc.greater_equal(b.column("combined_score"), min_score))`; `min_string_score=400`.
- Rule: A4; brief defaults.
- Disposition: UNCAP — every link with both proteins placed written (score int32); 400 is a reader's parameter.
- Area: reference-xref

### VALIDATE-REFERENCE-131 — C3 — tahoemap/reference.py:676-677, 857-859
- Summary: an Ensembl gene id that is both one token's HGNC id and another token's Tahoe id maps to the later
  assignment (Tahoe's id wins), and two tokens with one Tahoe id map to the higher col.
- Code: `for key in ("hgnc_ensembl", "ensembl_id"): ens2col.update({e: int(c) for e, c in zip(ann[key], ann["col"])
  if e})`.
- Rule: A6; D5.
- Disposition: LABEL-FREE — ENSG -> all tokens; a STRING / Compara pair is written for each token pair, marked
  'gene id on k tokens'.
- Area: reference-xref

### VALIDATE-REFERENCE-132 — C3 — tahoemap/reference.py:680-684
- Summary: STRING proteins not placed by Ensembl id are placed by STRING preferred_name through symbol_to_col.
- Code: `col[miss] = info.loc[miss, "name"].map(symmap).fillna(-1).astype(np.int64)`.
- Rule: A2 (a name rule; rule-caused in variant K).
- Disposition: XREF — a placed_by column (ensembl, name) on string_pairs.parquet.
- Area: reference-xref

### VALIDATE-REFERENCE-133 — C2 — tahoemap/reference.py:704, 712-713
- Summary: links between two proteins of one token are dropped; repeated pairs keep the maximum score.
- Code: `m2 = a != c`; `d.sort_values("score", ascending=False, kind="stable").drop_duplicates(["col_a", "col_b"])`.
- Rule: A4.
- Disposition: KEEP — a gene with itself is not a pair; the maximum is a stated aggregation (n_links per pair can be
  added).
- Area: reference-xref

### VALIDATE-REFERENCE-134 — C8 — tahoemap/reference.py:877-880
- Summary: homology_type of a pair is the first row's after sorting by identity descending; equal identity keeps file
  order.
- Code: `d.sort_values(["col_a", "col_b", "identity"], ascending=[True, True, False], kind="stable")`;
  `homology_type=("homology_type", "first")`.
- Rule: A6.
- Disposition: LABEL-FREE — all distinct types of the pair written ('|'-joined, sorted).
- Area: reference-xref

### VALIDATE-REFERENCE-135 — C9 — tahoemap/reference.py:737-812
- Summary: every kept Compara row is held in a Python list before writing the cache (a few million rows of 5 strings).
- Code: `_compara_rows` appends to a list; the cache is written after the stream ends.
- Rule: lesson (memory counted; mem_need); C9 (memory at real size).
- Disposition: FIX — rows written to the gzipped cache in blocks while streaming; mem_need states the peak.
- Area: reference-xref

### VALIDATE-REFERENCE-136 — C9 — tahoemap/reference.py:1443-1444
- Summary: an earlier paralogues.parquet is deleted with os.remove when this run has no Compara data; on Windows the
  delete fails while a reader holds the file open.
- Code: `os.remove(ppath)  # an earlier run's file: this run has no Compara data`.
- Rule: lesson "Close memory maps before os.replace/delete (Windows)"; A4 (a file removed).
- Disposition: FIX — keep the file and record in sources.json that it is from an earlier run (or write an empty file
  with the schema through common's atomic write).
- Area: reference-xref

### VALIDATE-REFERENCE-137 — C9 — tahoemap/reference.py:308-310, 845-846, 1192-1194
- Summary: the .meta.json files are written directly (not atomically) after the data file is replaced.
- Code: `with open(dest + ".meta.json", "w", encoding="utf-8") as fh: json.dump(meta, fh, indent=1)`.
- Rule: brief 3.2 (atomic writes in common).
- Disposition: FIX — common's atomic JSON write.
- Area: reference-xref

### VALIDATE-REFERENCE-138 — C2 — tahoemap/reference.py:1099-1100
- Summary: mechanism references are cut to the first 5.
- Code: `for r in x.get("mechanism_refs") or []][:5]})`.
- Rule: A4 ("k of N").
- Disposition: UNCAP — every reference kept; n_refs written.
- Area: reference-xref

### VALIDATE-REFERENCE-139 — C8 — tahoemap/reference.py:1050-1063, 1140-1208
- Summary: ChEMBL hits are recorded in the server's answer order and the snapshot is cached; a rerun reuses it.
- Code: `fetch_chembl` uses the cached chembl_drugs.json when it covers every (drug, pubchem_cid).
- Rule: A6 (an outside order); reproducibility.
- Disposition: KEEP — the cached snapshot fixes the answer; the ChEMBL release is recorded (sources.json chembl).
- Area: reference-xref

### VALIDATE-REFERENCE-140 — C3 — tahoemap/reference.py:950-978
- Summary: drug names are matched to ChEMBL by name rules (salt_base, cation first, molecule_key, Greek letters
  spelt out, '/'-split combination parts).
- Code: `name_variants` returns (rule, text) for `name`, `salt_base`, `cation_first`, `molecule_key`.
- Rule: A2 (name rules only in xref; rule-caused in variant K).
- Disposition: XREF — conforms once reference runs after the numeric stages (-109); the rule of each hit is recorded
  (field, rule, text).
- Area: reference-xref

### VALIDATE-REFERENCE-141 — C8 — tahoemap/reference.py:99-119
- Summary: the release of HGNC, UniProt, NCBI and Reactome is not recorded (URLs point at 'current' files); only
  the download date and Last-Modified are written.
- Code: SOURCES entries for hgnc, uniprot, ncbi, reactome have no release field; `meta = {"url": used, "downloaded":
  _now(), "last_modified": ..., "bytes": n}`.
- Rule: reproducibility (C8).
- Disposition: FIX — sources.json records a content digest (sha256) of each raw file and the release text where the
  source states one.
- Area: reference-xref

### VALIDATE-REFERENCE-142 — C9 — tahoemap/reference.py:1272-1472
- Summary: the stage has no memory or disk estimate; the raw downloads (GTF 1.5 GB text, STRING links, Compara
  140 MB) and the caches are not reported before the run.
- Code: `run(...)` starts downloading without `mem_need` / `disk_need`.
- Rule: brief 3.2 (`mem_need`, `disk_need`, temporaries reported separately).
- Disposition: SCHEMA — reference.mem_need / disk_need (downloads and caches as 'tmp:' entries where removable).
- Area: reference-xref

### VALIDATE-REFERENCE-143 — C8 — tahoemap/reference.py:144, 308, 842, 1122, 1465-1466
- Summary: sources.json and the stamp carry the write time, download times and minutes.
- Code: `_now()`; `"written"` in sources.json; `"minutes"` in the stamp.
- Rule: lesson "Volatile keys are exact names".
- Disposition: TEST — written, downloaded, date and minutes listed as volatile keys by exact name.
- Area: harness-docs

### VALIDATE-REFERENCE-144 — C1 — tahoemap/reference.py:24, 1276-1277
- Summary: texts grade matches and scores ("treat as tentative", "400 = medium confidence").
- Code: `min_string_score: STRING cut (400 = medium confidence)`.
- Rule: A5; lesson (no interpretation words in docstrings).
- Disposition: NUMBERS-ONLY — the score is described as STRING's combined_score (0-1000).
- Area: reference-xref

### VALIDATE-REFERENCE-145 — C9 — tahoemap/reference.py:1260-1269
- Summary: `_guard` catches any exception of an optional source, records it in sources.json and continues.
- Code: `except Exception as e:  # noqa: BLE001 - a broken or unexpected file must not stop the pipeline`.
- Rule: C9 (silent failure) — here recorded.
- Disposition: KEEP — the failure is written (status, error) and the stamp names it.
- Area: reference-xref

### VALIDATE-REFERENCE-146 — C3 — tahoemap/reference.py:1229-1232
- Summary: the share of matched genes "with a symbol" uses the regex ^ENSG\d+ on symbols; it is a log line only.
- Code: `named = ~t["symbol"].str.match(r"^ENSG\d+").to_numpy()`.
- Rule: A1 (a name pattern) — log only, no output.
- Disposition: KEEP — a log line; the matched counts by matched_by are in sources.json.
- Area: reference-xref

### VALIDATE-REFERENCE-147 — C9 — tahoemap/reference.py:365-366
- Summary: the GTF parquet cache is trusted when its mtime is not older than the GTF; a GTF replaced by an older file
  (or a clock difference) leaves a stale cache in use.
- Code: `if all(os.path.exists(p) and os.path.getmtime(p) >= os.path.getmtime(path) for p in (gp, pp)):`.
- Rule: C9 (silent failure).
- Disposition: FIX — the cache records the GTF's size and sha256 and is reused only when they match.
- Area: reference-xref

## Ownership summary (generated from the items above)

- Items: 147 (VALIDATE-REFERENCE-01 to VALIDATE-REFERENCE-147); validate.py 01-107, reference.py 108-147.
- By area: validate-genotype 96, reference-xref 44, harness-docs 4, contract 2, space 1.
- By category: C1 31, C2 30, C3 36, C4 10, C5 3, C6 8, C7 2, C8 12, C9 15.
- By disposition: UNCAP 28, LABEL-FREE 16, FIX 16, NUMBERS-ONLY 14, FLAG 14, XREF 12, DELETE 12, KEEP 12, OPTION-OFF 8,
  SCHEMA 4, TEST 4, TWIN 3, LABEL-FREE + FLAG 2, XREF + NUMBERS-ONLY 1, LABEL-FREE + UNCAP 1.
- validate-genotype: items 01, 02, 03, 06, 08, 09, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 24,
  25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54,
  56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 84, 85, 86,
  87, 88, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 107.
- reference-xref: items 07, 44, 55, 67, 83, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119,
  120, 121, 122, 123, 124, 125, 126, 127, 128, 129, 130, 131, 132, 133, 134, 135, 136, 137, 138, 139, 140, 141, 142,
  144, 145, 146, 147.
- harness-docs: items 05, 89, 106, 143.
- contract: items 04, 105.
- space: items 20.

---

# Dependencies

## What the two modules import today
- `tahoemap/validate.py`: json, os, re, time, warnings, numpy, pandas; local imports scipy.sparse,
  scipy.stats.hypergeom, sklearn.neighbors.NearestNeighbors, pyarrow.parquet; `tlib` (salt_base); `common`
  (ARTIFACT_FLAGS, NB_TOP, TL_DD, fmt_q, folder, has_artifact, log, marked_names, read_effects_index, replace_file,
  stable_seed, stamp_stage, write_csv, write_json); `embed.capped` (module top); `tables.cc_rule`,
  `tables.dd_flags_of_record`; `relations.expressed_mask`, `relations.read_sharing_pairs`,
  `relations.read_sharing_source`; `mechanisms` (drug_classes, drug_annotations, drug_mechanisms, class_order,
  class_info, members, molecule_key, the drug_classes.json rules); `direction_view` (inside `_direction_section`);
  `links.dd` (explorer links in the report).
- `tahoemap/reference.py`: datetime, gzip, http.client, io, json, os, re, time, urllib, zipfile, zlib, numpy,
  pandas, pyarrow, pyarrow.compute, pyarrow.csv; `mechanisms` (assign_classes, FILES, CATIONS, GREEK, SALT_WORDS);
  `tlib`; `common` (_cert_failure, describe_url_error, folder, log, read_effects_index, replace_file, stamp_stage,
  urlopen, write_json, write_parquet).
- Converting `embed.capped`, `common.marked_names`, `tables.dd_flags_of_record`, `relations.read_sharing_pairs` or
  `direction_view` (SPACE-45, CORE-09, TABLES items, SPACE-74, brief 3.5) breaks validate's imports in the same
  round unless validate is converted with them or the old names stay importable.

## Code that imports these modules
- `tahoemap/explorer.py:2506` imports `validate as VA` and reads `VA.README` (validation_docs parses '## <file>.csv -
  <what>' headings and '| `col` | meaning |' rows); the explorer file plan (explorer.py:313-339) and its loaders
  (1147-1371, 1772-1792, 1907-1995, 2162, 2483-2510, 2617-2622, 2829-2866) read validation/ files.
- `tahoemap/mechanisms.py:522` imports `reference.tahoe_drugs` (local import: reference imports mechanisms at top).
- `tahoemap/relations.py:488` imports `reference.COMPARA` (read_sharing_source).
- `tahoemap/cli.py`: STAGE_MODULE maps 'validate' and 'reference' to the modules; validate gets `site_url` and `truth`
  (558-563); reference gets offline / refresh / cache_dir; `reference_missing` (300-306) reads
  reference/sources.json statuses with RETRY_SOURCES = ('failed', 'offline').
- Tests: `tests/test_validate_rules.py` (short_name, module_readshare, label_candidates, choose_set,
  read_sharing_groups, independent_overlap, weak_text, driving_classes, module_drivers, module_lineage, label_rows,
  label_counts, auroc_perm, CURATED_FIRST, LABEL_STRONG_Q, LABEL_STRONG_FOLD, TAG_*), `tests/test_fix_back.py`
  (class_plural, _read_sharing_words, _um; reference COMPARA_KEEP, PROGRESS_STEP, _compara_stream, log, urlopen),
  `tests/test_surfaces.py` (_enrichment_table, _clip), `tests/checks.py` (map_mixing, TL_WORDS, DRIVER_MIN_Z,
  LINEAGE_MAX_SHARE, report checks), `tests/test_windows.py:906` (reference `_retry`, `time`),
  `tests/test_mechanisms.py` (read_hgnc). Items that delete functions (-09, -34, -41..-43, -54, -59, -98..-100)
  delete or rewrite these tests in the same round.

## Files validate reads (today)
- embed/: included_cols.npy (int64 cols), genes.parquet (symbol, evidence_flagged_only), gene_unit.npy and
  gene_unit_half1/2.npy (gK x k float32), drug_vectors.npy (Dr x k), drugs.parquet (drug, moa_fine, n_sig_genes,
  trusted, alert), info.json (min_active).
- graph/: nodes.parquet (col, module, arm, axis_proj, x, y, xs, ys), modules.parquet (module, top_plus, top_minus,
  covariate_tag), module_pooled_z.npy (M x Dn float).
- atlas/effects/: drugdose.csv (drug, dose, flags, S_PHASE_lfc, G2M_PHASE_lfc, salt_base, moa_fine), DD_z.npy and
  DD_lfc.npy (Dn x G float32, read [:, :gK]).
- tables/: genes.parquet (col, cc_slope_S, cc_slope_G2M, n_lines_expressing), lines.parquet (line, cell_name, Organ,
  driver_changes, tp53_status), drugs.parquet (drug, targets, salt_base), drugdoses.parquet (dd, drug, dose, flags,
  nb_tier, nb_share, nb_top_share, nb_where, nb_partner, nb_n_sig, nb_shared, nb_other_doses_share,
  nb_partner_own_share, nb_genes), drug_line_response.parquet (dd, drug, dose, conc, line, cell_name, measured, sel_z,
  selective, response_strength), line_effects.parquet (symbol, line, baseline_cpm), info.json (neighbour_rule,
  dmso_sign_changes); tensor/line_measured.npy (through relations.expressed_mask).
- relations/: gene_relations.parquet (col_a, col_b, cos, abs_cos, cos_half1, cos_half2, evidence, fdr,
  novel_candidate, locus, readthrough_risk, same_chrom, distance_bp, alert, n_lines_a, n_lines_b, lines_shared,
  lines_jaccard, lineage_pair, lineage_p, read_sharing, read_sharing_risk), info.json.
- reference/: annotations.parquet (col, name, hgnc_symbol, prev_symbols, chrom), gene_sets.parquet (source, set, col,
  symbol, set_size), paralogues.parquet (through relations), drug_annotations / drug_mechanisms / drug_classes.parquet
  (through mechanisms).
- direction/ through direction_view; tahoemap/data/control_sets.json; tahoemap/data/drug_classes.json; the truth file.

## Files validate writes (today; all in OUT/validation/ unless named)
- control_sets.csv, opposite_pairs.csv, module_enrichment.csv, module_labels.csv, drug_moa.csv, novel_edges.csv,
  novel_members.csv, line_controls.csv (columns in AV-10..AV-25; csv through common.write_csv), metrics.json
  (common.write_json; NaN tokens, VALIDATE-REFERENCE-105), report.md (tmp + replace_file), README.md (tmp +
  replace_file), stages/validate.json (stamp_stage info, AV-29).

## Readers of validate's files
- explorer.py (every CSV above, metrics.json, README.md through VA.README), vault.py (1482-1496, 3698, 4014-4057,
  4168-4186, 4892-5036, 5317-5339: module_labels, enrichment, novel files, drug_moa, report), html_map.py (456-490:
  module_labels label, label_display, label_alert), query.py (137-139, 563, 713-725, 1948-1972, 2069-2077,
  2883-2888, 3212), export.py (copies validation/), review/dossier.py (deleted under D3). Items -41 / -59 / -61 /
  -65 rename or delete module_labels.csv, novel_edges.csv and novel_members.csv and their label columns: these readers
  change in the same round (brief 3.5 lesson: keep old names importable or convert consumers together).

## Files reference reads
- atlas/effects/genes.csv (col, token, symbol, label, kind), atlas/effects/drugdose.csv (drug, targets, moa_fine,
  moa_broad), atlas/file_index.json ('gene' and 'drug' metadata parquet paths), the gene metadata parquet (token_id,
  ensembl_id), the drug metadata parquet (today every column: VALIDATE-REFERENCE-112), the downloads cache.

## Files reference writes (OUT/reference/; schemas a later package depends on)
- annotations.parquet: col int64, symbol, ensembl_id, hgnc_id, hgnc_symbol, name, locus_group, locus_type, location,
  chrom, start Int64, end Int64, strand, biotype, aliases ('|'), prev_symbols ('|'), gene_groups ('|'), entrez_id
  Int64, uniprot, protein_name, function, ncbi_summary, matched_by (str, '' when empty). Readers: tables, embed,
  relations (381), direction (1084-1114), validate, explorer, html_map (971-992), query, vault.
- gene_sets.parquet: source str (hallmark, reactome, hgnc_group), set str, col int64, symbol str, set_id str, set_size
  int64, n_present int64 (one row per set x col). Readers: relations (pathway links), validate, explorer.
- string_pairs.parquet: col_a int64 < col_b int64, score int32 (>= min_string_score). Reader: relations.
- gene_coords.parquet: ensembl_id, symbol, chrom, start int64, end int64, strand, biotype (GTF genes on
  PRIMARY_CHROMS). Readers: relations, direction.
- paralogues.parquet: col_a int64 < col_b int64, symbol_a, symbol_b, identity float32, homology_identity float32,
  homology_type. Reader: relations.read_sharing_pairs (READSHARE_PID), through it validate.
- drug_annotations.parquet, drug_mechanisms.parquet, drug_classes.parquet (mechanisms.FILES; columns in tables.md
  MI-07). Readers: mechanisms (drug_classes, drug_annotations, drug_mechanisms), tables, embed (489-494), validate,
  explorer, vault, query.
- sources.json: written, cache_dir, sources {key: url, file, status, date, last_modified, bytes, fetched_from, error,
  n_rows; chembl: chembl_release, requests}, tahoe_annotation {source, missing, note}, summary (AR-14). Readers:
  cli.reference_missing (status prefixes 'failed', 'offline'), relations (243-256), tables (1134-1135), explorer.
- downloads/: raw files, `<file>.meta.json` (url, downloaded, last_modified, bytes), `<gtf>.genes.parquet`,
  `<gtf>.proteins.parquet`, compara_human_paralogues.tsv.gz, chembl_drugs.json (+ .meta.json). export.py leaves
  downloads/ out.
- stages/reference.json (stamp_stage info = the sources.json summary).

## Order and placement constraints for later packages
- Moving `reference` after comparisons (VALIDATE-REFERENCE-109) requires tables (sources.json, mechanisms), embed
  (drug class text), relations (annotations, paralogues, gene_coords, string_pairs, gene_sets) and direction /
  comparisons to stop reading reference/ in the numeric path; their xref columns move to xref parts (SPACE-xx and
  TABLES-xx items own those readers).
- mechanisms.py and reference.py import each other (reference at top, mechanisms locally at 522); a package that
  splits them keeps the local import or moves tahoe_drugs.
- The README format parsed by explorer.validation_docs ('## <file>.csv - <what>', '| `col` | meaning |') is a contract
  between validate and the explorer; a schema-generated README (VALIDATE-REFERENCE-103) keeps it.
- Seeds: validate's seeds move to keys.label_free_seed (brief 3.2) with the same constant parts, sizes and dd_key
  (VALIDATE-REFERENCE-16, -84).
