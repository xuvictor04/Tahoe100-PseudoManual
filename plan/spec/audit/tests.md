# Audit, group 'tests': tests/ and tahoemap/PORT_MANIFEST.tsv

Base: branch `finalized`, commit e9ae868 (= e1e107c plus plan/). Files read completely, line by line:
`tests/make_synthetic_tahoe.py` (1,768 lines), `tests/tahoe_meta_snapshot.py` (408), `tests/checks.py` (2,433),
`tests/run_tests.py` (283), `tests/pipeline_with_fixtures.py` (97), `tests/test_port.py` (77),
`tests/test_direction.py` (2,124), `tests/test_mechanisms.py` (266), `tests/test_tables_rules.py` (281),
`tests/test_relations_rules.py` (329), `tests/test_validate_rules.py` (294), `tests/test_fix_back.py` (445),
`tests/test_surfaces.py` (1,490), `tests/test_explorer.py` (966), `tests/test_explorer_browser.py` (2,080),
`tests/test_export.py` (925), `tests/test_windows.py` (1,008), `tests/test_review.py` (3,888), `tests/__init__.py`
(empty), `tests/fixtures/direction_v2_seed0.tsv` (507 lines), `direction_v5_seed0.tsv` (892), `direction_v6_seed0.tsv`
(892, same rows as v5), `tests/fixtures/reference_cache/chembl_drugs.json` (135,998 B),
`tests/fixtures/reference_cache/Homo_sapiens.GRCh38.112.gtf.gz` (7,094 B, 295 gene records) and
`tahoemap/PORT_MANIFEST.tsv` (126 lines). Code under test was opened where a check's meaning depends on it
(`tahoemap/cli.py` `--truth`, `validate.py` truth readers, `reference.py` `tahoe_note`).

Real size used for every size statement (brief section 2): G = 62,713 gene tokens, Dn = 1,132 drug-doses, L = 50
lines, 14 plates x 96 wells. One float32 Dn x G array = 284 MB; one bool Dn x G array = 71 MB; one int64 Dn x G array
= 568 MB; one float16 G x Dn x L tensor = 7.10 GB (3.55e9 values). The synthetic seed-0 run of run_tests.py has 1,198
gene columns, 282 drug-doses, 18 lines, 7 plates (6 regular + plate13).

Every test file is a script with its own `check`/`report` helper; none uses pytest. Status words: PASS, FAIL and, in
most files, WARN (a returned string "warn"). The suite has no test of brief 3.7's harness (invariance, inert, scale,
contract); the items below name what each existing test asserts against the rules A1-A6 and D1-D5, and what the
harness must add.

---

# Part 1. Analysis inventory

Notation: `ds` = the generator's `Design`; `truth` = `ground_truth.json`; `OUT` = a finished pipeline output;
`DD_x` = `OUT/atlas/effects/DD_x.npy`; `DDL_x` = `OUT/tensor/DDL_x.npy`; gK = gene columns. Seeds are written as the
`np.random.default_rng` argument.

## A. tests/make_synthetic_tahoe.py (synthetic Tahoe-shaped input)

### TSI-01 Constants and gene sets (make_synthetic_tahoe.py:63-314)
- Gene lists by symbol: PANEL (69-71, 37 symbols incl. TRIM72), EFFLUX_PANEL (74), ANCHORS (75), CONTEXT (76-85,
  7 sets), P53_ACTIVITY (86), S_GENES / G2M_GENES (89-95, Tirosh 2016 lists, comment "same definitions as
  tahoe_mtap_gankyrin.py"), PROTEASOME_RE `^(PSMA[1-7]|PSMB[1-7]|PSMC[1-6]|PSMD[1-9]|PSMD1[0-4])$` (96),
  PROTEASOME_EXCLUDE {PSMD5, PSMD9, PSMD10} (97).
- Design: DOSES [0.05, 0.5, 5] uM, DOSE_SCALE {0.05: 0.05, 0.5: 0.4, 5: 1.0}, DMSO = "DMSO_TF", FIRST_SAMPLE 1495,
  LIB_BASE 1101, ROWS_PER_FILE 8000, ROW_GROUP 1000 (99-106); LINE_DESIGN 18 lines with abundance, library factor,
  PSMD10, ACSL4, G2M fraction (112-130); MTAP_NULL, GSDME_SILENCED, CASP1_ABSENT, IL1B_EXPRESSING (132-135);
  ABCB1_HIGH, ABCG2_HIGH, PUMP_HIGH_CPM 1600, PUMP_HIGH_SD 0.3, PUMP_AMBIENT_CPM 15 (137-141).
- Planted drugs: NFE2L2_LEVEL, NRF2_ACTIVATORS, NRF2_EXTRA {Bortezomib: 1.6}, NRF2_AMP 1.3, NRF2_GAIN 0.8,
  NFE2L2_SELF 1.8, NRF2_DOSE {0.4: 0.7}, NRF2_EXT_N 25, NRF2_EXT_FOLD, GLUCO_NULL_LINES 6, GLUCO_NULL_X 0.25 (143-164);
  PLANTED_DRUGS (17), HDAC, MTORI, GLUCO, STATINS, CDK46, FAILED_DRUG "Allantoin", TRAILING_SPACE {"Erdafitinib"},
  ARTIFACT_WELLS {H1: MTAP x1.6, D10: PSMD10 x1.5, A12: CHAC1 x1.5}, PLATE2_DMSO {PSMD10: 0.6, CDKN1A: 0.65}
  (167-182).
- Traps: NOISY_MULT 3.0, UNRELIABLE_PLATE "plate13", P13_ROW_DOSE, P13_DMSO B11/B12, COLOC_X Dinaciclib, COLOC_Y
  Pyridoxine, COLOC_DOWN (14 genes, x0.35), COLOC_UP (10, x2.5), COLOC_TFRC 0.35, COLOC2_WELLS (12 wells),
  COLOC2_DOWN (12, x0.3), COLOC2_UP (10, x3.0), REF_DRUG Bestatin H10 0.05 uM, COMP_DRUG 8-Hydroxyquinoline (fold 30,
  N 4), ROW_LOSS_ROW E x0.33, LOWDOSE_LOSS Ranolazine x0.35, RESERVED (184-222).
- Second-wave plants: PLANT_STREAM seeds 1101-1110 (225); NB_UP (40, x2.5), NB_DOWN (20, x0.4), NB_COPY 0.7,
  NB_COPY_ONE 1.0, NB_DOSE 0.5, NB_TOP_DOSE 5; TL_DRUG Harringtonine, TL_UP (12, x2.0), TL_DOWN (6, x0.6),
  TL_TP53WT (3, x2.0), TL_TP53WT_DOSES (0.5, 5); TOP2_DRUGS (4), TOP2_FOLD 3.0, alt 2.0, dose 5; PROMISC_GC_FOLD 6.0,
  weak 1.3, N 20; KRAS drug Trametinib (0.05, 0.5) N 70 fold 0.15, other lines 0.9 (comment ties it to
  tables.SEL_MIN_GENES 20); ONE_DRUG Bergenin 5 uM N 60 fold 6.0; PROG_N 12, POOL 8, ABSENT 6, FOLD 2.5; P53_FALL
  TIGAR under Panobinostat / Belinostat 0.5 (alt 0.85); LINEAGE_N 6, LINES 3, CPM 240, LN 3.0; TWIN_N 6;
  PLANT_GENES_FIRST (228-279).
- Levels: LEVELS dict (CPM, sd) per named gene incl. "TRIM72": (0, 0.0) (283-296); CONTEXT_LEVEL (600, 0.5),
  CYCLE_LEVEL (300, 0.35), PROTEASOME_LEVEL (1800, 0.25), S_PHASE_UP 2.5, G2M_PHASE_UP 3.0, PSMD10_G2M_UP 1.25,
  FILLER_SD 0.7 (304, comment: nearly every filler gets >= ~200 CPM), GSDME_SILENT 0.08, GSDME_REEXPRESS
  {Decitabine: 12, 5-Azacytidine: 6}, LEVEL_SLOPE -1.8 (297-314).
- Output: none (module constants).

### TSI-02 Design (`Design.__init__`, make_synthetic_tahoe.py:345-424)
- Inputs: args (seed, plates, lines, cells, genes); `tahoe_meta_snapshot` CELL_LINE_ROWS, DRUG_COLUMNS, DRUG_ROWS,
  NAMED_GENES.
- rng = default_rng([seed, 1]); lines = first `--lines` of LINE_DESIGN; tp53_wt = lines with no TP53 row in the
  snapshot's driver metadata (`rows_of(n, "TP53")`, 363-366); CDKN2A-deleted and other groups by driver rows;
  abundance / 1.15; S fraction 0.8 x G2M + 0.05.
- Genes = named genes + SYNTH0001.. fillers up to `--genes` (default 1200); Ensembl ids `ENSG9{i:010d}`; token ids
  consecutive from 3; minimum genes 127 + 14 + 10 + 4 + 30. Sets by symbol membership; PROTEASOME by PROTEASOME_RE
  minus PROTEASOME_EXCLUDE.
- Drugs = PLANTED_DRUGS + sorted(filler names) (417), asserted to be 94; drug rows from DRUG_ROWS (413-414).

### TSI-03 Plate layout (`make_layout` 426-473, `coloc2` 475-503, `plate13` 505-532)
- Plates: `--plates` regular (default 6) + plate13; plate dose = DOSES[p * 3 // P]; failed plate = first 0.5 uM plate,
  noisy plate = last 5 uM plate (when >= 2), row-loss plate = first 5 uM plate.
- Drug slots: base = rng.permutation(n), stride 17 per plate (gcd(17, n) == 1); row drugs = sorted(rng.choice(sorted
  (inert), 12)); DMSO in slots 95, 96 (H11, H12); duplicate drugs; COLOC2 wells; plate13 rows by dose, labels shuffled
  by a derangement (up to 1000 tries), a strong reference signature swapped.
- Output: ds.layout (plate, slot, drug, conc, biology).

### TSI-04 Baseline expression (`baseline` 534-578, `efflux_counts` 580-593)
- Formula: B[l, g] = ln(level CPM) + sd x N(0, 1); proteasome / cycle / context genes lognormal around their level;
  fillers fw = exp(0.7 x N) scaled so that fillers sum to 1e6 - named total, sd 0.4; level 0 -> -inf (TRIM72);
  knockouts (MTAP_NULL, CASP1_ABSENT ...) -inf; GSDME x0.08 in silenced lines; IL1B only in IL1B_EXPRESSING.
- Efflux side columns: Poisson(cpm / 1e6 x total) with PUMP_HIGH_CPM 1600 in ABCB1_HIGH / ABCG2_HIGH lines, else 15.
- Output: ds.B (L x G float64), efflux counts per cell.

### TSI-05 Drug effects (`effects` 595-718)
- E[D, L, G] float32 log2 change (597; at G = 62,713 and 18 lines: 94 x 18 x 62,713 x 4 B = 424 MB); AB[D, L] log2
  cell-number change; LIB log2 library change.
- Named plants (608-668): TOP2/DNA damage drugs P53_ACTIVITY x2.0 (wt), CDKN1A x3.0, MDM2 x2.5, x1.1 altered, AB
  lg(0.6)/lg(0.9); Dimethyl fumarate NRF2 core x2.0, HMOX1 x4, SLC7A11 x2.5; Artesunate; Bortezomib proteasome x1.8,
  HSF1 x3.0, ISR x2, TOX lg(0.3), LIB lg(0.6); Paclitaxel G2M x1.8; Pemetrexed AB lg(0.5) in MTAP-null lines;
  Ixazomib AB = LEVEL_SLOPE x rank(PSMD10) / (L - 1); Imiquimod NFKB x2.0, IL1B x3.0; Dinaciclib LIB lg(0.65), MDM2
  x0.5; Doxorubicin TOX = lg(0.4) - lg(mean AB).
- Extra sets (670-718): COMP genes = top COMP_N fillers by median B (stable argsort); HDAC_UP 40 / HDAC_DOWN 25 /
  RIBI 40 / GLUCO 10 / CHOL 12 picked by rng.permutation; line_strength exp(0.35 N); HDAC +1.0 s / -0.8 s; MTORI
  RIBI -0.5 s, proteasome lg 0.85; GLUCO 1.3 s; STATINS 0.85 s; CDK46 S+G2M x0.6; private effects for 22 fillers:
  sorted(rng.choice(others)), n ~ U{8..30} genes, eff U(0.6, 1.4) x sign.

### TSI-06 Direction plants design (`direction_design` 720-784)
- Inputs: NFE2L2_LEVEL, line profiles, organ names from the snapshot.
- Xb = standardised log2(1e6 x profile + 1); U = top 3 SVD components; Cm = [1, organ dummies (sorted organ names),
  U]; residual maker H; cf = sqrt(abund x libf) / mean; driver groups of size 3..L-3; rng [seed, 31]; 4000
  permutations; reject |drv @ w / L| > 0.3; score = sum(w^2 (cf - 1)^2) / sum(w^2) + 0.02 max|w|.
- nrf2 multiplier 1.3 x max(0.1, 1 + 0.8 z); nrf2_ext = first 25 COLOC2 genes; gluco_x = first GLUCO SYNTH gene.
- Output: ds.nrf2_m, nfe2l2_f, nrf2_targets, nrf2_ext, gluco_x, gluco null lines.

### TSI-07 Second-wave plant choice (`new_plants` 786-846, `neighbour_trio` 848-889, `reference_line_sets` 891-907,
`_max_jaccard` 909-914, `programme_sets` 916-937, `lineage_set` 939-952, `phase_profiles` 954-966)
- moa = drug metadata 'moa-fine' or "unclear" (822); remaining drugs sorted by (moa != "unclear", not pure, name)
  (824); lineage drugs = 3, programme drugs = 3 taken in that order; kras_g12 lines = driver rows KRAS with a p.G12
  change; neighbour trio: Chebyshev distance 1 on the plate, key (tier, -nb, -nc, a, b, c) with names as last tie
  keys; copy factor NB_COPY when the pair shares every plate of the dose, else NB_COPY_ONE.
- Reference line sets = planted groups + driver gene sets ('any' + Driver_Mech_InferDM) of size 2..L-2; programme
  sets: all C(L, 8) pools, subsets C(8, 6) sorted by (max Jaccard, tuple), first 12; lineage set: 3 lines outside the
  small groups minimising max Jaccard.
- Phase profiles: S x2.5, G2M x3.0, PSMD10 x1.25 in G2M, renormalised.

### TSI-08 Per-well plants (`direction_plants` 968-1007, `extra_plants` 1009-1083)
- direction_plants: rng [seed, 900 + p, slot]; NRF2 activators raise NFE2L2 by 2^(s log2 1.8); targets by a factor;
  binomial thinning (fold < 1) or Poisson addition (fold > 1); GLUCO null partners 2^(s E (0.25 - 1)); gluco_x reads
  ambient only in its null lines.
- extra_plants: rng [seed, PLANT_STREAM[name], p, slot]; redraw = Poisson(lib x ((1 - amb) own + amb x ambient));
  plants a (neighbour copy), b (translation drug), c (TOP2 at 5 uM: x3.0 wt, x2.0 else), d (promiscuous GC), e (KRAS
  G12 selective), f (one dose only), g (programme PROG_FOLD^s), h (TIGAR fall P53_FALL^s), i (lineage exp(s x 3.0)).

### TSI-09 Count simulation (`simulate_plate` 1085-1220)
- rng [seed, 100 + p]; efflux rng [seed, 850 + p]; COLOC2 rng [seed, 500 + p, slot].
- Per plate: noise x NOISY_MULT on the noisy plate; plate_cells, plate_lib exp(0.08 N); plate_gene 0.04 N(G).
- Per slot and line: lam = cells x abund x plate_cells x exp(0.15 N) x 2^(s (AB + TOX)); failed well x0.03; row loss
  x0.33; low-dose loss x0.35; n_l ~ Poisson(lam).
- Per cell: lnB = B + ln2 s E + plate_gene + 0.08 N(G) + 0.05 N(L, G); artifact wells + ln f (non-DMSO); plate2 DMSO
  PSMD10 x0.6, CDKN1A x0.65; phase by u; library lib = max(200, 1000 libf plate_lib well_lib drug_lib x exp(0.35 N -
  0.35^2 / 2)); ambient fraction U(0.08, 0.14); rate = lib ((1 - a) Pc + a amb); counts C ~ Poisson (float32, dense
  n x G per well).
- Barcodes: sorted choice of 192 x 192; per (well, line) sums S = onehot @ C; sums_de, tot, ncell, line_sum,
  line_sum_dmso kept per plate (1105-1109: line_sum L x G float64).
- Output: per-plate dict (cells CSR, wells, sums).

### TSI-10 Data files (`write_plate_files` 1226-1286, EXPR_SCHEMA 1214-1220, `sample_name` 1222-1224)
- Each row: genes list<int64> starting with token 1 and expressions list<float32> starting with -2.0 (sentinel);
  drug, sample `smp_{1495 + 96 p + slot - 1}`, BARCODE_SUB_LIB_ID `{slot:02d}_{v//192+1:03d}_{v%192+1:03d}-lib_{lb}`,
  cell_line_id, moa-fine, canonical_smiles, pubchem_cid (str(float(cid))), plate; DMSO_TF rows have no drug metadata.
- ROWS_PER_FILE 8000 rows per file, row groups of 1000, snappy; files `data/train-{i:05d}-of-{N:05d}.parquet`.

### TSI-11 Pseudobulk table (`bh_rows` 1288-1298, `pseudobulk_table` 1300-1365)
- Per drug well and line vs the plate's pooled DMSO wells: ok = (xn >= 5) & (cn >= 5) & (xt > 0) & (ct > 0) (1316,
  other rows not written); lfc = log2(((a + 0.5) / na) / ((b + 0.5) / nb)); se = sqrt(1 / (a + 0.5) + 1 / (b + 0.5)) /
  ln 2; stat = lfc / se; p = erfc(|stat| / sqrt 2); padj = BH per row over the de_genes; baseMean = 0.5 (a / na + b /
  nb) sqrt(na nb).
- Output columns: gene_name, baseMean, log2FoldChange, lfcSE, stat, pvalue, padj (float32), plate, n_cells_trt,
  n_cells_ctrl, Cell_ID_Cellosaur, Cell_ID_DepMap, drug, concentration, concentration_unit 'uM', Cell_Name_Vevo.

