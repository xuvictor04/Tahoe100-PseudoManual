# 70 - Packages `surfaces-base` (round 2), `vault` (round 6), `map` (round 7), `lookups` (round 7), `explorer-data` and `explorer-app` (round 8)

Binding inputs: `plan/brief.md` (A1-A6, D1-D5, section 4 lessons), `plan/spec/01-contract.md` (version 2.0.0; nothing
here contradicts it; the changes these packages needed are listed in section 13.3 with the contract section that now
holds them; the critique revision is recorded in `90-critique-changes.md`), the audits
`plan/spec/audit/vault.md`, `map.md`, `lookups-explorer.md`, `review-data-docs.md`, `direction.md`, `core.md`,
`tests.md` (690 items routed to this area), and the specs of the packages these read: 10-core, 20-tables, 30-space,
40-comparisons, 50-reference-xref, 60-validate-genotype. Code converted (e1e107c): `tahoemap/review/dossier.py`
(2,214 lines), `tahoemap/vault.py` (5,863, VERSION 9), `tahoemap/html_map.py` (4,717, VERSION 11),
`tahoemap/query.py` (3,557), `tahoemap/explorer.py` (3,259, VERSION 4), `tahoemap/explorer_app/` (14 JS files, 9,388
lines), `tahoemap/export.py` (1,689), `tahoemap/links.py` (218), `tahoemap/tsf_reader.py` (107).

Item entries (section 14) use the rule names R1-R19 of section 1 and the section numbers of this file; new items
found while writing this spec are SURFACES-N01..-N12 (14.8). The first attempt's package `explorer-export` is split
into `explorer-data` and `explorer-app` (contract 7.1, FEASIBILITY-10); dispositions name the package that owns the
file the finding cites (14).

---------------------------------------------------------------------------------------------------------------------

## 0. Summary

The six packages turn the finished numeric outputs into things people read: a numeric dossier (`tahoe dossier`), the
Obsidian vault (stage `vault`), the HTML gene map (stage `map`), the console look-ups (`tahoe gene|drug|line|pair|
module|similar|signature`), and the static explorer site with its data repositories (stage `explorer`) plus the two
exports (`tahoe export`, `tahoe export --explorer`). After these packages:
- every surface shows numbers first, each with its definition; cross-references come after the numbers, read only
  through `xref_registry.read` and marked (A2, D2); suite lists appear only with `--with-suite-lists` (brief 3.6);
- every capped list is the first k rows of a declared numeric order and says "k of N" and where all N are (A4);
  no flag adds, drops, moves, colours by class or words a row (A3); flag texts are `flags.render` output or ids;
- every order breaks ties by the keys of `keys.py`, never by a label or file order (A6);
- no surface text holds a word of `common.BANNED_WORDS` or an arrow / alert character (A5); the "probable direction"
  layer is gone: comparisons are read through `comparisons_view` as numbers (D2);
- `tahoemap/review/`, `tahoemap/vault_seed/`, `tests/test_review.py`, the literature layer of vault and map, and
  `direction.py` / `direction_view.py` are deleted (D3); the numeric dossier lives in `tahoemap/surfaces.py`;
- every token, line, drug-dose and plate is reachable on every surface; zero-read tokens show `no_reads_in_source`
  (D5); the explorer data may span several GitHub data repositories (D5);
- the vehicle is `common.is_vehicle` (D4); corrected values are shown with their twins (D1);
- no surface writes a flag registry part: the surfaces register no flag ids (section 11).

Stage versions (contract 2.4): `vault.VERSION = 10`, `html_map.VERSION = 12`, `explorer.VERSION = 5`; every converted
stage module sets `CONTRACT = "2.0.0"` and defines `run_stage(out, opts) -> dict` and `need(dims, opts) -> Need`; cli
writes the stamps. `surfaces.py`, `query.py`, `export.py`, `links.py`, `tsf_reader.py` are not stages and write
nothing under OUT (contract 2.1; `test_contract.lookups_write_nothing`, CORE-134).

### 0.1 Owned files (contract 7.3)
| package | round | converted / new | deleted |
|---|---|---|---|
| surfaces-base | 2 | new `tahoemap/surfaces.py`, `tahoemap/schema_parts/surfaces_base.py`, `tahoemap/surface_parts/__init__.py` (the part dispatch, 1.2; FEASIBILITY-3), `tests/test_surfaces_rules.py`, `tests/retire/surfaces-base.txt`; requests `plan/requests/surfaces-base--final.md` | `tahoemap/review/dossier.py`, `runner.py`, `fake.py`, `keys.py`, `history.py`, `definitions.py`, `tahoemap/review/agents/` (4), `tahoemap/review/skills/` (5), `tests/test_review.py` |
| vault | 6 | `tahoemap/vault.py`; new `tahoemap/schema_parts/vault.py`, `tests/test_vault.py`, `tests/retire/vault.txt` | `tahoemap/review/__init__.py`, `tools.py`, `verify.py`, `tahoemap/vault_seed/` (116 files) |
| map | 7 | `tahoemap/html_map.py`; new `tahoemap/schema_parts/map.py`, `tests/test_map.py`, `tests/retire/map.txt` | - |
| lookups | 7 | `tahoemap/query.py`; new `tahoemap/schema_parts/lookups.py`, `tests/test_lookups.py`, `tests/retire/lookups.txt` | - |
| explorer-data | 8 (lands first) | `tahoemap/explorer.py`, `tahoemap/export.py`, `tahoemap/links.py`, `tahoemap/tsf_reader.py`, `docs/explorer-data.md`; new `tahoemap/schema_parts/explorer_data.py` (FileSpecs and INNER_SPECS of the explorer files, with `EXPLORER_PATHS`), `tests/test_explorer_rules.py` (data checks), `tests/retire/explorer-data.txt` | `tahoemap/direction.py`, `tahoemap/direction_view.py` |
| explorer-app | 8 (lands second) | `tahoemap/explorer_app/index.html`, `app.css`, `js/*.js` (14), `docs/explorer.md`; new `tahoemap/schema_parts/explorer_app.py` (marker), `tests/test_explorer_app.py` (browser and JS checks: the JS part of `one_definition`, routes, flag texts, the path scheme in JS), `tests/retire/explorer-app.txt` | - |

Plan files each package writes besides: `plan/notes/<package>.md`, `plan/deliveries/<package>.md` (contract 8.4).
`tahoemap/review/` is deleted in two steps because `vault.py` (round 6) imports `review.verify` at module top
(REVIEW-DATA-DOCS-14, -372): surfaces-base deletes every file of the package except `__init__.py`, `tools.py`,
`verify.py` (their module-level imports resolve; `tools.py:701` imports the deleted `dossier` inside `tahoe_lookup`,
reported LEGACY by `test_contract.imports_resolve` until vault deletes `tools.py` in round 6: contract 7.2, an
unresolved import in legacy code is LEGACY outside integration mode; FEASIBILITY-1); vault deletes those three with
its own conversion. `test_surfaces_rules.review_remainder_imports` imports the three modules and checks that
`imports_resolve` lists `tahoemap/review/tools.py:701` as LEGACY and nothing in them as FAIL. After round 6, `tahoemap/review/` holds at most `__pycache__` and counts as
absent (lesson; contract 1, line 118).

---------------------------------------------------------------------------------------------------------------------

## 1. Shared rules of the six packages (R1-R19)

- **R1 Numbers first, cross-references after (A2, D2).** An entity's numeric blocks come first. Cross-references
  come last, in one block per source: Markdown line `Cross-reference: <source file> (<n> fields)` followed by a table
  whose header starts with `Xref`; HTML element with class `tm-xref`; console heading `Cross-reference: <source>`;
  explorer: the tab or drawer `Cross-reference` loaded from the `xr/` files (6.4). Every value of such a block is read
  with `xref_registry.read(out, rel, consumer=<module>, columns=...)` under an `XrefUse` of the package (section 12).
  Cross-reference text never sits in a numeric column, a heading, a note title, a file name, a frontmatter key outside
  `xref:`, a sort key, or a search index field of a numeric entity (search may find an entity by an xref value: R7).
- **R2 Suite lists (brief 3.6).** Drug classes, control sets, line controls and the proteasome name-pattern module
  appear only when the reading stage's info records `with_suite_lists: true` (`xref/info.json`,
  `validation/info.json`); each such block is headed `suite_list:<name>` (Markdown, console) or carries class
  `tm-xref tm-suite` (HTML). Published S-phase and G2/M lists are xref values (`xref/effects/`), shown by default.
- **R3 Caps (A4).** A shown list is `rows[common.cap_rows(N, n)]` of its declared order; its heading or last line is
  `common.k_of_n(k, N, path)`, where `path` is the OUT-relative file (or explorer route) that holds all N rows; `n` is
  a display parameter of the package (section 12 `PARAMS`) or the user's `--top`; `--top all` shows all. Text cuts end
  with `... (k of N characters)` and the full text is one option (`--wide`) or one click away. No row is added,
  removed or moved because of a flag, a flag threshold or a q value. `common.cap_keep`, `common.marked_names`,
  `query._capped`, `html_map.cap_keep`, `vault` cap helpers and the e1e107c alert-dependent keep rule are not used.
- **R4 Orders (A6).** Every list has a declared order: one numeric value (direction stated), NaN last, then the entity
  key ascending (`col`, `dd`, `line`, `w`, `plate`, `drug_rank`, `vp`, `module`, `cset`; pairs: both keys), sorted
  with `kind="stable"` (`np.lexsort` or `keys.sort_with_ties`). Top-k selections use `keys.top_k(values, k, key,
  descending)` and print `(+t tied with row k)` when `n_tied_beyond > 0`. Rows equal on value share a rank (competition
  ranking 1, 2, 2, 4) printed `2=`. Values that are NaN are counted in the k-of-N line (`, 3 NaN`). A label never
  orders a list, except the alphabetical look-up indexes of R7.
- **R5 Flags (A3; contract 4.3).** Flags are shown as ids: a column `Flags` (Markdown, console), a line starting
  `Flags:`, or an element of class `tm-flag` (HTML). The text of an id is `flags.render(id, fields)` with the record
  fields of the set position (`flags.read_set`), or the id alone where no record exists. Each output that shows ids
  carries one legend of the ids it shows: id, `flags.entry(id).rule` with the thresholds in effect (from the producing
  stage's `info.json["flag_thresholds"]`), level, stage. Every legend line starts with `Flags:` (Markdown and
  console) or sits in an element of class `tm-flag` (HTML), so it lies inside the file's `flag_text_marks` and inert
  modes compare it as flag text (contract 5.6.4, 5.8; OBJECTIVITY-3). Visual marks: a row with at least one id gets the one neutral
  marker `tm-flagged` (a grey left border); no colour or symbol depends on which id is set. `has_artifact`,
  `ARTIFACT_FLAGS`, `CAVEAT_FLAGS`, `FLAG_TEXT`, `FLAG_WORDS`, `clean` columns and the tier words are not read
  (`test_contract.ft_scan`).
- **R6 Words (A5).** No text a surface writes (notes, pages, JS strings, console text, help, docstrings, comments,
  README texts) matches `common.BANNED_WORDS` or holds the characters `→ ← ↑ ↓ ⚠`; the sign of a value is printed as
  the value (`z = -4.1`) or a heading by definition (`Drug-doses with z > 0`). Checked over outputs by
  `test_contract.banned_words` and over source string literals and docstrings of the owned modules by each package's
  rules test (`no_banned_words_in_source`).
- **R7 Labels (A6).** Labels (symbol, token label, drug label, dose label, cell name, plate label) come from
  `keys.read(out, entity)` and the converted tables' label columns, joined to keys at display time. A name given by a
  user is resolved to keys by `surfaces.resolve` (navigation; it decides no number): exact label, then symbol, then
  token id, then Ensembl id, then the xref name keys (`mechanisms.drug_name_keys`, HGNC aliases through
  `xref_registry`); every match is listed (`3 matches: ...; give the key: col:123`); a key form `col:123`, `dd:45`,
  `line:3`, `drug:12`, `plate:2`, `module:7` is always accepted. Alphabetical look-up indexes (vault Indexes, map and
  explorer search, look-up candidate lists) are allowed: they order labels, not numbers.
- **R8 q and p values.** Printed with `common.fmt_q(log10_q=...)` from the stored `log10_q*` / `log10_p*` columns;
  plotted as `-log10_q`; the float32 q stays in downloads. The text `< 1e-45` and `Q_ZERO` are not used.
- **R9 Twins (D1).** A corrected value is shown with its twin in the next column or after it in parentheses:
  `lfc` / `lfc_W0`, `fold` / `fold_W0`, `z` / `z_unscaled`, `log10_q_*` / `log10_q_*_unscaled`, `call` /
  `call_unscaled`, `n_lines_up|down` / `_unscaled`, `best_up_z` / `best_up_z_unscaled`, `lfc_vs_dmso` /
  `lfc_vs_dmso_W0`, `rms_z` / `rms_z_unclipped`, `median_response` / `median_response_uncorrected`, `cos_pooled` /
  `cos_pooled_unscaled`, `vector_norm` / `_unscaled` / `_with_broad`, `module_pooled_z` / `_unscaled`, comparisons'
  uncorrected columns, W2 / W1 (core). The column names are the stored ones; `lfc_vs_dmso` is shown under its stored
  name with the definition "lfc + mean plate offset of the vehicle wells (vehicle = <rule>)".
- **R10 Inputs.** Every file read is checked against its FileSpec (`schema.spec(rel)`): a missing required column
  stops with `<rel> has no column <c>: <stage> version <v>; rerun <stage>`; a file that exists but cannot be read stops
  with its error; an absent optional input gives the section line `0 of 0 rows: <stage> not run` and a count in the
  stage info `inputs_absent`. Partitioned tables (`tables/gene_dd`, `line_effects`, `drug_line_top`,
  `relations/gene_relations`, `embed/drug_similarity`, `comparisons/*`, `xref/crossref/gene_pairs`, `drug_pairs`) are
  read only with `common.read_rows(out, rel, columns, key_range=..., keys=...)`; arrays with `np.load(path,
  mmap_mode="r")` and row or column slices (R11). JSON inputs are read with `surfaces.read_json_strict` (json.load;
  an unreadable file raises), not `common.read_json` (which returns None for an unreadable file).
- **R11 Memory maps (lesson).** Arrays are read inside `surfaces.array_rows(out, rel, rows=None, cols=None)` (opens
  with `np.load(mmap_mode="r")`, copies the slice, calls `common.close_memmap`) or a `with surfaces.open_maps(...)`
  block that closes every map on exit; `surfaces.OPEN_MAPS` counts the maps open through these two (a test hook); no
  map is open at a `replace_file`, `remove_file`, folder swap or stamp.
- **R12 Warnings.** No module sets a process-wide warnings filter; `np.errstate(invalid="ignore", divide="ignore")`
  wraps only the named computations where NaN is expected, and the count of NaN results per computation goes to the
  stage info `nan_counts.<name>` (stages) or the output's last line (look-ups, dossier).
- **R13 Volatile values.** A surface file holds no clock time, absolute path, user or host name; run identity is
  `surfaces.run_id(out)` = sha256 of the sorted `(stage, version, contract, options)` of the stamps plus the
  `data_digest` columns of `atlas/effects/keys/genes.parquet` and `dds.parquet` (first 16 hex characters). Stage info
  volatile keys are exactly those of the contract (`minutes`, `peak_rss_mb`, `peak_private_gb`, `finished`). Every
  unit that holds `run_id` (vault manifest, map `stamp.run_id`, explorer meta, `explorer/manifest.json`) has role
  `option_record` with `Col.option = "*"` (the stamps' options): SAME in R, N, K, P, S and chunks, OPTION in D and in
  inert `min_cells`, DIFF otherwise (contract 5.3, 5.6.3; OBJECTIVITY-4). Manifest per-file `bytes` and `sha256` have
  role `run_fact` (definition "digest of a file compared unit by unit elsewhere"; contract 5.3); manifest `path`
  values have role `label` with `label_field = "*"` (note paths are built from labels).
- **R14 Writes.** Every file is written to `<path>.tmp` and moved with `common.replace_file`; stage folders of the
  swap stages (`common.SWAP_STAGES = ("vault", "map", "explorer")`, contract 2.8; cli does not remove their previous
  outputs before `run_stage`) are built in `<folder>.tmp/` and swapped: rename `<folder>` to `<folder>.old`, rename
  `<folder>.tmp` to `<folder>`, remove `<folder>.old`; if the second rename fails the old folder is moved back. If
  the first rename raises `OSError` (Windows: a program holds a handle inside the folder), the stage falls back to
  the in-place update: each file of `<folder>.tmp/` is moved over its target with `common.replace_file`, files of the
  old manifest absent from the new one are removed with `common.remove_file`, failures are counted per path in the
  stage info `swap_fallback_errors`, and `<folder>.tmp/` is removed (FEASIBILITY-14). `need()` of a swap stage sets
  `tmp_bytes = {"tmp:<folder>.old": <bytes of the current folder>}` (the old tree kept until the swap; 0 on a first
  run), computed from `opts.out` (FEASIBILITY-5). JSON with `common.write_json` (NaN to null; tagged strings for
  infinities, R15).
- **R15 Non-finite values in JSON.** JSON written for pages (map data, explorer meta) codes `NaN` as `null`, `+inf` as
  the string `"inf"`, `-inf` as `"-inf"`; binary arrays keep their bits. Readers decode both (`surfaces.json_value`,
  JS `TM.num`).
- **R16 Vehicle (D4).** Vehicle wells and drug-doses come from `common.is_vehicle` / the `is_vehicle` columns; the
  vehicle rule is printed in one fixed form only: a Markdown or console line starting `Vehicle: ` (`Vehicle: <rule>
  <value>`, from `vehicle_record`) or an HTML element of class `tm-option`; every text FileSpec of these packages
  declares `option_text_marks = (r"(?m)^Vehicle: .*$", r'<[^>]*class="[^"]*tm-option[^"]*"[^>]*>.*?</')` and
  `compare_text` gives OPTION on such spans in variant D and DIFF elsewhere (contract 5.6.4; OBJECTIVITY-2). Other
  texts say `vehicle` without the rule. No literal `DMSO` in code (except the test of variant D).
- **R17 Every token (D5).** Every gene token `col in 0..G-1`, drug-dose, drug, line, plate and well is reachable on
  every surface: the dossier and look-ups resolve it; the vault has a note or a tie-group note and an index row; the
  map has a data entry (tokens with NaN coordinates are listed, not drawn); the explorer has its bucket rows. Tokens of
  the zero-read tie group show the core flag `no_reads_in_source`.
- **R18 Comparisons (D2, brief 3.5 lesson).** Comparisons are read only through `comparisons_view`, imported inside the
  function that renders them (`try: from . import comparisons_view as CV except ImportError: -> "0 of 0 rows:
  comparisons not available"`); `CV.load(out) is None` gives `0 of 0 rows: comparisons not run`. No module of these
  packages imports `direction` or `direction_view` after its own conversion.
- **R19 Every unit reachable (COMPLETENESS-2; brief 1 "DO NOT HIDE INFO").** Every unit of every FileSpec of a
  converted stage, except roles `run_fact` and `text`, is shown by at least one explorer part (6.3), or the file is
  listed in `d/files.js` with its bytes, its OUT path and the reason it is not shown; the only accepted reason is
  "size above `data_volume_max_mb`" with the option that would include it (for example `--line-dd`). Checked by
  `test_explorer_rules::units_reachable` (8.1).

### 1.1 `tahoemap/surfaces.py` (surfaces-base; the shared module)
`NON_NUMERIC_MODULES` member. Imports at module top: `numpy`, `pandas`, `pyarrow.parquet`, `common`, `keys`, `flags`,
`schema`, `xref_registry`; `comparisons_view` and `mechanisms` only inside functions.

```python
CONTRACT = "2.0.0"
KINDS = ("gene", "drug", "dd", "line")
@dataclass
class Section:
    title: str              # definition text, e.g. "Drug-doses with z > 0, by z descending, then dd"
    rows: pd.DataFrame      # shown rows; columns named as stored; label columns appended by labels_for()
    k: int; n_total: int; path: str | None   # R3
    n_nan: int = 0
    flag_ids: frozenset = frozenset()       # ids shown in the rows (for the legend)
    xref: bool = False                      # a cross-reference block (R1)
    suite: str | None = None                # "suite_list:<name>" (R2)
    note: str = ""                          # one numeric sentence (definition, source), no banned word
@dataclass
class Dossier:
    kind: str; key: int; entity_id: str; text: str; data: dict
    sha256: property        # sha256 of text
def resolve(out, kind, name) -> list[int]                    # R7
def gene_sections(out, col, n: dict) -> list[Section]        # 2.2
def drug_sections(out, drug_rank, n: dict) -> list[Section]
def dd_sections(out, dd, n: dict) -> list[Section]
def line_sections(out, line, n: dict) -> list[Section]
def build(out, kind, name, n: dict | None = None) -> Dossier # sections rendered by to_markdown; n None: N_DOSSIER
def summary(out, kind, name) -> str                          # build with N_SUMMARY; text only
def main(opts) -> int                                        # `tahoe dossier KIND NAME [--top N|all] [--json]`
def to_markdown(sections, link=None) -> str                  # link(entity, key) -> "[[note]]" (vault) or None
def to_console(sections, width, wide=False) -> str           # lookups
def to_json(sections) -> dict                                # R15 coding
def labels_for(out, entity, keys_) -> pd.Series              # R7
def ordered(values, key, descending=True) -> tuple[np.ndarray, np.ndarray, int]   # order, rank (competition), n_nan
def cap(order, n) -> tuple[np.ndarray, int, int]             # (shown positions, k, N) via common.cap_rows
def flag_cell(ids: str) -> str                               # "id1; id2" as stored
def flag_legend(ids, out) -> list[str]                       # R5 legend lines
def q_text(log10_q) -> str                                   # R8
def array_rows(out, rel, rows=None, cols=None) -> np.ndarray # R11
def read_json_strict(path) -> dict                           # R10: raises on an unreadable file
OPEN_MAPS: int                                               # R11 test hook
@contextmanager
def open_maps(out, rels) -> Iterator[dict]                   # R11
def check_inputs(out, rel, columns) -> None                  # R10
def xref_section(out, rel, consumer, key_cols, key, columns, title) -> Section    # R1
def comparisons_section(out, entity, key, n) -> list[str]    # R18; CV.dossier_section
def source(out, unit) -> str                                 # 1.2: "converted" or "legacy"
def run_id(out) -> str                                       # R13
def json_value(x)                                            # R15
def banned_hits(text) -> list[str]                           # common.BANNED_WORDS + the five characters
```
`N_DOSSIER` and `N_SUMMARY` (display parameters, `schema_parts/surfaces_base.py` `PARAMS`, from the e1e107c `LIMITS` /
`SHORT` of `review/dossier.py`): drugs 12 / 5, single 10 / 4, lines 12 / 3, partners 25 / 8, members 15 / 6,
top_genes 25 / 10, modules 8 / 4, deplete 15 / 6, sensitivity 12 / 4, near_dd 10 / 5, baseline_hi 25 / 10,
baseline_lo 15 / 5, responses 25 / 8, components 5 / 3, records 12 / 6, comparisons 20 / 5, xref 12 / 6, and (new
for X9-X11, COMPLETENESS-3) units 12 / 4, organs 12 / 4, arm_lists 15 / 6. No
character bound (REVIEW-DATA-DOCS-40, -42, -43).

### 1.2 Converted and legacy sources (surfaces-base lands in round 2, before its sources convert)
`surfaces.source(out, unit)` returns `"converted"` when `OUT/stages/<stage>.json` has a `contract` key (cli stamps it
for converted stages only, contract 2.5) and the unit's package is in `schema.landed_packages()`; else `"legacy"`.
Each section has two readers (FEASIBILITY-3; contract 6.2):
- the converted reader lives in the source package, not in surfaces-base: `tahoemap/surface_parts/<pkg_module>.py`
  (owned by the source package, new in its round) defines `SECTIONS: dict[str, Callable[[str, int, dict], Section]]`
  for the section ids it serves: tables G2-G6, D1-D2, P4-P5, P7, L1-L6 (20-tables 11); space G7-G10, P3, P6, L7
  (30-space 11); reference X1 and xref X2, X3, X5-X7 (50-reference-xref 8.7); validate-genotype X4, X8-X11
  (60-validate-genotype 9.3). Each source package tests its readers in its own acceptance
  (`test_<pkg>_rules::dossier_sections` on its fixture OUT, and `test_invariance --dossier`);
- the legacy reader is the e1e107c read of `review/dossier.py` for that section (function named below), changed only
  by R3-R8 and R10-R11, kept in `surfaces.py`.
`tahoemap/surface_parts/__init__.py` (surfaces-base) holds `section(sid) -> Callable | None`: the part's function
when the part module of the section's package exists and the package is in `schema.landed_packages()`, else None;
the section builder then uses the legacy reader. surfaces-base itself writes and tests only the legacy readers, the
rendering, `k_of_n`, flags and the dispatch, so no reader of a file of a later round runs before that round. The
section's `note` names the source file. The standing request `plan/requests/surfaces-base--final.md` (round 9,
after `tables--final`, `space--final`, `reference--final`, `validate-genotype--final`) deletes every legacy reader
and this table. Until validate-genotype's part exists, X4 and X8-X11 print `0 of 0 rows: validate not converted`.

| unit | stage | converted file(s) | legacy file(s) (e1e107c reader) |
|---|---|---|---|
| gene-dd rows | tables | `tables/gene_dd.parquet` (every pair; `read_rows(keys=[col])`) | `tables/drug_effects.parquet` (`_gene_drugs`; N is "stored rows: abs(z) >= 3 or q < 0.10", the k-of-N text says so) |
| gene row | tables | `tables/genes.parquet` | `tables/genes.parquet` e1e107c columns (`_gene`) |
| gene-line rows | tables | `tables/line_effects.parquet` | same file, e1e107c columns |
| single-line cells | tables | `tables/drug_line_top.parquet` | same file, e1e107c columns (`_with_alert` removed) |
| dd-line rows | tables | `tables/drug_line_response.parquet` | same file |
| drug-dose / drug rows | tables, embed | `tables/drugdoses.parquet`, `tables/drugs.parquet`, `embed/drugdoses.parquet`, `embed/drugs.parquet` | `tables/drugdoses.parquet`, `embed/drugdoses.parquet` (`_drug`) |
| partners | relations | `relations/gene_relations.parquet` (all columns of 30-space 3.5.1) | same file, e1e107c columns (`_gene_partners`; `evidence` text printed as stored, no alert words) |
| space, module | embed, graph | `embed/genes.parquet`, `graph/nodes.parquet`, `graph/modules.parquet`, `graph/module_pooled_z.npy` | e1e107c `embed/genes.parquet`, `graph/nodes.parquet`, `graph/modules.parquet` |
| similarity | embed | `embed/drug_similarity.parquet` (D-1 rows per dd) | e1e107c similarity rows (stored nearest; "k of 50 stored") |
| comparisons | comparisons | `comparisons_view` (R18) | none: `0 of 0 rows: comparisons not run` |
| identity xref | reference | `reference/genes.parquet` | `reference/annotations.parquet` |
| drug xref | xref | `xref/crossref/drugs.parquet`, `dds.parquet` | `reference/` drug annotation file read by e1e107c `_annotations` |
| pair xref | xref | `xref/crossref/gene_pairs.parquet` | none (`0 of 0 rows: xref not run`) |
| effects xref | xref | `xref/effects/genes.parquet`, `cc_share.npy` | none |
| genotype xref | validate-genotype | `xref/genotype/lines.parquet`, `records.parquet` (X8), `definitions.parquet`, `units.parquet` and the `response/` rows of the units (X9) | none (e1e107c `_tp53` deleted, REVIEW-DATA-DOCS-58) |
| organ xref | validate-genotype | `xref/genotype/organ_groups.parquet`, `organ_dd.parquet` (X10) | none |
| module xref | validate | `validation/modules.csv` (X4), `validation/arm_gene_list_cos.parquet` (X11) | none (`validation/module_labels.csv` is not read: REVIEW-DATA-DOCS-66) |

---------------------------------------------------------------------------------------------------------------------

## 2. Package `surfaces-base` (round 2): the numeric dossier

### 2.1 Command and output
`tahoe dossier KIND NAME [--top N|all] [--json] [--out OUT]` (contract 2.6; cli calls `surfaces.main(opts)`): KIND in
`KINDS`; NAME a label or key form (R7). One match: prints `build(...).text` (Markdown) or, with `--json`,
`json.dumps(to_json(sections), sort_keys=True)`; several: prints the candidate list (key, label, reads_total) in key
order and exits 2; none: exits 1 with `no <kind> matches '<NAME>'`. Nothing is written under OUT (no cache file; the
e1e107c module cache `_CTX` is replaced by an `functools.lru_cache(maxsize=4)` keyed by
`(os.path.normcase(os.path.realpath(out)), the mtime_ns of every stamp)`, so a rerun invalidates it:
REVIEW-DATA-DOCS-136). `--top` overrides every list size; `--top all` sets every size to None.

Text layout: `# <kind> <label> (<key name> <key>)`, the `entity_id` (`gene:col:<col>`, `drug:drug_rank:<r>`,
`dd:dd:<dd>`, `line:line:<l>`), then each Section as `## <title>`, its k-of-N line, a Markdown table (stored column
names as headers; values with `common.fmt_num(x, 6)`; q via R8; `Flags` column last), its `note`; then the flag legend
(R5) of every id shown; then the cross-reference sections (R1); then the comparisons section (R18). The data dict
holds each section's rows as records with `k`, `n_total`, `path`, `n_nan`, `source`.

### 2.2 Gene sections (`gene_sections(out, col, n)`)
| # | title (definition) | rows and columns | order | N and path |
|---|---|---|---|---|
| G1 | Token | keys/genes: col, token_id, symbol, label, ensembl_id, reads_total, data_digest, gene_key_tie_group, gene_key_tie_size; tables/genes: pooled_cpm, median_line_cpm, n_lines_expressing, n_dd_with_value, flag_ids | one row | - |
| G2 | Pooled response counts over every drug-dose | from gene_dd rows of col: n_dd = D, n with call = +1, -1, 0, n_unscaled with call_unscaled = +1, -1, n with z > 0, z < 0, z == 0, z NaN | one row | `tables/gene_dd.parquet` |
| G3 | Drug-doses with z > 0, by z descending, then dd | dd, drug, dose (labels), conc, lfc, lfc_W0, fold, z, z_unscaled, log10_q_up (R8), call, call_unscaled, n_lines_up / n_lines_with_value, n_lines_up_unscaled, lfc_vs_dmso, lfc_vs_dmso_W0, n_wells, Flags (flag_ids) | z desc, dd | n_total = rows with z > 0; `tables/gene_dd.parquet` |
| G4 | Drug-doses with z < 0, by z ascending, then dd | as G3 with log10_q_down, n_lines_down | z asc, dd | as G3 |
| G5 | Lines, by n_dd_up + n_dd_down descending, then line | line_effects rows of col: line, cell_name, baseline_cpm, expressed, n_dd_with_value, n_dd_up, n_dd_down (+ _unscaled), best_up_dd, best_up_lfc, best_up_z (+ _unscaled), best_up_n_tied, response_sd, response_sd_n; line flags (core `line_cpm_lt_frac_*` at (line, col)) | n desc, line | L; `tables/line_effects.parquet` |
| G6 | Single (drug-dose, line) cells, direction up then down, by stored rank | drug_line_top rows of col: direction, rank, rank_n_tied, dd, line, lfc, z, z_unscaled, pooled_lfc, pooled_z, n_cells_passing, n_tied_beyond | direction, rank | rows stored (TOP_CELLS per direction, tables param); note "all per-line values: tensor/DDL_z.npy" |
| G7 | Vector space | embed/genes row: in_fit, n_responsive_contexts, n_finite_contexts, n_sig_drugdoses (+ _unscaled), line_evidence, vector_norm (+ _unscaled, _with_broad), represented_fraction, n_sig_dd_flagged, n_sig_dd_unflagged, flag_ids; graph/nodes row: module, side_code, arm_code, axis_proj, member_order, degree, x, y, xs, ys (NaN printed as empty with the count) | one row | - |
| G8 | Partners, by relations rank (abs_cos descending, col_b) | gene_relations rows col_a = col: rank, rank_tie_group, col_b, symbol, cos, z_gene, z_ba, rank_ba, mutual_rank, specificity, same_sign_halves, fdr, half_rule_code, lines_shared, lines_jaccard, lineage_p, Flags | rank | of_n; `relations/gene_relations.parquet` |
| G9 | Module M<id> | graph/modules row of the module: n_genes, n_nodes, n_plus, n_minus, mean_cos_within_plus, mean_cos_within_minus, mean_cos_between_arms, arms_opposite, n_dd_with_value, flag_ids; members of the gene's arm first n by member_order (col, symbol, axis_proj) | member_order | n_plus or n_minus; `graph/nodes.parquet` |
| G10 | Module pooled z of M<id>, by value | module_pooled_z[module, :] and _unscaled: first n descending and first n ascending | value, dd | n_dd_with_value; `graph/module_pooled_z.npy` |
| X1 | Cross-reference: identity | reference/genes.parquet row(s) of col: HGNC symbol, name, location, alias symbols, previous symbols, matched_by (as stored), UniProt function text (cut at `xref` characters with "k of N characters") | - | - |
| X2 | Cross-reference: the partners of G8 | xref/crossref/gene_pairs rows of the shown pairs (col_lo, col_hi = sorted): same_chrom, distance_bp, same_strand, string_score, n_shared_sets, shared_hgnc_group, paralogue_identity_max, pseudogene_name_rule; with `--with-suite-lists` (R2) the `suite_name_rule_gene_pairs` columns pseudogene_one_digit_stem, readthrough_name_rule (50-reference-xref 5.1, OBJECTIVITY-15) | G8 order | shown pairs |
| X3 | Cross-reference: published S / G2M lists and fits | xref/effects/genes row: cc_slope_s, cc_slope_g2m, cc_intercept, cc_n_fit, corr_with_s, corr_with_g2m, corr_n_wells (+ _W0); cc_share at the G3 / G4 rows from `xref/effects/cc_share.npy[dd, col]` | - | - |
| X4 | Cross-reference: lists overlapping module M<id> | validation/modules.csv row of the module: per source the list with the smallest p, its p, overlap counts (as stored) | - | - |
| X11 | Cross-reference: arm tokens and lists of module M<id> | validation/arm_gene_list_cos rows of the module's arm tokens: first n["arm_lists"] by mean_cos descending, then the row keys (COMPLETENESS-3) | mean_cos desc, keys | rows of the module; `validation/arm_gene_list_cos.parquet` |
| C | Comparisons | `CV.dossier_section(out, "gene", col, n["comparisons"])` | CV order | CV k of N |

Removed from the gene dossier (REVIEW-DATA-DOCS items): priority and its weights, "known but absent", "novel
candidate", "guilt by association", every direction block, every reading sentence, `_short_why`, `_pair_alert_short`,
`_flag_words`, `_row_alert`, the `noise_rna` selection (a symbol rule; X1 shows the xref name rule as a value).

### 2.3 Drug and drug-dose sections (`drug_sections`, `dd_sections`)
| # | title | rows and columns | order | N and path |
|---|---|---|---|---|
| D1 | Drug | tables/drugs row: drug_rank, drug, is_vehicle, n_doses, n_plates, doses_share_a_plate, max_called, best_dd, best_dd_n_tied, n_doses_active, lowest_active_dose_index; embed/drugs: best_dd, best_dd_n_tied, vector_norm, flag_ids | one row | - |
| D2 | Doses, by conc (dd order) | for each dd of the drug: tables/drugdoses (conc, unit, dose_index, n_wells, plates, n_genes_with_value, n_touching_dd), n_called_by_dose[i] (+ _unscaled), embed/drugdoses (n_sig_genes, n_lines_active, in_fit, vector_norm + twins, flag_ids) | dd | n_doses |
| P1 | Genes with z > 0 at the drug-dose, by z descending, then col | DD_z[dd, :], DD_z_unscaled, DD_lfc, DD_lfc_W0, DD_log10_qup, DD_call from `atlas/effects/` (one row each, `array_rows`), symbol; gene_dd flag_ids of the shown rows (`read_rows` with keys of the shown cols) | z desc, col | genes with z > 0; `atlas/effects/DD_z.npy` row dd |
| P2 | Genes with z < 0 ... | as P1 | z asc, col | as P1 |
| P3 | Modules, by module pooled z | module_pooled_z[:, dd] (+ _unscaled): first n descending and ascending | value, module | finite values; `graph/module_pooled_z.npy` |
| P4 | Lines, by sel_z descending, then line | drug_line_response rows of dd: line, cell_name, measured, n_genes_with_value, n_up, n_down, n_genes, rms_z, rms_z_unclipped, rel_log2, sel_z, log2_rel_abundance, abundance_z, response_strength, response_r, Flags (dd-line flags) | sel_z desc, line | L |
| P5 | Lines, by abundance_z ascending, then line | the same rows | abundance_z asc, line | L |
| P6 | Drug-doses by cos_pooled, by rank | embed/drug_similarity rows of dd: rank, rank_tie_group, other_dd, labels, cos_pooled (+ unscaled, _all, _all_unscaled), cos_contexts (+ unscaled), n_shared_sig (+ unscaled) | rank | of_n; `embed/drug_similarity.parquet` |
| P7 | Plates and wells | tables/drugdoses wells, plates: per well w, plate, slot, slot_row, slot_col, flag_ids (tables/wells) | w | n_wells |
| X5 | Cross-reference: drug annotations | xref/crossref/drugs row (targets, moa-broad, moa-fine, human-approved, clinical-trials, pubchem_cid, chembl_parent, chembl_pref_name, moa_texts, action_types, atc_codes, tahoe_targets, chembl_human_targets, counts) as stored; Tahoe and ChEMBL side by side, no comparison word | - | - |
| X6 | Cross-reference: target genes | P1 / P2 values at the cols of `tahoe_target_cols` and `chembl_human_target_cols` (numbers read from atlas/effects at those cols), first n by col | col | len(target cols) |
| X7 | suite_list:drug_classes | xref/crossref/suite_drug_classes rows of the drug (only R2) | as stored | rows |
| X10 | Cross-reference: organ tests of the drug-dose | xref/genotype/organ_dd rows of the dd: organ, auroc_sel_z, log10_p, log10_q and their twins as stored; first n["organs"] by log10_p ascending, then organ (COMPLETENESS-3) | log10_p asc, organ | rows of the dd; `xref/genotype/organ_dd.parquet` |
| C | Comparisons | `CV.dossier_section(out, "dd", dd, n)` for each dose (drug kind: the dose with `best_dd` of tables first, then the others in dd order) | CV | CV |

A drug dossier renders D1, D2, then P1-P7 and C for every dose in dd order (no dose is chosen by flags:
REVIEW-DATA-DOCS-99, -108); the dd kind renders D1 (its drug), the D2 row of the dose, P1-P7, C, X5-X7, X10.

### 2.4 Line sections (`line_sections`)
| # | title | rows and columns | order | N and path |
|---|---|---|---|---|
| L1 | Line | tables/lines row: line, cell_line_id, cell_name, depmap_id, cellosaurus_id, no_line_id, n_cells, reads_total, data_digest, n_dd_with_abundance, median_response, median_response_uncorrected, n_dd_abundance_flag, n_dd_sel_flag, flag_ids; Cellosaurus link `https://www.cellosaurus.org/<cellosaurus_id>` when the id is not empty (TESTS-231) | one row | - |
| L2 | Tokens by spec = log2(baseline_cpm[col, line] + 1) - median over the other lines of log2(baseline_cpm + 1), descending, then col | col, symbol, baseline_cpm, median other, spec, n_lines_expressing; counts: tokens with baseline_cpm >= 10 (param `specific_min_cpm`), tokens with finite spec | spec desc, col | finite spec; `tables/line_effects.parquet` |
| L3 | Tokens by spec ascending, then col | as L2; counts: tokens with median other >= log2(21) and expressed in >= 0.5 L lines (printed as counts, not cuts) | spec asc, col | as L2 |
| L4 | Drug-doses by abundance_z ascending, then dd | drug_line_response rows of the line (all D): dd, labels, abundance_z, log2_rel_abundance, sel_z, n_genes, response_strength, Flags | abundance_z asc, dd | D |
| L5 | Drug-doses by sel_z descending, then dd | the same rows | sel_z desc, dd | D |
| L6 | Single cells of the line, by abs(z) descending, then col, dd | drug_line_top rows with line = l (`read_rows(columns=[col, line, dd, direction, rank, lfc, z, z_unscaled, pooled_z])`, filtered by line) | abs z desc, col, dd | rows of the line |
| L7 | Components, by line_response_vectors[line, j] | j, value, component_line_rank[line, j]: first n descending and ascending of K | value, j | K; `embed/line_response_vectors.npy` |
| X8 | Cross-reference: genotype records | xref/genotype/lines row (recorded, n_records, n_genes_recorded, organ, n_organ_texts) and records.parquet rows of the line as stored; a line without a record prints `no record` | as stored | n_records |
| X9 | Cross-reference: genotype definitions and units of the line | xref/genotype/definitions rows and units rows with the line in `alt_lines` or `cmp_lines` (geno_unit, unit_class, n_alt, n_cmp, testable, side of the line, `n_q_lt_<kind>`, `n_q_lt_<kind>_strat`); per unit the first n["units"] `response/` rows by log10_q ascending, then col (col, D, D_uncorrected, T, T_unscaled, log10_p, log10_q), k of N (COMPLETENESS-3; LOOKUPS-EXPLORER-202) | geno_unit; rows log10_q asc, col | units of the line; G per unit; `xref/genotype/units.parquet`, `xref/genotype/response/` |
| X10L | Cross-reference: organ groups of the line | xref/genotype/organ_groups rows of the line's organ (group_kind, group, organ, counts, chi2, log10_p_chi2 as stored) | as stored | rows; `xref/genotype/organ_groups.parquet` |
| C | Comparisons | `CV.dossier_section(out, "line", line, n)` | CV | CV |

### 2.5 Memory, time, Windows
- Gene dossier: one row group of gene_dd (`256 x D x 120 B` = 35 MB at REAL_DIMS), one of line_effects, drug_line_top,
  gene_relations (each < 5 MB), the keys tables (G x 100 B = 6 MB), the gene's comparisons rows (CV reads by keys).
  Drug-dose dossier: six arrays rows of G float32 (1.5 MB), drug_line_response rows of the dd (L), drug_similarity
  row group. Line dossier: line_effects columns col, line, baseline_cpm of every row (G x L x 10 B = 31 MB) pivoted to a
  G x L float32 (12.5 MB); drug_line_top columns of every row (G x 2 x TOP_CELLS x 24 B = 45 MB). Peak below 0.4 GB
  for every kind; time below 10 s at REAL_DIMS (measured in `test_scale --dossier`, request harness, 13.2).
- Windows: no file written; maps closed by `array_rows`; output printed through `sys.stdout` with
  `errors="replace"` when the console encoding cannot encode a character (a `?` replaces it; the count of replaced
  characters is the last line).

### 2.6 Deletions and the review remainder
surfaces-base deletes the files of 0.1 and nothing else; cli has no `review` command (contract 2.6). The remainder
`tahoemap/review/__init__.py` (imports `os`), `verify.py` (imports `tools`) and `tools.py` (imports `common.urlopen`
and `review_dir`; it imports `dossier` only inside `tahoe_lookup`, tools.py:701) stay importable until vault deletes
them in round 6: their module-level imports resolve; `tools.py:701` imports the deleted `dossier` inside
`tahoe_lookup`, reported LEGACY by `test_contract.imports_resolve` until vault deletes `tools.py` in round 6 (contract
7.2; FEASIBILITY-1). `test_surfaces_rules.review_remainder_imports` imports the three modules (fails on an
ImportError) and checks that `imports_resolve` reports `tools.py:701` as LEGACY and no FAIL in them; `tahoe_lookup`
is not called by any remaining code (`vault.py` uses `verify` names only).

---------------------------------------------------------------------------------------------------------------------
## 3. Package `vault` (round 6): stage `vault`, `tahoemap/vault.py`

### 3.1 Interface, inputs, parameters
`run_stage(out, opts) -> dict`, `need(dims, opts) -> Need`, `VERSION = 10`, `CONTRACT = "2.0.0"`. Options read:
`site_url` (links to the explorer; `links.site_url`), `with_suite_lists` (only as recorded by xref / validate info:
R2), `memory_gb`, `top` is not read (vault list sizes are params). Inputs (R10; all through `surfaces` section builders
and readers): keys tables; `tables/` (genes, gene_dd, line_effects, drug_line_top, drug_line_response, drugdoses,
drugs, lines, plates, wells, plate_dose_groups, info.json); `embed/` (genes, drugdoses, drugs, drug_similarity,
gene_vectors.npy, drugdose_vectors.npy, components.parquet, component_gene_rank.npy, line_response_vectors.npy);
`relations/gene_relations.parquet`; `graph/` (nodes, modules, module_pooled_z.npy, module_line_spread.npy);
`atlas/effects/` (W2.npy, W1.npy, wells.parquet, plate_offset.npy, build_info) for plate notes; comparisons through
`comparisons_view`; `reference/genes.parquet`, `xref/crossref/*`, `xref/effects/*` through
`xref_registry.read(consumer="tahoemap.vault")`; `validation/` (modules.csv, module_organs.parquet,
arm_gene_list_cos.parquet, info.json) and `xref/genotype/*` only through the sections of
`tahoemap/surface_parts/validate_genotype.py` (X4, X8-X11), which validate-genotype writes in the same round 6: vault
uses them from its round-6 amendment step on (contract 8.2 forbids a dependence on the other package of its round);
until then those sections print `0 of 0 rows: validate not converted` (FEASIBILITY-3);
`flags` registry and the flag files of every stage (`flags.read_set`, `flags.ids_column` columns as stored).

Params (`schema_parts/vault.py` `PARAMS`, display sizes; e1e107c constants kept by value): `vault_n_pred` 5,
`vault_n_glance` 3, `vault_n_single` 3, `vault_n_drugs` 15, `vault_n_partners` 12, `vault_n_near_drugs` 8,
`vault_n_genes_dose` 12, `vault_n_line_list` 12, `vault_n_own_level` 15, `vault_n_mod_drugs` 10, `vault_n_members` 15,
`vault_n_similar` 10, `vault_n_units` 12, `vault_n_organs` 12 (X9, X10; COMPLETENESS-3), `vault_home_modules` 12, `vault_genes_per_folder` 1000, `vault_names_per_index` 5000,
`vault_max_text` 500 (characters of a registry text before `... (k of N characters)`), canvas: `canvas_span` 3000,
`node_w` 180, `node_h` 50, grid 200 x 70. Removed constants: `N_CANDIDATES`, `ARM_NAMES`, `E_MIN` (deprecated name,
VAULT-55), every rule fallback (`LINE_Z_FALLBACK`, the fold cut, the cell-cycle defaults: VAULT-54, -55).

### 3.2 Output files (FileSpecs in `tahoemap/schema_parts/vault.py`, stage `vault`, package `vault`)
All Markdown notes: kind `md`, `text_rule = "labels_mapped"` (labels replaced by keys before comparing: entity names
in titles, links and cells map through the keys tables), `flag_text_marks = ("Flags:", "Flags")`, `xref_text_marks =
("Cross-reference:", "Xref")`, row order as written (every list ordered by R4, so the text is comparable).

| path (under `vault/`) | kind | rows / content | key |
|---|---|---|---|
| `Home.md` | md | run facts (stage versions and options from stamps; no times, no absolute path: VAULT-163, -164), counts (G, tokens with reads, D, DR, L, P, N, modules), flag tallies by id over every stage (`info.json["flag_tallies"]`), the largest `vault_home_modules` modules by n_genes (k of N), links to Indexes and How to read | - |
| `How to read this vault.md` | md | generated: one section per note kind listing its sections with their Section titles and column definitions from `schema` FileSpecs; the flag legend of every id in the registry (R5; each legend line starts `Flags:`, inside `flag_text_marks`; OBJECTIVITY-3); the param values; the vehicle rule as a `Vehicle:` line (R16); no hand-written reading text (VAULT-40, -169..-174) | - |
| `Genes/G<NN>/<name>.md` | md | one note per token with `reads_total > 0` and `gene_key_tie_size == 1`; NN = `col // vault_genes_per_folder` (2 digits); sections 3.3 | col |
| `Genes/tie groups/T<col>.md` | md | one note per gene_key tie group of size > 1 (col = the group's first member); lists every member (col, token_id, symbol, ensembl_id) and the sections 3.3 of the first member; the zero-read tie group's note shows `no_reads_in_source` and its member count | gene_key_tie_group |
| `Drugs/<name>.md` | md | one note per drug: surfaces D1, D2, then per dose P1, P2 (n = vault_n_genes_dose), P3, P4, P5 (n = vault_n_line_list), P6 (vault_n_near_drugs), P7, C; X5-X7 last, then X10 per dose (n = vault_n_organs) | drug_rank |
| `Cell lines/<name>.md` | md | one note per line: L1-L7 (n = vault_n_own_level, vault_n_line_list), C, X8, X9 (n = vault_n_units; VAULT-47, -91, -138, -139), X10L (VAULT-117; the line's own section id, request validate-genotype--6); with `--with-suite-lists` the suite blocks of 60-validate-genotype 9.3 keyed by dd (VAULT-08, -115, -121, -167) | line |
| `Plates/<name>.md` | md | one note per plate: tables/plates row; the 8 x 12 grid of slots with the well's drug-dose label and vehicle mark (R16); every well (also wells without a slot, listed under the grid: VAULT-108) with reads_total, umi_total, flag_ids; per plate-dose group: factor, factor_raw (twin), n_drug_wells, flag_ids; per well the median over genes of W2 and W1 (twin) | plate |
| `Modules/M<id>.md` | md | graph/modules row; members by member_order per arm (first vault_n_members, k of N); module pooled z first vault_n_mod_drugs each way (k of N with n_dd_with_value); module_line_spread by value (k of L); X4 (list overlaps, read-sharing counts, chrY counts as one xref block: VAULT-152, -155, -156), the module x organ rows of `validation/module_organs.parquet` (xref; VAULT-117), X11 (arm tokens x lists, first vault_n_members by mean_cos, k of N: VAULT-103, -154) | module |
| `Modules/M<id>.canvas` | canvas | JSON Canvas: one node per member (first `canvas_span` by member_order), placed at graph nodes (x, y) scaled to the canvas; members with NaN coordinates get a text node `x, y: no value` in a column right of the drawing (VAULT-159); colours: two neutral colours by side_code (+1 "1", -1 "2"), legend `colour = side_code` (VAULT-157) | module |
| `Indexes/Genes A-Z <k>.md` | md | every token (G rows) by label then col: label, col, token_id, link to its note or tie-group note, reads_total; `vault_names_per_index` rows per file (VAULT-28, -53, -162) | col |
| `Indexes/Genes by col <k>.md` | md | the same rows by col | col |
| `Indexes/Drugs.md`, `Cell lines.md`, `Plates.md`, `Modules.md` | md | every entity by label (modules by id) with key and link | key |
| `Indexes/Drugs by annotation.md`, `Cell lines by organ.md` | md | cross-reference indexes (R1): xref/crossref drugs `moa-fine` and xref/genotype lines `organ`, each group listing keys and links; headed `Cross-reference:` (VAULT-161) | - |
| `.obsidian/app.json` | json | `{"userIgnoreFilters": []}` (VAULT-175) | - |
| `.obsidian/graph.json` | json | default graph settings with no search filter and `showOrphans: true` (VAULT-176) | - |
| `.tahoemap-paths.json` | json | `generated_by` "tahoemap.vault", `version` 10, `root` "vault", `site_url`, and maps from key (string) to note path: `gene` (all G cols: note or tie-group note), `drug`, `dd` (drug note path + `#` + dose heading anchor), `line`, `plate`, `module` (VAULT-28; read by explorer 6.5 and the map) | - |
| `.tahoemap-manifest.json` | json | every file written: `path` (role label, `label_field = "*"`), `bytes` and `sha256` (role run_fact: digest of a file compared unit by unit elsewhere); `run_id` (role option_record, `option = "*"`; R13, OBJECTIVITY-4) | path |

Stage info (`run_stage` returns; cli stamps): counts per note kind, `name_collisions` (list of `{title, keys}`),
`inputs_absent`, `nan_counts`, `bytes_total`, `files_total`. No `fragments`, `concepts`, `literature`, `direction`,
`review` keys (VAULT-34).

### 3.3 Gene note
1. Frontmatter (YAML): `col`, `token_id`, `symbol`, `label`, `ensembl_id`, `reads_total`, `module`, `arm_code`,
   `n_dd_up`, `n_dd_down` (counts of call = +1 / -1 over every dd), `flags` (map id -> count of set positions
   at the token over every flag file whose level contains `gene`), `xref:` (map: `hgnc_name`, `location`,
   `aliases` from reference/genes.parquet; VAULT-67); `tags: [gene, module/M<id>]` (no tag from a flag: VAULT-66).
2. `At a glance` (numbers only, VAULT-72..-75): G2 counts; the first `vault_n_glance` rows of G3 and G4 (dd, z,
   lfc, Flags) with k of N and a link to the section; the first `vault_n_glance` partners of G8 with k of N; the
   module link `[[M<id>]]` (no label: VAULT-73); the first `vault_n_single` rows of G6 by rank, k of N.
3. Sections G3, G4 (n = `vault_n_drugs`; drug-dose cells link to `[[<drug note>#<dose>]]`), G5 (n =
   `vault_n_line_list`, every line a row: VAULT-92, -94), G6, G7, the prediction table (3.3.1), G8 (n =
   `vault_n_partners`), G9, G10, C, then X1-X4, then the flag legend.
3.3.1 Predicted z (VAULT-63..-65): `pred[dd] = drugdose_vectors[dd] . gene_vectors[col]` (float64 dot of the stored
float32 rows); table of the first `vault_n_pred` drug-doses by pred descending and ascending (ties by dd: R4) with
observed z (gene_dd) and their difference; k of N with N = D and the path `embed/drugdose_vectors.npy`; definition
line `predicted z = dot(drug-dose vector, gene vector) (embed)`.

### 3.4 Names and links (VAULT-20, -21, -23; CORE-12)
`assign_names(out) -> dict[(entity, key), title]`, computed once per run in key order (genes by col, drugs by
drug_rank, lines by line, plates by plate, modules by module): gene title = label (else symbol, else `col <col>`);
drug = drug label; line = cell_name (else `line <line>`); plate = `Plate <plate + 1:02d>` plus ` (tied)` when
`plate_rank_tie_size > 1`; module = `M<id>`. A title is unique when its `common.safe_filename(title).casefold()`
differs from every other note's in the same folder; every note of a clash (all of them, not the later ones) gets the
suffix ` (col <col>)` / ` (drug <r>)` / ` (line <l>)`; the clash list goes to the stage info. `safe_filename` maps
Windows reserved names (CON, PRN, AUX, NUL, COM1-9, LPT1-9) to `_<name>`, cuts to 80 characters and appends the key
suffix when cut. Links are `[[<title>]]` or `[[<title>#<heading>]]`; a link target is found by key, never by a label
match (MAP-147: the map reads `.tahoemap-paths.json`).

### 3.5 Algorithm, chunking, memory and disk
Phase A: names (3.4), keys and label tables, small per-entity tables (genes, drugdoses, drugs, lines, plates,
modules, embed and graph per-token tables), gene_vectors (G x K float32) and drugdose_vectors (D x K). Phase B: gene
notes in col order by row-group blocks of `tables/gene_dd_parts.json` (256 cols): read the block's rows of gene_dd,
line_effects, drug_line_top, gene_relations (`read_rows(key_range=(c0, c1))`), xref gene_pairs rows of the block's
shown pairs, write each note. Phase C: drug, line, plate, module notes. Phase D: indexes, Home, How to read, paths,
manifest; swap `vault.tmp/` to `vault/` (R14).

`need(dims, opts)`: `mem_holds` (GB, REAL_DIMS values): interpreter and libraries 0.25; keys and names `G x 200 B`
(0.013); per-token tables `G x 400 B` (0.025); gene_vectors `G x K x 4` (0.016); gene_dd block `256 x D x 120 B`
(0.035); line_effects block `256 x L x 80 B` (0.001); relations block `256 x RT x 60 B` with RT = relations_top
(0.002 at 100); one plate's W2 and W1 rows `2 x (N / P) x G x 4 B` (0.048); comparisons rows of one entity through CV
(0.02); peak = sum = 0.41 GB. `disk_bytes` = `vault/` files = `n_gene_notes x B_GENE + n_tie_notes x B_GENE + DR x
B_DRUG + L x B_LINE + P x B_PLATE + n_modules x (B_MODULE + B_CANVAS) + 2 x G x 120 B + 0.5 MB`, with `B_GENE =
12,000`, `B_DRUG = 60,000`, `B_LINE = 40,000`, `B_PLATE = 60,000`, `B_MODULE = 15,000`, `B_CANVAS = 60,000` bytes
(measured on the synthetic fixture at `--genes 62713` by `test_scale --stages vault`; the delivery records the
measured means and sets each constant to the mean rounded up to 1,000 B). At REAL_DIMS with n_modules = 235:
0.78 GB. `tmp_bytes = {"tmp:vault.old": <bytes of the current vault/ folder>}` (R14: the old tree is kept until the
swap; 0 on a first run; computed from `opts.out`; FEASIBILITY-5). Files: about G + 700 notes; folders hold
at most 1,000 notes (`Genes/G<NN>`: 63 folders at REAL_DIMS).

### 3.6 Windows hazards (designed in)
Paths: the longest note path `vault/Genes/G62/<80 characters> (col 62712).md` is 115 characters under OUT; with OUT
longer than 140 characters the stage stops before writing with the path length found (MAX_PATH 260 without the
extended-length prefix; Obsidian does not use it). Case-insensitive name clashes are resolved by 3.4. Memory maps of
W1 / W2 are opened per plate inside `open_maps` and closed before the next plate and before the swap (VAULT-62). The
folder swap of R14 is the only write method; when the rename `vault` -> `vault.old` raises `OSError` (an open
Obsidian vault, an Explorer window or a virus scanner holds a handle inside it), the R14 fallback runs: each file of
`vault.tmp/` is moved over its target with `common.replace_file`, files of the old `.tahoemap-manifest.json` absent
from the new one are removed one at a time with `common.remove_file`, `OSError`s are counted per path and listed in
the stage info `swap_fallback_errors` (VAULT-25), and `vault.tmp/` is removed (FEASIBILITY-14). `assert` is replaced by `RuntimeError` (VAULT-24).

---------------------------------------------------------------------------------------------------------------------
## 4. Package `map` (round 7): stage `map`, `tahoemap/html_map.py`

### 4.1 Interface, inputs, parameters
`run_stage`, `need`, `VERSION = 12`, `CONTRACT = "2.0.0"`. Imports at module top: `common`, `keys`, `flags`, `schema`,
`surfaces`, `links`, `xref_registry`; `comparisons_view` lazily (R18); no import of `vault`, `direction_view`,
`mechanisms` (MAP-04, -05). Inputs: keys tables; `graph/nodes.parquet` (coordinates x, y, xs, ys, xm, ym, xsm, ysm,
module, side_code, arm_code, axis_proj, member_order, degree, flag_ids), `graph/edges.parquet`,
`graph/modules.parquet`, `graph/module_pooled_z.npy` (+ `_unscaled`), `graph/info.json`; `relations/
gene_relations.parquet`; `embed/genes.parquet`, `embed/gene_unit.npy` (tour), `embed/singular_values.npy`;
`tables/genes`, `gene_dd`, `line_effects`, `drugdoses`, `drugs`, `lines`, `drug_line_response`, `info.json`;
`validation/modules.csv`; xref through `xref_registry.read(consumer="tahoemap.html_map")`: `reference/genes.parquet`
(identity, function text), `xref/crossref/gene_pairs.parquet` (STRING, distance), `xref/crossref/dds.parquet`
(annotations), suite tables only with R2; `vault/.tahoemap-paths.json` (links, when present).

Params (`schema_parts/map.py`): `map_n_partners` 15, `map_n_drugs` 8, `map_n_lines` 5, `map_n_mod_drugs` 10,
`map_n_members` 15, `map_n_search` 14, `map_fn_chars` 110, `map_inline_max_mb` 20, `map_part_max_mb` 45,
`map_palette` (the e1e107c 20 colours by module number: MAP-11), physics (AN-25, unchanged): alphaMin 0.002,
alphaDecay `1 - 0.002 ** (1 / 300)`, vDecay 0.4, rep 30, spr 1, centre 0.03, theta2 0.64, s0 30, pushLen 6, dmin2 4,
MAXD 52; jiggle LCG seed 7, placement seed `mulberry32(1234 + n)`, tour seed 20261109 (constants: MAP-100);
neighbourhood max 300 genes; physics defaults: evidence filter "every relation" (MAP-95), min abs(cos) 0 for
relation edges and the graph's own edges unfiltered (MAP-96). Removed: `MOD_Z` (MAP-07), `LINE_Z_FALLBACK` (MAP-08),
`N_DIR`, `WARN_MB` as a warning-only limit (MAP-135: replaced by the part rule).

### 4.2 Output files (FileSpecs in `schema_parts/map.py`, stage `map`, package `map`)
| path | kind | content |
|---|---|---|
| `map/gene_map.html` | html | the page: CSS, script, the data block `<script id="tm-data" type="application/json">` when the data are at most `map_inline_max_mb` MiB, else `<script src="gene_map_data/part_<NN>.js">` tags in part order; `text_rule = "exact"` for the shell; flag marks `tm-flag`, xref marks `tm-xref` |
| `map/gene_map_data/part_<NN>.js` | js | `TAHOE_MAP_PART(<NN>, <json>);`, each at most `map_part_max_mb` MiB; parts split at key boundaries of the data object (genes arrays split by col ranges) |
| `map/gene_map_data/index.json` | json | parts: NN, bytes, sha256, the data keys and col ranges each holds |

The page data `D` (one JSON object; R15 coding; INNER_SPECS per key, columns as below; order col asc unless stated):
- `stamp`: map version, `run_id`, bytes per part, `genes_total` (G), `genes_drawn` (finite x), `genes_searchable` (G),
  counts per key, `inputs_absent`, `thresholds` (the thresholds in effect of every flag id shown; role `flag_record`
  in the map's INNER_SPECS, OBJECTIVITY-3), `site_url`, `explorer_base`
  (written as a separate key `explorer_base` that the explorer replaces by key, not by regex: 6.5).
- `genes` (G rows, col order): col, label, symbol, token_id, x, y, xs, ys, xm, ym, xsm, ysm (float32 rounded to 3
  significant digits for drawing; NaN -> null, not drawn: MAP-87, -88), module, side_code, arm_code, axis_proj,
  degree, pooled_cpm (3 significant digits; null for NaN: MAP-54), n_dd_up, n_dd_down, n_dd_z_pos,
  n_dd_z_neg, n_dd_z_zero, n_dd_z_nan (MAP-67), flag_ids (codes into `flag_list`), in_fit, n_responsive_contexts.
- `partners` (per col: the first `map_n_partners` relations rows by rank): col_b, cos, z_gene, same_sign_halves,
  fdr (2 significant digits), half_rule_code (codes 0-2 as relations; 3 = "pair not in relations" for a graph edge
  without a relations row: MAP-37), flag ids; `of_n` (MAP-39: N = of_n of relations, not the rows on the map).
- `drugs` (per col: first `map_n_drugs` gene_dd rows with z > 0 by z desc, dd, and with z < 0 by z asc, dd): dd, lfc
  (3 significant digits), lfc_W0, z, z_unscaled, log10_q (of the sign's test), call, lfc_vs_dmso, flag ids; counts as
  G2 (MAP-14, -57, -69, -70).
- `lines` (per col: every line ranked by (n_dd_up + n_dd_down desc, response_sd desc, line), first `map_n_lines`):
  line, n_dd_up, n_dd_down (+ _unscaled), best_up_dd, best_up_z (+ _unscaled), best_up_lfc, best_down_*, expressed,
  line flag ids; N = L (MAP-58, -73..-76).
- `modules` (per module): n_genes, n_plus, n_minus, mean_cos_between_arms, arms_opposite, colour index, top members
  per arm (first `map_n_members` by member_order, k of n_plus / n_minus: MAP-24), drug-doses ranked by
  module_pooled_z (first `map_n_mod_drugs` descending and ascending over every finite value; N = n_dd_with_value:
  MAP-07), with `_unscaled`, flag ids; name `M<id>` (MAP-23); xref fields: per source the best list and p from
  validation/modules.csv (R1).
- `edges` (graph/edges.parquet, unordered pairs col_a < col_b): col_a, col_b, cos, half_rule_code; counts: rows,
  pairs with both ends drawn, pairs with an end not drawn (MAP-35, -36).
- `tour`: axes 0..A-1 of `embed/gene_unit.npy` rows of drawn tokens, int8 quantised: `q = round(v / s * 127)`, `s` =
  max abs per axis; the stamp records `s` per axis, NaN rows counted and left out of the tour (not set to 0: MAP-33);
  axis names `axis <a> (<var %>)` with var % = S[a]^2 / sum S^2 (MAP-31).
- `dd` (D rows): drug_rank, label, conc, unit, is_vehicle, n_wells (MAP-108, -115); `lines_meta` (L rows): cell_name,
  cell_line_id; `drug_meta` (DR rows): label.
- `flag_list`: id, level, stage, rule (with thresholds in effect), template (R5; MAP-28); `xref`: per col the identity
  fields and the function text first `map_fn_chars` characters plus `(k of N characters; references left out: r)`
  (MAP-17), STRING score as an int 0-1000 (MAP-45), distance_bp; per dd annotation fields (R1, R2).
- `vault`: per entity key the note path from `.tahoemap-paths.json` (MAP-147); `explorer_base`.
Not written: `lit`, `lit_v`, `dir`, direction keys, `why` code -2 for absent rows (MAP-60: a token without an
embed/genes row gets code -3 "no embed row"), `novel` (MAP-49, -50), `cap` notes.

### 4.3 Page rules (JS in the page; owned with html_map.py)
Panels list rows in the embedded order with `k of N` (R3); flag ids as `tm-flag` chips with `flags.render`
texts from `flag_list` (template filled in JS with the record fields embedded beside the id); one neutral row marker
(R5); cos sign colours: two neutral colours (`#1f77b4` cos > 0, `#ff7f0e` cos < 0, grey `#999` cos == 0 after rounding
to the shown precision, the same in panels and edges: MAP-90, -91); headings by definition ("Partners, by relations
rank (abs cos)", "Drug-doses with z > 0, by z", MAP-140); search: label prefix, then symbol, then token id, the
dropdown's last line `14 of N matches` (MAP-144, -145); URL hash `#col=<col>` (labels accepted on input: MAP-53);
help texts HOWTO_MAPS / HOWTO_PHYS generated from the params and the graph info numbers (MAP-142, -143); no HOWTO_DIR.
The interaction checks ui#6 (pin) and ui#7 (sign switch animation) move to `test_map` (TESTS-223).

### 4.4 Algorithm, memory, disk
Phase A: keys, nodes, modules, edges (all G rows; small). Phase B: per row-group block of 256 cols: gene_dd rows
(`read_rows(key_range)`), line_effects rows, relations rows; the per-col lists are computed with numpy (lexsort by
value and key) and appended to column buffers (MAP-71: no whole-table pandas read). Phase C: tour (`gene_unit` rows of
drawn tokens, read in blocks inside `open_maps`, closed before writing: MAP-32). Phase D: JSON encoding per data key
(`json.dumps(separators=(",", ":"), allow_nan=False)` after R15 coding, MAP-132), parts split by size while encoding
once (MAP-137), write parts then the page (R14).

`need`: mem_holds 0.25 (interpreter) + genes columns `G x 30 x 8 B` (0.015) + partner buffers `G x map_n_partners x
24 B` (0.023) + drug buffers `G x 2 x map_n_drugs x 32 B` (0.032) + line buffers `G x map_n_lines x 40 B` (0.013) +
gene_dd block `256 x D x 120 B` (0.035) + tour `G x A x 4 B` with A = 64 (0.016) + JSON text of the largest key
(`G x 900 B` = 0.056, twice while encoding: 0.113) = 0.50 GB at REAL_DIMS. `disk_bytes` = `G x 1,050 B + D x 120 B
+ n_modules x 2,500 B + n_edges x 22 B + 1.2 MB` (page shell); at REAL_DIMS with 235 modules and 0.6 M edges: 0.08
GB in 2 parts (constants measured as for the vault by `test_scale --stages map`, MAP-135). `tmp_bytes =
{"tmp:map.old": <bytes of the current map/ folder>}` (R14; 0 on a first run; FEASIBILITY-5).

### 4.5 Windows hazards
`replace_file` with its retry for the page and each part (MAP-136); `gene_unit.npy` map closed (MAP-32); no process
warnings filter (MAP-133); part file names are ASCII; the page opens from `file://` (script tags with relative src).

---------------------------------------------------------------------------------------------------------------------
## 5. Package `lookups` (round 7): `tahoemap/query.py`

### 5.1 Commands and options
`query.main(opts)` (cli `LOOKUPS`): `gene NAME`, `drug NAME`, `line NAME`, `pair A B`, `module ID`, `similar NAME`,
`signature --up A,B,... [--down C,...] [--lines L1,...]`. Options (`schema_parts/lookups.py` `OPTIONS`, `result=()`,
`recorded=()`): `--top N|all` (existing, default 15: every list's n; CORE-128), `--wide` (dest `wide`: no column
dropped for width and no text cut; also implied when stdout is not a tty: LOOKUPS-EXPLORER-07, -08), `--single-lines`
(dest `single_lines`: the gene report adds G6 with n = top; LOOKUPS-EXPLORER-32), `--json` (dest `json`: the Sections
as JSON, R15). Help texts (cli.py:7-9, 115-122) state definitions only (CORE-129: "signature: drug-doses ranked by
score = mean clipped z over the up genes minus over the down genes, with the null p of SIG_NULL random sets").
Output: `surfaces.to_console(sections, width=shutil.get_terminal_size().columns, wide=opts.wide)`: a column dropped
for width is named under the table (`2 of 9 columns left out for width: conc, lfc_W0; --wide shows them`); a cut text
ends with `... (k of N characters)`. Writes nothing (CORE-134). Exit codes as 2.1.

Params (`PARAMS`, display or method constants of the look-ups; read with `schema.param`): `specific_min_cpm` 10.0
(counted, not a cut: L2), `n_similar` 10, `sig_null` 1000, `sig_clip` 10.0, `sig_show` 25, `sig_p` 0.01 (count of
rows with p <= sig_p printed), `sig_lines_top` 5, `pair_min_n` 5 (the per-line Pearson r needs n >= 5 finite pairs).
Removed: `PAIR_Z`, `DEPLETE_Z` (printed from the tables registry threshold `abundance_z_max` of `dl_abundance_z_le`:
LOOKUPS-EXPLORER-47), `LINE_Z_FALLBACK` (the cut is `tables/info.json["line_z_threshold"]`; an absent key prints
`per-line cut: not recorded (tables/info.json)`: LOOKUPS-EXPLORER-14), `SHORT_POOLED`, `UNTRUSTED`, `SET_SOURCES`,
`DMSO_MIN`, `N_DIRECTION`, `NOISE_RNA_RE` use (deprecated name of core, released by this package).

### 5.2 Reports
| command | sections (1.1 builders) | notes |
|---|---|---|
| gene | G1-G5, G7, G8, G9, G10 (n = top), G6 with `--single-lines`, X1-X3 (identity, partners' xref, S / G2M fits: corr_with_s, corr_with_g2m printed for every gene: LOOKUPS-EXPLORER-29), X4, C | a name of several tokens lists every match (col, token_id, label, reads_total; k of N, all with `--top all`: -18) and exits 2; the user gives `col:<col>` |
| drug | D1, D2, P1-P7 per dose (every dose; P1/P2 n = top), X5-X7, C | `similar` rows are P6 |
| line | L1-L7, X8, C | genotype as recorded (LOOKUPS-EXPLORER-54) |
| pair | the G8 row of (a, b) and of (b, a) from relations (stored values, bit-equal: -59), half_rule_code, fdr; when (a, b) is not stored: cos computed from `embed/gene_unit.npy` rows (float64 dot of float32 rows, as relations 3.4.1 computes it; the function is imported from `relations`), its rank among a's cosines (count of abs cos above it + 1, ties counted: REVIEW-DATA-DOCS-88), `fdr` from `relations/fdr_curve.csv` by `relations.fdr_at` (imported); per-line agreement: Pearson r of DDL_lfc[a, dd, l] and DDL_lfc[b, dd, l] over every dd with both finite, per line, n >= pair_min_n, and the same over the drug-doses of embed's fit set (twin pair: -63); pooled r over every dd and over the fit set; the gene flags at the shared dds from gene_dd flag_ids (not recomputed: -60); X2 row; C (`CV.pair_rows`) | the e1e107c direction pair block is deleted (-61) |
| module | G9 and G10 for the module; all members by member_order with `--top all` (module 0: "60 of N" and all with --top all: -64); module_line_spread by value; X4 | labels only in X4 (-65) |
| similar | P6 for a dd (or for each dose of a drug); without embed: `0 of 0 rows: embed not run` (-05) | rows in stored rank order |
| signature | 5.3 | - |

### 5.3 Signature scoring (LOOKUPS-EXPLORER-67..-72)
Input: up set U and down set W of cols (resolved by R7), z = `atlas/effects/DD_z.npy` (D x G float32), read for the
columns needed only: U, W and the null pools. Score per dd: `s[dd] = mean over g in U with finite z of clip(z[dd, g],
-sig_clip, sig_clip) - mean over g in W with finite z of clip(...)` (an empty side contributes 0 and is printed as
`0 of |W| measured`); n_up_measured[dd], n_down_measured[dd] printed (-69). Null: `sig_null` random pairs of sets
(U', W') with |U'| = |U|, |W'| = |W|, each member drawn without replacement from the decile pool of its query gene
(deciles of `tables/genes.parquet` pooled_cpm over the tokens with finite pooled_cpm, ties by col; -68), rng =
`np.random.default_rng(keys.label_free_seed("query.signature", *sorted(U), -1, *sorted(W)))` (-72); null scores per
dd computed on one float32 clipped copy of the needed columns (-67); `p[dd] = (1 + #(null s >= s[dd])) / (1 +
sig_null)` for s > 0 rows and with <= for s < 0 rows. Output: rows with s > 0 by (p asc, s desc, dd), first
`sig_show`; rows with s < 0 by (p asc, s asc, dd), first `sig_show`; k of N each; count of rows with p <= sig_p;
per row: dd, labels, s, p, n_up_measured, n_down_measured, n_called among U and W; per-line view (`--lines`): the same
score on DDL_z[g, dd, l] for the given lines (sig_lines_top rows per line). Headings: "score > 0" / "score < 0" (-71).
Memory: needed columns `D x (|U| + |W| + pool) x 4 B`; with the pool all tokens of the query deciles (at most G):
`D x G x 4 B` = 0.28 GB, one clipped copy (0.28 GB), null scores `sig_null x D x 8 B` (0.009): 0.6 GB at REAL_DIMS.

### 5.4 Memory, time, Windows
Each report reads at most one row group per partitioned table per entity plus the rows of 2.5; the signature 5.3.
Peak below 0.7 GB, time below 15 s for every command at REAL_DIMS (`test_scale --lookups`, request harness). Windows
console: text encoded with the console encoding and `errors="replace"`; the count of replaced characters printed last
(LOOKUPS-EXPLORER-74). `np.errstate` local (R12: -73).

---------------------------------------------------------------------------------------------------------------------
## 6. Packages `explorer-data` and `explorer-app` (round 8; FEASIBILITY-10)

The first attempt's package explorer-export is split in two with the data format as their interface (contract 7.1,
7.3): `EXPLORER_PATHS` (6.2), the parts and their `INNER_SPECS` (6.3) and the `d/*.js` meta files (6.3).
- **explorer-data** (lands first): 6.1, 6.2, 6.3, 6.5, 6.7, 6.8, 6.9, `docs/explorer-data.md` (6.6), the deletion
  of `direction.py` / `direction_view.py`, `schema_parts/explorer_data.py`, `tests/test_explorer_rules.py`. Its
  acceptance runs on the fixture OUT with the e1e107c pages (the pages read only `d/paths.js`, `d/volumes.js` and the
  parts; a page error is reported by explorer-app's test, not by this one).
- **explorer-app** (lands second): 6.4, `docs/explorer.md` (6.6), `schema_parts/explorer_app.py` (a marker module),
  `tests/test_explorer_app.py` (browser and JS checks: the JS part of `test_contract.one_definition`, routes, flag
  texts, the path scheme read from `d/paths.js`). Its tests run on the explorer-data fixture OUT (contract 8.2).

### 6.1 Stage `explorer` (`tahoemap/explorer.py`): interface, inputs, constants
`run_stage`, `need`, `VERSION = 5`, `CONTRACT = "2.0.0"`; options: `site_url`, `data_url`, `line_dd` (`--line-dd`,
default off: the y/ volume), `pages_max_mb` (905), `memory_gb`. Imports: `common`, `keys`, `flags`, `schema`,
`surfaces`, `links`, `tsf_reader`, `xref_registry`; `comparisons_view` lazily (R18); no `direction`, `direction_view`,
`mechanisms` private names (LOOKUPS-EXPLORER-109: `mechanisms.drug_name_keys` is public), `validate`, `embed`,
`graph`, `relations` imports for docs (column docs come from `schema`: -120). Constants kept (LOOKUPS-EXPLORER-77):
`BUCKET = 16`, `ZLIB_LEVEL = 6`, `PAGES_MAX_MB = 905`, `FILE_WARN_MB = 50`, `FILE_MAX_MB = 95`, `MAX_ENTRIES =
1000`, `MAX_PATH = 80`, `SELF_CHECK_EVERY = 97`; new `DATA_VOLUME_MAX_MB = 4500` (a GitHub repository stays below
5 GB); removed `DG_PER_SHARD`, `FLAG_CHUNK`, `FLAG_WORDS`, `CC_CLEARED_RE`, `ARRAY_DOCS` / `EXTRA_DOCS` /
`_REL_DOCS` prose (column docs are the FileSpec definitions: -79, -80, -116, -117, -155), `CITATION` (read from
`common.CITATION`: -114). `LINE_CHUNK` becomes the block size of 6.7.

Inputs (R10): every file the vault reads (3.1) except the vault notes; plus `tensor/DDL_lfc.npy`, `DDL_lfc_W0.npy`,
`DDL_lfc_raw.npy`, `DDL_z.npy`, `DDL_z_unscaled.npy`, `tensor/well_counts.npy` and the line centre and scale arrays
(per-line values), `atlas/effects/DD_*.npy` (pooled arrays, every twin), `atlas/effects/W1.npy`, `W1_raw.npy`,
`W2.npy`, `position_effect.npy`, `Z.npy`, `Z_unscaled.npy`, `position_n_donors_used.npy`, `plate_base.npy`,
`plate_offset.npy` (well and plate values; COMPLETENESS-1), the files of COMPLETENESS-2 listed in 6.3 (atlas,
tables, embed, relations, xref, xref/genotype and validation files), `graph/module_line_z.npy` (+ `_unscaled`, not `module_scores.npy`: space
9.2), `comparisons/*` through `comparisons_view` readers, `validation/report.md` (shown as text), the docs listed in
6.6, `vault/.tahoemap-paths.json`, `map/gene_map.html` (copied into the web volume with its `explorer_base` key set: 6.5).

### 6.2 Volumes and the path scheme (`EXPLORER_PATHS`, `schema_parts/explorer_data.py`; CORE-136, LOOKUPS-EXPLORER-214)
```python
EXPLORER_PATHS = {
  "format": "TSF1", "bucket": 16, "data_volume_max_mb": 4500, "web_max_mb": 905,
  "file_max_mb": 95, "file_warn_mb": 50, "max_entries": 1000, "max_path": 80,
  "kinds": {   # kind: (pattern, key, volume family)
    "g":  ("g/{b // 100:02d}/{b:04d}.js", "b = col // 16", "data"),
    "x":  ("x/{col // 1000:02d}/{col:05d}.js", "col", "data"),
    "p":  ("p/{dd // 100:02d}/{dd:04d}.js", "dd", "data"),
    "y":  ("y/{dd // 100:02d}/{dd:04d}.js", "dd", "data_dd"),
    "l":  ("l/{line:02d}.js", "line", "data"),
    "m":  ("m/{module // 100:02d}/{module:04d}.js", "module", "data"),
    "dr": ("dr/{drug_rank:03d}.js", "drug_rank", "data"),
    "pl": ("pl/{plate:02d}.js", "plate", "data"),
    "cs": ("cs/{cset // 100:03d}.js", "cset // 100", "data"),
    "xg": ("xr/g/{b // 100:02d}/{b:04d}.js", "b = col // 16", "data"),
    "xd": ("xr/dr/{drug_rank:03d}.js", "drug_rank", "data"),
    "xl": ("xr/l.js", "-", "data"),
    "xm": ("xr/m.js", "-", "data"),
    "xs": ("xr/suite/{name}.js", "suite list name", "data"),   # only with with_suite_lists (R2)
    "xu": ("xr/u/{geno_unit // 100:02d}.js", "geno_unit // 100", "data"),   # COMPLETENESS-2, -3
    "xv": ("xr/v/{name}.js", "validation table name", "data"),           # COMPLETENESS-2
    "meta": ("d/{name}.js", "name", "web"),
    "search": ("d/search/{k:02d}.js", "k = col // 4096", "web")}}
```
`links.data_path(kind, key) -> str` formats a pattern; the JS `TM.path(kind, key)` (00_util.js) reads the same record
from `d/paths.js` (written from `EXPLORER_PATHS`, no second copy in JS: -214). Keys are the `keys.py` indices
(col, dd, line, module, drug_rank, plate, cset), which are label-free ranks (CORE-136).

Volumes: `web` (app, `d/*.js`, search shards, the map page, docs) at most `web_max_mb` MiB; data files go to the data
family: the data files sorted by path are cut into consecutive volumes `data_1`, `data_2`, ... each at most
`data_volume_max_mb` MiB (a file never spans two volumes); `--line-dd` y/ files go to `data_dd_1`, ... the same way.
`d/volumes.js` (`TAHOE_VOLUMES([...])`) lists per volume its name, first path, last path, files, bytes, sha256 of its
MANIFEST.tsv; the loader finds a path's volume by binary search on the first paths. `d/hosts.js` lists a base URL per
volume (`--data-url` with `{volume}` substituted; default `https://raw.githubusercontent.com/<owner>/<repo>-<volume>/
main/`); the local layout is `OUT/explorer/<volume>/`. The size guard (LOOKUPS-EXPLORER-77) moves web parts named in
`MOVES` (now: search shards beyond the first, `d/files.js` parts) to `data_1` when the web volume is above
`web_max_mb`; nothing is dropped; a file above `file_max_mb` is split by rows into `<path>.part<k>.js` (TSF1
`part` meta) before it is written, so no file is refused by GitHub.

### 6.3 Data files (kind `tsf`, `INNER_SPECS` per part; every part's columns are the stored columns of its source
FileSpec, with role, dtype and definition copied from `schema` at build time)
| kind | parts (source; rows) |
|---|---|
| g (16 cols) | `gdd` (tables/gene_dd: every (col, dd) of the bucket, columns of 2.2 of 20-tables except labels; float32 exact; flag_ids as codes into `d/flags.js`); `gene` (tables/genes, embed/genes, graph/nodes rows); `le` (tables/line_effects: every (col, line)); `dlt` (tables/drug_line_top rows of the cols); `rel` (relations rows with col_a in the bucket, every stored row); `relb` (rows with col_b in the bucket: projection of `rel`, LOOKUPS-EXPLORER `PROJECTIONS` kept); `gedge` (graph/edges rows with an end in the bucket); `cmp` (comparisons rows with target or set gene in the bucket, every kind, via `CV.gene_rows(..., n=None)`: every row, numbers only: -93) |
| x (1 col) | per-line arrays of the token: `lfc`, `lfc_W0`, `lfc_raw`, `z`, `z_unscaled` (D x L, float16 from tensor DDL_lfc, DDL_lfc_W0, DDL_lfc_raw, DDL_z, DDL_z_unscaled; `ddl_value_clipped_float16` count in meta); per-well arrays of the token `w1`, `w1_raw`, `w2`, `position_effect`, `z_well`, `z_well_unscaled` (N float32 from atlas/effects W1, W1_raw, W2, position_effect, Z, Z_unscaled), `position_n_donors_used` (N int16), `counts` (N int64 from tensor/well_counts.npy); `plate_base` (P x L float32 from atlas/effects/plate_base.npy), `plate_offset` (P float32), `line_center`, `line_scale`, `line_scale_source` (L, from tensor); `poseff` (atlas/effects/DD_poseff.npy column of the token, D float32), `n_cells` (D x L int16 cells of the line at the drug-dose) (COMPLETENESS-1; the e1e107c step B arrays w1, w2, wz, counts, wpu, poseff, plate baselines and offsets are kept) |
| p (1 dd) | pooled arrays of the drug-dose over every token: `lfc`, `lfc_W0`, `lfc_raw`, `z`, `z_unscaled`, `log10_p_up`, `log10_p_down`, `log10_q_up`, `log10_q_down`, `log10_q_up_unscaled`, `log10_q_down_unscaled`, `call`, `call_unscaled`, `poseff` (G each, float32 / int8, from atlas/effects rows; COMPLETENESS-1, R9); `ddrow` (atlas/effects/drugdoses and tables/drugdoses rows of the dd: replicate_r, context means and maxima, n_sig_genes and twins as stored); `ddpairs` (tables/dd_pairs rows with the dd on either side); `dlr` (tables/drug_line_response rows of dd); `sim` (embed/drug_similarity rows of dd, every one of D - 1); `wells` (wells of dd); `cmp` (cells, selectivity, level_dd rows of dd via CV) |
| y (1 dd) | per-line arrays of the drug-dose: lfc, z (G x L float16) (`--line-dd` only) |
| l (1 line) | tables/lines row; line_effects baseline_cpm and expressed of every token (G); module_line_z and _unscaled at the line (n_modules x D float32); module_line_spread; drug_line_response rows of the line (D); the well x line arrays of atlas/effects at the line: `A`, `A2`, `zA`, `zA_uncorrected`, `VA`, `beta`, `beta_uncorrected`, `rcor`, `rcor_uncorrected`, `beta_n` (N each; COMPLETENESS-2); `cmp` (sets with the line on a side) |
| m (1 module) | graph/modules row; members (every token of the module by member_order); module_pooled_z (+ _unscaled) over D |
| dr (1 drug) | tables/drugs, embed/drugs rows; drug_dose_pairs rows of the drug |
| pl (1 plate) | tables/plates row; wells of the plate (tables/wells, atlas wells, W1 and W2 medians over tokens per well); `wrows` (atlas/effects/wells rows, atlas/effects/composition_shift rows of the plate's wells, atlas/sample_map.csv rows, atlas/well_position_check.csv rows); `wpairs` (tables/well_pairs rows of the plate); the plate's rows of atlas/effects `plate_scale_gene.npy`, `plate_ratio_gene*.npy`, `slot_median.npy` (G each); plate_dose_groups rows; plate_pairs rows (COMPLETENESS-2) |
| cs (100 sets) | comparisons/line_sets rows (sizes, sides, member lines) via CV |
| xg, xd, xl, xm, xs, xu, xv | cross-references (R1) through `xref_registry.read(consumer="tahoemap.explorer")`: xg = reference/genes rows of the cols, xref/crossref/gene_pairs rows of the bucket's stored partner pairs, read_sharing_pairs rows of the cols, xref/effects/genes rows, list_members rows of the cols, and the `cc_pred`, `cc_pred_W0`, `cc_share`, `cc_share_W0` columns of the cols (D each); xd = xref/crossref/drugs and dds rows of the drug, drug_target_members, drug_pairs rows of the drug's drug-doses, drug_target_comparisons rows of the drug's classes; xl = xref/genotype/lines, organs, records, definitions; xm = validation/modules.csv, module_organs, enrichment, arm_gene_list_cos, module_classes rows of the module and xref/effects/modules, module_drugdoses, module_covariates rows of the module; xs = suite tables (R2); xu (100 units) = xref/genotype/units rows, cset_records rows, and per unit the `response/` and `baseline/` rows (G) and the `cells/` and `selectivity/` rows (D) of `xref/genotype/` (COMPLETENESS-2, -3); xv = validation/sets, set_pairs (by list), classes, drug_class_check, unit_list_tests, metrics.json, xref/genotype/organ_groups, organ_dd (one file per table) |
`d/` meta files (web): `core.js` (dims, run_id, stage versions and options, parameters of every stage from
`info.json["parameters"]`, the per-line cut from tables info with its source: -87, -122, -154; module list from
graph info; counts per source table for the self-check), `flags.js` (registry entries of every id that occurs:
id, level, stage, rule, template, thresholds in effect (role `flag_record` in its INNER_SPECS, so inert modes
compare it as flag text; OBJECTIVITY-3); the code table of flag id sets: -78, -101, -139), `paths.js`,
`volumes.js`, `hosts.js`, `files.js` (every input file mapped: source, part, rows; a file not shown by any part is
listed with its bytes, OUT path and the reason, the only accepted reason being R19's size rule: -95, COMPLETENESS-2),
`embed.js` (embed/components, contexts, broad_components and embed/drugdoses rows), `fdr.js` (relations/fdr_curve.csv
rows; COMPLETENESS-2), `docs.js` (column docs from FileSpec definitions; the docs texts of 6.6), `keys.js` (labels by key: genes label,
symbol, token_id; dds; drugs; lines; plates), `search/<k>.js` (label, symbol, token_id per col: numeric entities only;
xref search terms in `xr/search.js`, loaded when the user ticks "search cross-references": -88, -144).
Not written: `d/below.js` (-89), `d/groups.js`, `d/dg/` (-93), `d/val.js` (-94: its numeric parts move to `xm` and
`xv`, suite parts to `xs`), `FLAG_WORDS`, the `clean` bit (-101), the direction reference rows (-110), the review inventory entries
(-81, REVIEW-DATA-DOCS-378).

### 6.4 Pages (`explorer_app/`)
Rules R1-R8 apply to every page. Specific changes (each item in section 14): q from log10_q (00_util `TM.q`); flags as
ids with `flags.js` templates; one neutral flagged-row marker; the Cross-reference tab / drawer on gene, drug, dd,
line and module pages loads `xr/` files; no Direction tab, arrows, grades, groups or their search type (70_route,
80_gene, 81_drug, 83_line, 84_misc, 60_search); the comparisons view: one tab "Comparisons" on gene, dd and line pages
listing the `cmp` part rows (numbers, k of N, sortable; columns from `docs.js`); heatmaps tiled in canvases of at most
16,384 px (40_heat: -141); scatter axes by loops (50_plot: -142); the pooled-r helper reads per-bucket `x` data, not a
G x D file (-174); tables: a rank column with tie groups (30_table: -137); CSV file names `<name cut to 72>-<8 hex of
sha256(name)>` when cut (90_csv: -216); errors: every missing part has its error box (20_load: -136), the unreachable
host message includes `hosts.error` (-134); constants only from `d/core.js` meta, a missing constant shows an error
box (-154); the About page lists, from `core.js` counts, every source table with "rows shown of rows in source" and
every remaining upstream cap (e.g. `relations_top`) as k of N (-149). New page blocks (explorer-app):
- gene page tab "Wells": the per-well arrays of the `x` part (w1, w1_raw, w2, position_effect, z_well,
  z_well_unscaled, position_n_donors_used, counts) by plate grid (8 x 12 slots per plate), every one of the N wells
  (wells without a slot listed under the grid), the vehicle wells marked by the one neutral marker and the
  `tm-option` vehicle line (R16); plate_base and plate_offset per plate beside the grid (COMPLETENESS-1);
- gene page block "Genotype units": the unit rows of the token read from `xu` (D, D_uncorrected, T, T_unscaled,
  log10_p, log10_q per unit, by log10_q ascending, then geno_unit; k of N), numbers as stored; the page computes no
  group mean (COMPLETENESS-3; LOOKUPS-EXPLORER-172, TESTS-195);
- line page: records, definitions and units from `xl` and `xu` with their numbers; no "natural knockout" column
  (LOOKUPS-EXPLORER-202); pages read `validation/unit_list_tests` and, with the option, `validation/line_controls`
  rows from `xv` / `xs` by key (DIRECTION-140);
- About page tab "Validation": the `xv` tables, each with its FileSpec column docs.

### 6.5 `links.py`, `tsf_reader.py`, vault and map links
`links.py` (CORE-135..-137): `GENE_TABS = ("overview", "drugs", "lines", "corr", "partners", "comparisons", "baseline",
"xref", "downloads")`; routes `gene(site, key_or_label, tab, sub)` emit `#/gene/col:<col>` when given an int and
`#/gene/<label>` otherwise; the page resolves a label to keys (R7) and shows the candidate list when it names several
tokens or is empty; `dd(site, dd)`, `drug(site, drug_rank)`, `line(site, line)`, `module(site, m)`, `pair(site,
col_a, col_b)`, `browse`, `search`, `files`, `home`, `map_gene`; `group` and the arrows browse are removed;
`data_path(kind, key)` (6.2); `vault_note(base, path)` takes the path from `.tahoemap-paths.json` by key.
`tsf_reader.py` keeps TSF1 (`unwrap`, `blob`, `decode`, `read_shard`, `main`) and adds `read_path(root, kind, key)`
(volume by `d/volumes.js`, path by `EXPLORER_PATHS`) and `read_part(root, kind, key, part)`; `main` prints parts with
their INNER_SPECS column roles. The map page copy in the web volume has its `explorer_base` key replaced through the
JSON object (`D["stamp"]["explorer_base"] = base`, re-encoded), not by a text regex.

### 6.6 Docs (`docs/explorer.md`: explorer-app; `docs/explorer-data.md`: explorer-data)
Rewritten from section 9 (the pages part in `docs/explorer.md`, the data part in `docs/explorer-data.md`): what each page shows (sections by definition), the path scheme (`EXPLORER_PATHS` table
generated into the doc by `tests/test_explorer_rules.py::docs_paths`, which fails on a mismatch), the TSF1 format,
volumes and hosts, every part with its source FileSpec, the measured sizes at real width (filled by integration from
`docs/real-size.md`, DIRECTION-144 pattern), the cache budget of 20_load (300 MiB, measured peak from the browser
test: -133). No direction, review, concept or "novel" text (REVIEW-DATA-DOCS-245..-273).

### 6.7 Steps, chunking, memory, disk
A keys, meta and names; B gene blocks of 256 cols (16 buckets): read gene_dd, line_effects, drug_line_top, relations,
comparisons rows of the block (`read_rows(key_range)`), DD_* column slices `[:, c0:c1]` and tensor slabs
`DDL_*[c0:c1]` and the well arrays `W*[:, c0:c1]` inside `open_maps` (closed after the block: -97), write g/, x/, xg/
shards; C drug-dose files p/ in
blocks of DB drug-doses (rows `DD_*[d0:d1, :]`); D line, module, drug, plate, set files; E web meta and the map copy;
F (`--line-dd`) y/ files in blocks of DDB drug-doses (`DDL_*[:, d0:d1, :]`, DDB from `common.chunk_size(memory_gb,
bytes_per_unit = G x L x 4 x 3, n_units = D, fixed_gb = 0.4, share = 0.5)`: -113); G checks (row counts per source
part equal the source rows; documented columns; limits; self-check of every 97th data file and every web file: -123,
-124); swap (R14: -125).
`need`: mem_holds 0.30 (interpreter, zlib) + keys and names `G x 300 B` (0.019) + block B: gene_dd `256 x D x 120 B`
(0.035), DD column slices `256 x D x 4 B x 12` (0.014), tensor slabs `256 x D x L x 4 B x 5` (0.290; lfc, lfc_W0,
lfc_raw, z, z_unscaled), well slices `256 x N x 4 B x 7` (0.010), encoded shards of the block `256 x B_GENE_DATA x 2`
(0.230), comparisons rows `256 x 160 x 60 B` (0.002) + block C: `DB x G x 4 B x 14` with DB = 16 (0.056) = 0.96 GB
at REAL_DIMS (COMPLETENESS-1); with `--line-dd`, step F holds `DDB x G x L x 4 B x 3` set by
chunk_size to `0.5 x memory_gb`. `disk_bytes` = `G x B_GENE_DATA + D x B_DD_DATA + L x B_LINE_DATA + n_modules x
B_MOD_DATA + web`, with `B_GENE_DATA = 284,000`, `B_DD_DATA = 2,300,000`, `B_LINE_DATA = 4,000,000`, `B_MOD_DATA =
40,000` bytes and web = `G x 120 B + 6 MB + map page bytes` (constants measured by `test_scale --stages explorer` at
`--genes 62713` and set as in 3.5): 17.8 + 2.6 + 0.2 + 0.01 + 0.1 = 20.7 GB at REAL_DIMS before the COMPLETENESS-1
and -2 parts. Those parts add (uncompressed bytes; the estimate takes 0.6 of them, the zlib ratio the current
`B_GENE_DATA` implies for the x part, and `disk_bound` takes them whole):
- x part, per token: `N x (6 x 4 + 2 + 8) B + P x L x 4 B + 3 x L x 4 B + 2 x D x L x 2 B` = 45,696 + 2,800 + 600 +
  226,400 = 275,496 B, so `B_GENE_DATA = 450,000` (estimate; bound 559,496): +10.4 GB (bound +17.3 GB);
- p part, per dd: `G x 21 B` (lfc_raw, two unscaled q, call_unscaled, two p) = 1,316,973 B, so `B_DD_DATA =
  3,090,000` (bound 3,616,973): +0.9 GB (bound +1.5 GB);
- the COMPLETENESS-2 parts (ddrow, ddpairs, wrows, wpairs, l arrays, xu, xv, xg / xm additions, embed.js, fdr.js):
  `B_EXTRA = 0.6 x` the sum of their source files' `disk_bytes` (read from the source stages' `need(dims)`), bound the
  sum itself: +3.4 GB (bound +5.6 GB; `xref/genotype/` 4.33 GB of it).
`disk_bytes` = 28.2 + 3.5 + 0.2 + 0.01 + 0.1 + 3.4 = 35.4 GB at REAL_DIMS (`disk_bound` 45.1 GB) in 8 data volumes;
with `--line-dd` + `D x G x L x 2 x 2 B x 1.07` (15.2 GB) in 4 data_dd volumes. `tmp_bytes = {"tmp:explorer.old":
<bytes of the current explorer/ folder>}` (R14; 0 on a first run; FEASIBILITY-5). These figures replace the
docstring's 16,643-gene sizes (-75, -126); `test_scale --stages explorer` measures them.

### 6.8 `tahoemap/export.py` (not a stage; writes only under DEST)
Results export `tahoe export DEST`: `FOLDERS = ("vault", "map", "tables", "validation", "comparisons", "graph",
"relations", "embed", "reference", "xref", "stages")` (direction out, comparisons, reference and xref in: -219,
-220); `FOLDER_STAGE` the same names; `DESCRIBE` texts: each folder by its files and the FileSpec definitions (no
reading words: -220); no review branch, lock or skip list entry (-218, TESTS-198, -199); files above `MAX_MB` (95 MiB)
are split by `split -b` style parts `<name>.part<k>` with a `MANIFEST.tsv` row per part and a `<name>.join.txt` naming
the parts and the sha256 of the whole (CORE-130), or listed as left out with size and reason when `--no-split` is
given; skipped temporary files counted (`k files skipped (temporary or system files)`: -224); the atlas rest listed
`6 of N` with the full list in MANIFEST.tsv (-225); text files above `SCRUB_MAX_BYTES` scrubbed by streaming
(-227); `max(..., default=0)` (-236); unreadable files counted and the free-space check fails when any (-237);
`stage_version` import errors recorded in the export report (-229); sha256 in 1 MiB blocks.
Explorer export `tahoe export DEST --explorer`: copies or hard-links `OUT/explorer/<volume>/` to `DEST/site` and
`DEST/data_<k>` (`FOLDER` / `DATA_REPO` generated from `d/volumes.js`: repositories `<repo>-data-<k>`,
`<repo>-data-dd-<k>`); refuses an explorer that is not complete, self-checked and of this run (-232); publish scripts
`publish.ps1` / `publish.sh` loop over the volumes, push to the fixed refspecs `HEAD:refs/heads/main` (data) and
`HEAD:refs/heads/site` (pages) in batches of `BATCH_BYTES = 1.5e9` (one commit and one push per batch; resumable by
batch), guard `rec["parts"].get("data")` in both scripts (-238), branch on `git diff --cached --quiet` exit status 1
only (exit > 1 stops: -239); release assets: `atlas/effects/*.npy` files under `ASSET_MAX` and the tensor split per
drug-dose block into assets below 2 GiB (`tensor/DDL_lfc.part<k>.npy` with a header record), hashed only with
`--hash` (-234); `EXPLORER_EXPORT.json` stays in DEST and is never in an upload list (-242).

### 6.9 Windows hazards
Memory maps (6.7) closed before shard writes are swapped; `explorer.tmp` swap with move-back on failure;
`MAX_PATH = 80` characters per volume-relative path (longest `xr/g/39/3919.js`: 15); export: extended-length prefix
`\\?\` for paths above 240 characters and `os.path.normcase` comparisons (-222); file URLs in tests by
`pathlib.Path(p).as_uri()` (TESTS-179); hard-link probe before linking (-233); CRLF never written (`.gitattributes`
`* -text`).

---------------------------------------------------------------------------------------------------------------------
## 7. Analysis description (text for `docs/surfaces.md` sections of the docs package and `docs/explorer*.md`)

The surfaces compute almost nothing; they select, order and show the numbers the stages wrote. Every rule below is
applied to every entity the same way, from counts and the design only (A1), with ties broken by the label-free keys.

1. **What each surface shows.** For a gene token: its read total and data digest, pooled and per-line expression,
   its pooled response to every drug-dose (log2 fold change against the plate's drug-well median of the line, z after
   the plate factor, one-sided BH q, the call; each with its uncorrected twin), its per-line counts, the single
   (drug-dose, line) cells with the largest per-line z, its place in the vector space and the nodal map, its partners
   by cosine, its module, and its rows in the comparisons tables. For a drug-dose: the same quantities from the other
   side (every token), the lines by selectivity and relative abundance, the nearest drug-doses by cosine, its wells and
   plates. For a line: baseline specificity of every token, the drug-doses by relative abundance and by selectivity,
   the strongest single cells, the components. For a module: members by projection, the pooled module z over every
   drug-dose, the per-line spread.
2. **Lists.** A list shows the first k rows of its stated order and says "k of N" and which file holds all N rows.
   The order is a value (stated), then the entity key; rows equal on value share a rank. No flag, threshold or q value
   adds, removes or moves a row.
3. **Flags.** Flags are shown as ids with the registry rule and thresholds in effect; they mark, they never select.
4. **Cross-references.** Annotations (HGNC, UniProt, ChEMBL, Tahoe metadata, STRING, gene sets, genotype records,
   published S / G2M lists) are shown after the numbers in blocks marked Cross-reference. Lists compiled for this
   suite (drug classes, control sets, line controls, the proteasome name pattern) appear only with
   `--with-suite-lists`.
5. **Computed on display.** (a) predicted z of a token at a drug-dose = dot product of the stored drug-dose vector and
   gene vector (embed); (b) baseline specificity of token g in line l = log2(baseline_cpm[g, l] + 1) minus the median
   over the other lines of log2(baseline_cpm + 1); (c) signature score of a drug-dose = mean clipped z (at +-10) over
   the measured up tokens minus over the measured down tokens, with p = (1 + number of the 1,000 expression-decile
   matched random sets scoring at least as high) / 1,001, random sets drawn without replacement with a seed from the
   query's keys; (d) per-line agreement of two tokens = Pearson r of their per-line lfc over the drug-doses with both
   values (n >= 5), over every drug-dose and over embed's fit set side by side; (e) the cosine of two tokens not stored
   by relations is computed by the relations function on the stored unit vectors.
6. **Files.** The vault (Obsidian notes, one per token with reads, one per tie group of identical tokens, one per drug,
   line, plate and module), the gene map (one HTML page with data parts above 20 MiB), the explorer (a static site: a
   web volume and data volumes of at most 4,500 MiB each, TSF1 shards addressed by the keys), and the look-ups and
   dossier (console text, nothing written).

---------------------------------------------------------------------------------------------------------------------

## 8. Tests and acceptance

### 8.1 Rules tests (each `TEST = {"package": <pkg>, "kind": "unit", "required": "land"}`, run on the seed-0 fixture
output of `tests/run_tests.py` and on small frames)
- `tests/test_surfaces_rules.py` (surfaces-base): `kinds` (every KIND builds for the planted entities of
  `tests/synth_plants` chosen by key from the truth file, never by name: TESTS-43, -135); `values_exact` (every number
  in G3/G4/P1/P4/G8 equals its source cell to the float32 bit after `fmt_num` round trip at 9 significant digits in
  `--json`); `orders` (frames with tied values: rank shared, key order, NaN last and counted: R4; TESTS-149 pattern);
  `caps` (k of N text, `--top all` shows N; no flag changes rows: rerun on the inert `random:1` output and compare
  every section's key column); `no_banned_words` (outputs and `surfaces.py` source); `legacy_and_converted` (1.2: on
  the round-2 fixture the legacy readers run; a frame fixture with the converted columns of 20-tables 2.2 runs the
  converted readers; both give the same section titles); `comparisons` (SKIP with reason until comparisons lands, then
  equal to `CV.dossier_section`: contract REVIEW-DATA-DOCS-380); `writes_nothing` (OUT tree hash before and after);
  `review_remainder_imports` (2.6); `cellosaurus_link` (TESTS-231); `cache_invalidation` (REVIEW-DATA-DOCS-136: rewrite
  a stamp, the next build reads the new table).
- `tests/test_vault.py` (vault): `every_token` (paths index has G gene keys; zero-read tie group note lists every
  member with `no_reads_in_source`); `names` (clash fixture with two labels equal after casefold, a reserved name and
  an 85-character label: suffixes and cut as 3.4; CORE-12); `flag_text` (every flag text in notes equals
  `flags.render` output or the id: TESTS-139); `no_review_no_seed` (no file under `tahoemap/review/` or
  `tahoemap/vault_seed/` other than `__pycache__`; no note title of the e1e107c concept notes); `xref_after_numbers`
  (in every note the first `Cross-reference:` line comes after the last numeric section); `suite_lists_off` (no
  `suite_list:` block without the option; with it, blocks present: TESTS-57, -138); `plates` (every well listed,
  wells without slot under the grid; vehicle by `--vehicle` in variant D); `paths_json` (every key of every entity;
  explorer links resolve: LOOKUPS-EXPLORER-152); `stale_cleanup` (a read-only stale file is reported, not raised:
  VAULT-25); `no_mmaps_open` (after run_stage, `surfaces.OPEN_MAPS == 0`).
- `tests/test_map.py` (map): `data_block` (parse `tm-data` / parts as JSON, not by regex: TESTS-119); `flag_text`
  (TESTS-145); `caps` (each per-gene list = first k of the ordered source rows: TESTS-41, -132); `twins`; `no_layout`
  (tokens with NaN x listed with `x, y: no value`, not drawn); `module_names` (`M<id>`); `parts` (a page above
  `map_inline_max_mb` on a forced small limit splits into parts, all loaded by the shell); `browser` (playwright when
  installed, else SKIP with reason: ui#6 pin, ui#7 sign switch: TESTS-223; colour rule for cos = 0); `size_real`
  (in `test_scale`: page plus parts bytes within 10 % + 1 MB of disk_need).
- `tests/test_lookups.py` (lookups): `every_command` on planted keys; `values_exact` (`--json`); `pair_equals_relations`
  (stored pairs bit-equal: -59); `signature_null` (decile pools, no repeat in a set, seed from keys: same p in variant
  K; -68, -72); `columns_named_when_dropped` (-07); `ties` (-45); `writes_nothing`; `top_all`.
- `tests/test_explorer_rules.py` (explorer-data): `paths` (every kind decoded by `tsf_reader.read_path` and by the JS
  scheme in node when installed: LOOKUPS-EXPLORER-214, contract `test_contract.explorer_paths`); `rows_complete` (per
  part, decoded rows == source rows); `flags` (TESTS-157: `d/flags.js` entries equal the registry, every id in data is
  in it); `no_words` (every JS string literal and every page text: R6); `readme_stage_order` (TESTS-202); `volumes`
  (forced `data_volume_max_mb = 1` on the fixture: several data volumes, every file found through `volumes.js`;
  `hosts.js` per volume); `split_large` (a part above a forced `file_max_mb` split and re-joined bit-equal);
  `json_nonfinite` (R15 round trip: -82); `docs_paths` (6.6); `export_lists` (upload lists never name
  `EXPLORER_EXPORT.json`, publish scripts or `batches/`: -242; a changed file with equal size and mtime caught by
  `--force` and by the stamp change: -228; a dropped volume removed: -235); `module_pages` and `flag_texts` (the
  replacements core's retire entries name: 10-core 11); `x_part_units` (decoded x and p parts equal the source arrays
  bit for bit for the planted tokens and drug-doses, twins included: COMPLETENESS-1); `units_reachable` (R19: for the
  merged schema, each unit of a converted FileSpec other than roles run_fact and text maps to an `INNER_SPECS` unit of
  a part, by source path and column, or to a `files.js` entry with the size reason; FAIL otherwise, printing the count
  of units by status: COMPLETENESS-2); `genotype_parts` (decoded `xu` and `xl` rows equal the rows of
  `xref/genotype/units.parquet`, `definitions.parquet` and the unit arrays: COMPLETENESS-3).
- `tests/test_explorer_app.py` (explorer-app; on the explorer-data fixture OUT): the JS part of
  `test_contract.one_definition`, the JS path scheme against `d/paths.js`, flag texts, routes, and the browser checks
  below; `browser_wells` (the Wells tab shows N wells per token with the vehicle mark) and `browser_units` (the
  Genotype units block lists the token's unit rows from `xu`; COMPLETENESS-1, -3).
- `tests/test_vault.py`: `genotype_units_block` (the X9 rows of a line note equal the rows of `xref/genotype/units.parquet`
  and `definitions.parquet` with the line on a side, in the declared order, k of N; COMPLETENESS-3).
- Checks named by section 14 entries (same files and TEST records): `test_vault`: `glance` (TESTS-118),
  `xref_reads` (VAULT-52); `test_map`: `no_literal_rules` (MAP-131); `test_lookups`: `similar` (TESTS-143),
  `line_sel_z` (TESTS-116), `console_replace` (TESTS-215); `test_explorer_rules`: `dims` (TESTS-152),
  `size_projection` (TESTS-153), `exact_pooled` (TESTS-154, -155), `planted` (TESTS-166), `pipeline_links` (TESTS-82,
  -173), `xref_parts` (TESTS-162, SURFACES-N07), `ids_real_width` (TESTS-214), `ties_label_free`
  (REVIEW-DATA-DOCS-272), `page_equals_relations` (LOOKUPS-EXPLORER-173), `stored_calls` (-156), `set_page` (-211).
  Browser checks (in `test_explorer_app`, explorer-app; playwright when installed, else SKIP with the reason; the fixture explorer
  opened from `file://` through `pathlib.Path(p).as_uri()`): `browser_links` (TESTS-175), `browser_routes` (TESTS-182),
  `browser_search` (TESTS-181), `browser_line` (TESTS-187), `browser_xref` (TESTS-188), `browser_similar` (TESTS-191),
  the `browser_*` checks of TESTS-177..-179, -192, -193, `browser_peak` (LOOKUPS-EXPLORER-133, -195: peak memory of
  the heaviest gene, drug-dose and line pages on the 62,713-token scale fixture) and `missing_part`
  (LOOKUPS-EXPLORER-136: each moved part deleted in turn shows its error box).

### 8.2 Acceptance per package (contract 9; commands from the repository root)
| package | commands | expected |
|---|---|---|
| surfaces-base | `python3 tests/test_contract.py`; `python3 tests/run_tests.py --seed 0`; `python3 tests/test_surfaces_rules.py`; `python -m tahoemap dossier gene col:<planted col> --out <fixture OUT>` and the other kinds | no FAIL; RETIRED for the blocks of 10.1; the planted responder's G3 first row is the planted drug-dose with z equal to `DD_z[dd, col]`; every list line has k of N |
| surfaces-base invariance | dossier text of every planted entity on the base and variants R, N, K, P, D, S, X, chunks:min, chunks:7 (`tests/test_invariance.py --dossier`, request harness 13.2), compared with `labels_mapped` | identical after label mapping; the `Vehicle:` line OPTION in D (R16; OBJECTIVITY-2) |
| surfaces-base inert | the same texts in modes blank, random:1, extreme, min_cells | identical after removing `Flags` columns, `Flags:` lines and legends; the flag columns changed in random:1 |
| vault | `tests/test_invariance.py --to vault` (R, N, K, P, D, S, X, chunks:min, chunks:7); `tests/test_inert.py --to vault` (blank, random:1, extreme, min_cells); `tests/test_scale.py --stages vault --genes 62713 --zero-read-tokens 200 --low-read-tokens 200` with `TAHOEMAP_TEST_CHUNKS=min`; `tests/test_vault.py` | `Report.ok()`; every note compared (none uncompared: lesson); RSS <= 1.10 x mem_need + 0.10 GB; bytes within 10 % + 1 MB of disk_bytes; note count = tokens with reads in tie groups of size 1 + tie groups + DR + L + P + modules + indexes |
| map | `--to map` invariance and inert as above; `test_scale --stages map`; `tests/test_map.py` | as vault; page and parts load in the browser test when available |
| lookups | `tests/test_invariance.py --lookups` (every command on planted keys, base and variants, text compared `labels_mapped`); inert modes on the same commands; `tests/test_lookups.py`; `test_scale --lookups` | identical texts; time and RSS within 5.4 |
| explorer-data | `--to explorer` invariance and inert; `test_scale --stages explorer --genes 62713 --zero-read-tokens 200 --low-read-tokens 200`, default and `--line-dd` (contract 9 item 6; FEASIBILITY-11); `tests/test_explorer_rules.py`; `tests/test_export.py` (harness, converted blocks); `python -m tahoemap export <tmp DEST> --explorer` on the fixture | `Report.ok()` for every tsf part (decoded and compared by INNER_SPECS); self-check PASS; `units_reachable` PASS; DEST holds site and `data_<k>` folders, publish scripts name every volume; measured bytes within 10 % + 1 MB of `disk_bytes` and <= `disk_bound` |
| explorer-app | `tests/test_explorer_app.py` on the explorer-data fixture OUT (browser checks with playwright when installed, else SKIP with the reason); `--to explorer` invariance on the page texts | no FAIL; every route opens; the page texts compared `labels_mapped`, the `tm-option` vehicle element OPTION in D |

---------------------------------------------------------------------------------------------------------------------

## 9. Lessons of brief section 4, as designed in
| lesson | where |
|---|---|
| close memory maps before replace / delete (Windows) | R11; vault 3.6 (plates), map 4.4 (gene_unit), explorer 6.7 (blocks B, C, F), lookups 5.3; tests `no_mmaps_open` |
| never a whole D x G float64 array | signature 5.3 float32 one copy; explorer C rows, F blocks by `chunk_size`; dossier array rows only |
| q underflow: print through log10_q | R8 in every package; volcano `-log10_q` |
| no interpretation words in docstrings or README texts | R6, source scans in every rules test |
| direction_view importable / consumers converted | R18 lazy `comparisons_view`; vault, map, query drop their top-level `direction_view` imports in their own round; explorer-data deletes `direction.py` / `direction_view.py` last (round 8); `test_comparisons.legacy_imports` imports them through `importlib` only while explorer-data has not landed, else SKIP (40-comparisons 6.2; FEASIBILITY-2); legacy test blocks importing them are RETIRED by `imports_resolve` (contract 7.2) |
| a folder holding only `__pycache__` counts as absent | `test_vault.no_review_no_seed` and the `test_surfaces_rules` deletion check apply the absence rule of contract 1.10 (a folder whose files all lie under `__pycache__/` is absent) |
| volatile keys exact | R13; vault and explorer manifests carry `run_id`, no times |
| files not compared never count as identical | every surface file has a FileSpec with a text rule or INNER_SPECS (md, canvas, html, js, tsf, json); compare_outputs counts uncompared units as FAIL |
| readers of partitioned tables filter rows by key | R10 (`read_rows` with `keys` / `key_range`) |
| mem_need from the arrays held at once with the smallest chunks | 3.5, 4.4, 6.7 formulas with `TAHOEMAP_TEST_CHUNKS=min` in test_scale |
| registry texts avoid interpretation words; no label glued to a word | R5 (render only), R6 |
| tie-breaks by label-free keys | R4 |

---------------------------------------------------------------------------------------------------------------------
## 10. Retired legacy test blocks (`tests/retire/<package>.txt`)
Format (contract 8.6): `<block id>` TAB `<replacement>` TAB `<until>` TAB `<reason>`. Block ids are those the harness
assigns (`<file stem>::<block name>`); the entries below name each block by its e1e107c location, and the builder
writes the harness id it finds (listed in the delivery). Blocks of harness files marked KEEP in section 14 are not
retired: they must pass on the converted output. A replacement implements the fixed check in the package's own test
file (the harness file is not edited).

| file | block (e1e107c location) | replacement | until | reason |
|---|---|---|---|---|
| surfaces-base.txt | every block that imports `tahoemap.review.dossier`, `runner`, `fake`, `keys`, `history`, `definitions` (checks.py, test_fix_back.py; found by `run_tests.py --seed 0`) | - | - | D3, REVIEW-DATA-DOCS-01..-05 |
| vault.txt | checks.py:1386-1505 `vault_direction` | - | - | TESTS-47 |
| vault.txt | checks.py:1821-1833 (class line) | test_vault::suite_lists_off | - | TESTS-57 |
| vault.txt | test_fix_back.py:349-366 (At a glance) | test_vault::glance | - | TESTS-118 |
| vault.txt | test_surfaces.py:447-541, 765-845 (vault checks by symbol, class line, count bounds, direction tables) | test_vault::every_token, test_vault::suite_lists_off, test_vault::glance | - | TESTS-135, -138, -140, -141, -142 |
| vault.txt | test_surfaces.py vault "no similarity ranking without a pooled signature, 'k of 50 stored'" (space 6.5 conditional) | test_vault::similarity_rows | - | VAULT-119, space 6.5 |
| map.txt | checks.py:500-546 (side panels, cap rule) | test_map::caps | - | TESTS-41 |
| map.txt | test_fix_back.py:62-72 (value marks), :365 (page JSON regex) | test_map::flag_text, test_map::data_block | - | TESTS-111, -119 |
| map.txt | test_surfaces.py:329-369 (line best), :371-437 (decode_dir, map_direction_checks) | test_map::caps, - | - | TESTS-132, -133 |
| map.txt | test_surfaces.py "map: vs DMSO in the drug-dose tables, ... one alert sign on a module card" (space 6.5) | test_map::twins | - | TESTS-150 |
| lookups.txt | checks.py:650-668 (look-up names) | test_lookups::every_command | - | TESTS-43 |
| lookups.txt | checks.py:753-860 (cap rule through direction lists) | test_lookups::caps | - | TESTS-228, CORE-08 |
| lookups.txt | test_fix_back.py:173-187 (selective_by_line parse) | test_lookups::line_sel_z | - | TESTS-116 |
| lookups.txt | test_surfaces.py:699-747 (novelty lines), :847-911 (similar via GR_AGONIST, signature calibration names) | test_lookups::every_command, test_lookups::signature_null | - | TESTS-136, -143 |
| lookups.txt | test_surfaces.py "look-ups: no similarity ranking without a pooled signature; vs DMSO in TOP GENES" (space 6.5) | test_lookups::similar | - | TESTS-147, -148 |
| explorer-data.txt | checks.py:2338-2405 `explorer_pipeline` copy | test_explorer_rules::pipeline_links | - | TESTS-82 |
| explorer-data.txt | test_explorer.py:35-54, 62-110, 145-178, 206-254, 256-314, 338-379, 381-427, 459-484, 569-616, 625-629, 694-761, 112-133 | test_explorer_rules::dims, ::exact_pooled, ::flags, ::rows_complete, ::no_words, ::xref_parts, ::every_token, ::size_projection, ::pipeline_links | - | TESTS-152..-156, -158..-162, -164, -166, -167, -173 |
| explorer-app.txt | test_explorer_browser.py:101-112, 188-281, 476-578, 627-727, 1191-1347, 1349-1460, 1471-1712, 1545/1732/1794/1946 sleeps, 1816, 1905-1931 | test_explorer_app::browser_* (same checks: no copy fallback above 1 GB, `mmap_mode="r"`, picks by key, as_uri, TRIM72-style zero-read token found with `no_reads_in_source`, no direction routes, genetics from xref/genotype, suite parts only with the option, cos values, waits on a page condition, per-gene blocks) | - | TESTS-175, -177..-179, -181, -182, -187, -188, -191..-193, -196 |
| explorer-data.txt | test_export.py:98-100, 135-151, 202-298 | test_explorer_rules::export_lists | - | TESTS-198..-201, -203 |
| explorer-data.txt | test_windows.py:741-742, 823-899 | test_explorer_rules::ids_real_width, - | - | TESTS-214, -215 |
| explorer-data.txt | core's entries `test_explorer_rules::module_pages`, `::flag_texts` (10-core 11) are provided as tests | - | - | 10-core |

---------------------------------------------------------------------------------------------------------------------

## 11. Flags
The five packages register no flag ids and write no flag files: `tahoemap/data/flags/` gets no part from them, and
`docs/flags/` no page. They read every registry entry (`flags.registry()`, `flags.entry`, `flags.read_set`,
`flags.read_mask`, the `flag_ids` columns) and show ids and `flags.render` texts only (R5). Facts that the e1e107c
surfaces computed as marks are shown as the stored values or as the producer's flags:
| e1e107c surface mark | now |
|---|---|
| "other sign vs DMSO" (vault, map, query) | tables `dd_gene_vehicle_ref_sign_differs` |
| bold fold at q < 0.10 and abs(lfc) >= log2 1.2 (vault) | the stored `call` column (effects' rule) |
| "low cells" (vault plates) | core well and drug-dose cell flags (`well_cells_lt_low_same_drug_gt_high`, `dd_cells_lt_other`) |
| "below ambient level", "not truly expressed" | core `line_cpm_lt_frac_pooled_cpm`, `line_cpm_lt_frac_median_line` |
| "position correction uncertain" | core `dd_gene_position_donors_lt_min` |
| "replicated" / evidence categories | relations `half_rule_code`, `same_sign_halves`, `fdr` (values) |
| "selective", "depleted" | tables `dl_sel_z_ge_and_n_genes_ge`, `dl_abundance_z_le` |
| "not on the map", "no layout" | the stored NaN coordinates, printed `x, y: no value` (a value, not a flag) |
| "flagged-only evidence" | space `gene_calls_only_at_flagged_dd` |
| cell-cycle share wording | xref value `cc_share` and the xref flag `vlist_dd_cc_share_rule` by id |
| the zero-read class | core `no_reads_in_source` |

---------------------------------------------------------------------------------------------------------------------

## 12. Schema parts, parameters, options, xref uses, deprecated names, standing requests

### 12.1 Schema parts (each module's existence marks its package as landed)
| module | PACKAGE | FILESPECS / INNER_SPECS | OPTIONS | PARAMS | XREF_USES |
|---|---|---|---|---|---|
| `schema_parts/surfaces_base.py` | surfaces-base | none (writes nothing) | `--json` (dest `json`, result (), recorded (); used by `dossier` and the look-ups) | `dossier_n_<list>` and `summary_n_<list>` for the lists of 1.1 (int, unit rows, definition "rows shown before k of N") | `XrefUse("tahoemap.surfaces", reads=("reference/genes.parquet", "reference/annotations.parquet", "reference/drugs*.parquet", "xref/crossref/*.parquet", "xref/effects/genes.parquet", "xref/effects/cc_share.npy", "xref/genotype/*.parquet"), columns=("*",))` |
| `schema_parts/vault.py` | vault | 3.2 (every path; md text_rule `labels_mapped`; canvas, json) | - | 3.1 | `XrefUse("tahoemap.vault", reads=(the surfaces list), columns=("*",))` |
| `schema_parts/map.py` | map | 4.2 (html, js parts, json index); INNER_SPECS of every data key | - | 4.1 | `XrefUse("tahoemap.html_map", ...)` |
| `schema_parts/lookups.py` | lookups | none | `--wide`, `--single-lines` | 5.1 | `XrefUse("tahoemap.query", ...)` |
| `schema_parts/explorer_data.py` | explorer-data | 6.2-6.3 (web and data volume files by pattern, kinds tsf / js / html / css / md / json / tsv; INNER_SPECS per part); `explorer/manifest.json` (json: every file with its volume, `bytes` and `sha256` role run_fact, the size-guard moves, `run_id` role option_record); each volume's `README.md` (md, text_rule `exact`) and `MANIFEST.tsv` (tsv: `path` role label with `label_field = "*"`, `bytes` and `sha256` role run_fact); `EXPLORER_PATHS` | `--line-dd` (existing), `--data-url` (existing; `{volume}` placeholder), export: `--no-split`, `--hash` | 6.1 constants as params | `XrefUse("tahoemap.explorer", ...)`, `XrefUse("tahoemap.export", reads=("reference/**", "xref/**"), columns=())` (file copies) |
| `schema_parts/explorer_app.py` | explorer-app | none (a marker module; the page files are FileSpecs of `explorer_data.py` by pattern, written by the stage from `explorer_app/`) | - | - | - |
AXES and ENTITIES: none new (surface files use the contract entities). LABEL_RULES: none (name resolution is
navigation, R7).

### 12.2 Deprecated names released (DEPRECATED values naming these packages; deleted by their owners' `--final`)
| owner | name | released by (a `DEPRECATED` value written `explorer-export` elsewhere means explorer-app, the later of the two; contract 7.1) |
|---|---|---|
| core (`atlas_core`) | `MIN_LINES`, `MIN_SIG_BETA`, `PLATE_SCALE_FLAG` | explorer-data |
| core (`atlas_core`) | `NOISE_RNA_RE` | lookups (and surfaces-base: the dossier reads no name rule) |
| core (`tensor`) | `AMB_FRAC`, `measured_mask` | explorer-data |
| core (`atlas_core`) | `E_MIN` | vault |
| core (`tlib`) | `salt_base` | explorer-data (drug pages read `xref/crossref` `salt_words_removed`) |
| core (`common`) | `slot_from_well` 1-based | vault (plates use `wells.parquet` slot, 0-based) |
| contract (`common`) | `cap_keep`, `marked_names`, `has_artifact`, `ARTIFACT_FLAGS`, `CAVEAT_FLAGS`, `FLAG_TEXT`, `ARROW`, `ARROW_ASCII`, `ALERT`, `ALERT_ASCII`, `Q_ZERO`, `stable_seed` | each surface package at its conversion; the last user is explorer-data (`direction.py` / `direction_view.py` deleted) |
| tables (`tables_legacy`, legacy units of 20-tables 6.2) | drug_effects.parquet and the label / flag-text units | vault, map, lookups stop reading them in rounds 6-7; explorer-data in round 8; surfaces-base by its `--final` |
| space (`space_legacy`, units 30-space 6.4) | `module_scores.npy`, nodes `symbol` / `arm`, modules `top_plus` / `drugs_up` ... | vault, map, lookups, explorer-data |
The surface modules define no `DEPRECATED` names of their own, except: `query.parse_top` stays (cli imports it);
`explorer.run_id`, `explorer.assets_sha`, `explorer.refresh_assets` and `OUT/explorer/manifest.json` stay (cli's stale
checks); `links.dd(site, dd)` and `links.site_url` keep their signatures (validate imports them);
`vault.review_fingerprint` is deleted in round 6 (contract VAULT-30 / MAP-119: cli no longer imports it).

### 12.3 Standing request `plan/requests/surfaces-base--final.md` (round 9)
CHANGE: delete the legacy readers of `surfaces.py` (1.2 table, legacy column) and `surfaces.source`; TEST:
`test_surfaces_rules.legacy_and_converted` reduced to the converted path; ITEM: REVIEW-DATA-DOCS-380.

---------------------------------------------------------------------------------------------------------------------

## 13. Dependencies, requests and contract changes

### 13.1 What these packages need from others (all in their specs unless a request is named)
- contract (round 1): `common.cap_rows`, `k_of_n`, `fmt_q`, `fmt_num`, `read_rows`, `write_json`, `replace_file`,
  `remove_file`, `close_memmap`, `chunk_size`, `Need`, `REAL_DIMS`, `is_vehicle`, `vehicle_record`, `CITATION`,
  `BANNED_WORDS`, `safe_filename` (with the collision rule of 3.4: contract change S1); `keys.read`, `top_k`,
  `sort_with_ties`, `label_free_seed`, `tie_rep`; `flags.*`; `schema.spec`, `param`, `landed_packages`;
  `xref_registry.read`; cli `dossier` command and `LOOKUPS`.
- harness (round 1): `test_invariance.py --dossier` and `--lookups` modes, `test_scale.py --dossier` / `--lookups`
  timing, compare_outputs rules for kinds md (labels_mapped), canvas (JSON nodes as multisets by key), html (the
  `tm-data` JSON compared by INNER_SPECS), js parts, tsf (decoded parts by INNER_SPECS) (request
  `plan/requests/surfaces-base--1.md`; contract change S2 if the kinds lack compare rules).
- core (round 2): keys tables, `no_reads_in_source`, line / well / dd flags, `atlas/effects` arrays and their log10
  twins (CORE-06).
- tables (round 3): 20-tables 10.3 (gene_dd, line_effects, drug_line_top, drug_line_response, drugdoses with
  `wells`, `plates`, `top_up_*`, drugs `dds`, `best_dd`, lines, plates, wells, plate_dose_groups, `info.json`
  `line_z_threshold`), flags by id.
- space (round 4): 30-space 9.2 (nodes with NaN coordinates, drug_similarity every pair, half_rule_code, member_order,
  module_line_z float32, `_unscaled` / `_with_broad` twins). Applied as spec input (STATUS: applied (spec input);
  COMPLETENESS-4, FEASIBILITY-9; no amendment): `lookups--1` (30-space 3.1: `relations.pair_cos(unit_a, unit_b) ->
  float` and `relations.fdr_at(curve, abs_cos) -> float`, the formulas of 30-space 3.4.1 / 3.4.4, so the pair look-up
  imports them; LOOKUPS-EXPLORER-59); `vault--1` (30-space 8.1 `no_vault_filter_expectation`: `test_relations_rules`
  drops the e1e107c "the vault filters" expectation; TESTS-94); `map--1` (30-space 7 item 0:
  `docs/vector-space-and-nodal-map.md` drops its section on arrows on maps, lines 238-261 at e1e107c;
  REVIEW-DATA-DOCS-343).
- comparisons (round 5): `comparisons_view` (40-comparisons 6.1) with `dossier_section`, `gene_rows(n=None)`,
  `dd_rows`, `line_rows`, `set_rows`, `pair_rows`. No request: `test_comparisons.legacy_imports` imports
  `tahoemap.direction` and `tahoemap.direction_view` through `importlib.import_module` only while explorer-data has
  not landed, else reports SKIP "direction modules deleted by explorer-data" (40-comparisons 6.2; FEASIBILITY-2).
- reference-xref (round 5): `reference/genes.parquet`, `xref/crossref/*`, `xref/effects/*` (50-reference-xref 4.3,
  5.6), `mechanisms.drug_name_keys`, the surface parts `surface_parts/reference.py` and `xref.py` (50-reference-xref
  8.7).
- tables and space: the surface parts `surface_parts/tables.py` (20-tables 11) and `space.py` (30-space 11).
- validate-genotype (round 6): `validation/modules.csv`, `module_organs.parquet`, `arm_gene_list_cos.parquet`,
  `info.json["with_suite_lists"]`, `xref/genotype/*` and the surface part `surface_parts/validate_genotype.py`
  (60-validate-genotype 9.3); the vault uses that part from its round-6 amendment step (3.1; FEASIBILITY-3). The
  dispositions of 60-validate-genotype 11 that assign work to vault and to the explorer (VAULT-08, -47, -91, -103,
  -115, -117, -121, -138, -139, -152, -154, -155, -156, -167; LOOKUPS-EXPLORER-172, -202; TESTS-195; DIRECTION-140)
  are designed here in 2.2-2.4 (X9-X11), 3.2, 6.3 (`xu`, `xv`, `xm`) and 6.4, and listed in 14.9.
- docs (round 4): writes the surfaces paragraphs of README.md, DESIGN.md, method.md, quick-start.md from section 7
  of this spec (spec input; REVIEW-DATA-DOCS-164..-343 dispositions name the paragraphs).

### 13.2 What later packages get
- integration (round 9): `docs/real-size.md` receives the measured sizes of 3.5, 4.4, 6.7 and the dossier / look-up
  timings; applies `surfaces-base--final`.

### 13.3 Contract changes (S1 - S6): applied in 01-contract.md
- S1 (`common.safe_filename(name, max_len=80)` and `common.unique_names(titles, keys)`): C3.1.6.
- S2 (compare rules of the surface kinds md, canvas, html, js parts, tsf; a surface file without a rule is a FAIL):
  C5.6.4.
- S3 (`Param.kind = "display"` for display parameters of non-stage modules): C5.1, C5.9.
- S4 (cli's explorer stale check reads `surfaces.run_id` through `explorer.run_id`): C3.6.
- S5 (`test_contract.lookups_write_nothing` covers `dossier` with every KIND and `--json`, on a read-only copy of
  OUT): C10 (CORE-134).
- S6 (one option record for several commands: `Option.commands`): C5.1, C2.7.
- Also contract text now: the surface parts (C6.2, FEASIBILITY-3), `common.SWAP_STAGES` and the `tmp:<folder>.old`
  disk key (C2.8, C3.1.1; FEASIBILITY-5), the LEGACY / RETIRED rule of `imports_resolve` (C7.2; FEASIBILITY-1, -2),
  the explorer split (C7.1, C7.3; FEASIBILITY-10), role `option_record` with `Col.option = "*"` for `run_id` (C5.1,
  C5.3, C5.6.3; OBJECTIVITY-2, -4), `option_text_marks` (C5.1, C5.6.4; OBJECTIVITY-2), the README thresholds section
  as flag text (C5.8; OBJECTIVITY-3).

---------------------------------------------------------------------------------------------------------------------

## 14. Dispositions
Every item routed to this area, in audit order. "Finding" is the audit's statement; "Change" is exactly what the
package does (rule names R1-R18 and section numbers of this file).


### 14.1 Core audit (9 items)

#### CORE-08 — UNCAP — package `surfaces-base`
- Finding: cap_keep keeps extra non-alert rows beyond the top n (`tahoemap/common.py:342-352`).
- Change: `surfaces.cap(order, n)` (1.1) is the only cap the five packages use: `common.cap_rows` on the declared order plus `common.k_of_n(k, N, path)`; the e1e107c callers (query `_capped`, html_map `cap_keep`, vault, dossier) are converted in their own rounds and stop calling `common.cap_keep` (deprecated, contract 3.7; deleted by `contract--final`). Test `test_surfaces_rules::caps` on the inert `random:1` output.

#### CORE-09 — UNCAP — package `surfaces-base`
- Finding: marked_names picks names by alert mark and appends marks to names (`tahoemap/common.py:355-366`).
- Change: Name lists (module members, line lists) are the first k by the declared order (R3, R4) with k of N; flag ids go in their own `Flags` column (R5), never appended to a name; `common.marked_names` is not called by any converted surface (`test_contract.ft_scan`).

#### CORE-12 — FIX — package `vault`
- Finding: safe_filename maps different names to one file name without notice (`tahoemap/common.py:285-295`).
- Change: Vault note titles go through `common.unique_names` (contract change S1, 3.4): titles equal after `safe_filename(...).casefold()` all get their key suffix (` (col <col>)`, ` (drug <r>)`, ` (line <l>)`); the collision list goes to the stage info `name_collisions`; export uses the same helper for file names. Test `test_vault::names`.

#### CORE-128 — UNCAP — package `lookups`
- Finding: --top default 15 / 10 cuts look-up lists (`tahoemap/cli.py:115-117`).
- Change: Every look-up list prints `common.k_of_n(k, N, path)`; `--top` default 15 stays (a stated cut) and `--top all` prints every row (5.1); the direction lists are gone with R18.

#### CORE-129 — NUMBERS-ONLY — package `lookups`
- Finding: signature help 'mimic or reverse', 'strongest mimics' (`tahoemap/cli.py:7-9, 118-122`).
- Change: cli help of `signature` (cli.py:7-9, 118-122) reads "drug-doses ranked by score = mean clipped z over the up tokens minus over the down tokens; p from 1,000 expression-matched random sets" (5.1, 5.3); the words mimic / reverse go (request to the contract owner of cli.py text: the help strings come from `schema_parts/lookups.py` `COMMANDS` help fields).

#### CORE-130 — UNCAP — package `explorer-data`
- Finding: --max-file-mb 95 leaves large files out of the export (`tahoemap/cli.py:199-201`).
- Change: `export.plan` splits a file above `MAX_MB` into `<name>.part<k>` files with `<name>.join.txt` (6.8); with `--no-split` every file left out is listed in MANIFEST.tsv and the export README as "k of N files left out" with bytes and reason.

#### CORE-135 — NUMBERS-ONLY — package `explorer-data`
- Finding: direction tab, group and arrows routes (`tahoemap/links.py:34, 157-159, 167-169`).
- Change: `links.GENE_TABS` replaces "direction" with "comparisons"; `links.group` and the arrows browse route are deleted; the comparisons tab route is `#/gene/col:<col>/comparisons` (6.5).

#### CORE-136 — LABEL-FREE — package `explorer-data`
- Finding: explorer data paths follow column and drug-dose order (`tahoemap/links.py:209-218`).
- Change: Data paths come from `EXPLORER_PATHS` formatted with the keys.py indices (col, dd, line, module, drug_rank, plate), which are label-free ranks (contract 3.3.4); `links.data_path(kind, key)` and the JS `TM.path` read the same record (`d/paths.js`); `test_explorer_rules::paths` decodes one file per kind both ways.

#### CORE-137 — KEEP + FIX — package `explorer-data`
- Finding: routes by label fail for empty or shared labels (`tahoemap/links.py:117-185`).
- Change: `links.gene(site, x)` emits `#/gene/col:<col>` for an int and `#/gene/<label>` for a str; the page resolves a label (R7) and shows the candidate list when the label is empty or names several tokens; vault and map links use the key form.


### 14.2 Direction audit (26 items)

#### DIRECTION-116 — DELETE — package `explorer-data`
- Finding: direction_view docstring: 'who probably acts on the gene' (`tahoemap/direction_view.py:1-55`).
- Change: `tahoemap/direction_view.py` is deleted in round 8; its look-ups are `comparisons_view.gene_rows / set_rows / dd_rows / line_rows / pair_rows` (40-comparisons 6.1), whose docstring lists inputs, orders and columns only; surfaces call them through R18.

#### DIRECTION-117 — SCHEMA — package `explorer-data`
- Finding: Five modules import direction_view at top; explorer imports direction for docs (`tahoemap/direction_view.py:66-76`).
- Change: `direction_view` stays importable and unchanged until round 8 (40-comparisons 6.2); vault (round 6), map and lookups (round 7) remove their top-level `from . import direction_view` in their own conversions and import `comparisons_view` lazily (R18); explorer-data removes `from .direction_view import _drug_keys` (explorer.py:2123, 2137; replaced by `mechanisms.drug_name_keys`) and the `direction` import for docs (explorer.py:2512), then deletes both modules; `test_comparisons.legacy_imports` imports them through `importlib` only while explorer-data has not landed, else SKIP (40-comparisons 6.2; no request: FEASIBILITY-2).

#### DIRECTION-118 — SCHEMA — package `explorer-data`
- Finding: KINDS, MIXED, KIND_CAVEATS duplicated from direction.py (`tahoemap/direction_view.py:78-101, 87`).
- Change: `KINDS`, `MIXED`, `KIND_CAVEATS` are deleted with `direction_view.py`; kinds and column definitions of comparison rows come from `comparisons_view.KINDS` and the comparisons FileSpecs (`schema`).

#### DIRECTION-119 — DELETE — package `explorer-data`
- Finding: CAVEAT, GRADE_WORDS, KIND_WORDS, MECH_WORDS interpretation texts (`tahoemap/direction_view.py:104-156`).
- Change: `CAVEAT`, `GRADE_WORDS`, `KIND_WORDS`, `MECH_WORDS` are deleted with the module; no surface holds a copy (R6).

#### DIRECTION-120 — DELETE — package `explorer-data`
- Finding: _SHORT regex labels ('floor', 'off-target possible', 'a lead') (`tahoemap/direction_view.py:159-227`).
- Change: The `_SHORT` regex labels are deleted; a comparison row's flags are ids rendered by `flags.render` from the comparisons registry part (R5).

#### DIRECTION-121 — FIX — package `explorer-data`
- Finding: fmt_q prints q == 0 as '< 1e-45' (underflow) (`tahoemap/direction_view.py:249-262`).
- Change: Deleted with the module; comparison q values are printed by `comparisons_view.row_text` and the surfaces with `common.fmt_q(log10_q=...)` (R8).

#### DIRECTION-122 — DELETE — package `explorer-data`
- Finding: Arrow strings 'A → B' (`tahoemap/direction_view.py:270-287`).
- Change: Arrow strings are deleted; a comparison row prints its set key, sizes, target key and label (R7) and numbers (40-comparisons 6.1 row text).

#### DIRECTION-123 — KEEP — package `explorer-data`
- Finding: source_text '(+k more)' with members kept (`tahoemap/direction_view.py:275-281`).
- Change: The member count stays stated: comparison rows print the set's genes as "k of N" with all N in `comparisons/line_sets.parquet` (CV row text); `source_text` itself is deleted with the module.

#### DIRECTION-124 — DELETE — package `explorer-data`
- Finding: sign_word/sign_text verbs and literal _prog > 10 (`tahoemap/direction_view.py:289-400`).
- Change: `sign_word` / `sign_text` and the literal `_prog > 10` are deleted; signs are the values (R6).

#### DIRECTION-125 — DELETE — package `explorer-data`
- Finding: kind_text parses group description text by regex (`tahoemap/direction_view.py:403-462`).
- Change: `kind_text` is deleted; kind, set key and sizes are structured columns of the comparisons tables read by CV.

#### DIRECTION-126 — DELETE — package `explorer-data`
- Finding: grade legend, caveat header and reason splitters (`tahoemap/direction_view.py:465-547`).
- Change: The grade legend, caveat header and reason splitters are deleted; flags are ids with the registry legend (R5).

#### DIRECTION-127 — UNCAP — package `explorer-data`
- Finding: Reasons without a label truncated to 45 characters (`tahoemap/direction_view.py:550-569`).
- Change: Deleted; registry texts are shown in full in the legend; a cut in a page cell shows `... (k of N characters)` with the full text in the drawer (R3).

#### DIRECTION-128 — NUMBERS-ONLY — package `explorer-data`
- Finding: edge_line / texts print arrows, grades and verdict text (`tahoemap/direction_view.py:572-638, 651-661`).
- Change: `edge_line` / `texts` are deleted; one comparison row prints set, target, contrast D (and uncorrected), T, q (log10), n, flag ids (CV `row_text`).

#### DIRECTION-129 — SCHEMA — package `explorer-data`
- Finding: q_text hard-codes 0.10 (`tahoemap/direction_view.py:641-648`).
- Change: The hard-coded 0.10 goes with the module; a q count printed by a surface uses the q cut recorded in `comparisons/info.json["parameters"]` under the name 40-comparisons 1.4 declares (one definition, read by `common.parameters`); no literal 0.10 in surface code.

#### DIRECTION-130 — NUMBERS-ONLY — package `explorer-data`
- Finding: CONTROLS_CAVEAT prose and grade counts in counts_text / counts() (`tahoemap/direction_view.py:664-705, 1148-1153`).
- Change: `CONTROLS_CAVEAT` and grade counts are deleted; counts by kind and by that recorded q cut come from `comparisons/info.json` with "k of N shown".

#### DIRECTION-131 — UNCAP — package `explorer-data`
- Finding: cap rule shows extra rows chosen by the alert flag (`tahoemap/direction_view.py:708-718`).
- Change: The alert cap rule goes; CV lists the first n rows by its declared order with `common.k_of_n` (40-comparisons 6.1); surfaces never add rows (R3).

#### DIRECTION-132 — LABEL-FREE — package `explorer-data`
- Finding: order() sorts grade first and names last (`tahoemap/direction_view.py:82, 721-733`).
- Change: `order()` is deleted; CV orders by log10_q, log10_p, then the row keys (40-comparisons 6.1), never by grade or name (R4).

#### DIRECTION-133 — FIX — package `explorer-data`
- Finding: Cache key os.path.abspath without normcase/realpath (`tahoemap/direction_view.py:737-760`).
- Change: The cache keyed by `os.path.abspath` goes with the module; `surfaces` caches by `os.path.normcase(os.path.realpath(out))` plus the stamps' mtime_ns (2.1).

#### DIRECTION-134 — DELETE — package `explorer-data`
- Finding: Legacy drug_effect from reading text and _ensure_tiers parsing (`tahoemap/direction_view.py:800-808, 1156-1188`).
- Change: The legacy `drug_effect` text path and `_ensure_tiers` are deleted; CV reads one schema version and stops with "rerun comparisons" on another.

#### DIRECTION-135 — SCHEMA — package `explorer-data`
- Finding: Drug-dose of a target taken by regex from target text as fallback (`tahoemap/direction_view.py:827-853`).
- Change: The regex fallback is deleted; comparison rows carry `dd` keys as columns (comparisons FileSpecs) and surfaces read them.

#### DIRECTION-136 — LABEL-FREE — package `explorer-data`
- Finding: Collapsed row's source chosen by natural name order (`tahoemap/direction_view.py:856-915, 771-772`).
- Change: The collapse by natural name order is deleted; CV lists set members in key order (col / line ascending).

#### DIRECTION-137 — NUMBERS-ONLY — package `explorer-data`
- Finding: _merged writes 'any of them could be the cause' (`tahoemap/direction_view.py:918-989`).
- Change: `_merged` and its sentence are deleted; merged rows do not exist in comparisons (one row per set and target).

#### DIRECTION-138 — NUMBERS-ONLY — package `explorer-data`
- Finding: Look-ups named upstream/downstream 'who probably acts on it' (`tahoemap/direction_view.py:1043-1107`).
- Change: The upstream / downstream look-ups are deleted; CV `gene_rows(as_="target" | "set_gene" | "x" | "y")` answer "rows where the gene is the target", "rows of the set the gene defines", "level pairs with the gene as x / y" in numbers.

#### DIRECTION-139 — SCHEMA — package `explorer-data`
- Finding: group() finds the group record by description text (`tahoemap/direction_view.py:1109-1115`).
- Change: `group()` by description text is deleted; CV `set_rows(out, cset, kind)` joins by the set key.

#### DIRECTION-141 — KEEP — package `explorer-data`
- Finding: Look-up index by symbol and drug name/salt base (`tahoemap/direction_view.py:992-1041, 1191-1211`).
- Change: A name search of comparison rows is `surfaces.resolve` (R7) to keys, then CV by key; it never changes a value. The direction look-up index goes with the module.

#### DIRECTION-146 — DELETE — package `surfaces-base`
- Finding: Doc surfaces: grade-first order, alert cap rule, arrow styles by grade (`docs/direction.md:71-137`).
- Change: `docs/direction.md` is deleted by comparisons; the surface rules it documented (grade order, alert cap, arrow styles) are replaced by R3-R6 and R18, which `docs/comparisons.md` (surfaces part, written by comparisons from 40-comparisons 6.1) and section 7 of this spec state.


### 14.3 Vault audit (158 items)

#### VAULT-01 — NUMBERS-ONLY — package `vault`
- Finding: Docstring and VERSION/constant comments use interpretation words (probable, novel, clean, rough, presumed) (`tahoemap/vault.py:1-162`).
- Change: The vault.py docstring and the VERSION / constant comments are rewritten as: inputs (3.1), note kinds and sections (3.2, 3.3), orders and caps (R3, R4), params with values; one comment line per version naming files or sections added or removed (R6).

#### VAULT-02 — FIX — package `vault`
- Finding: direction_view imported at module top with ~35 names; breaks when comparisons replaces direction (`tahoemap/vault.py:135`).
- Change: `from . import direction_view as DV` (vault.py:135) and every `DV.` use (about 35 names) are removed in round 6; comparisons sections come from `surfaces.comparisons_section` (R18).

#### VAULT-03 — DELETE — package `vault`
- Finding: Top-level import of review.verify fails once tahoemap/review is deleted (`tahoemap/vault.py:145`).
- Change: The `review.verify` import (vault.py:145) goes in the commit that deletes `review/__init__.py`, `tools.py`, `verify.py` (2.6).

#### VAULT-04 — DELETE — package `vault`
- Finding: SEED_DIR, OLD_STUDY_RE text pattern and OLD_STUDY_NOTE callout serve the written layer (`tahoemap/vault.py:165, 191-197`).
- Change: `SEED_DIR`, `OLD_STUDY_RE`, `OLD_STUDY_NOTE` are deleted with `tahoemap/vault_seed/`.

#### VAULT-05 — DELETE — package `vault`
- Finding: Fixed note title "Probable direction" and DIR_NOT_RUN text (`tahoemap/vault.py:215-218`).
- Change: The note title "Probable direction", its fixed name in `assign_names` (vault.py:1680), the graph.json filter entry and `DIR_NOT_RUN` are deleted.

#### VAULT-06 — FLAG — package `vault`
- Finding: Plate-note well flags as hand texts; "failed (excluded)" / "not analysed" wells without values (`tahoemap/vault.py:219, 4795-4815`).
- Change: The plate note lists every well (also failed and unanalysed wells) with reads_total, umi_total, W2 / W1 medians and flag ids (core well flags such as `well_cells_lt_low_same_drug_gt_high`) (3.2); the four hand texts go.

#### VAULT-07 — NUMBERS-ONLY — package `vault`
- Finding: Relations evidence categories printed as alerts instead of halves cos and fdr (`tahoemap/vault.py:221`).
- Change: Partner tables print `same_sign_halves`, `half_rule_code`, `fdr` and the half cosines as stored (relations); the category words go.

#### VAULT-09 — KEEP — package `vault`
- Finding: Registry text cut at 500 characters, with the location of the full text (`tahoemap/vault.py:198, 355, 1776-1785`).
- Change: Kept: registry texts longer than `vault_max_text` (500) end with `... (k of N characters)` and the source file of the full text.

#### VAULT-10 — FIX — package `vault`
- Finding: q == 0 printed as the bound "< 1e-45" instead of the value from log10_q (`tahoemap/vault.py:263-278`).
- Change: q prints from `log10_q*` through `common.fmt_q(log10_q=...)` (R8), e.g. `1e-123`.

#### VAULT-11 — FLAG — package `vault`
- Finding: "other sign against DMSO" flag rule and threshold evaluated in the vault (`tahoemap/vault.py:296-309`).
- Change: The vault computes no sign rule; it shows the tables flag `dd_gene_vehicle_ref_sign_differs` by id (section 11).

#### VAULT-12 — NUMBERS-ONLY — package `vault`
- Finding: Column header "vs DMSO (rough)" carries a quality verdict (`tahoemap/vault.py:2588, 2618`).
- Change: The column is headed `lfc_vs_dmso` with the definition line "lfc + mean plate offset of the vehicle wells (vehicle: <vehicle_record rule>)" and the twin `lfc_vs_dmso_W0` (R9, R16).

#### VAULT-13 — NUMBERS-ONLY — package `vault`
- Finding: Missing TP53 record printed as "presumed wild type" (`tahoemap/vault.py:320-330`).
- Change: TP53 and every genotype field leave the numeric part; X8 prints records as stored or `no record` (validate-genotype 3.3).

#### VAULT-14 — NUMBERS-ONLY — package `vault`
- Finding: cc_share worded as "explains ~N% of this change" (`tahoemap/vault.py:429-460`).
- Change: `cc_share` is an xref value (X3, `xref/effects/cc_share.npy` at the shown rows) printed as `cc_share = 0.60`; the wording goes; the xref flag by id.

#### VAULT-15 — FLAG — package `vault`
- Finding: Flags split into artifact reasons and caveats; the split drives marks and caps (`tahoemap/vault.py:439-460`).
- Change: One `Flags` cell per row lists every id as stored; the legend gives level and rule (R5); no artifact / caveat split, marks or caps from it.

#### VAULT-16 — NUMBERS-ONLY — package `vault`
- Finding: Flag legend words "an artifact flag" / "a caveat, not an artifact flag" (`tahoemap/vault.py:481-490`).
- Change: The legend lists each id shown with its rule and thresholds in effect, level and stage (R5); the two phrases go.

#### VAULT-17 — FLAG — package `vault`
- Finding: Alert mark glued after values in value cells (`tahoemap/vault.py:463-514`).
- Change: Values print bare; ids go in the `Flags` cell (R5).

#### VAULT-18 — UNCAP — package `vault`
- Finding: cap_keep shows alert-dependent extra rows; "strongest without an alert" wording (`tahoemap/vault.py:517-539`).
- Change: Every capped list is `surfaces.cap(order, n)` with k of N and the source path (R3); the "strongest without an alert" text goes.

#### VAULT-19 — KEEP — package `vault`
- Finding: Values rounded in notes and frontmatter (3 significant digits, round 2/3) (`tahoemap/vault.py:235-260, 2292, 4587, 4773`).
- Change: Kept: notes round for reading (`common.fmt_num(x, 3)` in tables, frontmatter numbers rounded to 3 significant digits); each table's note names the source file with the stored values.

#### VAULT-20 — LABEL-FREE — package `vault`
- Finding: Name clashes resolved by order of addition (drug name sort, column order) (`tahoemap/vault.py:543-559`).
- Change: `assign_names` runs in key order (genes by col, drugs by drug_rank, lines by line, plates by plate) and resolves clashes by giving every member of a clash its key suffix (3.4); no addition order.

#### VAULT-21 — LABEL-FREE — package `vault`
- Finding: Duplicate gene labels: lowest column gets the bare name; sym_note first column wins (`tahoemap/vault.py:1702, 1705-1707`).
- Change: Tokens sharing a label all get `<label> (col <col>)` titles (3.4); the sym note lists every token of the symbol by col.

#### VAULT-22 — XREF — package `vault`
- Finding: Gene note folder taken from the annotation chromosome (`tahoemap/vault.py:1380-1390, 1703`).
- Change: The gene note folder is `Genes/G<col // 1000:02d>/` (3.2), a numeric key; the chromosome is an xref field.

#### VAULT-23 — LABEL-FREE — package `vault`
- Finding: Plate numbers parsed from the plate label digits, +100 on clash (`tahoemap/vault.py:1709-1723`).
- Change: Plate notes are `Plate <plate + 1:02d>` with ` (tied)` for a tied plate (keys plate rank); the Tahoe plate label is a field of the note.

#### VAULT-24 — FIX — package `vault`
- Finding: assert used for invariants (removed under python -O) (`tahoemap/vault.py:577, 1683, 1692, 5505`).
- Change: Every `assert` (vault.py:577, 1683, 1692, 5505) becomes `raise RuntimeError(<same message>)`.

#### VAULT-25 — FIX — package `vault`
- Finding: Stale cleanup os.remove/os.rmdir unguarded; manifest written after cleanup (`tahoemap/vault.py:622-646`).
- Change: Stale cleanup removes files one at a time with `common.remove_file` inside `try/except OSError`, lists the paths not removed in the stage info, then writes the manifest (3.6).

#### VAULT-26 — FIX — package `vault`
- Finding: Unreadable inputs silently read as missing (_read_json, _columns, broad except) (`tahoemap/vault.py:650-670, 4022-4027`).
- Change: `_read_json`, `_columns` and the broad excepts are replaced by R10: absent file -> `0 of 0 rows: <stage> not run`; unreadable file -> the stage stops with its error.

#### VAULT-28 — SCHEMA — package `vault`
- Finding: Paths index covers kept gene columns only, not every token (`tahoemap/vault.py:5210-5224`).
- Change: `.tahoemap-paths.json` has an entry for every token (its note or tie-group note), drug, dd, line, plate and module (3.2).

#### VAULT-29 — DELETE — package `vault`
- Finding: Literature-review block: verdicts, STRENGTH ranking, sanitizer, footer (`tahoemap/vault.py:756-1339`).
- Change: The literature-review block (vault.py:756-1339: verdicts, STRENGTH, sanitizer, footer) is deleted with `tahoemap/review`; `review_connections` and `review_fingerprint` are deleted (html_map stops importing vault in round 7: MAP-05; cli no longer imports them: contract).

#### VAULT-31 — DELETE — package `vault`
- Finding: Vault literature methods and Literature sections (`tahoemap/vault.py:1836-2220`).
- Change: The vault literature methods (vault.py:1836-2220) and every note's Literature section are deleted.

#### VAULT-32 — DELETE — package `vault`
- Finding: Literature column in partner tables (`tahoemap/vault.py:2872-2953`).
- Change: The Literature column of partner tables is deleted.

#### VAULT-33 — DELETE — package `vault`
- Finding: Home literature row and LIT_HOWTO section (`tahoemap/vault.py:5292-5300, 5819-5842`).
- Change: The Home literature row and `LIT_HOWTO` are deleted.

#### VAULT-34 — SCHEMA — package `vault`
- Finding: Stage info keys for fragments, concepts, literature, direction and review (`tahoemap/vault.py:5514-5529`).
- Change: The stage info keys for fragments, concepts, literature, direction and review are deleted; the stage info keys of 3.2 are declared in the vault FileSpec of the stamp info.

#### VAULT-35 — DELETE — package `vault`
- Finding: load_fragments and write_concepts copy vault_seed prose into notes (`tahoemap/vault.py:2222-2247`).
- Change: `load_fragments` and `write_concepts` are deleted.

#### VAULT-36 — DELETE — package `vault`
- Finding: Seed concept note titles registered in assign_names (`tahoemap/vault.py:1684-1693`).
- Change: Seed concept titles leave `assign_names`.

#### VAULT-37 — DELETE — package `vault`
- Finding: resolve_written maps [[SYMBOL]] links of written text to the first column (`tahoemap/vault.py:1813-1834`).
- Change: `resolve_written` is deleted.

#### VAULT-38 — DELETE — package `vault`
- Finding: Gene note splices fragments, tag "written", invites writing vault_seed files (`tahoemap/vault.py:2265-2343`).
- Change: The gene note keeps no fragment, no "written" tag and no invitation; its Sources are the X1-X4 sources.

#### VAULT-39 — DELETE — package `vault`
- Finding: Home written counts, Concepts list, Honesty ledger and seed links (`tahoemap/vault.py:5230, 5241, 5311, 5369`).
- Change: Home's written counts, Concepts list, Honesty ledger and seed links are deleted.

#### VAULT-40 — DELETE — package `vault`
- Finding: How to read paragraphs and links on the written layer (`tahoemap/vault.py:5533-5749`).
- Change: How to read is generated from schema definitions and the registry (3.2); the written-layer paragraphs go.

#### VAULT-41 — DELETE — package `vault`
- Finding: Direction columns grade, mechanism, sign and the direction loader (`tahoemap/vault.py:1627-1660, 2957-3020`).
- Change: The direction loader and columns (vault.py:1627-1660, 2957-3020) are deleted; the comparisons section is `surfaces.comparisons_section(out, entity, key, vault_n_*)` (R18).

#### VAULT-43 — DELETE — package `vault`
- Finding: Direction effect words ("respond the other way", "direction clear") (`tahoemap/vault.py:3051-3102`).
- Change: The direction effect words are deleted.

#### VAULT-44 — DELETE — package `vault`
- Finding: Direction tables with Grade and "Direction (probable)" and alert caps (`tahoemap/vault.py:3103-3262`).
- Change: The direction tables are deleted; the comparisons section prints CV rows (numbers, k of N).

#### VAULT-46 — DELETE — package `vault`
- Finding: Direction groups ranked by grade and gene name (`tahoemap/vault.py:3311-3317`).
- Change: Deleted with the direction line section; CV orders the line's sets (40-comparisons 6.1).

#### VAULT-49 — DELETE — package `vault`
- Finding: Concepts/Probable direction note with sign words and a 0.5 "leads" threshold (`tahoemap/vault.py:3487-3670`).
- Change: `Concepts/Probable direction.md` and its 0.5 threshold are deleted.

#### VAULT-50 — DELETE — package `vault`
- Finding: Frontmatter direction_upstream / direction_downstream and Home direction rows (`tahoemap/vault.py:2298-2299, 5449-5450`).
- Change: Frontmatter `direction_upstream` / `direction_downstream` and the Home direction rows are deleted.

#### VAULT-51 — FLAG — package `vault`
- Finding: dd_artifact from has_artifact used as a selector (`tahoemap/vault.py:1405`).
- Change: `dd_artifact` is not computed; no vault list selects by flags (R3, R5).

#### VAULT-52 — XREF — package `vault`
- Finding: Reference annotations and gene sets read directly, not via xref_registry (`tahoemap/vault.py:1360-1390`).
- Change: Annotations and gene sets are read through `xref_registry.read(out, rel, "tahoemap.vault")` with a declared XrefUse (X1-X4, R1); `xref/raw/*` and the Enrichr libraries are not opened directly; `test_vault::xref_reads` checks that every file the vault reads under `reference/` and `xref/` is in its XrefUse (12.1).

#### VAULT-53 — FIX — package `vault`
- Finding: Gene notes only for kept gene columns (D5: every token) (`tahoemap/vault.py:1345-1360, 2250-2260`).
- Change: Every token is reachable: a note per token with reads in a size-1 tie group, a tie-group note for larger groups (the zero-read group included), and index rows for all G (3.2, R17).

#### VAULT-54 — FIX — package `vault`
- Finding: Vault fallback per-line cut 4.0 and fold log2 1.5 decide what is shown (`tahoemap/vault.py:183-185, 1436-1443`).
- Change: No fallback cut: the per-line cut is `tables/info.json["line_z_threshold"]` printed with its source, and `per-line cut: not recorded` when absent; the fold cut is not used (lists are by value).

#### VAULT-55 — FIX — package `vault`
- Finding: Cell-cycle rule defaults 2.0 / 0.5 duplicated outside the flag registry (`tahoemap/vault.py:1445-1446`).
- Change: The cell-cycle defaults leave the vault; the rule is the xref registry entry shown by id and legend (R5).

#### VAULT-56 — FIX — package `vault`
- Finding: "Arms move opposite" falls back to n_minus > 0 (`tahoemap/vault.py:1470-1474`).
- Change: Module notes print graph's `mean_cos_between_arms`, `n_plus`, `n_minus`, `arms_opposite`; no fallback.

#### VAULT-57 — LABEL-FREE — package `vault`
- Finding: drug_effects rows with equal z keep file order (`tahoemap/vault.py:1516`).
- Change: G3 / G4 orders break z ties by dd (R4) and mark tied ranks.

#### VAULT-58 — LABEL-FREE — package `vault`
- Finding: drug_line_top rows with equal |z| keep file order (`tahoemap/vault.py:1572`).
- Change: G6 uses tables' stored rank (abs z, then dd, then line) and `rank_n_tied`.

#### VAULT-59 — FIX — package `vault`
- Finding: drug_effects.parquet read whole into memory (`tahoemap/vault.py:1503-1520`).
- Change: gene_dd is read per row-group block (`read_rows(key_range=(c0, c1))`, 3.5); `drug_effects.parquet` is not read.

#### VAULT-60 — FLAG — package `vault`
- Finding: Second "clean" prediction top list excludes flagged drug-doses (`tahoemap/vault.py:1597-1622`).
- Change: One prediction list per sign by predicted z (3.3.1) with flags in a column; the clean list goes.

#### VAULT-61 — LABEL-FREE — package `vault`
- Finding: argpartition/quicksort top-k: ties at the cut unspecified (`tahoemap/vault.py:1610-1611`).
- Change: Top lists use `keys.top_k` with the dd key and print ties at the cut (R4).

#### VAULT-62 — FIX — package `vault`
- Finding: DD_z, well_counts and W2 memory maps never closed (Windows) (`tahoemap/vault.py:1623, 3848, 3853`).
- Change: DD_z, well counts and W2 are read through `surfaces.open_maps` per plate and closed after use (R11, 3.6).

#### VAULT-63 — UNCAP — package `vault`
- Finding: Prediction table top 5 per sign without "k of N" (`tahoemap/vault.py:177, 3715-3728`).
- Change: Prediction table: first `vault_n_pred` each way, `5 of 1,132 (all: embed/drugdose_vectors.npy x embed/gene_vectors.npy)` (3.3.1).

#### VAULT-64 — LABEL-FREE — package `vault`
- Finding: Prediction rows tied by drug-dose index (`tahoemap/vault.py:3721`).
- Change: Prediction ties by dd, marked (R4).

#### VAULT-65 — NUMBERS-ONLY — package `vault`
- Finding: Prediction prose "may come from what the drug-dose did", "follows the programme" (`tahoemap/vault.py:3706-3710, 5690-5694`).
- Change: The prediction table states `predicted z = dot(drug-dose vector, gene vector) (embed)` and prints observed z and the difference; the prose goes.

#### VAULT-66 — FLAG — package `vault`
- Finding: Tags from flags and "clean" counts in frontmatter (`tahoemap/vault.py:2280-2300, 5448`).
- Change: Frontmatter keeps `n_dd_up`, `n_dd_down` and `flags: {id: count}`; no tags from flags, no clean counts (3.3).

#### VAULT-67 — XREF — package `vault`
- Finding: Annotation fields (name, location, aliases) mixed into gene frontmatter (`tahoemap/vault.py:2289-2300`).
- Change: Annotation fields go under the frontmatter key `xref:` with their source (3.3).

#### VAULT-69 — FLAG — package `vault`
- Finding: "The strongest without an artifact flag" second best (`tahoemap/vault.py:2420-2432`).
- Change: G5 / line rows show the best by z over every drug-dose with flags; the vault does not read `best_clean_*` (neutral legacy units of tables until round 8, 20-tables 6.2).

#### VAULT-70 — FIX — package `vault`
- Finding: Single-line block shown only when the clean count < 3 (`tahoemap/vault.py:2566`).
- Change: The single-line section G6 is in every gene note (n = `vault_n_single` in At a glance, full section below), not gated by a clean count.

#### VAULT-71 — NUMBERS-ONLY — package `vault`
- Finding: Flagged-only prose "rather than from its own regulation" (`tahoemap/vault.py:2401-2410`).
- Change: One `Flags:` line with `gene_calls_only_at_flagged_dd` (space) and its rule; the prose goes.

#### VAULT-72 — NUMBERS-ONLY — package `vault`
- Finding: Verbs raised/lowered and "moves with/opposite" in place of signs (`tahoemap/vault.py:2411, 2447, 2558`).
- Change: Headings are `Drug-doses with z > 0, by z descending, then dd` / `z < 0`; partners `Partners, by relations rank` with cos signed values (R6).

#### VAULT-73 — XREF — package `vault`
- Finding: Module validation label glued to the module link in At a glance (`tahoemap/vault.py:2466-2473, 1790-1810`).
- Change: At a glance links `[[M<id>]]` without a label; the module's list overlaps are X4 in the module note.

#### VAULT-74 — UNCAP — package `vault`
- Finding: At a glance partner list capped with cap_keep (`tahoemap/vault.py:2448-2452`).
- Change: At a glance partners: first `vault_n_glance` by rank, k of N, link to the partner section.

#### VAULT-75 — UNCAP — package `vault`
- Finding: Single-line groups capped with cap_keep; 4 line names without location (`tahoemap/vault.py:2493-2503`).
- Change: At a glance single cells: first `vault_n_single` by stored rank, k of N with `tables/drug_line_top.parquet`; line names are links by key.

#### VAULT-76 — LABEL-FREE — package `vault`
- Finding: Single-line groups tied by drug-dose index (`tahoemap/vault.py:2493`).
- Change: Single-cell ties: stored rank, then dd, then line (R4), marked.

#### VAULT-77 — NUMBERS-ONLY — package `vault`
- Finding: _why_out words "active, trustworthy", "no untrusted flag" (`tahoemap/vault.py:2517-2544`).
- Change: G7 prints the embed numbers and parameters (`min_responsive`, `min_active`, the hit rule from `embed/info.json["parameters"]`) instead of the words.

#### VAULT-81 — FIX — package `vault`
- Finding: Rows with z == 0 or NaN in neither drug list (`tahoemap/vault.py:2559-2562`).
- Change: G2 counts z == 0 and z NaN rows; the counts sentence names them.

#### VAULT-82 — UNCAP — package `vault`
- Finding: Gene drug lists capped with cap_keep(~clean) (`tahoemap/vault.py:2575`).
- Change: G3 / G4 are `cap(order, vault_n_drugs)` by z (R3).

#### VAULT-83 — FLAG — package `vault`
- Finding: Bold fold when q < 0.10 and |lfc| >= log2 1.2 (`tahoemap/vault.py:2580, 2615`).
- Change: The bold rule goes; the stored `call` column (effects' rule: q < Q_CUT and abs(lfc) >= LFC_MIN) is a column (section 11).

#### VAULT-84 — NUMBERS-ONLY — package `vault`
- Finding: Drug-list legend with causal readings of flags (`tahoemap/vault.py:2580-2590`).
- Change: The drug-list legend lists flag ids and rules (R5); the plate layout is in the plate notes.

#### VAULT-88 — NUMBERS-ONLY — package `vault`
- Finding: _cc_text "no artifact" verdict from share_max (`tahoemap/vault.py:2665-2686`).
- Change: `_cc_text` is deleted; X3 prints cc_share, cc slopes and the xref flag ids.

#### VAULT-89 — NUMBERS-ONLY — package `vault`
- Finding: "a per-line z of 4-5 can arise by chance" (`tahoemap/vault.py:2687-2695`).
- Change: The sentence is deleted; the line section prints the per-line cut and its source; the chance count is printed when `tables/info.json` records it (`line_z_expected_chance`), with the number of drug-doses it is computed over.

#### VAULT-90 — LABEL-FREE — package `vault`
- Finding: Lines table tied by cell name (`tahoemap/vault.py:2733`).
- Change: Lines table ties by line key (R4), marked.

#### VAULT-92 — UNCAP — package `vault`
- Finding: Per-line best hidden below the cut; unexpressed lines shown as "—" (`tahoemap/vault.py:2745-2747`).
- Change: Every line row prints its best drug-dose each way with z and twins (G5); unexpressed lines print values with the core flags by id.

#### VAULT-93 — FLAG — package `vault`
- Finding: "without an artifact flag" alternative best and clean counts per line (`tahoemap/vault.py:2717-2722, 2762-2766`).
- Change: Counts over every drug-dose plus flag tallies; no second best (G5).

#### VAULT-94 — UNCAP — package `vault`
- Finding: Line CPM replaced by "n.m." below the ambient fraction (`tahoemap/vault.py:2725-2727`).
- Change: Line CPM prints as a value with the core flag `line_cpm_lt_frac_pooled_cpm` by id; no "n.m.".

#### VAULT-95 — NUMBERS-ONLY — package `vault`
- Finding: Locus note words "spillover, not regulation" (`tahoemap/vault.py:2780-2798`).
- Change: The locus note prints `distance_bp`, `same_strand`, `same_chrom` from X2 (xref) and the relations flag ids; no words.

#### VAULT-96 — XREF — package `vault`
- Finding: Readthrough and locus columns from annotations used in partner rows (`tahoemap/vault.py:2786, 2826`).
- Change: Readthrough and locus values come from `xref/crossref/gene_pairs.parquet` through `xref_registry.read` in X2 (after the numbers).

#### VAULT-97 — FLAG — package `vault`
- Finding: _replicated threshold evaluated in the vault for an alert (`tahoemap/vault.py:2800-2805`).
- Change: `_replicated` is deleted; the relations columns `same_sign_halves`, `half_rule_code`, `fdr` and relations flag ids are printed.

#### VAULT-98 — FIX — package `vault`
- Finding: Alert reasons chosen by substring of relations' alert text (`tahoemap/vault.py:2815-2832`).
- Change: Reasons are flag ids from the relations flag columns; no substring parsing.

#### VAULT-99 — UNCAP — package `vault`
- Finding: Partner tables capped with cap_keep (`tahoemap/vault.py:2867-2870`).
- Change: Partner tables: first `vault_n_partners` by rank, k of `of_n`, path `relations/gene_relations.parquet`.

#### VAULT-100 — NUMBERS-ONLY — package `vault`
- Finding: "novel candidate" and "move with/opposite" headings; "whatever their regulation" (`tahoemap/vault.py:2856-2860, 2896, 2905, 2919`).
- Change: Headings by the sign of cos (`cos > 0`, `cos < 0` within the rank order); no novel_candidate; xref pair values in X2.

#### VAULT-102 — XREF — package `vault`
- Finding: Gene group, pathway, STRING, lineage in partner Notes (`tahoemap/vault.py:2915-2940`).
- Change: Gene group, pathway, STRING and lineage leave the partner Notes; X2 (xref, with source per column) and the relations lineage values (`lines_jaccard`, `lineage_p`, flag) are columns.

#### VAULT-104 — NUMBERS-ONLY — package `vault`
- Finding: "alias only: tentative" and "nothing more is claimed" (`tahoemap/vault.py:3772, 3742`).
- Change: `matched by: alias_symbol` (X1 as stored); the two phrases go.

#### VAULT-105 — KEEP — package `vault`
- Finding: Record section of cross-references (k of N given) (`tahoemap/vault.py:3730-3803`).
- Change: Kept: the record section is X1 (labelled xref with sources and k of N), read through `xref_registry.read`.

#### VAULT-106 — KEEP — package `vault`
- Finding: Plates note shows raw CPM beside corrected W2 (`tahoemap/vault.py:3833-3937`).
- Change: Kept: plates show raw CPM and W2; the twin W1 median is added beside W2 (3.2).

#### VAULT-107 — TWIN — package `vault`
- Finding: Gene drug tables print corrected fold and z without twins (`tahoemap/vault.py:2546-2627`).
- Change: G3 / G4 rows print `lfc_W0`, `z_unscaled`, `call_unscaled` beside the corrected values (R9).

#### VAULT-108 — FIX — package `vault`
- Finding: Wells without a slot not drawn; duplicate slots overwrite (`tahoemap/vault.py:3841-3843`).
- Change: Wells without a slot are listed under the grid with their values; two wells on one slot are both listed with a count line (3.2).

#### VAULT-109 — FIX — package `vault`
- Finding: cpmT and w2T gK x N float32 copies (~674 MB at real size) (`tahoemap/vault.py:3850-3858`).
- Change: The gK x N copies are replaced by per-plate reads of W2 / W1 rows (`(N / P) x G x 4 B` per array) inside `open_maps`; counted in `need` (3.5).

#### VAULT-110 — NUMBERS-ONLY — package `vault`
- Finding: "unreliable plate" and "a typical drug well" texts (`tahoemap/vault.py:3903-3937`).
- Change: The plate note prints the replicate statistic and plate flag ids (core / tables); the verdict texts go.

#### VAULT-111 — UNCAP — package `vault`
- Finding: Nearest drugs capped with cap_keep; "no trustworthy dose" texts (`tahoemap/vault.py:3960-3990`).
- Change: Nearest drugs: P6 rows of the drug's doses, first `vault_n_near_drugs` by rank, k of `of_n`, flags in a column; no trust words.

#### VAULT-112 — LABEL-FREE — package `vault`
- Finding: Nearest drugs tied by embed row order (`tahoemap/vault.py:3984`).
- Change: P6 ties use `rank_tie_group` of embed (cos, then other_dd); non-finite cos rows are counted in the k-of-N line.

#### VAULT-113 — KEEP — package `vault`
- Finding: Drug notes written in name order, doses by concentration (`tahoemap/vault.py:3998-3999`).
- Change: Kept: drug notes are files named by drug label (look-up order of files); doses inside a note in dd order (conc), content independent of names.

#### VAULT-118 — UNCAP — package `vault`
- Finding: Only selective lines (sel_z >= 3, >= 20 genes) listed (`tahoemap/vault.py:4069-4075, 4517`).
- Change: P4 lists every line by sel_z with k of L; selective rows carry the tables flag id.

#### VAULT-122 — NUMBERS-ONLY — package `vault`
- Finding: Translation-inhibitor mechanism prose (`tahoemap/vault.py:4185-4190, 5266`).
- Change: The translation prose goes; the xref suite flag shows by id, and the class only with `--with-suite-lists` (R2).

#### VAULT-123 — KEEP — package `vault`
- Finding: Tahoe and ChEMBL annotations side by side, disagreement marked (`tahoemap/vault.py:4201-4236`).
- Change: Kept: X5 shows Tahoe and ChEMBL side by side, labelled xref with sources; no disagreement mark word.

#### VAULT-124 — XREF — package `vault`
- Finding: Drug frontmatter mixes xref fields; salt_base from the name (`tahoemap/vault.py:4246-4256`).
- Change: Drug frontmatter: numeric fields (drug_rank, n_doses, best_dd) at the top level; xref fields under `xref:`; `salt_words_removed` from `xref/crossref/drugs.parquet` (no name computation in the vault).

#### VAULT-125 — NUMBERS-ONLY — package `vault`
- Finding: "lowest active dose" wording (`tahoemap/vault.py:4270-4276`).
- Change: D1 prints `lowest_active_dose_index` with its rule from tables (number of called genes and thresholds from `tables/info.json["parameters"]`).

#### VAULT-126 — OPTION-OFF — package `vault`
- Finding: PROTEASOME (curated) and S/G2M (published lists) module z in the doses table (`tahoemap/vault.py:4300-4305`).
- Change: The proteasome module column only with R2; S and G2/M module values are xref columns (xref/effects module_drugdoses) after the numbers.

#### VAULT-127 — NUMBERS-ONLY — package `vault`
- Finding: Doses table legend with causal readings (`tahoemap/vault.py:4310-4320`).
- Change: The doses table legend gives column definitions from the FileSpecs and flag ids (R5).

#### VAULT-128 — UNCAP — package `vault`
- Finding: Genes per dose: significance cut and cap_keep (`tahoemap/vault.py:4340-4351`).
- Change: Genes per dose: first `vault_n_genes_dose` by z over every token of the drug-dose (P1 / P2), k of N; no significance cut.

#### VAULT-129 — NUMBERS-ONLY — package `vault`
- Finding: "the neighbour does not move this gene"; only the first cell-cycle text (`tahoemap/vault.py:4362-4369`).
- Change: All flag ids at each row with values; no neighbour sentence.

#### VAULT-130 — LABEL-FREE — package `vault`
- Finding: Module order by quicksort with NaN as 0 (`tahoemap/vault.py:4390`).
- Change: Module order: stable by (module pooled z, module), NaN last and counted (R4).

#### VAULT-131 — NUMBERS-ONLY — package `vault`
- Finding: Module headings Raises/Lowers (`tahoemap/vault.py:4391-4405`).
- Change: Headings `Modules, by module pooled z descending` / `ascending` with every finite value ranked (P3).

#### VAULT-132 — LABEL-FREE — package `vault`
- Finding: Depleted lines ordered by quicksort (`tahoemap/vault.py:4412`).
- Change: Depletion order: stable by (abundance_z, line), ties marked (P5).

#### VAULT-133 — NUMBERS-ONLY — package `vault`
- Finding: "Depleted ... the drug kills or stops that line" (`tahoemap/vault.py:4413-4432`).
- Change: P5 heading `Lines, by abundance_z ascending`; the tables flag `dl_abundance_z_le` by id.

#### VAULT-134 — UNCAP — package `vault`
- Finding: Response strength only for drug-doses with >= 20 significant genes (`tahoemap/vault.py:4417-4428`).
- Change: `response_strength` (beta) for every drug-dose and line (P4 rows); the tables flag for fewer than 20 genes shown by id.

#### VAULT-135 — TWIN — package `vault`
- Finding: Az and beta shown without uncorrected twins (`tahoemap/vault.py:4406-4432, 4605-4640`).
- Change: abundance_z and response_strength print with their uncorrected twins where tables writes them (`rms_z_unclipped`, `median_response_uncorrected`) (R9).

#### VAULT-136 — XREF — package `vault`
- Finding: moa_fine beside cos in nearest drugs; "Read its neighbours with that in mind" (`tahoemap/vault.py:4440-4456`).
- Change: moa_fine leaves P6 into X5 (xref); the sentence goes.

#### VAULT-137 — NUMBERS-ONLY — package `vault`
- Finding: "responds out of proportion" (`tahoemap/vault.py:4527-4545`).
- Change: Line note section `Drug-doses by sel_z descending` (L5).

#### VAULT-140 — UNCAP — package `vault`
- Finding: Depleted list and counts leave out "untrustworthy" drug-doses (`tahoemap/vault.py:4567-4576, 4608-4620`).
- Change: Line-note counts over every drug-dose plus flag tallies; L4 first `vault_n_line_list` by abundance_z with k of D.

#### VAULT-141 — UNCAP — package `vault`
- Finding: Line-note beta halves capped by cap_keep(~clean_dd) (`tahoemap/vault.py:4625-4640`).
- Change: Every drug-dose's response_strength in order with k of N (L5 columns); no clean cap.

#### VAULT-142 — UNCAP — package `vault`
- Finding: Genes moved most: second list by the unflagged count (`tahoemap/vault.py:4668-4674`).
- Change: One list of tokens by count over every drug-dose (line_effects n_dd_up + n_dd_down), ties by col, k of N.

#### VAULT-143 — UNCAP — package `vault`
- Finding: Own-level lists cut by ratio and CPM thresholds and capped by alerts (`tahoemap/vault.py:4680-4700`).
- Change: L2 / L3: every token's spec in order, first `vault_n_own_level` each way with k of N; the ratio and CPM conditions printed as counts.

#### VAULT-144 — NUMBERS-ONLY — package `vault`
- Finding: Own-level alerts by name class; "deletion, silencing or lineage" (`tahoemap/vault.py:4688-4712`).
- Change: Own-level rows show flag ids; the name class is an xref value (X1); no causes.

#### VAULT-145 — NUMBERS-ONLY — package `vault`
- Finding: "Weak here" / "Strong here" and "programme" (`tahoemap/vault.py:4715-4735`).
- Change: L7 headings `Components, by value descending / ascending`; every component's value with k of K.

#### VAULT-146 — UNCAP — package `vault`
- Finding: Component genes "(4 of N)" without the full list's location (`tahoemap/vault.py:4719-4722`).
- Change: Component gene lists add the location `embed/component_gene_rank.npy` and the explorer route.

#### VAULT-147 — NUMBERS-ONLY — package `vault`
- Finding: Plate "reliable" / "unreliable" verdict text (`tahoemap/vault.py:4775-4790`).
- Change: Plate notes print the replicate statistic and flag ids; no reliable / unreliable text.

#### VAULT-148 — FLAG — package `vault`
- Finding: "low cells" flag computed in the vault (cl < -1) (`tahoemap/vault.py:4802-4804`).
- Change: The vault computes no cell flag; core's well and drug-dose cell flags are read by id.

#### VAULT-149 — FIX — package `vault`
- Finding: Vehicle wells by "DMSO" prefix in the vault, not the common rule (`tahoemap/vault.py:4811`).
- Change: Vehicle wells by `common.is_vehicle` with the run's `--vehicle` (R16); `test_vault::plates` in variant D.

#### VAULT-150 — KEEP — package `vault`
- Finding: Layout names cut to 10 characters (full names in the table) (`tahoemap/vault.py:4823`).
- Change: Kept: layout names cut to 10 characters in the grid, the full names in the same note's well table.

#### VAULT-151 — NUMBERS-ONLY — package `vault`
- Finding: Module prose "move opposite", "15 strongest partners", "rises where ... falls" (`tahoemap/vault.py:1799-1810, 4878-4885`).
- Change: Module notes print mean cos between arms, n_plus, n_minus and graph's rule numbers; the prose goes.

#### VAULT-153 — UNCAP — package `vault`
- Finding: Module drug list |z| >= 1 capped by cap_keep(dd_artifact) (`tahoemap/vault.py:4899-4920`).
- Change: Module drug lists: first `vault_n_mod_drugs` by module pooled z each way over every finite value, ties by dd, k of N; flag ids in a column.

#### VAULT-157 — NUMBERS-ONLY — package `vault`
- Finding: Canvas green/red colours and "move opposite" legend (`tahoemap/vault.py:5074-5077`).
- Change: Canvas colours by side_code (two neutral colours), legend `colour = side_code`.

#### VAULT-158 — FIX — package `vault`
- Finding: Canvas placement fails with TypeError when no free cell in radius 200 (`tahoemap/vault.py:5058-5072`).
- Change: Canvas placement grows the search radius by the grid step until a free cell is found (no TypeError); bounded by the canvas size.

#### VAULT-159 — FIX — package `vault`
- Finding: Canvas nodes without position placed at the mean, unmarked (`tahoemap/vault.py:5043-5044`).
- Change: Members with NaN coordinates get a text node `x, y: no value` beside the drawing (a stored value, not a flag: section 11).

#### VAULT-160 — KEEP — package `vault`
- Finding: Alphabetical look-up indexes (`tahoemap/vault.py:5091-5113, 5195`).
- Change: Kept: alphabetical look-up indexes (R7).

#### VAULT-161 — XREF — package `vault`
- Finding: Drugs by mechanism and Lines by organ indexes from cross-references (`tahoemap/vault.py:5144-5170`).
- Change: `Drugs by annotation` and `Cell lines by organ` are xref indexes headed `Cross-reference:` with sources; numeric indexes by key exist beside them (3.2).

#### VAULT-162 — FIX — package `vault`
- Finding: Undetected tokens get "no note and no effects" (`tahoemap/vault.py:5174-5208`).
- Change: The undetected-token index is replaced by the Genes indexes over all G tokens; zero-read tokens link to their tie-group note with `no_reads_in_source`.

#### VAULT-163 — FIX — package `vault`
- Finding: Home prints each stage's finish timestamp (`tahoemap/vault.py:5231-5239`).
- Change: Home prints stage versions and options; times stay in `stages/*.json`.

#### VAULT-164 — FIX — package `vault`
- Finding: Home prints the absolute run folder path (`tahoemap/vault.py:5246`).
- Change: Home says "the run folder (the parent of this vault)"; no absolute path (R13).

#### VAULT-165 — NUMBERS-ONLY — package `vault`
- Finding: Home intro words "move with it or opposite", "arrow", "strongest" (`tahoemap/vault.py:5241-5246`).
- Change: Home intro describes the note kinds and sections by definition (R6).

#### VAULT-166 — NUMBERS-ONLY — package `vault`
- Finding: Home rows "only the tier 'artifact'", translation inhibitors, annotation disagreement (`tahoemap/vault.py:5260-5275`).
- Change: Home rows: flag tallies by id from the stages' info; no tier, translation or disagreement rows.

#### VAULT-168 — KEEP — package `vault`
- Finding: Home largest modules with k of N (`tahoemap/vault.py:5344-5360`).
- Change: Kept: Home's largest modules with k of N.

#### VAULT-169 — NUMBERS-ONLY — package `vault`
- Finding: How to read: "most drugs leave most genes alone", "two DMSO wells ... too few" (`tahoemap/vault.py:5554-5560`).
- Change: How to read gives the reference definition (median over the plate's drug wells of the line) and the vehicle rule from the effects stamp.

#### VAULT-170 — NUMBERS-ONLY — package `vault`
- Finding: How to read: "Clean" and causal readings of flags (`tahoemap/vault.py:5585-5600`).
- Change: How to read's flag part is generated from the registry (id, rule, level, stage).

#### VAULT-171 — DELETE — package `vault`
- Finding: How to read: grades, arrows, novel candidate criteria, readthrough thresholds (`tahoemap/vault.py:5660-5694`).
- Change: Grades, arrows and novel-candidate paragraphs are deleted; the rest is generated (3.2).

#### VAULT-172 — OPTION-OFF — package `vault`
- Finding: Words: drug classes and "Poison classes ... follows the damage" (`tahoemap/vault.py:5785-5795`).
- Change: The drug-class words appear only with R2, as a list of class names from the suite table, without mechanism prose.

#### VAULT-173 — DELETE — package `vault`
- Finding: Words: "Same locus ... shared deletion" and "Programme (direction not identifiable)" (`tahoemap/vault.py:5800-5808`).
- Change: The two hand definitions are deleted.

#### VAULT-174 — NUMBERS-ONLY — package `vault`
- Finding: Words section: other hand-written definitions with judgements (`tahoemap/vault.py:5752-5816`).
- Change: The Words section is generated from the registry and the FileSpec definitions.

#### VAULT-175 — FIX — package `vault`
- Finding: app.json ignore filter hides plates notes from search (`tahoemap/vault.py:5407, 5424-5433`).
- Change: `.obsidian/app.json` has no ignore filter (3.2).

#### VAULT-176 — FIX — package `vault`
- Finding: graph.json default filter hides note kinds and orphans (`tahoemap/vault.py:5435-5444`).
- Change: `.obsidian/graph.json` default shows every note kind and orphans (3.2).

#### VAULT-177 — FIX — package `vault`
- Finding: Process-wide RuntimeWarning filter and errstate(all="ignore") (`tahoemap/vault.py:5850, 5853`).
- Change: No process-wide filter; `np.errstate` only around the prediction and plate medians, with NaN counts in the stage info (R12).

#### VAULT-180 — DELETE — package `vault`
- Finding: vault_seed README (rules of the written layer) (`tahoemap/vault_seed/README.md:1-69`).
- Change: `tahoemap/vault_seed/README.md` is deleted (the folder goes).

#### VAULT-181 — DELETE — package `vault`
- Finding: Concept note: Corrections and retractions (ledger) (`tahoemap/vault_seed/notes/Corrections and retractions.md:1-35`).
- Change: Deleted with `tahoemap/vault_seed/`.

#### VAULT-182 — DELETE — package `vault`
- Finding: Concept note: Cross-fitting and circularity (`tahoemap/vault_seed/notes/Cross-fitting and circularity.md:1-73`).
- Change: Deleted; method facts of the suite are stated in docs/method.md by the docs package from the stage specs.

#### VAULT-183 — DELETE — package `vault`
- Finding: Concept note: FDR calibration and the inflated null (`tahoemap/vault_seed/notes/FDR calibration and the inflated null.md:1-72`).
- Change: Deleted; calibration numbers are the stages' info values shown in the notes and How to read.

#### VAULT-184 — DELETE — package `vault`
- Finding: Concept note: Plate batch effects (`tahoemap/vault_seed/notes/Plate batch effects.md:1-127`).
- Change: Deleted; plate numbers are in the plate notes from tables/plates.parquet and stage info.

#### VAULT-185 — DELETE — package `vault`
- Finding: Concept note: Readthrough spillover (`tahoemap/vault_seed/notes/Readthrough spillover.md:1-70`).
- Change: Deleted; the readthrough name rule is an xref label rule documented in docs/xref.md and docs/flags.md.

#### VAULT-186 — DELETE — package `vault`
- Finding: Concept note: Reliability and disattenuation (`tahoemap/vault_seed/notes/Reliability and disattenuation.md:1-111`).
- Change: Deleted with `tahoemap/vault_seed/`.

#### VAULT-187 — DELETE — package `vault`
- Finding: Concept note: Tahoe-100M (`tahoemap/vault_seed/notes/Tahoe-100M.md:1-82`).
- Change: Deleted; design counts print on Home from `atlas/build_info.json` and the keys tables.

#### VAULT-188 — DELETE — package `vault`
- Finding: Concept note: The p21-DREAM axis (`tahoemap/vault_seed/notes/The p21-DREAM axis.md:1-78`).
- Change: Deleted with `tahoemap/vault_seed/`.

#### VAULT-189 — DELETE — package `vault`
- Finding: Concept note: The p53 pathway (`tahoemap/vault_seed/notes/The p53 pathway.md:1-82`).
- Change: Deleted with `tahoemap/vault_seed/`.

#### VAULT-190 — DELETE — package `vault`
- Finding: Concept note: p53 nullification in cancer cell lines (`tahoemap/vault_seed/notes/p53 nullification in cancer cell lines.md:1-100`).
- Change: Deleted with `tahoemap/vault_seed/`.

#### VAULT-191 — DELETE — package `vault`
- Finding: 105 gene fragments (first-person text, earlier-study text, dangling refs) (`tahoemap/vault_seed/genes/*.md (105 files)`).
- Change: `tahoemap/vault_seed/genes/` (105 files) is deleted; gene notes keep only the X1-X4 cross-references.


### 14.4 Map audit (118 items)

#### MAP-01 — NUMBERS-ONLY — package `map`
- Finding: Module docstring uses interpretation words (probable direction, novel, moves with, reason for doubt, arms of a pathway) (`tahoemap/html_map.py:1-277`).
- Change: The html_map.py docstring is rewritten as inputs (4.1: file, columns), selections (each list's order and cap from 4.2), data keys (4.2) and params with values (R6).

#### MAP-02 — DELETE — package `map`
- Finding: Docstring documents the literature-review data keys lit / lit_v (`tahoemap/html_map.py:264-276, 297`).
- Change: The docstring paragraphs on `lit` / `lit_v` are deleted with the literature block (MAP-118).

#### MAP-03 — NUMBERS-ONLY — package `map`
- Finding: VERSION history comments carry interpretation words (`tahoemap/html_map.py:296-313`).
- Change: VERSION comments: one line per version naming the data keys added or removed (v12: `lit`, `lit_v`, `dir` removed; `flag_list`, `tour` scales, `edges` counts, `gene_map_data/` parts added).

#### MAP-04 — FIX — package `map`
- Finding: direction_view imported at module top; breaks when comparisons replaces it (`tahoemap/html_map.py:291`).
- Change: `direction_view` is not imported; `comparisons_view` is imported inside `_comparisons_block` only (R18), so the map imports when comparisons has not run (block `0 of 0 rows: comparisons not run`).

#### MAP-05 — DELETE — package `map`
- Finding: vault imported at module top only for review names; vault imports review.verify at its top (`tahoemap/html_map.py:293, 1459, 1468, 1482, 1537`).
- Change: `from . import vault as V` and every `V.` use (review names, fingerprint) are deleted in round 7; links to notes come from `vault/.tahoemap-paths.json` (4.2 `vault`).

#### MAP-06 — KEEP — package `map`
- Finding: Preview caps 15/8/5/10/8 with 'k of N' text and the full lists in the explorer (`tahoemap/html_map.py:314-316, 318, 323, 909, 1505`).
- Change: Kept: preview sizes `map_n_*` (4.1) with `k of N` and the explorer link to the full list (R3).

#### MAP-07 — UNCAP — package `map`
- Finding: Module drug-dose lists hold only drug-doses with signed pooled module z >= 1 (MOD_Z) (`tahoemap/html_map.py:318-319, 608-619, 3886, 3894-3897`).
- Change: `MOD_Z` is removed: module drug-doses are every dd ranked by module_pooled_z (descending and ascending, NaN last and counted, ties by dd), first `map_n_mod_drugs` each way, N = n_dd_with_value (4.2 `modules`).

#### MAP-08 — FIX — package `map`
- Finding: Fallback per-line cut LINE_Z_FALLBACK = 4.0 when tables/info.json has none (`tahoemap/html_map.py:320, 965, 4022`).
- Change: `LINE_Z_FALLBACK` is removed; the per-line cut is `tables/info.json["line_z_threshold"]` with its source, else the text `per-line cut: not recorded`; no list is selected by the cut (MAP-58).

#### MAP-09 — FLAG — package `map`
- Finding: Lineage-pair and read-sharing badge texts read causes into correlations; fixed in code (`tahoemap/html_map.py:328-334, 1300, 4057-4059`).
- Change: The lineage-pair and read-sharing badges become the relations flag ids of the pair row (as stored), rendered by `flags.render` from `flag_list` (R5); the fixed texts go.

#### MAP-11 — KEEP — package `map`
- Finding: Module colours from a 20-colour palette by module number (`tahoemap/html_map.py:335-339, 1756`).
- Change: Kept: colour = `map_palette[module % 20]`, a function of the module number only; the legend says `colour = module number mod 20`.

#### MAP-12 — FIX — package `map`
- Finding: _read silently drops missing columns and filters (`tahoemap/html_map.py:343-350`).
- Change: `_read` is replaced by R10: every input is checked against its FileSpec (columns, dtypes); a missing required column stops the stage naming file and column; no silent drop or filter.

#### MAP-13 — SCHEMA — package `map`
- Finding: _scaled turns NaN into 0 for cos, z and line counts (`tahoemap/html_map.py:365-369, 1073, 1108, 1174, 1176`).
- Change: `_scaled` keeps NaN: every scaled field codes NaN as `null` (R15) and the page prints `no value`; no NaN -> 0.

#### MAP-14 — SCHEMA — package `map`
- Finding: Fold embedded as 2-decimal 2^lfc; small folds print 0.00x, no log2 value (`tahoemap/html_map.py:384-395, 1107, 1173, 1175`).
- Change: Drug rows embed `lfc` (log2, 3 significant digits) and `lfc_W0` beside the fold; the page prints both (4.2 `drugs`).

#### MAP-16 — NUMBERS-ONLY — package `map`
- Finding: 'vs DMSO (rough)' column header and tooltip texts (`tahoemap/html_map.py:372-375, 1087, 1094, 3934-3942, 3947-3949, 3970-3973`).
- Change: The column header is `lfc_vs_dmso` with its definition (lfc + mean plate offset of the vehicle wells; vehicle rule from the effects stamp, R16); "rough" and the tooltips go.

#### MAP-17 — KEEP + FIX — package `map`
- Finding: _snippet strips isoform tags and evidence references without a mark (the length cut is marked) (`tahoemap/html_map.py:428-448, 1008, 4171-4173`).
- Change: Kept, plus: the function text is cut at `map_fn_chars` with `(k of N characters; references left out: r)` and the explorer link to the full text (4.2 `xref`).

#### MAP-18 — FIX — package `map`
- Finding: _info returns {} silently for an unreadable info.json (`tahoemap/html_map.py:520-526, 958, 963, 967, 1081, 1262`).
- Change: `_info` is replaced by `surfaces.read_json_strict`: absent -> `<stage> not run` in `stamp.inputs_absent`; present but unreadable -> the stage stops with the path and error (R10).

#### MAP-21 — FIX — package `map`
- Finding: Label column of module_labels.csv guessed by name; first row per module wins (`tahoemap/html_map.py:465-479`).
- Change: The labels table is read by the columns its FileSpec (validation `modules.csv`) names; a duplicate module key stops the stage (key check), no first-row rule.

#### MAP-23 — LABEL-FREE — package `map`
- Finding: Fallback module name built from top gene symbols (`tahoemap/html_map.py:499-507, 1234, 1245-1246, 2399`).
- Change: Modules are named `M<id>`; top members are the separate per-arm lists of 4.2 `modules` (MAP-24).

#### MAP-24 — FLAG + UNCAP — package `map`
- Finding: marked_names keeps alert-marked members in name lists; no 'k of N' (`tahoemap/html_map.py:499-507, 510-517, 1246-1247, 3899-3904`).
- Change: Members: first `map_n_members` per arm by graph's `member_order` with `k of n_plus` / `k of n_minus`; flag ids in the row's flag cell; `common.marked_names` is not called.

#### MAP-26 — NUMBERS-ONLY — package `map`
- Finding: Flag text 'cell-cycle shift, explains ~N%' (`tahoemap/html_map.py:530-545, 1106, 1161`).
- Change: The text is `cc_share = 0.87` with the xref definition and the xref flag id `vlist_dd_cc_share_rule` (R1, R5); "explains" goes.

#### MAP-28 — FLAG — package `map`
- Finding: FlagTable kinds and fixed words 'alert', 'artifact flag', 'caveat' in the page (`tahoemap/html_map.py:548-589, 1298-1299, 3856-3876, 3877, 4518-4527`).
- Change: `FlagTable` kinds and the words alert / artifact flag / caveat are deleted; the page embeds `flag_list` (id, level, stage, rule with thresholds, template) and shows ids with one neutral marker (R5).

#### MAP-29 — FLAG — package `map`
- Finding: cap_keep adds unflagged rows beyond the first k: shown rows depend on flags (`tahoemap/html_map.py:592-605`).
- Change: `cap_keep` is replaced by `surfaces.cap(order, n)`: first k by the declared order only, k of N, flag ids in the rows (R3).

#### MAP-30 — LABEL-FREE — package `map`
- Finding: Module drug-dose ties broken by drug-dose row order (drug name) (`tahoemap/html_map.py:612-613`).
- Change: Module drug-dose ties by dd key, tie groups marked `2=` (R4).

#### MAP-31 — UNCAP — package `map`
- Finding: Tour axes named by their first 3 genes and 2 drug-doses without 'k of N' (`tahoemap/html_map.py:647-656, 3451-3452, 3683-3685`).
- Change: Tour axes are named `axis <a> (<var %>)`; end lists say `3 of G genes, 2 of D drug-doses by projection` (4.2 `tour`).

#### MAP-32 — FIX — package `map`
- Finding: embed/gene_unit.npy memory map never closed (`tahoemap/html_map.py:632, 637`).
- Change: `embed/gene_unit.npy` is read in blocks inside `surfaces.open_maps` and closed before writing (R11, 4.4).

#### MAP-33 — SCHEMA — package `map`
- Finding: Tour: NaN set to 0, rows renormalised, int8 quantisation, none recorded (`tahoemap/html_map.py:637-641, 3484-3489`).
- Change: NaN rows are left out of the tour and counted; the per-axis scale `s` and the int8 rule are recorded in `stamp` and the tour block (4.2 `tour`).

#### MAP-34 — FIX — package `map`
- Finding: Tour block says 'not found' also when the file does not cover the genes (`tahoemap/html_map.py:629-636, 3478-3479`).
- Change: The tour block carries the reason code: `missing`, `rows R < max col + 1`, `not readable`; the stamp records it.

#### MAP-35 — UNCAP — package `map`
- Finding: Graph edges off the map, self pairs or non-finite dropped without a count (`tahoemap/html_map.py:683-687, 702-703`).
- Change: `edges` and the stamp give N (rows of graph/edges.parquet), unordered pairs, pairs with both ends drawn, pairs with an end not drawn, self pairs and non-finite cos rows (4.2 `edges`).

#### MAP-36 — FIX — package `map`
- Finding: Equal-|cos| directed rows of one pair resolved by file order (`tahoemap/html_map.py:689-692`).
- Change: Both directed rows of a pair must carry the same cos (to float32 precision); a difference stops the stage naming the pair; no file-order choice.

#### MAP-37 — FIX — package `map`
- Finding: Graph edge missing from relations coded as 'both halves' (`tahoemap/html_map.py:693, 2443, 3214`).
- Change: `half_rule_code` 3 = "pair not in relations" for a graph edge without a relations row (4.2 `partners`, `edges`).

#### MAP-38 — FIX — package `map`
- Finding: Unknown evidence string coded 0 'not reproduced' and raises the alert (`tahoemap/html_map.py:1041-1042, 1053-1054`).
- Change: Evidence is read as `half_rule_code` (int codes of relations' FileSpec); an unknown code stops the stage (R10); a missing column is a FileSpec failure; no alert from it.

#### MAP-39 — UNCAP — package `map`
- Finding: Relations rows with an off-map partner dropped; partner N undercounts (`tahoemap/html_map.py:1034-1039, 1060-1061, 4044-4045, 4071-4074`).
- Change: Every relations row of every entry is kept up to `map_n_partners` by rank; N = relations `of_n` (not the rows whose partner is drawn); off-map partners print with `x, y: no value`.

#### MAP-41 — FLAG — package `map`
- Finding: Partner cap depends on r_alert (evidence, locus, read-through, lineage, read-sharing, EFO) (`tahoemap/html_map.py:1049-1063, 3855`).
- Change: Partners are capped by relations rank only; `r_alert` is deleted and the row's relations flag ids are shown (R3, R5).

#### MAP-44 — FIX — package `map`
- Finding: Read-sharing pair of unknown kind labelled 'near-identical paralogues' (`tahoemap/html_map.py:1067-1069`).
- Change: Code 4 = "read-sharing, kind not given" with the registry text of the relations flag; no paralogue wording.

#### MAP-45 — SCHEMA — package `map`
- Finding: STRING score rounded to tens (`tahoemap/html_map.py:1066, 1770, 4062`).
- Change: The STRING score is embedded as given (int 0-1000) in the xref field `string_score` (4.2 `xref`, R1).

#### MAP-46 — SCHEMA — package `map`
- Finding: Partner fdr kept to 2 decimals; values below 0.01 printed '<0.01' (`tahoemap/html_map.py:1073, 3826, 4068`).
- Change: fdr is embedded with 2 significant digits and printed as stored (e.g. `0.0031`); no `<0.01`.

#### MAP-47 — NUMBERS-ONLY — package `map`
- Finding: EV_ALERT texts ('this relation may not hold up') (`tahoemap/html_map.py:3852-3853, 4046, 4052, 3223, 4538`).
- Change: The EV_ALERT texts are replaced by `cos half 1 = x, half 2 = y; fdr = z` from the partner row.

#### MAP-48 — NUMBERS-ONLY + FLAG — package `map`
- Finding: Partner badge and legend texts with causal readings (same locus, read-through, reason for doubt) (`tahoemap/html_map.py:4043-4080`).
- Change: The flag cell lists the row's flag ids with `flags.render` text (definition and the record's numbers); badge and legend wording goes (R5, R6).

#### MAP-50 — DELETE — package `map`
- Finding: Novelty decided by the existence of reference/annotations.parquet (`tahoemap/html_map.py:967-972`).
- Change: The novelty test on `reference/annotations.parquet` is deleted; no `novel` key.

#### MAP-51 — LABEL-FREE — package `map`
- Finding: Entry order from nodes.parquet file order breaks ties on the page (`tahoemap/html_map.py:918-933, 2251, 4241`).
- Change: Entries are in col order (`keys.gene_key` rank, R4); the page order does not depend on nodes.parquet file order.

#### MAP-52 — UNCAP + FLAG — package `map`
- Finding: Entries only for tokens in tables/genes.parquet; zero-read tokens absent, no D5 flag (`tahoemap/html_map.py:913-923, 928, 945-946`).
- Change: Every token col 0..G-1 is an entry (`genes` has G rows, searchable); zero-read tokens carry core `no_reads_in_source` by id; the stamp prints `genes_total`, `genes_drawn`, `genes_searchable` (R17).

#### MAP-53 — LABEL-FREE — package `map`
- Finding: URL hash and explorer links identify genes, drugs and lines by label; case-insensitive first match (`tahoemap/html_map.py:935-938, 3813, 3818, 3839-3841, 4298-4299, 4661-4669`).
- Change: Links and the URL hash carry `col` / dd / line keys (`#col=<col>`); labels typed into the hash are resolved by `surfaces.resolve` with every match listed (R7).

#### MAP-54 — FIX — package `map`
- Finding: CPM NaN printed as 0; small CPM rounded to 0.0 (`tahoemap/html_map.py:945-946, 4186-4189`).
- Change: CPM NaN -> `null` printed `no value`; CPM with 3 significant digits; zero-read tokens show `0` with `no_reads_in_source`.

#### MAP-55 — FIX — package `map`
- Finding: Without n_dd_up the clean (flag-filtered) count is shown as the count (`tahoemap/html_map.py:950-953`).
- Change: The map requires `n_dd_up` / `n_dd_down` over every drug-dose (tables FileSpec, R10); no clean-count path.

#### MAP-56 — KEEP — package `map`
- Finding: Flag tallies (flagged counts) printed beside counts of all rows (`tahoemap/html_map.py:947-954, 1098-1099, 1177-1179, 3877, 4009-4010`).
- Change: Kept: flag tallies by id beside counts of all rows; they select nothing.

#### MAP-57 — TWIN — package `map`
- Finding: Corrected folds, z, calls and module z shown without uncorrected twins (`tahoemap/html_map.py:1107-1108, 1172-1176, 1241, 950-954, 3956-3958, 3996-3997`).
- Change: Drug and line rows embed and print the twins `lfc_W0`, `z_unscaled`, `call_unscaled`, line `_unscaled` counts and best z; modules `module_pooled_z_unscaled` (R9).

#### MAP-58 — UNCAP — package `map`
- Finding: A line's strongest drug-dose hidden when its |z| is below the per-line cut (`tahoemap/html_map.py:1155, 1166-1167, 1173-1176, 3995, 4030`).
- Change: Each line row prints its best drug-dose each way with lfc and z regardless of the per-line cut (4.2 `lines`).

#### MAP-60 — FIX — package `map`
- Finding: why code -2 also for genes absent from embed/genes.parquet (wrong reason) (`tahoemap/html_map.py:973, 979, 4184`).
- Change: `why` codes: -3 = "no row in embed/genes.parquet", distinct from the in_fit rule; the stamp counts each code.

#### MAP-61 — NUMBERS-ONLY — package `map`
- Finding: '⚠ not on the map' texts as a verdict (`tahoemap/html_map.py:2316, 4183-4184, 4469, 4543, 2741`).
- Change: "not on the map" is replaced by `no map position (n_responsive_contexts = w; min_responsive = m)` with embed's numbers (R6).

#### MAP-62 — NUMBERS-ONLY — package `map`
- Finding: EFO texts reading consequences of evidence_flagged_only (`tahoemap/html_map.py:4097-4098, 2319, 3923, 4055, 4076, 4180, 4535`).
- Change: The text is the flag id `gene_calls_only_at_flagged_dd` (space) rendered from the registry with its counts; no consequence wording.

#### MAP-65 — FIX — package `map`
- Finding: Duplicate annotation rows for one col: last row in file order wins (`tahoemap/html_map.py:1006-1021`).
- Change: `reference/genes.parquet` is read with its key check (one row per col, R10); duplicates stop the stage.

#### MAP-67 — UNCAP — package `map`
- Finding: Drug-effect rows with z = 0 or NaN in no list or count (`tahoemap/html_map.py:1096-1099`).
- Change: Counts `n_dd_z_zero` and `n_dd_z_nan` are embedded and printed beside the z > 0 / z < 0 counts (4.2 `genes`).

#### MAP-69 — LABEL-FREE — package `map`
- Finding: Drug list ties in z kept in row order (`tahoemap/html_map.py:1100`).
- Change: Drug list ties by dd key, marked (R4).

#### MAP-70 — FLAG — package `map`
- Finding: Drug lists capped with the alert keep rule (`tahoemap/html_map.py:1103-1104, 1112-1113`).
- Change: Drug lists are first `map_n_drugs` by z each way only (R3).

#### MAP-71 — FIX — package `map`
- Finding: Whole drug_effects / line_effects / relations read into pandas: about 7-10 GB peak at real size (`tahoemap/html_map.py:1028-1031, 1085-1114, 1120-1122`).
- Change: gene_dd, line_effects and relations are read by row-group blocks of 256 cols (`read_rows(key_range)`); the per-col lists are built per block (4.4); peak 0.50 GB at REAL_DIMS.

#### MAP-72 — NUMBERS-ONLY — package `map`
- Finding: Drug table words ('significantly', 'read it with that in mind', 'technical-artifact') (`tahoemap/html_map.py:3943-3977, 4196-4199, 4540`).
- Change: Drug table texts are column definitions from the FileSpecs (lfc, z, q, call rule from effects info) (R6).

#### MAP-73 — UNCAP + FLAG — package `map`
- Finding: Lines where the gene is not expressed dropped; N counts expressed lines only (`tahoemap/html_map.py:1123-1124, 1182-1185, 3981-3982, 4017-4019, 4542`).
- Change: All L lines are candidates, N = L; `expressed` (tensor's measured mask) is a column; unexpressed rows show core `line_cpm_lt_frac_pooled_cpm` by id.

#### MAP-74 — FLAG — package `map`
- Finding: Lines added to the preview by their clean count (top_c) (`tahoemap/html_map.py:1129-1141, 1147`).
- Change: Lines are ranked by (n_dd_up + n_dd_down over every drug-dose, response_sd, line); flag tallies are columns, not a rank key.

#### MAP-75 — UNCAP — package `map`
- Finding: Lines with score 0 dropped; special case of 2 lines by response_sd (`tahoemap/html_map.py:1141-1147`).
- Change: Every line is ranked by (count desc, response_sd desc, line); first `map_n_lines` with k of L; no score-0 drop and no special case.

#### MAP-76 — LABEL-FREE — package `map`
- Finding: Line ties by line_effects row order (`tahoemap/html_map.py:1138, 1142`).
- Change: Line ties by line key, marked (R4).

#### MAP-78 — FIX — package `map`
- Finding: Old-tables fallback: line counts and best over clean drug-doses only (`tahoemap/html_map.py:1125-1132, 3984, 4027, 1192`).
- Change: The map requires tables' over-every-dd columns (FileSpec check); the clean-only path is deleted.

#### MAP-79 — NUMBERS-ONLY — package `map`
- Finding: Line table words ('can arise by chance', 'responds most', 'caveat') (`tahoemap/html_map.py:3978-4031, 4542`).
- Change: Line table texts are column definitions and the cut's value and source (`tables/info.json` `line_z_threshold`, `line_z_expected_chance` when recorded).

#### MAP-80 — KEEP — package `map`
- Finding: Drug-dose and line labels shown for display (`tahoemap/html_map.py:1196-1219, 3823`).
- Change: Kept: labels are display only (R7); joins use keys (MAP-108, -114, -115, -147).

#### MAP-81 — NUMBERS-ONLY — package `map`
- Finding: 'arms move opposite' wording and the n_minus > 0 fallback (`tahoemap/html_map.py:1235, 2318, 2386-2389, 2809-2810, 3176, 3908-3910, 3919-3925, 4179, 4530, 4534`).
- Change: Module text: `n_plus = a, n_minus = b, mean cos between arms = c, arms_opposite = 0/1` from graph; the `n_minus > 0` fallback goes.

#### MAP-82 — FIX — package `map`
- Finding: module_pooled_z.npy rows assumed in module order; a mismatch falls back silently (`tahoemap/html_map.py:1226-1231, 1240-1241`).
- Change: The module axis of `module_pooled_z.npy` is read from graph's FileSpec (`graph/modules.parquet` row order = axis 0); a length mismatch stops the stage.

#### MAP-85 — NUMBERS-ONLY — package `map`
- Finding: Module card words 'raise', 'lower' (`tahoemap/html_map.py:3883-3933`).
- Change: Module card headings `module pooled z (definition), descending / ascending`; flags in the flag cell.

#### MAP-86 — KEEP — package `map`
- Finding: Module labels cut at 60 / 46 characters, marked with '…' (`tahoemap/html_map.py:2165-2166, 3364`).
- Change: Kept: label cuts at 60 / 46 characters marked with `…` and the full label in the legend.

#### MAP-87 — FIX — package `map`
- Finding: Missing layout coordinates drawn at the origin (`tahoemap/html_map.py:1253-1255`).
- Change: Tokens with NaN coordinates are not drawn and not placed at the origin; the side panel prints `x, y: no value`; `genes_drawn` counts the drawn ones (a value, not a flag: section 11).

#### MAP-88 — KEEP — package `map`
- Finding: Layout coordinates rounded to 2 decimals and scaled by quantiles (`tahoemap/html_map.py:1253-1255, 2027-2035`).
- Change: Kept: coordinates rounded to 3 significant digits and quantile-scaled for drawing; graph's files hold the full values.

#### MAP-89 — NUMBERS-ONLY — package `map`
- Finding: Layout tab titles and notes read meaning into distances ('mushed', 'means little') (`tahoemap/html_map.py:1703-1708, 1719, 2037-2041, 2533, 4632, 4637`).
- Change: Layout titles `t-SNE of 1 - abs(cos)`, `t-SNE of 1 - cos`, with the graph params; the notes on meaning go.

#### MAP-90 — NUMBERS-ONLY — package `map`
- Finding: Green / red 'moves with / opposite' colours and texts (`tahoemap/html_map.py:1560, 1747-1749, 2217, 2226, 2240, 2941-2942, 3110, 3141, 3148, 3192, 3222, 3646, 3654, 3660, 4067, 4192-4193, 4536, 4558`).
- Change: cos colours: two neutral colours with legend `cos > 0` / `cos < 0` and grey for cos == 0 (4.3); green/red and the words go.

#### MAP-91 — FIX — package `map`
- Finding: cos == 0 drawn red in panels but green in map edges (`tahoemap/html_map.py:2217, 2226, 3141, 3148, 3192, 3222, 3646, 3654, 3660, 4067 versus 3102, 3110`).
- Change: cos == 0 after rounding to the shown precision is grey in panels and edges alike (4.3); checked by `test_map::browser`.

#### MAP-92 — KEEP — package `map`
- Finding: Module numbers drawn on the map only for modules 1-40 (`tahoemap/html_map.py:2139-2158`).
- Change: Kept: module numbers drawn for modules 1-40; every module is in the legend with its count.

#### MAP-93 — KEEP — package `map`
- Finding: Overlapping labels skipped; physics labels capped at about 450 (`tahoemap/html_map.py:1853-1862, 2235-2241, 3178-3198`).
- Change: Kept: label overlap and the physics cap of about 450 labels are drawing rules; every gene is reachable by hover, search and the side panel.

#### MAP-94 — NUMBERS-ONLY — package `map`
- Finding: Physics texts ('arms of a pathway', 'means a lot') (`tahoemap/html_map.py:2675-2677, 4555-4557`).
- Change: Physics help states the forces (AN-25 formulas and parameters) and the sign switch rule (cos < 0 springs) only.

#### MAP-95 — OPTION-OFF — package `map`
- Finding: Physics Evidence filter defaults to 'both or one half' (`tahoemap/html_map.py:2693-2694, 2712, 2747, 2644, 2662, 2789, 4565`).
- Change: Default evidence filter `every relation`; when a filter is on, each tab states `k of N relations shown (filter: ...)`.

#### MAP-96 — OPTION-OFF — package `map`
- Finding: Physics Min |cos| slider defaults to 0.30 (`tahoemap/html_map.py:2692, 2712, 2644, 2662, 2789, 3383, 3390-3391`).
- Change: Default min abs(cos) 0 for relation edges; graph edges unfiltered (graph's own min_edge applied by graph); the filter state prints k of N.

#### MAP-97 — UNCAP — package `map`
- Finding: Neighbourhood Max genes 300 without a count of genes left out (`tahoemap/html_map.py:2685, 2712, 2755, 2770, 3395`).
- Change: Neighbourhood: candidates counted at each depth, `300 of N genes (depth d)`.

#### MAP-98 — UNCAP — package `map`
- Finding: Module tab ring cap max(30, 2 nIn) without a count (`tahoemap/html_map.py:2794-2799`).
- Change: Module tab: `k of N outside genes (1 hop)` in the info box.

#### MAP-99 — KEEP — package `map`
- Finding: Physics positions depend on frame timing (`tahoemap/html_map.py:2455-2633, 2998-3045`).
- Change: Kept: physics positions are a live display, never written to a file.

#### MAP-100 — KEEP — package `map`
- Finding: Constant seeds for jiggle, placement and tour (`tahoemap/html_map.py:2468-2469, 2825, 3476`).
- Change: Kept: seeds are constants or sizes (4.1).

#### MAP-101 — NUMBERS-ONLY — package `map`
- Finding: Physics info and tooltip words ('moves with', 'probable direction') (`tahoemap/html_map.py:2739-2742, 2769-2772, 2808-2811, 2820-2821, 2936-2950, 3205-3209, 3222-3228`).
- Change: Physics info and tooltips print `cos = x` and the spring rule; direction texts go with MAP-128.

#### MAP-102 — KEEP — package `map`
- Finding: Tour text: a true-projection statement (mathematical) (`tahoemap/html_map.py:3686-3689, 4554`).
- Change: Kept: the true-projection statement (a mathematical property of linear projections).

#### MAP-103 — KEEP — package `map`
- Finding: Compass draws the 6 longest axes (`tahoemap/html_map.py:3666-3680`).
- Change: Kept: the compass draws 6 axes; the axis selectors list every axis with its var %.

#### MAP-108 — LABEL-FREE — package `map`
- Finding: A drug's doses joined by drug-name string (`tahoemap/html_map.py:1414-1416, 1425`).
- Change: A drug's doses are joined by `drug_rank` from tables drugdoses (keys); the drug-name join goes (4.2 `dd`).

#### MAP-110 — FIX — package `map`
- Finding: Any mechanisms exception leaves every drug without classes (`tahoemap/html_map.py:1420-1422`).
- Change: The `mechanisms` import is removed (R2: suite classes only with `--with-suite-lists` from `xref/crossref/dds.parquet`); an unreadable input stops the stage (R10).

#### MAP-114 — LABEL-FREE — package `map`
- Finding: Selective lists keyed by cell_name; comma text parse; dd ties by index (`tahoemap/html_map.py:1343-1345, 1349-1361, 1439`).
- Change: Selective lists are keyed by `line` of `drug_line_response`; no comma-text parse; dd ties by dd key.

#### MAP-115 — LABEL-FREE — package `map`
- Finding: Drug of a drug-dose found by cutting its label (`tahoemap/html_map.py:4356-4363`).
- Change: The drug index per drug-dose (`drug_rank`) is embedded in `dd`; no label cut.

#### MAP-116 — NUMBERS-ONLY — package `map`
- Finding: Drug-dose card words ('genes moved') (`tahoemap/html_map.py:4321-4325, 4333-4377`).
- Change: Drug-dose card keeps the definitions; counts print as `n with q_up < Q_CUT and lfc >= LFC_MIN` with the values from effects info.

#### MAP-117 — KEEP — package `map`
- Finding: Line card K = 10 with 'k of N' (`tahoemap/html_map.py:4379, 4397-4401`).
- Change: Kept: line card first 10 with `k of N` and the explorer link (N per MAP-113's owner).

#### MAP-118 — DELETE — package `map`
- Finding: Literature-review layer (lit, lit_v, badges, CSS, legend, stamp keys) (`tahoemap/html_map.py:1258, 1303, 1450-1488, 1537, 1651-1657, 4032-4042, 4047-4050, 4077`).
- Change: `_literature`, `lit`, `lit_v`, `LIT`, `litBadge`, their CSS, legend and stamp keys are deleted.

#### MAP-120 — DELETE — package `map`
- Finding: DirBlock: probable-direction rows with arrows, grades and sign words (`tahoemap/html_map.py:706-905, 1267-1273, 1296, 1520, 1540-1543`).
- Change: DirBlock, the `dir` key and its stamp keys are deleted; a comparisons block (`_comparisons_block`, R18) embeds CV rows for the shown gene with numbers and k of N, no arrows or grades.

#### MAP-121 — DELETE — package `map`
- Finding: Direction readings only for the cap-shown rows chosen by alerts (`tahoemap/html_map.py:846-851`).
- Change: Deleted with MAP-120; the comparisons block lists CV rows in CV order for every entry, independent of flags.

#### MAP-122 — DELETE — package `map`
- Finding: false_words / _pct_text ('false', 'non-specific' arrows) (`tahoemap/html_map.py:737-761`).
- Change: `false_words` / `_pct_text` are deleted; pseudo-group rates print as numbers with their definition from comparisons info.

#### MAP-123 — FIX — package `map`
- Finding: q of 0 written '< 1e-45' (`tahoemap/html_map.py:734, 742-745`).
- Change: q prints from `log10_q` via `common.fmt_q(log10_q=...)` (R8), e.g. `1e-123`.

#### MAP-124 — FIX — package `map`
- Finding: direction_view load errors swallowed (`tahoemap/html_map.py:782-787`).
- Change: The comparisons block: comparisons absent -> `0 of 0 rows: comparisons not run`; present but unreadable -> the stage stops (R10, R18).

#### MAP-125 — DELETE — package `map`
- Finding: Direction sources listed alphabetically in the help (`tahoemap/html_map.py:888, 4596`).
- Change: Deleted with MAP-120; the comparisons block orders sources by count of rows, ties by key.

#### MAP-126 — DELETE — package `map`
- Finding: Unknown direction kind or grade coded silently; bit overflow (`tahoemap/html_map.py:831`).
- Change: Deleted with MAP-120.

#### MAP-127 — DELETE — package `map`
- Finding: Page-script direction rows, arrows and keys (`tahoemap/html_map.py:1721, 1866-2024, 2171-2212, 2330-2347, 4639-4640`).
- Change: The page-script direction rows, arrows and keys are deleted.

#### MAP-128 — DELETE — package `map`
- Finding: Neighbourhood 'Direction' mode adds genes and arrows (MAXA cap by alerts) (`tahoemap/html_map.py:2683-2688, 2716, 2729-2737, 2762-2768, 2894-2935, 3086-3095, 3131, 3193-3194, 3398, 3433-3435`).
- Change: The neighbourhood Direction mode, its arrows and MAXA are deleted.

#### MAP-129 — DELETE — package `map`
- Finding: Side-panel Upstream / Downstream (probable) sections and source cards (`tahoemap/html_map.py:4099-4164, 4416-4452, 4466, 4250-4254`).
- Change: The side-panel Upstream / Downstream sections and source cards are deleted; the comparisons section lists CV rows with numbers only.

#### MAP-130 — DELETE — package `map`
- Finding: HOWTO_DIR help text (`tahoemap/html_map.py:4567-4605`).
- Change: `HOWTO_DIR` is deleted.

#### MAP-131 — FIX + TEST — package `map`
- Finding: Rule numbers hard-coded as literals in page texts; gv defaults printed as measured (`tahoemap/html_map.py:2389, 3910, 3946, 3950, 3966-3967, 3986, 4028, 4051, 4053-4054, 4084, 4090-4091, 4093, 4323, 4393-4394, 4496, 4529-4530, 4538-4539, 4542, 4561-4562, 2693, 4046`).
- Change: Every number in a page text comes from the stamp (params, the run's info.json values, registry thresholds) by name; `test_map::no_literal_rules` greps the JS for numeric literals in text strings against an allow list (drawing constants).

#### MAP-132 — FIX — package `map`
- Finding: allow_nan=False crashes on NaN passed through from info.json (`tahoemap/html_map.py:1491-1496`).
- Change: Every float passed through from info.json is R15-coded (NaN -> null, infinities as strings) before `json.dumps(allow_nan=False)`.

#### MAP-133 — FIX — package `map`
- Finding: Process-wide RuntimeWarning filter (`tahoemap/html_map.py:1510`).
- Change: The process-wide filter is removed; `np.errstate` around the block computations only (R12).

#### MAP-135 — FIX + TEST — package `map`
- Finding: Page about 90-110 MB at D5 size; only a warning above 25 MB (`tahoemap/html_map.py:322, 1516-1519`).
- Change: Data above `map_inline_max_mb` go to `gene_map_data/part_NN.js` parts of at most `map_part_max_mb` (4.2); `test_scale --stages map` records page and part sizes and time at REAL_DIMS.

#### MAP-136 — KEEP — package `map`
- Finding: Atomic write with the Windows retry of replace_file (`tahoemap/html_map.py:1521-1525`).
- Change: Kept: atomic write with `common.replace_file` retry for the page and each part (R14).

#### MAP-137 — FIX — package `map`
- Finding: Each large part encoded a second time to measure its size (`tahoemap/html_map.py:1527-1528`).
- Change: Parts are measured while encoding once (each data key encoded separately and joined, 4.4).

#### MAP-138 — NUMBERS-ONLY — package `map`
- Finding: Alert legend and capNote wording describing the flag-dependent cap (`tahoemap/html_map.py:3849-3882, 3894-3895, 3968, 4074-4075, 4150, 4535`).
- Change: The legend and cap notes say `first k by <rank definition> of N; f of them with a flag`.

#### MAP-139 — NUMBERS-ONLY — package `map`
- Finding: whyOut wording ('trustworthy', 'not enough') (`tahoemap/html_map.py:4081-4096`).
- Change: `whyOut` prints the inclusion rule as a formula with the gene's numbers (embed `min_responsive`, `n_responsive_contexts`).

#### MAP-140 — NUMBERS-ONLY — package `map`
- Finding: Gene card headings ('Moves with', 'raise', 'lower', 'responds most') (`tahoemap/html_map.py:4165-4201`).
- Change: Gene card headings by definition (`Partners, by relations rank (abs cos)`, `Drug-doses with z > 0, by z`) (4.3).

#### MAP-141 — NUMBERS-ONLY — package `map`
- Finding: ppText sentence chosen by a 0.5 cut; 'means little' (`tahoemap/html_map.py:4499-4515`).
- Change: `ppText` prints `x% of the gene's first k partners are in its module (k = ...)` with no 0.5 cut and no reading.

#### MAP-142 — NUMBERS-ONLY — package `map`
- Finding: HOWTO_MAPS reading ('related', 'pathway', 'mushed') (`tahoemap/html_map.py:4528-4543`).
- Change: HOWTO_MAPS is generated from definitions of each layout, the module rule (graph/info.json numbers) and each panel's order.

#### MAP-143 — NUMBERS-ONLY — package `map`
- Finding: HOWTO_PHYS wording ('arms of a pathway', 'watch the arms part') (`tahoemap/html_map.py:4546-4566`).
- Change: HOWTO_PHYS is generated from the force formulas and parameters (AN-25), the filters and their defaults (MAP-95, -96).

#### MAP-144 — UNCAP — package `map`
- Finding: Search list MAX 14 without 'k of N' (`tahoemap/html_map.py:4236-4264, 4462-4471`).
- Change: The search dropdown's last line is `14 of N matches` with a link to the explorer search.

#### MAP-145 — KEEP — package `map`
- Finding: Search results ordered by name length and alphabet (`tahoemap/html_map.py:4241, 4253, 4294-4295`).
- Change: Kept: name search is a look-up by label (R7: navigation), ordered label prefix, then symbol, then token id, ties by col.

#### MAP-146 — FIX — package `map`
- Finding: CM.has_artifact parses flag text when the clean column is absent (`tahoemap/html_map.py:1092, 1158-1160, 1203-1206, 294`).
- Change: `CM.has_artifact` is not called; the map reads `flag_ids` columns and registry levels (R5).

#### MAP-147 — LABEL-FREE — package `map`
- Finding: Vault note links looked up by drug name and line name (`tahoemap/html_map.py:1322-1330, 1372-1374, 1430, 1443`).
- Change: Note links come from `vault/.tahoemap-paths.json`, keyed by col, dd, drug_rank, line, plate and module (3.2); no name look-up.


### 14.5 Look-ups and explorer audit (178 items)

#### LOOKUPS-EXPLORER-01 — NUMBERS-ONLY — package `lookups`
- Finding: the module docstring words the look-ups as interpretations (probable direction, clean, rough, mimic) (`tahoemap/query.py:1-81`).
- Change: The query.py docstring lists each command's sections (5.2) by definition, orders and caps (R3, R4) and params (5.1); the words go (R6).

#### LOOKUPS-EXPLORER-02 — FIX — package `lookups`
- Finding: direction_view is imported at module top; replacing it (3.5) breaks every query sub-command (`tahoemap/query.py:99`).
- Change: `direction_view` is not imported; comparisons come from `surfaces.comparisons_section` with the lazy `comparisons_view` import (R18), so every sub-command runs when comparisons has not run.

#### LOOKUPS-EXPLORER-05 — DELETE — package `lookups`
- Finding: without embed, query re-derives "active, trustworthy" drug-doses from flag tokens (`tahoemap/query.py:116, 601-612`).
- Change: The fallback that re-derives active drug-doses from flag tokens is deleted; without embed, `similar` prints `0 of 0 rows: embed not run` (5.2).

#### LOOKUPS-EXPLORER-06 — FIX — package `lookups`
- Finding: a q stored as 0 (float32 underflow) prints as "< 1e-45"; the real magnitude is lost (`tahoemap/query.py:180-190`).
- Change: q prints from `log10_q*` via `common.fmt_q(log10_q=...)` (R8); `< 1e-45` goes.

#### LOOKUPS-EXPLORER-07 — FIX — package `lookups`
- Finding: _table drops whole columns when the console is narrow, without saying which (`tahoemap/query.py:237-285`).
- Change: `surfaces.to_console` names every column dropped for width under the table (`2 of 9 columns left out for width: ...; --wide shows them`); `--wide` and non-tty output drop none (5.1).

#### LOOKUPS-EXPLORER-08 — FIX — package `lookups`
- Finding: names and texts are cut (_cut, _wrap(max_lines)) without a mark of how much is left out (`tahoemap/query.py:206, 224, 1274, 2948-2995`).
- Change: Every cut text ends with `... (k of N characters)`; `--wide` cuts nothing (5.1).

#### LOOKUPS-EXPLORER-09 — NUMBERS-ONLY — package `lookups`
- Finding: flag strings are turned into words ("explains", "read with care", "may reflect the artifact") (`tahoemap/query.py:288-358`).
- Change: Flags print as ids with `flags.render` texts and one legend (R5); the words go.

#### LOOKUPS-EXPLORER-10 — NUMBERS-ONLY — package `lookups`
- Finding: lfc_vs_dmso is printed as "the rough DMSO-referenced fold" with "(other sign)" (`tahoemap/query.py:360-369`).
- Change: `lfc_vs_dmso` prints under its column name with the definition line and `lfc_vs_dmso_W0` (R9, R16); the tables flag `dd_gene_vehicle_ref_sign_differs` by id.

#### LOOKUPS-EXPLORER-11 — UNCAP — package `lookups`
- Finding: _capped shows the top strongest plus the top strongest without an alert: flags decide which rows show (`tahoemap/query.py:411-418`).
- Change: No list is selected by flags: every list is `surfaces.cap(order, top)` of its declared order (R3); flag ids are a column.

#### LOOKUPS-EXPLORER-12 — UNCAP — package `lookups`
- Finding: the 17 call sites of _capped / cap_keep pass a flag-derived ok (clean, no alert, no noise RNA) (`tahoemap/query.py:978-3132 (17 call sites)`).
- Change: `_capped` and all 17 `cap_keep` call sites are replaced by `surfaces.cap(order, top)` (R3); no `ok` argument.

#### LOOKUPS-EXPLORER-13 — FIX — package `lookups`
- Finding: pq silently drops requested columns a parquet does not have (`tahoemap/query.py:523-534`).
- Change: `pq` is replaced by `common.read_rows` with the FileSpec check (R10): a missing requested column stops the command naming file and column.

#### LOOKUPS-EXPLORER-14 — NUMBERS-ONLY — package `lookups`
- Finding: the per-line cut falls back to 4.0 and is worded "a per-line z of 4-5 can arise by chance" (`tahoemap/query.py:647-664`).
- Change: `LINE_Z_FALLBACK` is removed; the cut prints from `tables/info.json["line_z_threshold"]` with its source, or `per-line cut: not recorded (tables/info.json)`; the chance sentence goes.

#### LOOKUPS-EXPLORER-15 — NUMBERS-ONLY — package `lookups`
- Finding: module arms are worded "single-armed" / "move in opposite directions under the same drugs" (`tahoemap/query.py:684-692`).
- Change: Module arms print as `n_plus = a, n_minus = b, mean cos between arms = c, arms_opposite = 0/1` (G9).

#### LOOKUPS-EXPLORER-18 — FIX — package `lookups`
- Finding: a gene name that maps to several columns names only cols[1:6], without "k of N" (`tahoemap/query.py:798-801`).
- Change: A name of several tokens lists every match (col, token_id, label, reads_total) with k of N, all with `--top all`, and exits 2 (5.2, R7).

#### LOOKUPS-EXPLORER-19 — FIX — package `lookups`
- Finding: an unknown line lists the first 20 lines and " ..." without the total (`tahoemap/query.py:856`).
- Change: An unknown line lists the first 20 lines with `20 of 50 lines` and the closest matches by `surfaces.resolve`; `--top all` lists all.

#### LOOKUPS-EXPLORER-20 — KEEP — package `lookups`
- Finding: look-ups by label, symbol, alias, salt base and line name are navigation; the chosen column is by index (`tahoemap/query.py:749-858, 1621-1640`).
- Change: Kept: label, symbol, alias, salt-word and line-name look-ups are navigation by `surfaces.resolve` (R7); the result is a key.

#### LOOKUPS-EXPLORER-21 — XREF — package `lookups`
- Finding: each partner row carries reference annotations (STRING, family, pathway) beside its numbers (`tahoemap/query.py:860-888, 969-1016`).
- Change: Partner rows print relations numbers only; STRING, family and pathway move to X2 after the numbers, headed `Cross-reference:` (R1).

#### LOOKUPS-EXPLORER-22 — NUMBERS-ONLY — package `lookups`
- Finding: "NOVEL", "NOVEL CANDIDATE", "readthrough?" and evidence words are verdicts (`tahoemap/query.py:860-888, 2851-2860`).
- Change: `NOVEL`, `NOVEL CANDIDATE`, `readthrough?` and evidence words are deleted; partner rows print `half_rule_code`, `same_sign_halves`, `fdr` and relations flag ids.

#### LOOKUPS-EXPLORER-24 — UNCAP — package `lookups`
- Finding: the single-line view is ordered by (-n lines, -max |z|, dd) and capped at 3 by clean (`tahoemap/query.py:1018-1054`).
- Change: The single-line view (G6, `--single-lines`) is every row of `tables/drug_line_top` by stored rank, first `top` with k of N; no clean cap.

#### LOOKUPS-EXPLORER-26 — KEEP — package `lookups`
- Finding: a damaged direction folder becomes one sentence instead of a traceback (`tahoemap/query.py:1066`).
- Change: Kept for comparisons: an absent comparisons folder prints `0 of 0 rows: comparisons not run`; a present but unreadable file stops the command with its error (R10, R18).

#### LOOKUPS-EXPLORER-27 — NUMBERS-ONLY — package `lookups`
- Finding: an HGNC match through an alias is printed as "tentative" (`tahoemap/query.py:1262`).
- Change: The match prints as stored: `matched by: alias_symbol` (X1); `tentative` goes.

#### LOOKUPS-EXPLORER-28 — XREF — package `lookups`
- Finding: the gene header prints HGNC, UniProt function text and aliases before the numbers (`tahoemap/query.py:1262-1275`).
- Change: The gene report starts with G1 numbers; HGNC, UniProt text and aliases move to X1 after the numbers (R1).

#### LOOKUPS-EXPLORER-29 — NUMBERS-ONLY — package `lookups`
- Finding: "tracks the S / G2M programme ... drugs that shift the cell cycle move it" at |r| >= 0.5 (`tahoemap/query.py:1288-1296`).
- Change: `corr_with_s` and `corr_with_g2m` print for every gene in X3 with their xref definition; no 0.5 cut, no sentence.

#### LOOKUPS-EXPLORER-30 — NUMBERS-ONLY — package `lookups`
- Finding: the module line names "a driving drug class or a lineage" and "the opposite arm moves the other way" (`tahoemap/query.py:1310-1331`).
- Change: The module line prints module numbers only (G9); labels and best sets in X4.

#### LOOKUPS-EXPLORER-31 — FIX — package `lookups`
- Finding: the arm names are cut at 8 genes per arm with no "k of N" (`tahoemap/query.py:1316-1317`).
- Change: Arm member lists print `8 of n_plus` / `8 of n_minus` by member_order; `--top all` prints all.

#### LOOKUPS-EXPLORER-32 — UNCAP — package `lookups`
- Finding: RAISED / LOWERED BY caps by clean and opens the single-line view when < 3 clean pooled rows (`tahoemap/query.py:1336-1400`).
- Change: G3 / G4 are first `top` rows by z each way over every drug-dose (R3); the single-line view is opened only by `--single-lines`.

#### LOOKUPS-EXPLORER-34 — NUMBERS-ONLY — package `lookups`
- Finding: notes "doses share a plate", "a response in fewer than about half of the lines", "* significant" (`tahoemap/query.py:1395-1408`).
- Change: Notes become counts: wells per plate per dose (D2), `n_lines with abs(z) >= cut` with the cut's source, and the stored `call` column with effects' rule; no `*`.

#### LOOKUPS-EXPLORER-35 — FIX — package `lookups`
- Finding: lines are sorted by (n, max |z|) with ties left in file order and not marked (`tahoemap/query.py:1410-1516`).
- Change: Lines sort by (n desc, max abs z desc, line), tie groups marked `2=` (R4).

#### LOOKUPS-EXPLORER-36 — UNCAP — package `lookups`
- Finding: IN WHICH CELL LINES keeps the top lines plus the top clean lines and adds a "no artifact flag:" row (`tahoemap/query.py:1440-1480`).
- Change: The line section is every line by the declared order, first `top` with k of L; the clean rows and the `no artifact flag:` row go.

#### LOOKUPS-EXPLORER-41 — XREF — package `lookups`
- Finding: other forms of a drug and "(same compound)" marks come from the name-derived salt_base (`tahoemap/query.py:1651, 1820, 2109-2211`).
- Change: Other forms of a drug come from `xref/crossref/drugs.parquet` `salt_words_removed` groups in X5 (xref, after the numbers); `same compound` goes.

#### LOOKUPS-EXPLORER-42 — XREF — package `lookups`
- Finding: approval, ChEMBL mechanisms, the disagreement alert, moa_fine and targets sit inside numeric lists (`tahoemap/query.py:1661-1667, 1815-1829, 1956-1994, 2109-2211`).
- Change: Approval, ChEMBL mechanisms, moa_fine and targets move to X5 / X6 after the numbers (R1); the disagreement alert is the xref flag id.

#### LOOKUPS-EXPLORER-44 — NUMBERS-ONLY — package `lookups`
- Finding: the PER DOSE legend says the tables "decide whether the shift explains" a change (`tahoemap/query.py:1695-1700`).
- Change: The PER DOSE legend gives column definitions and the xref `cc_share` definition (R6).

#### LOOKUPS-EXPLORER-45 — FIX — package `lookups`
- Finding: several rankings use np.argsort without kind="stable"; ties fall in an arbitrary order (`tahoemap/query.py:1805, 2454, 2479, 2504, 2928, 3128, 3176-3182`).
- Change: Every ranking uses `keys.sort_with_ties` / `np.lexsort` with the entity key last (stable, R4).

#### LOOKUPS-EXPLORER-46 — NUMBERS-ONLY — package `lookups`
- Finding: similar-drug rows are annotated "vector is mostly noise", "dose not trustworthy" (`tahoemap/query.py:1768-1829`).
- Change: Similar-drug rows print embed's numbers (cos, rank, `n_responsive`) and flag ids; the words go.

#### LOOKUPS-EXPLORER-47 — NUMBERS-ONLY — package `lookups`
- Finding: "LINES IT DEPLETES" / "deplete" names DD_Az <= -3 (`tahoemap/query.py:1857-1882, 2499-2518`).
- Change: The heading is `Lines, by abundance_z ascending`; the tables flag `dl_abundance_z_le` by id with its registry threshold; `DEPLETE_Z` is removed.

#### LOOKUPS-EXPLORER-48 — FIX — package `lookups`
- Finding: the most / least sensitive lines are capped at min(top, 8, len // 2) and worded "typical line" (`tahoemap/query.py:1883-1902`).
- Change: Lines by response_strength: first `top` each way with k of L (P4); `typical line` goes; the definition of beta (1 = the median line's slope) is printed.

#### LOOKUPS-EXPLORER-49 — NUMBERS-ONLY — package `lookups`
- Finding: per-dose notes: "like a neighbouring well", "resembles another class", "comparison groups that explain them", "unexpected similarity", "respond out of proportion" (`tahoemap/query.py:1995-2040`).
- Change: These texts are deleted; P5-P7 print numbers and flag ids; comparisons rows are CV rows (R18).

#### LOOKUPS-EXPLORER-52 — KEEP — package `lookups`
- Finding: without a signature, similar drug-doses are listed in stored order and the output says so (`tahoemap/query.py:2151-2211`).
- Change: Kept: without a signature, similar drug-doses list in stored order and the output says `stored order (no signature given)`.

#### LOOKUPS-EXPLORER-55 — LABEL-FREE — package `lookups`
- Finding: SPECIFICALLY HIGH caps by a symbol pattern (NOISE_RNA_RE) and a 10 CPM cut (`tahoemap/query.py:2434-2475`).
- Change: `NOISE_RNA_RE` and the 10 CPM cut no longer select rows; L2 lists every token by spec value, first `top`; `specific_min_cpm` is printed as a count (`n tokens with pooled CPM < 10`) (5.1).

#### LOOKUPS-EXPLORER-56 — NUMBERS-ONLY — package `lookups`
- Finding: SPECIFICALLY LOW is titled "deletions, silencing" and uses unstated cuts (`tahoemap/query.py:2477-2497`).
- Change: L3 heading `Tokens by spec value ascending` with the formula and the ratio and CPM numbers printed; `deletions, silencing` goes.

#### LOOKUPS-EXPLORER-57 — NUMBERS-ONLY — package `lookups`
- Finding: "OUT OF PROPORTION" names drug_line_response selective rows (`tahoemap/query.py:2520-2548`).
- Change: P4 heading `Lines, by sel_z descending`; selective rows carry the tables flag `dl_sel_z_ge_and_n_genes_ge` by id.

#### LOOKUPS-EXPLORER-59 — TEST — package `lookups`
- Finding: the pair report re-computes cos, halves and fdr instead of reading relations (`tahoemap/query.py:2594-2634`).
- Change: `pair` reads stored rows from relations (bit-equal); for an unstored pair it calls `relations.pair_cos` and `relations.fdr_at` (request `lookups--1`); `test_lookups::pair_equals_relations` checks equality on the fixture.

#### LOOKUPS-EXPLORER-60 — DELETE — package `lookups`
- Finding: _gene_flags_at re-derives gene flags with TB.cc_rule, nb_gene_mask and posunc (`tahoemap/query.py:2637-2682`).
- Change: `_gene_flags_at` is deleted; flags at the shared drug-doses come from gene_dd `flag_ids` (5.2 pair).

#### LOOKUPS-EXPLORER-62 — XREF — package `lookups`
- Finding: GENOME / KNOWN LINKS: "one locus: shared chromatin or read-through", STRING >= 400, 6 shared sets (`tahoemap/query.py:2865-2899`).
- Change: Locus, STRING and shared-set values move to X2 as stored (`distance_bp`, `same_chrom`, `string_score`, `n_shared_sets`); the reading words and cuts go.

#### LOOKUPS-EXPLORER-63 — TWIN — package `lookups`
- Finding: per-line agreement uses active, trustworthy drug-doses only (`tahoemap/query.py:2948-2995`).
- Change: Per-line agreement prints twice: over every drug-dose with both values finite and over embed's fit set (twin, 5.2 pair).

#### LOOKUPS-EXPLORER-64 — FIX — package `lookups`
- Finding: module 0 lists the first 60 symbols and " ..." after its count (`tahoemap/query.py:3012-3022`).
- Change: Module 0 members print `60 of N` and all with `--top all`.

#### LOOKUPS-EXPLORER-65 — XREF — package `lookups`
- Finding: the module report prints validation's label, weak label, label alert, best set, "driven by" (`tahoemap/query.py:3030-3075`).
- Change: Validation labels, weak label, label alert and best set move to X4 after the numbers (R1); `driven by` goes.

#### LOOKUPS-EXPLORER-66 — TWIN — package `lookups`
- Finding: RESPONSIVE LINES rank lines by spread over active drug-doses and 5 + 5 clean main drug-doses (`tahoemap/query.py:3150-3190`).
- Change: Responsive lines print two rankings: by spread over every drug-dose and over embed's fit set (twin); the clean main lists go.

#### LOOKUPS-EXPLORER-67 — FIX — package `lookups`
- Finding: signature scoring makes float64 copies of the D x gK z matrix and builds the null weights in lists (`tahoemap/query.py:3300-3342`).
- Change: Signature scoring reads only the needed columns of `DD_z.npy` and keeps one float32 clipped copy; null sets drawn as arrays (5.3); 0.6 GB at REAL_DIMS.

#### LOOKUPS-EXPLORER-68 — FIX — package `lookups`
- Finding: after 20 tries a repeated gene is accepted in a null set without notice (`tahoemap/query.py:3333-3337`).
- Change: Null members are drawn without replacement from the decile pool (5.3); no retry loop, no repeated gene.

#### LOOKUPS-EXPLORER-69 — FIX — package `lookups`
- Finding: missing z values count as 0 in signature scores and in the per-line view (`tahoemap/query.py:3300-3309, 3449-3493`).
- Change: Missing z values are left out of the means, `n_up_measured` / `n_down_measured` are printed per row (5.3).

#### LOOKUPS-EXPLORER-70 — NUMBERS-ONLY — package `lookups`
- Finding: without DD_z the signature reads drug_effects rows (z = 0 elsewhere) and calls the result "rough" (`tahoemap/query.py:3345-3358`).
- Change: Without `DD_z.npy` the command prints `signature: needs atlas/effects/DD_z.npy (effects not run)` and exits 2; no drug_effects fallback.

#### LOOKUPS-EXPLORER-71 — NUMBERS-ONLY — package `lookups`
- Finding: the signature section is titled "which drug-doses mimic it, and which reverse it" (`tahoemap/query.py:3395, 3417-3418`).
- Change: Headings `score > 0` / `score < 0` with the score definition (5.3).

#### LOOKUPS-EXPLORER-72 — KEEP — package `lookups`
- Finding: the null seed comes from the sorted query columns; rows rank by p, then score, then dd (`tahoemap/query.py:3385, 3417-3418`).
- Change: Kept and made explicit: seed `keys.label_free_seed("query.signature", *sorted(U), -1, *sorted(W))`; rows by (p, score, dd) (5.3).

#### LOOKUPS-EXPLORER-73 — FIX — package `lookups`
- Finding: query hides every RuntimeWarning (division by zero, invalid values) (`tahoemap/query.py:3528`).
- Change: The global filter is removed; `np.errstate` around the named computations with NaN counts on the last line (R12).

#### LOOKUPS-EXPLORER-74 — KEEP — package `lookups`
- Finding: characters a Windows console cannot show become '?', the alert sign '!' (`tahoemap/query.py:3494-3508`).
- Change: Kept: unprintable characters are replaced on a Windows console; the count of replaced characters is printed last (5.4).

#### LOOKUPS-EXPLORER-76 — NUMBERS-ONLY — package `explorer-data`
- Finding: VERSION comments record name-based joins (salt base, control sets by drug name, one driver row per gene) (`tahoemap/explorer.py:59-68`).
- Change: VERSION comments name the files, parts and keys added or removed per version (v5: volumes, `xr/` files, `cmp` parts, `d/volumes.js`, no direction or review files).

#### LOOKUPS-EXPLORER-77 — KEEP — package `explorer-data`
- Finding: size and path limits and the size guard keep files under GitHub and Windows limits and move, never drop (`tahoemap/explorer.py:69-90`).
- Change: Kept: size and path limits and the size guard (6.1, 6.2); `DATA_VOLUME_MAX_MB` added; files above `file_max_mb` are split by rows, never dropped.

#### LOOKUPS-EXPLORER-79 — NUMBERS-ONLY — package `explorer-data`
- Finding: ARRAY_DOCS describe poff as "rough" and lvd as "a sign check" (`tahoemap/explorer.py:132-179`).
- Change: `ARRAY_DOCS` are deleted; column docs in `d/docs.js` are the FileSpec definitions (lfc_vs_dmso with its formula, R16).

#### LOOKUPS-EXPLORER-80 — NUMBERS-ONLY — package `explorer-data`
- Finding: INVENTORY descriptions use "truly expresses", "probable direction", "novel", "positive controls", "explain them" (`tahoemap/explorer.py:182-364`).
- Change: INVENTORY descriptions are the FileSpec definitions of each source; the words go.

#### LOOKUPS-EXPLORER-81 — DELETE — package `explorer-data`
- Finding: INVENTORY maps review/** (literature reviews) inside the vault and the map (`tahoemap/explorer.py:182-364`).
- Change: INVENTORY entries for `review/**` are deleted (6.3 Not written).

#### LOOKUPS-EXPLORER-82 — FIX — package `explorer-data`
- Finding: _jsonable writes NaN and +-infinity as null in every JSON meta; the sign of an infinity is lost (`tahoemap/explorer.py:482-500`).
- Change: `_jsonable` follows R15 (NaN -> null, +inf / -inf as tagged strings); JS `TM.num` decodes them.

#### LOOKUPS-EXPLORER-83 — KEEP — package `explorer-data`
- Finding: integer columns are narrowed to int32 only when every value fits; else float64 (`tahoemap/explorer.py:508-590`).
- Change: Kept: int32 narrowing when every value fits, else float64; the dtype is recorded in each part's INNER_SPECS.

#### LOOKUPS-EXPLORER-84 — FIX — package `explorer-data`
- Finding: Src.json returns None for an unreadable or damaged JSON, the same as for an absent one (`tahoemap/explorer.py:834-842`).
- Change: `Src.json` uses `surfaces.read_json_strict`: absent -> `None` with the source listed as absent in `d/core.js`; damaged -> the stage stops (R10).

#### LOOKUPS-EXPLORER-85 — FIX — package `explorer-data`
- Finding: text sources are read with errors="replace": bad bytes become U+FFFD without notice (`tahoemap/explorer.py:844-849`).
- Change: Text is decoded with `errors="strict"`; a decode error stops the stage naming file and byte offset.

#### LOOKUPS-EXPLORER-86 — LABEL-FREE — package `explorer-data`
- Finding: without tables/drugs.parquet, drug ids (d/dr/NNN) follow sorted drug names (`tahoemap/explorer.py:1054`).
- Change: Drug ids are `drug_rank` from the keys tables (`dr/{drug_rank:03d}.js`); without keys the stage stops (R10).

#### LOOKUPS-EXPLORER-87 — FIX — package `explorer-data`
- Finding: the per-line cut silently falls back to TB.LINE_Z_FLOOR when tables/info.json lacks it (`tahoemap/explorer.py:1065`).
- Change: No fallback to `LINE_Z_FLOOR`; `d/core.js` records the cut from tables info with its source, or `not recorded`.

#### LOOKUPS-EXPLORER-88 — XREF — package `explorer-data`
- Finding: the search index carries mechanism classes, the annotation alert, drivers, TP53, module labels and direction groups (`tahoemap/explorer.py:1143-1185`).
- Change: The search index holds numeric entities only (label, symbol, token_id per key); xref terms go to `xr/search.js`, loaded when the user ticks `search cross-references` (6.3).

#### LOOKUPS-EXPLORER-91 — KEEP — package `explorer-data`
- Finding: "usable" counts used wells with at least min_cells (30) cells of the line; the pooling rule is upstream (`tahoemap/explorer.py:1213-1254`).
- Change: Kept: `usable` wells = wells with at least `min_cells` cells of the line (core's rule, with its value from core info).

#### LOOKUPS-EXPLORER-92 — NUMBERS-ONLY — package `explorer-data`
- Finding: d/linecpm.js documents line_measured as "the line truly expresses the gene" (`tahoemap/explorer.py:1284-1301`).
- Change: `line_measured` is documented by the tensor FileSpec definition of the measured mask (rule and threshold).

#### LOOKUPS-EXPLORER-95 — FIX — package `explorer-data`
- Finding: unmapped files are named in a warning, the first 20 only (`tahoemap/explorer.py:1383-1420`).
- Change: `d/files.js` lists every unmapped file; the warning prints `k unmapped files (all listed in d/files.js)`.

#### LOOKUPS-EXPLORER-97 — FIX — package `explorer-data`
- Finding: step B opens memory maps of W1, W2, Z, counts, posunc, poseff, plate_base and never closes them (`tahoemap/explorer.py:1422-1507`).
- Change: Step B reads the arrays inside `surfaces.open_maps` per block, closed before writing (R11, 6.7).

#### LOOKUPS-EXPLORER-99 — TEST — package `explorer-data`
- Finding: step C loads DD_lfc, DD_z, DD_qup, DD_qdn (and DD_poseff) whole as D x C float32 (`tahoemap/explorer.py:1510-1520`).
- Change: Step C reads `DD_*` rows by drug-dose blocks (`DD_*[d0:d1, :]`, DB = 16) instead of whole arrays; `test_scale --stages explorer` records peak memory at REAL_DIMS against `need` (6.7).

#### LOOKUPS-EXPLORER-100 — FIX — package `explorer-data`
- Finding: d/pooledr.js stores pooled z x 100 as int16, clipped at +-327.67, NaN = -32768 (`tahoemap/explorer.py:1597-1602`).
- Change: `d/pooledr.js` is deleted; pooled values are float32 in `p/` parts (exact) and the pooled-r helper reads `x` / `g` bucket data (6.4); no int16 clip.

#### LOOKUPS-EXPLORER-103 — KEEP — package `explorer-data`
- Finding: step D checks the stored values bit for bit against tables/drug_effects (`tahoemap/explorer.py:1644-1706`).
- Change: Kept: step D checks stored values bit for bit against their source (now `tables/gene_dd.parquet` and `atlas/effects/DD_*.npy`).

#### LOOKUPS-EXPLORER-104 — XREF — package `explorer-data`
- Finding: gene buckets bundle annotations, gene sets, STRING, novel members / edges and direction rows with the numbers (`tahoemap/explorer.py:1766-1798`).
- Change: Gene buckets hold numbers only; annotations, gene sets, STRING and pair xref go to `xr/g/` files (6.3); novel members and direction rows are deleted.

#### LOOKUPS-EXPLORER-107 — XREF — package `explorer-data`
- Finding: drug files join annotations, mechanisms, classes, drug targets and drug_moa by drug and compound names (`tahoemap/explorer.py:1966-2061`).
- Change: Drug files hold numbers only; xref fields go to `xr/dr/` files read through `xref_registry` (joins by `drug_rank` and `mechanisms.drug_name_keys`).

#### LOOKUPS-EXPLORER-108 — FIX — package `explorer-data`
- Finding: lfc_vs_dmso silences RuntimeWarning while computing the vehicle offsets (`tahoemap/explorer.py:2090-2100`).
- Change: The vehicle offsets are computed under `np.errstate` with the NaN count in stage info `nan_counts.vehicle_offset` (R12); `lfc_vs_dmso` is read from gene_dd where stored.

#### LOOKUPS-EXPLORER-112 — KEEP — package `explorer-data`
- Finding: app.js is joined from js/*.js in name order; a missing app gives a page that says so (`tahoemap/explorer.py:2176-2213`).
- Change: Kept: app.js joined from `js/*.js` in name order; a missing app gives a page that says so.

#### LOOKUPS-EXPLORER-113 — FIX — package `explorer-data`
- Finding: step F reads genes x 128 x L float16 blocks of lfc and z: 1.6 GB at real width, not the 430 MB stated (`tahoemap/explorer.py:2214-2230`).
- Change: `need` is the 6.7 model (0.72 GB at REAL_DIMS; step F by `common.chunk_size`), with constants measured by `test_scale --stages explorer`; the 430 MB text goes.

#### LOOKUPS-EXPLORER-117 — NUMBERS-ONLY — package `explorer-data`
- Finding: EXTRA_DOCS use "real opposite arm", "global toxicity or shutdown", "technically untrustworthy", "vector may be weak", "aliases tentative" (`tahoemap/explorer.py:2282-2397`).
- Change: `EXTRA_DOCS` are deleted; docs are FileSpec definitions and 6.6 texts.

#### LOOKUPS-EXPLORER-120 — FIX — package `explorer-data`
- Finding: column docs import validate, direction, embed, graph and relations inside try/except (`tahoemap/explorer.py:2502-2545`).
- Change: The docs imports of validate, direction, embed, graph and relations go; column docs come from `schema.spec` (6.1).

#### LOOKUPS-EXPLORER-123 — KEEP — package `explorer-data`
- Finding: step G checks row counts per source (R1), documented columns, file and folder limits, and stops (`tahoemap/explorer.py:2704-3115`).
- Change: Kept: step G checks row counts per source part, documented columns and limits, and stops on a mismatch (6.7).

#### LOOKUPS-EXPLORER-124 — KEEP — package `explorer-data`
- Finding: the self-check decodes every 97th data file and every top-level web file (`tahoemap/explorer.py:3116-3137`).
- Change: Kept: the self-check decodes every 97th data file and every web file (6.7).

#### LOOKUPS-EXPLORER-125 — KEEP — package `explorer-data`
- Finding: the swap goes through explorer.old and moves the old folder back on failure (`tahoemap/explorer.py:3138-3158`).
- Change: Kept: the swap via `explorer.old` with move-back on failure (R14).

#### LOOKUPS-EXPLORER-127 — FIX — package `explorer-data`
- Finding: the whole stage runs with all numpy floating warnings and RuntimeWarnings suppressed (`tahoemap/explorer.py:3176-3177`).
- Change: The stage-wide suppression is removed; `np.errstate` local with NaN counts in stage info (R12).

#### LOOKUPS-EXPLORER-128 — FIX — package `explorer-app`
- Finding: a q stored as 0 shows as "< 1e-45" in tables and "0 (< 1e-45)" in drawers and records (`tahoemap/explorer_app/js/00_util.js:136-155`).
- Change: `TM.q` prints q from `log10_q` (`1e-123`); drawers and records the same (R8).

#### LOOKUPS-EXPLORER-130 — KEEP — package `explorer-app`
- Finding: numbers are shown exactly by default; "short numbers" is opt-in and announced; fold = 2^lfc is computed (`tahoemap/explorer_app/js/00_util.js:107-135`).
- Change: Kept: exact numbers by default; short numbers opt-in and announced; fold = 2^lfc computed and labelled.

#### LOOKUPS-EXPLORER-131 — KEEP — package `explorer-app`
- Finding: script errors and failed steps fill an error banner with diagnostics; no blank page (`tahoemap/explorer_app/js/00_util.js:212-278`).
- Change: Kept: error banner with diagnostics; no blank page.

#### LOOKUPS-EXPLORER-132 — KEEP — package `explorer-app`
- Finding: the TSF1 decoder un-shuffles bytes, decodes float16 by table and keeps the raw bits for exact text (`tahoemap/explorer_app/js/10_tsf.js:1-150`).
- Change: Kept: the TSF1 decoder (un-shuffle, float16 table, raw bits for exact text).

#### LOOKUPS-EXPLORER-133 — TEST — package `explorer-app`
- Finding: the browser cache holds up to 300 MiB of decoded files; pinned files are never evicted (`tahoemap/explorer_app/js/20_load.js:7, 83-99`).
- Change: Kept 300 MiB; `test_explorer_rules::browser_peak` loads the heaviest gene, dd and line pages at real width (`--genes 62713` fixture) and records the peak; docs/explorer-data.md states the budget and measured peak (6.6).

#### LOOKUPS-EXPLORER-134 — FIX — package `explorer-app`
- Finding: a failed d/hosts.js is only logged; the page then says no online copy is listed (`tahoemap/explorer_app/js/20_load.js:148-159, 196-212`).
- Change: The unreachable message includes `hosts.error` and the failing URL (6.4).

#### LOOKUPS-EXPLORER-135 — KEEP — package `explorer-app`
- Finding: every data file and probe is checked against the page's run id (`tahoemap/explorer_app/js/20_load.js:73-82, 196-235`).
- Change: Kept: every data file and probe is checked against the page's run id (R13 `run_id`).

#### LOOKUPS-EXPLORER-136 — TEST — package `explorer-app`
- Finding: a moved part that fails to load is kept in sh.missingParts; only the module-score part has an error box (`tahoemap/explorer_app/js/20_load.js:135-145`).
- Change: Every moved part has an error box when missing; `test_explorer_rules::missing_part` deletes each moved part in turn and checks its box (browser test).

#### LOOKUPS-EXPLORER-137 — FIX — package `explorer-app`
- Finding: table sorts keep ties in source order; the note says so, but tied rows are not marked and the source order can follow names (`tahoemap/explorer_app/js/30_table.js:118-151, 359-364`).
- Change: Tables get a rank column with tie groups (same rank for equal keys); source tables are in key order (6.4).

#### LOOKUPS-EXPLORER-138 — KEEP — package `explorer-app`
- Finding: filters are off until chosen, a banner states "k of N" hidden, hidden columns are counted, CSV of all rows (`tahoemap/explorer_app/js/30_table.js:2-8, 386-451, 499-525`).
- Change: Kept: filters off until chosen, `k of N` banners, hidden columns counted, CSV of all rows.

#### LOOKUPS-EXPLORER-139 — FIX — package `explorer-app`
- Finding: flags are shown as tokens: artifact red with the alert sign, cell-cycle amber, others grey; flagged rows tinted; a red bar over flagged heatmap columns (`tahoemap/explorer_app/js/30_table.js:666-706`).
- Change: Flags stay markers that change no value, order or filter; the per-kind colours, the alert sign and the red heatmap bar become id chips (`tm-flag`) and the one neutral marker `tm-flagged` (R5); texts from `d/flags.js` templates.

#### LOOKUPS-EXPLORER-140 — NUMBERS-ONLY — package `explorer-app`
- Finding: the heatmap legend reads "grey = no change" (`tahoemap/explorer_app/js/40_heat.js:117-119`).
- Change: The legend reads `blue < 0, grey = 0, red > 0; values beyond +-clip drawn at the clip`.

#### LOOKUPS-EXPLORER-141 — FIX — package `explorer-app`
- Finding: a heatmap is one canvas C x zoom pixels wide; the per-line heatmap of every gene is 62,713 px wide at real width, over the 32,767 px canvas limit of Chrome and Firefox (`tahoemap/explorer_app/js/40_heat.js:69-72, 132-139`).
- Change: Heatmaps are tiled in canvases of at most 16,384 px each (40_heat); the per-line heatmap of every gene draws in ceil(G x zoom / 16,384) tiles (6.4).

#### LOOKUPS-EXPLORER-142 — FIX — package `explorer-app`
- Finding: scatter axes use Math.min.apply / Math.max.apply over every point (62,713 arguments at real width) (`tahoemap/explorer_app/js/50_plot.js:95-97`).
- Change: Scatter axes compute min / max by loops (50_plot), no `apply` over G arguments.

#### LOOKUPS-EXPLORER-143 — DELETE — package `explorer-app`
- Finding: direction comparison groups are a search type (`tahoemap/explorer_app/js/60_search.js:1-2, 13-15, 32, 86-88`).
- Change: The direction comparison-group search type is deleted.

#### LOOKUPS-EXPLORER-144 — XREF — package `explorer-app`
- Finding: search covers mechanism classes, ChEMBL fields, drivers, a TP53 phrase and module labels, and shows "⚠ annotations disagree" under drugs (`tahoemap/explorer_app/js/60_search.js:19-32, 63-88`).
- Change: Search covers numeric entities; xref terms only in the ticked cross-reference search (`xr/search.js`), shown under `Cross-reference:`; the disagreement sign goes (R5, R6).

#### LOOKUPS-EXPLORER-146 — KEEP — package `explorer-app`
- Finding: the dropdown shows 5 per group with "k of N shown - all N on the results page" (`tahoemap/explorer_app/js/60_search.js:343`).
- Change: Kept: 5 per group with `k of N shown - all N on the results page`.

#### LOOKUPS-EXPLORER-147 — KEEP — package `explorer-app`
- Finding: matches rank by tier, then name length, then name; suggestions by Levenshtein distance <= 2 (`tahoemap/explorer_app/js/60_search.js:102-136, 269-290`).
- Change: Kept: name matches rank by tier, length, name (navigation, R7); ties by key.

#### LOOKUPS-EXPLORER-148 — FIX — package `explorer-app`
- Finding: the line index keys lines by lower-case name, id and DepMap id; a later line with the same key overwrites an earlier one silently (`tahoemap/explorer_app/js/70_route.js:54-58`).
- Change: The line index keys lines by `line`; name, id and DepMap id are look-up keys mapping to lists of lines; a shared key shows every match.

#### LOOKUPS-EXPLORER-150 — NUMBERS-ONLY — package `explorer-app`
- Finding: the home page says "Flags say why a value may be an artifact" and "probable directions come from mutations, natural knockouts, drug targets" (`tahoemap/explorer_app/js/70_route.js:283-287`).
- Change: The home text describes pages and files by definition (R6); the flag and direction sentences go.

#### LOOKUPS-EXPLORER-151 — DELETE — package `explorer-app`
- Finding: home and browse link "Direction groups", "Probable-direction arrows" and direction/README.md (`tahoemap/explorer_app/js/70_route.js:298-299, 321`).
- Change: The Direction groups, arrows links and direction/README.md links are deleted.

#### LOOKUPS-EXPLORER-152 — KEEP — package `explorer-app`
- Finding: pages link each entity to its vault note (numeric dossier) on the results branch (`tahoemap/explorer_app/js/70_route.js:157-160, 318`).
- Change: Kept: vault note links by key from `.tahoemap-paths.json` (6.5).

#### LOOKUPS-EXPLORER-153 — OPTION-OFF — package `explorer-app`
- Finding: pages present "3 summed modules: S phase, G2/M and proteasome" as fixed lists (`tahoemap/explorer_app/js/70_route.js:271`).
- Change: The S phase, G2/M and proteasome lists appear only with `--with-suite-lists` (R2), from `xs` files.

#### LOOKUPS-EXPLORER-155 — DELETE — package `explorer-app`
- Finding: REL_DOCS is a second copy of explorer._REL_DOCS with its words ("go up and down together", "every reason to doubt", "novel_candidate") (`tahoemap/explorer_app/js/80_gene.js:12-39`).
- Change: `REL_DOCS` is deleted; relation column docs come from `d/docs.js` (FileSpec definitions).

#### LOOKUPS-EXPLORER-156 — TEST — package `explorer-app`
- Finding: call and notable are recomputed in the page from q, lfc and z (`tahoemap/explorer_app/js/80_gene.js:84-85`).
- Change: The page reads the stored `call` column; `notable` is not computed; `test_explorer_rules::stored_calls` checks the page shows the stored values on the fixture.

#### LOOKUPS-EXPLORER-158 — DELETE — package `explorer-app`
- Finding: the gene overview counts arrows and shows a card "What probably acts on it, and what it acts on" (`tahoemap/explorer_app/js/80_gene.js:221-231, 664-702`).
- Change: The arrow counts and the probable-acts card are deleted; the Comparisons tab lists `cmp` rows (6.4).

#### LOOKUPS-EXPLORER-159 — DELETE — package `explorer-app`
- Finding: about 45 regular expressions turn direction alerts into short verdicts; GRADE_SHORT "A strong / B read its alerts / C a glimpse" (`tahoemap/explorer_app/js/80_gene.js:1538-1590`).
- Change: The alert-to-verdict regexes and `GRADE_SHORT` are deleted.

#### LOOKUPS-EXPLORER-160 — DELETE — package `explorer-app`
- Finding: the Direction tab table sorts by grade then q and offers a q < 0.05 filter; tests text and group links (`tahoemap/explorer_app/js/80_gene.js:1603-1836, 2359-2388`).
- Change: The Direction tab is deleted; the Comparisons tab is sortable by any column, default CV order (log10_q, log10_p, keys).

#### LOOKUPS-EXPLORER-161 — NUMBERS-ONLY — package `explorer-app`
- Finding: the predicted z from the space is shown with "Far from the observed z: the space does not capture this response" (`tahoemap/explorer_app/js/80_gene.js:272-295, 488`).
- Change: Predicted z prints with observed z and the difference, `predicted z = dot(drug-dose vector, gene vector)`; the sentence goes.

#### LOOKUPS-EXPLORER-162 — NUMBERS-ONLY — package `explorer-app`
- Finding: lvd is labelled "vs DMSO (rough)" and "A sign check, not a second estimate"; the plate offset "rough DMSO-referenced value" (`tahoemap/explorer_app/js/80_gene.js:317-327`).
- Change: Column `lfc_vs_dmso` with the FileSpec definition and `lfc_vs_dmso_W0` (R9, R16); `rough` and `sign check` go.

#### LOOKUPS-EXPLORER-165 — XREF — package `explorer-app`
- Finding: the gene x drug table carries Tahoe MoA, "⚠ ChEMBL disagrees", ChEMBL mechanisms, the alert and targets (`tahoemap/explorer_app/js/80_gene.js:391-410`).
- Change: The gene x drug table holds numbers and flag ids; Tahoe MoA, ChEMBL fields and targets are in the Cross-reference drawer (R1).

#### LOOKUPS-EXPLORER-166 — OPTION-OFF — package `explorer-app`
- Finding: a filter "Mechanism class (ChEMBL, WHO ATC or a cited constant)" selects drug rows by class (`tahoemap/explorer_app/js/80_gene.js:445-470`).
- Change: The mechanism-class filter exists only with `--with-suite-lists` (R2) and states `k of N rows hidden by: class`.

#### LOOKUPS-EXPLORER-168 — KEEP — package `explorer-app`
- Finding: overview lists of the top 10 rises / falls and the top 6 per-line responses state "k of N" with a link (`tahoemap/explorer_app/js/80_gene.js:560-567, 610`).
- Change: Kept: overview lists with `k of N` and a link.

#### LOOKUPS-EXPLORER-169 — KEEP — package `explorer-app`
- Finding: the 100 stored partners are labelled as such, and the full ranked lists are computed in the page (`tahoemap/explorer_app/js/80_gene.js:644, 1164, 1233, 1266, 1460`).
- Change: Kept: stored partners labelled `100 of N stored (relations_top)`; full ranked lists computed in the page.

#### LOOKUPS-EXPLORER-170 — XREF — package `explorer-app`
- Finding: correlation tables mix numbers with known / novel candidate, lineage_pair, read_sharing, alert, STRING (>= 400), shared pathways and gene sets, graph edges, novel members and edges (`tahoemap/explorer_app/js/80_gene.js:758, 1276-1289, 1435-1480`).
- Change: Correlation tables hold relations numbers and flag ids; STRING, pathways, gene sets and edges move to the Cross-reference drawer; known / novel words go.

#### LOOKUPS-EXPLORER-171 — XREF — package `explorer-app`
- Finding: module labels from validation (label_display, label_alert, weak label) appear in gene and module pages (`tahoemap/explorer_app/js/80_gene.js:766, 1488`).
- Change: Validation labels appear only in the module's Cross-reference drawer (`xm`), after the numbers.

#### LOOKUPS-EXPLORER-173 — TEST — package `explorer-app`
- Finding: the page's robust z of a gene's cosines keeps the gene's own entry as 0 inside the median and MAD; tied |cos| ranks fall back to the index without a mark (`tahoemap/explorer_app/js/80_gene.js:1129-1161`).
- Change: The page's robust z leaves the gene's own entry out of the median and MAD as relations does, ties marked; `test_explorer_rules::page_equals_relations` checks z_gene for stored pairs on the fixture.

#### LOOKUPS-EXPLORER-174 — FIX — package `explorer-app`
- Finding: the pooled-r helper downloads d/pooledr.js whole (G x D int16, ~142 MB at real width) (`tahoemap/explorer_app/js/80_gene.js:1385-1411`).
- Change: The pooled-r helper reads the per-bucket data of the gene (`x` / `g`); its size prints before loading; no G x D file (6.4).

#### LOOKUPS-EXPLORER-175 — KEEP — package `explorer-app`
- Finding: the page states every fold change is relative to the plate's drug-well median of the line, not the vehicle (`tahoemap/explorer_app/js/80_gene.js:1841`).
- Change: Kept: the reference statement (plate's drug-well median of the line, not the vehicle).

#### LOOKUPS-EXPLORER-176 — NUMBERS-ONLY — package `explorer-app`
- Finding: the Baseline tab labels lines "truly expressed" and defines line_scale with words (`tahoemap/explorer_app/js/80_gene.js:1856-1876`).
- Change: Baseline tab: `expressed` with its rule and numbers; `line_scale` by its FileSpec definition.

#### LOOKUPS-EXPLORER-177 — KEEP — package `explorer-app`
- Finding: the wells table shows W1 (before the position correction), W2 (corrected), Z and the raw CPM (`tahoemap/explorer_app/js/80_gene.js:1943, 1995-2056`).
- Change: Kept: the wells table shows W1, W2, Z and raw CPM.

#### LOOKUPS-EXPLORER-179 — NUMBERS-ONLY — package `explorer-app`
- Finding: DD_Az <= DEPLETE_Z is written "depleted"; DD_A "negative = the line lost cells"; DD_beta "1 = a typical line" (`tahoemap/explorer_app/js/80_gene.js:2201-2203, 2331-2335`).
- Change: `DD_Az` prints with the flag `dl_abundance_z_le` by id; `DD_A` and `DD_beta` with FileSpec definitions; the words go.

#### LOOKUPS-EXPLORER-180 — OPTION-OFF — package `explorer-app`
- Finding: the drug page lists "the control sets naming it" (`tahoemap/explorer_app/js/81_drug.js:1-6, 417-419, 496-504`).
- Change: The control sets naming a drug appear only with `--with-suite-lists` (R2), in the Cross-reference drawer.

#### LOOKUPS-EXPLORER-183 — XREF — package `explorer-app`
- Finding: the drug page shows Tahoe and ChEMBL annotations side by side with "⚠ Tahoe and ChEMBL disagree" and "Mechanism classes the rules use" (`tahoemap/explorer_app/js/81_drug.js:188-227, 326-412`).
- Change: Tahoe and ChEMBL annotations sit in the Cross-reference drawer side by side; the disagreement sign and `Mechanism classes the rules use` go (R1, R6).

#### LOOKUPS-EXPLORER-184 — XREF — package `explorer-app`
- Finding: the drug header names "compound <salt_base>"; outside searches and "same compound" use the salt base (`tahoemap/explorer_app/js/81_drug.js:281, 308, 999-1001`).
- Change: The header prints the drug label and `drug_rank`; salt words come from `xref/crossref` `salt_words_removed` in the drawer.

#### LOOKUPS-EXPLORER-186 — KEEP — package `explorer-app`
- Finding: the Simple preset hides the lower doses' columns; the hidden columns are counted (`tahoemap/explorer_app/js/81_drug.js:638`).
- Change: Kept: the Simple preset hides lower-dose columns and counts them.

#### LOOKUPS-EXPLORER-187 — NUMBERS-ONLY — package `explorer-app`
- Finding: drug-doses with an ABUNDANCE_UNTRUSTED flag are "⚠ less trustworthy", the others "trustworthy" (`tahoemap/explorer_app/js/81_drug.js:782-785, 821-824`).
- Change: Abundance flags print as ids; the trust words go (R5).

#### LOOKUPS-EXPLORER-188 — FIX — package `explorer-app`
- Finding: the similar-drug table tints a row as an artifact row when why() is non-empty, which includes a low count of significant genes (not a flag) (`tahoemap/explorer_app/js/81_drug.js:1006`).
- Change: The row marker is set by flag ids only (R5); a low count of significant genes is a column.

#### LOOKUPS-EXPLORER-189 — NUMBERS-ONLY — package `explorer-app`
- Finding: similarity docs read "+1 = the same response, -1 = the opposite", "(mostly noise)", "Read its neighbours with that in mind" (`tahoemap/explorer_app/js/81_drug.js:984-991, 1017`).
- Change: Similarity docs give the cosine definition and range; the reading words go.

#### LOOKUPS-EXPLORER-190 — DELETE — package `explorer-app`
- Finding: drug and drug-dose pages have Direction tabs ("which gene's state in a line changes how many of its cells survive here") (`tahoemap/explorer_app/js/81_drug.js:1032-1049`).
- Change: The Direction tabs on drug and dd pages are deleted.

#### LOOKUPS-EXPLORER-191 — KEEP — package `explorer-app`
- Finding: the pages compute cosines with every drug, drug-dose and line (full lists, not the stored nearest) (`tahoemap/explorer_app/js/81_drug.js:934-966`).
- Change: Kept: full cosine lists computed in the page.

#### LOOKUPS-EXPLORER-192 — FIX — package `explorer-app`
- Finding: the volcano plots -log10 of max(min(q_up, q_dn), 1e-300); a q stored as 0 plots at 300 (`tahoemap/explorer_app/js/82_dd.js:168-190`).
- Change: The volcano plots `-log10 q` from the stored `log10_q*`; no clamp.

#### LOOKUPS-EXPLORER-195 — TEST — package `explorer-app`
- Finding: the per-line tab builds a G x L long table (3.1 M rows at real width) and its CSV in the browser (`tahoemap/explorer_app/js/82_dd.js:648-701`).
- Change: The G x L long table is built per 16,384-row page; CSV streamed; `test_explorer_rules::browser_peak` covers the per-line tab at real width.

#### LOOKUPS-EXPLORER-196 — FIX — package `explorer-app`
- Finding: the batch loader names the first 3 failed files and "..." (`tahoemap/explorer_app/js/82_dd.js:754-838`).
- Change: The batch loader lists every failed file with k of N.

#### LOOKUPS-EXPLORER-197 — NUMBERS-ONLY — package `explorer-app`
- Finding: selective lines are marked "★ selective" with a green row (sel_z >= 3 and >= 20 genes) (`tahoemap/explorer_app/js/82_dd.js:856-918`).
- Change: Selective rows carry the tables flag `dl_sel_z_ge_and_n_genes_ge` by id; the star and green row go.

#### LOOKUPS-EXPLORER-198 — OPTION-OFF — package `explorer-app`
- Finding: "Line-selective positive controls that test it" (`tahoemap/explorer_app/js/82_dd.js:927-931`).
- Change: The positive-control list appears only with `--with-suite-lists` (R2).

#### LOOKUPS-EXPLORER-200 — XREF — package `explorer-app`
- Finding: similar drug-doses carry other_moa_fine, other_classes and same_salt_base (`tahoemap/explorer_app/js/82_dd.js:967-1018`).
- Change: `other_moa_fine`, `other_classes` and `same_salt_base` move to the Cross-reference drawer (R1).

#### LOOKUPS-EXPLORER-201 — KEEP — package `explorer-app`
- Finding: without a signature the stored neighbours are listed "first N in row order", and the page says so (`tahoemap/explorer_app/js/82_dd.js:967-1018`).
- Change: Kept: without a signature, stored neighbours listed `first N in row order`, said on the page.

#### LOOKUPS-EXPLORER-203 — KEEP — package `explorer-app`
- Finding: the line page says its lists are "never truncated" (`tahoemap/explorer_app/js/83_line.js:100-104`).
- Change: Kept: line page lists are full.

#### LOOKUPS-EXPLORER-205 — NUMBERS-ONLY — package `explorer-app`
- Finding: "Novel members: genes the module adds to a known set"; novel candidate counts; "Near on the map usually means related" (`tahoemap/explorer_app/js/84_misc.js:179-189, 1000-1027`).
- Change: The module page prints numbers; novel members and the map sentence go.

#### LOOKUPS-EXPLORER-206 — DELETE — package `explorer-app`
- Finding: the group page, the pair's "probable-direction arrows", pairDirection, the arrows browse (loads every d/dg file) and the About direction paragraph (`tahoemap/explorer_app/js/84_misc.js:243-317`).
- Change: The group page, pair arrows, `pairDirection`, the arrows browse and the About direction paragraph are deleted.

#### LOOKUPS-EXPLORER-207 — TWIN — package `explorer-app`
- Finding: per-line pair correlations use active, trustworthy drug-doses only, unlike the pooled r beside them (`tahoemap/explorer_app/js/84_misc.js:494-542`).
- Change: Per-line pair correlations print twice: over every drug-dose and over embed's fit set (twin).

#### LOOKUPS-EXPLORER-208 — KEEP — package `explorer-app`
- Finding: the pooled pair r is shown over the active drug-doses and over every drug-dose (`tahoemap/explorer_app/js/84_misc.js:423-493`).
- Change: Kept: pooled pair r over the fit set and over every drug-dose.

#### LOOKUPS-EXPLORER-209 — NUMBERS-ONLY — package `explorer-app`
- Finding: the per-line note asks "a gene not expressed in the line?" (`tahoemap/explorer_app/js/84_misc.js:538-542`).
- Change: The per-line note prints the `expressed` values of both genes in the line.

#### LOOKUPS-EXPLORER-210 — OPTION-OFF — package `explorer-app`
- Finding: a control set page asks "do its genes sit together in the vector space?" (`tahoemap/explorer_app/js/84_misc.js:555-597`).
- Change: Control set pages exist only with `--with-suite-lists` (R2); the question text goes.

#### LOOKUPS-EXPLORER-211 — TEST — package `explorer-app`
- Finding: the set page computes each member's mean and max cosine to the others (n^2 x K) (`tahoemap/explorer_app/js/84_misc.js:598-633`).
- Change: The set page computes member cosines in blocks; `test_explorer_rules::set_page` checks values against numpy on the fixture and times a 500-member set.

#### LOOKUPS-EXPLORER-212 — XREF — package `explorer-app`
- Finding: browse lists carry Tahoe MoA, mechanism_classes, the annotation-alert filter, ChEMBL, nb_tier and selective lines (`tahoemap/explorer_app/js/84_misc.js:736-751, 783-831`).
- Change: Browse lists hold numbers; MoA, classes, ChEMBL, nb_tier and the annotation filter move to the Cross-reference browse (R1, R2).

#### LOOKUPS-EXPLORER-215 — KEEP — package `explorer-app`
- Finding: the doc page shows docs/*.md and validation/report.md as text (`tahoemap/explorer_app/js/84_misc.js:1159-1174`).
- Change: Kept: the doc page shows docs/*.md and validation/report.md as text.

#### LOOKUPS-EXPLORER-216 — FIX — package `explorer-app`
- Finding: CSV file names cut names to 80 characters; two long names can give the same file name (`tahoemap/explorer_app/js/90_csv.js:84-86`).
- Change: CSV names cut to 72 characters get `-<8 hex of sha256(name)>` (90_csv, 6.4).

#### LOOKUPS-EXPLORER-217 — KEEP — package `explorer-app`
- Finding: CSV numbers are the shortest text that reads back to the stored float32 / float16 bits (`tahoemap/explorer_app/js/90_csv.js:6-49`).
- Change: Kept: CSV numbers are the shortest text that reads back to the stored bits.

#### LOOKUPS-EXPLORER-218 — DELETE — package `explorer-data`
- Finding: the results export copies review/ (the literature reviews) and waits on the review lock (`tahoemap/export.py:1-44, 71-79, 225-230, 404-413`).
- Change: The review branch, lock wait and review copy are deleted (6.8).

#### LOOKUPS-EXPLORER-220 — NUMBERS-ONLY — package `explorer-data`
- Finding: folder descriptions use "does the vector space recover known biology, and what in it is new", "which gene acts on which", "known or new", "the literature reviews by AI agents", "line-selective positive controls" (`tahoemap/export.py:103-138`).
- Change: Folder descriptions are the folders' files and FileSpec definitions (6.8).

#### LOOKUPS-EXPLORER-222 — KEEP — package `explorer-data`
- Finding: long Windows paths get the extended-length prefix and paths are compared by normcase (`tahoemap/export.py:142-151`).
- Change: Kept: extended-length prefix and `normcase` comparisons (6.9).

#### LOOKUPS-EXPLORER-223 — KEEP — package `explorer-data`
- Finding: names with tab or newline, unreadable files, files over 95 MiB and case collisions are listed as left out (`tahoemap/export.py:161-205`).
- Change: Kept: left-out files listed with reasons; files above 95 MiB are split unless `--no-split` (6.8).

#### LOOKUPS-EXPLORER-224 — FIX — package `explorer-data`
- Finding: SKIP_NAMES and *.tmp / *.part files are skipped without a note (`tahoemap/export.py:206-207`).
- Change: Skipped temporary files are counted in the report (6.8).

#### LOOKUPS-EXPLORER-225 — FIX — package `explorer-data`
- Finding: the rest of atlas is listed as its first 6 names and ", ..." (`tahoemap/export.py:276`).
- Change: The atlas rest prints `6 of N` with the full list in MANIFEST.tsv (6.8).

#### LOOKUPS-EXPLORER-226 — KEEP — package `explorer-data`
- Finding: copies go through .tmp and replace_file; the sha256 of each copy is recorded (`tahoemap/export.py:305-319`).
- Change: Kept: copies via .tmp and `replace_file`, sha256 recorded.

#### LOOKUPS-EXPLORER-227 — FIX — package `explorer-data`
- Finding: local paths are scrubbed only from text files up to 64 MiB; larger text files are copied as they are, without a note (`tahoemap/export.py:323-361`).
- Change: Text files above `SCRUB_MAX_BYTES` are scrubbed by streaming (6.8).

#### LOOKUPS-EXPLORER-228 — TEST — package `explorer-data`
- Finding: an unchanged file is one with the same size and mtime as in the manifest; content is not re-hashed (`tahoemap/export.py:426-546`).
- Change: Unchanged = same size, mtime and recorded sha256 when `--hash`; `test_explorer_rules::export_lists` changes content with the same size and mtime and checks `--hash` copies it.

#### LOOKUPS-EXPLORER-229 — FIX — package `explorer-data`
- Finding: when stage_version cannot be imported the stamp is taken as it is (`tahoemap/export.py:555-576`).
- Change: A `stage_version` import error is recorded in the export report and the stamp is flagged `version_unchecked` (6.8).

#### LOOKUPS-EXPLORER-231 — KEEP — package `explorer-data`
- Finding: the alert sign becomes '!' on a console that cannot print it (`tahoemap/export.py:719`).
- Change: Kept: console replacement of unprintable characters; count printed.

#### LOOKUPS-EXPLORER-232 — KEEP — package `explorer-data`
- Finding: the explorer export refuses an explorer that is not complete, self-checked and of this run (`tahoemap/export.py:805-840`).
- Change: Kept: refuses an explorer that is not complete, self-checked and of this run.

#### LOOKUPS-EXPLORER-233 — KEEP — package `explorer-data`
- Finding: data files are hard-linked (or copied) through .tmp; a probe decides whether links work (`tahoemap/export.py:876-908`).
- Change: Kept: hard links through .tmp with a probe.

#### LOOKUPS-EXPLORER-234 — FIX — package `explorer-data`
- Finding: the release-asset list names tensor/DDL_lfc.npy and DDL_z.npy, about 7.1 GB each at real width, above ASSET_MAX (2 GiB); each new export hashes them (about 14 GB read) (`tahoemap/export.py:929-975`).
- Change: Tensor assets are split into parts below 2 GiB and hashed only with `--hash` (6.8).

#### LOOKUPS-EXPLORER-235 — TEST — package `explorer-data`
- Finding: the sha256 is checked for copies only; hard links are not re-verified, and the folders of a dropped volume stay (`tahoemap/export.py:1096-1142`).
- Change: Hard links are verified by inode and size, copies by sha256; folders of a dropped volume are removed; `test_explorer_rules::export_lists` checks both.

#### LOOKUPS-EXPLORER-236 — FIX — package `explorer-data`
- Finding: the long-path test takes max() over every row; with every volume empty it raises ValueError (Windows only) (`tahoemap/export.py:1183`).
- Change: `max(..., default=0)` in the long-path test (6.8).

#### LOOKUPS-EXPLORER-237 — FIX — package `explorer-data`
- Finding: _dir_bytes skips files it cannot stat; the old git store is undercounted and the free-space check can pass with too little space (`tahoemap/export.py:1203-1212`).
- Change: Unreadable files are counted; the free-space check fails when any (6.8).

#### LOOKUPS-EXPLORER-238 — FIX — package `explorer-data`
- Finding: publish.ps1 reads rec["parts"]["data"] without the guard publish_md has (`tahoemap/export.py:1296`).
- Change: `publish.ps1` guards `rec["parts"].get("data")` as `publish_md` does (6.8).

#### LOOKUPS-EXPLORER-239 — FIX — package `explorer-data`
- Finding: publish.sh treats a failing git diff --cached --quiet (exit > 1) as "changes" (`tahoemap/export.py:1453`).
- Change: `publish.sh` treats exit 1 of `git diff --cached --quiet` as changes and any exit > 1 as an error (6.8).

#### LOOKUPS-EXPLORER-240 — KEEP — package `explorer-data`
- Finding: the upload scripts push only to fixed refspecs, stop when 'site' is the default branch and resume by part (`tahoemap/export.py:1273-1503`).
- Change: Kept: fixed refspecs, the default-branch stop, resume by batch.

#### LOOKUPS-EXPLORER-241 — KEEP — package `explorer-data`
- Finding: PUBLISH.md says the hard links keep the previous run's data on disk until --force (`tahoemap/export.py:1599-1602`).
- Change: Kept: PUBLISH.md states the hard-link retention until `--force`.

#### LOOKUPS-EXPLORER-242 — TEST — package `explorer-data`
- Finding: EXPLORER_EXPORT.json records local paths (python, repo_dir, source, destination); it stays in DEST (`tahoemap/export.py:1173-1184`).
- Change: `EXPLORER_EXPORT.json` stays in DEST; `test_explorer_rules::export_lists` checks it is in no upload list and that no uploaded file holds the DEST or OUT path.


### 14.6 Review, data and docs audit (129 items)

#### REVIEW-DATA-DOCS-14 — FIX — package `vault`
- Finding: Remove the vault import (and its Literature code) in the same change as the deletion (`tahoemap/review/verify.py:99, 926`).
- Change: vault.py:145 `from .review.verify import ITEM_SECTIONS, drop_self_check` and every use of those names (the Literature code, VAULT-29, -31) are removed in the same change that deletes `review/__init__.py`, `tools.py`, `verify.py` (round 6, 2.6).

#### REVIEW-DATA-DOCS-17 — DELETE — package `vault`
- Finding: Only caller of dossier.summary; summary goes or becomes a surfaces function (`tahoemap/review/tools.py:700-710`).
- Change: `review/tools.py` (with `tahoe_lookup`) is deleted by vault in round 6; the numeric summary it called is `surfaces.summary(out, kind, name)` (1.1), reached by `tahoe dossier`.

#### REVIEW-DATA-DOCS-38 — FIX — package `surfaces-base`
- Finding: Rewrite the module docstring in numbers-only terms when it moves to surfaces.py (`tahoemap/review/dossier.py:1-44`).
- Change: The `surfaces.py` docstring lists, per KIND, the sections of 2.2-2.4 with source files, orders, default list sizes and the k-of-N rule; no priority, novel, class or "acts on" wording (R6; checked by `test_surfaces_rules::no_banned_words`).

#### REVIEW-DATA-DOCS-39 — FIX — package `surfaces-base`
- Finding: surfaces.py must read comparisons through comparisons_view, not direction_view (`tahoemap/review/dossier.py:56-62`).
- Change: `surfaces.py` imports neither `direction_view`, `query` nor `common.cap_keep`; comparisons come from `comparisons_view` imported inside `comparisons_section` (R18).

#### REVIEW-DATA-DOCS-40 — UNCAP — package `surfaces-base`
- Finding: Size bounds exist for model context; a numeric dossier needs no character bound (`tahoemap/review/dossier.py:64-65`).
- Change: `MAX_CHARS` and `SUMMARY_CHARS` are deleted; the dossier has no character bound; list sizes are the params `dossier_n_*` / `summary_n_*` with k of N (1.1, R3).

#### REVIEW-DATA-DOCS-41 — FIX — package `surfaces-base`
- Finding: Every capped list must print 'k of N' and name where the full list is (`tahoemap/review/dossier.py:77-84`).
- Change: `LIMITS` / `SHORT` become the params of 1.1; every capped list prints `common.k_of_n(k, N, path)` naming its source file (R3).

#### REVIEW-DATA-DOCS-42 — UNCAP — package `surfaces-base`
- Finding: Shrinking scales and hard truncation drop rows and text silently (`tahoemap/review/dossier.py:594-612`).
- Change: The shrink-scale loop and the hard truncation of `build` are deleted; `build` renders every section once with its params (2.1).

#### REVIEW-DATA-DOCS-43 — DELETE — package `surfaces-base`
- Finding: summary() serves only tahoe_lookup; delete or uncap it (`tahoemap/review/dossier.py:615-640`).
- Change: The e1e107c `summary` (scales and "[summary truncated]") is deleted; `surfaces.summary` = `build` with `N_SUMMARY`, no truncation.

#### REVIEW-DATA-DOCS-44 — FIX — package `surfaces-base`
- Finding: A partial name resolves to the first candidate; list candidates instead (`tahoemap/review/dossier.py:465`).
- Change: `resolve` returns every match (R7); `main` lists the candidates and exits 2 when more than one matches; no first-candidate choice.

#### REVIEW-DATA-DOCS-45 — LABEL-FREE — package `surfaces-base`
- Finding: Entity order breaks ties by name (`tahoemap/review/dossier.py:510`).
- Change: `entities()` and its priority order are deleted (the review queue had no other use); any entity list of the surfaces is in key order (R4).

#### REVIEW-DATA-DOCS-46 — FLAG — package `surfaces-base`
- Finding: Gene priority counts only drug-doses without artifact flags (`tahoemap/review/dossier.py:525`).
- Change: The clean counts are not read; G2 counts every drug-dose by call and sign; flags are shown per row (R5).

#### REVIEW-DATA-DOCS-47 — UNCAP — package `surfaces-base`
- Finding: Genes with no response or noise_rna get no dossier (`tahoemap/review/dossier.py:580`).
- Change: Every token has a dossier (`resolve` accepts every col; R17); no keep rule.

#### REVIEW-DATA-DOCS-48 — LABEL-FREE — package `surfaces-base`
- Finding: noise_rna comes from a symbol regex; it may be shown as an xref flag, not used to select (`tahoemap/review/dossier.py:527`).
- Change: `noise_rna` selects nothing; the name rule's value is shown in X1 (xref, when xref writes it).

#### REVIEW-DATA-DOCS-49 — LABEL-FREE — package `surfaces-base`
- Finding: Priority rewards modules labelled by gene sets or drug classes (`tahoemap/review/dossier.py:562-577`).
- Change: Deleted with the priority (REVIEW-DATA-DOCS-45, -50); modules are named `M<id>`; set labels appear only in X4 (R1).

#### REVIEW-DATA-DOCS-50 — DELETE — package `surfaces-base`
- Finding: 'Order of interest' weights exist for the review queue only (`tahoemap/review/dossier.py:578-579`).
- Change: The priority formula and `entities()` are deleted with the review queue.

#### REVIEW-DATA-DOCS-55 — FIX — package `surfaces-base`
- Finding: Flag prose; show tokens and their common.FLAG_TEXT words only (`tahoemap/review/dossier.py:318-332`).
- Change: `_flag_words` is deleted; rows show flag ids and the output ends with the R5 legend from the registry.

#### REVIEW-DATA-DOCS-57 — FIX — package `surfaces-base`
- Finding: Show log10_q next to q instead of a floor text (`tahoemap/review/dossier.py:370`).
- Change: `_q0` is deleted; q prints through `surfaces.q_text(log10_q)` = `common.fmt_q(log10_q=...)` (R8).

#### REVIEW-DATA-DOCS-61 — FIX — package `surfaces-base`
- Finding: State the expression rule numerically (line_measured) (`tahoemap/review/dossier.py:715-716`).
- Change: G1 prints `n_lines_expressing` (tables) and G5 prints per line `baseline_cpm`, `expressed` and the core flags `line_cpm_lt_frac_pooled_cpm` / `line_cpm_lt_frac_median_line` by id with their rules in the legend.

#### REVIEW-DATA-DOCS-62 — UNCAP — package `surfaces-base`
- Finding: List of unmeasured lines is cut at 400 characters without a count (`tahoemap/review/dossier.py:732-733`).
- Change: G5 lists every line (k of L, all with `--top all`); no 400-character cut.

#### REVIEW-DATA-DOCS-63 — NUMBERS-ONLY — package `surfaces-base`
- Finding: Print corr_with_S and corr_with_G2M always; no gated sentence (`tahoemap/review/dossier.py:736-738`).
- Change: X3 prints `corr_with_s` and `corr_with_g2m` (xref/effects) for every token, no gate and no sentence.

#### REVIEW-DATA-DOCS-64 — FIX — package `surfaces-base`
- Finding: Advice text; show noise_rna as an xref flag (`tahoemap/review/dossier.py:739-741`).
- Change: The advice sentence is deleted; the noise-class name rule is an xref value in X1.

#### REVIEW-DATA-DOCS-65 — FIX — package `surfaces-base`
- Finding: Show the flag; drop the reading (`tahoemap/review/dossier.py:748-760`).
- Change: G7 prints the id `gene_calls_only_at_flagged_dd` when set (space flag) and the counts `n_sig_dd_flagged`, `n_sig_dd_unflagged`; no reading.

#### REVIEW-DATA-DOCS-66 — XREF — package `surfaces-base`
- Finding: Module label (gene sets, drug classes) inside the numeric map section (`tahoemap/review/dossier.py:772-778`).
- Change: G9 names the module `M<id>` only; list overlaps of the module are X4 (validation/modules.csv) after the numbers.

#### REVIEW-DATA-DOCS-67 — NUMBERS-ONLY — package `surfaces-base`
- Finding: Keep the mean cos between arms; drop the sentence (`tahoemap/review/dossier.py:780-782`).
- Change: G9 prints `mean_cos_between_arms`, `n_plus`, `n_minus`, `arms_opposite` (graph columns); the sentence goes.

#### REVIEW-DATA-DOCS-68 — FIX — package `surfaces-base`
- Finding: State the rule (fewer than 5 genes in its community) (`tahoemap/review/dossier.py:799`).
- Change: For a token with module 0, G9 prints `module 0 (graph: no community of at least <min_module_size> tokens)` with the value from `graph/info.json["parameters"]`.

#### REVIEW-DATA-DOCS-69 — XREF — package `surfaces-base`
- Finding: Enriched sets joined in the numeric section, cut to 3 with no 'k of N' (`tahoemap/review/dossier.py:819-828`).
- Change: `_module_sets` is deleted from the numeric part; X4 lists the module's overlaps by source as stored, first `xref` rows with k of N.

#### REVIEW-DATA-DOCS-70 — FIX — package `surfaces-base`
- Finding: N of 'k of N' counts only notable rows; the full N is every drug-dose (`tahoemap/review/dossier.py:840-850`).
- Change: G3 / G4 read gene_dd (every pair; N = rows with z > 0 / z < 0 of D); on the legacy source the k-of-N text says "of the stored rows (abs(z) >= 3 or q < 0.10)" (1.2).

#### REVIEW-DATA-DOCS-71 — FIX — package `surfaces-base`
- Finding: Advice prose under the drug lists (`tahoemap/review/dossier.py:862-863`).
- Change: The advice prose under the drug lists is deleted; the legend lists flag ids and rules (R5).

#### REVIEW-DATA-DOCS-72 — FLAG — package `surfaces-base`
- Finding: Which drug-doses are shown depends on flags (cap rule) (`tahoemap/review/dossier.py:880-884`).
- Change: G3 / G4 rows are `cap(order, n)` of the z order; the alert array is not built (R3).

#### REVIEW-DATA-DOCS-73 — FIX — package `surfaces-base`
- Finding: Rows with z == 0 belong to neither list and are not counted (`tahoemap/review/dossier.py:879`).
- Change: G2 counts rows with z == 0 and z NaN; G3 / G4 hold z > 0 / z < 0.

#### REVIEW-DATA-DOCS-74 — FIX — package `surfaces-base`
- Finding: Points to a table that itself holds only notable rows; point to the full arrays (explorer) (`tahoemap/review/dossier.py:905`).
- Change: The k-of-N path of G3 / G4 is `tables/gene_dd.parquet` (every pair); the explorer gene page is named as the browsable copy.

#### REVIEW-DATA-DOCS-75 — FLAG — package `surfaces-base`
- Finding: Single-line cells shown by the cap rule (`tahoemap/review/dossier.py:941`).
- Change: G6 shows the first n of `drug_line_top` by stored rank per direction, k of the stored rows (R3); no alert keep.

#### REVIEW-DATA-DOCS-78 — FIX — package `surfaces-base`
- Finding: Interpretive legend (`tahoemap/review/dossier.py:964`).
- Change: The legend is deleted; G5 and G6 print pooled and per-line values side by side with their definitions.

#### REVIEW-DATA-DOCS-79 — FIX — package `surfaces-base`
- Finding: Upper-case judgement words in partner rows (`tahoemap/review/dossier.py:985, 996`).
- Change: "READTHROUGH RISK" and "NOVEL CANDIDATE" are deleted; G8 prints `half_rule_code`, `fdr`, `same_sign_halves`; X2 prints `readthrough_name_rule`, `distance_bp` (xref values).

#### REVIEW-DATA-DOCS-81 — FIX — package `surfaces-base`
- Finding: Short labels derived from prose; derive from reason codes (`tahoemap/review/dossier.py:1000-1016`).
- Change: `_PAIR_ALERT_SHORT` is deleted; G8 shows flag ids (relations flags) rendered by `flags.render`.

#### REVIEW-DATA-DOCS-82 — FIX — package `surfaces-base`
- Finding: State the null numbers (fdr curve, mean random cos) instead (`tahoemap/review/dossier.py:1042-1046`).
- Change: G8's note prints the relations null numbers from `relations/info.json` (fdr curve source `relations/fdr_curve.csv`, mean and sd of random-pair cos as recorded); no guard sentence.

#### REVIEW-DATA-DOCS-83 — FLAG — package `surfaces-base`
- Finding: Partners shown depend on alerts (`tahoemap/review/dossier.py:1068`).
- Change: G8 rows are the first n by relations rank (R3), flags in the Flags column.

#### REVIEW-DATA-DOCS-84 — FIX — package `surfaces-base`
- Finding: Interpretive legend (`tahoemap/review/dossier.py:1104`).
- Change: The legend sentence is deleted; X2 (xref) lists the genomic values; flags by id.

#### REVIEW-DATA-DOCS-85 — FIX — package `surfaces-base`
- Finding: State 'k of N genes in the space'; full cosines are in the explorer (`tahoemap/review/dossier.py:1028-1060`).
- Change: G8's k-of-N uses `of_n` (relations); the note states `relations_top` from `relations/info.json["parameters"]` when rows are fewer than `of_n`; `mutual_rank` prints as stored (empty for none).

#### REVIEW-DATA-DOCS-87 — FIX — package `surfaces-base`
- Finding: Copies the whole unit-vector matrix per gene; read in row blocks (`tahoemap/review/dossier.py:1157-1159`).
- Change: The pair cosine of a token not stored reads two rows of `embed/gene_unit.npy` with `array_rows`; no whole-matrix copy (1.1, R11).

#### REVIEW-DATA-DOCS-88 — TEST — package `surfaces-base`
- Finding: Ties share a rank and float32 vs float64 can disagree at ties; test and document (`tahoemap/review/dossier.py:1185`).
- Change: The rank among a token's cosines counts values strictly above in float64 plus one, ties share the rank (R4); `test_surfaces_rules::orders` feeds tied cosines; the definition is printed.

#### REVIEW-DATA-DOCS-89 — FIX — package `surfaces-base`
- Finding: Reason labels parsed from prose (`tahoemap/review/dossier.py:1210-1220`).
- Change: `_short_why` is deleted; G7 prints the embed numbers (`in_fit`, `n_responsive_contexts` and the embed parameters `min_responsive`, `min_active` from `embed/info.json`).

#### REVIEW-DATA-DOCS-91 — FIX — package `surfaces-base`
- Finding: Novel pairs cut at 10 without 'k of N' (`tahoemap/review/dossier.py:1228`).
- Change: The novel-pair list is deleted (relations writes no novel class); G8 with k of N replaces it.

#### REVIEW-DATA-DOCS-92 — FIX — package `surfaces-base`
- Finding: Novel members cut at 6 without 'k of N' (`tahoemap/review/dossier.py:1238`).
- Change: Novel members are deleted; G9 lists members by member_order with k of N.

#### REVIEW-DATA-DOCS-93 — FIX — package `surfaces-base`
- Finding: Heading is an interpretation (`tahoemap/review/dossier.py:1263`).
- Change: The heading is deleted; X4 is headed "Cross-reference: lists overlapping module M<id> (validation/modules.csv)".

#### REVIEW-DATA-DOCS-99 — FLAG — package `surfaces-base`
- Finding: The dose with full gene lists is chosen by flags (`tahoemap/review/dossier.py:1466-1474`).
- Change: No dose is chosen by flags: the drug dossier renders P1-P7 for every dose in dd order (2.3).

#### REVIEW-DATA-DOCS-100 — FIX — package `surfaces-base`
- Finding: Judgement words tied to flags (`tahoemap/review/dossier.py:1517-1523`).
- Change: "Best trustworthy dose" wording is deleted; D1 prints `best_dd` of tables (max called) and of embed with their tie counts and rules.

#### REVIEW-DATA-DOCS-106 — FIX — package `surfaces-base`
- Finding: Wording for selective_lines (sel_z >= 3, >= 20 genes) (`tahoemap/review/dossier.py:1587`).
- Change: P4 is headed "Lines, by sel_z descending, then line"; the flag `dl_sel_z_ge_and_n_genes_ge` is shown by id.

#### REVIEW-DATA-DOCS-108 — FIX — package `surfaces-base`
- Finding: Top genes per dose without 'k of N'; SHORT drops other doses (`tahoemap/review/dossier.py:1604-1612`).
- Change: P1 / P2 show the first n tokens at every dose with k of N (genes with z > 0 / z < 0); no 0-row SHORT dose.

#### REVIEW-DATA-DOCS-109 — FIX — package `surfaces-base`
- Finding: Interpretive heading (`tahoemap/review/dossier.py:1625`).
- Change: The heading is deleted; flagged rows show their ids (R5).

#### REVIEW-DATA-DOCS-112 — FIX — package `surfaces-base`
- Finding: Biology prose (`tahoemap/review/dossier.py:1668`).
- Change: The sentence is deleted; X6 prints the target tokens' numbers at each dose.

#### REVIEW-DATA-DOCS-113 — FIX — package `surfaces-base`
- Finding: Modules below |z| 2 and beyond 8 vanish without a count (`tahoemap/review/dossier.py:1686`).
- Change: P3 lists modules by module pooled z, first n each way over every finite value, k of N; no 2.0 cut.

#### REVIEW-DATA-DOCS-114 — XREF — package `surfaces-base`
- Finding: Module labels beside module scores (`tahoemap/review/dossier.py:1690`).
- Change: P3 names modules `M<id>`; list overlaps only in X4-style xref lines after the numbers.

#### REVIEW-DATA-DOCS-116 — FIX — package `surfaces-base`
- Finding: Drugs with fewer than 10 genes are excluded from neighbours; list cut at 10 without 'k of N' (`tahoemap/review/dossier.py:1768`).
- Change: P6 reads `embed/drug_similarity` (every other drug-dose, D - 1 rows): first n by rank, k of `of_n`; no 10-gene exclusion (n_shared_sig is a column).

#### REVIEW-DATA-DOCS-117 — LABEL-FREE — package `surfaces-base`
- Finding: Tie order by name-sorted rows (`tahoemap/review/dossier.py:1768`).
- Change: P6 order is the stored rank (cos desc, other_dd asc, tie groups marked by `rank_tie_group`).

#### REVIEW-DATA-DOCS-118 — FIX — package `surfaces-base`
- Finding: Judgement on a vector (`tahoemap/review/dossier.py:1774`).
- Change: The sentence is deleted; P6 prints n_shared_sig and the dd's `n_sig_genes` as numbers.

#### REVIEW-DATA-DOCS-121 — FIX — package `surfaces-base`
- Finding: Biology prose (`tahoemap/review/dossier.py:1864`).
- Change: The sentence is deleted; X8 prints the line's genotype records as stored.

#### REVIEW-DATA-DOCS-122 — FIX — package `surfaces-base`
- Finding: Specific-high list cut at 25 without 'k of N' (`tahoemap/review/dossier.py:1871-1872`).
- Change: L2 ranks every token by spec with k of N; the count of tokens with baseline_cpm >= `specific_min_cpm` is printed, not used as a cut.

#### REVIEW-DATA-DOCS-123 — FIX — package `surfaces-base`
- Finding: Specific-low list gated by three thresholds and cut at 15 (`tahoemap/review/dossier.py:1878-1879`).
- Change: L3 ranks every token by spec ascending with k of N; the three e1e107c conditions are printed as counts.

#### REVIEW-DATA-DOCS-124 — LABEL-FREE — package `surfaces-base`
- Finding: Name-regex genes removed from baseline lists (`tahoemap/review/dossier.py:1891`).
- Change: No token is removed by a name rule; the name rule is an X1 value.

#### REVIEW-DATA-DOCS-125 — TEST — package `surfaces-base`
- Finding: Tie goes to line row order (`tahoemap/review/dossier.py:1874-1877`).
- Change: The median over the other lines uses `np.nanmedian` over the L - 1 other lines (no argmax); ties do not arise; `test_surfaces_rules::orders` covers L2 ties by col.

#### REVIEW-DATA-DOCS-126 — FLAG — package `surfaces-base`
- Finding: Line responses shown by the cap rule (`tahoemap/review/dossier.py:1942`).
- Change: L6 rows are the first n by abs(z), then col, dd (R3, R4); no alert keep.

#### REVIEW-DATA-DOCS-127 — FIX — package `surfaces-base`
- Finding: Interpretive legend (`tahoemap/review/dossier.py:1967`).
- Change: The legend sentence is deleted; L6 prints lfc, z and pooled_z side by side with definitions.

#### REVIEW-DATA-DOCS-128 — FIX — package `surfaces-base`
- Finding: Components filtered by three cuts without a count (`tahoemap/review/dossier.py:1980-1984`).
- Change: L7 lists every component value, first n each way of K with k of N; no variance, deviation or per-side cut.

#### REVIEW-DATA-DOCS-129 — FIX — package `surfaces-base`
- Finding: Causal wording (`tahoemap/review/dossier.py:2003`).
- Change: "driving" is deleted; L7 columns are `j`, `value`, `component_line_rank`.

#### REVIEW-DATA-DOCS-130 — UNCAP — package `surfaces-base`
- Finding: Component texts cut at 90 characters (`tahoemap/review/dossier.py:1990-1993`).
- Change: Component gene texts are not cut: the component's genes are listed by `component_gene_rank` first n with k of G (embed arrays).

#### REVIEW-DATA-DOCS-131 — FIX — package `surfaces-base`
- Finding: Pair names resolve to the first match (`tahoemap/review/dossier.py:2096, 2105`).
- Change: The pair kind leaves the dossier (KINDS of 1.1); the pair look-up (5.2) resolves each name to every match and asks for keys.

#### REVIEW-DATA-DOCS-133 — FLAG — package `surfaces-base`
- Finding: Shared drug-doses shown by the cap rule (`tahoemap/review/dossier.py:2182`).
- Change: Deleted with the pair kind; the pair look-up lists shared drug-doses in z order with k of N (5.2).

#### REVIEW-DATA-DOCS-135 — TEST — package `surfaces-base`
- Finding: Keep atomic writes; test on Windows semantics with no open maps (`tahoemap/review/dossier.py:2203-2208`).
- Change: The dossier writes nothing (2.1), so `write_text` goes; `test_surfaces_rules::writes_nothing` checks the OUT tree hash; atomic writes elsewhere follow R14.

#### REVIEW-DATA-DOCS-136 — TEST — package `surfaces-base`
- Finding: A cache that outlives a rerun can serve stale tables; test invalidation (`tahoemap/review/dossier.py:256-269`).
- Change: The module cache `_CTX` becomes the `lru_cache` keyed by realpath and stamp mtimes (2.1); `test_surfaces_rules::cache_invalidation`.

#### REVIEW-DATA-DOCS-164 — FIX — package `map`
- Finding: Map panels must show comparison numbers, no arrows, signs or grades (`docs/DESIGN-review-and-physics.md:11, 18, 62-88`).
- Change: The map side panel shows comparison rows only through CV row texts (numbers, R18); no arrows, sign words or grades (4.2, 4.3); the docs package writes `docs/DESIGN-physics.md` without the review half from section 4 of this spec.

#### REVIEW-DATA-DOCS-165 — FLAG — package `map`
- Finding: Alert status decides which rows are shown; must be plain top n with 'k of N' (`docs/DESIGN-review-and-physics.md:64-79`).
- Change: Map panels show the first k rows of each embedded order with k of N (4.3, R3); no alert status selects rows.

#### REVIEW-DATA-DOCS-166 — FIX — package `map`
- Finding: Pathway wording for a sign of cosine (`docs/DESIGN-review-and-physics.md:31-33`).
- Change: Physics help text describes the forces by formula: attraction for cos > 0, repulsion term for cos < 0 (AN-25 parameters); no pathway wording (4.3, MAP-94).

#### REVIEW-DATA-DOCS-167 — FIX — package `map`
- Finding: Alert words read as verdicts; state the measured flag only (`docs/DESIGN-review-and-physics.md:40-41`).
- Change: Flags in the map are ids with `flags.render` texts from `flag_list` (R5); no alert words.

#### REVIEW-DATA-DOCS-168 — FIX — package `map`
- Finding: Presumption about genotype and a judgement word on a card (`docs/DESIGN-review-and-physics.md:51-55`).
- Change: The search card prints genotype records as stored from `xref/genotype/` or `no record`; no presumption or judgement word.

#### REVIEW-DATA-DOCS-169 — XREF — package `map`
- Finding: Annotation and class text inside the numeric search card (`docs/DESIGN-review-and-physics.md:51-53`).
- Change: Annotation and class text leave the numeric search card; they are in the card's Cross-reference part (R1), classes only with R2.

#### REVIEW-DATA-DOCS-170 — NUMBERS-ONLY — package `surfaces-base`
- Finding: The numeric part of the dossier survives in surfaces.py; text and caps change (`docs/DESIGN-review-and-physics.md:147-166`).
- Change: The numeric content of the dossier lives in `surfaces.py` (2.2-2.4) with numbers only, R3 caps and no character bound; the review text and caps go.

#### REVIEW-DATA-DOCS-175 — DELETE — package `vault`
- Finding: Outputs read by vault and map vanish (`docs/DESIGN-review-and-physics.md:213-231`).
- Change: The review outputs (`review/` results) are no longer read by vault (VAULT-29, -31) or map (MAP-118); the vault and map stamps drop their review keys.

#### REVIEW-DATA-DOCS-177 — DELETE — package `vault`
- Finding: Review splices into vault and map (`docs/DESIGN-review-and-physics.md:240-255`).
- Change: The review splice into vault and map is deleted with VAULT-29, -31..-33 and MAP-118 (vault round 6, map round 7).

#### REVIEW-DATA-DOCS-202 — FLAG — package `surfaces-base`
- Finding: Alert-dependent caps per surface (`docs/DESIGN.md:401-408`).
- Change: R3 is the one cap rule of every surface (dossier, vault, map, look-ups, explorer); the docs package replaces DESIGN.md:401-408 with R3's text (section 7 item 2).

#### REVIEW-DATA-DOCS-209 — DELETE — package `vault`
- Finding: Written knowledge layer is deleted with D3 (`docs/DESIGN.md:455-458`).
- Change: The written knowledge layer (vault_seed, Concepts, fragments) is deleted by vault in round 6 (VAULT-35..-40, -180..-191).

#### REVIEW-DATA-DOCS-210 — FIX — package `vault`
- Finding: Vault section must become comparison numbers (`docs/DESIGN.md:459-466`).
- Change: The vault's comparisons part is CV's numbers-only section in gene, drug and line notes (R18); DESIGN.md:459-466 is rewritten by docs from section 3.

#### REVIEW-DATA-DOCS-212 — XREF — package `surfaces-base`
- Finding: Xref block must come after the numbers and be labelled as xref (`docs/DESIGN.md:472-478`).
- Change: R1: every cross-reference block follows the numbers and is headed `Cross-reference:` (Markdown), class `tm-xref` (HTML) or the `xr/` tab (explorer).

#### REVIEW-DATA-DOCS-213 — FLAG — package `map`
- Finding: Alert-dependent cap on the map (`docs/DESIGN.md:490-493`).
- Change: The map's per-gene lists are first k by value with k of N (4.2); the alert keep is deleted (MAP-29).

#### REVIEW-DATA-DOCS-214 — FIX — package `map`
- Finding: Arrow panel on the map (`docs/DESIGN.md:495-498`).
- Change: The arrow panel is deleted (MAP-120..-130); comparison rows, if shown, are CV numbers.

#### REVIEW-DATA-DOCS-216 — FIX — package `lookups`
- Finding: Look-up wording and a deleted consumer (`docs/DESIGN.md:589-594`).
- Change: Look-up help and DESIGN.md:589-594 name the commands by their definitions (5.1); the `review` consumer of the look-ups is gone (deleted with `review/tools.py`).

#### REVIEW-DATA-DOCS-219 — FLAG — package `surfaces-base`
- Finding: Cap rule documented as the display rule (`docs/direction.md:71-76`).
- Change: The cap rule of docs/direction.md is replaced by R3 (docs/direction.md is deleted by comparisons).

#### REVIEW-DATA-DOCS-220 — FIX — package `map`
- Finding: Arrows and probable wording (`docs/direction.md:78-117`).
- Change: Arrow drawing and probable wording are deleted from the map (MAP-120..-130); the doc goes with docs/direction.md.

#### REVIEW-DATA-DOCS-221 — FLAG — package `lookups`
- Finding: Alert-dependent caps (`docs/direction.md:98-132`).
- Change: Look-up lists of comparison rows are CV's first n by its order with k of N (R3, R18).

#### REVIEW-DATA-DOCS-239 — FLAG — package `vault`
- Finding: Alert-dependent cap (`docs/direction.md:799-802`).
- Change: Vault comparison sections are CV's first n with k of N (R3); no alert cap.

#### REVIEW-DATA-DOCS-240 — FIX — package `vault`
- Finding: Vault concept note (`docs/direction.md:807-808`).
- Change: The "Probable direction" concept note is deleted (VAULT-49); How to read is generated (3.2).

#### REVIEW-DATA-DOCS-245 — LABEL-FREE — package `explorer-data`
- Finding: Order by a label (`docs/explorer-data.md:141-143`).
- Change: docs/explorer-data.md states orders by value then key (R4); the label order it described is removed from the code (6.4, LOOKUPS-EXPLORER-137).

#### REVIEW-DATA-DOCS-246 — FIX — package `explorer-data`
- Finding: Explorer field docs for direction (`docs/explorer-data.md:163-192`).
- Change: The direction field docs are deleted from docs/explorer-data.md; the `cmp` parts are documented from the comparisons FileSpecs (6.3, 6.6).

#### REVIEW-DATA-DOCS-247 — XREF — package `explorer-data`
- Finding: Xref fields inside the numeric search index (`docs/explorer-data.md:185-192`).
- Change: The search index holds labels, symbols and token ids of numeric entities only; xref search terms are in `xr/search.js` (6.3); the doc says so.

#### REVIEW-DATA-DOCS-248 — FIX — package `explorer-data`
- Finding: Arrow groups (`docs/explorer-data.md:216-222`).
- Change: Arrow groups (`d/groups.js`, `d/dg/`) are deleted from code and doc (6.3).

#### REVIEW-DATA-DOCS-249 — OPTION-OFF — package `explorer-data`
- Finding: Compiled lists shipped by default (`docs/explorer-data.md:224-228`).
- Change: Suite lists ship only in `xr/suite/` with `--with-suite-lists` (R2); docs/explorer-data.md states the option.

#### REVIEW-DATA-DOCS-250 — TEST — package `explorer-data`
- Finding: Deleting docs changes the bundle; test the bundle (`docs/explorer-data.md:230-231`).
- Change: `test_explorer_rules::docs_paths` and `rows_complete` check that the bundle (`d/docs.js`, the doc page list) holds exactly the docs that exist; deleted docs (review.md, direction.md) are absent.

#### REVIEW-DATA-DOCS-251 — FIX — package `explorer-data`
- Finding: Direction fields (`docs/explorer-data.md:252-256`).
- Change: Direction fields are deleted from the doc and data (6.3).

#### REVIEW-DATA-DOCS-252 — XREF — package `explorer-data`
- Finding: Name joins in the explorer (`docs/explorer-data.md:280-293`).
- Change: Name joins are replaced by key joins (drug_rank, line) and xref files by key (6.3 `xd`, `xl`); the doc describes the keys.

#### REVIEW-DATA-DOCS-255 — FIX — package `explorer-app`
- Finding: Arrow wording (`docs/explorer.md:3-5`).
- Change: docs/explorer.md:3-5 is rewritten without arrows: the site shows the stage numbers, comparisons rows and cross-references (6.6).

#### REVIEW-DATA-DOCS-257 — NUMBERS-ONLY — package `explorer-app`
- Finding: Judgement words for numbers and flags (`docs/explorer.md:68-70`).
- Change: docs/explorer.md describes numbers by their definitions and flags as ids with rules (R5, R6).

#### REVIEW-DATA-DOCS-258 — OPTION-OFF — package `explorer-app`
- Finding: Compiled classes in the search (`docs/explorer.md:91-92`).
- Change: Classes are searchable only through `xr/search.js` and only with R2; the doc says so.

#### REVIEW-DATA-DOCS-259 — FIX — package `explorer-app`
- Finding: Presumed genotype text (`docs/explorer.md:93-95, 212, 314-315, 324`).
- Change: Genotype text is the recorded value or `no record` (xl, LOOKUPS-EXPLORER-129); the doc follows.

#### REVIEW-DATA-DOCS-260 — FIX — package `explorer-app`
- Finding: Truth word for an expression threshold (`docs/explorer.md:147, 221-222, 304`).
- Change: The expression threshold is described by its rule (`line CPM >= 0.25 x pooled CPM`, core flags), not as truth (LOOKUPS-EXPLORER-92, -176).

#### REVIEW-DATA-DOCS-261 — FIX — package `explorer-app`
- Finding: Probable wording (`docs/explorer.md:152`).
- Change: "probable" is deleted from the doc (R6).

#### REVIEW-DATA-DOCS-262 — XREF — package `explorer-app`
- Finding: Xref columns in the numeric table (`docs/explorer.md:153`).
- Change: Xref columns leave the numeric tables (gene x drug table: LOOKUPS-EXPLORER-165); the doc names the Cross-reference tab.

#### REVIEW-DATA-DOCS-263 — XREF — package `explorer-app`
- Finding: Genotype order in a numeric table (`docs/explorer.md:154`).
- Change: Genotype order leaves the numeric table; genotype is in the line page's Cross-reference tab (xl).

#### REVIEW-DATA-DOCS-264 — FIX — package `explorer-app`
- Finding: Arrow pages (`docs/explorer.md:157, 180, 205, 218, 233`).
- Change: Arrow pages are deleted (LOOKUPS-EXPLORER-151, -158..-160, -190, -206) and the doc lines with them.

#### REVIEW-DATA-DOCS-265 — FIX — package `explorer-app`
- Finding: Judgement word (`docs/explorer.md:179`).
- Change: The judgement word is deleted (R6).

#### REVIEW-DATA-DOCS-267 — FIX — package `explorer-app`
- Finding: Explanation claim (`docs/explorer.md:201`).
- Change: The explanation claim is deleted; the doc states what a value is.

#### REVIEW-DATA-DOCS-268 — FIX — package `explorer-app`
- Finding: Surprise word for a class match (`docs/explorer.md:207`).
- Change: The class-match wording is deleted; class tests are xref numbers with R2.

#### REVIEW-DATA-DOCS-269 — XREF — package `explorer-app`
- Finding: Set and class labels and causal word on the module page (`docs/explorer.md:232`).
- Change: The module page names modules `M<id>`; set and class labels are in its Cross-reference tab (xm, xs); no causal word.

#### REVIEW-DATA-DOCS-270 — OPTION-OFF — package `explorer-app`
- Finding: Compiled set (`docs/explorer.md:235`).
- Change: The compiled set appears only with R2 (xs).

#### REVIEW-DATA-DOCS-271 — DELETE — package `explorer-app`
- Finding: Deleted docs (`docs/explorer.md:240`).
- Change: The doc page links to deleted docs (review.md, direction.md) are removed from `d/docs.js` and docs/explorer.md.

#### REVIEW-DATA-DOCS-272 — TEST — package `explorer-app`
- Finding: Tie order depends on source order; test it is label-free (`docs/explorer.md:246`).
- Change: Every source table is written in key order (6.3), so tied rows keep a label-free order; `test_explorer_rules::ties_label_free` renames labels (variant K) and compares the decoded row order.

#### REVIEW-DATA-DOCS-273 — FIX — package `explorer-app`
- Finding: Arrow table helper (`docs/explorer.md:332`).
- Change: The arrow table helper is deleted from code (84_misc.js) and doc.

#### REVIEW-DATA-DOCS-300 — FIX — package `map`
- Finding: Arrow surfaces (`docs/method.md:348-349`).
- Change: Arrow surfaces leave the map (MAP-120..-130); docs/method.md is rewritten by docs from section 7.

#### REVIEW-DATA-DOCS-305 — FIX — package `lookups`
- Finding: Interpretive help text (`docs/quick-start.md:29-34`).
- Change: The look-up help texts (cli and query docstring) state commands, inputs and definitions only (5.1); docs/quick-start.md is rewritten by docs from 5.1.

#### REVIEW-DATA-DOCS-306 — FIX — package `lookups`
- Finding: Probable wording (`docs/quick-start.md:60-61`).
- Change: "probable" is deleted from look-up output and help (R6).

#### REVIEW-DATA-DOCS-307 — FIX — package `lookups`
- Finding: Mechanism guess and xref alert in the numeric help (`docs/quick-start.md:123-129`).
- Change: No mechanism guess and no xref alert in the numeric help; xref blocks follow the numbers (R1).

#### REVIEW-DATA-DOCS-310 — FIX — package `vault`
- Finding: Vault concept note (`docs/quick-start.md:187-188`).
- Change: The vault concept notes are deleted (VAULT-180..-190); quick-start's vault paragraph is rewritten by docs from 3.2.

#### REVIEW-DATA-DOCS-318 — NUMBERS-ONLY — package `surfaces-base`
- Finding: Content moves to a surfaces doc as numbers only (`docs/review.md:28-47`).
- Change: The numeric content of docs/review.md (what the dossier shows) moves to the surfaces part of section 7; docs/review.md is deleted by docs.

#### REVIEW-DATA-DOCS-327 — DELETE — package `vault`
- Finding: Vault and map code that reads reviews goes too (`docs/review.md:421-487`).
- Change: The vault and map code that reads reviews is deleted (VAULT-29, -31..-33; MAP-118).

#### REVIEW-DATA-DOCS-343 — FIX — package `map`
- Finding: Arrows on maps (`docs/vector-space-and-nodal-map.md:238-261`).
- Change: Arrows on maps are deleted from html_map (MAP-120..-130); `docs/vector-space-and-nodal-map.md` (space) drops the arrow section by request `plan/requests/map--1.md` to space (TARGET FILE docs/vector-space-and-nodal-map.md:238-261).

#### REVIEW-DATA-DOCS-372 — FIX — package `vault`
- Finding: Deleting review breaks import of the vault (`tahoemap/vault.py:145`).
- Change: The `review.verify` import and its uses go in the same change as the deletion of the review remainder (round 6), so `import tahoemap.vault` never fails (`test_contract.imports_resolve`).

#### REVIEW-DATA-DOCS-373 — DELETE — package `vault`
- Finding: Literature code in the vault (`tahoemap/vault.py:101-118, 782-961`).
- Change: vault.py:101-118 and 782-961 (the literature code) are deleted (VAULT-29).

#### REVIEW-DATA-DOCS-374 — DELETE — package `vault`
- Finding: Written layer readers (`tahoemap/vault.py:9, 165, 2237, 2334-2335, 5310, 5537`).
- Change: Every reader of the written layer (vault.py:9, 165, 2237, 2334-2335, 5310, 5537) is deleted with `SEED_DIR` (VAULT-04, -35..-39).

#### REVIEW-DATA-DOCS-375 — DELETE — package `map`
- Finding: Map reads reviews (`tahoemap/html_map.py:264-275, 1451-1487, 1537, 4032-4077`).
- Change: html_map.py:264-275, 1451-1487, 1537, 4032-4077 (literature data keys, badges, CSS, legend, stamp keys) are deleted (MAP-118).

#### REVIEW-DATA-DOCS-378 — DELETE — package `explorer-data`
- Finding: Explorer inventory lists review files (`tahoemap/explorer.py:347-348`).
- Change: The review entries of `INVENTORY` (explorer.py:347-348) are deleted; the inventory lists the numeric folders only (6.3).


### 14.7 Tests audit (72 items)

#### TESTS-41 — FIX — package `map`
- Finding: Map side-panel check expects the cap rule that adds unflagged rows beyond the cut, and '⚠ toxic' (`tests/checks.py:500-546`).
- Change: Retired (map.txt) with replacement `test_map::caps`: each map list equals the first k rows of its ordered source with k of N; no cap-rule rows, no flag word.

#### TESTS-43 — TEST — package `lookups`
- Finding: Look-up check names HMOX1, Dimethyl fumarate and Auranofin (`tests/checks.py:650-668`).
- Change: Retired (lookups.txt) with `test_lookups::every_command`, which takes the planted entities' keys and current labels from the truth file (`tests/synth_plants`), never fixed names.

#### TESTS-47 — DELETE — package `vault`
- Finding: vault_direction checks direction notes and loads the literature layer (`tests/checks.py:1386-1505`).
- Change: Retired (vault.txt) with replacement `-` (direction notes and the literature layer are deleted features: D2, D3).

#### TESTS-57 — OPTION-OFF — package `vault`
- Finding: Vault check expects the class line 'translation inhibitor (blocks the ribosome)' from a code constant (`tests/checks.py:1821-1833`).
- Change: Retired with `test_vault::suite_lists_off`: class lines appear only with `--with-suite-lists` in `suite_list:` blocks (R2).

#### TESTS-82 — FIX — package `explorer-data`
- Finding: explorer_pipeline copies all of OUT except three hard-linked folders, next to OUT (`tests/checks.py:2338-2405`).
- Change: Retired with `test_explorer_rules::pipeline_links`: the explorer test OUT is built by hard-linking every file (copy only when linking fails, and then the test records it), never by copying all of OUT.

#### TESTS-94 — UNCAP — package `vault`
- Finding: Relations rules list alert words 'the vault filters' (`tests/test_relations_rules.py:31`).
- Change: The vault lists every row with its flags (R3, R5); the e1e107c expectation in `tests/test_relations_rules.py:31` (space's file) is removed by request `vault--1` to space (13.1).

#### TESTS-111 — FIX — package `map`
- Finding: value_marks expects '⚠ toxic' and 'caveat:' marks (`tests/test_fix_back.py:62-72`).
- Change: Retired with `test_map::flag_text`: marks are flag ids with `flags.render` texts from the registry.

#### TESTS-116 — FIX — package `lookups`
- Finding: selective_by_line parses a display string (`tests/test_fix_back.py:173-187`).
- Change: Retired with `test_lookups::line_sel_z`, which reads `tables/drug_line_response.parquet` sel_z directly and compares the look-up's L5 rows.

#### TESTS-118 — NUMBERS-ONLY — package `vault`
- Finding: Vault 'At a glance' check expects 'raised significantly ... caveat' (`tests/test_fix_back.py:349-366`).
- Change: Retired with `test_vault::glance`: the At a glance block holds the G2 counts and the first rows of G3, G4, G8, G6 with k of N (3.3).

#### TESTS-119 — FIX — package `map`
- Finding: Map check slices the page JSON with a non-greedy regex (`tests/test_fix_back.py:365`).
- Change: Retired with `test_map::data_block`: the page data is parsed with `json.loads` of the `tm-data` element or the part files (4.2).

#### TESTS-132 — FIX — package `map`
- Finding: Map line check expects a flag-free alternative replacing a flagged best and a per-line cut (`tests/test_surfaces.py:329-369 (358)`).
- Change: Retired with `test_map::caps`: a line's best drug-dose is the best by value over every drug-dose (4.2 `lines`), no flag-free alternative and no per-line cut.

#### TESTS-133 — DELETE — package `map`
- Finding: decode_dir and map_direction_checks decode arrows and grades on the map (`tests/test_surfaces.py:371-437`).
- Change: Retired with replacement `-` (`decode_dir`, `map_direction_checks` test the deleted arrow layer).

#### TESTS-134 — KEEP — package `map`
- Finding: k of N checks on map panels, vault links and vault home (`tests/test_surfaces.py:81-83, 447-682`).
- Change: Kept (harness file): the k-of-N checks of map panels, vault links and vault home pass on the converted outputs (R3; 3.2; 4.2).

#### TESTS-135 — TEST — package `vault`
- Finding: Surfaces checks choose entities by symbol (CDKN1A, HMOX1, TP53) and drug names (`tests/test_surfaces.py:447-541, 847-911`).
- Change: Retired with `test_vault::every_token` and `test_map::caps`: entities are chosen by key from the truth file or by data (the largest z), never by symbol or drug name.

#### TESTS-136 — NUMBERS-ONLY — package `lookups`
- Finding: Look-up check expects 'novelty' lines out of MOVES WITH and passes '--top all' as WARN (`tests/test_surfaces.py:699-747`).
- Change: Retired with `test_lookups::every_command`: no novelty lines; `--top all` is a PASS / FAIL check (the full N rows printed), not WARN.

#### TESTS-138 — OPTION-OFF — package `vault`
- Finding: Vault check expects a class line from a code constant (`tests/test_surfaces.py:765-845`).
- Change: Retired with `test_vault::suite_lists_off` (R2).

#### TESTS-140 — NUMBERS-ONLY — package `vault`
- Finding: DMSO twin is shown as 'vs DMSO (rough)' with an 'other sign' mark (`tests/test_surfaces.py:811-814, 1152-1191, 1193-1298, 1300-1422`).
- Change: Retired with `test_vault::twins` and `test_map::twins`: the vehicle-referenced value is the column `lfc_vs_dmso` with its definition and twin `lfc_vs_dmso_W0`; no "rough", no "other sign" mark (the tables flag `dd_gene_vehicle_ref_sign_differs` by id).

#### TESTS-141 — TEST — package `vault`
- Finding: Count bounds tuned to seed 0 (>= 100 notes) (`tests/test_surfaces.py:810-814`).
- Change: Retired with `test_vault::every_token`: the expected note count is computed from the data (tokens with reads in size-1 tie groups + tie groups + DR + L + P + modules + index files).

#### TESTS-142 — DELETE — package `vault`
- Finding: Vault check expects direction tables ('false (group)', 'no arrow passed.') (`tests/test_surfaces.py:835-838`).
- Change: Retired with replacement `-` (direction tables are deleted).

#### TESTS-143 — OPTION-OFF — package `lookups`
- Finding: Similar-drug look-up check picks drugs from the GR_AGONIST suite class (`tests/test_surfaces.py:847-911`).
- Change: Retired with `test_lookups::similar`: the drug-doses are the planted ones by key from the truth file; no suite class.

#### TESTS-144 — KEEP — package `lookups`
- Finding: Signature calibration uses rng(7) and seed k (`tests/test_surfaces.py:847-911`).
- Change: Kept (harness file): the calibration uses rng(7) and seed k in the test only; the look-up's own seed is `label_free_seed` (5.3).

#### TESTS-149 — KEEP — package `lookups`
- Finding: _with_signature picks the drug-dose with most rows (pandas order on ties) (`tests/test_surfaces.py:1033-1040`).
- Change: Kept: `_with_signature` picks the drug-dose with most rows; the look-up's own ties follow R4.

#### TESTS-151 — KEEP — package `map`
- Finding: Map snippets come from reference/annotations.parquet (`tests/test_surfaces.py:163-192`).
- Change: Kept: the map snippets read through xref (`reference/genes.parquet`) and the check reads the same file.

#### TESTS-152 — FIX — package `explorer-data`
- Finding: Explorer real-size dims use 16,643 genes (`tests/test_explorer.py:35-50`).
- Change: Retired with `test_explorer_rules::dims`: real-size dims are `common.REAL_DIMS` (G = 62,713).

#### TESTS-153 — FIX — package `explorer-data`
- Finding: Web-size projection uses scratch measurements and magic constants (`tests/test_explorer.py:51-54, 694-761`).
- Change: Retired with `test_explorer_rules::size_projection`: the web and data sizes are projected from `explorer.need(REAL_DIMS)` (6.7 formula, constants measured), not scratch constants.

#### TESTS-154 — FIX — package `explorer-data`
- Finding: Explorer test loads five DD arrays fully (`tests/test_explorer.py:62-110 (82)`).
- Change: Retired with `test_explorer_rules::exact_pooled`: the DD arrays are opened with `mmap_mode="r"` and read per bucket.

#### TESTS-155 — FIX — package `explorer-data`
- Finding: t_exact_pooled builds D x C dictionaries (about 3.4 GB at real size) (`tests/test_explorer.py:145-178`).
- Change: Retired with `test_explorer_rules::exact_pooled`: pooled values compared bucket by bucket (16 cols x D), no D x C dictionaries.

#### TESTS-156 — FIX — package `explorer-data`
- Finding: t_flags builds D x gK index arrays and flag strings for every pooled cell (`tests/test_explorer.py:206-254`).
- Change: Retired with `test_explorer_rules::flags`: flag-id codes per bucket compared with gene_dd `flag_ids` as arrays.

#### TESTS-158 — FIX — package `explorer-data`
- Finding: t_drug_effects loops over every row in Python (`tests/test_explorer.py:256-314`).
- Change: Retired with `test_explorer_rules::rows_complete`: vectorised comparison of decoded `gdd` parts with gene_dd row groups.

#### TESTS-159 — FIX — package `explorer-app`
- Finding: Gene bucket size 16 is hard-coded (`tests/test_explorer.py:302, 640-641; tests/test_explorer_browser.py:411-413, 816, 1024`).
- Change: Retired with replacements that read `EXPLORER_PATHS["bucket"]` (no literal 16).

#### TESTS-160 — UNCAP — package `explorer-data`
- Finding: Explorer drug-effect records expect only notable rows (`tests/test_explorer.py:256-314`).
- Change: Retired with `test_explorer_rules::rows_complete`: every (gene, drug-dose) pair is expected in `gdd` (D5).

#### TESTS-161 — DELETE — package `explorer-data`
- Finding: Explorer records and new-column lists include direction views and 'novel' tables (`tests/test_explorer.py:338-379, 459-484`).
- Change: Retired with `test_explorer_rules::rows_complete` and `no_words`: no direction views and no novel tables are expected.

#### TESTS-162 — OPTION-OFF — package `explorer-data`
- Finding: Drug pages: control sets parsed by regex, arrows by salt base, '⚠ toxic' (`tests/test_explorer.py:381-427`).
- Change: Retired with `test_explorer_rules::xref_parts`: control sets only in `xr/suite/` with the option, read from structured columns; no arrows; no flag words.

#### TESTS-164 — FIX — package `explorer-data`
- Finding: NEW_COLUMNS expects annotation and interpretation columns in numeric tables (`tests/test_explorer.py:459-484`).
- Change: Retired with `test_explorer_rules::rows_complete`: the expected column lists come from `schema` roles of each source FileSpec (numeric parts: key, key_ref, value, twin, statistic, flag; xref parts: xref).

#### TESTS-165 — KEEP — package `explorer-data`
- Finding: Completeness checks (new tables, docs, complete views, inventory) (`tests/test_explorer.py:486-562`).
- Change: Kept (harness file): completeness of tables, docs, complete views and the inventory pass on the converted explorer.

#### TESTS-166 — NUMBERS-ONLY — package `explorer-data`
- Finding: t_planted expects 'toxic', 'position correction uncertain' and level arrows (`tests/test_explorer.py:569-616`).
- Change: Retired with `test_explorer_rules::planted`: planted numbers and flag ids; no flag words or arrows.

#### TESTS-167 — FIX — package `explorer-data`
- Finding: TRIM72 (zero reads) is expected in a 'below detection' list instead of every layer (`tests/test_explorer.py:625-629`).
- Change: Retired with `test_explorer_rules::every_token`: the zero-read token is in every layer (gdd rows, x shard, search) with `no_reads_in_source`.

#### TESTS-169 — KEEP — package `explorer-data`
- Finding: MG53 check: the flagged strongest raiser stays first in z order (`tests/test_explorer.py:631-656`).
- Change: Kept: the flagged strongest raiser stays first in z order (flags never move rows: R3).

#### TESTS-170 — KEEP — package `explorer-data`
- Finding: Determinism: two explorer runs give the same manifest sha256 (`tests/test_explorer.py:658-669`).
- Change: Kept: two explorer runs give the same manifest sha256 (R13: no time in any file).

#### TESTS-171 — KEEP — package `explorer-data`
- Finding: Size limits for files, folders and path lengths (`tests/test_explorer.py:671-692`).
- Change: Kept: size limits per file, folder and path (6.2) hold.

#### TESTS-173 — FIX — package `explorer-data`
- Finding: Explorer test copies OUT with copy fallback and removes its work dir with ignore_errors (`tests/test_explorer.py:112-133, 905-950`).
- Change: Retired with `test_explorer_rules::pipeline_links`: the work copy is preceded by a `disk_need` preflight and removed with `common.remove_file` per file, errors counted.

#### TESTS-175 — FIX — package `explorer-app`
- Finding: _link_tree falls back to copies for six trees (`tests/test_explorer_browser.py:101-112`).
- Change: Retired with `test_explorer_rules::browser_links`: the copy fallback is refused above 1 GB (the test SKIPs with the reason).

#### TESTS-177 — FIX — package `explorer-app`
- Finding: Browser test loads four DD arrays fully (`tests/test_explorer_browser.py:188-281 (237)`).
- Change: Retired with `test_explorer_rules::browser_*`: arrays opened with `mmap_mode="r"`.

#### TESTS-178 — TEST — package `explorer-app`
- Finding: Browser checks choose Doxorubicin, A549, 'Lung' (5 lines) and plate3 by name (`tests/test_explorer_browser.py:188-281, 476-526, 1933-1956`).
- Change: Retired with `test_explorer_rules::browser_*`: drug, line, organ and plate chosen by key or by data (largest values), not by names.

#### TESTS-179 — FIX — package `explorer-app`
- Finding: file URLs built by string concatenation (invalid on Windows) (`tests/test_explorer_browser.py:279, 1102`).
- Change: Retired with `test_explorer_rules::browser_*`: file URLs by `pathlib.Path(p).as_uri()`.

#### TESTS-181 — FIX — package `explorer-app`
- Finding: Search expects TRIM72 'below the detection cut' (`tests/test_explorer_browser.py:476-578`).
- Change: Retired with `test_explorer_rules::browser_search`: the zero-read token is found as a token with `no_reads_in_source`.

#### TESTS-182 — DELETE — package `explorer-app`
- Finding: Routes include direction tabs, arrow browse and control-set routes (`tests/test_explorer_browser.py:627-727`).
- Change: Retired with `test_explorer_rules::browser_routes`: the route list is `links.GENE_TABS` and the other routes of 6.5; no direction, arrows or control-set routes without the option.

#### TESTS-183 — KEEP — package `explorer-app`
- Finding: Complete views, downloads and filter banners (`tests/test_explorer_browser.py:729-971`).
- Change: Kept: complete views, downloads and filter banners pass.

#### TESTS-184 — KEEP — package `explorer-app`
- Finding: Correlation checks with threshold tolerances (`tests/test_explorer_browser.py:973-1016`).
- Change: Kept: correlation checks with tolerances pass.

#### TESTS-187 — DELETE — package `explorer-app`
- Finding: Pages: line genetics from direction groups, 'most sensitive lines', comparison arrows (`tests/test_explorer_browser.py:1191-1347`).
- Change: Retired with `test_explorer_rules::browser_line`: line genetics from `xr/l.js` (xref/genotype records), the response lists by value with k of N, no comparison arrows.

#### TESTS-188 — OPTION-OFF — package `explorer-app`
- Finding: t_wave2 expects drug classes, annotations, resembles box and selective marks (`tests/test_explorer_browser.py:1349-1460`).
- Change: Retired with `test_explorer_rules::browser_xref`: class parts present only with the option; annotations in the Cross-reference tab; no resembles box; selective lines by sel_z values.

#### TESTS-191 — NUMBERS-ONLY — package `explorer-app`
- Finding: t_review expects 'most like', direction alert labels and tier marks (`tests/test_explorer_browser.py:1471-1712`).
- Change: Retired with `test_explorer_rules::browser_similar`: cos values and ranks; no "most like", alert labels or tier marks.

#### TESTS-192 — FIX — package `explorer-app`
- Finding: _reasons runs argwhere over the whole DDL tensors (`tests/test_explorer_browser.py:1816`).
- Change: Retired with `test_explorer_rules::browser_*`: per-gene blocks of the DDL tensors (`DDL_*[c]` slabs), no argwhere over the whole tensor.

#### TESTS-193 — FIX — package `explorer-app`
- Finding: Fixed sleeps wait for the page (`tests/test_explorer_browser.py:1545, 1732, 1794, 1946`).
- Change: Retired with `test_explorer_rules::browser_*`: waits on a page condition (`page.wait_for_function` on the loaded flag), no fixed sleeps.

#### TESTS-196 — DELETE — package `explorer-app`
- Finding: Direction tab reasons (`tests/test_explorer_browser.py:1905-1931`).
- Change: Retired with replacement `-` (the Direction tab is deleted).

#### TESTS-197 — KEEP — package `explorer-app`
- Finding: Timing targets, fail beyond 3x (`tests/test_explorer_browser.py:1958-1988`).
- Change: Kept: timing targets, fail beyond 3x.

#### TESTS-198 — DELETE — package `explorer-data`
- Finding: Export test requires the AI review results to be exported (`tests/test_export.py:148-151, 202-298`).
- Change: Retired with `test_explorer_rules::export_lists`: the REVIEW list and its checks are deleted with the review layer.

#### TESTS-199 — DELETE — package `explorer-data`
- Finding: NEVER list holds review cache, key state and review locks (`tests/test_export.py:135-138`).
- Change: Retired with `test_explorer_rules::export_lists`: the NEVER list keeps run locks and temporaries, without review entries.

#### TESTS-200 — DELETE — package `explorer-data`
- Finding: Export test requires direction files and 'probable direction' in the README (`tests/test_export.py:139-142, 269-272`).
- Change: Retired with `test_explorer_rules::export_lists`: `comparisons/` files expected; README checked for the folder descriptions of 6.8 (no "probable direction").

#### TESTS-201 — OPTION-OFF — package `explorer-data`
- Finding: Second-wave list includes reference/drug_classes.parquet (`tests/test_export.py:143-147`).
- Change: Retired with `test_explorer_rules::export_lists`: suite-list files are expected only when the run used `--with-suite-lists`.

#### TESTS-203 — FIX — package `explorer-data`
- Finding: sha() reads whole files into memory (`tests/test_export.py:98-100`).
- Change: Retired with `test_explorer_rules::export_lists` (sha256 in 1 MiB blocks; export.py uses the same block read).

#### TESTS-206 — KEEP — package `explorer-data`
- Finding: Process-global monkeypatches restored in finally (`tests/test_export.py:650-655, 713-717, 774`).
- Change: Kept: monkeypatches restored in finally.

#### TESTS-207 — KEEP — package `explorer-data`
- Finding: Read-only-safe removal and case-insensitive path checks (`tests/test_export.py:153-173, 328-367`).
- Change: Kept: read-only-safe removal and case-insensitive path checks.

#### TESTS-214 — FIX — package `explorer-data`
- Finding: Explorer id test uses the old width and direction group ids (`tests/test_windows.py:741-742`).
- Change: Retired with `test_explorer_rules::ids_real_width`: ids from `links.data_path("x", REAL_DIMS.G - 1)`; no direction group ids.

#### TESTS-215 — DELETE — package `explorer-data`
- Finding: cp1252 sample includes an arrow with a grade; file names include direction (`tests/test_windows.py:823-899 (846)`).
- Change: Retired with replacement `-` (the cp1252 sample of an arrow with a grade tests a deleted feature); the Windows console rule is tested by `test_lookups::console_replace`.

#### TESTS-223 — TEST — package `map`
- Finding: Map interaction checks (ui#6 pin, ui#7 sign-switch animation) live only in test_review (`tests/test_review.py:1354-1478`).
- Change: `tests/test_review.py` is deleted by surfaces-base (round 2); the ui#6 pin and ui#7 sign-switch checks are rewritten in `test_map::browser` (round 7; SKIP with reason when no browser is installed).

#### TESTS-224 — DELETE — package `surfaces-base`
- Finding: Literature verdicts in vault and map (`tests/test_review.py:820-1351, 1760-2107`).
- Change: Deleted with `tests/test_review.py` (round 2); the literature code they tested is deleted by vault (round 6) and map (round 7).

#### TESTS-225 — DELETE — package `surfaces-base`
- Finding: Drug dossier picks a 'best trustworthy dose' by artifact flags (`tests/test_review.py:2111-2145`).
- Change: Deleted with `tests/test_review.py`; no dossier chooses a dose by flags (2.3).

#### TESTS-226 — DELETE — package `surfaces-base`
- Finding: Drug dossier annotations and 'labelled' modules by control sets and drug classes (`tests/test_review.py:2148-2199`).
- Change: Deleted with `tests/test_review.py`; annotations are X5-X7 (R1, R2) and modules are `M<id>`.

#### TESTS-227 — FIX — package `lookups`
- Finding: Look-up cap rule keeps the strongest unflagged rows beyond the cut (`tests/test_review.py:2203-2258`).
- Change: Deleted with `tests/test_review.py` (round 2); `test_lookups::caps` checks that every look-up list is the first k by value with k of N.

#### TESTS-228 — FIX — package `lookups`
- Finding: common.cap_keep (cap by alert) is tested only through direction lists (`tests/test_review.py:2261-2375; tests/checks.py:753-860`).
- Change: Retired (checks.py:753-860, lookups.txt) with `test_lookups::caps` and `test_surfaces_rules::caps`: caps by value only; `common.cap_keep` is not called by any converted surface.

#### TESTS-231 — TEST — package `surfaces-base`
- Finding: Line dossier Cellosaurus URL is tested only in test_review (`tests/test_review.py:2379-2398`).
- Change: `test_surfaces_rules::cellosaurus_link`: the line dossier's L1 prints `https://www.cellosaurus.org/<cellosaurus_id>` for a line with an id and no link otherwise.


### 14.8 New items (found while writing this spec)

#### SURFACES-N01 — FIX — package `surfaces-base`
Converted and legacy source readers. surfaces-base lands in round 2, before tables (round 3), space (4), comparisons
and reference-xref (5) and validate-genotype (6) convert their outputs. `surfaces.source(out, unit)` returns the
converted reader when the producing stage's stamp carries the `contract` key and its package is in
`schema.landed_packages()`, else the legacy reader of the 1.2 table; both give the same Section titles and columns.
The legacy readers are deleted by the standing request `surfaces-base--final` (12.3). Test
`test_surfaces_rules::legacy_and_converted`.

#### SURFACES-N02 — FIX — package `vault`
Tie-group notes. Tokens of a `gene_key` tie group of size > 1 (the zero-read group among them) share one note
`Genes/tie groups/T<col>.md` that lists every member, instead of identical notes per token; every token still has an
index row and a `.tahoemap-paths.json` entry (3.2, R17). This keeps the note count and the disk need of 3.5 at
G = 62,713. Test `test_vault::every_token`.

#### SURFACES-N03 — FIX — package `map`
Map data parts. At G = 62,713 the page data are too large for one HTML file that browsers and GitHub handle well: data
above `map_inline_max_mb` (20 MiB) go to `map/gene_map_data/part_<NN>.js` files of at most `map_part_max_mb` (45 MiB),
listed in `map/gene_map_data/index.json` (bytes, sha256, data keys, col ranges); the page loads them by script tags,
also from `file://` (4.2, 4.5). Test `test_map::parts`.

#### SURFACES-N04 — FIX — package `explorer-data`
Explorer data volumes. The explorer data at real width (35.4 GB; 50.6 GB with `--line-dd`, 6.7) do not fit one
GitHub repository. Data files are cut in path order into volumes `data_<k>` / `data_dd_<k>` of at most
`DATA_VOLUME_MAX_MB` (4,500 MiB); `d/volumes.js` lists them and `d/hosts.js` gives one base URL per volume; the JS
loader and `tsf_reader.read_path` find a path's volume by binary search on the first paths; export and the publish
scripts loop over the volumes (6.2, 6.5, 6.8). Test `test_explorer_rules::volumes`. The JS loader's volume search is
explorer-app's (6.4), reading `d/volumes.js`.

#### SURFACES-N05 — FIX — package `explorer-data`
Comparisons in the explorer. `cmp` parts of the g, p and l files hold every comparisons row of the entity read through
`comparisons_view` (numbers only, no row cap); gene, drug-dose and line pages get one Comparisons tab listing them,
sortable, with k of N; it replaces the deleted Direction tabs (6.3, 6.4, R18). Test
`test_explorer_rules::rows_complete` (cmp rows per entity equal `CV.gene_rows(..., n=None)` rows).

#### SURFACES-N06 — FIX — package `explorer-data`
Export file splitting. Results files above 95 MiB (for example `tables/gene_dd.parquet` at real size) are split into
`<name>.part<k>` with a `<name>.join.txt` (part names and the sha256 of the whole) and a MANIFEST.tsv row per part,
instead of being left out; `--no-split` keeps the listing as left out (6.8). Test
`test_explorer_rules::split_large`.

#### SURFACES-N07 — FIX — package `explorer-data`
Cross-reference files and search. Every cross-reference of the explorer is in `xr/` files (kinds xg, xd, xl, xm, xs)
read through `xref_registry` and shown in a Cross-reference tab or drawer after the numbers; cross-reference search
terms are in `xr/search.js`, loaded only when the user ticks "search cross-references" (6.2, 6.3, R1). Test
`test_explorer_rules::xref_parts` (no numeric data file holds an xref column; `d/search/` holds only label, symbol and
token_id).

#### SURFACES-N08 — FIX — package `lookups`
Request `plan/requests/lookups--1.md` to space: `relations.pair_cos(unit_a, unit_b) -> float` and
`relations.fdr_at(curve, abs_cos) -> float` as public functions (the formulas of 30-space 3.4.1 and 3.4.4), so the
pair look-up computes an unstored pair with relations' own code (5.2; LOOKUPS-EXPLORER-59). If the request is not
applied when lookups lands, the pair look-up prints `pair not stored in relations (relations_top); cos not computed`
for unstored pairs and stored pairs as read. Test `test_lookups::pair_equals_relations`.

#### SURFACES-N09 — TEST — package `surfaces-base`
Request `plan/requests/surfaces-base--1.md` to harness: compare_outputs rules for the surface kinds (md with
`labels_mapped`, canvas, html `tm-data`, js parts, tsf) and the `--dossier` / `--lookups` modes of
`test_invariance.py` and `test_scale.py` (13.1; contract change S2). A surface file without a compare rule is a FAIL.

#### SURFACES-N10 — FIX — package `surfaces-base`
One `--json` option (`schema_parts/surfaces_base.py`) shared by `dossier` and the look-ups: the same Sections as JSON
with R15 coding, so scripts and tests read numbers without parsing console text (1.1 `to_json`; contract change S6).
Test `test_surfaces_rules::values_exact`.

#### SURFACES-N11 — FIX — package `surfaces-base`
Memory-map helpers. `surfaces.array_rows` and `surfaces.open_maps` close every map they open; `surfaces.OPEN_MAPS`
counts maps open through them, and the vault, map and explorer rules tests check it is 0 after `run_stage` and at
every `replace_file`, `remove_file` and folder swap (R11; Windows keeps a mapped file locked).
Test `test_vault::no_mmaps_open` and the same check in `test_map` and `test_explorer_rules`.

#### SURFACES-N12 — FIX — package `surfaces-base`
Label-free run identity. `surfaces.run_id(out)` is the sha256 of the stamps' (stage, version, contract, options) and the
keys tables' `data_digest` columns: equal for a relabelled run, free of times, paths and host names (R13). The vault
manifest, the map stamp and the explorer meta carry it; the explorer loader checks every file against it
(LOOKUPS-EXPLORER-135). Every unit holding it has role `option_record` with `Col.option = "*"` (R13; OBJECTIVITY-4):
`run_id` is SAME in variants R, N, K, P, S and chunks and OPTION in variant D and in inert mode `min_cells` (the
options differ there by design). Checked by the invariance and inert runs of 8.2, which compare the vault manifest
and the map stamp that carry it; the manifests' `bytes` and `sha256` are run facts (R13).

### 14.9 Items disposed in 60-validate-genotype 11 and designed here (COMPLETENESS-3)
Each id below has its disposition in 60-validate-genotype 11 (package named there); the surface side is designed in
this spec at the section named. They are not counted again in the totals of this file.
- VAULT-08 (disposed in 60-validate-genotype 11; designed here in 3.2, line note suite blocks keyed by dd).
- VAULT-47 (disposed in 60-validate-genotype 11; designed here in 2.4 X9, 3.2 line note).
- VAULT-91 (disposed in 60-validate-genotype 11; designed here in 2.4 X9, 3.2 line note).
- VAULT-103 (disposed in 60-validate-genotype 11; designed here in 2.2 X11, 3.2 module note).
- VAULT-115 (disposed in 60-validate-genotype 11; designed here in 3.2, line note suite blocks keyed by dd).
- VAULT-117 (disposed in 60-validate-genotype 11; designed here in 2.3 / 2.4 X10, 3.2 line, drug and module notes).
- VAULT-121 (disposed in 60-validate-genotype 11; designed here in 3.2, line note suite blocks keyed by dd).
- VAULT-138 (disposed in 60-validate-genotype 11; designed here in 2.4 X9, 3.2 line note).
- VAULT-139 (disposed in 60-validate-genotype 11; designed here in 2.4 X9, 3.2 line note).
- VAULT-152 (disposed in 60-validate-genotype 11; designed here in 2.2 X4, 3.2 module note xref block).
- VAULT-154 (disposed in 60-validate-genotype 11; designed here in 2.2 X11, 3.2 module note).
- VAULT-155 (disposed in 60-validate-genotype 11; designed here in 2.2 X4, 3.2 module note xref block).
- VAULT-156 (disposed in 60-validate-genotype 11; designed here in 2.2 X4, 3.2 module note xref block).
- VAULT-167 (disposed in 60-validate-genotype 11; designed here in 3.2, line note suite blocks keyed by dd).
- LOOKUPS-EXPLORER-172 (disposed in 60-validate-genotype 11; designed here in 6.3 `xu`, 6.4 gene page "Genotype units").
- LOOKUPS-EXPLORER-202 (disposed in 60-validate-genotype 11; designed here in 6.3 `xl`, `xu`, 6.4 line page).
- TESTS-195 (disposed in 60-validate-genotype 11; designed here in 6.4 gene page "Genotype units", 8.1 `browser_units`).
- DIRECTION-140 (disposed in 60-validate-genotype 11; designed here in 6.3 `xv`, `xs`, 6.4 line page).
- Tests of these blocks: `test_vault::genotype_units_block`, `test_explorer_rules::genotype_parts`,
  `test_explorer_app::browser_units` (8.1).
