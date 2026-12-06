# Audit, group 'map'

Base: branch `finalized`, commit e9ae868 (= e1e107c plus plan/). File read completely, line by line:
`tahoemap/html_map.py` (4,717 lines, stage `map`, VERSION 11): the Python builder (lines 1-1547) and the page template
`_TEMPLATE` (1551-4717: CSS 1558-1697, HTML 1699-1741, the page script 1742-4713). Helpers it calls were looked up
where a computation depends on them: `common.py` (NB_FLAG 40, ARTIFACT_FLAGS 45, CAVEAT_FLAGS 48, FLAG_TEXT 50,
has_artifact 68, Q_ZERO 74, folder 92, stamp_stage 107, replace_file 167, ALERT 298, cap_keep 342, marked_names 355),
`embed.py` (noise_rna from `A.NOISE_RNA_RE` on the symbol, 545; resembles_note 70-80, 405-438), `tables.py`
(STRONG_LFC = log2(1.5) at 167; KEEP_Z = 3.0 at 159; LINE_Z = 2.0 at 160; NB_TIERS 207), `graph.py` (covariate_tag /
covariate_kinds 33-34, 431-473; responsive_lines 677), `validate.py` (label_display / label_alert 1193-1197),
`mechanisms.class_text` (562-570), `cli.py` (45, 57, 336-341, 564-565, 904), `explorer.py` (342, 2064-2073), and the
tests that drive the page (tests/test_surfaces.py, tests/checks.py, tests/test_fix_back.py, tests/test_review.py).
Line numbers are those of the base commit.

Symbols: G = gene tokens (~62,713 at real size); gK = gene columns of the effects index (`max(col) + 1` over
tables/genes.parquet and graph/nodes.parquet); n = genes on the map (rows of graph/nodes.parquet, the genes of the
vector space that the graph stage laid out; ~15,000 on the real data today, docstring 21); NA = page entries (n map
genes plus every other col of tables/genes.parquet); Dn = drug-dose rows (1,132 incl. the vehicle); L = cell lines
(50); k = vector-space dimensions (64); e = page entry index; dd = drug-dose row; c = gene col. Today the effects
stage keeps only tokens with pooled CPM >= 2 and a usable symbol (CORE items), so tables/genes.parquet has fewer than
G rows; after the core rebuild (D5) it has G rows and NA = G.

The map stage makes no new statistic of the atlas. It reads the finished tables of earlier stages, selects, orders,
caps, scales and words them, and the page script then lays out, filters and draws them. Each of those steps is listed
below, because each is a place where the user's rules can be broken. "Outputs" names the key of the embedded JSON
data block (`<script id="tm-data">`), the side-panel element, or the stamp key.

# Part 1 - Analysis inventory

## AN-01 Inputs, required files, stage entry - html_map.py:343-350, 520-526, 909-916, 1505-1547
- `run(out, partners=15, drugs=8, lines=5, fn_chars=110, site_url=None)`: `warnings.filterwarnings("ignore",
  RuntimeWarning)` (process-wide), `folder(out, "map")`, `site = links.site_url(site_url)`, `build_data` under
  `np.errstate(invalid="ignore", divide="ignore")`, `render`, write, stamp. The CLI passes only `site_url`
  (cli.py:564-565); partners / drugs / lines / fn_chars stay at their defaults.
- Required: graph/nodes.parquet, tables/genes.parquet, relations/gene_relations.parquet; missing -> `SystemExit("map:
  <path> is missing; run the earlier stages first")`. Every other input is optional and read only when present.
- `_read(path, columns, filters)`: reads the listed columns that exist in the file (`pq.read_schema(path).names`) and
  drops a filter whose column is absent; a missing column is not reported. `_info(path)`: a stage's info.json as a dict,
  `{}` when missing or unreadable.
- Files and columns read: listed under "Dependencies".

## AN-02 Page entries and their order - html_map.py:918-938
- on = graph/nodes.parquet `col` in file order (map genes); off = tables/genes.parquet `col` (sorted ascending) not in
  on; order = concat(on, off); n = len(on); NA = len(order); `ent[c]` = entry of col c (-1 none).
- lab[c] = tables/genes `label`, NA -> `symbol` (str); `sym[e]` = lab of order[e], "" -> `f"col{c}"`.
- Outputs: `col` (order), `sym`, `n`. Log "Map: n genes on the map, NA - n more searchable".

## AN-03 Per-entry level and drug-dose counts - html_map.py:940-955
- `per_col(values, fill)`: a gK array filled from tables/genes rows, then indexed by order.
- cpm = pooled_cpm per entry, NaN -> 0.0, then `round(v, 1)` when v < 10 else `int(round(v))`. Output `cpm`.
- For d in (up, down): clean_n = n_dd_{d}_clean (NaN -> 0); all_n = n_dd_{d} (NaN -> -1); all_n = all_n when >= 0
  else clean_n (older tables stage); flagged = max(all_n - clean_n, 0). Outputs `nup`, `nupa`, `ndn`, `ndna`.
  (n_dd_up = drug-doses with q_up < 0.10 and fold >= 1.2, tables; the page text says so at 3966.)
- nlx = n_lines_expressing (NaN -> -1). Output `nlx`.

## AN-04 Stage rules read from info.json - html_map.py:957-972
- embed/info.json: `min_responsive`; `embed` = {min_responsive, min_active, contexts, drugdoses_active,
  drugdoses_total, lines, line_z_responsive, n_genes_excluded_chance, null_rate, n_genes_evidence_flagged_only};
  `halves` = embed info `halves` (default True).
- tables/info.json: `line_z_cal` = line_z_threshold present; `line_z` = float(line_z_threshold) else
  LINE_Z_FALLBACK = 4.0; `line_chance` = line_z_expected_chance (rounded to 3 decimals). Output `line_z` rounded to 2.
- relations/info.json: `novel_ok` = novel_assessed, `novel_blocked` = novel_blocked_by; when the key is absent,
  novel_ok = reference/annotations.parquet exists, novel_blocked = ["the reference stage"] otherwise.
- graph/info.json: `k_edges`; `grule` = {k_edges, min_edge, one_half_edge, max_module, loose_cos, split_depth,
  min_module, arms_opposite_cos, spread}; `pp` = partner_preservation or null (1262-1264, 1297).

## AN-05 Why a gene is off the map; evidence through flagged drug-doses only - html_map.py:973-988
- Default why = -2 for every off-map entry. With embed/genes.parquet (col, symbol, included, n_responsive_contexts,
  noise_rna, evidence_flagged_only): per col v = -1 when noise_rna (embed: symbol matches atlas_core.NOISE_RNA_RE), else
  -2 when included, else n_responsive_contexts (NaN -> 0); cols absent from embed/genes.parquet keep -2.
  Output `why` (per off-map entry).
- `efo` = entries whose embed evidence_flagged_only is True; `fo_sym` = the set of their symbols (str).

## AN-06 Reference annotations - html_map.py:428-448, 990-1025
- reference/annotations.parquet (col, symbol, hgnc_symbol, name, protein_name, function, ncbi_summary, aliases,
  prev_symbols), rows with 0 <= col < gK; per row in file order (a later row of the same col overwrites):
  name = `name` else `protein_name`; fn = `_snippet(function, 110)` else `_snippet(ncbi_summary, 110)`; alias =
  hgnc_symbol (when its upper case differs from the symbol) + aliases + prev_symbols split on `[|,;]`, stripped, kept in
  order, duplicates (case-insensitive, and the own symbol) dropped, joined by "|".
- `_snippet(s, n)`: removes a leading isoform tag `^\s*\[[^\]]{1,80}\]:\s*` and every evidence reference
  `\s*\((?:PubMed|ECO|By similarity)[^)]*\)`, collapses whitespace; when len <= n returns it; else end = last ". "
  before n - 2; when end >= 0.5 n returns s[:end + 1] + " …"; else s[:n - 1] cut at the last space, trailing ",;:("
  stripped, + "…".
- Outputs `name`, `fn`, `alias` (empty lists without the file), `ref` (bool).

## AN-07 Partner lists - html_map.py:1027-1078
- Input relations/gene_relations.parquet (col_a, col_b, rank, cos, abs_cos, evidence, fdr, locus, readthrough_risk,
  shared_gene_group, shared_pathway, string_score, known, novel_candidate, alert, lineage_pair, read_sharing,
  read_sharing_risk; abs_cos and alert are read but not used).
- Rows kept: 0 <= col_a, col_b < gK and both ends on the map (ent < n). Others are dropped and counted nowhere.
- Pair evidence for the graph edges: ev_all = evidence mapped {"not reproduced": 0, "one half": 1, "both halves": 2},
  unknown or missing -> 0; `pair_ev` = max over the rows of the unordered pair key min(ea, eb) * n + max(ea, eb).
- Order: rank = relations `rank` (else -|cos|), NaN -> 1e9; rows sorted by (ea, rank) with `np.lexsort` (stable: ties in
  file order).
- Alert per row: r_alert = (ev < 2) | locus | readthrough_risk | efo[partner] | lineage_pair | read_sharing_risk.
- reln[e] = [number of rows of e, number of them with r_alert] (map genes only). Output `reln`.
- Cut: `cap_keep(ea, ~r_alert, partners=15)` (AN-11).
- Encoding per kept row: pw = factorize(shared_pathway, "" -> none) (order of first appearance), output `pw`;
  sscore = clip(rint(string_score x 0.1), 0, 127); rs_kind = {"paralogue": 1, "pseudogene": 2, "read-through": 3}
  (other -> 0), and 1 when read_sharing_risk is True with kind 0; flags = ev + 4 locus + 8 readthrough_risk + 16
  shared_gene_group + 32 known + 64 novel_candidate + 128 lineage_pair + 256 sscore + 32768 rs_kind + 131072 (pw code +
  1). Row = [partner entry, rint(cos x 100), rint(fdr x 100) (NaN -> -1), flags]. Output `rel` (flat, 4 ints per row).
- shown_pairs = sorted unique unordered keys of the kept rows (for the literature badges, AN-18).

## AN-08 Graph edges for the physics tabs - html_map.py:664-703, 1079-1081
- graph/edges.parquet (col_a, col_b, cos): rows with both cols in range, finite cos, both ends on the map, ea != eb;
  key = lo x n + hi; sorted by (key, -|cos|) (lexsort), first row per key kept (the largest |cos|; ties in file order).
- ev = pair_ev of the key from AN-07, default 2 ("both halves") when the pair is not in relations.
- Encoding: index width 2 bytes (`<u2`) when n <= 65,535 else 4 (`<u4`); cos -> int8 clip(rint(cos x 100), -100, 100);
  ev uint8; each array base64. Output `edges` = {m, bytes, a, b, cos, ev}; `{"m": 0}` without the file or columns.
- Log counts of edges with ev 2 and ev 1.

## AN-09 Flag texts and flag codes - html_map.py:529-589
- `flag_text(flags, cc_share)`: splits the flags string on "; "; "cell-cycle shift (explains ~N% here)" ->
  "cell-cycle shift, explains ~N% of this change"; "cell-cycle shift" with finite cc_share -> "cell-cycle shift,
  explains ~round(100 cc_share)% of this change".
- `_caveat(flags)`: a token in common.CAVEAT_FLAGS.
- `FlagTable.code(flags, alert, cc_share)`: 0 when no text and no alert; text = flag_text or "artifact flag"; kind = 1
  when alert, else 2 when the text holds "cell-cycle shift", else 3 when a caveat token, else 0; each distinct (text,
  kind) gets one row; code = row index + 1. `codes()` vectorises it (cc_share rounded to whole percent first; key
  separator \x1f). Output `fl` = [[text, kind], ...].
- Also embedded: `flw` = {token: common.FLAG_TEXT[token]} for NB_FLAG and CAVEAT_FLAGS; `afl` = ARTIFACT_FLAGS; `cfl` =
  CAVEAT_FLAGS; `q_zero` = "< 1e-45"; `pwords` = LINEAGE_WORDS and READSHARE_WORDS (329-334).

## AN-10 Drug-dose lists of a gene - html_map.py:365-395, 372-381, 1083-1114
- Input tables/drug_effects.parquet (col, dd, lfc, z, clean, flags, cc_share, n_lines_up, n_lines_down, lfc_vs_dmso);
  the file holds the gene x drug-dose rows with |pooled z| >= 3 or q_up / q_down < 0.10 (tables KEEP_Z, Q_CUT).
- alert = not `clean` (else common.has_artifact(flags)).
- For sign in (+1 up, -1 down): rows with an entry, finite z and sign x z > 0 (z = 0 and NaN rows are in neither
  list); dct[e] = [rows up, of them alert, rows down, of them alert] (output `dct`); order by (e, -sign z) (lexsort,
  ties in file order); cut `cap_keep(e, ~alert, drugs=8)`; row = [dd, `_fold100(lfc)`, rint(10 x sign x z),
  n_lines_up or n_lines_down, flag code]. Outputs `up`, `dn` (5 ints per row; in `dn` z is stored as -z).
- `_fold100(lfc)`: 2^lfc rounded to 2 decimals through `f"{v:.2f}"`, x100, int; NaN / inf -> fill.
- `_scaled(x, s, fill)`: rint(x s) as int64, NaN / inf -> fill (0 unless given).
- With lfc_vs_dmso (tables version 5): `_dmso_codes` per row: f = _fold100(lfc_vs_dmso) (NaN -> -1); other = finite
  both, lfc != 0, |lfc_vs_dmso| >= log2(1.2) and sign(lfc_vs_dmso) != sign(lfc); code = -f - 2 when other, else f.
  Outputs `upd`, `dnd` (one int per row of up / dn).

## AN-11 The cap rule - html_map.py:592-605 (and common.cap_keep 342-352 for the direction block)
- Rows sorted by entry, strongest first within an entry; rank = position within the entry; rank_ok = number of rows
  without an alert before this one in the entry; kept = (rank < k) | (ok & rank_ok < k). So the first k rows and, beyond
  them, any of the first k rows without an alert. Used for partners (k 15), drug-doses (k 8 per direction), module
  drug-doses (k 10, AN-14), and in the page script for direction rows (k 8), direction tooltips (k 3) and arrows
  (k 3,000).

## AN-12 Cell-line lists of a gene - html_map.py:408-425, 1116-1193
- Input tables/line_effects.parquet (col, line, expressed, response_sd, n_dd_up, n_dd_down, n_dd_up_all,
  n_dd_down_all, best_{up,down}_{dd,lfc,z,flags,clean,cc_share}{,_all}); rows with expressed == False are dropped
  first. ln_all = the file has n_dd_up_all and best_up_dd_all; x = "_all" when ln_all.
- nu_c, nd_c = n_dd_up, n_dd_down (clean drug-doses; NaN -> 0); nu, nd = max(n_dd_{up,down}{x}, the clean count);
  sd = response_sd (NaN -> -1); score = nu + nd; score_c = nu_c + nd_c.
- Selection per entry: top_c = the first N_LINES (5) rows in order (-score_c, -sd) with score_c > 0; main order (-score,
  -sd) (ties in file order); keep = (first 5 rows with score > 0, or, when the gene has no row with score > 0, its first
  2 rows by -sd) | top_c.
- Per direction d: best dd, lfc, z = best_{d}_{dd,lfc,z}{x}; has_best = finite dd and z and |z| >= line_z; its flag
  code from best_{d}_flags{x} / best_{d}_clean{x} / best_{d}_cc_share{x} when ln_all, else 0; the clean best
  best_{d}_{dd,lfc,z} is kept only when ln_all, has_best, the best carries an alert, the clean one is finite with |z| >=
  line_z and is another drug-dose; its caveat code from best_{d}_flags with alert False (output `lnc`).
- Row (LN_WIDTH = 19 ints): [line, nu, nu - nu_c, nd, nd - nd_c] + per direction [best dd (-1 none), _fold100(lfc),
  rint(10 z), flag code, clean dd (-1 none), _fold100(clean lfc), rint(10 clean z)]. Output `ln`, `lnw`, `ln_all`.
- lnn[e] = [rows of e in line_effects after the expressed filter, of them with score > 0]. Output `lnn`.
- `_first_k(ent, k)`: mask of the first k rows of each run of equal entries; `_lists(ent, mat, n)`: one flat list per
  entry 0..n-1 from rows sorted by entry.

## AN-13 Drug-dose and line labels - html_map.py:1195-1219
- tables/drugdoses.parquet (dd, drug, dose, flags): `dd[i]` = f"{drug} {dose} µM"; dart[i] = has_artifact(flags);
  ddf[i] = flag code of the drug-dose's own flags. Outputs `dd`, `ddf`.
- tables/lines.parquet (line, cell_name, cell_line_id, Organ): `lines[i]` = cell_name else cell_line_id else
  f"line {i}"; `organ[i]` = Organ. Outputs `lines`, `organ`.

## AN-14 Module records - html_map.py:451-519, 608-619, 1221-1251
- graph/modules.parquet sorted by module; graph/module_pooled_z.npy (modules x Dn) used only when its row count equals
  the number of modules; row k is taken as module k of the sorted table.
- Label: `_validation_labels` (validation/module_labels.csv; module column = "module" or the first numeric column whose
  name contains "module"; label column = the first of label, module_label, name, title, top_set, best_set, set, term,
  description, else the first object column; first row per module) else the fallback `_top_genes_label(top_plus,
  top_minus)` = common.marked_names(top_plus, 3) ", "-joined + " | − " + marked_names(top_minus, 2).
  `labels_from` = "validation" when any validation label, else "graph". `_label_display` reads label_display and
  label_alert (`disp`, `lal`).
- opp = arms_opposite, else n_minus > 0; cb = mean_cos_between_arms rounded to 2 decimals.
- Drug lists (`_module_drugs(z, dart, sign, k=10, zmin=1.0)`): v = sign x pooled module z (NaN -> -inf); o = indices
  in stable descending order of v with v >= 1.0; alert = dart; cut cap_keep(k = 10); rows [dd, rint(10 z)]; counts [len
  o, alert count]. Outputs per module `up`, `nup`, `dn`, `ndn`; without module_pooled_z.npy `up_txt`, `dn_txt` =
  modules.parquet drugs_up / drugs_down text.
- Arm texts: `_arm_text(top_plus|top_minus, fo_sym)`: marked_names of the text; when no name carries ⚠, a name in
  fo_sym gets " ⚠".
- Record: {id, n (n_genes), np (n_plus), nm (n_minus), label, genes (fallback), plus, minus, opp, cb, drug lists,
  lines (responsive_lines text), disp, lal, cov (covariate_tag), covk (covariate_kinds)}. Outputs `mods`,
  `labels_from`, `mod_z` = 1.0, `n_mod_drugs` = 10, `palette`.