### TSI-12 Metadata files (`write_metadata` 1367-1413)
- cell_line_metadata: snapshot rows of the chosen lines; drug_metadata: every DRUG_COLUMNS column of DRUG_ROWS
  (1376-1380), including 'gpt-notes-approval'; gene_metadata gene_symbol / ensembl_id / token_id; sample_metadata with
  rng [seed, 7] (1384): mean_mread_count = tscp x U(1.12, 1.24), mean_pcnt_mito = clip(N(0.06, 0.016), 0.01, 0.14)
  float32, drugname_drugconc "[('name', conc, 'uM')]" (trailing space for Erdafitinib); the pseudobulk file.

### TSI-13 Truth texts (`method_v3_truth` 1415-1491, `second_wave_truth` 1493-1566)
- Per trap and plant: drug, wells, genes, factor and an "expected" sentence, e.g. "'low cells (technical?)' (higher
  doses fine), not 'toxic', no row shift" (1480), "'position not correctable' ..." (1466), "pair_type 'same plate'"
  (1478); composition shift log2 by dose = median(-log2(1 + share x (30^scale - 1))).
- Output: truth 'method_v3'; second_wave_truth returns top-level keys (neighbour_copy, translation_inhibitor,
  lineage_plant, broad_twin, ...) and keys merged into 'direction' (top2_poisons, promiscuous_gr_gene,
  kras_g12_selectivity, one_dose_selective, p53_fall_target) (1598, 1705).

### TSI-14 Ground truth file (`ground_truth` 1568-1713)
- measured_expression for 17 named genes (1577): cpm = 1e6 x line_sum / line total; ratio to the median line,
  rounded to 4 decimals.
- Keys: generator, generator_sha1 (`source_hash` 321-328: sha1 of generator + snapshot, CRLF normalised), params,
  n_cells, doses, dose_scale, plates, dmso_wells, lines (tp53 'wt' / 'altered'), groups (tp53_wt, tp53_altered,
  mtap_null ...), group_ids, drugs, gene_sets, planted_drug_effects_top_dose (prose), toxic_drug_doses (1652),
  transcription_drop_drug_doses, well_position_artifacts, plate_dmso_offset, failed_well, expression_facts (1661
  "TRIM72": "0 in every line (no counts at all)"), extra_not_in_panel_spec, method_v3, direction (1690-1705, expected
  sentences with signs and grades, plus the second-wave direction keys), the second-wave keys, layout. JSON
  indent 1, UTF-8.

### TSI-15 Main (`main` 1715-1768)
- Options: outdir, --seed 0, --plates 6 (3-12), --lines 18 (10-18), --cells 35, --genes 1200 (1717-1723). No option
  for zero-read, low-read or extra tokens, for core-only plants or for the vehicle name.
- Removes OUT/data and OUT/metadata (rmtree), simulates plate by plate, os.replace of the parts; de_genes = ANCHORS +
  PROTEASOME + PANEL + S[:10] + G2M[:10] + SYNTH fillers up to 152 genes (1740-1743).

### TSI-16 Metadata snapshot (tests/tahoe_meta_snapshot.py:1-408)
- CELL_LINE_COLUMNS (10) and CELL_LINE_ROWS (lines 8-244: 234 rows for 18 lines); DRUG_COLUMNS (246) = drug, targets,
  moa-broad, moa-fine, human-approved, clinical-trials, 'gpt-notes-approval', canonical_smiles, pubchem_cid; DRUG_ROWS
  (247-341, 94 rows, each with a non-empty 'gpt-notes-approval' text); NAMED_GENES (345-408, 246 symbol / Ensembl
  pairs).

## B. Runners

### TSI-17 tests/run_tests.py:1-283
- DEFAULT_WORKDIR /tmp/tahoemap_test (tempfile.gettempdir()/tahoemap_test on Windows) (55-58); `check` (62-70): a
  returned "warn" -> WARN, exception -> FAIL.
- `ensure_data` (73-87): key = sha1(generator + snapshot) + seed, stamp `generator.key`; `fresh_out` (94-118) removes
  OUT when the key differs; `run_pipeline` (121-133): `python -m tahoemap run --data D --out O --min-cells 10
  --offline --dims 32 --truth D/ground_truth.json` + extra (128), capture_output=True.
- FIXTURES copied to `reference_cache_seed{N}` (`fresh_cache` 154-165, `remove_tree` with onexc / onerror 141-151);
  UNIT_SCRIPTS = test_mechanisms, test_tables_rules, test_relations_rules, test_validate_rules (143), each a subprocess,
  exit 0 = PASS (168-184); `browser_checks` (187-249): WARN when the browser test file or Playwright is missing.
- main (252-279): `checks.run_all(out, data, truth, check)`, browser, unit scripts; writes `test_results.json`
  {counts, results}; exit 1 only when a FAIL exists (WARN passes).

### TSI-18 tests/pipeline_with_fixtures.py:1-97
- STAGES list hard-coded (32-33: build, effects, tensor, reference, tables, embed, relations, graph, direction,
  validate, vault, map, explorer), replaced by tahoemap.common.STAGES when importable (34-37, silent fallback).
- fresh_cache (40-47) with plain shutil.rmtree; main (50-93): RT.ensure_data, RT.fresh_out, `--from` / `--to` /
  `--redo`, RT.run_pipeline (passes --truth), checks.run_all, results JSON, exit 1 on FAIL.

### TSI-19 tests/test_port.py:1-77 and tahoemap/PORT_MANIFEST.tsv:1-126
- test_port: OLD_COMMIT "28cd834" (25); reads tahoe_atlas.py and tahoe_mtap_gankyrin.py from git (49-51, sys.exit
  when git cannot read them); runs tools/port_from_old.py; compares atlas_core.py, tlib.py and PORT_MANIFEST.tsv
  CRLF-normalised (58-63); then `C.ARTIFACT_FLAGS[:7] == tuple(A.ARTIFACT_FLAGS)`, `C.ARTIFACT_FLAGS[7] == C.NB_FLAG`,
  length 8 (68).
- PORT_MANIFEST.tsv: columns module, name, source_line, sha256_16; 57 tlib entries and 68 atlas_core entries,
  including DMSO_PREFIX, UNRELIABLE_PLATES ("plate13"), S_GENES, G2M_GENES, PROTEASOME_RE, PROTEASOME_EXCLUDE,
  NOISE_RNA_RE, BAD_IDS, ARTIFACT_FLAGS, MIN_CPM, EXPR_FRAC, Q_CUT, TOP, flags_for, gene_flags, has_artifact,
  is_toxic, find_failed_wells, salt_base, mark_unreliable, line_driver_changes, cells_beyond_row.

## C. tests/checks.py (stage checks run by run_tests.py)

### TSI-20 Setup (`run_all` 41-48)
- Inputs: OUT/atlas/effects index; truth. gK = genes.csv rows of kind 'gene'; `col` = {symbol: col} (47); wt = truth
  lines with tp53 'wt' / 'wild type' (48).

### TSI-21 Effects and tensor checks (checks.py:50-113)
- complete.json version == 3; "plate13" in info.json unreliable_plates and failed_wells.csv >= 1 row (54-56);
  W1 max diff, W2 <= 1e-5.
- median_matches (75-97): single-well drug-doses; prof = cells >= min_cells & expr_mask; a line is masked when
  ~line_measured or line_cpm x umi / 1e6 < e_min; med = nanmedian over lines of DDL; pass when max|med - DD_lfc| < 0.01
  for more than 30% of rows.
- masks_applied (99-102): no finite DDL value where ~line_measured; line_measured <= expr_mask; line_measured ==
  expr_mask & (line_cpm >= amb_frac x pooled_cpm).
- il1b_ambient (104-113): measured lines of IL1B == the planted IL1B_EXPRESSING lines; p53_lines (115-125): CDKN1A
  z under the drug starting 'Doxorubicin' at dose '5' >= 2 only in wt lines.

### TSI-22 Tables checks (checks.py:128-233)
- best_clean_up_drug of CDKN1A / HMOX1 starts with listed drug-name prefixes (146-151); FTH1 / FTL rows with clean &
  lfc < 0, top 3 by z include Ciclopirox (140-145); line_effects rows == gK x L; line_cut_used (150-169): t >= 4,
  chance <= 0.05, line_fold_min == log2 1.5, every drug_line_top row |z| >= t; null_genes_line_calls (182-192): SYNTH
  genes outside planted sets, mean(n_dd_up + n_dd_down) <= 0.1 else "warn"; p53_line_top (194-203).
- depleted_counts (214-233): untrusted = flags of record & {'unreliable plate only', 'position not correctable',
  'wells disagree'}; art = flags & ARTIFACT_FLAGS; n_dd_depleted = sum(DD_Az <= -3 & ~untrusted) over measured lines,
  n_dd_depleted_clean = sum(DD_Az <= -3 & ~art), -1 when not in the growth analysis.

### TSI-23 Space checks (checks.py:236-342)
- embed: modules_cohere: planted sets >= 8 genes except COMPOSITION and SINGLE_CONTEXT_SETS ("ONE_DOSE", 34), mean
  within-set cos >= 0.35; random_flat: rng(0), 3000 random pairs, |mean cos| < 0.05; opposite_vectors: OPPOSITE
  pairs (27-30) cross cos <= -0.4.
- relations: HMOX1 top 10 positive partners contain >= 5 of NRF2_CORE | NRF2_EXT; fdr_curve.csv non-increasing, fdr
  at t = 0.5 < 0.1; null_genes_quiet: strong pairs (fdr <= 0.05, |cos| >= 0.5) with both genes SYNTH null, share >
  0.1 -> "warn".
- graph: same_module_opposite_arms; maps_differ via validate.map_mixing: dn < 0.3, mn >= 0.5, ms <= 0.1.

### TSI-24 Map, vault and look-up checks (checks.py:345-672)
- vault: notes resolve, n gene notes >= gK; map: self-contained (no http in the first 2,000 characters except
  uniprot / ncbi / ensembl / genenames), tabs == [nodal, signed, tour, nbr, mod, all, help], edge cos int8 / 100 error
  <= 0.0051, ev codes {0, 1, 2}.
- map_physics (423-468, Playwright; "warn" when missing): HDAC arm split ratio r1 > 2 r0 and r1 > 1.5 after "opposite
  genes repel"; knn_mixing (470-475): k = 5 cKDTree share of neighbours in another group; map_spread_layouts
  (477-495): groups with module m > 0, m1 < 0.5 m0 and m1 <= 0.03.
- map_alerts_not_removed (500-546): side-panel lists = drug_effects rows sorted by sign x z, cut at n_drugs plus the
  unflagged rows among the first nd beyond the cut; alert == not clean; cc share "explains ~(\d+)%"; planted toxic
  rows shown with '⚠ toxic'.
- map_views (551-640, browser): Spread slider knn mixing, tour, axis error < 1e-4, depth 3 > depth 2.
- lookup_gene (650-668): `tahoe gene HMOX1` output names Dimethyl fumarate or Auranofin and >= 3 NRF2 targets among
  the 15 shown in MOVES WITH.

### TSI-25 Direction checks (checks.py:732-1505)
- _planted_null (732-739, fallback "SYNTH0881"), _tp53_cells_drug (750-758); lookup_direction (753-948): arrows,
  grades, cap_keep(alerts, n), "probable direction" texts, cp1252 forms, width <= 120; map_direction (950-1090):
  writes `_test_no_direction.html` beside the map page (981); DNA_DAMAGE_5UM (1093); _table_wide q < 0.10 and
  q_group < 0.10 (1096-1098); direction_checks (1109-1381): edge format, grade A rule (q < 0.05, n_altered >= 5,
  n_intact >= 5), controls (pseudo-groups mean edges <= 0.1, within_group <= 0.25, expected false <= 0.1 x edges + 3,
  response groups >= 50), view order by grade then q, registered stage, report section 10; NFE2L2_MIN = 6 (1381);
  vault_direction (1386-1505).

### TSI-26 Flag-use scan and wave-2 checks (checks.py:1509-2335)
- atlas_flag_users (1522-1555): AST scan of tahoemap/, tests/, tools/ for reads of atlas_core has_artifact /
  ARTIFACT_FLAGS (imports, attributes, aliases) outside ATLAS_FLAG_FILES (atlas_core.py, common.py,
  tests/test_port.py) (1509-1511).
- code_flags (1581-1615): len(ARTIFACT_FLAGS) == 8, last == NB_FLAG, CAVEAT_FLAGS disjoint; clean_rule (1616-1627):
  clean == not has_artifact(flags) in drug_effects, drug_line_top, line_effects.
- neighbour (1630-1731): tier 'artifact' drug-dose, NB_FLAG in its flags of record, rows at planted genes |z| >= 3
  carry NB_FLAG and are not clean, NB_CLEARED '(not this gene)' elsewhere; top-dose tier; the flagged copy is never a
  planted gene's best clean raiser (1712-1714); info neighbour_rule tier counts by TB.NB_TIERS; nb_validation,
  nb_modules, nb_direction (1733-1789).
- tl_flags (1798-1823): TL_DD on 3 drug-doses, TL_RISE only on rising rows; info translation_inhibitors members and
  not_members 'TOMIVOSERTIB'; tl_vault (1821-1833); tl_validation (1835-1850).
- dmso (1853-1873): lfc_vs_dmso - lfc == mean plate_offset of the used wells' plates (atol 1e-5); CDKN1A plate2
  offset minus the median of the others = 0.62 +- 0.25.
- growth (1871-1903): drug_line_response has Dn x L rows; log2_rel_abundance = DD_A, abundance_z = DD_Az,
  response_strength = DD_beta, response_r = DD_rcor, bitwise; n_dd_depleted and the clean variant; selective =
  sel_z >= SEL_Z & n_genes >= SEL_MIN_GENES; kras (1907-1930): selective in >= 4 KRAS lines and <= 1 other.
- tp53 (1935-1944): tp53_status in {altered, not recorded, unknown}; dose_plates (1946-1965); annotations
  (1967-1981): mechanism_classes holds "translation inhibitor", "TOP2 poison", ChEMBL match 93 of 94; dd_annotations
  (1995-2022); dt_classes (2038-2054); stage_order (2056-2077): STAGES == build, effects, tensor, reference, tables,
  embed, relations, graph, direction, validate, vault, map, explorer.
- lineage (2080-2104), units (2105-2124), similarity (2127-2163: 50 rows per drug-dose, resembles_note,
  salt_form_alert, broad_components top 5), graph_new (2166-2186: cov_* columns, covariate_kinds, partner_preservation
  in [0, 1]).
- validation labels (2194-2287): lab_hdac label source 'drug class' with "histone deacetylase inhibitor"; lab_gluco
  "raised by"; lab_ribi "lowered by" or "warn"; lab_controls; lab_lineage ("⚠ lineage-restricted", median lines
  expressing < LINEAGE_MAX_SHARE x n_lines); report_order (2288-2299); line_controls (2300-2313: Trametinib AUROC >=
  0.9, tp53_wt AUROC >= 0.8); p53_counting (2315-2323); novel_cols (2325-2335).

### TSI-27 Explorer pipeline and redo (checks.py:2338-2433)
- explorer_pipeline: copytree of OUT into a temp dir next to OUT, hard links for explorer/data, tensor, atlas
  (os.link, copy2 fallback, 2359), everything else copied; stand-in app; `cli.plan` == ['explorer']; st_ino unchanged.
- redo_removes_plates (2404-2433): stand-in pseudobulk group files; with --redo none are left.

## D. Unit scripts

### TSI-28 tests/test_mechanisms.py:1-266
- REAL (36-48): drugs 379, chembl_matched 377, chembl_with_mechanism 284, annotation_alerts 19, not_found {HI-TOPK-032,
  DTP3}, class member lists for TOP2_POISON, TOP1_POISON, TRANSLATION_ELONGATION, GR_AGONIST, PARP_TRAPPER,
  HDAC_INHIBITOR, PROTEASOME_INHIBITOR, TUBULIN_STABILISER, TUBULIN_DESTABILISER.
- Cases: sources of every class / rule; molecule_key (salt words, Greek letters); action_direction (AGONIST -> up,
  inhibitor -> down, MODULATOR -> ''); tubulin classes exclusive; Harringtonine 'code constant'; "Mechanism differs",
  "Targets differ", "Action differs"; trap_class; table columns; readers. Real-cache case prints "[SKIP]" (258).

### TSI-29 tests/test_tables_rules.py:1-281
- Toy: G = 320 genes, DRUGS with role names and moa_fine 'Kinase X inhibitor' (42-52); 3 plates, one dose each,
  DMSO H11; source z 8.0 at every dose; copies 4.0, 0.5, -0.5; sig = sign where |z| >= 3; TB.neighbour_wells.
- Cases: tiers; artifact alert text ("40 of its 40 significant genes ..."); far pair (Chebyshev >= 3) no tier;
  top dose; same mechanism "(Kinase X inhibitor, Tahoe moa_fine): probably a real class effect. Not flagged." (142);
  partner tier "Probably a local problem on this part of plate2." (161); nb_gene_mask; flag_strings readings (clean
  = not has_artifact); flags of record; selectivity: rel = log2((ng + 1) / (median_l + 1)), sel_z = (r - median_r) /
  max(1.4826 MAD, SEL_MAD_FLOOR), selective = sel_z >= SEL_Z & ng >= SEL_MIN_GENES (20) & measured; dose_plates_text;
  _tp53_status from driver text.

### TSI-30 tests/test_relations_rules.py:1-329
- FILTERED = ("same locus", "read-through risk", "not replicated", "not reproduced") "# the vault filters these" (31).
- read_sharing: HGNC symbols, locus types and names (43-65; "NAMPT pseudogene 9" found by name only); Compara
  identity >= 95% -> paralogue; source "Compara 112 + HGNC".
- lineage_rank: RL.lineage_null(U, cols, E): restricted genes (<= 6 of 10 lines), Jaccard bins [0, 0.1, ..., 1.0001],
  p = (1 + k) / (1 + n); lineage_text (167-178); unit_counts incl. rows_novel_candidate; alerts_extra; resembles_note
  (EM.resembles k = 10, min_cos 0.5, min_share 4, min_shared 10); salt_forms; similarity_table top = 5; covariates
  rng(0), module_covariates(seed = 1, n_perm = 50), covariate_kinds 'technical'; preservation top = 15, k = 1.

### TSI-31 tests/test_validate_rules.py:1-294
- Toy space of 15,000 genes, 5 modules x 100 (43-52); sets METALLOTHIONEIN control (8 genes, 5 shared, q 1e-8),
  HALLMARK_HYPOXIA (182, 11, q 3e-9), Reactome DVL (218, 12, q 0.04), Notch (20, 4, with copies).
