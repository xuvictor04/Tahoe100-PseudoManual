# Review: package surfaces-base (round 2)

Reviewed branch `obj/surfaces-base` at c119233a against `plan/brief.md`, `plan/spec/read/surfaces-base.md` (contract 1,
8, 9; 70-surfaces 0-13; item entries) and `plan/deliveries/surfaces-base.md`. Every run used
`TAHOEMAP_TEST_MEMORY_GB=6`. Scratch folder: `<scratch>/review/surfaces-base/`. It holds
a copy of the builder's seed-0 fixture (`out/`, `data/`), the dossier outputs, and the tools `tools/verify.py`
(recomputes the dossier values), `tools/synth.py` (synthetic legacy OUT at a chosen width) and `tools/peak.py` (peak
RSS of a child process).

What passed when I re-ran it:
- `tests/test_surfaces_rules.py --out out --data data`: 10 PASS, 1 SKIP (comparisons), 1 FAIL. The FAIL is
  `review_remainder_imports`, caused by request surfaces-base--2. The run took 116 s and peaked at 379 MB.
- `tests/test_contract.py --static`: 19 PASS, 9 LEGACY, 1 FAIL. The FAIL is `imports_resolve`, the same request.
- I recomputed values from the source files with my own code (`tools/verify.py`) for gene col 335, line 0, drug
  Bortezomib and dd 62. These all match: the G2 counts; the G3 and G4 order and N, with z, lfc and q equal to the
  float32 values; the G5, G10, L2, L3, L4, L5, L6, L7, P1 and P4 orders, N and NaN counts; and the L2 spec values
  (largest difference 0.0).
- `writes_nothing` and `cache_invalidation` pass. I found no model names, no Python line over 120 characters, no
  literal `DMSO` and no process-wide warnings filter. No flag threshold reaches anything outside the `Flags` column
  and the legend.

## F1 - The legacy readers list the e1e107c suite-list module columns (PROTEASOME, S_PHASE, G2M_PHASE) as gene tokens
- Severity: major
- File: `tahoemap/surfaces.py` - `_genes` (line 320), `_p_side` (line 1456), `_gene_dd_side` (line 1045),
  `_spec_frame` (line 1648), `resolve`
- Rules broken: AI-compiled lists off by default (brief 3.6, 70-surfaces R2); wrong N (R3)
- Problem: The e1e107c `atlas/effects/genes.csv` and the dd x gene arrays hold 3 columns after the 1,198 tokens. Their
  `kind` is `module`: cols 1198-1200, the scores of the suite lists S_PHASE, G2M_PHASE and PROTEASOME. PROTEASOME is
  the proteasome name rule that brief 3.6 turns off by default. The legacy entity frame keeps these rows, so in a
  default dossier:
  - P1 and P2 rank the module scores among the genes;
  - the module columns count in N;
  - `gene col:1200` builds a gene dossier named "gene PROTEASOME";
  - L2 and L3 count the 3 module columns as NaN tokens.
  The e1e107c dossier read `tables/drug_effects` (tokens only), so this is new in the port.
- Check:
  - `python -m tahoemap dossier dd "Bortezomib 5" --out out`: the first row of P1 is `| 1 | 1200 | PROTEASOME | 10.3178
    | ...`. The line reads `25 of 597`, and `tools/verify.py` shows 1 of those 597 columns has col >= 1198.
  - `python -m tahoemap dossier gene col:1200 --out out` exits 0 and prints the header `# gene PROTEASOME (col 1200)`,
    G1 `kind module`, and G3 with 141 drug-doses.
  - `line line:0`: L2 and L3 read `25 of 1,198 ..., 3 NaN` and end with `NaN results: L2 spec 3`.
- Fix:
  - In the legacy branch of `_genes`, keep only the rows with `kind == "gene"` when the view has a `kind` column. G is
    their count.
  - In `_p_side`, `_gene_dd_side` (via `_dds` / `_dd_values`) and `_spec_frame`, use only those token columns of the
    arrays.
  - When module columns exist, the P1/P2 note gives their count: "this output's atlas/effects arrays hold 3 columns
    of kind module after the G tokens (e1e107c suite-list scores); not listed". If the X7 rule (R2) applies, they may
    appear in a `suite_list:` block only with `--with-suite-lists`.
  - Add to `test_surfaces_rules::kinds`:
    - no P1/P2 row has col >= the token count;
    - `resolve(out, "gene", "col:1200") == []` on the seed-0 fixture.

