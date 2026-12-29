# Delivery: explorer-data (round 8)

Branch `obj/explorer-data` from `finalized` b77debc8 (the package worktree of the build step).
The long checks ran from frozen worktrees of the same branch (detached at the commits named in section 7, last
`.../wt/explorer-data-frozen5` at 719d02cb) with work folders under /tmp (`/tmp/tahoemap_test_final5` for the final
invariance and inert runs), `TAHOEMAP_TEST_MEMORY_GB=6` and `--memory-gb 6`.

## 1. Files

| file | action | owned (contract 7.3) |
|---|---|---|
| `tahoemap/explorer.py` | rewritten: converted stage (VERSION 5, CONTRACT 2.0.0, `run_stage`, `need`) | yes |
| `tahoemap/export.py` | converted (CONTRACT 2.0.0): results and explorer export | yes |
| `tahoemap/links.py` | converted: key routes, `data_path` from EXPLORER_PATHS | yes |
| `tahoemap/tsf_reader.py` | converted: `json` columns, `restore`, `read_frames`, `read_path`, `read_part`, `volume_of` | yes |
| `docs/explorer-data.md` | rewritten (6.6); the EXPLORER_PATHS table is generated (`test_explorer_rules.py --regenerate-docs`) | yes |
| `tahoemap/schema_parts/explorer_data.py` | new: EXPLORER_PATHS, routes, FileSpecs, INNER_SPECS, options, params, xref uses | yes |
| `tests/test_explorer_rules.py` | new: 45 checks | yes |
| `tests/retire/explorer-data.txt` | new: 31 entries | yes |
| `tahoemap/direction.py`, `tahoemap/direction_view.py` | deleted | yes |
| `plan/requests/core--4.md`, `tables--1.md`, `map--1.md` | STATUS and ANSWER (requests to this package) | the requests' answers |
| `plan/requests/explorer-data--1.md` .. `--6.md` | new requests (contract 1, 2, 5; harness 3, 6; xref 4) | plan files |
| `plan/reviews/explorer-data.md` | the review, with the builder's answers (fix step) | plan file |
| `plan/deliveries/explorer-data.md` | this file | plan file |

No file of another package changed.

## 2. Design as built

- **Routes (70-surfaces 6.3).** `schema_parts/explorer_data.routes(specs, axes, dims)` routes every FileSpec of the
  explorer's source stages (build .. comparisons, reference, xref, validate) to a file kind and a part: tables by the
  entity of their partition column or first key column (role key or key_ref): col -> `g` (16 tokens per file), dd ->
  `p`, line -> `l`, module -> `m`, drug_rank -> `dr`, plate / w / vp / profile -> `pl` (by the plate of the well),
  cset -> `cs` (100 sets per file); cross-reference sources to `xg`, `xd`, `xl`, `xm`, `xu`; arrays by their axes: a
  gene axis -> `x` (one token per file; dd-first arrays -> `p`), else the first entity axis; files without an entity
  key whole to `t/<name>.js` (numeric) or `xr/v/<name>.js`; suite lists (`when = with_suite_lists`) to `xr/suite/`.
  Explicit routes: the per-line tensor DDL_* to `x` as float16 (6.3), `y` with `--with-line-dd`. Projections: relations
  and graph edges by col_b (`relb`, `gedgeb`), drug_line_response by line (`dlr` in `l`), dd_pairs by dd_b. 705 routes
  on the merged schema: x 84 slices, p 86 slices + 35 tables, g 25 tables, xg 61 slices + 22 tables, cs 43 + 9,
  xu 43 + 3, pl 30 + 28, t 64 whole, xv 45 whole, xs 8 whole, 3 listed (R19 size rule).
- **Inner specs.** Each part's FileSpec is the source FileSpec with its stored columns, role, dtype and definition
  (legacy units left out); arrays get the axes of the slice (a block axis `explorer_block` for files of several keys);
  the twins of arrays are declared role value with the definition "uncorrected twin of ..." (an inner array cannot
  name a FileSpec in its folder). They are built during the schema merge with a re-entry guard (the part's
  FILESPECS and INNER_SPECS are lazy sequences: `_merged_parts` is entered once more with this part's dynamic records
  left out, then the records are added); the part imports only `tahoemap.schema` and `tahoemap.xref_registry` at
  module level (`test_contract::schema` PASS).
- **Listed, not routed (R19).** A source one file of which is above `data_volume_max_mb` at REAL_DIMS
  (`file_real_bytes`): `tensor/R.npy`, `tensor/R_W0.npy` (15.7 GiB each); d/files.js lists them with their own bytes
  at REAL_DIMS and the reason (`listed_reason`: no explorer option includes them; `export --explorer --with-effects`
  publishes them whole as release files below 2 GiB, cut per well block, with the per-line tensor and every twin:
  `RELEASE_TENSORS`). The build's group arrays (one plate group each, 1.2 GB at REAL_DIMS) are shown whole in
  `t/atlas.pseudobulk/group<k>.js`, read and written part by part. Files with no data unit to show are listed with
  form `text`, `legacy` or `run_fact` (`unrouted_reason`); validation/report.md is copied into the web volume
  (form `copy`).
- **Volumes.** Data files sorted by path, cut into `data_<k>` of at most 4,500 MiB; `d/volumes.js`, `d/hosts.js`
  per volume (default `<owner>/<repo>-data-<k>`: `links.data_repo`, the naming export uses); `tsf_reader.volume_of`
  by binary search (each part of a split file found in its own volume). Files above 95 MiB split by rows into
  `.part<k>.js`, cut up front and written part by part (`write_shard`, `write_text`).
- **Memory (fix step, review ED-R3).** Array slices by plain file reads (`NpyFile`, no memory maps); tables not
  partitioned on their route key read per block by `scan_rows`; a cs file's rows read part by part (`StreamTable`);
  large shards written one at a time; Arrow single-threaded on the system allocator, glibc mmap threshold 1 MB,
  `malloc_trim` per block. `need()` from the measured holds and sampled compression ratios (section 8).
- **Web.** Pages copied from `tahoemap/explorer_app` (e1e107c pages: explorer-app converts them), `d/` meta files,
  search shards (label, symbol, token_id, ensembl_id), the map copy with `stamp.explorer_base = "../"` set in the data
  object (request map--1).

## 3. Audit items (134) and how each was done