- Cases: curated_first (CURATED_FIRST: control set beats a smaller-p Hallmark set; fold = 5 / (100 x 8 / N));
  weak_reactome "weak: Degradation of DVL (12 of 218 genes, q 4e-02)" (112); LABEL_STRONG_Q, LABEL_STRONG_FOLD;
  DRIVER_MIN_Z in (2.9, 3.5); drug_class "raised by histone deacetylase inhibitors", "this class leads 1 of 5
  modules" (166-167); lineage "lineage: expressed mainly in 4 lines (including 4 of the 5 Bowel lines)" (190); chrY;
  too_general (> 25% of modules); label priority control > strong set > drug class > weak > lineage > genes (226-258);
  auroc_perm(x, g, 2000, 1) (263); _split_where text parse (270).

### TSI-32 tests/test_fix_back.py:1-445
- UNIT cases named F1-F7, R1, R9, R11, PC-1, PC-4, PC-5 (299-312): value_marks, per_line_rise, _toy_direction /
  baseline_absent / coabsent_distance / changed_notes (direction), dose_response_tier (sig |z| >= 3.0), class_plural,
  selective_lines (parses "A549 (24.2), Calu-1 (21.7)", 181), unknown_mechanism, report_words, compara_progress
  (40,000 fake rows), chembl_progress, pubchem_failed.
- output_checks (315-424): f2 TL_RISE iff lfc > 0 for TL_DD drug-doses; f1 vault caveat; map_page (regex
  '"lnx":(\[.*?\]),"vault_base"', 365); report words; direction_notes (387-391); tahoe_fallback.

## E. Package tests

### TSI-33 tests/test_direction.py:1-2124
- Constants: FULL_GENES = 16643, MEM_LIMIT_GB = 3.0, MINUTES_LIMIT = 10.0, WARN = "⚠" (76-79); FIXTURE
  direction_v2_seed0.tsv, FIXTURE_V5, FIX_COLS (source_col, target_col, target_dd, kind, grade, sign, q), SEED0_DIMS
  genes 1198, drugdoses 282, lines 18 (190-206); report() (82-91) writes PASS when the case returns any truthy value,
  including "warn".
- integrity (131-187): p in (0, 1], written rule q (or q_group) < 0.10, grade in A/B/C, sign in -1/0/1, grade A rule
  (q < 0.05, q_group < 0.10, n_altered >= 5, n_intact >= 5, no listed alert), FALSE_SHARE_ALERT, same locus -> sign
  0 grade C, trap classes -> sign 0 grade C.
- expected_tier (234-302): regex oracle mapping each reason text to alerts / notes / caveats / support with
  Dm.FULL_SIDE, NOTE_MEASURED_FRAC, NOTE_ART_SHARE, NOTE_WITHIN_ORGAN_FRAC, NOTE_COABSENT_SETS, NOTE_NOT_EXPRESSED_FRAC,
  NOTE_TI_SHARE; tier_checks (316-453): edges equal the fixture when dims == SEED0_DIMS, else not compared; art_share =
  share of |z diff| from flagged drug-doses (within 0.1); DV.cap(rows, 5).
- unit_checks (705-907): molecule_key collapse of salt forms, topj_p (= 1 / C(nC, 2) for N = 2; N = 3: 2 x min of two
  hypergeometric tails), poison classes, ChEMBL members, allele_change, _gap CDKN2A-CDKN2B 7,602 bp, level_selection
  (rng(5); 'equal' L 50, rf 0.4, rr 0.4, 3000 pairs, share 0.05; 'one-way' 0.6, 0, 1500; seed 100 + h).
- synthetic_checks (910-1040) and v5_checks (1047-1378, D1-D17) on the seed-0 run; chunk_check (1400-1419, --chunk
  97: same edges, max q diff < 1e-9); variant_checks (1421-1492: bare, no organ, no ChEMBL).
- Fixtures: _write_common (1494-1502: symbols FG{i:05d} + S_PHASE, G2M_PHASE, PROTEASOME columns), _link_or_copy_lfc
  (1504-1520: DDL_lfc hard link of DDL_z), make_small_fixture (1522-1612: 3,000 genes x 300 drug-doses x 50 lines,
  seed 7), make_fixture (1671-1862: gK genes x 1,132 x 50, seed 1, ORGANS 16 organs, NAMED genes by index), scale
  checks 4,000 and 8,000 genes (1902-2045), extrapolation linear in genes to FULL_GENES (2047-2059: memory <= 3 GB,
  minutes <= 10).
- main (2061-2124): --src, --write-fixture (writes tests/fixtures/direction_v{ver}_seed0.tsv), runs run_tests.py with
  check=False (2092) when the output is missing.

### TSI-34 tests/test_surfaces.py:1-1490
- KOFN regex "(k of N ... shown; all N in the explorer: url)", MAP_KOFN "k of N <what> shown · all N in the explorer"
  (81-83); map_data regex of the tm-data JSON (91-97); links (99-138, literal remote URLs, 118); map stamp >= 7
  without _shrink / MAX_BYTES (140-150); snippets of reference/annotations.parquet cut at FN_CHARS (163-192); values
  fold = round(2^lfc, 2) (194-244); explorer order (browser, 246-303); validation module_enrichment (305-327).
- map_line_checks (329-369): lnw 19, per line best up and down, -1 below the line_z cut, a flagged best replaced by the
  best without an artifact flag (358 `fl[a[t + o + 3] - 1][1] == 1`); decode_dir and map_direction_checks (371-437).
- map_panel_checks (447-541, browser): MAP_KOFN lists (raising / lowering / measured lines / partners) == (k, N, N).
- vault_paths, vault_link (KOFN; registry text cut at 500 characters with a link to the full text), vault_home,
  vault_nosite (544-682); query_checks (699-747, `--top 0` / all).
- TP53_VALUES {altered, not recorded, unknown}, WILD_TYPE_OK (749-752); vault_wave2 (770-845), lookup_wave2 (847-911:
  calibration rng(7), 30 random 20-gene signatures, share of p <= 0.05 in [0.02, 0.09]), map_wave2 (913-1015),
  lookup_wave3 (1042-1191: "no similarity ranking" text, |z| >= 3 or q < 0.10, 50 stored rows), vault_wave3
  (1193-1298), map_wave3 (1300-1422: upd / dnd = round(2^x, 2) x 100, other sign when |x| >= log2 1.2 -> -f - 2, -1 no
  DMSO value).
- check (1424-1468) and main (1471-1490): 'warn' counts as passed (1484).

### TSI-35 tests/test_explorer.py:1-966
- REAL (35-50): genes 16643, columns 16646, drugdoses 1132, lines 50, wells 1329, plates 14, modules 235, drugs 379,
  dims 64, plus row counts per table (incl. direction/edges 102,590, direction/groups 5,915, validation/novel_edges.csv
  2,815); REAL_BYTES_PER_ROW (51-53); WEB_PROJECTED_MAX = 0.85e9 (54).
- Ctx (62-110): loads DD_lfc, DD_z, DD_qup, DD_qdn, DD_poseff fully (82) and truth (79); _copy_out (112-133): hard
  links, copy2 fallback.
