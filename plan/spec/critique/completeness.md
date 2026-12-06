# Critique, lens 'completeness'

Inputs read: `plan/brief.md`; `plan/spec/01-contract.md`; the area files `10-core.md` .. `80-harness-docs.md`; the ten
audits under `plan/spec/audit/`; the e1e107c code where a spec makes a claim about it.

## A. Checks that passed (no finding)

- Audit items: 1,909 item headings (`### <GROUP>-<n> —`) in the ten audits (CORE 145, DIRECTION 160,
  LOOKUPS-EXPLORER 242, MAP 151, REVIEW-DATA-DOCS 380, SPACE 119, TABLES 135, TESTS 238, VALIDATE-REFERENCE 147,
  VAULT 192; ids contiguous 1..max in every group). Disposition headings (`#### <id> — <KIND> — package \`p\``) in
  01-contract section 10 and the eight area files: 1,909, one per item, no duplicate, no disposition without an item.
  Items reported "not disposed" by the area writers: none; verified, none missing.
- Every e1e107c file outside `tahoemap/vault_seed/` and `tahoemap/review/` (82 files, `git ls-tree -r e1e107c`) is in
  the owner table of 01-contract 7.4 exactly once. Every new repository file the area files create is either in
  01-contract 7.3 or in a requested contract change: `tahoemap/tables_legacy.py` (tables C1),
  `tahoemap/space_legacy.py` (CS1), `tahoemap/mechanisms_legacy.py` (RX-C2), `tahoemap/data/flags/reference.json`
  and `docs/flags/reference.md` (RX-C1), `tests/test_harness.py`, `tests/retire/blocks.tsv`,
  `tests/requirements-test.txt` (HD-C1), `docs/surfaces.md`, `docs/files.md` (HD-C2). No file has two owners.
- Brief section 4 lessons: each is designed in, with a test, at these places:
  compare_outputs tie rule and whole-row multisets, never-compared files, counts by status, volatile keys by role,
  key mapping, sided pairs, identical-data tokens, xref by role / K rule, JSON without run facts, dd_key negative
  controls (80-harness-docs 2.2, 2.4, 2.6, 2.7 controls 1-16, 17.1 table; 01-contract 3.3.9 (c), 5.3, 5.6);
  ft_scan attribute / alias reads (01-contract 4.7); test_scale without temporaries (80 7.2; 01-contract 9.6);
  `__pycache__` absence (01-contract 1.10; 70-surfaces 9); toy `_parts.json` (80 1.3); memory maps closed, no D x G
  float64, row means over wells with a value, key tie-breaks, mem_need at the smallest chunks, partitioned readers,
  log10 q, no interpretation words (10-core 10.5, 20-tables 9.3, 40-comparisons 8.3); Krylov Rayleigh-Ritz copies
  (30-space 2.4.5, 2.6); flag text per chunk (20-tables 9.3, 40 8.3); level_pairs blocks and BH by a sorted copy
  (40 2.1, 2.11, 3.1); set_pairs streamed (60 2.6); xref keeps earlier parts' info/README blocks (01-contract 2.2,
  50 3.1); genotype result order and row groups (60 3.6: one array folder per kind, written in unit order), own
  permutation floor and exact enumeration decided (40 2.6 step 1, 8.3); one signed-map position per identical-data
  group (30-space 1.3); registry texts without words, no label glued to a word (50 7, 40 5); land check judges each
  model-name hit (01-contract 8.5 item 4); notes, bundles, frequent pushes (01-contract 8.1 step 3).

## B. Findings

