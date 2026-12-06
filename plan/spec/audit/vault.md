# Audit, group 'vault'

Files read completely, line by line, at commit e9ae868 (= e1e107c plus plan/): `tahoemap/vault.py` (5,863 lines),
`tahoemap/vault_seed/README.md` (69 lines), the 10 concept notes in `tahoemap/vault_seed/notes/` (830 lines:
"Corrections and retractions" 35, "Cross-fitting and circularity" 73, "FDR calibration and the inflated null" 72,
"Plate batch effects" 127, "Readthrough spillover" 70, "Reliability and disattenuation" 111, "Tahoe-100M" 82, "The
p21-DREAM axis" 78, "The p53 pathway" 82, "p53 nullification in cancer cell lines" 100) and the 105 gene fragments in
`tahoemap/vault_seed/genes/` (14 to 30 lines each). Line numbers below are those of that commit. The imported
constants were looked up in their modules (atlas_core.py, graph.py, relations.py, tensor.py, tables.py, common.py,
mechanisms.py, review/verify.py) at the same commit.

Symbols: G = gene tokens (~62,713 at real size); gK = gene columns of kind "gene" in the effects index (the vault
makes one gene note per column c in 0..gK-1); N = wells of the effects stage; L = cell lines (50); Dn = drug-dose rows
(~1,131); dd = drug-dose index; c = gene column; m = module id. Module aliases as imported by vault.py:121-145: A =
atlas_core, CM = common, DV = direction_view, GR = graph, LK = links, MECH = mechanisms, REL = relations, TB = tables,
TN = tensor, T = tlib. Constant values: A.LFC_MIN = log2(1.2) = 0.2630 (atlas_core.py:48), A.Q_CUT = 0.10 (:51),
GR.MIN_MODULE = 5 (graph.py:98), GR.ARMS_OPPOSITE = -0.2 (:101), REL.REPRO_MIN = 0.2, REL.REPRO_FDR = 0.10,
REL.ONE_HALF = 0.5, REL.NOVEL_COS = 0.5, REL.NOVEL_FDR = 0.05 (relations.py:96-100), TN.AMB_FRAC = 0.25,
TN.E_MIN = 2.0 (tensor.py:58-59), TB.KEEP_Z = 3.0 (tables.py:159), CM.Q_ZERO = "< 1e-45", MECH.NOT_LOADED =
"ChEMBL not loaded", review.verify.ITEM_SECTIONS = ("established", "missing", "contradicted", "unexpected",
"connection_verdicts").

The vault stage makes no new statistic of the atlas: it reads the outputs of the earlier stages, selects, orders,
caps and words them into Markdown notes for Obsidian. The computations below are those selections, orders, cuts,
derived numbers and texts; each is a place where a rule can be broken.

# Part 1 - Analysis inventory

Every computation the files perform, in the order `build()` (vault.py:5473-5530) runs them. "Outputs" names the
written file (relative to `OUT/vault/`) and the note section, frontmatter key or JSON key.

## AN-01 Gene, line, drug-dose, drug and plate indexes - vault.py:1345-1400 (Run.__init__)
- Inputs: `atlas/effects` index through `CM.read_effects_index` (genes, drugdose, lines, wells), `tables/genes.parquet`,
  `tables/lines.parquet`, `tables/drugdoses.parquet`, `tables/drugs.parquet`, `tables/plates.parquet`,
  `reference/annotations.parquet`, `reference/sources.json`, `reference/gene_sets.parquet`.
- Computation: gK = count of effects genes with kind == "gene"; `sym[c]`, `label[c]` from tables genes (reindexed by
  col); `token[c]`; gene sets of source hallmark and reactome per col, sorted by (col, n_present, set) (1376);
  `bucket[c]` = "chr{chrom}" when the annotation chrom is in CHROMS (1-22, X, Y, MT) else "unplaced" (1385; all
  "unplaced" without annotations, 1390); start, end, strand from the annotation; `tl` = lines sorted by line id
  (1395); `cell[i]` = cell name; `tp53[i]`; `tdd` sorted by dd (1399); `tdrugs` sorted by drug name (1400).
- Constants: CHROMS (vault.py:204).
- Outputs: in memory; the bucket is the folder of every gene note (`Genes/<bucket>/`) and of its plates note.

## AN-02 Per drug-dose state - vault.py:1401-1420
- Inputs: `tables/drugdoses.parquet` columns flags, n_sig, doses_share_a_plate, nb_tier, nb_partner_dd.
- Computation: `dd_artifact[i] = CM.has_artifact(flags[i])` (True when any token of the flags string is in
  CM.ARTIFACT_FLAGS); `dd_nsig[i]` = significant genes of the drug-dose; `dd_share_plate[i]` from
  doses_share_a_plate; `nb_tier[i]` and `nb_partner_dd[i]` (neighbouring-well tier and partner).
- Outputs: in memory; dd_artifact steers every cap_keep of drug-dose lists (AN-09), the clean predictions (AN-06),
  the module note's drug list (AN-34) and the nearest-drug list (AN-27).

## AN-03 Stage information and thresholds read - vault.py:1421-1460
- Inputs: `embed/genes.parquet` (included, n_responsive_contexts, vector_norm, represented_fraction, noise_rna,
  evidence_flagged_only, cc_slopes), `embed/info.json`, `tables/info.json`, `relations/info.json`,
  `tensor/info.json`.
- Computation: `line_z` = tables info line_z_threshold, else LINE_Z_FALLBACK = 4.0 with `line_z_calibrated` False;
  `line_z_expected_chance`, `line_z_n_clean_drugdoses`; `line_fold_min` = tables info line_fold_min else
  LINE_FOLD_FALLBACK = log2(1.5) = 0.585; cell-cycle rule `safety_factor` (default 2.0) and `share_max` (default 0.5);
  `novel_assessed` and `novel_blocked_by` (relations info); `amb_frac` (tensor info, default TN.AMB_FRAC = 0.25),
  `e_min` (default TN.E_MIN = 2.0); `has_flagged_only` = embed genes has evidence_flagged_only.
- Constants: LINE_Z_FALLBACK 4.0, LINE_FOLD_FALLBACK log2(1.5) (vault.py:183-185).
- Outputs: thresholds used in AN-19, AN-20, AN-21, AN-22 and in the texts of How to read.

## AN-04 Graph and validation inputs - vault.py:1461-1501
- Inputs: `graph/nodes.parquet` (module, arm, x, y, xs, ys, axis_proj), `graph/modules.parquet`, `graph/edges.parquet`,
  `graph/module_pooled_z.npy`, `validation/module_labels.csv`, `validation/module_enrichment.csv`,
  `validation/novel_members.csv`, `validation/metrics.json`.
- Computation: `modules` sorted by module (1464); `mod_opp[m]` = modules.arms_opposite when the column exists, else
  n_minus > 0; `mod_cos[m]` = mean_cos_between_arms; `mod_z` = module_pooled_z (modules x Dn); module labels with
  label, label_source, label_q and the full row.
- Constants: GR.MIN_MODULE = 5, GR.ARMS_OPPOSITE = -0.2, ARM_MIN = GR.MIN_MODULE (vault.py:189-190).
- Outputs: in memory; used by AN-18, AN-24, AN-30, AN-34, AN-35, AN-36, AN-39.

## AN-05 Gene tables and their row order - vault.py:1503-1585 (load_gene_tables)
- Inputs: `tables/drug_effects.parquet` (col, dd, lfc, fold, z, q_up, q_down, flags, clean, n_lines_up/down,
  n_lines_measured, lines_up, lines_down, pattern_up, pattern_down, cc_share, n_wells, lfc_vs_dmso),
  `tables/line_effects.parquet`, `relations/gene_relations.parquet`, `tables/drug_line_top.parquet`.
- Computation: drug_effects read whole into memory and ordered by `np.lexsort((-z, col))` (1516): per gene by z
  descending; equal z keep file order. line_effects ordered by (col, line) (1545). gene_relations (rank, cos,
  halves, evidence, fdr, z_gene, locus, readthrough_risk, distance_bp, same_strand, shared_gene_group,
  shared_pathway, string_score, novel_candidate, alert, n_lines_a/b, lines_jaccard, lineage_pair, lineage_p,
  read_sharing) ordered by (col_a, rank) (1557). drug_line_top ordered by (col, -|z|) (1572); equal |z| keep file
  order. A tables stage without flags/clean columns reads as flags "" and clean True. `_slices` (753) gives each
  gene's row range by `searchsorted`.
- Outputs: in memory; the rows of every gene-note table.

## AN-06 Vector-space predictions - vault.py:1587-1623 (load_predictions)
- Inputs: `embed/gene_vectors.npy` (G_inc x k), `embed/drugdose_vectors.npy` (Dn x k), `embed/included_cols.npy`,
  `embed/gene_row_mean.npy`, `embed/gene_row_scale.npy`, `atlas/effects/DD_z.npy` (memory-mapped, mode "r", 1623).
- Formula: for each chunk of included genes, `P = (G[cc] @ Dv.T) * scale[:, None] + mean[:, None]`, NaN set to 0
  (1606-1607). `ends(P, k, sgn)` = the k largest (sgn 1) or smallest (sgn -1) per row by `np.argpartition` then
  `np.argsort` (default quicksort, not stable) (1610-1611). `pred_up`, `pred_dn` with k = min(N_PRED, Dn); the
  "clean" copies `pred_up_c`, `pred_dn_c` repeat it with flagged drug-doses set to -sgn x inf, k = min(N_PRED,
  number of drug-doses without an artifact flag).
- Constants: N_PRED = 5 (vault.py:177).
- Outputs: the predictions table of the gene note (AN-24): drug-dose, predicted z, observed `DD_z[dd, c]`.

## AN-07 Number formatting - vault.py:235-330
- `g3(x)`: 3 significant digits, plain notation down to 0.001 (235). `ffold(x)` = fold with "×". `flfc_fold(lfc)` =
  2^lfc as fold (250). `fz(z)` = "%+.1f". `fq(q)`: q == 0 -> CM.Q_ZERO "< 1e-45"; q < 1e-3 -> "%.0e"; q < 0.1 -> 3
  decimals; else 2 decimals (263-278); `fq_text`. `fwells`, `fwells_of` (281-293): " · one well" when n_wells = 1.
- `fdmso(lfc_vs_dmso, lfc)` (296-309): prints 2^lfc_vs_dmso with "×"; appends " · other sign against DMSO" when
  |lfc_vs_dmso| >= DMSO_MIN = log2(1.2) and sign(lfc_vs_dmso) != sign(lfc); "no DMSO value" when NaN.
- `fpct(x)`: "under 1%" below 0.005 (312). `tp53_text(v)` (320-330): empty -> "not recorded (presumed wild type, not
  confirmed)". `clip_text` cuts registry text at MAX_TEXT = 500 characters, ending in " …" (355).
- Frontmatter rounding: pooled_cpm round 2 (gene), plate_factor round 3 (plate), median_response round 3 (line).
- Outputs: every number printed in a note.

## AN-08 Flag parsing and alert texts - vault.py:429-514
- Inputs: flags strings of tables rows (comma-separated tokens), CM.ARTIFACT_FLAGS, CM.FLAG_TEXT.
- Computation: `fshare(x)`: "all" when x >= 0.995, "<1%" below 0.005, else "~N%" (429). `flag_parts(flags,
  cc_share)` splits tokens into reasons (tokens in ARTIFACT_FLAGS) and caveats (the rest); a cell-cycle token becomes
  "cell-cycle shift, explains ~N% of this change" or "cell-cycle shift, would explain all of this change" from the
  row's cc_share (439-460). `alert_text`, `caveat_text`, `flag_tokens`; `flag_legend` writes one line per token:
  "⚠ an artifact flag" when the token is in ARTIFACT_FLAGS, else "a caveat, not an artifact flag" (484-490);
  `value_marks`, `after_value`, `flags_cell` place "⚠" after a value whose row carries a reason.
- Constants: ALERT "⚠", CC_FLAG "cell-cycle shift" (vault.py:205-206).
- Outputs: the Alert and Notes cells of every table; the flag legend under each table.

## AN-09 Cap rule - vault.py:517-539, common.py:342-352
- Formula: `cap_keep(alert, n)` returns positions 0..n-1 and the first n positions with alert False (so up to 2n
  items); `shown_text(n_all, n_alert, n_shown, n, extra)` = "N in all, k with an alert; shown: the n strongest and
  the e next strongest without an alert"; `kofn(k, n, url)` = "(k of N shown; all N in the explorer: url)" (1771).
