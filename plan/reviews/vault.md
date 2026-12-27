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

## Answers of the builder (fix step, contract 8.1 step 6)

Fix commits on `obj/vault` after the review copy (67ba7b68, e7ac18d6, 3e9d3bc9, 39d2c601 and plan commits; each saved
with `wip_save.sh vault`). Every finding was reproduced first on the delivered output (the builder's head output
`W/inv2/inv/base`, G 1,222, D 283; copied to the fix folder `W/fix/out`, the old vault kept as `W/fix/vault_before`),
then fixed in `tahoemap/vault.py`, with a check in `tests/test_vault.py` that FAILs on the delivered output (negative
control) and PASSes on the fixed one, or with a request where the file is another package's. Numbers below:
`TAHOEMAP_TEST_MEMORY_GB=6`, `--memory-gb 6`, `TAHOEMAP_TEST_CHUNKS=min` (the variants' own environment where a
variant sets one), from the worktree root.

### V-1 - fixed (vault sections); request vault--7 for the surfaces sections of drug and line notes
- Reproduced: G6 header of `Genes/G01/SYNTH0777.md` ends `| pooled_lfc | pooled_z | n_cells_passing | n_tied_beyond
  |`; G5 header of `Genes/G00/ACER2.md` ends `| response_sd | response_sd_n | Flags |` with no `best_*_unscaled_*`.
  The generic check below finds 21,449 (value, missing twin) cases on the delivered output, among them also the At a
  glance rows (z without z_unscaled, lfc without lfc_W0), G3 / G4 `n_lines_up` with `n_lines_with_value` between it
  and `n_lines_up_unscaled`, and the predicted z rows (z without z_unscaled).
- Fix (`G34_COLS`, `G5_COLS`, `G6_COLS`, `X3_COLS`, `_glance`, `_prediction`, `LINK_COLS`): G6 shows `pooled_lfc_W0`,
  `pooled_z_unscaled`, `n_cells_passing_unscaled` after their values; G5 shows `n_dd_up_unscaled` and
  `n_dd_down_unscaled` next to their values, `best_up_unscaled_dd`, `best_up_unscaled_n_tied`, `best_up_unscaled_z`
  after the best_up block (the same for down; the dd cells link to the dose heading) and `response_sd_W0` after
  `response_sd`; G3 / G4 put `n_lines_*_unscaled` next to `n_lines_*`; the glance rows show `z_unscaled` and `lfc_W0`
  (single cells: `z_unscaled`); the predicted z rows show `z_unscaled` after `z`; X3 puts each `_W0` column next to
  its value. Example (ACER2, line HCT116): `best_up_unscaled_dd` 81, `best_up_unscaled_z` 8.18, hidden before.
- Check: `test_vault::twins` made generic: every table of every gene, tie-group, module and plate note (source files
  by heading, `TABLE_SOURCES`), each shown column with a declared twin (FileSpec `twin_of`, role twin or xref; arrays:
  module_pooled_z / W2 medians) is followed by all its twins (between them only twins, key_ref / tie / label columns
  and the q display companion). Delivered output: FAIL 21,449; fixed output: PASS (26,846 tables, 49,849 shown values
  with declared twins).
- Drug and line notes: their sections come from the surfaces builders (owner surfaces-base) and miss twins too (P4 /
  P5 and L4 / L5 of tables/drug_line_response: `sel_z_unscaled`, `abundance_z_uncorrected`,
  `log2_rel_abundance_uncorrected`, `response_strength_uncorrected`, `response_r_uncorrected`, `n_up_unscaled`,
  `n_down_unscaled`, `rel_log2_unscaled`; L6 `lfc_W0`, `pooled_z_unscaled`; the drug row `max_called_unscaled`,
  `n_doses_active_unscaled`, `lowest_active_dose_index_unscaled`): request `vault--7`, and the new check
  `test_vault::twins_surfaces` (FAIL, 29 (section, value) pairs, until vault--7 is applied). The comparisons lines
  (`T` without `T_unscaled` / `T_uncorrected`, `r` without `r_unadjusted` / `r_resp_uncorrected`): request `vault--3`
  (c).

