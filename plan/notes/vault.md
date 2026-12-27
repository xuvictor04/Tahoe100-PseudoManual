# Notes: package vault (round 6 build)

Worktree: /tmp/claude-0/s/755430931814/scratchpad/wt/vault (branch obj/vault, from finalized cd32a368)
Work folder: /tmp/claude-0/s/755430931814/scratchpad/work/vault

## Progress log
- 2026-12-27 04:20 UTC: build started; worktree created; reading brief and plan/spec/read/vault.md.

## Items done

## Decisions

## Left

## Commands that pass (with counts)
- 05:40: spec read (brief, reading file, contract 1-9, surfaces.py, parts, compare_outputs text/canvas/json rules).
  Dev fixture: copy of amend-r5 invariance base (to xref) in W/dev/out (G 1222, D 283, L 18, P 7, 33 modules).
  Measured: surfaces.gene_sections 0.68 s/gene, CV.dossier_section 0.14 s/gene (reads whole files per call).

## Design decisions (so far)
- Rewrite tahoemap/vault.py from scratch (converted stage, VERSION 10). Gene notes built per row-group block of
  tables/gene_dd_parts.json (256 cols) with own block readers (gene_dd, line_effects, drug_line_top, relations by
  key_range; xref gene_pairs once for the shown partner pairs; flags by an index of dense masks / record keys), the
  same columns as the surface parts. Drug and line notes through surfaces.drug_sections / line_sections.
- Comparisons C per gene through CV.dossier_section (R18); slow at scale -> request to comparisons for a block API.
- Titles: gene = symbol else 'col <col>' (tables label 'token <id>' is built from token_id, which variant P permutes);
  uniqueness over the whole vault (links resolve by title); clash keys only in stage info (label-free).
- Alphabetical indexes (Genes A-Z, Drugs, Cell lines) declared with certified_by (the by-col index / paths json):
  same rows in label order; test_vault checks the row multisets.
- Plate grid cells show 'dd <dd>' (label-free) instead of names cut to 10 characters (cut labels cannot be mapped).
- review_fingerprint / review_connections / verdict_label kept as DEPRECATED (neutral: None / [] ) for legacy
  html_map until map lands (round 7).
- Requests planned: harness (placeholder mapping by every label field + key suffix; token_id in md; tie-group rows as
  multiset), contract (numeric_clean leaves out xref-marked spans of text files), comparisons (block API).
- 05:20 code in place (commits 29cc84dc, cba0b9a4, 11a3246f): vault.py rewritten, schema part, test_vault (23
  checks), retire file (11 entries), requests vault--1 (harness), --2 (contract numeric_clean xref spans), --3
  (comparisons: Flags: lines, dossier_sections block API), --4 (surfaces-base review_remainder_imports), vault--final;
  docs--2 applied. Dev fixture: vault 6 min (1,378 notes, 52 MB); test_vault 19 PASS 1 SKIP before the 2 fixes.
- 05:21 run_tests --seed 0 started in background: W/rt, log W/logs/run_tests1.log (restart if the container is lost).
- 05:22 numpy row-set rewrite of the gene notes (6d323049; text identical to the pandas version on 703 notes, only
  the empty partner table now has its b_symbol header): 0.06 s per note without C; C (CV.dossier_section) 0.15 s.
  need() with measured sizes (28afa217): fixture need 52.17 MB vs 52.01 MB written; REAL 0.69 GB, 2.43 GB disk.
  Static: imports_resolve needed neutral DEPRECATED names for the retired legacy blocks (f46421fe); xref_uses PASS.
  deprecated_unused FAIL 10 = pre-existing (cli EFFECTS_VERSION etc., core).
- run_tests (W/rt) pipeline FAIL = explorer stage (tables--1, pre-existing), test_export::explorer_command_line
  (pre-existing); test_contract output checks running.
- 05:22 test_invariance --to vault --variants R started (W/inv, log W/logs/inv_R.log, --keep).
- 05:25 (0c130e22) drug notes: active-dose rule line (VAULT-125), xref block of the published list scores per dose
  (VAULT-126); Home: note kinds from the FileSpecs; How to read: value definitions from the schema, suite class names
  with the option (VAULT-172); manifest path entity drug (label * excluded in every relabel variant).
  Started in background (restart from these lines if the container is lost):
  test_invariance --to vault all 10 variants: W/inv, log W/logs/inv_all.log (--keep);
  test_inert --to vault 7 modes: W/inert, log W/logs/inert_all.log; run_tests (W/rt) still in test_contract output.
- 05:28 (e8609411) tie-group notes symmetric over members (frontmatter of the group; G1 left out, the member table
  holds the token columns; X1-X3 rows of every member with gene_key_tie_group). Invariance and inert restarted at
  05:28 on e8609411 (W/inv, W/inert; logs inv_all.log, inert_all.log).
- 05:52 (f7aa0271) columns with a flag role in their FileSpec are headed 'Flags <name>' (n_sig_dd_flagged,
  n_lines_expressing, expressed, lines_shared, lines_jaccard, lineage_p, in_growth_analysis, n_dd_*_flag ...), so inert
  modes cut them like the Flags column. Manifest FileSpec declares `files` (schema_complete). Vault stage alone on the
  dev fixture: peak RSS 0.464 GB (need 0.366 GB at fixture dims; rule 1.10 x need + 0.10 = 0.50 GB), 8.3 min loaded.
  Invariance + inert restarted 05:52 on f7aa0271 (frozen: no vault.py change while they run). LESSON: a code change
  while a base runs invalidates the comparison (vault is imported when its stage starts).
