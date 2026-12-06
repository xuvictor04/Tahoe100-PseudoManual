# Audit, group 'review-data-docs'

Branch `finalized`, commit e9ae8688 (the suite code; plan/ is added on top). Files read completely, line by line:
`tahoemap/review/__init__.py` (37 lines), `definitions.py` (260), `dossier.py` (2,214), `fake.py` (604), `history.py`
(343), `keys.py` (405), `runner.py` (2,256), `tools.py` (1,205), `verify.py` (1,040), the four agent files in
`tahoemap/review/agents/` (citation-checker 87, drug-reviewer 81, gene-reviewer 134, line-reviewer 76), the five skill
files in `tahoemap/review/skills/*/SKILL.md` (citations 58, connection-audit 145, literature-search 79,
reading-tahoe-data 246, writing-the-note 63); `tahoemap/data/control_sets.json` (46) and
`tahoemap/data/drug_classes.json` (206); `docs/DESIGN-review-and-physics.md` (261), `docs/DESIGN.md` (594),
`docs/direction.md` (955), `docs/explorer-data.md` (365), `docs/explorer.md` (342), `docs/method.md` (400),
`docs/quick-start.md` (429), `docs/review.md` (557), `docs/vector-space-and-nodal-map.md` (278); `README.md` (411). Line
numbers are those of that commit. Imports and readers named in the Dependencies section were looked up with grep over
`tahoemap/` and `tests/` at the same commit.

Method. Part 1 lists every computation the files make or document: what goes in, the formula, every constant and
threshold with its value, and what comes out (file and columns). Part 2 lists one item per place where the code, data or
text conflicts with the user's requests or the brief's rules A1-A6 and decisions D1-D5. Each item quotes the key line
(vendor and model identifiers are described, not quoted), names the rule, gives one disposition and the owning area.
Categories: C1 interpretation, C2 removal, C3 label dependence, C4 flag impact, C5 correction without twin, C6
AI-written/compiled, C7 xref inside numeric layer, C8 nondeterminism, ties or label seeds, C9 hazards.

Scope decision for tahoemap/review (D3). Everything in the package is deleted except the numeric dossier content of
`dossier.py` (entity facts, gene, drug and line blocks: numbers read from the run's tables, arrays and stage outputs).
That content moves to `tahoemap/surfaces.py` as numbers only: no verdict words, no interpretive sentences, every capped
list with 'k of N' and the full list reachable, no alert-dependent cap, comparisons through `comparisons_view` (brief
3.5), xref blocks only after the numbers (A2), and label-free orders (A6). The runner, tools, verify, history, keys,
fake, definitions, agents and skills have no numeric role and are deleted; their costs, verdict tables and queue logic
appear in Part 1 only so that the deletion is complete and nothing numeric is lost. The two data JSON files are
AI-compiled lists (brief 3.6): they stay in the repository, are off by default, are turned on by --with-suite-lists and
are read only by the xref layer.

# Part 1 - Analysis inventory

Entries AN-01 to AN-33 are the dossier computations (`tahoemap/review/dossier.py`, kept as numbers in
`tahoemap/surfaces.py`); AN-34 to AN-44 are the runner, verification, tools, history and key computations (deleted);
AN-45 to AN-51 are the data JSON contents; AN-52 lists constants that the docs restate.

## AN-01 — Entity list: lines and drugs — tahoemap/review/dossier.py:475-518
- Inputs: tables/lines.parquet (cell_line_id, name, n_dd_depleted); tables/drugs.parquet (drug, n_sig_by_dose, moa_fine)
- Formula: line priority = 3e6 + n_dd_depleted; drug priority = 2e6 + min(max(n_sig_by_dose), 999999); drug label =
  'drug (moa_fine)' unless moa_fine is 'unclear'; rows sorted by (priority desc, kind order, name asc), stable
- Constants: 3e6, 2e6, 999999
- Outputs: DataFrame kind, name, entity_id (gene:<col>, drug:<name>, line:<cell_line_id>), label, priority, detail
  columns; read by runner.select -> OUT/review/queue.parquet

## AN-02 — Entity list: gene priority — tahoemap/review/dossier.py:521-590
- Inputs: tables/genes.parquet (n_dd_up_clean, n_dd_down_clean, noise_rna); embed/genes.parquet (included);
  tables/drug_line_top.parquet (col, clean); relations/gene_relations.parquet (evidence, fdr, mutual_rank,
  novel_candidate); graph/nodes.parquet (module); validation/module_labels.csv (label_source, label_weak)
- Formula: n_sig = n_dd_up_clean + n_dd_down_clean; single = any clean drug_line_top row; n_rep = partners with evidence
  'both halves'; n_spec = of those, fdr <= 0.05 and mutual_rank <= 10; n_novel = novel_candidate partners; labelled =
  module label_source in query.SET_SOURCES and not label_weak, or 'drug class'; pr = 100*n_novel + 3*n_spec + min(n_rep,
  50) + 20*labelled + 0.5*min(n_sig, 100) + 10*in_space + 2*single; keep = all_genes or (not noise_rna and (in_space or
  n_sig > 0 or single))
- Constants: weights 100, 3, 20, 0.5, 10, 2; caps 50 and 100; fdr 0.05; mutual_rank 10
- Outputs: gene rows of the entity list (priority, col, in_space, n_sig_clean, n_novel, n_specific, n_repro, module,
  labelled)

## AN-03 — Dossier size bound (build, summary) — tahoemap/review/dossier.py:594-640
- Inputs: kind, name; LIMITS / SHORT dicts (tahoemap/review/dossier.py:77-84)
- Formula: render with every list limit scaled by s in (1.0, 0.75, 0.55, 0.4, 0.3, 0.2, 0.1) (text limit max(200,
  600*max(s, 0.5))) until len(text) <= max_chars; else cut at max_chars-80 at a line end and append '[dossier truncated
  to its size bound]'; summary: SHORT limits, scales down to 0.25, cut at max_chars-60 '[summary truncated]'
- Constants: MAX_CHARS 24000; SUMMARY_CHARS 6000; LIMITS drugs 12, single 10, partners 25, known 30, novel 10, members
  6, lines_hi 5, top_genes 25, top_genes_other 10, modules 8, deplete 15, beta 6, near_drugs 10, baseline_hi 25,
  baseline_lo 15, responses 25, components 5, targets 12, direction 10, dir_reasons 20, text 600; SHORT smaller (members
  0, top_genes_other 0, dir_reasons 0)
- Outputs: Dossier(kind, name, entity_id, text, data); OUT/review/dry_run/<kind>/<name>.dossier.md; tools.tahoe_lookup
  text

## AN-04 — Name resolution — tahoemap/review/dossier.py:437-471
- Inputs: a name; query.resolve_gene / resolve_drug / resolve_line; tables/drugs.parquet
- Formula: gene: query.resolve_gene; drug: exact case-insensitive match, else the first candidate (drugs[0]); line:
  query.resolve_line
- Constants: none
- Outputs: (kind, key) for build / summary