### V-2 - fixed (vault sections); requests vault--6 (P6, surfaces G8) and vault--3 (a) (C rows)
- Reproduced: on the delivered output G6, predicted z, member lists and pooled z lists have no Flags column, and the
  G8 partner rows never show a gene-pair id: `GeneNotes.block` looked the pairs up at level ("col", "col_b"), while
  the registry level of the gene-pair flags has key columns ("col", "gene_b"), so no unit matched (CASP1 row 11:
  `pair_same_strand_within_bp_cpm_ratio_ge`, `pair_within_bp`; HSPA1A, HSPA1B: `pair_within_bp`; these ids were only
  in the frontmatter `xref_flags`).
- Fix: G6 rows read with their keys and the registry ids at (dd, col), (dd, line), (line, col) and (col, dd, line)
  (`G6_LEVELS`, one `FlagIndex.with_ids` per level per block); G8 rows through `pair_ids` at ("col", "gene_b") in both
  orientations, joined with the stored relations `flag_ids`; predicted z rows: the (dd, col) ids of the gene_dd block
  (a lookup for a drug-dose without a gene_dd row); member lists (module notes and G9): nodes `flag_ids` plus the ids
  at (col); pooled z lists (module notes and G10): the ids at (dd); the glance rows of partners and single cells carry
  their Flags too. Cross-reference ids go to the `Cross-reference flags: row <n>:` line under each table, as
  everywhere (inert modes cut them).
- Check: new `test_vault::row_flags`: in every gene, tie-group and module note, each shown row of the tables of
  `ROW_LEVELS` (G1, G3, G4, G5, G6, G7, predicted z, G8, G9 row and members, G10, glance rows, module notes) shows in
  its Flags cell plus its cross-reference entry exactly the stored `flag_ids` of the row joined with the ids of every
  registry flag at the row's keys (`flags.read_set`, both orientations for pairs); a table of these headings without a
  Flags column is a problem. Delivered output: FAIL (8,957 problems: tables without Flags and the G8 pair rows); fixed
  output: PASS (152,584 rows, 132,706 ids: G3 / G4 43,740, G5 14,580, G6 3,087, glance single cells 1,685, predicted z
  12,150, G8 31,797, members 17,383, pooled z 24,500, module rows 1,225, G1 1,213, G7 1,215, tie members 9).
- P6 (drug notes) and the surfaces `_g8` (dossier, explorer, same ("col", "col_b") mismatch): request `vault--6` to
  surfaces-base. C rows: request `vault--3` (a) extended: a `Flags:` line per row with the registry ids at the row's
  position in its file (axes `cmp_resp_test`, `cmp_base_test`, `cmp_level_pair`), not from a `flags` column.

### V-3 - accepted; request vault--3 (b) to comparisons; contract 9 item 6 is FAIL in the delivery
- Reproduced with the review's `tools/cvprobe.py` on `W/fix/out`: G 1,222 (level_pairs 150,968 rows, tests 168,898):
  +0.247 GB over the import and 0.19 s per `comparisons_view.dossier_section` call (review: +0.229 GB, 0.18 s).
  `need()` at REAL_DIMS: 9.11 GB after the fix step, 8.35 GB of it the comparisons term (`_comparisons_hold`; the fix
  step adds 0.10 GB for the registry record keys the new Flags lookups cache, e.g. record-stored gene-pair flags).
- Root: `comparisons_view.dossier_section` (owner comparisons) reads whole files on every call; the vault cannot
  change that file. The vault side is ready: `GeneNotes._comparisons` calls `comparisons_view.dossier_sections(out,
  "gene", cols, n)` once per row-group block when the module offers it, and `_comparisons_hold` then counts 0.02 GB
  instead of the per-call term.