- t_exact_pooled (145-178), t_exact_lines (180-204), t_flags (206-254: np.repeat / np.tile of D x gK indices, flag
  strings of every pooled cell), t_drug_effects (256-314: Python loop over rows; notable = |z| >= KEEP_Z or q < Q_CUT;
  buckets range((gK + 15) // 16)), t_nl_counts (316-336), t_records (338-379), t_drug_pages (381-427), t_drivers
  (429-457), NEW_TABLES / NEW_COLUMNS (459-484), t_new_tables, t_docs, t_complete, t_inventory (486-562), t_planted
  (569-656), t_determinism (658-669), t_sizes (671-692: files <= 10 MB, <= 1000 entries per folder, relative paths
  <= 80 characters, projection <= WEB_PROJECTED_MAX), project_web (694-761: constants 54, 25e6, x30, x1.34, 2.0e6,
  Gr / 16), t_guard (763-819), t_options (821-842: pooled r int16 = clip(rint(z x 100), -32767, 32767), -32768 NaN),
  t_memory (871-889: 6000 x 500 x 50 float16 memmap, growth < 100 MB).
- check (905-950): work dir `dirname(OUT)/explorer_test_work/run_*`, rmtree(ignore_errors=True).

### TSI-36 tests/test_explorer_browser.py:1-2080
- TARGETS ms {home 1000, keystroke 30, gene_page 1500, lines_raw 2500, sort_long 150, render_1000 150, corr_first
  3000, corr_again 100}, fail beyond 3x (47-49); EXPECTED_CONSOLE (50-52); servers (54-99); _link_tree (101-112);
  ANN_FIXTURE (149-166); Ctx (188-281: DD_lfc, DD_z, DD_qup, DD_qdn loaded fully at 237; url "file://" + path at
  279).
- Checks (CHECKS 1990-2004): t_modes (342-405), _banner_after_failure (407-430, col // 16), _py_search_counts
  (432-474), t_search (476-526), _search_many (539-578), t_alias (580-620), t_routes (627-727), t_complete (729-798),
  t_downloads (800-857, g_id(col // 16)), t_filters (953-971), t_corr (973-1016: 0.2, 0.5, fdr 0.1), t_mg53 (1018-1045),
  t_moved (1047-1084: 100 partners), t_map (1086-1126), t_perline (1128-1189), t_pages (1191-1347), t_wave2
  (1349-1460), t_review (1471-1712), _reasons (1735-1931: argwhere over the whole DDL tensors at 1816), t_layout
  (1933-1956), t_timings (1958-1988).
- check (2006-2062): one WARN and return when Playwright is missing (2029); main exit 1 only on FAIL.

### TSI-37 tests/test_export.py:1-925
- NEVER (135-138), DIRECTION (139-142), SECOND_WAVE (143-147), REVIEW (148-151) path lists; sha() reads a whole file
  (98-100); rm_tree with onexc / onerror (153-173); make_copy (175-200).
- basic (202-298): must-list incl. REVIEW and DIRECTION; MANIFEST.tsv path / bytes / sha256; scrubbed local names;
  README words incl. "probable direction", "`review/cache`", "`review/keys_state.json`" (269-272); stage stamps in
  STAGES order "reference right after tensor" (280); too_large (96 MiB sparse file, 300-326); refusals (328-367);
  force, with_effects, command_line, explorer_command_line (369-471); git_commit (473-498); refspecs_ok (525-542);
  explorer_export (544-733: PAGES_MAX_MB <= 0.95e9, X._free_bytes monkeypatch 650, os.link monkeypatch 713);
  publish_texts (735-790: os.path = ntpath at 774); publish_end_to_end (811-887, skipped on Windows); main (889-925).

### TSI-38 tests/test_windows.py:1-1008
- Imports `tahoemap.review` fake, keys, runner, tools (76); windows() patches os.name only (119-123); cases files
  (133-222), stream_build (224-290), pipeline_lock (292-351), git (353-397), links (409-458), keys (460-523: writes
  a key-shaped string to keys files), signals (525-567), review_bits (569-616: httpx2, provider endpoint URL,
  test_review.link_entry), query (618-658), explorer (697-821: _lp long paths, odd names, x_id(16642), dg_id(184),
  folder swap, publish.ps1 via test_export.refspecs_ok), second_wave (823-899), https (901-958), docs (960-980:
  quick-start strings), main (982-1008: returns 0 on Windows without running).

### TSI-39 tests/test_review.py:1-3888
- Tests the AI literature-review layer `tahoemap/review` end to end against a fake provider transport (docstring 1-79,
  imports 91-98); SECRETS / KEY3 / KEY4 / KEY5 key-shaped strings (101-106); block_network (147-155); 53 cases called
  from main (3818-3870), among them `duplicate` (746-817, cli.duplicate) and the map interaction checks ui#6 /
  ui#7 inside browser_checks (1354-1478); model identifier strings at lines 339, 357-358, 650, 911, 2821-2822,
  2841-2852, 2901, 3612 (not quoted here); main (3792-3885).

### TSI-40 tests/fixtures
- direction_v2_seed0.tsv (506 edges), direction_v5_seed0.tsv and direction_v6_seed0.tsv (891 edges, identical rows):
  columns source_col, target_col, target_dd, kind, grade (B / C), sign (-1 / 0 / 1), q (repr).
- reference_cache/chembl_drugs.json: source, chembl_release ChEMBL_37, fetched 2026-11-10T02:15:18Z, note "cut from a
  live fetch by make_fixture2.py" (script not in the repository), drugs 110, molecules 134, mechanisms 129, targets 75,
  tahoe_rows 16 (no 'gpt-notes-approval' column).
- reference_cache/Homo_sapiens.GRCh38.112.gtf.gz: 5 header lines + 295 gene records (panel and driver genes).

### TSI-41 Harness files of brief 3.7 that do not exist at e9ae868
- tests/test_invariance.py, tests/test_inert.py, tests/test_scale.py, tests/compare_outputs.py,
  tests/relabel_synthetic.py, tests/test_contract.py, tests/test_core_rules.py, tests/test_comparisons.py,
  tests/test_xref.py, tests/test_xref_genotype.py, tests/test_surfaces_rules.py, tests/test_vault.py: absent.

---

# Part 2. Items

Each item: Code (what the test or fixture does, key line quoted), Rule (A1-A6, D1-D5, brief section or lesson),
  Disposition, Area (the area that owns the change). Items run in file order: generator, runners, test_port and
  PORT_MANIFEST, checks.py, unit scripts, test_direction, test_surfaces, test_explorer, test_explorer_browser,
  test_export, test_windows, test_review, fixtures, missing harness files. A test that follows a code change owned by
  another area is owned by that area (the test changes in the same round).

### TESTS-01 — C9 — tests/make_synthetic_tahoe.py:1715-1723
- Code: argparse defines only outdir, --seed, --plates, --lines, --cells, --genes (`ap.add_argument("--genes", type=int,
  default=1200, ...)`, 1723). No option plants the core set only, adds unplanted tokens, or adds tokens with zero or few
  reads.
- Rule: brief 3.7: the generator takes `--plants core`, `--extra-tokens`, `--zero-read-tokens`, `--low-read-tokens`;
  test_scale `--genes --zero --low`; D5.
- Disposition: TEST — add the four options; the truth file lists the added tokens by token id and data key; test_scale
  and test_inert use them.
- Area: harness-docs

### TESTS-02 — C9 — tests/make_synthetic_tahoe.py:281-304, 1577-1661
- Code: FILLER_SD = 0.7 (304; comment: nearly every filler gets >= ~200 CPM); only "TRIM72": (0, 0.0) (291) reads zero;
  truth expression_facts "TRIM72": "0 in every line (no counts at all)" and the texts on the 2-CPM cut. No token with
  1-10 reads exists, so the D5 path (every token in every layer, zero-read flag) is never exercised.
- Rule: D5 (every token in every layer; zero-read tokens get a flag); A4.
- Disposition: TEST — `--zero-read-tokens N` and `--low-read-tokens N` add tokens with 0 and 1-10 total reads; checks
  assert each appears in every layer with its flag.
- Area: harness-docs

### TESTS-03 — C9 — tests/make_synthetic_tahoe.py:345-424, 597, 1105-1109, 1717-1723
- Code: `--genes` default 1200, LINE_DESIGN has 18 lines (`--lines` 10-18), tokens are consecutive from 3. Memory at G =
  62,713: E = np.zeros((D, L, G), float32) (597) = 94 x 18 x 62,713 x 4 B = 424 MB; line_sum and line_sum_dmso L x G
  float64 per plate (1108-1109); dense per-well counts n x G float32 (~158 MB for 630 cells).
- Rule: brief section 2 (real size) and 3.7 (test_scale at real width).
- Disposition: TEST — test_scale runs the generator at `--genes 62713` (or `--extra-tokens`) with a stated memory bound;
  the generator documents its peak (E, per-well dense counts) and keeps per-plate sums only for the de_genes.
- Area: harness-docs

### TESTS-04 — C1 — tests/make_synthetic_tahoe.py:1-48
- Code: The docstring speaks of "traps that method v3 fixes", a "natural knockout with partner effects", "clear
  direction" and "promiscuous" drugs.
- Rule: A5; brief lesson: no interpretation words in docstrings either.
- Disposition: NUMBERS-ONLY — state each plant as data: genes, lines, doses, fold, seed stream.
- Area: harness-docs

### TESTS-05 — C1 — tests/make_synthetic_tahoe.py:1415-1566
- Code: "expected": "'low cells (technical?)' (higher doses fine), not 'toxic', no row shift" (1480); "'position not
  correctable' ..." (1466); "carry the translation-inhibitor caveat"; "a tissue programme, not a co-deletion"; "a fall,
  not a recovered p53 target" (1560). Checks and validate read these as the planted answers.
- Rule: A5 (no verdict words); A1 (checks of numbers must not depend on words).
- Disposition: NUMBERS-ONLY — replace each 'expected' sentence by planted numbers (genes, lines, wells, doses, fold,
  cells_x) keyed by token id and data key; checks compare the numbers.
- Area: harness-docs

### TESTS-06 — C1 — tests/make_synthetic_tahoe.py:1568-1660 (1652)
- Code: `"toxic_drug_doses": [{"drug": "Bortezomib", "conc": 5.0, "cells_x": 0.3}, ...]` (1652);
  planted_drug_effects_top_dose holds prose such as "Doxorubicin also toxic".
- Rule: A5.
- Disposition: NUMBERS-ONLY — rename to `cell_number_drop_drug_doses` with cells_x and lib_x only; prose replaced by
  gene lists and folds.
- Area: harness-docs

### TESTS-07 — C1 — tests/make_synthetic_tahoe.py:1690-1705
- Code: "expected": "level edges NFE2L2 -> the NRF2 targets (sign +1: lines with more NFE2L2 respond more ..." (1695);
  "null_response edges from it to the other GLUCO genes (sign +1 ..." (1702); grade words.
- Rule: D2 (no arrows, signs or grades); brief 3.5 (comparisons replace direction).
- Disposition: NUMBERS-ONLY — a 'comparisons' truth section with planted correlations (gene key, line keys, planted
  slope and r) that test_comparisons checks as numbers.
- Area: comparisons

### TESTS-08 — C3 — tests/make_synthetic_tahoe.py:363-366, 786-846, 891-907
- Code: `self.tp53_wt = [n for n in names if not rows_of(n, "TP53")]` (366); KRAS G12 lines from driver rows by a p.G12
  regex; reference_line_sets from Driver_Mech_InferDM; truth groups hold line names (tp53_wt, tp53_altered, mtap_null).
  Checks therefore find planted lines and genes by name.
- Rule: A1 test (relabel variants R, N, K, P); brief 3.7 (relabel_synthetic.py, compare_outputs.py).
- Disposition: TEST — the generator may read the snapshot to plant; the truth file also records every planted line,
  gene, drug-dose and well by line_key / gene data key / dd_key so checks run unchanged on relabelled data.
- Area: harness-docs

### TESTS-09 — C8 — tests/make_synthetic_tahoe.py:417, 822-824
- Code: `self.drugs = PLANTED_DRUGS + sorted(fillers)` (417); `key=lambda d: (moa[d] != "unclear", d not in pure, d)`
  (824) picks lineage and programme drugs.
- Rule: A6 applies to the pipeline, not to the generator; brief 3.7 (relabel_synthetic.py relabels finished data).
- Disposition: KEEP — keep (fixed inputs, deterministic); invariance variants relabel the generated files with
  relabel_synthetic.py instead of regenerating with renamed drugs, so the plants do not move.
- Area: harness-docs

### TESTS-10 — C8 — tests/make_synthetic_tahoe.py:347, 754, 973, 1020, 1088-1089, 1155, 1384
- Code: `np.random.default_rng([args.seed, 1])`, `[seed, 31]`, `[seed, 900 + p, slot]`, `[seed, PLANT_STREAM[name], p,
  slot]`, `[seed, 100 + p]`, `[seed, 850 + p]`, `[seed, 500 + p, slot]`, `[seed, 7]`.
- Rule: A6 (seeds from constants and sizes).
- Disposition: KEEP — keep.
- Area: harness-docs

### TESTS-11 — C8 — tests/make_synthetic_tahoe.py:848-889, 916-952
- Code: neighbour_trio key `(tier, -nb, -nc, a, b, c)` with drug names last; programme_sets sorted by (max Jaccard,
  tuple); lineage_set by max Jaccard then combination order.
- Rule: A6 concerns pipeline outputs; generator choices are fixed for a seed.
- Disposition: KEEP — keep; document that the generator's choices are deterministic for a seed and are not part of the
  A6 test.
- Area: harness-docs

### TESTS-12 — C2 — tests/make_synthetic_tahoe.py:1300-1365 (1316)
- Code: `ok = (xn >= 5) & (cn >= 5) & (xt > 0) & (ct > 0)` (1316): other rows are not written, as in Tahoe's own table.
- Rule: brief 3.5: source tables no stage reads are listed in build_info.json source_tables_not_read; `--with-tahoe-de`
  copies the table verbatim into xref/effects/tahoe_pseudobulk_de/.
- Disposition: KEEP — keep (it imitates the source); add a TEST that no numeric stage opens the file and that
  `--with-tahoe-de` copies it byte for byte.
- Area: harness-docs

### TESTS-13 — C3 — tests/make_synthetic_tahoe.py:1740-1743
- Code: `de_genes = named_de + [ds.genes[i] for i in ds.synth[:max(0, 152 - len(named_de))]]` (1743), named_de = ANCHORS
  + PROTEASOME + PANEL + S[:10] + G2M[:10].
- Rule: A1 applies to stages; the table is source imitation.
- Disposition: KEEP — keep; covered by the test of the previous item (no stage reads it).
- Area: harness-docs

### TESTS-14 — C6 — tests/tahoe_meta_snapshot.py:246-341; tests/make_synthetic_tahoe.py:1376-1380
- Code: DRUG_COLUMNS includes 'gpt-notes-approval' (246); every DRUG_ROWS row has a non-empty text; write_metadata
  writes every DRUG_COLUMNS column (`dcols = SNAP.DRUG_COLUMNS`, 1376).
- Rule: brief 3.5: the column is never read or copied; sources.json records why.
- Disposition: TEST — keep the column as a negative-control input; TEST: no output file contains any of the 94 texts or
  the column name (except sources.json's reason), and no module reads the column (AST and string scan).
- Area: harness-docs

### TESTS-15 — C9 — tests/make_synthetic_tahoe.py:101
- Code: `DMSO = "DMSO_TF"` (101); every check assumes the 'DMSO' prefix.
- Rule: D4 (vehicle found by its 'DMSO' prefix, with an option to name it); brief 3.7 variant D.
- Disposition: TEST — relabel_synthetic.py renames the vehicle (variant D) and the run passes `--vehicle`; outputs must
  equal the reference run.
- Area: harness-docs

### TESTS-16 — C7 — tests/make_synthetic_tahoe.py:89-95
- Code: S_GENES / G2M_GENES copied from Tirosh 2016 ("same definitions as tahoe_mtap_gankyrin.py"); phase profiles S
  x2.5, G2M x3.0.
- Rule: brief 3.6 (published lists are cross-references matched by symbol, used only in xref).
- Disposition: KEEP — keep for planting; checks that read S_PHASE / G2M_PHASE module columns change with the core items
  that move the summed modules to xref.
- Area: harness-docs

### TESTS-17 — C7 — tests/run_tests.py:121-133 (128); tests/pipeline_with_fixtures.py:12, 78-82
- Code: `"--offline", "--dims", "32", "--truth", os.path.join(data, "ground_truth.json")` (128); cli.py:123 `--truth`;
  validate.py:269-320, 1774-1824, 2232-2441 add the planted sets, line controls and planted direction answers to the
  report.
- Rule: A1 / brief 3.3 (stages read counts and design only); harness lesson: numeric_beside_xref compares runs.
- Disposition: FIX — drop `--truth` from run_pipeline; the planted answers are scored on the test side; request to
  validate-genotype: remove the truth readers (or keep them test-only and prove with numeric_beside_xref that no other
  output changes).
- Area: harness-docs

### TESTS-18 — C9 — tests/run_tests.py:62-70, 199, 210-215, 240-241, 272-278
- Code: `status = "WARN" if isinstance(ok, str) and ok == "warn" else ...` (70); browser test missing or Playwright
  missing -> "warn" (210, 215); `sys.exit(1 if n["FAIL"] else 0)` (278).
- Rule: brief lesson: files not compared are never counted as identical; a surface passes only when every unit was
  compared; counts by status in every check text.
- Disposition: FIX — statuses PASS / FAIL / SKIP; a skipped required check (browser, Playwright, older output) is SKIP,
  counted, and fails the integration round; WARN only for named non-required checks.
- Area: harness-docs

### TESTS-19 — C9 — tests/run_tests.py:1-40
- Code: Docstring: "Thresholds are set inside what seed 0 (the default) gives"; seed 1 fails three checks.
- Rule: brief 3.8 round 9 (all tests at real width); A6.
- Disposition: TEST — derive each bound from the planted fold and the noise model; run seeds 0, 1 and 2 in integration
  and list any seed-specific failure with its cause.
- Area: harness-docs

### TESTS-20 — C9 — tests/run_tests.py:143
- Code: `UNIT_SCRIPTS = ("test_mechanisms.py", "test_tables_rules.py", "test_relations_rules.py",
  "test_validate_rules.py")`; test_port, test_export, test_windows, test_review run only from the launcher.
- Rule: brief 3.7 (each package has its own rules test); 3.8 round 9.
- Disposition: FIX — one registry of test scripts (unit, package, harness) in run_tests.py; the new tests (invariance,
  inert, scale, contract, comparisons, xref, surfaces_rules, vault) are added as they land.
- Area: harness-docs

### TESTS-21 — C9 — tests/run_tests.py:121-133
- Code: `subprocess.run(..., capture_output=True)` keeps all stdout and stderr in memory before pipeline_console.log is
  written; a crash of the runner loses it.
- Rule: C9 silent failure.
- Disposition: FIX — stream the child output to pipeline_console.log as it runs.
- Area: harness-docs

### TESTS-22 — C9 — tests/pipeline_with_fixtures.py:32-37; tests/run_tests.py:1-40
- Code: `STAGES = ["build", "effects", "tensor", "reference", "tables", ..., "direction", ...]` then `try: from
  tahoemap.common import STAGES ... except Exception: pass`.
- Rule: brief 3.3 stage order (reference after comparisons); C9 silent fallback.
- Disposition: FIX — import STAGES from tahoemap.common and fail when it cannot; docstrings name the brief 3.3 order.
- Area: harness-docs

### TESTS-23 — C9 — tests/pipeline_with_fixtures.py:40-47
- Code: `shutil.rmtree(dst)` (46); run_tests.remove_tree has the onexc / onerror handler for read-only files.
- Rule: brief: Windows hazards.
- Disposition: FIX — use run_tests.remove_tree (moved to a shared helper).
- Area: harness-docs

### TESTS-24 — C9 — tests/test_port.py:25-63
- Code: `bad = [f for f in ("atlas_core.py", "tlib.py", "PORT_MANIFEST.tsv") if not same_text(...)]` (58-59); every
  conversion of a ported body fails this test.
- Rule: CORE-15 (core.md); D1 twins (the old method's values stay as twins).
- Disposition: TEST — replace the text pin by a numeric twin test: on the synthetic data the W0 / unscaled twins equal
  the old method's outputs; change it in the same round as CORE-15 / CORE-17 / CORE-87.
- Area: core

### TESTS-25 — C4 — tests/test_port.py:64-70
- Code: `C.ARTIFACT_FLAGS[:7] == tuple(A.ARTIFACT_FLAGS) and C.ARTIFACT_FLAGS[7] == C.NB_FLAG` (68); the list exists to
  define 'clean'.
- Rule: A3 (flags inert); brief 3.2 (flags.py + flags_registry.json).
- Disposition: FIX — assert the flags registry instead (ids, rule, source, level, template) in test_contract.
- Area: contract

### TESTS-26 — C9 — tests/test_port.py:45-52
- Code: `sys.exit(f"cannot read {f} at {OLD_COMMIT} from git (fetch the old branch, or pass --old): ...")` (51).
- Rule: C9 (a test that cannot run reads as a crash, not a status).
- Disposition: FIX — report SKIP with the reason when the old files are absent; the launcher counts SKIP.
- Area: harness-docs

### TESTS-27 — C3 — tahoemap/PORT_MANIFEST.tsv:1-126
- Code: Rows for DMSO_PREFIX, UNRELIABLE_PLATES ("plate13"), PROTEASOME_RE, NOISE_RNA_RE, BAD_IDS, salt_base, is_toxic,
  mark_unreliable, S_GENES, G2M_GENES (columns module, name, source_line, sha256_16).
- Rule: A1 (no name pattern or curated list influences a number); CORE-15.
- Disposition: TEST — regenerate the manifest in the round that converts these functions; rows of moved or deleted
  constants go; the manifest names which entries are label rules now living in xref.
- Area: core

### TESTS-28 — C1 — tests/checks.py:1-17
- Code: Docstring: "probable direction", direction D1-D17, "clean = not common.has_artifact on every table", tiers and
  caveats; "A planted effect the synthetic data make too small for its rule is a WARN".
- Rule: A5; brief lesson on docstrings.
- Disposition: NUMBERS-ONLY — describe each check as inputs, formula and bound.
- Area: harness-docs

### TESTS-29 — C3 — tests/checks.py:41-48, 104-125, 750-758, 1093
- Code: `col = {s: int(c) for s, c in zip(genes["symbol"][:gK], genes["col"][:gK])}` (47); `wt = {ln["cell_name"] ...}`
  (48); IL1B, CDKN1A under the drug starting 'Doxorubicin' at dose '5'; DNA_DAMAGE_5UM labels (1093).
- Rule: A1 relabel test; brief 3.7 (compare_outputs, relabel_synthetic).
- Disposition: TEST — checks address planted entities through the keys recorded in the truth (see the generator item),
  so run_all can run on every relabel variant.
- Area: harness-docs

### TESTS-30 — C2 — tests/checks.py:53-56
- Code: `check("effects", "plate13 unreliable, failed well removed", ...)`: "plate13" in info.json unreliable_plates and
  failed_wells.csv >= 1 row.
- Rule: A4 (every well written); A3 (flags inert).
- Disposition: FIX — assert the failed well and plate13's wells are present in every layer with their flag ids, and that
  their twin values exist.
- Area: core

### TESTS-31 — C2 — tests/checks.py:75-102
- Code: median_matches: `prof = cells >= min_cells & EM`, masked when ~LM or `LCPM * umi / 1e6 < e_min`; masks_applied:
  no finite DDL value where ~LM; LM == EM & (LCPM >= amb_frac x pooled_cpm).
- Rule: A4, D5 (every token in every layer); A3 (min_cells is a test_inert mode).
- Disposition: FLAG — write values for every (gene, drug-dose, line) that has counts; the measured mask and the
  min-cells state become flag arrays; the checks assert the flags and the values; test_inert's min_cells mode proves no
  value moves.
- Area: core

### TESTS-32 — C4 — tests/checks.py:146-151
- Code: `check("tables", "CDKN1A best clean raiser is a DNA-damage drug", ...)`, `"HMOX1 best clean raiser is an NRF2 /
  proteotoxic drug"` (146-151).
- Rule: A3 (no value depends on a flag), A5 ('clean'), A1 (names).
- Disposition: FIX — check that the planted drug-dose (by dd_key) is the best raiser by value; flags checked in their
  own columns.
- Area: tables

### TESTS-33 — C4 — tests/checks.py:140-145
- Code: FTH1 / FTL rows with `clean & lfc < 0`, top 3 by z contain Ciclopirox.
- Rule: A3.
- Disposition: FIX — rank all rows by z; no clean filter; planted drug by key.
- Area: tables

### TESTS-34 — C2 — tests/checks.py:146-148
- Code: line_effects rows == gK x L, gK = genes kept by the atlas CPM cut.
- Rule: D5; A4.
- Disposition: FIX — expect G x L rows (every token) with the expression state as a flag.
- Area: tables

### TESTS-35 — C2 — tests/checks.py:150-169
- Code: every drug_line_top row |z| >= t; t >= 4; line_fold_min == log2 1.5.
- Rule: A4 (capped lists state k of N; the full list is elsewhere).
- Disposition: TEST — check that drug_line_top states k of N per line and that every omitted row is in line_effects /
  the tensor.
- Area: tables

### TESTS-36 — C3 — tests/checks.py:182-192, 269-301
- Code: null genes = SYNTH genes outside planted sets; HMOX1 top 10 partners contain >= 5 of NRF2_CORE | NRF2_EXT;
  strong null pairs share > 0.1 -> "warn".
- Rule: A1 relabel test; WARN rule (see run_tests item).
- Disposition: TEST — null and planted genes from the truth keys; the 0.1 bound becomes FAIL, not WARN.
- Area: space

### TESTS-37 — C4 — tests/checks.py:214-233
- Code: `exp_all = np.where(meas, ((Az <= -3) & ~untrusted[:, None]).sum(axis=0), -1)`; `exp_cln = ... & ~art ...`.
- Rule: A3 (no count depends on a flag); flag tallies are their own columns.
- Disposition: FIX — n_dd_depleted counts every drug-dose; flag tallies (k of them flagged, by flag id) in flag_tally
  columns.
- Area: tables

### TESTS-38 — C2 — tests/checks.py:34, 236-266
- Code: `SINGLE_CONTEXT_SETS = ("ONE_DOSE",)` (34): sets planted at one dose are not judged for coherence.
- Rule: A4 concerns outputs, not test choices.
- Disposition: KEEP — keep; the check text states k of N sets judged and names the left-out set.
- Area: space

### TESTS-39 — C8 — tests/checks.py:236-266
- Code: `np.random.default_rng(0)`; |mean cos| < 0.05.
- Rule: A6.
- Disposition: KEEP — keep.
- Area: space

### TESTS-40 — C9 — tests/checks.py:423-468, 551-640
- Code: map_physics and map_views return `"warn"` without Playwright; WARN passes.
- Rule: harness lesson: a surface passes only when every unit was compared.
- Disposition: FIX — SKIP status, counted; required in the integration round.
- Area: harness-docs

### TESTS-41 — C2 — tests/checks.py:500-546
- Code: side-panel lists = drug_effects rows sorted by sign x z, cut at n_drugs plus the unflagged rows among the first
  nd beyond the cut; alert == not clean; "planted toxic drug-doses shown with '⚠ toxic'" (543).
- Rule: A3 (no list cut depends on a flag); A4 (k of N); A5 ('toxic', 'clean').
- Disposition: FIX — lists cut by value only with k of N; flag ids shown beside rows; the check reads flag ids from the
  registry.
- Area: surfaces

### TESTS-42 — C2 — tests/checks.py:477-495
- Code: groups = module (m > 0) or module-arm; m1 < 0.5 m0 and m1 <= 0.03.
- Rule: A4 concerns outputs; the measure is test-side.
- Disposition: KEEP — keep; state the number of genes left out in the check text.
- Area: space

### TESTS-43 — C3 — tests/checks.py:650-668
- Code: `tahoe gene HMOX1` names Dimethyl fumarate or Auranofin and >= 3 NRF2 targets among the 15 shown.
- Rule: A1 relabel test.
- Disposition: TEST — pass the planted gene's current label from the truth keys; keep the k of N check.
- Area: surfaces

### TESTS-44 — C1 — tests/checks.py:753-948
- Code: headings "upstream - what probably acts on TP53", "TP53 activity strengthens CDKN1A's drug response", `f"{tgt} →
  {src}: none can exist"`, grades, cap_keep(alerts, n).
- Rule: D2, A5; brief 3.5 (direction replaced by comparisons).
- Disposition: DELETE — delete; test_comparisons checks the comparisons look-up rows (numbers, keys, k of N).
- Area: comparisons

### TESTS-45 — C9 — tests/checks.py:950-1090 (981)
- Code: `old = os.path.join(os.path.dirname(html), "_test_no_direction.html")` (981) is written beside OUT/map.
- Rule: D2; C9 (tests must not write into OUT).
- Disposition: DELETE — delete with direction; harness rule: checks write only under their work directory.
- Area: comparisons

### TESTS-46 — C1 — tests/checks.py:1096-1381
- Code: edge format (grade in ABC, sign in -1/0/1), grade A rule, "TP53 activity makes the cells more sensitive", view
  order by grade then q, `tahoe status` next "direction -> validate -> ...", report "## 10. Direction".
- Rule: D2, A5; brief 3.5.
- Disposition: DELETE — delete; replaced by test_comparisons (p, q, effect sizes, counts) and test_xref_genotype for D2
  tables.
- Area: comparisons

### TESTS-47 — C1 — tests/checks.py:1386-1505
- Code: DIR_NOTE "**Positive controls**", "[[TP53]] → it (grade", "TP53 activity lowers the cells' numbers";
  `v.load_literature()`.
- Rule: D2, D3, A5.
- Disposition: DELETE — delete; a vault test for the comparisons notes goes into test_vault.
- Area: surfaces

### TESTS-48 — C3 — tests/checks.py:732-739, 877
- Code: `return "SYNTH0881"` (739) when the truth has no entry.
- Rule: A1; C9 silent fallback.
- Disposition: FIX — fail when the truth lacks the entry; read the planted gene by key.
- Area: harness-docs

### TESTS-49 — C9 — tests/checks.py:1509-1555
- Code: AST scan of tahoemap/, tests/, tools/ for has_artifact / ARTIFACT_FLAGS (imports, attributes, aliases),
  ATLAS_FLAG_FILES = (atlas_core.py, common.py, tests/test_port.py).
- Rule: brief lesson: ft_scan catches attribute and import-alias reads and scans every module; flag thresholds only in
  FLAG_FUNCTIONS.
- Disposition: TEST — becomes test_contract's ft_scan over every module (flag ids and flag thresholds read only inside
  FLAG_FUNCTIONS).
- Area: contract

### TESTS-50 — C4 — tests/checks.py:1581-1615
- Code: `len(ARTIFACT_FLAGS) == 8`, last == NB_FLAG, CAVEAT_FLAGS disjoint.
- Rule: A3, A5.
- Disposition: FIX — assert flags_registry.json (id, rule, source, level, template) instead.
- Area: contract

### TESTS-51 — C4 — tests/checks.py:1616-1627
- Code: `clean == not has_artifact(flags)` on drug_effects, drug_line_top, line_effects best_*_clean_all.
- Rule: A3, A5 (no 'clean' columns).
- Disposition: DELETE — delete; test_inert (blank, random, extreme) proves every non-flag output is unchanged.
- Area: tables

### TESTS-52 — C4 — tests/checks.py:1630-1731 (1712-1714)
- Code: tier 'artifact', NB_FLAG in the flags of record, rows at planted genes |z| >= 3 'not clean', NB_CLEARED '(not
  this gene)'; `"(e) the flagged copy is never a planted gene's best clean raiser"` (1714).
- Rule: A3 (flags inert), A5 (tier words).
- Disposition: FIX — check that the planted copy carries the neighbour flag id and its evidence numbers (shared genes,
  share) and that its values and ranks are unchanged by the flag; no best-clean assertion.
- Area: tables

### TESTS-53 — C1 — tests/checks.py:1733-1754
- Code: report section 4 rows "| artifact |", "| top dose |" with orientation counts.
- Rule: A5.
- Disposition: NUMBERS-ONLY — rows named by flag id with counts.
- Area: validate-genotype

### TESTS-54 — C7 — tests/checks.py:1756-1766
- Code: nb_modules: graph/modules.parquet drugs_up / drugs_down items for the copy carry "⚠" + NB_FLAG.
- Rule: A1 / brief 3.3 (numeric tables carry keys; labels and flags joined in surfaces).
- Disposition: FIX — drugs_up / drugs_down hold dd keys and values; labels and flag ids are joined by the surfaces; the
  check moves to test_surfaces_rules.
- Area: space

### TESTS-55 — C1 — tests/checks.py:1768-1789
- Code: `Dm._flags_text` " [artifact flags: " in drug-dose list items.
- Rule: D2.
- Disposition: DELETE — delete.
- Area: comparisons

### TESTS-56 — C6 — tests/checks.py:1798-1823
- Code: TL_DD on 3 drug-doses, TL_RISE only on rising rows; info translation_inhibitors members, not_members
  'TOMIVOSERTIB' (drug_classes.json).
- Rule: brief 3.6 (drug_classes.json off by default, `--with-suite-lists`, xref only); A2.
- Disposition: OPTION-OFF — the TL tokens become xref flags present only with `--with-suite-lists`; test_xref checks
  them with the option on and their absence with it off.
- Area: reference-xref

### TESTS-57 — C6 — tests/checks.py:1821-1833
- Code: "- Class: " line "translation inhibitor (blocks the ribosome)", "code constant (".
- Rule: brief 3.6; A5 (mechanism words).
- Disposition: OPTION-OFF — class lines only with `--with-suite-lists`, labelled as suite lists.
- Area: surfaces

### TESTS-58 — C2 — tests/checks.py:1835-1850
- Code: report sections 1 and 9 with VA.TL_WORDS and "without translation inhibitors:".
- Rule: A4 (nothing removed); brief 3.6.
- Disposition: OPTION-OFF — with `--with-suite-lists` the report gives both lists (all drug-doses and the suite-list
  subset), each with k of N; without the option only the full list.
- Area: validate-genotype

### TESTS-59 — C5 — tests/checks.py:1853-1873
- Code: `lfc_vs_dmso - lfc == mean plate_offset` of the used wells' plates (atol 1e-5); CDKN1A plate2 offset 0.62 +-
  0.25.
- Rule: D1 (twins).
- Disposition: KEEP — keep.
- Area: tables

### TESTS-60 — C4 — tests/checks.py:1871-1903
- Code: n_dd_depleted & abundance_trusted & in_growth_analysis; the clean variant; `selective = TB.selective_mask(sel_z,
  n_genes)` (sel_z >= SEL_Z and n_genes >= SEL_MIN_GENES).
- Rule: A3; A5.
- Disposition: FIX — counts flag-free; sel_z and n_genes stay statistics; 'selective' becomes a flag id with its
  thresholds in the registry.
- Area: tables

### TESTS-61 — C3 — tests/checks.py:1907-1930
- Code: selective in >= 4 KRAS lines and <= 1 other; "warn" when the planted drug only leads.
- Rule: A1 relabel test; WARN rule.
- Disposition: TEST — planted lines by key; FAIL below the bound.
- Area: tables

### TESTS-62 — C7 — tests/checks.py:1935-1944
- Code: tp53_status in {altered, not recorded, unknown}; planted wt lines read 'not recorded'.
- Rule: A2 / D2 (genotype in the xref layer).
- Disposition: XREF — the status moves to xref/genotype; the check moves to test_xref_genotype.
- Area: validate-genotype

### TESTS-63 — C9 — tests/checks.py:1946-1965
- Code: drugs.dose_plates "dose: plate well, ..." parsed with a regex.
- Rule: C9 (text round trip).
- Disposition: FIX — structured columns (dose, plate key, well key); the check reads them.
- Area: tables

### TESTS-64 — C7 — tests/checks.py:1967-1981
- Code: mechanism_classes holds "translation inhibitor" and "TOP2 poison"; ChEMBL 93 of 94; Carbamazepine
  annotation_alert; targets / moa_fine / moa_broad columns.
- Rule: A2; brief 3.3 (numeric stages never read reference); TABLES-03.
- Disposition: XREF — move to test_xref against xref/crossref tables.
- Area: reference-xref

### TESTS-65 — C7 — tests/checks.py:1995-2022
- Code: `TB.DD_FROM_DRUGS` chembl_mechanisms, annotation_alert on drugdoses.parquet; README "is an alert, not an
  artifact flag", "'translation inhibitor' is a caveat".
- Rule: A2; A5.
- Disposition: XREF — move to test_xref; README words replaced by flag ids.
- Area: reference-xref

### TESTS-66 — C1 — tests/checks.py:2038-2054
- Code: NR3C1 -> GLUCO sign +1 >= 40%, MTOR -> RIBI >= 7, HMGCR -> CHOL sign -1 >= 40%; "compounds annotated to ...".
- Rule: D2.
- Disposition: DELETE — delete; the D2 drug-target xref table (no arrows or signs) is tested in test_xref.
- Area: comparisons

### TESTS-67 — C7 — tests/checks.py:2056-2077, 1343-1363
- Code: `want = ["build", "effects", "tensor", "reference", "tables", ..., "direction", "validate", ...]` (2058-2059);
  next stages "direction -> validate -> vault -> map -> explorer".
- Rule: brief 3.3 stage order; lesson: stage order build ... comparisons, then reference, xref ...
- Disposition: FIX — the expected order is the brief 3.3 list from the contract; check_numeric_tree proves no numeric
  stage reads reference or xref.
- Area: contract

### TESTS-68 — C1 — tests/checks.py:2080-2104
- Code: alert "lineage: both genes are expressed in few lines"; lines_jaccard 1.0.
- Rule: A5.
- Disposition: NUMBERS-ONLY — check the numbers (n_lines_a, n_lines_b, shared, Jaccard, p) and a neutral flag template.
- Area: space

### TESTS-69 — C1 — tests/checks.py:2105-2124
- Code: rinfo keys rows_novel_candidate, pairs_novel_candidate, novel_assessed, novel_blocked_by, rows_known.
- Rule: A5 ('novel'); A2 ('known' comes from cross-references).
- Disposition: NUMBERS-ONLY — counts named by definition; 'known' counts move to the xref layer.
- Area: space

### TESTS-70 — C2 — tests/checks.py:2127-2163
- Code: drug_similarity holds 50 rows per drug-dose, sorted by cos_pooled; no k of N.
- Rule: A4.
- Disposition: UNCAP — store every pair (or k of N with the full matrix in embed/), check k of N.
- Area: space

### TESTS-71 — C1 — tests/checks.py:2127-2163
- Code: resembles_note only on unreliable-only drug-doses, naming another drug.
- Rule: A5.
- Disposition: NUMBERS-ONLY — numbers only (nearest dd key, cos, rank); text joined in surfaces.
- Area: space

### TESTS-72 — C3 — tests/checks.py:2140-2163
- Code: salt_form_alert on drug-doses whose salt_base names match.
- Rule: A1 (name patterns); A2.
- Disposition: XREF — salt grouping is an xref name rule (listed as a rule-caused difference in variant K).
- Area: space

### TESTS-73 — C2 — tests/checks.py:2140-2163
- Code: broad_components.csv top 5 each way.
- Rule: A4.
- Disposition: UNCAP — every line with its loading; k of N in any shortened view.
- Area: space

### TESTS-74 — C1 — tests/checks.py:2166-2186
- Code: covariate_kinds, covariate_tag columns (words such as 'technical').
- Rule: A5.
- Disposition: NUMBERS-ONLY — keep cov_* r and rho; drop the kind words or define them as flag ids with thresholds.
- Area: space

### TESTS-75 — C6 — tests/checks.py:2210-2260
- Code: lab_hdac label_source 'drug class' with "histone deacetylase inhibitor"; lab_ribi "the curated proteasome set
  then names that module"; lab_controls NRF2, DREAM, E2F, proteasome.
- Rule: brief 3.6 (control_sets.json, drug_classes.json off by default).
- Disposition: OPTION-OFF — label checks run only with `--with-suite-lists`; default runs check enrichment numbers of
  published lists.
- Area: validate-genotype

### TESTS-76 — C1 — tests/checks.py:2220-2252
- Code: lab_gluco label startswith "raised by"; lab_ribi "lowered by" or "warn".
- Rule: A5.
- Disposition: NUMBERS-ONLY — labels are set names with overlap, fold and q; drug association as numbers.
- Area: validate-genotype

### TESTS-77 — C1 — tests/checks.py:2269-2287
- Code: median lines expressing < LINEAGE_MAX_SHARE x n_lines -> "⚠ lineage-restricted".
- Rule: A5.
- Disposition: NUMBERS-ONLY — the number of lines and the share; a flag id with its threshold.
- Area: validate-genotype

### TESTS-78 — C7 — tests/checks.py:2288-2299
- Code: section 3 "Tahoe / ChEMBL", "| Tahoe class |", "Annotation agreement".
- Rule: A2 (validate runs after xref).
- Disposition: KEEP — keep in validate; words limited to source names and counts.
- Area: validate-genotype

### TESTS-79 — C6 — tests/checks.py:2300-2313
- Code: line_controls.csv Trametinib AUROC >= 0.9; tp53_wt best AUROC >= 0.8.
- Rule: brief 3.6 (5 line controls off by default).
- Disposition: OPTION-OFF — with `--with-suite-lists` only; default checks test the planted groups by key.
- Area: validate-genotype

### TESTS-80 — C2 — tests/checks.py:2315-2323
- Code: section 10 "Not counted", "evidence from falls"; direction.P53_TARGETS list.
- Rule: D2; A4; brief 3.6.
- Disposition: DELETE — delete with direction.
- Area: comparisons

### TESTS-81 — C1 — tests/checks.py:2325-2335
- Code: novel_edges.csv lineage / read-sharing columns; metrics 'novel edges'.
- Rule: A5 ('novel').
- Disposition: NUMBERS-ONLY — file and columns named by definition (pairs without a cross-reference entry).
- Area: validate-genotype

### TESTS-82 — C9 — tests/checks.py:2338-2405
- Code: copytree with `os.link` for explorer/data, tensor, atlas (copy2 fallback, 2359); relations, tables, embed, graph
  ... are copied: tens of GB at real size, beside OUT.
- Rule: brief section 2 (220 GB disk); disk_need.
- Disposition: FIX — hard-link every file (copy only small files that are rewritten), refuse when links fail at real
  size, or run on a toy output; disk_need preflight.
- Area: surfaces

### TESTS-83 — C9 — tests/checks.py:705-736
- Code: `TD.check`, `TS.check`, `TE.check`; exceptions become FAIL.
- Rule: brief 3.5, 3.7.
- Disposition: FIX — replace test_direction by test_comparisons; add the per-package rules tests.
- Area: harness-docs

### TESTS-84 — C2 — tests/checks.py:2404-2433
- Code: with --redo no stand-in group file is left.
- Rule: A4 concerns outputs; stale inputs must go.
- Disposition: KEEP — keep.
- Area: core

### TESTS-85 — C6 — tests/test_mechanisms.py:36-48
- Code: `REAL = {"drugs": 379, "chembl_matched": 377, "chembl_with_mechanism": 284, "annotation_alerts": 19, ...}` with
  member lists of TOP2_POISON, TOP1_POISON, TRANSLATION_ELONGATION, GR_AGONIST, PARP_TRAPPER, HDAC_INHIBITOR,
  PROTEASOME_INHIBITOR, TUBULIN_STABILISER, TUBULIN_DESTABILISER.
- Rule: brief 3.6 (drug_classes.json off by default, suite lists in xref only).
- Disposition: OPTION-OFF — class cases run with `--with-suite-lists`; the real counts come with the cache release they
  were measured on.
- Area: reference-xref

### TESTS-86 — C1 — tests/test_mechanisms.py:115-172
- Code: action_direction AGONIST -> up, inhibitor -> down; "Mechanism differs", "Targets differ", "Action differs".
- Rule: D2 (no arrows, signs or grades), A5.
- Disposition: NUMBERS-ONLY — test the D2 table columns (Tahoe targets, ChEMBL targets, overlap counts, action type as
  given by ChEMBL).
- Area: reference-xref

### TESTS-87 — C9 — tests/test_mechanisms.py:228-260
- Code: `print("  [SKIP] the real ChEMBL cache ...")` (258).
- Rule: harness lesson: counts by status.
- Disposition: FIX — SKIP status counted by the shared helper.
- Area: harness-docs

### TESTS-88 — C3 — tests/test_mechanisms.py:115-125
- Code: molecule_key drops salt words and spells Greek letters.
- Rule: brief lesson: in variant K, xref columns that read label text by rule are listed beside the rule.
- Disposition: KEEP — keep in test_xref; the rule is listed as a rule-caused difference.
- Area: reference-xref

### TESTS-89 — C3 — tests/test_tables_rules.py:137-152
- Code: `"(Kinase X inhibitor, Tahoe moa_fine): probably a real class effect. Not flagged." in al` (142).
- Rule: A1, A2 (annotation read in the numeric stage); A5.
- Disposition: XREF — the numeric neighbour flag ignores annotations; a same-annotation flag is an xref flag; test both.
- Area: tables

### TESTS-90 — C1 — tests/test_tables_rules.py:97-161
- Code: "Probably a local problem on this part of plate2." (161); "which shows them at its other doses too".
- Rule: A5.
- Disposition: NUMBERS-ONLY — flag template with numbers (shared genes, share, distance, wells).
- Area: tables

### TESTS-91 — C4 — tests/test_tables_rules.py:185-210
- Code: clean = not has_artifact; tokens "(not this gene)", "rise under a translation inhibitor", "cell-cycle shift
  (explains ~12% here)".
- Rule: A3, A5.
- Disposition: FIX — test flag ids and templates from the registry; no clean; 'explains' replaced by the share number.
- Area: tables

### TESTS-92 — C2 — tests/test_tables_rules.py:213-236
- Code: `selective = sel_z >= SEL_Z & ng >= SEL_MIN_GENES (20) & measured`; sel_z = (r - median_r) / max(1.4826 MAD,
  SEL_MAD_FLOOR).
- Rule: A3 (thresholds only in FLAG_FUNCTIONS); A4.
- Disposition: FLAG — keep rel and sel_z as statistics for every (drug-dose, line); 'selective' becomes a flag id.
- Area: tables

### TESTS-93 — C7 — tests/test_tables_rules.py:244-256
- Code: 'altered' / 'not recorded' / 'unknown' from drivers text or metadata.
- Rule: D2, A2.
- Disposition: XREF — move to test_xref_genotype.
- Area: validate-genotype

### TESTS-94 — C2 — tests/test_relations_rules.py:31
- Code: `FILTERED = ("same locus", "read-through risk", "not replicated", "not reproduced")   # the vault filters
  these`.
- Rule: A4.
- Disposition: UNCAP — the vault lists every row with its flags; test_vault asserts nothing is filtered (k of N where
  capped).
- Area: surfaces

### TESTS-95 — C3 — tests/test_relations_rules.py:43-127
- Code: "NAMPT pseudogene 9" found by the HGNC name only (65); paralogue at >= 95% identity; source "Compara 112 +
  HGNC".
- Rule: A1, A2.
- Disposition: XREF — read-sharing pairs are xref facts; relations writes numbers only; the xref layer adds the flag.
- Area: space

### TESTS-96 — C1 — tests/test_relations_rules.py:167-178
- Code: "often move together whatever their regulation (10.6% of such pairs reach |cos| >= 0.5 here, ..." (171).
- Rule: A5.
- Disposition: NUMBERS-ONLY — keep the numbers (share, lines, J, p); neutral template.
- Area: space

### TESTS-97 — C1 — tests/test_relations_rules.py:179-221
- Code: columns novel_candidate, known; "same locus (<= 50 kb apart: neighbours can correlate without regulation)".
- Rule: A5; A2 (locus from the GTF is xref).
- Disposition: NUMBERS-ONLY — distance in bp as an xref column; no 'novel' column.
- Area: space

### TESTS-98 — C7 — tests/test_relations_rules.py:240-256
- Code: "include 4 GR agonist drug-doses ... It may act like them, or carry a signal from another well" (246).
- Rule: A1, A2, A5.
- Disposition: XREF — embed writes neighbours as numbers; annotation of neighbours in xref.
- Area: space

### TESTS-99 — C3 — tests/test_relations_rules.py:257-270
- Code: "Salt forms disagree ... (signatures differ)" / "(strength differs)".
- Rule: A1, A5.
- Disposition: XREF — an xref name rule with numbers (cos, strength ratio).
- Area: space

### TESTS-100 — C2 — tests/test_relations_rules.py:271-284
- Code: top 5, cos_pooled non-increasing, ties by dd, NaN last.
- Rule: A4.
- Disposition: UNCAP — every pair stored; the test checks k of N.
- Area: space

### TESTS-101 — C1 — tests/test_relations_rules.py:285-299
- Code: tag "moves with cells per well (cell loss) across drug-doses (r +1.00"; covariate_kinds 'technical'.
- Rule: A5.
- Disposition: NUMBERS-ONLY — covariate r and rho with their names; no kind words.
- Area: space

### TESTS-102 — C8 — tests/test_relations_rules.py:285-308
- Code: rng(0); module_covariates(seed=1, n_perm=50); partner_preservation top=15, k=1, chance 1/3.
- Rule: A6.
- Disposition: KEEP — keep (seeds from keys.label_free_seed once that exists).
- Area: space

### TESTS-103 — C6 — tests/test_validate_rules.py:93-105
- Code: `V.CURATED_FIRST` (97-102): the METALLOTHIONEIN control set beats HALLMARK_HYPOXIA.
- Rule: brief 3.6.
- Disposition: OPTION-OFF — only with `--with-suite-lists`; default label = published set by its statistics.
- Area: validate-genotype

### TESTS-104 — C1 — tests/test_validate_rules.py:108-123, 226-258
- Code: `txt == "weak: Degradation of DVL (12 of 218 genes, q 4e-02)"` (112); priority control > strong set > drug class
  > weak > lineage > genes.
- Rule: A5.
- Disposition: NUMBERS-ONLY — every set with overlap, fold and q; no 'weak'/'strong' words; ordering by q then fold,
  ties marked.
- Area: validate-genotype

### TESTS-105 — C7 — tests/test_validate_rules.py:134-170
- Code: `md["_drug_label"] == "raised by histone deacetylase inhibitors"`; "this class leads 1 of 5 modules" (166-167).
- Rule: A2, A5, brief 3.6.
- Disposition: OPTION-OFF — drug-class labels only with `--with-suite-lists` in xref; default: drug-dose association
  numbers.
- Area: validate-genotype

### TESTS-106 — C7 — tests/test_validate_rules.py:175-196
- Code: `"lineage: expressed mainly in 4 lines (including 4 of the 5 Bowel lines)"` (190).
- Rule: A5; A2 (organ from metadata).
- Disposition: NUMBERS-ONLY — line counts as numbers; organ counts in xref; neutral flag.
- Area: validate-genotype

### TESTS-107 — C2 — tests/test_validate_rules.py:205-224
- Code: "this class leads 2 of 4 modules, too many to name a module" (219).
- Rule: A4.
- Disposition: UNCAP — write the association for every class; any shortened view says k of N.
- Area: validate-genotype

### TESTS-108 — C8 — tests/test_validate_rules.py:260-266
- Code: `V.auroc_perm(x, g, 2000, 1)` (263).
- Rule: A6.
- Disposition: KEEP — keep.
- Area: validate-genotype

### TESTS-109 — C9 — tests/test_validate_rules.py:269-273
- Code: `V._split_where("plate3 G8 next to H8; plate4 A4 next to B4, B5")` (270).
- Rule: C9 text round trip.
- Disposition: FIX — structured well-key columns.
- Area: validate-genotype

### TESTS-110 — C6 — tests/test_fix_back.py:1-22, 299-312
- Code: "findings F1-F7, R1, R5, R7, R9, R11, PC-1, PC-2, PC-4, PC-5"; UNIT names (299-312).
- Rule: D3 (review layer deleted); brief lesson on docs.
- Disposition: NUMBERS-ONLY — name each case by the rule it tests.
- Area: harness-docs

### TESTS-111 — C1 — tests/test_fix_back.py:62-72
- Code: `b.startswith("⚠ toxic")`, `"caveat: rise under a translation inhibitor"` (67).
- Rule: A5; A3.
- Disposition: FIX — marks are flag ids from the registry; no 'toxic', no 'caveat'.
- Area: surfaces

### TESTS-112 — C6 — tests/test_fix_back.py:74-84, 315-347
- Code: `CM.TL_RISE` only where the cell rises; f2: TL_RISE iff lfc > 0 for drug-doses with TL_DD.
- Rule: brief 3.6; A3.
- Disposition: OPTION-OFF — xref flag with `--with-suite-lists` only.
- Area: reference-xref

### TESTS-113 — C1 — tests/test_fix_back.py:86-142, 387-401
- Code: "a shared deletion can explain it" (122-125), "known target of TP53", "TOP2 poisons act through the DNA damage
  they cause" (134); trap arrows by regex "poison|trapper|stabiliser" (387).
- Rule: D2, A5.
- Disposition: DELETE — delete.
- Area: comparisons

### TESTS-114 — C4 — tests/test_fix_back.py:143-160
- Code: tiers 'top dose' / 'dose response'; sig |z| >= 3.0; "Pairs 3 or more wells apart pass this test too".
- Rule: A3, A5.
- Disposition: FIX — flag ids with the numbers (shared genes at each dose, chance rate).
- Area: tables

### TESTS-115 — C7 — tests/test_fix_back.py:162-171
- Code: "drugs that act on DNA directly (ChEMBL target: DNA)", "glucocorticoid receptor agonists".
- Rule: A2, A5, brief 3.6.
- Disposition: OPTION-OFF — only with suite lists; source names verbatim.
- Area: validate-genotype

### TESTS-116 — C9 — tests/test_fix_back.py:173-187
- Code: `"A549 (24.2), Calu-1 (21.7)"` parsed (181).
- Rule: C9 text round trip.
- Disposition: FIX — read drug_line_response sel_z directly.
- Area: surfaces

### TESTS-117 — C7 — tests/test_fix_back.py:189-207, 240-297, 403-424
- Code: MC.NO_MECH_UNKNOWN; `R._compara_stream` progress; `R._Req(1, 5, 52)`; status 'failed (PubChem not reached';
  R.tahoe_drugs from drugdose.csv.
- Rule: A2 (xref after numbers).
- Disposition: KEEP — keep; move into test_xref.
- Area: reference-xref

### TESTS-118 — C1 — tests/test_fix_back.py:349-366
- Code: f1: genes with TL_RISE read "raised significantly ... The strongest is ... caveat".
- Rule: A5.
- Disposition: NUMBERS-ONLY — counts and values; flag ids.
- Area: surfaces

### TESTS-119 — C9 — tests/test_fix_back.py:365
- Code: `re.search(r'"lnx":(\[.*?\]),"vault_base"', html)` (365).
- Rule: C9 fragile parse.
- Disposition: FIX — parse the tm-data JSON block (as test_surfaces.map_data does).
- Area: surfaces

### TESTS-120 — C1 — tests/test_fix_back.py:381-390
- Code: module labels without "by acts on", "by alkylates", "by intercalates".
- Rule: A5.
- Disposition: NUMBERS-ONLY — no 'raised by' labels at all.
- Area: validate-genotype

### TESTS-121 — C1 — tests/test_direction.py:1-2124
- Code: integrity (grade A rule, signs), expected_tier oracle, D1-D17, variants, fixtures, scale; report words "TP53
  activity strengthens".
- Rule: D2, A5; brief 3.5 (direction.py replaced by comparisons.py).
- Disposition: DELETE — delete; tests/test_comparisons.py checks p, q, effect sizes, counts, keys, k of N and the D2
  xref tables.
- Area: comparisons

### TESTS-122 — C9 — tests/test_direction.py:76-77, 2047-2059
- Code: `FULL_GENES = 16643`, `MEM_LIMIT_GB = 3.0`; extrapolation linear in genes.
- Rule: brief section 2 (G = 62,713); test_scale.
- Disposition: FIX — test_scale measures comparisons at G = 62,713 (or extrapolates from two widths with the curve
  shown) against mem_need.
- Area: comparisons

### TESTS-123 — C9 — tests/test_direction.py:1494-1612, 1671-1862, 1504-1520
- Code: make_small_fixture / make_fixture write DDL_z blocks of 500 genes; `_link_or_copy_lfc` hard-links DDL_lfc to
  DDL_z; `del Zt` closes the memmap.
- Rule: brief lessons: toy fixtures write the real _parts.json format; close memory maps before replace / delete.
- Disposition: TEST — a shared fixture writer that writes the stage's real file set (incl. _parts.json, row_group_genes)
  and closes memmaps explicitly.
- Area: comparisons

### TESTS-124 — C9 — tests/test_direction.py:82-91
- Code: the case's truthy return (including the string "warn") -> PASS.
- Rule: harness lesson (counts by status).
- Disposition: FIX — shared status helper.
- Area: harness-docs

### TESTS-125 — C9 — tests/test_direction.py:2061-2124 (2070, 2092)
- Code: `subprocess.run([...run_tests.py...], cwd=REPO, check=False)` (2092); `--write-fixture` (2070).
- Rule: C9 silent failure; tests should not rewrite repository files without review.
- Disposition: FIX — fail when the prerequisite run fails; fixture writers write to the work dir and print the diff.
- Area: harness-docs

### TESTS-126 — C3 — tests/test_direction.py:918, 1044, 1119, 1232
- Code: `MS.P53_ACTIVITY` (918); `HEAVY_SYN = ("DLD-1", "HCT116", "RKO", "LoVo", "SW48")` (1044); fallbacks "SYNTH0872"
  (1119), "SYNTH0881" (1232).
- Rule: A1 relabel test.
- Disposition: TEST — test_comparisons reads planted genes and lines by key from the truth.
- Area: comparisons

### TESTS-127 — C7 — tests/test_direction.py:836-876
- Code: chembl_members; `Dm.allele_change("p.G12C") -> "G12C"`; `Dm._gap` CDKN2A-CDKN2B 7,602 bp.
- Rule: D2, A2.
- Disposition: XREF — move to test_xref_genotype (alleles, gaps) and test_xref (ChEMBL).
- Area: validate-genotype

### TESTS-128 — C8 — tests/test_direction.py:878-914
- Code: rng(5); `Dm._level_direction` seed 100 + h.
- Rule: A6 (seeds label-free).
- Disposition: TEST — test_comparisons uses keys.label_free_seed and checks seed invariance under permutation (variant
  P).
- Area: comparisons

### TESTS-129 — C9 — tests/test_direction.py:1400-1419
- Code: same edges and max q diff < 1e-9 with `--chunk 97`.
- Rule: brief 3.2 (TAHOEMAP_TEST_CHUNKS=min|7 for tests).
- Disposition: TEST — every chunked stage runs with TAHOEMAP_TEST_CHUNKS=min and 7 in test_invariance; outputs equal.
- Area: harness-docs

### TESTS-130 — C1 — tests/fixtures/direction_v2_seed0.tsv, direction_v5_seed0.tsv, direction_v6_seed0.tsv
- Code: columns source_col, target_col, target_dd, kind, grade (B / C), sign (-1 / 0 / 1), q; v6 equals v5.
- Rule: D2, A5.
- Disposition: DELETE — delete; a comparisons fixture (keys, p, q, effect) written by the reviewed fixture writer.
- Area: comparisons

### TESTS-131 — C9 — tests/test_surfaces.py:252-298, 781, 856, 924, 951, 1006, 1058, 1208, 1311, 1358, 1418, 1484
- Code: `return "warn", "an older output (no tables VERSION 5): not checked"`; `n_fail = sum(1 for _n, ok, _d in res if
  ok is not True and ok != "warn")` (1484).
- Rule: harness lesson: a surface passes only when every unit was compared.
- Disposition: FIX — SKIP status; the integration round requires zero SKIP for these checks.
- Area: harness-docs

### TESTS-132 — C2 — tests/test_surfaces.py:329-369 (358)
- Code: `alert = want >= 0 and a[t + o + 3] > 0 and fl[a[t + o + 3] - 1][1] == 1` (358); -1 below the line_z cut.
- Rule: A3 (no value or order depends on a flag); A4.
- Disposition: FIX — best by value only; flag ids shown; rows below the cut keep their values with k of N.
- Area: surfaces

### TESTS-133 — C1 — tests/test_surfaces.py:371-437
- Code: `decode_dir`: "S → tgt [grade] ...", 'cells under '; DV.cap(df, HM.N_DIR).
- Rule: D2, A5.
- Disposition: DELETE — delete; map comparisons panel tested in test_surfaces_rules.
- Area: surfaces

### TESTS-134 — C2 — tests/test_surfaces.py:81-83, 447-682
- Code: MAP_KOFN "k of N <what> shown · all N in the explorer"; KOFN; registry text cut at 500 characters with a link to
  the full text; "(k of N modules shown, the largest; ...)".
- Rule: A4.
- Disposition: KEEP — keep.
- Area: surfaces

### TESTS-135 — C3 — tests/test_surfaces.py:447-541, 847-911
- Code: map_panel candidates CDKN1A / HMOX1 / TP53; lookup_wave2 gene CDKN1A, a TL drug, Dexamethasone.
- Rule: A1 relabel test.
- Disposition: TEST — pick entities by key from the truth or by data (largest n_up); labels read at run time.
- Area: surfaces

### TESTS-136 — C1 — tests/test_surfaces.py:699-747
- Code: MOVES WITH excludes "novelty" lines; `return "warn", (... --top 0 and query.main(top='all') ...)` (741).
- Rule: A5; harness WARN rule.
- Disposition: NUMBERS-ONLY — no 'novelty' wording; `--top all` required (FAIL when absent).
- Area: surfaces

### TESTS-137 — C7 — tests/test_surfaces.py:749-752, 822-826, 847-1010
- Code: `TP53_VALUES = {"altered", "not recorded", "unknown"}`; `WILD_TYPE_OK = (..., "presumed wild type", ...)`;
  "TP53: not recorded (presumed wild type, not confirmed)".
- Rule: D2, A2, A5 ('presumed').
- Disposition: XREF — genotype status from xref/genotype with the recorded values only; no presumption text.
- Area: validate-genotype

### TESTS-138 — C6 — tests/test_surfaces.py:765-845
- Code: TL drug note "- Class: ... translation inhibitor ... (code constant ("; `_tl_drug` reads info
  translation_inhibitors.
- Rule: brief 3.6.
- Disposition: OPTION-OFF — only with `--with-suite-lists`.
- Area: surfaces

### TESTS-139 — C4 — tests/test_surfaces.py:801-808
- Code: "⚠ Like a neighbouring well: <nb_alert>" vs "Neighbouring well: ...".
- Rule: A3, A5; brief 3.2 (templates in flags_registry.json).
- Disposition: FIX — flag text rendered from the registry template; the check reads the template.
- Area: contract

### TESTS-140 — C5 — tests/test_surfaces.py:811-814, 1152-1191, 1193-1298, 1300-1422
- Code: '| vs DMSO (rough) |'; `Q._dmso` marks the other sign with '*'; map code -f-2 when |x| >= log2(1.2) and the sign
  differs.
- Rule: D1 (twins kept); A5 ('rough').
- Disposition: NUMBERS-ONLY — keep the twin column, named by its definition (fold vs the plate's DMSO wells); the sign
  mark is a flag id with its threshold.
- Area: surfaces

### TESTS-141 — C9 — tests/test_surfaces.py:810-814
- Code: pattern header >= 100 notes, 'vs DMSO (rough)' >= 100.
- Rule: C9 seed tuning.
- Disposition: TEST — derive the expected count from the data (genes with drug-doses at >= 2 doses).
- Area: surfaces

### TESTS-142 — C1 — tests/test_surfaces.py:835-838
- Code: `n_false = sum("| false (group) |" in x ...)`, `n_none = sum("no arrow passed." in x ...)`.
- Rule: D2.
- Disposition: DELETE — delete.
- Area: surfaces

### TESTS-143 — C6 — tests/test_surfaces.py:847-911
- Code: `MC.members(out, 'GR_AGONIST')` at dose 5 -> Dexamethasone query.
- Rule: brief 3.6.
- Disposition: OPTION-OFF — pick the planted drug-doses by key from the truth.
- Area: surfaces

### TESTS-144 — C8 — tests/test_surfaces.py:847-911
- Code: 30 random 20-gene signatures; `Q.signature_null(..., seed=k)`; share of p <= 0.05 in [0.02, 0.09].
- Rule: A6.
- Disposition: KEEP — keep.
- Area: surfaces

### TESTS-145 — C4 — tests/test_surfaces.py:913-1015
- Code: flw == CM.FLAG_TEXT for NB_FLAG, NB_TOP, NB_CLEARED, TL_DD, TL_RISE; panel "Mechanism classes the rules use:
  translation inhibitor".
- Rule: brief 3.2 (registry), 3.6.
- Disposition: FIX — texts from flags_registry.json; class lines only with suite lists.
- Area: contract

### TESTS-146 — C7 — tests/test_surfaces.py:913-1015, 1300-1422
- Code: "Annotations: Tahoe and ChEMBL", "⚠ The two annotations disagree: "; drug records al == tables/drugs
  annotation_alert; search "(Tahoe) <moa_fine>".
- Rule: A2; TABLES-03.
- Disposition: XREF — surfaces read the annotation columns from the xref layer; the checks follow.
- Area: reference-xref

### TESTS-147 — C2 — tests/test_surfaces.py:1042-1150
- Code: "no similarity ranking: ... moves no gene at |z| >= 3 or q < 0.10 (no pooled signature); the 50 stored rows are
  the first other drug-doses in row order, not a ranking".
- Rule: A4.
- Disposition: UNCAP — every pair stored with cos (NaN where undefined) and k of N in views.
- Area: space

### TESTS-148 — C3 — tests/test_surfaces.py:1042-1150
- Code: "other than noise-class RNAs (its 2 rows of tables/drug_effects, which the signature leaves out)"
  (NOISE_RNA_RE).
- Rule: A1 (name patterns).
- Disposition: LABEL-FREE — signatures use every gene; noise class becomes an xref flag.
- Area: space

### TESTS-149 — C8 — tests/test_surfaces.py:1033-1040
- Code: value_counts order picks the drug-dose.
- Rule: test-side choice.
- Disposition: KEEP — keep; break ties by dd key when keys exist.
- Area: surfaces

### TESTS-150 — C7 — tests/test_surfaces.py:1300-1422
- Code: module drug lists end ' µM (+' in graph/modules.parquet drugs_up / drugs_down.
- Rule: A1; numeric tables carry keys.
- Disposition: FIX — dd keys and values in graph; labels joined in surfaces.
- Area: space

### TESTS-151 — C7 — tests/test_surfaces.py:163-192
- Code: HM._snippet cut at FN_CHARS with '…'; function / ncbi_summary text.
- Rule: A2 (surfaces join xref after the numbers).
- Disposition: KEEP — keep; path follows the xref layer.
- Area: surfaces

### TESTS-152 — C9 — tests/test_explorer.py:35-50
- Code: `REAL = {"genes": 16643, "columns": 16646, ...}` plus row counts incl. direction/edges 102,590,
  validation/novel_edges.csv 2,815.
- Rule: brief section 2 (G = 62,713); D5.
- Disposition: FIX — dims from common (G = 62,713, C = G + modules); row counts from a real-width synthetic run;
  direction rows go.
- Area: surfaces

### TESTS-153 — C9 — tests/test_explorer.py:51-54, 694-761
- Code: REAL_BYTES_PER_ROW; `Gr*54/(Gs*ccs)`; map projected at 25e6; flags.js x30; x1.34; + 2.0e6; Gr / 16.
- Rule: brief section 2; lesson: disk_need from schema.
- Disposition: FIX — project from schema dtypes and dims (common.disk_need), constants named with their source.
- Area: surfaces

### TESTS-154 — C9 — tests/test_explorer.py:62-110 (82)
- Code: `self.DD = {k: np.load(os.path.join(fx, f"DD_{k}.npy")) for k in ("lfc", "z", "qup", "qdn", "poseff")}` = 5 x
  284 MB at real size.
- Rule: brief: memory at real size.
- Disposition: FIX — mmap_mode='r' and per-bucket reads.
- Area: surfaces

### TESTS-155 — C9 — tests/test_explorer.py:145-178
- Code: G and P dicts of D x C float32 x 8 plus two int64 D x C.
- Rule: brief: memory.
- Disposition: FIX — compare bucket by bucket.
- Area: surfaces

### TESTS-156 — C9 — tests/test_explorer.py:206-254
- Code: `d = np.repeat(np.arange(D), gK)`, `g = np.tile(np.arange(gK), D)` (210-211): 71M int64 each; flag_strings over
  71M object strings twice (tens of GB).
- Rule: brief: memory.
- Disposition: FIX — per-bucket flag-id arrays; compare ids, not strings.
- Area: surfaces

### TESTS-157 — C4 — tests/test_explorer.py:206-254
- Code: dclean == clean; FLAG_WORDS incl. "cell-cycle shift (explains".
- Rule: A3, A5.
- Disposition: FIX — flag ids and templates from the registry; no clean.
- Area: contract

### TESTS-158 — C9 — tests/test_explorer.py:256-314
- Code: `de.iloc[i]` per row; at real size and with drug_effects uncapped (71M rows) infeasible.
- Rule: C9.
- Disposition: FIX — vectorised compare per bucket.
- Area: surfaces

### TESTS-159 — C9 — tests/test_explorer.py:302, 640-641; tests/test_explorer_browser.py:411-413, 816, 1024
- Code: `range((c.gK + 15) // 16)`, `c.gene_shard(b_ * 16)`, `col // 16`, `g_id(col // 16)`.
- Rule: C9 silent mismatch when E.BUCKET changes.
- Disposition: FIX — use E.BUCKET.
- Area: surfaces

### TESTS-160 — C2 — tests/test_explorer.py:256-314
- Code: notable = |z| >= TB.KEEP_Z or q < TB.Q_CUT.
- Rule: A4; TABLES-05.
- Disposition: UNCAP — expect every (gene, drug-dose) row.
- Area: surfaces

### TESTS-161 — C1 — tests/test_explorer.py:338-379, 459-484
- Code: views "dir-groups.edges", "dir-groups.groups", "groups.groups", "val.novel_members"; direction/edges
  mechanism_class, expected_false_group ...
- Rule: D2, A5.
- Disposition: DELETE — delete direction views; rename tables by definition.
- Area: surfaces

### TESTS-162 — C6 — tests/test_explorer.py:381-427
- Code: control_sets.csv best_dd_up / down parsed by `"^(.+) (\S+) uM \("`; direction drug_target rows by
  `DV.T.salt_base(name)`; toy "Irinotecan 0.5 uM (+2.2, ⚠ toxic)" (416).
- Rule: brief 3.6; D2; A5; C9 text parse.
- Disposition: OPTION-OFF — control sets only with suite lists, read from structured columns; direction part deleted; no
  'toxic'.
- Area: surfaces

### TESTS-163 — C7 — tests/test_explorer.py:429-457
- Code: lines.parquet drivers 'gene(type)' and driver_changes parsed by regex.
- Rule: A2, D2; C9 text parse.
- Disposition: XREF — xref/genotype table with structured columns.
- Area: validate-genotype

### TESTS-164 — C7 — tests/test_explorer.py:459-484
- Code: drugdoses mechanism_classes, drugs chembl_*, annotation_alert, embed resembles_note, graph covariate_kinds.
- Rule: A2, A5.
- Disposition: FIX — column lists come from schema.py roles.
- Area: surfaces

### TESTS-165 — C2 — tests/test_explorer.py:486-562
- Code: t_new_tables union of rows equals the source; t_docs every column documented; t_inventory covers all files.
- Rule: A4.
- Disposition: KEEP — keep.
- Area: surfaces

### TESTS-166 — C1 — tests/test_explorer.py:569-616
- Code: `("Doxorubicin (hydrochloride)", ("toxic",)), ("Bortezomib", ("toxic", "transcription drop"))` (589); MTAP
  position flags; NFE2L2 level arrows.
- Rule: A5, D2.
- Disposition: NUMBERS-ONLY — planted numbers and flag ids; direction part deleted.
- Area: surfaces

### TESTS-167 — C2 — tests/test_explorer.py:625-629
- Code: `t_ok = "TRIM72" in set(b["symbol"].astype(str))` (627) for below.js.
- Rule: D5.
- Disposition: FIX — TRIM72 present in every layer with the zero-read flag.
- Area: surfaces

### TESTS-168 — C9 — tests/test_explorer.py:618-619
- Code: `fwt = T.get("failed_well") or {"sample": "smp_1727", "plate": "plate3"}` (619).
- Rule: C9 silent fallback.
- Disposition: FIX — fail when the truth lacks it.
- Area: harness-docs

### TESTS-169 — C4 — tests/test_explorer.py:631-656
- Code: genes whose highest-z drug-dose carries an artifact flag keep it at row 0.
- Rule: A3 (order flag-free).
- Disposition: KEEP — keep (inertness test); use E.BUCKET.
- Area: surfaces

### TESTS-170 — C8 — tests/test_explorer.py:658-669
- Code: manifest_sha256 identical.
- Rule: A6.
- Disposition: KEEP — keep.
- Area: surfaces

### TESTS-171 — C9 — tests/test_explorer.py:671-692
- Code: files <= 10 MB, <= 1000 entries per folder, relative paths <= 80 characters.
- Rule: Windows path length.
- Disposition: KEEP — keep.
- Area: surfaces

### TESTS-172 — C9 — tests/test_explorer.py:871-889
- Code: `return True, "peak memory cannot be read on this system; ..."` (885).
- Rule: C9 silent pass.
- Disposition: FIX — SKIP status.
- Area: harness-docs

### TESTS-173 — C9 — tests/test_explorer.py:112-133, 905-950
- Code: _copy_out copy2 fallback; `shutil.rmtree(work, ignore_errors=True)` (944).
- Rule: disk at real size; Windows read-only files left silently.
- Disposition: FIX — disk_need preflight; shared remove_tree with the read-only handler; report leftovers.
- Area: surfaces

### TESTS-174 — C9 — tests/test_explorer_browser.py:12, 2029
- Code: `emit("Playwright", lambda: ("warn", "Playwright for Python is not installed: the browser checks are skipped
  ..."))`.
- Rule: harness lesson.
- Disposition: FIX — SKIP counted; required in integration.
- Area: harness-docs

### TESTS-175 — C9 — tests/test_explorer_browser.py:101-112
- Code: `shutil.copy2(s, d)` (111) when os.link fails; trees m1, m2, m4, m5, m5b and built.
- Rule: disk at real size.
- Disposition: FIX — refuse the copy fallback above a size; disk_need preflight.
- Area: surfaces

### TESTS-176 — C6 — tests/test_explorer_browser.py:149-166
- Code: ANN_FIXTURE: CDKN1A / NQO1 / POLH records with HGNC ids, coordinates and function text.
- Rule: brief (AI-compiled content not presented as sourced data).
- Disposition: FIX — cut the records from the cached HGNC / NCBI files with source and version, or label them 'made-up
  fixture text' and assert structure only.
- Area: harness-docs

### TESTS-177 — C9 — tests/test_explorer_browser.py:188-281 (237)
- Code: `self.DD = {k: np.load(...) for k in ("lfc", "z", "qup", "qdn")}` (237).
- Rule: brief memory.
- Disposition: FIX — mmap_mode='r'.
- Area: surfaces

### TESTS-178 — C3 — tests/test_explorer_browser.py:188-281, 476-526, 1933-1956
- Code: dd_tox = Doxorubicin (hydrochloride) 5; a549 by cell_name; 'Lung' == 5 lines; '#/plate/plate3'.
- Rule: A1 relabel test; seed tuning.
- Disposition: TEST — pick by key / data; counts from the data.
- Area: surfaces

### TESTS-179 — C9 — tests/test_explorer_browser.py:279, 1102
- Code: `"file://" + web.replace(os.sep, "/") + "/index.html"` gives file://C:/... on Windows.
- Rule: brief Windows.
- Disposition: FIX — pathlib.Path(...).as_uri().
- Area: surfaces

### TESTS-180 — C7 — tests/test_explorer_browser.py:432-474
- Code: drug fields chembl_name, chembl_mechanisms, chembl_targets, mechanism_classes; `"not recorded (presumed wild
  type)"` (461); group fields.
- Rule: A2, A5, D2.
- Disposition: XREF — search fields follow the xref layer; no presumption text; direction groups go.
- Area: reference-xref

### TESTS-181 — C2 — tests/test_explorer_browser.py:476-578
- Code: `t1.startswith("1 match: below the detection cut 1")` (573).
- Rule: D5.
- Disposition: FIX — TRIM72 found as a measured token with its zero-read flag.
- Area: surfaces

### TESTS-182 — C1 — tests/test_explorer_browser.py:627-727
- Code: '#/group/cmp:<n>', '#/browse/arrows', direction tabs; '#/set/<control source>/<set>'; '#/module/S_PHASE'.
- Rule: D2; brief 3.6; A1 (module by name).
- Disposition: DELETE — delete direction routes; control sets with suite lists only; named modules from xref.
- Area: surfaces

### TESTS-183 — C2 — tests/test_explorer_browser.py:729-971
- Code: "Showing D of D"; CSV bit-exact; "Showing k of N; N − k = h hidden by: significant up".
- Rule: A4.
- Disposition: KEEP — keep.
- Area: surfaces

### TESTS-184 — C8 — tests/test_explorer_browser.py:973-1016
- Code: evidence thresholds 0.2 / 0.5, fdr 0.1 near-threshold allowance.
- Rule: C8 ties at thresholds documented.
- Disposition: KEEP — keep.
- Area: surfaces

### TESTS-185 — C2 — tests/test_explorer_browser.py:1047-1084
- Code: `n_with == "100"` (1080).
- Rule: A4.
- Disposition: UNCAP — k of N with the full partner list stored.
- Area: space

### TESTS-186 — C9 — tests/test_explorer_browser.py:1086-1126
- Code: 'warn' when map missing or no explorer_base.
- Rule: harness lesson.
- Disposition: FIX — SKIP / FAIL.
- Area: harness-docs

### TESTS-187 — C1 — tests/test_explorer_browser.py:1191-1347
- Code: direction/groups altered_lines / intact_lines; embed/components most_sensitive_lines; 'cmp' n_edges.
- Rule: D2, A5.
- Disposition: DELETE — genetics from xref/genotype; loadings as numbers; direction parts deleted.
- Area: surfaces

### TESTS-188 — C6 — tests/test_explorer_browser.py:1349-1460
- Code: drug_classes effect 'translation'; Annotations block; [data-resembles]; Trametinib by name; selective rows.
- Rule: brief 3.6; A2; A5.
- Disposition: OPTION-OFF — class parts with suite lists; annotations from xref; numbers for resemblance and
  selectivity.
- Area: surfaces

### TESTS-189 — C6 — tests/test_explorer_browser.py:1471-1712, 2001
- Code: `("review fixes: q below 1e-45, both annotations, no pooled signature, vs DMSO, alert labels, top dose", ...)`.
- Rule: D3.
- Disposition: NUMBERS-ONLY — name the cases by rule.
- Area: harness-docs

### TESTS-190 — C7 — tests/test_explorer_browser.py:1471-1712
- Code: "mechanism (Tahoe): <moa_fine>", "mechanism (ChEMBL): ...", "⚠ Tahoe and ChEMBL disagree"; tables v7 drugdoses
  chembl_mechanisms / annotation_alert.
- Rule: A2; TABLES-03.
- Disposition: XREF — read from xref.
- Area: reference-xref

### TESTS-191 — C1 — tests/test_explorer_browser.py:1471-1712
- Code: R3 "drug-doses most like"; R8 direction alert labels; R10 'top dose' △ "alert, not an artifact flag" and
  'artifact' ⚠.
- Rule: A5, D2, A3.
- Disposition: NUMBERS-ONLY — cos values; flag ids from the registry; direction part deleted.
- Area: surfaces

### TESTS-192 — C9 — tests/test_explorer_browser.py:1816
- Code: `zo = np.argwhere(np.isfinite(L) & ~np.isfinite(Z))` over G x D x L (3.55e9 values: two 3.55 GB bool arrays).
- Rule: brief memory.
- Disposition: FIX — per-gene blocks.
- Area: surfaces

### TESTS-193 — C9 — tests/test_explorer_browser.py:1545, 1732, 1794, 1946
- Code: `time.sleep(0.3)`, `0.4`, `0.5`.
- Rule: C9 flaky.
- Disposition: FIX — wait for a page condition.
- Area: surfaces

### TESTS-194 — C4 — tests/test_explorer_browser.py:1829-1848
- Code: cells_wells list < min_cells -> reason text.
- Rule: A3 (min_cells is a test_inert mode).
- Disposition: FLAG — values from every well; min-cells as flag; test_inert min_cells.
- Area: core

### TESTS-195 — C7 — tests/test_explorer_browser.py:1892-1903
- Code: `f"mean of {n_wt} of {len(wt)} TP53 not recorded (presumed wild type) lines"` (1901).
- Rule: D2, A5.
- Disposition: XREF — groups from xref/genotype; recorded values only.
- Area: validate-genotype

### TESTS-196 — C1 — tests/test_explorer_browser.py:1905-1931
- Code: direction/info.json tests; "\d+ into · \d+ from · \d+ to cell numbers".
- Rule: D2.
- Disposition: DELETE — delete.
- Area: surfaces

### TESTS-197 — C9 — tests/test_explorer_browser.py:1958-1988
- Code: TARGETS ms (47-49).
- Rule: brief section 2.
- Disposition: KEEP — keep; run at real width in integration.
- Area: surfaces

### TESTS-198 — C6 — tests/test_export.py:148-151, 202-298
- Code: `REVIEW = ["review/reviews/gene/TP53.json", "review/notes/gene/TP53.md", ...]` must be copied and listed.
- Rule: D3.
- Disposition: DELETE — delete the REVIEW list and its checks.
- Area: surfaces

### TESTS-199 — C9 — tests/test_export.py:135-138
- Code: "review/cache/pubmed/ab/abcdef.json", "review/dry_run/summary.json", "review/keys_state.json",
  "review/.run.lock" ...
- Rule: D3.
- Disposition: DELETE — delete the review entries; keep tensor, pseudobulk, hf, downloads, *.tmp, .pipeline.lock,
  .job.pid.
- Area: surfaces

### TESTS-200 — C1 — tests/test_export.py:139-142, 269-272
- Code: DIRECTION list; `want = [..., "`direction`", "probable direction", ..., "`review/cache`",
  "`review/keys_state.json`", ...]` (269-272).
- Rule: D2, D3, A5.
- Disposition: DELETE — comparisons/ files; README words by definition.
- Area: surfaces

### TESTS-201 — C6 — tests/test_export.py:143-147
- Code: SECOND_WAVE incl. reference/drug_classes.parquet, direction/gene_tests, direction/selectivity.
- Rule: brief 3.6; D2.
- Disposition: OPTION-OFF — drug_classes only with suite lists; direction files renamed.
- Area: surfaces

### TESTS-202 — C7 — tests/test_export.py:280
- Code: `"README.md: the stage stamps in the pipeline's order (reference right after tensor)"` (280).
- Rule: brief 3.3.
- Disposition: FIX — order from the contract.
- Area: contract

### TESTS-203 — C9 — tests/test_export.py:98-100
- Code: `hashlib.sha256(fh.read())` (100) on RELEASE_ASSETS atlas/effects/*.npy (284 MB each at real size).
- Rule: brief memory.
- Disposition: FIX — hash in 1 MiB blocks.
- Area: surfaces

### TESTS-204 — C9 — tests/test_export.py:473-498, 544-733
- Code: skipped cases return True.
- Rule: harness lesson.
- Disposition: FIX — SKIP status.
- Area: harness-docs

### TESTS-205 — C9 — tests/test_export.py:811-887
- Code: skipped when os.name == 'nt' or bash / git missing.
- Rule: brief Windows.
- Disposition: FIX — SKIP; a Windows runner covers publish.ps1.
- Area: harness-docs

### TESTS-206 — C9 — tests/test_export.py:650-655, 713-717, 774
- Code: `X._free_bytes = ...` (650); `os.link = no_link` (713); `os.path = ntpath` (774).
- Rule: single-threaded test.
- Disposition: KEEP — keep.
- Area: surfaces

### TESTS-207 — C9 — tests/test_export.py:153-173, 328-367
- Code: rm_tree with onexc / onerror; cli._inside with ntpath.
- Rule: brief Windows (normcase / realpath).
- Disposition: KEEP — keep; move rm_tree to the shared helper.
- Area: surfaces

### TESTS-208 — C9 — tests/test_windows.py:75-76
- Code: `from tahoemap.review import fake as F, keys as K, runner as R, tools as TL` (76).
- Rule: D3 (REVIEW-DATA-DOCS-379).
- Disposition: DELETE — remove the import and the review cases.
- Area: harness-docs

### TESTS-209 — C9 — tests/test_windows.py:460-523
- Code: `key = "sk-ant-fake-1234567890abcdef-KEYW"` (462) written to keys files (UTF-8, BOM, UTF-16).
- Rule: brief: API keys are never written to disk; D3.
- Disposition: DELETE — delete.
- Area: harness-docs

### TESTS-210 — C6 — tests/test_windows.py:525-616
- Code: `import httpx2`; a provider API endpoint URL (584); `import test_review as TR` (593).
- Rule: D3; brief (no provider identifiers).
- Disposition: DELETE — delete; link_entry moves to the shared helper if another test uses it.
- Area: harness-docs

### TESTS-211 — C9 — tests/test_windows.py:133-222 (156)
- Code: `"review run" in str(got) and "Excel" in str(got)` (156).
- Rule: D3.
- Disposition: FIX — message lists the remaining holders; test follows.
- Area: core

### TESTS-212 — C9 — tests/test_windows.py:119-123
- Code: `windows()` = `patched(os, name='nt')`; os.path stays posixpath.
- Rule: brief Windows.
- Disposition: TEST — add a Windows CI runner for the file, lock and path cases.
- Area: harness-docs

### TESTS-213 — C9 — tests/test_windows.py:982-1008
- Code: `if os.name == "nt": ... return 0` (986-990).
- Rule: C9 silent pass.
- Disposition: FIX — run the real-OS variants on Windows; SKIP only what needs simulation.
- Area: harness-docs

### TESTS-214 — C9 — tests/test_windows.py:741-742
- Code: `XP.x_id(c_) for c_ in (0, 16642)`; `XP.dg_id(184)`.
- Rule: brief section 2.
- Disposition: FIX — x_id(G - 1) from dims; drop dg_id.
- Area: surfaces

### TESTS-215 — C1 — tests/test_windows.py:823-899 (846)
- Code: `"TP53 → CDKN1A  [B]  ⚠ same locus"` (846); names direction/gene_tests.parquet, direction/selectivity.parquet.
- Rule: D2.
- Disposition: DELETE — delete the sample; rename files.
- Area: surfaces

### TESTS-216 — C7 — tests/test_windows.py:960-980
- Code: `"the stage order": "build → effects → tensor → reference → tables"` (973); "about 4.5 GB"; "--pages-max-mb
  905".
- Rule: brief 3.3; docs numbers generated.
- Disposition: FIX — brief 3.3 order; numbers generated from dims.
- Area: harness-docs

### TESTS-217 — C9 — tests/test_windows.py:224-458, 618-658, 697-821, 901-958
- Code: stream_build, pipeline_lock, git, links, query, explorer (_lp, swap, publish.ps1), https (truststore).
- Rule: brief Windows.
- Disposition: KEEP — keep.
- Area: harness-docs

### TESTS-218 — C6 — tests/test_review.py:1-3888
- Code: imports `tahoemap.review` dossier, fake, keys, runner, history (93-98); 53 cases from main (3818-3870).
- Rule: D3.
- Disposition: DELETE — delete with tahoemap/review.
- Area: harness-docs

### TESTS-219 — C6 — tests/test_review.py:339, 357-358, 650, 911, 2821-2822, 2841-2852, 2901, 3612
- Code: model identifier literals at the listed lines (not quoted here).
- Rule: brief: no model identifiers in code.
- Disposition: DELETE — deleted with the file.
- Area: harness-docs

### TESTS-220 — C9 — tests/test_review.py:101-106, 555-603, 706-743, 3189-3251, 3540-3571
- Code: `KEY3 = "sk-ant-fake-3333333333333333-KEY3"`, KEY4, KEY5 (103-105); written to work/keys.txt and script.json;
  the provider key variable set to KEY3 + newline + KEY4 (3559).
- Rule: brief: API keys never written to disk or logs.
- Disposition: DELETE — deleted with the file.
- Area: harness-docs

### TESTS-221 — C9 — tests/test_review.py:147-155
- Code: monkeypatch socket.socket.connect, connect_ex, create_connection, urllib.request.urlopen.
- Rule: C9.
- Disposition: DELETE — deleted; a reused pattern restores in finally.
- Area: harness-docs

### TESTS-222 — C9 — tests/test_review.py:746-817
- Code: duplicate: hard links tensor/*.npy (st_ino), duplicated_from.json, --repo clone, refusals.
- Rule: D3 deletes the file; cli.duplicate is kept.
- Disposition: TEST — move the case to a kept test (tests/test_cli.py or test_export.py).
- Area: harness-docs

### TESTS-223 — C9 — tests/test_review.py:1354-1478
- Code: ui#7 simulation moves > 1.5 s after the sign switch; ui#6 double-click with 300 / 450 ms gaps and a 5 px
  micro-drag pins the gene.
- Rule: D3 deletes the file; the map behaviour is kept.
- Disposition: TEST — move to the map browser test.
- Area: surfaces

### TESTS-224 — C6 — tests/test_review.py:820-1351, 1760-2107
- Code: verdicts 'established' / 'plausible' / 'indirect' / 'unverified' in the vault Literature column and map badges;
  sanitize_note; connections.parquet.
- Rule: D3, A5.
- Disposition: DELETE — delete with the vault / map literature code.
- Area: surfaces

### TESTS-225 — C4 — tests/test_review.py:2111-2145
- Code: "best trustworthy dose" only on a dose without an artifact flag; "NO dose is trustworthy".
- Rule: A3, A5, D3.
- Disposition: DELETE — delete; surfaces dossiers order by value (test_surfaces_rules).
- Area: surfaces

### TESTS-226 — C6 — tests/test_review.py:2148-2199
- Code: '## Annotations: Tahoe's and ChEMBL's, side by side'; a module counts as labelled for control / hallmark / drug
  class labels.
- Rule: D3; brief 3.6.
- Disposition: DELETE — delete.
- Area: surfaces

### TESTS-227 — C4 — tests/test_review.py:2203-2258
- Code: `Q._capped(n, k, clean)`; quotes "flagging should not remove things; add an alert".
- Rule: A3 (no list depends on a flag), A4.
- Disposition: FIX — cap by value with k of N; flag ids shown; test in test_surfaces_rules.
- Area: surfaces

### TESTS-228 — C4 — tests/test_review.py:2261-2375; tests/checks.py:753-860
- Code: `cap_keep(rows["has_alert"].to_numpy(dtype=bool), n)` (2280).
- Rule: A3.
- Disposition: FIX — cap by value only; unit test in test_surfaces_rules.
- Area: surfaces

### TESTS-229 — C9 — tests/test_review.py:3143-3186, 3625-3662, 3666-3782
- Code: run_lock (R._RunLock, R._proc_start, R._alive); stop_foreground (`bash tahoe stop`); windows_file_locks: a
  review run refuses while OUT/.pipeline.lock is held.
- Rule: D3 deletes the file; the pipeline lock and `tahoe stop` stay.
- Disposition: TEST — pipeline-lock and stop cases for pipeline commands in test_windows.pipeline_lock and a launcher
  test.
- Area: harness-docs

### TESTS-230 — C6 — tests/test_review.py:1537-1592, 2354-2362, 2379-2460
- Code: `DF.load_agent("gene-reviewer")`, `"citation-checker"`; skills files.
- Rule: D3.
- Disposition: DELETE — delete.
- Area: harness-docs

### TESTS-231 — C7 — tests/test_review.py:2379-2398
- Code: `url = f"https://www.cellosaurus.org/{cv}.txt"` in the line dossier.
- Rule: D3 (dossiers move to surfaces.py).
- Disposition: TEST — a line-page link test in test_surfaces_rules if surfaces keep the link.
- Area: surfaces

### TESTS-232 — C9 — tests/test_review.py:2879-2935
- Code: `abs(lc[0] - (10000 * 4 + 16000 * 20) / 1e6) < 0.002`.
- Rule: D3.
- Disposition: DELETE — deleted with the file.
- Area: harness-docs

### TESTS-233 — C6 — tests/fixtures/reference_cache/chembl_drugs.json
- Code: note "cut from a live fetch by make_fixture2.py"; release ChEMBL_37, fetched 2026-11-10T02:15:18Z.
- Rule: provenance of compiled content.
- Disposition: FIX — add the cutting script (tools/) or record the exact queries and release; keep the data.
- Area: harness-docs

### TESTS-234 — C9 — tests/fixtures/reference_cache/Homo_sapiens.GRCh38.112.gtf.gz
- Code: 5 header lines + 295 gene records (panel and driver genes).
- Rule: A2 (coordinates are xref).
- Disposition: KEEP — keep for test_xref / test_xref_genotype; state how it was cut.
- Area: reference-xref

### TESTS-235 — C9 — tests/ (TSI-41)
- Code: no test_invariance.py, test_inert.py, test_scale.py, compare_outputs.py, relabel_synthetic.py, test_contract.py.
- Rule: brief 3.7; A1, A3, A6 tests.
- Disposition: TEST — build them in round 1 (harness; test_contract with contract).
- Area: harness-docs

### TESTS-236 — C9 — tests/ (TSI-41)
- Code: no test_core_rules, test_comparisons, test_xref, test_xref_genotype, test_surfaces_rules, test_vault.
- Rule: brief 3.7.
- Disposition: TEST — each package adds its rules test in its round.
- Area: harness-docs

### TESTS-237 — C9 — tests/test_fix_back.py:144, test_windows.py:593-876, test_explorer_browser.py:170, checks.py:691
- Code: test_fix_back imports test_tables_rules.toy; test_windows imports test_export, run_tests, test_review; the
  browser test imports test_explorer._copy_out; checks imports test_fix_back, test_direction, test_surfaces,
  test_explorer.
- Rule: C9 (deleting one test breaks others).
- Disposition: FIX — tests/_helpers.py: status helper, remove_tree, link tree, toy fixture writer.
- Area: harness-docs

### TESTS-238 — C9 — tests/run_tests.py:62-70; test_direction.py:82-91; test_surfaces.py:1484; test_fix_back.py:48-57
- Code: WARN -> pass in run_tests, test_surfaces, test_fix_back; 'warn' -> PASS in test_direction.
- Rule: harness lesson (counts by status in every check text).
- Disposition: FIX — one status helper (PASS, FAIL, SKIP; WARN only for listed checks).
- Area: harness-docs

---

# Dependencies

## Imports between test files (break when one file is deleted or renamed)
- run_tests.py imports `tests.checks` (run_all) inside main; pipeline_with_fixtures.py imports `tests.run_tests` as RT
  (ensure_data, fresh_out, run_pipeline, check, fresh_cache) and `tests.checks`.
- checks.py imports test_fix_back (691: UNIT, output_checks), test_direction (710, 2031: check, v5_checks),
  test_surfaces (716: check), test_explorer (722: check).
- test_fix_back.py imports test_tables_rules (144: toy, run_toy).
- test_windows.py imports test_review (593: link_entry), test_export (800: refspecs_ok), run_tests (876:
  fresh_cache).
- test_explorer_browser.py imports test_explorer._copy_out (170, 194, 1050, 1164).
- test_direction.py imports make_synthetic_tahoe as MS (P53_ACTIVITY, 918).
- make_synthetic_tahoe.py and test_mechanisms.py import tahoe_meta_snapshot (DRUG_COLUMNS, DRUG_ROWS,
  CELL_LINE_ROWS, NAMED_GENES).
- Deleting test_review.py (D3) breaks test_windows.py (593); deleting test_direction.py breaks checks.py (710, 2031);
  both are changed in the same round (see the shared-helper item).

## tahoemap modules the tests import (tests change in the same round as the module)
- common (C, CM): STAGES, ARTIFACT_FLAGS, CAVEAT_FLAGS, NB_FLAG, NB_TOP, NB_CLEARED, TL_DD, TL_RISE, FLAG_TEXT,
  has_artifact, cap_keep, read_effects_index, open_memmap, replace_file, remove_file, PipelineLock, https_context,
  printable, Q_ZERO, Q_ZERO_TEXT, find_git, git_out, read_stamp.
- atlas_core, tlib (T: salt_base) in checks.py, run_tests.py, test_port.py.
- tables (TB): flag_strings, neighbour_wells, nb_gene_mask, dd_flags_of_record, gene_flag_inputs, selective_mask,
  line_selectivity, line_counts, dose_plates_text, _tp53_status, _dd_gene_scale, DD_FROM_DRUGS, VERSION, KEEP_Z,
  Q_CUT, PATTERNS, SEL_Z, SEL_MIN_GENES, SEL_MAD_FLOOR, NB_SHARE, NB_TIERS.
- mechanisms (M, MC), reference (R, RF: tahoe_drugs, read_hgnc, _compara_stream, _Req, fetch_chembl), relations (RL),
  embed (EM), graph (GR), validate (V, VA), vault (V, VA, VT), html_map (HM), query (Q), links (LK), explorer (E, XP),
  export (X), cli (plan, duplicate, run_stage, _inside, main), stream.
- direction (Dm) and direction_view (DV): checks.py, test_direction.py, test_explorer.py, test_fix_back.py,
  test_review.py, test_surfaces.py (brief 3.5 lesson: keep importable or convert in the same round as comparisons).
- tahoemap.review (dossier, fake, keys, runner, history, tools, verify, definitions): test_review.py,
  test_windows.py (76) (D3).

## Files the generator writes (read by every pipeline test)
- `D/data/train-{i:05d}-of-{N:05d}.parquet`: EXPR_SCHEMA genes list<int64>, expressions list<float32> (first entry
  token 1 / -2.0), drug, sample, BARCODE_SUB_LIB_ID, cell_line_id, moa-fine, canonical_smiles, pubchem_cid, plate;
  8,000 rows per file, row groups of 1,000, snappy.
- `D/metadata/`: cell_line_metadata, drug_metadata (incl. 'gpt-notes-approval'), gene_metadata (gene_symbol,
  ensembl_id, token_id), sample_metadata (mean_mread_count, mean_pcnt_mito float32, drugname_drugconc), the pseudobulk
  DE table (TSI-11 columns).
- `D/ground_truth.json` keys read by tests: lines[*].cell_name / tp53, groups (tp53_wt, tp53_altered, mtap_null,
  il1b_expressing), gene_sets (NRF2_CORE ...), extra_not_in_panel_spec["synthetic gene sets"] (GLUCO ...),
  failed_well, toxic_drug_doses, neighbour_copy, translation_inhibitor, lineage_plant, broad_twin,
  direction (nfe2l2_level, gluco_coactivator_null, promiscuous_gr_gene, kras_g12_selectivity, ...), params.seed.
  The renames of the generator items (keys, numbers-only truth) change these readers in the same round.
- `D/generator.key` (run_tests.ensure_data): sha1 of generator + snapshot + seed.

## Work-directory layout the tests share
- WORKDIR = /tmp/tahoemap_test (tempfile.gettempdir()/tahoemap_test on Windows) or TAHOE_TEST_DIR; `data_seed{N}`,
  `out_seed{N}` (+ `out_seed{N}.data.key`), `reference_cache_seed{N}`, `test_results.json`; test_surfaces
  DEFAULT_OUT = tempdir/tahoemap_test/out_seed0; test_explorer work dir `dirname(OUT)/explorer_test_work/`.
- run_tests.py `test_results.json` = {counts: {PASS, WARN, FAIL}, results: [{stage, check, status, detail}]}; the
  status change (SKIP) changes this format: the launcher and CI read it.

## Fixture formats
- `tests/fixtures/reference_cache/` is copied to `reference_cache_seed{N}` and passed as `--reference-cache`:
  chembl_drugs.json (keys source, chembl_release, fetched, structure_route, note, drugs, molecules, mechanisms,
  targets, tahoe_rows, requests) and Homo_sapiens.GRCh38.112.gtf.gz (GTF). The reference stage reads them by name.
- direction_v*_seed0.tsv: TSV with header source_col, target_col, target_dd, kind, grade, sign, q (deleted with
  direction).
- tahoemap/PORT_MANIFEST.tsv: TSV module, name, source_line, sha256_16 (read by test_port.py and written by
  tools/port_from_old.py).

## Output formats the tests read (changed by other areas; tests follow)
- Explorer shards (E.read_shard, g_id / x_id / p_id / dr_id / l_id / m_id / dg_id, BUCKET), MANIFEST.tsv (path, bytes,
  sha256), manifest.json manifest_sha256, hosts.js TAHOE_HOSTS, map tm-data JSON in map/gene_map.html, vault
  `.tahoemap-paths.json`, export MANIFEST.tsv, stages/*.json stamps (version, info).

## Ownership summary of the items
- harness-docs (62): TESTS-01..06, 08..23, 26, 28..29, 40, 48, 83, 87, 110, 124..125, 129, 131, 168, 172, 174, 176, 186,
  189, 204..205, 208..210, 212..213, 216..222, 229..230, 232..233, 235..238.
- core (7): TESTS-24, 27, 30..31, 84, 194, 211.
- tables (16): TESTS-32..35, 37, 51..52, 59..61, 63, 89..92, 114.
- space (24): TESTS-36, 38..39, 42, 54, 68..74, 95..102, 147..148, 150, 185.
- comparisons (14): TESTS-07, 44..46, 55, 66, 80, 113, 121..123, 126, 128, 130.
- reference-xref (12): TESTS-56, 64..65, 85..86, 88, 112, 117, 146, 180, 190, 234.
- validate-genotype (23): TESTS-53, 58, 62, 75..79, 81, 93, 103..109, 115, 120, 127, 137, 163, 195.
- surfaces (72): TESTS-41, 43, 47, 57, 82, 94, 111, 116, 118..119, 132..136, 138, 140..144, 149, 151..156, 158..162,
  164..167, 169..171, 173, 175, 177..179, 181..184, 187..188, 191..193, 196..201, 203, 206..207, 214..215, 223..228,
  231.
- contract (8): TESTS-25, 49..50, 67, 139, 145, 157, 202.
