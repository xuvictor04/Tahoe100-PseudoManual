# Independent review: explorer-data (obj/explorer-data at 0104f045)

Scope: plan/brief.md, plan/spec/read/explorer-data.md, contract 1, 8, 9, the delivery and the diff
finalized...obj/explorer-data. Every run below used TAHOEMAP_TEST_MEMORY_GB=6 and `--memory-gb 6`. The scratch folder
is `review/explorer-data/` (below: R). Fixture: a hard-linked copy of the builder's seed-0 OUT (W/out0, G 1,222,
D 283, L 18) with the explorer stage rerun from the worktree (`R/o1`).

Checks that passed (no finding): the stage on the fixture (exit 0, 0.6 min, peak RSS 657 MB against need 0.64 GB);
`tests/test_explorer_rules.py --out R/o1` 38 of 38 PASS; an independent TSF1 decoder (`R/dec.py`, written from the
format, not from tsf_reader) gives x parts (DDL_* as float16, W1, plate_base), p parts (DD_z), g parts (every gene_dd
row and column of bucket 3, list columns included) and xr/g slices (xref/genotype/response/D) equal to their sources
bit for bit; the 59 split files of `export DEST --max-file-mb 1` join to the source sha256; `export DEST --explorer`
then `publish.sh` against two local bare repositories: exit 0, refs afterwards exactly finalized (untouched), site and
main, d/hosts.js on the site branch pinned to the data commit; `--pin-data` keeps a `.git` folder of a volume; no
case-insensitive path collision in OUT/explorer or DEST; flag ids of every non-legacy `flags` column are in
d/flags.js; no int64 table value beyond int32 in the fixture (the float64 fallback of the encoder is exact to 2^53);
the final invariance and inert reports of the builder (W/reports) match the delivery table.


Summary: 5 major, 5 minor findings; no blocker. The routed data are exact where checked and every user rule on order,
labels, flags and words holds in the code and outputs checked. The major findings are: missing thresholds and
parameters of the xref parts in the meta files (ED-R1); the build's group arrays listed against R19 and a false
"release assets" reason for the 9 listed files (ED-R2); memory at real width far above need() in the cs and xg passes
(ED-R3, measured at G 1,222 and 5,000); disk_need 1.6-1.7 x the bytes written (ED-R4); per-line twins missing from
the y parts and the release tensors (ED-R5).

## ED-R1 (major): the thresholds and parameters of the xref parts are missing from d/flags.js and d/core.js

