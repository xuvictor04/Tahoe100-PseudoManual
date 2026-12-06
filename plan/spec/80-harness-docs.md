# 80 - Harness, docs and integration (packages `harness` round 1, `docs` round 4, `integration` round 9)

Binding inputs: `plan/brief.md` and `plan/spec/01-contract.md` (contract 2.0.0). "C5.6" means section 5.6 of the
contract. This spec does not change the contract: what it needs beyond it is listed in 18.4 (HD-C1 ...) and is
used only once adopted, or through the fallback stated beside each use. The sibling specs (10-core ... 70-surfaces)
are read for their requests to these packages and their analysis texts.

Contents: 0 scope and baseline; 1-10 package harness (helpers, compare_outputs, relabel_synthetic, generator and
plug-ins, invariance, inert, scale, run_tests and the legacy blocks, Windows tests, rules test and other files);
11 package docs; 12 the analysis description for the docs; 13 package integration and the scale section; 14 PC
steps; 15 open user questions and their defaults; 16 flags; 17 acceptance per package; 18 dependencies, requests and
contract changes; 19 dispositions of the routed items; 20 new items.

---------------------------------------------------------------------------------------------------------------------

## 0. Scope, owned files and baseline

### 0.1 Owned files
**harness** (round 1), from C7.3, plus the files requested in HD-C1 (marked +):
- new: `tests/_helpers.py`, `tests/compare_outputs.py`, `tests/relabel_synthetic.py`, `tests/test_invariance.py`,
  `tests/test_inert.py`, `tests/test_scale.py`, `tests/synth_plants/__init__.py`, `tests/retire/README.md`,
  `tests/retire/harness.txt`, `tahoemap/schema_parts/harness.py` (marker: `PACKAGE = "harness"` only),
  `docs/testing.md`, `tools/cut_reference_fixture.py`, + `tests/test_harness.py`, + `tests/retire/blocks.tsv`,
  + `tests/requirements-test.txt`.
- changed: `tests/__init__.py`, `tests/run_tests.py`, `tests/pipeline_with_fixtures.py`, `tests/checks.py`,
  `tests/make_synthetic_tahoe.py`, `tests/tahoe_meta_snapshot.py`, `tests/test_fix_back.py`, `tests/test_surfaces.py`,
  `tests/test_explorer.py`, `tests/test_explorer_browser.py`, `tests/test_export.py`, `tests/test_windows.py`,
  `tests/fixtures/reference_cache/*` (`chembl_drugs.json`, `Homo_sapiens.GRCh38.112.gtf.gz` unchanged in content,
  new `README.md` per request `reference--2`).

**docs** (round 4), from C7.3, plus HD-C2 (+):
- changed: `README.md`, `docs/DESIGN.md`, `docs/method.md`, `docs/quick-start.md`.
- deleted: `docs/review.md`, `docs/DESIGN-review-and-physics.md`.
- new: `docs/DESIGN-physics.md`, `tahoemap/schema_parts/docs.py` (marker), `tests/test_docs.py`,
  `tests/retire/docs.txt`, + `docs/surfaces.md` (the text of 70-surfaces section 7), + `docs/files.md` (generated:
  every FileSpec of the merged schema, 11.1).

**integration** (round 9), from C7.3: `tests/test_upgrade.py`, `docs/real-size.md`,
`tahoemap/schema_parts/integration.py` (marker), `tests/retire/integration.txt` (empty); it applies the standing
`<package>--final.md` requests in the round-9 amendment step and writes `plan/deliveries/integration.md`.

### 0.2 Baseline measured here at e1e107c (2026-12-06)
Machine: 4 CPUs, 15 GB RAM, Linux, 252 GB disk with 58 GB free on `/`. `/usr/bin/google-chrome` is installed; the
Python package `playwright` is not installed (the wheel `playwright-1.65.3` downloads from PyPI here).

