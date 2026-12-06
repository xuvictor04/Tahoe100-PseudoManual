# Audit, group 'lookups-explorer'

Files read completely, line by line, at commit e9ae868 (= e1e107c plus plan/): `tahoemap/query.py` (3,557 lines),
`tahoemap/explorer.py` (3,259 lines), `tahoemap/explorer_app/` (index.html 49, app.css 347, and js/: 00_util.js 278,
10_tsf.js 150, 20_load.js 300, 30_table.js 706, 40_heat.js 256, 50_plot.js 167, 60_search.js 513, 70_route.js 406,
80_gene.js 2,498, 81_drug.js 1,104, 82_dd.js 1,137, 83_line.js 605, 84_misc.js 1,175, 90_csv.js 93) and
`tahoemap/export.py` (1,689 lines). Line numbers below are those of that commit. JS files are named by their file name
under `tahoemap/explorer_app/js/`.

Symbols: G = gene tokens (~62,713 at real size, D5: every token in every layer); gK = gene columns of kind "gene" of
the effects index (16,643 in the current run, which drops tokens under 2 CPM, CORE-58); C = all effect columns
(gK plus the summed modules); D = drug-doses (1,132 at real size); L = cell lines (50); W = wells (14 x 96 = 1,344);
P = plates (14); dd = drug-dose index; c = gene column. Module aliases: query.py:97-105 imports A = atlas_core,
CM = common, DV = direction_view, LK = links, MECH = mechanisms, TB = tables, T = tlib and, from relations, REPRO_FDR,
SAME_SIGN, SAME_SIGN_NOTE; explorer.py:52-56 imports A, CM, TB, TR = tsf_reader. Constant values used below:
A.LFC_MIN = log2(1.2) = 0.2630, A.Q_CUT = 0.10, TB.KEEP_Z = 3.0, CM.Q_ZERO = "< 1e-45", REL.REPRO_MIN = 0.2,
REL.REPRO_FDR = 0.10, REL.ONE_HALF = 0.5, TN.AMB_FRAC = 0.25 (the "truly expresses" mask), A.MIN_CPM = 2.0 (the
detection cut).

The three files are surfaces: query.py prints look-ups on the console, explorer.py writes the static site and its
data volumes, export.py copies results and the explorer into folders for GitHub. None of them makes a statistic the
earlier stages do not make, but each re-computes some numbers (cosines, correlations, counts, signature scores,
calls, predicted z), selects, orders, caps and words them. Each of those is a place where a rule can be broken.

# Part 1 - Analysis inventory

Every computation the files perform. "Outputs" names the console section (query), the data file and its arrays or
table columns (explorer), or the written file (export).

## query.py - console look-ups