## AN-15 Layouts and arms - html_map.py:1253-1264
- xy(c) = graph/nodes column c, NaN / ±inf -> 0.0, rounded to 2 decimals. Outputs `x`, `y` (nodal t-SNE), `xs`, `ys`
  (signed t-SNE), and `xm`, `ym`, `xsm`, `ysm` (spread layouts) when all four exist.
- `mod` = nodes module (NaN -> 0); `arm` = one char per map gene: "+" / "-" as given, anything else ".".

## AN-16 Vector-space tour block - html_map.py:622-661
- U = np.load(embed/gene_unit.npy, mmap_mode="r"); left out (`{}`) when absent, when no map gene, or when max(col) >=
  rows of U. V = U[cols] (map genes in map order) as float64, NaN -> 0; each row divided by max(||row||, 1e-12).
- sc[a] = max(max_i |V[i, a]|, 1e-9); q = clip(rint(127 V / sc), -127, 127) int8, row-major n x k, base64.
- Axis labels from embed/components.parquet (component 1-based): ax[a] = "+ " + first 3 top_pos_genes + " | − " +
  first 3 top_neg_genes; axd[a] = "+ " + first 2 top_pos_drugdoses + " · − " + first 2 top_neg_drugdoses; var[a] =
  variance_pct_of_space rounded to 2.
- Output `tour` = {k, n, sc (6 significant digits), q, ax, axd, var}.

## AN-17 Search extras: drugs, drug-doses, lines - html_map.py:1307-1447
- by = {LABEL.upper(): entry, SYMBOL.upper(): entry} (first col wins), for entries of the page.
- Per dd 0..Dn-1 (`ddx`): n = [n_genes_up, n_genes_down] (-1 unknown); nb = nb_tier; nba = nb_alert; res =
  embed/drugdoses.parquet resembles_note; tu, td = `_top_entries(top_up | top_down, by)`: items of "SYM (2.16x); ..."
  split on "; ", the name before " (...x)" upper-cased and looked up in by (unknown names dropped). has_nb, has_sel,
  has_res.
- `drg` per tables/drugs.parquet row: n drug, d = sorted dd of drugdoses rows with that drug name, moa = moa_fine, tg
  = targets, cid = chembl_id, cn = chembl_name, cm = chembl_mechanisms, ct = chembl_targets, st = annotation_status,
  al = annotation_alert, nt = annotation_note, cls = mechanisms.class_text(out, drug) ("" on any exception), pl =
  dose_plates, v = vault note path. salt_base and moa_broad are read but not used.
- `selective_by_line(td, dd)`: from tables/drug_line_response.parquet rows with selective == True: {cell_name: [(dd,
  sel_z), ...]} sorted by (-sel_z (NaN last), dd); else parsed from drugdoses.selective_lines text "A549 (24.2), ...".
- `lnx` per line: dr = drivers, ch = driver_changes, tp = tp53_status, sel = the selective dd of its cell_name, sz =
  sel_z rounded to 1, v = vault note path (by line index, else by cell_name).
- `vault_base` = links.vault_base() or "". Vault paths from vault/.tahoemap-paths.json.

## AN-18 Literature verdicts (D3 layer) - html_map.py:1450-1488
- Only when vault.review_fingerprint(out) is not None: for each connection of vault.review_connections (gene a's
  review on gene b) with both genes on the map and the pair in shown_pairs and a verdict: kind index of (vault.
  verdict_label label, explanation, shown_verdict, check_status); citations = number of ";"-separated items. Outputs
  `lit` (flat [a, b, kind, citations]), `lit_v`.