### COMPLETENESS-1 — blocker — 70-surfaces.md 6.3 (`x` and `p` parts), 6.1, rule R9
Problem. The explorer drops information the e1e107c explorer showed, and omits twins that rule R9 of the same file
requires. Evidence: e1e107c `tahoemap/explorer.py` step B (lines 1422-1508, audit lookups-explorer AN-25) writes, per
token `x/NN/CCCCC.js`, the per-well arrays `w1` (W1.npy), `w2` (W2.npy), `wz` (Z.npy), `counts`
(tensor/well_counts.npy), `wpu` (posunc.npy), `poseff` (DD_poseff.npy), plate baselines (tensor/plate_base.npy) and
plate offsets (atlas/effects/plate_offset.npy). The converted `x` part (70-surfaces 6.3) holds only `lfc`, `z`,
`z_unscaled`, `poseff`, `n_cells`; the `pl` part keeps only "W1 and W2 medians over tokens per well". 6.1 lists
`W1.npy`, `W2.npy`, `Z.npy` as inputs but no part carries their per-(well, token) values. The user's binding request
(brief 1: "DO NOT HIDE INFO", "each drug's raw corrected info accessible") is broken for well-level data, and no
LOOKUPS-EXPLORER disposition removes these arrays. Twins: R9 requires `lfc` / `lfc_W0`, `log10_q_*` /
`log10_q_*_unscaled`, `call` / `call_unscaled`; the `x` part has no `DDL_lfc_W0` / `DDL_lfc_raw` (10-core 4.3) and the
`p` part has no `DD_lfc_raw`, `DD_log10_qup_unscaled`, `DD_log10_qdn_unscaled`, `DD_call_unscaled`, `DD_log10_pup`,
`DD_log10_pdn` (10-core 3.10).
Fix. In 70-surfaces 6.3 replace the `x` row by: `x (1 col)`: per-line `lfc`, `lfc_W0`, `lfc_raw`, `z`, `z_unscaled`
(D x L float16 from tensor DDL_lfc, DDL_lfc_W0, DDL_lfc_raw, DDL_z, DDL_z_unscaled; `ddl_value_clipped_float16` count
in meta); per-well `w1`, `w1_raw`, `w2`, `position_effect`, `z_well`, `z_well_unscaled` (N float32 from
atlas/effects W1, W1_raw, W2, position_effect, Z, Z_unscaled), `position_n_donors_used` (N int16), `counts` (N int64
from tensor/well_counts.npy); `plate_base` (P x L float32 from atlas/effects/plate_base.npy), `plate_offset` (P
float32), `line_center`, `line_scale`, `line_scale_source` (L, from tensor), `poseff` (D float32), `n_cells` (D x L
int16). Replace the `p` row's array list by: `lfc`, `lfc_W0`, `lfc_raw`, `z`, `z_unscaled`, `log10_p_up`,
`log10_p_down`, `log10_q_up`, `log10_q_down`, `log10_q_up_unscaled`, `log10_q_down_unscaled`, `call`,
`call_unscaled`, `poseff` (G each). Add the bytes to 6.7 (per token: N x (6 x 4 + 2 + 8) B + P x L x 4 B + 3 x
L x 4 B + 2 x D x L x 2 B more than now; at REAL_DIMS about 3.1 GB more in the data volumes) and to `need()`. Add to
6.4: the gene page tab "wells" shows the per-well arrays by plate grid, with the vehicle mark, all N wells. Test:
`test_explorer_rules::x_part_units` (decoded x and p parts equal the source arrays bit for bit for planted tokens,
twins included).