- Request `vault--3` (b) rewritten with the review's measurements and an exact specification (level_pairs by
  `read_rows(key_range=(c0, c1))` on col_x plus one col_y pass per block; the `cset, target` columns once per run as a
  sorted int32 index; labels and set tables cached per run; text equal to `dossier_section` for every key; at most
  0.02 GB per block) and its TEST (equality over every fixture key; test_scale at 62,713 within 1.10 x need + 0.10).
- Delivery: contract 9 item 6 (`test_scale --stages vault --genes 62713`) is listed as FAIL, not DEFERRED, with two
  causes: the comparisons section (until vault--3 (b) is applied, about 10.7 s and 8.3 GB per gene note at real width)
  and this machine (the test's precheck asks 35 GB free disk; 14 GB free; the 6,128-token run's output was 2.7 GB).
  The vault's own part was measured at G 1,222 (fix rerun: 522 s with two other vault runs beside it, peak 0.502 GB
  against need 0.567 GB) and at G 6,128 by the review.

### V-4 - fixed
- Reproduced: `grep -rh "^0 of 0 rows: " vault | sort | uniq -c` on the delivered output: 409 x `0 of 0 rows: tables
  not run`, all G6 (drug_line_top holds rows of 813 of 1,222 tokens), e.g. `Genes/G00/ACER2.md` (col 932).
- Fix (`GeneNotes._split` returns a `_Block`; `_Block.get`): a token without rows in a file that exists gets the empty
  rows of the file's columns, so G2-G6 and G8 print their header, `all 0` (common.k_of_n) and a note naming the file
  ("N = rows of col 932 in tables/drug_line_top.parquet ..."); `0 of 0 rows: <stage> not run` stays only for an absent
  file (None). G8 then omits the of_n clause (no row holds it).
- Check: new `test_vault::not_run_lines`: every `0 of 0 rows: <stage> not run` line names a stage without a stamp, and
  every token without drug_line_top rows has a G6 section `all 0` naming the file. Delivered output: FAIL (818 = 409
  notes x 2: G6 and its glance); fixed output: PASS (0 such lines; 409 G6 sections `all 0`).

### V-5 - fixed
- Reproduced: `grep -n check_inputs tahoemap/vault.py`: no hit; `GeneNotes._rows`, `Ctx._table`, the plate tables and
  modules kept only the columns a file had; `common.read_json` for tables/info.json, the gene_dd parts file and the
  stage infos of Home.
- Fix: `required_columns` / `check_columns` / `read_checked`: every table the vault reads itself (gene_dd,
  line_effects, drug_line_top, relations through `GENE_INPUTS`; tables/genes, embed/genes, graph/nodes, modules,
  wells, plates, plate_dose_groups) is checked with `surfaces.check_inputs` against the columns the notes show that
  its FileSpec declares (a missing one stops with `<rel> has no column <c>: <stage> version <v>; rerun <stage>`); JSON
  inputs through `surfaces.read_json_strict` / `surfaces._info` (the parts file, tables/info.json, the stage infos of
  Home). The vault's own old manifest in the in-place swap fallback stays `common.read_json` (not an input).
- Check: new `test_vault::r10_columns`: a hard-link copy of the output whose tables/gene_dd.parquet lacks `lfc_W0`
  stops with `tables/gene_dd.parquet has no column lfc_W0: tables version <v>; rerun tables`; an unreadable
  tables/gene_dd_parts.json raises. PASS.

### V-6 - fixed
- Reproduced: `assign_names` raised RuntimeError for a title equal to Home / How to read this vault; index titles were
  not in the name set (`test_vault::names` asserted the stop).
- Fix: `reserved_titles(G)` (Home, How to read this vault, Drugs, Cell lines, Plates, Modules, Drugs by annotation,
  Cell lines by organ, Genes by col 1..n, Genes A-Z 1..n) are in the name set as reserved titles that never take a
  suffix; every entity whose title equals one after safe_filename and casefold gets its key suffix (a second pass
  suffixes any title still equal to another); clash keys of reserved notes are `note:<slug>` (label-free).