## F2 - P1/P2 (and G3/G4 from the arrays) leave out the uncorrected twins of q and of lfc_W0
- Severity: major
- File: `tahoemap/surfaces.py` line 1023, `_DD_ARRAYS`
- Rules broken: D1 / R9 (every corrected value shown with its twin)
- Problem: `_DD_ARRAYS` reads `DD_log10_qup`, `DD_log10_qdn` and `DD_lfc_W0`. It does not read:
  - their twins `DD_log10_qup_unscaled` and `DD_log10_qdn_unscaled` (10-core 3.10, line 548; contract 1.8 "q
    unscaled"; R9 lists `log10_q_*` / `log10_q_*_unscaled`);
  - `DD_lfc_raw`, the twin of `DD_lfc_W0` (10-core line 542, role Tw).
  Core converts in this round. From then on, P1 and P2 print `log10_q_up` and its q text with no uncorrected twin.
  P1 and P2 have no surface part (1.2), so this reader stays after `surfaces-base--final`.
- Check: `grep -n "_DD_ARRAYS = " -A3 tahoemap/surfaces.py` shows 10 names and no `log10_q*_unscaled` or `DD_lfc_raw`.
  `plan/spec/10-core.md:541-550` declares all three as twins.
- Fix:
  - Add `("log10_q_up_unscaled", "DD_log10_qup_unscaled")`, `("log10_q_down_unscaled", "DD_log10_qdn_unscaled")` and
    `("lfc_raw", "DD_lfc_raw")` to `_DD_ARRAYS`. Keep the sign filter, so `_up` goes with z > 0 and `_down` with z < 0.
    The q text column comes from `_display_frame`, as for the scaled form.
  - Absent arrays stay named in the note.
  - Add a `test_surfaces_rules` check on a frame fixture: every corrected column of P1/G3 has its twin column beside
    it when the twin array exists.

## F3 - L7 lists no component tokens and L3 prints none of its counts (REVIEW-DATA-DOCS-130, -123), although the delivery reports both done
- Severity: major
- File: `tahoemap/surfaces.py` - `_l7` (line 1736), `_l23` (line 1674)
- Rules broken: A4 (nothing removed; UNCAP item -130); spec conformance (item -123)
- Problem:
  - REVIEW-DATA-DOCS-130 (UNCAP): "the component's genes are listed by `component_gene_rank` first n with k of G". `_l7`
    prints only `j`, `value` and `component_line_rank`. The e1e107c line dossier showed each component's tokens (cut at
    90 characters). The new dossier shows none, so the list was removed, not uncapped.
  - REVIEW-DATA-DOCS-123 and 2.4 L3: "counts: tokens with median other >= log2(21) and expressed in >= 0.5 L lines
    (printed as counts, not cuts)". `_l23` prints the same note for L2 and L3 and never computes these counts.
  - The delivery (section 2, FIX row) states "L2/L3 every token by spec with the e1e107c conditions as counts" and "L7
    component genes by `component_gene_rank` with k of G".
- Check:
  - `grep -n component_gene tahoemap/surfaces.py` finds nothing.
  - `python -m tahoemap dossier line line:0 --out out`: both L2 and L3 notes read `Tokens with finite spec: 1198;
    specific_min_cpm is not declared ...`.
  - The fixture holds `embed/gene_vectors.npy` (1198 x 32) and `embed/included_cols.npy` (912).
- Fix:
  - L7: for each component j shown, add a section "Tokens of component j, by component_gene_rank" (converted:
    `embed/component_gene_rank.npy`; legacy: `gene_vectors[:, j]` over `included_cols`, descending and ascending,
    then col). It shows the first n["components"] rows with `k_of_n(k, G_included, path)`.
  - L3: print two counts: tokens with `median_other_log2 >= log2(21)`, and tokens with `n_lines_expressing >= 0.5 *
    L`.
  - Correct the delivery rows.