- File and line: `tahoemap/explorer.py` 1066-1070 (`Builder.write_flags`), 975-980 (`Builder.write_core`).
- Rule: R5 / 70-surfaces 6.3 (`d/flags.js`: "thresholds in effect"), 6.3 (`d/core.js`: "parameters of every stage
  from info.json["parameters"]"); contract 4.5 (thresholds in effect are in each stage's info.json).
- Problem: both read `<common.STAGE_DIRS[stage]>/info.json`. For stage xref that is `xref/info.json`, which holds only
  `version`, `parts_requested`, `parts_skipped`, `parts`; the thresholds and parameters are in
  `xref/effects/info.json`, `xref/crossref/info.json`, `xref/genotype/info.json` (contract 2.2: one folder per part).
- Check: on `R/o1`, decoding `web/d/flags.js`: 109 ids, 14 of them with a registry threshold have `thresholds: null`,
  all of stage xref (dd_cc_module_lfc_abs_gt, dd_gene_cc_share_le_lfc_left_ge, dd_module_nb_partner_same_sign,
  geno_def_gene_low_in_alt_share_ge, geno_def_other_gene_jaccard_ge, geno_def_other_gene_phi_le,
  geno_unit_heavy_lines_ratio_ge, line_gene_records_ge, module_xref_covariate_abs_r_ge, pair_paralogue_identity_ge,
  pair_same_strand_within_bp_cpm_ratio_ge, pair_shares_set_with_n_present_le, pair_string_score_ge, pair_within_bp),
  while e.g. `xref/effects/info.json["flag_thresholds"]["dd_cc_module_lfc_abs_gt"]` =
  `{'lfc_abs_gt': 0.5, 'lfc_abs_gt_with_z': 0.25, 'z_abs_min': 4.0}`. `d/core.js` `parameters` keys: comparisons,
  effects, embed, graph, reference, relations, tables, tensor, validate (no xref; `xref/<part>/info.json` each have
  `parameters`).
- Fix: for stage xref read every `xref/<part>/info.json` of `xref/info.json["parts"]` (or glob `xref/*/info.json`)
  and merge `flag_thresholds` per id; write `parameters["xref"] = {part: info["parameters"]}`. Add a rules check
  (`flags`): every id whose registry entry has thresholds has non-null `thresholds` in d/flags.js.

## ED-R2 (major): the build's group arrays are listed though each fits a volume, and the listed reason names release assets that do not exist

- File and line: `tahoemap/schema_parts/explorer_data.py` 237-243 (`routes`: every npy FileSpec with `*` or `{` in its
  path becomes `listed`, without a size test); `tahoemap/explorer.py` 1036-1043 (`write_files`: `rb = NP x G x 4` for
  each `atlas/pseudobulk/` file; reason "... the file is in OUT and in the release assets of export
  --with-effects"); `tahoemap/export.py` 861-862 (`RELEASE_FILES = ("atlas/effects/*.npy",)`, `RELEASE_TENSORS =
  ("tensor/DDL_lfc.npy", "tensor/DDL_z.npy")`) and 86-87 (`DESCRIBE["tensor"]`: "in the explorer's data volumes per
  token and in its release assets").
- Rule: R19 / brief 1 "DO NOT HIDE INFO" (a file not shown by a part is accepted only when its size is above
  `data_volume_max_mb`, with the option that would include it); A4.
- Problem: (a) `atlas/pseudobulk/group<k>.npy` is one plate group (fixture: 7 files of 1,728 = 96 wells x 18 lines
  rows each); at REAL_DIMS a file is 4,800 x 62,713 x 4 B = 1.20 GB, below 4,500 MiB, so R19 does not allow listing
  it; files.js records `real_bytes` 16,857,254,400 for each of the files (the sum over all 14). (b) The reason text
  of all 9 listed files (7 group files, tensor/R.npy, tensor/R_W0.npy) says the file is in the release assets of
  `export --with-effects`; the release assets are atlas/effects/*.npy and DDL_lfc / DDL_z only, so R, R_W0 (about 34
  GB at real size, kept by brief 1 default) and the pseudobulk counts are published nowhere. The results export
  README says the same of `tensor/` ("in the explorer's data volumes per token"), which is false for R and R_W0.
- Check: decoding `R/o1/explorer/web/d/files.js`: 9 rows with form `listed`, each with `real_bytes` 16857254400 and the
  reason above; `grep -n RELEASE_ export.py`; `np.load(group000.npy).shape` = (1728, 1222).
- Fix: route the group files (per plate: kind `pl`, the rows of the plate's profiles, split by rows above
  `file_max_mb`; or by token into `x`), with `real_bytes` per file from the per-file row count; list only files whose
  own bytes at REAL_DIMS exceed `data_volume_max_mb`. For R and R_W0 either add them to `RELEASE_TENSORS` (cut per
  gene block below 2 GiB, as `_tensor_parts` does per drug-dose block) or give an option that routes their per-token
  slices (N x L x 4 B each) to `x`, and make the reason text and the export README state what is true.

## ED-R3 (major): mem_need under-reports the cs and xg passes, which grow with G (measured at two sizes)

- File and line: `tahoemap/explorer.py` 1580-1600 (`need`: holds of steps B and C only; nothing for the cs pass and
  0.25 GB for "the whole tables of one kind"), 846-852 (`step_d`: `keyed_pass([kind], 8)`: 8 cs files = 800 sets per
  block), 650-654 (`keyed_pass`: a table not partitioned on the route key and not a projection above 64 MiB is read
  whole and held for the pass), 234-253 (`shard_texts`: a file above 95 MiB is encoded whole, then again per part).
- Rule: brief 4 lessons "mem_need counted from the arrays held at once" (the first attempt needed 5-7.5 GB while
  reporting 1.6 GB) and "comparisons level_pairs ... mem_need must match"; 70-surfaces 6.7; acceptance 8.2 (RSS within
  1.10 x mem_need + 0.10 GB).
- Problem: (a) cs: the random sets of comparisons have one row per token each in `set_tests_response` and
  `set_tests_baseline` (fixture: 60 sets x 1,222 rows; G = 5,000: 60 x 5,000); they sit in one cs block, so the pass
  holds both tables' rows of 60 x G tokens, the per-file copies and the encoded text of one file holding them (at
  REAL_DIMS 3.76 M rows per table). (b) xg: `xref/crossref/drug_target_comparisons.parquet` (rows n_tests x G, 62.5 M at
  REAL_DIMS by 50-reference-xref 5.7; partition `test`, route key `col`) is read whole for the xg pass.
- Check: a G = 5,000 fixture (`make_synthetic_tahoe.py --seed 0 --extra-tokens 3778`, `run --to map`, R/out5k) beside
  the seed-0 fixture (G 1,222), TAHOEMAP_TEST_CHUNKS=min, `--memory-gb 6`:

  | | G 1,222 | G 5,000 | per token | at G 62,713 (D, L of the fixture) |
  |---|---|---|---|---|
  | peak RSS of the stage (ru_maxrss) | 469 MB | 976 MB | | |
  | need() of the run | 0.639 GB | 0.680 GB | | 1.62 GB at REAL_DIMS |
  | cs pass, anonymous RSS above its start (`R/prof2.py x cs 8`) | +157 MB | +537 MB | 100 KB | about 6.3 GB |
  | xg pass, same (`R/prof2.py x xg 16`) | +116 MB | +288 MB | 46 KB | about 2.9 GB |
  | g pass | +210 MB | +310 MB | 26 KB | about 1.8 GB |
  | x and p passes | +31 / +69 MB | +32 / +63 MB | 0 | flat |

  At G 5,000 the stage already exceeds the acceptance bound (976 MB > 1.10 x 0.680 + 0.10 = 0.848 GB); with default
  chunks its peak was 1,536 MB. drug_target_comparisons takes 35 B per row in pandas (simulated with 12.5 M rows,
  `R/simdt.py`: 0.44 GB), so 2.2 GB at REAL_DIMS for the table alone (n_tests at real size is about 5 x the
  fixture's 206).
- Fix: (a) cut cs blocks by rows, not by 800 sets: read `set_tests_*` per file (100 sets) with `read_rows(key_range)`
  and write a file whose rows exceed a row budget in parts directly (encode each part from its row slice; never
  encode the whole file first); (b) read every table whose partition is not the route key per block with a pyarrow
  row filter on the key range (as `_filtered` does), whatever its size; (c) need() counts the cs block (60 x G rows x
  2 tables x bytes per row, plus one file's encoding) and the largest table held whole at REAL_DIMS; (d) run
  `test_scale --stages explorer` at G 62,713 (or at least a G 5,000 fixture in `size_projection`) and check RSS <=
  1.10 x need + 0.10 GB.

## ED-R4 (major): disk_need is 1.6-1.7 times the measured bytes; its ratio was never measured

- File and line: `tahoemap/explorer.py` 1539-1540 (`RATIO = 0.95`, `BOUND = 1.40`, comment "measured by test_scale
  --stages explorer", which was deferred), 1574 (table bytes = parquet bytes x scale x 3).
- Rule: acceptance 8.2 explorer-data ("measured bytes within 10 % + 1 MB of disk_bytes and <= disk_bound");
  contract 9 item 6.
- Problem: the estimate is far above the output on both fixtures (safe for the preflight, but it reports about
  95.6 GB and 20 data volumes at REAL_DIMS where the measured ratio suggests about 55-60 GB and 13 volumes; the
  volume count drives how many GitHub repositories the user creates).
- Check: `R/diskcmp.py` (need(dims_of(out), out=OUT) per disk key against the files written):

  | key | G 1,222 est / actual MB | G 5,000 est / actual MB |
  |---|---|---|
  | x/** | 138.9 / 118.0 | 586.2 / 497.5 |
  | g/** | 128.3 / 72.7 | 591.5 / 307.4 |
  | xr/g/** | 65.8 / 30.9 | 377.7 / 124.6 |
  | p/** | 60.0 / 33.1 | 218.6 / 117.3 |
  | cs/** | 40.2 / 13.3 | 145.9 / 45.3 |
  | total | 475.8 / 292.2 | 2,003.9 / 1,153.5 |

  9 of 22 keys (G 1,222) and 11 of 22 (G 5,000) are outside 10 % + 1 MB; `dr/**` at G 5,000 is above its bound
  (1.5 MB actual, bound 1.2 MB).
- Fix: measure the bytes per raw byte per kind on the two fixtures (arrays and tables separately; float16 x parts
  apart), set the constants from them, scale tables by their row expression, and make `size_projection` fail when a
  key is outside 10 % + 1 MB or above its bound on the fixture.

## ED-R5 (major): corrected per-line values without their twins in the y parts and in the release tensors

- File and line: `tahoemap/schema_parts/explorer_data.py` 79 (`LINE_DD = {"tensor/DDL_lfc.npy": "lfc",
  "tensor/DDL_z.npy": "z"}`); `tahoemap/export.py` 862 (`RELEASE_TENSORS = ("tensor/DDL_lfc.npy",
  "tensor/DDL_z.npy")`).
- Rule: D1 (every corrected value keeps its uncorrected twin, saved beside it); R9.
- Problem: the `--with-line-dd` y files hold the per-line lfc and z of a drug-dose (corrected) without lfc_W0 and
  z_unscaled; the release assets hold the exact float32 DDL_lfc and DDL_z, but not DDL_lfc_W0, DDL_lfc_raw or
  DDL_z_unscaled. The results export leaves `tensor/` out, so the exact uncorrected twins of the per-line tensor are
  published nowhere while the corrected ones are (the x parts hold all five, but as float16).
- Check: `grep -n "LINE_DD =\|RELEASE_TENSORS =" tahoemap/schema_parts/explorer_data.py tahoemap/export.py`;
  `R/destx/RELEASE_ASSETS.txt` (export --explorer on R/o1) names no DDL_*_W0 / _unscaled file.
- Fix: `LINE_DD` adds `tensor/DDL_lfc_W0.npy: lfc_W0` and `tensor/DDL_z_unscaled.npy: z_unscaled` (and lfc_raw if the
  x part keeps it), with need() step F and the y disk entry doubled; `RELEASE_TENSORS` adds DDL_lfc_W0, DDL_lfc_raw,
  DDL_z_unscaled. (If the spec's y list of two arrays is kept on purpose, record it as a deviation in the delivery and
  in docs/explorer-data.md.)

## ED-R6 (minor): d/files.js gives the reason "text file (README, signatures, notes)" for data files

- File and line: `tahoemap/explorer.py` 1045-1047 (`write_files`, the rows of `self.text_files`), 455-458
  (`step_a`: every source file with no route goes to `text_files`).
- Rule: R19 (each file not shown carries its true reason); A5 (outputs state facts).
- Problem: files with no route because every unit is legacy (`definition` starting `legacy:`) or a run fact are
  listed with form `text` and the reason "text file (README, signatures, notes): no data unit". On the fixture these
  include atlas/effects/DD_posunc.npy, expr_mask.npy, posunc.npy, drugdose.csv, genes.csv, lines.csv, plates.csv,
  wells.csv, plate_scale.csv, failed_wells.csv, embed/gene_row_mean.npy, gene_row_scale.npy, included_cols.npy,
  broad_components.csv, graph/module_scores.npy, reference/annotations.parquet, drug_annotations.parquet,
  drug_classes.parquet, drug_mechanisms.parquet, gene_coords.parquet, gene_sets.parquet, string_pairs.parquet,
  atlas/file_index.json, atlas/pseudobulk/group*_build.json.
- Check: decoding `R/o1/explorer/web/d/files.js`, rows with form `text` whose path does not end in .md/.txt/.gmt.
- Fix: give each such row the reason that holds: "legacy units only (read by <readers of the definition>; written
  until integration)" for legacy FileSpecs, "run facts only" for files whose units are all run_fact, "text file" only
  for FileSpec kinds md/txt/html/js/css/canvas/bin; keep form values distinct (`legacy`, `run_fact`, `text`).

## ED-R7 (minor): lists cut without "k of N" in console text, a README command and tsf_reader

- File and line: `tahoemap/tsf_reader.py` 264 (`meta` values cut at 100 characters with "..."), 274 (a part printed
  as JSON cut at 2,000 characters with no mark); `tahoemap/export.py` 797-798 (files over WARN_MB: first 5, then
  ", ..."; the full list is written nowhere), 733-734 (the README's check command prints `bad[:10]`), 480-481 and
  1226 (`clash[:10]` + ", ...").
- Rule: A4 / R3 (a shown list is `k of N` and names where all N are; text cuts end with "... (k of N characters)" and
  the full text is one option away).
- Problem: `python -m tahoemap.tsf_reader --root R kind key part` is the documented way to read one part in Python
  (docs/explorer-data.md); a part longer than 2,000 characters is cut silently, so the user sees fewer rows than the
  part holds and no sign of it.
- Check: `sed -n 255,280p tahoemap/tsf_reader.py`; `sed -n 795,799p tahoemap/export.py`.
- Fix: tsf_reader prints the whole part (or `--max-chars N` with "... (k of N characters)"); the export prints
  `k of N` and writes the full lists (large files, clashes) into README.md or the export record; the README command
  prints the count and every differing path.

## ED-R8 (minor): the stage's default d/hosts.js names repositories that export never creates

- File and line: `tahoemap/explorer.py` 1263-1265 (`finish`: `https://raw.githubusercontent.com/<owner>/<repo>-<volume>/main/`,
  i.e. `<repo>-data_1`); `tahoemap/export.py` 890 (`DATA_REPO`: `<repo>-data-1`); `tahoemap/links.py` docstring
  ("repositories named <repo>-data_<k>").
- Rule: 70-surfaces 6.2 / 6.8 (one naming of the data repositories; the two sections differ, so the code must pick
  one and use it everywhere).
- Problem: OUT/explorer/web/d/hosts.js on the fixture points at `<owner>/<repo>-data_1`; export and
  the publish scripts create `...-data-1`. The output's own hosts.js is only right after `export --explorer` rewrites
  it (pages opened from OUT without the local data folders, or a site published another way, fetch from a
  repository name that never exists).
- Check: `cat R/o1/explorer/web/d/hosts.js`; `R/exportx.log` ("<repo>-data-1").
- Fix: build the default URL from `export.DATA_REPO` (or one helper in links.py used by both), and fix the links.py
  docstring.

## ED-R9 (minor): legacy test blocks retired beyond the spec's list; nothing runs the publish scripts any more

- File and line: `tests/retire/explorer-data.txt` (entries test_export::too_large, explorer_export,
  explorer_command_line, publish_end_to_end, publish_ps1_end_to_end).
- Rule: 70-surfaces 10 (explorer-data retires test_export.py:98-100, 135-151, 202-298 only) and section 14 items
  TESTS-206 / TESTS-207 (KEEP: test_export.py:650-655, 713-717, 774 and 328-367 must pass on the converted output);
  contract 8.6 (a replacement implements the fixed check).
- Problem: the publish end-to-end blocks ran publish.sh / publish.ps1 twice against local bare repositories and
  checked the refs (nothing but `site` and the data `main` pushed, finalized and results untouched, one snapshot per
  branch). Their named replacement `test_explorer_rules::export_lists` only reads the script texts and the upload
  lists; no test executes the new multi-volume scripts. The KEEP blocks of TESTS-206/-207 lie inside retired blocks.
- Check: `grep -n "publish\.sh\|subprocess" tests/test_explorer_rules.py` (no execution). My own run of the exported
  publish.sh against two bare repositories (R/e2e, remotes replaced as the old block did) passed with one volume:
  exit 0, refs finalized (unchanged), site, main; site d/hosts.js pinned to the data commit. Several volumes were not
  run.
- Fix: add `test_explorer_rules::publish_end_to_end` (bash, and PowerShell when present: SKIP with reason otherwise)
  on an explorer cut into 2 data volumes (forced `data_volume_max_mb`), with the refs checks of the retired block,
  run twice; or file a request to harness to convert those test_export.py blocks instead of retiring them.

## ED-R10 (minor): unreasoned spec deviations (validation/report.md, comparisons_view, swap errors per path)

- File and line: `tahoemap/explorer.py` 455-458 and 1045-1047 (`validation/report.md` goes to `text_files`);
  `tahoemap/explorer.py` (no `comparisons_view` import: the comparisons files are read as generic routes);
  `tahoemap/explorer.py` 1532 (`"swap_fallback_errors": len(swap["errors"])`).
- Rule: 70-surfaces 6.1 (inputs: "`validation/report.md` (shown as text)"), R18 ("Comparisons are read only through
  comparisons_view"), R14 ("failures are counted per path in the stage info swap_fallback_errors").
- Problem: report.md is in d/files.js only, not shown; comparisons are read without comparisons_view (no deviation
  entry; deviation 3 covers only the per-target projection); the in-place swap keeps the failing paths in
  `swap["errors"]` and drops them, and `manifest.json` says `complete: true` although some old files may remain.
- Fix: copy validation/report.md into the web volume (d/docs.js texts or `docs/validation-report.md`); add a delivery
  deviation for reading comparisons by route (or read through comparisons_view); store the error list per path in the
  stage info and set `complete: false` in manifest.json when the in-place swap had errors (export already refuses an
  incomplete explorer).

## Answers of the builder (fix step, contract 8.1 step 6)

Every finding was reproduced first, then fixed in the package's own files, with a check of
`tests/test_explorer_rules.py` that fails on the reviewed code. Measurements: the seed-0 fixture (G 1,222) and a
fixture of 5,000 tokens (`make_synthetic_tahoe.py --seed 0 --extra-tokens 3778`, `run --to map`), both with
`TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6`; the acceptance runs after the fixes are in the delivery, section 7.

### ED-R1 - fixed
Reproduced: d/flags.js of the reviewed code had `thresholds: null` for the 14 xref ids. `explorer.stage_infos(out,
stage)` returns the info of every part of a stage with parts (`xref/<part>/info.json` for each part
`xref/info.json["parts"]` lists; the part's record there when its file is absent); `write_flags` merges the
`flag_thresholds` of every part, `write_core` writes `parameters["xref"] = {part: parameters}`. Check
`test_explorer_rules::flags` now fails when an id whose registry entry has thresholds has none in d/flags.js, or
when a stage (or part) info with parameters has no record in d/core.js: fixture 109 ids, 80 of 80 with registry
thresholds carry them; parameters of 12 stage info files (xref: crossref, effects, genotype).

### ED-R2 - fixed
(a) The build's group arrays are routed whole: `schema_parts.explorer_data.file_real_bytes` sizes ONE file of a
pattern at REAL_DIMS (axis build_row = NP / P = 4,800 rows: 1.20 GB, below 4,500 MiB), so `group*.npy` goes to
`t/atlas.pseudobulk/group<k>.js` (one folder per pattern, so the file and its `.part<j>.js` parts have one
FileSpec), read through `NpyFile` part by part (parts of at most 32 MiB raw, each encoded alone). d/files.js lists
only tensor/R.npy and R_W0.npy, each with its own `real_bytes` (16,857,254,400 B = 15.7 GiB at REAL_DIMS).
(b) The reason is `ED.listed_reason`: "size above data_volume_max_mb (4500 MiB): 15.7 GiB at REAL_DIMS; no explorer
option includes it; published whole by export --explorer --with-effects as release files below 2 GiB (cut along axis
1; RELEASE_ASSETS.txt)", and it is true: `RELEASE_TENSORS` (now defined in the schema part, export uses it) holds
the per-line tensor with every twin and R, R_W0, cut per well block (`R.part<k>.npy` + `R.parts.json` with
`well_lo`/`well_hi`). The RELEASE_ASSETS.txt header and the results README's `tensor` and `atlas/pseudobulk` texts
say where each file is. Checks: `release_assets` (every listed file above the limit by its own bytes, the reason
names where it is published; with --with-effects the 7 release tensors join along axis 1 to their sources bit for
bit), `split_large` (a group array streamed into 13 parts at a forced 1 MiB joins bit for bit; the 7 group arrays of
the explorer equal their sources), `rows_complete` (whole files joined from their parts), `units_reachable`
(listed 2).

### ED-R3 - fixed
Reproduced with the reviewed code: peak RSS (chunks min) 472 MB at G 1,222, 909 MB at G 5,000 (need 0.64 / 0.68 GB).
Causes found by profiling each pass (anonymous and file-backed RSS, tracemalloc, mallinfo): column slices of memory
maps made whole files resident (fault-around: the 39 xref/genotype arrays of the xr/g pass, 222 MB at G 5,000);
tables keyed by another column than their partition read whole (drug_target_comparisons, the relations projection,
reference/genes); the random sets of one cs file (G rows each) held and encoded whole; text built by concatenation;
the cross-reference terms read from whole tables; the allocator keeping freed blocks. Fixes: `NpyFile` (slices by
plain file reads, no map), `scan_rows` (tables not partitioned on their route key and above 4 MiB in memory read
per block in batches of 131,072 rows, key column first, row-group statistics pruned; passes with such tables in at
most 32 blocks of at most 0.25 GB), `StreamTable` (a cs file's partitioned tables counted from the key column and
read part by part when written), `write_shard`/`write_text` (parts cut up front, at most 32 MiB raw for lazily read
sources; each part compressed and base64-encoded in pieces, byte-identical to the former text), large shards written
one at a time outside the writer pool (pool at most 96 MiB), xref terms by batches with the needed columns, Arrow on
one thread with the system allocator, glibc mmap threshold 1 MB, `malloc_trim` after every block. Measured after
(chunks min, child process): G 1,222 peak 0.330 GB, need 0.707 GB; G 5,000 peak 0.489 GB, need 0.757 GB (rule
1.10 x need + 0.10 and need <= 3 x peak + 0.5: PASS both); default chunks 0.477 / 1.072 GB. `need()` is rebuilt from
the measured holds (base, key tables, what the allocator keeps: 0.075 GB + 13 KB per token, counted at every width,
and the largest pass: step B block x 3, step C, one lazy part 32 MiB x 10, the map data <= 20 MiB x 9, xref terms,
step F); need(REAL_DIMS) 2.29 GB (3.95 GB with --with-line-dd). Check `memory_need` (child process on a copy of the
fixture, and of the G 5,000 OUT given by `TAHOEMAP_EXPLORER_BIG_OUT`). Not done: test_scale at G 62,713 (the
prerequisite stages take more than an hour on the shared machine; deferred to integration as before).

### ED-R4 - fixed
Reproduced: estimate 475.8 MB against 292.2 MB written on the fixture. `need()` now estimates each key from the
run's sources: arrays from their FileSpec axes at the dims x `array_ratio` (sampled on the run's array: six slices
along the routed axis at the stored dtype, byte-planar, one zlib stream, base64), tables from their file bytes x
`TABLE_RATIO` of the kind (measured on the two fixtures) scaled by the entities of their key columns, about 1.5 KB of
header per file, the web volume and the manifests from measured per-file and per-token bytes; arrays the run did not
write are left out (the reviewed estimate counted 29 exclude_plates arrays). Measured: G 1,222: 278.5 MB estimated,
279.1 MB written; G 5,000: 1,069.0 / 1,073.1 MB; every key within 10 % + 1 MB and its bound at both widths.
`size_projection` fails when a key is outside 10 % + 1 MB or above its bound (on the fixture, and on the G 5,000
OUT when given). At REAL_DIMS from the fixture's sources: about 75 GB in 16 data volumes (113 GB with
--with-line-dd); 61 GB from the FileSpecs alone (FRESH_BYTES for a run not made yet).

### ED-R5 - fixed
`LINE_DD` holds lfc, lfc_W0, lfc_raw, z, z_unscaled (the y files carry every twin, D1, R9); step F's block and the y
disk key count the five arrays (need: `Y_BYTES` x 5 arrays; y disk D x G x L x 2 B x 5 x 1.07). `RELEASE_TENSORS`
adds DDL_lfc_W0, DDL_lfc_raw, DDL_z_unscaled (and R, R_W0: ED-R2). Checks: `line_dd` (the y files of the first and
last drug-dose hold the five parts equal to their DDL_* sources as float16), `release_assets`.

### ED-R6 - fixed
`explorer.unrouted_reason(spec)` gives each file shown by no part for want of a data unit its true form and reason:
`text` only for the text kinds, `legacy` ("legacy units only (contract 7.2): written under their e1e107c names for
the legacy readers <readers of the definition> until those land; integration removes them"), `run_fact` ("run facts
only (roles ...)"). Fixture: text 18, legacy 34, run_fact 12 (and validation/report.md as `copy`, ED-R10). Check
`inventory` compares each such row with `unrouted_reason` of its FileSpec and fails on a non-text file given the
text reason.

### ED-R7 - fixed
tsf_reader prints a part whole as JSON (every array value: numpy's own text form is not used) and cuts only with
`--max-chars N`, ending "... (N of M characters; --max-chars 0 prints all)"; meta values the same at 100 characters.
export: the files over WARN_MB are printed `k of N (all: README.md of the export)` and listed in the export README;
the README's check command prints the count and every differing path; the clash, too-large, upload-list and
unreadable-file errors print every path; the explorer's own error lists (rows, limits, self-check) print every
problem. Check `text_cuts`: no `[:n]` cut (n >= 3) or bare "..." in the owned sources except ids and fixed-width
fields, and tsf_reader's output of a 1.8 MB part is the whole part (and marked with --max-chars).

### ED-R8 - fixed
`links.data_repo(repo, volume)` / `data_repo_suffix` / `data_volume_url` are the one naming: the stage's default
d/hosts.js URL is `https://raw.githubusercontent.com/<owner>/<repo>-data-<k>/main/` (fixture:
`Tahoe100-PseudoManual-data-1`), export's `repo_suffix` calls the same helper; the links.py docstring, the
--data-url help, the export docstring and docs/explorer-data.md say `<repo>-data-<k>`. Checks: `links` (the helper's
URL equals export's for data_1, data_12, data_dd_3; {volume} substituted), `volumes` (every host of a 284-volume
explorer equals export's repository URL).

### ED-R9 - fixed
New checks that run the scripts: `publish_end_to_end` (an explorer cut into 2 data volumes, export --explorer,
publish.sh run twice against local bare repositories: exit 0 both times; the site repository's finalized and results
unchanged plus `site` with one commit; each data repository only `main`, one commit per upload list, every file,
its commit pinned in site/d/hosts.js), `publish_ps1_end_to_end` (the same with PowerShell; SKIP here: not
installed), `explorer_command_line` (the command-line export names every data repository; `--pin-data
data_2=abcdef1` pins that volume). The retire entries name these replacements, and request `explorer-data--6` asks
harness to convert the five test_export.py blocks to the volume layout so the KEEP lines of TESTS-206/-207 run
there again.

### ED-R10 - fixed
(a) validation/report.md is copied as written into the web volume (`web/validation/report.md`, FileSpec = the
source's with its text rule and cross-reference marks; d/files.js form `copy`; `inventory` checks the copy byte for
byte; `no_words` cuts its cross-reference spans as test_contract does). (b) Comparisons by route: recorded as
deviation 13 of the delivery (the explorer reads every comparisons file as rows of its FileSpec by key, as every
other source; comparisons_view is a display reader with caps and texts; no direction module is imported). (c) The
in-place swap lists every failure per path in the stamp info (`swap_fallback_errors`, `stale_not_removed`:
'explorer/<path>: <error>') and `mark_incomplete` sets `complete: false` with the failed paths in manifest.json
(export --explorer refuses it); check `swap_fallback` (rename, replace and remove made to fail on a small folder).