### COMPLETENESS-2 — major — 70-surfaces.md 6.3, 8.1 (`test_explorer_rules`)
Problem. No rule or test makes the explorer show every stored unit; many converted output files reach no explorer
part, and only their file names appear in `d/files.js` ("the unmapped files listed in full"). Files absent from every
part of 6.3 (checked against the part list): `atlas/effects/drugdoses.parquet` (replicate_r, context means and
maxima, n_sig_genes and twins), `atlas/effects/{genes,lines,plates,vps,wells}.parquet` columns beyond the `pl` wells,
`atlas/effects/composition_shift.parquet`, `atlas/effects/{A,A2,zA,VA,beta,rcor,beta_n}.npy` (well x line),
`atlas/effects/plate_scale_gene.npy`, `plate_ratio_gene*.npy`, `slot_median.npy`, `atlas/sample_map.csv`,
`atlas/well_position_check.csv`, `tables/drugdoses.parquet`, `tables/well_pairs.parquet`, `tables/dd_pairs.parquet`,
`embed/components.parquet`, `embed/contexts.parquet`, `embed/broad_components.parquet`, `embed/drugdoses.parquet`,
`relations/fdr_curve.csv`, `xref/effects/{list_members,modules,module_drugdoses,module_covariates}.parquet`,
`xref/effects/cc_pred.npy`, `xref/crossref/{drug_pairs,read_sharing_pairs}.parquet`,
`xref/genotype/{definitions,units,organ_groups,organ_dd,cset_records}.parquet` and the arrays of
`xref/genotype/{response,baseline,cells,selectivity}/`, `validation/{sets,set_pairs,enrichment,arm_gene_list_cos,
classes,module_classes,drug_class_check,unit_list_tests}.parquet`, `validation/set_dd_*.npy`,
`validation/metrics.json`. The e1e107c explorer showed the validation tables of its time (AN-24 `a_val`: control sets,
drug_moa, module_enrichment, opposite_pairs, line_controls, well_position_check, metrics) and the per-drug-dose
abundance arrays (`a_ddarr`). `rows_complete` only checks rows of the parts that exist.
Fix. (1) Add to 70-surfaces 6.3 the parts: `dd` part `p` gains `ddrow` (atlas/effects/drugdoses and tables/drugdoses
rows of the dd), `ddpairs` (tables/dd_pairs rows with the dd on either side); `pl` gains `wrows` (atlas/effects/wells
rows and composition_shift rows of the plate's wells, sample_map rows) and `wpairs` (tables/well_pairs rows of the
plate); `l` gains the well x line arrays A, A2, zA, VA, beta, beta_uncorrected, rcor, rcor_uncorrected, beta_n at
the line (N each); new kind `xu` (`xr/u/{geno_unit // 100:02d}.js`, data family): units, definitions, cset_records
rows and, per unit, the response / baseline rows (G) and cells / selectivity rows (D) of `xref/genotype/`; `xg` gains
list_members rows of the cols; `xm` gains `xref/effects/modules`, `module_drugdoses`, `module_covariates` rows of the
module and `validation/enrichment`, `arm_gene_list_cos`, `module_classes` rows of the module; new kind `xv`
(`xr/v/{name}.js`): `validation/sets`, `set_pairs` (by list), `classes`, `drug_class_check`, `unit_list_tests`,
`metrics.json`, `organ_groups`, `organ_dd`; `meta` gains `embed.js` (components, contexts, broad_components,
embed/drugdoses rows) and `fdr.js` (relations/fdr_curve.csv). (2) Add the rule R19 to section 1: "Every unit of every
FileSpec of a converted stage, except roles `run_fact` and `text`, is shown by at least one explorer part, or the file
is listed in `d/files.js` with its bytes, the reason it is not shown (only: size above `data_volume_max_mb` with the
option that would include it) and its OUT path." (3) Add `test_explorer_rules::units_reachable`: for the merged schema,
each such unit maps to an `INNER_SPECS` unit of a part (by source path and column) or to a `files.js` entry with a
reason; FAIL otherwise, with the count of units by status.

### COMPLETENESS-3 — major — 70-surfaces.md 3.2, 3.3, 6.3, 6.4 vs 60-validate-genotype.md 9.3 and section 11
Problem. Dispositions written in 60-validate-genotype assign work to vault and explorer-export (packages specified in
70-surfaces), and 70-surfaces does not design it in (none of these ids occurs in 70-surfaces): VAULT-47, -91, -138,
-139 (line notes show `xref/genotype` definitions and units with their numbers), VAULT-103, -154 (arm tokens x lists
from `validation/arm_gene_list_cos.parquet`, k of N), VAULT-117 (organ tables from `xref/genotype/organ_groups.parquet`
and `organ_dd.parquet`), VAULT-152, -155, -156 (list overlaps, read-sharing counts, chrY counts as one xref block),
VAULT-08, -115, -121, -167 (suite-list blocks keyed by dd); LOOKUPS-EXPLORER-172 and TESTS-195 (gene page group
contrasts from `xref/genotype/response/` and `baseline/` unit rows), LOOKUPS-EXPLORER-202 (line page lists records,
definitions and units), DIRECTION-140 (pages read `validation/unit_list_tests.parquet` and, with the option,
`validation/line_controls.parquet`). 70-surfaces 6.3 `xl` reads only `xref/genotype/lines, organs, records`; the vault
note table (3.2, line 365) shows only `validation/module_organs.parquet` for organs; X8 (2.4) shows lines and records
only. 70-surfaces 13.1 cites "60-validate-genotype 9.3" only for `modules.csv`, `module_organs.parquet`, `info.json`
and `xref/genotype/*`.
Fix. In 70-surfaces: add section X9 "Cross-reference: genotype definitions and units" (rows of
`xref/genotype/definitions.parquet` and `units.parquet` with the line on a side; per unit n_q_lt_<kind> and the first
`vault_n_units` response rows by log10_q, k of N) used by the vault line note (3.2) and the dossier line sections
(2.4); add X10 "Cross-reference: organ tables" (`organ_groups` rows of the module / unit, `organ_dd` rows of the dd)
to the module, line and drug-dose notes; add X11 "Cross-reference: arm tokens and lists" (`arm_gene_list_cos.parquet`
rows of the module's arm tokens, first `vault_n_members` by mean_cos, k of N) to the module note; the explorer parts
of COMPLETENESS-2 (`xu`, `xv`, `xm`) and a gene-page block "Genotype units" that reads the unit rows of the token
from `xu` (no group mean computed on the page). Add each of the 21 ids above to 70-surfaces 14 as "(disposed in
60-validate-genotype 11; designed here in <section>)". Tests: `test_vault::genotype_units_block`,
`test_explorer_rules::genotype_parts` (decoded unit rows equal the source rows).