## F4 - The line dossier needs 472 MB at real width; spec 2.5 says below 0.4 GB
- Severity: minor
- File: `tahoemap/surfaces.py` - `_baseline` (line 1628), `_spec_frame` (line 1648)
- Rule broken: 70-surfaces 2.5 ("Peak below 0.4 GB for every kind")
- Problem: L2 and L3 read 3.1 M rows into pandas, convert them to int64, and build several float64 G x L copies:
  `astype`, `log2`, `np.delete`, `other[some]`, plus the `nanmedian` temporaries. The spec budgets 31 MB of rows and a
  12.5 MB float32 pivot.
- Check: synthetic legacy OUT (`tools/synth.py`, D = 1131, L = 50), peak RSS of `dossier line line:3`:
  - G = 15,000: 265 MB;
  - G = 62,713: 472 MB (1.6 s).
  In-process, `_l2` raises the peak from 145 MB to 426 MB. At G = 62,713 the gene, dd and drug dossiers peak at 328,
  261 and 253 MB.
- Fix:
  - Read the 3 columns with `pq.read_table(...).column(c).to_numpy()`; don't build a pandas frame or int64 copies.
  - Keep `b` as float32 and take `log2` in place.
  - Compute the median of the other lines in row blocks of 4,096 tokens, writing into a float32 `med`.
  - Free the pivot after the spec is computed.
  - Measure with `test_scale --dossier` once harness provides it.

