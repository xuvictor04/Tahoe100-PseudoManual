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