## AN-19 Direction block - html_map.py:706-905
- DirBlock: direction_view.load(out, cache=False) (exceptions OSError, ValueError, KeyError, TypeError -> the block
  says why). For each display row in direction_view order: cells = kind in SENSITIVITY ∪ SELECTIVITY or target_type in
  DRUGDOSE_TARGETS; source entries; target entry (gene) or target_dd (cells); a row that touches no page gene goes to
  out_rows. Texts: source_text, alert_short, notes_short, sign_text, kind_text, q_words (q_text with "0e+00" ->
  "< 1e-45"), reading, false_words ("false (group) N% (up to M%) of G arrows"; "non-specific N%"; `_pct_text`: "under
  1%" for 0 < x < 0.005 else whole percent).
- kgs = kind index (unknown 15) + 16 x grade index (unknown 3) + 64 x (sign + 1) + 256 x has_alert + 512 x full + 1024
  x n_notes. full = the row is among those common.cap_keep(alerts, N_DIR = 8) keeps in one of the lists (gene up,
  gene dn, gene ce, non-gene source); only full rows carry their reading.
- encode: strings interned most frequent first (Counter.most_common; ties in first-seen order); templates replace the
  source text by \x01 and the target name by \x02 (`_templ` / `_fill`); 11 ints per row (DIR_FIELDS); plus kinds,
  grades, words, caveats, ORDER, counts, n_rows_stage, n_edges_stage, n_rows, n_edges, n_rows_out, n_rows_out_alert,
  rows_out_sources (sorted by name), lines. Output `dir`.

## AN-20 Data block, page, stamp - html_map.py:1274-1304, 1491-1547
- Data keys: v, title, made (today's date), n, scale {cos 100, fdr 100, fold 100, z 10}, col, sym, x, y, xs, ys
  (+ spread), mod, arm, name, fn, alias, cpm, nup, nupa, ndn, ndna, nlx, why, efo, rel, reln, pw, up, dn, dct, ln, lnw,
  (upd, dnd), lnn, lnc, ln_all, fl, dd, ddf, lines, organ, mods, palette, ref, labels_from, min_responsive, embed,
  line_z, line_z_cal, line_chance, novel_ok, novel_blocked, mod_z, edges, k_edges, grule, tour, n_partners, n_drugs,
  n_lines, halves, n_mod_drugs, dir, explorer_base, pp, flw, afl, cfl, pwords, q_zero, drg, ddx, lnx, vault_base, lit,
  lit_v.
- `_encode`: json.dumps(separators (",", ":"), ensure_ascii=False, allow_nan=False), keys starting with "_" left out,
  "<" -> "<". `render`: `_TEMPLATE` with __TITLE__ (title without "<", "&" -> "and") and __DATA__.
- Write OUT/map/gene_map.html through gene_map.html.tmp and common.replace_file. Size > WARN_MB = 25 MB -> a log
  warning only.
- Stamp (stages/map.json, VERSION 11) info: version, file, bytes, mb, bytes_by_part (rel, up, dn, ln, fn, dir, edges,
  tour: each re-encoded alone), warn_mb, site_url, explorer_base, genes_on_map, genes_searchable, genes_with_partners,
  graph_edges, graph_edges_bytes, modules, module_labels_from, reference, partners, drugs, lines, fn_chars,
  literature_verdicts, review (vault.review_fingerprint), spread_layouts, tour_dims, tour_bytes, flag_texts, direction,
  direction_rows, direction_rows_full_text, direction_rows_stage, direction_rows_no_page_gene, direction_bytes,
  minutes.

## AN-21 Page script: decoding - html_map.py:1745-1773, 1866-1907, 2428-2453, 3484-3489
- partnersOf(i): per 4 ints {j, cos = /100, fdr = /100 (null when < 0), ev = f & 3, locus f & 4, rt f & 8, group f &
  16, known f & 32, novel f & 64, lin f & 128, string = (floor(f / 256) % 128) x 10, rs = floor(f / 32768) % 4, pw =
  floor(f / 131072) - 1}.
- graphEdges(): base64 -> little-endian indices; rows with an end >= N or a == b skipped; cos int8 / 100; ev (2 when
  absent); CSR adjacency.
- Tour: VV[i, a] = q[i, a] x sc[a] / 127.
- Direction rows: dirRow(k) decodes kgs (kind = & 15, grade = >> 4 & 3, sign = (>> 6 & 3) - 1, alert & 256, full &
  512, notes >> 10) and the texts (`fillT`: \x02 -> target, then \x01 -> source).

## AN-22 Page script: the two map layouts - html_map.py:2027-2124, 2351-2374, 2413-2420
- norm(xa, ya): x0, x1 = quantiles 0.005 and 0.995 of x (index round(q (n - 1)) of the sorted values), same for y;
  centre (x0 + x1) / 2; s = max(x1 - x0, y1 - y0, 1e-9) / 2; X = (x - cx) / s.
- LAY = [norm(x, y), norm(xs, ys)]; LAYM = the spread layouts (when all four arrays have N values); spread s in [0, 1]
  (default 1 when the spread layouts exist, else 0); drawn position = LAY + (LAYM - LAY) x s.
- Animation: cubic ease, 750 ms between layouts, 160 ms for the slider, 900 ms for "Spread ⇄"; the view eases 0.28
  per frame toward the target; zoom range K0 x 0.3 to K0 x 400 (K0 = max(10, min(w, H) / 2 x 0.9)); centreOn zooms to
  0.42 min(w, H) / (largest |dx|, |dy| to a partner), clamped to K0 x [1.2, 40].

## AN-23 Page script: map drawing, legend, hit test - html_map.py:1790-1864, 2081-2170, 2213-2329, 2381-2412
- Colour by module: PALETTE[(m - 1) % 20], module 0 grey; by arm: + "#eb6834", - "#2a78d6", "." grey.
- Alpha: 0.13 outside the highlighted module or the highlighted drug-dose genes, 0.4 for non-partners while a gene is
  selected; groups drawn by (alpha, grey first).
- Module labels: per module (per arm on the signed map when opp) at the centroid; only module ids <= 40 unless zoomed
  (> 2.2 x K0) or highlighted; a label longer than 60 characters cut to 58 + "…".
- Selected gene: partner lines coloured green when cos > 0 else red, alpha 0.35 + 0.6 |cos|, width 0.8 + 2.4 |cos|;
  labels: selected, partners in list order, arrow ends; a label that overlaps one already drawn is skipped (Labeler).
- nearest(): the closest point within max(6, r + 3) px; on equal distance, a gene of the highlighted module.
- Legend: per module "M<id> <disp or label>" with the count of map genes, covariate badge, "no module" count; arm key
  counts and a fixed sentence (2389).

## AN-24 Page script: direction lists and arrows - html_map.py:1913-2024, 2171-2212, 2332-2347, 2894-2935, 4099-4164
- dirCap(list, n): shown = position t < n, or no alert and fewer than n unflagged rows seen; more / moreAl counts.
- dirCountsText: "N rows, k with ⚠, nn with notes; grade A a, B b, C c" (+ the caveat sentence).
- Map arrows: the selected gene's up and dn rows, capped by dirCap(8) unless "show all"; one arrow per ordered pair
  (first row in ORDER); ends off the map skipped.
- Physics arrows: per ordered pair of shown genes the first row in ORDER and the row count; pairs sorted by that row;
  cap 3,000 by the dirCap rule.
- ArrowBatch: line width by grade AW = [2.4, 1.6, 1.15], alpha AA = [0.95, 0.85, 0.75] (x 0.6 when dimmed), C dashed
  [4, 3]; head by sign: +1 filled triangle, -1 bar, 0 open circle, ±2 (response kinds) open triangle / double bar.
- dirTip: rows between the selected gene and the hovered gene, dirCap(3).

## AN-25 Page script: the force simulation - html_map.py:2455-2633
- State: alpha, alphaMin 0.002, alphaTarget 0, alphaDecay = 1 - 0.002^(1/300) (~0.0205), vDecay 0.4, rep 30, spr 1,
  centre 0.03, theta2 0.64 (theta 0.8), s0 30, pushLen 6, dmin2 4, MAXD 52 (quadtree depth), jiggle = LCG seed 7
  ((seed x 1103515245 + 12345) & 0x7fffffff, scaled to ±0.5e-3).
- Per tick: alpha += (alphaTarget - alpha) x alphaDecay. Springs (each edge k between a, b; w = |cos|): estr = w /
  max(1, min(deg a, deg b)); bias = deg a / (deg a + deg b); rest length L = s0 (1.6 - w); with "opposite genes repel"
  and cos < 0: no force when l >= s0 x pushLen (180), else L = 180; d = (x_b + v_b) - (x_a + v_a), l = |d|; f = (l - L)
  / l x spr x alpha x estr; v_b -= d f bias; v_a += d f (1 - bias).
- Repulsion: Barnes-Hut quadtree; a cell of width w counts as one body at its centre of mass when w² < theta2 x l
  (l = squared distance); for a point or such a cell, l < dmin2 (4) -> l = sqrt(4 l); v += d x (-rep x alpha x mass) /
  l (force ∝ 1 / distance). Coincident points get jiggle offsets.
- Centre pull: v -= x x centre x alpha. Move: v *= 0.6 (1 - vDecay); x += v; pinned genes held; NaN velocities -> 0.
- Re-heat to 0.8 (0.5 on the all-genes tab); drag: alphaTarget 0.3, heat 0.15; slider change: heat 0.3; rebuild:
  alpha 0.5 when >= 60% of the genes keep their positions, else 0.3 (all genes) or 1.

## AN-26 Page script: what each physics tab simulates - html_map.py:2636-2667, 2729-2893
- relSprings(ids, loc, minCos, evMin): each shown gene's top-partner rows (`rel`) with the partner shown, |cos| >=
  minCos and ev >= evMin, one spring per unordered pair (first seen). graphSprings: graph edges (AN-08) with both ends
  shown, |cos| >= minCos, ev >= evMin; falls back to relSprings without edges.
- Neighbourhood: breadth first from the selected gene, per depth (1..depth, default 2, up to 4) candidates = partners
  passing Min |cos| (default 0.30) and Evidence (default ev >= 1), score = |cos| x parent score, sorted descending
  (stable), added until Max genes (default 300, 20 to 2,000); with Direction "+ its genes" (default when the stage
  exists) up to 80 more genes from the capped direction rows, each held by a spring of cos 0.35 to the centre gene.
  Info text: counts per depth, springs, the selected gene's listed partners left out by Min |cos| / Evidence.
- Module: the genes of one module (default: the selected gene's module, else the highlighted, else the first); "outside
  genes (1 hop)": graph-edge neighbours outside the module passing the filters, by |cos| descending, at most max(30, 2 x
  module size); springs = graph edges touching the module.
- All genes: every map gene, springs = every graph edge passing the filters.
- place(): seed mulberry32(1234 + number of genes); module and all tabs start from the nodal layout scaled by 0.5 x
  sqrt(max(rep, 10) x max(c, 2) / centre) / rms (+ jitter ±0.25); other genes around their parent: depth-1 genes on a
  circle of radius 2.2 s0, others at random angle, radius s0 (0.8 + 0.6 u).

## AN-27 Page script: physics frame loop and drawing - html_map.py:2953-3198
- Steps per frame: at most TPS = 120 steps a second (a debt accumulated from elapsed time, at most MAXT = 12 a frame),
  while the time spent stays under BUDGET = 13 ms; one step every other frame when a step takes > 45 ms (avgTick = 0.8
  old + 0.2 new). The positions reached at a given wall-clock time therefore depend on the machine.
- Fit: with > 3,000 genes the bounds are the 1% / 99% quantiles of a sample of every ceil(n / 3000)-th gene, else min /
  max; scale clamp(min((W - 48) / w, (H - top - 26) / h), 0.002, 3), w, h at least 3 s0.
- drawEdges: 16 buckets = dimmed (8) + cos < 0 (4) + width class min(3, floor(4 |cos|)); width 0.35 + 3 w (pushers 0.3 +
  1.8 w, dashed), w = (class + 0.5) / 4; colour red when cos < 0 else green; alpha 0.14 dimmed, else dens x (0.3 + 0.5
  w) (pushers 0.1 + 0.25 w), dens = clamp(sqrt(160 / m), 0.08, 1).
- Arm labels on the module tab when the arm centroids are further apart than 1.3 x (sd+ + sd-) / 2.
- Labels: at most 451 placed; everyone labelled when n <= 150 or zoom > 1.8 (all-genes tab: zoom > 5), in order (not
  dimmed, degree descending).

## AN-28 Page script: the k-D tour - html_map.py:3443-3616, 3666-3726
- svd2: closed-form SVD of a 2 x 2 matrix. geo(Fa, Fz): principal angles th_c = acos(s_c) of Fa' Fz, path F(t) =
  [Ga_c cos(t th_c) + Gp_c sin(t th_c)] U'; rot (turn within the plane), flip (180° turn of the second column through a
  third axis), snap to exact axes. Random planes: 2k Gaussian draws (Box-Muller, mulberry32 seed 20261109), Gram-Schmidt.
- Projection: x_i = Σ_a V[i, a] F[a, 0], y_i = Σ_a V[i, a] F[a, 1]; rms = sqrt(Σ (x² + y²) / (2 n)), smoothed
  rmsS += 0.06 (rms - rmsS); scale = zoom x 0.45 min(W, H) / (3.2 rmsS).
- Motion: t += dt x speed (x 3 in axis mode) / max(path length, 0.15), dt <= 0.1 s; speed slider 0.02 to 1.00 rad/s
  (default 0.20). Compass: the 6 axes with the longest projections (drawn when >= 0.05, numbered when >= 0.3).

## AN-29 Page script: side-panel tables - html_map.py:3823-4201
- Gene card: name, function snippet (+ "full text" link when it ends in "…"), aliases, module and arm, level ("Level X
  CPM (pooled), expressed in nlx of L cell lines"), partner table, direction lists, drug-dose tables (up, down), line
  table, notes.
- Partner table: per row colour swatch (cos > 0 green else red), symbol, cos with 2 decimals, halves word (EVS[ev]:
  none / one / both), fdr (`fdrTxt`: "<0.01" below 0.01, else 2 decimals), badges (AN-07 bits); "k of N" with N =
  reln[0]; counts of rows with an alert (pAlert = ev < 2 | locus | rt | lin | rs > 0 | partner in efo).
- Drug-dose table: drug-dose label, fold (f100 / 100, 2 decimals), vs DMSO (dmsoCell: -1 "no DMSO value"; v < -1 ->
  fold of -v - 2 and "· other sign"), z (1 decimal), lines; "k of N" with N = dct rows; counts nup / nupa.
- Line table: line name, organ, ↑ count (⚠ flagged), ↓ count, strongest drug-dose each way (fold, z, flag) and the
  clean one; "k of N measured lines"; calibration sentence from line_z_cal / line_chance.
- Module card: arms sentence, label, label alert, covariate badge, + / − arm members ("k of n_plus"), drug-dose lists
  "DD (+z)" with "k of N" (N = drug-doses with |z| >= 1), responsive lines text.
- whyOut(w): the embed inclusion rule worded with embed info numbers.

## AN-30 Page script: search - html_map.py:4232-4297, 4460-4493, 4661-4669
- search(q) (lower case): at most MAX = 14 genes: exact symbol, exact alias, symbol prefix (sorted by symbol length,
  then on-map first, then alphabetical), alias prefix, symbol substring, name substring (q >= 3 characters); direction
  sources (exact or prefix; exact first, shorter, alphabetical); drugs, lines, drug-doses (`extraMatches`: exact first,
  then drug < line < drug-dose, shorter, alphabetical; exact extras placed after exact genes; up to 6 extras always).
- fromHash: the URL hash (lower case) matched to a symbol, else to the first search hit when it is that symbol or alias.

## AN-31 Page script: drug, drug-dose, line and source cards - html_map.py:4298-4452
- Drug card: doses with ddCountTxt ("N genes up, M down (q < 0.10 and at least 1.2x)"), ddFlags, nbHtml (tier and
  alert; ⚠ when tier == "artifact"), resHtml (⚠ + resembles_note), dose plates, Tahoe vs ChEMBL table, comparison
  status, mechanism classes.
- Drug-dose card: counts, drug (name parsed from the label with / \S+ [µu]M$/), flags, nb, res, "k of nSig genes named"
  (tu, td), highlighted map genes.
- Line card: organ, TP53 (tp53Words: "not recorded" -> "not recorded (presumed wild type)"), drivers, selective
  drug-doses: first K = 10 (sel_z, 1 decimal) and "k of N".
- Source card (direction source that is no gene of the page): rows capped by dirCap(8).

## AN-32 Page script: help text and status - html_map.py:4495-4606, 4609-4660
- ppText: partner preservation per layout (whole percent), chance share; the sentence chosen by nod < 0.5.
- HOWTO_MAPS, HOWTO_PHYS, HOWTO_DIR: fixed prose with numbers from grule (gv(key, default)), D.k_edges, D.tour.k,
  D.afl, D.flw, DR.*; status line and map note.

## AN-33 Page script: test interface - html_map.py:4674-4712
- window.TAHOE_MAP: select, search, data, tab, bench, state, sim, screen, stats, benchTick, spread, hasSpread,
  searchItems, extra, highlighted, positions, mapScreen, tour, tourPositions, tourVector, tourAxes, tourMode, tourPlay,
  tourBench, tourScreen, panel, direction (per list: rows as edge lines, _shown, _more, _counts, _caveats, _full),
  dirArrows, mapArrows. Used by tests/checks.py and tests/test_surfaces.py through Playwright.

# Part 2 - Items

One item per place that conflicts with the user's requests (brief section 1), the decisions D1-D5 or the rules
A1-A6, plus KEEP items where a rule is touched but the code already meets it. Each item gives what the code does (key
line quoted), the rule, the proposed disposition and the owning area. There is no 'map' area: the map is a surface, so
its own fixes belong to `surfaces`; a fix that must be made in the stage that writes a value belongs to that stage's
area, and the map then only reads it. CORE-nn, TABLES-nn, SPACE-nn, DIRECTION-nn and VAULT-nn refer to the other
audit files in plan/spec/audit/.

General rule for the conversion (applies to every C2 / C4 item below): the side panel is a preview of the explorer. A
preview list shows the first k rows in a data order (the stage's rank, ties by keys.py keys or marked), never a
selection that depends on a flag; it states "k of N" with N = every row of the source table for that entity; flags are
shown only in a flag cell (flag ids and registry text) and as flag tallies. The page prints numbers and their
definitions; prose that reads meaning into the numbers goes.

## html_map.py - module text, imports and constants

### MAP-01 — C1 — tahoemap/html_map.py:1-277
- Code: the module docstring: "Probable direction ... what probably acts on it", "Upstream rows ... Downstream rows",
  "the NODAL map (... the two arms of a pathway form one island)", "green line = moves with it, red = moves opposite",
  "locus / readthrough / known / novel flags", "Alerts, not removal. An item with a reason for doubt ...", "the rough
  DMSO-referenced fold (a sign check)", "a shift the tables stage cleared", "line style by grade (A thick, B thin, C
  dashed), head by sign (raises: a filled head, lowers: a bar ...)", "'novel?' only when ...".
- Rule: A5 (no interpretation words, also in docstrings: brief section 4 lesson), D2 (no arrows, signs, grades).
- Disposition: NUMBERS-ONLY - rewrite the docstring as a list of inputs (file, columns), selections (rank, "k of N"),
  scalings and data keys, with the numeric definition of each shown value; no "probable", "novel", "known", "rough",
  "reason for doubt", "moves with", "pathway", "arms". Area: surfaces.

### MAP-02 — C6 — tahoemap/html_map.py:264-276, 297
- Code: docstring entries `lit, lit_v ... only when OUT/review holds literature reviews (tahoemap/review) ...
  vault.pick_verdict ... "established (supported)" ...`; VERSION note "4: ... literature badges with their check".
- Rule: D3 (the AI literature-review layer is removed).
- Disposition: DELETE - with the literature block (MAP-118). Area: surfaces.

### MAP-03 — C1 — tahoemap/html_map.py:296-313
- Code: VERSION history comments: "5: alerts instead of removal", "6: probable direction (direction stage): side-panel
  lists and arrows", "11: vs DMSO (rough), a sign check ... '⚠ annotations disagree'; a module card's alert keeps one ⚠".
- Rule: A5 (lesson: no interpretation words in comments and docstrings either), D2.
- Disposition: NUMBERS-ONLY - one line per version naming the data keys added or removed. Area: surfaces.

### MAP-04 — C9 — tahoemap/html_map.py:291
- Code: `from . import direction_view as DV` at module top; 27 DV names used (Dependencies).
- Rule: brief 3.5 (direction.py / direction_view.py are replaced by comparisons.py / comparisons_view.py; the first
  attempt broke html_map when comparisons landed because of this top-level import).
- Disposition: FIX - the map imports comparisons_view only inside the code that builds the comparisons part (or the
  comparisons package keeps `direction_view` importable with every name listed under Dependencies until the map
  converts in round 7); `import tahoemap.html_map` must succeed with direction_view absent. Area: surfaces
  (comparisons keeps the shim).

### MAP-05 — C6 — tahoemap/html_map.py:293, 1459, 1468, 1482, 1537
- Code: `from . import vault as V` at module top, used only for `V.review_fingerprint`, `V.review_connections`,
  `V.verdict_label`; vault.py itself imports `tahoemap.review.verify` at module top (vault.py:145).
- Rule: D3 (tahoemap/review is deleted); brief 3.5 lesson (a top-level import of a deleted module breaks the stage).
- Disposition: DELETE - drop the vault import and every V.* use in the same commit as the literature block (MAP-118);
  `import tahoemap.html_map` must succeed with tahoemap/review and the vault's review names absent. Area: surfaces.

### MAP-06 — C2 — tahoemap/html_map.py:314-316, 318, 323, 909, 1505
- Code: `N_PARTNERS = 15`, `N_DRUGS = 8`, `N_LINES = 5`, `N_MOD_DRUGS = 10`, `N_DIR = 8`; `run(out,
  partners=N_PARTNERS, drugs=N_DRUGS, lines=N_LINES, ...)`; every capped list prints "k of N shown · all N in the
  explorer ↗" (kOfN, 3844-3848).
- Rule: A4 (capped lists state "k of N" and the full list is saved elsewhere).
- Disposition: KEEP - the caps are preview sizes of lists that the explorer holds in full and the page says "k of N";
  conditions: the cap is by data rank only (MAP-29), N counts every row of the source table (MAP-39, MAP-67, MAP-68,
  MAP-73), and the caps are written to the stamp (they are: partners, drugs, lines). Area: surfaces.

### MAP-07 — C2 — tahoemap/html_map.py:318-319, 608-619, 3886, 3894-3897
- Code: `MOD_Z = 1.0`; `o = np.array([i for i in np.argsort(-v, kind="stable") if v[i] >= zmin])`: a module's
  drug-dose lists hold only drug-doses with sign x pooled module z >= 1, and "k of N" counts N among those; "none with
  |z| ≥ 1".
- Rule: A4 (a threshold decides presence), user request "Nothing should be excluded".
- Disposition: UNCAP - rank every drug-dose by sign x pooled module z (Dn rows, NaN last), show the first 10 with "k of
  Dn"; the count with |z| >= 1 may stay as a statistic with its definition. Area: surfaces.

### MAP-08 — C2 — tahoemap/html_map.py:320, 965, 4022
- Code: `LINE_Z_FALLBACK = 4.0  # per-line |z| cut when tables/info.json has none`; `line_z =
  float(tinfo["line_z_threshold"]) if line_z_cal else LINE_Z_FALLBACK`; the text "(not calibrated in this run: a
  per-line z of 4-5 can arise by chance)".
- Rule: A4 (a constant of the surface decides which per-line values are shown), A5.
- Disposition: FIX - no fallback constant in the map: the per-line cut (if any) is read from tables/info.json; when it
  is absent the map shows the values without a cut (MAP-58) and says that tables wrote no cut. Area: surfaces.

### MAP-09 — C1 — tahoemap/html_map.py:328-334, 1300, 4057-4059
- Code: `LINEAGE_WORDS = ("lineage pair: both genes are expressed in few cell lines, mostly the same ones, and such genes
  often move together whatever their regulation; ...")`; `READSHARE_WORDS = {1: "near-identical paralogues: reads can be
  counted for either gene", 2: "a pseudogene and its parent gene ...", 3: "one is a read-through transcript ..."}`.
- Rule: A5 ("often move together whatever their regulation" reads meaning into a correlation); A3 (flag text belongs
  to the flag registry).
- Disposition: FLAG - the badges become flag ids of flags_registry.json (lineage_pair, read_sharing_paralogue,
  read_sharing_pseudogene, read_sharing_readthrough) with registry templates that state the rule and its numbers
  (lineage_p, number of lines expressing each gene, sequence identity or annotation source), no causal wording; the map
  reads the registry. Area: surfaces (templates: contract).

### MAP-10 — C1 — tahoemap/html_map.py:325, 700-701, 1750, 4068, 4538
- Code: `EVIDENCE = {"not reproduced": 0, "one half": 1, "both halves": 2}`; the partner column "halves" prints
  `EVS = ["none", "one", "both"]`; log "both halves", "one half".
- Rule: A5 (a category word in place of the numbers it was cut from: relations' REPRO_FDR = 0.10, ONE_HALF = 0.5,
  SPACE items), A3 (the category is used as an alert, MAP-41).
- Disposition: NUMBERS-ONLY - relations writes cos in half 1, cos in half 2 and fdr (space owns the category,
  SPACE items); the partner table prints those numbers; the category, if kept, is a flag id in the flag cell only.
  Area: space (numbers) + surfaces.

### MAP-11 — C1 — tahoemap/html_map.py:335-339, 1756
- Code: `PALETTE` of 20 colours; `modColour = m => m > 0 ? PAL[(m - 1) % PAL.length] : GREY`; comment "Modules are
  numbered by size, so the big ones get these".
- Rule: C1 (colour meant as meaning), A6.
- Disposition: KEEP - the colour is a function of the module number only (graph numbers modules by size; ties are the
  graph's, SPACE items); it carries no verdict. Area: surfaces.

## html_map.py - reading and number formatting

### MAP-12 — C9 — tahoemap/html_map.py:343-350
- Code: `cols = [c for c in columns if c in have]`; `filters = [f for f in filters if f[0] in have] or None`: an absent
  column silently becomes a default downstream (`_num` NaN, `_bool` False, `_str` ""), an absent filter column returns
  every row.
- Rule: silent failure (C9); brief section 4 lesson ("Readers of partitioned tables must filter rows even when the
  caller's columns leave out the key columns").
- Disposition: FIX - check every input against its schema.FileSpec (columns and dtypes of the stage version the map
  needs); a missing required column stops the stage with a message; an optional column that is absent is listed in the
  stamp (`columns_absent`). Area: surfaces (FileSpecs: contract).

### MAP-13 — C9 — tahoemap/html_map.py:365-369, 1073, 1108, 1174, 1176
- Code: `return np.where(ok, np.rint(np.where(ok, x, 0.0)), fill).astype(np.int64)` with fill = 0 for cos, z,
  n_lines_up / down and the per-line z: a NaN value is printed as 0 (cos "+0.00", z "0.0", lines "0").
- Rule: A4 (a missing value is replaced by a number), silent failure.
- Disposition: SCHEMA - a distinct sentinel for "no value" in every scaled field (e.g. the minimum int32, or a parallel
  mask), printed as "no value"; tested with a NaN fixture. Area: surfaces.

### MAP-14 — C2 — tahoemap/html_map.py:384-395, 1107, 1173, 1175
- Code: `out[ok] = [int(round(float(f"{v:.2f}") * 100)) ...]`: the fold is embedded as 2^lfc rounded to 2 decimals; a
  fold below 0.005 prints "0.00×", the log2 value is not on the page.
- Rule: "results as raw as possible"; A4 (a value truncated to a bound).
- Disposition: SCHEMA - embed lfc (log2 fold) with 3 significant digits beside the fold (or the fold with 3 significant
  digits), keep the 2-decimal fold for parity with the look-ups only where it is not 0.00. Area: surfaces.

### MAP-15 — C4 — tahoemap/html_map.py:372-381, 1087, 1110-1111, 3935-3941
- Code: `other = np.isfinite(x) & np.isfinite(l_) & (l_ != 0) & (np.abs(x) >= np.log2(1.2)) & (np.sign(x) !=
  np.sign(l_))`; `return np.where(other, -f - 2, f)`: a flag rule ("other sign against DMSO") with a literal threshold
  evaluated in the surface and folded into the value's code.
- Rule: A3 (flags are computed from finished numbers only in flag functions; flag thresholds are read only inside
  FLAG_FUNCTIONS: brief section 4 ft_scan lesson), "flags should have no impact".
- Disposition: FLAG - tables writes the flag id (e.g. `dmso_sign`) through flags.py with its registry threshold; the map
  embeds lfc_vs_dmso as its own number and the flag id in the flag cell; no threshold literal in html_map.py. Area:
  tables (flag) + surfaces.

### MAP-16 — C1 — tahoemap/html_map.py:372-375, 1087, 1094, 3934-3942, 3947-3949, 3970-3973
- Code: column header "vs DMSO (rough)", tooltip "a sign check, not a replacement", "at least 1.2x the other way
  against the plate's two DMSO wells: read with care, not as a wrong value", "· other sign".
- Rule: A5 ("rough", "read with care"), D4 (the vehicle is a design label: allowed; the words are not).
- Disposition: NUMBERS-ONLY - header "fold vs vehicle wells of the plate" with its definition (the plate's vehicle
  wells, how many); the flag id from MAP-15 in the flag cell. Area: surfaces.

### MAP-17 — C2 — tahoemap/html_map.py:428-448, 1008, 4171-4173
- Code: `_TAG = re.compile(r"^\s*\[[^\]]{1,80}\]:\s*")`, `_REFS = re.compile(r"\s*\((?:PubMed|ECO|By
  similarity)[^)]*\)")`: the isoform tag and every evidence reference are removed from the UniProt / NCBI text without a
  mark; the cut at FN_CHARS = 110 ends in "…" and links to the full text.
- Rule: A4 (a cut text names where the full text is: met for the cut; not for the removed references).
- Disposition: KEEP for the marked cut; FIX - the snippet says "(references left out; full text in the explorer)" when
  _TAG or _REFS removed anything. Area: surfaces.

### MAP-18 — C9 — tahoemap/html_map.py:520-526, 958, 963, 967, 1081, 1262
- Code: `except (OSError, ValueError): return {}`: an unreadable info.json gives {}; the map then uses the fallback cut
  4.0 (MAP-08), novelty from file existence (MAP-50), the help's default rule numbers (gv defaults, MAP-131) without
  saying so.
- Rule: silent failure (C9).
- Disposition: FIX - an info.json that exists but cannot be read stops the stage with its path; an absent one is listed
  in the stamp and named on the page where its numbers would be. Area: surfaces.

## html_map.py - module labels

### MAP-19 — C7 — tahoemap/html_map.py:452-479, 1221, 1245, 1251, 2165, 2392-2393, 2399, 2808, 3364, 3915, 4179, 4534
- Code: `vlab = _validation_labels(out)`; `"label": vlab.get(mid) or fallback`: a module is named on the map, in the
  legend, in the picker and in its card by validation's best-matching gene set (published and suite gene-set lists
  matched by symbol); help: "their labels are the best-matching gene set (validation stage), else their top genes".
- Rule: A2 (cross-references are applied after the numbers, in the xref layer, and shown as cross-references), C7.
- Disposition: XREF - the module's name is "M<id>"; the gene-set match is shown as a labelled cross-reference ("xref:
  best-matching set <name> (<source>), overlap k of n, q ...") read through xref_registry from the xref layer; it
  changes no order, colour or label position. Area: validate-genotype (xref table) + surfaces.

### MAP-20 — C6 — tahoemap/html_map.py:452-479, 1245
- Code: the label comes from validation/module_labels.csv whatever its source; validate's label sources include
  "control" (the 19 control_sets.json lists, VAULT-08).
- Rule: brief 3.6 (AI-compiled lists are off by default; `--with-suite-lists` turns them on, labelled as suite lists).
- Disposition: OPTION-OFF - a label from a suite list appears only with `--with-suite-lists`, marked "suite list".
  Area: validate-genotype.

### MAP-21 — C9 — tahoemap/html_map.py:465-479
- Code: `mcol = low.get("module") or next((c for c in df.columns if "module" in c.lower() and ...numeric...))`; `lcol =
  next((low[c] for c in _LABEL_COLS if c in low ...))`, else the first object column; `if ... int(m) not in out_`: the
  first row per module wins.
- Rule: silent failure (a column chosen by guessing its name), A6 (first row in file order).
- Disposition: FIX - read the columns the FileSpec of validation's labels table names; one row per module (key
  checked). Area: surfaces.

### MAP-22 — C1 — tahoemap/html_map.py:482-496, 1249, 2392-2393, 3915-3917, 4179
- Code: `label_display` / `label_alert` from validate ("the label with its alert tags '⚠ read-sharing copies', '⚠
  lineage-restricted', '⚠ Y-chromosome genes'"); the card prints `md.lal` with ⚠.
- Rule: A5 (⚠ as a verdict on a label), A3 (flag text), A2 (chromosome Y membership is an annotation).
- Disposition: FLAG - module flags as flag ids with their numbers (e.g. "k of n members are read-sharing copies";
  "k of n members on chromosome Y": an xref flag) in the module's flag cell; label_display goes. Area:
  validate-genotype + surfaces.

### MAP-23 — C3 — tahoemap/html_map.py:499-507, 1234, 1245-1246, 2399
- Code: `fallback = _top_genes_label(r.get("top_plus"), r.get("top_minus"))` -> "A, B, C | − D, E": without a validation
  label the module's name is made of gene symbols; the legend title says "labels: top genes".
- Rule: A1 / A6 (a name made from labels identifies a numeric object).
- Disposition: LABEL-FREE - the module is named "M<id>"; its top members are a separate list (MAP-24). Area: surfaces.

### MAP-24 — C4 — tahoemap/html_map.py:499-507, 510-517, 1246-1247, 3899-3904
- Code: `marked_names(_str(plus), k_plus)` with k_plus = 3, k_minus = 2 (common.marked_names: "a member with an alert,
  'SYMBOL ⚠', keeps its place, and the strongest without one are not pushed out"): which members are named depends on
  their alert marks; the fallback label states no "k of N" (the arm lists do, armKofN).
- Rule: A3 (a flag decides which names appear), A4 ("k of N").
- Disposition: FLAG + UNCAP - the first k members by |projection| (graph's order), flags in a flag cell, "k of n_plus"
  / "k of n_minus". Area: surfaces.

### MAP-25 — C3 — tahoemap/html_map.py:510-517, 973, 987-988, 1247
- Code: `fo_sym = set(eg["symbol"].astype(str)[_bool(eg, "evidence_flagged_only")])`; `names = [x + (f" {ALERT}" if x
  in fo_sym else "") for x in names]`: members are marked by matching symbol strings of a text list.
- Rule: A1 / A6 (a join by label text; two tokens with one symbol are both marked), A3.
- Disposition: LABEL-FREE - graph writes the arm members as col lists with their flag ids (SPACE items); the map joins
  by col. Area: space + surfaces.

## html_map.py - flags and the cap rule

### MAP-26 — C1 — tahoemap/html_map.py:530-545, 1106, 1161
- Code: `p = f"cell-cycle shift, explains ~{m.group(1)}% of this change"`; `p = f"cell-cycle shift, explains
  ~{int(round(100 * float(cc_share)))}% of this change"`.
- Rule: A5 ("explains": a causal reading of a regression share).
- Disposition: NUMBERS-ONLY - "cc_share = 0.87 (share of this lfc predicted by the drug-dose's S / G2M score shift,
  definition in docs/flags.md)" in the flag cell. Area: surfaces.

### MAP-27 — C7 — tahoemap/html_map.py:543, 579-580, 1106, 1118, 1161
- Code: `cc_share` of drug_effects / line_effects is printed inside the numeric drug and line rows' flag text.
- Rule: A2 (cc_share exists only through a published gene list, Tirosh 2016 S / G2M, matched by symbol: TABLES items).
- Disposition: XREF - cc_share is an xref column (xref/effects) read through xref_registry; the map shows it as a
  labelled cross-reference in the flag cell, never in the numeric columns. Area: tables (moves the column) + surfaces.

### MAP-28 — C1 — tahoemap/html_map.py:548-589, 1298-1299, 3856-3876, 3877, 4518-4527
- Code: FlagTable kinds 1 "alert" (⚠ + text), 2 "cell-cycle shift that is not the explanation", 3 "a caveat token", 0
  "other"; `text = text or "artifact flag"`; flagHtml: "(so it is no artifact flag here)", "(a caveat, not an artifact
  flag)"; flagTitle "alert: " / "flags: "; `afl`, `cfl`, `flw` from common.ARTIFACT_FLAGS / CAVEAT_FLAGS / FLAG_TEXT.
- Rule: A5 ("artifact", "alert", "caveat" as verdicts), A3 (flag text comes from the registry), brief 3.2 (flags.py
  and flags_registry.json hold every flag id with rule, source, level, template).
- Disposition: FLAG - the page embeds flag ids and the registry rows it needs (id, level, template text); the flag cell
  shows ids and template text; no fixed words in html_map.py. Area: surfaces (registry: contract).

### MAP-29 — C4 — tahoemap/html_map.py:592-605
- Code: `return (rank < k) | (ok & (rank_ok < k))`: the rows shown are the first k plus, beyond them, any of the first
  k rows without an alert; with flags blanked or randomised (TAHOEMAP_FLAGS_TEST) the shown rows change.
- Rule: A3 (no row depends on a flag), user request "Flags should have no impact".
- Disposition: FLAG - the cap keeps the first k rows by data rank only; the flag tally (rows with a flag among the
  shown and among all N) is printed beside "k of N". cap_keep and its import of common.cap_keep (cap_rule) go from
  html_map.py. Area: surfaces.

### MAP-30 — C3 — tahoemap/html_map.py:612-613
- Code: `o = np.array([i for i in np.argsort(-v, kind="stable") if v[i] >= zmin])`: ties in pooled module z keep
  drug-dose row order (drugdose.csv: drug name then dose, CORE-77).
- Rule: A6 (ties broken by data keys or marked, never by names).
- Disposition: LABEL-FREE - ties by keys.dd_key, tie groups marked in the row. Area: surfaces.

## html_map.py - the vector-space tour block

### MAP-31 — C2 — tahoemap/html_map.py:647-656, 3451-3452, 3683-3685
- Code: `pos = [...top_pos_genes...][:k_axes_genes]` (3), `dp_ = [...top_pos_drugdoses...][:k_axes_dd]` (2): an axis is
  named by its first 3 genes and 2 drug-doses at each end, no "k of N".
- Rule: A4 ("k of N", full list elsewhere), A6 (an axis identified by label text).
- Disposition: UNCAP - the axis is "axis a (var %)"; its end lists say "3 of G genes, 2 of Dn drug-doses ·
  embed/components.parquet / explorer"; the names are a display of the component's loadings, ordered by loading (ties
  by keys). Area: surfaces.

### MAP-32 — C9 — tahoemap/html_map.py:632, 637
- Code: `U = np.load(p, mmap_mode="r")`; the memory map is never closed (released only when `U` goes out of scope).
- Rule: brief section 2 / section 4 (Windows: memory maps closed before a rename or delete; an open map of
  embed/gene_unit.npy blocks a later rewrite of that file in the same process, e.g. `tahoe run --redo embed` after map
  in one call).
- Disposition: FIX - read the rows with a plain file read or close the map explicitly (`del U` after copying, or
  `U._mmap.close()` in a finally block) before returning. Area: surfaces.

### MAP-33 — C2 — tahoemap/html_map.py:637-641, 3484-3489
- Code: `V = np.nan_to_num(np.asarray(U[cols], dtype=np.float64), nan=0.0)`; `V /= np.maximum(...norm..., 1e-12)`;
  `q = np.clip(np.rint(V / sc * 127), -127, 127).astype(np.int8)`: NaN coordinates become 0, rows are renormalised, and
  the values are quantised to steps of sc / 127 per axis; none of this is recorded.
- Rule: "results as raw as possible"; A4 (values changed without a mark).
- Disposition: SCHEMA - the tour block and the stamp record the quantisation step per axis, the number of rows with NaN
  set to 0 (and which entries), and the largest change of norm by the renormalisation; NaN rows are flagged. Area:
  surfaces.

### MAP-34 — C9 — tahoemap/html_map.py:629-636, 3478-3479
- Code: the block is `{}` both when embed/gene_unit.npy is missing and when "embed/gene_unit.npy does not cover the map
  genes"; the page then says "embed/gene_unit.npy was not found when the map was made" in both cases.
- Rule: silent failure (the page states a wrong reason).
- Disposition: FIX - the block carries the reason ("missing", "rows R < max col + 1"); the page prints it; the stamp
  records it. Area: surfaces.

## html_map.py - partners and graph edges

### MAP-35 — C2 — tahoemap/html_map.py:683-687, 702-703
- Code: `ok &= (ea >= 0) & (ea < n) & (eb >= 0) & (eb < n) & (ea != eb)`: graph edges with an end off the map, out of
  range, self pairs or non-finite cos are dropped; the block and the stamp give only the kept count.
- Rule: A4 (every pair is written, or counted with "k of N").
- Disposition: UNCAP - the block and the stamp give N (rows of graph/edges.parquet), unordered pairs, and the count
  dropped per reason (off-map end, self pair, non-finite cos, out of range); the page states "m of N edges drawn". Area:
  surfaces.

### MAP-36 — C8 — tahoemap/html_map.py:689-692
- Code: `o = np.lexsort((-np.abs(c), key))` then the first row per unordered pair: when both directed rows of a pair
  exist with the same |cos| and different cos (sign), the file order picks the one kept.
- Rule: A6 (ties broken by data or marked), C8.
- Disposition: FIX - check that both directed rows of a pair carry the same cos (graph writes one value per pair);
  otherwise keep the row with col_a < col_b's key order by keys.gene_key and mark the pair. Area: surfaces.

### MAP-37 — C9 — tahoemap/html_map.py:693, 2443, 3214
- Code: `ev = np.full(len(key), 2, dtype=np.uint8)  # a graph edge missing from relations: as both halves`; the page
  decodes a missing ev as 2 (`EV[k2] = ue.length > k ? ue[k] : 2`; springOf returns 2 when absent).
- Rule: silent failure (an unknown evidence becomes the strongest category), A4.
- Disposition: FIX - a separate code 3 = "pair not in relations" (no halves value), shown as such and passed by the
  Evidence filter only under "every relation". Area: surfaces.

### MAP-38 — C9 — tahoemap/html_map.py:1041-1042, 1053-1054
- Code: `rel["evidence"].map(EVIDENCE).fillna(0)`: an evidence string the map does not know, or a missing column, is
  coded 0 "not reproduced" and therefore raises the partner alert.
- Rule: silent failure (unknown -> a verdict).
- Disposition: FIX - unknown strings stop the stage (schema check, MAP-12); a missing column (no half spaces) gives a
  separate code "not tested" (the page already words EV_ALERT[0] for `halves == false`). Area: surfaces.

### MAP-39 — C2 — tahoemap/html_map.py:1034-1039, 1060-1061, 4044-4045, 4071-4074
- Code: `ok &= (ea >= 0) & (ea < n) & (eb >= 0) & (eb < n)`; `rel = rel[ok]`: relations rows with an end off the map
  are dropped before the counts; an on-map gene's partners that are off the map disappear, reln N counts only on-map
  partners, and off-map genes get no partner list at all.
- Rule: A4 ("k of N" with N = every row), user request "DO NOT HIDE INFO".
- Disposition: UNCAP - keep every relations row of every page entry (map genes and searchable genes); a partner without
  a map position is listed (no line drawn); N = rows of gene_relations.parquet for the gene. Area: surfaces.

### MAP-40 — C3 — tahoemap/html_map.py:1046-1048
- Code: `rank = _num(rel, "rank") if "rank" in rel else -np.abs(_num(rel, "cos"))`; `o = np.lexsort((np.nan_to_num(rank,
  nan=1e9), ea))`: ties in rank (or in |cos| in the fallback) stay in file order; NaN rank goes last.
- Rule: A6.
- Disposition: LABEL-FREE - relations writes rank with ties broken by keys and marked (SPACE items); the map reads rank
  and the tie mark; no fallback. Area: space + surfaces.

### MAP-41 — C4 — tahoemap/html_map.py:1049-1063, 3855
- Code: `r_alert = (ev < 2) | _bool(rel, "locus") | _bool(rel, "readthrough_risk") | efo_m[eb] | _bool(rel,
  "lineage_pair") | _bool(rel, "read_sharing_risk")`; `k = cap_keep(ea, ~r_alert, partners)`: which partners are shown
  depends on these flags (MAP-29); pAlert repeats the rule in the page script.
- Rule: A3.
- Disposition: FLAG - partners capped by rank only; r_alert becomes the partner row's flag ids (each reason its own id)
  and a tally. Area: surfaces.

### MAP-42 — C7 — tahoemap/html_map.py:1058-1059, 1070, 4053-4054, 4058-4059
- Code: alert reasons `locus` (same locus: genome coordinates), `readthrough_risk` (strand, distance, expression),
  `read_sharing` / `read_sharing_risk` (paralogue / pseudogene / read-through annotations) enter the partner alert and
  the badges.
- Rule: A2 (annotations are cross-references applied only after the numbers, as flags with no effect).
- Disposition: XREF - these are xref flags of the pair (xref/crossref part), read through xref_registry, shown in the
  flag cell with their source; they change no row (MAP-41). Area: reference-xref + surfaces.

### MAP-43 — C1 — tahoemap/html_map.py:1064-1072, 4061-4066, 4539
- Code: badges "STRING n", "pathway" (shared pathway name), "family" (same HGNC gene group), and "known" when none of
  them; flags bits 16 shared_gene_group, 32 known.
- Rule: A5 ("known" as a verdict), A2 (cross-references shown as such).
- Disposition: XREF - "xref: STRING combined score n; Reactome / KEGG pathway <name>; HGNC group <name>" with sources;
  the word "known" goes. Area: reference-xref + surfaces.

### MAP-44 — C9 — tahoemap/html_map.py:1067-1069
- Code: `rs_kind = np.where(_bool(rel, "read_sharing_risk") & (rs_kind == 0), 1, rs_kind)`: a read-sharing pair whose
  kind the map does not know is labelled 1 "near-identical paralogues".
- Rule: silent failure (a wrong label).
- Disposition: FIX - code 4 = "read-sharing, kind not given", worded from the registry. Area: surfaces.

### MAP-45 — C2 — tahoemap/html_map.py:1066, 1770, 4062
- Code: `sscore = np.clip(_scaled(_num(rel, "string_score"), 0.1, 0), 0, 127)`; page: `string: (Math.floor(f / 256) %
  128) * 10`: the STRING score is rounded to tens.
- Rule: "results as raw as possible".
- Disposition: SCHEMA - the score as given (0-1000, int) in its own xref field. Area: surfaces.

### MAP-46 — C2 — tahoemap/html_map.py:1073, 3826, 4068
- Code: `_scaled(_num(rel, "fdr"), 100, -1)`; `const fdrTxt = f => ... (f < 0.01 ? "&lt;0.01" : f.toFixed(2))`: fdr is kept
  to 2 decimals and every value below 0.01 prints as the bound "<0.01".
- Rule: brief section 4 lesson (q underflow: write log10_q beside q, print q via the log10 form), A4.
- Disposition: SCHEMA - embed fdr with 2 significant digits (or log10 fdr) and print it ("3.2e-05"). Area: surfaces.

### MAP-47 — C1 — tahoemap/html_map.py:3852-3853, 4046, 4052, 3223, 4538
- Code: `EV_ALERT = [... "not reproduced in the two random halves of the compounds", "seen in one random half of the
  compounds only: not the same sign in both halves of the compounds"]`; badge tooltip "...: this relation may not hold
  up"; header "one = strong in one random half only (not the same sign in both halves, no error estimate)".
- Rule: A5 ("may not hold up").
- Disposition: NUMBERS-ONLY - "cos half 1 = x, half 2 = y; fdr = z" with the definition of the halves. Area:
  surfaces.

### MAP-48 — C1 — tahoemap/html_map.py:4043-4080
- Code: partner table badges and legend: "⚠ same locus" ("neighbouring genes can correlate for genomic reasons"), "⚠
  read-through risk" ("read-through can make them correlate"), "⚠ via flagged drug-doses", "⚠ lineage pair", "⚠
  read-sharing copy", "⚠ = a reason for doubt: ...; such a relation keeps its place in the ranking".
- Rule: A5 (causal readings, ⚠ as a verdict), A3.
- Disposition: NUMBERS-ONLY + FLAG - the flag cell lists flag ids with registry text that states the rule and its
  numbers (distance in kb, strand, lineage_p); the legend defines the columns. Area: surfaces.

### MAP-49 — C1 — tahoemap/html_map.py:1071, 4051, 4078, 4539, 967-972, 1291
- Code: `64 * _bool(rel, "novel_candidate")`; badge "novel?" ("both halves, fdr <= 0.05, |cos| >= 0.5, not in any
  reference set, not the same locus"); "Novelty not assessed: ... so no pair is called novel"; help "novel?: a strong
  relation seen in both halves (fdr ≤ 0.05) and not found in those references".
- Rule: A5 ("novel" is named in the brief), A2 (a call that depends on reference sets).
- Disposition: DELETE - the word and the bit go; the xref layer may give "in no reference set (sources: ...)" as an xref
  flag (MAP-43), shown only as such. Area: space (relations drops novel_candidate) + surfaces.

### MAP-50 — C7 — tahoemap/html_map.py:967-972
- Code: `novel_ok = os.path.exists(os.path.join(out, "reference", "annotations.parquet"))` when relations/info.json has
  no novel_assessed: an xref file's existence decides whether a displayed call is made.
- Rule: A2.
- Disposition: DELETE - with MAP-49. Area: surfaces.

## html_map.py - entries, levels and counts

### MAP-51 — C3 — tahoemap/html_map.py:918-933, 2251, 4241
- Code: `order = np.concatenate([on, off])` (on = graph/nodes.parquet row order, off = col order); the entry index then
  breaks ties: nearest-point ties (`d === bd` keeps the lower entry unless highlighted), search ties after length
  ("on-map first", then alphabetical), the order of arrays the tests compare.
- Rule: A6 (orders by data keys), A1 test (variant P: permuted input order must give identical outputs up to the
  relabelling).
- Disposition: LABEL-FREE - entries ordered by keys.gene_key (map genes first, then the rest), so the page's arrays are
  the same under a permuted token order; tie groups (gene_key_tie_group) marked. Area: surfaces.

### MAP-52 — C2 — tahoemap/html_map.py:913-923, 928, 945-946
- Code: page entries are the rows of tables/genes.parquet; today the effects stage drops tokens (pooled CPM < 2, no
  usable symbol, kind != gene: CORE items), so those tokens are not on the page at all, and nothing marks a token with
  zero reads.
- Rule: D5 ("every layer, every token"; zero-read tokens flagged 'no reads in the source'), A4.
- Disposition: UNCAP + FLAG - once tables holds every token, every token is an entry (searchable); the flag id
  `no_reads_in_source` is shown in the gene card and in the search list. Area: surfaces (tables and core provide the
  rows).

### MAP-53 — C3 — tahoemap/html_map.py:935-938, 3813, 3818, 3839-3841, 4298-4299, 4661-4669
- Code: `sym = [s or f"col{c}" ...]`; the URL hash is `"#" + encodeURIComponent(D.sym[i])`; explorer links
  `"#/gene/" + xq(D.sym[i])`, `"#/drug/" + xq(name)`, `"#/line/" + xq(name)`; fromHash matches the lower-cased hash to
  the first symbol with that lower case.
- Rule: A1 / A6 (identity by label; two symbols that differ only in case resolve to the first entry).
- Disposition: LABEL-FREE - links and the hash carry the gene key (or col) with the label for display; fromHash accepts
  both, exact match before a case-insensitive one, and lists all matches when several. Area: surfaces (links.py
  format: core).

### MAP-54 — C9 — tahoemap/html_map.py:945-946, 4186-4189
- Code: `cpm = [round(v, 1) if v < 10 else int(round(v)) for v in np.nan_to_num(cpm, nan=0.0).tolist()]`: a missing
  CPM prints "Level 0 CPM"; a CPM of 0.04 prints 0.0.
- Rule: silent failure (NaN as 0), "as raw as possible", D5 (zero reads must be a flag, not a guess).
- Disposition: FIX - NaN as null ("no value"); CPM with 3 significant digits; zero reads carry the D5 flag. Area:
  surfaces.

### MAP-55 — C4 — tahoemap/html_map.py:950-953
- Code: `all_n = np.where(all_n >= 0, all_n, clean_n)  # an older tables stage: the clean count only`: without
  n_dd_up the flag-filtered count is printed as the count.
- Rule: A3 (a count changed by flags), silent fallback.
- Disposition: FIX - the map requires the tables version that writes n_dd_up / n_dd_down (all rows); the flagged
  tally is a separate number. Area: surfaces.

### MAP-56 — C4 — tahoemap/html_map.py:947-954, 1098-1099, 1177-1179, 3877, 4009-4010
- Code: `nupa` = n_dd_up - n_dd_up_clean, `dct[e, 2t + 1]` = rows with an alert, line rows "nu - nu_c" printed as
  "(⚠k)": counts of flagged rows beside the full counts.
- Rule: A3 (flag tallies are allowed in flag_tally columns).
- Disposition: KEEP - these are flag tallies beside counts of all rows; they change no other number (role flag_tally in
  schema.py; texts from the registry, MAP-28). Area: surfaces.

### MAP-57 — C5 — tahoemap/html_map.py:1107-1108, 1172-1176, 1241, 950-954, 3956-3958, 3996-3997
- Code: the drug-dose rows print the corrected fold (DD_lfc: plate factor, position correction, composition shift) and
  the corrected z; the line rows the per-line corrected fold and z; the counts are calls on corrected q; module lists
  the pooled module z of corrected values; no uncorrected value is on the page or linked.
- Rule: D1 (every corrected value keeps its uncorrected twin: DD_lfc_W0, DDL_lfc_W0, z_unscaled, call_unscaled, brief
  3.4).
- Disposition: TWIN - each drug-dose and line row embeds the twin (fold before the well-position correction, z
  unscaled) shown in a second column or the row tooltip; counts show the unscaled-call count beside. Area: surfaces
  (tables writes the twins).

## html_map.py - stage rules shown on the page

### MAP-58 — C2 — tahoemap/html_map.py:1155, 1166-1167, 1173-1176, 3995, 4030
- Code: `has_best = np.isfinite(bdd) & np.isfinite(bz) & (np.abs(np.nan_to_num(bz)) >= line_z)`; dd -1 otherwise and the
  cell prints "–" ("– = none at the cut"): a line's strongest drug-dose is hidden when its |z| is below the per-line
  cut.
- Rule: A4 (a threshold decides whether a value is shown).
- Disposition: UNCAP - print the strongest drug-dose each way with its fold and z always; "below the per-line cut" is a
  statistic or flag beside it. Area: surfaces.

### MAP-59 — C3 — tahoemap/html_map.py:973-983, 4183
- Code: `v = np.where(_bool(eg, "noise_rna"), -1, ...)`; the card: "a noise-class RNA (left out of the vector space by
  design)"; embed sets noise_rna by matching the symbol against atlas_core.NOISE_RNA_RE.
- Rule: A1 (a name pattern removes tokens from the numbers), A5 ("by design").
- Disposition: LABEL-FREE - the vector space drops no token by name (SPACE items); the pattern becomes an xref flag
  shown as such; the why code -1 goes. Area: space + surfaces.

### MAP-60 — C9 — tahoemap/html_map.py:973, 979, 4184
- Code: `why = [-2] * len(off)`; `nr = np.full(gK, -2, ...)`: a gene absent from embed/genes.parquet gets -2, printed
  "in the vector space but not laid out" (a wrong reason).
- Rule: silent failure.
- Disposition: FIX - a separate code "not in embed/genes.parquet" with that wording; the stamp counts each code. Area:
  surfaces.

### MAP-61 — C1 — tahoemap/html_map.py:2316, 4183-4184, 4469, 4543, 2741
- Code: "⚠ not on the map (not in the vector space: no partners or module)"; "⚠ Not on the map (not in the vector
  space, so no partners or module)"; search list "⚠ not on the map"; help "Genes that are not on the map (⚠, too few
  responses)".
- Rule: A5 (⚠ as a verdict on a state; "too few responses"), A3.
- Disposition: NUMBERS-ONLY - "no map position (vector space: n_responsive_contexts = w of min_responsive needed ...)"
  as a plain note or a flag id; no ⚠. Area: surfaces.

### MAP-62 — C1 — tahoemap/html_map.py:4097-4098, 2319, 3923, 4055, 4076, 4180, 4535
- Code: `EFO_TXT = "in the vector space only through drug-doses that carry an alert (artifact flags at every significant
  pooled drug-dose and per-line response)"`; "its place on the map and its partners rest on those drug-doses"; "so all
  its partners rest on those drug-doses".
- Rule: A5 (a reading of the flag's consequence), A3.
- Disposition: NUMBERS-ONLY - the flag id `evidence_flagged_only` with its registry definition (counts of significant
  drug-doses with and without flags). Area: surfaces.

### MAP-63 — C4 — tahoemap/html_map.py:4085, 4090-4091, 4535
- Code: whyOut / help: "the X active, trustworthy drug-doses ... (drug-doses with ≥ min_active significant genes ...,
  and no untrusted flag)"; "the vector space (and with it the maps, partners and modules) is fitted on trustworthy
  drug-doses only, without those whose only wells are on an unreliable plate, whose position effect could not be
  corrected, or whose wells disagree (embed stage)".
- Rule: A3 (flags remove drug-doses from the numbers of the space; SPACE items), A5 ("trustworthy").
- Disposition: FLAG - the space is fitted on every drug-dose (SPACE items); the map text then drops the sentence and
  the words. Area: space + surfaces.

### MAP-64 — C3 — tahoemap/html_map.py:4538
- Code: help: "the compounds were split at random into two halves (a hash of the compound name) and the space fitted on
  each".
- Rule: A6 (seeds from labels: embed's `stable_seed("half", salt_base(drug))`, SPACE items).
- Disposition: LABEL-FREE - the halves come from keys.compound_halves (SPACE items); the help text then states the
  label-free rule. Area: space + surfaces.

## html_map.py - annotations

### MAP-65 — C3 — tahoemap/html_map.py:1006-1021
- Code: `for i, c in enumerate(acol.tolist()): nm[c] = ...; fx[c] = ...; al[c] = ...`: when reference/annotations.parquet
  holds two rows for one col, the later row in file order wins.
- Rule: A6 (file order decides a shown value).
- Disposition: FIX - one row per col (key checked by the FileSpec); otherwise every row's values are kept and joined.
  Area: surfaces.

### MAP-66 — C7 — tahoemap/html_map.py:990-1025, 4170-4175, 4235, 4249
- Code: HGNC name, UniProt function snippet / NCBI summary and aliases are embedded per entry and shown at the top of
  the gene card; aliases and names drive the search.
- Rule: A2 (cross-references shown as cross-references; they change no number or order of the page).
- Disposition: XREF - read through xref_registry, shown under a "cross-reference (source, release)" heading; search by
  alias stays (a look-up, MAP-145). Area: reference-xref + surfaces.

## html_map.py - drug-dose lists of a gene

### MAP-67 — C2 — tahoemap/html_map.py:1096-1099
- Code: `m = (de_ent >= 0) & np.isfinite(z) & (sign * z > 0)`: rows with z = 0 or NaN are in neither list and in no
  count; rows of cols outside the page are dropped without a count.
- Rule: A4.
- Disposition: UNCAP - count them (dct gains "z = 0" and "z NaN" counts) and say so under the lists. Area: surfaces.

### MAP-68 — C2 — tahoemap/html_map.py:1085, 3946, 3964-3968, 3975-3976
- Code: the lists draw only from tables/drug_effects.parquet, which holds the gene x drug-dose rows with |z| >= 3 or
  q < 0.10 (TABLES items); "k of N" uses N = those rows; "No drug-dose raises it pooled over the cell lines (median; |z|
  ≥ 3 or q < 0.1)".
- Rule: A4 (N = every row; the explorer link opens a filtered view), user request "Nothing should be excluded".
- Disposition: UNCAP - when drug_effects holds every gene x drug-dose row (TABLES items), N = Dn per gene and the list
  is the first 8 by z each way; until then N = Dn with the drug_effects count as a statistic. Area: tables + surfaces.

### MAP-69 — C3 — tahoemap/html_map.py:1100
- Code: `o = np.lexsort((-zz, e))`: ties in z keep drug_effects row order (drug-dose row order: drug name, dose).
- Rule: A6.
- Disposition: LABEL-FREE - ties by keys.dd_key, marked. Area: surfaces.

### MAP-70 — C4 — tahoemap/html_map.py:1103-1104, 1112-1113
- Code: `kk = cap_keep(e, ~de_alert[idx], drugs)`; log "the 8 strongest up / down per gene, plus unflagged ones of the
  first 8 beyond them".
- Rule: A3.
- Disposition: FLAG - first 8 by z only (MAP-29). Area: surfaces.

### MAP-71 — C9 — tahoemap/html_map.py:1028-1031, 1085-1114, 1120-1122
- Code: `de = _read(os.path.join(td, "drug_effects.parquet"), [10 columns])` reads the whole table into pandas, then
  float64 copies (`_num`), an object array of flags, two lexsorts; line_effects (34 columns) and gene_relations (18
  columns) are read whole too.
- Rule: brief section 2 (real size; memory targets set by `--memory-gb`), section 4 (never a whole D x G float64
  array; mem_need counted).
- Size at real width: drug_effects with every pair kept = 62,713 x 1,132 = 70,991,116 rows: the pandas frame ~2.6 GB
  (8 numeric columns at 4 B, flags as object pointers), the derived int64 / float64 arrays ~0.57 GB each (dc, de_ent,
  z, de_flags) and the per-direction sort arrays ~0.28 GB each: peak about 7-10 GB with the Arrow buffers during
  conversion. line_effects: 62,713 x 50 = 3,135,650 rows x 34 columns, ~1 GB. gene_relations: 100 per gene = 6,271,300
  rows x 18 columns, ~1-1.5 GB.
- Disposition: FIX - read drug_effects by row groups (or by gene chunks of common.chunk_size(memory_gb)), keep per gene
  the first k each way with argpartition, read flags only for kept rows; same for line_effects and relations; the
  stage's mem_need and disk_need enter the preflight; test_scale runs the map at real width. Area: surfaces.

### MAP-72 — C1 — tahoemap/html_map.py:3943-3977, 4196-4199, 4540
- Code: "Raised significantly by N (q < 0.10 and at least 1.2x ...)"; "⚠ = the drug-dose carries an artifact flag for
  this gene (named under it): it keeps its place in the ranking; read it with that in mind."; "A response in fewer than
  about half of the lines does not reach the pooled data: see the cell lines below."; "Drug-doses with a
  technical-artifact flag are listed in their ranked place".
- Rule: A5 ("significantly", "read it with that in mind", "technical-artifact"; a reading of the median's behaviour).
- Disposition: NUMBERS-ONLY - column definitions only ("fold = median over lines of ...; z = ...; lines = count of lines
  with per-line z >= 2 and fold >= 1.2"); counts with their rule. Area: surfaces.

## html_map.py - cell-line lists of a gene

### MAP-73 — C2 — tahoemap/html_map.py:1123-1124, 1182-1185, 3981-3982, 4017-4019, 4542
- Code: `le = le[le["expressed"].fillna(False).astype(bool)]`: lines where the gene is not expressed are dropped before
  the selection and the counts; "k of N measured lines"; "Not measured in any line (not expressed, or only ambient
  RNA)".
- Rule: A4 (every line is written), D5 (every token in every layer; flag instead of drop).
- Disposition: UNCAP + FLAG - all L lines are candidates; N = L; `expressed` (tensor's measured mask) is a flag of the
  row ("not expressed in this line"). Area: surfaces.

### MAP-74 — C4 — tahoemap/html_map.py:1129-1141, 1147
- Code: `top_c[...] = True` for the first 5 lines by clean count (`score_c = nu_c + nd_c`); `keep = (...) | top_c[idx]`:
  lines are added because of their count over drug-doses without an artifact flag.
- Rule: A3.
- Disposition: FLAG - the lines are ranked by the count over every drug-dose only; the clean count is a tally. Area:
  surfaces.

### MAP-75 — C2 — tahoemap/html_map.py:1141-1147
- Code: `keep = (_first_k(e, lines) & ((score[idx] > 0) | (~has_any[e] & _first_k(e, 2)))) | top_c[idx]`: lines with no
  drug-dose at the per-line cut are dropped, except that a gene with none keeps its 2 lines with the largest
  response_sd.
- Rule: A4 (a threshold decides presence; a special case of 2).
- Disposition: UNCAP - rank every line by (score, response_sd) and show the first 5 with "k of L". Area: surfaces.

### MAP-76 — C3 — tahoemap/html_map.py:1138, 1142
- Code: `np.lexsort((-sd[m], -score_c[m], le_ent[m]))`, `np.lexsort((-sd[m], -score[m], le_ent[m]))`: ties in (score,
  sd) keep line_effects row order (line index: cell_line_id text order, CORE-78).
- Rule: A6.
- Disposition: LABEL-FREE - ties by keys.line_key, marked. Area: surfaces.

### MAP-77 — C4 — tahoemap/html_map.py:1165-1176, 3999-4004, 4023-4026
- Code: `has_c = bool(ln_all) & has_best & bal & ... & (cdd != bdd)`: the line's strongest drug-dose without an
  artifact flag is shown only when the strongest one carries an alert ("without an artifact flag: ...").
- Rule: A3 (a value is present because of a flag).
- Disposition: FLAG - the clean best is a flag_record of the row (tables writes it with that role); the map shows it
  only inside the flag cell of the strongest value, as a flag record; it is never a separate value. Area: tables
  (schema role) + surfaces.

### MAP-78 — C4 — tahoemap/html_map.py:1125-1132, 3984, 4027, 1192
- Code: `ln_all = "n_dd_up_all" in le and "best_up_dd_all" in le`; without them the counts and the strongest drug-dose
  are over the clean drug-doses only ("an older tables stage: flagged drug-doses are not counted here").
- Rule: A3 (flag-filtered numbers shown as the numbers), silent fallback.
- Disposition: FIX - require the tables version with the *_all columns; no clean-only path. Area: surfaces.

### MAP-79 — C1 — tahoemap/html_map.py:3978-4031, 4542
- Code: "(calibrated on this run: about x chance calls per gene and line among the clean drug-doses)", "(not
  calibrated in this run: a per-line z of 4-5 can arise by chance)", "The lines with the most responding drug-doses come
  first", "a caveat, no artifact flag, in grey: e.g. a rise under a translation inhibitor, read from that line's own
  change", "Cell lines where it responds most".
- Rule: A5.
- Disposition: NUMBERS-ONLY - column definitions and the cut's value and source (tables/info.json line_z_threshold,
  line_z_expected_chance); heading "Cell lines, by number of drug-doses at the per-line cut". Area: surfaces.

## html_map.py - drug-dose and line labels

### MAP-80 — C3 — tahoemap/html_map.py:1196-1219, 3823
- Code: `dlab[i] = f"{d_} {s_} µM".strip()`; `llab[i] = c_ or d_ or f"line {i}"`: labels shown for drug-doses and lines.
- Rule: A1 (labels may be shown; they must not key, order or select).
- Disposition: KEEP - display only; the joins that use these names are items of their own (MAP-104, MAP-108, MAP-114,
  MAP-115). Area: surfaces.

## html_map.py - modules

### MAP-81 — C1 — tahoemap/html_map.py:1235, 2318, 2386-2389, 2809-2810, 3176, 3908-3910, 3919-3925, 4179, 4530, 4534
- Code: `opp = bool(r["arms_opposite"]) if ... else int(r.get("n_minus", 0)) > 0`; texts "the arms move opposite (mean
  cos between them ...)", "single-armed: the two sides of its main direction are not two opposite arms (...; a − arm
  needs ≥ 5 genes on its side and ≤ −0.2)", "A module has a − arm only where its two sides move in opposite directions
  under the same drugs (mean cos between them ≤ −0.2)", "+ arm up, − arm down".