- Call sites: 2450 (N_GLANCE 3), 2497 (N_SINGLE 3), 2575 (N_DRUGS 15), 2869 (N_PARTNERS 12), 3152, 3371, 3397
  (direction lists N_DIRECTION 12, N_DIR_LINE 15), 3986 (N_NEAR_DRUGS 8), 4351 (N_GENES_DOSE 12), 4613 (N_LINE_LIST
  12), 4637 (k = min(8, len//2)), 4696 (N_OWN_LEVEL 15), 4906 (N_MOD_DRUGS 10), 4944 (N_CANDIDATES 15).
- Outputs: which rows of each capped list are written.

## AN-10 Note names and paths - vault.py:543-559, 1677-1707
- `Names.add(name, alt)`: unique basenames compared case-insensitively; on a clash the alt name when given, else
  "name (i)" with i counting clashes in the order of addition (543-559).
- Order of addition (assign_names): fixed titles (Home, How to read this vault, Genes by letter, Genes by module,
  Drugs by mechanism, Lines by organ, Genes below the detection limit, DIR_NOTE "Probable direction"); seed concept
  notes (sorted file names of vault_seed/notes); "Plate NN"; "Module NNN"; "<cell name> (line)" in line order;
  "<drug> (drug)" over the drug names sorted as strings; gene notes `label[c]` in column order with alt
  "label (gene c)"; "<gene name> — plates"; `gene_path[c]` = "Genes/<bucket>/<name>.md".
- `sym_note[sym]` = the first gene note (lowest c) carrying that symbol (1705-1707); written links [[SYMBOL]] go there.
- Outputs: every file name and every wikilink; `.tahoemap-paths.json` (AN-38).

## AN-11 Plate numbering - vault.py:1709-1723 (_plate_list)
- Inputs: tables plates order (`tplates`), then plates found only in the wells table.
- Formula: number = integer of the first digit run of the plate label (`re.search(r"(\d+)", p)`), else position + 1;
  +100 while the number is taken.
- Outputs: "Plate NN" note names (AN-10) and the plate numbers in the plates notes.

## AN-12 Atomic writes and stale cleanup - vault.py:562-646, 5473-5530
- `Writer.write(rel, text)`: writes `<path>.tmp` then `CM.replace_file`; skips a file whose bytes are unchanged
  (counts n_same); `assert _pkey(path) not in self.keys` (577) refuses two writes to one path; `_pkey` =
  normcase(normpath(abspath)).
- `_clean_stale(root, keep, old_manifest)` (622-646): deletes every generated .md not written this run
  (`_is_generated`: frontmatter generated_by == "tahoemap"), every .canvas listed in the old manifest and not kept,
  every *.md.tmp / *.canvas.tmp, then empty folders (deepest first).
- build: order concepts, gene notes, direction note, drugs, lines, plates, modules, indexes, below detection, paths,
  Home, How to read, obsidian; `assert b not in seen` (5505) for unique basenames; manifest
  `.tahoemap-manifest.json` with the sorted file list; info with n_written, unchanged, stale_removed, mb, minutes.
- Outputs: `.tahoemap-manifest.json`; `stages/vault.json` (through CM.stamp_stage in run()).

## AN-13 Reading helpers - vault.py:650-753
- `_read_json(path)` returns None on any OSError/ValueError (650); `_columns(path)` returns the parquet column
  names, set() on any Exception (664-670); `_factor` (673).
- `parse_dose_plates(text)` (680-693) re-parses the formatted text "dose: plate well, ..." joined by " / " that the
  tables stage wrote, into (dose, plate, well) tuples.
- `_columns_csv`, `split_top` (", "-joined lists), `class_label_of`, `_chunks(groups, size)` (letter groups packed
  into index notes of at most `size` entries), `_slices` (searchsorted row ranges).

## AN-14 Literature-review layer - vault.py:756-1339 and 1836-2220
- `review_fingerprint(out)` (808): sha256 over the sorted list of (relative path, size, mtime) of `review/` notes
  plus connections.parquet and "render LIT_RENDER" (LIT_RENDER = 4); read by cli.py to redo vault and map when it
  changes.
- `pick_verdict` = maximum over a partner's verdicts by (STRENGTH[verdict], VERIFIED[check], not retracted,
  -index); STRENGTH = {established 5, contradicted 4, indirect 3, plausible 2, unexpected 1}.
- `lit_status`, `retracted_cited`, `retracted_only`, `connections_stale`, `review_rank`,
  `one_verdict_per_partner`, `review_connections`, `citation_link` (LIT_LINK_PREFIXES), `verdict_label`; sanitizer
  regexes and `sanitize_note` (1085-1328) clean the review text before it is copied into the vault;
  `drop_self_check` (1331) wraps review.verify.drop_self_check.
- Vault methods: load_literature (1836), lit_key, resolve_any, _run_link, lit_frontmatter, _verdict_text,
  lit_partner_cell, _plink, _verification_text, sec_literature (callout "AI-agent literature review ... read it as a
  lead"); LIT_CITES = 3, LIT_HEADING.
- Outputs: gene-note section "Literature", partner-table column "Literature", Home row "Literature reviews",
  LIT_HOWTO in How to read; cli and html_map import review_fingerprint, review_connections, verdict_label.

## AN-15 Direction display - vault.py:1627-1660, 2957-3670
- Inputs: `direction/*` through `direction_view` (DV.load, rows, edges, groups, info, controls, counts, for_drugdose,
  drug_targets, control_alerts and the word tables GRADES, KINDS, KIND_SHORT, KIND_WORDS, MIXED, CAVEAT ...).
- Computation: `direction_positions`; `load_direction` (2957; gene_tests, selectivity, dir_by_group; comparison groups
  parsed from line-name text split on ", ", 3012); per gene the Upstream / Downstream / Cells lists, ordered by DV and
  capped with cap_keep at N_DIRECTION = 12; per drug the targets ("moves it that way too" / "does not move it that way";
  drug matched to a source by `T.salt_base` of the names, 3292-3297); per line the groups of recorded driver alterations
  (groups need >= 3 altered and >= 3 without), ranked by (-n, best grade, gene name lower, description) (3317), names
  cut at N_DIR_NAMES = 8 with k of N; `_dir_positive` (positive controls, per_gene ordered by rank, 3454);
  `direction_note` writes `Concepts/Probable direction.md` with kinds, grades A/B/C, sign words
  raises/lowers/strengthens/weakens, and "about half or more may be false: read them as leads" when expected_false >=
  0.5 x n.
- Constants: N_DIRECTION 12, N_DIR_DRUG 15, N_DIR_LINE 15, N_DIR_NAMES 8, DIR_NOTE "Probable direction", DIR_NOT_RUN
  (vault.py:210-218).
- Outputs: gene-note section "Probable direction"; drug-note "Its targets"; line-note "Recorded driver alterations";
  `Concepts/Probable direction.md`; frontmatter direction_upstream / direction_downstream; Home row.

## AN-16 Gene note frontmatter and tags - vault.py:2250-2343
- Inputs: AN-01, AN-03, AN-04, AN-05 and the written fragment `vault_seed/genes/<SYMBOL>.md`.
- Computation: tags gene, module/NNN, written, noise-rna, not-in-vector-space, evidence-flagged-only; frontmatter
  symbol, type, col, ensembl_id, name, location, module, arm, pooled_cpm (round 2), n_lines_expressing, n_dd_up,
  n_dd_down, n_dd_up_clean, n_dd_down_clean, in_vector_space, direction_upstream, direction_downstream, aliases;
  "Tahoe lists the symbol ... more than once" when the symbol has several columns; the fragment is spliced in, with
  a callout (OLD_STUDY_NOTE) when it matches OLD_STUDY_RE = r"regulon|activity score|\brank\b|this batch|the
  association|MG53" (re.I); without a fragment the Sources text "No written note yet: write
  vault_seed/genes/<SYMBOL>.md".
- Outputs: `Genes/<bucket>/<name>.md` frontmatter and first lines.

## AN-17 Per-row flags of a gene's drug-dose - vault.py:2350-2375 (gene_dd_flags, dd_alert)
- Computation: the drug_effects row's flags and cc_share; for a per-line cell (drug_line_top row of the same dd) the
  token CM.TL_RISE ("rise under a translation inhibitor") is removed from the row's flags and added back here, in the
  vault, when the drug-dose flags carry CM.TL_DD ("translation inhibitor") and the row's pooled_lfc > 0
  (2362-2368); `dd_alert` = any token in ARTIFACT_FLAGS.
- Outputs: Alert cells of the drug lists.

## AN-18 At a glance - vault.py:2377-2478 (_strongest, sec_glance)
- Computation: up / down counts from tables genes n_dd_up/down and n_dd_*_clean; the strongest drug-dose per side =
  tables best_up / best_down, and best_clean_* named as "The strongest without an artifact flag is ..." when it
  differs (2429); the short form `_single_lines` applies when the clean count < SHORT_POOLED = 3 (2566);
  partners: the N_GLANCE = 3 strongest of each sign of cos with cap_keep (2450), words "moves with" (cos > 0) /
  "moves opposite to" (cos < 0); module: "It sits in the **+** arm of Module NNN (label)"; "no module of 5 or more
  genes" when module < 0; not in the space -> `_why_out` (AN-20); evidence_flagged_only prose (2403-2407).
- Outputs: gene-note section "At a glance".

## AN-19 Single-line responses - vault.py:2480-2515 (_single_lines)
- Inputs: drug_line_top rows of the gene with sign d.
- Computation: rows grouped by dd; groups sorted by (-number of lines, -|z| of the first row, dd) (2493); cap_keep
  N_SINGLE = 3 with the drug-dose alert (2497); per group the first 4 lines "cell fold" (2501) plus "… N more lines";
  cut text "per-line |z| >= line_z" with " (uncalibrated)" when the threshold is the fallback (2506).
- Outputs: a paragraph in "Drugs that raise it" / "Drugs that lower it" when the clean count < 3.

## AN-20 Why a gene is not in the vector space - vault.py:2517-2544 (_why_out)
- Inputs: embed info min_responsive (default 5), min_active (default 10), drugdoses_active, lines, contexts,
  line_z_responsive, null_rate, n_genes_excluded_chance; embed genes noise_rna, n_responsive_contexts.
- Computation: noise -> fixed text naming snoRNA, mitochondrial, histone, ribosomal pseudogene or ENSG-only name;
  else "it reaches |z| >= 3 in n of ..." and the missing condition (q < Q_CUT and >= 1.2x pooled, or per-line |z| >=
  line_z_responsive in >= 2 lines of one drug-dose).
- Outputs: the "not in the vector space" sentence of At a glance and Where it sits.

## AN-21 Drug lists of a gene - vault.py:2546-2702 (sec_drugs, nb_text, flag_notes, _cc_text, line_cut_text)
- Inputs: the gene's drug_effects rows (AN-05); tables keeps only rows with |z| >= TB.KEEP_Z = 3.0 or q < 0.10.
- Computation: "raise" list = rows with z > 0 in the stored order (z descending); "lower" list = rows with z < 0
  reversed (most negative first) (2559-2562); rows with z == 0 are in neither list; cap_keep(~clean, N_DRUGS = 15)
  (2575); a drug-dose is bold when q < Q_CUT and |lfc| >= LFC_MIN; columns Drug-dose, Alert, Fold, vs DMSO (rough)
  (fdmso), z, q, "Lines up / measured" with the line names (tables keeps at most 12) and "N more", "Pattern over the
  doses (each on its own plate)" with "(doses share a plate)", Notes (nb_text tier "...", flag_notes, _cc_text with
  the safety factor and share_max); line_cut_text: the per-line cut and the chance calls it lets through
  (line_z_expected_chance over line_z_n_clean_drugdoses).
- Constants: N_DRUGS 15, SHORT_POOLED 3, LFC_MIN, Q_CUT, DMSO_MIN.
- Outputs: gene-note sections "Drugs that raise it", "Drugs that lower it", the flag legend.

## AN-22 Lines table of a gene - vault.py:2704-2778 (sec_lines, _line_count)
- Inputs: line_effects rows of the gene; tables lines (tp53); line CPM; amb_frac.
- Computation: rows ordered by (-(n_up + n_down), cell name lower) (2733); TP53 column (tp53_text); CPM column, "n.m."
  when the line's level is below amb_frac x ambient (not measured); best drug-dose per line shown only when its |z| >=
  line_z, with " · without an artifact flag: ..." when the best clean one differs (2765); unexpressed lines get "—"
  in every column; counts in all and clean (`_all` columns of a newer tables stage).
- Outputs: gene-note section "In which cell lines".

## AN-23 Partners - vault.py:2780-2954 (_locus_note, _replicated, _partner_alerts, _pair_numbers, sec_partners)
- Inputs: gene_relations rows of col_a = c (AN-05), annotations (strand, start, end), relations info.
- Computation: `_locus_note`: "same locus" / "readthrough risk" from relations locus, readthrough_risk, distance_bp,
  same_strand, with the strand and coordinates of the annotation (2786-2797); `_replicated` = evidence == "both
  halves" and fdr (NaN -> 1) <= REPRO_FDR = 0.10 (2800); `_partner_alerts` = alerts from relations' alert column,
  keeping only reasons whose text does not contain the substrings in `known` (2817-2818), plus read-through and the
  partner's evidence_flagged_only (2826-2832); per sign (cos > 0 "Genes that move with it", cos < 0 "Genes that move
  opposite") the rows in rank order, cap_keep(alert, N_PARTNERS = 12) (2869); Notes: "**novel candidate**" when
  novel_candidate (2919), same gene group, shared pathway, STRING score, locus note; Literature column (AN-14).
- Outputs: gene-note sections "Genes that move with it", "Genes that move opposite".

## AN-24 Where it sits - vault.py:3672-3728 (sec_where)
- Computation: module and arm, "community of >= 5 genes"; nodal and signed-map position; vector length
  (vector_norm), represented variance (represented_fraction), contexts; "Candidate new member" from
  validation/novel_members.csv, first 3 rows (nm[:3]) with kofn (3697-3700); predictions: the union of the top 5 of
  all drug-doses and the top 5 without an artifact flag (AN-06) per sign, ordered by (-sgn x predicted, dd) (3721),
  with the observed DD_z[dd, c].
- Outputs: gene-note section "Where it sits".

## AN-25 Record - vault.py:3730-3803 (sec_record)
- Computation: annotation table (name, location, biotype, aliases, matched by; "(alias only: tentative)" when
  matched_by == "alias_symbol", 3772); Hallmark sets with the "HALLMARK_" prefix removed (3764); Reactome: count and
  the 3 smallest pathways (rc[:3]) with kofn (3767); clip_full on long texts; accessions; "nothing more is claimed"
  when there is no annotation (3742).
- Outputs: gene-note section "Record".

## AN-26 Plate grids of a gene - vault.py:3833-3937 (prep_plates, _fmt_cpm, _fmt_w2, _grid, plates_text)
- Inputs: `atlas/effects` wells table (plate, well, is_dmso), `tensor/well_counts.npy` (N x G, memory-mapped, 3848),
  `tensor/well_umi.npy`, `atlas/effects/W2.npy` (N x G, memory-mapped, 3853), tables plates (unreliable).
- Formula: slot = `T.slot_from_well(well)` (1..96); per plate a 96-slot index, a later well with the same slot
  overwrites an earlier one, wells without a finite slot are not placed (3841-3843); CPM = well_counts x 1e6 /
  well_umi, NaN when umi <= 0 (3850); `cpmT`, `w2T` = gK x N float32 gene-major copies built in chunks of 2048 genes
  (3852-3858); per plate the nanmedian raw CPM of drug wells and of DMSO wells; W2 printed "%+.2f" when |W2| < 10
  else "%+.1f"; DMSO wells bold; "**unreliable plate**".
- Outputs: `Genes/<bucket>/<name> — plates.md` (8 x 12 grids per plate, raw CPM and W2).

## AN-27 Drug-drug cosine and nearest drugs - vault.py:3940-4002 (drug_notes)
- Inputs: `embed/drug_vectors.npy`, `embed/drugs.parquet`, `atlas/effects/DD_Az.npy`, `DD_beta.npy`.
- Formula: U = rows of drug vectors divided by their norms; cc = U U^T row of the drug; order = `np.argsort(-cc,
  kind="stable")` over finite values (3984), ties in embed drugs order; why texts: "only N significant genes" when
  nsig < min_active, "no trustworthy dose", "vector dose flagged"; cap_keep(al, N_NEAR_DRUGS = 8) (3986). Drugs in
  sorted name order (3998); doses of a drug ordered by conc (3999).
- Outputs: drug-note section "Nearest drugs".

## AN-28 Drug annotations and extras - vault.py:4008-4060 (load_drug_extras)
- Inputs: MECH.drug_annotations (Tahoe targets, moa_fine, moa_broad; ChEMBL id, mechanisms, release),
  classes_by_drug and class_info (drug_classes.json), `embed/drug_similarity.parquet` (dd, rank; 50 per drug-dose),
  embed drugdoses resembles_note, salt_form_alert, `validation/line_controls.csv`, `validation/control_sets.csv`
  (best_dd_up_without_tl).
- Computation: drug_similarity sorted by (dd, rank) (4037); an exception reading annotations gives MECH.NOT_LOADED
  texts (4022-4027).
- Outputs: inputs of AN-29 and AN-30.

## AN-29 Per-dose notes, similar drug-doses, line controls, annotations - vault.py:4062-4236
- per_dose_notes: tier "artifact" -> "⚠ Like a neighbouring well" (an artifact flag), other tiers as notes;
  "Resembles another class: ..." (4085); selective lines (sel_z >= 3 among drug-doses with >= 20 significant genes);
  "Organs enriched"; "Comparison groups that explain them" (direction/selectivity.parquet).
- similar_block: the first N_SIMILAR = 10 of the 50 stored neighbours per drug-dose (rank order), KEEP_Z, noise-class
  RNA count, "first other drug-doses in row order, not a ranking", same_salt_base column (4147), classes, flags.
- line_controls_block: controls of validation/line_controls.csv whose drug matches (`x.strip().startswith(f"{d} ")`
  over best_dd_up, 4183); AUROC, p, AUROC (response strength), selective lines; text "a known line-selective
  response"; translation-inhibitor text "raises many short-lived mRNAs whatever their pathway" (4187).
- annotations_block: Tahoe text verbatim and ChEMBL side by side; "⚠ The two annotations disagree: ..." from
  annotation_alert (4230); mechanism classes with sources.
- Outputs: drug-note sections per dose, "Similar drug-doses", "Line controls", "Annotations".

## AN-30 Drug note - vault.py:4238-4476 (drug_note)
- Frontmatter: drug, type, salt_base (tables value or `T.salt_base(d)`), targets, moa_fine, moa_broad, approved,
  chembl_id, chembl_mechanisms, classes, annotation_alert, doses, best_dose, max_sig_genes; tags moa/<broad>,
  annotations-disagree.
- At a glance: lowest active dose = the lowest dose with >= 10 significant genes (min_active); flags by dose.
- Doses table: n_sig, S_PHASE, G2M_PHASE and PROTEASOME module z, replicate_r, cells_log2_vs_plate, flags.
- Genes per dose: rows with q < Q_CUT and |lfc| >= LFC_MIN ordered by `np.argsort(-sgn x z, kind="stable")` (4349);
  cap_keep(N_GENES_DOSE = 12) (4351); NB_CLEARED shown as "the neighbour does not move this gene"; the first
  cell-cycle text only (cc_[:1], 4369).
- Modules it moves: z = mod_z[:, i]; order `np.argsort(-z)` (default quicksort, 4390); the first 3 with z >= 2 and
  the last 3 with z <= -2, "(k of N)" (4392-4396).
- In which cell lines: Az = DD_Az[i]; depleted = lines with Az <= -3 in ascending order (quicksort, 4412), first 5
  with "(k of N)"; β = DD_beta[i] shown only when dd_nsig >= 20: k = min(4, len//2) strongest and min(3, k) weakest,
  "(k of N lines)" (4419-4428).
- Nearest drugs (AN-27) with moa_fine in the list; "Read its neighbours with that in mind" (4451).
- Outputs: `Drugs/<drug> (drug).md`.

## AN-31 Line note inputs - vault.py:4479-4525 (line_notes)
- Inputs: tables lines, `tensor` line CPM (baseline_cpm, gK x L), expression mask, line_effects counts (all and
  clean), `embed/components.parquet`, `embed/line_response_vectors.npy`, `tables/drug_line_response.parquet`,
  direction info (heavily mutated lines).
- Computation: `med[c]` = nanmedian of baseline_cpm over lines; drug_line_response rows kept only where selective is
  True, ordered by (line, -sel_z) (4517).
- Outputs: inputs of AN-32.

## AN-32 Line note - vault.py:4527-4756 (sec_line_selective, _depleted_text, line_note)
- Frontmatter: line, organ, tp53, drivers, n_dd_depleted, median_response (round 3), tag organ/<organ>.
- "Heavily mutated" text when the line has 15 or more recorded driver alterations (4598).
- Table: drivers, wells usable, "Genes it measures (expresses above the ambient level)".
- Selective drug-doses: rows of drug_line_response for the line, "responds out of proportion".
- Depleted: Az <= -3 ordered ascending by `np.argsort(..., kind="stable")` (4610), cap_keep(~clean, 12) (4613);
  `_depleted_text` counts leave out drug-doses whose flags make abundance untrustworthy (4575).
- Response strength β: drug-doses with dd_nsig >= 20; k = min(8, len//2) strongest and weakest, each half capped with
  cap_keep(~clean_dd, k) (4637).
- Genes it moves most: the first 12 by all count (va) plus the first 12 by clean count (vc) not already listed,
  ordered by (-va, -vc, i) (4670-4673).
- Own level: ratio = log2((base + 1) / (med + 1)) (4683); high: ratio >= 1 and base >= 10 CPM; low: ratio <= -1,
  med >= 20 and not expressed in the line (4684-4687); alerts "noise-class RNA", "only ambient RNA here";
  cap_keep(why, N_OWN_LEVEL = 15) (4696); text "deletion, silencing or lineage".
- In the vector space: per component the sensitivity s; "Weak here (< 0.7)" and "Strong here (> 1.5)", first 4 each
  with kofn (4724-4732); component genes pos[:4] / neg[:4] with "(4 of N)" (4721-4722); "programme".
- Outputs: `Cell lines/<cell> (line).md`.

## AN-33 Plate note - vault.py:4759-4842 (plate_notes, plate_note)
- Inputs: effects wells, `atlas/sample_map.csv`, `atlas/effects/failed_wells.csv`, tables plates.
- Computation: frontmatter plate, unreliable, plate_factor (round 3), failed_wells; "⚠ **unreliable** (its replicate
  wells do not reproduce)" or "reliable"; per well flags DMSO, "unreliable plate", "position not correctable", "not
  used in its drug-dose", "low cells" when cells_log2_vs_plate < -1 and not DMSO (computed here, 4802-4804);
  sample-map wells not in the effects wells: "failed (excluded)" when listed in failed_wells, else "not analysed";
  DMSO = `str(drug).upper().startswith("DMSO")` (4811); dose "%.6g"; wells without a finite slot skipped; layout
  grid names cut to 10 characters; wells table sorted by slot (4829).
- Outputs: `Plates/Plate NN.md`.

## AN-34 Module note - vault.py:4845-5037 (module_notes, module_note, module_label_lines)
- Computation: + and − arm members ordered by (-|axis_proj|, c) (4863-4864); frontmatter module, label,
  label_source, label_alert; enrichment rows with q < 0.05 ordered by q, first 8 (head(8)) with kofn (4888-4889);
  drugs that move it: |z| >= 1 ordered by `np.argsort(-z, kind="stable")` (4901), cap_keep(dd_artifact, N_MOD_DRUGS =
  10) (4906); responsive lines; candidate new members from novel_members.csv ordered by mean_cos descending (stable),
  one row per col, cap_keep(why, N_CANDIDATES = 15) (4931-4944); arm tables with the annotation name;
  module_label_lines: label strong/weak (label_q above 0.01 = weak), "Why weak", best set, "Driven by:" label_drugs,
  lineage organs, "Y-chromosome genes (expressed only in lines from male donors)", read-sharing, "Moves with"
  covariate_tag and cov_*_r.
- Outputs: `Modules/Module NNN.md`.

## AN-35 Module canvas - vault.py:5039-5089 (canvas)
- Formula: xy = nodal-map positions of the members; a non-finite position is replaced by the nanmean of the finite
  ones (0 when none); span = max extent (>= 1e-9); scale = max(CANVAS_SPAN = 3000, sqrt(n x NODE_W x NODE_H x 3)) /
  span with NODE_W = 180, NODE_H = 50; grid cell 200 x 70; nodes placed in order (-|axis_proj|, c) at the nearest free
  grid cell found by a square-ring search of radius 0..199, candidates ordered by (squared distance, cell); colour
  "4" (green) for the + arm, "1" (red) for the − arm (5074); edges sorted, label "+" / "−" by sign; legend text "the
  arms move opposite".
- Outputs: `Modules/Module NNN.canvas` (JSON Canvas).

## AN-36 Index notes - vault.py:5091-5172 (_letter, index_notes)
- Genes by letter: first character of the label upper-cased (non-letters grouped), entries sorted by (label lower,
  c) (5107); groups ordered (single-character keys first, then key) (5106); packed by `_chunks` into notes of at most
  GENES_PER_INDEX = 1000 genes.
- Genes by module: modules in order, arms ordered by (-|axis_proj|, c) (5139).
- Drugs by mechanism: Tahoe moa_broad / moa_fine groups ("unknown" when empty), drugs sorted by name with max_sig
  (5156).
- Lines by organ: per organ, lines sorted by cell_name, with TP53 and drivers (5169).
- Outputs: `Indexes/Genes by letter*.md`, `Indexes/Genes by module.md`, `Indexes/Drugs by mechanism.md`,
  `Indexes/Lines by organ.md`.

## AN-37 Genes below the detection limit - vault.py:5174-5208 (below_detection)
- Inputs: `atlas/file_index.json` gene files; Tahoe gene metadata (token_id, gene_symbol, ensembl_id) via
  `T.read_tables`.
- Formula: rows whose token_id is not among the effects tokens `R.token`; name = gene_symbol else ensembl_id; sorted by
  (lower, name) (5195); grouped by first letter; NAMES_PER_INDEX = 5000 per note; text "too few counts ... no note and
  no effects".
- Outputs: `Indexes/Genes below the detection limit*.md`.

## AN-38 Paths index - vault.py:5210-5224 (paths_index)
- Output: `.tahoemap-paths.json` = {generated_by, version, root "vault", site_url, gene {col: path}, plates {col:
  path}, drug {name: path}, line {line: path}, module {m: path}, plate {plate: path}}, sort_keys, indent 0. The
  explorer (explorer.py:1094-1112) links each page to its note with it.

## AN-39 Home - vault.py:5227-5372 (home)
- Computation: n_written (seed fragments used); stage stamps "v<version>, <finished>" per stage (5238); counts of
  neighbour tiers (only tier "artifact" is an artifact flag), translation-inhibitor drug-doses, drugs whose
  annotations disagree, pair counts, direction grades, literature counts; Concepts list (seed notes and the
  direction note, 5311); validation summary from metrics.json: control sets scored, median AUROC (signed cos), number
  with AUROC >= 0.6 (5320-5322), module label counts, "Novel candidate relations", opposite-arm tests ops[:3] "(expect
  < 0)" with "(3 of N ...)" (5332-5338); largest modules: HOME_MODULES = 12 ordered by (n_genes desc, module), with
  ARM_NAMES = 4 names per arm (5344); registry downloads; "Honesty ledger" (5369).
- Outputs: `Home.md`.

## AN-40 How to read, words section, literature how-to - vault.py:5374-5402, 5533-5842
- HOW_TO_READ (5533-5749): fixed prose template with run numbers filled in; words_section (5752-5816): one line per
  word of the run (neighbour tiers, class, poison classes, lineage pair, same locus, programme, TP53, module label
  strength); LIT_HOWTO (5819-5842).
- Outputs: `How to read this vault.md`.

## AN-41 Obsidian configuration - vault.py:5404-5470 (obsidian)
- `merge(name, base, merge_fn)`: an existing file is read and passed through merge_fn, a missing or unreadable one is
  replaced by base; written through a .tmp file and replace_file only when changed.
- app.json: userIgnoreFilters gets `/ — plates\.md$/` (plates notes left out of search, the quick switcher and link
  suggestions), appended to the user's list (5407, 5424-5433). graph.json (only when absent): search filter
  `-path:"Indexes" -path:"Plates" -path:"Cell lines" -file:"— plates" -file:"Home" -file:"How to read this vault"
  -file:"Probable direction"`, hideUnresolved True, showOrphans False, colour groups for Drugs, Modules, Concepts
  (5435-5444). types.json: the frontmatter property types, added where the user's file lacks them (5445-5466).
  core-plugins.json (only when absent).
- Outputs: `.obsidian/app.json`, `graph.json`, `types.json`, `core-plugins.json`.

## AN-42 Stage entry - vault.py:5845-5863 (run)
- `warnings.filterwarnings("ignore", category=RuntimeWarning)` (5850, process-wide and never undone); `np.errstate(all=
  "ignore")` around build (5853); info minutes = wall time; CM.stamp_stage("vault", VERSION = 9, info).
- Outputs: `stages/vault.json`.

## AN-43 The written layer - tahoemap/vault_seed/
- README.md: the rules for writing fragments ("people, and agents working for them"; wikilinks; "Never invent a
  citation"); says the 105 gene fragments and the concept notes were written for the earlier MG53/p53 study.
- notes/*.md (10 files): copied verbatim into `Concepts/` by write_concepts (2231-2247).
- genes/*.md (105 files, sections "In one line", "What it is", "What is uncertain", "References"): spliced into the
  gene note of that symbol by load_fragments (2222) and gene_note (AN-16).
- Outputs: `Concepts/<title>.md`; the written block of 105 gene notes; tag `written`; Home n_written.

# Part 2 - Items

One item per place that conflicts with the user's requests (brief section 1), the decisions D1-D5 or the rules
A1-A6, plus KEEP items where a rule is touched but the code already meets it. Each item gives what the code does (key
line quoted), the rule, the proposed disposition and the owning area. There is no 'vault' area: the vault is a
surface, so its own fixes belong to `surfaces`; a fix that has to be made in the stage that writes the value belongs to
that stage's area, and the vault then only reads it. CORE-nn refers to plan/spec/audit/core.md.

## vault.py - module text, imports and constants

### VAULT-01 — C1 — tahoemap/vault.py:1-162
- Code: the module docstring and the VERSION history comments: "Probable direction (the direction stage ...)",
  "'novel candidate' is shown only when ...", "a drug-dose with an artifact flag", "'cell-cycle shift, explains ~60%
  of this change'", "a list capped at N shows the N strongest and any of the N strongest without an alert",
  "TP53 'not recorded (presumed wild type, not confirmed)'", "'vs DMSO (rough)' (a sign check)", "the lines that
  respond out of proportion", "Literature reviews (optional; tahoemap/review ...)"; constant comments at 175-190
  ("+ the strongest unflagged", "'both halves' = same sign in two random halves of the compounds").
- Rule: A5 (no interpretation words, also in docstrings: brief section 4 lesson), D3 (literature layer).
- Disposition: NUMBERS-ONLY - rewrite the docstring and comments as a list of inputs, selections, orders, caps and
  outputs, with the numeric definition of every column; no "probable", "novel", "clean", "rough", "strongest
  unflagged", "presumed", "respond out of proportion". Area: surfaces.

### VAULT-02 — C9 — tahoemap/vault.py:135
- Code: `from . import direction_view as DV` at module top, and some 35 DV names used in the body (DV.load, rows,
  edges, groups, info, controls, counts, for_drugdose, drug_targets, control_alerts, GRADES, KINDS, KIND_SHORT,
  KIND_WORDS, DRUGDOSE_TARGETS, SELECTIVITY, MIXED, CAVEAT, CAVEAT_SHORT, CONTROLS_CAVEAT, grade_legend,
  caveat_header, caveat_lines, counts_text, more_text, alert_short, notes_short, support_short, q_text, sign_text,
  kind_text, source_text, alert_reasons, note_reasons, support_reasons, _labels).
- Rule: brief 3.5 (direction.py / direction_view.py are replaced by comparisons.py / comparisons_view.py; the first
  attempt broke vault, html_map and query when comparisons landed in round 5 and the vault converted in round 6).
- Disposition: FIX - the comparisons package (round 5) keeps `direction_view` importable with every name above until
  the vault converts in round 6; the vault then imports comparisons_view and drops every DV name in one change.
  Area: surfaces (conversion); comparisons keeps the shim.

### VAULT-03 — C6 — tahoemap/vault.py:145
- Code: `from .review.verify import ITEM_SECTIONS, drop_self_check as _verify_drop_self_check`.
- Rule: D3 (tahoemap/review is deleted); brief 3.5 lesson (a top-level import of a deleted module breaks the stage).
- Disposition: DELETE - the import goes in the same commit as the deletion of tahoemap/review and of the review
  block (VAULT items on 756-1339); `import tahoemap.vault` must succeed with the review folder absent (a deletion
  check treats a folder holding only __pycache__ as absent). Area: surfaces.

### VAULT-04 — C6 — tahoemap/vault.py:165, 191-197
- Code: `SEED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vault_seed")`; `OLD_STUDY_RE =
  re.compile(r"regulon|activity score|\brank\b|this batch|the association|MG53", re.I)`; `OLD_STUDY_NOTE = ("> [!note]
  Written for the earlier MG53/p53 study\n" ...`.
- Rule: D3 (vault_seed prose removed), user request "I do not want an AI to be re-adding things", A1/A6 (a text
  pattern decides what a note shows).
- Disposition: DELETE - SEED_DIR, OLD_STUDY_RE and OLD_STUDY_NOTE are removed with vault_seed. Area: surfaces.

### VAULT-05 — C1 — tahoemap/vault.py:215-218
- Code: `DIR_NOTE = "Probable direction"`; `DIR_NOT_RUN = ("The direction stage has not run on this output: ...`.
- Rule: A5 ("probable"), D2, brief 3.5.
- Disposition: DELETE - the note title, the fixed name in assign_names (1680), the graph.json filter
  `-file:"Probable direction"` (5437) and DIR_NOT_RUN go; a comparisons definition note, if any, has a plain title
  (e.g. "Comparisons") and numeric definitions only. Area: surfaces.

### VAULT-06 — C4 — tahoemap/vault.py:219, 4795-4815
- Code: `WELL_ALERTS = ("unreliable plate", "position not correctable", "not used in its drug-dose", "failed
  (excluded)")`; in plate_note: `fl = ["failed (excluded)" if str(r.well) in failed else "not analysed"]` for
  sample-map wells the effects stage left out; plate-note text "Failed wells (excluded: < 1/8 of the plate's typical
  cells while the drug did fine elsewhere)" (4783-4784).
- Rule: A4 (every well is written; CORE items on failed wells), A3 (flags as flag ids), A5 ("unreliable").
- Disposition: FLAG - the plate note lists every well with its values; the four texts become flag ids from
  flags_registry.json shown in the well's Flags cell; "excluded" and "not analysed" disappear once the effects stage
  keeps every well. Area: surfaces.

### VAULT-07 — C1 — tahoemap/vault.py:221
- Code: `EVIDENCE_ALERT = {"one half": "one half only", "not reproduced": "not reproduced"}`: relations' evidence
  category (from REL.REPRO_MIN = 0.2, REL.ONE_HALF = 0.5, REL.REPRO_FDR = 0.10) printed as an alert in partner rows.
- Rule: A5 (a category word in place of numbers), A3 (thresholded category used as an alert).
- Disposition: NUMBERS-ONLY - the partner table prints cos in each half and fdr; the category becomes a flag id of
  the registry, shown only in the Flags cell. Area: surfaces.

### VAULT-08 — C6 — tahoemap/vault.py:222
- Code: `SET_LABEL_SOURCES = ("control", "hallmark", "reactome")   # validate: a gene-set label`.
- Rule: brief 3.6 (control_sets.json lists are AI-compiled, off by default), A2 (labels are cross-references).
- Disposition: OPTION-OFF - module labels of source "control" appear only with `--with-suite-lists`, marked as suite
  lists; hallmark / reactome labels are xref fields read through xref_registry. Area: validate-genotype.

### VAULT-09 — C2 — tahoemap/vault.py:198, 355, 1776-1785
- Code: `MAX_TEXT = 500`; `clip_full(text, c)`: "A registry text cut at MAX_TEXT characters (clip_text: it then ends in
  ' …'), followed by where the full text is when it was cut."
- Rule: A4 (a cut text names where the full text is).
- Disposition: KEEP - the cut is marked and the full text's location is printed. Area: surfaces.

## vault.py - formatting

### VAULT-10 — C1 — tahoemap/vault.py:263-278
- Code: `fq(q)`: q == 0 prints `CM.Q_ZERO` ("< 1e-45"); q < 1e-3 prints "%.0e".
- Rule: brief section 4 lesson (q underflow: write log10_q beside q; print q via the log10 form); A4 (a value
  replaced by a bound).
- Disposition: FIX - print q from log10_q (tables writes it) as "1e-123", never as a bound. Area: surfaces.

### VAULT-11 — C4 — tahoemap/vault.py:296-309
- Code: `DMSO_MIN = math.log2(1.2)`; `if _finite(x) and abs(x) >= DMSO_MIN and np.sign(x) != np.sign(lfc): t += " ·
  other sign against DMSO"`.
- Rule: A3 (a flag rule and its threshold evaluated in the surface; flag thresholds are read only inside
  FLAG_FUNCTIONS, brief section 4 ft_scan lesson), A5.
- Disposition: FLAG - the sign disagreement is a registry flag computed by the tables stage beside lfc_vs_dmso; the
  vault prints the DMSO-referenced fold and the flag id only. Area: surfaces (flag rule: tables).

### VAULT-12 — C1 — tahoemap/vault.py:2588, 2618
- Code: column header `"vs DMSO (rough)"` and the legend "vs DMSO (rough) = the same change measured against the
  plate's two DMSO wells ...".
- Rule: A5 ("rough" is a quality verdict).
- Disposition: NUMBERS-ONLY - header "fold vs vehicle wells" with the number of vehicle wells of the plate in the
  definition line. Area: surfaces.

### VAULT-13 — C1 — tahoemap/vault.py:320-330
- Code: `return "not recorded (presumed wild type, not confirmed)"`; repeated in the legend at 2725 and in
  words_section.
- Rule: A5 (an absent record read as a genotype), D2 (genotype is a cross-reference).
- Disposition: NUMBERS-ONLY - print "not recorded"; the TP53 field moves to the xref block (VAULT item on 2725).
  Area: surfaces.

### VAULT-14 — C1 — tahoemap/vault.py:429-460
- Code: `fshare(x)`; `f"{CC_FLAG}, explains {fshare(share)} of this change"` / `f"{CC_FLAG}, would explain all of this
  change"`.
- Rule: A5 ("explains" is a causal claim), A3 (flag text built from a value with a threshold 0.995).
- Disposition: NUMBERS-ONLY - print the value `cc_share = 0.60` in its own column; the flag id stays in the Flags
  cell without words glued to it. Area: surfaces.

### VAULT-15 — C4 — tahoemap/vault.py:439-460
- Code: `flag_parts(flags, cc_share)` splits the tokens into reasons (`t in CM.ARTIFACT_FLAGS`) and caveats; reasons
  give the "⚠" and decide the cap (cap_keep), caveats are text only.
- Rule: A3 (a two-level split of the flags decides marks, order and which rows are shown), CORE-03.
- Disposition: FLAG - one Flags cell lists every flag id with its registry level; no surface logic depends on the
  level. Area: surfaces.

### VAULT-16 — C1 — tahoemap/vault.py:481-490
- Code: `kind = f"{ALERT} an artifact flag" if t in CM.ARTIFACT_FLAGS else "a caveat, not an artifact flag"`.
- Rule: A5 ("artifact" is a verdict), A3.
- Disposition: NUMBERS-ONLY - the legend lists each flag id with the rule text and level from flags_registry.json
  (`flags.mask` templates), generated, no hand-written words. Area: surfaces.

### VAULT-17 — C4 — tahoemap/vault.py:463-514
- Code: `value_marks`, `after_value`, `flags_cell`: "⚠" is appended after the value in the value cell ("1.52× ⚠").
- Rule: A3 (flags written only into flag columns), brief section 4 lesson (flag text never glues a label to a word).
- Disposition: FLAG - values print bare; the mark and the flag ids go in a separate Flags column. Area: surfaces.

### VAULT-18 — C4 — tahoemap/vault.py:517-539
- Code: `def cap_keep(alert, n): ... return _cap_keep(alert, n)`; `shown_text`: "shown: the {n} strongest and the
  {extra} next strongest without an alert".
- Rule: A3 (which rows are written depends on flags), A4, A5 ("strongest"), CORE-08.
- Disposition: UNCAP - every capped list shows the first n rows by its numeric order only and states "k of N" with
  the location of the full list (the explorer route and the table file); the alert-dependent extras and the words
  "strongest without an alert" go. Call sites: VAULT items on 2450, 2497, 2575, 2869, 3986, 4351, 4613, 4637, 4696,
  4906, 4944. Area: surfaces.

### VAULT-19 — C2 — tahoemap/vault.py:235-260, 2292, 4587, 4773
- Code: `g3` (3 significant digits), `fz` ("%+.1f"); frontmatter `pooled_cpm` round 2, `plate_factor` round 3,
  `median_response` round 3.
- Rule: user request "as raw as possible" (rounded values in a reading surface).
- Disposition: KEEP - the notes are a reading surface; every rounded value links to the explorer and the table file
  where the stored value is; How to read states the rounding. Area: surfaces.

## vault.py - names, paths and files

### VAULT-20 — C3 — tahoemap/vault.py:543-559
- Code: `class Names`: on a case-insensitive clash the alt name, else `f"{name} ({i})"`, i counted in the order of
  addition; the order of addition is drugs sorted by name (1699), lines in line order, genes in column order.
- Rule: A6 (which entity gets the bare name is decided by name order or file order).
- Disposition: LABEL-FREE - a clash is resolved in keys.py order (gene_key, dd_key, line_key, plate_rank) and every
  clashing name carries a suffix (no bare winner), the clash marked in the note. Area: surfaces.

### VAULT-21 — C3 — tahoemap/vault.py:1702, 1705-1707
- Code: `self.gene_name = [N.add(R.label[c], alt=f"{R.label[c]} (gene {c})") for c in range(R.gK)]`;
  `self.sym_note.setdefault(R.sym[c], self.gene_name[c])`.
- Rule: A6 (the lowest column gets the bare symbol; duplicates get the column number, whose order comes from the
  effects stage).
- Disposition: LABEL-FREE - tokens that share a label all get "label (token t)" names, or the bare name goes to none;
  sym_note is deleted with resolve_written (D3). Area: surfaces.

### VAULT-22 — C7 — tahoemap/vault.py:1380-1390, 1703
- Code: `self.bucket = np.array([f"chr{c}" if c in CHROMS else "unplaced" for c in ch], dtype=object)`;
  `self.gene_path = [f"Genes/{R.bucket[c]}/{self.gene_name[c]}.md" ...]`.
- Rule: A2 (the path of every gene note, and of `.tahoemap-paths.json`, depends on a cross-reference: a reference
  run with or without annotations moves every note), A3.
- Disposition: XREF - the folder comes from a numeric key (e.g. blocks of gene_key rank) or one flat Genes folder;
  chromosome and position stay as xref frontmatter fields. Area: surfaces.

### VAULT-23 — C3 — tahoemap/vault.py:1709-1723
- Code: `m = re.search(r"(\d+)", p); num = int(m.group(1)) if m else i + 1; while num in used: num += 100`.
- Rule: A6 (plate numbers parsed from the plate label; clashes broken by list order).
- Disposition: LABEL-FREE - "Plate NN" numbers are keys.plate_rank + 1, tied plates marked; the Tahoe label is shown
  in the note. Area: surfaces.

### VAULT-24 — C9 — tahoemap/vault.py:577, 1683, 1692, 5505
- Code: `assert _pkey(path) not in self.keys, f"two notes at {rel}"`; `assert self.fixed[t] == t`; `assert name ==
  safe_filename(title)`; `assert b not in seen, f"two notes share the basename {b}: ..."`.
- Rule: hazard (assert statements are removed under `python -O`; the checks then pass silently).
- Disposition: FIX - raise RuntimeError with the same message. Area: surfaces.

### VAULT-25 — C9 — tahoemap/vault.py:622-646
- Code: `_clean_stale`: `os.remove(p)` for generated notes not written this run and `os.rmdir(dp)` for empty folders,
  unguarded; called after every note is written and before the manifest is replaced (5507-5513).
- Rule: hazard (Windows: a file held open by another program raises PermissionError; the stage then stops after
  writing the notes and before writing the manifest, and the next run's cleanup works from the old manifest).
- Disposition: FIX - catch OSError per file, report the paths not removed in the stage info, and write the manifest
  first. Area: surfaces.

### VAULT-26 — C9 — tahoemap/vault.py:650-670, 4022-4027
- Code: `_read_json` returns None on OSError/ValueError; `_columns`: `except Exception:  # noqa: BLE001 return
  set()`; load_drug_extras: `except Exception:` gives MECH.NOT_LOADED texts.
- Rule: hazard (a corrupt or unreadable input file reads as "not run" and the notes say a stage is missing; nothing
  is logged).
- Disposition: FIX - missing file and unreadable file are told apart; an unreadable file stops the stage with its
  path (or is logged and listed in the stage info). Area: surfaces.

### VAULT-27 — C9 — tahoemap/vault.py:680-693
- Code: `parse_dose_plates(text)` re-parses the formatted text "dose: plate well, ..." joined by " / " that the
  tables stage wrote for display.
- Rule: hazard (a format change in tables breaks the parse silently; a plate label with ": " or ", " splits wrongly).
- Disposition: SCHEMA - tables writes dose, plate and well as structured columns (schema.py FileSpec); the vault
  reads them. Area: tables.

### VAULT-28 — C2 — tahoemap/vault.py:5210-5224
- Code: `"gene": {str(c): self.gene_path[c] for c in range(R.gK)}` in `.tahoemap-paths.json`; explorer.py:1094-1112
  reads it.
- Rule: D5 (every gene token in every layer; the index covers kept gene columns only).
- Disposition: SCHEMA - the paths index has an entry for every token (its note or its index row), keyed by token id;
  the FileSpec names the keys; the explorer reader changes in the same round. Area: surfaces.

## vault.py - literature-review layer (D3)

### VAULT-29 — C6 — tahoemap/vault.py:756-1339
- Code: REVIEW_KINDS, LIT_CITES, LIT_HEADING, LIT_RENDER, RETRACTED_MARK, VERDICTS, `STRENGTH = {"established": 5,
  "contradicted": 4, "indirect": 3, "plausible": 2, "unexpected": 1}`, CHECK_STATUSES, VERIFIED, UNVERIFIED,
  CHECK_SHORT, CHECK_LONG, LIT_LINK_PREFIXES, `GENERIC_FOOTER = ("_AI-generated literature review ...`,
  review_fingerprint, connections_stale, retracted_cited, retracted_only, lit_status, pick_verdict, review_rank,
  one_verdict_per_partner, review_connections, md_text, citation_link, verdict_label, the sanitizer (1085-1328) and
  drop_self_check.
- Rule: D3 (the whole AI literature-review layer is removed), user request "I do not want an AI to be re-adding
  things", A5 (verdicts and their ranking are grades).
- Disposition: DELETE - the block goes with tahoemap/review; html_map.py:293 (V.review_connections,
  V.review_fingerprint, V.verdict_label) and tests/test_review.py convert or go in the same round. Area: surfaces.

### VAULT-30 — C6 — tahoemap/vault.py:808
- Code: `def review_fingerprint(out)` (sha256 of the review notes' names, sizes and mtimes plus connections.parquet and
  "render 4"), imported by cli.py:337 and cli.py:852 to redo the vault and the map when reviews change.
- Rule: D3.
- Disposition: DELETE - cli's stage plan drops the review fingerprint test. Area: contract (cli.py).

### VAULT-31 — C6 — tahoemap/vault.py:1836-2220
- Code: load_literature, lit_key, resolve_any, _run_link, lit_frontmatter, _verdict_text, lit_partner_cell, _plink,
  _verification_text, sec_literature ("AI-agent literature review ... read it as a lead").
- Rule: D3, A5.
- Disposition: DELETE - with the gene, drug and line notes' Literature sections and the lit frontmatter keys. Area:
  surfaces.

### VAULT-32 — C6 — tahoemap/vault.py:2872-2953
- Code: `if not any(lit.values()):  # the Literature column only where a shown partner has one`; `L += table(["Gene",
  "cos", "Halves", "Evidence", "fdr", "Notes"] + (["Literature"] if lit else []), ...`; "*Literature = the connection
  verdict of the AI-agent literature review of this gene ...".
- Rule: D3, A5 (verdict words in a numeric table).
- Disposition: DELETE. Area: surfaces.

### VAULT-33 — C6 — tahoemap/vault.py:5292-5300, 5819-5842
- Code: Home row `"| Literature reviews (AI agents; `review/`) | "`; `LIT_HOWTO = """## What the literature says
  (AI-agent reviews)`.
- Rule: D3.
- Disposition: DELETE. Area: surfaces.

### VAULT-34 — C6 — tahoemap/vault.py:5514-5529
- Code: build info keys "concept_notes", "fragments_spliced", "fragments_marked_earlier_study",
  "fragments_available", "literature_notes", "literature_partner_cells", "direction_arrows", "review".
- Rule: D3, D2; contract (stamp keys are part of the stage's FileSpec).
- Disposition: SCHEMA - the keys go; the vault stamp's FileSpec lists the remaining keys and marks "minutes",
  "unchanged", "written", "stale_removed", "mb" and the *_kb_* keys as volatile by exact name. Area: surfaces.

## vault.py - the written layer (D3)

### VAULT-35 — C6 — tahoemap/vault.py:2222-2247
- Code: `load_fragments` reads `vault_seed/genes/*.md`; `write_concepts`: `self.W.write(f"Concepts/{name}.md", text)`
  for every seed note.
- Rule: D3, user request "I do not want an AI to be re-adding things".
- Disposition: DELETE. Area: surfaces.

### VAULT-36 — C6 — tahoemap/vault.py:1684-1693
- Code: `nd = os.path.join(SEED_DIR, "notes")` ... `self.seed_notes[title] = name` in assign_names.
- Rule: D3.
- Disposition: DELETE. Area: surfaces.

### VAULT-37 — C6 — tahoemap/vault.py:1813-1834
- Code: `resolve_written(text)`: [[SYMBOL]] links of written text resolved to `sym_note` (the first column of the
  symbol).
- Rule: D3; A6 (the first column wins).
- Disposition: DELETE. Area: surfaces.

### VAULT-38 — C6 — tahoemap/vault.py:2265-2343
- Code: gene_note: tag "written"; the fragment spliced under the title, with OLD_STUDY_NOTE when it matches
  OLD_STUDY_RE; `"No written note yet: write `tahoemap/vault_seed/genes/{safe_filename(sym)}.md` and rerun "` (2335).
- Rule: D3, user request "I do not want an AI to be re-adding things".
- Disposition: DELETE - the Sources section keeps only the registry sources of the record. Area: surfaces.

### VAULT-39 — C6 — tahoemap/vault.py:5230, 5241, 5311, 5369
- Code: `n_written = sum(1 for c in range(R.gK) if R.sym[c] in self.fragments)`; "The reading room of a **tahoemap**
  run on [[Tahoe-100M]]"; `"- " + ", ".join(f"[[{n}]]" for n in sorted(self.seed_notes.values()))`; `"## Honesty
  ledger"` linking [[Corrections and retractions]].
- Rule: D3.
- Disposition: DELETE - the counts, the Concepts list, the ledger and the links to seed notes. Area: surfaces.

### VAULT-40 — C6 — tahoemap/vault.py:5533-5749
- Code: HOW_TO_READ paragraphs on the written layer and links `[[Tahoe-100M]]`, `[[FDR calibration and the inflated
  null]]`, `[[Readthrough spillover]]` (5677).
- Rule: D3.
- Disposition: DELETE - the paragraphs and links; How to read is generated from schema and registry definitions
  (VAULT items on HOW_TO_READ). Area: surfaces.

## vault.py - direction (D2, A5)

### VAULT-41 — C1 — tahoemap/vault.py:1627-1660, 2957-3020
- Code: `DIR_STR = ("source", "target", "target_type", "kind", "grade", "mechanism", ...)`; `DIR_NUM = ("source_col",
  "target_col", "target_dd", "sign", ...)`; direction_positions; load_direction.
- Rule: D2 (no arrows, signs or grades), A5 ("mechanism", grades), brief 3.5.
- Disposition: DELETE - replaced by a reader of comparisons_view that carries the comparisons' numbers (statistic,
  p, q, twins) and no grade, sign verdict or mechanism. Area: surfaces.

### VAULT-42 — C3 — tahoemap/vault.py:3012
- Code: `out = {line_ix[x] for x in txt.split(", ") if x in line_ix}`: the lines of a comparison group recovered by
  parsing a text of line names.
- Rule: A6 / A1 (group membership read from label text; a line name with ", " or a renamed line changes membership).
- Disposition: LABEL-FREE - comparisons writes the member line indexes (or keys) as a list column; the surface reads
  that. Area: comparisons.

### VAULT-43 — C1 — tahoemap/vault.py:3051-3102
- Code: `_dir_false`, `_dir_effect`: "respond 0.5× as strongly", "respond the other way", DV.MIXED "rises at some
  drug-doses, falls at others", "lower / higher at baseline", "direction clear".
- Rule: A5, D2.
- Disposition: DELETE. Area: surfaces.

### VAULT-44 — C1 — tahoemap/vault.py:3103-3262
- Code: `_dir_words`, `_dir_table` (headers "Grade", "Direction (probable)"), `_dir_list` (`keep = cap_keep(al, n)`,
  3152), `_dir_intro`, `dir_glance` ("Probable direction (from the cell lines, not proof of direct regulation)"),
  `gene_tests_text`, `sec_direction`.
- Rule: A5, D2, A3 (cap_keep).
- Disposition: DELETE - a comparisons section, if kept, prints the comparison rows' numbers with "k of N" by numeric
  order only. Area: surfaces.

### VAULT-45 — C7 — tahoemap/vault.py:3264-3310
- Code: sec_direction_drug: `keys = {d.lower(), str(T.salt_base(d)).lower()}`; `ok = any(k in keys for x in sup for
  k in (x.lower(), str(T.salt_base(x)).lower()))`; "Its targets: what acting on them probably does"; "moves it that
  way too" / "does not move it that way".
- Rule: D2 (drug-target comparisons go to an xref table with no arrows, signs or grades), A1 (name matching), A5.
- Disposition: XREF - the drug note links the xref drug-target table rows of the drug (numbers only); no name
  matching in the surface. Area: reference-xref.

### VAULT-46 — C3 — tahoemap/vault.py:3311-3317
- Code: `_dir_group_rank`: groups sorted by (-n, best grade, gene name lower, description).
- Rule: A6 (ties broken by gene names), A5 (grade as an order key).
- Disposition: DELETE with the direction line section; a successor orders by a numeric statistic with keys.py ties
  marked. Area: surfaces.

### VAULT-47 — C7 — tahoemap/vault.py:3319-3428
- Code: `_dir_group_cells`, `_dir_group_genes` (names cut at N_DIR_NAMES = 8 with k of N), `_dir_hidden`,
  `sec_direction_line`: "recorded driver alterations", "natural knockouts", groups need >= 3 altered and >= 3 without;
  `keep = cap_keep(al, N_DIR_LINE)` (3371, 3397).
- Rule: D2 (genotype comparisons go to a separate xref table), A5 ("driver", "knockout"), A3 (cap_keep).
- Disposition: XREF - the line note links the line's rows of the xref genotype table (numbers only, no arrows).
  Area: validate-genotype.

### VAULT-48 — C6 — tahoemap/vault.py:3429-3486
- Code: `_dir_label_family` (regexes on label text), `_dir_positive`: positive controls "known biology that has to
  come back"; `per = sorted(v["per_gene"], key=lambda x: (x.get("rank") ...))`.
- Rule: brief 3.6 (curated control lists off by default), A1 (label-family regexes), A5.
- Disposition: OPTION-OFF - control results appear only with `--with-suite-lists`, in the xref layer, as numbers.
  Area: comparisons.

### VAULT-49 — C1 — tahoemap/vault.py:3487-3670
- Code: `direction_note` writes Concepts/Probable direction.md: "Which gene probably acts on which", the
  CDKN1A / MDM2 / TP53 example, sign words raises / lowers / strengthens / weakens, "protects the cells", "how much
  to trust it", `bad = expected_false >= 0.5 * n` -> "about half or more may be false: read them as leads", "random
  groups do as well as the recorded ones".
- Rule: A5, D2, A3 (a 0.5 threshold decides a sentence).
- Disposition: DELETE. Area: surfaces.

### VAULT-50 — C1 — tahoemap/vault.py:2298-2299, 5449-5450
- Code: frontmatter `direction_upstream`, `direction_downstream`; types.json `"direction_upstream": "number",
  "direction_downstream": "number"`; Home direction-grade rows.
- Rule: D2, A5.
- Disposition: DELETE. Area: surfaces.

## vault.py - loading (Run)

### VAULT-51 — C4 — tahoemap/vault.py:1405
- Code: `self.dd_artifact = np.array([CM.has_artifact(f) for f in self.dd_flags])   # the flags of record`.
- Rule: A3 (used to choose predictions, caps, extras and module drug lists), CORE-03.
- Disposition: FLAG - dd_artifact is no longer a selector anywhere in the vault; flags print only in Flags cells.
  Area: surfaces.

### VAULT-52 — C7 — tahoemap/vault.py:1360-1390
- Code: `ann = _read(os.path.join(out, "reference", "annotations.parquet"))`; `gs = _read(os.path.join(out,
  "reference", "gene_sets.parquet"), ...)`; `self.hgnc_status = ...`.
- Rule: A2 (cross-references go through xref_registry.py; the surface reads reference files directly).
- Disposition: XREF - the vault reads annotations and gene sets through the xref registry's reader and shows them only
  in blocks labelled as cross-references. Area: surfaces.

### VAULT-53 — C2 — tahoemap/vault.py:1345-1360, 2250-2260
- Code: gK = effects genes of kind "gene"; `gene_notes` writes one note per column 0..gK-1.
- Rule: D5 (every gene token in every layer; tokens with zero reads flagged 'no reads in the source').
- Disposition: FIX - every token has a gene note (or an index row with its values when the token has no reads),
  with the flag 'no reads in the source' for zero-read tokens. Area: surfaces.

### VAULT-54 — C4 — tahoemap/vault.py:183-185, 1436-1443
- Code: `self.line_z = float(ti["line_z_threshold"]) if self.line_z_calibrated else LINE_Z_FALLBACK` (4.0);
  `self.line_fold = 2.0 ** float(ti.get("line_fold_min", LINE_FOLD_FALLBACK) ...)` (log2 1.5).
- Rule: A3 (a cut that decides which values are shown, with a threshold literal outside FLAG_FUNCTIONS; brief
  section 4 ft_scan lesson), A4.
- Disposition: FIX - no fallback constant in the vault; the per-line cut is read from tables info (or the flags
  registry) and used only to print its flag. Area: surfaces.

### VAULT-55 — C4 — tahoemap/vault.py:1445-1446
- Code: `self.cc_safety = float(cc["safety_factor"]) if _finite(...) else 2.0`; `self.cc_max = ... else 0.5`.
- Rule: A3 (flag thresholds duplicated outside FLAG_FUNCTIONS).
- Disposition: FIX - the cell-cycle rule's numbers are read from flags_registry.json only for the legend; no default
  literal. Area: surfaces.

### VAULT-56 — C4 — tahoemap/vault.py:1470-1474
- Code: `self.mod_opp[m] = bool(r["arms_opposite"])` else `self.mod_opp[m] = int(r.get("n_minus", 0) or 0) > 0`.
- Rule: A5 / A3 (the fallback states "the arms move opposite" from a count; the text and the canvas legend depend on
  it).
- Disposition: FIX - print the graph stage's mean cos between arms and n_minus; no fallback verdict. Area: surfaces.

### VAULT-57 — C8 — tahoemap/vault.py:1516
- Code: `o = np.lexsort((-de["z"].to_numpy(dtype=float), de["col"].to_numpy()))`: equal z keep the file order.
- Rule: A6 (ties by file order).
- Disposition: LABEL-FREE - secondary key dd_key (keys.py), ties marked. Area: surfaces.

### VAULT-58 — C8 — tahoemap/vault.py:1572
- Code: `o = np.lexsort((-np.abs(dlt["z"].to_numpy(dtype=float)), dlt["col"].to_numpy()))`.
- Rule: A6.
- Disposition: LABEL-FREE - secondary keys dd_key then line_key, ties marked. Area: surfaces.

### VAULT-59 — C9 — tahoemap/vault.py:1503-1520
- Code: `tables/drug_effects.parquet` read whole (all columns, all genes) into memory, then lexsorted.
- Rule: hazard (memory at real size; with A4 and D5 every (token, drug-dose) row is written: 62,713 x 1,131 = 70.9 M
  rows with object columns flags, lines_up, lines_down, pattern_*), brief 2 (`--memory-gb`).
- Disposition: FIX - read per gene by row groups or filters (the table is sorted by col), counted in mem_need. Area:
  surfaces.

## vault.py - predictions

### VAULT-60 — C4 — tahoemap/vault.py:1597-1622
- Code: `ok_dd = ~self.dd_artifact`; `t, v = ends(np.where(ok_dd[None, :], P, -sgn * np.inf), kc, sgn)` (the "clean"
  top 5 per gene).
- Rule: A3 (a second list made by leaving out flagged drug-doses).
- Disposition: FLAG - one top list by predicted z, with flags in a column. Area: surfaces.

### VAULT-61 — C8 — tahoemap/vault.py:1610-1611
- Code: `t = np.argpartition(-sgn * P, k - 1, axis=1)[:, :k]`; `np.argsort(-sgn * np.take_along_axis(P, t, 1),
  axis=1)` (default quicksort, not stable).
- Rule: A6 (ties resolved arbitrarily; which tied drug-dose enters the top 5 is unspecified).
- Disposition: LABEL-FREE - order by (value, dd_key) with a stable sort; ties at the cut marked. Area: surfaces.

### VAULT-62 — C9 — tahoemap/vault.py:1623, 3848, 3853
- Code: `self.DD_z = np.load(..."DD_z.npy"), mmap_mode="r")`; `wc = np.load(..."well_counts.npy"), mmap_mode="r")`;
  `W2 = np.load(..."W2.npy"), mmap_mode="r")`; never closed.
- Rule: brief 2 and section 4 (Windows: memory maps closed before a rename or delete of the file, e.g. a rerun of
  effects or tensor in the same process).
- Disposition: FIX - close each map (`m._mmap.close()` through a common helper) when its use ends. Area: surfaces.

### VAULT-63 — C2 — tahoemap/vault.py:177, 3715-3728
- Code: `N_PRED = 5`; the predictions table shows the top 5 per sign of the predicted z, without "k of N".
- Rule: A4 (capped list without "k of N" and the location of the full row).
- Disposition: UNCAP - "5 of Dn" with the location of the full prediction row (explorer route; embed vectors).
  Area: surfaces.

### VAULT-64 — C3 — tahoemap/vault.py:3721
- Code: `for j, dd in enumerate(sorted(cand, key=lambda k: (-sgn * cand[k], k)))`: ties by drug-dose index.
- Rule: A6.
- Disposition: LABEL-FREE - ties by dd_key, marked. Area: surfaces.

### VAULT-65 — C1 — tahoemap/vault.py:3706-3710, 5690-5694
- Code: "... may come from what the drug-dose did to the cells"; "Agreement means the gene follows the programme it
  shares with its neighbours".
- Rule: A5.
- Disposition: NUMBERS-ONLY - the definition of predicted z (formula) and observed z only. Area: surfaces.

## vault.py - gene note

### VAULT-66 — C4 — tahoemap/vault.py:2280-2300, 5448
- Code: tags "noise-rna", "not-in-vector-space", "evidence-flagged-only"; frontmatter `"n_dd_up_clean":
  num("n_dd_up_clean"), "n_dd_down_clean": num("n_dd_down_clean")`.
- Rule: A5 ("clean"), A3 (counts that leave flagged rows out are presented as values).
- Disposition: FLAG - frontmatter keeps n_dd_up / n_dd_down and a flag tally per flag id (e.g. `n_dd_up_flag_<id>`);
  the flag tags stay as tags named by flag id; "noise-rna" follows the registry name. Area: surfaces.

### VAULT-67 — C7 — tahoemap/vault.py:2289-2300
- Code: frontmatter `ensembl_id`, `name`, `location`, `aliases` from reference annotations beside the numbers.
- Rule: A2 (cross-references labelled and kept apart from numbers).
- Disposition: XREF - prefixed (`xref_name`, `xref_location`, ...) or grouped under an xref key, with the source.
  Area: surfaces.

### VAULT-68 — C4 — tahoemap/vault.py:2350-2371
- Code: `if CM.TL_DD in str(R.dd_flags[dd] or "").split("; ") and _finite(pl_) and float(pl_) > 0:` adds CM.TL_RISE
  to a per-line cell in the vault.
- Rule: A3 (a flag rule evaluated in a surface); brief 3.6 (the translation-inhibitor flag comes from a drug class
  list: TL_DD is set from drug_classes / the curated rule).
- Disposition: FLAG - the tables stage writes the per-line flag; the vault only reads it; with `--with-suite-lists`
  off the flag is absent. Area: tables.

### VAULT-69 — C4 — tahoemap/vault.py:2420-2432
- Code: `s += f" The strongest without an artifact flag is {cbest}."`; `" None of them is without an artifact flag."`
  (from tables best_clean_*).
- Rule: A3 (a second best chosen by flags), A5 ("artifact"), CORE-03.
- Disposition: FLAG - only the best by z, with its flags; tables drops best_clean_* (tables items). Area: surfaces.

### VAULT-70 — C4 — tahoemap/vault.py:2566
- Code: `one = self._single_lines(c, d) if nc < SHORT_POOLED else ""` with `nc = n_dd_{d}_clean`.
- Rule: A3 (whether a block appears depends on the count of unflagged rows).
- Disposition: FIX - the single-line block is shown for every gene (capped, "k of N") or decided by the all count.
  Area: surfaces.

### VAULT-71 — C1 — tahoemap/vault.py:2401-2410
- Code: `f"{ALERT} It is in the vector space only through drug-doses that carry an alert for it (its "` ...
  "changes that may come from what those drug-doses did to the cells rather than from its own regulation".
- Rule: A5 (causal reading), A3.
- Disposition: NUMBERS-ONLY - one Flags line with the flag id evidence_flagged_only and its registry definition.
  Area: surfaces.

### VAULT-72 — C1 — tahoemap/vault.py:2411, 2447, 2558
- Code: `verb = "raised" if d == "up" else "lowered"`; headings "## Drugs that raise it" / "## Drugs that lower
  it"; `for sign, what in ((1, "moves with "), (-1,
  "moves opposite to ")):`; the verbs raised / lowered in At a glance.
- Rule: A5 (verbs in place of the sign of a number; minor).
- Disposition: NUMBERS-ONLY - headings "Drug-doses with z > 0" / "z < 0", partners "cos > 0" / "cos < 0". Area:
  surfaces.

### VAULT-73 — C7 — tahoemap/vault.py:2466-2473, 1790-1810
- Code: `where = (f"It sits in the **{R.arm[c]}** arm of {self.mlink(m)}" ...` with `mod_label_text(m)` (the
  validation label of the module) glued to the module link; "Its neighbourhood forms no module of 5 or more genes".
- Rule: A2 (a gene-set label beside a numeric result), brief section 4 (no label glued to a word).
- Disposition: XREF - the module label shows only in the xref block of the module note, with its source and q.
  Area: surfaces.

### VAULT-74 — C4 — tahoemap/vault.py:2448-2452
- Code: `keep = cap_keep(wy != "", N_GLANCE)` (partners in At a glance).
- Rule: A3, A4.
- Disposition: UNCAP - first N_GLANCE by rank, "k of N", link to the partner tables. Area: surfaces.

### VAULT-75 — C4 — tahoemap/vault.py:2493-2503
- Code: `keep = cap_keep([bool(x) for x in al], N_SINGLE)`; `... for r in lst[:4]) + "… N more lines"`.
- Rule: A3 (cap with alert extras), A4 (the 4 names state the count but not where the full list is).
- Disposition: UNCAP - first N_SINGLE groups by the numeric order, "k of N" with the location of drug_line_top.
  Area: surfaces.

### VAULT-76 — C3 — tahoemap/vault.py:2493
- Code: `top = sorted(by.items(), key=lambda kv: (-len(kv[1]), -abs(float(t["z"][kv[1][0]])), kv[0]))`: last key dd.
- Rule: A6.
- Disposition: LABEL-FREE - last key dd_key, ties marked. Area: surfaces.

### VAULT-77 — C1 — tahoemap/vault.py:2517-2544
- Code: `_why_out`: "the {nd} active, trustworthy drug-doses", "no untrusted flag", "(at full scale almost every
  expressed gene does, by chance)".
- Rule: A5 ("trustworthy", "untrusted").
- Disposition: NUMBERS-ONLY - the embed rule as numbers (min_responsive, min_active, |z| >= 3, null_rate). Area:
  surfaces.

### VAULT-78 — C3 — tahoemap/vault.py:2520-2521
- Code: `return "it is a noise-class RNA (snoRNA, mitochondrial, histone, ribosomal pseudogene or ENSG-only name)"`
  (embed genes noise_rna, set from the gene name).
- Rule: A1 (a name pattern keeps a gene out of the vector space).
- Disposition: LABEL-FREE - the space includes genes by numbers only; the name class is an xref flag; the vault text
  follows. Area: space.

### VAULT-79 — C4 — tahoemap/vault.py:2524-2528
- Code: the space is built from drug-doses "with >= {min_active} significant genes ... and no untrusted flag".
- Rule: A3 (flags choose the drug-doses of the space).
- Disposition: FLAG - the space does not read flags; the vault text follows. Area: space.

### VAULT-80 — C2 — tahoemap/vault.py:2546-2570
- Code: the drug lists are the gene's drug_effects rows, which tables keeps only when |z| >= TB.KEEP_Z = 3.0 or
  q < 0.10; "No drug-dose raises it in the pooled data (... none with |z| ≥ 3 or q < 0.10)".
- Rule: A4 (rows removed upstream by a cut).
- Disposition: UNCAP - tables writes every (token, drug-dose) row; the note shows the first N_DRUGS by z with "k of
  N". Area: tables.

### VAULT-81 — C2 — tahoemap/vault.py:2559-2562
- Code: `sel, al = rows[z > 0], ~clean[z > 0]` / `rows[z < 0][::-1]`: rows with z == 0 or NaN are in neither list.
- Rule: A4.
- Disposition: FIX - the counts sentence names the rows with z == 0 or NaN, with a link to them. Area: surfaces.

### VAULT-82 — C4 — tahoemap/vault.py:2575
- Code: `keep = cap_keep(al, N_DRUGS)` with `al = ~clean`.
- Rule: A3, A4.
- Disposition: UNCAP. Area: surfaces.

### VAULT-83 — C4 — tahoemap/vault.py:2580, 2615
- Code: `f"**{fo}**" if sig else fo` - the fold is printed in bold when `q < Q_CUT and |lfc| >= LFC_MIN`
  ("**bold**: ... significantly").
- Rule: A3 (a mark from thresholds outside the flag registry).
- Disposition: FLAG - the significance rule is a registry flag shown in the Flags cell; no bold. Area: surfaces.

### VAULT-84 — C1 — tahoemap/vault.py:2580-2590
- Code: "{ALERT} = an artifact flag on the drug-dose or on this gene: the change may come from cell death, ..., a
  well-position problem or a neighbouring well rather than from regulation of this gene"; "the lines are not
  replicate treatments".
- Rule: A5.
- Disposition: NUMBERS-ONLY - the legend gives the flag ids and their rules; the plate layout fact ("each dose of a
  drug sits on its own plate") stays as a design fact with numbers. Area: surfaces.

### VAULT-85 — C2 — tahoemap/vault.py:2600-2615
- Code: `names = [x for x in de["lines_up" if d == "up" else "lines_down"][r].split(", ") if x]` (tables keeps at most
  12 names) and "N more".
- Rule: A4 (the full list is not saved elsewhere), A6 (a name list parsed from text).
- Disposition: UNCAP - tables writes the full line-index list; the note shows k of N with its location. Area:
  tables.

### VAULT-86 — C1 — tahoemap/vault.py:2619, 5645-5646, 5765
- Code: column "Pattern over the doses (each on its own plate)" with tables' words rises with dose, top dose only,
  all doses, single dose, inconsistent, and "(doses share a plate)".
- Rule: A5 (category words in place of the per-dose values).
- Disposition: NUMBERS-ONLY - the per-dose z (or lfc) values in dose order; the category, if kept, as a flag. Area:
  tables.

### VAULT-87 — C4 — tahoemap/vault.py:2629-2642
- Code: `nb_text`: the neighbouring-well tier words "artifact", "top dose", "same mechanism", "dose response".
- Rule: A3, A5, A2 ("same mechanism" uses drug annotations in a numeric tier).
- Disposition: FLAG - tables writes the neighbour statistic and a registry flag; the mechanism comparison is an xref
  flag. Area: tables.

### VAULT-88 — C1 — tahoemap/vault.py:2665-2686
- Code: `_cc_text`: "cell-cycle shift ... no artifact" when the share is under share_max, with the safety factor.
- Rule: A5, A3.
- Disposition: NUMBERS-ONLY - cc_share and cc slopes as values; the rule text from the registry. Area: surfaces.

### VAULT-89 — C1 — tahoemap/vault.py:2687-2695
- Code: `line_cut_text`: "... (a per-line z of 4-5 can arise by chance)".
- Rule: A5.
- Disposition: NUMBERS-ONLY - expected chance count and the number of drug-doses it is computed over. Area:
  surfaces.

### VAULT-90 — C3 — tahoemap/vault.py:2733
- Code: `order = sorted(range(len(rows)), key=lambda i: (-(nu[i] + nd[i]), R.cell[...].lower()))`.
- Rule: A6 (ties by cell name).
- Disposition: LABEL-FREE - ties by line_key, marked. Area: surfaces.

### VAULT-91 — C7 — tahoemap/vault.py:2720-2727
- Code: TP53 column in the gene's "In which cell lines" table (tp53_text).
- Rule: D2 / A2 (genotype beside numeric results).
- Disposition: XREF - the TP53 column leaves the numeric table; the line note's xref block carries it. Area:
  validate-genotype.

### VAULT-92 — C2 — tahoemap/vault.py:2745-2747
- Code: `if not (_finite(dd) and int(dd) >= 0 and _finite(z) and abs(float(z)) >= R.line_z): return None, "", ""`;
  unexpressed lines get "—" in every column.
- Rule: A4 (values hidden by a cut), A3.
- Disposition: UNCAP - the best drug-dose and its z are printed for every line; the cut is a flag; unexpressed lines
  show their values with the flag of the measured mask. Area: surfaces.

### VAULT-93 — C4 — tahoemap/vault.py:2717-2722, 2762-2766
- Code: `txt += f" · without an artifact flag: {ctxt}"`; counts "only drug-doses without an artifact flag" or all.
- Rule: A3, A5.
- Disposition: FLAG - counts in all plus flag tallies; no second best. Area: surfaces.

### VAULT-94 — C2 — tahoemap/vault.py:2725-2727
- Code: "CPM = the line's own level (n.m. = not measured: the line ... ambient RNA; no per-line values)".
- Rule: A4 (values below the ambient fraction are replaced by "n.m."), A3.
- Disposition: UNCAP - the value prints, with the flag 'below ambient level' from the registry. Area: surfaces.

### VAULT-95 — C1 — tahoemap/vault.py:2780-2798
- Code: `_locus_note`: "**readthrough risk**: ... on the same strand (can correlate by spillover, not regulation)";
  "neighbours can correlate without regulation".
- Rule: A5.
- Disposition: NUMBERS-ONLY - distance_bp, same_strand and the registry flag id. Area: surfaces.

### VAULT-96 — C7 — tahoemap/vault.py:2786, 2826
- Code: `if bool(rel["readthrough_risk"][r]) and R.strand[c] in ("+", "-"):` (relations' locus and readthrough
  columns, computed from annotations, used in the partner rows).
- Rule: A2 (annotation-derived columns in the numeric relations table and in the partner rows).
- Disposition: XREF - read from the xref pair table through xref_registry; shown in an xref column. Area: surfaces.

### VAULT-97 — C4 — tahoemap/vault.py:2800-2805
- Code: `_replicated`: `evidence == "both halves"` and `fdr (NaN -> 1) <= REPRO_FDR`.
- Rule: A3 (a threshold evaluated in the surface decides an alert).
- Disposition: FLAG - read the relations flag column. Area: surfaces.

### VAULT-98 — C4 — tahoemap/vault.py:2815-2832
- Code: `known = ("not replicated", "not reproduced", "reproducibility not tested", "read-through risk", "same
  locus", "is in the vector space only through")`: alert reasons selected by substring of relations' alert text.
- Rule: A3 (flag text parsed to decide what is shown).
- Disposition: FIX - read flag ids (registry) instead of text. Area: surfaces.

### VAULT-99 — C4 — tahoemap/vault.py:2867-2870
- Code: `sels[sign] = (rows[m_][cap_keep(alert[m_], N_PARTNERS)], ...)`.
- Rule: A3, A4.
- Disposition: UNCAP - first N_PARTNERS by rank, "k of N", location of gene_relations. Area: surfaces.

### VAULT-100 — C1 — tahoemap/vault.py:2856-2860, 2896, 2905, 2919
- Code: headings "## Genes that move with it" / "## Genes that move opposite"; `notes.append("**novel
  candidate**")`; "expressed in few lines, mostly the same: such genes move together whatever their regulation";
  "so no pair is called a novel candidate".
- Rule: A5 ("novel"; causal reading).
- Disposition: NUMBERS-ONLY - headings by the sign of cos; novel_candidate becomes an xref flag id (it depends on
  annotations). Area: surfaces.

### VAULT-101 — C3 — tahoemap/vault.py:2890, 5661
- Code: "in the spaces fitted on two random halves of the compounds (a hash split of the compound names ...".
- Rule: A6 (the split depends on the compound names; keys.compound_halves is label-free).
- Disposition: LABEL-FREE - relations uses keys.compound_halves; the vault text states the rule from the stage info.
  Area: space.

### VAULT-102 — C7 — tahoemap/vault.py:2915-2940
- Code: Notes cell: shared gene group, shared pathway, STRING score, lineage pair, read-sharing.
- Rule: A2 (cross-references in a numeric row).
- Disposition: XREF - an xref column with the source of each item. Area: surfaces.

### VAULT-103 — C1 — tahoemap/vault.py:3689, 3697-3700
- Code: `"- {ALERT} **In the space only through flagged drug-doses**: ..."`; `"- **Candidate new member** (not
  annotated, but close to the annotated members of its arm; ..."` from validation/novel_members.csv, `nm[:3]` with
  kofn.
- Rule: A5 ("candidate", "new"), A2 (curated sets).
- Disposition: XREF - membership numbers (mean cos to the annotated members, n annotated) in the xref block, no
  "candidate" wording. Area: validate-genotype.

### VAULT-104 — C1 — tahoemap/vault.py:3772, 3742
- Code: `mb + (" (alias only: tentative)" if mb == "alias_symbol" else "")`; "... that is what is known; nothing
  more is claimed".
- Rule: A5 ("tentative").
- Disposition: NUMBERS-ONLY - "matched by alias_symbol". Area: surfaces.

### VAULT-105 — C7 — tahoemap/vault.py:3730-3803
- Code: sec_record: annotation table, Hallmark sets with "HALLMARK_" removed (3764), Reactome "smallest: " +
  `rc[:3]` with kofn (3767), accessions.
- Rule: A2 (a record of cross-references), A4 (k of N stated with a link).
- Disposition: KEEP - the section is a labelled xref block with sources; read through xref_registry (VAULT item on
  1360-1390). Area: surfaces.

## vault.py - plates notes of a gene

### VAULT-106 — C5 — tahoemap/vault.py:3833-3937
- Code: the plates note prints raw CPM (`well_counts * 1e6 / well_umi`) and the corrected well effect W2 for every
  well.
- Rule: D1 (corrected value beside its uncorrected twin).
- Disposition: KEEP - both are shown; add W2's uncorrected twin (W0-based) when the core writes it. Area: surfaces.

### VAULT-107 — C5 — tahoemap/vault.py:2546-2627
- Code: the gene note's drug tables print fold and z of the corrected pooled effect only (`fold`, `z`).
- Rule: D1 (twins: DD_lfc_W0, z_unscaled beside z).
- Disposition: TWIN - each row prints the uncorrected twin beside the corrected value (or the explorer column).
  Area: surfaces.

### VAULT-108 — C2 — tahoemap/vault.py:3841-3843
- Code: `ii = np.flatnonzero((pl == p) & np.isfinite(slot)); idx[(slot[ii] - 1).astype(int)] = ii`: a well without a
  finite slot is not drawn; a later well with the same slot overwrites an earlier one.
- Rule: A4.
- Disposition: FIX - wells not placed in the grid are listed under it with their values. Area: surfaces.

### VAULT-109 — C9 — tahoemap/vault.py:3850-3858
- Code: `self.cpmT = np.empty((R.gK, R.N), dtype=np.float32)`; `self.w2T = np.empty((R.gK, R.N), dtype=np.float32)`.
- Rule: hazard (memory: at G = 62,713 tokens (D5) and N = 1,344 wells, 337 MB each, 674 MB together, plus float64
  chunk temporaries of 2048 x N), brief 2 (`--memory-gb`, mem_need).
- Disposition: FIX - counted in mem_need, or read per gene from the memory map. Area: surfaces.

### VAULT-110 — C1 — tahoemap/vault.py:3903-3937
- Code: plates_text: "**unreliable plate**"; "0 = a typical drug well".
- Rule: A5 ("unreliable").
- Disposition: NUMBERS-ONLY - the plate's replicate statistic and the registry flag id. Area: surfaces.

## vault.py - drug notes

### VAULT-111 — C4 — tahoemap/vault.py:3960-3990
- Code: nearest drugs: why texts "only N significant genes", "no trustworthy dose", `"(vector dose flagged: {art})"`;
  `keep = cap_keep(al, N_NEAR_DRUGS)` (3986).
- Rule: A3 (cap with alert extras), A5 ("trustworthy").
- Disposition: UNCAP - first N_NEAR_DRUGS by cos, "k of N", flags in a Flags cell. Area: surfaces.

### VAULT-112 — C8 — tahoemap/vault.py:3984
- Code: `order = [j for j in np.argsort(-cc, kind="stable") if np.isfinite(cc[j])]`: equal cos keep the row order of
  embed/drugs.parquet.
- Rule: A6.
- Disposition: LABEL-FREE - ties by the drug key, marked; non-finite cos rows counted ("k of N" includes them). Area:
  surfaces.

### VAULT-113 — C3 — tahoemap/vault.py:3998-3999
- Code: `for d in sorted(self.drug_name):`; doses `sorted(by_drug.get(d, []), key=lambda i: float(R.tdd["conc"]...`.
- Rule: A6 (order of writing; no numeric result depends on it).
- Disposition: KEEP - a look-up order of files; the note contents do not depend on it once Names clashes are
  label-free (VAULT item on 543-559). Area: surfaces.

### VAULT-114 — C6 — tahoemap/vault.py:4020-4030, 724, 4193-4199
- Code: `keys = MECH.classes_by_drug(out)` (tahoemap/data/drug_classes.json), `class_label_of`, `classes_short`: class
  labels in the drug note, in similar_block, in the frontmatter `classes` and in Home.
- Rule: brief 3.6 (drug_classes.json is an AI-compiled list, off by default), A2.
- Disposition: OPTION-OFF - classes appear only with `--with-suite-lists`, in xref blocks labelled as suite lists.
  Area: reference-xref.

### VAULT-115 — C6 — tahoemap/vault.py:4040-4060
- Code: reads `validation/line_controls.csv` and `validation/control_sets.csv` (`best_dd_up_without_tl`).
- Rule: brief 3.6 (the 5 line controls and the 19 control sets are AI-compiled lists, off by default).
- Disposition: OPTION-OFF - read only when the validate stage ran with `--with-suite-lists`; else the blocks are
  absent and How to read says why. Area: validate-genotype.

### VAULT-116 — C1 — tahoemap/vault.py:4062-4106
- Code: per_dose_notes: `head = f"{ALERT} Like a neighbouring well" if tier == "artifact" else "Neighbouring well"`;
  `items.append(f"Resembles another class: {cell(self.resembles[int(i)])}")` (embed resembles_note).
- Rule: A5, A3 (tier 'artifact' as a verdict), A2 / brief 3.6 (resembles_note compares a drug-dose with drug classes).
- Disposition: FLAG - neighbour statistic and registry flag id; resembles_note becomes an xref flag (off without
  `--with-suite-lists`). Area: space (embed resembles_note; the vault display follows).

### VAULT-117 — C7 — tahoemap/vault.py:4088-4096
- Code: `items.append(f"Organs enriched among them: ...")`; `items.append(f"Comparison groups that explain them
  ({len(grp)}): " ...` (direction/selectivity.parquet).
- Rule: A2 (organ is a cross-reference), D2, A5 ("explain").
- Disposition: XREF - organ enrichment and genotype groups go to the xref tables; the drug note links them, numbers
  only. Area: validate-genotype.

### VAULT-118 — C2 — tahoemap/vault.py:4069-4075, 4517
- Code: "(selective: sel_z ≥ 3 with ≥ 20 genes beyond the per-line cut; `tables/drug_line_response.parquet`)";
  line_notes: `dlr = dlr[dlr["selective"].fillna(False).astype(bool)]`.
- Rule: A4 (only rows over a cut are shown, and no count of the others), A3.
- Disposition: UNCAP - every line's sel_z is listed in rank order with "k of N"; the cut is a registry flag. Area:
  surfaces.

### VAULT-119 — C2 — tahoemap/vault.py:4108-4164
- Code: similar_block: the first N_SIMILAR = 10 of the 50 neighbours embed stores per drug-dose; "the {n_all} stored
  rows are the first other drug-doses in row order, not a ranking" (4137).
- Rule: A4 (embed stores 50 of Dn - 1; the rest are not saved), A6 (ties and the all-equal case fall back to row
  order).
- Disposition: UNCAP - embed writes every pair or a full similarity matrix; ties ordered by dd_key and marked; the
  note states "10 of N" with the location. Area: space.

### VAULT-120 — C7 — tahoemap/vault.py:4147
- Code: `"yes" if _truthy(r_.get("same_salt_base")) else ""` in the similar drug-doses table.
- Rule: A2 / A1 (a name-derived relation in a numeric table).
- Disposition: XREF - shown in an xref column, computed in the xref layer. Area: reference-xref.

### VAULT-121 — C6 — tahoemap/vault.py:4166-4191
- Code: line_controls_block: "a known line-selective response the validation stage checks"; match by name
  `x.strip().startswith(f"{d} ")` over best_dd_up (4183).
- Rule: brief 3.6 (curated list), A1 / A6 (the drug is matched by the prefix of a formatted text).
- Disposition: OPTION-OFF - with `--with-suite-lists` only; the control table carries the dd index (or dd_key)
  instead of formatted text. Area: validate-genotype.

### VAULT-122 — C1 — tahoemap/vault.py:4185-4190, 5266
- Code: "A translation inhibitor raises many short-lived mRNAs whatever their pathway"; Home "| Drug-doses of
  translation inhibitors (rises there may be mRNA stabilisation) |".
- Rule: A5 (a mechanism claim), brief 3.6 (the translation-inhibitor set comes from a curated class).
- Disposition: NUMBERS-ONLY - the flag id and count; the class set is off without `--with-suite-lists`. Area:
  surfaces.

### VAULT-123 — C7 — tahoemap/vault.py:4201-4236
- Code: annotations_block: Tahoe's annotation verbatim and ChEMBL's side by side; "⚠ The two annotations disagree:
  ..." (4230).
- Rule: A2 (cross-references shown apart from the numbers).
- Disposition: KEEP - the block is a labelled xref section with sources and the ChEMBL release; the disagreement is a
  registry flag id. Area: surfaces.

### VAULT-124 — C7 — tahoemap/vault.py:4246-4256
- Code: frontmatter `"salt_base": g("salt_base") or T.salt_base(d)`, targets, moa_fine, moa_broad, approved,
  chembl_id, chembl_mechanisms, classes, annotation_alert; tags `moa/<moa_broad>`, `annotations-disagree`.
- Rule: A2 (xref fields mixed with numeric fields), A1 (T.salt_base derives a value from the drug name).
- Disposition: XREF - xref fields grouped or prefixed with their source; salt_base computed in the xref layer.
  Area: surfaces.

### VAULT-125 — C1 — tahoemap/vault.py:4270-4276
- Code: At a glance: "lowest active dose" = the lowest dose with >= min_active (10) significant genes.
- Rule: A5 ("active" as a judgement word; the rule is a uniform threshold).
- Disposition: NUMBERS-ONLY - "lowest dose with >= 10 genes at q < 0.10 and >= 1.2×". Area: surfaces.

### VAULT-126 — C6 — tahoemap/vault.py:4300-4305
- Code: `mods = "/".join(fz(t.get(f"{m}_z")) for m in ("S_PHASE", "G2M_PHASE", "PROTEASOME"))` in the doses table.
- Rule: brief 3.6 (the proteasome rule is a curated list, off by default); S / G2M come from the published Tirosh
  2016 lists (cross-references matched by symbol), A2.
- Disposition: OPTION-OFF - PROTEASOME only with `--with-suite-lists`; S_PHASE and G2M_PHASE in an xref column.
  Area: surfaces.

### VAULT-127 — C1 — tahoemap/vault.py:4310-4320
- Code: "Sig. genes = raised / lowered significantly (q < 0.10, ≥ 1.2×)"; "Flags: ⚠ = artifact flags (the changes
  may come from cell death, ...".
- Rule: A5.
- Disposition: NUMBERS-ONLY - column definitions with the numbers; flag ids from the registry. Area: surfaces.

### VAULT-128 — C2 — tahoemap/vault.py:4340-4351
- Code: genes per dose: only rows with `q < Q_CUT and |lfc| >= LFC_MIN`, ordered by `np.argsort(-sgn * z,
  kind="stable")`, `keep = cap_keep([bool(a) for a in als], N_GENES_DOSE)`.
- Rule: A4, A3.
- Disposition: UNCAP - first N_GENES_DOSE by z over all rows of the drug-dose, "k of N" with the explorer route. Area:
  surfaces.

### VAULT-129 — C1 — tahoemap/vault.py:4362-4369
- Code: `nbc = ["the neighbour does not move this gene"] if CM.NB_CLEARED in cav_ else []`; `[why] + cc_[:1] + nbc`.
- Rule: A5; A4 (only the first cell-cycle text of a row).
- Disposition: NUMBERS-ONLY - flag ids and their values, all of them. Area: surfaces.

### VAULT-130 — C8 — tahoemap/vault.py:4390
- Code: `oo = np.argsort(-np.nan_to_num(z, nan=0.0))` (default quicksort; NaN read as 0).
- Rule: A6 (ties arbitrary), A4 (NaN shown as 0 in the order).
- Disposition: LABEL-FREE - stable order by (z, module key), NaN last and counted. Area: surfaces.

### VAULT-131 — C1 — tahoemap/vault.py:4391-4405
- Code: headings "Raises" / "Lowers"; "Raising a module = its + arm up and its − arm down"; shown when |z| >= 2,
  3 each way with "(k of N)" and the link to every module's score.
- Rule: A5 (verbs; minor); A4 is met (k of N and the full row linked).
- Disposition: NUMBERS-ONLY - headings "z ≥ 2" / "z ≤ −2". Area: surfaces.

### VAULT-132 — C8 — tahoemap/vault.py:4412
- Code: `dep_all = [j for j in np.argsort(np.nan_to_num(a, nan=0.0)) if _finite(a[j]) and a[j] <= -3]`.
- Rule: A6.
- Disposition: LABEL-FREE - stable, ties by line_key and marked. Area: surfaces.

### VAULT-133 — C1 — tahoemap/vault.py:4413-4432
- Code: "Depleted"; "*Depleted = the line's relative abundance z ≤ −3 (`atlas/effects/DD_Az.npy`: the drug kills or
  stops that line more than the others)".
- Rule: A5 (a cause in place of the number).
- Disposition: NUMBERS-ONLY - "abundance z ≤ −3". Area: surfaces.

### VAULT-134 — C2 — tahoemap/vault.py:4417-4428
- Code: `if beta is not None and R.dd_nsig[i] >= 20:`; `k = min(4, len(fin) // 2)`; weakest `fin[::-1][:min(3, k)]`.
- Rule: A4 (β of drug-doses with fewer than 20 significant genes is not shown; a threshold decides presence).
- Disposition: UNCAP - β for every drug-dose, with the flag "fewer than 20 significant genes"; "k of N lines". Area:
  surfaces.

### VAULT-135 — C5 — tahoemap/vault.py:4406-4432, 4605-4640
- Code: Az (DD_Az) and β (DD_beta) printed without their uncorrected twins.
- Rule: D1, brief 3.4 (abundance_uncorrected, response_uncorrected).
- Disposition: TWIN - print the twin beside each value (or in the explorer column the note links). Area: surfaces.

### VAULT-136 — C7 — tahoemap/vault.py:4440-4456
- Code: nearest-drug list with `moa = R.tdrugs...["moa_fine"]` beside cos; `f"{ALERT} This drug's own vector: {own}.
  Read its neighbours with that in mind."` (4451).
- Rule: A2 (annotation beside a numeric list), A5.
- Disposition: XREF - moa in an xref column; the sentence goes (the flag id stays). Area: surfaces.

## vault.py - cell-line notes

### VAULT-137 — C1 — tahoemap/vault.py:4527-4545
- Code: sec_line_selective: "drug-doses where it responds out of proportion"; "Every such drug-dose, strongest
  first".
- Rule: A5.
- Disposition: NUMBERS-ONLY - "drug-doses by sel_z". Area: surfaces.

### VAULT-138 — C7 — tahoemap/vault.py:4580-4606
- Code: frontmatter `"organ": sval(t.get("Organ"))`, `"tp53_status": R.tp53[line]`, `"drivers": drivers`; tag
  `organ/<organ>`; table rows "Drivers".
- Rule: D2 / A2 (genotype and organ are cross-references), A5 ("drivers").
- Disposition: XREF - in the line note's xref block, with source; "drivers" renamed to the source's term ("recorded
  alterations in genes of list X"). Area: validate-genotype.

### VAULT-139 — C1 — tahoemap/vault.py:4594-4600
- Code: `f"{ALERT} Heavily mutated: it records alterations in {fint(hv)} driver genes (15 or more; ..."`; "in a
  comparison of genotypes any of them, or the mutation load itself, could be the cause" (from direction info).
- Rule: A5, D2 (genotype in the numeric layer; a threshold 15 in the surface).
- Disposition: DELETE - the alteration count moves to the xref genotype block as a number. Area: validate-genotype.

### VAULT-140 — C4 — tahoemap/vault.py:4567-4576, 4608-4620
- Code: `_depleted_text`: "(abundance z ≤ −3; drug-doses whose flags make abundance untrustworthy left out)";
  `keep = oo[cap_keep(al, N_LINE_LIST)]` with al = ~clean; "... make its cell counts untrustworthy".
- Rule: A3 (flagged drug-doses left out of a count and steer the cap), A5 ("untrustworthy").
- Disposition: UNCAP - counts over all drug-doses plus flag tallies; first N_LINE_LIST by Az, "k of N". Area: surfaces.

### VAULT-141 — C4 — tahoemap/vault.py:4625-4640
- Code: β halves `hi, lo = top[cap_keep(~clean_dd[top], k)], bot[cap_keep(~clean_dd[bot], k)]`, k = min(8, len//2),
  for drug-doses with dd_nsig >= 20.
- Rule: A3, A4.
- Disposition: UNCAP - every drug-dose's β in order with "k of N"; the 20-gene cut a flag. Area: surfaces.

### VAULT-142 — C4 — tahoemap/vault.py:4668-4674
- Code: `top = [i for i in np.argsort(-va, kind="stable")[:N_LINE_LIST] if va[i] > 0]`; `more = [i for i in
  np.argsort(-vc, kind="stable")[:N_LINE_LIST] if vc[i] > 0 and i not in st]` (vc = count without artifact flags).
- Rule: A3 (a second list by the unflagged count), A6 (ties by column index).
- Disposition: UNCAP - one list by the all count, ties by gene_key, "k of N". Area: surfaces.

### VAULT-143 — C2 — tahoemap/vault.py:4680-4700
- Code: `ratio = np.log2((base[:, line] + 1.0) / (med + 1.0))`; high `ratio[i] >= 1 and base[i, line] >= 10`; low
  `ratio[i] <= -1 and med[i] >= 20 and not expr[i, line]`; `keep = cap_keep([bool(w) for w in why], N_OWN_LEVEL)`.
- Rule: A4 (three thresholds decide which genes are listed), A3 (alerts steer the cap).
- Disposition: UNCAP - the ratio of every gene in order, first N_OWN_LEVEL each way with "k of N" and the location of
  the full list; thresholds become registry flags. Area: surfaces.

### VAULT-144 — C1 — tahoemap/vault.py:4688-4712
- Code: alerts `["noise-class RNA"]` (name class) and `["only ambient RNA here"]`; "(... RNA; deletion, silencing or
  lineage)".
- Rule: A5 (causes), A1 (noise class from the gene name).
- Disposition: NUMBERS-ONLY - flag ids; no causes; the name class as an xref flag. Area: surfaces.

### VAULT-145 — C1 — tahoemap/vault.py:4715-4735
- Code: "1 = the programme responds as in a typical line, 0 = it does not respond here"; "- Weak here (< 0.7)";
  "Strong here (> 1.5)".
- Rule: A5 ("programme", "weak", "strong"), A4 (thresholds 0.7 and 1.5 decide presence; k of N given).
- Disposition: NUMBERS-ONLY - "sensitivity < 0.7" / "> 1.5" headings, or every component's sensitivity in order.
  Area: surfaces.

### VAULT-146 — C2 — tahoemap/vault.py:4719-4722
- Code: `f"{cell(', '.join(pos[:4]))}{f' (4 of {len(pos)})' if len(pos) > 4 else ''}"` (component genes).
- Rule: A4 (k of N without the location of the full list).
- Disposition: UNCAP - add the location (embed/components.parquet, explorer route). Area: surfaces.

## vault.py - plate notes

### VAULT-147 — C1 — tahoemap/vault.py:4775-4790
- Code: "⚠ **unreliable** (its replicate wells do not reproduce)" / "reliable"; "a plate factor above 1.2 sets a
  flag"; "failed wells (< 1/8)".
- Rule: A5 ("reliable", "unreliable").
- Disposition: NUMBERS-ONLY - the replicate statistic and the registry flag id. Area: surfaces.

### VAULT-148 — C4 — tahoemap/vault.py:4802-4804
- Code: `if _finite(cl) and cl < -1 and not r.is_dmso: fl.append("low cells")`.
- Rule: A3 (a flag rule with a literal threshold evaluated in the surface; ft_scan lesson).
- Disposition: FLAG - the effects or tables stage writes the registry flag; the vault reads it. Area: surfaces.

### VAULT-149 — C3 — tahoemap/vault.py:4811
- Code: `dmso_ = str(r.drug).upper().startswith("DMSO")`.
- Rule: D4 (the vehicle rule is common's, with `--vehicle` to name it).
- Disposition: FIX - use the common vehicle rule (CM) with the run's `--vehicle`; test variant D (vehicle named
  differently). Area: surfaces.

### VAULT-150 — C2 — tahoemap/vault.py:4823
- Code: `nm = "DMSO" if x[6] else cell(x[1])[:10].strip()` (layout grid); the wells table (sorted by slot) gives
  the full names.
- Rule: A4.
- Disposition: KEEP - the full name is in the table of the same note. Area: surfaces.

## vault.py - module notes and canvas

### VAULT-151 — C1 — tahoemap/vault.py:1799-1810, 4878-4885
- Code: arms_text "Its + and − arms move opposite to each other under the same drugs"; "single-armed ... all its
  genes count as +"; "A module is a community of the gene graph that links each gene to its 15 strongest partners";
  "The + arm rises where the − arm falls".
- Rule: A5.
- Disposition: NUMBERS-ONLY - mean cos between the arms, n_plus, n_minus, the graph rule as numbers. Area: surfaces.

### VAULT-152 — C7 — tahoemap/vault.py:4886-4890
- Code: `e_all = R.mod_enrich[(R.mod_enrich["module"] == m) & (R.mod_enrich["q"] < 0.05)].sort_values("q")`;
  `e = e_all.head(8)` with kofn.
- Rule: A2 (gene-set enrichment is a cross-reference), A4 (q < 0.05 decides which rows count; k of N given).
- Disposition: XREF - in the module note's xref block, first 8 by q of all rows, "k of N" with the csv location.
  Area: validate-genotype.

### VAULT-153 — C4 — tahoemap/vault.py:4899-4920
- Code: drugs that move it: `oo = np.argsort(-np.nan_to_num(z, nan=0.0), kind="stable")`, |z| >= 1, `kk =
  ii[cap_keep(R.dd_artifact[ii], N_MOD_DRUGS)]`; "artifact flags: the module may move because of what the drug-dose
  did to the cells".
- Rule: A3, A4, A5, A6 (ties by dd index).
- Disposition: UNCAP - first N_MOD_DRUGS by z, ties by dd_key, "k of N"; flag ids only. Area: surfaces.

### VAULT-154 — C1 — tahoemap/vault.py:4928-4950
- Code: candidate new members: `R.novel_members[R.novel_members["module"] == m].sort_values("mean_cos",
  ascending=False, kind="stable")`, drop_duplicates(col), `keep = cap_keep([bool(w) for w in why], N_CANDIDATES)`.
- Rule: A5 ("candidate", "new"), A2 (curated sets), A3 (cap).
- Disposition: XREF - xref block; first N by mean_cos with "k of N"; ties by gene_key. Area: validate-genotype.

### VAULT-155 — C1 — tahoemap/vault.py:4984-5037
- Code: module_label_lines: label "weak" (label_q above 0.01), "Why weak", "- Driven by: {label_drugs}", "lineage",
  `"Y-chromosome genes: ... (expressed only in lines from male donors)"`, read-sharing, `"- Moves with: ..."`
  (covariate_tag).
- Rule: A5 ("weak", "driven by", "moves with"), A2 (labels).
- Disposition: XREF - label, its q and source in the xref block; covariate correlations as numbers (cov r); the
  chrY list as an xref flag. Area: validate-genotype.

### VAULT-156 — C7 — tahoemap/vault.py:1790-1798, 4870-4876, 5079, 5344-5360
- Code: `mod_label_text(m)` glued to module links in gene notes, Home's largest-modules table, the canvas title
  (`f"**{self.module_name[m]}**" + (f" — {lab}" if lab else "")`), and frontmatter label, label_source, label_alert.
- Rule: A2, brief section 4 (no label glued to a word).
- Disposition: XREF - the label appears only in xref fields and blocks. Area: validate-genotype.

### VAULT-157 — C1 — tahoemap/vault.py:5074-5077
- Code: `"color": "4" if R.arm[c] == "+" else "1"`; legend "Green = + arm, red = − arm (the arms move opposite under
  the same drugs)."
- Rule: A5 (green / red as good / bad colours; "move opposite").
- Disposition: NUMBERS-ONLY - two neutral colours; legend "+ / − = sign of axis_proj". Area: surfaces.

### VAULT-158 — C9 — tahoemap/vault.py:5058-5072
- Code: `for rad in range(0, 200): ...`; after the loop `taken.add(pos)` and `pos[0] * cw` with pos None when no free
  cell was found.
- Rule: hazard (TypeError when a module has more members than the 399 x 399 search square holds).
- Disposition: FIX - grow the radius until a cell is found. Area: surfaces.

### VAULT-159 — C2 — tahoemap/vault.py:5043-5044
- Code: `xy = np.where(ok[:, None], xy, np.nanmean(xy, axis=0) if ok.any() else 0.0)`: a member without a position is
  drawn at the mean position.
- Rule: A4 / A3 (a missing value replaced without a mark).
- Disposition: FLAG - the node carries a mark "no map position". Area: surfaces.

## vault.py - indexes

### VAULT-160 — C3 — tahoemap/vault.py:5091-5113, 5195
- Code: Genes by letter: `sorted(groups[k], key=lambda c: (R.label[c].lower(), c))`; below detection
  `sorted(set(sy), key=lambda x: (x.lower(), x))`.
- Rule: A6 (an alphabetical look-up index; no number depends on it).
- Disposition: KEEP - look-up index by name. Area: surfaces.

### VAULT-161 — C7 — tahoemap/vault.py:5144-5170
- Code: Drugs by mechanism: `d["moa_fine"] = ...replace("", "unknown")`, `sub.groupby("moa_fine", sort=True)`; Lines
  by organ: `sub.sort_values("cell_name")` with TP53 and drivers.
- Rule: A2 (indexes built on cross-references), D2 (genotype columns).
- Disposition: XREF - kept as xref indexes, titled as such, with sources; plus a numeric index (by key) beside them.
  Area: surfaces.

### VAULT-162 — C2 — tahoemap/vault.py:5174-5208
- Code: below_detection: `gm = gm[~gm["token_id"].isin(set(R.token.tolist()))]`; "too few counts ... no note and no
  effects".
- Rule: D5 (every token in every layer; zero-read tokens flagged 'no reads in the source'), A4.
- Disposition: FIX - with every token in the effects layer the index lists only tokens with the flag 'no reads in
  the source', each linked to its values; the text "no note and no effects" goes. Area: surfaces.

## vault.py - Home, How to read, words

### VAULT-163 — C8 — tahoemap/vault.py:5231-5239
- Code: `stamps[s] = f"v{st.get('version')}, {st.get('finished', '')}"` (Home lists each stage's finish time).
- Rule: A6 / determinism (Home changes on every run; the invariance tests compare notes).
- Disposition: FIX - print versions only; the times stay in stages/*.json. Area: surfaces.

### VAULT-164 — C9 — tahoemap/vault.py:5246
- Code: `f"Run folder: `{self.out}`. Every path quoted in a note is relative to it."`.
- Rule: hazard (the absolute local path is written into a note a user may share or publish; it differs per machine
  and breaks note comparison).
- Disposition: FIX - "the run folder (the parent of this vault)". Area: surfaces.

### VAULT-165 — C1 — tahoemap/vault.py:5241-5246
- Code: "The reading room ... which genes move with it or opposite to it"; "every partner and arrow"; "A note shows
  the strongest items of each list".
- Rule: A5, D2 ("arrow").
- Disposition: NUMBERS-ONLY. Area: surfaces.

### VAULT-166 — C1 — tahoemap/vault.py:5260-5275
- Code: `f" ({ALERT} only the tier 'artifact') |"`; translation-inhibitor row; `"| Drugs whose Tahoe and ChEMBL
  annotations disagree ({ALERT}; tag `#annotations-disagree`) | "`.
- Rule: A5 ("artifact"), A3.
- Disposition: NUMBERS-ONLY - flag tallies by flag id. Area: surfaces.

### VAULT-167 — C6 — tahoemap/vault.py:5318-5340
- Code: "From `validation/report.md` (curated control programmes not derived from Tahoe):"; "median AUROC (signed
  cos)"; "with AUROC ≥ 0.6"; "- Novel candidate relations: ..."; "Opposite-arm test ... (expect < 0)", `ops[:3]` with
  "(3 of N ...)".
- Rule: brief 3.6 (control sets off by default), A5 ("novel candidate", "expect").
- Disposition: OPTION-OFF - the control-set lines only with `--with-suite-lists`; the rest as numbers without
  expectations. Area: validate-genotype.

### VAULT-168 — C2 — tahoemap/vault.py:5344-5360
- Code: `top = R.modules.sort_values(["n_genes", "module"], ascending=[False, True]).head(HOME_MODULES)`; ARM_NAMES
  names per arm with "k of N".
- Rule: A4 (k of N and links to all modules), A6 (ties by module id, a number from the graph stage).
- Disposition: KEEP. Area: surfaces.

### VAULT-169 — C1 — tahoemap/vault.py:5554-5560
- Code: "well, since most drugs leave most genes alone — **not DMSO** (two DMSO wells per plate are too few)"; "So
  "2× up" means "twice the level of a typical drug well on that plate, in the same line"".
- Rule: A5 (a judgement on the reference).
- Disposition: NUMBERS-ONLY - the reference's definition (median over drug wells of the plate and line) and the
  vehicle-well count. Area: surfaces.

### VAULT-170 — C1 — tahoemap/vault.py:5585-5600
- Code: "- **Clean** — no artifact flag on the drug-dose for this gene"; "They mark changes that may come from cell
  death, a global drop in transcription ..."; "Read such a row as "something may have happened to the cells", not
  as regulation".
- Rule: A5 ("clean"; causal readings).
- Disposition: NUMBERS-ONLY - generated from the flags registry (id, rule, level). Area: surfaces.

### VAULT-171 — C1 — tahoemap/vault.py:5660-5694
- Code: "a hash split of the compound names"; novel candidate criteria; "same locus (≤ 50 kb) and **readthrough
  risk**"; "Each arrow names its source or target (linked), its grade (A strong, B read its alerts, C a glimpse)";
  "Agreement means the gene follows the programme".
- Rule: A5, D2, A3 (thresholds 50 kb, 20 kb, 8× stated as flag rules here, not from the registry).
- Disposition: DELETE - the arrow and grade paragraphs go; the rest is generated from schema and registry. Area:
  surfaces.

### VAULT-172 — C6 — tahoemap/vault.py:5785-5795
- Code: "- **Class** — a drug's mechanism class (`tahoemap/data/drug_classes.json`: for example TOP2 poison, ...";
  "- **Poison classes** — TOP1 and TOP2 poisons, PARP trappers and microtubule stabilisers do not simply ... follows
  the damage".
- Rule: brief 3.6, A5.
- Disposition: OPTION-OFF - only with `--with-suite-lists`, without the mechanism prose. Area: surfaces.

### VAULT-173 — C1 — tahoemap/vault.py:5800-5808
- Code: "- **Same locus** (direction) — two genes within 1 Mb are deleted or gained together, so an arrow between
  them can be a shared deletion, not regulation"; "- **Programme (direction not identifiable)** — ...".
- Rule: D2, A5.
- Disposition: DELETE. Area: surfaces.

### VAULT-174 — C1 — tahoemap/vault.py:5752-5816
- Code: words_section other lines: neighbour tiers, lineage pair, TP53 "presumed wild type", module label "strong /
  weak (q above 0.01)", "Read such a row with care, not as a wrong value: two DMSO wells are a small reference"
  (5764).
- Rule: A5.
- Disposition: NUMBERS-ONLY - the section is generated from flags_registry.json and the schema definitions. Area:
  surfaces.

## vault.py - Obsidian configuration

### VAULT-175 — C2 — tahoemap/vault.py:5407, 5424-5433
- Code: `ignore = "/ — plates\\.md$/"` added to app.json userIgnoreFilters: the plates notes (every raw CPM and W2
  value) are left out of search, the quick switcher and link suggestions.
- Rule: user request "DO NOT HIDE INFO, like what we saw with MG53".
- Disposition: FIX - no ignore filter; the plates notes are searchable (the explorer is the main search surface and
  How to read names the filter a user can add). Area: surfaces.

### VAULT-176 — C2 — tahoemap/vault.py:5435-5444
- Code: graph.json `"search": '-path:"Indexes" -path:"Plates" -path:"Cell lines" -file:"— plates" -file:"Home" ...'`,
  `"hideUnresolved": True, "showOrphans": False`.
- Rule: user request "DO NOT HIDE INFO".
- Disposition: FIX - the default graph shows every note kind; How to read lists filters a user may add for a large
  vault. Area: surfaces.

## vault.py - stage entry

### VAULT-177 — C9 — tahoemap/vault.py:5850, 5853
- Code: `warnings.filterwarnings("ignore", category=RuntimeWarning)` (process-wide, never undone) and `with
  np.errstate(all="ignore"):` around the whole build.
- Rule: hazard (silences divide-by-zero and invalid-value warnings in every later stage of the same process, e.g.
  `tahoe run` continuing to map and explorer).
- Disposition: FIX - `warnings.catch_warnings()` scoped to the vault, and errstate only around the computations that
  divide by possibly-zero values. Area: surfaces.

## Tests of the vault

### VAULT-178 — C3 — tests/test_vault.py (new)
- Code: no vault test checks relabel invariance, inert flags or "k of N"; tests/checks.py:1397-1500 checks texts.
- Rule: A1, A3, A4, A6 (brief 3.7: each package has its rules test, `test_vault`).
- Disposition: TEST - tests/test_vault.py: (1) relabel variants R, N, K, P, D: every note's numeric content (tables,
  frontmatter numbers, list orders) identical up to the relabelling, with xref blocks evaluated by role; (2) flags
  blank / random / extreme: every note identical except Flags cells, flag tallies and flag tags; (3) every capped
  list states "k of N" and the location of the full list; (4) a word scan for A5 words over all generated text;
  (5) no timestamps or absolute paths; (6) `import tahoemap.vault` with tahoemap/review and tahoemap/vault_seed
  absent. Area: harness-docs.

### VAULT-179 — C9 — tests/checks.py:1397-1500
- Code: checks.py (and tests/test_review.py, tests/test_surfaces.py:670 and :1203, tests/test_fix_back.py:63)
  uses V.Vault, `v.load_fragments()`, `v.load_literature()`, `v.load_direction()`,
  V.direction_positions, V.cap_keep, V.value_marks, V.after_value, V.fdmso, V.N_SIMILAR, V.DIR_NOTE;
  test_review.py tests sanitize_note, drop_self_check, pick_verdict, lit_status, citation_link, verdict_label,
  review_connections, connections_stale, review_fingerprint, LIT_RENDER, LIT_LINK_PREFIXES,
  Vault._verification_text and run.
- Rule: D3, D2 (the tested names are deleted or replaced).
- Disposition: TEST - the checks convert in the same round as the vault (round 6); test_review.py is deleted with
  tahoemap/review. Area: harness-docs.

## tahoemap/vault_seed/ (D3)

Every file below is prose written outside the code (by people or agents) for the earlier MG53/p53 study and copied
into the vault verbatim. D3 removes the whole folder; each file is one item so the deletion can be checked file by
file. None of them is read by any numeric stage.

### VAULT-180 — C6 — tahoemap/vault_seed/README.md:1-69
- Code: "the written layer ... people, and agents working for them"; "the 105 gene fragments and the concept notes
  were written for the earlier MG53/p53 study"; the rules for fragments (wikilinks, "Never invent a citation") and
  the OLD_STUDY_RE callout.
- Rule: D3, user request "I do not want an AI to be re-adding things".
- Disposition: DELETE. Area: surfaces.

### VAULT-181 — C6 — tahoemap/vault_seed/notes/Corrections and retractions.md:1-35
- Code: "The ledger of claims in this vault's written layer that were found wrong, weakened or withdrawn"; the
  ledger is empty; linked from Home as "Honesty ledger".
- Rule: D3.
- Disposition: DELETE. Area: surfaces.

### VAULT-182 — C6 — tahoemap/vault_seed/notes/Cross-fitting and circularity.md:1-73
- Code: "A gene set selected with a label cannot then be used to test a hypothesis about that label"; "The earlier
  MG53/p53 study defined its p53 programme as ...".
- Rule: D3, A5 (method advice and readings of an earlier study).
- Disposition: DELETE - the method facts that apply to this suite belong in docs/method.md, written from the code.
  Area: surfaces.

### VAULT-183 — C6 — tahoemap/vault_seed/notes/FDR calibration and the inflated null.md:1-72
- Code: "the earlier MG53/p53 study's was about 4.4× too large, so 4,500 genes "passed" at q < 0.1"; it also
  describes tahoemap's z, q and fdr in prose.
- Rule: D3, A5; a hand-written description of the suite's statistics can drift from the code.
- Disposition: DELETE - the suite's calibration numbers are printed from the stages' info files. Area: surfaces.

### VAULT-184 — C6 — tahoemap/vault_seed/notes/Plate batch effects.md:1-127
- Code: "Untreated levels differ between Tahoe's plates by up to 3.1 log2 for a single gene"; the TRIM72 gap of
  3.124 log2; "1,030 of 1,132 on one plate"; plate 13 called unreliable.
- Rule: D3, A5; numbers of one earlier run written as fixed text.
- Disposition: DELETE - plate numbers come from tables/plates.parquet and the stage info. Area: surfaces.

### VAULT-185 — C6 — tahoemap/vault_seed/notes/Readthrough spillover.md:1-70
- Code: "Transcription that fails to terminate at one gene runs into the next one on the same strand ... so two
  neighbouring genes can "move together" with no regulation at all"; the thresholds 50 kb, 20 kb and 8×; "Locus pairs
  are never called novel candidates".
- Rule: D3, A5; flag thresholds stated in prose outside the registry.
- Disposition: DELETE - the readthrough flag's rule is documented from flags_registry.json (docs/flags.md). Area:
  surfaces.

### VAULT-186 — C6 — tahoemap/vault_seed/notes/Reliability and disattenuation.md:1-111
- Code: "Dividing a slope by a variable's reliability converts ... (0.29 to 0.71 for MG53 in the earlier study, a
  2.4× range)".
- Rule: D3, A5.
- Disposition: DELETE. Area: surfaces.

### VAULT-187 — C6 — tahoemap/vault_seed/notes/Tahoe-100M.md:1-82
- Code: "About 100 million single-cell transcriptomes from 50 pooled cancer cell lines exposed to 379 drugs at three
  doses — the dataset every note in this vault is built on, and the source of all of its limits"; "1,024 of the 1,132
  drug-doses sit in a single well".
- Rule: D3; design counts written as fixed text instead of read from the run.
- Disposition: DELETE - the design counts are printed on Home from atlas/build_info.json and the effects index.
  Area: surfaces.

### VAULT-188 — C6 — tahoemap/vault_seed/notes/The p21-DREAM axis.md:1-78
- Code: "p53 does not repress genes directly so much as it induces p21, which keeps the DREAM complex sitting on
  cell-cycle promoters — which is why the "repressed" arm of any p53 signature is indirect"; predictions about
  opposite arms.
- Rule: D3, A5 (biological interpretation).
- Disposition: DELETE. Area: surfaces.

### VAULT-189 — C6 — tahoemap/vault_seed/notes/The p53 pathway.md:1-82
- Code: "A stress-activated transcription factor that ... is broken in four fifths of the cell lines in
  Tahoe-100M"; "33 of the 50 lines carry a TP53 alteration"; gene lists by arm.
- Rule: D3, A5, D2 (genotype claims).
- Disposition: DELETE. Area: surfaces.

### VAULT-190 — C6 — tahoemap/vault_seed/notes/p53 nullification in cancer cell lines.md:1-100
- Code: "Why a panel of cancer cell lines is mostly p53-dead"; "33 of the 50 lines in [[Tahoe-100M]] carry a TP53
  driver mutation, and of the 17 that do not, 6 still fail"; per-line routes and GDSC Nutlin AUC values.
- Rule: D3, A5, D2.
- Disposition: DELETE. Area: surfaces.

### VAULT-191 — C6 — tahoemap/vault_seed/genes/*.md (105 files)
- Code: 105 fragments with the sections "In one line", "What it is", "What is uncertain", "References": ACER2 AEN
  APEX1 ASCL1 ATF4 ATF5 ATM AZU1 BAX BBC3 BRCA2 BTG2 CCNE2 CCNG1 CDKN1A CDKN2A CENPN CHEK2 COL20A1 CREBBP DDB2 DNMT3A
  EDA2R ELK4 EXO1 FANCD2 FDXR FGF18 FNDC7 FUS GADD45A GDF15 GRAMD2A HHEX HJURP IMPA1P1 KIF11 KIF17 LDHC LINC00880
  MBOAT1 MDM2 MDM4 MEF2A MEF2B MEF2C MEF2D MIR924HG MMP25 MRPL37 MYF5 MYF6 MYOD1 MYOG NAB2 NECAB2 NFIL3 PBRM1 PHLDA3
  PLK3 PMAIP1 POGLUT3 POLH PPM1D PRKCG PYCARD-AS1 PYCARD PYGM RAD54B RB1 RPS27L RRM2B SELPLG SEMA4A SESN1 SGO1 SIX1
  SMAD4 SMAD6 SMC1A SMIM41 SPATA18 SRF STAT4 STK11 TCF21 TEF TGIF1 TIGAR TNFRSF10B TP53 TP53BP1 TP53I3 TP53INP1
  TRIAP1 TRIM72 TWIST1 TWIST2 USP1 USP7 XBP1 XPC YBX3 ZMAT3 ZNF91. Found while reading: 45 files match OLD_STUDY_RE
  (and get the "earlier study" callout); 15 name "the earlier MG53/p53 study" (CENPN, FANCD2, FUS, HJURP, KIF11,
  MIR924HG, POGLUT3, PRKCG, PYGM, RAD54B, SELPLG, SGO1, TRIM72, XPC, YBX3); first-person text in CCNG1:12 ("I am not
  aware"), FNDC7:14, IMPA1P1:14, MIR924HG:14 and SMIM41:14 ("No primary literature I can cite with confidence"; these
  4 list no reference), GDF15:14, LINC00880:17 ("reaches me only through a database listing"), MEF2B:16 ("Nothing I
  can cite"), PRKCG:10 and SGO1:10 ("I know of no ..."); references to sections the vault no longer has (BRCA2:10
  "The direction label below", CCNE2:10 "The circularity warning below"); the same citation on MyoD / MEF2 at the
  TRIM72 promoter (Jung & Ko 2010) listed in ELK4:17, MEF2A:27, MEF2B:26 and SRF:23.
- Rule: D3, user request "I do not want an AI to be re-adding things", A5 (biological interpretation in every
  file).
- Disposition: DELETE - the folder goes; the gene note's record section keeps only registry cross-references with
  their sources. Area: surfaces.

### VAULT-192 — C6 — README.md:408
- Code: places: README.md:45, 148, 295, 408; docs/DESIGN.md:456-464; docs/direction.md:92-96, 807, 830;
  docs/quick-start.md:187-188. README.md:408 "| `tahoemap/vault_seed/` | the written layer of the vault (add
  `genes/SYMBOL.md` to add knowledge; it survives rebuilds) |"; docs/DESIGN.md:456-458 "written notes from
  `tahoemap/vault_seed/`"; docs/DESIGN.md:464 and docs/direction.md:92 on "Concepts/Probable direction";
  docs/quick-start.md:187-188 on the graph filter for "Probable direction".
- Rule: D3, D2, A5 (docs describe deleted layers and use "probable").
- Disposition: FIX - the docs describe the vault as rebuilt (no written layer, no literature, comparisons instead of
  direction), generated where possible from schema and registry. Area: harness-docs.

# Dependencies

## Modules vault.py imports (vault.py:121-145) and what it needs from each
- `atlas_core` (A): LFC_MIN, Q_CUT. Kept by core (CORE items keep the names importable).
- `common` (CM): ARTIFACT_FLAGS, has_artifact (CORE-03), FLAG_TEXT, NB_FLAG, NB_TOP, NB_CLEARED, TL_DD, TL_RISE,
  Q_ZERO, Q_ZERO_TEXT, STAGES; imported by name: cap_keep (CORE-08), folder, log, read_effects_index, replace_file,
  safe_filename, stamp_stage. After the contract round the vault also needs the vehicle rule (D4), flags.mask and the
  registry (flags.py), schema FileSpecs (schema.py), keys (keys.py) and xref_registry readers.
- `direction_view` (DV): about 35 names (VAULT item on 135); replaced by `comparisons_view` in round 6; the
  shim must stay until then.
- `graph` (GR): MIN_MODULE, ARMS_OPPOSITE.
- `links` (LK): site_url, data_url_default, gene, drug, dd, line, module, group, browse, map_gene, q,
  data_gene_path, data_dd_path (explorer routes the "k of N" pointers use). `group` and the direction routes change
  with comparisons.
- `mechanisms` (MECH): drug_annotations, classes_by_drug, class_info, NOT_LOADED (classes go OPTION-OFF).
- `relations` (REL): REPRO_FDR (and the evidence words through its columns).
- `tables` (TB): KEEP_Z, DOSE_PLATE, ONE_WELL, DMSO_DOC.
- `tensor` (TN): AMB_FRAC, E_MIN.
- `tlib` (T): salt_base, slot_from_well, read_tables.
- `review.verify`: ITEM_SECTIONS, drop_self_check (deleted, D3).

## Files the vault reads (a change of name, column or shape in any of them needs the vault in the same round)
- atlas/effects: genes, drugdose, lines and wells tables (CM.read_effects_index), DD_z.npy (Dn x G), W2.npy (N x G),
  DD_Az.npy, DD_A.npy, DD_beta.npy (Dn x L float32), failed_wells.csv; atlas/sample_map.csv; atlas/file_index.json.
- tensor: well_counts.npy (N x G), well_umi.npy, line CPM and the measured mask, info.json (amb_frac, e_min).
- tables: genes, lines, drugdoses, drugs, plates (.parquet), drug_effects.parquet (col, dd, lfc, fold, z, q_up,
  q_down, flags, clean, n_lines_*, lines_up, lines_down, pattern_up, pattern_down, cc_share, n_wells, lfc_vs_dmso,
  best_* and best_clean_* in genes), line_effects.parquet (best_*_dd/_z/_lfc with '' and '_all' suffixes, flags),
  drug_line_top.parquet (pooled_lfc, flags), drug_line_response.parquet (selective, sel_z, organs_enriched),
  info.json (line_z_threshold, line_z_expected_chance, line_z_n_clean_drugdoses, line_fold_min, cell_cycle_rule,
  neighbour_rule). Tables items that drop `clean` / best_clean_* (CORE-03), write every row (A4) and add twins (D1)
  and log10_q change these readers.
- reference: annotations.parquet, sources.json, gene_sets.parquet, drug_annotations.parquet (to be read through
  xref_registry).
- embed: genes.parquet (included, n_responsive_contexts, vector_norm, represented_fraction, noise_rna,
  evidence_flagged_only), info.json, gene_vectors.npy, drugdose_vectors.npy, included_cols.npy, gene_row_mean.npy,
  gene_row_scale.npy, drug_vectors.npy, drugs.parquet, drugdoses.parquet (resembles_note, salt_form_alert),
  drug_similarity.parquet (dd, rank; 50 per drug-dose), components.parquet, line_response_vectors.npy.
- relations: gene_relations.parquet (the columns listed in AN-05), info.json (novel_assessed, novel_blocked_by).
- graph: nodes.parquet, modules.parquet (arms_opposite, mean_cos_between_arms, n_minus, covariate_tag, cov_*_r,
  top_plus, top_minus), edges.parquet, module_pooled_z.npy.
- validation: module_labels.csv, module_enrichment.csv, novel_members.csv, metrics.json, line_controls.csv,
  control_sets.csv, report.md (named in Home).
- direction: every file read through direction_view (replaced by comparisons and the xref genotype and drug-target
  tables).
- review: notes and connections.parquet (deleted, D3).
- stages/*.json (version and finished, VAULT item on 5231-5239).

## Files the vault writes and who reads them
- `OUT/vault/**.md`, `Modules/*.canvas`: read by people in Obsidian; tests/checks.py, tests/test_surfaces.py.
- `OUT/vault/.tahoemap-paths.json` (keys generated_by, version, root, site_url, gene, plates, drug, line, module,
  plate): read by explorer.py:1094-1112 (links each page to its note) and stored at explorer.py:1831 and :1902. A
  change of keys (every token, D5; label-free plate numbers) needs the explorer reader in the same round.
- `OUT/vault/.tahoemap-manifest.json` (generated_by, version, files): read by the vault's next run only.
- `OUT/vault/.obsidian/app.json, graph.json, types.json, core-plugins.json`: Obsidian.
- `OUT/stages/vault.json` (CM.stamp_stage; keys listed in AN-42 and the VAULT item on 5514-5529): read by cli.py
  (stage plan) and export; tests compare it with the volatile keys by exact name.
- export.py:7, :63, :104 copy the "vault" folder (FOLDERS); common.py:27, :34 list "vault" in STAGES.

## Other modules that import vault.py
- cli.py:337, :852: `from .vault import review_fingerprint` (deleted with D3; VAULT item on 808). cli.py:45, :57: the
  vault's `site_url` option.
- html_map.py:293: `from . import vault as V` for V.review_connections, V.review_fingerprint, V.verdict_label
  (deleted with D3: html_map converts in round 7 at the latest, so the vault keeps these names importable until then,
  or html_map drops them in round 6).

## Order of changes
- Round 5 (comparisons): direction_view stays importable with every name the vault uses (brief 3.5).
- Round 6 (vault, with validate-genotype): one change removes the review block, the written layer, the direction
  sections and their tests (checks.py, test_review.py) together with tahoemap/review and tahoemap/vault_seed; the
  cli review fingerprint goes in the same change (contract owns cli.py, so a request file is needed if cli has
  landed).
- The flag-steered caps, clean lists and second bests (VAULT items on 517-539, 1405, 1597-1622, 2420-2432 and the
  cap_keep call sites) change after tables drops `clean` and best_clean_* (CORE-03, CORE-08); until then the vault
  ignores those columns.
- The xref blocks (annotations, gene sets, classes, organ, TP53, drivers, module labels) read through xref_registry
  once reference-xref (round 5) has landed it.
- html_map's use of V.review_* and V.verdict_label is removed before or with the deletion (round 6 request to the map
  package).