### COMPLETENESS-4 — major — 30-space.md 3.1, 10-core.md 3.12, 50-reference-xref.md 4.3; 01-contract.md 8.1
Problem. Requests written into the area specs address packages that build in an earlier round, and the target specs
do not contain the change. 01-contract 8.1 step 1: "open requests addressed to a package that has not started are
appended to its spec input". At spec time no package has started, yet:
- `lookups--1` (70-surfaces 13.1, 5.2, LOOKUPS-EXPLORER-59): `relations.pair_cos(unit_a, unit_b) -> float` and
  `relations.fdr_at(curve, abs_cos) -> float` as public functions; 30-space's relations API (lines 572-577) has
  `partner_table`, `fdr_curve`, `half_rule_code`, `flag_pairs` only. Lookups (round 7) needs them for
  `test_lookups::pair_equals_relations`; space lands in round 4.
- `xref--1` (50-reference-xref 8.6): `atlas_core.token_set_need(dims, n_sets, memory_gb) -> dict[str, int]`; 10-core
  3.12 defines only `token_set_effects`. Xref (round 5) needs it for its `need()` and `test_scale --stages xref`.
- `validate-genotype--1` (60 9.2): `xref/effects/cc_pred_W0.npy`; 50-reference-xref 4.3 writes `cc_pred.npy`,
  `cc_share.npy`, `cc_share_W0.npy` only, and the request is planned as a round-6 amendment, after validate's own
  build needs it (VALIDATE-REFERENCE-27).
Fix. Append to 30-space 3.1 (relations): `def pair_cos(unit_a: np.ndarray, unit_b: np.ndarray) -> float` (float64 dot
of the two float32 unit rows, the formula of 3.4.1) and `def fdr_at(curve: pd.DataFrame, abs_cos: float) -> float`
(the curve lookup of 3.4.4: the fdr of the largest curve cut <= abs_cos; 1.0 below the first cut), both pure, with
`test_relations_rules::pair_cos_equals_table` (every stored pair bit-equal). Append to 10-core 3.12:
`atlas_core.token_set_need(dims: common.Dims, n_sets: int, memory_gb: float) -> dict[str, int]` returning the
holds of `token_set_effects` at the smallest chunk, with `test_core_rules::token_set_need_bound` (measured RSS of a
one-set call <= 1.10 x the sum + 0.10 GB). Append to 50-reference-xref 4.3: `cc_pred_W0.npy` (axes dd, gene; float32;
role xref; twin_of cc_pred; the prediction of 4.2.3 step 4 from the `_W0` pass) with its disk bytes (283,956,364 B at
REAL_DIMS) and `test_xref::cc_pred_w0`; change the request table rows of 70-surfaces 13.1, 50-reference-xref 8.6 and
60 9.2 to "spec input (applied in the target's own build)".