| Run | Result |
|---|---|
| `python3 tests/run_tests.py --seed 0` | 168 PASS, 9 WARN, 0 FAIL; wall 3 min 50 s (user 6 min 17 s) |
| its generator | 32 s; 288,678 cells in 39 files (at most 8,000 rows per file, row groups of 1,000); 1,776,728 pseudobulk rows; data folder 326 MB |
| its pipeline (`run ... --min-cells 10 --offline --dims 32 --truth ...`) | 0.9 min; OUT 284 MB (tensor 83, atlas 79, explorer 77, vault 38, relations 3.7, tables 1.4, embed 1.1, map 1.1 MB) |
| `python3 tests/test_windows.py` | 48 checks in 13 cases, 0 failed, 1 s (cases `keys` 4 and `review_bits` 3 test the review layer) |
| `python3 tests/test_export.py --out <seed-0 OUT>` | 71 checks in 11 cases, 0 failed, 25 s |
| `python3 tests/test_port.py` | 2 PASS, 1 s |
| `python3 tests/test_review.py --out <seed-0 OUT>` | 269 checks, 99 FAIL, 73 s (the review layer's API client package is not installed here) |

The 9 WARN of run_tests: 8 are "Playwright not installed" (3 map, 4 surfaces, 1 explorer); 1 is
`validate: (c) the ribosome-biogenesis module: 'lowered by' an mTOR class (>= 3 of the 5)` (a planted effect below
the check's bound at seed 0). Synthetic dimensions at defaults: 1,202 gene_metadata rows (1,200 genes and 2 side
columns ABCB1, ABCG2; 1,198 genes in line_effects), 94 drugs + vehicle, 283 drug-doses with the vehicle row, 18
lines, 7 plates (6 + plate13), 672 wells, 12,083 profiles. Source files of the synthetic data:
`data/train-<i>-of-<n>.parquet` (columns `genes` list<int64>, `expressions` list<float>, `drug`, `sample`,
`BARCODE_SUB_LIB_ID`, `cell_line_id`, `moa-fine`, `canonical_smiles`, `pubchem_cid`, `plate`),
`metadata/gene_metadata.parquet` (`gene_symbol`, `ensembl_id`, `token_id`), `metadata/drug_metadata.parquet` (`drug`,
`targets`, `moa-broad`, `moa-fine`, `human-approved`, `clinical-trials`, 'gpt-notes-approval', `canonical_smiles`,
`pubchem_cid`), `metadata/cell_line_metadata.parquet` (`cell_name`, `Cell_ID_DepMap`, `Cell_ID_Cellosaur`, `Organ`,
`Driver_*`; 234 rows), `metadata/sample_metadata.parquet` (`sample`, `plate`, `mean_*`, `drug`,
`drugname_drugconc`), `metadata/pseudobulk_differential_expression/train-00000-of-00001.parquet`,
`ground_truth.json`.

### 0.3 Terms
- Fixture width: generator defaults. Real width: the drivers' options `--genes 62713 --zero-read-tokens 200
  --low-read-tokens 200` (C9 item 6), which give the generator the extra tokens that bring G to 62,713
  (7.2 step 1). REAL_DIMS: `common.REAL_DIMS = Dims(G=62713, N=1344, L=50, D=1132, DR=380, P=14, NP=67200, VP=42,
  K=64)`.
- GB = 1e9 bytes; MB = 1e6 bytes; MiB = 2^20 bytes.
- Base options of every harness pipeline run (the e1e107c run_tests options without `--truth`):
  `--min-cells 10 --offline --dims 32 --reference-cache <workdir>/reference_cache_seed<S> --memory-gb <M>` (a copy of
  `tests/fixtures/reference_cache`; `M` = `TAHOEMAP_TEST_MEMORY_GB`, default 6, so two builders on one 15 GB machine
  never exceed it together; contract 8.2, FEASIBILITY-4), written once as `BASE_OPTIONS` in `tests/_helpers.py`.
- Option base of the inert and invariance option runs (OBJECTIVITY-5): `OPTION_BASE = BASE_OPTIONS +
  ["--with-suite-lists", "--with-tahoe-de", "--exclude-plates", <label of plate index 0>]`, also in
  `tests/_helpers.py` (6, 5.2 `K:options`).

---------------------------------------------------------------------------------------------------------------------

## 1. harness: `tests/_helpers.py` (shared helpers; TESTS-23, -237, -238)

### 1.1 Statuses
```python
STATUSES = ("PASS", "FAIL", "SKIP", "WARN", "LEGACY", "RETIRED", "RETIRED_PENDING")
NON_REQUIRED_WARN: dict[str, str]      # block id -> reason; the only blocks whose "warn" becomes WARN
class Skip(Exception):                 # raise Skip("reason") inside a block
    reason: str
@dataclass
class Result:
    test: str            # file stem, e.g. "checks", "test_invariance"
    block: str           # block id "<file stem>::<block name>" (C8.6)
    status: str          # one of STATUSES
    detail: str          # comparing blocks start with the counts by status (C5.6.5)
    seconds: float
    required: str        # "land" | "integration" | "none" (platform-conditional SKIP, HD-C5)
    package: str         # owner package of the block (blocks.tsv) or TEST["package"]
    platform: str = "any"   # "any" | "windows" | "posix"
def to_status(block: str, value) -> tuple[str, str]
def run_block(block: str, fn, *args, required: str = "land", package: str = "harness",
              platform: str = "any", **kwargs) -> Result
def print_result(r: Result, stream=None) -> None   # "  [STATUS] <block> -- <detail>", detail cut at 2,000 chars
def summary(results: list[Result]) -> dict[str, int]   # every key of STATUSES present
```
`to_status` (one rule for every file; TESTS-18, -124, -131, -238):

| Return value or event | Status, detail |
|---|---|
| `True`, `(True, d)`, `(True, d, ...)` | PASS, d |
| `False`, `(False, d)` | FAIL, d |
| `None` | FAIL, "block returned None" |
| `("skip", reason)` or `raise Skip(reason)` | SKIP when `reason` is a non-empty str, else FAIL "skip without a reason" |
| `"warn"`, `("warn", d)` | WARN when `block` is a key of `NON_REQUIRED_WARN`, else FAIL "warn from a required block: d" |
| an exception | FAIL, type, message and the last 15 traceback lines |
| anything else | FAIL, "unrecognised return value of type <t>" |

- test_surfaces' 3-tuples `(label, ok, detail)` go through `to_status(label, (ok, detail))`.
- A block with `platform="windows"` on POSIX (or `"posix"` on Windows) is SKIP "platform: <p> only" with
  `required = "none"` (not counted against integration mode; HD-C5).
- `NON_REQUIRED_WARN` in round 1 holds exactly: the validate (c) block of 0.2 (reason "planted effect below the bound
  at seed 0; e1e107c baseline"), and every test_direction case that returns "warn" on the seed-0 run at round 1
  (listed by id in the harness delivery). An entry whose block no longer runs is ignored; `test_harness::warn_list`
  fails when an entry names a block id absent from `tests/retire/blocks.tsv` and the discovered tests.

### 1.2 Trees and processes
```python
def remove_tree(path: str, attempts: int = 5, wait_s: float = 0.4) -> None
def is_inside(child: str, parent: str) -> bool
def link_tree(src: str, dst: str, exclude=None) -> dict[str, int]    # {"linked", "copied", "excluded"}
@dataclass
class RunInfo:
    code: int; seconds: float; peak_rss_bytes: int | None
def run_streamed(argv: list[str], log: str, env: dict | None = None, timeout_s: float | None = None,
                 echo: bool = False, poll_paths: dict[str, str] | None = None) -> RunInfo
def default_workdir() -> str        # <tempdir>/tahoemap_test_<first 8 hex of sha1(normcase(realpath(repo root)))>
@contextmanager
def heavy_lock(what: str) -> Iterator[None]   # <tempdir>/tahoemap_heavy.lock, common.PipelineLock semantics
```
- Shared machine (FEASIBILITY-4; contract 8.2). Two packages of a round build at the same time on one machine:
  - `default_workdir()` is the default work folder of every driver (`run_tests`, `test_invariance`, `test_inert`,
    `test_scale`, `test_upgrade`) when neither `--workdir` nor `$TAHOE_TEST_DIR` is given, so two worktrees never
    share one;
  - `heavy_lock(what)` is held by `test_scale` and by every real-width (`--genes` given) `test_invariance` /
    `test_inert` run for its whole duration, so only one real-width run exists on the machine at a time; the second
    waits, printing every 60 s `waiting for <tempdir>/tahoemap_heavy.lock held by <pid> <what> since <minutes> min`;
  - every pipeline run of a driver passes `--memory-gb` from `TAHOEMAP_TEST_MEMORY_GB` (default 6; 0.3).
- `remove_tree`: `shutil.rmtree(path, onexc=_clear_readonly)` on Python >= 3.12, `onerror=` below; `_clear_readonly`
  runs `os.chmod(p, stat.S_IWRITE)` and repeats the failed call once (read-only git objects, Windows). A
  `PermissionError` is retried `attempts` times after `gc.collect()` (closes unreferenced memory maps) and a sleep of
  `wait_s`; the last one is raised with `common.in_use_text(path, verb="delete")`. A missing path is a no-op. It
  refuses (ValueError) a path that is not inside the run's work folder or `tempfile.gettempdir()` (`is_inside`).
- `is_inside`: `os.path.normcase(os.path.realpath(p))` on both, then `os.path.commonpath`; both `/` and `\` accepted
  on Windows (brief 2).
- `link_tree`: walks `src` in sorted order; `os.link` per file, `shutil.copy2` on `OSError` (EXDEV, Windows error 17
  ERROR_NOT_SAME_DEVICE, file systems without hard links). Files of a variant that change are written as
  `<name>.tmp` then `os.replace`, which breaks the link and never writes into the source file.
- `run_streamed` (TESTS-21): `subprocess.Popen(argv, stdout=PIPE, stderr=STDOUT, text=True, encoding="utf-8",
  errors="replace", bufsize=1)` with `start_new_session=True` (POSIX) or `CREATE_NEW_PROCESS_GROUP` (Windows); each
  line is appended to `log` and flushed as it arrives. Timeout: POSIX `os.killpg(pgid, SIGTERM)`, 10 s, `SIGKILL`;
  Windows `taskkill /T /F /PID <pid>`. Peak memory: POSIX `os.wait4(pid, 0)` `ru_maxrss` (KiB on Linux, bytes on
  macOS); Windows `psutil.Process(pid).memory_info().peak_wset` sampled every 0.1 s, last value before exit;
  `None` when neither works (test_scale then reports SKIP for the memory check, TESTS-172). `poll_paths`
  (name -> glob) makes a thread record the largest total size of each glob every 0.1 s (test_scale temporaries).

### 1.3 Toy fixtures (lesson: same `_parts.json` format as real stages)
- `toy_tables()` is a copy of `tests/test_tables_rules.py::toy` with its constants (`DRUGS`, `DOSES`, `SIG`, `G`)
  returning `(dd, wells, sig, z, ix)` unchanged. `test_fix_back` imports it from `_helpers` instead of
  `test_tables_rules` (TESTS-237); tables keeps its own copy.
- `write_toy_parts(out, rel, df, key, rows_per_group)` writes a partitioned toy table through `common.PartWriter`
  only, so `<stem>_parts.json` has the contract format `{"format": 1, "key", "rows", "row_groups": [{"rows",
  "key_lo", "key_hi"}]}` (C3.1.6); there is no second writer of that format in the tests.

### 1.4 Run context and planted entities (TESTS-08, -29, -48, -168; VALIDATE-REFERENCE-89)
```python
BASE_OPTIONS: list[str]          # 0.3
@dataclass
class Ctx:
    repo: str; workdir: str; seed: int; data: str; out: str; truth: dict
    integration: bool; variant: str = ""; log_dir: str = ""
    def planted(self) -> "Planted"
    def run(self, argv: list[str], log: str, **kw) -> RunInfo        # run_streamed with cwd = repo
class Planted:
    def __init__(self, data: str, out: str): ...      # reads <data>/ground_truth.json, <data>/relabel_map.json
    def label(self, entity: str, field: str, base_value: str) -> str  # the label in this data folder
    def token(self, base_token_id: int) -> int                         # the token id in this data folder
    def index(self, entity: str, base_identity) -> int                 # the entity's index in OUT
    def key(self, entity: str, base_identity) -> int                   # alias of index for converted outputs
    def section(self, name: str) -> dict                               # a truth section, identities mapped
```
- Identities in the truth are base identities: gene = base `token_id` (int); drug = base drug label; dd = (base drug
  label, conc float); line = base `cell_line_id`; plate = base plate label; well = (base plate label, well name
  "D5"); sample = base sample label.
- `label` / `token` apply `relabel_map.json` (3.3) when the truth's `generator.labels_of == "base"` and the folder is a
  variant; identity otherwise (base folder, or a truth rewritten by the variant).
- `index`: converted outputs: `keys.read(out, entity)` and the entity's label column (gene: `token_id`; line:
  `cell_line_id`; plate: `plate_label`; well: `sample`; drug: `drug`; dd: (`drug`, `conc`)); before core lands: the
  e1e107c files (`atlas/genes.csv` `col`/`token_id`, `atlas/lines.csv`, `atlas/effects/drugdose.csv`,
  `atlas/effects/wells.csv`). A missing identity raises `KeyError("<section>: <identity> not in <file>")`; there is
  no fallback value (TESTS-48 `_planted_null` "SYNTH0881", TESTS-168 `failed_well` default are removed).

### 1.5 The e1e107c tree, the browser
```python
E1E107C = "e1e107c"
def e1e107c_tree(dest: str, paths: tuple[str, ...] = ("tahoemap", "tests")) -> str | None
@contextmanager
def browser(headless: bool = True)        # yields a Playwright Browser
```
- `e1e107c_tree`: `git cat-file -e e1e107c^{commit}`; absent -> `None` and callers report SKIP "commit e1e107c not in
  this clone (git fetch origin e1e107c)"; else `git archive --format=tar e1e107c <paths>` read through `tarfile` from
  the pipe (no `tar` binary needed on Windows) into `dest`; cached in `<workdir>/e1e107c/` with a `COMMIT` file.
  Users: core `test_core_rules::old_method_equivalence` (CORE-15), integration `test_upgrade`, harness block parity
  (17.1 item 4).
- `browser`: `sync_playwright().chromium.launch(headless=...)`; when that fails because no bundled browser is
  installed, `launch(executable_path=p)` with p = `$TAHOEMAP_BROWSER`, else the first existing of `shutil.which`
  `google-chrome`, `chromium`, `chromium-browser`, `msedge`, and on Windows
  `%ProgramFiles%\Google\Chrome\Application\chrome.exe`, `%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe`.
  No Playwright or no browser: `raise Skip("browser: <reason>")` (SKIP, counted; FAIL in integration mode for the
  required browser blocks; TESTS-40, -174, -186). `tests/requirements-test.txt`: `playwright>=1.40` and `psutil`
  (no browser download is needed where Chrome or Edge is installed; here `/usr/bin/google-chrome`).

---------------------------------------------------------------------------------------------------------------------

## 2. harness: `tests/compare_outputs.py` (C5.6)
Items: SPACE-119, MAP-134, MAP-151, DIRECTION-108, VALIDATE-REFERENCE-05, -106, -143.

### 2.1 API
C5.6.1 exactly, plus keyword-only arguments (HD-C3) and a text entry point:
```python
def compare(base_out, var_out, mode, relabel=None, stages=None, variant="", *,
            specs: list | None = None, inner_specs: dict | None = None) -> Report
def compare_text(base: str, var: str, *, name: str, mode: str, variant: str, relabel: dict | None,
                 text_rule: str = "labels_mapped", flag_marks=(), xref_marks=(), text_label_rules=()) -> Report
@dataclass
class Report:                      # C5.6.1 fields and methods, plus:
    flag_units_changed: int        # EXCLUDED_FLAG units whose values differ (test_inert needs >= 1)
    legacy_stages: list[str]       # stages present but legacy: listed, not compared, not counted
    def to_json(self, path: str) -> None
def main(argv=None) -> int
# python3 tests/compare_outputs.py BASE VAR --mode invariance --variant P --relabel MAP.json
#        [--stages a,b] [--json report.json]   -> prints Report.text(); exit 0 when ok()
```
`specs` / `inner_specs` replace `schema.load()` for toy outputs (test_harness negative controls); fallback until
HD-C3 is adopted: `tests/test_harness.py` monkeypatches `schema.load` inside the test process.

### 2.2 Procedure (implements C5.6.2)
1. **Files.** For each stage of `stages` (default: every stage with `common.is_converted(stage)` True whose folder
   exists in either run, plus the contract part's files: stamps, `run_options.json`), glob every FileSpec path of
   that stage in both runs (`*` = one segment part; `{gene}`-style placeholders match one segment part and are mapped
   through the relabel map of the entity). A file under a compared stage folder with no FileSpec is EXTRA. A file
   whose FileSpec is `required` (or whose `when` option is on in that run's stamp `options`) and is present on one side
   only is MISSING_BASE / MISSING_VARIANT. Legacy stages go to `Report.legacy_stages`. A FileSpec all of whose units
   are `run_fact` (kind `bin`, RX-C9; `console.log`) counts as one EXCLUDED_RUN_FACT unit.
2. **Loading by kind.**
   - parquet: `pyarrow.parquet.ParquetFile`; key columns plus one compared column at a time. Above 2,000,000 rows, when
     both files carry the FileSpec's declared order on the keys (`Col.order`), row groups are streamed in step; else
     the key columns and the compared column are loaded whole.
   - csv / tsv: `pandas.read_csv(dtype=<FileSpec dtypes>, keep_default_na=False, na_values=[""])`.
   - npy: `np.load(path, mmap_mode="r")`, compared in blocks along axis 0 of `max(1, 64 MiB // row_bytes)` rows;
     `common.close_memmap` on both maps before returning (Windows).
   - npz: one member at a time.
   - json: `common.read_json`; leaves flattened to dotted paths (list positions are segments); each leaf takes the
     `Col` whose name pattern matches with the fewest `*`; an unmatched leaf is EXTRA.
   - md, txt, html, js, css, canvas, gmt: by `text_rule` (2.5).
   - tsf and other containers with `inner`: decoded by the decoder of the owner module (`tahoemap.tsf_reader`,
     `tahoemap.html_map`; names in INNER_SPECS of the owner part) and compared as units of the inner spec set; a
     container whose decoder cannot be imported is NOT_COMPARED "decoder missing" (fails; lesson).
3. **Labels.** Every unit with `label_field` set, whatever its role (tables C3), is mapped variant -> base through
   the inverse of `relabel["maps"][entity][label_field]`; list cells are split at `key_list` and re-joined; values
   missing from the map are kept. `label_field = "*"` (core 11.4): mapped component-wise when every component's
   label field is in the variant's map; otherwise the unit is NOT_COMPARED with the reason (so it fails until core
   11.4 is adopted and the composing rule is declared).
4. **Keys.** Indices of converted outputs are label-free ranks (C3.3.4), equal in both runs except inside tie
   groups. Every `key`, `key_ref` (also `list<int32>` element by element: tables C6; `entity_by` per row) and every
   array axis with an entity is canonicalised in both runs by `keys.tie_rep(out, entity)` of that run (CS3: identity
   for entities without a tie column); `multiset` lists are sorted after mapping; an `xref` unit with an `entity`
   (RX-C5) is mapped the same way and compared as a sorted set. If `keys.read` raises `KeysMissing` in either run, the
   units holding that entity are NOT_COMPARED "keys of <entity> missing".
5. **Pairs** (`PairRule`): after step 4, a row with `a > b` swaps `a` and `b` and every `sided` pair; rows are aligned
   on the sorted pair (graph edges as unordered pairs; xref chrom columns sided with the gene pair: lesson).
6. **Rows.** Both sides sorted by the mapped `keys` (`np.lexsort`, stable). Rows of one declared tie group (the
   `tie_group` column, CS5 rows whose keys coincide after `tie_rep`) and positions of an array axis inside one tie
   group are compared as multisets: whole rows (all compared columns except the `order`-role columns) or whole slices,
   each side sorted lexicographically by its compared values (NaN last) before comparison (lessons: tie groups relax
   only their order column; identical-data tokens paired by a data order). A key present on one side only is a DIFF of
   unit `<file>:rows` with the count and the first 20 keys; with `row_rule` (RX-C4) such presence differences are RULE
   (N, K) or XREF_LABEL (R). Without `keys`, rows align by position.
7. **Values** by role and mode (C5.6.3), tolerances of C1.1 with `s` from 2.3. `max_rel_diff` = max of
   `|a - b| / max(|a|, |b|, 1e-300)` over finite pairs; `n_bit_identical` counts elements with equal bit patterns
   (NaN canonicalised). Unit names: `path:column` (tables), `path:a.b.c` (JSON), `path` (arrays, text).

### 2.3 The scale `s` of a unit (C1.1)
Exact nearest-rank 99th percentile (`k = ceil(0.99 n)`) of the finite `|x|` of the base unit, in two block passes
over the memory map: pass 1 counts the values per bin of the top 16 bits of the IEEE bit pattern of `|x|` (float64
bits 48-63, float32 bits 16-31, float16 all 16 bits), an order-preserving binning for non-negative floats; pass 2
gathers the values of the bin holding rank `k` and takes `np.partition`. Memory: 65,536 int64 counts plus one bin's
values. `s = 1.0` when no finite non-zero value exists.

### 2.4 Modes
- `invariance`: C5.7 per variant. Variant X compares the numeric stages only (`stages` defaults to the converted
  stages up to `comparisons`); test_invariance then runs `test_contract.schema_complete` on the variant output for the
  later stages (C5.7 "not compared beyond schema_complete").
- `inert`: flag roles are EXCLUDED_FLAG; their values are still compared to set `Report.flag_units_changed`.
- `same`: every role compared (test_upgrade, the `--unread` check of 5.4).
- Run facts are the units with role `run_fact` named by exact path in the FileSpecs (C5.3): for example the stamp keys
  `finished`, `minutes`, `peak_rss_mb`, `peak_private_gb`, `inputs.*.finished`, the reference keys of
  50-reference-xref 1.6 (`written`, `sources.*.downloaded`, ...), validate `minutes`, the map's `made`, comparisons'
  `peak_rss_mb`, `peak_rss_how`, `minutes`, `null_controls_minutes`. compare_outputs has no name or suffix pattern
  of its own (lesson: volatile keys are exact names); a time written into a text file is a DIFF, so text outputs carry
  no times (validate report.md: 60-validate 2.15).

### 2.5 Text rules (C5.6.4) and the surface kinds (request `surfaces-base--1`, contract change S2 of 70-surfaces)
- Label mapping in text: one trie-compiled regular expression per relabel map (alternatives merged by common prefix,
  longest match first) with the boundaries `(?<![A-Za-z0-9_])` and `(?![A-Za-z0-9_])`; every variant label found is
  replaced by its base label. The vehicle label is mapped in variant D only.
- `exact`: character equality after mapping. `labels_mapped`: each line is split into number tokens
  (`[-+]?(?:\d+(?:[.,]\d+)*(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?`) and the text between them; texts must be equal; numbers
  equal when they differ by at most one unit of the last printed digit (of the mantissa for e-notation). One unit per
  file; the detail lists the first 20 differing lines with their line numbers.
- Marks: inert mode removes `flag_text_marks` spans, HTML elements with class `tm-flag` (with their content),
  Markdown lines starting `Flags:` and table columns whose header starts with `Flags`, from both sides first. In R
  and X, `xref_text_marks` spans, elements of class `tm-xref`, lines starting `Cross-reference:` and columns headed
  `Xref...` are compared separately: a difference is XREF_LABEL; in N and K, RULE when the FileSpec declares
  `text_label_rules` (CV5), else DIFF.
- `decoded`: html (the JSON of `<script id="tm-data" type="application/json">`), js parts, tsf: decoded and compared
  by INNER_SPECS; the remaining shell by `exact`.
- canvas: JSON `nodes` and `edges` as multisets keyed by the entity key held in the node id; edges by
  (from, to, label) after mapping.

### 2.6 Report text, cost
- `Report.text()` line 1: `SAME n | DIFF n | RULE n | XREF_LABEL n | EXCLUDED_FLAG n (changed m) |
  EXCLUDED_RUN_FACT n | NOT_COMPARED n | MISSING_BASE n | MISSING_VARIANT n | EXTRA n`, then `legacy stages not
  compared: ...`, then one line per unit that is not SAME and not EXCLUDED_* as
  `<STATUS> <file>:<unit> <role> -- <detail> (max_rel_diff=<x>, bit_identical=<n>)`; RULE lines name the rule.
- `Report.ok()` per C5.6.5 (zero DIFF, MISSING_*, EXTRA, NOT_COMPARED and at least one compared unit).
- Memory: two 64 MiB blocks per array; tables: keys plus one column per side; the peak is printed. Bound checked by
  `test_harness::compare_memory`: at fixture width under 1.0 GB; at real width (`--to comparisons`) under
  `0.3 + 3 x rows_max x 8 B x (n_keys + 2) / 1e9` GB where `rows_max` is the largest compared table.
- Time: fixture width, every stage, under 90 s per comparison here (measured in the harness delivery).
- Sibling contract changes it implements once adopted (and refuses with NOT_COMPARED before): core 11.1
  `certified_by` (status CERTIFIED, counted, not failing), 11.3 `option:<dest>` dtypes (dtype read from the stamp),
  11.4 `label_field="*"`, 11.6 / comparisons C1 axis sizes `""`, `rows:`, `json:` (sizes from `schema.axis_size`),
  11.7 negated `when`; tables C3, C6; space CS3, CS5; reference-xref RX-C4 `row_rule`, RX-C5, RX-C6 `Col("*")`
  (verbatim copies compared as whole tables, role xref), RX-C9 `bin`; validate CV1 (validate xref units SAME or
  XREF_LABEL in R), CV4 (tuple `label_rule`: RULE names each rule), CV5.

### 2.7 Negative controls (`tests/test_harness.py::compare_controls`; lesson: the dd_key check was vacuous)
Toy outputs written in a temporary folder with in-memory FileSpecs; each line is one control and its required status:

| # | Planted change in the variant | Mode, variant | Required |
|---|---|---|---|
| 1 | two genes' `symbol` labels swapped in a label column, map unchanged | invariance R | DIFF |
| 2 | values of a non-order column swapped between two rows of one tie group | invariance P | DIFF |
| 3 | only the `rank` (order role) swapped between two rows of one tie group | invariance P | SAME |
| 4 | one element of a `list<int32>` key_ref changed / list permuted with `multiset=True` / permuted with `False` | invariance P | DIFF / SAME / DIFF |
| 5 | edge (a, b) stored as (b, a) with sided columns swapped / not swapped | invariance P | SAME / DIFF |
| 6 | a flag column changed | inert; invariance P | EXCLUDED_FLAG with changed 1; DIFF |
| 7 | a declared run_fact key changed; an undeclared JSON key `x_minutes` changed | invariance P | EXCLUDED_RUN_FACT; DIFF |
| 8 | a file only in the variant; a required file only in the base; a container with no decoder | invariance P | EXTRA; MISSING_VARIANT; NOT_COMPARED, `ok()` False |
| 9 | float32 value changed by 2e-6 relative / by 5e-7; float16 by 1 ulp / 3 ulp | same | DIFF / SAME; SAME / DIFF |
| 10 | a unit with `label_rule` differs | invariance K; invariance P | RULE; DIFF |
| 11 | an xref unit differs | invariance R; invariance P | XREF_LABEL; DIFF |
| 12 | an empty output pair (no unit) | same | `ok()` False |
| 13 | NaN vs 1.0; NaN vs NaN | same | DIFF; SAME |
| 14 | drug labels renamed with the vehicle included, keys from label-free data / a key computed from sorted labels | invariance K | SAME / DIFF |
| 15 | text: a number one unit off in the last digit / two units / a label swapped in text | invariance K (labels_mapped) | SAME / DIFF / DIFF |
| 16 | inert: a `Flags:` line changed / a non-flag line changed | inert | SAME (removed) / DIFF |
| 17 | a line's `cell_line_id` relabelled without the same string in `Cell_ID_Cellosaur` (the metadata join broken on purpose), tables `cell_name` read through the join | invariance R | DIFF (OBJECTIVITY-1) |
| 18 | a README pair that differs only in the `## Flag thresholds in effect` section (inert `extreme`) / in the `## Parameters` section | inert | SAME / DIFF (OBJECTIVITY-3; contract 5.8) |
| 19 | a `Vehicle:` line changed / the same change in variant P | invariance D / invariance P | OPTION / DIFF (OBJECTIVITY-2) |
| 20 | an `option_record` unit of dest `vehicle` changed / of dest `min_cells` changed | invariance D | OPTION / DIFF |

---------------------------------------------------------------------------------------------------------------------

## 3. harness: `tests/relabel_synthetic.py` (C5.7; TESTS-08, -09, -15)

### 3.1 Interface
```
python3 tests/relabel_synthetic.py SRC DST --variant R|N|K|P|D|S|X [--seed 0]
        [--reference-cache SRC_CACHE DST_CACHE] [--vehicle-name VEH_TF0]
```
```python
VARIANT_STREAM = {"R": 9001, "N": 9002, "K": 9003, "P": 9004, "D": 9005, "S": 9006, "X": 9007}
def make_variant(src: str, dst: str, variant: str, seed: int = 0, cache: tuple[str, str] | None = None,
                 vehicle_name: str = "VEH_TF0") -> dict          # returns the relabel map (3.3)
```
- Random draws: `np.random.default_rng([seed, VARIANT_STREAM[variant]])` (test code; fixed for a seed, TESTS-09..11).
- Unchanged files are hard-linked (`link_tree`); changed files are rewritten. Parquet files are rewritten one row
  group at a time (memory: one row group of 1,000 cells, under 50 MB at real width).
- Every variant except R, S and X rewrites `ground_truth.json` with labels mapped and
  `generator.labels_of = "variant"`; R, S and X link it (`labels_of = "base"`).

### 3.2 Variants
| Variant | Label fields changed | Algorithm | Files written |
|---|---|---|---|
| R | gene `symbol`, `ensembl_id`; drug `drug` (not the vehicle); line `cell_line_id` = `cellosaurus_id` (one label: the data's `cell_line_id` is the metadata's `Cell_ID_Cellosaur`, and every join matches on it; OBJECTIVITY-1), `cell_name`, `depmap_id`; plate `plate_label`; well `sample` | a random permutation k of each label set; new label `<prefix><k:06d>` with prefixes `G_`, `ENSRG` (ensembl), `DRUG_`, `CVCL_R` (one string written to the data column `cell_line_id`, the metadata column `Cell_ID_Cellosaur` and every other file holding the id), `LN_`, `ACH-R`, `PLATE_`, `S_`; no new label starts with "DMSO" or equals an existing label | data files, all four metadata files, the pseudobulk DE table (`drug`, line and gene label columns) |
| N | as R | new names in the source's own form (symbols: 2-6 capital letters + 1-2 digits; drugs: capitalised word of 6-10 letters; line names: 1-3 capital letters, "-", 1-4 digits; the line id: `CVCL_` + 4 capital letters or digits, one string for `cell_line_id` and `Cell_ID_Cellosaur`), drawn until none occurs in any label set or in the reference cache | as R, plus the reference cache copy (HGNC symbol and previous symbols, GTF `gene_name`, ChEMBL `pref_name` and synonyms) and the truth |
| K | as R | a derangement of the existing labels inside each entity kind (vehicle fixed); a gene's symbol and ensembl_id move together; a line's labels move together (`cell_line_id` and `cellosaurus_id` as one) | as N |
| P | gene `token_id` | a permutation of the token ids that have a gene_metadata row, ids below 3 fixed (marker and special ids), so G is unchanged; every cell's `genes` list mapped (expressions keep their pairing); inside each cell the entries 1..end shuffled (entry 0, the marker, first); rows inside each file shuffled; file numbers permuted; metadata row orders shuffled | every data file, the metadata files, the truth |
| D | the vehicle drug label | `DMSO_TF` -> `vehicle_name` in data, drug and sample metadata (`drug`, the drug part of `drugname_drugconc`), DE table and truth; the run adds `--vehicle VEH_TF0` | as listed |
| S | none | the same rows (base order) rewritten with 5,003 rows per file and row groups of 701, so file boundaries fall inside plates and one plate's rows span two files groups | every data file |
| X | none | reference cache copy with every gene and drug record removed (each file kept with its header only: HGNC TSV header, the GTF's 5 header lines, ChEMBL JSON with empty lists); the run adds `--with-suite-lists` | the cache copy |

### 3.3 `relabel_map.json` (written to DST)
```json
{"format": 1, "variant": "K", "seed": 0, "labels_of_truth": "variant",
 "maps": {"gene": {"symbol": {"TP53": "MDM2"}, "ensembl_id": {}, "token_id": {}},
          "drug": {"drug": {}}, "line": {"cell_line_id": {}, "cell_name": {}, "depmap_id": {}, "cellosaurus_id": {}},
          "plate": {"plate_label": {}}, "well": {"sample": {}}},
 "columns": {"gene.symbol": ["gene_metadata.gene_symbol"], "drug.drug": ["data.drug", "drug_metadata.drug",
             "sample_metadata.drug", "sample_metadata.drugname_drugconc:drug part"], "...": []},
 "vehicle": {"base": "DMSO_TF", "variant": "DMSO_TF"},
 "files": {"rows_per_file": 8000, "row_group": 1000, "n_files": 39}}
```
Entity and label-field names are those of `schema.KEY_ENTITY` (C3.3.8) and tables C3 (line labels `cell_name`,
`depmap_id`, `cellosaurus_id`); the `dd` entity uses the drug map. Token-id maps have string keys (JSON). Every map is
one-to-one (`test_harness::relabel_maps` checks it on every variant). `maps.line.cellosaurus_id` equals
`maps.line.cell_line_id` in every variant (one label; contract 3.3.8, 5.7 row R): `test_harness::relabel_maps`
asserts it.

---------------------------------------------------------------------------------------------------------------------

## 4. harness: generator `tests/make_synthetic_tahoe.py` and plug-ins (TESTS-01..-16)

### 4.1 Options
At defaults with no plug-in file and no new option, every file under `data/` and `metadata/` is byte-identical to
e1e107c's for the same seed, and every e1e107c key of `ground_truth.json` keeps its value (new keys are added, 4.3):
`test_harness::generator_unchanged` compares them with an e1e107c generation from `e1e107c_tree` (SKIP when the
commit is absent). New options:

| Option | Meaning |
|---|---|
| `--plants all\|core\|<pkg>[,<pkg>...]` | which plug-in modules of `tests/synth_plants/` are loaded (default `all`); the e1e107c plants are the base and always present; `core` = base plus `synth_plants/core.py` |
| `--extra-tokens N` | N unplanted tokens appended after the base token ids, from stream 1101 |
| `--zero-read-tokens N` | N tokens with a gene_metadata row and no read in any cell (D5 path) |
| `--low-read-tokens N` | N tokens with 1-10 reads in total over all cells, from stream 1102 |
| `--print-need` | prints `gen_need` (4.4) and exits |

Extra tokens: token `t` gets weight `w_t = exp(N(0, 1.5))` (stream 1101); per cell, `EXTRA_SHARE x lib_base` extra
reads (`EXTRA_SHARE = 0.10`, rounded) are drawn multinomially over the extra tokens with probabilities `w / sum w`; the
base tokens' counts of every cell are unchanged (their CPM shifts by the library factor 1/1.10 for every cell alike).
Low-read tokens: total reads `r_t` uniform in 1..10, assigned to `r_t` cells drawn uniformly (one read each).
Zero-read tokens get only metadata rows. Symbols: `XTRA<n:05d>`, `ZERO<n:05d>`, `LOWR<n:05d>`; ensembl ids
`ENSGX<n:011d>`. The truth's `added_tokens` lists each by token id, kind and total reads (TESTS-01, -02).

### 4.2 Plug-in API (`tests/synth_plants/__init__.py`)
```python
API_VERSION = 1
STREAMS = {"harness": range(1100, 1200), "core": range(2000, 2100), "tables": range(2100, 2200),
           "space": range(2200, 2300), "comparisons": range(2300, 2400), "xref": range(2400, 2500),
           "validate-genotype": range(2500, 2600), "reference": range(2600, 2700)}
@dataclass(frozen=True)
class Plant:
    name: str            # unique, snake_case
    package: str
    stream: int          # inside STREAMS[package]
    kind: str            # "expression" | "cells" | "wells" | "metadata" | "files"
    description: str     # numbers only: genes, lines, doses, fold, cells_x, wells (A5)
class GenCtx:
    seed: int; design: dict; genes: list[str]; token_ids: list[int]; lines: list[dict]; drugs: list[str]
    def rng(self, *parts: int) -> np.random.Generator      # default_rng([seed, plant.stream, *parts])
    def new_barcodes(self, n: int) -> list[str]            # never equal to a base barcode
    def add_tokens(self, symbols: list[str]) -> list[int]  # appended after the base and the extra tokens
# hooks a plug-in module may define (each optional):
PLANTS: list[Plant]
def design(ctx: GenCtx) -> None                             # adds drugs, doses, wells, lines to ctx.design
def well(ctx: GenCtx, plate: str, slot: int, cells: dict) -> None   # edits the cells of one well in place
def metadata(ctx: GenCtx, tables: dict[str, pd.DataFrame]) -> None
def files(ctx: GenCtx, data_dir: str) -> None                # extra source files
def truth(ctx: GenCtx) -> dict                               # numbers-only truth section, base identities
```
- Hooks run after the base generator's own steps, plug-ins in sorted module order; a plug-in draws only from
  `ctx.rng` (never from the base streams), so loading a plug-in never changes another plant's draws.
- Each plug-in's `truth()` goes to `truth["plants"][<module>]`; a key collision between modules raises.
- `label_free_seed` is not used in test code (core's plan names a purpose with a space, `"core plants"`, which
  `label_free_seed` rejects: HARNESS-DOCS-N06); plants use `ctx.rng`.
- Plug-in files the specs announce: core (`synth_plants/core.py`, core 11.9 and 12.2), tables, space, comparisons
  (request `comparisons--4`), xref, validate-genotype.

### 4.3 Truth file `ground_truth.json` (TESTS-04..-08)
New sections (numbers and base identities only): `generator` (`version` 2, `seed`, `argv`, `n_tokens`, `G_base`,
`labels_of`), `entities` (every planted gene by token id, drug, dd, line, plate, well, sample, grouped by plant name),
`plants` (per plug-in), `added_tokens` (4.1), `cell_number_drop_drug_doses` (`drug`, `conc`, `cells_x`, `lib_x`;
renamed from `toxic_drug_doses`, TESTS-06). The e1e107c keys with prose (`expected` texts, `expression_facts` texts,
`method_v3` prose, `direction` texts, `toxic_drug_doses`) stay while a legacy reader uses them: legacy
`tahoemap/validate.py` (until validate-genotype lands, round 6), `checks.py:509` (`toxic_drug_doses`) and the
legacy blocks. Each is deleted by the harness standing request `harness--final.md` in the round-9 amendment step;
`test_harness::truth_numbers_only` (required: integration) fails while any string value of the truth other than an
identity holds a letter run of 3 or more that is not an identity.

### 4.4 Memory and time of the generator (TESTS-03)
`gen_need = 0.35 GB + 4 B x n_drugs x L x G + 2 x 4 B x C_max x G + 2 x 8 B x L x n_de` with `n_drugs` = drugs incl.
the vehicle, `C_max` = the largest cell count of one well, `n_de` = 152 (de_genes): the arrays `E` (D x L x G
float32), two dense per-well count blocks and the two per-plate sums kept for the de genes only (the e1e107c
`line_sum`, `line_sum_dmso` L x G float64 per plate are reduced to L x n_de). At real width with 95 drugs, L = 18,
`C_max` about 650: 0.35 + 0.43 + 0.33 + 0.00 = 1.11 GB. Rule (test_scale step 1): measured peak <= 1.10 x gen_need +
0.10 GB and gen_need <= 3 x measured + 0.5 GB. Time at fixture width 32 s here; at real width measured by test_scale.

---------------------------------------------------------------------------------------------------------------------

## 5. harness: `tests/test_invariance.py` (C9 item 4; A1, A6; TESTS-129, MAP-151)

### 5.1 Interface
```
python3 tests/test_invariance.py [--to STAGE] [--variants R,N,K,P,D,S,X,K:options,chunks:min,chunks:7] [--seed 0]
        [--genes N --zero-read-tokens N --low-read-tokens N] [--workdir W] [--keep] [--dossier] [--lookups]
        [--unread] [--reuse-base]
TEST = {"package": "harness", "kind": "pipeline", "required": "integration"}
```
`run(ctx)` runs the default variant list to the last landed stage; the command line is what packages run for their
acceptance (C9 item 4).

### 5.2 Algorithm
1. Base data: the run_tests cache (8.2 step 1) for the seed and generator arguments; base OUT: `python -m tahoemap run
   --data D --out <W>/inv/base --to STAGE BASE_OPTIONS`; `--reuse-base` reuses it when the data key, options and
   `git rev-parse HEAD` plus the hash of `git diff` are those recorded in `<W>/inv/base.key`.
2. Per variant, one at a time: `make_variant` into `<W>/inv/<v>/data`; the run with the variant's options (D:
   `--vehicle VEH_TF0`; X: `--with-suite-lists` and the emptied cache; chunks:min / chunks:7: env
   `TAHOEMAP_TEST_CHUNKS=min` / `7`, data linked); `compare(base, var, "invariance", relabel, stages, variant)`.
3. Result per variant: block `test_invariance::<variant>`, PASS when the run exits 0 and `Report.ok()`; FAIL when
   the run fails or the report is not ok; SKIP "no converted stage up to <STAGE>" when the report compared zero units
   because no converted stage exists yet (round 1 only; a FAIL in integration mode). The report JSON is kept in
   `<W>/inv/<v>/report.json`; the variant's OUT and data are deleted after the comparison unless `--keep`.
4. X: after the numeric comparison, `test_contract.schema_complete(var_out)` for reference, xref, validate, vault, map
   and explorer; its failures are added to the variant's block.
4a. `K:options` (OBJECTIVITY-5; contract 5.7, 9): variant K's data run on both sides with `OPTION_BASE` (0.3:
   `--with-suite-lists --with-tahoe-de --exclude-plates <label of plate index 0>`), compared over every stage up to
   STAGE, xref and surfaces included; suite lists matched by symbol give RULE (label rule), never a silent
   difference. Block `test_invariance::K:options`, `required = "integration"`, and in the default variant list from
   the land of xref on (contract 9).