- Rule: A5 (words for a numeric rule), silent fallback (n_minus > 0 stands in for arms_opposite).
- Disposition: NUMBERS-ONLY - "n_plus = a, n_minus = b, mean cos between sides = c; arms_opposite = (c <=
  arms_opposite_cos and b >= min_module) from graph/info.json"; no fallback (graph writes arms_opposite). Area:
  surfaces.

### MAP-82 — C9 — tahoemap/html_map.py:1226-1231, 1240-1241
- Code: `MZ = np.load(zp)`; `if MZ is not None and MZ.shape[0] != len(md): ... MZ = None`; `_module_drugs(MZ[k], ...)`
  with k = position in the module-sorted table: the rows of module_pooled_z.npy are assumed to be in module order, and a
  size mismatch silently falls back to the text lists.
- Rule: silent failure; brief 3.2 (arrays get key roles by entity; AXES).
- Disposition: FIX - read the module axis from the FileSpec (a module key array or the axis definition) and index by
  module id; a mismatch stops the stage. Area: surfaces (space writes the axis).

### MAP-83 — C2 — tahoemap/html_map.py:1248, 3926-3929
- Code: `"lines": _str(r.get("responsive_lines"))` (graph: the 8 lines with the largest mean |module score| over the
  module's 8 strongest drug-doses, text); card "Most responsive cell lines (...)".
- Rule: A4 ("k of N", full list elsewhere), A5 ("most responsive").
- Disposition: UNCAP - graph writes the per-line values for every line (SPACE items); the card shows the first 8 with
  their values and "8 of L". Area: space + surfaces.

### MAP-84 — C7 — tahoemap/html_map.py:1250, 2392-2393, 3918, 4179
- Code: `"cov": _str(r.get("covariate_tag")), "covk": _str(r.get("covariate_kinds"))`; badge text covk or "covariate"
  ("technical", "cell cycle"; tag "moves with <covariate> across drug-doses (r .., rank r ..)").
- Rule: A2 (the cell-cycle covariate is computed from a published gene list), A5 ("technical", "moves with").
- Disposition: XREF + NUMBERS-ONLY - the covariate correlations are printed as numbers (r, rank r, covariate name and
  definition); a covariate that rests on a published list is an xref field. Area: space + surfaces.

### MAP-85 — C1 — tahoemap/html_map.py:3883-3933
- Code: module card: "Drug-doses that raise it (+ arm up, − arm down; mean pooled z of the + arm minus the − arm ...;
  ⚠ = the drug-dose carries an artifact flag, named after it)", "... that lower it", "⚠ after a gene = ...; such genes
  keep their place by |projection|, and the strongest without an alert are listed too".
