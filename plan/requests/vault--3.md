FROM: vault
TARGET FILE: tahoemap/comparisons_view.py
OWNER PACKAGE: comparisons
STATUS: applied in amend-r6
ROUND: 6
ITEM: R5 (flag texts as ids or `Flags:` lines, inside the flag text marks; brief 1 "rather alert"), contract 5.6.4
  (inert modes cut flag text), 70-surfaces 3.3 (C in every gene note), 3.5 (Phase B by blocks; peak 0.41 GB at
  REAL_DIMS), 9 item 6 (test_scale at 62,713 tokens); review findings V-2 (C rows) and V-3 of plan/reviews/vault.md
CHANGE: (a) Flags of the C rows. `row_text` appends the rendered flag texts of a row's `flags` column to the row's
  line (' | <text>; <text>'); the converted test tables (`set_tests_response`, `set_tests_baseline`, `level_pairs`)
  have no `flags` column, so no C row shows an id, while the registry holds ids at the test keys (fixture of the
  vault review: `resp_test_flagged_dd_share_ge` 77,697, `resp_test_linewide_share_ge` 77,585,
  `resp_test_rise_share_between` 33,280, `level_pair_n_lt` 6,292, `base_test_target_low_share_gt` 1,635 set
  positions). Requested: `row_text` returns the numbers only; `_block` prints under each shown row one line
  `Flags: <id>; <id>` (no indent; only when the row has an id) with the ids of every registry flag set at the row's
  test key: levels `cmp_resp_test` (response rows), `cmp_base_test` (baseline rows), `cmp_level_pair` (level_pairs
  rows), (`cset`, `dd`) (cells / selectivity rows), `dd` / `col` where a row holds them, read with `flags.read_set`
  (or the dense mask) once per call, not from a `flags` column. The key of a test row is its position in its file
  (the axes `cmp_resp_test`, `cmp_base_test`, `cmp_level_pair` are "row of <file>"), so the reader keeps the row
  positions of the rows it reads (row-group offsets plus the row index).
  (b) Block reads. `dossier_section(out, "gene", col, n)` reads whole files per call (`_labels`: three key tables;
  `comparisons/genes.parquet`; the `cset, target` columns of both test tables; a full scan of level_pairs for col_y).
  Measured by the vault review (`tools/cvprobe.py`, fresh process, 8 calls): G 1,222 (level_pairs 150,968 rows):
  +0.229 GB and 0.18 s per call; G 6,128 (963,946 rows): +0.586 GB and 0.65 s per call; about 440 B and 0.58 us per
  level_pairs row, so at REAL_DIMS (18.4 M rows) about 8.3 GB and 10.7 s per gene note (about 187 h for 62,713
  notes; vault.need() at REAL_DIMS: 8.94 GB). Requested: `dossier_sections(out, entity, keys, n) -> dict[int,
  list[str]]` that, for a block of keys (the vault passes the cols of one row group of tables/gene_dd_parts.json,
  256 at the fixture), reads level_pairs with `common.read_rows(out, rel, cols, key_range=(c0, c1))` on col_x and
  one pass over the row groups for col_y in [c0, c1]; the `cset, target` columns of the test tables once per run
  (kept as a target -> cset index, or a sorted int32 pair array: about 8 B per test row), then the rows of those
  sets with `read_rows(keys=...)`; labels, `genes.parquet` and `line_sets.parquet` once per run (a module cache keyed
  by `out` and the files' mtimes). Each value equal to `dossier_section(out, entity, key, n)` (the same lines in the
  same order). Memory: at most 0.02 GB per block above the cached index at REAL_DIMS. The vault calls it per block
  when it exists (`vault.GeneNotes._comparisons`) and then needs no per-note term (`vault._comparisons_hold`: 0.02 GB).
  (c) Twins in the row text (D1, R9; the vault prints these lines in every gene, drug-dose and line note): the
  response / baseline line shows `T` without `T_unscaled` / `T_uncorrected` and `log10_p` without its twins; the
  level_pairs line shows `r` without `r_unadjusted` / `r_resp_uncorrected` (the FileSpecs declare them as twins).
  Requested: each corrected value followed by its stored twins in parentheses, as `D (uncorrected ...)` already is.
  Measured in the vault fix step with a reference implementation (appendix below; it builds the text with
  comparisons_view's own helpers, so only the reads change): equal to `dossier_section` for 175 of 175 genes compared
  at G 1,222 and 16 of 16 at G 6,128; 5.5 s per block of 256 genes at G 1,222 (0.021 s per gene, against 0.19 s
  per call) and 6.0 s per block at G 6,128 (0.023 s per gene, against 0.65 s per call); peak +0.24 GB / +0.37 GB
  over the import. The memory still grows with the files: `set_tests_response` and `set_tests_baseline` are written
  as one row group (84,449 rows at G 1,222, 467,393 at G 6,122), so a filter on `target` (or `read_rows(keys=
  csets)`) decodes the whole table; at REAL_DIMS (about 9 M rows each) that is several GB per block. Requested with
  (b): the test tables written in row groups of at most 250,000 rows, and a per-run target index (the `target`
  column once, int32, with the row positions sorted by target) so a block reads only the row groups and columns of
  its rows (or a target-sorted companion file); the time per block then stays near the fixture's.
TEST: test_comparisons: `dossier_sections` equals `dossier_section` for every key of the fixture (gene, dd, line);
  a C row with a registry id at its test key shows a `Flags:` line with it (and no flag text in the row line);
  `python3 tests/test_inert.py --to vault --modes random:1` gives no DIFF in vault notes from comparisons lines;
  `TAHOEMAP_TEST_CHUNKS=min python3 tests/test_scale.py --stages vault --genes 62713 --zero-read-tokens 200
  --low-read-tokens 200`: vault peak within 1.10 x need + 0.10 GB, minutes recorded in plan/deliveries/vault.md.
  Appendix (vault fix step): the reference implementation measured above (equal text; per-block reads of the
  level_pairs rows; the test-table reads still decode the whole single row group).

```python
"""Reference implementation for request vault--3 (b): comparisons_view.dossier_sections(out, entity, keys, n), one
read of each comparisons file per block of genes, each value equal to dossier_section(out, entity, key, n).
It uses comparisons_view's own helpers (_labels, _sets, _set_head, _order, _cap, _block, gene_rows for level_dd), so
the text is built by the same code; only the reads are per block."""
import os

import numpy as np
import pandas as pd

from tahoemap import common
from tahoemap import comparisons_view as CV


def _split(df, col, keys):
    """{key: rows of df with df[col] == key, in file order}."""
    if df is None or not len(df):
        return {}
    kv = df[col].to_numpy(dtype=np.int64)
    order = np.argsort(kv, kind="stable")
    kv = kv[order]
    res = {}
    for k in keys:
        lo, hi = np.searchsorted(kv, k, "left"), np.searchsorted(kv, k, "right")
        if hi > lo:
            res[k] = df.iloc[order[lo:hi]].reset_index(drop=True)
    return res


def dossier_sections(out, entity, keys, n=20):
    if CV.load(out) is None:
        return {int(k): ["0 of 0 rows: comparisons not run"] for k in keys}
    keys = sorted({int(k) for k in keys})
    if entity not in ("gene", "col", "token") or not keys:
        return {k: CV.block_text(out, entity, k, n) for k in keys}
    labels = CV._labels(out)
    g = pd.read_parquet(os.path.join(out, CV.CM, "genes.parquet"), columns=["col", "cset"])
    cs_of = dict(zip(g["col"].astype(np.int64).tolist(), g["cset"].astype(np.int64).tolist()))
    sets = CV._sets(out)
    c0, c1 = keys[0], keys[-1]
    own = sorted({cs_of[k] for k in keys if k in cs_of and cs_of[k] >= 0})
    own_rows, tgt_rows = {}, {}
    for kind in ("response", "baseline"):
        rel = CV.ROW_FILES[kind]
        own_rows[kind] = _split(CV._rows_of_sets(out, kind, own), "cset", own) if own else {}
        t = pd.read_parquet(os.path.join(out, *rel.split("/")), filters=[("target", ">=", c0), ("target", "<=", c1)])
        tgt_rows[kind] = _split(t, "target", keys)
        del t
    rel = CV.ROW_FILES["level_pairs"]
    lpx = _split(common.read_rows(out, rel, key_range=(c0, c1)), "col_x", keys)
    lpy = _split(pd.read_parquet(os.path.join(out, *rel.split("/")), filters=[("col_y", ">=", c0),
                                                                              ("col_y", "<=", c1)]), "col_y", keys)
    res = {}
    for key in keys:
        lines = []
        cs = cs_of.get(key)
        if cs is not None and cs >= 0:
            srow = sets[sets["cset"] == cs].iloc[0]
            lines.append(CV._set_head(srow, labels))
            for kind in ("response", "baseline"):
                df = own_rows[kind].get(cs, pd.DataFrame())
                df, N = CV._cap(CV._order(df, ["cset", "target"]), n)
                lines += CV._block(f"rows of set {int(srow['cset'])}, {kind}", df, N, kind, labels,
                                   CV.ROW_FILES[kind])
        else:
            lines.append("set defined by the gene: 0 of 0 rows")
        for kind in ("response", "baseline"):
            df, _N = CV._cap(CV._order(tgt_rows[kind].get(key, pd.DataFrame()), ["cset", "target"]), None)
            for fam, roles in (("low-count sets", (0, 1)), ("control targets", (2,)), ("random line sets", (3,))):
                sub = df[df["target_role"].isin(roles)] if len(df) else df
                if fam != "low-count sets" and not len(sub):
                    continue
                shown, N = CV._cap(sub, n)
                lines += CV._block(f"{fam}: rows with the gene as target, {kind}", shown, N, kind, labels,
                                   CV.ROW_FILES[kind])
        for as_, part in (("x", lpx), ("y", lpy)):
            df, N = CV._cap(CV._order(part.get(key, pd.DataFrame()), ["col_x", "col_y"]), n)
            lines += CV._block(f"level pairs with the gene as {as_}", df, N, "level_pairs", labels,
                               CV.ROW_FILES["level_pairs"])
        df, N = CV.gene_rows(out, key, "level_dd", n=n)
        lines += CV._block("level with cells per drug-dose", df, N, "level_dd", labels, CV.DD_DIRS["level_dd"])
        res[key] = lines
    return res
```
ANSWER: applied in amend-r6, with these choices. tahoemap/comparisons_view.py: (a) `row_text` holds numbers only;
  `_block` prints under a shown row 'Flags: <id>; <id>' (no indent, only with an id) from `_row_flag_ids`: the
  comparisons registry flags set at the row's key (response: cmp_resp_test, baseline: cmp_base_test, level_pairs:
  cmp_level_pair = the row's position `_pos` in its file; cells / selectivity: (cset, dd) and dd; level_dd: (col, dd)
  and dd), read from the dense masks by plain reads (`_NpyBlockReader`, no memory map) or the records, once per call;
  only flags of stage comparisons (the dd-level flags of effects and xref are shown by the dd's own sections).
  (b) `dossier_sections(out, entity, keys, n) -> {key: lines}`; `dossier_section` of a gene is the block of one key.
  Reads: a per-run index of each test table (`_test_index`: int32 targets sorted with int32 row positions, 8 B per
  row; the contiguous row run of each cset), the rows of a block read at their positions (`_read_at`: only the row
  groups holding them, one column chunk at a time, only the columns the text uses), level_pairs by the col_x row
  groups of the block and one pass over col_y; labels, genes.parquet, line_sets.parquet and the indexes cached per run
  (`_cached`, keyed by out and the files' path, mtime and size). tahoemap/comparisons.py ROW_GROUP_ROWS 1,048,576 ->
  250,000 (whole sets per group; plan/spec/40-comparisons.md parameter table). tahoemap/vault.py `_comparisons_hold`:
  CV_BLOCK_GB 0.02 plus the index (8 B per test row, 16 B per row of the larger table while built): 0.31 GB at
  REAL_DIMS (was 8.35). (c) twins in parentheses after their value (TWIN_TEXT from the FileSpecs' twin_of): D
  (uncorrected, unclipped), T (unscaled, uncorrected), p = log10_p (unscaled, pooled, empirical, uncorrected,
  uncalibrated, unadjusted, resp_uncorrected), q (uncorrected), r (unadjusted, resp_uncorrected); p is now shown in
  every row kind; the cells / selectivity / level_dd rows read their twin arrays too. Checks: with the row text of
  the old module, the new sections equal the old ones for 1,222 genes, 283 drug-doses and 18 lines (0 differ); blocks
  of 256 genes 26 s against 157 s of single calls. tests/test_comparisons.py `view_blocks` (every gene in blocks equal
  to its single-key text, every dd and line, the index lists every row once) and `view_flags_twins` (no flag id in a
  row line, twins present, sampled test rows' ids equal the masks read with flags.read_set, cells / selectivity /
  level_dd ids of 40 drug-doses), `view_rows` skips the Flags lines: PASS. The test_scale part of the TEST (vault at
  62,713 tokens) was not run in this step (hours; contract 9 item 6 in integration).