## F5 - Smaller spec items not done: REVIEW-DATA-DOCS-82, -89, -38
- Severity: minor
- File: `tahoemap/surfaces.py` - `_g8` note (line 1154), `_g7` (line 1121), module docstring
- Rule broken: spec conformance
- Problem:
  - -82: the G8 note should give the relations null numbers ("fdr curve source `relations/fdr_curve.csv`, mean and sd
    of random-pair cos as recorded"). It prints only `relations_top`.
  - -89: G7 should print the embed parameters `min_responsive` and `min_active` from `embed/info.json`. It does not;
    the legacy info holds both (5 and 10).
  - -38: the module docstring should list, per KIND, the sections with their source files, orders, default list sizes
    and the k-of-N rule. It is a general paragraph. The delivery lists all three as done.
- Check: `python -m tahoemap dossier gene col:335 --out out`. The G8 note reads `Stored partners per token:
  relations_top = 100; N = 100 stored rows ...` and the G7 note reads `Sources: embed/genes.parquet;
  graph/nodes.parquet`. Both `relations/fdr_curve.csv` and `embed/info.json["min_responsive"]` exist in the fixture.
- Fix:
  - G8 note: name `relations/fdr_curve.csv` and the recorded null values. Converted: `relations/info.json`. Legacy:
    `repro_fdr` and whatever the file records.
  - G7 note: add `min_responsive = <v>, min_active = <v> (embed/info.json)`.
  - Write the per-KIND table into the `surfaces.py` docstring.

## F6 - Legacy reader texts: G9 prints "None" and D1 shows a flag-chosen dose's value without its dd
- Severity: minor
- File: `tahoemap/surfaces.py` - `_g9` (line 1204), `_d1` (line 1412)
- Rules broken: R6/R10 (numbers with their definition); REVIEW-DATA-DOCS-99/-108 (no dose chosen by flags)
- Problem:
  - G9 reads `common.parameters(out, "graph")["min_module_size"]`. The legacy `graph/info.json` has `min_module` = 5
    and no `parameters`, so module-0 tokens print `module 0 (graph: no community of at least None tokens)`.
  - D1 merges the legacy `embed/drugs.parquet`. That file holds one row per drug: the dose that the e1e107c `trusted`
    rule chose. D1 prints its `n_sig_genes` (55 for Bortezomib, which is dd 61) with no `dd` column, so the reader
    can't see which dose the number belongs to.
- Check:
  - `python -m tahoemap dossier gene col:62 --out out` shows the `None` text.
  - `dd "Bortezomib 5"` D1 shows `n_sig_genes 55`. `embed/drugs.parquet` has 94 rows (one per drug): Bortezomib dd 61,
    `trusted` True.
- Fix:
  - G9: fall back to `info.get("min_module")` on a legacy output, and print `not recorded` when neither key exists.
  - D1: either add `dd` to the legacy `want` of `embed/drugs` (shown as `embed_dd`), or leave the per-dose legacy
    embed row out of D1 (D2 already shows `embed_n_sig_genes` for every dose).

## F7 - The section dispatch ignores which stage wrote the OUT
- Severity: minor
- File: `tahoemap/surfaces.py` - `_run` (line 959), `source` (line 280)
- Rule broken: 70-surfaces 1.2 (legacy reader for an output of the legacy stage)
- Problem:
  - `_run` uses the part reader whenever the part module exists and its package has landed. It never calls
    `source(out, sid)`.
  - `source()` itself can't separate the cases. It checks the stamp's `contract` key, but cli writes `contract` into
    the stamps of legacy stages too: `out/stages/effects.json` has `"contract": "2.0.0"` while `atlas_core` is legacy.
  - So once tables lands in round 3, a dossier of an OUT written by the e1e107c tables stage (the user's existing
    output, older fixtures) calls the converted readers on legacy files. Each section then prints `tables not run` or
    stops with `InputError`, instead of using the legacy reader the package keeps for exactly this case.
- Check: `grep -n "source(" tahoemap/surfaces.py` shows that only `_c` uses it. `out/stages/effects.json` has a
  `contract` key on a legacy output.
- Fix:
  - In `_run`, use `fn = surface_parts.section(sid) if source(out, sid) == "converted" else None`.
  - In `source()`, also require the stamp's `version` to be at least the converted stage module's `VERSION` (read
    statically like `common.is_converted`). Alternatively, request contract to stamp `contract` only for converted
    stages, as 70-surfaces 1.2 assumes.
  - Add a `legacy_and_converted` case: a toy part present and a legacy stamp gives the legacy reader.

---------------------------------------------------------------------------------------------------------------------

# Responses of the builder (fix step, contract 8.1 step 6)

Fix commits on `obj/surfaces-base`: a8bdba72 (surfaces.py), d1be365a (row-group reader, rules checks), then the
delivery update. Every run used `TAHOEMAP_TEST_MEMORY_GB=6`; fixture: the seed-0 OUT of run_tests (G = 1,201 columns
of which 1,198 tokens, D = 282, L = 18). Negative control: the new and changed checks run against the delivered tree
c119233a (with the new test file) all FAIL (6 of 6); on the fixed tree they PASS.

## F1 - fixed
- Reproduced: `dossier dd "Bortezomib 5"` P1 row 1 `| 1 | 1200 | PROTEASOME | 10.3178 |`, `25 of 597`;
  `dossier gene col:1200` exit 0 with `# gene PROTEASOME (col 1200)`; `line line:0` L2/L3 `25 of 1,198 ..., 3 NaN`
  and `NaN results: L2 spec 3`.
- Fix (`tahoemap/surfaces.py`): `_genes` keeps only the rows with `kind == "gene"` when the legacy view has a `kind`
  column and records the others in `_module_cols(out)`; `_token_pos(out)` maps col to token row. `_p_side` takes the
  token columns of the dd row only (`data["z"][tok]`); `_baseline` places line_effects rows by token position;
  `_spec_frame` builds the G token rows. G3/G4 read one token column (resolve no longer returns a module col). The
  P1/P2 note says `the arrays also hold 3 columns of kind module (cols 1198, 1199, 1200: e1e107c suite-list scores,
  atlas/effects/genes.csv), not tokens, not listed and not counted in N`. No suite_list block is added (R2: the
  legacy output records no `with_suite_lists`). `dossier gene col:1200` exits 1 with `no gene matches 'col:1200'
  (col 1200 is a column of kind module in atlas/effects/genes.csv, an e1e107c suite-list score, not a gene token)`.
- After: `dd "Bortezomib 5"` P1 `25 of 596`, row 1 col 597; P2 `of 602` in the drug dossier (was 603); L2/L3 `25 of
  1,198` and `15 of 1,198` with no NaN and no `NaN results` line.
- Test: `test_surfaces_rules::kinds` (helper `_tokens_only`): `resolve(out, "gene", "col:<m>") == []` for the 3
  module cols, the CLI message, every P1/P2 section of the planted drugs and drug-doses (216 sections) lists only
  token cols and has N = tokens with the sign in `DD_z[dd, tokens]`, the note names the module columns, and the 36
  L2/L3 sections have N + NaN = 1,198. PASS; on c119233a FAIL.

## F2 - fixed
- Reproduced: `_DD_ARRAYS` held 10 names, no `DD_log10_q*_unscaled`, no `DD_lfc_raw`.
- Fix: `_DD_ARRAYS` now lists each corrected array followed by its twins (z, z_unscaled; lfc, lfc_W0, lfc_raw;
  log10_q_up, log10_q_up_unscaled; log10_q_down, log10_q_down_unscaled; q_up, q_up_unscaled; q_down,
  q_down_unscaled; call, call_unscaled), with the pairs in `DD_TWINS`; the side filter is a regex on `_up` / `_down`
  so `*_up_unscaled` goes with z > 0 and `*_down_unscaled` with z < 0; `_display_frame` puts `q_up_unscaled` text after
  `log10_q_up_unscaled`. Absent arrays stay named in the note (on the fixture: `not in this output: DD_z_unscaled,
  DD_lfc_W0, DD_lfc_raw, DD_qup_unscaled, DD_call, DD_call_unscaled`).
- Test: `test_surfaces_rules::twins_beside` on a toy OUT holding every converted array of 10-core 3.10 (and once
  with `DD_lfc_raw` and `DD_log10_qup_unscaled` removed): in P1, P2, G3 and G4 every corrected column has its twin in
  the next column with values equal to the array cells, each q text follows its log10 column, a removed twin array is
  named in the note, and the toy module column is not listed: 34 twin pairs, 0 problems. PASS; on c119233a FAIL.

## F3 - fixed
- Reproduced: `grep component_gene tahoemap/surfaces.py` found nothing; L2 and L3 notes were the same.
- Fix: `_l7` adds, for every component shown in its two lists, `Tokens of component j, by gene_vectors[:, j]
  descending, then col` and `... ascending, then col` (`_component_tokens`): first n["components"] rows with k of N,
  path `embed/component_gene_rank.npy` and its rank column as stored when the converted array exists (N = every
  token), else the tokens of `embed/included_cols.npy` (legacy: N = 912 on the fixture; the note says the other 286
  rows of gene_vectors hold no value). An output without gene_vectors prints `0 of 0 rows: embed/gene_vectors.npy is
  not in this output`. L3's note prints the e1e107c conditions as counts: `median_other_log2 >= log2(21): 1,189;
  n_lines_expressing >= 0.5 x 18 lines: 1,198; both: 1,189; both and spec < -1: 37` (line 0). The delivery rows are
  corrected (section 2).
- Test: `test_surfaces_rules::line_lists`: for 3 planted lines the L3 counts and the L2 order are recomputed from
  tables/line_effects and genes.csv; every component shown has its two token lists whose cols, k and N equal the
  order recomputed from gene_vectors over included_cols (60 lists); on the toy OUT the converted
  component_gene_rank is shown as stored and gives the order over every token. PASS; on c119233a FAIL.

## F4 - fixed
- Reproduced (reviewer's synthetic legacy OUT, D = 1131, L = 50; peak RSS of the child): G = 62,713 `line line:3`
  478 MB, `gene col:7` 328 MB, `dd dd:5` 243 MB, `drug drug:1` 246 MB.
- Fix: `_baseline` reads col, line and baseline_cpm one row group at a time with pyarrow into numpy and fills a float32
  G x L pivot (no pandas frame, no int64 copy of the rows); `_median_other` takes the median of the other lines in
  blocks of 4,096 tokens (float64 inside a block, so every value equals the one-pass float64 result); labels are
  joined to the shown rows only (`_add_labels` by searchsorted instead of a dict over all G per call). L6 was the
  next cost (pandas `filters` on drug_line_top read every row group with all columns): rows of a key that is not
  the file's partition key are now read one row group at a time, key column first, other columns only where a row
  matches (`_scan_rows`; also used by G5, G6, L4, L5, P4, P5).
- After (same synthetic OUTs): G = 62,713 line 260 MB, gene 256 MB, dd 232 MB, drug 240 MB; G = 15,000 line 240 MB.
  The import of the package and cli alone peaks at 165 MB. The texts are equal to the old code's except the notes
  (diff of all four synthetic dossiers).
- Test: `test_surfaces_rules::peak_real_width` writes a legacy-layout OUT at G = 62,713, L = 50 (D = 60 to keep the
  dd x gene arrays at 60 MB on disk; 3 module columns after the tokens) and runs the four kinds through
  `H.run_streamed`: line 0.264 GB 3.1 s, gene 0.232 GB, dd 0.217 GB, drug 0.224 GB (bounds 0.4 GB, 10 s). PASS; on
  c119233a FAIL (line 0.504 GB). `test_scale --dossier` still needs a converted stage (it runs only after one), so
  this check stands in for it until then.

## F5 - fixed
- Reproduced: the G8 note printed only `relations_top`; the G7 note only the source files; the docstring was a
  general paragraph.
- Fix: G8's note adds `Null numbers: FDR curve relations/fdr_curve.csv: 101 rows, t 0 to 1, fdr 0.578855 at the
  smallest t; repro_fdr = 0.1; rows_fdr_le_0.05 = 10698; mean and sd of random-pair cos: not recorded in
  relations/info.json` (`_relations_null`: every recorded key containing `random` is printed when a converted info
  holds one; 30-space 3.5.4 declares none). G7's note adds `min_responsive = 5, min_active = 10 (embed/info.json)`
  (options, parameters or the e1e107c top level). The module docstring lists, per KIND, every section with its title,
  source files (converted / legacy), order, list size (`N_DOSSIER` key and default) and N, after the k-of-N rule.
- Test: `test_surfaces_rules::notes` (G7 values against embed/info.json, G8 row count of fdr_curve.csv, the per-KIND
  docstring: every section id, the four KIND headings, the list sizes, the k-of-N rule). PASS; on c119233a FAIL (12
  problems).

## F6 - fixed
- Reproduced: `gene col:62` printed `module 0 (graph: no community of at least None tokens)`; D1 of Bortezomib printed
  `n_sig_genes 55` of the flag-chosen dd 61 with no dd.
- Fix: G9 reads the size through `_min_module`: `parameters.min_module_size`, `MIN_MODULE`, or the e1e107c top-level
  `min_module`; `not recorded (graph/info.json)` when none exists (now `at least 5 tokens`). D1 merges embed/drugs only
  in the converted layout (keyed by drug_rank: best_dd chosen by numbers); the e1e107c layout (one dose per drug,
  keyed by label) is not shown and the note names it: `embed/drugs.parquet not shown (e1e107c layout: one dose per
  drug, dd 61; D2 shows embed/drugdoses.parquet for every dose)` (70-surfaces 1.2 lists no legacy embed/drugs
  reader for D1).
- Test: `test_surfaces_rules::notes` (a module-0 token prints the graph/info.json value, never `None`; D1 of a legacy
  output has no embed/drugs column and names the dd). PASS; on c119233a FAIL.

## F7 - fixed
- Reproduced: `_run` called `surface_parts.section(sid)` only; `out/stages/effects.json` and `tables.json` carry
  `"contract": "2.0.0"` while their modules are legacy (cli stamps it on every stage, contract 2.5).
- Fix: `_run` uses `surface_parts.section(sid)` only when `source(out, sid) == "converted"`. `source()` requires a
  stamp with a contract key and a version above the stage's e1e107c version (`E1E107C_VERSION`: build 3, effects 3,
  tensor 2, tables 7, embed 5, relations 5, graph 7, reference 3, validate 9; contract 2.4: every converted stage
  sets a version above it; stages new in the plan have no entry), the module converted (`common.is_converted`) and the
  package landed. The version rule is used rather than a request to contract, because contract 2.5 stamps
  `contract` on every stage for `stage_state` (deviation 8 of the delivery).
- Test: `test_surfaces_rules::legacy_and_converted` gains two cases: a landed toy tables part with the fixture's
  e1e107c tables stamp gives the legacy reader (G3 source legacy, rows equal to the legacy reader); with a stamp at
  version 8 and the module converted it gives the part; and the rule of `source()` over the 9 stages (version equal
  to e1e107c: legacy; above: converted; no contract key: legacy). PASS; on c119233a FAIL.