- Check: `test_vault::names`: a drug labelled `Home`, a drug labelled `how to read this VAULT` and a line named
  `Plates` get `Home (drug 1)`, `how to read this VAULT (drug 2)`, `Plates (line 2)`; every reserved title is
  unchanged; all titles unique after casefold; the stage does not stop. PASS.

### Acceptance after the fixes
All on the fix code (vault.py of 3e9d3bc9 for the outputs; the later commits change `need()` and plan files only).
The stages up to validate are unchanged by the fix (only `tahoemap/vault.py` and `tests/test_vault.py` changed), so
invariance and inert were re-checked by rerunning the vault stage alone in the kept outputs of the delivered runs
(`W/fix/tools/rerun.py`: base and variant outputs of `W/inv`, `W/inert`; each with its variant's environment) and
comparing the vault files with `compare_outputs.compare(base, variant, mode, relabel map, stages=["vault"])`
(reports `W/fix/reports/*.json`):
- `tests/test_vault.py` on `W/fix/out`: 26 PASS, 1 FAIL (`twins_surfaces`: request vault--7), 1 SKIP
  (`genotype_units_block`: validate-genotype not landed). New or changed checks: `twins` PASS, `row_flags` PASS,
  `not_run_lines` PASS, `r10_columns` PASS, `names` PASS. Negative control on the delivered output (`W/inv2/inv/base`):
  `twins` FAIL 21,449, `row_flags` FAIL 8,957, `not_run_lines` FAIL 818.
- `tests/test_contract.py --static` (head): PASS 20, FAIL 1 (`deprecated_unused`, pre-existing: cli / core names),
  LEGACY 9. `--out W/fix/out`: PASS 26, FAIL 4, SKIP 1, LEGACY 13; the FAILs are not vault-caused:
  `deprecated_unused` (pre-existing), `numeric_clean` 1 (ChEMBL text 'activated' in an X5 Xref cell: request vault--2),
  `lists_off_on` and `lists_off_on:with_suite_lists` (stages map / explorer: request tables--1).
- Vault stage on the fixture (G 1,222, D 283): 522 s beside two other vault runs (load 6-10), peak process-tree RSS
  0.502 GB against need 0.567 GB (1.10 x need + 0.10 = 0.72: PASS; need <= 3 x peak + 0.5: PASS); vault/ 59,150,259 B
  against disk need 59,754,140 B (PASS). The 23 vault runs of the re-check: peaks 0.481 to 0.546 GB.
- Invariance (vault files): R DIFF 0, MISSING 19 / 19 (vault--1 a); N DIFF 1 (M28.canvas: vault--1 d), MISSING 19 /
  19; K DIFF 19 (18 line notes: vault--1 a; M28.canvas), MISSING 1 / 1; P DIFF 1,214 (token_id lines and cells:
  vault--1 b; per-file differing line counts equal to the delivered P report, 3,645 lines); D PASS (OPTION 14); S
  PASS; chunks:min PASS; chunks:7 PASS; K:options (against its own options base) DIFF 20 (run_id: vault--5; 18 line
  notes; M28.canvas), MISSING 1 / 1; X: schema_complete on the variant output LEGACY 1 (validate legacy), no vault
  problem. Every count equals the delivered one: no new DIFF.
- Inert (vault files): blank, random:1, extreme, blank:options, random:1:options, extreme:options DIFF 0 each
  (EXCLUDED_FLAG 2, flag units changed 1); min_cells 1 and 100000 DIFF 0 (OPTION 3). Notes differing in bytes from
  the base (flag text only): blank 1,362, random:1 1,369 of 1,378.
- `run_tests --seed 0` was not rerun in full (about 4 h on this shared machine): the fix changes only the vault
  stage and its tests; the parts of run_tests that read the vault (test_vault, test_contract output checks) were
  rerun above on the fixture output.
- Scale: contract 9 item 6 FAIL (V-3). `need()` at REAL_DIMS 9.11 GB (8.35 GB comparisons term), disk 2.81 GB.