### COMPLETENESS-5 — major — 10-core.md 9 (analysis description), 80-harness-docs.md 12.2
Problem. Brief 1: "describe all that can be considered as analysis done within the suite." The core analysis text
that method.md copies verbatim (80-harness-docs 12.1 item 2) omits analyses that effects computes and writes:
replicate agreement (`replicate_r`, `replicate_n_genes`, `replicate_n_pairs`; 10-core 3.7, audit core AN-24); the well
context (`umi_per_cell`, `genes_per_cell`, `cells_log2_vs_plate`, `umi_per_cell_log2_vs_plate`,
`genes_per_cell_log2_vs_plate`, the plate-row medians `row_*_log2` with `n_row_peers`, `cells_log2_minus_row`;
10-core 3.3 step 6, AN-15); the drug-dose context means and maxima (`cells_log2_vs_plate_max_used_well`,
`cells_log2_minus_row_max_used_well`, `cells_log2_max_higher_dose`; 3.7); `DD_poseff` (3.7); the well position
check (`slot_purity`, `slot_top_tied`, `well_position_check.csv`; build 2.2); the label-free keys and data digests
(C3.3; 80 12.2 only links C3.3). The effects row of 80-harness-docs 12.2 lists none of these.
Fix. Append to 10-core 9 the paragraphs: "**Replicate agreement.** For a drug-dose with at least 2 used wells: the
REPLICATE_TOP (500) tokens with the largest |DD_z| (ties at the cut by token key, counted); for each pair of used
wells the Pearson r of their Z over these tokens when at least REPLICATE_MIN_N (10) values are finite in both and
both standard deviations are > 0; `replicate_r` = mean of the pair r's." / "**Well context.** Per well: cells, UMI
per cell and genes per cell, each as log2 of the value over the median of the plate's non-vehicle wells; the median of
that value over the other non-vehicle wells of the same plate row with a value (`row_*`, NaN without one, `n_row_peers`
written); `cells_log2_minus_row`. Per drug-dose: their means over the used wells, the maxima over used wells, and the
maximum over the drug's higher concentrations." / "**Position check.** The well position of a sample is the barcode
field value shared by most cells; `slot_purity` = top / sample cells, ties written; `well_position_check.csv` gives
per field the median and minimum purity and duplicate positions." / "**Keys.** Every entity gets a label-free index
(C3.3): tokens by reads_total descending then a 128-bit data digest; identical data form a tie group." Add these four
names to the effects row of 80-harness-docs 12.2 and a check to `test_docs::analysis_inventory`: every Param of
`schema_parts/core.py` with stage build/effects/tensor is named in method.md.