| item | disposition | how (file, function; test_explorer_rules check) |
|---|---|---|
| CORE-130 | UNCAP | export.plan / _write_parts: files above --max-file-mb copied as <name>.part<k> + <name>.join.txt (sha256 of the whole), MANIFEST row per part; --no-split lists them with bytes and reason (test_explorer_rules::export_lists) |
| CORE-135 | NUMBERS-ONLY | links.GENE_TABS has comparisons (no direction), group and the arrows browse deleted (test_explorer_rules::links) |
| CORE-136 | LABEL-FREE | data paths from EXPLORER_PATHS with keys.py indices; links.data_path; d/paths.js (test_explorer_rules::paths, test_contract::explorer_paths) |
| CORE-137 | KEEP + FIX | links.gene(site, int) -> #/gene/col:<col>, str -> #/gene/<label>; drug/line/module key forms (links) |
| DIRECTION-116 | DELETE | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-117 | SCHEMA | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-118 | SCHEMA | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-119 | DELETE | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-120 | DELETE | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-121 | FIX | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-122 | DELETE | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-123 | KEEP | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-124 | DELETE | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-125 | DELETE | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-126 | DELETE | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-127 | UNCAP | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-128 | NUMBERS-ONLY | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-129 | SCHEMA | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-130 | NUMBERS-ONLY | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-131 | UNCAP | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-132 | LABEL-FREE | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-133 | FIX | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-134 | DELETE | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-135 | SCHEMA | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-136 | LABEL-FREE | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-137 | NUMBERS-ONLY | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-138 | NUMBERS-ONLY | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-139 | SCHEMA | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| DIRECTION-141 | KEEP | tahoemap/direction_view.py and direction.py deleted (with their texts, regexes, caches and look-ups); comparisons are read as stored rows (cs, g parts) |
| LOOKUPS-EXPLORER-76 | NUMBERS-ONLY | VERSION 5 with the comment naming the files and parts added and removed |
| LOOKUPS-EXPLORER-77 | KEEP | constants kept (BUCKET, ZLIB_LEVEL, PAGES_MAX_MB, FILE_WARN_MB, FILE_MAX_MB, MAX_ENTRIES, MAX_PATH, SELF_CHECK_EVERY) from EXPLORER_PATHS; DATA_VOLUME_MAX_MB; split by rows, never dropped (split_large, guard, sizes) |
| LOOKUPS-EXPLORER-79 | NUMBERS-ONLY | ARRAY_DOCS deleted; d/docs.js holds the FileSpec definitions (docs) |
| LOOKUPS-EXPLORER-80 | NUMBERS-ONLY | INVENTORY deleted: the routes come from the FileSpecs; d/files.js lists every source file (inventory) |
| LOOKUPS-EXPLORER-81 | DELETE | no review entries (the routes read the source stages only) |
| LOOKUPS-EXPLORER-82 | FIX | explorer.jsonable: NaN null, +inf 'inf', -inf '-inf' (json_nonfinite) |
| LOOKUPS-EXPLORER-83 | KEEP | int64 table columns stored as i32 when every value fits, else f64; pd dtype recorded and restored (tsf_reader.restore) |
| LOOKUPS-EXPLORER-84 | FIX | JSON sources read with surfaces.read_json_strict; absent sources counted in core.js inputs_absent |
| LOOKUPS-EXPLORER-85 | FIX | docs texts read with UTF-8 strict decoding |
| LOOKUPS-EXPLORER-86 | LABEL-FREE | drug files by drug_rank of keys/drugs; keys.read raises without the key tables |
| LOOKUPS-EXPLORER-87 | FIX | core.js line_z_threshold from tables/info.json with its source, else 'not recorded' |
| LOOKUPS-EXPLORER-88 | XREF | d/search holds label, symbol, token_id, ensembl_id per col; xref terms in xr/search.js, one row per distinct (entity, key, field, term), sided pair columns under their own side's key (xref_parts) |
| LOOKUPS-EXPLORER-91 | KEEP | the usable-well count is not recomputed: the stored core counts (tensor well_line_cells, effects wells) are in the pl parts |
| LOOKUPS-EXPLORER-92 | NUMBERS-ONLY | tensor/line_measured routed to x with its FileSpec definition in d/docs.js |
| LOOKUPS-EXPLORER-95 | FIX | d/files.js lists every source file, the listed ones with their own bytes at REAL_DIMS and the true reason; files with no data unit by form text / legacy / run_fact (inventory, release_assets) |
| LOOKUPS-EXPLORER-97 | FIX | arrays read per block by plain file reads of the slice (NpyFile: no memory map stays open or makes a file resident; fix step ED-R3; no_mmaps_open, memory_need) |
| LOOKUPS-EXPLORER-99 | TEST | dd-first arrays read per block of drug-doses (DD_CHUNK, chunk_size); test_scale measures (section 7) |
| LOOKUPS-EXPLORER-100 | FIX | d/pooledr.js deleted; pooled values float32 in p/ (exact_pooled); request explorer-data--1 for the dead option |
| LOOKUPS-EXPLORER-103 | KEEP | self-check rebuilds the parts of every 97th g/x/p file from their sources bit for bit; row counts per source in step G (rows_complete compares every part) |
| LOOKUPS-EXPLORER-104 | XREF | gene buckets hold numeric tables only; reference/xref rows in xr/g (xref_parts) |
| LOOKUPS-EXPLORER-107 | XREF | drug files numbers only; xref drug rows by drug_rank and by the drug's dds in xr/dr |
| LOOKUPS-EXPLORER-108 | FIX | no vehicle offset computed: lfc_vs_dmso is the stored gene_dd column (gdd) |
| LOOKUPS-EXPLORER-112 | KEEP | app.js joined from js/*.js in name order; missing app -> the page that says so (assets_refresh) |
| LOOKUPS-EXPLORER-113 | FIX | need() from the measured holds at two widths (section 8; memory_need); the 430 MB text gone |
| LOOKUPS-EXPLORER-117 | NUMBERS-ONLY | EXTRA_DOCS deleted (docs from FileSpecs) |
| LOOKUPS-EXPLORER-120 | FIX | no docs imports of validate/direction/embed/graph/relations; schema only |
| LOOKUPS-EXPLORER-123 | KEEP | step G: rows per source part, limits; stops on a mismatch (check_counts, check_limits); rows keyed outside the key tables in the kind's rest file (rest_files) |
| LOOKUPS-EXPLORER-124 | KEEP | self-check of every 97th data file and every web meta file (stamp checks.self_check) |
| LOOKUPS-EXPLORER-125 | KEEP | explorer.swap_in through explorer.old with move back; in-place fallback with every failure listed per path and manifest complete false (swap_fallback) |
| LOOKUPS-EXPLORER-127 | FIX | no warnings filter; np.errstate only around the float16 cast |
| LOOKUPS-EXPLORER-218 | DELETE | review branch, lock wait, review copy and REVIEW_SKIP_* deleted from export.py |
| LOOKUPS-EXPLORER-220 | NUMBERS-ONLY | DESCRIBE: each folder by its stage's files and README (no reading words) |
| LOOKUPS-EXPLORER-222 | KEEP | kept: _lp extended-length prefix, normcase keys |
| LOOKUPS-EXPLORER-223 | KEEP | kept: left-out files listed with reasons; files above 95 MiB split unless --no-split |
| LOOKUPS-EXPLORER-224 | FIX | skipped temporary and system files counted (README and console) |
| LOOKUPS-EXPLORER-225 | FIX | every atlas file left out is named (no '...' cap) |
| LOOKUPS-EXPLORER-226 | KEEP | kept: copies via .tmp and replace_file, sha256 recorded |
| LOOKUPS-EXPLORER-227 | FIX | _scrub_stream: text files above SCRUB_MAX_BYTES scrubbed line by line |
| LOOKUPS-EXPLORER-228 | TEST | --hash: unchanged = same size, mtime and sha256 (export_lists changes a file with equal size and time) |
| LOOKUPS-EXPLORER-229 | FIX | stage_version import errors recorded: state 'version_unchecked' and rec['version_unchecked'] in README |
| LOOKUPS-EXPLORER-231 | KEEP | kept: printable() console replacement |
| LOOKUPS-EXPLORER-232 | KEEP | kept: refuses an explorer not complete (manifest.json complete), not self-checked or not of this run |
| LOOKUPS-EXPLORER-233 | KEEP | kept: hard links through .tmp with a probe |
| LOOKUPS-EXPLORER-234 | FIX | release tensors (DDL_* with every twin, R, R_W0) cut along axis 1 below 2 GiB (_tensor_parts), sha256 only with --hash (release_assets) |
| LOOKUPS-EXPLORER-235 | TEST | links checked by samefile, copies by sha256; folders of a dropped volume removed (export_lists) |
| LOOKUPS-EXPLORER-236 | FIX | max(..., default=0) in the long-path test |
| LOOKUPS-EXPLORER-237 | FIX | _dir_bytes stops on an unreadable file (free-space check never passes on an undercount); plan counts unreadable files |
| LOOKUPS-EXPLORER-238 | FIX | publish scripts loop over rec['parts'] of every data volume |
| LOOKUPS-EXPLORER-239 | FIX | publish.sh: git diff --cached --quiet exit 1 = changes, > 1 stops |
| LOOKUPS-EXPLORER-240 | KEEP | kept: fixed refspecs, default-branch stop, resume by -FromVolume / -FromPart |
| LOOKUPS-EXPLORER-241 | KEEP | kept: PUBLISH.md states the hard-link retention until --force |
| LOOKUPS-EXPLORER-242 | TEST | EXPLORER_EXPORT.json in DEST only, in no upload list; no uploaded file holds DEST or OUT (export_lists) |
| REVIEW-DATA-DOCS-245 | LABEL-FREE | docs/explorer-data.md: orders by value then key |
| REVIEW-DATA-DOCS-246 | FIX | direction field docs deleted; parts documented from FileSpecs |
| REVIEW-DATA-DOCS-247 | XREF | the doc states the numeric search index and xr/search.js |
| REVIEW-DATA-DOCS-248 | FIX | d/groups.js, d/dg/ deleted from code and doc |
| REVIEW-DATA-DOCS-249 | OPTION-OFF | suite lists only in xr/suite with --with-suite-lists; the doc states it |
| REVIEW-DATA-DOCS-250 | TEST | d/docs.js texts hold the docs that exist (DOC_FILES present); docs_paths checks the table and that review.md / direction.md are absent |
| REVIEW-DATA-DOCS-251 | FIX | direction fields deleted |
| REVIEW-DATA-DOCS-252 | XREF | key joins (drug_rank, line, unit); the doc describes them |
| REVIEW-DATA-DOCS-378 | DELETE | INVENTORY with its review entries deleted |
| TESTS-82 | FIX | retired test_explorer::setup -> pipeline_links (hard-linked copies, removal per file) |
| TESTS-152 | FIX | dims (REAL_DIMS G 62,713) |
| TESTS-153 | FIX | size_projection (every key of need() within 10 % + 1 MB and its bound on the fixture; need at REAL_DIMS) |
| TESTS-154 | FIX | exact_pooled (per file, mmap) |
| TESTS-155 | FIX | exact_pooled (per file, no D x C dictionaries) |
| TESTS-156 | FIX | flags (ids by registry entry) |
| TESTS-158 | FIX | rows_complete (vectorised per part) |
| TESTS-160 | UNCAP | rows_complete (every (gene, drug-dose) row of gene_dd) |
| TESTS-161 | DELETE | rows_complete, no_words (no direction or novel tables) |
| TESTS-162 | OPTION-OFF | xref_parts (suite files only with the option) |
| TESTS-164 | FIX | rows_complete (columns from the source FileSpecs) |
| TESTS-165 | KEEP | KEEP as replacement checks inventory and rows_complete (test_explorer.py is harness-owned and reads the e1e107c layout) |
| TESTS-166 | NUMBERS-ONLY | planted (planted level gene and targets, no flag words) |
| TESTS-167 | FIX | every_token (zero-read tokens in every layer) |
| TESTS-169 | KEEP | KEEP as rows_complete: rows keep the source order; no flag moves a row |
| TESTS-170 | KEEP | determinism (two runs, equal manifests) |
| TESTS-171 | KEEP | sizes (limits) |
| TESTS-173 | FIX | pipeline_links |
| TESTS-198 | DELETE | test_export::review_copy retired '-'; export_lists |
| TESTS-199 | DELETE | export.SKIP_NAMES keeps run locks and temporaries (no review entries) |
| TESTS-200 | DELETE | test_export::basic retired -> export_lists (comparisons/ and xref/ present) |
| TESTS-201 | OPTION-OFF | export_lists: suite-list files only with the option (xref folder copied as written) |
| TESTS-203 | FIX | sha256 in 1 MiB blocks (export._sha256, test _sha) |
| TESTS-206 | KEEP | KEEP (harness test_export.py; its blocks that still pass run; the blocks holding the KEEP lines are retired with executing replacements and request explorer-data--6 to convert them) |
| TESTS-207 | KEEP | KEEP (as above) |
| TESTS-214 | FIX | test_windows::explorer retired -> ids_real_width |
| TESTS-215 | DELETE | test_windows::second_wave retired '-' |
| SURFACES-N04 | FIX | volumes data_<k> / data_dd_<k>, d/volumes.js, d/hosts.js, tsf_reader.volume_of; export and publish scripts loop over volumes (volumes, export_lists) |
| SURFACES-N05 | FIX | PARTLY: every comparisons row is in the cs parts (by set) and level_pairs in g (by col_x); the per-target projection of set_tests rows into g (CV.gene_rows) is not written (section 10) |
| SURFACES-N06 | FIX | results export splits files above 95 MiB (split_large, export_lists) |
| SURFACES-N07 | FIX | cross-references in xr/ files through xref_registry; xr/search.js (xref_parts) |
| REVIEW-DATA-DOCS-253 | FIX | lfc_vs_dmso documented as the stored gene_dd column (vehicle wells of the run's rule) |
| REVIEW-DATA-DOCS-254 | FIX | line lists are the stored key lists with their N (doc section 4) |
| LOOKUPS-EXPLORER-93 | DELETE | a_groups / e_dg deleted; comparisons tables routed by cset to cs/ and level_pairs by col_x to g/ (set_page, rows_complete) |
| LOOKUPS-EXPLORER-110 | DELETE | no exception fallback: comparisons files are read when the stage is stamped (routes of a stamped converted stage) |
| LOOKUPS-EXPLORER-219 | DELETE | export.FOLDERS and FOLDER_STAGE name comparisons (and reference, xref); no direction |
| DIRECTION-140 | XREF | direction_view deleted; validation/unit_list_tests and line_controls (option) routed by key to xr/u and xr/suite (rows_complete, xref_parts) |
| LOOKUPS-EXPLORER-106 | XREF | genotype rows routed by line and unit keys (xl, xu), no cell-name match (genotype_parts) |
| LOOKUPS-EXPLORER-121 | XREF | _drivers parsing deleted; xref/genotype records routed as stored |
| LOOKUPS-EXPLORER-75 | FIX | explorer.py docstring states what each file holds, that nothing is capped, the listed sources; sizes from need() (section 8) |
| LOOKUPS-EXPLORER-126 | FIX | need() at REAL_DIMS with data volumes of 4,500 MiB (section 8: about 75 GB, 16 volumes from the fixture's sources, more than the spec's 35.4 GB: every unit is routed) |
| LOOKUPS-EXPLORER-221 | FIX | results export splits files above MAX_MB; export --explorer --with-effects writes the per-line tensors (every twin) and the well tensors R, R_W0 as release parts below 2 GiB |
| LOOKUPS-EXPLORER-230 | FIX | README texts: what is complete, split files and left-out files with k of N; no 'reason for doubt' / alert words |
| REVIEW-DATA-DOCS-377 | DELETE | export's review copy and REVIEW_SKIP_FILES deleted; test_export::review_copy retired with '-' (D3) |

## 4. Contract parts added (schema_parts/explorer_data.py)

- EXPLORER_PATHS (the spec's record plus kind `t` for whole numeric files: deviation 1).
- FILESPECS: 157 on the fixture schema (static: manifest.json, `explorer/*/README.md`, `explorer/*/MANIFEST.tsv`,
  web index.html, app.js, app.css, docs copies, the map copy (inner `map_data`, `map_xref`), d/paths.js, volumes.js,
  hosts.js, d/*.js meta files, search shards, the data kinds by pattern; one FileSpec per `t/`, `xr/v/`, `xr/suite/`
  file named by its source).
- INNER_SPECS: `explorer_<kind>` per keyed kind, `explorer_t:<name>`, `explorer_xv:<name>`, `explorer_xs:<name>`
  per whole file, and the meta sets (`explorer_core`, `_flags`, `_files`, `_docs`, `_keys`, `_embed`, `_fdr`,
  `_search`, `_xsearch`, `_paths`, `_volumes`, `_hosts`).
- AXES: `explorer_block` (size "").
- OPTIONS: `--with-line-dd` / `--line-dd` (dest line_dd, replaces the legacy option), `--data-url` (with `{volume}`),
  `--no-split`, `--hash` (export).
- PARAMS (method, stage explorer): explorer_bucket, _zlib_level, _pages_max_mb, _file_warn_mb, _file_max_mb,
  _max_entries, _max_path, _self_check_every, _data_volume_max_mb.
- XREF_USES: `tahoemap.explorer` (reference/**, xref/**, every column), `tahoemap.export` (file copies, no column).
- No flag ids (section 11), no entities, no label rules.

## 5. Retire entries (tests/retire/explorer-data.txt)

| block | replacement | until | reason |
|---|---|---|---|
| `test_explorer::setup` | test_explorer_rules::pipeline_links | - | TESTS-82 TESTS-173: the explorer test OUT is a hard-linked copy; removal per file, errors counted |
| `test_explorer::t_exact_pooled` | test_explorer_rules::exact_pooled | - | TESTS-154 TESTS-155: pooled parts compared per file with mmap reads |
| `test_explorer::t_exact_lines` | test_explorer_rules::x_part_units | - | COMPLETENESS-1: per-line and per-well parts of x |
| `test_explorer::t_flags` | test_explorer_rules::flags | - | TESTS-156 TESTS-157 CORE-61: flag ids by registry entry, no flag strings |
| `test_explorer::t_drug_effects` | test_explorer_rules::rows_complete | - | TESTS-158 TESTS-160: every (gene, drug-dose) row of gene_dd in gdd |
| `test_explorer::t_nl_counts` | test_explorer_rules::rows_complete | - | TESTS-158: line_effects rows in le parts |
| `test_explorer::t_records` | test_explorer_rules::rows_complete | - | TESTS-161 TESTS-164: records are the source rows; no direction views |
| `test_explorer::t_drug_pages` | test_explorer_rules::xref_parts | - | TESTS-162 DIRECTION-117: drug cross-references in xr/dr by key; no arrows |
| `test_explorer::t_new_tables` | test_explorer_rules::rows_complete | - | TESTS-164 TESTS-165: every source table routed, rows counted |
| `test_explorer::t_docs` | test_explorer_rules::docs | - | LOOKUPS-EXPLORER-120: column docs are the FileSpec definitions |
| `test_explorer::t_complete` | test_explorer_rules::inventory | - | TESTS-165: every source file in d/files.js |
| `test_explorer::t_inventory` | test_explorer_rules::inventory | - | LOOKUPS-EXPLORER-80 -81: INVENTORY replaced by the routes |
| `test_explorer::t_planted` | test_explorer_rules::planted | - | TESTS-166 TESTS-169 CORE-86: planted numbers and ids, no flag words |
| `test_explorer::t_determinism` | test_explorer_rules::determinism | - | TESTS-170: two runs, equal manifests |
| `test_explorer::t_sizes` | test_explorer_rules::sizes | - | TESTS-171: limits per file, folder and path |
| `test_explorer::t_memory` | test_explorer_rules::no_mmaps_open | - | LOOKUPS-EXPLORER-97 -99: arrays read per block by file reads (memory_need measures the stage) |
| `test_explorer::t_guard` | test_explorer_rules::guard | - | LOOKUPS-EXPLORER-77: the size guard moves, never drops |
| `test_explorer::t_options` | test_explorer_rules::line_dd | - | LOOKUPS-EXPLORER-100 -113: y files with --with-line-dd; no pooled-r helper |
| `test_surfaces::links_checks` | test_explorer_rules::links | - | CORE-135 CORE-136 CORE-137: key routes, no group route |
| `test_windows::explorer` | test_explorer_rules::ids_real_width | - | TESTS-214: ids at REAL_DIMS, no direction group ids |
| `test_windows::second_wave` | - | - | TESTS-215: the cp1252 sample of an arrow with a grade tests a deleted feature (direction) |
| `test_export::review_copy` | - | - | D3 REVIEW-DATA-DOCS-377: the review folder is deleted |
| `test_export::basic` | test_explorer_rules::export_lists | - | TESTS-200 TESTS-202 LOOKUPS-EXPLORER-219 -220: comparisons/ and xref/ exported, no direction README text |
| `test_export::too_large` | test_explorer_rules::export_lists | - | CORE-130 SURFACES-N06: files above --max-file-mb are split into parts (request explorer-data--6) |
| `test_export::explorer_export` | test_explorer_rules::export_lists | - | SURFACES-N04 LOOKUPS-EXPLORER-232 -235 -242: volumes data_<k>; also release_assets (request explorer-data--6) |
| `test_export::explorer_command_line` | test_explorer_rules::explorer_command_line | - | SURFACES-N04: the command line with two data volumes, --pin-data VOLUME=SHA (request explorer-data--6 converts the block) |
| `test_export::publish_end_to_end` | test_explorer_rules::publish_end_to_end | - | SURFACES-N04 LOOKUPS-EXPLORER-238 -239: publish.sh twice against local bare repositories, two data volumes, refs checked (request explorer-data--6) |
| `test_export::publish_ps1_end_to_end` | test_explorer_rules::publish_ps1_end_to_end | - | SURFACES-N04 LOOKUPS-EXPLORER-238: publish.ps1 the same way, SKIP without PowerShell (request explorer-data--6) |
| `checks::registered after map: when only its page files (tahoemap/explorer_app) change, ...` | test_explorer_rules::assets_refresh | - | LOOKUPS-EXPLORER-112 SURFACES-N04: the data volumes data_<k> |

The entries of core.txt with until explorer-data (test_explorer::t_flags, t_docs, t_inventory, t_planted) end with this landing; the same blocks are retired here with their replacements. contract.txt's test_export::basic (until explorer-data) is retired here (export_lists). Blocks of test_export.py kept running: refusals, force, with_effects, command_line, git_commit, results_readme_explorer, duplicate (results in section 7).

## 6. Deprecated names, legacy units

- No DEPRECATED names. `explorer.run_id`, `explorer.assets_sha`, `explorer.refresh_assets`, `explorer/manifest.json`
  kept (cli's stale check: run_id now leaves out the explorer's own stamp); `links.dd(site, dd)` and
  `links.site_url` keep their signatures. `links.group` deleted (CORE-135); `links.gene`, `drug`, `line`, `module`
  take a key (int: `col:<col>`, `drug:<r>`, `line:<l>`, `module:<m>`) or a label (str).
- Legacy units are not read: units whose definition starts `legacy:` are left out of the parts and counted by
  `units_reachable` (605 on the fixture).

## 7. Test results

Synthetic data: `tests/make_synthetic_tahoe.py` (seed 0, G 1,222, D 283, L 18) in the work folder; every run with
TAHOEMAP_TEST_MEMORY_GB=6 and `--memory-gb 6`. Classes: request-caused (another package's open request),
rule-caused (a spec rule the synthetic data cannot meet), standing (fails on finalized the same way, in a file this
package does not own), land-step (contract 8.5 step 5).

### 7.1 After the fix step (review answers; plan/reviews/explorer-data.md)

Runs of the fix step: invariance and inert from a frozen worktree at 26b3d610 (every code change of the fix step but
the later ones named below), workdir `/tmp/tahoemap_test_fix`; the rules test, test_contract and test_export on a
copy of the seed-0 fixture with the explorer rebuilt by the head's code (`W/x1f`), and on the fixture of 5,000 tokens
(`W/x5`, TAHOEMAP_EXPLORER_BIG_OUT). The commits after 26b3d610 change docs, plan files, tests
(no_words, memory_need) and two lines of explorer.py (a renamed constant, the XrefUse check of filtered reads):
the checks they touch were rerun on the head.

| check | result | numbers |
|---|---|---|
| test_explorer_rules (W/x1f; 45 checks) | PASS | 42 PASS, 2 SKIP (publish_ps1_end_to_end: PowerShell missing; planted without --data, PASS with `--data`), no_words and memory_need PASS on the head (the frozen run had the two before their fixes): rows_complete 609 of 609 parts; units_reachable reachable 3,158, listed 2, legacy 605, unreachable 0; inventory 672 files (text 18, legacy 34, run_fact 12, copy 1, listed 2); flags 109 ids, 80 of 80 with thresholds; size_projection 21 of 21 keys within 10 % + 1 MB at G 1,222 and 5,000; memory_need peak 0.327 / need 0.707 GB (G 1,222), 0.495 / 0.757 GB (G 5,000); release_assets 7 tensors join; publish_end_to_end 2 volumes, twice, exit 0 |
| invariance R | PASS | SAME 288,837, XREF_LABEL 8,394, CERTIFIED 59, EXCLUDED_RUN_FACT 280, EXCLUDED_LABEL 111 |
| invariance N | PASS | SAME 290,691, RULE 6,432, CERTIFIED 59, EXCLUDED_RUN_FACT 280, EXCLUDED_LABEL 111 |
| invariance K | PASS | SAME 290,850, RULE 6,271, CERTIFIED 59 |
| invariance P | PASS | SAME 295,654, CERTIFIED 59 |
| invariance D | PASS | SAME 295,724, OPTION 52, CERTIFIED 59 |
| invariance chunks:min | PASS | SAME 295,779, CERTIFIED 59, EXCLUDED_RUN_FACT 280 |
| invariance S | PASS | SAME 295,779, CERTIFIED 59, EXCLUDED_RUN_FACT 280 |
| invariance X, chunks:7, K:options; inert min_cells and the :options modes | not rerun in the fix step | their results of 7.2 stand: the fix step changes how files are read and written (bytes and parts equal: determinism, rows_complete), not which units they hold or their order; the variants rerun (R, N, K, P, D, S, chunks:min) and inert modes (blank, extreme, random:1) cover every changed path |
| inert blank | PASS | SAME 249,140, CERTIFIED 59, EXCLUDED_FLAG 47,590 (flag units changed 5,930), EXCLUDED_RUN_FACT 280 |
| inert extreme | PASS | SAME 246,967, EXCLUDED_FLAG 49,521 (changed 10,439) |
| inert random:1 | PASS | SAME 243,793, EXCLUDED_FLAG 52,636 (changed 31,008) |
| test_contract --static (head) | FAIL standing | 31 checks: PASS 23, LEGACY 7, FAIL 1: deprecated_unused (standing, cli.py / surfaces.py); one_definition LEGACY after the rename of MEM_BYTES (it named a parameter of reference) |
| test_contract --out (W/x1f) | FAIL standing / request-caused | 45 checks: PASS 31, LEGACY 12, FAIL 2: deprecated_unused (standing), lists_off_on:with_suite_lists (request explorer-data--4); schema_complete 4,170 files, explorer_paths PASS |
| test_export.py standalone (W/x1f) | PASS for the live blocks | 7 PASS, 2 SKIP, 5 FAIL all retired (basic, review_copy, too_large, explorer_export, explorer_command_line; request explorer-data--6) |
| test_scale --stages explorer at G 62,713 | DEFERRED | as before (prerequisite stages take more than an hour on the shared machine); the two-width measurement above replaces it until integration |

### 7.2 As delivered (before the fix step)

Final runs: invariance (`--to explorer`, 10 variants) and inert (8 runs) from a frozen worktree at 719d02cb (every
code file as delivered; the later commits change plan files only), workdirs `/tmp/tahoemap_test_final5` and, for the
`:options` inert modes, `/tmp/tahoemap_test_final5b` (hard links of the same base OUTs, same base key). "explorer
files" counts the units of explorer/ and the explorer stamp only.

| check | result | numbers |
|---|---|---|
| invariance R | PASS | SAME 288,801, XREF_LABEL 8,393, CERTIFIED 52, EXCLUDED_RUN_FACT 280, EXCLUDED_LABEL 111; explorer files SAME 283,758, XREF_LABEL 6,706, CERTIFIED 21, EXCLUDED_RUN_FACT 103, EXCLUDED_LABEL 89 |
| invariance N | PASS | SAME 290,655, RULE 6,431, CERTIFIED 52, EXCLUDED_RUN_FACT 280, EXCLUDED_LABEL 111; explorer files SAME 285,509, RULE 4,853, CERTIFIED 21, EXCLUDED_RUN_FACT 103, EXCLUDED_LABEL 89 |
| invariance K | PASS | SAME 290,814, RULE 6,270, CERTIFIED 52, EXCLUDED_RUN_FACT 280, EXCLUDED_LABEL 111; explorer files SAME 285,666, RULE 4,696, CERTIFIED 21, EXCLUDED_RUN_FACT 103, EXCLUDED_LABEL 89 |
| invariance P | PASS | SAME 295,618, CERTIFIED 52, EXCLUDED_RUN_FACT 280, EXCLUDED_LABEL 125; explorer files SAME 290,275, CERTIFIED 21, EXCLUDED_RUN_FACT 103, EXCLUDED_LABEL 110 |
| invariance D | PASS | SAME 295,688, OPTION 52, CERTIFIED 52, EXCLUDED_RUN_FACT 280, EXCLUDED_LABEL 13; explorer files SAME 290,373, OPTION 10, CERTIFIED 21, EXCLUDED_RUN_FACT 103, EXCLUDED_LABEL 2 |
| invariance S | PASS | SAME 295,743, CERTIFIED 52, EXCLUDED_RUN_FACT 280; explorer files SAME 290,385, CERTIFIED 21, EXCLUDED_RUN_FACT 103 |
| invariance X | PASS | SAME 2,066, OPTION 1, CERTIFIED 28, EXCLUDED_RUN_FACT 105; explorer files compared by schema only (stages after xref change with the option) |
| invariance K:options | PASS | SAME 320,387, RULE 10,438, CERTIFIED 52, EXCLUDED_RUN_FACT 282, EXCLUDED_LABEL 111; explorer files SAME 315,207, RULE 8,605, CERTIFIED 21, EXCLUDED_RUN_FACT 104, EXCLUDED_LABEL 89 |
| invariance chunks:min | PASS | SAME 295,743, CERTIFIED 52, EXCLUDED_RUN_FACT 280; explorer files SAME 290,385, CERTIFIED 21, EXCLUDED_RUN_FACT 103 |
| invariance chunks:7 | PASS | SAME 295,743, CERTIFIED 52, EXCLUDED_RUN_FACT 280; explorer files SAME 290,385, CERTIFIED 21, EXCLUDED_RUN_FACT 103 |
| inert blank | PASS | SAME 249,104, CERTIFIED 52, EXCLUDED_FLAG 47,590, EXCLUDED_RUN_FACT 280; flag units changed 5930; explorer files SAME 244,270, CERTIFIED 21, EXCLUDED_FLAG 47,016, EXCLUDED_RUN_FACT 103 |
| inert extreme | PASS | SAME 246,931, CERTIFIED 52, EXCLUDED_FLAG 49,521, EXCLUDED_RUN_FACT 280; flag units changed 10439; explorer files SAME 242,106, CERTIFIED 21, EXCLUDED_FLAG 48,944, EXCLUDED_RUN_FACT 103 |
| inert min_cells 1 | FAIL request-caused (explorer-data--5) | SAME 247,063, DIFF 1, OPTION 2,050, CERTIFIED 52, EXCLUDED_FLAG 46,647, EXCLUDED_RUN_FACT 280; flag units changed 36; explorer files SAME 242,224, DIFF 1, OPTION 2,045, CERTIFIED 21, EXCLUDED_FLAG 46,122, EXCLUDED_RUN_FACT 103 |
| inert min_cells 100000 | FAIL request-caused (explorer-data--5) | SAME 247,063, DIFF 1, OPTION 2,050, CERTIFIED 52, EXCLUDED_FLAG 46,647, EXCLUDED_RUN_FACT 280; flag units changed 36; explorer files SAME 242,224, DIFF 1, OPTION 2,045, CERTIFIED 21, EXCLUDED_FLAG 46,122, EXCLUDED_RUN_FACT 103 |
| inert random:1 | PASS | SAME 243,757, CERTIFIED 52, EXCLUDED_FLAG 52,636, EXCLUDED_RUN_FACT 280; flag units changed 31008; explorer files SAME 238,954, CERTIFIED 21, EXCLUDED_FLAG 52,032, EXCLUDED_RUN_FACT 103 |
| inert blank:options | PASS | SAME 280,358, CERTIFIED 52, EXCLUDED_FLAG 50,022, EXCLUDED_RUN_FACT 282; flag units changed 6520; explorer files SAME 275,276, CERTIFIED 21, EXCLUDED_FLAG 49,416, EXCLUDED_RUN_FACT 104 |
| inert extreme:options | PASS | SAME 278,185, CERTIFIED 52, EXCLUDED_FLAG 51,916, EXCLUDED_RUN_FACT 282; flag units changed 10863; explorer files SAME 273,112, CERTIFIED 21, EXCLUDED_FLAG 51,308, EXCLUDED_RUN_FACT 104 |
| inert random:1:options | PASS | SAME 274,652, CERTIFIED 52, EXCLUDED_FLAG 55,427, EXCLUDED_RUN_FACT 282; flag units changed 32685; explorer files SAME 269,603, CERTIFIED 21, EXCLUDED_FLAG 54,789, EXCLUDED_RUN_FACT 104 |
| test_explorer_rules (W/x1, 7fc4d497 stage) | PASS | 38 of 38: rows_complete 602 of 602 parts; units_reachable reachable 3,157, listed 3, legacy 605, unreachable 0; rest_files 8 kinds, 0 rows; inventory 672 files, 9 listed; flags 109 ids; volumes 284 at 1 MiB; guard 1 part moved; determinism equal; sizes 2,052 files; export_lists 2,199 files, 74 split; size_projection 4.37 GB, 110.7 GB; peak of the stage 0.64 GB |
| test_contract --static (WT 7fc4d497) | FAIL standing | 31 checks: PASS 23, LEGACY 7, FAIL 1: deprecated_unused, 10 hits all in tahoemap/cli.py and tahoemap/surfaces.py (EFFECTS_VERSION, cmd_effects, build, build_local, FILE_PLATES, fetch_metadata), files this branch does not change |
| test_contract --out (base OUT of frozen 11b7104d; a later --only run on W/x1 with the rest files: schema_complete 4,162 files, explorer_paths PASS) | FAIL standing / request-caused | 45 checks: PASS 31, LEGACY 12, FAIL 2: deprecated_unused (standing, as above); lists_off_on:with_suite_lists (request-caused, explorer-data--4: xref/crossref/suite_class_index and line_controls `source` values are citations). PASS among them: schema_complete (4,154 files), explorer_paths (45 paths, 19 kinds), numeric_beside_xref, xref_writes, stamps (14), lookups_write_nothing (13 look-ups, 4,235 paths) |
| run_tests.py --seed 0 (frozen 5af91054, before the invariance fixes) | FAIL 8 | 505 PASS, 8 FAIL, 20 SKIP, 11 LEGACY, 82 RETIRED, 0 RETIRED_PENDING; pipeline 10.8 min, peak 1,192 MB. FAILs: deprecated_unused (standing); schema_complete on the map copy's index.json (fixed in c805dde2: PASS on the final base); numeric_clean on explorer/web/app.js (the e1e107c page script: declared a run fact in 11b7104d, no output hit on the final base); lists_off_on:with_suite_lists (xref/crossref/suite_class_index values not labelled suite_list: xref-owned); compare_memory case 3 (seed-0 OUT against itself 546 s at load 15 against 90 s: request-caused, explorer-data--3); tables_rules::phase_memory x2 (tables-owned trace bounds); test_docs::generated_current (land-step: 22 blocks of README.md and docs/DESIGN.md differ from their regeneration; after `--regenerate` in a scratch copy of the head all 18 test_docs checks PASS); xref_genotype::planted_genotype (xref-owned, q-values of the planted units) |
| test_explorer_browser | SKIP | playwright not installed |
| test_export.py standalone (base OUT of frozen 11b7104d) | PASS for the live blocks | 7 PASS, 2 SKIP (publish end to end: no explorer export in its fixture; PowerShell missing), 5 FAIL that are all retired in tests/retire/explorer-data.txt (basic, review_copy, too_large, explorer_export, explorer_command_line) |
| export DEST --explorer (base OUT of frozen 11b7104d) | PASS | exit 0: site/, data_1/ (2,027 files, 241.8 MiB), publish.ps1, publish.sh, PUBLISH.md, RELEASE_ASSETS.txt, EXPLORER_EXPORT.json; `bash -n publish.sh` OK |
| test_scale --stages explorer (default) | DEFERRED | generator PASS (peak 1.092 GB, need 1.392 GB); the unmeasured prerequisites took effects 10.6, tensor 6.5, tables 51.6 min at load 15 on the shared machine; stopped before embed. need() at REAL_DIMS from the fixture's sources: section 8 (`size_projection`, `dims`) |
| test_scale --stages explorer --with-line-dd | DEFERRED | as above |
| static: line length, model names, imports | PASS | line_length, no_model_names, imports_resolve (LEGACY: retired imports only) in test_contract --static; pyflakes clean on owned files |

Diagnostics that led to fixes (earlier frozen worktrees; each fix rechecked by rerunning the explorer stage on the
same base and variant OUT, then confirmed by the final runs above): R files.js flag tallies of cross-reference flags (fixed:
-1, the records are in their parts); P and S the layout-dependent pseudobulk build files (fixed: the parts keep the
source FileSpec's certified_by: CERTIFIED); K, N and K:options the cross-reference key lists and row counts and the
copied page code (fixed: role xref with the label rules; page files run facts); D the run id and the vehicle search
terms (fixed: the run id names the vehicle by the drug keys it selects; label columns are searched through keys.js
only); S the row counts of the certified build files in d/core.js and d/files.js (fixed: counted in their parts
only); inert random:1 and extreme rows of module 0, which graph/modules.parquet does not list (fixed: rest files,
deviation 12); P the search terms of pair tables (fixed: sided columns under their own side's key, distinct terms).
min_cells: the only DIFF is the explorer stamp's info.run, the run id, which follows every option by design
(request explorer-data--5).

## 8. need() at REAL_DIMS (rebuilt in the fix step: reviews ED-R3, ED-R4)

`explorer.need(dims, opts)` estimates disk from the run's sources (arrays: FileSpec axes at the dims x the text bytes
per raw byte sampled on the run's array; tables: file bytes x TABLE_RATIO of the kind, scaled by the entities of their
key columns; headers, web, manifests from measured bytes per file and per token) and memory from the measured holds
(base 0.20 GB, key tables G x 300 B, what the allocator keeps 0.075 GB + 13 KB per token, and the largest pass).
Measured on the two fixtures (TAHOEMAP_TEST_CHUNKS=min, `--memory-gb 6`; `test_explorer_rules::size_projection` and
`::memory_need`, the G 5,000 OUT given by `TAHOEMAP_EXPLORER_BIG_OUT`):

| | G 1,222 (seed-0 fixture) | G 5,000 |
|---|---|---|
| disk written / estimated (MB) | 279.1 / 278.5 | 1,073.1 / 1,069.0 |
| keys within 10 % + 1 MB and below their bound | 21 of 21 | 21 of 21 |
| peak RSS of the stage (child process, chunks min) / need (GB) | 0.330 / 0.707 | 0.489 / 0.757 |
| peak with default chunks (GB) | 0.477 | 1.072 |
| peak of the reviewed code, chunks min (GB) | 0.472 | 0.909 |

At REAL_DIMS (G 62,713, D 1,132, L 50, N 1,344), from the fixture's sources:

| | memory GB | disk GB (estimate) | data volumes of 4,500 MiB | temporaries |
|---|---|---|---|---|
| default | 2.29 (the x pass: 256 tokens x 1.43 MB x 3) | 75 (x 49, g 11-12, p 5.5, t 3.5-5.7, xr/g 2.5) | 16 | `tmp:explorer.old` = the current explorer folder (0 on a first run) |
| `--with-line-dd` | 3.95 (step F at `--memory-gb 6`) | 113 (+ y 38: five G x L float16 arrays per drug-dose) | 24 | as above |
| without OUT (preflight of a run not made yet) | 2.29 | 61 (FileSpecs + FRESH_BYTES) | 13 | as above |

The synthetic counts compress differently from the real ones; `test_scale --stages explorer` at real width
(integration) records the measured sizes.

## 9. Requests

- Answered (to this package): core--4, tables--1, map--1 (`applied in obj/explorer-data`).
- Filed: `explorer-data--1` (contract: delete the legacy `--with-pooled-r` option and the legacy explorer keyword);
  `explorer-data--2` (contract: `cli.explorer_status` reads manifest.json volumes and the flat stamp info keys);
  `explorer-data--3` (harness: the time bound of `compare_memory` case 3 counts the explorer's TSF1 containers);
  `explorer-data--4` (xref: the `source` column of the two suite-list files of xref/crossref holds citations, the
  check of `lists_off_on:with_suite_lists` wants `suite_list:<list>`).
  `explorer-data--5` (contract: the stamp FileSpec declares the explorer's `info.run` option_record: the run id
  follows every option by design; test_inert min_cells reports it as the only DIFF).
  `explorer-data--6` (harness, fix step: convert the test_export.py blocks too_large, explorer_export,
  explorer_command_line, publish_end_to_end, publish_ps1_end_to_end to the volume layout so the KEEP lines of
  TESTS-206/-207 run there again; until then the retire entries name executing replacements: review ED-R9).

## 10. Deviations and known limits

1. EXPLORER_PATHS has the kind `t` (`t/{name}.js`: a whole numeric file without an entity key), beside the spec's
   `xv` for cross-reference files; `test_contract::explorer_paths` reads the record (PASS).
2. Part names: the spec's names where a part has one source (gdd, le, dlt, rel, relb, gedge, gene, egene, node, dlr,
   sim, ddpairs, w1, w2, ... lfc ... in x and p); every other part is named by its source path (`tables.wells` ->
   `wells` is aliased; others such as `atlas.effects.DD_log10_qup`). The spec's combined parts (`gene` = tables/genes
   + embed/genes + graph/nodes rows) are one part per source.
3. SURFACES-N05 partly: the comparisons rows are complete by set (cs) and level_pairs by col_x (g); the per-target
   projection into the gene buckets (CV.gene_rows(n=None)) is not written: reading set_tests_response whole per
   bucket does not fit the memory model at real width (7 M rows); explorer-app can read a target's rows through the
   cs files of the sets of `comparisons/genes.parquet`, or a later round adds a partition by target.
4. The 6.3 `x` part `n_cells` (D x L cells) has no source array of that shape in the converted stages; the
   per-well cells (tensor/well_line_cells) are in pl. `usable` wells (LOOKUPS-EXPLORER-91) are not recomputed.
5. need() at REAL_DIMS is larger than the spec's 35.4 GB (section 8): every array of every converted stage is routed
   (R19), including the 128 effects arrays and the build's group arrays; the data then span about 16 volumes of
   4,500 MiB (75 GB from the fixture's sources).
6. cli.explorer_status shows fewer lines until request explorer-data--2 (the stamp info is kept within the stamp
   FileSpec). The legacy option `--with-pooled-r` is dead until request explorer-data--1.
7. The pages are the e1e107c pages (explorer-app converts them); they do not read the new layout yet.
8. Run-dependent statistics are declared by what they depend on, found by the invariance runs: d/files.js
   `flag_rows` counts the flag records of numeric stages only (cross-reference flag records are matched by rules:
   counted in their parts); `xref_rows` and the key lists of the cross-reference kinds (xg, xd, xl, xm, xu meta
   `keys`) are role xref with the label rules of the cross-reference FileSpecs; the row counts of files whose
   FileSpec has `certified_by` (the pseudobulk build files) are left out of d/core.js `rows` and d/files.js `rows`
   and counted in their parts, which carry the source's `certified_by`.
9. The copied page code (web/index.html, app.js, app.css, docs/*.md) is declared `run_fact` (code, not data; its
   sha256 is the stamp's `assets_sha`): the e1e107c page script names planted genes in comments, which differ under
   relabelling; explorer-app replaces the script.
10. The run id names the vehicle by the drug keys the effects stamp's vehicle record selects (not by the option's
   label), so invariance D (the vehicle renamed and named by `--vehicle VEH_TF0`) gives the same run id.
11. The xref search terms leave out the label columns of the cross-reference tables (`label_field` set): labels are
   searched through d/keys.js, so a renamed vehicle does not change xr/search.js.
12. Rest files (found by inert random:1 and extreme: graph's covariate flag records name module 0, which
   graph/modules.parquet does not list, so the stage stopped at its A4 check): every keyed kind with table sources
   (g, xg, p, l, m, xu on the fixture) has a rest file at file key -1 (`m/-1/-001.js`, meta `rest`) in every run,
   holding the rows whose key no key table lists or that have no key; it is written whatever the rows, so the
   inventory does not follow flag values (inert). Large projections are scanned by row-group key statistics;
   partitioned tables by key ranges below and above the key span. Keys of wells, vps and profiles map through their
   key tables: an unknown one still stops the stage. Rules check `rest_files`.
13. Comparisons by route, not through comparisons_view (R18; review ED-R10): the explorer reads every comparisons file
   as rows of its FileSpec by key (`common.read_rows` with key ranges, `scan_rows`, `StreamTable`), as it reads every
   other source, so every row of every comparisons table is in a part (cs by set, g by col_x) and counted against its
   source (rows_complete). comparisons_view is a display reader (first n rows with k of N, texts, flag lines): reading
   a whole table through it would mean n=None calls per key over every set and target. What R18 guards holds: no
   module of the package imports direction or direction_view, and the comparisons rows are shown as stored (numbers
   only).
14. Arrays are read by plain file reads of the slice (`NpyFile`), not inside `surfaces.open_maps` (R11; review ED-R3):
   a column slice through a memory map made whole files resident (fault-around), 2.8 GB at REAL_DIMS for the xr/g
   arrays alone; a file read leaves no map open (Windows) and only the slice in memory. A Fortran-ordered file falls
   back to `surfaces.array_rows`. `surfaces.OPEN_MAPS` is 0 after the stage (no_mmaps_open).
15. The y files (--with-line-dd) hold five arrays (lfc, lfc_W0, lfc_raw, z, z_unscaled), not the spec's two (lfc, z):
   every corrected array with its twins (D1, R9; review ED-R5); the y disk and step F count the five.
16. The build's group arrays are in `t/atlas.pseudobulk/group<k>.js` (a folder per file pattern of t/: the whole file
   and its `.part<j>.js` parts have one FileSpec pattern that no other t/ pattern overlaps), not listed (R19; review
   ED-R2).


## 11. Review responses (fix step, contract 8.1 step 6; full answers in plan/reviews/explorer-data.md)

| finding | answer | the check that would have caught it |
|---|---|---|
| ED-R1 (major) xref thresholds and parameters missing | fixed: `stage_infos` reads `xref/<part>/info.json` of every part; d/flags.js 80 of 80 ids with registry thresholds carry them; d/core.js parameters of 12 stage info files | `flags` (null thresholds, missing parameter records fail) |
| ED-R2 (major) group arrays listed; false release reason | fixed: group arrays whole in `t/atlas.pseudobulk/` (1.20 GB per file at REAL_DIMS), streamed by parts; only R, R_W0 listed, each with its own 15.7 GiB; reason true: R, R_W0 (and DDL_* with twins) are release files cut along axis 1; README texts corrected | `release_assets`, `split_large`, `rows_complete`, `units_reachable` |
| ED-R3 (major) memory above need, growing with G | fixed: NpyFile, scan_rows, StreamTable, streamed encoding, lean allocator; peak (chunks min) 0.330 / 0.489 GB at G 1,222 / 5,000 against need 0.707 / 0.757 GB (reviewed code: 0.472 / 0.909 GB); need(REAL_DIMS) 2.29 GB from the measured holds; test_scale at G 62,713 still deferred to integration | `memory_need` (child process; two widths with TAHOEMAP_EXPLORER_BIG_OUT) |
| ED-R4 (major) disk_need 1.6-1.7 x | fixed: arrays at the sampled ratio of the run's own array, tables by measured kind ratios and key entities, arrays the run did not write left out; 278.5 / 279.1 MB and 1,069.0 / 1,073.1 MB, every key within 10 % + 1 MB and its bound; REAL_DIMS about 75 GB, 16 volumes | `size_projection` (per key, two widths) |
| ED-R5 (major) twins missing in y and release | fixed: y holds lfc, lfc_W0, lfc_raw, z, z_unscaled; release adds DDL_lfc_W0, DDL_lfc_raw, DDL_z_unscaled; need step F / y disk x 5 arrays | `line_dd`, `release_assets` |
| ED-R6 (minor) "text file" reason on data files | fixed: forms text / legacy / run_fact with true reasons (`unrouted_reason`) | `inventory` |
| ED-R7 (minor) cuts without k of N | fixed: tsf_reader whole parts (`--max-chars N` marked), export lists k of N with README lists, error lists complete, README command prints every path | `text_cuts` |
| ED-R8 (minor) hosts.js repository names | fixed: `links.data_repo` used by the stage and export (`<repo>-data-<k>`) | `links`, `volumes` |
| ED-R9 (minor) publish scripts not run | fixed: publish.sh twice against local bare repositories on two data volumes (PASS), publish.ps1 (SKIP: no PowerShell), the command-line export; request explorer-data--6 to harness | `publish_end_to_end`, `publish_ps1_end_to_end`, `explorer_command_line` |
| ED-R10 (minor) unreasoned deviations | fixed: validation/report.md copied into the web volume; comparisons by route recorded as deviation 13; swap failures per path, manifest complete false | `inventory`, `no_words`, `swap_fallback` |