5. `--dossier` (request `surfaces-base--1`): for every planted gene, drug, dd and line of the truth, `python -m
   tahoemap dossier KIND NAME --out O` on the base and on each variant (NAME mapped by `Planted.label`), compared by
   `compare_text(..., text_rule="labels_mapped")`; block `test_invariance::dossier:<variant>`.
   `--lookups`: the look-up commands `gene`, `drug`, `line`, `pair`, `module`, `similar`, `signature` for the same
   entities, likewise (`test_invariance::lookups:<variant>`).
6. `--unread` (TESTS-12; brief 3.5): the base data linked without `metadata/pseudobulk_differential_expression/`,
   run `--to comparisons`, `compare(base, unread, "same")`: Report.ok() (no numeric stage reads the table).

### 5.3 Size and time
Fixture width here: each variant's data 326 MB (rewritten) or linked, OUT 284 MB to explorer; peak disk about
1.3 GB; time per variant: relabel 10-40 s, pipeline 0.9-3 min, compare under 90 s: about 30-45 min for the nine
variants (plus `K:options`, about 5 min). Real width (integration, 13.3): about 25 GB per OUT to comparisons; disk precheck before each variant: free
>= measured base OUT bytes + 5 GB, else SKIP "disk: <free> GB free, <need> GB needed" (FAIL in integration mode).

---------------------------------------------------------------------------------------------------------------------

## 6. harness: `tests/test_inert.py` (C9 item 5; A3; MAP-148)

```
python3 tests/test_inert.py [--to STAGE] [--modes blank,random:1,extreme,min_cells] [--seed 0]
        [--genes N --zero-read-tokens N --low-read-tokens N] [--workdir W] [--keep] [--reuse-base]
TEST = {"package": "harness", "kind": "pipeline", "required": "integration"}
```
1. Base: as 5.2 step 1 (shared cache).
2. Modes: `blank` (env `TAHOEMAP_FLAGS_TEST=blank`), `random:<s>` (`TAHOEMAP_FLAGS_TEST=random:<s>`), `extreme`
   (`TAHOEMAP_FLAG_THRESHOLDS=extreme`), `min_cells` (two runs, `--min-cells 1` and `--min-cells 100000`, replacing
   the base's `--min-cells 10`; C4.6 value; core 10's 1000 is superseded, HARNESS-DOCS-N05).
3. Each run compared with `mode="inert"`: block `test_inert::<mode>` PASS when the run exits 0, `Report.ok()`, and the
   flag layer changed: `Report.flag_units_changed >= 1` (for `min_cells`: in at least one of its two runs; for
   `blank`: required only when the base has at least one flag set). Zero flag units in the compared stages: SKIP "no
   flag unit" (round 1, before any flag-writing stage; FAIL in integration mode).
4. Roles (HD-C4 as adopted, contract 2.5): stamp `flags_mode.flags` and `flags_mode.thresholds` have role `flag`;
   `options.min_cells` and `run_options.json` `min_cells` have role `option_record` (dest `min_cells`), so in mode
   `min_cells` they are OPTION, in the other modes compared (OBJECTIVITY-2). The README section
   `## Flag thresholds in effect` is flag text (contract 5.8; OBJECTIVITY-3).
5. Option base (OBJECTIVITY-5): modes `blank`, `random:1` and `extreme` run a second time against a base built with
   `OPTION_BASE` (0.3), blocks `test_inert::<mode>:options`; PASS also requires `flag_units_changed >= 1` among the
   flag units of source `suite_list:*` and `option` (contract 4.2). `required = "integration"`, and in the default
   mode list from the land of xref on (contract 9).
6. Width (FEASIBILITY-15; contract 4.6): mode `random:<s>` runs at fixture width only (the driver refuses
   `--genes` with a random mode: exit 2, "random mode is fixture-width only"); at real width integration runs `blank`
   and `extreme` (13.1 step 7). Random draws are float32 per block of at most `2**24` positions; a sparse level
   draws over its `evaluated` positions only.
Time at fixture width: 5 runs plus 3 option-base runs, about 25-30 min here.

---------------------------------------------------------------------------------------------------------------------

## 7. harness: `tests/test_scale.py` (C9 item 6; TESTS-03; MAP-151; LOOKUPS-EXPLORER-126)

### 7.1 Interface
```
python3 tests/test_scale.py [--stages LIST|all] [--genes 62713] [--zero-read-tokens 200] [--low-read-tokens 200]
        [--seed 0] [--workdir W] [--memory-gb GB] [--xref-parts LIST] [--line-dd] [--dossier] [--lookups]
        [--timeout-min 360] [--keep]
TEST = {"package": "harness", "kind": "pipeline", "required": "integration"}
```