- Rule: A5 ("raise", "lower" for a sign of a score difference).
- Disposition: NUMBERS-ONLY - "pooled module z (definition), descending / ascending"; flags in the flag cell. Area:
  surfaces.

### MAP-86 — C2 — tahoemap/html_map.py:2165-2166, 3364
- Code: `if (text.length > 60) text = text.slice(0, 58) + "…"` (map label of the highlighted module); picker `m.label.
  slice(0, 46) + "…"`.
- Rule: A4 (a cut text).
- Disposition: KEEP - the cut is marked and the full label is in the legend tooltip and the module card. Area:
  surfaces.

## html_map.py - layouts

### MAP-87 — C9 — tahoemap/html_map.py:1253-1255
- Code: `np.round(np.nan_to_num(v, nan=0.0, posinf=0.0, neginf=0.0), 2)`: a gene without layout coordinates is drawn at
  the origin like a real point.
- Rule: silent failure (an invented position).
- Disposition: FIX - such genes carry a "no layout" flag, are not drawn and are counted on the page and in the stamp.
  Area: surfaces.

### MAP-88 — C2 — tahoemap/html_map.py:1253-1255, 2027-2035
- Code: coordinates rounded to 2 decimals; the page scales each layout by its 0.5% / 99.5% quantiles.
- Rule: "as raw as possible".
- Disposition: KEEP - display transforms of layouts the graph stage writes in full; no value is derived from them.
  Area: surfaces.