- run_tests (W/rt, started 05:03 on 11a3246f): test_contract output FAILs: xref_uses + imports_resolve (fixed since),
  numeric_clean 1 (X5 moa_texts 'activated' in an Xref cell: vault--2), schema_complete (manifest files: fixed; the
  rest explorer.tmp: tables--1), lists_off_on x2 (explorer: tables--1).
- 06:14 test_vault on the dev fixture (f7aa0271): 20 PASS, 2 FAIL (test-side, fixed in d375dfa5: suite count included
  How to read; XrefUse lacked xref/info.json), 1 SKIP (genotype part). Started test_scale --stages vault --genes 6122
  (mid width; W/scale6k, log W/logs/scale6k.log, --keep): the 62,713 run is bounded by C (vault--3) and the shared lock.
- 06:50 first results (f7aa0271): invariance R FAIL (DIFF 1309: vault Genes 1214, Drugs 94 - xref flags (stage xref,
  e.g. dd_gene_cc_share_le_lfc_left_ge from published lists matched by symbol) in Flags columns differ in R; line
  notes MISSING (vault--1 a); 1 gene note MISSING (title of a ';'-joined symbol run, see below)). Inert blank FAIL
  (DIFF 1330): compare_outputs splits md cells at every '|' (link aliases '\|' misalign the Flags column, so the cut
  fails); stage info bytes_total follows the flag text. Runs stopped; fixes: no '|' in cells ('&#124;'; links as
  'key [[target]]'), cross-reference flags on 'Cross-reference flags' lines (flag and xref marks), frontmatter
  xref_flags, bytes_total left out of the stage info.
- 06:49 (61275146) fixes in; invariance (W/inv), inert (W/inert, --keep) and run_tests (W/rt, log run_tests2.log)
  restarted on 61275146. test_scale --genes 6122 (W/scale6k) still running its inputs (graph at 06:47); its vault stage
  will run on 61275146. Simulated compare_text on a new gene note: inert SAME, R SAME + XREF_LABEL.
- 07:40 invariance R (61275146): DIFF 0, XREF_LABEL 1478, CERTIFIED 31, EXCLUDED_LABEL 17, MISSING_BASE 19 /
  MISSING_VARIANT 19 = the 18 line notes (title cell_name) + 1 gene note titled with a ';'-joined symbol run: all
  request-caused (vault--1 a). CV.dossier_section at G 6,128: 1.03 s per gene (0.15 at 1,222): vault--3 b essential.
- 07:50 inert blank PASS (DIFF 0, EXCLUDED_FLAG 462 changed 227). Waiting: invariance N.. (25 min each), inert
  random:1.., scale6k vault (2,462 of ~6,000 notes at 07:50), run_tests2 in test_contract output.
- 08:10 invariance N: DIFF 1 (vault/Modules/M28.canvas: node of a ';'-joined symbol run mapped in another part
  order; canvas compare lacks norm_runs: vault--1 (d) added), RULE 1415, MISSING 19 + 19 (vault--1 a). Inert random:1
  PASS (DIFF 0, flag units changed 318).