### COMPLETENESS-6 — major — 01-contract.md 2.2, 7.3; 10-core.md 2.3; 80-harness-docs.md 18.4 (HD-C12)
Problem. Files the suite writes into OUT have no FileSpec in any spec, so `schema_complete` (01-contract 5.2: "Exactly
one FileSpec matches each file") and compare_outputs (EXTRA) fail or skip them:
- `hf/metadata/{gene_metadata,sample_metadata,cell_line_metadata,drug_metadata}.parquet`: written by a streamed build
  (e1e107c `stream.py:220-226, 256` `fetch_metadata(os.path.join(hf_dir, "metadata"))`); 10-core 2.3 declares only
  `hf/file_plates.json`.
- `atlas/reused_from.json`: written by cli `--reuse-atlas` (e1e107c `cli.py:70, 429`).
- `.not_tahoe_input`: written into OUT by `common.mark_output` at every cli call (e1e107c `common.py:98-104`,
  `cli.py:869`).
- `console.log`, `.job.pid` (the `tahoe` launcher, e1e107c `tahoe:52-53`), `.pipeline.lock` (e1e107c
  `common.py:628`): listed in 01-contract 2.2 row "all" but 7.3 says `schema_parts/contract.py` holds only stamps,
  `run_options.json` and key tables.
HD-C12 names `run.log` (written: `cli.py:876`) and `RUN_REPORT.md`, which e1e107c never writes into OUT (it is an
`export --include` file of the test base: `tests/test_export.py:204`, `cli.py:195`).
Fix. Add to 10-core 2.3: item 7 `hf/metadata/*.parquet` (kind parquet, `when="stream"`, `columns=(Col("*"), )` per
RX-C6: a verbatim copy of the source table; schema_complete checks presence and row count), role of the units label /
design as the source FileSpec of the data folder. Add to 01-contract 7.3 contract part: FileSpecs for
`atlas/reused_from.json` (json; `source`, `how`: run_fact; `required=False`, `when="reuse_atlas"`),
`.not_tahoe_input` (txt, `text_rule="exact"`, run_fact), `run.log`, `console.log` (txt, run_fact, excluded from
compare), `.job.pid`, `.pipeline.lock` (txt, run_fact, `required=False`). Replace HD-C12's list by these files and
drop `RUN_REPORT.md` from it.

### COMPLETENESS-7 — minor — 50-reference-xref.md 2.5, 4.3; 60-validate-genotype.md 3.7; 01-contract.md 5.1
Problem. Columns use dtypes that `schema.DTYPES` lacks and no contract change asks for them: `cols_matched_by
list<int8>` (50-reference-xref 2.5 line 368 and 4.3 line 639) and `n_low_gene_record_by_type`,
`n_other_gene_record_by_type` `list<int16>` (60 3.7 line 961, `cset_records.parquet`). `test_contract.schema`
rejects them.
Fix. Either add a contract change "DTYPES gains `list<int8>` and `list<int16>`" to 50-reference-xref's contract
changes (section 13, RX-C11) and 60-validate-genotype 10 (CV6), or declare the three columns `list<int32>` in both
files.

### COMPLETENESS-8 — minor — 60-validate-genotype.md 10 (CV5); 80-harness-docs.md 2.1, 2.5
Problem. CV5 and harness 2.5 rely on `FileSpec.text_label_rules` ("RULE when the FileSpec declares
`text_label_rules`"), but 01-contract 5.1 `FileSpec` has no such field and no listed contract change adds it (HD-C3
adds only the `compare_text` argument).
Fix. State in CV5: "FileSpec gains `text_label_rules: tuple[str, ...] = ()` (LabelRule names; text kinds only;
`test_contract.schema` checks each name is a LabelRule)", and list it in the contract-change summary beside RX-C4
`row_rule` and core 11.1 `certified_by`.

### COMPLETENESS-9 — minor — 60-validate-genotype.md 9.3 and 11.7 (REVIEW-DATA-DOCS-58, -77, -115, -119, -120)
Problem. These five dispositions and the 9.3 bullet say "The dossier is deleted by surfaces-base (D3, round 2)". Brief
D3 keeps the numeric dossiers and brief 3.5 moves them to `tahoemap/surfaces.py`; 70-surfaces 2 builds them, and its
line sections show genotype as X8 (70-surfaces 2.4). Only the file `tahoemap/review/dossier.py` is deleted.
Fix. Rewrite each of the five dispositions: "The numeric dossier moves to `tahoemap/surfaces.py` (70-surfaces 2); its
TP53 / genotype / organ text leaves the numeric rows and is shown as the cross-reference block X8 (and X9 of
COMPLETENESS-3) after the numbers, read from `xref/genotype/`." Rewrite the 9.3 bullet the same way.

### COMPLETENESS-10 — minor — all area files; 01-contract.md 8.1 step 1; 80-harness-docs.md 11.4
Problem. 183 dispositions name a package whose spec is in another area file; 173 of them are not mentioned in that
package's file (20-tables -> docs 14, xref 4, explorer-export 4; 30-space -> docs 18; 40-comparisons -> xref 7, docs 8,
lookups 4, explorer-export 3, contract 2; 60-validate-genotype -> vault 15, docs 11, explorer-export 6, map 4,
surfaces-base 4, space 3; 80-harness-docs -> surfaces-base 31, comparisons 15, vault 10, explorer-export 6, map 2,
contract 1, core 1). A builder that reads only `plan/spec/<nn>-<package>.md` (8.1 step 1) misses them. One conflict:
REVIEW-DATA-DOCS-200 is disposed to package `xref` in 40-comparisons, while 80-harness-docs 11.4 gives it to docs
through request `comparisons--2`.
Fix. Add to 01-contract 8.1 step 1: "A package's spec input is its area file section plus every disposition, in any
area file, whose heading names the package; the split step copies them into `plan/spec/<nn>-<package>.md` under
'Dispositions written in other area files'." Change REVIEW-DATA-DOCS-200 in 40-comparisons to package `docs`
("DESIGN.md:355-357 control list lines removed by request `comparisons--2`; the lists are xref suite lists").