### MAP-89 — C1 — tahoemap/html_map.py:1703-1708, 1719, 2037-2041, 2533, 4632, 4637
- Code: tab titles "genes that respond to the same drugs sit together, also when they move in opposite directions",
  "genes that move in opposite directions are pushed apart"; Spread default 1 ("the map opens with the modules spread
  apart"); "t-SNE packs the groups against each other, so on both maps the modules look mushed"; "Neighbouring blocks
  are similar modules; how far apart two dissimilar blocks are means little"; status "modules spread apart (...; their
  places from the full vector space)"; map note "distance = 1 − |cos|: genes that move opposite sit together".
- Rule: A5 (readings of the layouts).
- Disposition: NUMBERS-ONLY - titles "t-SNE of 1 − |cos|", "t-SNE of 1 − cos", "spread layout (graph xm, ym: rule
  ...)"; the definitions of each layout; no guidance on what distances mean. Area: surfaces.

### MAP-90 — C1 — tahoemap/html_map.py:1560, 1747-1749, 2217, 2226, 2240, 2941-2942, 3110, 3141, 3148, 3192, 3222, 3646, 3654, 3660, 4067, 4192-4193, 4536, 4558
- Code: `--with:#0ca30c;--opp:#d03b3b`; partners and springs green when cos > 0, red otherwise; texts "moves with",
  "moves opposite", "Moves with (green) or opposite to (red)", "Green lines: genes that move with it".
- Rule: C1 (colour meant as meaning: green / red read as good / bad), A5 ("moves with").
- Disposition: NUMBERS-ONLY - legend "cos > 0" / "cos < 0" with a colour pair without that reading (e.g. the two arm
  hues), thickness = |cos| as now. Area: surfaces.

### MAP-91 — C8 — tahoemap/html_map.py:2217, 2226, 3141, 3148, 3192, 3222, 3646, 3654, 3660, 4067 versus 3102, 3110
- Code: `p.cos > 0 ? WITH : OPP` (cos = 0 drawn red, tooltip "moves opposite to") but drawEdges `(c < 0 ? 4 : 0)` (cos
  = 0 drawn green): the sign tie is resolved two ways.
- Rule: C8 (unmarked ties), A5.
- Disposition: FIX - cos = 0 (after rounding to the shown precision) is its own case: neutral colour, "cos = 0". Area:
  surfaces.

### MAP-92 — C2 — tahoemap/html_map.py:2139-2158
- Code: `const nModLabels = 40`; `if (hlMod < 0 && !zoomed && m.id > nModLabels) continue;`: module numbers are drawn on
  the map only for modules 1-40 unless zoomed in or highlighted.
- Rule: A4.
- Disposition: KEEP - a drawing rule; every module is in the legend with its count and can be highlighted. Area:
  surfaces.

### MAP-93 — C2 — tahoemap/html_map.py:1853-1862, 2235-2241, 3178-3198
- Code: Labeler skips a label that overlaps one already drawn; the physics tabs place at most ~450 labels.
- Rule: A4.
- Disposition: KEEP - drawing only; every gene is reachable by hover, search and the side panel; the help says labels
  are left out when they overlap. Area: surfaces.

## html_map.py - the physics tabs

### MAP-94 — C1 — tahoemap/html_map.py:2675-2677, 4555-4557
- Code: "Red (opposite) relations are springs like green ones: both arms of a pathway form one cluster (the nodal
  view)"; "A force layout is a picture of the graph, not a measurement: which genes hold together means a lot, where two
  groups end up relative to each other means little".
- Rule: A5 ("pathway", "means a lot").
- Disposition: NUMBERS-ONLY - describe the forces (formulas of AN-25) and the switch (cos < 0 edges: spring or pusher
  with push length s0 x 6); no reading. Area: surfaces.

### MAP-95 — C2 — tahoemap/html_map.py:2693-2694, 2712, 2747, 2644, 2662, 2789, 4565
- Code: Evidence select, default value '1' ("both or one half"; `ev: 1` in the state): relations "not reproduced" are
  not springs by default; the neighbourhood info box counts the selected gene's partners left out, the module and
  all-genes tabs count nothing.
- Rule: A4 (a category from thresholds decides presence by default).
- Disposition: OPTION-OFF - default "every relation"; when a filter is on, every tab states "k of N springs (filter
  ...)". Area: surfaces.

### MAP-96 — C2 — tahoemap/html_map.py:2692, 2712, 2644, 2662, 2789, 3383, 3390-3391
- Code: Min |cos| slider default 0.30 (`minCos: 0.3`): weaker top partners are not springs; counted only in the
  neighbourhood info box.
- Rule: A4.
- Disposition: OPTION-OFF - default 0 (or the graph's own min_edge for graph edges, which removes nothing more), and
  every tab states "k of N springs (|cos| >= x)". Area: surfaces.

### MAP-97 — C2 — tahoemap/html_map.py:2685, 2712, 2755, 2770, 3395
- Code: `if (ids.length >= st.maxN) { full = true; break; }` (Max genes default 300): the breadth-first search stops;
  the info says "(Max genes reached)" without how many were left out.
- Rule: A4 ("k of N").
- Disposition: UNCAP - count the candidates reached at each depth and print "300 of N genes within depth d". Area:
  surfaces.

### MAP-98 — C2 — tahoemap/html_map.py:2794-2799
- Code: `const cap = Math.max(30, 2 * nIn)`: outside genes of a module beyond the cap are left out without a count.
- Rule: A4.
- Disposition: UNCAP - "k of N outside genes (1 hop)" in the info box. Area: surfaces.

### MAP-99 — C8 — tahoemap/html_map.py:2455-2633, 2998-3045
- Code: the simulation runs as many steps per frame as fit in BUDGET = 13 ms at most TPS = 120 a second: positions at
  a given moment depend on the machine and the frame timing; `state()` exposes them.
- Rule: C8 (nondeterminism).
- Disposition: KEEP - the physics positions are a live display, never written to a file and never an input to a
  number; tests must not compare them across runs (harness: volatile). Area: surfaces.

### MAP-100 — C8 — tahoemap/html_map.py:2468-2469, 2825, 3476
- Code: `let seed = 7` (jiggle LCG); `rnd = mulberry(1234 + n)`; `rnd = mulberry(20261109)` (tour).
- Rule: A6 (seeds come from constants and sizes).
- Disposition: KEEP - every seed is a constant or a size. Area: surfaces.

### MAP-101 — C1 — tahoemap/html_map.py:2739-2742, 2769-2772, 2808-2811, 2820-2821, 2936-2950, 3205-3209, 3222-3228
- Code: physics texts: "Select a gene ... to see it with its partners and their partners", "is not on the map (not in
  the vector space), so it has no partners to simulate", "the arms move opposite", "single-armed", "the kNN graph that
  defines the modules", key "moves with", "moves opposite: pushes apart / pulls together", tooltip "moves with / moves
  opposite to SYM (cos +x)", "added for its probable direction (no relation spring)".
- Rule: A5, D2.
- Disposition: NUMBERS-ONLY - "cos = x" and the spring rule; the direction texts go with MAP-128. Area: surfaces.

## html_map.py - the k-D tour (page)

### MAP-102 — C1 — tahoemap/html_map.py:3686-3689, 4554
- Code: "every view is a true projection, so genes that stay together while it turns are close in all K dimensions".
- Rule: A5.
- Disposition: KEEP - a mathematical statement about linear projections (if every 2D projection keeps two points
  close, they are close in R^k); it reads no meaning into the data. Area: surfaces.

### MAP-103 — C2 — tahoemap/html_map.py:3666-3680
- Code: the compass draws the 6 axes with the longest projections (`ax.slice(0, 6)`, drawn when >= 0.05, numbered when
  >= 0.3).
- Rule: A4.
- Disposition: KEEP - a drawing aid; the axis selectors list every axis with its share of the space. Area: surfaces.

## html_map.py - search extras: drugs, drug-doses, lines

### MAP-104 — C3 — tahoemap/html_map.py:1375-1382, 1461-1466
- Code: `by.setdefault(k.upper(), e)` for the label and the symbol: names that coincide after upper-casing map to the
  first col.
- Rule: A1 / A6 (a join by label text, first in file order).
- Disposition: LABEL-FREE - the drug-dose top lists come as col lists (MAP-105); `by` goes. Area: tables + surfaces.

### MAP-105 — C3 — tahoemap/html_map.py:1307-1319, 1402-1403, 4365-4373
- Code: `_top_entries(text, by)` parses drugdoses top_up / top_down ("SYM (2.16x); SYM2 (1.99x)") and keeps the names
  found in `by`; unknown names are dropped silently; the drug-dose card says "k of nSig genes named (the strongest
  raised and lowered)" ("Raised most", "Lowered most").
- Rule: A1 (a list rebuilt by parsing label text), A4 (the text list is capped by tables: TABLES items), A5 ("most").
- Disposition: LABEL-FREE + UNCAP - tables writes the per-drug-dose gene lists as col arrays with their values (or the
  map reads drug_effects by dd); the card says "k of N genes (q < ...)" with N from the same table; headings "largest
  z", "smallest z". Area: tables + surfaces.

### MAP-106 — C1 — tahoemap/html_map.py:1399-1400, 1405, 4309-4316
- Code: `nb_tier` ("artifact", "top dose", "same mechanism", "dose response") and `nb_alert` shown as "neighbouring well
  (tier): alert", with ⚠ when the tier is "artifact".
- Rule: A5 (tier words), A3 (flag text from the registry), A2 (the "same mechanism" tier rests on mechanism
  annotations: TABLES items).
- Disposition: FLAG - the neighbouring-well result as numbers (share, nearest well, cos) and flag ids from the registry;
  the mechanism comparison as an xref flag. Area: tables + surfaces.