- 08:40 invariance K (61275146): DIFF 19 = 18 line notes (file names by cell_name paired wrongly in K: vault--1 a) +
  M28.canvas (vault--1 d); MISSING 1 + 1 (';' symbol titles). Inert extreme PASS (DIFF 0, changed 241).
  Line note frontmatter printed a repeated depmap_id column as a Series (surfaces._lines repeats the label column):
  fixed (88755e1c). Runs restarted 08:41 on 88755e1c: invariance P,D,S,X,chunks:min,chunks:7,K:options (log
  inv_rest.log; R, N, K reports of 61275146 kept in W/inv/*_61275146), inert min_cells + 3 option modes (log
  inert_rest.log). Request vault--5 (surfaces.run_id hashes exclude_plates labels: K:options run_id).
- 08:50 test_scale --stages vault --genes 6122 (on 61275146): generator PASS; vault FAIL memory: peak 1.044 GB vs
  need 0.389 (rule 0.528); disk 0.230 GB vs 0.235 PASS; 95.1 min; d5 LEGACY (validate legacy). Cause: one
  CV.dossier_section call holds 0.21 GB (G 1,222) / 0.57 GB (G 6,128) above the import (whole-table reads of
  level_pairs and the test tables). need() now models it from the comparisons row counts (f..: 0.15 GB + 300 B per
  level_pairs row + 150 B per test row; 0.02 GB once comparisons_view has dossier_sections): fixture 0.567 GB (peak
  0.464), G 6,128 0.949 GB (peak 1.044 <= 1.144), REAL 9.0 GB (honest until vault--3 b).
- 09:03 run_tests --seed 0 (W/rt, 61275146): 302 PASS, 10 FAIL, 212 SKIP, 12 LEGACY, 3 RETIRED. FAILs: pipeline,
  schema_complete, lists_off_on x2, test_comparisons::legacy_without_direction x2 (explorer stage: tables--1, open);
  test_export::explorer_command_line (pre-existing); deprecated_unused (pre-existing: cli/core names);
  numeric_clean (vault--2); review_remainder_imports (vault--4); test_docs::generated_current (generated README
  blocks: the land step's `test_docs.py --regenerate`, docs-owned). test_vault 22 PASS, 1 SKIP (genotype part).
  The 12 retired vault blocks are SKIP "pipeline failed" (explorer, tables--1); test_harness::retire_entries PASS
  (75 entries, 0 problems).
- 09:30 invariance P (88755e1c): DIFF 1214 (1213 gene notes + Genes by col 1): every differing line checked: 1,211
  frontmatter token_id lines and 2,424 table rows differ only by the token id (mapped back they are equal: vault--1
  b); 12 rows of tie-group members (member table, index rows: vault--1 c, extended to index rows). No other DIFF.
- 09:46 invariance D PASS (OPTION 35); inert min_cells PASS (OPTION 4).
- 10:06 invariance S PASS (SAME 4263, DIFF 0).
- 10:26 invariance X PASS; inert blank:options PASS (DIFF 0, changed 247).
- 10:46 invariance chunks:min PASS; inert random:1:options PASS (changed 340).
- 11:06 invariance chunks:7 PASS; inert extreme:options PASS; test_inert rest: 4 PASS (with blank, random:1, extreme of 61275146: 7 of 7 PASS). Waiting: K:options.
- 11:08 invariance R,N,K rerun on the head (W/inv2, log inv_rnk.log) beside K:options (W/inv).
- 11:38 invariance K:options FAIL request-caused: DIFF 20 = run_id (vault--5) + 18 line notes (vault--1 a) + M28.canvas (vault--1 d); depmap_id frontmatter now a plain value. test_invariance rest: 5 PASS, 2 FAIL (P, K:options: request-caused).
- 12:00 test_vault on the head output (W/inv2/inv/base): 22 PASS, 1 SKIP; new check frontmatter_values PASS on head, FAIL on 61275146 output (negative control).
- 12:07 invariance R and N on the head: same counts as on 61275146 (R DIFF 0; N DIFF 1 M28.canvas). K running.
- 12:18 invariance K on the head: same counts (DIFF 19 = 18 line notes + M28.canvas). Final static run next.
- 12:20 static on the head: PASS 20, FAIL 1 (deprecated_unused, pre-existing), LEGACY 9. Delivery complete; head b89ce2ad.

## Independent review
- 12:25 UTC: review started (head b89ce2ad). Scratch: /tmp/claude-0/s/755430931814/scratchpad/review/vault/
- 12:30 findings so far (to be confirmed): (1) G6 single cells show pooled_lfc, pooled_z, n_cells_passing without
  their twins pooled_lfc_W0, pooled_z_unscaled, n_cells_passing_unscaled; G5 shows response_sd without response_sd_W0
  (R9/D1); (2) G6 has no Flags column although dd_gene / dl / line_gene flags are set at 3,652 shown-cell keys
  (e.g. dd_gene_plate_scale_mean_gt 1,572 of 3,652 rows); (3) 409 gene notes print "0 of 0 rows: tables not run" for G6
  when tables ran and the token has no stored cell; (4) scale: CV.dossier_section measured +0.229 GB / 0.18 s per call
  at G 1,222 (151k level_pairs) and +0.586 GB / 0.65 s at G 6,128 (964k): ~445 B and 0.58 us per level_pairs row ->
  real 18.4 M rows: ~8.3 GB and ~10.7 s per gene note (~7.8 days); test_scale at 62,713 not run (contract 9.6).
  Verified OK: G3/G4 rows and k of N (40 genes, 1,440 values), predicted z top 5, n_dd_up/down, plate W2/W1 medians
  (672 wells), frontmatter flag counts (59 notes), no banned words outside xref spans, every col in paths.
  Running: vault stage on base copy and on the 6k copy (review/vault/logs), peaks by process-tree RSS.
- 12:35 more: prediction table (VAULT-60 "with flags in a column") has no Flags column: 9,847 of 12,220 shown
  prediction rows carry a (dd, gene) registry id; G6 2,410 of 3,154 shown rows carry ids at (dd,col)/(dd,line)/
  (line,col); P6 (surfaces) 2,264 shown rows, (dd,dd_b) ids incl. tables nb_touching_* not shown. Missing twins also
  best_up/down_unscaled_z of line_effects. Vault stage alone on base copy: peak 0.469 GB (need 0.567), 6.2 min,
  output identical to the builder's (1,414 sha256 equal). R10: vault's own reads skip check_inputs (missing columns
  dropped silently). A title equal to Home / How to read stops the stage; index titles not in the clash check.
- 12:40 inert check of the vault layer (random dense masks, vault rerun): 1,318 files changed in flag text,
  compare_outputs inert vault SAME 1,479 DIFF 0 (no finding). C rows show no flag ids (comparisons test tables have
  no `flags` column; registry cmp_* ids set: resp_test_flagged_dd_share_ge 77,697 ...): added to V-3.
  Draft review: /tmp/claude-0/s/755430931814/scratchpad/review/vault/review.md (V-1..V-6). Waiting: 6k vault run
  (peak), test_vault on the base copy.
- 12:48 test_vault on the base copy: 23 PASS, 1 SKIP (genotype). V-3 extended: module member lists (423 of 675 rows
  with a gene id) and module pooled z lists (all 24,500 rows with a dd id) show no Flags. need() at REAL_DIMS:
  8.94 GB (comparisons 8.35), disk 2.43 GB. X2 frame 36 B/row at G 6,128 (need counts 100 B: fine).
- 12:46 review draft renumbered by severity: V-1 blocker twins G5/G6; V-2 blocker flag ids not shown (G6, predicted
  z, member and pooled z lists; P6 surfaces, C rows comparisons); V-3 major scale (comparisons per note, ~8.3 GB and
  ~10.7 s per gene note at real width; test_scale 62,713 not run); V-4 minor "tables not run" x409; V-5 minor R10;
  V-6 minor Home/How-to/index titles. G8 partner lists (80) and X2 rows (942) recomputed: 0 differences.
  Waiting for the 6k vault run (2,115 of 6,128 gene notes at 12:45).
- 12:58 6k vault run at 3,558 of ~6,300 notes (peak so far ~0.95 GB RSS); no new finding.
- 13:06 6k vault run at 4,329 notes; RSS ~0.95 GB.
- 13:13 6k vault run at 5,039 notes.
- 13:19 6k vault run at 5,569 notes.
- 13:30 review complete. 6k vault rerun: 63.6 min, peak 1.090 GB vs need 0.949 (PASS), disk 0.2303 vs 0.2346 GB.
  Final findings (full text below; file review/vault/review.md):

    # Independent review: package `vault` (round 6)
    
    Head reviewed: `obj/vault` b89ce2ad (worktree `wt/vault`). Inputs read: plan/brief.md, plan/spec/read/vault.md
    (70-surfaces 0-3, 8-12 and the item entries), contract sections 1, 8, 9, the delivery plan/deliveries/vault.md and the
    diff `finalized...obj/vault`. Every run below used `TAHOEMAP_TEST_MEMORY_GB=6`, `--memory-gb 6`,
    `TAHOEMAP_TEST_CHUNKS=min`, from the worktree root. Scratch: `review/vault/` (tools/, logs/).
    
    Re-run and recomputed (no finding):
    - Vault stage alone on a copy of the builder's head output (`W/inv2/inv/base`, G 1,222, D 283): exit 0, 6.2 min,
      peak process-tree RSS 0.469 GB against need 0.567 GB (rule 1.10 x need + 0.10 = 0.72: PASS; need <= 3 x peak +
      0.5: PASS); the 1,414 files are byte-identical to the builder's (sha256 of every manifest entry; run_id equal).
    - Vault stage alone on a copy of the builder's G 6,128 scale output (`W/scale6k`, head b89ce2ad): exit 0, 63.6
      min, peak 1.090 GB against need 0.949 GB (rule 1.144: PASS, margin 0.054 GB; need <= 3 x peak + 0.5: PASS); vault/
      230,313,121 B against disk need 234,565,680 B (within 10 % + 1 MB); `tmp:vault.old` = the old folder's bytes. At
      G 1,222: 52,711,699 B against 52,174,140 B. need() is honest at both sizes; at REAL_DIMS it gives 8.94 GB, 8.35 GB
      of it the comparisons term (V-3).
    - Own recomputation (`tools/recompute.py`; partner lists and X2 rows by a second script): 40 random gene notes: G3 /
      G4 row order (z, then dd), dd and z of every
      shown row and the `k of N` line (1,440 values, 0 differences); the 5 top predicted z per note (float64 dot of the
      stored vectors, ties by dd); frontmatter n_dd_up / n_dd_down from `call`; the W2 / W1 medians of all 672 wells of
      the 7 plate notes (0 differences); frontmatter `flags` + `xref_flags` of 59 random notes against my own count over
      every registry flag file with a gene axis (0 differences); every col 0..G-1 in `.tahoemap-paths.json`; G8 partner
      lists of 40 notes (80 lists: first 12 by rank, then col_b,
      per sign of cos) and their 942 X2 rows (pair keys and distance_bp of gene_pairs): 0 differences.
    - `tests/test_vault.py` on the base copy: 23 PASS, 1 SKIP (genotype_units_block: validate-genotype not landed).
    - A3 for the vault layer: every dense flag mask of a copy of the base replaced by random bits (p 0.3, seed 11) and
      the keys of the record-only flag file randomised (`tools/randflags.py`), the vault stage rerun: 1,318 files
      differ in their flag text; `compare_outputs --mode inert --stages vault`: SAME 1,479, DIFF 0.
    - No `BANNED_WORDS` hit in any note outside cross-reference rows (2 ChEMBL texts in Xref rows: request vault--2); no
      absolute path or clock time in any note; no model name in the owned files; lines <= 120.
    
    ## V-1 - blocker - twins not shown in G5 and G6 (D1, R9)
    
    - File: `tahoemap/vault.py:1331-1336` (`G5_COLS`, `G6_COLS`), used at `:1565` and `:1567`.
    - Rule: D1 (every corrected value with its uncorrected twin, "beside each corrected one"), R9 (twin in the next
      column), VAULT-107. Blocker: a corrected value is shown on this surface without its twin (user decision D1).
    - Problem: the FileSpecs declare these twins (role `twin`) and the files hold them, but the notes print the corrected
      value alone:
      - G6 (`tables/drug_line_top.parquet`): `pooled_lfc` without `pooled_lfc_W0`, `pooled_z` without
        `pooled_z_unscaled`, `n_cells_passing` without `n_cells_passing_unscaled`;
      - G5 (`tables/line_effects.parquet`): `response_sd` without `response_sd_W0`; `best_up_z` / `best_down_z` are shown
        with `_z_unscaled` but not with the declared twins `best_up_unscaled_z` / `best_down_unscaled_z` (the best over the
        uncorrected values; their `_dd` and `_n_tied` columns neither).
      `test_vault::twins` checks only the G3 header of 100 notes, so it passes.
    - Check: header of G6 in `Genes/G01/SYNTH0777.md`: `| direction | rank | rank_n_tied | dd | drug | dose | line |
      cell_name | lfc | lfc_W0 | z | z_unscaled | pooled_lfc | pooled_z | n_cells_passing | n_tied_beyond |`; header of
      G5 in `Genes/G00/ACER2.md` ends `... | response_sd | response_sd_n | Flags |`. Twin roles listed with
      `schema.spec(rel).columns` (role == "twin").
    - Fix: add `pooled_lfc_W0` after `pooled_lfc`, `pooled_z_unscaled` after `pooled_z`, `n_cells_passing_unscaled` after
      `n_cells_passing` to G6_COLS; `response_sd_W0` after `response_sd` and `best_up_unscaled_dd`,
      `best_up_unscaled_n_tied`, `best_up_unscaled_z` (and the down set) after the best_up / best_down block to G5_COLS.
      Make `test_vault::twins` generic: for every section of a gene note whose source FileSpec has a column of role twin
      whose `twin_of` is a shown column, the twin must be in the header after it (all notes, not 100).
    
    ## V-2 - blocker - flag ids not shown on rows that carry them
    
    - File: `tahoemap/vault.py:1816-1819` (G6 built with no `flags`), `:2000-2005` (prediction table `flags=False`);
      `tahoemap/surfaces.py:1768-1789` (`_p6`, owner surfaces-base, used by the drug notes) has no `_flag_column`.
    - Rule: brief 1 ("DO NOT HIDE INFO"; "If there is a reason to doubt, do not remove, rather alert"), R5 (ids in a
      `Flags` column of the row), VAULT-60 ("One prediction list per sign by predicted z with flags in a column").
    - Problem: the rows are shown but the registry ids set at their keys are not, so the alert next to the value is lost
      (the ids appear only in other sections for the same keys, or nowhere in the note). Blocker for the vault-owned
      sections (G6, predicted z, member lists, pooled z lists); the P6 and C parts are requests to surfaces-base and
      comparisons.
    - Check (fixture base, my own lookups in the dense masks):
      - G6: 2,410 of the 3,154 shown single-cell rows (first 12 per token) have an id at (dd, col), (dd, line) or
        (line, col): e.g. `dd_gene_plate_scale_mean_gt`, `dl_sel_z_ge_and_n_genes_ge`, `line_cpm_lt_frac_pooled_cpm`,
        `line_no_reads`, `dd_gene_position_donors_lt_min`;
      - predicted z: 9,847 of 12,220 shown rows (5 per direction per note) have a (dd, gene) id;
      - P6 (drug notes, first 8 per dose): 2,264 rows; (dd, dd_b) ids set on them: `dd_pair_same_tahoe_moa_fine` 633,
        `dd_pair_shared_tahoe_target` 163, and the numeric tables flags `nb_touching_resembles` 15,
        `nb_touching_partner_doses_below` 13, `nb_touching_no_higher_dose_lower_below` 9, two more;
      - module member lists (module notes `vault.py:1043-1052`, G9 `:2033-2041`): 423 of the 675 shown member rows
        have a gene-level id (e.g. `gene_calls_only_at_flagged_dd`, `gene_pooled_cpm_lt_min`); module pooled z lists
        (module notes, G10, through `surfaces._pooled_z_sections`, no level): all 24,500 shown rows have a dd-level id;
      - comparisons (C) rows of every gene, drug-dose and line note: `comparisons_view.row_text` appends the texts of a
        `flags` column, which the converted test tables do not have (`set_tests_response`, `set_tests_baseline`,
        `level_pairs` hold no flags column), so no C row shows its ids, while the registry holds e.g.
        `resp_test_flagged_dd_share_ge` 77,697, `resp_test_linewide_share_ge` 77,585, `resp_test_rise_share_between`
        33,280, `level_pair_n_lt` 6,292, `base_test_target_low_share_gt` 1,635 set positions on the fixture.
    - Fix: member lists: `ctx.flags.column(sec, ("col",))`; pooled z lists: `ctx.flags.column(s, ("dd",))` on each
      section returned by `_pooled_z_sections` (module and G10). G6: read the rows with their keys and pass
      `flags=FlagIndex.with_ids(rows, ("dd", "col"))` merged with the ids at ("dd", "line") and
      ("line", "col") (one lookup per block, like gene_dd); predicted z: `flags=` the ids at
      ("dd", "col") of the shown dd (the gene_dd block already holds them: `gd["flag_ids"]` by dd); the xref ids go to
      the `Cross-reference flags:` line as elsewhere. P6: request to surfaces-base: `_flag_column(sec, out, ("dd",
      "other_dd"))` with the pair level ("dd", "dd_b") (both orientations). Test: `test_vault::flag_text` extended: for
      every shown row of G3, G4, G5, G6, G8, predicted z, P4-P7, the `Flags` cell (plus the row's `Cross-reference
      flags` entry) equals the set of registry ids at the row's keys. C rows: extend request vault--3 (a) to comparisons:
      each shown row gets a `Flags:` line with the registry ids at its test key (levels cmp_resp_test, cmp_base_test,
      cmp_level_pair, (cset, dd)), read with `flags.read_set`, not from a `flags` column.
    
    ## V-3 - major - scale: the stage cannot run at real size (comparisons section per gene note)
    
    - File: `tahoemap/vault.py:1589-1607` (`GeneNotes._comparisons` falls back to one `CV.dossier_section` call per
      note through `surfaces._c`, line 1875), `:2393-2421` (`_comparisons_hold`), `:2424` (`need`).
    - Rule: contract 9 item 6 (test_scale at `--genes 62713`, peak <= 1.10 x need + 0.10 GB); spec 3.5 (peak 0.41 GB at
      REAL_DIMS, comparisons rows of one entity 0.02 GB); brief section 2 (real size).
    - Problem: `comparisons_view.dossier_section(out, "gene", col)` reads the whole `cset, target` columns of both test
      tables and scans `level_pairs.parquet` whole (filter on col_y) for every gene note. Memory and time grow with the
      file sizes, so at real width one gene note costs about 8 GB and 10 s: the stage needs ~9 GB (need() at REAL_DIMS:
      8.94 GB; the delivery: 9.02 GB)
      and about 7-8 days for 62,713 notes. The delivery marks test_scale at 62,713 "DEFERRED"; acceptance item 6 is not
      met.
    - Check (`tools/cvprobe.py`, 8 calls each, fresh process):
      G 1,222 (level_pairs 150,968 rows, test rows 168,898): +0.229 GB over the import, 0.18 s per call;
      G 6,128 (963,946 / 934,786 rows): +0.586 GB, 0.65 s per call.
      Slope: ~440 B and ~0.58 us per level_pairs row (with its ~0.97 test rows). At 18.4 M level_pairs rows (REAL):
      ~8.3 GB and ~10.7 s per gene note -> 62,713 notes x 10.7 s = ~187 h, plus the line and drug-dose sections.
      My rerun of the whole stage at G 6,128: 63.6 min, peak 1.090 GB (the builder's: 95.1 min, 1.044 GB, loaded machine).
    - Fix: (1) comparisons applies request vault--3 (b) before vault lands or in the round-6 amendment step:
      `comparisons_view.dossier_sections(out, entity, keys, n)` that reads each comparisons file once per call (level_pairs
      by `common.read_rows(..., key_range=(c0, c1))` on col_x plus one pass for col_y over the block; the target columns of
      the test tables once per run, kept as a key -> cset index), returning `{key: lines}` identical to `dossier_section`
      (test: equal text for every key of the fixture). vault already uses it when present (`_comparisons`). (2) Then run
      `tests/test_scale.py --stages vault --genes 62713 --zero-read-tokens 200 --low-read-tokens 200` with
      `TAHOEMAP_TEST_CHUNKS=min` and record peak, need, disk and time in the delivery; until that run passes, the delivery
      lists contract 9 item 6 as FAIL (not DEFERRED) and the land step does not count the package accepted. (3) The
      per-note fallback should stay only for an output whose comparisons_view lacks `dossier_sections`, with need() as now.
    
    ## V-4 - minor - "0 of 0 rows: tables not run" printed when tables ran
    
    - File: `tahoemap/vault.py:1821-1823` (and the same pattern at `:1784-1787`, `:1802-1803`, `:1868-1869`).
    - Rule: R10 (`0 of 0 rows: <stage> not run` only for an absent input); A5 (numbers and their definitions only: a
      false statement about the run).
    - Problem: when the block holds no row of the token (`dt.get(c)` is None) the note says the stage did not run.
      drug_line_top stores rows for 813 of 1,222 tokens, so 409 gene notes state "tables not run" in a run where tables
      ran (G6). The same applies to G3/G4, G5 and G8 for a token without rows.
    - Check: `grep -rh "^0 of 0 rows: " vault | sort | uniq -c` -> 409 x `0 of 0 rows: tables not run`, all under
      `## Single (drug-dose, line) cells ...`; `tables/drug_line_top.parquet` has 3,652 rows over 813 cols, 0 of col 932
      (`Genes/G00/ACER2.md`).
    - Fix: print "not run" only when the file is absent (`self.have[rel]` empty); otherwise `0 of 0 rows (all: <rel>)`
      via `common.k_of_n(0, 0, rel)`; test: a note of a token without drug_line_top rows shows `0 of 0` with the path.
    
    ## V-5 - minor - R10 not applied to the vault's own reads
    
    - File: `tahoemap/vault.py:1527-1537` (`GeneNotes._rows` keeps only the columns the file has), `:1353-1354`,
      `:823`, `:1217`, `:1513` (`common.read_json`, which returns None for an unreadable file).
    - Rule: R10 (a missing required column stops with `<rel> has no column <c>: <stage> version <v>; rerun <stage>`; JSON
      inputs through `surfaces.read_json_strict`).
    - Problem: on an output whose tables / relations predate a column (for example a tables run without `lfc_W0`), the
      column silently disappears from the notes (a twin or a value vanishes without a line), or a later `gd["z"]` raises a
      bare KeyError; an unreadable `tables/info.json` or `gene_dd_parts.json` prints "not recorded" or changes the block
      ranges without an error.
    - Check: code reading; `grep -n check_inputs tahoemap/vault.py` -> no hit (surfaces' own builders call it).
    - Fix: call `S.check_inputs(out, rel, need)` once per input in `GeneNotes.__init__` with the required columns of
      each section (gene_dd: col, dd, z, lfc, call and their twins; line_effects: line, n_dd_up, n_dd_down; drug_line_top:
      col, direction, rank, dd, line; relations: col_a, col_b, rank, cos); read JSON inputs with
      `S.read_json_strict`. Test: a copy of the fixture with `lfc_W0` dropped from gene_dd stops with the R10 text.
    
    ## V-6 - minor - a label can stop the stage; index titles outside the clash rule
    
    - File: `tahoemap/vault.py:616-627` (`assign_names`), `:1176-1178` (Home links to the index titles).
    - Rule: A1 (relabelled inputs are analysed alike), 3.4 (every member of a clash gets its key suffix).
    - Problem: a drug, gene symbol or cell name equal to "Home" or "How to read this vault" after casefold raises
      RuntimeError and the stage stops (a label decides whether the stage runs; `test_vault::names` asserts the stop).
      The index notes ("Drugs", "Cell lines", "Plates", "Modules", "Genes by col 1", "Genes A-Z 1", "Drugs by
      annotation", "Cell lines by organ") are not in the clash set, so an entity with such a title makes `[[Drugs]]` etc.
      ambiguous in Obsidian.
    - Check: `test_vault::names` ("a drug titled Home did not stop") and reading `assign_names`.
    - Fix: put the fixed notes (Home, How to read, every index title) in the name set as reserved titles that never take
      a suffix, and give every entity whose title clashes with one of them its key suffix (as for any clash); test: a drug
      labelled "Home" and a line named "Plates" get ` (drug r)` / ` (line l)` and the stage finishes.

## Fix step (review V-1..V-6)
- 13:30 UTC: fix step started on b89ce2ad; review copied to plan/reviews/vault.md (worktree).
- 13:37 (67ba7b68) code fixes in for V-1 (G5/G6 twins; G3/G4 n_lines twin next; glance and predicted z show
  z_unscaled / lfc_W0), V-2 (Flags on G6 at (dd,col),(dd,line),(line,col),(col,dd,line); G8 at (col,gene_b) both
  orientations (was looked up as (col,col_b): no unit matched); predicted z (dd,col); member lists (col)+nodes ids;
  pooled z (dd); glance partners / single cells), V-4 (_Block: empty Rows when the file exists -> 'all 0'), V-5
  (check_columns / read_checked / read_json_strict), V-6 (reserved_titles in assign_names). Fix work folder
  W/fix (out = hard-link copy of W/inv2/inv/base, vault_before = its old vault). Vault stage rerun started 13:36
  (log W/logs/fix_vault1.log). Next: tests (twins generic, row_flags, empty_rows, r10_columns, names).
- 13:55 (3e9d3bc9) test_vault on W/fix/out (67ba7b68 output): 25 PASS, 1 FAIL (twins: xref tables unmapped in the
  test, fixed in the test), 1 SKIP; new checks: row_flags PASS (152,584 rows, 132,706 ids), not_run_lines PASS (409
  empty G6 'all 0'), r10_columns PASS, names PASS. Negative control on the old output W/inv2/inv/base: twins FAIL
  (21,450), row_flags FAIL (8,957: tables without Flags + 3 G8 pair rows), not_run_lines FAIL (818 = 409 x 2 lines).
  Requests: vault--3 extended (C row Flags: lines from the registry at row positions; dossier_sections spec; twins in
  C text), vault--6 (surfaces-base: P6 flags (dd,dd_b); _g8 level col_b -> gene_b), vault--7 (surfaces-base: twins
  of P4/P5/L4/L5/L6/drug row; test_vault::twins_surfaces FAIL until applied). V-3 reproduced with the review's
  cvprobe: G 1,222 +0.247 GB, 0.19 s per dossier_section call. need(REAL) 9.015 GB (8.347 comparisons term).
  B_GENE 44,000 (43,600 mean), B_MODULE 8,000, B_DRUG 50,000, Home 9,000.
- 13:55 acceptance reruns started: W/fix/tools/rerun.py run --workers 3 (vault stage alone on fix/out, the kept
  invariance base + R,N,K (inv/*_61275146), P,D,S,K_options (inv/inv) and inert base, base_options and the 7 mode
  outputs; log W/fix/logs/rerun_run.log, per run W/fix/logs/vault_<name>.log); then rerun.py compare (reports
  W/fix/reports). Upstream stages unchanged by the fix (only vault.py / tests), so the vault stage alone suffices.
- 14:05 reruns: fix_out (final code 3e9d3bc9) 522 s, peak 0.502 GB (need 0.567: rule PASS), vault/ 59,150,259 B vs
  disk need 59,754,140 B (PASS); inv_base 527 s 0.507 GB; inert_base 524 s 0.521 GB (3 workers, load 6-7). Static on
  the head: PASS 20, FAIL 1 (deprecated_unused, pre-existing), LEGACY 9. Final test_vault on W/fix/out started (log
  W/fix/logs/test_vault_final.log). Review answers drafted in plan/reviews/vault.md (placeholders @@...@@ for the
  acceptance numbers); delivery sections 0-3, 7-11 updated (bbd3b96c). Next: test_contract --out W/fix/out; the
  compare step of rerun.py after all vault reruns; fill placeholders; final commit + wip_save.
- 14:25 final test_vault on W/fix/out (head 3e9d3bc9 code): 26 PASS, 1 FAIL (twins_surfaces: request vault--7),
  1 SKIP (genotype); twins 26,846 tables / 49,849 values PASS; row_flags 152,584 rows PASS. Reference implementation
  of dossier_sections (W/fix/tools/cv_blocks.py, appended to vault--3): text equal (175/175 at G 1,222; 16/16 at
  6,128), 0.021-0.023 s per gene, but the single-row-group test tables make memory grow with the file (+0.37 GB at
  6,128): vault--3 asks for row groups <= 250k rows and a target index. test_contract --out W/fix/out started (log
  W/fix/logs/contract_out.log). Reruns: 7 of 19 vault runs done at 14:25.
- 14:27 compare (vault stage, fix code) on the kept outputs: P DIFF 1,214 (token_id lines, vault--1 b; per-file line
  counts identical to the delivered P report: 3,645 lines), D PASS (OPTION 14), S PASS, R DIFF 0 + MISSING 19/19
  (vault--1 a), K:options DIFF 20 (run_id vault--5, 18 line notes vault--1 a, M28.canvas vault--1 d) + MISSING 1/1:
  every count as delivered, no new DIFF. Waiting: N, K, inert modes.
- 14:40 N: DIFF 1 (M28.canvas, vault--1 d) + MISSING 19/19; K: DIFF 19 + MISSING 1/1; inert blank (vault): DIFF 0
  (EXCLUDED_FLAG 2, changed 1) - all as delivered. test_contract --out W/fix/out: PASS 26, FAIL 4, SKIP 1, LEGACY 13;
  FAILs not vault-caused: deprecated_unused (pre-existing), numeric_clean 1 (ChEMBL 'activated' in an X5 Xref cell:
  vault--2), lists_off_on and lists_off_on:with_suite_lists (map / explorer: tables--1). Note: its xref_writes check
  reruns xref on the output and clears the later stamps (W/fix/out vault stamp cleared: rerun vault before reuse).
  Remaining reruns: inert blank:options, random:1 (+options), extreme (+options), min_cells 1 / 100000.
- 14:47 inert blank:options, random:1, random:1:options (vault): DIFF 0 each (EXCLUDED_FLAG 2, changed 1); notes
  differing in bytes from the base: blank 1,362 / random:1 1,369 of 1,378 (flag text only, cut by the marks).
  need(): new hold 'registry record keys the Flags lookups cache' (record positions x 16 B; 96 per token without an
  output): REAL 9.11 GB (fixture 0.567 unchanged). Remaining: extreme (+options), min_cells 1 / 100000.
- 14:58 all 19 vault reruns exit 0 (peaks 0.481-0.546 GB, need 0.567); inert extreme, extreme:options, min_cells 1 /
  100000 (vault): DIFF 0 (min_cells OPTION 3). Found inv/inv/{X, chunks_min, chunks_7, base_options} kept too: vault
  reruns started 14:58 (rerun_run2.log; chunks variants with their TAHOEMAP_TEST_CHUNKS), then compare chunks and
  K:options against inv/inv/base_options, X by schema_complete. Then fill @@ placeholders (review + delivery).
- 15:10 fix step complete. Remaining reruns: chunks:min PASS, chunks:7 PASS, K:options against inv/inv/base_options
  DIFF 20 + MISSING 1/1 (as delivered), X schema_complete LEGACY 1 (validate). Static on the head: PASS 20, FAIL 1
  (pre-existing), LEGACY 9, no_model_names PASS. Review answers (plan/reviews/vault.md) and delivery (7.1 acceptance,
  9 deviations, 10 limits, 11 review responses) filled. Open for others: vault--3 (comparisons: C Flags lines,
  dossier_sections with a measured reference implementation, twins in C text), vault--6 / vault--7 (surfaces-base:
  P6 + _g8 flags; twins of P4/P5/L4-L6/drug row). Contract 9 item 6 FAIL until vault--3 (b) and a machine with 35 GB
  free disk. Run_tests not rerun in full (its vault parts rerun on W/fix/out).

## Land step (2026-12-27)
- 17:54 squash of obj/vault (778f40bd) staged on finalized be4fdca7; bundle removed; py_compile OK.
- static: PASS 21, FAIL 1 (deprecated_unused, pre-existing 10), LEGACY 8; line length / model names OK on changed files.
- test_docs --regenerate: 6 files; generated_current PASS.
- run_tests --seed 0 running in W/land/rt (log rt.log).
- 19:02 run_tests --seed 0: 350 PASS, 11 FAIL, 211 SKIP, 11 LEGACY, 3 RETIRED. FAILs request-caused / pre-existing as
  delivered (pipeline + schema_complete + lists_off_on x2 + legacy_without_direction x2: explorer step D, tables--1;
  explorer_command_line, deprecated_unused pre-existing; numeric_clean vault--2; review_remainder_imports vault--4;
  twins_surfaces vault--7; planted_genotype rule-caused per validate-genotype delivery). test_vault 27 PASS / 1 FAIL.