### 7.2 Algorithm
1. Data: the generator with `--extra-tokens E --zero-read-tokens Z --low-read-tokens W`, `E = genes - G_base - Z - W`
   (`G_base` from the default truth's `generator.n_tokens`), run through `run_streamed`; block
   `test_scale::generator` checks its peak against `gen_need` (4.4).
2. Stages in `active_stages()` order; a requested stage's inputs that are not requested are run first, unmeasured.
   Each measured stage runs alone: `python -m tahoemap <stage> --data D --out O BASE_OPTIONS --memory-gb M
   --workers 1` with env `TAHOEMAP_TEST_CHUNKS=min` (build in one process with one worker: core 11.9); reference uses
   the fixture cache offline (request `reference--2`); xref gets `--xref-parts LIST` when given (request
   `validate-genotype--5`).
3. Before the run: `need = common.mem_need(stage, common.dims_of(O), opts)`; `None` (legacy module) -> status LEGACY
   "need() missing" (FAIL in integration mode). During the run: peak RSS (1.2); temporaries by polling each
   `tmp_bytes` key's glob every 0.1 s.
4. After the run: the bytes of the files matching each `disk_bytes` key (globs); files the stage wrote (in its stage
   folders, mtime >= start) matched by no key -> FAIL "outputs not covered by need(): <list>".
5. Checks (block `test_scale::<stage>`):
   - memory: `peak <= 1.10 x need.mem_gb + 0.10` and `need.mem_gb <= 3 x peak + 0.5` (GB);
   - disk: total within 10 % + 1 MB of `sum(disk_bytes)`; each key of at least 100 MB within the same rule; keys in
     `disk_bound` (CS2): measured <= bound;
   - temporaries: each key's largest size <= 1.10 x entry + 1 MB; the lower bound (>= 0.90 x entry - 1 MB) only for
     entries of at least 100 MB (polling may miss short-lived small files);
   - time: minutes printed; over `--timeout-min` -> FAIL with the minutes (HARNESS-DOCS-N08).
   - D5 (block `test_scale::d5_tokens`, after the last stage): every token of the truth's `added_tokens` is a row or
     column of every per-token unit of the converted stages (`test_contract.schema_complete` on the OUT), and the
     zero-read ones carry `no_reads_in_source` (`flags.read_mask`) once core has landed (TESTS-02; C1.12).
6. Report: per stage the measured peak, `mem_gb`, the holds, output and temporary bytes against need, minutes; and
   `need(REAL_DIMS)` (mem_gb, disk GB, largest temporary GB) per stage, written to `<W>/scale/need_real.json` (read
   by integration for `docs/real-size.md`). xref with `genotype`: each part's `phase_minutes` from `xref/info.json`
   and the extrapolated minutes of 60-validate 8.3 step 7. `--dossier` / `--lookups`: seconds and peak of each
   command for the planted entities against 70-surfaces bounds (dossier < 10 s, look-ups < 15 s, peak < 0.7 GB).

### 7.3 Size here
One real-width OUT to comparisons is about 25 GB (13.3); with the surfaces about 30 GB. Precheck: free disk >= 35 GB,
else SKIP (FAIL in integration mode).

---------------------------------------------------------------------------------------------------------------------

## 8. harness: `tests/run_tests.py`, the retire runner and the legacy blocks (C6.2, C8.5, C8.6)

### 8.1 Command line
```
python3 tests/run_tests.py [--workdir W] [--seed 0 | --seeds 0,1,2] [--regen] [--reuse] [--integration]
        [--only PATTERN] [--list-blocks [--write]] [--list-tests] [--variant N|K] [--json PATH]
```
- `--workdir` default `$TAHOE_TEST_DIR` else `_helpers.default_workdir()` = `<tempdir>/tahoemap_test_<first 8 hex of
  sha1(normcase(realpath(repo root)))>` (one folder per worktree, so the two builders of a round never share one;
  FEASIBILITY-4; Windows-safe; e1e107c `/tmp/tahoemap_test`). Every pipeline run passes `--memory-gb` from
  `TAHOEMAP_TEST_MEMORY_GB` (default 6), and real-width runs hold `_helpers.heavy_lock` (1.2).
- `--integration` or env `TAHOEMAP_INTEGRATION=1`: integration mode (C8.6).
- `--regen`: regenerate the data even when the cache key matches. `--reuse`: keep the OUT of the previous run when
  `<W>/out_seed<S>.key` (data key, options, `git rev-parse HEAD`, sha1 of `git diff`) matches; else a fresh run.
- `--only PATTERN`: blocks and discovered checks whose id matches the glob; also runs `required = "integration"`
  tests when named.
- `--list-blocks`: prints every legacy block id with file, e1e107c lines, owner and aliases; `--write` rewrites
  `tests/retire/blocks.tsv` (8.4). `--list-tests`: the discovered tests with their TEST dicts.
- `--variant N|K` (TESTS-29): the pipeline runs on the variant data (`relabel_synthetic`), and every block runs with
  `ctx.planted()` mapping; integration requires the same status per block as on the base data.

### 8.2 Steps of one run
1. Data: `ensure_data(seed, gen_args)`; the cache key is sha1 over the bytes of `make_synthetic_tahoe.py`,
   `tahoe_meta_snapshot.py`, every `tests/synth_plants/*.py` (sorted) and the generator arguments, plus the seed
   (e1e107c hashed only the generator and the snapshot); `--regen` forces it. The reference cache copy
   `<W>/reference_cache_seed<S>` is refreshed from `tests/fixtures/reference_cache` each run.
2. OUT: `remove_tree` then `python -m tahoemap run --data D --out <W>/out_seed<S> BASE_OPTIONS`, plus `--truth
   <D>/ground_truth.json` only while `tahoemap.validate` is legacy (`not common.is_converted("validate")`;
   TESTS-17; validate keeps `--truth` as a no-effect option until then, 60-validate). Output streamed to
   `<W>/logs/pipeline_seed<S>.log` (outside OUT, so compare_outputs never sees it; TESTS-21). A failing run is the
   block `run_tests::pipeline` FAIL and the blocks that read OUT are SKIP "pipeline failed" (FAIL in integration mode).
3. Legacy pipeline-check blocks (8.3) through the retire runner (8.5).
4. `LEGACY_SCRIPTS` (8.6) through the retire runner.
5. Discovered tests: every `tests/test_*.py` with a module-level `TEST` dict (C6.2), imported by file path in sorted
   order of (round of `TEST["package"]` per C7.1, file name); `required == "land"` ones always, `"integration"` ones in
   integration mode or with `--only`. `run(ctx)` returns a list of `(check_name, value)` or `Result`; the block id is
   `<file stem>::<check_name>`; values go through `to_status`. An import error or a missing `run` is FAIL
   `<stem>::import`. Unknown TEST keys or values are FAIL `<stem>::test_dict`.
6. `test_results.json` in W:
   `{"format": 2, "seed": S, "integration": bool, "commit": "<HEAD>", "dirty": bool, "landed": [packages],
   "counts": {STATUS: n}, "seconds": s, "results": [Result as dict, ...]}`; console summary
   `<n> PASS, <n> FAIL, <n> SKIP, <n> WARN, <n> LEGACY, <n> RETIRED, <n> RETIRED_PENDING (details: <path>)`.
7. Exit code: 1 when any FAIL; in integration mode also when any SKIP with `required != "none"`, any LEGACY or any
   RETIRED_PENDING; else 0 (TESTS-18). `--seeds` runs each seed in turn (own data and OUT) and exits 1 if any seed
   does.

### 8.3 Legacy shared test files: round-1 conversion into blocks (C7.3 "Round-1 conversion")
What each block asserts is unchanged; only its id, its status mapping and its entity lookups (through `Planted`, same
entities) change. Every cross-file import moves into the block that uses it (TESTS-237). Docstrings are rewritten
numbers-only: each block's docstring states its inputs, the quantity, the bound (TESTS-04, -28, -110, -189).

| File | Block = | Block name | Aliases |
|---|---|---|---|
| `checks.py` | each `check(stage, text, fn)` call of `run_all`, `wave2_checks`, `package_checks`, `fix_back_checks` | the e1e107c `text` exactly (a repeated text gets ` #2`, ` #3`) | `<stage>: <text>` as printed at e1e107c |
| `test_fix_back.py` | each `UNIT` entry and each inner function of `output_checks` | the function name (`f1`, `f2`, `map_page`, `report`, `direction_notes`, `tahoe_fallback`, `baseline_absent`, `per_line_rise`, ...) | the printed label ("F1 ...") |
| `test_surfaces.py` | each check function (its results are the block's lines; block status = the worst of FAIL, SKIP, WARN, PASS) | the function name (`map_line_checks`, `map_panel_checks`, `map_explorer_order_checks`, `map_direction_checks`, ...) | every printed label |
| `test_explorer.py`, `test_explorer_browser.py`, `test_export.py`, `test_windows.py` | each case function | the function name | printed labels |
| `test_direction.py` (comparisons-owned; run through its `check(out)` by `checks.package_checks`) | each case of its result list | the case name | - |

Status mapping in these files: every `"warn"` return becomes `("skip", reason)` where the reason is a missing tool or
input (Playwright, browser, map page, explorer base, older output: TESTS-40, -131, -174, -186, -204, -205), else stays
`"warn"` (and is FAIL unless listed in NON_REQUIRED_WARN); `return True, "... cannot be read on this system"` becomes
SKIP (TESTS-172); fallbacks to fixed identities become `KeyError` (TESTS-48, -168). Specific changes:
- `checks.py`: `col` and `wt` (symbols and `cell_name` lookups) built through `ctx.planted()`; `_planted_null` reads
  the truth entry or raises; the review imports of fix-back blocks move into those blocks (REVIEW-DATA-DOCS-379).
- `test_fix_back.py`: imports `toy_tables` from `_helpers`; case names by rule (TESTS-110).
- `test_explorer_browser.py`: `ANN_FIXTURE` records are labelled "made-up fixture text" in a comment and in their
  `function` fields, the records hold neutral placeholder text, and the checks assert structure only (fields shown,
  order, links), not content (TESTS-176); case labels by rule (TESTS-189); browser through `_helpers.browser()`.
- `test_export.py`: new block `duplicate` copied from `test_review.py:746-817` (hard links of `tensor/*.npy` by
  `st_ino`, `duplicated_from.json`, `--repo` clone, the refusals) without review wording (TESTS-222); the review copy
  checks stay as block `review_copy` (retired by explorer-data with `-`, D3); `publish.ps1` checks are
  `platform="windows"` (TESTS-205).
- `test_windows.py`: section 9.
- `pipeline_with_fixtures.py`: `from tahoemap.common import STAGES` (an ImportError propagates; TESTS-22); `fresh_cache`
  uses `remove_tree` (TESTS-23); `--truth` as in 8.2 step 2.
- `tests/__init__.py`: unchanged content apart from a docstring naming `_helpers`.

### 8.4 `tests/retire/blocks.tsv` (HD-C1, HD-C6)
Tab-separated, header `block_id	file	e1e107c_lines	owner	aliases	required	platform`; one row per legacy block;
`aliases` joined by ` | `; `owner` = the package whose stage the block tests (build, effects, tensor -> core; tables;
embed, relations, graph -> space; direction -> comparisons; reference; validate -> validate-genotype; vault; map;
query -> lookups; explorer, export -> explorer-data; the explorer page (`test_explorer_browser`) -> explorer-app; pipeline and test machinery -> harness); `required` = land.
Written by `run_tests.py --list-blocks --write` in round 1 and kept equal to the code
(`test_harness::blocks_inventory`). Owners write retire entries against these ids.

### 8.5 Retire runner (C8.6)
1. Entries: every line of every `tests/retire/*.txt` (tab-separated `block id`, `replacement`, `until`, `reasons`;
   `#` comments and blank lines skipped). Malformed lines are FAIL `harness::retire_entries`.
2. Matching: an entry's id matches a block when it equals the block id or an alias, or is a prefix of exactly one
   block id or alias with at least 20 characters after `::`. Zero matches or several matches: FAIL
   `harness::retire_entries` naming the entry and its file.
3. An entry whose `until` package has landed (`schema.landed_packages()`) is ignored (the block runs).
4. A retired block is not run. Status: RETIRED when `replacement` is `-` (allowed only when `reasons` names D3, a
   direction item or a deleted feature; else FAIL) or names a check that PASSed in this run; FAIL when the replacement
   ran and did not PASS; RETIRED_PENDING when the replacement's test file does not exist yet.
5. A legacy file deleted by its owner (for example `test_direction.py` in round 5): every block of it in blocks.tsv
   must have a retire entry, else FAIL `harness::orphan_blocks`.
6. A discovered check named as a replacement that did not run in this run (file exists, check absent) is FAIL.

### 8.6 `LEGACY_SCRIPTS` (scripts without a TEST dict, run as one block each until their owner converts them)
| Script | Owner | How | Block statuses |
|---|---|---|---|
| `tests/test_mechanisms.py` | xref | subprocess | parsed `[PASS]`/`[FAIL]`/`[SKIP]`/`[WARN]` lines become sub-results; exit code != 0 with no FAIL line is FAIL (TESTS-87) |
| `tests/test_tables_rules.py` | tables | subprocess | as above |
| `tests/test_relations_rules.py` | space | subprocess | as above |
| `tests/test_validate_rules.py` | validate-genotype | subprocess | as above |
| `tests/test_port.py` | core | subprocess | SKIP "old method files not available: <message>" when it exits with the e1e107c "cannot read ... from git" message (TESTS-26); deleted by core in round 2 |
| `tests/test_export.py --out OUT` | harness (blocks owned per 8.4) | import, case functions as blocks | per block |
| `tests/test_windows.py` | harness | import, case functions as blocks | per block |
`tests/test_review.py` is not run (it never ran in run_tests; its API client is not installed here: 99 of 269 FAIL;
surfaces-base deletes it in round 2; contract's `tahoe test` runs `run_tests.py` only, CORE-141). A script listed
here that gains a TEST dict is run by discovery instead (8.2 step 5).

---------------------------------------------------------------------------------------------------------------------

## 9. harness: Windows tests (`tests/test_windows.py`; TESTS-208..-217, -229; REVIEW-DATA-DOCS-329, -379)

### 9.1 Two modes
- Simulated (POSIX): as at e1e107c, `windows()` patches `os.name` (TESTS-212). Every case runs.
- Real OS (`os.name == "nt"`): every case runs on the real system (the e1e107c `main` returned 0 without running
  anything: TESTS-213); simulation-only steps are SKIP "simulation only"; real-only steps are `platform="windows"`
  sub-checks: an open `np.memmap` blocks `os.replace` and `common.close_memmap` releases it; `common.replace_file`
  retries a file held open by another process (a child Python holding it for 2 s); a path of 250 characters under
  the work folder is written and removed; a junction (`mklink /J`) inside OUT is detected by `common.is_link`;
  `remove_tree` removes read-only files; paths compared after normcase/realpath with `/` and `\` mixed.
- No CI workflow file is added (HARNESS-DOCS-N03): the Windows runner is the user's PC (section 14 step 3).

### 9.2 Cases after round 1 (48 checks at e1e107c)
| Case | e1e107c checks | Round 1 |
|---|---|---|
| `files` | 5 | kept; FileInUse text asserts `dst` and "Excel" without "review run" once contract's `in_use_text` lands (core 11.9, CORE-11); until then the e1e107c text |
| `stream_build` | 4 | kept (core keeps `getattr(args, name, default)`) |
| `pipeline_lock` | 3 | kept + a pipeline command refused while `OUT/.pipeline.lock` is held by a live process (from test_review `windows_file_locks`, TESTS-229) |
| `git`, `links`, `signals`, `query`, `second_wave`, `https`, `explorer` | 5, 4, 3, 2, 4, 3, 7 | kept (TESTS-217); `https` keeps the truststore checks of `common.https_context` only |
| `keys`, `review_bits` | 4, 3 | deleted with the import of `tahoemap.review` and every key-shaped string (TESTS-208, -209, -210; REVIEW-DATA-DOCS-379) |
| `docs` | 1 | kept until docs lands; docs retires it with `test_docs::windows_commands` (TESTS-216) |
| `launcher_stop` (new) | - | `tahoe stop` (bash) or `python -m tahoemap stop` ends a running pipeline started in the background and removes `.job.pid` (from test_review `stop_foreground`, TESTS-229); POSIX bash only, else SKIP "bash not available" |
Expected round-1 count: 41 kept checks + at least 2 new, 0 FAIL, on POSIX and on Windows.

### 9.3 `docs/testing.md` (harness)
Sections: the test commands and their times (from `test_results.json`); statuses (C8.6, 1.1); integration mode; retire
files (format, matching, statuses); discovery (TEST dict); the variants and inert modes (tables of C5.7 and C4.6);
the scale rule (C9 item 6); the shared-machine rules (1.2, 8.1: one work folder per worktree, the heavy lock, the
memory budget `TAHOEMAP_TEST_MEMORY_GB`; FEASIBILITY-4); the Windows lesson moved from `docs/review.md:517-557` (REVIEW-DATA-DOCS-329): Windows
and macOS keep a file open while it is mapped or read by another program; close memory maps (`common.close_memmap`)
before `os.replace` or delete, including inside flush loops; `common.replace_file` / `remove_file` retry and then name
the holder; hard links (`duplicate`, variants) are never written to; paths compared with normcase/realpath, both
separators accepted. No interpretation words; no model names.

---------------------------------------------------------------------------------------------------------------------

## 10. harness: `tests/test_harness.py` and the other harness files

### 10.1 `tests/test_harness.py` (HD-C1; `TEST = {"package": "harness", "kind": "unit", "required": "land"}`)
| Check | What it asserts |
|---|---|
| `compare_controls` | the 16 controls of 2.7 give their required statuses |
| `p99_exact` | 2.3 on 10 random float64, float32, float16 arrays (with NaN, inf, zeros) equals `np.percentile(..., method="inverted_cdf")` of the finite abs values |
| `relabel_maps` | each variant on a 2-plate toy data set (generator `--plates 2 --lines 10 --cells 5 --genes 200`): maps one-to-one; no R/N label starts with "DMSO"; N labels absent from the cache; P keeps G and the marker entries; S file and row-group counts; X cache files hold headers only |
| `status_mapping` | the table of 1.1 on every listed return form |
| `retire_entries` | parsing, prefix matching (unique, >= 20 characters), the `until` rule, the five statuses of 8.5 on toy entries |
| `blocks_inventory` | blocks.tsv equals the block ids found in the legacy files |
| `warn_list` | 1.1 |
| `generator_unchanged` | 4.1 (SKIP when e1e107c is absent) |
| `plants_isolated` | loading a toy plug-in with its own stream changes no byte of the base files except the cells it edits |
| `truth_identities` | every planted identity of the truth resolves through `Planted` on the base and on variants K and P |
| `compare_memory` | 2.6 bounds on the seed-0 OUT compared with itself |
| `remove_tree_guard` | `remove_tree` refuses a path outside the work folder; removes read-only files |
| `source_text_not_copied` | TESTS-14: no file of OUT (any kind, decoded containers included) holds any of the 94 'gpt-notes-approval' texts of `tahoe_meta_snapshot.DRUG_ROWS` or the column name, except `reference/sources.json` in its reason entry; no module under `tahoemap/` names the column outside the one exclusion constant (AST string scan) |
| `truth_numbers_only` | 4.3 (`required` integration) |
| `orphan_helpers` | REVIEW-DATA-DOCS-27: every public function of `tahoemap/common.py` and `tahoemap/tlib.py` has a caller in `tahoemap/`, `tests/` or `tools/`, or is listed in C3.1 or a `DEPRECATED` dict (`required` integration) |
| `rules_tests_present` | TESTS-236: every landed package that C3.7 / its spec names a rules test for has that file with a TEST dict (`required` integration) |

### 10.2 `tools/cut_reference_fixture.py` and `tests/fixtures/reference_cache/README.md` (TESTS-233; reference--2)
- `python3 tools/cut_reference_fixture.py --gtf <Ensembl 112 GTF.gz> --chembl-cache <dir> --out <dir>`: writes the
  GTF fixture (the 5 header lines and every gene, transcript and CDS record of the 295 panel genes of the synthetic
  data, in source order, gzip level 9, mtime 0) and `chembl_drugs.json` (the records of the 94 synthetic drug labels
  from a ChEMBL release cache, keys sorted; `release` and `fetched` copied from the cache). It downloads nothing.
- The README states: source files and release (Ensembl 112 GTF; ChEMBL_37, fetched 2026-11-10T02:15:18Z), the exact
  command, the counts (5 header lines, 295 genes, 94 drugs) and that the earlier cut was made by `make_fixture2.py`,
  a script not in the repository. The fixture bytes are unchanged; `test_harness` checks the counts.

### 10.3 `tests/retire/README.md`, `tests/retire/harness.txt`, `tahoemap/schema_parts/harness.py`
- README: the C8.6 format, the matching rule of 8.5, the replacement rules, an example line.
- `harness.txt`: no entry in round 1 (harness changes no assertion). Later rounds: none expected.
- `schema_parts/harness.py`: `PACKAGE = "harness"`; no FileSpec, option, parameter or flag (harness writes nothing in
  OUT).

### 10.4 Interplay with `tests/test_contract.py` (contract-owned)
- run_tests discovers it by its TEST dict (C6.2) like any test; harness does not run it by name. Its output part runs on
  the run_tests OUT of the same run (`ctx.out`).
- test_invariance variant X calls `test_contract.schema_complete(out)` for the stages after comparisons (5.2 step 4);
  test_scale's `d5_tokens` calls it on the real-width OUT (7.2).
- test_docs and the harness's own scans import the model-name pattern list and `common.BANNED_WORDS` from the contract;
  they keep no copy of either list.
- The land check order (C8.5): `test_contract --static`, then `run_tests --seed 0` (which includes test_contract's
  output checks, test_harness, and from round 4 test_docs), then the landing package's own tests, then line length and
  model names.
- The deletion check of C1.10 (a folder holding only `__pycache__` is absent) is the rule used by the runner when a
  legacy test file is deleted (8.5 step 5) and by `test_docs::no_deleted_names` for deleted docs.

### 10.5 Memory, disk and Windows hazards of the harness tools
| Tool | Memory | Disk | Windows hazards handled |
|---|---|---|---|
| generator | fixture width under 0.4 GB; real width `gen_need` about 1.1 GB (4.4) | fixture 326 MB; real width about 0.4-0.6 GB (base reads plus 10 % extra reads; measured by test_scale) | writes `*.tmp` then `os.replace`; no memory map |
| relabel_synthetic | one row group of 1,000 cells plus the metadata tables: under 0.2 GB at real width | one data folder per variant (rewritten files), linked otherwise | `link_tree` falls back to copies (error 17); hard-linked files never written |
| compare_outputs | 2.6 | report JSON only | every memory map closed before return; text read with `newline=""`, `\r\n` normalised to `\n` before comparison |
| run_tests | the pipeline's need plus under 1 GB for the checks | about 1 GB at fixture width (data, OUT, explorer test work) | `remove_tree` retries locked files; work folder under the system temp folder |
| test_invariance, test_inert | as run_tests, one variant at a time | 5.3, 6 | as above; process trees killed with `taskkill /T` on timeout |
| test_scale | the measured stage only (one process per stage) | 7.3 | peak memory from psutil `peak_wset` on Windows |
| test_upgrade | as run_tests | four OUTs at fixture width, about 1.2 GB | OLD hard links never written (13.2 step 6) |

---------------------------------------------------------------------------------------------------------------------

## 11. Package docs (round 4)

### 11.1 Files and their content
Every docs-owned file holds definitions and numbers only (A5): no word of `common.BANNED_WORDS`, no arrow or warning
character (`→ ← ↑ ↓ ⚠`), no model name, no result of a real-data run stated as a fact, no deleted module or command.
Entity names appear only in code examples, as the placeholders `SYMBOL`, `DRUG`, `LINE`, `PLATE`.

| File | Sections (in order) | Text sources |
|---|---|---|
| `README.md` | 1 What the suite computes (one paragraph: from counts and the design, every token, flags mark and never select, cross-references after the numbers); 2 Outputs (`gen:outputs`); 3 Stages (`gen:stages`); 4 Install and first run (links to quick-start); 5 Lists ("k of N" rule, C3.1.9); 6 Flags (rule A3; link `docs/flags.md`, `gen:flags-index`); 7 Cross-references and suite lists (pointer paragraph of request `xref--3`); 8 Tests (`tahoe test` = `tests/run_tests.py`; link `docs/testing.md`); 9 Sizes (`gen:sizes`, link `docs/real-size.md`); 10 Cite (`gen:citation`); 11 Repository layout (one row per module and doc file; `test_docs::layout_complete`) | brief 1-3, C1, C2, area specs; REVIEW-DATA-DOCS-346..-369 |
| `docs/DESIGN.md` | 1 Rules A1-A6 and decisions D1-D5, each with its test (C1); 2 Contract modules (C3 summary: common, flags, schema, keys, xref_registry, cli); 3 Stage order and reads (`gen:stages`); 4 Schema, roles and FileSpecs (C5.1-5.5; link `docs/files.md`); 5 Keys and ties (C3.3); 6 Flags (C4; link `docs/flags.md`); 7 The xref layer (50-reference-xref 9 pointer); 8 Surfaces (link `docs/surfaces.md`); 9 What was removed and why (D3: the review layer, vault_seed; direction replaced by comparisons; the compiled lists off by default: names and rules only) | C1-C7; REVIEW-DATA-DOCS-179, -182, -206, -215; DIRECTION-143 |
| `docs/method.md` | the analysis description of section 12 (12.1 order), the generated parameter tables (`gen:params <stage>`), the analysis inventory (12.2), "What is and what is not controlled" (12.3), provenance (12.4) | core 9, tables 8, space 7, comparisons 7, reference-xref 9, validate 7, surfaces 7 |
| `docs/quick-start.md` | 1 Install (Windows PowerShell and POSIX; `pip install -r requirements.txt`; tests: `pip install -r tests/requirements-test.txt`); 2 Test first (`tahoe test` / `python tests\run_tests.py`; what the summary line means; time from `docs/real-size.md`); 3 Download (`tahoe download`, include list from `python -m tahoemap sources --list`; source size); 4 Run and status (`run`, `status`, the preflight; `--memory-gb`, `--to`, `--skip`, `--redo`); 5 Options that change results (`gen:options`); 6 Windows commands (`gen:windows-commands`); 7 Update (`tahoe update` prints the branch and incoming commits; the PC pulls only after the integration delivery says PASS; section 14); 8 Export and publish (data volumes; repositories; `duplicate` as a generic copy command: REVIEW-DATA-DOCS-178, -314, -328); 9 Resources (`gen:sizes`) | C2.6-2.8; 14 here; REVIEW-DATA-DOCS-309..-315 |
| `docs/DESIGN-physics.md` | generated, not copied (OBJECTIVITY-9; block `gen:physics`): title "# The gene map's physics view"; the physics tabs of the map page from 70-surfaces 4.3: the tab list, the forces with their formulas (e1e107c AN-25) and parameters (`alphaMin`, the spring and repulsion constants, from the map `PARAMS` by value), the sign switch rule (edges with cos < 0 drawn as springs or as repulsion); no text of `DESIGN-review-and-physics.md` is copied | 70-surfaces 4.3; REVIEW-DATA-DOCS-161 |
| `docs/surfaces.md` | 70-surfaces section 7 (items 1-6) verbatim, with links to `docs/explorer.md` | 70-surfaces 7 |
| `docs/files.md` | generated only: `schema.readme(stage)` (C5.8) of every stage of `common.STAGES` in order, the contract part's files first; legacy stages: "legacy (e1e107c files; no FileSpec yet)" | `schema.load()` |

Deleted: `docs/review.md` (REVIEW-DATA-DOCS-316..-329; its Windows lesson moves to `docs/testing.md`, harness) and
`docs/DESIGN-review-and-physics.md` (REVIEW-DATA-DOCS-161..-178; Part 1 moves to `DESIGN-physics.md`).
`docs/direction.md` is deleted by comparisons (round 5); every docs-owned link to it points to `docs/comparisons.md`
from round 4 (the link is allowed to dangle until comparisons lands: `links_resolve` accepts targets listed in the
owned-file lists of unlanded packages).

### 11.2 Generated blocks (HD-C7)
A generated block is `<!-- gen:NAME[ ARG] -->` ... `<!-- /gen:NAME -->` in a docs-owned file; its content is what
`tests/test_docs.py` produces for NAME from the merged sources at that commit:

| NAME | Content | Source |
|---|---|---|
| `stages` | numbered list: stage, folder, what it reads (`STAGE_READS`), status line "converted (package P, contract 2.0.0)" or "e1e107c behaviour until package P lands" | `common.STAGES`, `common.STAGE_READS`, `schema.landed_packages()`, `STAGE_PACKAGE` (below) |
| `outputs` | `\| folder \| stage \| files \| definition \|` per stage folder | FileSpecs (`docs/files.md` for every column) |
| `options` | `\| option \| default \| changes results of \| recorded by \| help \|` | `cli.make_parser()`, Option records |
| `params <stage>` | `\| name \| value \| unit \| definition \|` | Param records of the stage, value by import |
| `flags-index` | per flag-owning package: link to `docs/flags/<package>.md` and the number of flag ids | `flags.registry()` |
| `citation` | the citation text | `common.CITATION` |
| `sizes` | `\| stage \| memory GB \| disk GB \| largest temporary GB \| minutes \| source \|` at REAL_DIMS, default options | `docs/real-size.md` when its line `status: measured` exists, else `common.mem_need(stage, REAL_DIMS, defaults)` with source "need() estimate"; legacy stage: "not estimated (legacy module)" |
| `windows-commands` | one PowerShell line per stage and per command: `C:\tahoe\.venv\Scripts\python.exe -m tahoemap <cmd> --out C:\tahoe\out` | `common.STAGES`, cli commands |
| `test-commands` | each discovered test file with its TEST dict | `tests/test_*.py` |
| `physics` | the content of `docs/DESIGN-physics.md` (11.1) | 70-surfaces 4.3 page rules, `schema.param` of the map's physics PARAMS |

`STAGE_PACKAGE = {"build": "core", "effects": "core", "tensor": "core", "tables": "tables", "embed": "space",
"relations": "space", "graph": "space", "comparisons": "comparisons", "reference": "reference", "xref": "xref",
"validate": "validate-genotype", "vault": "vault", "map": "map", "explorer": "explorer-data"}` (C7.3; the explorer
page files are explorer-app's).
`python3 tests/test_docs.py --regenerate` rewrites every block in place (UTF-8, `\n` line ends, lines <= 120).
Because packages that land after docs change these sources, the land step and the amendment step run
`--regenerate` after each land and commit the result with it (HD-C7); `test_docs::generated_current` (land) fails
when a block differs from its regeneration.

### 11.3 `tests/test_docs.py` (`TEST = {"package": "docs", "kind": "unit", "required": "land"}`)
| Check | What it asserts |
|---|---|
| `no_banned_words` | docs-owned files: no match of `common.BANNED_WORDS` (word-boundary, case-insensitive; the list as revised by OBJECTIVITY-7: `presum\w*`, `wild[- ]type`, `knock-?out`, `raised by`, `lowered by` included, contract 3.1.1) outside identifier spans (contract 1.6, RX-C3), no `→ ← ↑ ↓ ⚠`; integration mode: every `docs/*.md` and `README.md` |
| `physics_generated` | `docs/DESIGN-physics.md` equals its `gen:physics` regeneration; it names no deleted map feature (no match of `direction`, `arrow`, `grade`, `alert`, `annotation`, case-insensitive); no number followed by `%` outside a formula line (a line inside a code block or starting with `$`) (OBJECTIVITY-9) |
| `no_model_names` | the contract's model-name patterns (`test_contract.no_model_names` list); the one allowed text is the quoted dataset column name 'gpt-notes-approval' |
| `no_deleted_names` | docs-owned files name none of `tahoemap/review`, `vault_seed`, `tahoe review`, `test_review`, `docs/review.md`, `DESIGN-review-and-physics`, "literature review", and, once explorer-data has landed, `direction.py` / `direction_view.py` |
| `links_resolve` | every relative link and anchor of docs-owned files resolves (11.1 exception for unlanded owners' files) |
| `commands_exist` | every `python -m tahoemap <cmd>`, `tahoe <cmd>` and `--option` in docs-owned code blocks exists in `cli.make_parser()` / the launcher's command list |
| `generated_current` | 11.2 |
| `windows_commands` | replaces `test_windows::docs`: quick-start holds a PowerShell line for every stage and for `test`, `status`, `update`, `export`, using `C:\tahoe\.venv\Scripts\python.exe`; the MinGit `git.exe` note; `--pages-max-mb` with its unit (MiB) (TESTS-216) |
| `layout_complete` | README's layout table lists every `tahoemap/*.py` module, `tahoemap/schema_parts/`, `tahoemap/explorer_app/`, `tests/`, `tools/` and every `docs/*.md`, and nothing deleted |
| `analysis_inventory` | method.md's inventory (12.2) has a row per stage of `common.STAGES`, plus surfaces and look-ups; every output named for a converted stage matches a FileSpec; every Param of `schema_parts/core.py` with stage build, effects or tensor is named in method.md (COMPLETENESS-5) |
| `no_run_results` | no sentence of a docs-owned file holds both a number followed by `%`, `times`, `fold` or `x` and a gene symbol, drug label or line name of `tests/tahoe_meta_snapshot.py` (DIRECTION-150 kind of statement) |
| `examples_placeholders` | entity names in docs-owned code blocks are the placeholders of 11.1 |

### 11.4 Requests to docs from other packages and how they are applied
Docs lands in round 4 and writes the text of every stage from the specs then; each stage section carries its
generated status line, so the text of a stage that lands later describes the converted stage and says it is not yet
in force. The requests below are then checks in the amendment step after their round (the text is compared with the
landed delivery and corrected where the delivery deviates):

| Request | From (round) | Places |
|---|---|---|
| `comparisons--2` | comparisons (5) | README stage and package rows; DESIGN comparisons section; method.md comparisons part; quick-start stage list (REVIEW-DATA-DOCS-199, -200, -201, -203, -296, -301, -303, -308, -353, -370) |
| `xref--3` | xref (5) | README cross-reference paragraph and data-file rows; DESIGN xref section (REVIEW-DATA-DOCS-181, -205, -359, -371) |
| `validate-genotype--3` | validate-genotype (6) | DESIGN, method, quick-start, README validation texts; link `docs/validation.md` (REVIEW-DATA-DOCS-188, -204, -207, -208, -211, -287, -298, -299, -313, -354, -362, -367) |
| core 9, tables 8, space 7, surfaces 7 | spec input | method.md and README paragraphs named by their REVIEW-DATA-DOCS dispositions |

### 11.5 Retire entries and Windows
- `tests/retire/docs.txt`: `test_windows::docs	test_docs::windows_commands	-	TESTS-216`.
- Windows hazards: test_docs reads files as UTF-8 with `newline=""` and normalises `\r\n` before comparing generated
  blocks; `--regenerate` writes `\n` (the repository's `.gitattributes` keeps `*.md text eol=lf`, contract).

---------------------------------------------------------------------------------------------------------------------

## 12. The analysis description for the docs (`docs/method.md`)
Brief 1: "Also describe all that can be considered as analysis done within the suite."

### 12.1 Structure of method.md
1. **Scope.** "Analysis" here is every computation that turns counts and the design into a number the suite writes.
   Every rule applies to every token, drug-dose, line, well and plate the same way; no name, annotation or flag
   enters a number (A1, A3); cross-references enter after the numbers (A2).
2. **Per stage**, in `common.STAGES` order, the paragraphs of the stage's spec, verbatim except for links:
   build, effects, tensor (10-core 9); tables (20-tables 8); embed, relations, graph (30-space 7 items 1-15);
   comparisons (40-comparisons 7); reference, xref (50-reference-xref 9); validate and the genotype part
   (60-validate-genotype 7); surfaces and look-ups (70-surfaces 7). Each stage part opens with its `gen:stages`
   status line and closes with `gen:params <stage>`.
3. **Analysis inventory** (12.2).
4. **What is and what is not controlled** (12.3).
5. **Source tables not read** (brief 3.5): the pseudobulk DE tables and the per-cell metadata, from
   `build_info.json["source_tables_not_read"]`; `--with-tahoe-de` copies the DE table verbatim into
   `xref/effects/tahoe_pseudobulk_de/`; the drug metadata column 'gpt-notes-approval' is never read or copied.
6. **Provenance** (12.4).

### 12.2 Analysis inventory (the table method.md carries; one row per analysis, numbers and definitions only)
| Stage | Analysis | Inputs | Output units | Full text |
|---|---|---|---|---|
| build | per (well, line) token counts summed over cells; well position by the barcode majority rule or `--layout` | source cells, design | `atlas/` profile counts, sample map | 10-core 9 Build |
| effects | log CPM with pseudo counts; plate baseline (median over non-vehicle wells); composition shift; well effect W1; position correction W2; z with median / 1.4826 MAD; plate-dose factors; drug-dose lfc, z, one-sided p, BH q, calls; relative abundance; per-line slope; twins (W1, `_raw`, unscaled, `_uncorrected`) | build outputs, vehicle rule (D4) | `atlas/effects/*` | 10-core 9 |
| effects | replicate agreement (`replicate_r`, `replicate_n_genes`, `replicate_n_pairs`); well context (`umi_per_cell`, `genes_per_cell`, `cells_log2_vs_plate`, `umi_per_cell_log2_vs_plate`, `genes_per_cell_log2_vs_plate`, plate-row medians `row_*_log2` with `n_row_peers`, `cells_log2_minus_row`) and the drug-dose context means and maxima; `DD_poseff`; the well position check (`slot_purity`, `slot_top_tied`, `well_position_check.csv`); uncorrected abundance z (`zA_uncorrected`, `DD_Az_uncorrected`) (COMPLETENESS-5, OBJECTIVITY-11) | build outputs, effects values | `atlas/effects/drugdoses.parquet`, `wells.parquet`, `DD_poseff.npy`, `atlas/well_position_check.csv` | 10-core 9 (Replicate agreement, Well context, Position check, Uncorrected abundance z) |
| effects | label-free keys and tie groups of every entity: tokens by reads_total descending, then a 128-bit data digest; identical data form a tie group (C3.3) | counts | `atlas/effects/keys/*` | 10-core 9 Keys, C3.3 |
| tensor | per (token, well, line) R and R_W0; per (token, dd, line) means and z; expression-level flags | effects | `tensor/*` | 10-core 9 Tensor |
| tables | per-entity tables; calls and counts; per-line cut calibration; vehicle-referenced lfc; "k of N" lists; line selectivity and abundance; neighbouring wells; dose and plate tables; signatures | effects, tensor | `tables/*` | 20-tables 8 |
| embed | fit set; standardising; broad components; block Krylov SVD; half spaces; drug-dose similarity | tensor, effects, tables cut | `embed/*` | 30-space 7 items 1-7 |
| relations | gene relations by cosine with FDR curves and the half rule; lines shared by a pair | embed | `relations/*` | 30-space 7 items 8-9 |
| graph | gene graph and modules; maps; module values | relations, embed | `graph/*` | 30-space 7 items 10-12 |
| comparisons | low-count line sets; per-line responses; global-sensitivity correction; the set test; BH families and q; random sets and control targets; level pairs; level and cells | tensor, effects, tables, relations | `comparisons/*` | 40-comparisons 7 |
| reference | one row per token and per drug from the sources; matching rules | downloads or cache | `reference/*` | 50-reference-xref 9 |
| xref | effects part (published S / G2M lists, cell-cycle share); crossref part (pair coordinates, STRING, gene sets); drug-target comparisons (D2); suite lists only with `--with-suite-lists` | numeric outputs, reference | `xref/*` | 50-reference-xref 9 |
| validate | list means per drug-dose; pairs of lists; modules against lists; lines; drug annotations | xref, graph, comparisons | `validation/*` | 60-validate-genotype 7 |
| xref genotype | metadata records joined to lines; genotype comparisons (D2) | comparisons, metadata | `xref/genotype/*` | 60-validate-genotype 7 |
| surfaces | selection and order of stored numbers; computed on display: predicted z, baseline specificity, signature score with a 1,000-set null, per-line agreement, cosine of two tokens | every stage | vault, map, explorer, look-ups, dossier | 70-surfaces 7 |
| flags | rule outcomes from finished numbers or cross-references; never select | every stage | flag columns and files | `docs/flags.md` |

### 12.3 What is and what is not controlled (numbers-only rewrite of method.md's e1e107c table)
| Quantity | Controlled by | Not controlled |
|---|---|---|
| library size | log CPM per profile | composition beyond the composition-token shift |
| plate | plate baseline, plate offset, plate-dose factor (twins without) | plate x line interaction beyond the per-line baseline |
| well position | position correction (twin W1) | positions with fewer than MIN_SLOT_WELLS donors (flag) |
| cell number of a line in a well | relative abundance (separate value) | expression values that co-vary with the well's cell number (no term for it in the model) |
| line baseline | per-line baseline and per-line z | variance of a line beyond its per-line scale |
| multiple tests | BH q per declared family, log10 form | dependence between tests (BH assumption) |
| labels | none needed: A1 relabel tests | - |
Each row's quantities are named by their Param and FileSpec names; no reading of what an uncontrolled quantity means.

### 12.4 Provenance
Commit ids only: the e1e107c method (the starting point of contract 2.0.0), the commit of each package's land (from
`plan/deliveries/*.md`), the measured sizes (`docs/real-size.md`). No branch name, no tool or vendor name
(REVIEW-DATA-DOCS-304, -364).

---------------------------------------------------------------------------------------------------------------------

## 13. Package integration (round 9) and the scale section

### 13.1 Order of work
1. Amendment step: apply every standing `plan/requests/<package>--final.md` (deprecated names, legacy units,
   retired blocks and dead legacy test files deleted by their owners' rules). `harness--final.md` (written by harness at
   its land): delete the prose keys of the truth (4.3), the `LEGACY_SCRIPTS` rows of deleted scripts, the blocks.tsv
   rows of deleted files, the NON_REQUIRED_WARN entries of deleted blocks, the `--truth` branch of 8.2 step 2.
2. `python3 tests/test_contract.py` (static and on a fresh run) with `TAHOEMAP_INTEGRATION=1`: 0 FAIL, 0 LEGACY, 0
   required SKIP, 0 `legacy:` units, every `DEPRECATED` dict empty.
3. `python3 tests/run_tests.py --integration --seeds 0,1,2`: exit 0 for each seed. A seed-specific FAIL is fixed at
   its cause by the owner of the failing check (as an amendment request), with the bound derived from the planted
   fold and the noise model, and listed in the delivery: seed, block, plant, bound, measured value (TESTS-19).
4. `run_tests.py --integration --variant N` and `--variant K`: the status of every block equals its status on the
   base data (TESTS-29).
5. `test_invariance.py --to explorer` (all ten variants including `K:options`, `--dossier --lookups`, `--unread`) and
   `test_inert.py --to explorer` (all four modes, and `blank`, `random:1`, `extreme` on the option base, 6 step 5)
   at fixture width: every block PASS.
6. `test_scale.py --stages all --xref-parts effects,crossref,genotype --dossier --lookups` at real width, then
   `--stages explorer --line-dd`: every block PASS; `need_real.json` kept.
7. Real width, as the disk allows (13.3): `test_invariance.py --to comparisons --variants P,chunks:min` and
   `test_inert.py --to comparisons --modes blank`, with `--genes 62713 --zero-read-tokens 200
   --low-read-tokens 200`, one run at a time, each variant's OUT deleted after its comparison.
8. `python3 tests/test_upgrade.py` (13.2).
9. `docs/real-size.md` (13.4), then `python3 tests/test_docs.py --regenerate` and `test_docs` PASS.
10. `plan/deliveries/integration.md`: first line `STATUS: PASS` only when steps 2-9 passed; else `STATUS: FAIL` and
   the failing steps. The user's PC pulls `finalized` only after this line reads PASS (brief 2).
`tests/retire/integration.txt` stays empty; `schema_parts/integration.py` holds `PACKAGE = "integration"`.

### 13.2 `tests/test_upgrade.py` (`TEST = {"package": "integration", "kind": "pipeline", "required": "integration"}`)
1. `e1e107c_tree` (SKIP when the commit is absent; FAIL in integration mode). The e1e107c pipeline (`python -m
   tahoemap run` with `PYTHONPATH` = the old tree, its options incl. `--truth`) on the seed-0 data writes OLD.
2. UP = `link_tree(OLD)`. `python -m tahoemap status --out UP` (new code) lists every stage of `active_stages()` as out
   of date (version or contract) or not run, none as done, lists the folders `direction/` and `review/` (if present)
   as left from an earlier version with their size, and lists per stage folder the e1e107c files no FileSpec matches
   (count, GB; for example `atlas/effects/r2_modules.npy`) (HD-C9 as adopted, contract 2.6; FEASIBILITY-7).
3. `python -m tahoemap run --data D --out UP BASE_OPTIONS`: exit 0; the plan it prints starts at build (build
   `VERSION` 4 differs from e1e107c's 3, 10-core 0.2) and holds every active stage.
4. FRESH = a new OUT, same command. `compare(FRESH, UP, "same")`: `Report.ok()`; the leftover folders are outside every
   stage folder and are listed, not compared. UP holds no file of an active stage folder that no FileSpec matches
   (cli removed them before each `run_stage` and recorded them in the stamp's `info.removed_unmatched`; contract 2.8;
   FEASIBILITY-7).
5. `--reuse-atlas`: RA = a new OUT, `run --reuse-atlas FRESH ...`: the build outputs of FRESH are adopted (build not
   run: its stamp `inputs`/console say adopted), effects and later stages run; `compare(FRESH, RA, "same")` ok. With
   `--reuse-atlas OLD` (an e1e107c build, version 3) the run does what `cli.adopt_reused` defines for another build
   version (contract CORE-107): it never adopts effects, and it does not adopt a build of another version without
   saying so.
6. Hard links: no file of OLD changed (sha256 of every OLD file before and after equal).
Time at fixture width here: about 10 min (3 pipeline runs and the e1e107c run).

### 13.3 Scale: real-size memory and disk (REAL_DIMS, default options: float32, both well tensors, suite lists off)
`need(REAL_DIMS)` figures from the area specs (the numbers each stage's `need()` must give; integration replaces
them by measured ones in `docs/real-size.md`):

| Stage | Memory GB | Final output GB | Largest temporary GB | Spec |
|---|---|---|---|---|
| build | 1.67 | 16.9 | 0 | 10-core |
| effects | 0.49 | 8.31 | 0.34 | 10-core |
| tensor | 0.60 | 105.6 (R and R_W0 33.7; per (token, dd, line) arrays 71) | 0 | 10-core |
| tables | 0.35 | 6.4 | - | 20-tables |
| embed | 1.02 | 0.25 | - | 30-space |
| relations | 0.71 | 0.62 | - | 30-space |
| graph | 0.94 | 0.60 (bound 7.1, CS2) | - | 30-space |
| comparisons | 0.76 | 9.3 | 1.405 | 40-comparisons |
| reference | 0.47 | 0.24 (+0.25 downloads in the cache) | 0.08 | 50-reference-xref |
| xref effects + crossref | 0.61 | 2.5 (bound 3.4; `cc_pred_W0.npy` included) | 1.0 | 50-reference-xref |
| xref genotype | 0.85 | 4.33 | - | 60-validate-genotype |
| validate | 0.31 | 1.13 | - | 60-validate-genotype |
| vault | 0.41 | 0.78 | `tmp:vault.old`: 0 on a first run, 0.78 on a rerun | 70-surfaces |
| map | 0.50 | 0.08 | `tmp:map.old`: 0 on a first run, 0.08 on a rerun | 70-surfaces |
| explorer | 0.96 | 35.4 (bound 45.1; +15.2 with `--line-dd`) | `tmp:explorer.old`: 0 on a first run, 35.4 on a rerun | 70-surfaces |

- Sum of final outputs: 192.4 GB (+0.25 GB downloads); the explorer holds every stored unit (70-surfaces R19,
  COMPLETENESS-1, -2) and the xref stage `cc_pred_W0.npy`. Preflight of a first full run (C2.8: `max_k (sum_{j<=k}
  (disk_bytes_j - current_j) + tmp_k)`, FEASIBILITY-5): 192.4 GB, reached at the last stage (explorer, no temporary on
  a first run); the largest temporary that is not an output (comparisons `_tmp/set_tests_response`, 1.405 GB) peaks
  earlier at 149.4 GB. With the graph bound instead of its estimate: 198.9 GB; with the explorer bound as well:
  208.6 GB (the preflight warns, it does not refuse, between the estimate and the bound: C2.8 `disk_bound`); with
  `--line-dd`: 207.6 GB; with `--no-well-tensor` 33.7 GB less (158.7 GB); with `--tensor-dtype float16` the tensor
  is 52.9 GB (139.7 GB in all). A rerun over an existing OUT needs, beyond the bytes the OUT already holds, the old
  explorer tree (35.4 GB) while the explorer swap runs (R14 `tmp:explorer.old`; the vault and map swaps need 0.78
  and 0.08 GB earlier). The brief's estimate of free disk on the PC was about 220 GB. The source files, if downloaded instead of streamed, take
  about 340 GB more (e1e107c quick-start).
- Memory: every stage's need is below 2 GB at REAL_DIMS (largest: build 1.67 GB per process); `--memory-gb` default
  0.8 x physical memory. e1e107c measured on the PC (16,643 expressed genes, different method): effects 4.6 GB,
  embed 6.8 GB peaks, 36 GB of disk; these figures no longer apply (D5: all 62,713 tokens; twins).
- Synthetic real width (G = 62,713; 672 wells, 18 lines, 283 drug-doses): about 3 GB build,
  4 GB effects, 12.5 GB tensor (R, R_W0 6.1 GB; per (token, dd, line) arrays 6.4 GB), 2 GB tables, 1 GB space,
  up to 3 GB comparisons: about 25 GB to comparisons, about 30 GB with the surfaces (estimates from the formulas
  above with N = 672, L = 18, D = 283; test_scale measures them). Here (58 GB free): base plus one variant at a
  time; the fixture-width work folders are removed first.

### 13.4 `docs/real-size.md` (integration)
- Line 1 `# Sizes at real width`; line 3 `status: measured` (the `gen:sizes` switch of 11.2) and the commit measured.
- Table 1 (measured, synthetic real width, this machine): per stage peak GB, `mem_need` GB, output GB, `disk_bytes`
  GB, largest temporary GB, minutes (from test_scale).
- Table 2 (`need(REAL_DIMS)`, default options): the columns of 13.3 from `need_real.json`, plus the option variants
  (`--no-well-tensor`, `--tensor-dtype float16`, `--line-dd`, `--with-suite-lists`, `--with-tahoe-de`).
- Table 3: minutes on the PC per stage: "not measured" (the PC runs after integration; a later commit may add the
  PC's minutes; an estimate is never written as measured).
- Numbers only; this is the file the docs cite for sizes (DIRECTION-144, LOOKUPS-EXPLORER-75, -126, -221).

---------------------------------------------------------------------------------------------------------------------

## 14. The PC steps (after `plan/deliveries/integration.md` reads `STATUS: PASS`)
1. Update: `tahoe update` (contract, CORE-144) prints the checked-out branch, the commits it would pull and the
   integration status line, and pulls with `--ff-only`. Before integration passes the user does not pull `finalized`
   (brief 2); with HD-C8 the launcher refuses unless the remote's `plan/deliveries/integration.md` reads
   `STATUS: PASS` (`--force` overrides).
2. Install: `C:\tahoe\.venv\Scripts\python.exe -m pip install -r requirements.txt` (the review layer's API client is
   gone) and, for the tests, `-r tests\requirements-test.txt`.
3. Tests on the PC (the Windows runner, TESTS-212, -213): `tahoe test` (or `python tests\run_tests.py`), then
   `python tests\test_windows.py` (real-OS mode): 0 FAIL expected; the counts go to the user's notes.
4. Status: `python -m tahoemap status --out <OUT>`: every stage out of date (versions changed), the preflight of
   what remains (memory and disk), and the leftover folders `direction/`, `review/` with their sizes.
5. Disk: free space on the OUT drive at least the preflight total (about 200-235 GB by 13.3, depending on options);
   streaming the source needs no local copy; a local copy needs about 340 GB more.
6. Run: `tahoe run` (or `python -m tahoemap run --out <OUT>`): from build (build version changed) to explorer; about
   95 min of build streaming at e1e107c, later stages per `docs/real-size.md`. `--no-well-tensor` or
   `--tensor-dtype float16` reduce the tensor (13.3).
7. Optional afterwards: delete `direction/` and `review/` after checking `status`; `export` / publish with the
   explorer data split over several data repositories or release assets (D5; explorer-data's PUBLISH.md;
   LOOKUPS-EXPLORER-126, -221).

---------------------------------------------------------------------------------------------------------------------

## 15. Open user questions and the defaults in force
| Question | Default implemented | Where |
|---|---|---|
| Array dtype | float32 (`--tensor-dtype float16` optional) | brief 1, core |
| Keep both well tensors R and R_W0 (about 34 GB at real size) | kept unless `--no-well-tensor` | brief 1, core |
| AI-compiled lists (control sets, line controls, proteasome rule, drug classes, name patterns) | off; `--with-suite-lists` turns them on in the xref layer only | brief 3.6 |
| Name rules written for the suite | suite name rules: off (`suite_list:name_rules`: pseudogene one-digit stem, read-through parts, the drug-pair name rules and their three flags); matching rules for source records: on, listed in `reference/sources.json["suite_rules"]` | brief 3.6; 50-reference-xref 1.2 (OBJECTIVITY-15) |
| Minimum-size filters in tests | none | brief 1 |
| Plate factor | median over every token (`--plate-factor-min-cpm 0`) | brief 1, core |
| Plates left out of the pooled values | none (`--exclude-plates` optional; e1e107c left plate13 out by default) | core, C2.7 |
| Real-data runs before integration | none; integration runs the synthetic data at real width here | brief 2, 13 |
| A Windows CI runner | none (no workflow file); the PC runs `test_windows` in real-OS mode (step 3 of 14) | 9.1 |
| `tahoe update` gate on the integration status | on, with `--force` to override (HD-C8, contract 7.3) | 14 |
| Deleting the e1e107c folders `direction/`, `review/` in an OUT | never automatic; `status` lists them | HD-C9 |
| Explorer data hosting | data volumes of at most 4,500 MiB, each its own repository or release asset | D5, 70-surfaces |
| Browser checks | Playwright from `tests/requirements-test.txt`, the system Chrome or Edge | 1.5 |

---------------------------------------------------------------------------------------------------------------------

## 16. Flags written by these packages (registry format)
None. harness, docs and integration register no flag id, write no `tahoemap/data/flags/<pkg>.json` part and no
`docs/flags/<package>.md`; `test_inert` and `test_docs` read the merged registry only.

---------------------------------------------------------------------------------------------------------------------

## 17. Acceptance checks per package (C9; brief 4 lessons designed in)

### 17.1 harness (round 1)
1. `python3 tests/test_contract.py --static`: no FAIL.
2. `python3 tests/test_harness.py`: every check of 10.1 with `required` land PASS (16 controls of 2.7).
3. `python3 tests/run_tests.py --seed 0` with `tests/requirements-test.txt` installed: 0 FAIL; the 177 checks
   run_tests printed at e1e107c give 176 PASS and 1 WARN (the listed validate (c) block); without Playwright 168 PASS,
   8 SKIP "browser: ...", 1 WARN; `test_windows` blocks: 41 kept checks PASS plus `launcher_stop` and the new
   `pipeline_lock` check; `test_export` blocks: 71 e1e107c checks PASS (the review-copy block included until
   explorer-data retires it) plus `duplicate`; `test_port`: 2 PASS (or SKIP with the reason); the four unit scripts
   PASS; `test_harness` PASS. The delivery prints the counts by status.
4. Block parity: `run_tests.py --list-blocks` against the e1e107c run of `e1e107c_tree`: every e1e107c check maps to
   exactly one block; every block that PASSed at e1e107c PASSes; WARN -> SKIP or listed WARN only as in 1.1.
5. `test_invariance.py --to explorer` (all ten variants, `K:options` included) at fixture width: every variant runs to exit 0 and its
   relabel map passes `relabel_maps`; the comparison is SKIP "no converted stage" (or PASS over the contract part's
   files, if the contract writes them in round 1). `test_inert.py --to explorer`: runs exit 0; SKIP "no flag unit".
6. `test_scale.py --stages build,effects --genes 62713 --zero-read-tokens 200 --low-read-tokens 200`: the generator
   block PASS (4.4); the stage blocks LEGACY "need() missing" (core lands in round 2); `need_real.json` written with
   the legacy entries marked.
7. Line length <= 120, no model names, no BANNED_WORDS in harness docstrings and printed texts (scanner word lists
   excepted).
8. Windows: `test_windows.py` simulated mode PASS here; the real-OS mode is exercised on the PC (14 step 3).
Brief 4 lessons, where they are built in:

| Lesson | Built in at |
|---|---|
| tie groups relax only their order column; (entity, rank) ties as whole-row multisets | 2.2 step 6; controls 2 and 3 |
| files not compared never count as identical; surfaces pass only when every unit was compared; counts by status | C5.6.5 in `Report.ok()`; 2.6; control 8, 12; every block detail starts with counts |
| volatile keys are exact names; JSON flag keys excluded by role only | 2.4; control 7 |
| key-holding arrays and key lists mapped; included-column lists as sorted multisets; edges unordered; chrom sided | 2.2 steps 4-5; controls 4, 5 |
| identical-data tokens paired by a data order; genotype `target` mapped by kind (`entity_by`) | 2.2 steps 4, 6 |
| xref evaluated by role in every variant; K rule-caused differences listed, other K differences FAIL | 2.4, C5.7; controls 10, 11 |
| numeric_beside_xref and validate_inert compare JSON without run facts | 2.4 (role run_fact only) |
| dd_key check renames drugs and has negative controls | control 14 |
| test_scale compares outputs without temporaries; temporaries separate | 7.2 steps 4-5 |
| deletion check: a folder holding only `__pycache__` is absent | `test_docs::no_deleted_names` and `orphan_blocks` use the C1.10 absence rule |
| toy fixtures write the real `_parts.json` | 1.3 |
| close memory maps before rename or delete (Windows) | 1.2, 2.2 step 2, 9.1 |
| mem_need from the holds with the smallest chunks | 7.2 (`TAHOEMAP_TEST_CHUNKS=min`) |
| no interpretation words in docstrings | 8.3, 17.1 item 7 |
| saving work: notes and bundles, commits often | C8.1 step 3 (`plan/notes/harness.md`) |

### 17.2 docs (round 4)
1. `python3 tests/test_docs.py`: every check of 11.3 PASS; `--regenerate` leaves no diff.
2. `python3 tests/run_tests.py --seed 0`: 0 FAIL; `test_windows::docs` RETIRED with `test_docs::windows_commands`.
3. `python3 tests/test_contract.py --static`: no FAIL; line length and model names on the new docs.
4. Invariance, inert, scale: none (docs has no stage; C9 item 4).
5. Content checks by hand in the review step: every REVIEW-DATA-DOCS item of section 19 routed to docs is done at the
   place named; the deleted files are absent.

### 17.3 integration (round 9)
Steps 2-9 of 13.1 with their expected results: 0 FAIL, 0 required SKIP, 0 LEGACY, 0 RETIRED_PENDING, 0 `legacy:`
units, empty `DEPRECATED` dicts; three seeds; variants N and K; all invariance variants and inert modes; scale for
every stage; test_upgrade; `docs/real-size.md` measured; `STATUS: PASS` in the delivery.

---------------------------------------------------------------------------------------------------------------------

## 18. Dependencies, requests and contract changes

### 18.1 What these packages need
- contract (round 1, same round): `common` (`STAGES`, `active_stages`, `is_converted`, `STAGE_READS`, `REAL_DIMS`,
  `dims_of`, `mem_need`, `Need`, `chunk_size`, `close_memmap`, `replace_file`, `remove_file`, `in_use_text`,
  `read_json`, `PartWriter`, `CITATION`, `BANNED_WORDS`), `schema` (`load`, `spec_for`, `readme`, `landed_packages`,
  dataclasses), `keys` (`read`, `tie_rep`, `KeysMissing`), `flags` (`registry`, test modes), `cli` (`make_parser`,
  `status`, the launcher's `test` running `tests/run_tests.py`), `test_contract` (`schema_complete(out)` importable,
  the model-name pattern list). Harness and contract build in parallel in round 1 (C8.2); harness's runner and
  compare_outputs import contract modules lazily and report SKIP "contract module missing" until contract lands
  first.
- From later packages: their FileSpecs, INNER_SPECS decoders, plug-in files, retire entries, rules tests with TEST
  dicts, and their `--final` requests (integration).
- docs (round 4) needs the specs' analysis texts (12) and, for generated blocks, the landed parts.

### 18.2 Requests accepted as spec input (filed by other specs; harness builds them in round 1 where possible)
| Request | Change | Done in |
|---|---|---|
| core 11.9 (STATUS: applied (spec input); contract 7.3 harness spec input) | `test_windows::files` text rule; generator loads `synth_plants/core.py`; test_scale build with `--workers 1` in one process | 9.2, 4.2, 7.2 |
| `surfaces-base--1` (70-surfaces 13.1) | `test_invariance --dossier`, `--lookups`; `test_scale --dossier`, `--lookups`; compare rules for md, canvas, html, js, tsf | 5.2, 7.2, 2.5 |
| `reference--2` | test_scale offline with the fixture cache; fixture README | 7.2, 10.2 |
| `comparisons--4` (round-5 amendment) | delete the direction blocks of 40-comparisons 8.4 and their retire entries; drop the `expected` texts of the truth's `direction` section; load `synth_plants/comparisons.py` | amendment after round 5 (4.2 loads every plug-in from round 1) |
| `validate-genotype--2` (round-6 amendment) | delete the blocks of 60-validate 8.5 and the helpers only they use; their retire entries go with them | amendment after round 6 |
| `validate-genotype--5` | test_scale `--xref-parts`, `phase_minutes`, extrapolation | 7.1-7.2 (round 1) |
| `comparisons--2`, `xref--3`, `validate-genotype--3` (to docs) | 11.4 | round 4 text, amendment checks |

### 18.3 Requests these packages file
- `plan/requests/harness--final.md` (standing; 13.1 step 1).
- To contract: none (HD-C1 - HD-C12 are contract text, 18.4).

### 18.4 Contract changes (HD-C1 - HD-C12): applied in 01-contract.md
- HD-C1 (harness owns `tests/test_harness.py`, `tests/retire/blocks.tsv`, `tests/requirements-test.txt`): C7.3.
- HD-C2 (docs owns `docs/surfaces.md`, `docs/files.md`; `docs/DESIGN-physics.md` generated, OBJECTIVITY-9): C7.3.
- HD-C3 (`compare(..., specs=None, inner_specs=None)`, `Report.flag_units_changed`, `Report.legacy_stages`,
  `compare_text`): C5.6.1.
- HD-C4 (applied in part, OBJECTIVITY-2): stamp `flags_mode.flags` and `flags_mode.thresholds` have role `flag`;
  `options.min_cells` and `run_options.json` `min_cells` have role `option_record` (dest `min_cells`), OPTION in inert
  mode `min_cells` and compared elsewhere: C2.5, C5.3, C5.6.3.
- HD-C5 (platform-conditional SKIP, `TEST["platform"]`): C6.2, C8.6.
- HD-C6 (`tests/retire/blocks.tsv` inventory and the matching of retire entries): C7.3, C8.6.
- HD-C7 (generated docs blocks regenerated in the land and amendment steps; `test_docs::generated_current`): C8.5.
- HD-C8 (`tahoe update` pulls only when the remote `finalized` delivery reads `STATUS: PASS`; `--force`): C7.3.
- HD-C9 (`status` lists leftover folders and, per stage folder, the files no FileSpec matches; FEASIBILITY-7): C2.6.
- HD-C10 (round-1 SKIP of `test_invariance` / `test_inert` outside integration mode): C8.6.
- HD-C11 (`chunk_size` floor under `TAHOEMAP_TEST_CHUNKS=min`): C3.1.5.
- HD-C12, replaced by the list of COMPLETENESS-6 (C2.2, C5.2, C7.3 contract part; 10-core 2.3 item 2a):
  `hf/metadata/{gene_metadata,sample_metadata,cell_line_metadata,drug_metadata}.parquet` (kind parquet,
  `when = "stream"`, `Col("*")` verbatim copies, owned by core); `atlas/reused_from.json` (json; `source`, `how`
  run_fact; `required = False`, `when = "reuse_atlas"`); `.not_tahoe_input` (txt, `text_rule = "exact"`, run_fact);
  `run.log`, `console.log` (txt, run_fact, excluded from compare); `.job.pid`, `.pipeline.lock` (txt, run_fact,
  `required = False`). `RUN_REPORT.md` is dropped from the list (e1e107c never writes it into OUT; it is an
  `export --include` file of the test base).
- Also contract text now and used here: `TAHOEMAP_TEST_MEMORY_GB`, one work folder per worktree and the heavy lock
  (C8.2; FEASIBILITY-4; 1.2, 8.1, 9.3), the TEST platform key (C6.2), `option_record` (C5.3; 2.7 controls 19-20),
  the README thresholds section as flag text (C5.8; 2.7 control 18; OBJECTIVITY-3), line ids as one label (C3.3.8,
  C5.7 row R; 3.2; OBJECTIVITY-1), the inert option base and `K:options` (C1.4, C5.7, C9; 0.3, 5.2, 6;
  OBJECTIVITY-5), float32 block draws and fixture-width random mode (C4.6; 6 step 6; FEASIBILITY-15), the preflight
  peak formula (C2.8; 13.3; FEASIBILITY-5), the removal of unmatched files (C2.8; 13.2; FEASIBILITY-7).

---------------------------------------------------------------------------------------------------------------------

## 19. Dispositions of the routed items
Every item routed to this area, in the audit order of `idlist`. "Change" is what the named package does; harness,
docs and integration items name the section of this spec.

### 19.1 Items from the core, space, direction, validate-reference, vault, map and lookups-explorer audits

#### CORE-15 — TEST — package `core`
`tests/test_port.py` pins verbatim copies that every conversion edits. Core deletes it (round 2) and adds
`test_core_rules::old_method_equivalence` against the e1e107c code extracted by `_helpers.e1e107c_tree` (1.5); until
then run_tests runs test_port as a `LEGACY_SCRIPTS` block, SKIP when the old files are absent (8.6). Test:
`test_core_rules::old_method_equivalence`.

#### CORE-141 — TEST — package `contract`
`cmd_test` runs `tests/run_tests.py` only (C7.3); run_tests runs every discovered test and the legacy scripts (8.2,
8.6); `test_review.py` is not run (8.6) and `test_port.py` runs inside run_tests until core deletes it. Test: the
launcher case of `test_contract.cli`; 17.1 item 3.

#### CORE-142 — NUMBERS-ONLY — package `contract`
The launcher help states what each command prints (columns, sort key) without "probable", "mimic or reverse" or the
review command; docs' quick-start uses the same command list (`gen:windows-commands`, 11.2). Test:
`test_contract.numeric_clean` on `tahoe`; `test_docs::no_banned_words`.

#### CORE-144 — FIX — package `contract`
`tahoe update` prints the branch and the incoming commits before `--ff-only` (C7.3); the optional integration gate is
HD-C8; the PC steps (14 step 1) and quick-start section 7 state the rule. Test: launcher case of `test_contract.cli`;
`test_docs::commands_exist`.

#### CORE-145 — SCHEMA — package `contract`
The launcher passes any command it does not handle to `python -m tahoemap` (C2.6); help lists the stages from cli.
Docs: the Windows commands are the generated block `gen:windows-commands` over `common.STAGES` (11.2). Test:
`test_docs::windows_commands`, `test_contract.cli`.

#### SPACE-119 — TEST — package `harness`
compare_outputs relaxes only declared ties: ranks inside a tie group (order role), edges as unordered pairs
(`PairRule`), module key lists as multisets, node coordinates of a tie group as slice multisets, included-column
lists as sorted multisets (2.2 steps 4-6); space gives each column its role in its FileSpecs. Test: controls 2-5
(2.7); `test_invariance --to graph` in the space acceptance.

#### DIRECTION-108 — TEST — package `harness`
comparisons declares `peak_rss_mb`, `peak_rss_how`, `minutes`, `null_controls_minutes` of its info.json as
`run_fact` by exact path; compare_outputs excludes declared run facts only (2.4). Test: control 7.

#### DIRECTION-142 — DELETE — package `comparisons`
`docs/direction.md` is deleted in round 5 (C7.3) and replaced by `docs/comparisons.md` (40-comparisons 7);
docs-owned files link the new file from round 4 (11.1). Test: the file is absent after comparisons lands.

#### DIRECTION-143 — SCHEMA — package `docs`
The stage order and the reads of each stage appear only as `gen:stages` blocks generated from `common.STAGES` and
`common.STAGE_READS` (11.2) in README.md and DESIGN.md; comparisons' doc links them. Test:
`test_docs::generated_current`.

#### DIRECTION-144 — FIX — package `integration`
Sizes and times are measured at G = 62,713 by test_scale and written to `docs/real-size.md` (13.4); docs cite only
that file or `gen:sizes`; no figure of another width or version is kept. Test: `test_scale --stages comparisons`;
`test_docs::generated_current`.

#### DIRECTION-145 — FIX — package `comparisons`
`docs/comparisons.md` documents `info.json["inputs_used"]` and the stops of DIRECTION-18/-19 (40-comparisons 7).
Test: per 40-comparisons.

#### DIRECTION-147 — DELETE — package `comparisons`
The review dossiers are not a place that shows comparisons (D3); the text goes with `docs/direction.md`.

#### DIRECTION-148 — DELETE — package `comparisons`
"How to read an arrow" and its worked readings go with `docs/direction.md` (A5).

#### DIRECTION-150 — DELETE — package `comparisons`
Run figures stated as facts go with `docs/direction.md`; `test_docs::no_run_results` keeps such statements out of
docs-owned files (11.3).

#### DIRECTION-151 — NUMBERS-ONLY — package `comparisons`
Replaced by the paragraph "Low-count line sets" of 40-comparisons 7 (definition, test, columns).

#### DIRECTION-153 — NUMBERS-ONLY — package `comparisons`
Replaced by "Level and cells" of 40-comparisons 7 (correlations, covariates, calibration, twin).

#### DIRECTION-154 — DELETE — package `comparisons`
The version history tuned on named results goes with the file (brief 1, A1, A5).

#### DIRECTION-155 — DELETE — package `comparisons`
As DIRECTION-154.

#### DIRECTION-156 — DELETE — package `comparisons`
Grades and tiers go; flag texts are `docs/flags/comparisons.md`, generated from the registry (C4.8).

#### DIRECTION-157 — KEEP — package `comparisons`
Rewritten as "Families and q" of 40-comparisons 7 (one family per kind, every test written, twins beside).

#### DIRECTION-159 — SCHEMA — package `docs`
Column lists come from the schema only: `docs/files.md` (generated, 11.1) and the OUT READMEs (C5.8); no doc lists
columns by hand. Test: `test_docs::generated_current`.

#### DIRECTION-160 — TEST — package `comparisons`
`tests/test_direction.py` and its fixtures are deleted with direction (C7.3 comparisons); `test_comparisons` and the
xref tests replace them; the direction blocks of checks.py are retired and then deleted (request `comparisons--4`,
18.2). Until round 5 the runner runs test_direction through `checks.package_checks` with `to_status` (8.3).

#### VALIDATE-REFERENCE-05 — TEST — package `harness`
A difference in a unit with `label_rule` is RULE in N and K (listed with the rule) and DIFF in every other variant
(2.2, C5.6.3); validate-genotype declares `label_rule` on every validate unit that reads label text by rule (CV4,
CV5). Test: control 10; `test_invariance --to validate` (validate acceptance).

#### VALIDATE-REFERENCE-89 — TEST — package `harness`
Planted answers are read on the test side from truth sections by base identity through `Planted` (1.4), mapped in
every variant; run_tests passes `--truth` only while validate is legacy (8.2 step 2); validate-genotype removes its
truth readers. Test: `test_harness::truth_identities`; `run_tests --integration --variant K`.

#### VALIDATE-REFERENCE-106 — TEST — package `harness`
`minutes` is a `run_fact` by exact path in the stamp and validate's info.json; validate's report.md carries no time
(60-validate 2.15); compare_outputs has no time pattern of its own (2.4). Test: control 7; `test_invariance --to
validate`.

#### VALIDATE-REFERENCE-143 — TEST — package `harness`
Reference's run facts are declared by exact path (50-reference-xref 1.6: `written`, `sources.*.downloaded`,
`minutes`, ...) and excluded by role only (2.4). Test: control 7; `test_invariance --to reference`.

#### VAULT-178 — TEST — package `vault`
`tests/test_vault.py` holds the six parts of the item (70-surfaces 8); harness provides `test_invariance --to
vault`, `test_inert --to vault`, the md text rule and the canvas rule (2.5). Test: `test_vault`.

#### VAULT-179 — TEST — package `vault`
The vault checks of checks.py, test_surfaces and test_fix_back are block ids from round 1 (8.3, 8.4); vault retires
them in round 6 with replacements in test_vault (70-surfaces 10); test_review.py is deleted by surfaces-base (round
2). Test: run_tests counts RETIRED for those blocks.

#### VAULT-192 — FIX — package `docs`
README, DESIGN and quick-start describe the vault as built from the numbers and the schema (70-surfaces 7 item 6): no
written layer, no literature, comparisons instead of direction; the docs/direction.md lines go with that file.
Test: `test_docs::no_deleted_names` (`vault_seed`), `no_banned_words`.

#### MAP-134 — TEST — package `harness`
compare_outputs decodes the page's data block by the map's INNER_SPECS (2.5 `decoded`), in which map declares `made`
as `run_fact`; the stamp's `minutes` is a contract run fact. Test: `test_invariance --to map` (map acceptance).

#### MAP-148 — TEST — package `map`
The map blocks asserting the e1e107c cap (checks.py:500-547, test_surfaces map functions) are retired by map with
`test_map::caps` and the others of 70-surfaces 10; `test_inert --to map` runs the flag modes. Test: `test_map`;
`test_inert --to map`.

#### MAP-149 — DELETE — package `surfaces-base`
`tests/test_review.py` is deleted in round 2 (C7.3); run_tests never runs it (8.6).

#### MAP-150 — TEST — package `map`
The map direction blocks are retired with `-` (D2) by map; `test_map` compares comparisons rows when the map shows
them (70-surfaces).

#### MAP-151 — TEST — package `harness`
compare_outputs decodes `gene_map.html` (2.5), lists rule-caused label texts by the `label_rule` of the map's inner
specs, and test_scale measures `--stages map` (7). Test: `test_invariance`, `test_inert`, `test_scale` for map in the
map acceptance.

#### LOOKUPS-EXPLORER-75 — FIX — package `explorer-data`
The docstring states what is complete and lists the upstream caps as "k of N"; sizes at G = 62,713 from 70-surfaces
6.7 and `docs/real-size.md`. Test: per 70-surfaces.

#### LOOKUPS-EXPLORER-126 — FIX — package `explorer-data`
need() at REAL_DIMS: 35.4 GB in 8 data volumes (bound 45.1 GB; +15.2 GB with `--line-dd`; 70-surfaces 6.7 as revised), volumes of at most 4,500 MiB, publishing
by split repositories or release assets (70-surfaces 6.7). Test: `test_scale --stages explorer --line-dd` at real
width (13.1 step 6), measured in `docs/real-size.md`.

#### LOOKUPS-EXPLORER-149 — FIX — package `explorer-app`
The About page lists what is complete and every remaining cap as "k of N" with its source, from the stamp's counts.

#### LOOKUPS-EXPLORER-221 — FIX — package `explorer-data`
Sizes at real width; `--with-effects` routes files above MAX_MB to release assets or says it cannot.

#### LOOKUPS-EXPLORER-230 — FIX — package `explorer-data`
README and PUBLISH.md texts list what is complete and the remaining caps with "k of N"; no "reason for doubt".

### 19.2 Items from the review-data-docs audit

#### REVIEW-DATA-DOCS-01 — DELETE — package `vault`
`tahoemap/review/__init__.py` is deleted by vault (C7.3) once `vault.py` stops importing `review.verify`.

#### REVIEW-DATA-DOCS-02 — DELETE — package `surfaces-base`
`tahoemap/review/definitions.py` (model identifier constant) deleted in round 2 (C7.3).

#### REVIEW-DATA-DOCS-03 — DELETE — package `surfaces-base`
As -02 (agent and skill loader).

#### REVIEW-DATA-DOCS-04 — DELETE — package `surfaces-base`
`tahoemap/review/keys.py` deleted; `test_contract.deleted` (C1.10) checks that no tracked file names an API key
variable.

#### REVIEW-DATA-DOCS-05 — DELETE — package `surfaces-base`
`tahoemap/review/history.py` deleted.

#### REVIEW-DATA-DOCS-06 — DELETE — package `surfaces-base`
As -05.

#### REVIEW-DATA-DOCS-07 — DELETE — package `surfaces-base`
`tahoemap/review/fake.py` deleted; harness removes test_windows' import of it in round 1 (9.2).

#### REVIEW-DATA-DOCS-08 — DELETE — package `surfaces-base`
As -07.

#### REVIEW-DATA-DOCS-09 — DELETE — package `surfaces-base`
As -07; the key-shaped strings of test_windows go in round 1 (TESTS-209).

#### REVIEW-DATA-DOCS-10 — DELETE — package `vault`
`tahoemap/review/verify.py` deleted by vault (C7.3).

#### REVIEW-DATA-DOCS-11 — DELETE — package `vault`
As -10.

#### REVIEW-DATA-DOCS-12 — DELETE — package `vault`
As -10.

#### REVIEW-DATA-DOCS-13 — DELETE — package `vault`
As -10.

#### REVIEW-DATA-DOCS-15 — DELETE — package `vault`
`tahoemap/review/tools.py` deleted by vault (C7.3).

#### REVIEW-DATA-DOCS-16 — DELETE — package `vault`
As -15.

#### REVIEW-DATA-DOCS-18 — DELETE — package `vault`
As -15.

#### REVIEW-DATA-DOCS-19 — DELETE — package `vault`
As -15.

#### REVIEW-DATA-DOCS-20 — DELETE — package `surfaces-base`
`tahoemap/review/runner.py` deleted in round 2.

#### REVIEW-DATA-DOCS-21 — DELETE — package `surfaces-base`
As -20.

#### REVIEW-DATA-DOCS-22 — DELETE — package `surfaces-base`
As -20.

#### REVIEW-DATA-DOCS-23 — DELETE — package `surfaces-base`
As -20; the symbol-to-column rule is not copied (surfaces resolve names by key, 70-surfaces R7).

#### REVIEW-DATA-DOCS-24 — DELETE — package `surfaces-base`
As -20; the readers (vault, html_map) stop reading the verdict tables in rounds 6-7.

#### REVIEW-DATA-DOCS-25 — DELETE — package `surfaces-base`
As -20.

#### REVIEW-DATA-DOCS-26 — DELETE — package `surfaces-base`
As -20.

#### REVIEW-DATA-DOCS-27 — TEST — package `harness`
`test_harness::orphan_helpers` (10.1, required: integration) lists every public function of `common.py` and
`tlib.py` without a caller that is not in C3.1 or a `DEPRECATED` dict; integration fails on any.

#### REVIEW-DATA-DOCS-28 — DELETE — package `surfaces-base`
`tahoemap/review/agents/` deleted in round 2.

#### REVIEW-DATA-DOCS-29 — DELETE — package `surfaces-base`
As -28.

#### REVIEW-DATA-DOCS-30 — DELETE — package `surfaces-base`
As -28.

#### REVIEW-DATA-DOCS-31 — DELETE — package `surfaces-base`
As -28.

#### REVIEW-DATA-DOCS-32 — DELETE — package `surfaces-base`
`tahoemap/review/skills/` deleted in round 2.

#### REVIEW-DATA-DOCS-33 — DELETE — package `surfaces-base`
As -32.

#### REVIEW-DATA-DOCS-34 — DELETE — package `surfaces-base`
As -32.

#### REVIEW-DATA-DOCS-35 — DELETE — package `surfaces-base`
As -32.

#### REVIEW-DATA-DOCS-36 — NUMBERS-ONLY — package `docs`
The numeric definitions (half rule, locus and readthrough distances, STRING score, Reactome set size, per-line cut)
are stated in method.md from the owning stages' parameters (`gen:params <stage>`), not from the deleted skill text.
Test: `test_docs::generated_current`.

#### REVIEW-DATA-DOCS-37 — DELETE — package `surfaces-base`
As -32.

#### REVIEW-DATA-DOCS-161 — FIX — package `docs`
`docs/DESIGN-physics.md` is generated (block `gen:physics`, 11.1, 11.2), not copied: the physics tabs of the map page
from 70-surfaces 4.3 (tab list, forces with their formulas and parameters, the sign switch rule); no text of
`DESIGN-review-and-physics.md` lines 7-91 is kept, because that text describes deleted map features and states
real-data results; checked by `test_docs::physics_generated` (OBJECTIVITY-9).

#### REVIEW-DATA-DOCS-162 — DELETE — package `docs`
`docs/DESIGN-review-and-physics.md` is deleted; Part 2 is not moved anywhere.

#### REVIEW-DATA-DOCS-163 — DELETE — package `docs`
As -162.

#### REVIEW-DATA-DOCS-171 — DELETE — package `docs`
As -162.

#### REVIEW-DATA-DOCS-172 — DELETE — package `docs`
As -162.

#### REVIEW-DATA-DOCS-173 — DELETE — package `docs`
As -162.

#### REVIEW-DATA-DOCS-174 — DELETE — package `docs`
As -162.

#### REVIEW-DATA-DOCS-176 — DELETE — package `docs`
As -162.

#### REVIEW-DATA-DOCS-178 — FIX — package `docs`
`duplicate` is documented in quick-start section 8 as a copy command (hard links of the large arrays, `--repo`), with
no review purpose.

#### REVIEW-DATA-DOCS-179 — FIX — package `docs`
DESIGN section 1 states the goal as rules and outputs; no direction or novelty wording (11.1).

#### REVIEW-DATA-DOCS-182 — FIX — package `docs`
DESIGN names the readers of flags without the review dossiers.

#### REVIEW-DATA-DOCS-206 — FIX — package `docs`
DESIGN lists no control set by name or count; it points to `docs/xref.md` (request `xref--3`), where the suite lists
are read from `control_sets.json` and are off by default.

#### REVIEW-DATA-DOCS-215 — DELETE — package `docs`
The `review` command leaves DESIGN's command list; commands come from cli (`gen:windows-commands`).

#### REVIEW-DATA-DOCS-222 — DELETE — package `comparisons`
The line goes with `docs/direction.md`.

#### REVIEW-DATA-DOCS-235 — DELETE — package `comparisons`
The version history driven by reviews goes with `docs/direction.md`; it is not moved (D3, A5).

#### REVIEW-DATA-DOCS-276 — FIX — package `docs`
method.md's flag policy: flags are shown by every surface as ids with their rule; no review dossiers.

#### REVIEW-DATA-DOCS-297 — FIX — package `docs`
method.md states versions by number from the stamps and what changed in numbers; no review provenance.

#### REVIEW-DATA-DOCS-304 — FIX — package `docs`
Provenance by commit ids only (12.4).

#### REVIEW-DATA-DOCS-309 — DELETE — package `docs`
The quick-start review section goes.

#### REVIEW-DATA-DOCS-312 — DELETE — package `docs`
The test_review run line goes; tests are listed by `gen:test-commands`.

#### REVIEW-DATA-DOCS-314 — FIX — package `docs`
The copy and port text names no review (quick-start section 8).

#### REVIEW-DATA-DOCS-315 — FIX — package `docs`
The export text lists what export copies (stage outputs, explorer volumes) without reviews or key records.

#### REVIEW-DATA-DOCS-316 — DELETE — package `docs`
`docs/review.md` is deleted (round 4).

#### REVIEW-DATA-DOCS-317 — DELETE — package `docs`
As -316.

#### REVIEW-DATA-DOCS-319 — DELETE — package `docs`
As -316.

#### REVIEW-DATA-DOCS-320 — DELETE — package `docs`
As -316.

#### REVIEW-DATA-DOCS-321 — DELETE — package `docs`
As -316.

#### REVIEW-DATA-DOCS-322 — DELETE — package `docs`
As -316.

#### REVIEW-DATA-DOCS-323 — DELETE — package `docs`
As -316.

#### REVIEW-DATA-DOCS-324 — DELETE — package `docs`
As -316.

#### REVIEW-DATA-DOCS-325 — DELETE — package `docs`
As -316.

#### REVIEW-DATA-DOCS-326 — DELETE — package `docs`
As -316.

#### REVIEW-DATA-DOCS-328 — FIX — package `docs`
The duplicate workflow is documented in quick-start section 8 without the review purpose (with -178).

#### REVIEW-DATA-DOCS-329 — FIX — package `harness`
The Windows and macOS file-in-use lesson moves to `docs/testing.md` in round 1 (9.3), before docs deletes
`docs/review.md` in round 4.

#### REVIEW-DATA-DOCS-346 — FIX — package `docs`
README section 1 numbers only; the known-pair sources (STRING, Reactome, Hallmark, HGNC groups) are named as xref
columns; no "candidate new one", no "probably act".

#### REVIEW-DATA-DOCS-347 — FIX — package `docs`
README outputs come from FileSpec definitions (`gen:outputs`).

#### REVIEW-DATA-DOCS-348 — DELETE — package `docs`
The `review/` output row goes.

#### REVIEW-DATA-DOCS-349 — FIX — package `docs`
"drug-doses ordered by signature score" with its definition (70-surfaces 7 item 5c).

#### REVIEW-DATA-DOCS-350 — FLAG — package `docs`
README's flags section: flags mark and never select; lists are the first k by their stated order with "k of N"
(C3.1.9); no cap that depends on alerts.

#### REVIEW-DATA-DOCS-355 — FIX — package `docs`
A module's two opposite member groups are described by their sign rule (30-space 7 item 10), no pathway reading.

#### REVIEW-DATA-DOCS-356 — FIX — package `docs`
No example result; drug-dose similarity is defined by cosine (30-space 7 item 7).

#### REVIEW-DATA-DOCS-357 — FIX — package `docs`
The direction section is replaced by the comparisons paragraph (request `comparisons--2`); no review provenance.

#### REVIEW-DATA-DOCS-358 — FIX — package `docs`
The gene look-up is described by what it prints (columns, order).

#### REVIEW-DATA-DOCS-363 — DELETE — package `docs`
README's review section goes.

#### REVIEW-DATA-DOCS-364 — FIX — package `docs`
Provenance by commit ids (12.4); the vault_seed text goes.

#### REVIEW-DATA-DOCS-365 — DELETE — package `docs`
The test_review lines go; tests are listed by `gen:test-commands`.

#### REVIEW-DATA-DOCS-366 — FIX — package `docs`
test_fix_back is described by the rules its blocks test (block names of 8.3).

#### REVIEW-DATA-DOCS-368 — FIX — package `docs`
README's caveats become the "controlled / not controlled" table of 12.3 (numbers only).

#### REVIEW-DATA-DOCS-369 — DELETE — package `docs`
Layout rows of deleted parts go (`test_docs::layout_complete`).

#### REVIEW-DATA-DOCS-376 — DELETE — package `contract`
cli's review command, options and import go (C2.6, CORE-123).

#### REVIEW-DATA-DOCS-377 — DELETE — package `explorer-data`
export's review copy and `REVIEW_SKIP_FILES` go; harness's block `test_export::review_copy` is retired by
explorer-data with `-` (D3).

#### REVIEW-DATA-DOCS-379 — DELETE — package `harness`
Round 1: test_windows drops its `tahoemap.review` import and the `keys` and `review_bits` cases (9.2); test_export's
review checks become one retirable block; `tests/test_review.py` itself is deleted by surfaces-base.

### 19.3 Items from the tests audit

#### TESTS-01 — TEST — package `harness`
Generator options `--plants`, `--extra-tokens`, `--zero-read-tokens`, `--low-read-tokens` (4.1); the truth lists the
added tokens by token id (`added_tokens`). Test: `test_harness::plants_isolated`; test_scale uses them.

#### TESTS-02 — TEST — package `harness`
Zero-read and 1-10-read tokens (4.1); test_scale's block `test_scale::d5_tokens` checks on its real-width OUT that
every added token is a row or column of every per-token unit (`test_contract.schema_complete`) and that the zero-read
ones carry `no_reads_in_source` (`flags.read_mask`). Test: `test_scale::d5_tokens`.

#### TESTS-03 — TEST — package `harness`
`gen_need` (4.4) with the per-plate sums kept for the de genes only; test_scale measures the generator against it
(7.2 step 1). Test: `test_scale::generator`.

#### TESTS-04 — NUMBERS-ONLY — package `harness`
The generator docstring states each plant as data (genes, lines, doses, fold, stream), as `Plant.description` does
(4.2, 8.3).

#### TESTS-05 — NUMBERS-ONLY — package `harness`
Planted numbers keyed by base identity in `entities` and `plants` (4.3); the `expected` sentences stay only while
legacy validate.py and vault.py read them and are deleted by `harness--final` (13.1 step 1). Test:
`test_harness::truth_numbers_only` (integration).

#### TESTS-06 — NUMBERS-ONLY — package `harness`
`toxic_drug_doses` becomes `cell_number_drop_drug_doses` (`drug`, `conc`, `cells_x`, `lib_x`) in round 1; checks.py
(its only reader, line 509) reads the new key; prose in `planted_drug_effects_top_dose` becomes gene lists and folds.

#### TESTS-08 — TEST — package `harness`
The truth records every planted line, gene, drug-dose, well and sample by base identity (4.3) and `Planted` resolves
them to keys in any variant (1.4). Test: `test_harness::truth_identities`.

#### TESTS-09 — KEEP — package `harness`
Generator choices stay fixed for a seed; variants relabel the generated files (3) so plants do not move.

#### TESTS-10 — KEEP — package `harness`
The generator's seed lists stay; plug-ins get their own streams (4.2).

#### TESTS-11 — KEEP — package `harness`
`docs/testing.md` states that the generator's choices are fixed for a seed and are not part of the A6 test.

#### TESTS-12 — KEEP — package `harness`
The DE table stays as in the source; `test_invariance --unread` (5.2 step 6) shows that no numeric stage reads it; the
byte-for-byte copy of `--with-tahoe-de` is xref's test (50-reference-xref).

#### TESTS-13 — KEEP — package `harness`
As TESTS-12 (covered by `--unread`).

#### TESTS-14 — TEST — package `harness`
'gpt-notes-approval' stays in the snapshot as a negative-control input; `test_harness::source_text_not_copied`
(10.1) scans every output and module.

#### TESTS-15 — TEST — package `harness`
Variant D renames the vehicle and the run passes `--vehicle` (3.2, 5.2). Test: `test_invariance::D`.

#### TESTS-16 — KEEP — package `harness`
The S and G2/M lists stay for planting; blocks that read summed module columns are retired by their owners when core
and xref move them.

#### TESTS-17 — FIX — package `harness`
run_tests passes `--truth` only while validate is legacy (8.2 step 2); validate-genotype removes the truth readers
and keeps `--truth` as a no-effect option until then (60-validate). Test: `test_invariance --to validate` (no output
depends on the truth).

#### TESTS-18 — FIX — package `harness`
Statuses PASS, FAIL, SKIP; WARN only for listed blocks; required SKIP fails integration mode (1.1, 8.2 step 7). Test:
`test_harness::status_mapping`.

#### TESTS-19 — TEST — package `integration`
Seeds 0, 1 and 2 in integration; each seed-specific failure fixed at its cause and listed with plant, bound and
value (13.1 step 3).

#### TESTS-20 — FIX — package `harness`
Discovery of TEST dicts (8.2 step 5) and `LEGACY_SCRIPTS` (8.6) replace `UNIT_SCRIPTS`; a package adds a test
without editing the runner.

#### TESTS-21 — FIX — package `harness`
`run_streamed` writes the child's output line by line to a log outside OUT (1.2, 8.2 step 2).

#### TESTS-22 — FIX — package `harness`
`pipeline_with_fixtures.py` imports `STAGES` from `tahoemap.common` without a fallback (8.3).

#### TESTS-23 — FIX — package `harness`
`fresh_cache` uses `_helpers.remove_tree` (1.2).

#### TESTS-26 — FIX — package `harness`
test_port's "cannot read ... from git" exit becomes SKIP with the reason (8.6) until core deletes the file.

#### TESTS-28 — NUMBERS-ONLY — package `harness`
checks.py's docstring and block docstrings state inputs, formula and bound (8.3).

#### TESTS-29 — TEST — package `harness`
checks.py finds planted entities through `Planted` (8.3); `run_tests --variant N|K` (8.1); integration requires equal
statuses (13.1 step 4).

#### TESTS-40 — FIX — package `harness`
Missing Playwright gives SKIP (counted; FAIL in integration mode) (1.5, 8.3).

#### TESTS-48 — FIX — package `harness`
`_planted_null` reads the truth entry or raises; no "SYNTH0881" fallback (1.4).

#### TESTS-83 — FIX — package `harness`
`package_checks` is split into blocks; the test_direction blocks are retired and deleted by comparisons (request
`comparisons--4`); the per-package rules tests are discovered (8.2 step 5).

#### TESTS-87 — FIX — package `harness`
`[SKIP]` lines of legacy scripts are parsed and counted (8.6).

#### TESTS-110 — NUMBERS-ONLY — package `harness`
test_fix_back's blocks are named by the rule they test (8.3).

#### TESTS-124 — FIX — package `harness`
test_direction's case results go through `to_status` in the runner (8.3) until comparisons deletes the file.

#### TESTS-125 — FIX — package `comparisons`
`tests/test_direction.py` is deleted in round 5; `test_comparisons`' fixture writer writes to the work folder and
prints the diff (40-comparisons). The harness never calls `--write-fixture`.

#### TESTS-129 — TEST — package `harness`
Variants `chunks:min` and `chunks:7` of `test_invariance` (5.2). Test: `test_invariance::chunks:min`, `::chunks:7`.

#### TESTS-131 — FIX — package `harness`
test_surfaces' "older output" warns become SKIP (8.3); integration requires none.

#### TESTS-168 — FIX — package `harness`
`failed_well` is read from the truth or the block fails (1.4).

#### TESTS-172 — FIX — package `harness`
Peak memory that cannot be read gives SKIP (1.2, 8.3).

#### TESTS-174 — FIX — package `harness`
Playwright missing gives SKIP; integration requires the browser blocks to run (1.5).

#### TESTS-176 — FIX — package `harness`
`ANN_FIXTURE` is labelled made-up fixture text with neutral placeholders; the checks assert structure only (8.3).

#### TESTS-186 — FIX — package `harness`
Missing map or explorer base gives SKIP with the reason, a failed step FAIL (8.3).

#### TESTS-189 — NUMBERS-ONLY — package `harness`
The browser cases are named by rule (8.3).

#### TESTS-204 — FIX — package `harness`
Skipped export cases return SKIP (8.3).

#### TESTS-205 — FIX — package `harness`
`publish.ps1` cases are `platform="windows"` (HD-C5) and run on the PC (14 step 3).

#### TESTS-208 — DELETE — package `harness`
The `tahoemap.review` import and its cases leave test_windows (9.2).

#### TESTS-209 — DELETE — package `harness`
The `keys` case and its key-shaped strings are deleted (9.2).

#### TESTS-210 — DELETE — package `harness`
Lines 525-616 (the second HTTP client, the provider URL, `import test_review`) are deleted; no other test needs
`link_entry` (9.2).

#### TESTS-212 — TEST — package `harness`
Real-OS mode on Windows (9.1); no CI workflow file; the PC is the Windows runner (14 step 3; HARNESS-DOCS-N03).

#### TESTS-213 — FIX — package `harness`
On Windows every case runs; only simulation steps SKIP (9.1).

#### TESTS-216 — FIX — package `docs`
`test_windows::docs` is retired with `test_docs::windows_commands` (11.5); the stage order and the sizes are generated
blocks (`gen:stages`, `gen:sizes`).

#### TESTS-217 — KEEP — package `harness`
The stream_build, pipeline_lock, git, links, query, explorer and https cases stay (9.2).

#### TESTS-218 — DELETE — package `surfaces-base`
`tests/test_review.py` is deleted with `tahoemap/review` (round 2).

#### TESTS-219 — DELETE — package `surfaces-base`
As TESTS-218.

#### TESTS-220 — DELETE — package `surfaces-base`
As TESTS-218.

#### TESTS-221 — DELETE — package `surfaces-base`
As TESTS-218; harness code that patches a module attribute restores it in `finally`.

#### TESTS-222 — TEST — package `harness`
The duplicate case moves to `test_export::duplicate` in round 1 (8.3).

#### TESTS-229 — TEST — package `harness`
`test_windows::pipeline_lock` gains the refusal for pipeline commands and `launcher_stop` is added (9.2).

#### TESTS-230 — DELETE — package `surfaces-base`
As TESTS-218.

#### TESTS-232 — DELETE — package `surfaces-base`
As TESTS-218.

#### TESTS-233 — FIX — package `harness`
`tools/cut_reference_fixture.py` and the fixture README (10.2).

#### TESTS-235 — TEST — package `harness`
compare_outputs, relabel_synthetic, test_invariance, test_inert, test_scale are built in round 1 (2-7);
`test_contract.py` is contract's.

#### TESTS-236 — TEST — package `harness`
Each package adds its rules test with a TEST dict in its round; `test_harness::rules_tests_present` (integration)
checks every landed package has it (10.1).

#### TESTS-237 — FIX — package `harness`
`tests/_helpers.py` (1) holds the status helper, `remove_tree`, `link_tree` and the toy fixture; cross-file imports
move into the blocks that use them (8.3).

#### TESTS-238 — FIX — package `harness`
One status helper (`to_status`, 1.1) for every file.

---------------------------------------------------------------------------------------------------------------------

## 20. New items found while writing this spec

#### HARNESS-DOCS-N01 — FIX — package `harness`
Playwright is not installed here, so 8 browser checks were WARN (passing) at e1e107c. `tests/requirements-test.txt`
installs it and `_helpers.browser()` launches the installed Chrome (`/usr/bin/google-chrome`) without a browser
download (1.5); integration requires the browser blocks to run.

#### HARNESS-DOCS-N02 — TEST — package `harness`
`validate: (c) the ribosome-biogenesis module ...` is WARN at seed 0 (planted effect below the bound). It is the one
non-browser entry of NON_REQUIRED_WARN until request `validate-genotype--2` deletes the block (round 6); seeds 1 and 2
report its status in the integration delivery.

#### HARNESS-DOCS-N03 — KEEP — package `harness`
No CI workflow file is added (a push of workflow files needs a token scope this setup may not have, and the repository
has none); the user's PC is the Windows runner (9.1, 14 step 3).

#### HARNESS-DOCS-N04 — FIX — package `harness`
run_tests' data cache key hashed only the generator and the snapshot; plug-ins and generator arguments are added (8.2
step 1), else a plug-in change reuses stale data.

#### HARNESS-DOCS-N05 — FIX — package `harness`
10-core names `--min-cells 1000` for the inert mode `min_cells`; the contract value is 100000 (C4.6) and is used (6).

#### HARNESS-DOCS-N06 — FIX — package `harness`
10-core seeds its plants with `label_free_seed("core plants", ...)`, a purpose `label_free_seed` rejects (space);
plants draw from `GenCtx.rng` only (4.2). Core's plug-in follows the plug-in API.

#### HARNESS-DOCS-N07 — DELETE — package `harness`
`tests/test_review.py` fails 99 of 269 checks here (its API client package is not installed); it is never part of
run_tests (8.6) and is deleted by surfaces-base in round 2.

#### HARNESS-DOCS-N08 — TEST — package `harness`
`TAHOEMAP_TEST_CHUNKS=min` at real width makes every chunk loop run one unit per iteration; test_scale has a per-stage
timeout (default 360 min) and reports minutes; HD-C11 proposes a per-call-site floor counted by `need()`.

#### HARNESS-DOCS-N09 — FIX — package `contract`
compare_outputs compares top-level OUT files only through contract-part FileSpecs; e1e107c's cli also writes
`run.log` and `RUN_REPORT.md` in OUT (test_export lists them). Every top-level file cli writes needs a FileSpec in
`schema_parts/contract.py` (run_fact for logs, a text rule for reports), else it is EXTRA (HD-C12).

#### HARNESS-DOCS-N10 — FIX — package `docs`
quick-start states "194 checks" and "about 7 minutes"; the e1e107c run prints 177 checks in 3 min 50 s here. The
docs state no check count; times come from `docs/real-size.md` and `docs/testing.md` (11.1).

#### HARNESS-DOCS-N11 — FIX — package `docs`
The e1e107c docs give about 36 GB of disk for a full run; with every token and the twins the preflight is about
200-235 GB (13.3). quick-start's resources and the PC steps use `gen:sizes` and `docs/real-size.md`.

#### HARNESS-DOCS-N12 — TEST — package `integration`
test_upgrade needs an e1e107c-made OUT: `_helpers.e1e107c_tree` extracts the old code by `git archive` and runs it
(13.2); a clone without the commit SKIPs (FAIL in integration mode).

#### HARNESS-DOCS-N13 — FIX — package `harness`
The truth's `expected` texts are read by legacy `validate.py` (lines 1816, 2176, 2287) and `vault.py:3453`; they stay
until both land (round 6) and are deleted by `harness--final` (4.3, 13.1 step 1).