### MAP-107 — C1 — tahoemap/html_map.py:1387-1392, 1407, 4317-4320
- Code: `res = {int(a): _str(b) ... "resembles_note"}`; resHtml prints "⚠ " + the note (embed: "It may act like them, or
  carry a signal from another well"; built from Tahoe class annotations of similar drug-doses).
- Rule: A5 ("may act like them"), A2 (class annotations), A3.
- Disposition: XREF - the similar drug-doses with their cos and shared-gene counts are numbers; the class comparison is
  an xref flag; the prose goes (SPACE items). Area: space + surfaces.

### MAP-108 — C3 — tahoemap/html_map.py:1414-1416, 1425
- Code: `dds_of.setdefault(_str(r.get("drug")), []).append(k)`; `"d": sorted(dds_of.get(name, []))`: a drug's doses are
  found by equal drug-name strings in two tables.
- Rule: A1 / A6 (a join by label).
- Disposition: LABEL-FREE - tables writes the drug key of each drug-dose (keys.py); the join uses it. Area: surfaces.

### MAP-109 — C6 — tahoemap/html_map.py:1417-1422, 1429, 4353
- Code: `cls_text = lambda name: MC.class_text(out, name)`; drug card "Mechanism classes the rules use: ..." (classes
  from the code constants and tahoemap/data/drug_classes.json).
- Rule: brief 3.6 (drug_classes.json is AI-compiled: off by default, xref only, labelled as a suite list), A2 ("the
  rules use" them: a cross-reference inside numbers).
- Disposition: OPTION-OFF - shown only with `--with-suite-lists`, labelled "suite list (AI-compiled)", from the xref
  layer; the phrase "the rules use" goes. Area: reference-xref + surfaces.

### MAP-110 — C9 — tahoemap/html_map.py:1420-1422
- Code: `except Exception as e: ... cls_text = lambda name: ""`: any error in mechanisms leaves every drug without
  classes, with one log line.
- Rule: silent failure.
- Disposition: FIX - catch only the import of an optional part; record the reason in the stamp and on the drug card.
  Area: surfaces.

### MAP-111 — C7 — tahoemap/html_map.py:1409-1412, 1425-1430, 4345-4352, 4455-4457
- Code: drug card table "Tahoe (never changed)" moa / targets and ChEMBL mechanisms / targets, "⚠ The two annotations
  disagree: ...", "How they compare: ..."; search line "(Tahoe) <moa> · ⚠ annotations disagree"; salt_base and
  moa_broad are read but unused.
- Rule: A2 (cross-references shown as such), A5 (⚠ "disagree" as a verdict). The source column 'gpt-notes-approval'
  is not read (correct, brief 3.5).
- Disposition: XREF - a "cross-reference" block with the two sources and their release; the comparison as an xref
  flag id with its rule; unused columns not read. Area: reference-xref + surfaces.

### MAP-112 — C1 — tahoemap/html_map.py:1434-1443, 4308, 4385-4387
- Code: `const tp53Words = t => t === "not recorded" ? "not recorded (presumed wild type)" : ...`; line card "TP53",
  "Drivers" (genotype from the cell-line metadata).
- Rule: A5 ("presumed wild type"), D2 (genotype is a cross-reference).
- Disposition: XREF + NUMBERS-ONLY - genotype shown as recorded in the source ("not recorded"), under a cross-reference
  heading read from the xref genotype part. Area: validate-genotype + surfaces.

### MAP-113 — C2 — tahoemap/html_map.py:1332-1361, 1404, 4388-4401
- Code: line card "Drug-doses at which it is selective (n)" from drug_line_response `selective == True` (tables: sel_z
  >= 3 and >= 20 genes beyond the per-line cut); "None: no drug-dose moves this line much more than the others (sel_z ≥
  3 and at least 20 genes beyond the per-line cut)".
- Rule: A4 (thresholds decide which drug-doses appear), A5 ("much more").
- Disposition: UNCAP - list drug-doses by sel_z (all Dn, NaN last) with "10 of Dn"; `selective` as a flag or statistic
  column. Area: tables + surfaces.

### MAP-114 — C3 — tahoemap/html_map.py:1343-1345, 1349-1361, 1439
- Code: `out.setdefault(nm, []).append(...)` keyed by cell_name; `lnx[...]["sel"] = sel_of.get(nm_, [])`; the fallback
  splits "A549 (24.2), MIA PaCa-2 (24.1)" on ","; ties in sel_z by dd index.
- Rule: A1 / A6 (a join by a name: two lines with one cell_name merge; a name with ", " breaks the parse; dd order from
  labels).
- Disposition: LABEL-FREE - key by the line index of drug_line_response (tables writes `line`); no text parse; ties by
  dd_key, marked. Area: surfaces.

### MAP-115 — C3 — tahoemap/html_map.py:4356-4363
- Code: `const drug = (D.dd[k] || "").replace(/ \S+ [µu]M$/, "")`; `DRG_OF.has(drug)`: the drug of a drug-dose is found
  by cutting its label.
- Rule: A1 (a join by parsing a label).
- Disposition: LABEL-FREE - embed the drug index per drug-dose. Area: surfaces.

### MAP-116 — C1 — tahoemap/html_map.py:4321-4325, 4333-4377
- Code: "N genes up, M down (q < 0.10 and at least 1.2x)", "genes moved: not recorded", "Each dose sits on its own
  plate", "The other genes are dimmed on the map. Fold changes are against the typical drug well on the same plate, not
  DMSO.".
- Rule: A5 (mostly definitions; "moved" as a word for a call).
- Disposition: NUMBERS-ONLY - keep the definitions, word counts as "n with q_up < 0.10 and fold >= 1.2". Area:
  surfaces.

### MAP-117 — C2 — tahoemap/html_map.py:4379, 4397-4401
- Code: `K = 10`; `sel_.slice(0, K)` with `kOfN(Math.min(K, sel_.length), sel_.length, ...)`.
- Rule: A4.
- Disposition: KEEP - "k of N" with a link to the full list (N changes with MAP-113). Area: surfaces.

## html_map.py - literature-review layer (D3)

### MAP-118 — C6 — tahoemap/html_map.py:1258, 1303, 1450-1488, 1537, 1651-1657, 4032-4042, 4047-4050, 4077
- Code: `lit = _literature(out, tg, ent, gK, n, shown_pairs)`; `**lit`; stamp `"literature_verdicts"`, `"review":
  V.review_fingerprint(out)`; CSS `.bd.lit`, `.lit-contradicted`, `.lit-unverified`; `litBadge` ("AI-agent literature
  review ... lit: <verdict>"); the partner legend "lit: = the verdict of an AI-agent literature review on the pair
  (established, indirect, plausible, unexpected, contradicted) ...".
- Rule: D3 (the whole AI literature-review layer and its verdicts are removed); user request "I do not want an AI to be
  re-adding things".
- Disposition: DELETE - `_literature`, `lit`, `lit_v`, LIT, litBadge, the CSS, the legend, the stamp keys; the page
  works with no review folder. Area: surfaces.

### MAP-119 — C6 — tahoemap/html_map.py:1537 (with tahoemap/cli.py:336-341)
- Code: the stamp's `"review"` key; cli.py's stale rule for "vault" and "map": `from .vault import review_fingerprint
  ... "the literature reviews (review/) changed since it ran"`.
- Rule: D3.
- Disposition: DELETE - the stale rule and the stamp key go together. Area: contract (cli.py).

## html_map.py - probable direction (D2, brief 3.5)

### MAP-120 — C1 — tahoemap/html_map.py:706-905, 1267-1273, 1296, 1520, 1540-1543
- Code: `class DirBlock` (direction_view display rows as "SOURCE → TARGET" with grade, sign word, kind, q, alerts,
  notes, reading), `dir_missing`, the `dir` data key, the log "direction: N of the stage's M display rows ...", stamp
  keys direction, direction_rows, direction_rows_full_text, direction_rows_stage, direction_rows_no_page_gene,
  direction_bytes.
- Rule: D2 (genotype and drug-target comparisons in a separate cross-reference table, no arrows, signs or grades), A5,
  brief 3.5 (direction is replaced by comparisons).
- Disposition: DELETE - the block, its data key and stamp keys go; if the map shows comparisons, it embeds
  comparisons_view rows as numbers only (statistic, n per group, q and its unadjusted twin, log10_q) with the xref
  comparisons (genotype, drug target) under a cross-reference heading, no arrow, sign word or grade. Area: surfaces
  (comparisons provides comparisons_view).

### MAP-121 — C4 — tahoemap/html_map.py:846-851
- Code: `for p in cap_rule([self.rows[k]["alert"] for k in ks], N_DIR): self.rows[ks[p]]["full"] = True`: which rows carry
  their reading on the page depends on the alerts.
- Rule: A3.
- Disposition: DELETE - with MAP-120; a comparisons replacement carries the same fields for every row. Area: surfaces.

### MAP-122 — C1 — tahoemap/html_map.py:737-761
- Code: `_pct_text` ("under 1%"), `false_words`: "false (group) N% (up to M%) of G arrows", "non-specific N%".
- Rule: A5 ("false", "non-specific", "arrows").
- Disposition: DELETE - with MAP-120; a comparisons replacement prints the pseudo-group rates as numbers with their
  definitions. Area: surfaces.

### MAP-123 — C2 — tahoemap/html_map.py:734, 742-745
- Code: `_E00 = re.compile(r"(?<![\d.])0e\+00\b")`; `q_words`: a q of exactly 0 is written "< 1e-45".
- Rule: brief section 4 lesson (q underflow: write log10_q beside q; print q via the log10 form), A4.
- Disposition: FIX - comparisons writes log10_q; the page prints q from it ("1e-123"). Area: surfaces.

### MAP-124 — C9 — tahoemap/html_map.py:782-787
- Code: `except (OSError, ValueError, KeyError, TypeError) as e: ... self.why = f"the direction stage's files could not
  be read (...)"`: the map is made without the section; only a log line and the stamp's `direction: false` say so.
- Rule: silent failure.
- Disposition: FIX - for the comparisons replacement: a stage output that exists but cannot be read stops the map
  stage with its path; an absent stage is stated on the page and in the stamp. Area: surfaces.

### MAP-125 — C3 — tahoemap/html_map.py:888, 4596
- Code: `out_names = sorted({str(r.source) for r in self.out_rows})`: the sources listed in the help are in alphabetical
  order.
- Rule: A6 (no order by names).
- Disposition: DELETE - with MAP-120 (a replacement orders by count of rows, ties by key). Area: surfaces.

### MAP-126 — C9 — tahoemap/html_map.py:831
- Code: `kix.get(kind, 15) + 16 * gix.get(str(r.grade), 3) + ...`: an unknown kind or grade becomes code 15 / 3 without a
  message; more than 16 kinds overflow into the grade bits.
- Rule: silent failure.
- Disposition: DELETE - with MAP-120. Area: surfaces.

### MAP-127 — C1 — tahoemap/html_map.py:1721, 1866-2024, 2171-2212, 2330-2347, 4639-4640
- Code: page script: dirRow, dirLine ("S → T [grade] signText (kind; q)"), dirCap, dirCountsText ("grade A n, B n, C
  n"), ArrowBatch (line style by grade, head by sign "as an inhibition"), dirKey ("raises", "lowers", "strengthens a
  drug response", "weakens it", "sign not inferred"), map arrows ("Direction arrows" checkbox, on by default), dirTip.
- Rule: D2, A5.
- Disposition: DELETE. Area: surfaces.

### MAP-128 — C1 — tahoemap/html_map.py:2683-2688, 2716, 2729-2737, 2762-2768, 2894-2935, 3086-3095, 3131, 3193-3194, 3398, 3433-3435
- Code: neighbourhood "Direction: off / arrows / + its genes" (default "+ its genes"): up to 80 extra genes added from
  the capped direction rows, held by springs of cos 0.35 that are no relation; computeArrows (cap MAXA = 3,000 with the
  alert rule); dirInfo ("Probable direction: N arrows between these genes (grade A ...)").
- Rule: D2, A5, A3 (MAXA cap by alerts), A4 (the 80-gene cap is not counted).
- Disposition: DELETE. Area: surfaces.

### MAP-129 — C1 — tahoemap/html_map.py:4099-4164, 4416-4452, 4466, 4250-4254
- Code: side panel "Upstream (probable): what acts on X", "Downstream (probable): what X acts on", "Cells under
  drug-doses (probable): how X acts on the cells' numbers"; dirRowHtml (grade badge, sign word, "false share" tooltip
  "random comparison groups ... give such arrows too: the share that may be false"); dirSection ("Grades: ... Sign: what
  the source's activity does to the target. ⚠ = a reason for doubt"); source cards ("Not a measured gene of this run
  ... the source of probable-direction rows", "What X probably acts on"); search of direction sources.
- Rule: D2, A5.
- Disposition: DELETE - a comparisons section, if any, lists rows with numbers only (MAP-120). Area: surfaces.

### MAP-130 — C1 — tahoemap/html_map.py:4567-4605
- Code: HOWTO_DIR "Probable direction: which gene probably acts on which", "which one drives the other?", "natural
  level ... a glimpse of a direction without any known mutation", "The sign is what the source's activity does to the
  target", grades, "What an arrow does not say".
- Rule: D2, A5.
- Disposition: DELETE. Area: surfaces.

## html_map.py - encoding, page and stamp

### MAP-131 — C9 — tahoemap/html_map.py:2389, 3910, 3946, 3950, 3966-3967, 3986, 4028, 4051, 4053-4054, 4084, 4090-4091, 4093, 4323, 4393-4394, 4496, 4529-4530, 4538-4539, 4542, 4561-4562, 2693, 4046
- Code: rule numbers written as literals in the page text instead of read from the run: "|z| ≥ 3 or q < 0.1", "q <
  0.10 and at least 1.2x", "per-line z ≥ 2 and ≥ 1.2x", "≥ 1.5x" (tables STRONG_LFC), "mean cos ≤ −0.2, ≥ 5 genes",
  "|cos| ≥ 0.3", "sel_z ≥ 3 and at least 20 genes", "fdr <= 0.05, |cos| >= 0.5", "within 50 kb", "<= 20 kb", "fdr ≤
  0.10", "|z| ≥ 3" (embed), "about 1,100 drug-doses (379 drugs × 3 doses, 24 h) ... 50 cancer cell lines", "177,000
  lines"; `gv(key, default)` prints a default when graph/info.json lacks the key.
- Rule: silent failure (the text can disagree with the run), "Everything must be objective" (a stated rule must be the
  rule used).
- Disposition: FIX + TEST - every number in a text comes from the run's info.json, the registry or the data; a test
  changes a stage constant on a toy run and checks that the page text follows; no default is printed as if measured.
  Area: surfaces (test: harness-docs).

### MAP-132 — C9 — tahoemap/html_map.py:1491-1496
- Code: `json.dumps(..., allow_nan=False)`: a NaN anywhere in the data (values passed through from embed/info.json
  null_rate, graph/info.json spread or partner_preservation, tables line_z_expected_chance) raises ValueError and the
  stage fails.
- Rule: C9 (a crash on a valid run).
- Disposition: FIX - every float passed through from info.json is converted with a NaN -> null rule and counted in the
  stamp; the encode stays strict for the page's own arrays (to catch builder errors). Area: surfaces.

### MAP-133 — C9 — tahoemap/html_map.py:1510
- Code: `warnings.filterwarnings("ignore", category=RuntimeWarning)`: process-wide; RuntimeWarnings of every later stage
  in the same process (cli run: explorer after map) are silenced.
- Rule: silent failure.
- Disposition: FIX - `with warnings.catch_warnings(): warnings.simplefilter("ignore", RuntimeWarning)` around
  build_data only. Area: surfaces.

### MAP-134 — C8 — tahoemap/html_map.py:1275, 1543
- Code: `"made": time.strftime("%Y-%m-%d")` in the page; `"minutes"` in the stamp: two identical runs give different
  files.
- Rule: C8; brief section 4 (volatile keys are exact names in compare_outputs).
- Disposition: TEST - compare_outputs lists `made` (map data) and `minutes` (stamp) as exact volatile keys and compares
  gene_map.html by its decoded data block. Area: harness-docs.

### MAP-135 — C9 — tahoemap/html_map.py:322, 1516-1519
- Code: `WARN_MB = 25`; a page above it only logs a warning. Today ~26 MB with n ~ 15,000 map genes. With every token an
  entry (D5, NA = 62,713) and, if the space holds more genes, n up to 62,713: up / dn / ln lists ~25 MB each, rel ~19
  MB, edges ~7.5 MB, tour 62,713 x 64 int8 = 4 MB (5.4 MB base64), fn snippets ~7 MB: about 90-110 MB in one file that
  the browser parses with one JSON.parse; the all-genes physics tab at 62,713 genes takes ~4 times the step time of
  today.
- Rule: brief section 2 (real size), D5 ("Explorer data may be split over several GitHub data repositories").
- Disposition: FIX + TEST - test_scale builds the map at real width and records page size and build memory; an option
  splits the per-entry lists into side files (loaded on selection) when the page exceeds a set size, nothing left out.
  Area: surfaces (test: harness-docs).

### MAP-136 — C9 — tahoemap/html_map.py:1521-1525
- Code: `tmp = path + ".tmp"`; `replace_file(tmp, path)` (retries on Windows, removes tmp and raises FileInUse when the
  file stays in use).
- Rule: brief section 2 (Windows: atomic writes, files in use).
- Disposition: KEEP - atomic write with the Windows retry of common.replace_file. Area: surfaces.

### MAP-137 — C9 — tahoemap/html_map.py:1527-1528
- Code: `parts = {k: len(_encode({k: data[k]}).encode("utf-8")) ...}`: each large part is encoded a second time only to
  measure it (time and a second copy in memory).
- Rule: C9 (memory at real size, MAP-135).
- Disposition: FIX - measure the parts while encoding once (encode parts separately and join). Area: surfaces.

## html_map.py - page script: side panel and help

### MAP-138 — C1 — tahoemap/html_map.py:3849-3882, 3894-3895, 3968, 4074-4075, 4150, 4535
- Code: "alerts: an item with a reason for doubt stays in its ranked place and says why"; capNote "the N strongest
  shown, plus x without ⚠ that come after them"; help "Nothing is left out of a list because of a reason for doubt ...
  A list capped at N shows the N strongest, flagged or not, and also any of the N strongest without an alert".
- Rule: A5 ("reason for doubt", "strongest"); A3 (the text describes the flag-dependent cap, MAP-29).
- Disposition: NUMBERS-ONLY - "first k by <rank definition> of N; f of them with a flag". Area: surfaces.

### MAP-139 — C1 — tahoemap/html_map.py:4081-4096
- Code: whyOut: "it reaches per-line |z| ≥ 3 in w of the X active, trustworthy drug-doses × L lines ...; the space
  needs N"; "that count is not enough on its own: the space also needs a significant pooled drug-dose ... and it has
  neither"; "N genes of this run reach the count without either".
- Rule: A5 ("trustworthy", "not enough"), A4 (states a removal rule of the space; SPACE items).
- Disposition: NUMBERS-ONLY - the inclusion rule as a formula with the gene's numbers; follows the space conversion
  (MAP-59, MAP-63). Area: surfaces.

### MAP-140 — C1 — tahoemap/html_map.py:4165-4201
- Code: gene card: "Moves with (green) or opposite to (red) — the strongest N", "Drug-doses that raise it", "Drug-doses
  that lower it", "Cell lines where it responds most", "Drug-doses with a technical-artifact flag are listed in their
  ranked place, marked ⚠ with the flag".
- Rule: A5.
- Disposition: NUMBERS-ONLY - headings by definition ("Partners, by relations rank (cos)", "Drug-doses, z > 0, by z",
  "Drug-doses, z < 0, by z", "Cell lines, by number of drug-doses at the per-line cut"). Area: surfaces.

### MAP-141 — C1 — tahoemap/html_map.py:4499-4515
- Code: ppText: "Near on the map usually means related, but most partners sit elsewhere: use the partner list ..."
  (chosen when the nodal share < 0.5) / "... but not every partner sits near"; "The distance between two far-apart
  islands means little".
- Rule: A5; a sentence picked by a numeric cut (0.5).
- Disposition: NUMBERS-ONLY - "On the nodal map, x% of a gene's top partners are among its k nearest dots (chance y%)"
  per layout, nothing more. Area: surfaces.

### MAP-142 — C1 — tahoemap/html_map.py:4528-4543
- Code: HOWTO_MAPS: "two genes that rise and fall under the same treatments in the same lines are related"; "A pathway
  whose activated genes go up while the genes it represses go down forms one island. That island is a module."; "the
  modules look mushed"; "Lines that do not express the gene, or read only ambient RNA for it, are not measured".
- Rule: A5.
- Disposition: NUMBERS-ONLY - definitions of each map, of the module rule (graph/info.json numbers), of each column.
  Area: surfaces.

### MAP-143 — C1 — tahoemap/html_map.py:4546-4566
- Code: HOWTO_PHYS: the tab list, the tour, the forces, "the nodal view, where both arms of a pathway form one island",
  "Flipping the switch re-heats the simulation so you can watch the arms part", "Evidence: ... (the default)".
- Rule: A5.
- Disposition: NUMBERS-ONLY - the force formulas and parameters (AN-25), the filters and their defaults (MAP-95,
  MAP-96). Area: surfaces.

### MAP-144 — C2 — tahoemap/html_map.py:4236-4264, 4462-4471
- Code: `const out = [], seen = new Set(), MAX = 14`: the search list shows at most 14 genes (+ up to 6 drugs,
  drug-doses or lines) without saying how many match.
- Rule: A4 ("k of N").
- Disposition: UNCAP - the dropdown's last line says "14 of N matches · all in the explorer search ↗". Area:
  surfaces.

### MAP-145 — C3 — tahoemap/html_map.py:4241, 4253, 4294-4295
- Code: search results ordered by symbol length, on-map first, then alphabetical; extras by exactness, kind, length,
  name.
- Rule: A6 (orders never by names).
- Disposition: KEEP - a name search is a look-up by label (allowed: it is the user's query, not an analysis order);
  the order is a display of matches, never written to a file or used by a number. Area: surfaces.

## html_map.py - helper uses (found on the check of every name imported)

### MAP-146 — C4 — tahoemap/html_map.py:1092, 1158-1160, 1203-1206, 294
- Code: `de_alert = ~_bool(de, "clean") if "clean" in de else np.array([CM.has_artifact(f) for f in de_flags], ...)`;
  the same `CM.has_artifact(f_)` for a line row's best flags and a drug-dose's own flags: when the tables column
  `clean` is absent the surface decides "alert" by parsing the flag text against common.ARTIFACT_FLAGS.
- Rule: A3 (flags are evaluated only by flags.py; the level of a flag id comes from flags_registry.json), silent
  fallback.
- Disposition: FIX - the map reads flag ids and their registry level; no flag-text parse and no fallback path in
  html_map.py; common.has_artifact is not imported. Area: surfaces (registry: contract).

### MAP-147 — C3 — tahoemap/html_map.py:1322-1330, 1372-1374, 1430, 1443
- Code: `vnote("drug", name)`; `vnote("line", int(r["line"])) or vnote("line", nm_)`: vault note links are looked up in
  vault/.tahoemap-paths.json by drug name, and for a line by index with a fallback by cell name; an unreadable file
  gives {} silently.
- Rule: A1 / A6 (a join by label), silent failure.
- Disposition: LABEL-FREE - the vault writes its paths by keys.py keys (dd_key, line_key, drug key) and the map looks
  them up by key only; an unreadable paths file is named on the page and in the stamp. Area: surfaces.

## Tests of the map

### MAP-148 — C4 — tests/checks.py:500-547 (map_alerts_not_removed); tests/test_surfaces.py:329-396 (map_line_checks), 447-584 (map_panel_checks), 246-328 (map_explorer_order_checks)
- Code: `keep[:nd] = True; keep[np.flatnonzero(clean)[:nd]] = True` (checks.py:519-521): the checks assert today's
  flag-dependent cap (the first k plus the first k without an alert), the clean best of a line row, the "explains ~N%"
  text and N values of the filtered sources (drug_effects rows, expressed lines).
- Rule: A3, A4 (the tests must hold the new rules, not the old ones).
- Disposition: TEST - rewrite: shown rows = the first k by rank; N = every row of the source; flags only in flag cells;
  the checks also run with TAHOEMAP_FLAGS_TEST=blank|random:<seed> and TAHOEMAP_FLAG_THRESHOLDS=extreme and require
  every non-flag part of the data block to be identical. Area: harness-docs.

### MAP-149 — C6 — tests/test_review.py:824-2057 (html_map.run on review views; lit / lit_v checks at 950-1007)
- Code: test_review builds literature-review views and runs html_map.run to check the lit badges and verdicts.
- Rule: D3.
- Disposition: DELETE - with tahoemap/review and the map's literature block (MAP-118). Area: harness-docs.

### MAP-150 — C1 — tests/test_surfaces.py:397-446 (map_direction_checks); tests/checks.py:949-1108 (map_direction: HM.dir_missing, HM.render, TAHOE_MAP.direction, TAHOE_MAP.dirArrows)
- Code: checks that every direction_view display row touching a page gene is on the page with its edge line, that the
  rows the N_DIR cap shows carry their reading, and that the arrows are drawn.
- Rule: D2 (direction replaced by comparisons, no arrows, signs or grades).
- Disposition: TEST - deleted with MAP-120; if the map shows comparisons, a new check compares the embedded rows with
  comparisons_view (numbers only, every row, "k of N"). Area: harness-docs.

### MAP-151 — C3 — tests (new): tests/test_invariance.py, tests/test_inert.py, tests/test_scale.py over OUT/map
- Code: no test compares the map's data block under relabelling, permuted input order or changed flags, and none
  builds the map at real width.
- Rule: A1 (relabel genes, drugs, lines and plates: numeric outputs identical up to the relabelling), A3 (inert flags),
  brief 3.7 (variants R, N, K, P, D, S, X; blank, random, extreme, min_cells), brief section 2 (real size).
- Disposition: TEST - compare_outputs decodes the data block of gene_map.html (the `D` JSON) and compares every numeric
  array after mapping entries, drug-doses, lines and modules by key; text fields that read labels by rule (`sym`,
  `dd`, `lines`, `name`, `fn`, `alias`) are listed as rule-caused in variant K; `made` (page) and `minutes` (stamp) are
  exact volatile keys; the inert test compares every key except flag-role keys; test_scale records page bytes, build
  time and peak memory (MAP-71, MAP-135). Area: harness-docs.

## Ownership summary

- Items: 151 (MAP-01 to MAP-151). The owning area of an item is the first area its Disposition line names; the other
  areas it names do a part of the work (an upstream stage that writes the value the map then reads, or the contract
  file the map reads).
- By owning area: surfaces 118; tables 8; space 10; reference-xref 5; validate-genotype 4; contract 1; harness-docs 5;
  comparisons 0; core 0.
  - surfaces: MAP-01, MAP-02, MAP-03, MAP-04, MAP-05, MAP-06, MAP-07, MAP-08, MAP-09, MAP-11, MAP-12, MAP-13, MAP-14,
    MAP-16, MAP-17, MAP-18, MAP-21, MAP-23, MAP-24, MAP-26, MAP-28, MAP-29, MAP-30, MAP-31, MAP-32, MAP-33, MAP-34,
    MAP-35, MAP-36, MAP-37, MAP-38, MAP-39, MAP-41, MAP-44, MAP-45, MAP-46, MAP-47, MAP-48, MAP-50, MAP-51, MAP-52,
    MAP-53, MAP-54, MAP-55, MAP-56, MAP-57, MAP-58, MAP-60, MAP-61, MAP-62, MAP-65, MAP-67, MAP-69, MAP-70, MAP-71,
    MAP-72, MAP-73, MAP-74, MAP-75, MAP-76, MAP-78, MAP-79, MAP-80, MAP-81, MAP-82, MAP-85, MAP-86, MAP-87, MAP-88,
    MAP-89, MAP-90, MAP-91, MAP-92, MAP-93, MAP-94, MAP-95, MAP-96, MAP-97, MAP-98, MAP-99, MAP-100, MAP-101, MAP-102,
    MAP-103, MAP-108, MAP-110, MAP-114, MAP-115, MAP-116, MAP-117, MAP-118, MAP-120, MAP-121, MAP-122, MAP-123,
    MAP-124, MAP-125, MAP-126, MAP-127, MAP-128, MAP-129, MAP-130, MAP-131, MAP-132, MAP-133, MAP-135, MAP-136,
    MAP-137, MAP-138, MAP-139, MAP-140, MAP-141, MAP-142, MAP-143, MAP-144, MAP-145, MAP-146, MAP-147.
  - tables: MAP-15, MAP-27, MAP-68, MAP-77, MAP-104, MAP-105, MAP-106, MAP-113.
  - space: MAP-10, MAP-25, MAP-40, MAP-49, MAP-59, MAP-63, MAP-64, MAP-83, MAP-84, MAP-107.
  - reference-xref: MAP-42, MAP-43, MAP-66, MAP-109, MAP-111.
  - validate-genotype: MAP-19, MAP-20, MAP-22, MAP-112.
  - contract: MAP-119.
  - harness-docs: MAP-134, MAP-148, MAP-149, MAP-150, MAP-151.
- Named as a contributing area: comparisons: MAP-04, MAP-120; contract: MAP-09, MAP-12, MAP-28, MAP-146; core: MAP-52,
  MAP-53; harness-docs: MAP-131, MAP-135; space: MAP-82; tables: MAP-52, MAP-57.
  - surfaces is the contributing area of the 26 items owned by a stage area: MAP-10, MAP-15, MAP-19, MAP-22,
    MAP-25, MAP-27, MAP-40, MAP-42, MAP-43, MAP-49, MAP-59, MAP-63, MAP-64, MAP-66, MAP-68, MAP-77, MAP-83, MAP-84,
    MAP-104, MAP-105, MAP-106, MAP-107, MAP-109, MAP-111, MAP-112, MAP-113).
- By category: C1 interpretation 41; C2 removal / caps 31; C3 label dependence 21; C4 flag impact 14; C5 correction
  without twin 1; C6 AI content 7; C7 xref in the numeric layer 7; C8 nondeterminism / ties 5; C9 hazards 24.
  - C1: MAP-01, MAP-03, MAP-09, MAP-10, MAP-11, MAP-16, MAP-22, MAP-26, MAP-28, MAP-43, MAP-47, MAP-48, MAP-49,
    MAP-61, MAP-62, MAP-72, MAP-79, MAP-81, MAP-85, MAP-89, MAP-90, MAP-94, MAP-101, MAP-102, MAP-106, MAP-107,
    MAP-112, MAP-116, MAP-120, MAP-122, MAP-127, MAP-128, MAP-129, MAP-130, MAP-138, MAP-139, MAP-140, MAP-141,
    MAP-142, MAP-143, MAP-150.
  - C2: MAP-06, MAP-07, MAP-08, MAP-14, MAP-17, MAP-31, MAP-33, MAP-35, MAP-39, MAP-45, MAP-46, MAP-52, MAP-58,
    MAP-67, MAP-68, MAP-73, MAP-75, MAP-83, MAP-86, MAP-88, MAP-92, MAP-93, MAP-95, MAP-96, MAP-97, MAP-98, MAP-103,
    MAP-113, MAP-117, MAP-123, MAP-144.
  - C3: MAP-23, MAP-25, MAP-30, MAP-40, MAP-51, MAP-53, MAP-59, MAP-64, MAP-65, MAP-69, MAP-76, MAP-80, MAP-104,
    MAP-105, MAP-108, MAP-114, MAP-115, MAP-125, MAP-145, MAP-147, MAP-151.
  - C4: MAP-15, MAP-24, MAP-29, MAP-41, MAP-55, MAP-56, MAP-63, MAP-70, MAP-74, MAP-77, MAP-78, MAP-121, MAP-146,
    MAP-148.
  - C5: MAP-57.
  - C6: MAP-02, MAP-05, MAP-20, MAP-109, MAP-118, MAP-119, MAP-149.
  - C7: MAP-19, MAP-27, MAP-42, MAP-50, MAP-66, MAP-84, MAP-111.
  - C8: MAP-36, MAP-91, MAP-99, MAP-100, MAP-134.
  - C9: MAP-04, MAP-12, MAP-13, MAP-18, MAP-21, MAP-32, MAP-34, MAP-37, MAP-38, MAP-44, MAP-54, MAP-60, MAP-71,
    MAP-82, MAP-87, MAP-110, MAP-124, MAP-126, MAP-131, MAP-132, MAP-133, MAP-135, MAP-136, MAP-137.
- By disposition (first word of the Disposition line): FIX 29; NUMBERS-ONLY 24; DELETE 16; KEEP 16; LABEL-FREE 16;
  UNCAP 15; FLAG 12; XREF 9; SCHEMA 5; OPTION-OFF 4; TEST 4; TWIN 1.
- By disposition (every word an item names, compound items counted under each): FIX 30; NUMBERS-ONLY 26; UNCAP 17;
  DELETE 16; KEEP 16; LABEL-FREE 16; FLAG 15; XREF 9; TEST 6; SCHEMA 5; OPTION-OFF 4; TWIN 1.

# Dependencies

## Python imports of tahoemap/html_map.py
- Standard library and third party (module top, 280-288): json, collections.Counter, os, re, time, warnings; numpy,
  pandas; pyarrow.parquet inside `_read` (345, `pq.read_schema`).
- `tahoemap.common` (290 as CM, 294 by name): ALERT, cap_keep (imported as cap_rule, used only by DirBlock 848),
  folder, log, marked_names, replace_file, stamp_stage; CM.ARTIFACT_FLAGS, CM.CAVEAT_FLAGS, CM.FLAG_TEXT, CM.NB_FLAG,
  CM.Q_ZERO ("< 1e-45"), CM.has_artifact. After the conversion the map needs only folder, log, replace_file and
  stamp_stage from common, plus the contract modules: flags.py and flags_registry.json (flag ids, levels, templates:
  MAP-09, MAP-28, MAP-146), schema.py FileSpecs (MAP-12), keys.py gene_key / dd_key / line_key (MAP-30, MAP-51,
  MAP-53, MAP-69, MAP-76, MAP-108, MAP-114, MAP-147), xref_registry.py (MAP-19, MAP-27, MAP-42, MAP-43, MAP-66,
  MAP-111).
- `tahoemap.direction_view` (291 as DV, module top): load (and its .rows, .edges, .counts(), .info), CAVEAT,
  CAVEAT_SHORT, GRADES, GRADE_SHORT, GRADE_WORDS, KINDS, KIND_SHORT, KIND_WORDS, ORDER, RESPONSE, SENSITIVITY, _sign,
  alert_short, caveat_header, caveat_lines, kind_text, note_reasons, notes_short, q_text, sign_text, sign_word,
  source_text, and DRUGDOSE_TARGETS through `getattr(DV, "DRUGDOSE_TARGETS", ("cells",))` at import time (733). The
  tests also use DV.edge_line and DV.cap (tests/test_surfaces.py:416, 427, 518). direction_view itself imports tlib
  and common (ALERT, ALERT_ASCII, ARROW, ARROW_ASCII, Q_ZERO, ascii_signs, cap_keep, printable).
- `tahoemap.links` (292 as LK): site_url (1512), vault_base (1447), local_hint (1546). links imports common (find_git,
  git_out).
- `tahoemap.vault` (293 as V, module top): review_fingerprint (1459, 1537), review_connections (1468), verdict_label
  (1482). Importing vault imports at its top atlas_core, common, direction_view, graph, links, mechanisms, relations,
  tables, tensor, tlib and `tahoemap.review.verify` (vault.py:133-145): `import tahoemap.html_map` therefore loads
  almost every stage module and fails when tahoemap/review is deleted (D3) unless MAP-05 lands first or together.
- `tahoemap.mechanisms` (1418, lazy, as MC): class_text(out, drug) (reads tahoemap/data/drug_classes.json and code
  constants; MAP-109). An exception here is swallowed (MAP-110).

## Files read (all paths under OUT)
Required (missing -> SystemExit, 913-916):
- graph/nodes.parquet: col, module, arm, x, y, xs, ys, xm, ym, xsm, ysm.
- tables/genes.parquet: col, symbol, label, pooled_cpm, noise_rna, n_dd_up, n_dd_down, n_dd_up_clean, n_dd_down_clean,
  n_lines_expressing.
- relations/gene_relations.parquet: col_a, col_b, rank, cos, abs_cos, evidence, fdr, locus, readthrough_risk,
  shared_gene_group, shared_pathway, string_score, known, novel_candidate, alert, lineage_pair, read_sharing,
  read_sharing_risk (abs_cos and alert read but unused).

Optional (read when present; absent columns dropped silently, MAP-12):
- embed/info.json: min_responsive, min_active, contexts, drugdoses_active, drugdoses_total, lines, line_z_responsive,
  n_genes_excluded_chance, null_rate, n_genes_evidence_flagged_only, halves.
- tables/info.json: line_z_threshold, line_z_expected_chance.
- relations/info.json: novel_assessed, novel_blocked_by.
- graph/info.json: k_edges, min_edge, one_half_edge, max_module, loose_cos, split_depth, min_module, arms_opposite_cos,
  spread, partner_preservation.
- embed/genes.parquet: col, symbol, included, n_responsive_contexts, noise_rna, evidence_flagged_only.
- embed/gene_unit.npy (memory-mapped, rows indexed by col; MAP-32) and embed/components.parquet: component,
  variance_pct_of_space, top_pos_genes, top_neg_genes, top_pos_drugdoses, top_neg_drugdoses.
- embed/drugdoses.parquet: dd, resembles_note.
- graph/edges.parquet: col_a, col_b, cos.
- graph/modules.parquet (all columns; used: module, n_genes, n_plus, n_minus, arms_opposite, mean_cos_between_arms,
  top_plus, top_minus, drugs_up, drugs_down, responsive_lines, covariate_tag, covariate_kinds) and
  graph/module_pooled_z.npy (rows assumed in module order; MAP-82).
- reference/annotations.parquet: col, symbol, hgnc_symbol, name, protein_name, function, ncbi_summary, aliases,
  prev_symbols; its existence also decides novelty when relations/info.json lacks novel_assessed (MAP-50).
- tables/drug_effects.parquet: col, dd, lfc, z, clean, flags, cc_share, n_lines_up, n_lines_down, lfc_vs_dmso.
- tables/line_effects.parquet: col, line, expressed, response_sd, n_dd_up, n_dd_down, n_dd_up_all, n_dd_down_all, and
  best_{up,down}_{dd,lfc,z,flags,clean,cc_share}{,_all} (24 columns).
- tables/drugdoses.parquet: dd, drug, dose, flags (labels, 1199); dd, drug, n_genes_up, n_genes_down, nb_tier,
  nb_alert, top_up, top_down, selective_lines (search extras, 1385).
- tables/lines.parquet: line, cell_name, cell_line_id, Organ (1211); line, cell_name, drivers, driver_changes,
  tp53_status, Organ (1434).
- tables/drugs.parquet: drug, salt_base, targets, moa_fine, moa_broad, chembl_id, chembl_name, chembl_mechanisms,
  chembl_targets, annotation_status, annotation_alert, annotation_note, dose_plates (salt_base and moa_broad unused).
  The source column 'gpt-notes-approval' is not read.
- tables/drug_line_response.parquet: dd, cell_name, sel_z, selective.
- validation/module_labels.csv: module and a label column chosen by name (MAP-21); module, label_display, label_alert.
- vault/.tahoemap-paths.json: vault note paths by kind and key (MAP-147).
- direction/ (through DV.load) and review/ (through V.review_*): removed with MAP-120 and MAP-118.

## Files written
- OUT/map/gene_map.html, written to gene_map.html.tmp and moved with common.replace_file (MAP-136). One HTML file: the
  page template, the data block `const D = {...}` as one JSON object (keys listed in AN-20), CSS and the page script.
- OUT/stages/map.json through common.stamp_stage(out, "map", VERSION = 11, info): mb, bytes_by_part, warn_mb, site_url,
  explorer_base, genes_on_map, genes_searchable, genes_with_partners, graph_edges, graph_edges_bytes, modules,
  module_labels_from, reference, partners, drugs, lines, fn_chars, literature_verdicts, review, spread_layouts,
  tour_dims, tour_bytes, flag_texts, direction, direction_rows, direction_rows_full_text, direction_rows_stage,
  direction_rows_no_page_gene, direction_bytes, minutes. Keys removed by this audit: literature_verdicts, review
  (MAP-118, MAP-119), direction* (MAP-120). Keys to add: columns_absent (MAP-12), entries by why code (MAP-60), edges
  dropped by reason (MAP-35), tour quantisation (MAP-33), NaN values set to null (MAP-132).

## Readers of the map's outputs
- tahoemap/explorer.py:342, 2064-2073: copies OUT/map/gene_map.html into the explorer's web folder and rewrites the
  data key by regex `"explorer_base"\s*:\s*(?:"(?:[^"\\]|\\.)*"|null)` to `"explorer_base":"../"`. The key name and
  its JSON form (a string or null inside the data block) must stay, or the explorer must change in the same round.
- tahoemap/export.py:8, 63, 106, 551, 620: exports the map folder and describes gene_map.html as one self-contained,
  offline file (a split page, MAP-135, changes this text and the folder list).
- tahoemap/links.py:187-191 (map_gene): `<site>map/gene_map.html#<label>`; the page's fromHash resolves the label
  (MAP-53). vault.py:169 LOCAL_MAP = "map/gene_map.html"; query.py:139, 1575-1576 print the map path + "#" + label.
- tahoemap/cli.py:45 (stage "map" -> module html_map), 57 (passes site_url), 336-341 (stale rule through
  vault.review_fingerprint; MAP-119), 564-565 (calls html_map.run(out, site_url=...)), 852-856 (review fingerprint
  around run / tables), 904 (prints the map path).
- tahoemap/common.py:34: "map" in the stage order (after vault, before explorer).

## Names the tests use
- Module names: HM.VERSION, HM.FN_CHARS, HM.N_DIR, HM._snippet, HM._validation_labels, HM.render, HM.dir_missing,
  HM.selective_by_line, html_map.run, HM.__file__ (source scan); tests/test_surfaces.py:145-146 require that
  _shrink, _shrink_steps and MAX_BYTES do not exist. N_DIR and dir_missing go with MAP-120 (MAP-150).
- Page API `window.TAHOE_MAP` (4674-4712), used by tests/checks.py and tests/test_surfaces.py through Playwright:
  select, search, data, tab, sim, state, screen, positions, spread, hasSpread, searchItems, extra, highlighted, panel,
  tour, tourAxes, tourBench, tourPositions, tourVector, direction, dirArrows (the last two go with MAP-120). The
  data block `D` is the object the invariance and inert tests decode (MAP-151).

## Order of changes for later packages
- Round 1 (contract): flags_registry.json holds the map's flag ids (MAP-09, MAP-28, MAP-146); schema.py has
  FileSpecs for every file listed above, including the map's own data block and stamp keys; keys.py gives gene_key,
  dd_key, line_key and a drug key; xref_registry.py names the xref columns the map shows.
- Round 2-3 (tables, reference): tables writes every token (D5) with `no_reads_in_source`, the twins (MAP-57), flag
  ids instead of `clean` text tests, the vehicle comparison as its own number plus a flag (MAP-15), cc_share moved to
  xref (MAP-27), col lists for drug-dose top genes (MAP-105) and a drug key (MAP-108). Until the map converts it must
  keep reading the old columns: the tables package keeps `clean`, n_dd_*_clean and the *_all columns until round 7.
- Round 4 (space): relations without novel_candidate (MAP-49) and with half-cos numbers and keyed rank ties
  (MAP-10, MAP-40); embed without name-pattern removal and flag-based drug-dose removal (MAP-59, MAP-63) and with
  label-free halves (MAP-64); graph with arm member col lists, per-line module values and a module axis for
  module_pooled_z.npy (MAP-25, MAP-82, MAP-83). The map reads embed/gene_unit.npy, components.parquet and graph files
  by name: renames need a request to the map package.
- Round 5 (comparisons): keep tahoemap/direction_view.py importable with every name listed above until the map
  converts in round 7 (brief 3.5 lesson), or convert html_map's import in the same commit.
- Round 6 (validate-genotype, vault): the module-label table moves to the xref layer (MAP-19, MAP-22); the D3
  deletion of tahoemap/review must not land before MAP-05 / MAP-118 remove the vault import of the review names, or
  vault.py must stop importing review.verify at its top first; vault writes its note paths by key (MAP-147).
- Round 7 (map): this audit's surfaces items.
- Round 8 (explorer-export): the explorer's copy of the map depends on the `explorer_base` key and on the page being
  one file; a split page (MAP-135) needs the copy step to take the side files too.