## AN-01 Run state and its fallbacks - query.py:480-747 (class Out)
- Inputs: OUT folders atlas/effects, tensor, tables, embed, relations, graph, validation, direction, reference;
  stages/*.json.
- Computation: `pq(rel, columns)` reads a parquet and silently drops requested columns the file does not have (523-534);
  `npy` maps arrays read-only (536); `genes()` / `drugdoses()` fall back to the effects index when tables did not run;
  `active_dd()` (601-612) = embed drugdoses active_context, else `n_sig_genes >= min_active (10)` and no flag token in
  UNTRUSTED ("unreliable plate only", "position not correctable", "wells disagree"); `flagged_only()` = embed genes
  evidence_flagged_only; `line_cut()` (647-654) = tables info line_z_threshold, else LINE_Z_FALLBACK = 4.0 (not
  calibrated); `novelty()` (666-674); `module_arms()` / `arms_text()` (676-692: a - arm needs >= 5 genes and mean cos
  between sides <= -0.2); `measured()` (694-699) = tensor/line_measured.npy, else atlas expr_mask; `module_label()`
  (722-747) = validation label from SET_SOURCES = ("control", "hallmark", "reactome"), else the top 3 + 2 genes.
- Constants: PAIR_Z = 2.0, PAIR_MIN_N = 5, DEPLETE_Z = -3.0, LINE_Z_FALLBACK = 4.0, SHORT_POOLED = 3,
  SPECIFIC_MIN_CPM = 10.0, UNTRUSTED, SET_SOURCES, DMSO_MIN = log2(1.2), N_SIMILAR = 10, N_DIRECTION = 10 (110-127).
- Outputs: in memory; every section below.

## AN-02 Number, flag and table formatting - query.py:130-470
- Computation: `_q` (180-190) prints a stored 0 as "< 1e-45", below 1e-3 as "3e-05", else 3 decimals; `_fold`,
  `_cos`, `_s`; `_cut(s, n)` shortens text (206); `_wrap(max_lines)` (224); `_table` (237-285) lays out columns and
  drops the columns in `drop` while the table is wider than WIDTH; `_artifacts`, `_alert`, `_alert_cell`,
  `_caveats`, `_flag_legend` (288-358) turn flag strings into short words (CC_WORDS "explains"); `_dmso` (360-369):
  2^lfc_vs_dmso, marked "(other sign)" when |lfc_vs_dmso| >= log2(1.2) and the sign differs from lfc; `_suggest`
  (470): difflib close matches (n = 6, cutoff 0.6).
- Outputs: console text.

## AN-03 Cap rule - query.py:411-468 (_capped, _more, _n_alert)
- Computation: `keep = np.arange(n) < top; keep[np.flatnonzero(ok)[:top]] = True` - the top strongest plus the top
  strongest without an alert; `_more` writes the count of rows not shown and of alerted rows among them.
- Constants: top = --top (default 15, main 3522-3557).
- Outputs: every capped console list.

## AN-04 Name resolution - query.py:749-858
- Computation: `resolve_gene` (749-805): exact label > symbol > Ensembl id > alias > previous symbol (annotations),
  then difflib suggestions (n = 8, cutoff 0.75); when a name maps to several columns, "it also names" cols[1:6];
  `resolve_drug` (808-835): exact name, salt_base, piece of a name (first 5 and "and N more"); `resolve_line`
  (838-856): name, id, DepMap id, punctuation removed; failure lists the first 20 lines and " ...".
- Outputs: the column, drug or line of each report.

## AN-05 Gene report header - query.py:860-1016, 1235-1335
- Inputs: tables genes, annotations, embed genes, relations, graph nodes/modules, validation module labels.
- Computation: `_rel_flags` (860-888): locus gap <= 50 kb, "readthrough?", lineage pair, read-sharing copies, NOVEL,
  known (STRING, same family, pathway with HALLMARK_ shortened to H:, cut at 24 characters); `_not_in_space` (905-940):
  the reason a gene is not in the vector space (noise-class RNA, < min_responsive 5 contexts, contexts only flagged);
  header (1235-1335): HGNC id ("matched by alias: tentative"), function text (3 lines), counts of clean significant
  drug-doses, noise-class RNA, corr_with_S / corr_with_G2M with |r| >= 0.5 ("tracks the programme"), module and its
  label, arms (8 genes per arm).
- Outputs: console section GENE.

## AN-06 Raised / lowered by - query.py:1336-1408, 1018-1054
- Inputs: tables/drug_effects.parquet rows of the gene (|z| >= 3 or q < 0.10 only, TABLES-05).
- Computation: rows sorted by z; sig = q < 0.10 and |lfc| >= LFC_MIN; ok = clean; `_capped(n, top, ok)`; when fewer
  than SHORT_POOLED (3) clean significant pooled rows, `_single_lines` (1018-1054): line_effects rows ordered by
  (-n lines, -max |z|, dd), capped at k = 3 by clean, 4 cells per row; columns fold, lfc, z, q, vs DMSO, lines up/down.
- Outputs: console sections RAISED BY / LOWERED BY.

## AN-07 In which cell lines - query.py:1410-1516
- Inputs: tables/line_effects.parquet, measured mask, line CPM.
- Computation: n = n_dd_up_all + n_dd_down_all; mz = max |z|; expressed lines sorted by (n, mz) descending, ties in
  file order; shown: the top lines plus the top lines by (n_clean, mz_clean); `best()` adds a "no artifact flag:" row
  when the strongest drug-dose is flagged; columns organ and CPM dropped first when narrow; lines that do not "truly
  express" listed as "not measured (not expressed or only ambient)"; ">= 1.5x" per-line cut.
- Outputs: console section IN WHICH CELL LINES.

## AN-08 Moves with / opposite - query.py:969-1016, 1518-1580
- Inputs: relations/gene_relations.parquet rows of col_a (the stored 100 strongest partners).
- Computation: rows sorted by cos; `_capped` by alert; evidence word from both/one/not halves (EVIDENCE_SHORT);
  counts "replicated" = fdr <= REPRO_FDR and, hard-coded, fdr <= 0.05; partner annotations name.
- Outputs: console sections MOVES WITH / MOVES OPPOSITE.

## AN-09 Probable direction blocks - query.py:1058-1233, 2214-2391, 2685-2732
- Inputs: direction/ through direction_view (DV.load, rows, groups, edges, drug_targets).
- Computation: arrows into / from a gene, per drug, per line and per pair; rows capped by `cap_keep(has_alert)` at
  N_DIRECTION = 10; grades A / B / C; group order (-n arrows, best grade, gene name lower case, description);
  `_dir_drug` matches drug targets by drug name and salt base.
- Outputs: console sections PROBABLE DIRECTION.

## AN-10 Drug report per dose and top genes - query.py:1643-1763, 1916-1994
- Inputs: tables drugs, drugdoses, drug_effects; reference drug annotations; mechanisms.
- Computation: doses sorted by concentration; other forms of the same compound by salt_base; approval; salt-form
  alert; best (trustworthy) dose and lowest active dose; PER DOSE table (n significant, flags, cc_share, vs DMSO);
  TOP GENES per dose: significant = q < 0.10 and |lfc| >= LFC_MIN, `_capped` by clean; annotations (Tahoe vs ChEMBL,
  disagreement alert, classes).
- Outputs: console sections DRUG, PER DOSE, TOP GENES.

## AN-11 Most similar drugs - query.py:1768-1829
- Inputs: embed/drug_vectors.npy, embed/drugs.parquet.
- Computation: cs = V @ V[i] (float64); candidates `np.argsort(-cs)` (default quicksort, not stable); why(): n
  significant < min_active, dose flagged, dose not trustworthy; `_capped`; "(same compound)" by salt_base; columns
  moa_fine and targets.
- Outputs: console section MOST SIMILAR DRUGS.

## AN-12 Modules moved, lines depleted, line sensitivity - query.py:1831-1915
- Computation: best = nanmax |module_pooled_z| over the drug's doses, modules with best > 0 in stable order; lines
  with DD_Az <= DEPLETE_Z (-3) sorted by DD_Az, `_capped` by artifact, fold 2^DD_A; DD_beta most / least sensitive
  lines, k = min(top, 8, len // 2), stable sort.
- Outputs: console sections MODULES IT MOVES, LINES IT DEPLETES, MOST / LEAST SENSITIVE LINES.

## AN-13 Per-dose notes, similar drug-doses, line controls, classes - query.py:1995-2211
- Computation: `_per_dose_notes`: neighbouring-well tier ("like a neighbouring well"), resembles another class,
  selective lines, organs enriched; `_similar` (2043): N_SIMILAR = 10 of the 50 stored nearest; `_similar_rows`
  (2151-2211): stored rows, or, without a signature, the stored rows in file order; same_salt_base; class column;
  `_sim_noise` (2140): noise-class RNAs left out of the signature; `_line_controls` (2068): validation
  line_controls; `_class_labels` (2085-2106): MECH.classes_by_drug / assign_classes (drug_classes.json).
- Outputs: console sections under DRUG.

## AN-14 Line report - query.py:2395-2593
- Computation: header: TP53 ("not recorded (presumed wild type, not confirmed)"), drivers, "heavily mutated" at 15+
  altered drivers, cells, usable wells, median DD_beta and its rank; SPECIFICALLY HIGH (2434-2475): lg =
  log2(cpm + 1), med_o = median of the other lines, spec = lg - med_o, next line = argmax over others, shown when
  cpm >= SPECIFIC_MIN_CPM (10), order `np.argsort(-spec)` (not stable), `_capped` by noise-class RNA (NOISE_RNA_RE on
  the symbol) or ambient; SPECIFICALLY LOW (2477-2497): med_o >= log2(21), expressed in >= 0.5 L lines, spec < -1;
  DEPLETES (2499-2518): DD_Az <= -3, `np.argsort(az)`, `_capped` by artifact; OUT OF PROPORTION (2520-2548):
  drug_line_response selective rows by sel_z; STRONGEST RESPONSES (2550-2578): drug_line_top rows (15 strongest per
  gene upstream) by |z|, `_capped` by clean.
- Outputs: console sections of LINE.

## AN-15 Pair report - query.py:2594-2998
- Computation: `_pair_relation` (2594-2634): stored relation row, or cos of the two gene_unit rows, halves and fdr
  interpolated on relations fdr_curve, evidence both / one with REPRO_MIN, ONE_HALF, REPRO_FDR; `_gene_flags_at`
  (2637-2682) re-derives flags with TB.cc_rule, nb_gene_mask, posunc and lfc > 0; GENOME (2865-2899): gap =
  max(0, max(starts) - min(ends)), <= 50 kb "one locus"; STRING max score, ">= 400"; shared sets [:6]; shared
  drug-doses (2901-2946): |za| and |zb| >= PAIR_Z (2), prod = za * zb, k = 10, `np.argsort(-|prod|)` (not stable),
  `_capped`; per-line agreement (2948-2995): pooled r over active drug-doses (n >= 5), per-line Pearson over DDL_lfc
  (n >= 5), median, counts r >= 0.3 / <= -0.3, names cut at 12.
- Outputs: console section PAIR.

## AN-16 Module report - query.py:2999-3220
- Computation: module 0 genes (first 60 and " ..."); label, weak label, why weak, label alert, best set, driven by,
  lineage, chrY, read-sharing, covariate_tag and cov_*_r; TOP GENES per arm by |axis_proj|, `_capped`; DRUG-DOSES THAT
  MOVE IT `np.argsort(-pz)` k = 12, `_capped` by artifact; RESPONSIVE LINES: spread = nanmedian |S[active]|, 5 + 5
  clean main drug-doses, follow = nanmean, top 10.
- Outputs: console section MODULE.

## AN-17 Similar drug-doses - query.py:3221-3280
- Computation: `_resolve_drugdose`: best_dd of the drug, else the dose with the most significant genes; cmd_similar
  lists the stored nearest with values clipped at +-10 and classes from drug_classes.json.
- Outputs: console section SIMILAR.

## AN-18 Signature scoring - query.py:3281-3493
- Inputs: atlas/effects/DD_z.npy (D x gK), else tables/drug_effects rows with z = 0 elsewhere (3345-3358);
  tables genes pooled_cpm.
- Computation: score = mean clip(z, +-10) of the up genes - mean of the down genes, NaN = 0 (3300-3309); null
  (3312-3342): 1,000 random gene sets of the same sizes, each gene from the pooled-CPM decile of a query gene, no repeat
  within a set (20 tries), sparse weights, seed = stable_seed(sorted cols); p_mim = (1 + #(null >= s - 1e-12)) / 1,001,
  p_rev likewise; null z = (s - mean) / sd; rows ranked by p, then score, then dd (lexsort); SIG_SHOW = 25 listed,
  SIG_P = 0.01 counted; `_sig_lines` (3449-3493): top 5 hits, DDL_z per line with NaN = 0, 3 weakest lines.
- Constants: SIG_NULL = 1000, SIG_CLIP = 10.0, SIG_SHOW = 25, SIG_P = 0.01, SIG_LINES_TOP = 5.
- Outputs: console section SIGNATURE.

## AN-19 Console entry - query.py:3494-3557
- Computation: `printable` replaces characters the console cannot encode with '?' (ALERT becomes '!'); `_emit`;
  `main` sets `warnings.filterwarnings("ignore", category=RuntimeWarning)` (3528), top default 15, "--top all".
- Outputs: stdout.

## explorer.py - the static site and its data volumes

## AN-20 Constants, words and inventory - explorer.py:59-480, 2231-2545
- Constants: BUCKET = 16, DG_PER_SHARD = 32, FLAG_CHUNK = 64, LINE_CHUNK = 256, ZLIB_LEVEL = 6, PAGES_MAX_MB = 905,
  FILE_WARN_MB = 50, FILE_MAX_MB = 95, MAX_ENTRIES = 1000, MAX_PATH = 80, SELF_CHECK_EVERY = 97 (69-80); MOVES (88-90).
- Texts: FLAG_WORDS (93-128), ARRAY_DOCS (132-179), INVENTORY (182-364), CITATION (2231), BASELINE_NOTE (2238-2240),
  _REL_DOCS (2246-2280), EXTRA_DOCS (2282-2478), _SAMPLE (2446), validation_docs (2483), `_column_docs` (2502-2545,
  imports validate, direction, embed, graph, relations for their DOCS; import errors logged).
- Outputs: d/core.js meta (column_docs, FLAG_WORDS, constants), d/docs.js, schema.json, d/files.js.

## AN-21 TSF1 writer - explorer.py:482-660
- Computation: `_jsonable` (482-500): NaN and +-inf become None; `_enc_col` (508-590): column encodings (bool as u8
  with 255 = missing, int64 to int32 or float64, strings dictionary-coded, float16 raw bits kept); `write_shard`
  (591-660): header JSON + 8-byte aligned blobs, optional byte shuffle, zlib level 6, base64, one line
  `TAHOE_SHARD("<id>","<b64>");`.
- Outputs: every data file.

## AN-22 Volumes, accounting and sources - explorer.py:668-1000
- Computation: `Volume` (668-743) writes through a thread pool into explorer.tmp, copies through .tmp + replace_file;
  `Acct` (744-779) counts rows of each source table over its files (rule R1); `Src` (780-860): a missing source gives
  an empty table and a meta note; `json()` returns None on a read error (834-842); `text()` reads with
  errors="replace"; `run_id` (870), `assets_sha` (883), `_peak_rss_mb` (905-944), `Keyed` (946) stable keys.
- Outputs: OUT/explorer.tmp, the stamp.

## AN-23 Build set-up - explorer.py:1027-1115
- Computation: drug order from tables/drugs.parquet, else sorted drug names (1054); t_line = tables info
  line_z_threshold, else TB.LINE_Z_FLOOR (1065); workers = min(8, CPUs); vault and map paths (.tahoemap-paths.json).
- Outputs: in memory.

## AN-24 Step A: core, search, below, ddarr, space, linecpm, groups, val, docs, files - explorer.py:1116-1420
- Computation: `a_search` (1143-1185): one row per gene, drug, line, module, gene set and direction group with
  annotations, mechanism_classes, annotation_alert, drivers, tp53_status, label_display / label_alert,
  covariate_tag; `a_below` (1186-1212): Tahoe tokens not among the effects columns ("below the atlas's detection cut
  (pooled level under 2 CPM)"), sorted by symbol; `a_ddarr` (1213-1254): DD_A, DD_Az, DD_beta, DD_rcor, usable =
  number of used wells with well_line_cells >= min_cells (30), DD_r2_modules (S, G2M, proteasome); `a_space`
  (1255-1283); `a_linecpm` (1284-1301): line CPM, expr_mask, line_measured ("truly expresses"), line_center,
  line_scale; `a_groups` (1302-1353): direction groups ordered by group_id string; `a_val` (1354-1372): control_sets,
  drug_moa, module_enrichment, labels, novel_edges, novel_members, opposite_pairs, line_controls,
  well_position_check, metrics, report.md, direction controls; `a_docs` (1373); `a_files` (1383-1420): inventory with
  unmapped files (first 20 named in a warning).
- Outputs: web d/core.js, search.js, below.js, ddarr.js, space/u.js, h1, h2, ctx, linecpm.js, groups.js, val.js,
  docs.js, files.js, sets.js.

## AN-25 Step B: per-gene data files - explorer.py:1422-1508
- Inputs: atlas/effects W1, W2, Z, counts, posunc, poseff, plate_base (memory maps), tensor DDL_lfc, DDL_z (float16),
  line_scale.
- Computation: LVD = lfc_vs_dmso (D x gK float32, AN-29); NL (C, D, 5) uint8 line counts per gene and drug-dose from
  TB.line_counts (up / measured / down at z >= 2 and 1.2x, and at the calibrated t and 1.5x); genes in blocks of 256:
  DDL rows float16 to float32; checks lines_up / lines_down text (12 names); one x/NN/CCCCC file per gene (per-line
  lfc and z, per-well W1, W2, Z, raw counts, plate baselines, plate offset). The memory maps are never closed.
- Outputs: data x/NN/CCCCC.js.

## AN-26 Step C: per-drug-dose data files and flags - explorer.py:1510-1643
- Computation: `full(name)` loads DD_lfc, DD_z, DD_qup, DD_qdn (and DD_poseff) as D x C float32 (4 x 1,132 x 62,713 x
  4 B = 1.14 GB at real width); `gene_flag_inputs`; flag strings by TB.flag_strings in chunks of 64 drug-doses (object
  strings per dd x gK); FL codes, flag_clean, CCS, module flags; drug_grid / dose_patterns; p/NN/DDDD per drug-dose;
  optional d/pooledr.js: `zq = clip(rint(z * 100), -32767, 32767)`, NaN = -32768, int16, G x D (1597-1602);
  `c_flags` (1617-1643): d/flags.js with columns s, clean, art, cav, ccc, n.
- Outputs: data p/NN/DDDD.js; web d/flags.js, d/pooledr.js.

## AN-27 Step D: gene buckets and checks - explorer.py:1644-1854
- Computation: `d_verify` (1644-1706): bit-exact comparison with tables/drug_effects rows and the notable pairs
  (|z| >= 3 or q < 0.10); `d_flag_tables` (1707-1765); `bucket_sources` (1766-1798): annotations, gene sets, STRING,
  relations (both directions), nodes, graph edges, direction rows, groups, tests, novel members, novel edges;
  `step_d` (1799-1854): d/g/NN/BBBB files of 16 genes; g/mod for S_PHASE, G2M_PHASE, PROTEASOME.
- Outputs: web d/g/NN/BBBB.js.

## AN-28 Step E: lines, modules, direction groups, drugs - explorer.py:1855-2089
- Computation: `e_lines` (1866-1903): per line, genotype groups where the line is altered or intact, matched by cell
  name string; `e_modules` (1904-1949): members, an edge belongs to a module when both ends are in it, module pooled z;
  `e_dg` (1950-1965); `e_drugs` (1966-2061): per drug d/dr/NNN: drug_effects rows, annotations, mechanisms and classes
  by drug name, drug-target index by compound names, control-set rows (best_dd lists), drug_moa rows by moa_fine,
  direction rows, edrug, dlr, sim, sel, lctl; checked against direction_view.
- Outputs: web d/l/LL.js, d/m/MMM.js, d/dg/KKK.js, d/dr/NNN.js.

## AN-29 Helpers - explorer.py:2090-2213
- Computation: `lfc_vs_dmso` (2090-2100): DD_lfc + mean plate_offset over the used wells (TB._dmso_offset), with
  RuntimeWarning silenced; `module_readings` (2103-2117): rise = lfc > 0, nb_gene_mask; `drug_target_index` and
  `_drug_targets` (2119-2142): through `direction_view._drug_keys` (name and salt base); `_drug_direction_reference`
  (2144-2160, `except Exception`); `control_set_rows` (2161-2175); `write_app` (2176-2213) joins js/*.js in name
  order into app.js.
- Outputs: values in d/dr, d/m and app.js.

## AN-30 Step F: data_dd volume - explorer.py:2214-2230
- Computation: y/NN/DDDD per drug-dose in blocks of 128: genes x 128 x L float16 for lfc and z (two arrays; 1.6 GB
  of float32 work arrays at 62,713 genes).
- Outputs: data_dd y/NN/DDDD.js (with --with-line-dd).

## AN-31 Step G: guard, limits, checks, manifest, swap - explorer.py:2546-3158
- Computation: `_drivers` (2547-2582) parses driver texts; `shown_columns` (2583); `g_core` tables (2606-2703; the
  d/core.js meta constants at 2655-2667: Q_CUT, LFC_MIN, KEEP_Z, LINE_Z, STRONG_LFC, line_z_threshold, min_cells,
  unreliable_plates, DEPLETE_Z, ABUNDANCE_UNTRUSTED, ARTIFACT_FLAGS, CC_CLEARED, PATTERNS, MAX_LINES_LISTED,
  TOP_CELLS, PLATE_SCALE_FLAG, MIN_LINES, MIN_SIG_BETA, REPRO_*, REL_TOP, NB_FLAG, CAVEAT_FLAGS, Q_ZERO); `g_guard`
  (2704-2753): moves parts listed in MOVES to the data volume (w/); `g_limits` (2754-2781): file, folder and path
  limits; `table_diff` (2782-2826); TABLE_SOURCES (2827); `Expect` (2871-3032): row counts per source; `manifest`
  (3033-3041); `step_g` (3042-3115) stops on R1, undocumented columns, limits, fits; `g_selfcheck` (3116-3137):
  decodes every 97th data file and every top-level web file; `swap` (3138-3158): explorer.tmp to explorer through
  explorer.old.
- Outputs: OUT/explorer/manifest.json, stages/explorer.json.

## AN-32 Stage entry - explorer.py:3159-3259
- Computation: `estimate_bytes` (3159-3166): per_col = 0.75 D L 4 + 17 W + 4 D + 4 P L; est = 1.34 (C per_col + 25 D C
  + 2e8), plus 1.34 x 0.75 D gK L 4 with line_dd; `run` (3168-3219) under `warnings.catch_warnings()` and
  `np.errstate(all="ignore")`, free disk >= 1.3 x est; `refresh_assets` (3220-3259).
- Outputs: OUT/explorer.

## explorer_app - computations in the browser

## AN-33 Number and q display - 00_util.js:107-172, 90_csv.js:1-93
- Computation: `TM.fmt.num` exact shortest text unless "short numbers" (3 significant digits, opt-in); `TM.fmt.fold`
  = 2^lfc (6 digits); q stored as 0 shown as TM.Q_ZERO "< 1e-45" (table) or TM.Q_ZERO_EXACT "0 (< 1e-45)" (drawer,
  records); `TM.tp53Text`: "not recorded (presumed wild type)"; CSV: float32 shortest of toPrecision 1..9 that reads
  back, float16 1..5 with round-half-even bits, NaN empty, BOM, chunks of 5,000 rows, file names cut to 80 characters
  plus the run id.
- Outputs: every number on the pages and in every CSV.

## AN-34 Data decoding and loading - 10_tsf.js:1-150, 20_load.js:1-300
- Computation: TSF1 magic "TSF1", header length uint32 little-endian, 8-byte alignment, byte un-shuffle, float16 by a
  65,536-entry table, raw bits kept; loader: web files by script tag; data files from ../data/ then each URL of
  d/hosts.js, 30 s per try, 2 retries on 429 / 5xx (1 s, 3 s), run-id check, LRU cache of 300 MiB (pinned files never
  evicted); moved parts merged back (missingParts on failure); shard ids: g/NN/BBBB (col // 16), x/NN/CCCCC
  (col // 1000), p/ and y/ (dd // 100), l/LL, m/MMM, dg/KKK, dr/NNN.
- Outputs: decoded arrays and tables in memory.

## AN-35 Table component - 30_table.js:1-706
- Computation: filters off until chosen, banner "Showing k of N; N - k = hidden by ..."; sort on up to several keys,
  empty values last, ties in source order (stated in the note under the table); pages of 100, 1,000, 10,000; Simple /
  All column presets, hidden columns counted; row drawer with every field; CSV of shown rows or all rows with a
  missing_reason column; `TM.flagWordsList` (666-677): artifact tokens red with the alert sign, cell-cycle tokens
  amber, others grey; `TM.hasArt` (703).
- Outputs: every list of the site.

## AN-36 Heatmap and plots - 40_heat.js:1-256, 50_plot.js:1-167
- Computation: colour = OKLab blend of #1c5cab / #f0efec / #b3261e at t = clamp(v / clip, -1, 1) (257 steps), clip
  default 2, slider 0.25 to clipMax (8); one canvas of C x zoom by rows x 12 px (zoom = floor(available width / C),
  1 to 4); missing cells hatched by reason; cells that pass a cut get a dark edge ("a marker, not a filter"); a red bar
  over columns with an artifact flag; spark, strip, bars, scatter (axis range from Math.min / Math.max over every
  point), plate96 (clip 0.5).
- Outputs: canvases and SVG.

## AN-37 Search - 60_search.js:1-513
- Computation: tiers 0 exact id / name, 1 exact alias or whole field, 2 name prefix, 3 alias prefix, 4 whole word, 5
  substring; sort by tier, name length, name; fields include drug moa, ChEMBL mechanisms, mechanism_classes, line
  drivers and "TP53 not recorded (presumed wild type)", module labels, direction groups; below-cut tokens by symbol or
  Ensembl substring; "gene term" pairs; Levenshtein suggestions (limit 2); dropdown 5 per group with "k of N shown".
- Outputs: search box and results page.

## AN-38 Routing and shared page model - 70_route.js:1-406
- Computation: drug-dose label = drug + dose + uM; doses sorted by concentration, then index (39); line index by
  lower-case name, id and DepMap id (56; a later line with the same key overwrites); `flagNode` (115-127); home text
  (257-299) and browse links (direction groups, arrows); vault links (157-160, 318).
- Outputs: navigation and home page.

## AN-39 Gene page - 80_gene.js:1-2498
- Computation: call = q < Q_CUT and lfc >= LFC_MIN (up) or the mirror (down), notable = |z| >= KEEP_Z or q < Q_CUT
  (84-85); line counts nl (z >= 2 and 1.2x; calibrated t and 1.5x) read from the file; predicted z = row_mean +
  row_scale x (gvec . ddvec) (272-295); `corrCompute` (1129-1161): cos = U . U[r] over every gene in the space,
  c0[r] = 0, robust z of each gene's cosines = (cos - median) / (1.4826 MAD, floor 1e-6), fdr interpolated on
  relations fdr_curve at min |h| when the halves agree, evidence both / one / not (REPRO_MIN 0.2, REPRO_FDR 0.10,
  ONE_HALF 0.5 from the run, JS fallbacks), rank by |cos| (ties by index); `baseMatrix` (1327-1340): log2(CPM + 1)
  per line, centred and normalised per gene; pooled-r helper (1385-1411): Pearson of int16 zq / 100 over every gene, n
  > 2; module pooled z = mean z(+ arm) - mean z(- arm) (1509); group rows (919-958): mean over TP53-altered vs not
  recorded, organ vs others, driver-altered vs not; missing reasons (779-798); `passes` = z >= t and lfc >= STRONG_LFC
  (810); raw CPM = counts / well_umi x 1e6 (1995-2056); `TM.pooled` (2397-2498) explains empty pooled values with
  MIN_LINES (JS fallback 5).
- Outputs: gene page tabs.

## AN-40 Drug page - 81_drug.js:1-1104
- Computation: neighbouring-well tiers (93-115); annotation badges (188-227); per-dose columns (511-590: fold, lfc,
  lvd, z, q, call, flags, clean, cc_share, nl, cut, stored, poseff); zmax / zmin over doses (623-629); untrusted =
  any dd flag in ABUNDANCE_UNTRUSTED (782-785); `similar()` (934-966): cos over embed drug vectors, why() (n sig <
  min_active 10, dose flagged, dose not trustworthy); heat of DD_Az clip 4, sort DD_Az ascending (861-874).
- Outputs: drug page tabs.

## AN-41 Drug-dose page - 82_dd.js:1-1137
- Computation: volcano (168-190): x = lfc, y = -log10(max(min(q_up, q_dn), 1e-300)); predicted z = row_mean +
  row_scale x (unit . ddvec) x vector_norm (248-255, 306-327); per-line values of every gene: data_dd y/ file, or a
  batch loader of x/ files with 4 parallel loads (754-838); dlrTable (856-918): selective = sel_z >= 3 and >= 20 genes
  beyond the per-line cut, marked "selective"; similar drug-doses (967-1018); cosine with every drug-dose (1020-1095).
- Outputs: drug-dose page tabs.

## AN-42 Line page - 83_line.js:1-605
- Computation: n_dd_depleted (DD_Az <= DEPLETE_Z) and the count without an untrusted flag (79-85); sensitivity sorted
  by DD_Az (224-251); genes sorted by response_sd (260-285); knockouts (317-335); baseline (336-382): CPM, median CPM
  over lines, ratio, number of lines that truly express, "natural knockout here"; module scores (398-439); cosRows
  (442-451); wells x line (516-551).
- Outputs: line page tabs.

## AN-43 Module, group, pair, set, plate, browse, about pages - 84_misc.js:1-1175
- Computation: module header and members (67-201); atlas modules S_PHASE, G2M_PHASE, PROTEASOME (44, 203-240); group
  page (243-317); pair page (320-552): `pearson`, ranks with average ties, pairPooled r over active drug-doses and over
  every drug-dose, pairLines per-line r over active drug-doses only, counts r >= 0.3 / <= -0.3; set page (555-633):
  mean and max cosine of each member to the others; plate grid (637-711); browse lists (714-900, the arrows list loads
  every d/dg file); about and files pages (911-1041); doc page (1159-1174).
- Outputs: those pages.

## export.py - results and explorer export

## AN-44 Results export plan and copy - export.py:1-590
- Computation: FOLDERS (vault, map, tables, validation, direction, graph, relations, embed, stages), reference top
  files, review/ (D3), run_options, run.log; `plan` (161-280): names with tab or newline, unreadable files, files over
  MAX_MB = 95, case collisions listed as left out; SKIP_NAMES and *.tmp / *.part skipped without a note; atlas rest
  named as the first 6 names and ", ..."; `_copy` (305-319) through .tmp, sha256; `_scrubbed` (323-361): local paths
  replaced in text files <= 64 MiB; `export` (426-546): unchanged = same size and mtime, free space need x 1.02 +
  50 MiB, removal of files an earlier export wrote.
- Constants: MAX_MB 95, WARN_MB 50, PUSH_GB 1.9 (60-62).
- Outputs: DEST/<folders>, README.md, CITATION, MANIFEST.tsv, .gitattributes.

## AN-45 README, CITE and next steps - export.py:592-765
- Computation: readme text (592-658), CITE (663-686), next_steps (689-706), `_report` (709-725), explorer location
  (729-765).
- Outputs: DEST/README.md, console.

## AN-46 Explorer export - export.py:769-1200
- Computation: `_explorer_ready` gates (version, run_id, assets_sha, complete_ok, self_check); hosts file; `_place`:
  hard link or copy through .tmp; `_batches`: upload lists of at most BATCH_BYTES = 1.5e9; `_release_assets`: sha256
  cached by size and mtime, ASSET_MAX = 2**31; checks: web <= SITE_MAX_MB 905, files <= 95 MiB; free space
  (copies + GIT_STORE 0.8 x bytes) x 1.02; sha check of copies; stale files removed; hosts.js rewritten for
  raw.githubusercontent.com/OWNER/REPO-data/main; EXPLORER_EXPORT.json.
- Outputs: DEST/site, DEST/data, DEST/data_dd, DEST/batches/*.txt, RELEASE_ASSETS.txt, EXPLORER_EXPORT.json.

## AN-47 Pin, upload scripts and PUBLISH.md - export.py:1203-1689
- Computation: `_dir_bytes`, `_git_store_need` (old .git bytes subtracted), `_run_data_folder`; `pin` (1237-1263):
  hosts.js volume = [commit raw URL, main raw URL]; `publish_ps1` / `publish_sh`: data parts pushed to
  HEAD:refs/heads/main (first push forced), pages to HEAD:refs/heads/site (forced), stop when 'site' is the default
  branch; `publish_md`; `_explorer_report`; `cli`.
- Outputs: DEST/publish.ps1, publish.sh, PUBLISH.md, console.

# Part 2 - Items

Each item: what the code does (key line quoted), the rule it touches, the disposition and the owning area. "Area"
names the package that makes the change; when the cause is upstream, the upstream area owns it and the surface
follows. Ids of the sibling audits (CORE-, TABLES-, SPACE-, DIRECTION-, VAULT-) are cited where the cause lives there.

## query.py - module text, imports and constants

### LOOKUPS-EXPLORER-01 — C1 — tahoemap/query.py:1-81
- Summary: the module docstring words the look-ups as interpretations (probable direction, clean, rough, mimic).
- Code: the docstring sections "PROBABLE DIRECTION", "what probably acts on it", "drivers", "novel / known",
  "clean", "a rough sign check", "mimic or reverse", "the drug class that drives it", "weak or not", "deplete"; the
  comment at 121: `ALERT = "⚠"  # the alert sign: an item kept in its place although there is a reason to doubt it`.
- Rule: A5 (no interpretation words, docstrings included), D2.
- Disposition: NUMBERS-ONLY - the docstring lists each sub-command, its inputs, selections, orders and caps, with
  the numeric definition of every printed column. Area: surfaces.

### LOOKUPS-EXPLORER-02 — C9 — tahoemap/query.py:99
- Summary: direction_view is imported at module top; replacing it (3.5) breaks every query sub-command.
- Code: `from . import direction_view as DV`, used by `_direction`, `_dir_rows`, `_dir_legend`, `_dir_gene`,
  `_dir_drug`, `_dir_groups_block`, `_dir_line`, `_dir_pair` (1058-1233, 2214-2391, 2685-2732).
- Rule: brief 3.5 (importing direction / direction_view at module top is a hazard once comparisons replaces them).
- Disposition: FIX - comparisons keeps `direction_view` importable (shim) until query converts; query then imports
  comparisons_view lazily inside the xref block and drops every DV name in one change (as VAULT-02). Area: surfaces.

### LOOKUPS-EXPLORER-03 — C6 — tahoemap/query.py:101, 2085-2106, 3253-3279
- Summary: drug classes from mechanisms / drug_classes.json are printed in drug, similar and signature lists.
- Code: `from . import mechanisms as MECH`; `_class_labels` calls `MECH.classes_by_drug` / `assign_classes`;
  cmd_similar reads `drug_classes.json`.
- Rule: brief 3.6 (drug_classes.json is an AI-compiled list: off by default, `--with-suite-lists`, xref only).
- Disposition: OPTION-OFF - the class column is printed only with --with-suite-lists, under the xref heading, read
  through xref_registry. Area: reference-xref (the registry), surfaces (the call sites).

### LOOKUPS-EXPLORER-04 — C9 — tahoemap/query.py:110-127
- Summary: run constants are re-declared in query.py (and again in the JS), so they can drift from the stages.
- Code: `PAIR_Z = 2.0`, `PAIR_MIN_N = 5`, `DEPLETE_Z = -3.0`, `LINE_Z_FALLBACK = 4.0`, `SHORT_POOLED = 3`,
  `SPECIFIC_MIN_CPM = 10.0`, `UNTRUSTED = (...)   # embed's rule`, `SET_SOURCES = ("control", "hallmark", "reactome")`,
  `DMSO_MIN = np.log2(1.2)`, `N_SIMILAR = 10`, `N_DIRECTION = 10`.
- Rule: contract (one source for every constant; the explorer pages copy PAIR_Z / PAIR_MIN_N at 84_misc.js:320).
- Disposition: SCHEMA - the constants a surface prints are read from the run's constants record (stage info.json /
  the contract module); a surface-only constant (SPECIFIC_MIN_CPM) is declared once in the contract with its
  definition. Area: contract.

### LOOKUPS-EXPLORER-05 — C4 — tahoemap/query.py:116, 601-612
- Summary: without embed, query re-derives "active, trustworthy" drug-doses from flag tokens.
- Code: `bad = np.array([any(u in f.split("; ") for u in UNTRUSTED) for f in dd["flags"]])`;
  `return (dd["n_sig_genes"].to_numpy() >= self.embed_info().get("min_active", 10)) & ~bad`.
- Rule: A3 (a flag decides which drug-doses count), contract (a copy of embed's rule).
- Disposition: DELETE the fallback copy; read embed's active_context, and say "embed not run" otherwise. The rule
  itself is SPACE-45 (twin over every drug-dose). Area: surfaces.

## query.py - formatting and the cap rule

### LOOKUPS-EXPLORER-06 — C9 — tahoemap/query.py:180-190
- Summary: a q stored as 0 (float32 underflow) prints as "< 1e-45"; the real magnitude is lost.
- Code: `if x == 0: return CM.Q_ZERO`.
- Rule: brief section 4 lesson (q underflow: write log10_q beside q), A4.
- Disposition: FIX - print q from the log10_q columns that core and tables add (CORE-06 SCHEMA); "< 1e-45" goes.
  Area: surfaces.

### LOOKUPS-EXPLORER-07 — C2 — tahoemap/query.py:237-285
- Summary: `_table` drops whole columns when the console is narrow, without saying which.
- Code: `for dcol in drop: ... keep.remove(dcol)` (columns in `drop` are left out "while the table cannot fit
  otherwise"); call sites drop organ / CPM (1500), similar columns (1829), pair columns.
- Rule: A4 (nothing removed silently).
- Disposition: FIX - a dropped column is named under the table ("2 of 9 columns left out for width: organ, CPM;
  --wide shows them"), and `--wide` / non-tty output never drops. Area: surfaces.

### LOOKUPS-EXPLORER-08 — C2 — tahoemap/query.py:206, 224, 1274, 2948-2995
- Summary: names and texts are cut (`_cut`, `_wrap(max_lines)`) without a mark of how much is left out.
- Code: `def _cut(s, n)`; `def _wrap(text, indent=2, sub=None, max_lines=None)`; function text `max_lines=3`; line
  names cut at 12 characters in the per-line agreement.
- Rule: A4.
- Disposition: FIX - every cut ends with a visible mark and the full length ("... (412 of 1,830 characters)"); the
  full text is reachable with --wide. Area: surfaces.

### LOOKUPS-EXPLORER-09 — C1 — tahoemap/query.py:288-358
- Summary: flag strings are turned into words ("explains", "read with care", "may reflect the artifact").
- Code: `_artifacts(flags)`, `_alert(flags, cc_share, words="full")`, `CC_WORDS` ("explains"), `_caveats` (soft
  caveats), `_flag_legend`.
- Rule: A5, A3 (flags are inert tokens, shown as stored).
- Disposition: NUMBERS-ONLY - print the flag tokens as stored and, once per output, the numeric rule of each token
  from the contract's flag dictionary. Area: surfaces (contract owns the dictionary, item 78).

### LOOKUPS-EXPLORER-10 — C1 — tahoemap/query.py:360-369
- Summary: lfc_vs_dmso is printed as "the rough DMSO-referenced fold" with "(other sign)".
- Code: `"""The rough DMSO-referenced fold of a row ... ' (other sign)' ..."""`;
  `if abs(x) >= DMSO_MIN and ... np.sign(x) != np.sign(lfc): t += "*" if short else " (other sign)"`.
- Rule: A5; D4 (the vehicle is found by its 'DMSO' prefix, with an option to name it).
- Disposition: NUMBERS-ONLY - print the column `lfc_vs_vehicle` (its definition: lfc + mean plate offset of the
  vehicle wells) and its sign; no "rough", no "(other sign)" verdict. The vehicle rule is core's. Area: surfaces.

### LOOKUPS-EXPLORER-11 — C4 — tahoemap/query.py:411-418
- Summary: `_capped` shows the top strongest plus the top strongest without an alert: flags decide which rows show.
- Code: `keep = np.arange(n) < top`; `keep[np.flatnonzero(ok)[:top]] = True`.
- Rule: A3 (flags are inert), A4 (a cap says "k of N" and the full list is one option away); same rule as CORE-08
  (cap_keep), SPACE-45.
- Disposition: UNCAP - a capped list is the first k rows of the ranking, k of N stated, `--top all` prints all; flags
  stay as a column. Area: surfaces.

### LOOKUPS-EXPLORER-12 — C4 — tahoemap/query.py:978-3132 (17 call sites)
- Summary: the 17 call sites of `_capped` / `cap_keep` pass a flag-derived `ok` (clean, no alert, no noise RNA).
- Code: e.g. `show = _capped(len(sub), top, ok)` (1365, ok = clean); `_capped(len(order), top, [not gene_alert(i) ...])`
  (2455); `_capped(len(order), kl, [not noise[i] ...])` (2480); `keep = cap_keep(al, k)  # the cap rule: the k
  strongest, and unflagged ones beyond them` (2722).
- Call sites: 978, 1037, 1116, 1365, 1739, 1808, 1875, 2313, 2455, 2480, 2509, 2532, 2564, 2722, 2930, 3091, 3132.
- Rule: A3, A4.
- Disposition: UNCAP - each call becomes `rows[:k]` with "k of N"; the `ok` arrays go. Area: surfaces.

### LOOKUPS-EXPLORER-13 — C9 — tahoemap/query.py:523-534
- Summary: `pq` silently drops requested columns a parquet does not have.
- Code: `columns = [c for c in columns if c in have]   # tolerate a column an older stage version did not write`.
- Rule: C9 (silent failure): a section then prints blanks or skips a column without a word.
- Disposition: FIX - name the missing columns once per output ("tables/drug_effects has no log10_q_up: stage version
  N; rerun tables"), or stop when a required column is missing. Area: surfaces.

### LOOKUPS-EXPLORER-14 — C1 — tahoemap/query.py:647-664
- Summary: the per-line cut falls back to 4.0 and is worded "a per-line z of 4-5 can arise by chance".
- Code: `return LINE_Z_FALLBACK, None, False`; `"not calibrated in this run: a per-line z of 4-5 can arise by chance"`.
- Rule: A5; contract (the fallback constant).
- Disposition: NUMBERS-ONLY - print "per-line |z| cut 4.0 (fallback; tables/info.json has no line_z_threshold)" and
  the expected chance count when known. Area: surfaces.

### LOOKUPS-EXPLORER-15 — C1 — tahoemap/query.py:684-692
- Summary: module arms are worded "single-armed" / "move in opposite directions under the same drugs".
- Code: `"the + arm and the - arm move in opposite directions under the same drugs (mean cos between them ..."`;
  `"single-armed: all its genes lie on one side of its main direction"`.
- Rule: A5.
- Disposition: NUMBERS-ONLY - print n_plus, n_minus, mean cos between the sides and the rule (n_minus >= 5 and mean
  cos <= -0.2). Area: surfaces.

### LOOKUPS-EXPLORER-16 — C2 — tahoemap/query.py:694-699, 1490-1510
- Summary: per-line values outside the "truly expresses" mask are printed as "not measured".
- Code: `"""lines x genes: the line truly expresses the gene (tensor/line_measured.npy; else the atlas expr_mask)."""`;
  "not measured (not expressed or only ambient)".
- Rule: D5 (every token kept in every layer; values below a level are flagged, not withheld), A4, A5.
- Disposition: FLAG - the tensor and tables keep the values (CORE-109, TABLES-60) with a flag column; query prints the
  value and the flag token ("line CPM < 0.25 x pooled CPM"). Area: core.

### LOOKUPS-EXPLORER-17 — C6 — tahoemap/query.py:117, 722-747
- Summary: a module is labelled by validation's best gene set, including the AI-compiled "control" sets.
- Code: `SET_SOURCES = ("control", "hallmark", "reactome")   # validate version 7: a gene-set label`.
- Rule: brief 3.6 (control_sets.json off by default, xref only); A2.
- Disposition: OPTION-OFF - the "control" source only with --with-suite-lists; module labels from hallmark /
  reactome are xref, printed after the numbers. The label-free fallback (top genes) stays. Area: reference-xref.

## query.py - name resolution

### LOOKUPS-EXPLORER-18 — C2 — tahoemap/query.py:798-801
- Summary: a gene name that maps to several columns names only cols[1:6], without "k of N".
- Code: `how += "; it also names " + ", ".join(g.at[c, "label"] for c in cols[1:6])`.
- Rule: A4.
- Disposition: FIX - "it also names 5 of 9: ..." and all with --top all (cmd_gene at 1633 already names all).
  Area: surfaces.

### LOOKUPS-EXPLORER-19 — C2 — tahoemap/query.py:856
- Summary: an unknown line lists the first 20 lines and " ..." without the total.
- Code: `" Lines: " + ", ".join(ln["name"].tolist()[:20]) + (" ..." if len(ln) > 20 else "")`.
- Rule: A4.
- Disposition: FIX - "20 of 50 lines: ...". Area: surfaces.

### LOOKUPS-EXPLORER-20 — C3 — tahoemap/query.py:749-858, 1621-1640
- Summary: look-ups by label, symbol, alias, salt base and line name are navigation; the chosen column is by index.
- Code: `resolve_gene` (label > symbol > id > alias > previous symbol), `resolve_drug` (salt_base; first 5 "and N
  more"), `P += gene_report(o, cols[0], top, how)` with the other columns named.
- Rule: A6 (orders and seeds label-free): resolution only finds an entity; it decides no number.
- Disposition: KEEP. Area: surfaces.

## query.py - gene report

### LOOKUPS-EXPLORER-21 — C7 — tahoemap/query.py:860-888, 969-1016
- Summary: each partner row carries reference annotations (STRING, family, pathway) beside its numbers.
- Code: `_rel_flags`: "known: STRING", "same family", pathway "HALLMARK_ -> H:", "readthrough?", "lineage", "NOVEL";
  `_partner_rows` adds the partner's annotation name.
- Rule: A2 (xref goes through xref_registry, after the numbers), D2.
- Disposition: XREF - the partner table holds cos, halves, fdr, z_gene, locus distance (numbers); STRING score,
  family and pathway are read through xref_registry into a separate block after the numbers. Area: surfaces.

### LOOKUPS-EXPLORER-22 — C1 — tahoemap/query.py:860-888, 2851-2860
- Summary: "NOVEL", "NOVEL CANDIDATE", "readthrough?" and evidence words are verdicts.
- Code: `P += _wrap("NOVEL CANDIDATE: same sign in two random halves of the compounds, fdr <= 0.05, ..."`;
  EVIDENCE_SHORT.
- Rule: A5.
- Disposition: NUMBERS-ONLY - print the conditions as numbers (fdr, |cos|, halves agree, no xref link found) and
  leave "novel" to the reader. Area: surfaces.

### LOOKUPS-EXPLORER-23 — C2 — tahoemap/query.py:905-940
- Summary: `_not_in_space` explains why a gene is absent from the vector space (noise-class RNA, few contexts, flags).
- Code: reasons "noise-class RNA (left out)", "< min_responsive 5 contexts", "contexts only at flagged drug-doses",
  "trustworthy".
- Rule: D5 (every token in every layer), A3, A5; upstream SPACE-10 (symbol pattern) and SPACE-45 (flags).
- Disposition: FLAG - once the space keeps every token with flag columns, query prints those columns; the
  explanation text goes. Area: space.

### LOOKUPS-EXPLORER-24 — C4 — tahoemap/query.py:1018-1054
- Summary: the single-line view is ordered by (-n lines, -max |z|, dd) and capped at 3 by clean.
- Code: `show = _capped(len(order), k, okd)` with k = 3, 4 cells per row.
- Rule: A3, A4.
- Disposition: UNCAP - k of N, --top all; clean goes (CORE-03). Area: surfaces.

### LOOKUPS-EXPLORER-25 — C1 — tahoemap/query.py:1058-1233
- Summary: the gene's probable-direction block (arrows, grades, "ACTIVITY probably", "a glimpse").
- Code: `_dir_rows(...)`: `keep = cap_keep(al, n)` (1116); `_dir_legend` (1160-1196); `_gene_tests_text` "no arrow
  passed"; ARROW from common.
- Rule: D2 (genotype and drug-target comparisons go to a separate xref table, no arrows, signs or grades), A3, A5.
- Disposition: DELETE - the block is replaced by a numbers-only view of the comparisons xref table (comparisons_view),
  printed after the numbers, without arrows or grades. Area: comparisons (view), surfaces (call site).

### LOOKUPS-EXPLORER-26 — C9 — tahoemap/query.py:1066
- Summary: a damaged direction folder becomes one sentence instead of a traceback.
- Code: `except Exception as e:  # noqa: BLE001  (a damaged or partial folder: a sentence, not a traceback)`.
- Rule: C9 (not silent: the sentence names the error).
- Disposition: KEEP (the pattern moves to the comparisons view). Area: surfaces.

### LOOKUPS-EXPLORER-27 — C1 — tahoemap/query.py:1262
- Summary: an HGNC match through an alias is printed as "tentative".
- Code: `(" (matched by alias: tentative)" if mb == "alias_symbol" ...)`.
- Rule: A5.
- Disposition: NUMBERS-ONLY - "matched by: alias_symbol". Area: surfaces.

### LOOKUPS-EXPLORER-28 — C7 — tahoemap/query.py:1262-1275
- Summary: the gene header prints HGNC, UniProt function text and aliases before the numbers.
- Code: `fn = _TAG.sub("", _text(a.get("function"))) or _text(a.get("ncbi_summary"))`; `P += _wrap(("protein: " + pn
  + ". " if pn else "") + "function: " + fn, 2, 4, max_lines=3)`.
- Rule: A2 (xref after the numbers, through xref_registry).
- Disposition: XREF - identifiers needed to name the gene stay in the header (symbol, Ensembl id); function text and
  other annotation go to an xref block after the numbers. Area: surfaces.

### LOOKUPS-EXPLORER-29 — C1 — tahoemap/query.py:1288-1296
- Summary: "tracks the S / G2M programme ... drugs that shift the cell cycle move it" at |r| >= 0.5.
- Code: `P.append(f"  tracks the {nm} programme across drug wells (r = {r:+.2f}): drugs that shift the cell cycle "`.
- Rule: A5; brief 3.6 for the summed module lists.
- Disposition: NUMBERS-ONLY - print corr_with_S and corr_with_G2M with their definitions, for every gene, no cut.
  Area: surfaces.

### LOOKUPS-EXPLORER-30 — C1 — tahoemap/query.py:1310-1331
- Summary: the module line names "a driving drug class or a lineage" and "the opposite arm moves the other way".
- Code: `if lb and not lb.startswith("genes: "):  # a gene set, a driving drug class or a lineage`; "may reflect the
  artifact".
- Rule: A5, A2.
- Disposition: NUMBERS-ONLY - module id, size, arm, axis projection; the label is xref (item 17). Area: surfaces.

### LOOKUPS-EXPLORER-31 — C2 — tahoemap/query.py:1316-1317
- Summary: the arm names are cut at 8 genes per arm with no "k of N".
- Code: `same = _arm_names(o, mr["top_plus" if arm == "+" else "top_minus"], 8, gr["symbol"])`.
- Rule: A4; top_plus is itself capped at 15 upstream (graph).
- Disposition: FIX - "8 of N" and the module report for all. Area: surfaces.

### LOOKUPS-EXPLORER-32 — C4 — tahoemap/query.py:1336-1400
- Summary: RAISED / LOWERED BY caps by clean and opens the single-line view when < 3 clean pooled rows.
- Code: `ok = clean`; `show = _capped(len(sub), top, ok)`; `if n_sig_clean < SHORT_POOLED: _single_lines(...)`.
- Rule: A3 (a flag changes what is printed), CORE-03 (clean is dropped).
- Disposition: UNCAP - rows by the ranking, k of N; the single-line view is a separate sub-command or option, not
  triggered by flags. Area: surfaces.

### LOOKUPS-EXPLORER-33 — C2 — tahoemap/query.py:1336-1400, 1702-1763
- Summary: the gene and drug lists read drug_effects, which holds only |z| >= 3 or q < 0.10 pairs.
- Code: rows of `tables/drug_effects.parquet` for the gene (or dose).
- Rule: A4; TABLES-05.
- Disposition: UNCAP - once tables writes every pair, the lists read all with k of N. Area: tables.

### LOOKUPS-EXPLORER-34 — C1 — tahoemap/query.py:1395-1408
- Summary: notes "doses share a plate", "a response in fewer than about half of the lines", "* significant".
- Code: legend lines under RAISED BY.
- Rule: A5.
- Disposition: NUMBERS-ONLY - print the counts (lines up / measured) and the plate ids. Area: surfaces.

### LOOKUPS-EXPLORER-35 — C8 — tahoemap/query.py:1410-1516
- Summary: lines are sorted by (n, max |z|) with ties left in file order and not marked.
- Code: expressed lines sorted by (n, mz) descending.
- Rule: C8 (unmarked ties), A6 (orders label-free).
- Disposition: FIX - stable sort with dd / line index as the last key and a tie marker (same rank). Area: surfaces.

### LOOKUPS-EXPLORER-36 — C4 — tahoemap/query.py:1440-1480
- Summary: IN WHICH CELL LINES keeps the top lines plus the top clean lines and adds a "no artifact flag:" row.
- Code: `best()` writes "no artifact flag: ..." when the strongest drug-dose of a line is flagged.
- Rule: A3.
- Disposition: UNCAP - one row per line, the strongest drug-dose with its flag tokens. Area: surfaces.

### LOOKUPS-EXPLORER-37 — C3 — tahoemap/query.py:1528
- Summary: the "halves" evidence splits compounds by a hash of their names.
- Code: `"halves = the same in two random halves of the compounds (a hash split of "` the compound names.
- Rule: A6 (label-free seeds); upstream in relations.
- Disposition: LABEL-FREE - relations splits by a seed over compound indices; query prints the new definition.
  Area: space.

### LOOKUPS-EXPLORER-38 — C9 — tahoemap/query.py:1552
- Summary: a hard-coded fdr <= 0.05 count sits beside REPRO_FDR.
- Code: `(f", {int((rep['fdr'] <= 0.05).sum())} of them at fdr <= 0.05" if "fdr" in rep else "")`.
- Rule: contract (constants from one place).
- Disposition: SCHEMA - REL.NOVEL_FDR from the contract. Area: contract.

### LOOKUPS-EXPLORER-39 — C2 — tahoemap/query.py:1540-1558
- Summary: partner lists come from the 100 stored partners per gene; "none among its top N partners".
- Code: relation rows of col_a; "none among its top {N} partners".
- Rule: A4 (upstream cap REL_TOP = 100 without a full list).
- Disposition: UNCAP - relations writes every pair at or above a stated |cos| or the full list as a separate file;
  query states "k of N". Area: space.

### LOOKUPS-EXPLORER-40 — C1 — tahoemap/query.py:1581-1620
- Summary: a gene with no column is reported as a "driver gene" source of arrows.
- Code: `_is_direction_source`, `_unmeasured_source` ("driver gene").
- Rule: D2, A5.
- Disposition: DELETE - the comparisons xref view answers by gene name. Area: comparisons.

## query.py - drug report

### LOOKUPS-EXPLORER-41 — C3 — tahoemap/query.py:1651, 1820, 2109-2211
- Summary: other forms of a drug and "(same compound)" marks come from the name-derived salt_base.
- Code: other doses of the salt_base; `"(same compound)"`; `same_salt_base` column.
- Rule: A6 / C3 (a grouping from labels in a numeric list), A2.
- Disposition: XREF - salt_base grouping is printed in the xref block, not as a mark in the ranked list. Area:
  surfaces.

### LOOKUPS-EXPLORER-42 — C7 — tahoemap/query.py:1661-1667, 1815-1829, 1956-1994, 2109-2211
- Summary: approval, ChEMBL mechanisms, the disagreement alert, moa_fine and targets sit inside numeric lists.
- Code: `_annotations` (Tahoe vs ChEMBL, "disagree" alert); similar-drug columns moa_fine and targets; class column.
- Rule: A2, D2.
- Disposition: XREF - numbers first; annotations in a separate block from xref_registry. Area: surfaces.

### LOOKUPS-EXPLORER-43 — C4 — tahoemap/query.py:1671, 3221-3250
- Summary: the drug's "best dose" is embed's best trustworthy dose, chosen with flags.
- Code: best_dd from embed; `_resolve_drugdose`: best_dd else the dose with the most significant genes.
- Rule: A3 (a flag chooses the representative); SPACE (best_dd rule).
- Disposition: TWIN - space keeps a vector per dose and names the best dose by a label-free, flag-free rule, with
  the flag-steered choice as a twin column; query prints both. Area: space.

### LOOKUPS-EXPLORER-44 — C1 — tahoemap/query.py:1695-1700
- Summary: the PER DOSE legend says the tables "decide whether the shift explains" a change.
- Code: legend text under PER DOSE.
- Rule: A5.
- Disposition: NUMBERS-ONLY - print cc_share and the cell-cycle rule's numbers. Area: surfaces.

### LOOKUPS-EXPLORER-45 — C8 — tahoemap/query.py:1805, 2454, 2479, 2504, 2928, 3128, 3176-3182
- Summary: several rankings use `np.argsort` without kind="stable"; ties fall in an arbitrary order.
- Code: `np.argsort(-np.where(np.isfinite(cs), cs, -np.inf))` (1805); `np.argsort(-np.where(ok, spec, -np.inf))` (2454);
  `hit[np.argsort(az[hit])]` (2504); `idx[np.argsort(-np.abs(prod[idx]))]` (2928); `np.argsort(-np.nan_to_num(pz,
  nan=0.0))` (3128).
- Rule: C8 (nondeterminism or unmarked ties), A6.
- Disposition: FIX - kind="stable" with the index as the last key, ties marked; a test feeds tied values.
  Area: surfaces.

### LOOKUPS-EXPLORER-46 — C1 — tahoemap/query.py:1768-1829
- Summary: similar-drug rows are annotated "vector is mostly noise", "dose not trustworthy".
- Code: `why()`: "only N significant genes", "dose flagged", "dose not trustworthy"; "vector is mostly noise".
- Rule: A5, A3.
- Disposition: NUMBERS-ONLY - print n_sig_genes and the flag tokens of the dose. Area: surfaces.

### LOOKUPS-EXPLORER-47 — C1 — tahoemap/query.py:1857-1882, 2499-2518
- Summary: "LINES IT DEPLETES" / "deplete" names DD_Az <= -3.
- Code: `DEPLETE_Z = -3.0  # DD_Az <= this: the drug-dose depletes the line`.
- Rule: A5.
- Disposition: NUMBERS-ONLY - "lines with DD_Az <= -3 (k of N)". Area: surfaces.

### LOOKUPS-EXPLORER-48 — C2 — tahoemap/query.py:1883-1902
- Summary: the most / least sensitive lines are capped at min(top, 8, len // 2) and worded "typical line".
- Code: `k = min(top, 8, len(o_) // 2)`; "1 = a typical line".
- Rule: A4, A5.
- Disposition: FIX - all lines in DD_beta order, k of N when capped; DD_beta defined numerically. Area: surfaces.

### LOOKUPS-EXPLORER-49 — C1 — tahoemap/query.py:1995-2040
- Summary: per-dose notes: "like a neighbouring well", "resembles another class", "comparison groups that explain
  them", "unexpected similarity", "respond out of proportion".
- Code: `_per_dose_notes(o, P, rows_dd)`.
- Rule: A5, D2, brief 3.6 (classes).
- Disposition: NUMBERS-ONLY - print nb_tier with the neighbour's dd and cos, selective lines with sel_z; class
  resemblance only with --with-suite-lists in xref. Area: surfaces.

### LOOKUPS-EXPLORER-50 — C6 — tahoemap/query.py:2068-2084
- Summary: the drug report lists "known line-selective" positive controls (validation line_controls).
- Code: `_line_controls(o, P, drug)`.
- Rule: brief 3.6 (the 5 line controls are AI-compiled: off by default, xref only).
- Disposition: OPTION-OFF. Area: reference-xref.

### LOOKUPS-EXPLORER-51 — C2 — tahoemap/query.py:2140-2150
- Summary: the similar-drug-dose signature leaves out noise-class RNAs (a symbol pattern).
- Code: `_sim_noise`: "noise-class RNAs, which the signature leaves out".
- Rule: D5, A6 (a label pattern decides values); upstream SPACE-10, SPACE-32.
- Disposition: LABEL-FREE - the space keeps every token; the noise pattern becomes an xref flag. Area: space.

### LOOKUPS-EXPLORER-52 — C8 — tahoemap/query.py:2151-2211
- Summary: without a signature, similar drug-doses are listed in stored order and the output says so.
- Code: no-signature rows: the stored rows in file order, with the sentence that they are not ranked.
- Rule: C8 (ties marked).
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-53 — C1 — tahoemap/query.py:2214-2351
- Summary: drug, group and line direction blocks (targets by name and salt base, "any of them could be the cause").
- Code: `_dir_drug` (drug_targets by name / salt base; "this drug moves it that way too"); `_dir_groups_block` sorted
  by (-n arrows, best grade, gene name lower, description); `keep = cap_keep(al, n)` (2313).
- Rule: D2, A3, A5, A6 (order by gene name).
- Disposition: DELETE - replaced by the comparisons xref view. Area: comparisons.

## query.py - line report

### LOOKUPS-EXPLORER-54 — C7 — tahoemap/query.py:2354-2430
- Summary: the line header prints TP53 "presumed wild type, not confirmed", drivers, and "heavily mutated ... could
  be the cause".
- Code: `tp = {"not recorded": "not recorded (presumed wild type, not confirmed)", ...}`; "any of its many changes,
  or the mutation load itself, could be the cause".
- Rule: D2, A2, A5.
- Disposition: XREF - genotype metadata in the xref block from validate-genotype's table, as recorded values ("TP53:
  no alteration recorded"); no "presumed", no cause words. Area: validate-genotype.

### LOOKUPS-EXPLORER-55 — C3 — tahoemap/query.py:2434-2475
- Summary: SPECIFICALLY HIGH caps by a symbol pattern (NOISE_RNA_RE) and a 10 CPM cut.
- Code: `np.array([bool(A.NOISE_RNA_RE.match(s)) for s in g["symbol"]])`; `ok = (cpm[l] >= SPECIFIC_MIN_CPM) &
  np.isfinite(spec)`; `_capped(len(order), top, [not gene_alert(i) for i in order])`.
- Rule: A6 (a label pattern decides the list), A4 (the 10 CPM cut without k of N).
- Disposition: LABEL-FREE - rank all genes by spec; the noise pattern is an xref column; "k of N at >= 10 CPM".
  Area: surfaces.

### LOOKUPS-EXPLORER-56 — C1 — tahoemap/query.py:2477-2497
- Summary: SPECIFICALLY LOW is titled "deletions, silencing" and uses unstated cuts.
- Code: `okl` = median other lines >= log2(21) and expressed in >= 0.5 L lines; `spec < -1`; "deletions, silencing".
- Rule: A5, A4.
- Disposition: NUMBERS-ONLY - title "lowest log2(CPM+1) vs the median of the other lines", cuts printed, k of N.
  Area: surfaces.

### LOOKUPS-EXPLORER-57 — C1 — tahoemap/query.py:2520-2548
- Summary: "OUT OF PROPORTION" names drug_line_response selective rows.
- Code: `P.append("  none: at no drug-dose does this line respond out of proportion")`.
- Rule: A5.
- Disposition: NUMBERS-ONLY - "drug-doses with sel_z >= 3 and >= 20 genes beyond the per-line cut". Area: surfaces.

### LOOKUPS-EXPLORER-58 — C2 — tahoemap/query.py:2550-2578
- Summary: STRONGEST RESPONSES read drug_line_top (15 strongest per gene upstream) and say "response specific to
  this line".
- Code: drug_line_top rows, `show = _capped(len(dlt), top, okc)`.
- Rule: A4 (upstream cap), A5.
- Disposition: UNCAP - tables writes every (gene, line) row or states k of N; words go. Area: tables.

## query.py - pair, module, similar, signature, entry

### LOOKUPS-EXPLORER-59 — C9 — tahoemap/query.py:2594-2634
- Summary: the pair report re-computes cos, halves and fdr instead of reading relations.
- Code: cos of the gene_unit rows; fdr interpolated on fdr_curve; evidence with REPRO_MIN, ONE_HALF, REPRO_FDR.
- Rule: contract (one implementation); C9 (two codes can drift).
- Disposition: TEST - for stored pairs the console values equal relations' to the last bit; the formula is imported
  from relations, not copied. Area: surfaces.

### LOOKUPS-EXPLORER-60 — C4 — tahoemap/query.py:2637-2682
- Summary: `_gene_flags_at` re-derives gene flags with TB.cc_rule, nb_gene_mask and posunc.
- Code: `_gene_flags_at(o, c, dds)`.
- Rule: A3 / contract (flags are made once, by tables).
- Disposition: DELETE - read the stored flag strings from tables. Area: surfaces.

### LOOKUPS-EXPLORER-61 — C1 — tahoemap/query.py:2685-2765
- Summary: the pair's probable-direction arrows with grades "A strong / B read its alerts / C a glimpse".
- Code: `_dir_pair`; `keep = cap_keep(al, k)` (2722).
- Rule: D2, A3, A5.
- Disposition: DELETE. Area: comparisons.

### LOOKUPS-EXPLORER-62 — C7 — tahoemap/query.py:2865-2899
- Summary: GENOME / KNOWN LINKS: "one locus: shared chromatin or read-through", STRING >= 400, 6 shared sets.
- Code: `gap = max(0, max(starts) - min(ends))`; `<= 50 kb`; STRING ">= 400"; shared sets `[:6]` and "...".
- Rule: A2, A5, A4.
- Disposition: XREF - the distance in bases stays (a number from the annotation, xref); STRING and sets in the xref
  block with k of N; no "shared chromatin" words. Area: surfaces.

### LOOKUPS-EXPLORER-63 — C4 — tahoemap/query.py:2948-2995
- Summary: per-line agreement uses active, trustworthy drug-doses only.
- Code: `act = active_dd`; pooled r over act (n >= 5); per-line Pearson over DDL_lfc (n >= 5); counts r >= 0.3 /
  <= -0.3.
- Rule: A3, D1 (a twin when a selection is applied).
- Disposition: TWIN - print the same numbers over every drug-dose beside them (the explorer pair page already shows
  both for the pooled r, 84_misc.js:423-493). Area: surfaces.

### LOOKUPS-EXPLORER-64 — C2 — tahoemap/query.py:3012-3022
- Summary: module 0 lists the first 60 symbols and " ..." after its count.
- Code: `zip(un["symbol"].astype(str).head(60), un["col"].head(60))` `+ (" ..." if len(un) > 60 else "")`.
- Rule: A4.
- Disposition: FIX - "60 of N" and --top all. Area: surfaces.

### LOOKUPS-EXPLORER-65 — C6 — tahoemap/query.py:3030-3075
- Summary: the module report prints validation's label, weak label, label alert, best set, "driven by".
- Code: label lines from validation/module_labels.csv; covariate_tag "moves with".
- Rule: brief 3.6 (control sets), A2, A5.
- Disposition: XREF - in an xref block after the numbers; control-set labels only with --with-suite-lists. Area:
  surfaces.

### LOOKUPS-EXPLORER-66 — C4 — tahoemap/query.py:3150-3190
- Summary: RESPONSIVE LINES rank lines by spread over active drug-doses and 5 + 5 clean main drug-doses.
- Code: `main = [d for d in o_[:5] if okd[d] and pz[d] > 0] + [d for d in np.argsort(...)[:5] if okd[d] and pz[d] < 0]`.
- Rule: A3, D1.
- Disposition: TWIN - the same numbers over every drug-dose, and over the active set, side by side. Area: surfaces.

### LOOKUPS-EXPLORER-67 — C9 — tahoemap/query.py:3300-3342
- Summary: signature scoring makes float64 copies of the D x gK z matrix and builds the null weights in lists.
- Code: `Zc = np.clip(np.nan_to_num(np.asarray(Z, dtype=np.float64)), -clip, clip)` (twice: scores and null);
  `rows, cols, vals = [], [], []` of n_null x |set| entries.
- Rule: brief hazards (memory; 15 GB test machine): at G = 62,713 each copy is 568 MB and nan_to_num + clip make
  two more.
- Disposition: FIX - float32 in place, one clipped copy shared by scores and null; TEST at real width. Area: surfaces.

### LOOKUPS-EXPLORER-68 — C9 — tahoemap/query.py:3333-3337
- Summary: after 20 tries a repeated gene is accepted in a null set without notice.
- Code: `for _t in range(20):  # no repeat within a set`; `used.add(h)` even when the 20th draw repeats.
- Rule: C9 (a promise broken silently).
- Disposition: FIX - draw without replacement (rng.choice(replace=False) per decile pool). Area: surfaces.

### LOOKUPS-EXPLORER-69 — C2 — tahoemap/query.py:3300-3309, 3449-3493
- Summary: missing z values count as 0 in signature scores and in the per-line view.
- Code: `"""... (rows of Z, drug-doses x genes; NaN = 0)"""`; `_sig_lines` DDL_z with NaN = 0.
- Rule: A4, D5 (a missing value is not a zero).
- Disposition: FIX - mean over the measured genes, with n up / n down measured per drug-dose printed. Area: surfaces.

### LOOKUPS-EXPLORER-70 — C1 — tahoemap/query.py:3345-3358
- Summary: without DD_z the signature reads drug_effects rows (z = 0 elsewhere) and calls the result "rough".
- Code: `"... (|z| >= 3 or q < 0.10; z = 0 elsewhere, so weaker changes count as none): the scores are rough"`.
- Rule: A5, A4; TABLES-05.
- Disposition: NUMBERS-ONLY - state "k of N pairs stored; others counted as 0"; once tables writes every pair the
  fallback reads all. Area: surfaces.

### LOOKUPS-EXPLORER-71 — C1 — tahoemap/query.py:3395, 3417-3418
- Summary: the signature section is titled "which drug-doses mimic it, and which reverse it".
- Code: `P = ["SIGNATURE - which drug-doses mimic it, and which reverse it"]`; p_mim / p_rev.
- Rule: A5.
- Disposition: NUMBERS-ONLY - "score > 0 (p of a random set scoring as high)" and "score < 0". Area: surfaces.

### LOOKUPS-EXPLORER-72 — C8 — tahoemap/query.py:3385, 3417-3418
- Summary: the null seed comes from the sorted query columns; rows rank by p, then score, then dd.
- Code: `seed = CM.stable_seed("signature", *sorted(up), "|", *sorted(dn))` (column ids);
  `np.lexsort((-s, p_mim))` (p, then score, then dd by the stable sort).
- Rule: A6 (label-free seeds and orders), C8.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-73 — C9 — tahoemap/query.py:3528
- Summary: query hides every RuntimeWarning (division by zero, invalid values).
- Code: `warnings.filterwarnings("ignore", category=RuntimeWarning)`.
- Rule: C9 (silent failures).
- Disposition: FIX - local np.errstate where NaN is expected, with counts printed; no global filter. Area: surfaces.

### LOOKUPS-EXPLORER-74 — C9 — tahoemap/query.py:3494-3508
- Summary: characters a Windows console cannot show become '?', the alert sign '!'.
- Code: `printable` and ALERT_ASCII.
- Rule: brief Windows rules.
- Disposition: KEEP. Area: surfaces.

## explorer.py - module text, constants and words

### LOOKUPS-EXPLORER-75 — C1 — tahoemap/explorer.py:1-31
- Summary: the docstring promises "nothing is capped or filtered" and gives 16,643 genes as the real size.
- Code: `- nothing is capped or filtered: every list holds every source row`; `Memory and time on the real data (16,643
  genes x 1,132 drug-doses x 50 lines): about 3 GB at the peak`.
- Rule: A4 (the claim holds for the explorer's own copies only: the sources are capped upstream - 100 partners, 50
  nearest, the drug_effects storage cut, the per-line masks); D5 (62,713 tokens).
- Disposition: FIX - the docstring says what is complete (every row of each source table) and lists the upstream caps
  until they go; sizes at G = 62,713. Area: harness-docs.

### LOOKUPS-EXPLORER-76 — C3 — tahoemap/explorer.py:59-68
- Summary: VERSION comments record name-based joins (salt base, control sets by drug name, one driver row per gene).
- Code: VERSION history comments.
- Rule: A5 in comments; A6.
- Disposition: NUMBERS-ONLY - the comments describe inputs and joins by key. Area: surfaces.

### LOOKUPS-EXPLORER-77 — C9 — tahoemap/explorer.py:69-90
- Summary: size and path limits and the size guard keep files under GitHub and Windows limits and move, never drop.
- Code: `FILE_MAX_MB = 95`, `MAX_ENTRIES = 1000`, `MAX_PATH = 80`, `MOVES = (("l.ms", "l/", "array", "ms", ...`.
- Rule: brief Windows rules; A4.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-78 — C1 — tahoemap/explorer.py:93-128
- Summary: FLAG_WORDS gives each flag token a sentence with verdicts ("killed many cells", "Read with care").
- Code: `"toxic": "The drug killed many cells at this dose ... Changes here can come from dying cells. Artifact flag."`;
  `"low cells (technical?)": "... Read with care. Not an artifact flag."`.
- Rule: A5, A3 (a flag is a token with a numeric rule, inert).
- Disposition: NUMBERS-ONLY - the flag dictionary moves to the contract: per token its numeric rule, its inputs and
  whether it is in ARTIFACT_FLAGS; no verdict words. The pages, query and vault read it. Area: contract.

### LOOKUPS-EXPLORER-79 — C1 — tahoemap/explorer.py:132-179
- Summary: ARRAY_DOCS describe poff as "rough" and lvd as "a sign check".
- Code: ARRAY_DOCS entries nl, lsc, poff, lvd.
- Rule: A5.
- Disposition: NUMBERS-ONLY - each array defined by its formula and units. Area: surfaces.

### LOOKUPS-EXPLORER-80 — C1 — tahoemap/explorer.py:182-364
- Summary: INVENTORY descriptions use "truly expresses", "probable direction", "novel", "positive controls",
  "explain them".
- Code: e.g. `("tensor/line_measured.npy", "web d/linecpm.js line_measured", "gene: Baseline", "the line truly
  expresses it")` (244).
- Rule: A5, D2.
- Disposition: NUMBERS-ONLY - definitions by formula; direction rows go with D2. Area: surfaces.

### LOOKUPS-EXPLORER-81 — C6 — tahoemap/explorer.py:182-364
- Summary: INVENTORY maps review/** (literature reviews) inside the vault and the map.
- Code: INVENTORY entries for review/** in vault and map.
- Rule: D3 (tahoemap/review is deleted; the numeric dossiers stay).
- Disposition: DELETE the review entries; the vault's numeric notes stay listed. Area: surfaces.

### LOOKUPS-EXPLORER-82 — C9 — tahoemap/explorer.py:482-500
- Summary: `_jsonable` writes NaN and +-infinity as null in every JSON meta; the sign of an infinity is lost.
- Code: `f = float(o); return f if math.isfinite(f) else None`.
- Rule: C9 (silent loss), A4.
- Disposition: FIX - write "inf" / "-inf" / "nan" as tagged strings in meta (arrays keep their bits); TEST.
  Area: surfaces.

### LOOKUPS-EXPLORER-83 — C9 — tahoemap/explorer.py:508-590
- Summary: integer columns are narrowed to int32 only when every value fits; else float64.
- Code: `if n == 0 or (int(v.min()) > I32_NA and int(v.max()) < 2 ** 31): v = v.astype(np.int32)`.
- Rule: C9 (no silent change of values).
- Disposition: KEEP. Area: surfaces.

## explorer.py - reading, volumes and set-up

### LOOKUPS-EXPLORER-84 — C9 — tahoemap/explorer.py:834-842
- Summary: `Src.json` returns None for an unreadable or damaged JSON, the same as for an absent one.
- Code: `except (OSError, ValueError): return None`.
- Rule: C9 (silent failure).
- Disposition: FIX - an unreadable file stops the stage or is recorded in the stamp's warnings with its error;
  absent stays None. Area: surfaces.

### LOOKUPS-EXPLORER-85 — C9 — tahoemap/explorer.py:844-849
- Summary: text sources are read with errors="replace": bad bytes become U+FFFD without notice.
- Code: `with open(p, encoding="utf-8", errors="replace") as fh:`.
- Rule: C9.
- Disposition: FIX - count replacements and record them in the stamp. Area: surfaces.

### LOOKUPS-EXPLORER-86 — C3 — tahoemap/explorer.py:1054
- Summary: without tables/drugs.parquet, drug ids (d/dr/NNN) follow sorted drug names.
- Code: `names = sorted(dict.fromkeys(_names(S.ix["drugdose"], "drug")))`.
- Rule: A6 (label-free orders).
- Disposition: LABEL-FREE - order drugs by their first drug-dose index (the drugs.parquet order of TI-19 changes the
  same way). Area: surfaces.

### LOOKUPS-EXPLORER-87 — C9 — tahoemap/explorer.py:1065
- Summary: the per-line cut silently falls back to TB.LINE_Z_FLOOR when tables/info.json lacks it.
- Code: `self.t_line = float(self.tinfo.get("line_z_threshold", TB.LINE_Z_FLOOR))`.
- Rule: C9.
- Disposition: FIX - record "line_z_threshold: fallback" in core meta and the stamp; the pages show it. Area:
  surfaces.

## explorer.py - step A

### LOOKUPS-EXPLORER-88 — C7 — tahoemap/explorer.py:1143-1185
- Summary: the search index carries mechanism classes, the annotation alert, drivers, TP53, module labels and
  direction groups.
- Code: `a_search`: columns mechanism_classes, annotation_alert, drivers, tp53_status, label_display, label_alert,
  covariate_tag; one row per direction group.
- Rule: A2, D2, brief 3.6.
- Disposition: XREF - the index of numeric entities keeps ids and names; annotation columns come from an xref file
  built through xref_registry (classes and control labels only with --with-suite-lists; direction groups deleted).
  Area: surfaces.

### LOOKUPS-EXPLORER-89 — C2 — tahoemap/explorer.py:1186-1212
- Summary: d/below.js lists tokens "below the atlas's detection cut (pooled level under 2 CPM): they have no column
  and no effects".
- Code: `meta = {"what": "Tahoe genes below the atlas's detection cut (pooled level under 2 CPM): they have no column
  and no effects; ..."}`.
- Rule: D5; CORE-58 (the 2 CPM filter is deleted).
- Disposition: FLAG - every token is a column; below.js goes, and the gene tables carry the zero-read and low-level
  flags. Area: core.

### LOOKUPS-EXPLORER-90 — C6 — tahoemap/explorer.py:1213-1254, 1799-1854
- Summary: the summed atlas modules S phase, G2/M and proteasome get data files and DD_r2_modules columns.
- Code: `a_ddarr`: DD_r2_modules (S, G2M, PROTEASOME); `step_d`: g/mod for S_PHASE, G2M_PHASE, PROTEASOME.
- Rule: brief 3.6 (the proteasome rule is AI-compiled: off by default, xref only).
- Disposition: OPTION-OFF - the proteasome module exists only with --with-suite-lists; the pages read the module list
  from core meta instead of a fixed three. Area: core (the atlas builds the modules), surfaces (pages).

### LOOKUPS-EXPLORER-91 — C2 — tahoemap/explorer.py:1213-1254
- Summary: "usable" counts used wells with at least min_cells (30) cells of the line; the pooling rule is upstream.
- Code: usable = number of used wells with well_line_cells >= min_cells.
- Rule: D5 / A4 (values withheld below a count, CORE-58 family).
- Disposition: KEEP (a count shown with its rule); the withholding itself is core's. Area: surfaces.

### LOOKUPS-EXPLORER-92 — C1 — tahoemap/explorer.py:1284-1301
- Summary: d/linecpm.js documents line_measured as "the line truly expresses the gene".
- Code: `"(expr_mask), lines x genes: the line truly expresses the gene (line_measured)"`.
- Rule: A5, D5.
- Disposition: NUMBERS-ONLY - "line CPM >= 0.25 x pooled CPM and in the atlas expr_mask". Area: surfaces.

### LOOKUPS-EXPLORER-93 — C1 — tahoemap/explorer.py:1302-1353, 1950-1965
- Summary: d/groups.js and d/dg/ publish the direction groups and arrows.
- Code: `a_groups` (groups ordered by group_id string), `e_dg`.
- Rule: D2.
- Disposition: DELETE - the comparisons xref table gets its own data file, numbers only, read after the numbers.
  Area: comparisons (table), surfaces (files).

### LOOKUPS-EXPLORER-94 — C6 — tahoemap/explorer.py:1354-1372
- Summary: d/val.js carries control_sets, line_controls, drug_moa, novel members / edges and direction controls.
- Code: `a_val`.
- Rule: brief 3.6 (control_sets.json 19 lists, the 5 line controls), A2, D2, A5 ("novel").
- Disposition: OPTION-OFF - control sets and line controls only with --with-suite-lists, in xref files; drug_moa is
  a label test (xref); direction controls go. Area: reference-xref.

### LOOKUPS-EXPLORER-95 — C2 — tahoemap/explorer.py:1383-1420
- Summary: unmapped files are named in a warning, the first 20 only.
- Code: `a_files` warning with the first 20 names.
- Rule: A4.
- Disposition: FIX - "20 of N unmapped files" and the full list in d/files.js. Area: surfaces.

## explorer.py - steps B to F

### LOOKUPS-EXPLORER-96 — C5 — tahoemap/explorer.py:1422-1507, 2090-2100
- Summary: each gene file stores lfc (plate drug-well median reference) and lvd (vehicle-referenced) side by side.
- Code: `LVD = lfc_vs_dmso(S)`; `(np.asarray(lfc[:, :S.gK], dtype=np.float32) + off).astype(np.float32)`.
- Rule: D1 (twin present), D4 (vehicle found by its 'DMSO' prefix, with an option to name it: core).
- Disposition: KEEP - the column is renamed with the vehicle rule (lfc_vs_vehicle) when core lands D4. Area: core.

### LOOKUPS-EXPLORER-97 — C9 — tahoemap/explorer.py:1422-1507
- Summary: step B opens memory maps of W1, W2, Z, counts, posunc, poseff, plate_base and never closes them.
- Code: `np.load(os.path.join(fx, ...), mmap_mode="r")` without a close.
- Rule: brief Windows rule (memory maps closed before a rename or delete).
- Disposition: FIX - open inside a helper that deletes the maps (`del arr._mmap` / close) before swap and before the
  stamp; TEST on Windows. Area: surfaces.

### LOOKUPS-EXPLORER-98 — C2 — tahoemap/explorer.py:1480-1500
- Summary: the check compares lines_up / lines_down texts, which name at most 12 lines.
- Code: lines_up / lines_down checked against tables (MAX_LINES_LISTED).
- Rule: A4 (a text list capped upstream).
- Disposition: UNCAP - tables writes the counts and the full line lists (or a k of N text); the check follows.
  Area: tables.

### LOOKUPS-EXPLORER-99 — C9 — tahoemap/explorer.py:1510-1520
- Summary: step C loads DD_lfc, DD_z, DD_qup, DD_qdn (and DD_poseff) whole as D x C float32.
- Code: `def full(name): return np.array(np.load(os.path.join(fx, f"{name}.npy"), mmap_mode="r"), dtype=np.float32)`.
- Rule: brief hazards (memory): 4 x 1,132 x 62,713 x 4 B = 1.14 GB, plus DD_poseff 0.28 GB and flag strings per 64
  drug-doses, on a 15 GB machine.
- Disposition: TEST at real width; FIX by blocks of genes if the peak passes the budget. Area: surfaces.

### LOOKUPS-EXPLORER-100 — C9 — tahoemap/explorer.py:1597-1602
- Summary: d/pooledr.js stores pooled z x 100 as int16, clipped at +-327.67, NaN = -32768.
- Code: `zq = np.clip(np.rint(self.Zp[:, :gK].T * 100.0), -32767, 32767)`.
- Rule: A4 (a value capped without a count); the site's "every value is exact" text; size: G x D int16 = 142 MB at
  real width, above FILE_MAX_MB 95 unless moved.
- Disposition: FIX - record the number of saturated values in meta and name the helper as rounded; the size guard
  moves or splits it. Area: surfaces.

### LOOKUPS-EXPLORER-101 — C4 — tahoemap/explorer.py:1617-1643
- Summary: d/flags.js stores a 'clean' bit per flag string beside the art / cav / ccc tokens.
- Code: `tab = pd.DataFrame({"s": ..., "clean": self.flag_clean, "art": ..., "cav": ..., "ccc": ..., "n": n})`.
- Rule: A3; CORE-03 (clean, a flag-derived verdict, is dropped).
- Disposition: DELETE the clean bit; tokens stay. Area: tables (clean), surfaces (flags.js).

### LOOKUPS-EXPLORER-102 — C9 — tahoemap/explorer.py:1627-1631
- Summary: flag tokens without words are recorded as a warning, and the pages say "(no words recorded)".
- Code: `self.warnings.append("flag tokens without plain words in explorer.FLAG_WORDS: ..."`.
- Rule: C9 (not silent).
- Disposition: KEEP (the check moves to the contract's flag dictionary). Area: contract.

### LOOKUPS-EXPLORER-103 — C9 — tahoemap/explorer.py:1644-1706
- Summary: step D checks the stored values bit for bit against tables/drug_effects.
- Code: `d_verify`; `bad["clean"] = int((self.flag_clean[...] != de["clean"]...).sum())`.
- Rule: TEST pattern (two writers agree).
- Disposition: KEEP (the clean comparison goes with item 101). Area: surfaces.

### LOOKUPS-EXPLORER-104 — C7 — tahoemap/explorer.py:1766-1798
- Summary: gene buckets bundle annotations, gene sets, STRING, novel members / edges and direction rows with the
  numbers.
- Code: `bucket_sources`: ann, sets, string, rel, relb, node, gedge, dir, dgrp, dtest, nmem, nedge.
- Rule: A2 (xref after the numbers, through xref_registry), D2.
- Disposition: XREF - numeric parts (rel, relb, node, gedge) stay in g/; ann, sets, string, nmem, nedge go to xref
  files; dir, dgrp, dtest go (D2). Area: surfaces.

### LOOKUPS-EXPLORER-105 — C4 — tahoemap/explorer.py:2103-2117
- Summary: the explorer computes neighbour-well flags for the summed module columns itself.
- Code: `nbm = TB.nb_gene_mask(np.asarray(z), partners) if partners else ...`; `rise = np.asarray(lfc) > 0`.
- Rule: A3 / contract (flags are made once, by tables).
- Disposition: FIX - tables writes the module-token flags; the explorer reads them. Area: tables.

### LOOKUPS-EXPLORER-106 — C3 — tahoemap/explorer.py:1866-1903
- Summary: line pages list genotype groups matched to the line by cell name text.
- Code: `e_lines`: altered / intact sides by cell_name string.
- Rule: D2, A6 (a join by a name string).
- Disposition: XREF - the genotype table of validate-genotype, joined by line id. Area: validate-genotype.

### LOOKUPS-EXPLORER-107 — C7 — tahoemap/explorer.py:1966-2061
- Summary: drug files join annotations, mechanisms, classes, drug targets and drug_moa by drug and compound names.
- Code: `e_drugs`: ann / mech / cls by drug name; `drug_target_index` by compound names; drug_moa by moa_fine.
- Rule: A2, A6, D2, brief 3.6.
- Disposition: XREF - the drug file holds drug_effects rows and numeric drug-dose columns; annotations in xref files
  through xref_registry; classes only with --with-suite-lists. Area: surfaces.

### LOOKUPS-EXPLORER-108 — C9 — tahoemap/explorer.py:2090-2100
- Summary: lfc_vs_dmso silences RuntimeWarning while computing the vehicle offsets.
- Code: `with warnings.catch_warnings(): warnings.simplefilter("ignore", RuntimeWarning)`.
- Rule: C9.
- Disposition: FIX - count drug-doses with no vehicle offset (NaN) and record it in the stamp. Area: surfaces.

### LOOKUPS-EXPLORER-109 — C9 — tahoemap/explorer.py:2119-2142
- Summary: the drug-target index imports a private name of direction_view.
- Code: `from .direction_view import _drug_keys` (2123, 2137).
- Rule: brief 3.5 (direction_view is replaced).
- Disposition: FIX - the drug-name keys move to xref_registry (public), and both callers import them there.
  Area: reference-xref.

### LOOKUPS-EXPLORER-110 — C1 — tahoemap/explorer.py:2144-2160
- Summary: `_drug_direction_reference` copies direction rows for drugs, swallowing any error.
- Code: `except Exception as e:  # noqa: BLE001  (an output without direction, or an older one: nothing to compare)`.
- Rule: D2; C9.
- Disposition: DELETE. Area: comparisons.

### LOOKUPS-EXPLORER-111 — C6 — tahoemap/explorer.py:2161-2175
- Summary: control-set rows naming a drug are found by text prefix.
- Code: `control_set_rows(lists, name, doses)`.
- Rule: brief 3.6 (control_sets.json), A6.
- Disposition: OPTION-OFF. Area: reference-xref.

### LOOKUPS-EXPLORER-112 — C9 — tahoemap/explorer.py:2176-2213
- Summary: app.js is joined from js/*.js in name order; a missing app gives a page that says so.
- Code: `write_app`, MISSING_APP_HTML.
- Rule: C9 (not silent).
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-113 — C9 — tahoemap/explorer.py:2214-2230
- Summary: step F reads genes x 128 x L float16 blocks of lfc and z: 1.6 GB at real width, not the 430 MB stated.
- Code: `bl, bz = np.asarray(DL[:, d0:d1, :]), np.asarray(DZ[:, d0:d1, :])` (docstring: "about 430 MB of memory on the
  real data"); the tensor maps DL, DZ are not closed.
- Rule: brief hazards (memory: 62,713 x 128 x 50 x 2 B x 2 = 1.6 GB; a strided read over every gene per block),
  Windows rule (maps closed).
- Disposition: FIX - a block size from the memory budget, the docstring at real width, the maps closed; TEST at
  real width. Area: surfaces.

## explorer.py - texts and constants for the pages

### LOOKUPS-EXPLORER-114 — C9 — tahoemap/explorer.py:2231-2237
- Summary: CITATION is written twice (explorer.CITATION and export.CITE).
- Code: `CITATION = {...}`; export.py:663-686 CITE with an `except Exception` fallback.
- Rule: contract (one source).
- Disposition: SCHEMA - one citation record in the contract. Area: contract.

### LOOKUPS-EXPLORER-115 — C5 — tahoemap/explorer.py:2238-2240
- Summary: the baseline note says fold changes are corrected for composition shift and well position.
- Code: `"... corrected for library-size (composition) shift and well position. The DMSO offset per plate is on the
  gene's Baseline tab."`.
- Rule: D1 (keep corrections and save the uncorrected twin).
- Disposition: TWIN - the pages show the uncorrected values core saves (lfc before the composition shift, W1 before
  position) beside the corrected ones, and the note names both. Area: core.

### LOOKUPS-EXPLORER-116 — C1 — tahoemap/explorer.py:2246-2280
- Summary: relation column docs use "go up and down together", "how exceptional", "without any regulation", "every
  reason to doubt"; thresholds are repeated as text.
- Code: `_REL_DOCS` (copied again in 80_gene.js:12-39).
- Rule: A5; contract (50 kb, 20 kb, 8x, 300, 400 duplicated).
- Disposition: NUMBERS-ONLY - relations' own column docs (formula and constants from the record). Area: space.

### LOOKUPS-EXPLORER-117 — C1 — tahoemap/explorer.py:2282-2397
- Summary: EXTRA_DOCS use "real opposite arm", "global toxicity or shutdown", "technically untrustworthy", "vector may
  be weak", "aliases tentative".
- Code: `EXTRA_DOCS = {...}`.
- Rule: A5.
- Disposition: NUMBERS-ONLY - definitions by formula; each stage owns its column docs. Area: surfaces.

### LOOKUPS-EXPLORER-118 — C6 — tahoemap/explorer.py:2398-2445
- Summary: drug annotation docs describe drug_classes.json effects (trap, DNA, translation, poison) and inhibits /
  activates.
- Code: `EXTRA_DOCS.update({...})` for mechanism_classes, annotation_status, drug_classes.
- Rule: brief 3.6.
- Disposition: OPTION-OFF - the docs ship with the option. Area: reference-xref.

### LOOKUPS-EXPLORER-119 — C5 — tahoemap/explorer.py:2446-2478
- Summary: well docs state the plate scale factor max(1, raw) and the subtracted composition shift.
- Code: `_SAMPLE` docs: plate_scale factor = max(1, raw); "composition shift subtracted".
- Rule: D1.
- Disposition: TWIN - core saves the raw factor and the unshifted values; the docs name both. Area: core.

### LOOKUPS-EXPLORER-120 — C9 — tahoemap/explorer.py:2502-2545
- Summary: column docs import validate, direction, embed, graph and relations inside try/except.
- Code: `except Exception as e:  # noqa: BLE001  (the docs are optional; the pages say a column has no description)`.
- Rule: brief 3.5 (direction goes); C9 (an import error turns into missing docs; step G then stops on undocumented
  columns, so the stage is not silent).
- Disposition: FIX - import comparisons for its docs; keep the stop. Area: surfaces.

### LOOKUPS-EXPLORER-121 — C7 — tahoemap/explorer.py:2547-2582
- Summary: `_drivers` parses driver alteration texts for the line pages.
- Code: `def _drivers(ln):`.
- Rule: A2, D2.
- Disposition: XREF - validate-genotype's table. Area: validate-genotype.

### LOOKUPS-EXPLORER-122 — C9 — tahoemap/explorer.py:2655-2667
- Summary: d/core.js meta carries the run constants; the pages also keep fallbacks of their own.
- Code: constants Q_CUT, LFC_MIN, KEEP_Z, LINE_Z, STRONG_LFC, line_z_threshold, min_cells, DEPLETE_Z,
  ABUNDANCE_UNTRUSTED, ARTIFACT_FLAGS, MIN_LINES, MIN_SIG_BETA, REPRO_*, REL_TOP, NB_FLAG, CAVEAT_FLAGS, Q_ZERO.
- Rule: contract.
- Disposition: SCHEMA - the meta record is generated from the contract's constants; the pages stop with a message
  when a constant is missing instead of using a JS fallback (item 154). Area: contract.

### LOOKUPS-EXPLORER-123 — C9 — tahoemap/explorer.py:2704-3115
- Summary: step G checks row counts per source (R1), documented columns, file and folder limits, and stops.
- Code: `g_guard`, `g_limits`, `table_diff`, `Expect`, `step_g`.
- Rule: A4 (every source row reaches a file).
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-124 — C9 — tahoemap/explorer.py:3116-3137
- Summary: the self-check decodes every 97th data file and every top-level web file.
- Code: `SELF_CHECK_EVERY = 97`; `g_selfcheck`.
- Rule: TEST.
- Disposition: KEEP (a full decode runs in the tests on the small fixture). Area: surfaces.

### LOOKUPS-EXPLORER-125 — C9 — tahoemap/explorer.py:3138-3158
- Summary: the swap goes through explorer.old and moves the old folder back on failure.
- Code: `replace_file(final, old)`; `replace_file(tmp, final)`; on failure `replace_file(old, final)`.
- Rule: brief Windows rules.
- Disposition: KEEP (needs item 97 for the maps). Area: surfaces.

### LOOKUPS-EXPLORER-126 — C9 — tahoemap/explorer.py:3159-3166
- Summary: at G = 62,713 the estimate is about 19.5 GB (34 GB with data_dd), far above what the publishing plan
  assumes.
- Code: `per_col = 0.75 * S.D * S.L * 4 + S.W * 17 + S.D * 4 + S.P * S.L * 4`;
  `est = 1.34 * (S.C * per_col + S.D * S.C * 25 + 2e8)`.
- Rule: brief real size (62,713 tokens, D5); export's PUBLISH.md promises a data repository (GitHub recommends < 5 GB).
- Disposition: FIX - the stage and PUBLISH.md state the data volume at real width and a publishing route that fits
  (split repositories or release assets); TEST the estimate against a real build. Area: harness-docs.

### LOOKUPS-EXPLORER-127 — C9 — tahoemap/explorer.py:3176-3177
- Summary: the whole stage runs with all numpy floating warnings and RuntimeWarnings suppressed.
- Code: `with warnings.catch_warnings(), np.errstate(all="ignore"): warnings.simplefilter("ignore", RuntimeWarning)`.
- Rule: C9.
- Disposition: FIX - local errstate where NaN is expected; counts of invalid values per step in the stamp.
  Area: surfaces.

## explorer_app - shared modules (00_util, 10_tsf, 20_load, 30_table, 40_heat, 50_plot)

### LOOKUPS-EXPLORER-128 — C9 — tahoemap/explorer_app/js/00_util.js:136-155
- Summary: a q stored as 0 shows as "< 1e-45" in tables and "0 (< 1e-45)" in drawers and records.
- Code: `TM.Q_ZERO = '< 1e-45'`; `TM.Q_ZERO_EXACT = '0 (< 1e-45)'`; used at 30_table.js:179, 459, 633 and
  80_gene.js:2290.
- Rule: brief section 4 lesson (q underflow, log10_q beside q), A4.
- Disposition: FIX - the pages show q from log10_q (CORE-06, tables' log10_q columns) and keep the stored q in the
  drawer and the CSV. Area: surfaces.

### LOOKUPS-EXPLORER-129 — C7 — tahoemap/explorer_app/js/00_util.js:156-161
- Summary: TP53 status is written "not recorded (presumed wild type)" on every page that shows it.
- Code: `TM.tp53Text = function (s) { return s === 'not recorded' ? 'not recorded (presumed wild type)' : (s || ''); }`.
- Rule: A5, D2, A2.
- Disposition: XREF - the recorded value only ("no TP53 alteration recorded"), from validate-genotype's xref table.
  Area: validate-genotype.

### LOOKUPS-EXPLORER-130 — C9 — tahoemap/explorer_app/js/00_util.js:107-135
- Summary: numbers are shown exactly by default; "short numbers" is opt-in and announced; fold = 2^lfc is computed.
- Code: `TM.fmt.num`: `if (TM.state.short) return TM.fmt.short(x); return TM.csv.num(x, kind || 'f64');`;
  index.html:21-23 the toggle.
- Rule: A4 (values shown as stored).
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-131 — C9 — tahoemap/explorer_app/js/00_util.js:212-278
- Summary: script errors and failed steps fill an error banner with diagnostics; no blank page.
- Code: `window.addEventListener('error', ...)`, `TM.banner`, `TM.errorBox`.
- Rule: C9 (failures visible).
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-132 — C9 — tahoemap/explorer_app/js/10_tsf.js:1-150
- Summary: the TSF1 decoder un-shuffles bytes, decodes float16 by table and keeps the raw bits for exact text.
- Code: `if (u[0] !== 84 || u[1] !== 83 || u[2] !== 70 || u[3] !== 49) throw new Error('not a TSF1 data file');`.
- Rule: A4 (values as stored).
- Disposition: KEEP (the format is a dependency; see Dependencies). Area: surfaces.

### LOOKUPS-EXPLORER-133 — C9 — tahoemap/explorer_app/js/20_load.js:7, 83-99
- Summary: the browser cache holds up to 300 MiB of decoded files; pinned files are never evicted.
- Code: `CACHE_MAX = 300 * 1048576`; `if (pinned[k.value] || k.value === key) continue;`.
- Rule: brief hazards (memory): at G = 62,713 a page can hold the 142 MB pooled-r helper, per-line files and the
  decode copies (blob() copies each buffer).
- Disposition: TEST - a browser test at real width records the peak; the budget is stated in docs/explorer-data.md.
  Area: surfaces.

### LOOKUPS-EXPLORER-134 — C9 — tahoemap/explorer_app/js/20_load.js:148-159, 196-212
- Summary: a failed d/hosts.js is only logged; the page then says no online copy is listed.
- Code: `TM.log('hosts.js: ' + e.message); hosts = {data: [], ..., error: e.message};` and the reason "no folder
  ../data/ next to this page and no online copy is listed in d/hosts.js".
- Rule: C9 (the real cause is hidden).
- Disposition: FIX - the unreachable reason includes hosts.error. Area: surfaces.

### LOOKUPS-EXPLORER-135 — C9 — tahoemap/explorer_app/js/20_load.js:73-82, 196-235
- Summary: every data file and probe is checked against the page's run id.
- Code: `if (run && sh.run !== run) { ... 'the data were re-published; reload' ...}`.
- Rule: C9.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-136 — C9 — tahoemap/explorer_app/js/20_load.js:135-145
- Summary: a moved part that fails to load is kept in sh.missingParts; only the module-score part has an error box.
- Code: `}, function (e) { sh.missingParts[part] = e; });`; boxes at 80_gene.js:1524, 83_line.js:403, 84_misc.js:155.
- Rule: C9.
- Disposition: TEST - every part in MOVES has a visible error box when missing (a browser test with the part
  deleted). Area: surfaces.

### LOOKUPS-EXPLORER-137 — C8 — tahoemap/explorer_app/js/30_table.js:118-151, 359-364
- Summary: table sorts keep ties in source order; the note says so, but tied rows are not marked and the source
  order can follow names.
- Code: `return a - b;` as the last key; `'; empty values last; ties keep the source order'`.
- Rule: C8 (unmarked ties), A6 (label-free orders).
- Disposition: FIX - a rank column with tie groups (same rank for equal keys); every source table in a label-free
  row order (index, not name). Area: surfaces.

### LOOKUPS-EXPLORER-138 — C2 — tahoemap/explorer_app/js/30_table.js:2-8, 386-451, 499-525
- Summary: filters are off until chosen, a banner states "k of N" hidden, hidden columns are counted, CSV of all rows.
- Code: `'Showing ' + TM.fmt.int(k) + ' of ' + TM.fmt.int(n) + '; ' + ... + ' hidden by: '`.
- Rule: A4.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-139 — C4 — tahoemap/explorer_app/js/30_table.js:666-706
- Summary: flags are shown as tokens: artifact red with the alert sign, cell-cycle amber, others grey; flagged rows
  tinted; a red bar over flagged heatmap columns.
- Code: `TM.flagWordsList`; `TM.hasArt`; 70_route.js:115-127 `flagNode`; 40_heat.js:158-160; app.css:157-158, 199-201.
- Rule: A3 (flags inert: shown, never ordering, filtering or changing values).
- Disposition: KEEP (markers only); the words come from the contract dictionary (item 78). Area: surfaces.

### LOOKUPS-EXPLORER-140 — C1 — tahoemap/explorer_app/js/40_heat.js:117-119
- Summary: the heatmap legend reads "grey = no change".
- Code: `': blue = lower, grey = no change, red = ' + 'higher; values beyond ±' + clip + ...`.
- Rule: A5 (a near-zero value is not "no change").
- Disposition: NUMBERS-ONLY - "grey = 0". Area: surfaces.

### LOOKUPS-EXPLORER-141 — C9 — tahoemap/explorer_app/js/40_heat.js:69-72, 132-139
- Summary: a heatmap is one canvas C x zoom pixels wide; the per-line heatmap of every gene is 62,713 px wide at real
  width, over the 32,767 px canvas limit of Chrome and Firefox.
- Code: `var zoom = o.zoom || Math.max(1, Math.min(4, Math.floor(avail / Math.max(1, C))))`; `canvas.width = W;`;
  82_dd.js:690-701 `TM.heat({rows: L, cols: G, ...})`.
- Rule: brief hazards (silent failure: the canvas stays blank or throws).
- Disposition: FIX - tile the canvas in strips of at most 16,384 px; TEST at G = 62,713. Area: surfaces.

### LOOKUPS-EXPLORER-142 — C9 — tahoemap/explorer_app/js/50_plot.js:95-97
- Summary: scatter axes use Math.min.apply / Math.max.apply over every point.
- Code: `function ext(a) { var lo = Math.min.apply(null, a), hi = Math.max.apply(null, a); ... }`.
- Rule: brief hazards: 62,713 arguments in one call are near the argument limit of some engines (65,536).
- Disposition: FIX - a loop. Area: surfaces.

## explorer_app - search and routing (60_search, 70_route)

### LOOKUPS-EXPLORER-143 — C1 — tahoemap/explorer_app/js/60_search.js:1-2, 13-15, 32, 86-88
- Summary: direction comparison groups are a search type.
- Code: `TYPE_LABEL = {..., group: 'Direction comparison groups', ...}`; `group: [['group_id', 'id'], ['gene', 'id'],
  ['description', 'word']]`.
- Rule: D2.
- Disposition: DELETE (the comparisons xref table may be searched by gene in its own view). Area: surfaces.

### LOOKUPS-EXPLORER-144 — C7 — tahoemap/explorer_app/js/60_search.js:19-32, 63-88
- Summary: search covers mechanism classes, ChEMBL fields, drivers, a TP53 phrase and module labels, and shows
  "⚠ annotations disagree" under drugs.
- Code: drug fields `['mechanism_classes', 'word']`, `['chembl_mechanisms', 'word']`; line fields `['drivers', 'word']`,
  `['TP53', 'phrase']`; `(r.annotation_alert ? ' · ⚠ annotations disagree' : '')`.
- Rule: A2, brief 3.6, A5.
- Disposition: XREF - search may find entities by xref text (navigation) when the xref files are loaded; subtitles
  show recorded values without alert signs; classes only with --with-suite-lists. Area: surfaces.

### LOOKUPS-EXPLORER-145 — C2 — tahoemap/explorer_app/js/60_search.js:372, 426
- Summary: tokens under the 2 CPM cut are said to be "never measured well enough to test" and "Nothing was removed".
- Code: "below the 2-CPM detection cut: no effects measured"; "Nothing was removed: it was never measured well enough
  to test"; 70_route.js:274 the same on the home page.
- Rule: D5 (the 2 CPM filter removes the token from every layer, CORE-58), A5.
- Disposition: FLAG - with every token a column the below list goes; until then the text says "removed by the 2 CPM
  filter of the atlas". Area: core.

### LOOKUPS-EXPLORER-146 — C2 — tahoemap/explorer_app/js/60_search.js:343
- Summary: the dropdown shows 5 per group with "k of N shown - all N on the results page".
- Code: dropdown group footer "k of N shown — all N on the results page".
- Rule: A4.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-147 — C3 — tahoemap/explorer_app/js/60_search.js:102-136, 269-290
- Summary: matches rank by tier, then name length, then name; suggestions by Levenshtein distance <= 2.
- Code: `return a.tier - b.tier || a.e.name.length - b.e.name.length || (a.e.name < b.e.name ? -1 : ...)`.
- Rule: A6 applies to analysis orders; a name search is ordered by the name it matches.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-148 — C9 — tahoemap/explorer_app/js/70_route.js:54-58
- Summary: the line index keys lines by lower-case name, id and DepMap id; a later line with the same key overwrites
  an earlier one silently.
- Code: `D.line.depmap[l]].forEach(function (x) { if (x) D.lineIdx.set(String(x).toLowerCase(), l); });`
- Rule: C9.
- Disposition: FIX - detect duplicate keys at build time (explorer.py stops) and in the page (banner). Area:
  surfaces.

### LOOKUPS-EXPLORER-149 — C1 — tahoemap/explorer_app/js/70_route.js:257-259
- Summary: the pages claim "Nothing is hidden", "a flag never removes a row", "Nothing is averaged or dropped",
  "Nothing is capped or filtered: every list holds every row".
- Code: 70_route.js:257-259; 80_gene.js:342, 836-839; 84_misc.js:947-950, 958-960, 966-969 ("Each gene's 100
  strongest partners are stored").
- Rule: A4 (the claims are false while the upstream caps and masks stand: drug_effects storage cut, 100 partners, 50
  nearest, per-line masks, the 2 CPM filter).
- Disposition: FIX - the About page lists what is complete and every remaining cap as "k of N" with its source;
  the claims are generated from the stamp's counts. Area: harness-docs.

### LOOKUPS-EXPLORER-150 — C1 — tahoemap/explorer_app/js/70_route.js:283-287
- Summary: the home page says "Flags say why a value may be an artifact" and "probable directions come from
  mutations, natural knockouts, drug targets".
- Code: home text 283-287.
- Rule: A5, D2.
- Disposition: NUMBERS-ONLY - flags described as tokens with numeric rules; the direction sentence goes. Area:
  surfaces.

### LOOKUPS-EXPLORER-151 — C1 — tahoemap/explorer_app/js/70_route.js:298-299, 321
- Summary: home and browse link "Direction groups", "Probable-direction arrows" and direction/README.md.
- Code: 70_route.js:298-299, 321; 84_misc.js:714-715 BROWSE; 84_misc.js:1030-1041 documents and RESULT_DIRS
  'direction'.
- Rule: D2.
- Disposition: DELETE; the comparisons view gets one link. Area: surfaces.

### LOOKUPS-EXPLORER-152 — C9 — tahoemap/explorer_app/js/70_route.js:157-160, 318
- Summary: pages link each entity to its vault note (numeric dossier) on the results branch.
- Code: `vaultUrl` (blob/results); links at 80_gene.js:203, 1847, 81_drug.js:306, 505, 82_dd.js:117, 83_line.js:91,
  141, 84_misc.js:89.
- Rule: D3 (the numeric dossiers stay; the prose and review layer go).
- Disposition: KEEP - TEST that every link names a note listed in .tahoemap-paths.json. Area: surfaces.

### LOOKUPS-EXPLORER-153 — C6 — tahoemap/explorer_app/js/70_route.js:271
- Summary: pages present "3 summed modules: S phase, G2/M and proteasome" as fixed lists.
- Code: 70_route.js:271; 81_drug.js:16-33 ("Cell cycle and proteasome (the 3 summed modules)"), 692, 711;
  84_misc.js:44 `ATLAS = S_PHASE, G2M_PHASE, PROTEASOME`, 203-240 "the sum of the counts of a fixed list of
  proteasome / S-phase / G2/M genes".
- Rule: brief 3.6 (the proteasome rule).
- Disposition: OPTION-OFF - the module list comes from core meta; the proteasome module only with
  --with-suite-lists (item 90). Area: surfaces.

## explorer_app - gene page (80_gene.js)

### LOOKUPS-EXPLORER-154 — C9 — tahoemap/explorer_app/js/80_gene.js:9
- Summary: the pages hold their own copies or fallbacks of run constants.
- Code: 80_gene.js:9 REPRO_MIN 0.2, REPRO_FDR 0.10, ONE_HALF 0.5; 488 z clip 8; 2397-2498 MIN_LINES 5 ("= 5");
  81_drug.js:731-739 MIN_SIG_BETA 20, 934-966 min_active 10; 84_misc.js:320 `PAIR_MIN_N = 5, PAIR_Z = 2`.
- Rule: contract (one source; a page must not show a rule the run did not use).
- Disposition: SCHEMA - every constant from d/core.js meta (item 122); a missing constant gives an error box.
  Area: contract.

### LOOKUPS-EXPLORER-155 — C1 — tahoemap/explorer_app/js/80_gene.js:12-39
- Summary: REL_DOCS is a second copy of explorer._REL_DOCS with its words ("go up and down together", "every reason to
  doubt", "novel_candidate").
- Code: `REL_DOCS = {...}` (fallback at 1084).
- Rule: A5; contract.
- Disposition: DELETE the copy; the page reads column_docs from d/core.js (item 116 rewrites them). Area: surfaces.

### LOOKUPS-EXPLORER-156 — C9 — tahoemap/explorer_app/js/80_gene.js:84-85
- Summary: call and notable are recomputed in the page from q, lfc and z.
- Code: call = `q < Q_CUT && lfc >= LFC_MIN` (and the mirror); notable = `|z| >= KEEP_Z || q < Q_CUT`.
- Rule: contract (one implementation).
- Disposition: TEST - the page's values equal the stored call columns on the fixture; or read the stored column.
  Area: surfaces.

### LOOKUPS-EXPLORER-157 — C3 — tahoemap/explorer_app/js/80_gene.js:180-197, 636, 1181
- Summary: noise-class RNAs are "not in the vector space", "kept out of the space on purpose".
- Code: "noise-class RNA ... not in the vector space"; "kept out of the space on purpose"; "⚠ in the vector space
  only through flagged drug-doses".
- Rule: D5, A6 (a symbol pattern decides presence); SPACE-10.
- Disposition: LABEL-FREE - the space keeps every token; the page shows the noise pattern as an xref column and
  evidence_flagged_only as a flag. Area: space.

### LOOKUPS-EXPLORER-158 — C1 — tahoemap/explorer_app/js/80_gene.js:221-231, 664-702
- Summary: the gene overview counts arrows and shows a card "What probably acts on it, and what it acts on".
- Code: card title; grades; "a probable direction ... not proof".
- Rule: D2, A5.
- Disposition: DELETE. Area: surfaces.

### LOOKUPS-EXPLORER-159 — C1 — tahoemap/explorer_app/js/80_gene.js:1538-1590
- Summary: about 45 regular expressions turn direction alerts into short verdicts; GRADE_SHORT "A strong / B read
  its alerts / C a glimpse".
- Code: SHORT entries "a lead", "tissue can mimic it", "off-target possible", "direction unclear", "lower baseline
  (lost expression?)".
- Rule: A5, D2.
- Disposition: DELETE. Area: surfaces.

### LOOKUPS-EXPLORER-160 — C3 — tahoemap/explorer_app/js/80_gene.js:1603-1836, 2359-2388
- Summary: the Direction tab table sorts by grade then q and offers a q < 0.05 filter; tests text and group links.
- Code: `dirTable` default sort grade then q; filters kind / grade / with or without alert / q < 0.05;
  `testsText` "arrow passed q < 0.10"; `dirGroupHrefs`.
- Rule: D2.
- Disposition: DELETE - replaced by a numbers-only comparisons view. Area: surfaces.

### LOOKUPS-EXPLORER-161 — C1 — tahoemap/explorer_app/js/80_gene.js:272-295, 488
- Summary: the predicted z from the space is shown with "Far from the observed z: the space does not capture this
  response".
- Code: predicted z = row_mean + row_scale x (gvec . ddvec); 82_dd.js:248-255, 306-327 (x vector_norm).
- Rule: A5; contract (the z clip fallback 8).
- Disposition: NUMBERS-ONLY - show predicted, observed and their difference. Area: surfaces.

### LOOKUPS-EXPLORER-162 — C1 — tahoemap/explorer_app/js/80_gene.js:317-327
- Summary: lvd is labelled "vs DMSO (rough)" and "A sign check, not a second estimate"; the plate offset "rough
  DMSO-referenced value".
- Code: 80_gene.js:317-327, 1918-1940; 81_drug.js:511-590 (lvd column).
- Rule: A5, D4.
- Disposition: NUMBERS-ONLY - "lfc_vs_vehicle = lfc + mean plate offset of the vehicle wells". Area: surfaces.

### LOOKUPS-EXPLORER-163 — C2 — tahoemap/explorer_app/js/80_gene.js:377-381
- Summary: the storage cut of drug_effects (|z| >= KEEP_Z or q < Q) is shown per row; without the per-gene file the
  pages fall back to those rows with a banner.
- Code: in_drug_effects column; 81_drug.js:756-777 and 82_dd.js:409-429 fallback banners.
- Rule: A4; TABLES-05.
- Disposition: KEEP (stated); the cut itself goes upstream (UNCAP in tables). Area: tables.

### LOOKUPS-EXPLORER-164 — C5 — tahoemap/explorer_app/js/80_gene.js:382
- Summary: the removed position effect is shown per drug-dose, but not the composition shift.
- Code: poseff "Position effect removed"; 82_dd.js:361-366 "position effect that was removed".
- Rule: D1.
- Disposition: TWIN - core saves the composition shift (or the lfc before it) per drug-dose; the page shows it beside
  poseff. Area: core.

### LOOKUPS-EXPLORER-165 — C7 — tahoemap/explorer_app/js/80_gene.js:391-410
- Summary: the gene x drug table carries Tahoe MoA, "⚠ ChEMBL disagrees", ChEMBL mechanisms, the alert and targets.
- Code: columns moa (Tahoe), chembl_mechanisms, annotation_alert, targets.
- Rule: A2, A5.
- Disposition: XREF - a separate xref block or tab, after the numbers, loaded from xref files. Area: surfaces.

### LOOKUPS-EXPLORER-166 — C6 — tahoemap/explorer_app/js/80_gene.js:445-470
- Summary: a filter "Mechanism class (ChEMBL, WHO ATC or a cited constant)" selects drug rows by class.
- Code: filter mclass.
- Rule: brief 3.6.
- Disposition: OPTION-OFF. Area: surfaces.

### LOOKUPS-EXPLORER-167 — C2 — tahoemap/explorer_app/js/80_gene.js:779-798
- Summary: per-line values are empty where the line "does not truly express the gene ... reads only ambient RNA",
  where no used well has min_cells cells, or below 2 expected counts.
- Code: `missingTexts()`: 'the line does not truly express the gene (its level is below 25% of the median line's, or
  of the gene's pooled level: it reads only the wells' ambient RNA)', ...; 585-588, 709, 1043-1081, 2150-2212.
- Rule: D5 (values kept, flagged), A5; CORE-109, TABLES-60.
- Disposition: FLAG - the tensor writes the values; the page shows them with the flag tokens, in numbers ("line CPM
  < 0.25 x pooled CPM", "cells < 30", "expected counts < 2"). Area: core.

### LOOKUPS-EXPLORER-168 — C2 — tahoemap/explorer_app/js/80_gene.js:560-567, 610
- Summary: overview lists of the top 10 rises / falls and the top 6 per-line responses state "k of N" with a link.
- Code: `TM.seeAll(k, n, href, what)`.
- Rule: A4.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-169 — C2 — tahoemap/explorer_app/js/80_gene.js:644, 1164, 1233, 1266, 1460
- Summary: the 100 stored partners are labelled as such, and the full ranked lists are computed in the page.
- Code: "stored partners (the strongest by |cos|)"; "Three complete ranked lists".
- Rule: A4.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-170 — C7 — tahoemap/explorer_app/js/80_gene.js:758, 1276-1289, 1435-1480
- Summary: correlation tables mix numbers with known / novel candidate, lineage_pair, read_sharing, alert, STRING
  (>= 400), shared pathways and gene sets, graph edges, novel members and edges.
- Code: partners columns; "the pair can reflect the lines, not the drugs"; tables STRING, gene sets, novel_members,
  novel_edges.
- Rule: A2, A5.
- Disposition: XREF - numeric columns (cos, halves, fdr, z_gene, distance) in the correlation tables; reference
  columns in an xref block after them; no "novel" or reading words. Area: surfaces.

### LOOKUPS-EXPLORER-171 — C7 — tahoemap/explorer_app/js/80_gene.js:766, 1488
- Summary: module labels from validation (label_display, label_alert, weak label) appear in gene and module pages.
- Code: `moduleLabel(m)`; 84_misc.js:67-88 header badges, 119-123, 856-858 "(⚠ read-sharing copies,
  lineage-restricted, Y-chromosome genes)".
- Rule: A2, brief 3.6 (control-set labels).
- Disposition: XREF. Area: surfaces.

### LOOKUPS-EXPLORER-172 — C7 — tahoemap/explorer_app/js/80_gene.js:919-958
- Summary: the gene page computes means for TP53-altered vs "not recorded (presumed wild type)", organ vs others and
  driver-altered vs not.
- Code: group rows (opt-in, default none).
- Rule: D2 (genotype comparisons go to the xref table), A2.
- Disposition: XREF - the comparison values come from validate-genotype's xref table, shown after the numbers.
  Area: validate-genotype.

### LOOKUPS-EXPLORER-173 — C9 — tahoemap/explorer_app/js/80_gene.js:1129-1161
- Summary: the page's robust z of a gene's cosines keeps the gene's own entry as 0 inside the median and MAD; tied
  |cos| ranks fall back to the index without a mark.
- Code: `c0[r] = 0`; MAD floor 1e-6; rank by |cos| with index ties.
- Rule: contract (the page must equal relations' z_gene and fdr for stored pairs); C8.
- Disposition: TEST - equality with relations on the fixture; the same self handling as relations. Area: surfaces.

### LOOKUPS-EXPLORER-174 — C9 — tahoemap/explorer_app/js/80_gene.js:1385-1411
- Summary: the pooled-r helper downloads d/pooledr.js whole (G x D int16, ~142 MB at real width).
- Code: pooled_r helper, `zq` int16, NA -32768, Pearson over n > 2.
- Rule: brief hazards (memory, size).
- Disposition: FIX - per-bucket files of the helper, loaded with the gene bucket; the size shown before loading.
  Area: surfaces.

### LOOKUPS-EXPLORER-175 — C5 — tahoemap/explorer_app/js/80_gene.js:1841
- Summary: the page states every fold change is relative to the plate's drug-well median of the line, not the
  vehicle.
- Code: "Every fold change is relative to the plate's drug-well median of the same line, not to DMSO".
- Rule: D4, D1 (the reference is named).
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-176 — C1 — tahoemap/explorer_app/js/80_gene.js:1856-1876
- Summary: the Baseline tab labels lines "truly expressed" and defines line_scale with words.
- Code: expr_mask (>= 25% of the median line), line_measured "truly expressed"; line_scale 1.4826 MAD (SD when MAD is
  0); 83_line.js:260-285, 336-382 filters and "n lines truly expressing".
- Rule: A5, D5.
- Disposition: NUMBERS-ONLY - the mask by its rule. Area: surfaces.

### LOOKUPS-EXPLORER-177 — C5 — tahoemap/explorer_app/js/80_gene.js:1943, 1995-2056
- Summary: the wells table shows W1 (before the position correction), W2 (corrected), Z and the raw CPM.
- Code: wellsTable columns W1, W2, Z; raw CPM = counts / well_umi x 1e6; slot median "what the position correction
  removes".
- Rule: D1 (twin present per well).
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-178 — C2 — tahoemap/explorer_app/js/80_gene.js:2045-2056, 2397-2498
- Summary: a pooled value is empty when a well has fewer than MIN_LINES lines with min_cells cells that express the
  gene; the page explains it.
- Code: `wellWhy`; `TM.pooled` with the fallback "MIN_LINES = 5".
- Rule: D5 / A4 (a value withheld by a count rule upstream).
- Disposition: FLAG - core writes the pooled value with a flag when the rule fails; the page shows both. Area: core.

### LOOKUPS-EXPLORER-179 — C1 — tahoemap/explorer_app/js/80_gene.js:2201-2203, 2331-2335
- Summary: DD_Az <= DEPLETE_Z is written "depleted"; DD_A "negative = the line lost cells"; DD_beta "1 = a typical
  line".
- Code: "≤ DEPLETE_Z = depleted"; 81_drug.js:813-828; 861-874 "mark depleted"; 83_line.js:79-85.
- Rule: A5.
- Disposition: NUMBERS-ONLY - "DD_Az <= -3". Area: surfaces.

## explorer_app - drug and drug-dose pages (81_drug.js, 82_dd.js)

### LOOKUPS-EXPLORER-180 — C6 — tahoemap/explorer_app/js/81_drug.js:1-6, 417-419, 496-504
- Summary: the drug page lists "the control sets naming it".
- Code: header comment; overview "mechanism class and the control sets that name it"; control gene sets block.
- Rule: brief 3.6.
- Disposition: OPTION-OFF. Area: surfaces.

### LOOKUPS-EXPLORER-181 — C3 — tahoemap/explorer_app/js/81_drug.js:93-115
- Summary: neighbouring-well tiers include "same mechanism", decided by MoA labels upstream.
- Code: tiers artifact (NB_FLAG "like a neighbouring well"), top dose ("alert, not an artifact flag"), same mechanism,
  dose response.
- Rule: A6 (a label decides a tier).
- Disposition: LABEL-FREE - tables' neighbour rule uses numbers only; the MoA match is xref. Area: tables.

### LOOKUPS-EXPLORER-182 — C4 — tahoemap/explorer_app/js/81_drug.js:148-151, 461-467
- Summary: "an active, trustworthy drug-dose: its contexts entered the space"; "best trustworthy dose"; "why this
  drug's vector may be weak".
- Code: edd docs active_context; vector = "best trustworthy dose"; 82_dd.js:1020-1095 "not an active, trustworthy
  drug-dose, so its lines did not enter the space"; 84_misc.js:418-422 activeDD.
- Rule: A3 (flags decide entry into the space), A5; SPACE-45.
- Disposition: TWIN - space keeps every drug-dose's contexts and writes the active-set result as a twin; the pages
  show both and name the rule in numbers. Area: space.

### LOOKUPS-EXPLORER-183 — C7 — tahoemap/explorer_app/js/81_drug.js:188-227, 326-412
- Summary: the drug page shows Tahoe and ChEMBL annotations side by side with "⚠ Tahoe and ChEMBL disagree" and
  "Mechanism classes the rules use".
- Code: `annBadge`; "Classes come from cited code constants, ChEMBL mechanisms and WHO ATC codes
  (tahoemap/data/drug_classes.json)"; 16-33 DD_GROUPS chembl, annotation_alert; 298 classes badge.
- Rule: A2, A5, brief 3.6.
- Disposition: XREF - an xref tab without alert signs; classes only with --with-suite-lists. Area: surfaces.

### LOOKUPS-EXPLORER-184 — C3 — tahoemap/explorer_app/js/81_drug.js:281, 308, 999-1001
- Summary: the drug header names "compound <salt_base>"; outside searches and "same compound" use the salt base.
- Code: header; PubChem / DrugBank links by salt_base; same compound marks.
- Rule: A6, A2.
- Disposition: XREF. Area: surfaces.

### LOOKUPS-EXPLORER-185 — C3 — tahoemap/explorer_app/js/81_drug.js:472-495
- Summary: the drug page asks "Do drugs of the same mechanism class sit together in the vector space?".
- Code: validation/drug_moa per class.
- Rule: A2 (a label test is xref, after the numbers), A5.
- Disposition: XREF - the test's numbers in the xref view, no question wording. Area: reference-xref.

### LOOKUPS-EXPLORER-186 — C2 — tahoemap/explorer_app/js/81_drug.js:638
- Summary: the Simple preset hides the lower doses' columns; the hidden columns are counted.
- Code: Simple column preset.
- Rule: A4.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-187 — C1 — tahoemap/explorer_app/js/81_drug.js:782-785, 821-824
- Summary: drug-doses with an ABUNDANCE_UNTRUSTED flag are "⚠ less trustworthy", the others "trustworthy".
- Code: `untrusted` = dd flags in ABUNDANCE_UNTRUSTED; 83_line.js:240-251 "N deplete; M of these have less
  trustworthy cell counts", filter "trustworthy counts only".
- Rule: A5, A3.
- Disposition: NUMBERS-ONLY - show the flag tokens. Area: surfaces.

### LOOKUPS-EXPLORER-188 — C4 — tahoemap/explorer_app/js/81_drug.js:1006
- Summary: the similar-drug table tints a row as an artifact row when why() is non-empty, which includes a low
  count of significant genes (not a flag).
- Code: rowClass art-row when `why(i)` is non-empty.
- Rule: A3 (the artifact marker is for artifact flags only).
- Disposition: FIX - tint by artifact flags only; n_sig shown as a number. Area: surfaces.

### LOOKUPS-EXPLORER-189 — C1 — tahoemap/explorer_app/js/81_drug.js:984-991, 1017
- Summary: similarity docs read "+1 = the same response, -1 = the opposite", "(mostly noise)", "Read its neighbours
  with that in mind".
- Code: docs of the similar table.
- Rule: A5.
- Disposition: NUMBERS-ONLY - cosine defined. Area: surfaces.

### LOOKUPS-EXPLORER-190 — C1 — tahoemap/explorer_app/js/81_drug.js:1032-1049
- Summary: drug and drug-dose pages have Direction tabs ("which gene's state in a line changes how many of its cells
  survive here").
- Code: 81_drug.js:1032-1049; 82_dd.js:7-10, 841-852, 919-924.
- Rule: D2, A5 (causal wording).
- Disposition: DELETE. Area: surfaces.

### LOOKUPS-EXPLORER-191 — C9 — tahoemap/explorer_app/js/81_drug.js:934-966
- Summary: the pages compute cosines with every drug, drug-dose and line (full lists, not the stored nearest).
- Code: `similar()` (81_drug), cosine with every dd (82_dd.js:1020-1095), `cosRows` (83_line.js:442-451).
- Rule: A4.
- Disposition: KEEP - TEST that the stored nearest equal the top of the page's list. Area: surfaces.

### LOOKUPS-EXPLORER-192 — C9 — tahoemap/explorer_app/js/82_dd.js:168-190
- Summary: the volcano plots -log10 of max(min(q_up, q_dn), 1e-300); a q stored as 0 plots at 300.
- Code: `y = -log10(max(min(q_up, q_dn), 1e-300))`.
- Rule: brief section 4 lesson (q underflow).
- Disposition: FIX - y = -log10_q from the stored log10_q columns. Area: surfaces.

### LOOKUPS-EXPLORER-193 — C2 — tahoemap/explorer_app/js/82_dd.js:482-489
- Summary: failed wells are "not in the wells table: too few cells to use".
- Code: 82_dd.js:482-489; 84_misc.js:637-711 plate grid "failed: too few cells (not in the wells table)".
- Rule: A4 (rows removed upstream).
- Disposition: FLAG - core keeps failed wells in the wells table with a flag; the pages show them. Area: core.

### LOOKUPS-EXPLORER-194 — C2 — tahoemap/explorer_app/js/82_dd.js:530-548
- Summary: well x line rows outside the growth analysis are explained as "outside the growth analysis".
- Code: reasons incl. "(in_growth_analysis)"; 83_line.js:86 badge "not in the growth analysis".
- Rule: A4 (a selection upstream), D1.
- Disposition: FLAG - core writes the growth values for every well x line with the flag. Area: core.

### LOOKUPS-EXPLORER-195 — C9 — tahoemap/explorer_app/js/82_dd.js:648-701
- Summary: the per-line tab builds a G x L long table (3.1 M rows at real width) and its CSV in the browser.
- Code: `TM.table({key: 'long', n: G * L, ...})`; 90_csv.js:66-74 Blob built in chunks of 5,000 rows.
- Rule: brief hazards (memory).
- Disposition: TEST - a browser test at real width; FIX by streaming the CSV (one line of genes at a time) if the peak
  passes the budget. Area: surfaces.

### LOOKUPS-EXPLORER-196 — C2 — tahoemap/explorer_app/js/82_dd.js:754-838
- Summary: the batch loader names the first 3 failed files and "...".
- Code: perlineBatch failure list.
- Rule: A4.
- Disposition: FIX - "3 of N failed" with the full list in the drawer. Area: surfaces.

### LOOKUPS-EXPLORER-197 — C1 — tahoemap/explorer_app/js/82_dd.js:856-918
- Summary: selective lines are marked "★ selective" with a green row (sel_z >= 3 and >= 20 genes).
- Code: `.selmark` and `sel-row` (app.css:339-341, --ok green); 84_misc.js:790-831 selective_lines in browse.
- Rule: A5 (a verdict and a colour that reads as good).
- Disposition: NUMBERS-ONLY - show sel_z and the gene count; a neutral marker "sel_z >= 3 and >= 20 genes". Area:
  surfaces.

### LOOKUPS-EXPLORER-198 — C6 — tahoemap/explorer_app/js/82_dd.js:927-931
- Summary: "Line-selective positive controls that test it".
- Code: lctl rows (validation line_controls), 53-56.
- Rule: brief 3.6 (the 5 line controls).
- Disposition: OPTION-OFF. Area: surfaces.

### LOOKUPS-EXPLORER-199 — C6 — tahoemap/explorer_app/js/82_dd.js:942-958
- Summary: a "⚠" callout shows the space's resembles_note and resembles_class (built with drug classes).
- Code: resembles_note callout, "No unexpected resemblance noted".
- Rule: brief 3.6 (classes inside a numeric output), A5.
- Disposition: OPTION-OFF - the space writes nearest neighbours only; class resemblance is xref with the option.
  Area: space.

### LOOKUPS-EXPLORER-200 — C7 — tahoemap/explorer_app/js/82_dd.js:967-1018
- Summary: similar drug-doses carry other_moa_fine, other_classes and same_salt_base.
- Code: similar table columns.
- Rule: A2, A6.
- Disposition: XREF. Area: surfaces.

### LOOKUPS-EXPLORER-201 — C8 — tahoemap/explorer_app/js/82_dd.js:967-1018
- Summary: without a signature the stored neighbours are listed "first N in row order", and the page says so.
- Code: no-signature branch.
- Rule: C8.
- Disposition: KEEP. Area: surfaces.

## explorer_app - line and misc pages (83_line.js, 84_misc.js)

### LOOKUPS-EXPLORER-202 — C7 — tahoemap/explorer_app/js/83_line.js:71-74, 146-220, 317-382
- Summary: line pages show TP53, drivers, a Genetics tab of direction groups, natural knockouts and a "natural
  knockout here" column.
- Code: GKIND genotype / natural-knockout / pseudo groups; `knockouts()`; baseline column "natural knockout here".
- Rule: D2, A2, A5.
- Disposition: XREF - genotype metadata from validate-genotype's xref table; the direction groups and "natural
  knockout" words go. Area: validate-genotype.

### LOOKUPS-EXPLORER-203 — C2 — tahoemap/explorer_app/js/83_line.js:100-104
- Summary: the line page says its lists are "never truncated".
- Code: notice "never truncated".
- Rule: A4.
- Disposition: KEEP (true of the page's tables; item 149 covers the upstream caps). Area: surfaces.

### LOOKUPS-EXPLORER-204 — C2 — tahoemap/explorer_app/js/83_line.js:454-508
- Summary: the Space tab shows "most sensitive lines" (8 upstream) and top genes / drug-doses (15 / 10 upstream).
- Code: components lists from embed.
- Rule: A4, A5.
- Disposition: UNCAP - embed writes full loadings (or k of N); the page shows them as numbers. Area: space.

### LOOKUPS-EXPLORER-205 — C1 — tahoemap/explorer_app/js/84_misc.js:179-189, 1000-1027
- Summary: "Novel members: genes the module adds to a known set"; novel candidate counts; "Near on the map usually
  means related".
- Code: enrichment block text; About counts.
- Rule: A5.
- Disposition: NUMBERS-ONLY. Area: surfaces.

### LOOKUPS-EXPLORER-206 — C1 — tahoemap/explorer_app/js/84_misc.js:243-317
- Summary: the group page, the pair's "probable-direction arrows", pairDirection, the arrows browse and the About
  direction paragraph.
- Code: 84_misc.js:243-317, 357-359, 543-552, 868-900 (loads every d/dg file in the browser), 970-972.
- Rule: D2, A5; brief hazards (memory).
- Disposition: DELETE. Area: surfaces.

### LOOKUPS-EXPLORER-207 — C4 — tahoemap/explorer_app/js/84_misc.js:494-542
- Summary: per-line pair correlations use active, trustworthy drug-doses only, unlike the pooled r beside them.
- Code: `pairLines` over activeDD.
- Rule: A3, D1.
- Disposition: TWIN - the same per-line r over every drug-dose beside it. Area: surfaces.

### LOOKUPS-EXPLORER-208 — C4 — tahoemap/explorer_app/js/84_misc.js:423-493
- Summary: the pooled pair r is shown over the active drug-doses and over every drug-dose.
- Code: `pairPooled`.
- Rule: A3, D1.
- Disposition: KEEP (the twin pattern). Area: surfaces.

### LOOKUPS-EXPLORER-209 — C1 — tahoemap/explorer_app/js/84_misc.js:538-542
- Summary: the per-line note asks "a gene not expressed in the line?".
- Code: pairLines note.
- Rule: A5.
- Disposition: NUMBERS-ONLY - show both genes' line CPM. Area: surfaces.

### LOOKUPS-EXPLORER-210 — C6 — tahoemap/explorer_app/js/84_misc.js:555-597
- Summary: a control set page asks "do its genes sit together in the vector space?".
- Code: set page control-set record.
- Rule: brief 3.6, A5.
- Disposition: OPTION-OFF. Area: surfaces.

### LOOKUPS-EXPLORER-211 — C9 — tahoemap/explorer_app/js/84_misc.js:598-633
- Summary: the set page computes each member's mean and max cosine to the others (n^2 x K).
- Code: set members mean_cos / max_cos.
- Rule: brief hazards (large sets in the browser).
- Disposition: TEST - the largest gene set of the run in a browser test. Area: surfaces.

### LOOKUPS-EXPLORER-212 — C7 — tahoemap/explorer_app/js/84_misc.js:736-751, 783-831
- Summary: browse lists carry Tahoe MoA, mechanism_classes, the annotation-alert filter, ChEMBL, nb_tier and
  selective lines.
- Code: drugs and drug-doses browse columns and filters.
- Rule: A2, brief 3.6.
- Disposition: XREF. Area: surfaces.

### LOOKUPS-EXPLORER-213 — C4 — tahoemap/explorer_app/js/84_misc.js:768-781
- Summary: the genes browse shows best_clean_* columns beside best_*.
- Code: tables/genes best_up / best_down and best_clean_*.
- Rule: A3; CORE-03 (best_clean_* dropped).
- Disposition: DELETE the clean columns. Area: tables.

### LOOKUPS-EXPLORER-214 — C9 — tahoemap/explorer_app/js/84_misc.js:1113-1117
- Summary: the path scheme of the data files is written in JS (TM.ids, the files page) and in explorer.py.
- Code: 20_load.js:274-286 `TM.ids` (g: col // 16, x: col // 1000, p / y: dd // 100); 84_misc.js:1113-1117.
- Rule: contract (one scheme, documented in docs/explorer-data.md).
- Disposition: TEST - a test decodes a file per kind by the JS scheme and the Python reader. Area: contract.

### LOOKUPS-EXPLORER-215 — C9 — tahoemap/explorer_app/js/84_misc.js:1159-1174
- Summary: the doc page shows docs/*.md and validation/report.md as text.
- Code: doc page.
- Rule: A5 applies to the documents themselves (validate audit).
- Disposition: KEEP. Area: surfaces.

## explorer_app - CSV writer (90_csv.js)

### LOOKUPS-EXPLORER-216 — C9 — tahoemap/explorer_app/js/90_csv.js:84-86
- Summary: CSV file names cut names to 80 characters; two long names can give the same file name.
- Code: `safe()`: non [A-Za-z0-9._-] to '_', cut to 80.
- Rule: C9 (a download silently overwrites another).
- Disposition: FIX - add a short hash of the full name when cut. Area: surfaces.

### LOOKUPS-EXPLORER-217 — C9 — tahoemap/explorer_app/js/90_csv.js:6-49
- Summary: CSV numbers are the shortest text that reads back to the stored float32 / float16 bits.
- Code: `f32`: toPrecision 1..9 that round-trips; `f16`: 1..5 with round-half-even bits.
- Rule: A4.
- Disposition: KEEP - TEST round trip on every float16 value. Area: surfaces.

## export.py - results export

### LOOKUPS-EXPLORER-218 — C6 — tahoemap/export.py:1-44, 71-79, 225-230, 404-413
- Summary: the results export copies review/ (the literature reviews) and waits on the review lock.
- Code: docstring "review/ (literature reviews)"; `REVIEW_SKIP_DIRS`, `REVIEW_SKIP_FILES`; review walked; `_busy`
  checks `review/.run.lock`.
- Rule: D3 (tahoemap/review is deleted).
- Disposition: DELETE - every review branch goes with the review package, in the same change. Area: surfaces.

### LOOKUPS-EXPLORER-219 — C1 — tahoemap/export.py:63, 550-552
- Summary: the export copies the direction/ folder as a results folder.
- Code: `FOLDERS = (..., "direction", ...)`; `FOLDER_STAGE` includes direction.
- Rule: D2.
- Disposition: DELETE - the comparisons output folder replaces it in FOLDERS and FOLDER_STAGE. Area: comparisons.

### LOOKUPS-EXPLORER-220 — C1 — tahoemap/export.py:103-138
- Summary: folder descriptions use "does the vector space recover known biology, and what in it is new", "which gene
  acts on which", "known or new", "the literature reviews by AI agents", "line-selective positive controls".
- Code: `DESCRIBE = {...}`.
- Rule: A5, D2, D3, brief 3.6.
- Disposition: NUMBERS-ONLY - each folder described by its files and columns; review and direction entries go.
  Area: surfaces.

### LOOKUPS-EXPLORER-221 — C9 — tahoemap/export.py:83-85
- Summary: atlas/effects arrays are said to be "about 75 MB each at full scale"; at G = 62,713 a D x C float32 array is
  about 284 MB and lands in too_large.
- Code: LEFT_OUT text for atlas/effects; `--with-effects`.
- Rule: brief real size; A4 (a promised copy silently becomes "too large").
- Disposition: FIX - sizes at real width; --with-effects routes files over MAX_MB to release assets or says it cannot.
  Area: harness-docs.

### LOOKUPS-EXPLORER-222 — C9 — tahoemap/export.py:142-151
- Summary: long Windows paths get the extended-length prefix and paths are compared by normcase.
- Code: `_lp` and `_key`.
- Rule: brief Windows rules.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-223 — C2 — tahoemap/export.py:161-205
- Summary: names with tab or newline, unreadable files, files over 95 MiB and case collisions are listed as left out.
- Code: `plan()` left_out entries with reasons; links not followed.
- Rule: A4.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-224 — C2 — tahoemap/export.py:206-207
- Summary: SKIP_NAMES and *.tmp / *.part files are skipped without a note.
- Code: skipped as "not worth a note".
- Rule: A4.
- Disposition: FIX - a count line "k files skipped (temporary or system files)". Area: surfaces.

### LOOKUPS-EXPLORER-225 — C2 — tahoemap/export.py:276
- Summary: the rest of atlas is listed as its first 6 names and ", ...".
- Code: atlas rest names `[:6]` + ", ...".
- Rule: A4.
- Disposition: FIX - "6 of N" and the full list in MANIFEST.tsv. Area: surfaces.

### LOOKUPS-EXPLORER-226 — C9 — tahoemap/export.py:305-319
- Summary: copies go through .tmp and replace_file; the sha256 of each copy is recorded.
- Code: `_copy`.
- Rule: brief Windows rules; C9.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-227 — C9 — tahoemap/export.py:323-361
- Summary: local paths are scrubbed only from text files up to 64 MiB; larger text files are copied as they are,
  without a note.
- Code: `_scrubbed` size limit 64 MiB.
- Rule: C9 (a local path can be published silently).
- Disposition: FIX - stream-scrub large text files, or list them in the README as not scrubbed. Area: surfaces.

### LOOKUPS-EXPLORER-228 — C9 — tahoemap/export.py:426-546
- Summary: an unchanged file is one with the same size and mtime as in the manifest; content is not re-hashed.
- Code: unchanged test in `export()`.
- Rule: C9.
- Disposition: TEST - a file rewritten with the same size and mtime is caught by --force (or re-hash when the
  stage stamp changed). Area: surfaces.

### LOOKUPS-EXPLORER-229 — C9 — tahoemap/export.py:555-576
- Summary: when stage_version cannot be imported the stamp is taken as it is.
- Code: `except Exception` in `_stage_states`.
- Rule: C9.
- Disposition: FIX - record the error in the export's report. Area: surfaces.

### LOOKUPS-EXPLORER-230 — C1 — tahoemap/export.py:627-629, 754-755, 1526-1527
- Summary: README and PUBLISH.md say "nothing is left out of a table for a flag", "nothing is capped", "every value
  is exact".
- Code: `"Flags: nothing is left out of a table for a flag; an item with a reason for doubt keeps its ranked place"`;
  `"Every gene, drug, drug-dose and cell line has a page, and every value is exact. Nothing is capped, and nothing is
  left out because of a flag."`.
- Rule: A4 (false while the upstream caps stand; the pooled-r helper is rounded), A5 ("reason for doubt").
- Disposition: FIX - the texts list what is complete and the remaining caps with "k of N". Area: harness-docs.

### LOOKUPS-EXPLORER-231 — C9 — tahoemap/export.py:719
- Summary: the alert sign becomes '!' on a console that cannot print it.
- Code: `printable('⚠')`.
- Rule: brief Windows rules.
- Disposition: KEEP. Area: surfaces.

## export.py - explorer export, upload scripts and PUBLISH.md

### LOOKUPS-EXPLORER-232 — C9 — tahoemap/export.py:805-840
- Summary: the explorer export refuses an explorer that is not complete, self-checked and of this run.
- Code: `_explorer_ready` (version, run_id, assets_sha, complete_ok, self_check).
- Rule: C9.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-233 — C9 — tahoemap/export.py:876-908
- Summary: data files are hard-linked (or copied) through .tmp; a probe decides whether links work.
- Code: `_place`, `_can_link`.
- Rule: brief Windows rules.
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-234 — C9 — tahoemap/export.py:929-975
- Summary: the release-asset list names tensor/DDL_lfc.npy and DDL_z.npy, about 7.1 GB each at real width, above
  ASSET_MAX (2 GiB); each new export hashes them (about 14 GB read).
- Code: `RELEASE_FILES`; `ASSET_MAX = 2**31`; sha256 cached by size and mtime.
- Rule: brief real size; C9 (a promised download that cannot exist).
- Disposition: FIX - split the tensor into assets under 2 GiB (per drug-dose block) or drop it from the list with the
  reason; hash only on request. Area: surfaces.

### LOOKUPS-EXPLORER-235 — C9 — tahoemap/export.py:1096-1142
- Summary: the sha256 is checked for copies only; hard links are not re-verified, and the folders of a dropped volume
  stay.
- Code: per-volume place loop.
- Rule: C9.
- Disposition: TEST - an export test with a changed source file and a dropped volume. Area: surfaces.

### LOOKUPS-EXPLORER-236 — C9 — tahoemap/export.py:1183
- Summary: the long-path test takes max() over every row; with every volume empty it raises ValueError (Windows only).
- Code: `os.name == "nt" and len(dest) + 1 + max(len(r_) for v in rows for r_, _n, _h in rows[v]) >= 250`.
- Rule: C9.
- Disposition: FIX - `max(..., default=0)`. Area: surfaces.

### LOOKUPS-EXPLORER-237 — C9 — tahoemap/export.py:1203-1212
- Summary: `_dir_bytes` skips files it cannot stat; the old git store is undercounted and the free-space check can
  pass with too little space.
- Code: `except OSError: pass`.
- Rule: C9.
- Disposition: FIX - count the unreadable files and fail the check when any. Area: surfaces.

### LOOKUPS-EXPLORER-238 — C9 — tahoemap/export.py:1296
- Summary: publish.ps1 reads rec["parts"]["data"] without the guard publish_md has.
- Code: `str(rec["parts"]["data"]["lists"] + 1)`.
- Rule: C9 (a KeyError when an export has no data volume).
- Disposition: FIX. Area: surfaces.

### LOOKUPS-EXPLORER-239 — C9 — tahoemap/export.py:1453
- Summary: publish.sh treats a failing `git diff --cached --quiet` (exit > 1) as "changes".
- Code: `"    if ! \"$GIT\" diff --cached --quiet; then"`.
- Rule: C9.
- Disposition: FIX - branch on exit 1 as publish.ps1 does. Area: surfaces.

### LOOKUPS-EXPLORER-240 — C9 — tahoemap/export.py:1273-1503
- Summary: the upload scripts push only to fixed refspecs, stop when 'site' is the default branch and resume by part.
- Code: `push --force origin 'HEAD:refs/heads/main'` (first part), `HEAD:refs/heads/site`.
- Rule: brief (pushes frequent and safe).
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-241 — C9 — tahoemap/export.py:1599-1602
- Summary: PUBLISH.md says the hard links keep the previous run's data on disk until --force.
- Code: "the disk holds the data of both runs".
- Rule: C9 (disk use stated).
- Disposition: KEEP. Area: surfaces.

### LOOKUPS-EXPLORER-242 — C9 — tahoemap/export.py:1173-1184
- Summary: EXPLORER_EXPORT.json records local paths (python, repo_dir, source, destination); it stays in DEST.
- Code: `rec = {..., "python": sys.executable, "repo_dir": ..., "source": out, "destination": dest, ...}`.
- Rule: brief (nothing private published).
- Disposition: TEST - the upload lists never name EXPLORER_EXPORT.json, publish scripts or batches/. Area: surfaces.

# Dependencies

## Imports at module top (a rename or deletion in these modules breaks the surfaces)
- query.py:97-105: atlas_core (LFC_MIN, Q_CUT, NOISE_RNA_RE, read helpers), common (ARROW, cap_keep, encodable,
  marked_names, printable, read_effects_index, safe_filename, Q_ZERO, stable_seed), direction_view (brief 3.5:
  replaced by comparisons_view; a shim keeps the name until query converts), links, mechanisms (classes_by_drug,
  assign_classes; OPTION-OFF), tables (cc_rule, nb_gene_mask, LINE_Z_FLOOR, KEEP_Z), tlib, relations (REPRO_FDR,
  SAME_SIGN, SAME_SIGN_NOTE). Items 11, 12, 25, 53 and 61 remove the ARROW and cap_keep uses before CORE-07 /
  CORE-08 delete them.
- explorer.py:52-56: atlas_core, common (find_git, git_out, log, read_effects_index, read_stamp, remove_file,
  replace_file, ARTIFACT_FLAGS, stable keys), tables (flag_strings, gene_flag_inputs, line_counts, _dmso_offset,
  nb_gene_mask, parse_partners, _tables_v5, LINE_Z_FLOOR, cc_rule), tsf_reader. Lazy imports: direction_view._drug_keys
  (2123, 2137; item 109), tlib (a_below), validate / direction / embed / graph / relations for their DOCS (2502-2545;
  item 120).
- export.py: links (norm_url, URLs), common (log, replace_file, remove_file, read_stamp, find_git, printable),
  explorer (CITATION, VERSION, run_id, assets_sha, PAGES_MAX_MB), cli (_inside, stage_version, inside try/except).
- cli.py imports query (parse_top, main), explorer (run, refresh_assets) and export (cli); tests call query.main and
  explorer.run on the fixture.

## Files the surfaces read (a change of name, column or shape needs the reader in the same round)
- atlas/effects: index tables (genes, drugdose, lines, wells, plates), DD_lfc, DD_z, DD_qup, DD_qdn, DD_poseff,
  DD_posunc, DD_A, DD_Az, DD_beta, DD_rcor, DD_r2_modules, W1, W2, Z, counts, posunc, poseff, plate_base,
  plate_offset, well_line_cells, expr_mask (.npy); atlas/file_index.json (below.js); failed wells.
- tensor: DDL_lfc.npy, DDL_z.npy (D x G x L float16 as indexed by step F: genes first), line_measured.npy,
  line_scale.npy, line_center, info.json.
- tables: genes, lines, drugs, drugdoses, plates, drug_effects (col, dd, lfc, fold, z, q_up, q_down, flags, clean,
  lines_up, lines_down, cc_share, lfc_vs_dmso, n_lines_*), line_effects, drug_line_top, drug_line_response,
  info.json (line_z_threshold, line_z_expected_chance). Items depending on tables changes: log10_q columns (06, 128,
  192), every pair written (33, 163), clean dropped (101, 213), module-token flags (105), label-free neighbour tiers
  (181).
- embed: genes.parquet (included, noise_rna, evidence_flagged_only), drugdoses.parquet (active_context, best_dd,
  resembles_note, resembles_class), drug_vectors.npy, gene_vectors / unit rows, row_mean, row_scale, vector_norm,
  drug_similarity.parquet (50 per drug-dose), components, info.json (min_active).
- relations: gene_relations.parquet (100 per gene), fdr_curve, info.json (novel_assessed, novel_blocked_by).
- graph: nodes, modules (arms_opposite, mean_cos_between_arms, top_plus, top_minus, covariate_tag), edges,
  module_pooled_z.npy.
- validation: module_labels.csv, module_enrichment.csv, novel_members.csv, novel_edges, control_sets.csv,
  line_controls.csv, drug_moa, metrics.json, report.md, README.md (column docs).
- direction (to be replaced by the comparisons xref table): rows, groups, edges, tests, info.json, README.md.
- reference: annotations.parquet, gene_sets.parquet, drug annotations, STRING; tahoemap/data/drug_classes.json and
  control_sets.json (OPTION-OFF, through xref_registry).
- vault: .tahoemap-paths.json (keys gene, plates, drug, line, module, plate; read by explorer.py:1094-1112).
- stages/*.json: version, finished, and the build stamp's info.data (export `_run_data_folder`).

## Files the surfaces write and who reads them
- OUT/explorer/web, data, data_dd: one line per file, `TAHOE_SHARD("<id>","<base64 of zlib(TSF1)>");` - magic
  "TSF1", uint32 little-endian header length, JSON header (id, run, kind, meta, arrays, tables), blobs aligned to 8
  bytes, optional byte shuffle; float16 kept as raw bits. Readers: explorer_app/js/10_tsf.js, tahoemap/tsf_reader.py,
  tests. Shard ids: g/NN/BBBB (16 genes, BBBB = col // 16, NN = BBBB // 100), x/NN/CCCCC (NN = col // 1000), p/NN/DDDD
  and y/NN/DDDD (NN = dd // 100), l/LL, m/MMM, dg/KKK (32 groups each; deleted with D2), dr/NNN (row of
  drugs.parquet), w/ (moved parts). D5 widths (62,713 tokens) keep within the padding (5 digits for col).
- d/core.js meta: run, version, constants (item 122), FLAG_WORDS (item 78), column_docs, info, citation, versions,
  site_url, data_url. d/hosts.js: `TAHOE_HOSTS({"data": [...], "data_dd": [...], "release": [...]})`, rewritten by
  export (raw.githubusercontent.com URLs) and by `export --pin-data`.
- OUT/explorer/manifest.json (every file, volume, bytes, run id, moves) and stages/explorer.json (counts, assets_sha,
  complete_ok, self_check): read by export `_explorer_ready`.
- export DEST: MANIFEST.tsv (path, bytes, sha256, per volume), .gitattributes `* -text`, README.md, CITATION,
  batches/*.txt (upload lists), publish.ps1, publish.sh, PUBLISH.md, RELEASE_ASSETS.txt, EXPLORER_EXPORT.json (read by
  `--force` and `--pin-data`).
- query: stdout only.

## Order of changes
- Round 5 (comparisons): direction_view stays importable with every name query and explorer use (items 02, 109,
  120) until the surfaces convert; `_drug_keys` moves to xref_registry first.
- Core and tables rounds first: log10_q, every token a column (D5), every pair written, flags kept as tokens without
  clean, failed wells and growth rows kept with flags, twins saved; the surfaces then read the new columns (items 06,
  16, 33, 89, 101, 115, 128, 145, 163-167, 178, 192-194, 213).
- Space round: every token in the space with flag columns, twins for flag-steered selections, label-free halves and
  noise pattern as xref (items 23, 37, 39, 43, 51, 157, 182, 199, 204).
- Surfaces round (this group): UNCAP, NUMBERS-ONLY, XREF and DELETE items in query, explorer and the app together
  with the vault, html_map and their tests, so that the pages, look-ups and notes say the same; the contract's flag
  dictionary and constants record replace FLAG_WORDS and the JS fallbacks in the same change (items 04, 78, 122, 154).
- Harness-docs: the claims and sizes (items 75, 126, 149, 221, 230) are rewritten after the counts they state exist.