## AN-05 — Context indexes and caches — tahoemap/review/dossier.py:111-269
- Inputs: tables/genes.parquet, reference/annotations.parquet, reference/sources.json, embed/genes.parquet,
  tables/drugs.parquet, graph/nodes.parquet, graph/modules.parquet, validation/*.csv
- Formula: sym_index: symbol.upper() and label.upper() -> list of cols; moa: drugs.drop_duplicates('drug') first row;
  in_space: embed/genes 'included'; ref_ok / loaded: sources.json status per source; one _Ctx per output path in the
  module-level _CTX dict (lock-guarded; clear_cache empties it)
- Constants: none
- Outputs: in-memory caches

## AN-06 — STRING 'known' pairs — tahoemap/review/dossier.py:209-220
- Inputs: reference/string_pairs.parquet (col_a, col_b, score)
- Formula: rows with score >= 700, both directions stacked, stable argsort by col_a -> arrays (a, b, score)
- Constants: KNOWN_STRING 700
- Outputs: known-but-absent list, pair dossier STRING line

## AN-07 — Small gene sets — tahoemap/review/dossier.py:222-238
- Inputs: reference/gene_sets.parquet (source, set, col)
- Formula: Hallmark and Reactome sets with set_size <= 100; by_col {col: [(source, set, size)]}
- Constants: KNOWN_SET_MAX 100
- Outputs: known-but-absent list

## AN-08 — Small text helpers — tahoemap/review/dossier.py:314-433
- Inputs: flags strings; tables/info.json (line_z_threshold, chance rate); tables/lines.parquet tp53_status;
  reference/annotations function; graph module arms
- Formula: _artifacts/_caveats split flags into ARTIFACT_FLAGS and others; _moa_text drops moa_fine 'unclear';
  _annotations reads mechanisms.drug_annotations; _q0 prints q 0 as Q_ZERO; _line_cut text 'calibrated on this run: ~x
  chance calls'; _tp53 maps 'not recorded'; _function drops '(Microbial infection)' parts and isoform tags; _module_txt
  writes the arm sign only when arms are opposite
- Constants: common.Q_ZERO '< 1e-45'
- Outputs: dossier text pieces

## AN-09 — Gene identity and expression — tahoemap/review/dossier.py:644-745
- Inputs: tables/genes.parquet (pooled_cpm, median_line_cpm, n_lines_expressing, corr_with_S, corr_with_G2M, noise_rna);
  reference/annotations.parquet; tables/line_effects.parquet (baseline_cpm, expressed)
- Formula: highest k and lowest k measured lines by baseline_cpm (k = lines_hi); not-measured line names joined and cut
  at 400 characters; for corr_with_S / corr_with_G2M with |r| >= 0.4 a 'Tracks the ... programme' sentence; function cut
  at 1200, NCBI summary at 800 characters
- Constants: lines_hi 5 (SHORT 3); |r| 0.4; cuts 400 / 1200 / 800
- Outputs: D['identity'], D['expression']; dossier sections

## AN-10 — Gene place in the space and module — tahoemap/review/dossier.py:746-828
- Inputs: embed/genes.parquet (included, evidence_flagged_only); graph/nodes.parquet (module, arm);
  graph/modules.parquet; validation/module_labels.csv, module_enrichment.csv
- Formula: module, arm, n_genes / n_plus / n_minus, mean cos between arms (when arms_opposite), module label, top 3
  enriched sets by q (drop duplicate set_label), 8 top genes per arm
- Constants: modules 8; members 6; sets 3
- Outputs: D['map']

## AN-11 — Gene drug-dose lists (pooled) — tahoemap/review/dossier.py:840-930
- Inputs: tables/drug_effects.parquet rows of the gene (only rows with |z| >= 3 or q < 0.10 exist); flags, clean,
  cc_share
- Formula: alert = '' when clean else query._alert(flags, cc_share); per sign s: rows with sign(z) == s sorted by z;
  shown = query._capped(n, k, alert == '') (top k plus any of the top k without an alert after them); significant = q_s
  < 0.10 and s*lfc >= log2(1.2); fold = 2**lfc; vs_dmso = 2**lfc_vs_dmso; chance rate of 'lines up' from n_lines_up (z
  >= 2 and 1.2x)
- Constants: drugs 12 (SHORT 5); Q_CUT 0.10; LFC_MIN log2 1.2
- Outputs: D['drugs'] up / down records, n_*_listed, n_*_alert

## AN-12 — Gene single-line cells — tahoemap/review/dossier.py:931-966
- Inputs: tables/drug_line_top.parquet rows of the gene; tables/info.json line_z_threshold; tables/lines.parquet
  tp53_status
- Formula: rows sorted by |z|; shown = query._capped(n, 10, alert == ''); fold = 2**lfc, pooled_fold = 2**pooled_lfc
- Constants: single 10 (SHORT 4)
- Outputs: D['drugs']['single_line']

## AN-13 — Gene partner flags and short alerts — tahoemap/review/dossier.py:969-1025
- Inputs: relations rows (locus, readthrough_risk, string_score, shared_gene_group, shared_pathway, novel_candidate,
  alert)
- Formula: flag words per partner; _PAIR_ALERT_SHORT regexes rewrite alert prose to short labels; _short_evidence puts
  the alert before 'one half' / 'not reproduced'
- Constants: none
- Outputs: partner table columns

## AN-14 — Gene partners — tahoemap/review/dossier.py:1028-1108
- Inputs: relations/gene_relations.parquet rows with col_a = gene (top 100 by |cos|)
- Formula: n_with = cos > 0, n_opp = cos < 0; share 'both halves'; per sign sorted by cos; shown = query._capped(n, 25,
  alert == ''); mutual_rank None printed '>100'
- Constants: partners 25 (SHORT 8); REL_TOP 100
- Outputs: D['partners']

## AN-15 — Known partners absent from the data partners — tahoemap/review/dossier.py:1111-1207
- Inputs: STRING >= 700 pairs; Hallmark / Reactome sets <= 100 genes; relations rows; embed/gene_unit.npy,
  gene_unit_half1.npy, gene_unit_half2.npy
- Formula: known = STRING or shared small set, minus the gene's relations partners; order (-string, min set size, col);
  for the first 30: if both in space cos = U[p].U[c] (float64); allc = |Um @ u| with Um = float32 copy of the whole U;
  rank = count(allc > |cos|) + 1; half cosines; else status 'not measured' / 'not in the vector space'
- Constants: KNOWN_STRING 700; KNOWN_SET_MAX 100; KNOWN_MAX 30
- Outputs: D['known_absent'], '(k more ...)' line

## AN-16 — Novel candidates and novel members — tahoemap/review/dossier.py:1210-1267
- Inputs: relations novel_candidate rows; validation/novel_members.csv
- Formula: novel rows head(10); novel_members rows of the gene sorted by set_q head(6); _short_why regexes on query's
  why text
- Constants: novel 10; members 6
- Outputs: D['novel'], D['novel_members']

## AN-17 — Gene probable direction — tahoemap/review/dossier.py:1270-1429
- Inputs: direction_view rows (upstream, downstream, cells) for the gene
- Formula: rows in direction_view.ORDER; shown = common.cap_keep(has_alert, n) (n = direction 10); reasons / notes
  counted and capped at dir_reasons 20 with '(k more labels)'
- Constants: direction 10; dir_reasons 20
- Outputs: D['direction']

## AN-18 — Drug: dose shown in full — tahoemap/review/dossier.py:1433-1531
- Inputs: tables/drugdoses rows of the drug (conc, n_genes_up, n_genes_down, flags); tables/drugs.parquet (best_dose,
  ...); embed/drugs.parquet (trusted dose); tlib.salt_base
- Formula: n_sig(d) = n_genes_up + n_genes_down; clean = doses with no artifact flag and n_sig > 0; vec_dd = embed
  trusted dose else best_dd else last dose; show_dd = vec_dd if clean else argmax over clean of (n_sig, dose index) else
  vec_dd; trustworthy = show_dd in clean; other salt forms = same salt_base, other name
- Constants: none
- Outputs: D['shown_dd'], D['shown_dose_trustworthy'], identity and annotation block

## AN-19 — Drug: per-dose table — tahoemap/review/dossier.py:1532-1587
- Inputs: tables/drugdoses.parquet (n_wells, plates, plate_wells, n_genes_up/down, replicate_r, cells_log2_vs_plate,
  S_PHASE_z, G2M_PHASE_z, PROTEASOME_z, flags, nb_tier, nb_alert, nb_partner_dd, selective_lines)
- Formula: copy per dose
- Constants: none
- Outputs: D['per_dose']

## AN-20 — Drug: top genes per dose — tahoemap/review/dossier.py:1589-1635
- Inputs: tables/drug_effects.parquet rows of the drug's doses
- Formula: up = q_up < 0.10 and lfc >= log2 1.2, sorted by z desc, head(k); down symmetric; k = 25 at show_dd, 10 at
  other doses (SHORT: other doses 0); gene flags = gene artifact tokens not in the dose's
- Constants: top_genes 25; top_genes_other 10
- Outputs: D['top_genes']

## AN-21 — Drug: targets' own mRNA — tahoemap/review/dossier.py:1637-1677
- Inputs: tables/drugs.parquet targets (Tahoe text); atlas/effects DD_lfc, DD_z, DD_qup, DD_qdn
- Formula: targets = split on [,;/|]; first 12; col = sym_index[target][0]; per dose lfc, z, significant (q < 0.10 and
  |lfc| >= log2 1.2)
- Constants: targets 12
- Outputs: D['targets']

## AN-22 — Drug: modules it moves — tahoemap/review/dossier.py:1679-1704
- Inputs: graph/module_pooled_z.npy (modules x drug-doses); graph/modules.parquet; module labels
- Formula: best_m = max over the drug's doses of |z|; modules with best_m >= 2.0 sorted by best_m desc, first 8
- Constants: 2.0; modules 8
- Outputs: D['modules']

## AN-23 — Drug: depleted lines and response strength — tahoemap/review/dossier.py:1706-1752
- Inputs: atlas/effects DD_A, DD_Az, DD_beta; tables/lines.parquet (Organ, tp53_status)
- Formula: per dose lines with DD_Az <= -3 sorted by z, first 15 with '(k more)'; DD_beta at show_dd sorted, k = min(6,
  n // 2) most and least
- Constants: DEPLETE_Z -3.0; deplete 15; beta 6; MIN_SIG_BETA 20 (text)
- Outputs: D['depleted'], D['beta']

## AN-24 — Drug: nearest drugs — tahoemap/review/dossier.py:1754-1792
- Inputs: embed/drug_vectors.npy, embed/drugs.parquet (n_sig_genes), embed/info.json min_active
- Formula: cos_j = V_j.V_i / (|V_j| |V_i|); ok = n_sig_genes >= min_active and j != i and finite; argsort(-cos) first
  10; note when the drug's own n_sig < min_active
- Constants: min_active 10; near_drugs 10
- Outputs: D['nearest']

## AN-25 — Line: identity and response strength — tahoemap/review/dossier.py:1796-1834
- Inputs: tables/lines.parquet (Organ, Cell_ID_DepMap, tp53_status, drivers, driver_changes, n_cells_total,
  wells_usable, in_growth_analysis, median_response)
- Formula: copy; Cellosaurus URLs for CVCL ids; rank of median DD_beta = count(other > own) + 1
- Constants: CELLOSAURUS_URL
- Outputs: D['identity']

## AN-26 — Line: drivers' own mRNA — tahoemap/review/dossier.py:1836-1868
- Inputs: drivers text; sym_index; atlas line_cpm, expr_mask
- Formula: parse 'SYM (change)' per ';' part by regex; col = sym_index[SYM][0]; baseline CPM, rank among lines, measured
- Constants: none
- Outputs: D['drivers_mrna']

## AN-27 — Line: specifically high and low genes — tahoemap/review/dossier.py:1870-1904
- Inputs: atlas line_cpm, expr_mask (L x K); tables/genes.parquet noise_rna
- Formula: med_o = median over the other lines of log2(cpm + 1); spec = log2(cpm_l + 1) - med_o; high: cpm >= 10 and
  expressed and not noise_rna, top 25 by spec, next line = argmax over other lines; low: med_o >= log2(21) and n lines
  expressing >= 0.5 L and not noise_rna and spec < -1, 15 lowest
- Constants: SPECIFIC_MIN_CPM 10; log2(21); 0.5; -1; baseline_hi 25; baseline_lo 15
- Outputs: D['baseline_high'], D['baseline_low']

## AN-28 — Line: drug-doses that deplete it — tahoemap/review/dossier.py:1906-1930
- Inputs: atlas DD_Az[:, l]; tables/drugdoses flags
- Formula: drug-doses with DD_Az <= -3 sorted by z, first 15; count without artifact flags
- Constants: DEPLETE_Z -3.0; deplete 15
- Outputs: D['depleted_by']

## AN-29 — Line: strongest responses — tahoemap/review/dossier.py:1932-1969
- Inputs: tables/drug_line_top.parquet rows of the line
- Formula: sorted by |z|; shown = query._capped(n, 25, alert == '')
- Constants: responses 25
- Outputs: D['responses']

## AN-30 — Line: components — tahoemap/review/dossier.py:1971-2009
- Inputs: embed/line_response_vectors.npy S (L x k); embed/components.parquet (variance_pct_of_space, top genes /
  drug-doses)
- Formula: rank_j = count(S[:, j] > s_j) + 1; main = components with var >= max(1.0, 16th largest var); dev = +-(s_j -
  1); listed when dev >= 0.3, at most 5 per side; texts cut at 90 characters
- Constants: 1.0; 16; 0.3; components 5; 90
- Outputs: D['components']

## AN-31 — Pair dossier — tahoemap/review/dossier.py:2095-2200
- Inputs: names; relations rows or query._pair_relation; reference string_pairs; tables/drug_effects rows of both genes
- Formula: names split on '|', ',' or 'vs'; col = resolve_gene(...)[0][0]; cos, halves, evidence, fdr, ranks; known
  flags; STRING >= 700; shared significant drug-doses (q < 0.10 and |lfc| >= log2 1.2 for both), same / opposite by sign
  of z, sorted by -min(|z_a|, |z_b|), shown = query._capped(n, 8, no alert); direction rows both ways
- Constants: 8; KNOWN_STRING 700
- Outputs: pair text for tahoe_lookup

## AN-32 — Unmeasured direction sources — tahoemap/review/dossier.py:2013-2092
- Inputs: direction_view rows whose source is no measured gene
- Formula: rows grouped downstream / cells; tails of reasons
- Constants: none
- Outputs: lookup text

## AN-33 — Atomic text write — tahoemap/review/dossier.py:2203-2214
- Inputs: text, path
- Formula: write path.tmp, then common.replace_file; to_json via _jsonable
- Constants: none
- Outputs: files under OUT/review

## AN-34 — Cost of a response — tahoemap/review/runner.py:169-229
- Inputs: response.usage (input, output, cache write, cache read tokens; usage.iterations), model id, web searches
- Formula: USD = sum over iterations of tokens x price per million (input, output, cache write 1.25 x input, cache read
  0.1 x input) + 0.01 per web search; unknown model at the highest price
- Constants: PRICES table per model (tahoemap/review/runner.py:130-144); WEB_SEARCH_USD 0.01; UNKNOWN_PRICE (10, 50,
  1.00)
- Outputs: cost_usd in history and ledger

## AN-35 — Cost estimates and projection — tahoemap/review/runner.py:230-290, 427-480, 1156-1168
- Inputs: agent prompt size, dossier sizes, effort, ledger real costs
- Formula: heuristic: ~14 requests, context +2,500 tokens each, output EST_OUT[effort], 3 web searches, checker; real:
  mean over >= MIN_REAL finished entities with the same settings; lost response: whole context at input price + max(2 x
  longest answer, 16,000) output tokens
- Constants: EST_OUT low 800 .. max 6000; MIN_REAL 3; LOST_OUT_MIN 16000
- Outputs: plan / status projections, ledger estimated_usd

## AN-36 — Review queue — tahoemap/review/runner.py:315-356, 1967-2003
- Inputs: dossier.entities(), --kinds, --only, ledger states
- Formula: entity rows in priority order with state
- Constants: none
- Outputs: OUT/review/queue.parquet

## AN-37 — Verdict tables — tahoemap/review/runner.py:2097-2202
- Inputs: OUT/review/reviews/<kind>/*.json
- Formula: one row per connection verdict / finding; partner_col via _gene_cols (symbol.upper() -> first col)
- Constants: CONN_COLS, FIND_COLS
- Outputs: OUT/review/connections.parquet (verdict, citations, check_status, shown_verdict, retracted, ...);
  OUT/review/findings.parquet (section, item, confidence, ...)

## AN-38 — Retries and run ids — tahoemap/review/runner.py:615-626, 1170-1268
- Inputs: errors, clock
- Formula: delay = min(600, base x 2^(k-1)) x uniform(0.75, 1.25); run_id = time + random 24-bit hex
- Constants: MAX_WAITS 12; MAX_NET_RETRIES 2; SYSTEMATIC_N 5; MAX_FAILED 3; STOP_GRACE 15 s
- Outputs: history file names, ledger

## AN-39 — Citation id check — tahoemap/review/verify.py:218-315
- Inputs: review JSON citations; PubMed esummary, Europe PMC, Crossref
- Formula: an id not found is removed and its item marked; retracted papers marked; unreachable ids kept 'unchecked'
- Constants: none
- Outputs: verification.ids in the review JSON; note text

## AN-40 — Claim check and shown verdict — tahoemap/review/verify.py:661-733
- Inputs: citation-checker verdicts per claim
- Formula: a supported / partly verdict against the needed direction is stored as not supported; shown_verdict = the
  agent's verdict unless check_status in (not_supported, citations_removed) -> 'unverified'
- Constants: CHECK_VERDICTS, VERDICT_MEANING
- Outputs: check_status, shown_verdict per item

## AN-41 — Verification counts and footer — tahoemap/review/verify.py:950-1040
- Inputs: verification block
- Formula: counts of ids checked / removed / retracted, verdicts; generated footer sentence
- Constants: none
- Outputs: note_footer in the review JSON and the vault note

## AN-42 — Literature tool limits — tahoemap/review/tools.py:54-260
- Inputs: queries
- Formula: rate limit 3/s (10/s with a key); backoff min(60, base x 2^(a-1)) x (0.75 + 0.5 random); results cut
- Constants: MAX_SEARCH 20; MAX_ABSTRACTS 10; ABSTRACT_CHARS 4000; RESULT_CHARS 40000
- Outputs: tool results; OUT/review/cache

## AN-43 — History cut and ledger state — tahoemap/review/history.py:1-343
- Inputs: events
- Formula: tool results longer than 20,000 characters cut with a note; latest ledger line per entity = state
- Constants: TOOL_RESULT_CHARS 20000
- Outputs: OUT/review/history/**, ledger.jsonl

## AN-44 — Key pool — tahoemap/review/keys.py:1-405
- Inputs: keys file, environment, prompt
- Formula: key_id = last 4 characters + short hash; errors classified dead / wait / systematic / entity
- Constants: none
- Outputs: keys_state.json (ids only)

## AN-45 — Control gene sets — tahoemap/data/control_sets.json:3-23 (sets); tahoemap/validate.py:156, 272
- Inputs: 19 hand-compiled sets of gene symbols
- Formula: per set: within-set mean signed cos, AUROC of within-set pairs vs random pairs on cos and |cos|, share of
  members in the set's top module; module labels: a control set that is a candidate and not weak wins over Hallmark /
  Reactome
- Constants: set lists
- Outputs: validation/control_sets.csv, module_labels.csv, report sections 1 and 5

## AN-46 — Opposite pairs — tahoemap/data/control_sets.json:24-27 (opposite_pairs); tahoemap/validate.py
- Inputs: P53_TARGETS_UP vs DREAM_G2M_DOWN; ISR_ATF4 vs RIBOSOME_BIOGENESIS
- Formula: mean cross-arm cos; share of cross-arm pairs in one module
- Constants: none
- Outputs: validation/opposite_pairs.csv, report section 2

## AN-47 — Line controls — tahoemap/data/control_sets.json:28-45 (line_controls); tahoemap/validate.py:1775-1930
- Inputs: 5 rules: driver_change pattern, baseline_high (fold_of_median 1.5), line_names, targets_any, tp53 'not
  recorded'; drugs by name, class or target
- Formula: AUROC of sel_z and of response strength for the selected lines; permutation p (2,000)
- Constants: fold_of_median 1.5; 2,000 permutations
- Outputs: validation/line_controls.csv, report section 8

## AN-48 — Drug mechanism classes — tahoemap/data/drug_classes.json:3-66, 73-184; tahoemap/mechanisms.py:40-330
- Inputs: Tahoe drug names; ChEMBL mechanisms and ATC codes (reference stage)
- Formula: membership = molecule_classes (by molecule key of the name) or mechanism_rules (regex on mechanism / action
  on a target) or atc_rules (prefix); not_members excluded; each membership with its source
- Constants: 16 classes, 20 mechanism rules, 16 ATC rules, 40 molecule keys
- Outputs: reference/drug_classes.parquet; mechanism_classes columns of tables/drugs, drugdoses; embed other_classes;
  validate drug check

## AN-49 — Action direction and trap classes — tahoemap/data/drug_classes.json:67-72, 3-66
- Inputs: ChEMBL action types
- Formula: action -> 'up' / 'down' / ''; effect 'trap' -> direction sign 0, grade C
- Constants: none
- Outputs: direction drug_target edges (sign, grade)

## AN-50 — Translation-inhibitor flags — tahoemap/data/drug_classes.json:3-66, 175-184; tables.py:52, 979, 1161
- Inputs: class members (common.py:60 FLAG_TEXT, TL_DD)
- Formula: TL_DD on every drug-dose of a member; TL_RISE on gene rows with lfc > 0 there
- Constants: none
- Outputs: flags of record in tables/*; validation best_dd_up_without_tl; direction ti_share

## AN-51 — Comparison tables — tahoemap/data/drug_classes.json:185-205 (tahoe_moa_classes, linked_targets)
- Inputs: Tahoe moa_fine labels; target pairs
- Formula: Tahoe label -> class for the drug check; linked targets (KEAP1/NFE2L2, FKBP1A/MTOR, PPIA/calcineurin,
  FNTA-B/RAS) for direction
- Constants: none
- Outputs: validation/drug_moa.csv; direction notes

## AN-52 — Constants restated in docs — docs/*.md, README.md
- Inputs: code constants
- Formula: no computation: the docs restate caps (vault 12/15, map 8/3/3,000, look-ups 10, dossier 25), thresholds (q <
  0.10, 1.2x, |z| >= 3, DD_Az <= -3, sel_z >= 3 with >= 20 genes, |cos| 0.2/0.3/0.5, fdr 0.10/0.05) and measured numbers
  (partner preservation 0.358 / 0.357 / 0.314 / 0.310; 98% both halves)
- Constants: as listed
- Outputs: text that must follow the code

# Part 2 - Items

## tahoemap/review outside the numeric dossier (D3)

### REVIEW-DATA-DOCS-01 — C6 AI-written/compiled — tahoemap/review/__init__.py:1-37
- Code: docstring: one AI agent per entity reviews the run's data against the literature
- Rule: D3 (delete tahoemap/review except the numeric dossiers)
- Disposition: DELETE - Review package entry point exists only for the AI literature review.
- Area: harness-docs

### REVIEW-DATA-DOCS-02 — C6 AI-written/compiled — tahoemap/review/definitions.py:12, 36
- Code: DEFAULT_MODEL = "<model identifier>" (a vendor model id in code and docstring)
- Rule: D3; no model names in the suite
- Disposition: DELETE - Model identifier constant and agent/skill loader belong to the AI review.
- Area: harness-docs

### REVIEW-DATA-DOCS-03 — C6 AI-written/compiled — tahoemap/review/definitions.py:37-260
- Code: DEFAULT_EFFORT, DEFAULT_MAX_TURNS = 40, DEFAULT_MAX_USD = 3.00; frontmatter parser, load_agent, load_skill,
  compose_system
- Rule: D3
- Disposition: DELETE - Agent and skill definitions loader (prompt assembly) is AI-review machinery.
- Area: harness-docs

### REVIEW-DATA-DOCS-04 — C9 hazards — tahoemap/review/keys.py:1-405
- Code: KeyPool: keys file, vendor key environment variables, getpass prompt, scrub, classify
- Rule: D3; API keys never on disk or in logs
- Disposition: DELETE - Secret-handling code with no numeric role; removing it removes a key-leak surface.
- Area: harness-docs

### REVIEW-DATA-DOCS-05 — C2 removal — tahoemap/review/history.py:1-343
- Code: TOOL_RESULT_CHARS = 20000 (tool results cut with a note)
- Rule: D3; A4
- Disposition: DELETE - Histories truncate tool results; the module only records AI runs.
- Area: harness-docs

### REVIEW-DATA-DOCS-06 — C6 AI-written/compiled — tahoemap/review/history.py:1-343
- Code: History (per-run JSONL), Ledger (STATUSES, LEDGER_FIELDS)
- Rule: D3
- Disposition: DELETE - Ledger of AI attempts and costs; no consumer once the review is gone.
- Area: harness-docs

### REVIEW-DATA-DOCS-07 — C6 AI-written/compiled — tahoemap/review/fake.py:31, 36
- Code: module docstring names vendor model identifiers
- Rule: D3; no model names
- Disposition: DELETE - Fake API client for tests names vendor model ids.
- Area: harness-docs

### REVIEW-DATA-DOCS-08 — C1 interpretation — tahoemap/review/fake.py:1-604
- Code: FakeLiterature abstract 'co-regulated by NRF2'; sample_review verdicts and likely_reason
- Rule: D3; A5
- Disposition: DELETE - Scripted reviews carry interpretive verdicts and reasons.
- Area: harness-docs

### REVIEW-DATA-DOCS-09 — C9 hazards — tahoemap/review/fake.py:67
- Code: DEFAULT_KEYS = key-shaped fake strings
- Rule: D3; key hygiene (tests scan for key shapes)
- Disposition: DELETE - Key-shaped fixture strings go with the fake client.
- Area: harness-docs

### REVIEW-DATA-DOCS-10 — C1 interpretation — tahoemap/review/verify.py:100-113
- Code: VERDICT_MEANING (established, indirect, plausible, unexpected, contradicted)
- Rule: D3; A5
- Disposition: DELETE - Verdict vocabulary is interpretation.
- Area: harness-docs

### REVIEW-DATA-DOCS-11 — C1 interpretation — tahoemap/review/verify.py:671-699
- Code: apply_check: a supported verdict against the needed direction is stored as not supported
- Rule: D3; A5
- Disposition: DELETE - Direction override of literature claims; interpretive layer.
- Area: harness-docs

### REVIEW-DATA-DOCS-12 — C1 interpretation — tahoemap/review/verify.py:716-733
- Code: annotate: shown_verdict = 'unverified' when check_status is not_supported or citations_removed
- Rule: D3; A5
- Disposition: DELETE - Displayed verdict rule (vault and map show it).
- Area: harness-docs

### REVIEW-DATA-DOCS-13 — C6 AI-written/compiled — tahoemap/review/verify.py:969-1002
- Code: note_footer: generated provenance line; drop of 'AI-generated ...' sentences
- Rule: D3
- Disposition: DELETE - Footer text for AI-written notes.
- Area: harness-docs

### REVIEW-DATA-DOCS-14 — C9 hazards — tahoemap/review/verify.py:99, 926
- Code: ITEM_SECTIONS; drop_self_check - imported at module top by tahoemap/vault.py:145
- Rule: D3; deleting verify.py breaks `import tahoemap.vault`
- Disposition: FIX - Remove the vault import (and its Literature code) in the same change as the deletion.
- Area: surfaces

### REVIEW-DATA-DOCS-15 — C8 nondeterminism/ties/label seeds — tahoemap/review/tools.py:245
- Code: wait = min(60.0, backoff * 2 ** (attempt - 1)) * (0.75 + 0.5 * random.random())
- Rule: D3; A6
- Disposition: DELETE - Random jitter in HTTP retries (nondeterministic timing).
- Area: harness-docs

### REVIEW-DATA-DOCS-16 — C1 interpretation — tahoemap/review/tools.py:67-69, 736-789
- Code: SUBMIT_REVIEW schema; VERDICTS, CONFIDENCE, MISSING_SOURCES enums
- Rule: D3; A5
- Disposition: DELETE - Structured review schema encodes verdicts and confidence.
- Area: harness-docs

### REVIEW-DATA-DOCS-17 — C7 xref inside numeric layer — tahoemap/review/tools.py:700-710
- Code: tahoe_lookup -> dossier.summary(out, kind, name) and query look-ups
- Rule: D3; A2
- Disposition: DELETE - Only caller of dossier.summary; summary goes or becomes a surfaces function.
- Area: surfaces

### REVIEW-DATA-DOCS-18 — C1 interpretation — tahoemap/review/tools.py:700-735
- Code: tahoe_lookup description: 'strongest', 'drivers', 'nearest'
- Rule: D3; A5
- Disposition: DELETE - Tool description wording for the agents.
- Area: harness-docs

### REVIEW-DATA-DOCS-19 — C9 hazards — tahoemap/review/tools.py:54-260
- Code: HTTP to PubMed, Europe PMC, Crossref; cache OUT/review/cache
- Rule: D3
- Disposition: DELETE - Network clients and cache used only by the review.
- Area: harness-docs

### REVIEW-DATA-DOCS-20 — C6 AI-written/compiled — tahoemap/review/runner.py:63, 68, 111, 130-144
- Code: PRICES / FAMILY tables keyed by vendor model ids; FALLBACK_BETA
- Rule: D3; no model names
- Disposition: DELETE - Vendor price and model tables in code.
- Area: harness-docs

### REVIEW-DATA-DOCS-21 — C8 nondeterminism/ties/label seeds — tahoemap/review/runner.py:625
- Code: return time.strftime(...) + "-" + "%06x" % random.randrange(16 ** 6)
- Rule: D3; A6
- Disposition: DELETE - Random run ids.
- Area: harness-docs

### REVIEW-DATA-DOCS-22 — C8 nondeterminism/ties/label seeds — tahoemap/review/runner.py:1259
- Code: delay = min(BACKOFF_MAX, ...) * random.uniform(0.75, 1.25)
- Rule: D3; A6
- Disposition: DELETE - Random backoff jitter.
- Area: harness-docs

### REVIEW-DATA-DOCS-23 — C3 label dependence — tahoemap/review/runner.py:2109-2119
- Code: m.setdefault(x.upper(), int(c)) - first col per symbol
- Rule: A1, D5 (every gene token)
- Disposition: DELETE - Symbol-to-col map keeps the first col of a repeated symbol; no successor may copy it.
- Area: harness-docs

### REVIEW-DATA-DOCS-24 — C1 interpretation — tahoemap/review/runner.py:2097-2202
- Code: build_tables -> connections.parquet (verdict, shown_verdict), findings.parquet (confidence)
- Rule: D3; A5
- Disposition: DELETE - Verdict tables read by vault.py and html_map.py; delete with their readers.
- Area: harness-docs

### REVIEW-DATA-DOCS-25 — C3 label dependence — tahoemap/review/runner.py:315-356
- Code: select(): order from dossier.entities(), names via dossier.resolve
- Rule: D3; A6
- Disposition: DELETE - Queue order inherits the name tie-break and priority weights.
- Area: harness-docs

### REVIEW-DATA-DOCS-26 — C6 AI-written/compiled — tahoemap/review/runner.py:169-290, 427-480
- Code: price, usage_cost, heuristic_cost, projection (USD)
- Rule: D3
- Disposition: DELETE - Cost model of the AI review.
- Area: harness-docs

### REVIEW-DATA-DOCS-27 — C9 hazards — tahoemap/review/runner.py:1-60
- Code: imports common PIPELINE_LOCK, find_git, git_out, lock_state, pid_alive, proc_start, read_text_file, retry_io,
  safe_filename, write_json, write_parquet; tlib keep_awake, start_run_log
- Rule: D3
- Disposition: TEST - After deletion, check which common/tlib helpers lose their last caller.
- Area: harness-docs

### REVIEW-DATA-DOCS-28 — C6 AI-written/compiled — tahoemap/review/agents/gene-reviewer.md:1-134
- Code: frontmatter model, effort, max_usd; prompt with expectations per gene
- Rule: D3; A5
- Disposition: DELETE - AI prompt for genes.
- Area: harness-docs

### REVIEW-DATA-DOCS-29 — C6 AI-written/compiled — tahoemap/review/agents/drug-reviewer.md:1-81
- Code: prompt: 'probably acting off target', expected signatures
- Rule: D3; A5
- Disposition: DELETE - AI prompt for drugs.
- Area: harness-docs

### REVIEW-DATA-DOCS-30 — C6 AI-written/compiled — tahoemap/review/agents/line-reviewer.md:1-76
- Code: frontmatter model; prompt for lines
- Rule: D3
- Disposition: DELETE - AI prompt for lines.
- Area: harness-docs

### REVIEW-DATA-DOCS-31 — C6 AI-written/compiled — tahoemap/review/agents/citation-checker.md:1-87
- Code: checker prompt: supported / partly / not supported
- Rule: D3
- Disposition: DELETE - AI prompt for citation checks.
- Area: harness-docs

### REVIEW-DATA-DOCS-32 — C6 AI-written/compiled — tahoemap/review/skills/citations/SKILL.md:1-58
- Code: which papers may be cited for what
- Rule: D3
- Disposition: DELETE - AI skill text.
- Area: harness-docs

### REVIEW-DATA-DOCS-33 — C1 interpretation — tahoemap/review/skills/connection-audit/SKILL.md:1-145
- Code: verdict rubric
- Rule: D3; A5
- Disposition: DELETE - Rubric for interpretive verdicts.
- Area: harness-docs

### REVIEW-DATA-DOCS-34 — C6 AI-written/compiled — tahoemap/review/skills/literature-search/SKILL.md:1-79
- Code: search strategy text
- Rule: D3
- Disposition: DELETE - AI skill text.
- Area: harness-docs

### REVIEW-DATA-DOCS-35 — C1 interpretation — tahoemap/review/skills/reading-tahoe-data/SKILL.md:1-246
- Code: '|cos| 0.3 moderate, >= 0.5 strong, >= 0.7 very strong'
- Rule: D3; A5
- Disposition: DELETE - Strength words for numbers.
- Area: harness-docs

### REVIEW-DATA-DOCS-36 — C6 AI-written/compiled — tahoemap/review/skills/reading-tahoe-data/SKILL.md:1-246
- Code: definitions: both halves |cos| >= 0.2 per half at fdr <= 0.10; one half |cos| >= 0.5; locus <= 50 kb;
  readthrough same strand <= 20 kb, 5' gene >= 8x; STRING >= 400; Reactome <= 300; per-line cut >= 4, ~0.05 chance calls
- Rule: D3; A5
- Disposition: NUMBERS-ONLY - Keep only the numeric definitions, restated in the method doc from code constants.
- Area: harness-docs

### REVIEW-DATA-DOCS-37 — C6 AI-written/compiled — tahoemap/review/skills/writing-the-note/SKILL.md:1-63
- Code: note structure, tone
- Rule: D3
- Disposition: DELETE - AI skill text.
- Area: harness-docs

## tahoemap/review/dossier.py (numeric content kept in tahoemap/surfaces.py)

### REVIEW-DATA-DOCS-38 — C1 interpretation — tahoemap/review/dossier.py:1-44
- Code: docstring: '100 x novel-candidate pairs', 'the drug class that drives it', 'probably acts on', 'Genes with
  nothing to review are left out'
- Rule: A5; brief section 4 (no interpretation words in docstrings)
- Disposition: FIX - Rewrite the module docstring in numbers-only terms when it moves to surfaces.py.
- Area: surfaces

### REVIEW-DATA-DOCS-39 — C9 hazards — tahoemap/review/dossier.py:56-62
- Code: from .. import direction_view as DV; from .. import query as Q; from ..common import cap_keep
- Rule: brief 3.5 (comparisons_view replaces direction_view; old modules stay importable)
- Disposition: FIX - surfaces.py must read comparisons through comparisons_view, not direction_view.
- Area: surfaces

### REVIEW-DATA-DOCS-40 — C2 removal — tahoemap/review/dossier.py:64-65
- Code: MAX_CHARS = 24_000; SUMMARY_CHARS = 6_000
- Rule: A4
- Disposition: UNCAP - Size bounds exist for model context; a numeric dossier needs no character bound.
- Area: surfaces

### REVIEW-DATA-DOCS-41 — C2 removal — tahoemap/review/dossier.py:77-84
- Code: LIMITS = {"drugs": 12, ..., "text": 600}; SHORT = {... "members": 0, ...}
- Rule: A4
- Disposition: FIX - Every capped list must print 'k of N' and name where the full list is.
- Area: surfaces

### REVIEW-DATA-DOCS-42 — C2 removal — tahoemap/review/dossier.py:594-612
- Code: text[:max_chars - 80] ... + "[dossier truncated to its size bound]"
- Rule: A4
- Disposition: UNCAP - Shrinking scales and hard truncation drop rows and text silently.
- Area: surfaces

### REVIEW-DATA-DOCS-43 — C2 removal — tahoemap/review/dossier.py:615-640
- Code: "[summary truncated]" after scales 1.0 .. 0.25
- Rule: A4; D3
- Disposition: DELETE - summary() serves only tahoe_lookup; delete or uncap it.
- Area: surfaces

### REVIEW-DATA-DOCS-44 — C3 label dependence — tahoemap/review/dossier.py:465
- Code: d = exact[0] if exact else drugs[0]
- Rule: A1; A6
- Disposition: FIX - A partial name resolves to the first candidate; list candidates instead.
- Area: surfaces

### REVIEW-DATA-DOCS-45 — C8 nondeterminism/ties/label seeds — tahoemap/review/dossier.py:510
- Code: df.sort_values(["priority", "_k", "name"], ascending=[False, True, True], kind="stable")
- Rule: A6 (orders by keys.py keys, not names)
- Disposition: LABEL-FREE - Entity order breaks ties by name.
- Area: surfaces

### REVIEW-DATA-DOCS-46 — C4 flag impact — tahoemap/review/dossier.py:525
- Code: n_sig = n_dd_up_clean + n_dd_down_clean
- Rule: A3
- Disposition: FLAG - Gene priority counts only drug-doses without artifact flags.
- Area: surfaces

### REVIEW-DATA-DOCS-47 — C2 removal — tahoemap/review/dossier.py:580
- Code: keep = all_genes | (~noise & (in_space | (n_sig > 0) | single))
- Rule: A4
- Disposition: UNCAP - Genes with no response or noise_rna get no dossier.
- Area: surfaces

### REVIEW-DATA-DOCS-48 — C3 label dependence — tahoemap/review/dossier.py:527
- Code: noise = g["noise_rna"] ... (atlas NOISE_RNA_RE on the symbol)
- Rule: A1
- Disposition: LABEL-FREE - noise_rna comes from a symbol regex; it may be shown as an xref flag, not used to select.
- Area: surfaces

### REVIEW-DATA-DOCS-49 — C7 xref inside numeric layer — tahoemap/review/dossier.py:562-577
- Code: keep = (src.isin(Q.SET_SOURCES) & ~weak) | (src == "drug class")
- Rule: A1; A2; 3.6
- Disposition: LABEL-FREE - Priority rewards modules labelled by gene sets or drug classes.
- Area: surfaces

### REVIEW-DATA-DOCS-50 — C1 interpretation — tahoemap/review/dossier.py:578-579
- Code: pr = 100.0 * n_novel + 3.0 * n_spec + np.minimum(n_rep, 50) + 20.0 * labelled + ...
- Rule: A5; D3
- Disposition: DELETE - 'Order of interest' weights exist for the review queue only.
- Area: surfaces

### REVIEW-DATA-DOCS-51 — C7 xref inside numeric layer — tahoemap/review/dossier.py:135-147
- Code: ann(): reference/annotations.parquet read into the gene dossier
- Rule: A2
- Disposition: XREF - Identity block (HGNC, UniProt, NCBI) must come after the numbers, through xref_registry.py.
- Area: reference-xref

### REVIEW-DATA-DOCS-52 — C7 xref inside numeric layer — tahoemap/review/dossier.py:209-220
- Code: string_known: STRING combined score >= 700
- Rule: A2
- Disposition: XREF - STRING joins inside the numeric dossier.
- Area: reference-xref

### REVIEW-DATA-DOCS-53 — C7 xref inside numeric layer — tahoemap/review/dossier.py:222-238
- Code: small_sets: Hallmark / Reactome sets with <= 100 genes
- Rule: A2
- Disposition: XREF - Gene-set joins inside the numeric dossier.
- Area: reference-xref

### REVIEW-DATA-DOCS-54 — C3 label dependence — tahoemap/review/dossier.py:193-198
- Code: moa(): drugs.drop_duplicates("drug") keeps the first row
- Rule: A1; A2
- Disposition: XREF - Tahoe moa text is a label; the first-row choice is order-dependent.
- Area: reference-xref

### REVIEW-DATA-DOCS-55 — C1 interpretation — tahoemap/review/dossier.py:318-332
- Code: _flag_words: 'artifact flag' vs 'a caveat' wording under lists
- Rule: A5
- Disposition: FIX - Flag prose; show tokens and their common.FLAG_TEXT words only.
- Area: surfaces

### REVIEW-DATA-DOCS-56 — C2 removal — tahoemap/review/dossier.py:335-340
- Code: _moa_text drops moa_fine 'unclear'
- Rule: A4
- Disposition: FIX - A Tahoe annotation value is removed from the text.
- Area: reference-xref

### REVIEW-DATA-DOCS-57 — C9 hazards — tahoemap/review/dossier.py:370
- Code: _q0: q of 0 printed as Q_ZERO '< 1e-45'
- Rule: brief section 4 (q underflow: write log10_q beside q)
- Disposition: FIX - Show log10_q next to q instead of a floor text.
- Area: surfaces

### REVIEW-DATA-DOCS-58 — C7 xref inside numeric layer — tahoemap/review/dossier.py:385-395
- Code: _tp53: 'not recorded' = presumed wild type, not confirmed
- Rule: D2; A5
- Disposition: XREF - TP53 status is genotype xref inside the numeric dossier.
- Area: validate-genotype

### REVIEW-DATA-DOCS-59 — C2 removal — tahoemap/review/dossier.py:405-410
- Code: parts = [p for p in parts if p and not p.startswith("(Microbial infection)")]
- Rule: A4
- Disposition: FIX - UniProt function text is edited (infection notes, isoform tags removed).
- Area: reference-xref

### REVIEW-DATA-DOCS-60 — C2 removal — tahoemap/review/dossier.py:701
- Code: "function": _cut(fn_, 1200), "ncbi_summary": _cut(ns, 800)
- Rule: A4
- Disposition: UNCAP - Annotation texts are cut.
- Area: reference-xref

### REVIEW-DATA-DOCS-61 — C1 interpretation — tahoemap/review/dossier.py:715-716
- Code: "measured (truly expressed, not ambient RNA) in N of L lines"
- Rule: A5
- Disposition: FIX - State the expression rule numerically (line_measured).
- Area: surfaces

### REVIEW-DATA-DOCS-62 — C2 removal — tahoemap/review/dossier.py:732-733
- Code: "Not measured ...: " + _cut(", ".join(nexp["nm"]), 400)
- Rule: A4
- Disposition: UNCAP - List of unmeasured lines is cut at 400 characters without a count.
- Area: surfaces

### REVIEW-DATA-DOCS-63 — C1 interpretation — tahoemap/review/dossier.py:736-738
- Code: if abs(r) >= 0.4: "Tracks the {nm} programme ... whatever their target."
- Rule: A5
- Disposition: NUMBERS-ONLY - Print corr_with_S and corr_with_G2M always; no gated sentence.
- Area: surfaces

### REVIEW-DATA-DOCS-64 — C1 interpretation — tahoemap/review/dossier.py:739-741
- Code: "Noise-class RNA (...): its responses need care."
- Rule: A5; A1
- Disposition: FIX - Advice text; show noise_rna as an xref flag.
- Area: surfaces

### REVIEW-DATA-DOCS-65 — C1 interpretation — tahoemap/review/dossier.py:748-760
- Code: evidence_flagged_only: 'its vector, partners and module may reflect the artifact'
- Rule: A5; A3
- Disposition: FIX - Show the flag; drop the reading.
- Area: surfaces

### REVIEW-DATA-DOCS-66 — C7 xref inside numeric layer — tahoemap/review/dossier.py:772-778
- Code: lb = o.module_label(m)  # a gene set, a driving class or a lineage
- Rule: A2; 3.6
- Disposition: XREF - Module label (gene sets, drug classes) inside the numeric map section.
- Area: surfaces

### REVIEW-DATA-DOCS-67 — C1 interpretation — tahoemap/review/dossier.py:780-782
- Code: "Its two arms move in opposite directions under the same drugs (mean cos between arms ...)"
- Rule: A5
- Disposition: NUMBERS-ONLY - Keep the mean cos between arms; drop the sentence.
- Area: surfaces

### REVIEW-DATA-DOCS-68 — C1 interpretation — tahoemap/review/dossier.py:799
- Code: "module 0: too few strong neighbours to join one"
- Rule: A5
- Disposition: FIX - State the rule (fewer than 5 genes in its community).
- Area: surfaces

### REVIEW-DATA-DOCS-69 — C7 xref inside numeric layer — tahoemap/review/dossier.py:819-828
- Code: _module_sets: sort by q, drop_duplicates(set_label), head(k)
- Rule: A2; A4
- Disposition: XREF - Enriched sets joined in the numeric section, cut to 3 with no 'k of N'.
- Area: surfaces

### REVIEW-DATA-DOCS-70 — C2 removal — tahoemap/review/dossier.py:840-850
- Code: drug_effects rows only (the tables stage keeps |z| >= 3 or q < 0.10)
- Rule: A4
- Disposition: FIX - N of 'k of N' counts only notable rows; the full N is every drug-dose.
- Area: surfaces

### REVIEW-DATA-DOCS-71 — C1 interpretation — tahoemap/review/dossier.py:862-863
- Code: "the change may be the artifact. ... weigh it, do not drop it"
- Rule: A5
- Disposition: FIX - Advice prose under the drug lists.
- Area: surfaces

### REVIEW-DATA-DOCS-72 — C4 flag impact — tahoemap/review/dossier.py:880-884
- Code: ok = (sub["alert"] == "").to_numpy(); pos = Q._capped(len(sub), k, ok)
- Rule: A3
- Disposition: FLAG - Which drug-doses are shown depends on flags (cap rule).
- Area: surfaces

### REVIEW-DATA-DOCS-73 — C2 removal — tahoemap/review/dossier.py:879
- Code: sub = de[np.sign(de["z"]) == sign]
- Rule: A4
- Disposition: FIX - Rows with z == 0 belong to neither list and are not counted.
- Area: surfaces

### REVIEW-DATA-DOCS-74 — C2 removal — tahoemap/review/dossier.py:905
- Code: "(rest more in tables/drug_effects.parquet)"
- Rule: A4
- Disposition: FIX - Points to a table that itself holds only notable rows; point to the full arrays (explorer).
- Area: surfaces

### REVIEW-DATA-DOCS-75 — C4 flag impact — tahoemap/review/dossier.py:941
- Code: dlt = dlt.iloc[Q._capped(len(dlt), lim["single"], (dlt["alert"] == "").to_numpy())]
- Rule: A3
- Disposition: FLAG - Single-line cells shown by the cap rule.
- Area: surfaces

### REVIEW-DATA-DOCS-76 — C4 flag impact — tahoemap/review/dossier.py:931-940
- Code: tables/drug_line_top holds the 15 strongest plus clean cells beyond them (<= 30)
- Rule: A3; A4
- Disposition: FLAG - The input table itself is selected by flags.
- Area: tables

### REVIEW-DATA-DOCS-77 — C7 xref inside numeric layer — tahoemap/review/dossier.py:944-952
- Code: TP53 status printed beside each single-line cell
- Rule: D2; A2
- Disposition: XREF - Genotype beside numeric rows.
- Area: validate-genotype

### REVIEW-DATA-DOCS-78 — C1 interpretation — tahoemap/review/dossier.py:964
- Code: "A large per-line fold with a small pooled one = a response confined to a few lines."
- Rule: A5
- Disposition: FIX - Interpretive legend.
- Area: surfaces

### REVIEW-DATA-DOCS-79 — C1 interpretation — tahoemap/review/dossier.py:985, 996
- Code: gen.append("READTHROUGH RISK"); known.append("NOVEL CANDIDATE")
- Rule: A5
- Disposition: FIX - Upper-case judgement words in partner rows.
- Area: surfaces

### REVIEW-DATA-DOCS-80 — C7 xref inside numeric layer — tahoemap/review/dossier.py:979-997
- Code: _gene_flags: STRING score, same HGNC group, shared pathway in partner rows
- Rule: A2
- Disposition: XREF - Known-relation flags inside the numeric partner table.
- Area: reference-xref

### REVIEW-DATA-DOCS-81 — C1 interpretation — tahoemap/review/dossier.py:1000-1016
- Code: _PAIR_ALERT_SHORT: regexes rewrite alert prose ('lineage pair', 'one half only')
- Rule: A5
- Disposition: FIX - Short labels derived from prose; derive from reason codes.
- Area: surfaces

### REVIEW-DATA-DOCS-82 — C1 interpretation — tahoemap/review/dossier.py:1042-1046
- Code: "this guards against single-compound effects"; "random pairs have cos ~0"
- Rule: A5
- Disposition: FIX - State the null numbers (fdr curve, mean random cos) instead.
- Area: surfaces

### REVIEW-DATA-DOCS-83 — C4 flag impact — tahoemap/review/dossier.py:1068
- Code: pos = Q._capped(len(sub), lim["partners"], ok)
- Rule: A3
- Disposition: FLAG - Partners shown depend on alerts.
- Area: surfaces

### REVIEW-DATA-DOCS-84 — C1 interpretation — tahoemap/review/dossier.py:1104
- Code: "Genomic flags mean the pair can correlate without regulation. ... = a reason to doubt"
- Rule: A5
- Disposition: FIX - Interpretive legend.
- Area: surfaces

### REVIEW-DATA-DOCS-85 — C2 removal — tahoemap/review/dossier.py:1028-1060
- Code: partners limited to relations' top 100; mutual_rank None printed '>100'
- Rule: A4
- Disposition: FIX - State 'k of N genes in the space'; full cosines are in the explorer.
- Area: surfaces

### REVIEW-DATA-DOCS-86 — C7 xref inside numeric layer — tahoemap/review/dossier.py:1111-1146
- Code: _gene_known_absent: STRING >= 700 or a shared set <= 100, not among the 100 partners
- Rule: A2
- Disposition: XREF - Literature-known list computed inside the numeric dossier.
- Area: reference-xref

### REVIEW-DATA-DOCS-87 — C9 hazards — tahoemap/review/dossier.py:1157-1159
- Code: Um = np.asarray(U, dtype=np.float32); allc = np.abs(Um @ u.astype(np.float32))
- Rule: brief section 4 (never build a whole G x d or D x G array per call)
- Disposition: FIX - Copies the whole unit-vector matrix per gene; read in row blocks.
- Area: surfaces

### REVIEW-DATA-DOCS-88 — C8 nondeterminism/ties/label seeds — tahoemap/review/dossier.py:1185
- Code: rank = int(np.nansum(allc > abs(cosv))) + 1
- Rule: A6
- Disposition: TEST - Ties share a rank and float32 vs float64 can disagree at ties; test and document.
- Area: surfaces

### REVIEW-DATA-DOCS-89 — C1 interpretation — tahoemap/review/dossier.py:1210-1220
- Code: _short_why: regexes on query's why text -> 'noise-class RNA', 'responds in too few contexts'
- Rule: A5; A1
- Disposition: FIX - Reason labels parsed from prose.
- Area: surfaces

### REVIEW-DATA-DOCS-90 — C1 interpretation — tahoemap/review/dossier.py:1223-1267
- Code: novel section: 'no STRING / group / pathway link' defines 'novel'
- Rule: A2; A5
- Disposition: XREF - Novelty is an xref judgement inside the numeric dossier.
- Area: reference-xref

### REVIEW-DATA-DOCS-91 — C2 removal — tahoemap/review/dossier.py:1228
- Code: for _, r in nv.head(lim["novel"]).iterrows():
- Rule: A4
- Disposition: FIX - Novel pairs cut at 10 without 'k of N'.
- Area: surfaces

### REVIEW-DATA-DOCS-92 — C2 removal — tahoemap/review/dossier.py:1238
- Code: x = nm[nm["col"] == c].sort_values("set_q").head(lim["members"])
- Rule: A4
- Disposition: FIX - Novel members cut at 6 without 'k of N'.
- Area: surfaces

### REVIEW-DATA-DOCS-93 — C1 interpretation — tahoemap/review/dossier.py:1263
- Code: "## Guilt by association (validation: its module is enriched for a set ...)"
- Rule: A5
- Disposition: FIX - Heading is an interpretation.
- Area: surfaces

### REVIEW-DATA-DOCS-94 — C1 interpretation — tahoemap/review/dossier.py:1271-1278
- Code: DIR_LISTS: "Upstream: what probably acts on {g}"
- Rule: brief 3.5; D2; A5
- Disposition: FIX - Direction wording; comparisons have no arrows.
- Area: comparisons

### REVIEW-DATA-DOCS-95 — C1 interpretation — tahoemap/review/dossier.py:1284-1300
- Code: _dir_rec: DV arrow, grade, sign texts
- Rule: D2; brief 3.5
- Disposition: FIX - Arrows, grades and signs in the dossier.
- Area: comparisons

### REVIEW-DATA-DOCS-96 — C4 flag impact — tahoemap/review/dossier.py:1381
- Code: keep = cap_keep(al, n)
- Rule: A3
- Disposition: FLAG - Direction rows shown by the alert cap rule.
- Area: comparisons

### REVIEW-DATA-DOCS-97 — C2 removal — tahoemap/review/dossier.py:1352-1429
- Code: "(each arrow needs a test result at q < 0.10)"; reasons capped at 20 '(k more labels)'
- Rule: A4
- Disposition: FIX - Only passing tests are listed; give 'k of N tests' (gene_tests).
- Area: comparisons

### REVIEW-DATA-DOCS-98 — C3 label dependence — tahoemap/review/dossier.py:1440-1441
- Code: sb = T.salt_base(drug); others = ... dd["salt_base"] == sb
- Rule: A1
- Disposition: XREF - Salt forms grouped by a name rule.
- Area: reference-xref

### REVIEW-DATA-DOCS-99 — C4 flag impact — tahoemap/review/dossier.py:1466-1474
- Code: show_dd = max(clean, key=lambda d: (n_sig[d], dds.index(d)))
- Rule: A3
- Disposition: FLAG - The dose with full gene lists is chosen by flags.
- Area: surfaces

### REVIEW-DATA-DOCS-100 — C1 interpretation — tahoemap/review/dossier.py:1517-1523
- Code: "Best trustworthy dose" / "No trustworthy dose"
- Rule: A5; A3
- Disposition: FIX - Judgement words tied to flags.
- Area: surfaces

### REVIEW-DATA-DOCS-101 — C7 xref inside numeric layer — tahoemap/review/dossier.py:1478-1490
- Code: Tahoe metadata identity (targets, moa_fine, moa_broad, approved) '... verify'
- Rule: A2
- Disposition: XREF - Drug annotations before the numbers.
- Area: reference-xref

### REVIEW-DATA-DOCS-102 — C7 xref inside numeric layer — tahoemap/review/dossier.py:1494-1498
- Code: A_.append(f"- {Q.ALERT} The two annotations disagree: {ann['alert']}")
- Rule: A2
- Disposition: XREF - Tahoe vs ChEMBL alert inside the numeric dossier.
- Area: reference-xref

### REVIEW-DATA-DOCS-103 — C6 AI-written/compiled — tahoemap/review/dossier.py:1500-1501
- Code: "Class (tahoemap/data/drug_classes.json; the source of each in brackets): ..."
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled drug classes shown by default.
- Area: reference-xref

### REVIEW-DATA-DOCS-104 — C3 label dependence — tahoemap/review/dossier.py:1502-1503
- Code: salt_form_alert (embed: salt forms by name)
- Rule: A1
- Disposition: XREF - Alert built from a name grouping.
- Area: space

### REVIEW-DATA-DOCS-105 — C6 AI-written/compiled — tahoemap/review/dossier.py:1574-1576
- Code: proteasome_z column (atlas PROTEASOME module built from symbols, atlas_core.py:642)
- Rule: brief 3.6 (the proteasome rule)
- Disposition: OPTION-OFF - A compiled symbol rule appears as a numeric column.
- Area: core

### REVIEW-DATA-DOCS-106 — C1 interpretation — tahoemap/review/dossier.py:1587
- Code: "lines that respond out of proportion: ..."
- Rule: A5
- Disposition: FIX - Wording for selective_lines (sel_z >= 3, >= 20 genes).
- Area: surfaces

### REVIEW-DATA-DOCS-107 — C3 label dependence — tahoemap/review/dossier.py:1556-1566
- Code: nb_tier 'artifact' / 'same mechanism' from tables (tier uses moa / targets / classes)
- Rule: A1; A3
- Disposition: LABEL-FREE - Neighbouring-well tier depends on annotations.
- Area: tables

### REVIEW-DATA-DOCS-108 — C2 removal — tahoemap/review/dossier.py:1604-1612
- Code: part.head(k) with k = 25 at the shown dose, 10 elsewhere; SHORT: 0 at other doses
- Rule: A4
- Disposition: FIX - Top genes per dose without 'k of N'; SHORT drops other doses.
- Area: surfaces

### REVIEW-DATA-DOCS-109 — C1 interpretation — tahoemap/review/dossier.py:1625
- Code: " - FLAGGED: {art}: these changes may be the artifact"
- Rule: A5
- Disposition: FIX - Interpretive heading.
- Area: surfaces

### REVIEW-DATA-DOCS-110 — C3 label dependence — tahoemap/review/dossier.py:1638, 1655
- Code: tg = re.split(r"[,;/|]", meta["targets"]); tc = int(cs[0])
- Rule: A1; D5
- Disposition: FIX - Targets parsed from Tahoe text; only the first col of a symbol.
- Area: reference-xref

### REVIEW-DATA-DOCS-111 — C2 removal — tahoemap/review/dossier.py:1645
- Code: for t in tg[:lim["targets"]]:
- Rule: A4
- Disposition: FIX - Targets cut at 12 without 'k of N'.
- Area: reference-xref

### REVIEW-DATA-DOCS-112 — C1 interpretation — tahoemap/review/dossier.py:1668
- Code: "Inhibitors often leave their target's mRNA unchanged; feedback can raise it"
- Rule: A5
- Disposition: FIX - Biology prose.
- Area: surfaces

### REVIEW-DATA-DOCS-113 — C2 removal — tahoemap/review/dossier.py:1686
- Code: [m for m in np.argsort(-best) if best[m] >= 2.0][:lim["modules"]]
- Rule: A4
- Disposition: FIX - Modules below |z| 2 and beyond 8 vanish without a count.
- Area: surfaces

### REVIEW-DATA-DOCS-114 — C7 xref inside numeric layer — tahoemap/review/dossier.py:1690
- Code: "label": o.module_label(mm)
- Rule: A2
- Disposition: XREF - Module labels beside module scores.
- Area: surfaces

### REVIEW-DATA-DOCS-115 — C7 xref inside numeric layer — tahoemap/review/dossier.py:1708-1716
- Code: depleted lines with organ and tp53 columns
- Rule: D2; A2
- Disposition: XREF - Genotype beside abundance numbers.
- Area: validate-genotype

### REVIEW-DATA-DOCS-116 — C2 removal — tahoemap/review/dossier.py:1768
- Code: ok = (nsig >= min_act) & ...; ... [:lim["near_drugs"]]
- Rule: A4
- Disposition: FIX - Drugs with fewer than 10 genes are excluded from neighbours; list cut at 10 without 'k of N'.
- Area: surfaces

### REVIEW-DATA-DOCS-117 — C8 nondeterminism/ties/label seeds — tahoemap/review/dossier.py:1768
- Code: np.argsort(-np.where(ok, cs, -np.inf)) - ties follow embed/drugs.parquet row order (names)
- Rule: A6
- Disposition: LABEL-FREE - Tie order by name-sorted rows.
- Area: surfaces

### REVIEW-DATA-DOCS-118 — C1 interpretation — tahoemap/review/dossier.py:1774
- Code: "... and neighbours are mostly noise"
- Rule: A5
- Disposition: FIX - Judgement on a vector.
- Area: surfaces

### REVIEW-DATA-DOCS-119 — C7 xref inside numeric layer — tahoemap/review/dossier.py:1803-1806
- Code: Identity: Organ, DepMap, tp53_status, drivers, driver_changes
- Rule: D2; A2
- Disposition: XREF - Line genotype shown before numbers.
- Area: validate-genotype

### REVIEW-DATA-DOCS-120 — C3 label dependence — tahoemap/review/dossier.py:1850-1857
- Code: re.match(r"^([A-Za-z0-9\-\.]+)\s*\(([^)]*)\)", part); i = int(cs[0])
- Rule: A1; D5; D2
- Disposition: XREF - Drivers parsed from text; first col only.
- Area: validate-genotype

### REVIEW-DATA-DOCS-121 — C1 interpretation — tahoemap/review/dossier.py:1864
- Code: "a deletion or a nonsense change often lowers it, an amplification raises it"
- Rule: A5
- Disposition: FIX - Biology prose.
- Area: surfaces

### REVIEW-DATA-DOCS-122 — C2 removal — tahoemap/review/dossier.py:1871-1872
- Code: ok = (cpm[l] >= Q.SPECIFIC_MIN_CPM) & em[l] & ~noise ...; [:lim["baseline_hi"]]
- Rule: A4
- Disposition: FIX - Specific-high list cut at 25 without 'k of N'.
- Area: surfaces

### REVIEW-DATA-DOCS-123 — C2 removal — tahoemap/review/dossier.py:1878-1879
- Code: okl = (med_o >= np.log2(20 + 1)) & (nexp >= 0.5 * len(ln)) & ~noise; spec[i] < -1
- Rule: A4
- Disposition: FIX - Specific-low list gated by three thresholds and cut at 15.
- Area: surfaces

### REVIEW-DATA-DOCS-124 — C3 label dependence — tahoemap/review/dossier.py:1891
- Code: "noise-class RNA left out"
- Rule: A1; A4
- Disposition: LABEL-FREE - Name-regex genes removed from baseline lists.
- Area: surfaces

### REVIEW-DATA-DOCS-125 — C8 nondeterminism/ties/label seeds — tahoemap/review/dossier.py:1874-1877
- Code: next_line = argmax over other lines (first index on ties)
- Rule: A6
- Disposition: TEST - Tie goes to line row order.
- Area: surfaces

### REVIEW-DATA-DOCS-126 — C4 flag impact — tahoemap/review/dossier.py:1942
- Code: dlt = dlt.iloc[Q._capped(len(dlt), lim["responses"], ...)]
- Rule: A3
- Disposition: FLAG - Line responses shown by the cap rule.
- Area: surfaces

### REVIEW-DATA-DOCS-127 — C1 interpretation — tahoemap/review/dossier.py:1967
- Code: "A large fold here with a small pooled one = a response specific to this line (or a few)."
- Rule: A5
- Disposition: FIX - Interpretive legend.
- Area: surfaces

### REVIEW-DATA-DOCS-128 — C2 removal — tahoemap/review/dossier.py:1980-1984
- Code: main = var >= max(1.0, 16th largest); dev >= 0.3; <= 5 per side
- Rule: A4
- Disposition: FIX - Components filtered by three cuts without a count.
- Area: surfaces

### REVIEW-DATA-DOCS-129 — C1 interpretation — tahoemap/review/dossier.py:2003
- Code: "drug-doses driving it (+ side)"
- Rule: A5
- Disposition: FIX - Causal wording.
- Area: surfaces

### REVIEW-DATA-DOCS-130 — C2 removal — tahoemap/review/dossier.py:1990-1993
- Code: "top_pos_genes": _cut(c_.get("top_pos_genes"), 90)
- Rule: A4
- Disposition: UNCAP - Component texts cut at 90 characters.
- Area: surfaces

### REVIEW-DATA-DOCS-131 — C3 label dependence — tahoemap/review/dossier.py:2096, 2105
- Code: re.split(r"\s*\|\s*|\s*,\s*|\s+vs\.?\s+", name); Q.resolve_gene(o, p_)[0][0]
- Rule: A1; D5
- Disposition: FIX - Pair names resolve to the first match.
- Area: surfaces

### REVIEW-DATA-DOCS-132 — C7 xref inside numeric layer — tahoemap/review/dossier.py:2140-2154
- Code: known: STRING >= 400 text; "STRING combined score {s} (>= 700)"
- Rule: A2
- Disposition: XREF - STRING in the pair dossier.
- Area: reference-xref

### REVIEW-DATA-DOCS-133 — C4 flag impact — tahoemap/review/dossier.py:2182
- Code: pos = Q._capped(len(ks), 8, [not (A_.at[k, "alert"] or B_.at[k, "alert"]) for k in ks])
- Rule: A3
- Disposition: FLAG - Shared drug-doses shown by the cap rule.
- Area: surfaces

### REVIEW-DATA-DOCS-134 — C1 interpretation — tahoemap/review/dossier.py:2013-2092
- Code: _unmeasured_source / _dir_pair_tail: 'downstream (genes it probably acts on)'
- Rule: brief 3.5; D2
- Disposition: FIX - Direction wording for unmeasured sources.
- Area: comparisons

### REVIEW-DATA-DOCS-135 — C9 hazards — tahoemap/review/dossier.py:2203-2208
- Code: write_text: .tmp then common.replace_file
- Rule: brief section 4 (close maps before rename)
- Disposition: TEST - Keep atomic writes; test on Windows semantics with no open maps.
- Area: surfaces

### REVIEW-DATA-DOCS-136 — C9 hazards — tahoemap/review/dossier.py:256-269
- Code: _CTX = {} module-level cache per output path; clear_cache()
- Rule: A6 (same inputs, same output)
- Disposition: TEST - A cache that outlives a rerun can serve stale tables; test invalidation.
- Area: surfaces

## tahoemap/data/*.json (AI-compiled lists, brief 3.6)

### REVIEW-DATA-DOCS-137 — C6 AI-written/compiled — tahoemap/data/control_sets.json:2
- Code: _about: 'well-established', 'conservative' hand-compiled programmes
- Rule: brief 3.6
- Disposition: OPTION-OFF - The control lists are compiled text, on by default today.
- Area: validate-genotype

### REVIEW-DATA-DOCS-138 — C6 AI-written/compiled — tahoemap/data/control_sets.json:3-23
- Code: 19 sets (P53_TARGETS_UP ... SREBP1_LIPOGENESIS) as symbol lists
- Rule: brief 3.6; A1
- Disposition: OPTION-OFF - Behind --with-suite-lists, xref layer only.
- Area: validate-genotype

### REVIEW-DATA-DOCS-139 — C6 AI-written/compiled — tahoemap/data/control_sets.json:3-23
- Code: PROTEASOME, DREAM_G2M_DOWN, METALLOTHIONEIN ... name modules (control set wins over Hallmark)
- Rule: brief 3.6; A2
- Disposition: OPTION-OFF - Compiled sets change module labels.
- Area: validate-genotype

### REVIEW-DATA-DOCS-140 — C1 interpretation — tahoemap/data/control_sets.json:24-27
- Code: opposite_pairs: 'expected to move in opposite directions'; ISR_ATF4 vs RIBOSOME_BIOGENESIS 'exploratory'
- Rule: A5; brief 3.6
- Disposition: OPTION-OFF - Prediction built into the data file.
- Area: validate-genotype

### REVIEW-DATA-DOCS-141 — C6 AI-written/compiled — tahoemap/data/control_sets.json:28
- Code: line_controls_about: 'Every citation was confirmed in Europe PMC'
- Rule: brief 3.6
- Disposition: OPTION-OFF - Claim of verification by the compiler.
- Area: validate-genotype

### REVIEW-DATA-DOCS-142 — C3 label dependence — tahoemap/data/control_sets.json:30-32
- Code: line control: KRAS p.G12C x Adagrasib (driver_change pattern, drug by name)
- Rule: A1; D2; 3.6
- Disposition: OPTION-OFF - Genotype x drug-name rule.
- Area: validate-genotype

### REVIEW-DATA-DOCS-143 — C3 label dependence — tahoemap/data/control_sets.json:33-35
- Code: line control: BRAF p.V600E x Vemurafenib / Dabrafenib / Encorafenib
- Rule: A1; D2; 3.6
- Disposition: OPTION-OFF - Genotype x drug-name rule.
- Area: validate-genotype

### REVIEW-DATA-DOCS-144 — C3 label dependence — tahoemap/data/control_sets.json:36-38
- Code: line control: NR3C1-high (baseline_high, fold_of_median 1.5) x GR_AGONIST class
- Rule: A1; 3.6
- Disposition: OPTION-OFF - Symbol and class rule.
- Area: validate-genotype

### REVIEW-DATA-DOCS-145 — C3 label dependence — tahoemap/data/control_sets.json:39-41
- Code: line control: BT-474 (line_names) x targets_any ERBB2
- Rule: A1; 3.6
- Disposition: OPTION-OFF - Line name and target text rule.
- Area: validate-genotype

### REVIEW-DATA-DOCS-146 — C1 interpretation — tahoemap/data/control_sets.json:42-44
- Code: line control: TP53 'not recorded' x TOP1/TOP2 poisons, note 'mostly TP53 wild type'
- Rule: A5; D2; 3.6
- Disposition: OPTION-OFF - Interpretive note and genotype rule.
- Area: validate-genotype

### REVIEW-DATA-DOCS-147 — C9 hazards — tahoemap/data/control_sets.json (readers)
- Code: validate.py:156, 272, 1797; direction.py:2507; explorer.py:328, 1356, 1971, 2162; vault.py:4015-4169
- Rule: brief 3.6 (off by default)
- Disposition: TEST - Every reader must work when the lists are off (missing csvs, empty sections).
- Area: contract

### REVIEW-DATA-DOCS-148 — C6 AI-written/compiled — tahoemap/data/drug_classes.json:2
- Code: _about: routes molecule_classes / mechanism_rules / atc_rules; effects trap / dna / translation
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled class file on by default.
- Area: reference-xref

### REVIEW-DATA-DOCS-149 — C6 AI-written/compiled — tahoemap/data/drug_classes.json:3-66
- Code: 16 classes (TOP1_POISON ... SMO_INHIBITOR) with targets and sources
- Rule: brief 3.6; A2
- Disposition: OPTION-OFF - Classes feed tables, embed, validate and direction.
- Area: reference-xref

### REVIEW-DATA-DOCS-150 — C1 interpretation — tahoemap/data/drug_classes.json:3-66
- Code: classes' 'verb' and 'why' prose
- Rule: A5
- Disposition: NUMBERS-ONLY - Mechanism prose stored as data.
- Area: reference-xref

### REVIEW-DATA-DOCS-151 — C6 AI-written/compiled — tahoemap/data/drug_classes.json:67-72
- Code: action_direction: ChEMBL action type -> 'up' / 'down'
- Rule: brief 3.6; D2
- Disposition: OPTION-OFF - Sets the sign of drug-target comparisons.
- Area: comparisons

### REVIEW-DATA-DOCS-152 — C6 AI-written/compiled — tahoemap/data/drug_classes.json:73-113
- Code: mechanism_rules (20 regexes with except_molecules)
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled regex rules.
- Area: reference-xref

### REVIEW-DATA-DOCS-153 — C6 AI-written/compiled — tahoemap/data/drug_classes.json:114-131
- Code: atc_rules (16 ATC prefixes)
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled ATC rules.
- Area: reference-xref

### REVIEW-DATA-DOCS-154 — C3 label dependence — tahoemap/data/drug_classes.json:132-174
- Code: molecule_classes: about 40 molecule keys by name
- Rule: A1; 3.6
- Disposition: OPTION-OFF - Class by drug name.
- Area: reference-xref

### REVIEW-DATA-DOCS-155 — C6 AI-written/compiled — tahoemap/data/drug_classes.json:175-184
- Code: not_members: 4 MNK / eIF4E inhibitors out of TRANSLATION_ELONGATION, reasons citing counts from the real run
- Rule: brief 3.6; A1
- Disposition: OPTION-OFF - Membership tuned on the run's own results.
- Area: tables

### REVIEW-DATA-DOCS-156 — C7 xref inside numeric layer — tahoemap/data/drug_classes.json:185-195
- Code: tahoe_moa_classes: Tahoe moa_fine label -> class
- Rule: A2
- Disposition: XREF - Label map used by the drug check.
- Area: reference-xref

### REVIEW-DATA-DOCS-157 — C6 AI-written/compiled — tahoemap/data/drug_classes.json:196-205
- Code: linked_targets: KEAP1/NFE2L2, FKBP1A/MTOR, PPIA/calcineurin, FNTA-B/RAS
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled target links.
- Area: comparisons

### REVIEW-DATA-DOCS-158 — C4 flag impact — tahoemap/data/drug_classes.json:3-66 -> common.py:60, tables.py:52, 979
- Code: TL_DD on every dose of a member; TL_RISE where lfc > 0
- Rule: A3; brief 3.6
- Disposition: OPTION-OFF - A compiled class creates flags on numeric rows.
- Area: tables

### REVIEW-DATA-DOCS-159 — C6 AI-written/compiled — tahoemap/data/drug_classes.json (effect 'trap') -> direction.py
- Code: trap classes give sign 0 and grade C
- Rule: brief 3.6; D2
- Disposition: OPTION-OFF - Compiled classes change comparison results.
- Area: comparisons

### REVIEW-DATA-DOCS-160 — C9 hazards — tahoemap/data/drug_classes.json (readers)
- Code: mechanisms.py:40 DATA; reference.py:47-49; tables.py:505, 2337, 2624; validate.py:34, 848-994;
  direction.py:5144, 5155; embed.py:144; explorer.py:2428-2437; query.py:3273
- Rule: brief 3.6
- Disposition: TEST - Every reader must work with the classes off (empty class columns, no TL flags).
- Area: contract

## docs/*.md, README.md and the code that depends on tahoemap/review

### REVIEW-DATA-DOCS-161 — C6 AI-written/compiled — docs/DESIGN-review-and-physics.md:1-3
- Code: title names 'literature-review agents' beside the physics map
- Rule: D3
- Disposition: FIX - Title must lose the review half; the physics/map half stays as a surfaces design doc.
- Area: harness-docs

### REVIEW-DATA-DOCS-162 — C6 AI-written/compiled — docs/DESIGN-review-and-physics.md:92-261
- Code: Part 2: the literature-review agents contract (dossiers, tools, verdicts, keys, histories, costs, CLI)
- Rule: D3
- Disposition: DELETE - The whole review contract goes with tahoemap/review.
- Area: harness-docs

### REVIEW-DATA-DOCS-163 — C6 AI-written/compiled — docs/DESIGN-review-and-physics.md:97-118
- Code: vendor SDK, streamed beta requests, default model from definitions.DEFAULT_MODEL, refusal fallback, 'API keys
  can run out mid-run'
- Rule: D3; no model names
- Disposition: DELETE - Vendor and model text in a suite doc.
- Area: harness-docs

### REVIEW-DATA-DOCS-164 — C1 interpretation — docs/DESIGN-review-and-physics.md:11, 18, 62-88
- Code: 'probable direction' side panel, 'probable-direction arrows', grade badge 'A solid, B pale, C dashed', sign
  heads
- Rule: brief 3.5; D2; A5
- Disposition: FIX - Map panels must show comparison numbers, no arrows, signs or grades.
- Area: surfaces

### REVIEW-DATA-DOCS-165 — C4 flag impact — docs/DESIGN-review-and-physics.md:64-79
- Code: lists 'capped at 8 by the cap rule'; 3,000 strongest pairs 'and any of the 3,000 strongest without an alert
  after them'
- Rule: A3; A4
- Disposition: FLAG - Alert status decides which rows are shown; must be plain top n with 'k of N'.
- Area: surfaces

### REVIEW-DATA-DOCS-166 — C1 interpretation — docs/DESIGN-review-and-physics.md:31-33
- Code: opposite genes 'attract/repel' and 'arms of a pathway'
- Rule: A5
- Disposition: FIX - Pathway wording for a sign of cosine.
- Area: surfaces

### REVIEW-DATA-DOCS-167 — C1 interpretation — docs/DESIGN-review-and-physics.md:40-41
- Code: 'lineage pair or read-sharing copy' alert words on the map
- Rule: A5
- Disposition: FIX - Alert words read as verdicts; state the measured flag only.
- Area: surfaces

### REVIEW-DATA-DOCS-168 — C1 interpretation — docs/DESIGN-review-and-physics.md:51-55
- Code: line card: TP53 status ('not recorded (presumed wild type)'); 'selective drug-doses'
- Rule: A5; D2
- Disposition: FIX - Presumption about genotype and a judgement word on a card.
- Area: surfaces

### REVIEW-DATA-DOCS-169 — C7 xref inside numeric layer — docs/DESIGN-review-and-physics.md:51-53
- Code: drug card shows 'both annotations with the alert, its classes with their sources'
- Rule: A2; brief 3.6
- Disposition: XREF - Annotation and class text inside the numeric search card.
- Area: surfaces

### REVIEW-DATA-DOCS-170 — C6 AI-written/compiled — docs/DESIGN-review-and-physics.md:147-166
- Code: dossier contents: 'best trustworthy dose', 'known but absent' (STRING >= 700, sets <= 100, 30 at most), 'novel
  candidate'
- Rule: D3; A2; A4
- Disposition: NUMBERS-ONLY - The numeric part of the dossier survives in surfaces.py; text and caps change.
- Area: surfaces

### REVIEW-DATA-DOCS-171 — C1 interpretation — docs/DESIGN-review-and-physics.md:158-159
- Code: dossier ends with the gene's probable direction 'so the reviewer can check each arrow against the literature'
- Rule: brief 3.5; D3
- Disposition: DELETE - Reviewer-facing direction wording.
- Area: harness-docs

### REVIEW-DATA-DOCS-172 — C1 interpretation — docs/DESIGN-review-and-physics.md:176-182
- Code: submit_review verdicts 'established|indirect|plausible|unexpected|contradicted', 'likely_reason'
- Rule: A5; D3
- Disposition: DELETE - Verdict vocabulary of the AI review.
- Area: harness-docs

### REVIEW-DATA-DOCS-173 — C6 AI-written/compiled — docs/DESIGN-review-and-physics.md:187-191
- Code: citation checker verdicts 'supported' / 'partly'
- Rule: D3
- Disposition: DELETE - Verification of AI text.
- Area: harness-docs

### REVIEW-DATA-DOCS-174 — C9 hazards — docs/DESIGN-review-and-physics.md:193-211
- Code: API keys file, environment key variables, rotation
- Rule: D3; keys never on disk
- Disposition: DELETE - Key handling documentation.
- Area: harness-docs

### REVIEW-DATA-DOCS-175 — C6 AI-written/compiled — docs/DESIGN-review-and-physics.md:213-231
- Code: histories, ledger, connections.parquet and findings.parquet; vault and map mark a verdict that cites a retracted
  paper
- Rule: D3
- Disposition: DELETE - Outputs read by vault and map vanish.
- Area: surfaces

### REVIEW-DATA-DOCS-176 — C6 AI-written/compiled — docs/DESIGN-review-and-physics.md:233-238
- Code: PRICES and cost estimates
- Rule: D3
- Disposition: DELETE - Cost model of the AI review.
- Area: harness-docs

### REVIEW-DATA-DOCS-177 — C6 AI-written/compiled — docs/DESIGN-review-and-physics.md:240-255
- Code: CLI review plan/run/status/tables; vault '## What the literature says'; 'literature' column; map verdicts
- Rule: D3
- Disposition: DELETE - Review splices into vault and map.
- Area: surfaces

### REVIEW-DATA-DOCS-178 — C6 AI-written/compiled — docs/DESIGN-review-and-physics.md:257-261
- Code: 'copies a finished output folder for the review work' (duplicate)
- Rule: D3
- Disposition: FIX - Duplicate stays as a generic copy command; its purpose text changes.
- Area: harness-docs

### REVIEW-DATA-DOCS-179 — C1 interpretation — docs/DESIGN.md:10-14
- Code: 'which genes probably act on it or are acted on by it (probable direction...)'; 'separates known from previously
  unreported gene relations'
- Rule: A5; brief 3.5; A2
- Disposition: FIX - Goal statement uses direction and novelty claims.
- Area: harness-docs

### REVIEW-DATA-DOCS-180 — C4 flag impact — docs/DESIGN.md:46-47
- Code: 'common.cap_keep(alert, n): the n strongest and any of the n strongest without an alert beyond them'
- Rule: A3; A4
- Disposition: FLAG - The contract defines the alert-dependent cap.
- Area: contract

### REVIEW-DATA-DOCS-181 — C6 AI-written/compiled — docs/DESIGN.md:98-124
- Code: drug mechanism classes section (drug_classes.json, molecule_classes, not_members)
- Rule: brief 3.6
- Disposition: OPTION-OFF - Documents compiled classes as default behaviour.
- Area: reference-xref

### REVIEW-DATA-DOCS-182 — C6 AI-written/compiled — docs/DESIGN.md:135-137
- Code: 'the readers (vault, map, look-ups, review dossiers) show them with an alert'
- Rule: D3
- Disposition: FIX - Review dossiers no longer a reader.
- Area: harness-docs

### REVIEW-DATA-DOCS-183 — C1 interpretation — docs/DESIGN.md:139-149
- Code: cell-cycle reading: 'The shift is not the explanation when ...'
- Rule: A5; D1
- Disposition: FIX - Explanatory wording for a regression share; state cc_share and both values.
- Area: tables

### REVIEW-DATA-DOCS-184 — C3 label dependence — docs/DESIGN.md:151
- Code: noise_rna (atlas NOISE_RNA_RE) in genes.parquet
- Rule: A1; D5
- Disposition: LABEL-FREE - Symbol regex decides a gene column used downstream.
- Area: core

### REVIEW-DATA-DOCS-185 — C2 removal — docs/DESIGN.md:156-160
- Code: drug_effects rows 'with |z| >= 3 or q_up < 0.1'; lines_up / lines_down names
- Rule: A4
- Disposition: FIX - Notable-row subset and capped line names; full arrays must be named as the complete list.
- Area: tables

### REVIEW-DATA-DOCS-186 — C4 flag impact — docs/DESIGN.md:166-168
- Code: drug_line_top: 15 strongest plus clean rows beyond, at most 30
- Rule: A3; A4
- Disposition: FLAG - Clean status (a flag) adds rows to a capped table.
- Area: tables

### REVIEW-DATA-DOCS-187 — C2 removal — docs/DESIGN.md:169
- Code: top_up / top_down at most 15
- Rule: A4
- Disposition: FIX - Capped lists without k of N.
- Area: tables

### REVIEW-DATA-DOCS-188 — C7 xref inside numeric layer — docs/DESIGN.md:181-182
- Code: tp53_status from drivers in lines.parquet
- Rule: D2; A2
- Disposition: XREF - Genotype status in a numeric table.
- Area: validate-genotype

### REVIEW-DATA-DOCS-189 — C3 label dependence — docs/DESIGN.md:196-197
- Code: lfc_vs_dmso rough sign check against DMSO wells
- Rule: D4
- Disposition: FIX - Vehicle wells must be found by the 'DMSO' prefix.
- Area: tables

### REVIEW-DATA-DOCS-190 — C4 flag impact — docs/DESIGN.md:209-219
- Code: embed contexts: only active, trustworthy drug-doses (three technical flags out of the fit)
- Rule: A3
- Disposition: FLAG - Flags change the fitted space.
- Area: space

### REVIEW-DATA-DOCS-191 — C5 correction without twin — docs/DESIGN.md:220-222
- Code: broad components among the first 3 removed
- Rule: D1
- Disposition: TWIN - A correction with no uncorrected twin.
- Area: space

### REVIEW-DATA-DOCS-192 — C4 flag impact — docs/DESIGN.md:226
- Code: drug vector = U^T x of its best trustworthy dose
- Rule: A3
- Disposition: FLAG - Flags choose the dose.
- Area: space

### REVIEW-DATA-DOCS-193 — C8 nondeterminism/ties/label seeds — docs/DESIGN.md:230-231
- Code: halves dealt by stable_seed('half', salt_base)
- Rule: A6
- Disposition: LABEL-FREE - Seed from a drug name.
- Area: space

### REVIEW-DATA-DOCS-194 — C7 xref inside numeric layer — docs/DESIGN.md:241-243
- Code: drugdoses.parquet resembles_class, resembles_n from the Tahoe class
- Rule: A2
- Disposition: XREF - Class label inside the space tables.
- Area: space

### REVIEW-DATA-DOCS-195 — C7 xref inside numeric layer — docs/DESIGN.md:272-292
- Code: relations known flags, novel_candidate (not known), 'reason to doubt'
- Rule: A2; A5
- Disposition: XREF - Known/novel join inside the relations table.
- Area: space

### REVIEW-DATA-DOCS-196 — C3 label dependence — docs/DESIGN.md:290
- Code: read_sharing ('paralogue' / 'pseudogene' / 'read-through', from HGNC)
- Rule: A1; A2
- Disposition: XREF - Name-derived alert in the numeric relations table.
- Area: space

### REVIEW-DATA-DOCS-197 — C1 interpretation — docs/DESIGN.md:300-307
- Code: 'genes doing opposite things in one pathway land together'
- Rule: A5
- Disposition: FIX - Pathway claim for a layout property.
- Area: space

### REVIEW-DATA-DOCS-198 — C4 flag impact — docs/DESIGN.md:316-329
- Code: module drug lists and top_plus / top_minus 15 capped by the cap rule
- Rule: A3; A4
- Disposition: FLAG - Alert-dependent cap in module lists.
- Area: space

### REVIEW-DATA-DOCS-199 — C1 interpretation — docs/DESIGN.md:332-408
- Code: '## direction (OUT/direction/) - probable direction': arrows, grades, signs
- Rule: brief 3.5; D2
- Disposition: FIX - Section must describe comparisons.py outputs with no arrows, signs or grades.
- Area: comparisons

### REVIEW-DATA-DOCS-200 — C6 AI-written/compiled — docs/DESIGN.md:355-357
- Code: controls.json: 'TP53 -> p53 targets', KEAP1 -> NRF2 targets
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled control lists in the comparisons stage.
- Area: comparisons

### REVIEW-DATA-DOCS-201 — C9 hazards — docs/DESIGN.md:390
- Code: 'direction_view.py is the only reader' (vault, map, look-ups, validate, review dossiers)
- Rule: brief 3.5; D3
- Disposition: FIX - comparisons_view replaces it; old module stays importable.
- Area: comparisons

### REVIEW-DATA-DOCS-202 — C4 flag impact — docs/DESIGN.md:401-408
- Code: edge caps per surface: vault 12/15, map 8 / 3,000 pairs, look-ups 10, 'all by the cap rule'
- Rule: A3; A4
- Disposition: FLAG - Alert-dependent caps per surface.
- Area: surfaces

### REVIEW-DATA-DOCS-203 — C1 interpretation — docs/DESIGN.md:402-405
- Code: edge_line wording 'TP53 -> CDKN1A [B] ... strengthens'
- Rule: D2; A5
- Disposition: FIX - Arrow, grade and sign word in a line format.
- Area: comparisons

### REVIEW-DATA-DOCS-204 — C1 interpretation — docs/DESIGN.md:412-419
- Code: label 'the drug class that drives the module'; curated control set wins over Hallmark
- Rule: A5; brief 3.6
- Disposition: FIX - Causal word and compiled-list priority in module labels.
- Area: validate-genotype

### REVIEW-DATA-DOCS-205 — C7 xref inside numeric layer — docs/DESIGN.md:421-422
- Code: 'every drug whose two annotations disagree'
- Rule: A2
- Disposition: XREF - Annotation comparison listed in validation.
- Area: reference-xref

### REVIEW-DATA-DOCS-206 — C9 hazards — docs/DESIGN.md:433-435
- Code: built-in control sets listed with 'histones' and a G2/M arm; control_sets.json has 19 sets and no histone set
- Rule: doc drift
- Disposition: FIX - Doc and data disagree.
- Area: harness-docs

### REVIEW-DATA-DOCS-207 — C1 interpretation — docs/DESIGN.md:437-438
- Code: 'mean cross-arm cosine (expect < 0)', 'same module (expect high)'
- Rule: A5
- Disposition: FIX - Expected outcomes written into the method.
- Area: validate-genotype

### REVIEW-DATA-DOCS-208 — C1 interpretation — docs/DESIGN.md:440-443
- Code: novel candidates; '(b) guilt by association'
- Rule: A5; A2
- Disposition: FIX - Interpretive name for a set-membership gap.
- Area: validate-genotype

### REVIEW-DATA-DOCS-209 — C6 AI-written/compiled — docs/DESIGN.md:455-458
- Code: 'written notes from tahoemap/vault_seed/'; vault_seed/genes/<SYMBOL>.md fragments
- Rule: D3
- Disposition: DELETE - Written knowledge layer is deleted with D3.
- Area: surfaces

### REVIEW-DATA-DOCS-210 — C1 interpretation — docs/DESIGN.md:459-466
- Code: every gene note has '## Direction (probable)'; Concepts/Probable direction.md
- Rule: brief 3.5
- Disposition: FIX - Vault section must become comparison numbers.
- Area: surfaces

### REVIEW-DATA-DOCS-211 — C1 interpretation — docs/DESIGN.md:468-469
- Code: TP53 'not recorded (presumed wild type, not confirmed)'
- Rule: A5; D2
- Disposition: FIX - Presumed genotype in vault text.
- Area: validate-genotype

### REVIEW-DATA-DOCS-212 — C7 xref inside numeric layer — docs/DESIGN.md:472-478
- Code: drug notes: the Annotations block (Tahoe and ChEMBL), class lines
- Rule: A2
- Disposition: XREF - Xref block must come after the numbers and be labelled as xref.
- Area: surfaces

### REVIEW-DATA-DOCS-213 — C4 flag impact — docs/DESIGN.md:490-493
- Code: map lists: cap rule with alert rows beyond the cut
- Rule: A3; A4
- Disposition: FLAG - Alert-dependent cap on the map.
- Area: surfaces

### REVIEW-DATA-DOCS-214 — C1 interpretation — docs/DESIGN.md:495-498
- Code: map Probable direction panel (Upstream, Downstream, Cells, 8 each, cap rule)
- Rule: brief 3.5; D2
- Disposition: FIX - Arrow panel on the map.
- Area: surfaces

### REVIEW-DATA-DOCS-215 — C6 AI-written/compiled — docs/DESIGN.md:555-557
- Code: CLI commands include 'review'
- Rule: D3
- Disposition: DELETE - The review command goes; duplicate and export stay.
- Area: harness-docs

### REVIEW-DATA-DOCS-216 — C6 AI-written/compiled — docs/DESIGN.md:589-594
- Code: look-ups PROBABLE DIRECTION; 'the review dossiers' tahoe_lookup does the same'
- Rule: brief 3.5; D3
- Disposition: FIX - Look-up wording and a deleted consumer.
- Area: surfaces

### REVIEW-DATA-DOCS-217 — C1 interpretation — docs/direction.md:1-20
- Code: '# Direction: which gene probably acts on which'; arrows SOURCE -> TARGET
- Rule: brief 3.5; A5
- Disposition: FIX - Doc replaced by a comparisons doc with no arrows.
- Area: comparisons

### REVIEW-DATA-DOCS-218 — C1 interpretation — docs/direction.md:10-13
- Code: grade plus 'every reason for doubt'; four tiers
- Rule: A5
- Disposition: FIX - Grades and tiers are interpretive outputs.
- Area: comparisons

### REVIEW-DATA-DOCS-219 — C4 flag impact — docs/direction.md:71-76
- Code: 'N strongest and any of the N strongest without an alert'
- Rule: A3; A4
- Disposition: FLAG - Cap rule documented as the display rule.
- Area: surfaces

### REVIEW-DATA-DOCS-220 — C1 interpretation — docs/direction.md:78-117
- Code: vault 'Direction (probable)' 12 rows, drug note 'what acting on them probably does' (15); map arrows, grade
  badge, sign heads
- Rule: brief 3.5; D2
- Disposition: FIX - Arrows and probable wording.
- Area: surfaces

### REVIEW-DATA-DOCS-221 — C4 flag impact — docs/direction.md:98-132
- Code: map 8 rows and 3,000 pairs, look-ups 10 rows, all by the cap rule
- Rule: A3; A4
- Disposition: FLAG - Alert-dependent caps.
- Area: surfaces

### REVIEW-DATA-DOCS-222 — C6 AI-written/compiled — docs/direction.md:133-134
- Code: 'The literature reviewers' dossiers (tahoe review) end a gene's dossier with its arrows'
- Rule: D3
- Disposition: DELETE - Deleted consumer.
- Area: harness-docs

### REVIEW-DATA-DOCS-223 — C1 interpretation — docs/direction.md:139-189
- Code: '## How to read an arrow': sign words raises / lowers / strengthens / weakens, 'may'
- Rule: D2; A5
- Disposition: FIX - Reading guide for arrows and signs.
- Area: comparisons

### REVIEW-DATA-DOCS-224 — C1 interpretation — docs/direction.md:200-240
- Code: what direction means; 'not proof'
- Rule: A5
- Disposition: FIX - Interpretive caveats around a direction claim.
- Area: comparisons

### REVIEW-DATA-DOCS-225 — C7 xref inside numeric layer — docs/direction.md:244-363
- Code: genotype kinds: driver records, allele groups, amplifications
- Rule: D2; A2
- Disposition: XREF - Genotype comparisons belong to the separate xref table.
- Area: validate-genotype

### REVIEW-DATA-DOCS-226 — C6 AI-written/compiled — docs/direction.md:252-260
- Code: cited hotspots (PIK3CA E542K, E545K, H1047R, H1047L - Samuels 2004; TP53 R175 ... - Baugh 2018)
- Rule: brief 3.6; D2
- Disposition: OPTION-OFF - Compiled hotspot list.
- Area: validate-genotype

### REVIEW-DATA-DOCS-227 — C8 nondeterminism/ties/label seeds — docs/direction.md:277-285
- Code: permutation null: 200 shuffles within organs, tail fit, genomic control
- Rule: A6
- Disposition: TEST - Shuffle seeds must be label-free and fixed.
- Area: comparisons

### REVIEW-DATA-DOCS-228 — C5 correction without twin — docs/direction.md:287-306
- Code: 'Global sensitivity' correction of line responses
- Rule: D1
- Disposition: TWIN - Corrected contrast needs its uncorrected twin.
- Area: comparisons

### REVIEW-DATA-DOCS-229 — C1 interpretation — docs/direction.md:308-312
- Code: 'Sign. +1 means the source's activity raises the target's level'
- Rule: D2; A5
- Disposition: FIX - No signs in the xref table.
- Area: comparisons

### REVIEW-DATA-DOCS-230 — C2 removal — docs/direction.md:314-342
- Code: heavily mutated lines (15 drivers) handled apart; expected false share 20%; same locus 1 Mb
- Rule: A4
- Disposition: FIX - Constants that exclude or down-weight; must show k of N and keep all.
- Area: comparisons

### REVIEW-DATA-DOCS-231 — C1 interpretation — docs/direction.md:344-363
- Code: synthetic examples with interpretive readings
- Rule: A5
- Disposition: FIX - Examples read results.
- Area: comparisons

### REVIEW-DATA-DOCS-232 — C1 interpretation — docs/direction.md:365-407
- Code: natural knockouts: '... may raise'; programme sets > 10
- Rule: A5
- Disposition: FIX - Expression-based numbers are label-free; wording is not.
- Area: comparisons

### REVIEW-DATA-DOCS-233 — C7 xref inside numeric layer — docs/direction.md:409-456
- Code: drug targets: classes from drug_classes.json and ChEMBL; trap classes; 'unclear'
- Rule: D2; A2
- Disposition: XREF - Drug-target comparisons go to xref with no arrows, signs or grades.
- Area: reference-xref

### REVIEW-DATA-DOCS-234 — C1 interpretation — docs/direction.md:458-487
- Code: natural levels: direction_clear, winner's curse test
- Rule: A5
- Disposition: NUMBERS-ONLY - Keep the numbers; drop the clear/unclear reading.
- Area: comparisons

### REVIEW-DATA-DOCS-235 — C6 AI-written/compiled — docs/direction.md:489-694
- Code: 'Two independent reviews of the real results ... found readings, signs and grades'; old rule / new rule history
- Rule: D3; A5
- Disposition: FIX - Version history driven by AI reviews; move out.
- Area: harness-docs

### REVIEW-DATA-DOCS-236 — C6 AI-written/compiled — docs/direction.md:623, 680
- Code: P53_TARGETS / NRF2_TARGETS constants; KRAS G12C (Hallin 2020)
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled target lists in the stage.
- Area: comparisons

### REVIEW-DATA-DOCS-237 — C1 interpretation — docs/direction.md:696-713
- Code: grades: 'Worth taking seriously', 'A lead to check, not a finding'
- Rule: A5
- Disposition: FIX - Grade wording.
- Area: comparisons

### REVIEW-DATA-DOCS-238 — C4 flag impact — docs/direction.md:746-769
- Code: art_share: drug-doses with artifact flags feed alerts and grades (NOTE_ART_SHARE = 0.5)
- Rule: A3
- Disposition: FLAG - Flags change a result's alert and grade.
- Area: comparisons

### REVIEW-DATA-DOCS-239 — C4 flag impact — docs/direction.md:799-802
- Code: cap rule restated for lists
- Rule: A3; A4
- Disposition: FLAG - Alert-dependent cap.
- Area: surfaces

### REVIEW-DATA-DOCS-240 — C1 interpretation — docs/direction.md:807-808
- Code: Concepts/Probable direction note
- Rule: brief 3.5
- Disposition: FIX - Vault concept note.
- Area: surfaces

### REVIEW-DATA-DOCS-241 — C2 removal — docs/direction.md:810-826
- Code: q / q_group; results below q < 0.10 not written as arrows
- Rule: A4
- Disposition: FIX - A gate removes rows; keep every tested row with its q and log10_q.
- Area: comparisons

### REVIEW-DATA-DOCS-242 — C6 AI-written/compiled — docs/direction.md:828-861
- Code: controls: TP53 -> p53 targets, KEAP1 -> NRF2 targets, KRAS G12C -> Adagrasib, TOP poisons
- Rule: brief 3.6; D2
- Disposition: OPTION-OFF - Compiled controls.
- Area: comparisons

### REVIEW-DATA-DOCS-243 — C1 interpretation — docs/direction.md:863-921
- Code: synthetic results text
- Rule: A5
- Disposition: FIX - Interpretive summary of results.
- Area: comparisons

### REVIEW-DATA-DOCS-244 — C9 hazards — docs/direction.md:923-955
- Code: edges.parquet with grade, sign, reading columns
- Rule: brief 3.5; D2
- Disposition: SCHEMA - Schema must drop grade/sign/reading in the new tables; old files readable.
- Area: comparisons

### REVIEW-DATA-DOCS-245 — C8 nondeterminism/ties/label seeds — docs/explorer-data.md:141-143
- Code: drugs 'sorted by name'
- Rule: A6
- Disposition: LABEL-FREE - Order by a label.
- Area: surfaces

### REVIEW-DATA-DOCS-246 — C1 interpretation — docs/explorer-data.md:163-192
- Code: core.js column_docs incl. EDGE_DOCS; search.js direction groups `q`
- Rule: brief 3.5
- Disposition: FIX - Explorer field docs for direction.
- Area: surfaces

### REVIEW-DATA-DOCS-247 — C7 xref inside numeric layer — docs/explorer-data.md:185-192
- Code: search.js: mechanism_classes, annotation_alert, tp53_status
- Rule: A2; D2
- Disposition: XREF - Xref fields inside the numeric search index.
- Area: surfaces

### REVIEW-DATA-DOCS-248 — C1 interpretation — docs/explorer-data.md:216-222
- Code: groups.js direction groups, arrows; dtestx
- Rule: brief 3.5
- Disposition: FIX - Arrow groups.
- Area: surfaces

### REVIEW-DATA-DOCS-249 — C6 AI-written/compiled — docs/explorer-data.md:224-228
- Code: val.js: control_sets, drug_moa, novel_edges, novel_members, line_controls, direction_controls
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled lists shipped by default.
- Area: surfaces

### REVIEW-DATA-DOCS-250 — C6 AI-written/compiled — docs/explorer-data.md:230-231
- Code: docs.js ships every docs/*.md as {path: text}
- Rule: D3
- Disposition: TEST - Deleting docs changes the bundle; test the bundle.
- Area: surfaces

### REVIEW-DATA-DOCS-251 — C1 interpretation — docs/explorer-data.md:252-256
- Code: g bucket dir / dgrp / dtest
- Rule: brief 3.5
- Disposition: FIX - Direction fields.
- Area: surfaces

### REVIEW-DATA-DOCS-252 — C3 label dependence — docs/explorer-data.md:280-293
- Code: dr: drug_target 'by its name or its salt base'; moa by moa_fine; ctl by name string; cls drug_classes
- Rule: A1; A2
- Disposition: XREF - Name joins in the explorer.
- Area: surfaces

### REVIEW-DATA-DOCS-253 — C3 label dependence — docs/explorer-data.md:298-300
- Code: lvd rough DMSO-referenced value
- Rule: D4
- Disposition: FIX - Vehicle by 'DMSO' prefix.
- Area: tables

### REVIEW-DATA-DOCS-254 — C2 removal — docs/explorer-data.md:326
- Code: 'lines_up / lines_down names (12 at most)'
- Rule: A4
- Disposition: FIX - Capped names.
- Area: tables

### REVIEW-DATA-DOCS-255 — C1 interpretation — docs/explorer.md:3-5
- Code: 'every ... probable-direction arrow'
- Rule: brief 3.5
- Disposition: FIX - Arrow wording.
- Area: surfaces

### REVIEW-DATA-DOCS-256 — C3 label dependence — docs/explorer.md:47-51
- Code: 'vs DMSO (rough)' lfc_vs_dmso
- Rule: D4
- Disposition: FIX - Vehicle by 'DMSO' prefix.
- Area: tables

### REVIEW-DATA-DOCS-257 — C1 interpretation — docs/explorer.md:68-70
- Code: 'DD_Az <= -3 means the line is depleted'; flagged rows 'less trustworthy'
- Rule: A5
- Disposition: NUMBERS-ONLY - Judgement words for numbers and flags.
- Area: surfaces

### REVIEW-DATA-DOCS-258 — C6 AI-written/compiled — docs/explorer.md:91-92
- Code: drug search by mechanism class ('translation inhibitor', 'TOP2 poison')
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled classes in the search.
- Area: surfaces

### REVIEW-DATA-DOCS-259 — C1 interpretation — docs/explorer.md:93-95, 212, 314-315, 324
- Code: TP53 'not recorded (presumed wild type)'; TM.tp53Text
- Rule: A5; D2
- Disposition: FIX - Presumed genotype text.
- Area: surfaces

### REVIEW-DATA-DOCS-260 — C1 interpretation — docs/explorer.md:147, 221-222, 304
- Code: 'the number of lines that truly express it'
- Rule: A5
- Disposition: FIX - Truth word for an expression threshold.
- Area: surfaces

### REVIEW-DATA-DOCS-261 — C1 interpretation — docs/explorer.md:152
- Code: Overview: 'what probably acts on it'
- Rule: brief 3.5
- Disposition: FIX - Probable wording.
- Area: surfaces

### REVIEW-DATA-DOCS-262 — C7 xref inside numeric layer — docs/explorer.md:153
- Code: Drugs tab: MoA (Tahoe) with '(warn) ChEMBL disagrees', filters by mechanism class
- Rule: A2
- Disposition: XREF - Xref columns in the numeric table.
- Area: surfaces

### REVIEW-DATA-DOCS-263 — C7 xref inside numeric layer — docs/explorer.md:154
- Code: Cell lines ordered by TP53 status / driver gene
- Rule: D2; A6
- Disposition: XREF - Genotype order in a numeric table.
- Area: surfaces

### REVIEW-DATA-DOCS-264 — C1 interpretation — docs/explorer.md:157, 180, 205, 218, 233
- Code: Direction tabs, Genetics tab, Direction group page
- Rule: brief 3.5; D2
- Disposition: FIX - Arrow pages.
- Area: surfaces

### REVIEW-DATA-DOCS-265 — C1 interpretation — docs/explorer.md:179
- Code: 'A drug whose vector may be weak ... keeps its place with the reason'
- Rule: A5
- Disposition: FIX - Judgement word.
- Area: surfaces

### REVIEW-DATA-DOCS-266 — C3 label dependence — docs/explorer.md:185-194
- Code: neighbouring-well tiers; 'same mechanism (note, not an artifact flag)'
- Rule: A1; brief 3.6
- Disposition: LABEL-FREE - Class labels change a QC tier.
- Area: tables

### REVIEW-DATA-DOCS-267 — C1 interpretation — docs/explorer.md:201
- Code: 'the genotype groups that explain them'
- Rule: A5; D2
- Disposition: FIX - Explanation claim.
- Area: surfaces

### REVIEW-DATA-DOCS-268 — C1 interpretation — docs/explorer.md:207
- Code: 'unexpected-resemblance note'
- Rule: A5; A2
- Disposition: FIX - Surprise word for a class match.
- Area: surfaces

### REVIEW-DATA-DOCS-269 — C7 xref inside numeric layer — docs/explorer.md:232
- Code: Module page: label, 'driving drugs'
- Rule: A2; A5
- Disposition: XREF - Set and class labels and causal word on the module page.
- Area: surfaces

### REVIEW-DATA-DOCS-270 — C6 AI-written/compiled — docs/explorer.md:235
- Code: Gene set page: control-set row
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled set.
- Area: surfaces

### REVIEW-DATA-DOCS-271 — C6 AI-written/compiled — docs/explorer.md:240
- Code: Documents page ships the review docs
- Rule: D3
- Disposition: DELETE - Deleted docs.
- Area: surfaces

### REVIEW-DATA-DOCS-272 — C8 nondeterminism/ties/label seeds — docs/explorer.md:246
- Code: 'rows with equal values keep their order'
- Rule: A6
- Disposition: TEST - Tie order depends on source order; test it is label-free.
- Area: surfaces

### REVIEW-DATA-DOCS-273 — C1 interpretation — docs/explorer.md:332
- Code: TM.dirTable
- Rule: brief 3.5
- Disposition: FIX - Arrow table helper.
- Area: surfaces

### REVIEW-DATA-DOCS-274 — C1 interpretation — docs/method.md:18-20
- Code: 'the median drug well is a typical "nothing much happened" well'
- Rule: A5; D4
- Disposition: FIX - Interpretive name for the baseline.
- Area: core

### REVIEW-DATA-DOCS-275 — C3 label dependence — docs/method.md:28-29
- Code: 'Plate 13 is unreliable (... median r -0.06)'
- Rule: A1
- Disposition: LABEL-FREE - Plate chosen by label in the default; must follow from a numeric rule or an option.
- Area: core

### REVIEW-DATA-DOCS-276 — C6 AI-written/compiled — docs/method.md:37-46
- Code: flag policy names 'the review dossiers'
- Rule: D3
- Disposition: FIX - Deleted reader.
- Area: harness-docs

### REVIEW-DATA-DOCS-277 — C4 flag impact — docs/method.md:44-46
- Code: 'Estimators may still leave out ... technically broken'
- Rule: A3
- Disposition: FLAG - Flags change estimates.
- Area: core

### REVIEW-DATA-DOCS-278 — C1 interpretation — docs/method.md:48-66
- Code: flag table: 'global shutdown'; 'Read it as possible mRNA stabilisation, not as activation'
- Rule: A5
- Disposition: FIX - Interpretive flag words.
- Area: core

### REVIEW-DATA-DOCS-279 — C6 AI-written/compiled — docs/method.md:65-66
- Code: translation-inhibitor flags from drug_classes.json
- Rule: brief 3.6; A3
- Disposition: OPTION-OFF - Compiled class creates flags.
- Area: tables

### REVIEW-DATA-DOCS-280 — C2 removal — docs/method.md:89-94
- Code: ambient-only lines -> NaN
- Rule: A4; D1
- Disposition: TWIN - Values blanked; keep the raw value beside.
- Area: core

### REVIEW-DATA-DOCS-281 — C1 interpretation — docs/method.md:101-103
- Code: 'e.g. one confined to TP53-wild-type lines'
- Rule: A5; D2
- Disposition: FIX - Genotype example.
- Area: core

### REVIEW-DATA-DOCS-282 — C1 interpretation — docs/method.md:113-126
- Code: 'the rise is the gene's own response, not the cycle mix'
- Rule: A5; D1
- Disposition: FIX - Causal reading of a regression.
- Area: tables

### REVIEW-DATA-DOCS-283 — C3 label dependence — docs/method.md:145-146
- Code: 'When the two compounds share a mechanism ... it is probably a real class effect'
- Rule: A1; A5; brief 3.6
- Disposition: LABEL-FREE - Labels decide flag vs note.
- Area: tables

### REVIEW-DATA-DOCS-284 — C6 AI-written/compiled — docs/method.md:158-170
- Code: translation inhibitors class TRANSLATION_ELONGATION; not_members MNK / eIF4E
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled class.
- Area: tables

### REVIEW-DATA-DOCS-285 — C7 xref inside numeric layer — docs/method.md:172-179
- Code: annotations Tahoe and ChEMBL in drugs.parquet
- Rule: A2
- Disposition: XREF - Xref in a numeric table.
- Area: tables

### REVIEW-DATA-DOCS-286 — C3 label dependence — docs/method.md:181-189
- Code: rough DMSO fold
- Rule: D4
- Disposition: FIX - Vehicle by 'DMSO' prefix.
- Area: tables

### REVIEW-DATA-DOCS-287 — C7 xref inside numeric layer — docs/method.md:198-200
- Code: tp53_status 'not recorded'
- Rule: D2
- Disposition: XREF - Genotype in a table.
- Area: validate-genotype

### REVIEW-DATA-DOCS-288 — C2 removal — docs/method.md:204-214
- Code: 'Noise RNAs are left out'; 'may reflect the artifact'
- Rule: A4; A1; A5
- Disposition: LABEL-FREE - Regex-based exclusion from the space.
- Area: space

### REVIEW-DATA-DOCS-289 — C1 interpretation — docs/method.md:215-216
- Code: broad components '(global toxicity or shutdown)'
- Rule: A5
- Disposition: FIX - Cause words.
- Area: space

### REVIEW-DATA-DOCS-290 — C4 flag impact — docs/method.md:224
- Code: drug vector of the best trustworthy dose
- Rule: A3
- Disposition: FLAG - Flag-chosen dose.
- Area: space

### REVIEW-DATA-DOCS-291 — C1 interpretation — docs/method.md:226
- Code: 'which programmes are constitutively high in the line'
- Rule: A5
- Disposition: FIX - Biology word for a projection.
- Area: space

### REVIEW-DATA-DOCS-292 — C7 xref inside numeric layer — docs/method.md:231-237
- Code: resembles_note by Tahoe class moa_fine
- Rule: A2
- Disposition: XREF - Class in space.
- Area: space

### REVIEW-DATA-DOCS-293 — C8 nondeterminism/ties/label seeds — docs/method.md:246-247
- Code: halves by hash of compound names; 'often a response driven by one compound'
- Rule: A6; A5
- Disposition: LABEL-FREE - Name seed and interpretive note.
- Area: space

### REVIEW-DATA-DOCS-294 — C8 nondeterminism/ties/label seeds — docs/method.md:256
- Code: 'a seeded sample of 8,000 genes when there are more'
- Rule: A6
- Disposition: TEST - Sample seed must be label-free and documented.
- Area: space

### REVIEW-DATA-DOCS-295 — C7 xref inside numeric layer — docs/method.md:264-267
- Code: novel candidate: 'no literature link'
- Rule: A2
- Disposition: XREF - Literature join.
- Area: space

### REVIEW-DATA-DOCS-296 — C1 interpretation — docs/method.md:292-327
- Code: direction section
- Rule: brief 3.5; D2
- Disposition: FIX - Arrow method.
- Area: comparisons

### REVIEW-DATA-DOCS-297 — C6 AI-written/compiled — docs/method.md:319
- Code: 'Version 5 corrects readings the reviews found wrong'
- Rule: D3; A5
- Disposition: FIX - AI-review provenance in method.
- Area: harness-docs

### REVIEW-DATA-DOCS-298 — C6 AI-written/compiled — docs/method.md:340-347
- Code: 'curated control programmes that were not derived from Tahoe'; 'known line-selective responses'
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled lists as validation.
- Area: validate-genotype

### REVIEW-DATA-DOCS-299 — C1 interpretation — docs/method.md:342
- Code: 'the drug class that drives them'
- Rule: A5
- Disposition: FIX - Causal word.
- Area: validate-genotype

### REVIEW-DATA-DOCS-300 — C1 interpretation — docs/method.md:348-349
- Code: vault and map probable directions
- Rule: brief 3.5
- Disposition: FIX - Arrow surfaces.
- Area: surfaces

### REVIEW-DATA-DOCS-301 — C1 interpretation — docs/method.md:356-359
- Code: '"Upstream" and "downstream"' used for arrows
- Rule: A5; D2
- Disposition: FIX - Direction words.
- Area: comparisons

### REVIEW-DATA-DOCS-302 — C8 nondeterminism/ties/label seeds — docs/method.md:384
- Code: 'lists break ties by effect size'
- Rule: A6
- Disposition: TEST - Tie rule beyond effect size must be label-free (gene_key).
- Area: contract

### REVIEW-DATA-DOCS-303 — C1 interpretation — docs/method.md:388
- Code: Probable direction row of the control table
- Rule: brief 3.5
- Disposition: FIX - Arrow row.
- Area: comparisons

### REVIEW-DATA-DOCS-304 — C6 AI-written/compiled — docs/method.md:396-397
- Code: provenance names a commit on a branch whose name carries an assistant-vendor prefix
- Rule: no model names
- Disposition: FIX - Describe the provenance without the vendor-prefixed branch name.
- Area: harness-docs

### REVIEW-DATA-DOCS-305 — C1 interpretation — docs/quick-start.md:29-34
- Code: 'what is special about a cell line'; 'the drug-doses that mimic (or reverse) a gene signature'
- Rule: A5
- Disposition: FIX - Interpretive help text.
- Area: surfaces

### REVIEW-DATA-DOCS-306 — C1 interpretation — docs/quick-start.md:60-61
- Code: 'what probably acts on it and what it acts on'
- Rule: brief 3.5
- Disposition: FIX - Probable wording.
- Area: surfaces

### REVIEW-DATA-DOCS-307 — C1 interpretation — docs/quick-start.md:123-129
- Code: 'synthesis may be mRNA stabilisation'; Tahoe vs ChEMBL alert
- Rule: A5; A2
- Disposition: FIX - Mechanism guess and xref alert in the numeric help.
- Area: surfaces

### REVIEW-DATA-DOCS-308 — C1 interpretation — docs/quick-start.md:134-144
- Code: 'Which gene probably acts on which' section
- Rule: brief 3.5; D2
- Disposition: FIX - Arrow section.
- Area: comparisons

### REVIEW-DATA-DOCS-309 — C6 AI-written/compiled — docs/quick-start.md:146-162
- Code: '## Literature review by AI agents (optional)': API key, costs, duplicate
- Rule: D3
- Disposition: DELETE - Review section.
- Area: harness-docs

### REVIEW-DATA-DOCS-310 — C1 interpretation — docs/quick-start.md:187-188
- Code: 'Probable direction' note as a hub in the graph view
- Rule: brief 3.5
- Disposition: FIX - Vault concept note.
- Area: surfaces

### REVIEW-DATA-DOCS-311 — C3 label dependence — docs/quick-start.md:205
- Code: --unreliable-plates plate13|none
- Rule: A1
- Disposition: LABEL-FREE - Plate label default.
- Area: core

### REVIEW-DATA-DOCS-312 — C6 AI-written/compiled — docs/quick-start.md:269, 272-276
- Code: tests\test_review.py run line and expected result
- Rule: D3
- Disposition: DELETE - Deleted test.
- Area: harness-docs

### REVIEW-DATA-DOCS-313 — C6 AI-written/compiled — docs/quick-start.md:273-274
- Code: 'lowered by mTOR inhibitors' module label example
- Rule: brief 3.6; A5
- Disposition: OPTION-OFF - Class label as test example.
- Area: validate-genotype

### REVIEW-DATA-DOCS-314 — C6 AI-written/compiled — docs/quick-start.md:281-287
- Code: duplicate --repo; 'the code commit recorded with each literature review'; 'a literature review run on it'
- Rule: D3
- Disposition: FIX - Review mentions in the copy and port text.
- Area: harness-docs

### REVIEW-DATA-DOCS-315 — C6 AI-written/compiled — docs/quick-start.md:315-320
- Code: export copies 'any literature reviews'; 'API-key records'
- Rule: D3
- Disposition: FIX - Export text.
- Area: harness-docs

### REVIEW-DATA-DOCS-316 — C6 AI-written/compiled — docs/review.md:1-557
- Code: whole doc: literature review by AI agents
- Rule: D3
- Disposition: DELETE - Doc deleted with the package.
- Area: harness-docs

### REVIEW-DATA-DOCS-317 — C6 AI-written/compiled — docs/review.md:8, 76-123
- Code: vendor API key needed; agents/skills table, default model, prices
- Rule: D3; no model names
- Disposition: DELETE - Vendor and model text.
- Area: harness-docs

### REVIEW-DATA-DOCS-318 — C1 interpretation — docs/review.md:28-47
- Code: dossier contents: 'best trustworthy dose', 'presumed wild type', Cellosaurus links
- Rule: A5; A3
- Disposition: NUMBERS-ONLY - Content moves to a surfaces doc as numbers only.
- Area: surfaces

### REVIEW-DATA-DOCS-319 — C1 interpretation — docs/review.md:49-54
- Code: dossier probable direction 'reviewer can say whether the literature knows the arrow'
- Rule: brief 3.5; D3
- Disposition: DELETE - Reviewer wording.
- Area: harness-docs

### REVIEW-DATA-DOCS-320 — C1 interpretation — docs/review.md:56-78
- Code: verdicts established / indirect / plausible / unexpected / contradicted; 'likely reason'
- Rule: A5; D3
- Disposition: DELETE - Verdict vocabulary.
- Area: harness-docs

### REVIEW-DATA-DOCS-321 — C3 label dependence — docs/review.md:153-164
- Code: priority: 'genes in order of interest (novel candidate pairs ..., modules labelled by ... the drug class that
  drives them)'
- Rule: A1; A6; D3
- Disposition: DELETE - Label-driven order.
- Area: harness-docs

### REVIEW-DATA-DOCS-322 — C6 AI-written/compiled — docs/review.md:119-174
- Code: costs ($18,000 full gene pass), estimates
- Rule: D3
- Disposition: DELETE - Cost text.
- Area: harness-docs

### REVIEW-DATA-DOCS-323 — C9 hazards — docs/review.md:176-244
- Code: keys, environment variable names, key-shaped placeholders, rotation
- Rule: D3; keys
- Disposition: DELETE - Key-handling text.
- Area: harness-docs

### REVIEW-DATA-DOCS-324 — C9 hazards — docs/review.md:246-299
- Code: running, stopping, .run.lock, .stop, exit codes
- Rule: D3
- Disposition: DELETE - Runner control.
- Area: harness-docs

### REVIEW-DATA-DOCS-325 — C6 AI-written/compiled — docs/review.md:301-358
- Code: histories, ledger, connections.parquet, findings.parquet; Python reading tahoemap.review.history
- Rule: D3
- Disposition: DELETE - Docs import a deleted module.
- Area: harness-docs

### REVIEW-DATA-DOCS-326 — C1 interpretation — docs/review.md:360-419
- Code: verification verdicts (supported / partly ...), shown_verdict 'unverified'
- Rule: A5; D3
- Disposition: DELETE - Verdict words.
- Area: harness-docs

### REVIEW-DATA-DOCS-327 — C1 interpretation — docs/review.md:421-487
- Code: vault tag #literature-review, '## What the literature says' (written by an AI agent), Literature column, map
  lit: badge, strongest-verdict rule
- Rule: D3; A5
- Disposition: DELETE - Vault and map code that reads reviews goes too.
- Area: surfaces

### REVIEW-DATA-DOCS-328 — C9 hazards — docs/review.md:489-515
- Code: duplicate workflow (hard links, --repo git clone)
- Rule: D3
- Disposition: FIX - Keep duplicate documented elsewhere without the review purpose.
- Area: harness-docs

### REVIEW-DATA-DOCS-329 — C9 hazards — docs/review.md:517-557
- Code: Windows and macOS: hard links; file-in-use replace failure
- Rule: brief 4 (close maps before rename)
- Disposition: FIX - Move the lesson to harness docs before deleting.
- Area: harness-docs

### REVIEW-DATA-DOCS-330 — C1 interpretation — docs/vector-space-and-nodal-map.md:3-8
- Code: plan quote '... doing opposite functions'; 'That is right'
- Rule: A5
- Disposition: FIX - Agreement with a biological claim.
- Area: space

### REVIEW-DATA-DOCS-331 — C1 interpretation — docs/vector-space-and-nodal-map.md:18-22
- Code: cosine examples ('p53 target ... cell-cycle gene that p53 represses')
- Rule: A5
- Disposition: FIX - Regulatory readings of a cosine.
- Area: space

### REVIEW-DATA-DOCS-332 — C1 interpretation — docs/vector-space-and-nodal-map.md:26-37
- Code: 'two arms of one pathway, one switched on and one switched off'
- Rule: A5
- Disposition: FIX - Pathway reading.
- Area: space

### REVIEW-DATA-DOCS-333 — C6 AI-written/compiled — docs/vector-space-and-nodal-map.md:61-62
- Code: modules labelled by enrichment incl. curated control programmes
- Rule: brief 3.6; A2
- Disposition: OPTION-OFF - Compiled sets name modules.
- Area: validate-genotype

### REVIEW-DATA-DOCS-334 — C1 interpretation — docs/vector-space-and-nodal-map.md:64-71
- Code: covariate tags 'may partly be that measure'; 'a cell-cycle module is expected to move'
- Rule: A5
- Disposition: FIX - Expectation words.
- Area: space

### REVIEW-DATA-DOCS-335 — C1 interpretation — docs/vector-space-and-nodal-map.md:116-119
- Code: 'Two genes side by side on a map are probably related'
- Rule: A5
- Disposition: FIX - Probability claim.
- Area: space

### REVIEW-DATA-DOCS-336 — C6 AI-written/compiled — docs/vector-space-and-nodal-map.md:148-153
- Code: opposite-pair test: 'Both sets come from the literature, not from Tahoe, so the test is independent'
- Rule: brief 3.6; A5
- Disposition: OPTION-OFF - Claim about compiled sets.
- Area: validate-genotype

### REVIEW-DATA-DOCS-337 — C1 interpretation — docs/vector-space-and-nodal-map.md:171-189
- Code: lineage pairs: 'a reason to doubt it, not a verdict'
- Rule: A5
- Disposition: FIX - Doubt wording.
- Area: space

### REVIEW-DATA-DOCS-338 — C3 label dependence — docs/vector-space-and-nodal-map.md:193-201
- Code: read-sharing rules by symbol pattern (parent + 'P' + digits; read-through)
- Rule: A1; A2
- Disposition: XREF - Name rules in relations.
- Area: space

### REVIEW-DATA-DOCS-339 — C7 xref inside numeric layer — docs/vector-space-and-nodal-map.md:209-210
- Code: nearest drugs share Tahoe class: AUROC 0.578 / 0.584
- Rule: A2
- Disposition: XREF - Class check reported with the space.
- Area: validate-genotype

### REVIEW-DATA-DOCS-340 — C1 interpretation — docs/vector-space-and-nodal-map.md:212-219
- Code: unexpected similarity: 'It may act like them, or carry a signal from another well'
- Rule: A5; A2
- Disposition: FIX - Mechanism guess.
- Area: space

### REVIEW-DATA-DOCS-341 — C3 label dependence — docs/vector-space-and-nodal-map.md:220-224
- Code: salt forms that disagree (salt_base by name)
- Rule: A1
- Disposition: XREF - Name join.
- Area: space

### REVIEW-DATA-DOCS-342 — C1 interpretation — docs/vector-space-and-nodal-map.md:232-233
- Code: 'its nearest gene modules say which pathway it acts through'
- Rule: A5
- Disposition: FIX - Mechanism claim.
- Area: space

### REVIEW-DATA-DOCS-343 — C1 interpretation — docs/vector-space-and-nodal-map.md:238-261
- Code: arrows on the maps; 'a probable direction from the cell lines, not proof'
- Rule: brief 3.5
- Disposition: FIX - Arrows on maps.
- Area: surfaces

### REVIEW-DATA-DOCS-344 — C1 interpretation — docs/vector-space-and-nodal-map.md:265-268
- Code: 'Opposite movement often means one pathway with two arms'
- Rule: A5
- Disposition: FIX - Pathway reading.
- Area: space

### REVIEW-DATA-DOCS-345 — C1 interpretation — docs/vector-space-and-nodal-map.md:274-276
- Code: 'place, partners and module may reflect the artifact'
- Rule: A5
- Disposition: FIX - Interpretive caveat.
- Area: space

### REVIEW-DATA-DOCS-346 — C1 interpretation — README.md:10-14
- Code: 'already known (STRING, Reactome, Hallmark, HGNC gene groups) or a candidate new one'; 'see which genes probably
  act on it'
- Rule: A5; A2; brief 3.5
- Disposition: FIX - Goal list.
- Area: harness-docs

### REVIEW-DATA-DOCS-347 — C1 interpretation — README.md:41-45
- Code: explorer / vault / map rows: probable direction; validation 'how well the space recovers known biology', 'drug
  classes that drive a module'
- Rule: A5; brief 3.5
- Disposition: FIX - Output descriptions.
- Area: harness-docs

### REVIEW-DATA-DOCS-348 — C6 AI-written/compiled — README.md:53
- Code: 'review/' output row: AI-agent literature reviews
- Rule: D3
- Disposition: DELETE - Deleted output.
- Area: harness-docs

### REVIEW-DATA-DOCS-349 — C1 interpretation — README.md:57
- Code: 'drug-doses that mimic or reverse a gene signature'
- Rule: A5
- Disposition: FIX - Interpretive verb.
- Area: harness-docs

### REVIEW-DATA-DOCS-350 — C4 flag impact — README.md:65-77
- Code: flags policy and the cap rule
- Rule: A3; A4
- Disposition: FLAG - Alert-dependent cap.
- Area: harness-docs

### REVIEW-DATA-DOCS-351 — C7 xref inside numeric layer — README.md:89
- Code: tables stage includes Tahoe and ChEMBL annotations
- Rule: A2
- Disposition: XREF - Xref in the numeric stage.
- Area: tables

### REVIEW-DATA-DOCS-352 — C7 xref inside numeric layer — README.md:91
- Code: relations: 'known / novel'
- Rule: A2; A5
- Disposition: XREF - Known/novel in relations.
- Area: space

### REVIEW-DATA-DOCS-353 — C1 interpretation — README.md:93
- Code: direction stage: 'probable direction between genes (which acts on which)'
- Rule: brief 3.5
- Disposition: FIX - Stage row.
- Area: comparisons

### REVIEW-DATA-DOCS-354 — C6 AI-written/compiled — README.md:94
- Code: validate: control programmes
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled lists.
- Area: validate-genotype

### REVIEW-DATA-DOCS-355 — C1 interpretation — README.md:118-120
- Code: 'the induced and the repressed arm of one pathway'
- Rule: A5
- Disposition: FIX - Pathway reading.
- Area: harness-docs

### REVIEW-DATA-DOCS-356 — C1 interpretation — README.md:139-142
- Code: 'Phenylephrine 5 uM, ... look like glucocorticoids'
- Rule: A5; A2
- Disposition: FIX - Class reading of a resemblance.
- Area: harness-docs

### REVIEW-DATA-DOCS-357 — C1 interpretation — README.md:148-175
- Code: probable direction section; 'Version 5 corrects readings the reviews found wrong'; 'the literature reviewers'
  dossiers include a gene's arrows'
- Rule: brief 3.5; D3
- Disposition: FIX - Arrow section and review provenance.
- Area: harness-docs

### REVIEW-DATA-DOCS-358 — C1 interpretation — README.md:188-190
- Code: 'what probably acts on it'
- Rule: brief 3.5
- Disposition: FIX - Probable wording.
- Area: harness-docs

### REVIEW-DATA-DOCS-359 — C6 AI-written/compiled — README.md:232-239
- Code: 'A drug is in a class by a cited code constant (by the molecule's name: works offline)'
- Rule: brief 3.6; A1
- Disposition: OPTION-OFF - Classes by name, default on.
- Area: reference-xref

### REVIEW-DATA-DOCS-360 — C6 AI-written/compiled — README.md:252-255
- Code: translation inhibitors: 'Every drug-dose of such a drug carries translation inhibitor'
- Rule: brief 3.6; A3
- Disposition: OPTION-OFF - Compiled class creates flags.
- Area: tables

### REVIEW-DATA-DOCS-361 — C3 label dependence — README.md:259-260
- Code: lfc_vs_dmso 'against the plate's two DMSO wells'
- Rule: D4
- Disposition: FIX - Vehicle wells by prefix, count not fixed.
- Area: tables

### REVIEW-DATA-DOCS-362 — C1 interpretation — README.md:266-268
- Code: TP53 'not recorded (presumed wild type, not confirmed)'
- Rule: A5; D2
- Disposition: FIX - Presumed genotype.
- Area: validate-genotype

### REVIEW-DATA-DOCS-363 — C6 AI-written/compiled — README.md:270-287
- Code: '## Literature review agents': a vendor API key and money, plan, run, costs
- Rule: D3
- Disposition: DELETE - Review section.
- Area: harness-docs

### REVIEW-DATA-DOCS-364 — C6 AI-written/compiled — README.md:289-295
- Code: provenance names a branch with an assistant-vendor prefix; vault_seed 'written knowledge of the earlier Obsidian
  vault (105 gene notes)'
- Rule: no model names; D3
- Disposition: FIX - Describe the branch; delete the vault_seed text.
- Area: harness-docs

### REVIEW-DATA-DOCS-365 — C6 AI-written/compiled — README.md:309, 325-329
- Code: tests/test_review.py run line and description
- Rule: D3
- Disposition: DELETE - Deleted test.
- Area: harness-docs

### REVIEW-DATA-DOCS-366 — C6 AI-written/compiled — README.md:321-322
- Code: test_fix_back: 'the rules changed after the reviews of the published results'
- Rule: D3
- Disposition: FIX - Review provenance.
- Area: harness-docs

### REVIEW-DATA-DOCS-367 — C6 AI-written/compiled — README.md:339-341
- Code: 'lowered by mTOR inhibitors' label; 'the curated proteasome set then names'
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled set and class labels in tests.
- Area: validate-genotype

### REVIEW-DATA-DOCS-368 — C1 interpretation — README.md:364-388
- Code: caveats: 'may be mRNA stabilisation, not activation'; reason to doubt '(dying cells ...)'; '(often one
  compound)'
- Rule: A5
- Disposition: FIX - Interpretive caveats.
- Area: harness-docs

### REVIEW-DATA-DOCS-369 — C6 AI-written/compiled — README.md:403, 408-410
- Code: tahoemap/review/, tahoemap/vault_seed/, docs review.md, tests review rows
- Rule: D3
- Disposition: DELETE - Rows for deleted parts.
- Area: harness-docs

### REVIEW-DATA-DOCS-370 — C9 hazards — README.md:404
- Code: package row lists direction.py / direction_view.py
- Rule: brief 3.5
- Disposition: FIX - Name comparisons.py and comparisons_view.py; old modules importable.
- Area: comparisons

### REVIEW-DATA-DOCS-371 — C6 AI-written/compiled — README.md:405, 407
- Code: data JSON rows: 'curated ... from the literature, not Tahoe'
- Rule: brief 3.6
- Disposition: OPTION-OFF - Compiled data described as default.
- Area: reference-xref

### REVIEW-DATA-DOCS-372 — C9 hazards — tahoemap/vault.py:145
- Code: module-top import of review.verify (ITEM_SECTIONS, drop_self_check)
- Rule: D3
- Disposition: FIX - Deleting review breaks import of the vault.
- Area: surfaces

### REVIEW-DATA-DOCS-373 — C6 AI-written/compiled — tahoemap/vault.py:101-118, 782-961
- Code: GENERIC_FOOTER 'AI-generated...', review_fingerprint, connections_stale, pick_verdict, review_rank,
  review_connections
- Rule: D3
- Disposition: DELETE - Literature code in the vault.
- Area: surfaces

### REVIEW-DATA-DOCS-374 — C6 AI-written/compiled — tahoemap/vault.py:9, 165, 2237, 2334-2335, 5310, 5537
- Code: SEED_DIR = vault_seed and its readers
- Rule: D3
- Disposition: DELETE - Written layer readers.
- Area: surfaces

### REVIEW-DATA-DOCS-375 — C6 AI-written/compiled — tahoemap/html_map.py:264-275, 1451-1487, 1537, 4032-4077
- Code: lit badges, V.review_fingerprint, V.review_connections
- Rule: D3
- Disposition: DELETE - Map reads reviews.
- Area: surfaces

### REVIEW-DATA-DOCS-376 — C9 hazards — tahoemap/cli.py:10-11, 49, 150-187, 336-341, 850-853
- Code: EXTRA_COMMANDS ('review', ...); review options; 'from .review import runner'
- Rule: D3
- Disposition: DELETE - CLI imports review.
- Area: harness-docs

### REVIEW-DATA-DOCS-377 — C9 hazards — tahoemap/export.py:13-14, 76-79, 131, 225-262, 407
- Code: REVIEW_SKIP_FILES and review copy
- Rule: D3
- Disposition: DELETE - Export copies review outputs and key records.
- Area: harness-docs

### REVIEW-DATA-DOCS-378 — C9 hazards — tahoemap/explorer.py:347-348
- Code: INVENTORY 'review/**'
- Rule: D3
- Disposition: DELETE - Explorer inventory lists review files.
- Area: surfaces

### REVIEW-DATA-DOCS-379 — C9 hazards — tests/test_review.py; tests/test_windows.py:76; tests/test_export.py
- Code: 'from tahoemap.review import fake, keys, runner, tools' and review parts
- Rule: D3
- Disposition: DELETE - Tests import deleted modules.
- Area: harness-docs

### REVIEW-DATA-DOCS-380 — C9 hazards — tahoemap/review/dossier.py -> tahoemap/surfaces.py
- Code: dossier.build / summary consumers; DV imports
- Rule: D3; brief 3.5
- Disposition: TEST - Surfaces must keep build/summary output and import comparisons_view.
- Area: contract

# Dependencies

## Imports made by tahoemap/review/dossier.py (to be carried into tahoemap/surfaces.py)

- `from .. import atlas_core as A` (dossier.py:56): LFC_MIN, Q_CUT.
- `from .. import common as CM` (:57) and `from ..common import cap_keep, replace_file` (:61): ARTIFACT_FLAGS,
  FLAG_TEXT, Q_ZERO; cap_keep (to be replaced by a plain top n with 'k of N' and the full list elsewhere, A3/A4);
  replace_file (atomic write: memory maps must be closed before the rename, brief section 4).
- `from .. import direction_view as DV` (:58): ARROW, arrow, CAVEAT, CAVEAT_SHORT, caveat_header, SIGN_RESPONSE_NOTE,
  RESPONSE, cap, more_text, counts_text, edge_line, grade_legend, note_reasons, support_reasons, alert_reasons,
  alert_short, notes_short, texts. surfaces.py takes the comparisons_view equivalents (brief 3.5); direction_view stays
  importable for old outputs.
- `from .. import tlib as T` (:59): salt_base (a name rule; where it seeds or joins it is an A6 or A2 point).
- `from .. import query as Q` (:60): ALERT, DEPLETE_Z, SET_SOURCES, SPECIFIC_MIN_CPM, NotFound, Out, resolve_gene,
  resolve_drug, resolve_line, and the private helpers _capped, _alert, _artifacts, _pair_relation, _f, _int, _num, _z,
  _q, _cos, _fold, _text, _wells, _TAG, _salt_alert, _parse_dose_plates, _not_in_space, _is_direction_source,
  _arm_names, _module_arm, _direction, _dir_reading, _chembl_release. surfaces.py should depend on public names only;
  the lookups package must keep those names stable or export public ones in the same round.
- `from ..relations import REPRO_FDR` (:62).
- Who imports dossier.py today: only tahoemap/review/runner.py:97 (`from . import dossier as D`),
  tahoemap/review/tools.py:701-706 (tahoe_lookup -> `dossier.summary`) and tests/test_review.py:93. No other suite
  module imports it, so the move to surfaces.py breaks nothing outside the deleted package; the surfaces tests must
  cover build() and summary() output.

## Files dossier.py reads (a change of name, column or shape needs surfaces.py in the same round)

- tables/: drug_effects, drug_line_top, drugs, lines, genes, line_effects, drugdoses (parquet) and info.json.
- embed/: genes, gene_unit and the two half arrays, drug_vectors, drugs, line_response_vectors, components, info.
- relations/gene_relations.parquet; graph/nodes.parquet, graph/modules.parquet, graph/module_pooled_z.npy.
- validation/: module_labels.csv, module_enrichment.csv, novel_members (label and novelty columns: xref, A2).
- reference/: annotations, gene_sets, string_pairs, sources.json (xref; shown only after the numbers, A2).
- atlas arrays: DD_A, DD_Az, DD_beta, DD_lfc, DD_z, DD_qup, DD_qdn, line_cpm, expr_mask (memory maps; never a whole D x
  G float64 array, and no whole-array float32 copy of U either, item on dossier.py:1157-1159).
- direction outputs through direction_view (to become comparisons_view and the D2 xref table).

## Outputs that vanish with D3, and their readers

- OUT/review/**: queue.parquet, ledger.jsonl, history/, reviews/, notes/, connections.parquet, findings.parquet, cache/,
  dry_run/, keys_state.json, review.log, .run.lock, .stop.
- Readers that must change in the same round: tahoemap/vault.py:145 (module-top import of review.verify: deleting the
  package breaks `import tahoemap.vault`), vault.py:101-118 and :782-961 (literature footer, review_fingerprint,
  connections_stale, pick_verdict, review_rank, review_connections); tahoemap/html_map.py:264-275, 1451-1487, 1537,
  4032-4077 (lit badges, V.review_fingerprint, V.review_connections); tahoemap/cli.py:10-11, 49 (EXTRA_COMMANDS
  'review'), 150-187 (review options), 336-341 and 850-853 (`from .review import runner`, review_fingerprint);
  tahoemap/export.py:13-14, 76-79 (REVIEW_SKIP_FILES), 131, 225-262, 407; tahoemap/explorer.py:347-348 (INVENTORY
  'review/**').
- tahoemap/vault_seed/ (deleted by D3) readers: vault.py:9, 165 (SEED_DIR), 2237, 2334-2335, 5310, 5537.
- Tests: tests/test_review.py (whole file), tests/test_windows.py:76 (`from tahoemap.review import fake, keys, runner,
  tools`), the review parts of tests/test_export.py.
- The duplicate command (cli EXTRA_COMMANDS) is not in the D3 list and stays as a generic copy; only its wording about
  review work changes.

## The data JSON files (off by default, --with-suite-lists, xref layer only: brief 3.6)

- control_sets.json format: {_about, sets {NAME: {note, genes}} (19 sets), opposite_pairs [{a, b, note}],
  line_controls_about, line_controls [{name, lines, drugs, expect, note, source}] (5 controls)}.
- drug_classes.json format: {_about, classes {NAME: {label, plural, effect, poison, targets, verb, why, source}} (16),
  action_direction {_about, source, up [...], down [...]}, mechanism_rules [{class, genes_any, actions, source, ...}]
  (20), atc_rules [{prefix, classes, source}] (16), molecule_classes {_about, KEY: {classes, source}}, not_members
  {_about, _source, TRANSLATION_ELONGATION {molecule: reason}}, tahoe_moa_classes {_about, _source, label: [classes]},
  linked_targets [{chembl, tahoe, why, source}]}.
- control_sets.json readers: validate.py:6, 14, 43, 156 (CONTROL_JSON), 272, 1775-1797, 1927, 2512, 2540, 2705-2768,
  2936, 3004, 3097; direction.py:2507; explorer.py:328, 1356, 1971, 2162, 2839, 2860; vault.py:4015, 4057, 4169.
- drug_classes.json readers: mechanisms.py:40 (DATA); common.py:60 (FLAG_TEXT, TL_DD); direction.py:5144, 5155;
  embed.py:144; explorer.py:2428, 2437; query.py:3273; reference.py:49; tables.py:52, 505, 979, 1161, 2337, 2624;
  validate.py:34, 848, 880, 963, 974, 994.
- Outputs built from them that later packages read: validation/control_sets.csv, validation/line_controls,
  validation/drug_moa.csv, validation/module_labels.csv (label_source 'control set' / 'drug class'), drugs.parquet class
  and annotation columns, the translation-inhibitor flag tokens in tables, direction controls and trap-class signs,
  explorer val.js. With the lists off each must still be written (empty or without the compiled rows) so that no reader
  fails; the contract area owns those tests.

## Docs

- The explorer's docs.js bundles every docs/*.md as {path: text} (docs/explorer-data.md:230-231): deleting
  docs/review.md and the review half of docs/DESIGN-review-and-physics.md, and replacing docs/direction.md by a
  comparisons doc, changes the explorer web volume and its Documents page; the explorer tests that list the bundled
  paths must change in the same round.
- README.md:403-410 (package and docs rows), docs/quick-start.md (test list, review section) and docs/DESIGN.md:555-557
  (CLI command list) must change in the round that deletes tahoemap/review.
- The Windows file-in-use lesson in docs/review.md:517-557 (close memory maps before a rename) moves to the harness docs
  before the file is deleted.
