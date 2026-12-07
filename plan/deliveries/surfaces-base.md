# Delivery: surfaces-base (round 2)

Branch `obj/surfaces-base` from `finalized` 9f9b7eb4 (contract and harness landed in round 1). The package adds the
numeric dossier `tahoemap/surfaces.py` (70-surfaces 1.1, 2), the dispatch to the converted section readers of later
rounds (`tahoemap/surface_parts/__init__.py`, 1.2), its schema part, its rules test, and deletes the review code of
D3 (2.6). No pipeline stage is owned; the dossier writes nothing.

## 1. Files

All within the owned list of `plan/spec/read/surfaces-base.md` (Part A); no other package's file is touched.

| Kind | Files |
|---|---|
| changed | none |
| created (5) | `tahoemap/surfaces.py`, `tahoemap/schema_parts/surfaces_base.py`, `tahoemap/surface_parts/__init__.py`, `tests/test_surfaces_rules.py`, `tests/retire/surfaces-base.txt` |
| deleted (9 entries, 16 files) | `tahoemap/review/dossier.py`, `runner.py`, `fake.py`, `keys.py`, `history.py`, `definitions.py`, `tahoemap/review/agents/` (every file), `tahoemap/review/skills/` (every file), `tests/test_review.py` |
| plan files | `plan/deliveries/surfaces-base.md`, `plan/reviews/surfaces-base.md` (review with the builder's responses, fix step), `plan/requests/surfaces-base--final.md` (standing, 12.3), `plan/requests/surfaces-base--2.md` (to contract), `plan/requests/surfaces-base--3.md` (to harness); notes in `plan/notes/surfaces-base.md` (main checkout) |

The remainder of `tahoemap/review/` (`__init__.py`, `tools.py`, `verify.py`; owner vault, round 6) still imports:
`tools.py:701` imports the deleted `dossier` inside a function body (contract 7.2 LEGACY; request surfaces-base--2).

## 2. Audit items (121) and how each was done

| Items | Disposition | Where (file, function) | Test |
|---|---|---|---|
| REVIEW-DATA-DOCS-02..-09, -20..-26, -28..-35, -37 | DELETE | `git rm` of `tahoemap/review/{definitions,runner,fake,keys,history,dossier}.py`, `agents/`, `skills/` | `test_contract::deleted` (paths of this package gone; the remaining hits name vault and docs files), `test_surfaces_rules::review_remainder_imports`, `test_contract::no_model_names` |
| TESTS-218..-221, -224..-226, -230, -232, MAP-149 | DELETE | `tests/test_review.py` deleted; run_tests never runs it | run_tests (no `test_review` block) |
| REVIEW-DATA-DOCS-43, -50, DIRECTION-146 | DELETE | `surfaces.summary` = `build` with `N_SUMMARY` (no scales, no truncation); no priority, no `entities()`; the cap rule is R3 (`surfaces.cap`) | `caps`, `no_banned_words` |
| CORE-08, -09, REVIEW-DATA-DOCS-40, -42, -47, -62, -130 | UNCAP | `surfaces.cap` (common.cap_rows on the declared order) and `_kn_line` (common.k_of_n with the source path); params `dossier_n_*` / `summary_n_*`; `--top all`; no MAX_CHARS / SUMMARY_CHARS; `resolve` accepts every token col (the e1e107c module columns of a legacy output are not tokens: `_module_cols`); G5 lists every line; L7 lists, for every component shown, its tokens by `gene_vectors[:, j]` descending and ascending, then col, first n with k of N (`_component_tokens`; converted: `component_gene_rank` as stored over every token; legacy: the tokens of `embed/included_cols`) | `caps` (228 k-of-N lines, `--top all` shows N), `kinds` (every planted gene builds; no module column resolves or is listed), `line_lists` (60 component token lists recomputed; toy `component_gene_rank`) |
| REVIEW-DATA-DOCS-46, -72, -75, -83, -99, -126, -133, -202, -219 | FLAG | rows by the declared order only (`ordered`, `cap`); flag ids in the `Flags` column (`_flag_column`: stored `flag_ids` plus registry flags of the row's level) and the R5 legend (`flag_legend`, values from `info.json["flag_thresholds"]`); G2 counts every drug-dose; P1-P7 for every dose; D1 shows no row of the e1e107c `embed/drugs` layout (one flag-chosen dose per drug; the note names its dd) | `caps` (a toy dense flag at 101,957 positions changes 2 Flags columns and moves no row) |
| REVIEW-DATA-DOCS-45, -48, -49, -117, -124 | LABEL-FREE | entity lists in key order; modules `M<id>`; no name rule removes a token (X1 shows the reference values); P6 by stored rank | `orders`, `no_banned_words` |
| REVIEW-DATA-DOCS-63, -67, -170, -318 | NUMBERS-ONLY | G9 graph columns, X3 placeholder until xref; numbers only in 2.2-2.4 (docs/review.md content moves to the docs package's section 7) | `no_banned_words` (3 sources, 705 texts: 0 hits) |
| REVIEW-DATA-DOCS-58, -66, -69, -77, -114, -115, -119, -120, -212 | XREF | cross-reference blocks after the numbers (`to_markdown`: numeric sections, legend, then `Cross-reference:` blocks, then C); X4 / X8-X11 print `0 of 0 rows: validate not converted`, X2/X3/X6/X7 `xref not run` until their parts land | `no_banned_words`, `kinds`; the readers are the parts of later rounds |
| REVIEW-DATA-DOCS-38, -39, -41, -44, -55, -57, -61, -64, -65, -68, -70, -71, -73, -74, -78, -79, -81, -82, -84, -85, -87, -89, -91, -92, -93, -100, -106, -108, -109, -112, -113, -116, -118, -121, -122, -123, -127, -128, -129, -131 | FIX | `surfaces.py`: module docstring with the k-of-N rule and, per KIND, every section with title, source files, order, list size and N (-38); `comparisons_section` imports `comparisons_view` inside the function; `resolve` returns every match, `main` lists candidates and exits 2; `q_text`; G1/G5 columns; G3/G4 every drug-dose with z > 0 / z < 0 (legacy: atlas arrays, 4 below), each corrected array with its twins beside (`_DD_ARRAYS`, `DD_TWINS`); G7 embed numbers and `min_responsive`, `min_active` of `embed/info.json` (-89); G8 relations rank and the null numbers: `relations/fdr_curve.csv` rows, t range and fdr, `repro_fdr`, the recorded `rows_fdr_le_*`, recorded random-pair values or `not recorded` (-82); -87: no whole-matrix copy: the dossier reads stored partner rows only and never `embed/gene_unit.npy` (the e1e107c known-but-absent block that multiplied the whole matrix is removed by 2.2, so no non-stored pair cosine is computed); G9 `module 0 (graph: no community of at least <n> tokens)` with the recorded size (`min_module_size`, `MIN_MODULE` or the e1e107c `min_module`; `not recorded` otherwise) (-68); D1 best_dd of tables with its tie count, or (legacy) the e1e107c rule in the note (-100); P1-P7 per dose, P1/P2 over the token columns only; P3 every finite module value; P4 heading; P6 stored rank, `n_shared_sig`; L2/L3 every token by spec, L3 note with the e1e107c conditions as counts (`_l3_counts`, -123); L6 lfc, z, pooled_z; L7 `j`, `value`, `component_line_rank`; pair kind removed (KINDS = gene, drug, dd, line) | `values_exact` (574 values: G3, G4, G8, P1, P2, P4 equal to the source float32), `planted_responder`, `orders`, `kinds`, `twins_beside` (34 twin pairs on a toy output), `line_lists`, `notes` |
| SURFACES-N01 | FIX | `surfaces.source` (stamp with a contract key and a version above the stage's e1e107c version, `E1E107C_VERSION`; module converted; package landed), `surface_parts.section(sid)` used by `_run(sid, legacy_fn, ...)` only when `source(out, sid) == "converted"` | `legacy_and_converted` (a landed part with an e1e107c stamp keeps the legacy reader; a converted stamp gives the part; the rule over 9 stages) |
| SURFACES-N10 | FIX | `--json` option (schema part) and `to_json` (R15 coding) | `values_exact` (`--json` exit 0) |
| SURFACES-N11 | FIX | `array_rows`, `open_maps`, `OPEN_MAPS` | `writes_nothing`; vault / map / explorer rules tests use `OPEN_MAPS` in their rounds |
| SURFACES-N12 | FIX | `run_id(out)` (stamps' stage, version, contract, options; keys tables' `data_digest`) | invariance of `run_id` comes with the converted stages (`test_invariance`) |
| REVIEW-DATA-DOCS-88, -125, -135, -136, SURFACES-N09, TESTS-231 | TEST | `_rank_text` (ties share the rank, "2="); L2 nanmedian over the other lines; no writes; `lru_cache` keyed by realpath and stamp mtimes; request surfaces-base--1 (round 1, harness) | `orders`, `writes_nothing` (8 commands, 4,548 paths unchanged), `cache_invalidation`, `cellosaurus_link` |

## 3. Contract parts added (`tahoemap/schema_parts/surfaces_base.py`)

- OPTIONS: `--json` (dest `json`, result (), recorded (); commands `dossier`, `gene`, `drug`, `line`, `pair`,
  `module`, `similar`, `signature`).
- PARAMS (40): `dossier_n_<list>` and `summary_n_<list>` for the 20 lists of 1.1 (int, unit rows, "rows shown before k
  of N").
- XREF_USES: `XrefUse("tahoemap.surfaces", reads=(reference/genes.parquet, reference/annotations.parquet,
  reference/drugs*.parquet, reference/drug_annotations.parquet, xref/crossref/*.parquet, xref/effects/genes.parquet,
  xref/effects/cc_share.npy, xref/genotype/*.parquet, xref/genotype/response/*), columns=("*",))`.
- No FileSpecs, flags, commands, axes, entities or label rules (the dossier writes nothing; the cli's `dossier`
  command is contract 2.6).

## 4. Retire entries

`tests/retire/surfaces-base.txt`: `test_windows::signals` (it imports `tahoemap/review/runner.py`, deleted by D3;
REVIEW-DATA-DOCS-01..-05, -20). No replacement block (the review runner has no successor). run_tests reports it
RETIRED.

## 5. Deprecated names and legacy units kept

- No deprecated name added.
- Legacy readers kept in `surfaces.py` (1.2, until `surfaces-base--final`, round 9): `_g2` .. `_g10`, `_d1`, `_d2`,
  `_p3` .. `_p7`, `_l1` .. `_l7`, `_x1`, `_x5`, the atlas/effects CSV fallbacks of `_genes`, `_dds`, `_drugs`,
  `_lines`, the `tables/drug_effects` merge of G3/G4, and `source` / `STAGE_PACKAGE` / `SECTION_STAGE`.
- Legacy units read: `atlas/effects/{genes,drugdose,lines}.csv` and `DD_*.npy`, `tables/drug_effects.parquet`
  (G3/G4 extra columns), the e1e107c `tables`, `embed`, `relations`, `graph` and `reference` files of the 1.2 table.

## 6. Test results

Fix step: every run with `TAHOEMAP_TEST_MEMORY_GB=6`, seed 0, from the worktree root, on HEAD 119a84a2 (clean tree;
the commit that adds this text changes only this file). Logs under the work folder (`logs/rt3.log`, `logs/rt3.json`,
`logs/fix_rules_rt2.log`, `logs/fix_tc_static2.log`). The build step's numbers (HEAD 330049b6) are kept after each
row where they differ.

| Check | Result | Numbers |
|---|---|---|
| `tests/test_contract.py --static` | 1 FAIL (request) | 29 checks: 19 PASS, 1 FAIL, 9 LEGACY (same as the build step). The FAIL is `imports_resolve` (2 problems: `tahoemap/review/tools.py:701`, `tests/test_windows.py:495`), request surfaces-base--2. Before the package: `deleted` and `no_model_names` FAIL on the review files; both are now LEGACY (their remaining hits are files of vault and docs) |
| `tests/test_contract.py` (static and a fresh fixture run, build step) | 1 FAIL (request) | 43 checks: 22 PASS, 1 FAIL, 6 SKIP, 14 LEGACY. The FAIL is `imports_resolve` (request surfaces-base--2). SKIP: `twins`, `keys:output`, `xref_writes`, `numeric_beside_xref`, `lists_off_on:with_suite_lists`, `explorer_paths` (their stages or packages come in later rounds). The same checks run inside run_tests below |
| `tests/run_tests.py --seed 0` (fresh workdir `rt3`, 545 s) | 2 FAIL (request) | 291 PASS, 2 FAIL, 36 SKIP, 1 WARN, 14 LEGACY, 3 RETIRED, 0 RETIRED_PENDING (build step: 287 PASS; the 4 more are the new rules checks). Baseline on the unchanged tree: 278 PASS, 2 FAIL, 36 SKIP, 1 WARN, 12 LEGACY, 2 RETIRED. The 2 FAIL: `test_contract::imports_resolve` and `test_surfaces_rules::review_remainder_imports`, both request surfaces-base--2. RETIRED: `test_windows::signals` (this package's entry) and the two round-1 entries. The WARN is the non-required `checks::(c) the ribosome-biogenesis module` of the baseline. `test_harness::rules_tests_present` PASS (3 landed packages, each with a rules test) |
| `tests/test_surfaces_rules.py` (in run_tests `rt3`) | 14 PASS, 1 SKIP, 1 FAIL (request) | `kinds` 705 dossiers (gene 649, drug 35, dd 3, line 18), 0 failed; module columns 1198-1200 resolve to no gene (exit 1 with the module message), 216 P1/P2 sections hold token columns only with N = tokens of that sign, 36 L2/L3 sections with N + NaN = 1,198; the truth's vehicle drug has no legacy drug row and answers exit 1 "no drug matches"; `values_exact` 574 values, 0 unequal; `planted_responder` 6 broad-twin genes, G3 first row a planted drug-dose at the top dose with z = `DD_z[dd, col]`; `orders` 0 problems; `caps` 228 k-of-N lines (build step 144: L7 token lists added), 0 problems, toy flag changes 2 Flags columns and moves no row; `no_banned_words` 3 sources and 705 texts, 0 hits; `legacy_and_converted` 18 legacy sections on the fixture, a landed toy part with the e1e107c tables stamp gives the legacy reader with equal rows, a converted stamp gives the part, the `source()` rule over the 9 stages; `twins_beside` 34 twin pairs, 0 problems; `line_lists` 3 lines, L3 counts and L2 order recomputed, 60 component token lists (912 included tokens) and a toy `component_gene_rank`, 0 problems; `notes` G7, G8, G9, D1 and the per-KIND docstring, 0 problems; `peak_real_width` G = 62,713, L = 50, D = 60: line 0.263 GB 4.0 s, gene 0.230 GB 1.5 s, dd 0.216 GB 1.6 s, drug 0.221 GB 2.0 s (bounds 0.4 GB, 10 s; 0.263-0.275 GB for line over 3 runs); `comparisons` SKIP (comparisons lands in round 5; the dossier prints `0 of 0 rows: comparisons not available`); `writes_nothing` 8 commands, 4,548 paths unchanged; `review_remainder_imports` FAIL (request surfaces-base--2; the three remaining review modules import); `cellosaurus_link` 3 lines with an id, 0 problems; `cache_invalidation` PASS |
| negative control: the new and changed checks on the delivered tree c119233a | 6 of 6 FAIL | `kinds`, `twins_beside`, `line_lists`, `notes`, `peak_real_width` (line 0.504 GB), `legacy_and_converted` (F7 case), run with the new test file on a copy of c119233a; each PASSes on the fixed tree |
| `python -m tahoemap dossier` (fresh fixture OUT) | PASS | gene `col:335` (planted broad twin) and `col:434`, drug `Bortezomib` and `drug:0`, dd `dd:80` and `Bortezomib 5`, line `line:0`, `A549` and `CVCL_0023`: exit 0, each list with its k-of-N line; `--json` exit 0; `--top all` exit 0; unknown names exit 1; `gene col:1200` exit 1 naming the module column |
| `tests/test_invariance.py --dossier --variants R,N,K,P,D,S,X,chunks:min,chunks:7` | DEFERRED | 18 SKIP (9 variant blocks, 9 dossier blocks): no converted stage up to explorer, no pipeline run. `--force-run` is blocked by the harness TypeError for gene names (request surfaces-base--3) |
| `tests/test_inert.py --modes blank,random:1,extreme,min_cells` | DEFERRED | 4 SKIP: no flag unit (no converted stage). test_inert has no `--dossier` mode (request surfaces-base--3). The rule "no flag changes rows" is checked by `caps` with a toy flag |
| static: line length, model names | PASS | the created and changed Python files and the plan files: 0 lines over 120 characters, 0 model names |
| scale | not applicable | no owned stage; real width is checked by `peak_real_width` |

## 7. Memory, disk and times

No owned stage, so no `need()`. Fix step: peak RSS of the `python -m tahoemap dossier` child process (the import of
the package and cli alone peaks at 165 MB). Seed-0 fixture OUT (G = 1,198 tokens, D = 282, L = 18); build times
in-process:

| Dossier | build | cached rebuild | `--top all` | peak RSS (child) | characters (default / all) |
|---|---|---|---|---|---|
| gene col:434 | 0.18 s | 0.000 s | 0.14 s | 250 MB | 13,521 / 72,468 |
| drug Bortezomib | 0.23 s | 0.001 s | 0.27 s | 210 MB | 30,026 / 253,801 |
| dd dd:10 | 0.14 s | 0.000 s | 0.13 s | 200 MB | 10,633 / 85,448 |
| line line:0 | 0.22 s | 0.000 s | 0.99 s | 204 MB | 18,426 / 2,349,529 |

The delivered code measured the same way: 244, 199, 196, 204 MB (the first delivery's 212 / 147 / 144 / 156 MB were
in-process figures). `--top all` of a line lists every token of each of the K = 32 components twice (L7).

Real width (spec 2.5: peak below 0.4 GB, time below 10 s for every kind), outputs in the legacy layout with G = 62,713
tokens, L = 50:

| Output | line | gene | dd | drug |
|---|---|---|---|---|
| reviewer's synthetic OUT, D = 1,131, delivered code | 478 MB, 1.6 s | 328 MB | 243 MB | 246 MB |
| the same OUT, fixed code | 260 MB, 2.2 s | 256 MB, 1.3 s | 232 MB, 1.3 s | 240 MB, 1.4 s |
| `test_surfaces_rules::peak_real_width` (D = 60, 3 module columns; run_tests `rt3`) | 263 MB, 4.0 s | 230 MB, 1.5 s | 216 MB, 1.6 s | 221 MB, 2.0 s |

What holds memory: the line dossier's G x L float32 baseline pivot (12.5 MB at real width), filled one row group of
`tables/line_effects` at a time with pyarrow (`_baseline`); the median of the other lines in blocks of 4,096 tokens
(`_median_other`, float64 inside a block: 4,096 x 49 x 8 B = 1.6 MB); rows of a key that is not the file's partition
key read one row group at a time, the key column first (`_scan_rows`: G5, G6, L4, L5, L6, P4, P5); labels joined to
the shown rows only. Arrays are read with `array_rows` / `_array_points` (the needed row, column or points of a
memory map, copied, the map closed before return); the dossier of one entity never loads a D x G matrix: a gene
dossier reads one column (D float32) of each dd x gene array, a drug-dose dossier one row (G float32, 0.25 MB at real
width), a line dossier one column of `embed/gene_vectors.npy` per component shown.

## 8. Requests

| Request | To | State | Effect today |
|---|---|---|---|
| `surfaces-base--final` | surfaces-base (round 9) | open, standing | deletes the legacy readers once every part has landed |
| `surfaces-base--2` | contract (`tests/test_contract.py`) | open | `imports_resolve` FAIL on `tahoemap/review/tools.py:701` (function body of a legacy module: 7.2 says LEGACY) and `tests/test_windows.py:495` (inside the retired block: 7.2 says RETIRED); `test_surfaces_rules::review_remainder_imports` FAIL for the same reason |
| `surfaces-base--3` | harness (`tests/test_invariance.py`, `tests/test_inert.py`) | open | `test_invariance --dossier --force-run` raises TypeError for every gene (int token id as argv); `test_inert` has no `--dossier` mode |

## 9. Deviations from the spec text

1. `comparisons_section` imports `comparisons_view` with `importlib.import_module(f"{__package__}.comparisons_view")`
   inside the function instead of `from . import comparisons_view as CV` (R18). The behaviour is the same (ImportError
   gives `0 of 0 rows: comparisons not available`); a `from . import` of a module that does not exist yet is a FAIL
   of `test_contract.imports_resolve`.
2. Legacy G3 / G4 read the `atlas/effects` dd x gene arrays (`DD_z`, `DD_lfc`, the stored float32 q) for every
   drug-dose with z > 0 / z < 0, and join the `tables/drug_effects` columns (`n_lines_*`, `n_wells`, `lfc_vs_dmso`)
   where stored, instead of reading only the drug_effects rows (abs(z) >= 3 or q < 0.10) as the 1.2 legacy column
   says. The list is then complete and label-free like the converted `gene_dd`; the note names both files and which
   columns are stored only for the drug_effects rows.
3. `to_json(sections, head=None)`: the `--json` output is `{"entity": {kind, key, entity_id, label}, "sections":
   [...]}`; 2.1 names `to_json(sections)` only. The head makes a JSON answer self-describing; without `head` the
   function returns the spec form.
4. `to_markdown(sections, link=None, out=None)` and `to_console(sections, width, wide=False, out=None)`: the extra
   keyword gives the flag legend its rule values from `info.json["flag_thresholds"]` of the OUT (the registry's
   threshold accessors are forbidden in surfaces by `test_contract.ft_scan`).
5. Arrays absent from an output (for example `DD_z_unscaled`, `DD_lfc_W0`, `DD_call` before core converts) are named
   in the section note, not printed as empty columns; one q form per output (log10 q with its q text, or the stored
   float32 q of a legacy output).
6. `test_surfaces_rules::caps` checks "no flag changes rows" with a toy dense flag (registry, entry and flag unit
   patched in a temporary folder) instead of a rerun on the inert `random:1` output: in round 2 no flag unit exists
   and test_inert makes no such output.
7. Before core converts, the legacy entity keys come from `atlas/effects/genes.csv`, `drugdose.csv`, `lines.csv`, and
   the legacy `drug_rank` is the position of the drug in the sorted drug labels (core's keys replace it).
8. `source(out, unit)` (1.2) needs, besides the stamp's `contract` key, a stamp version above the stage's e1e107c
   version (`E1E107C_VERSION`, from contract 2.4: every converted stage sets a version above it). 1.2 says cli stamps
   `contract` for converted stages only, but contract 2.5 stamps it on every stage (cli's `stage_state` compares it),
   so the key alone does not tell an e1e107c output from a converted one (review F7). The contract holds; no request.
9. D1 of a legacy output does not merge the e1e107c `embed/drugs.parquet` (one row per drug: the dose its embed stage
   chose by its flag rule) and names that file and its dd in the note; 1.2 lists no legacy embed/drugs reader for D1,
   and D2 shows `embed/drugdoses.parquet` for every dose (review F6; REVIEW-DATA-DOCS-99, -108).
10. The legacy readers read rows by a key that is not the table's partition key one row group at a time
   (`_scan_rows`: statistics skip, key column first) instead of a whole-table read; rows by the partition key still go
   through `common.read_rows` (R10). This keeps the line dossier below the 2.5 bound (review F4).
11. The e1e107c module columns of a legacy `atlas/effects` (kind `module` in genes.csv: S_PHASE, G2M_PHASE, PROTEASOME
   scores after the tokens) are not tokens: they are not resolved, listed or counted, and the P1/P2 note names them
   (review F1; brief 3.6, R2). No `suite_list:` block shows them: the legacy output records no `with_suite_lists`.
12. L7 adds, for every component shown in its two lists (2 x n["components"] at most), two token lists (by
   `gene_vectors[:, j]` descending and ascending, then col) of n["components"] rows each (REVIEW-DATA-DOCS-130; review
   F3); 2.4 names the order (`component_gene_rank`) but not the number of lists.

## 10. Known limits

- No stage is converted in round 2, so every section runs its legacy reader; the converted path is tested only with a
  toy part (`legacy_and_converted`). Each source package tests its reader in its round (1.2).
- The dossier invariance (9 variants) and inert (4 modes) acceptances could not run: no converted stage, the harness
  TypeError and the missing `test_inert --dossier` (request surfaces-base--3). `run_id`'s equality across variants
  is untested for the same reason.
- Cross-reference sections print `0 of 0 rows: xref not run` (X2, X3, X6, X7) or `validate not converted` (X4,
  X8-X11) until their parts land; the C section prints `comparisons not available` until round 5.
- The truth's vehicle drug has no dossier on a legacy output (no vehicle row in the e1e107c tables); it comes with
  the converted `tables/drugs`.
- `specific_min_cpm` (L2 count) is declared by the lookups package (round 7); until then the L2 note says it is not
  declared and prints the count of tokens with a finite spec.
- The real-width memory bound (2.5) is measured by `test_surfaces_rules::peak_real_width` on a synthetic output in
  the legacy layout; `test_scale --dossier` (harness) runs only after a converted stage and is not run in round 2.
- Converted `relations/info.json` (30-space 3.5.4) declares no random-pair cos values; G8 prints any recorded key
  containing `random` and otherwise says they are not recorded.
- The remaining `tahoemap/review/` modules (vault's) import; `tools.py:701` names the deleted `dossier` inside a
  function and fails only when that function runs (vault deletes the module in round 6).

## 11. Review responses (fix step; details and evidence in `plan/reviews/surfaces-base.md`)

Each new or changed check FAILs on the delivered tree c119233a (6 of 6, run with the new test file) and PASSes on
the fixed tree.

| Finding | Answer | Change | Check |
|---|---|---|---|
| F1 (major) module columns listed as gene tokens | fixed | `_genes` keeps `kind == "gene"` rows; `_module_cols`, `_token_pos`; P1/P2 over token columns with the module columns named in the note; L2/L3 over G tokens; `gene col:1200` exits 1 saying it is a module column. dd "Bortezomib 5" P1: `25 of 596`, first col 597 (was 1200 PROTEASOME, of 597); L2/L3: `of 1,198` with no NaN | `kinds` (`_tokens_only`: 3 module cols, 216 P1/P2 sections, 36 L2/L3 sections) |
| F2 (major) twins of q and lfc_W0 missing | fixed | `_DD_ARRAYS` lists every corrected array with its twins (`lfc_raw`, `log10_q_*_unscaled`, `q_*_unscaled`), `DD_TWINS`, side filter by regex | `twins_beside` (34 pairs on a toy output with every converted array, and with two twins removed) |
| F3 (major) L7 tokens and L3 counts missing | fixed | `_component_tokens` (two lists per component shown; converted `component_gene_rank` as stored, legacy `included_cols`); `_l3_counts`; delivery rows corrected (section 2) | `line_lists` (3 lines, 60 component lists recomputed; toy rank array) |
| F4 (minor) line dossier 472 MB at real width | fixed | `_baseline` row groups into a float32 pivot, `_median_other` blocks, labels on shown rows, `_scan_rows` for keyed reads | `peak_real_width` (line 0.264 GB at G = 62,713; was 0.504 GB) |
| F5 (minor) -82, -89, -38 not done | fixed | G8 null numbers (`_relations_null`), G7 `min_responsive` / `min_active` (`_embed_params`), per-KIND docstring | `notes` |
| F6 (minor) G9 prints None; D1 flag-chosen dose without dd | fixed | `_min_module` (min_module_size, MIN_MODULE, e1e107c min_module, else `not recorded`); legacy embed/drugs not merged into D1, named with its dd in the note; legacy best_dd rule in the D1 note | `notes` |
| F7 (minor) dispatch ignores the writing stage | fixed | `_run` uses the part only when `source(out, sid) == "converted"`; `source` needs a version above `E1E107C_VERSION[stage]` (deviation 8) | `legacy_and_converted` (landed part with an e1e107c stamp: legacy reader; converted stamp: part; rule over 9 stages) |

Also corrected while checking the delivery rows against the code: REVIEW-DATA-DOCS-87 was described as "`array_rows`
for pairs not stored"; the dossier computes no non-stored pair cosine (section 2 now says so), and -100 now prints
the legacy best_dd rule in the D1 note.
