"""Look-ups on a finished run (70-surfaces 5): `python -m tahoemap gene | drug | line | pair | module | similar |
signature`. They read the stored numbers and print them; they write nothing under OUT.

Every report is a list of sections (`surfaces.Section`) built by the readers of tahoemap/surfaces.py (the converted
readers of each source package, `surface_parts`, once its stage is converted; 70-surfaces 1.2) and by the readers of
this module, printed by `surfaces.to_markdown` (pipe tables, the text form the comparison rules of contract 5.6.4 read):

  # <kind> <label> (<key name> <key>)        the entity, its id and the vehicle rule (a line starting `Vehicle: `)
  ## <title>                                 the definition of the list: its order value and direction, then its key
  <k of N line>                              `common.k_of_n(k, N, path)`: path = the OUT-relative file of all N rows;
                                             `, m NaN` and `(+t tied with row k)` when they apply
  | table |                                  stored column names; equal values share a rank `2=`; `Flags` last
  notes, the flag legend (`Flags:` lines), the cross-reference blocks, the comparisons section,
  `Definitions:` lines (the FileSpec definition of each column shown), `NaN results:` (counts), replaced characters.

Rules of every list (R3, R4): the rows are ordered by one value (direction in the title), NaN last, then the entity
key ascending (stable); the first n rows are shown, n = `--top N` (default TOP_DEFAULT = 15 rows for every list;
`--top all` shows every row); no row is added, removed or moved by a flag, a flag threshold or a q value. Flags are
ids in the `Flags` column with one legend (R5). Cross-references follow the numbers in blocks headed
`Cross-reference:` (R1); suite lists only when the reading stage ran with `--with-suite-lists` (R2). q values are
printed from the stored log10 columns (R8); each corrected value has its uncorrected twin beside it (R9).

Commands (section ids of 70-surfaces 2.2-2.4; names resolved to keys by `surfaces.resolve`, R7: a key form col:N,
drug:N, dd:N, line:N is always accepted; a name of several entities lists every match and exits 2):
  gene NAME      G1-G5, G7-G10, X1-X4, X11, C of the token; G6 (single cells) with --single-lines; the per-line cut
                 of tables/info.json line_z_threshold under G5
  drug NAME      D1, D2, then per dose (dd order) P1-P7 and the lines by response_strength both ways, X5-X7, C per
                 dose; `drug NAME CONC` names one drug-dose (dd_sections)
  line NAME      L1-L7, X8, X9, X10L, C
  pair A B       the relations rows of (a, b) and (b, a) as stored; for a pair relations did not store: cos from
                 embed/gene_unit.npy by relations.pair_cos, its rank among a's cosines (1 + the tokens with a larger
                 abs cos), fdr by relations.fdr_at on relations/fdr_curve.csv; per-line Pearson r of DDL_lfc[a, dd, l]
                 and DDL_lfc[b, dd, l] over the drug-doses with both values (n >= pair_min_n), over every drug-dose
                 and over embed's fit set, with the W0 twin; the pooled r of DD_lfc columns the same way; the
                 drug-doses where both tokens have a nonzero stored call with their gene_dd flag ids; X2; C
  module ID      the graph/modules row, the members of each arm by member_order (module 0: MODULE0_SHOWN = 60 rows
                 unless --top), module pooled z both ways, lines by module_line_spread and by the mean abs
                 module_line_z over every drug-dose and over embed's fit set, X4
  similar NAME   P6 (embed/drug_similarity rows by stored rank) of a drug-dose, or of each dose of a drug; n =
                 n_similar (10) unless --top
  signature --up A,B[,...] [--down C,...] [--lines]   score per drug-dose s = mean over the up tokens with a finite z
                 of clip(DD_z, -sig_clip, sig_clip) minus the same over the down tokens (an empty side adds 0);
                 null: sig_null random set pairs of the same sizes, each member drawn without replacement from the
                 pooled_cpm decile (tables/genes.parquet, ties by col) of its query token, the query tokens left out
                 of the pools, seed keys.label_free_seed("query.signature", *sorted(up), -1, *sorted(down));
                 p = (1 + nulls >= s) / (1 + finite nulls) for s > 0, with <= for s < 0; rows with s > 0 by (p asc,
                 s desc, dd), rows with s < 0 by (p asc, s asc, dd), first sig_show each (or --top); --lines: the
                 same score on tensor/DDL_z per line, first sig_lines_top drug-doses per line both ways.

Parameters (schema_parts/lookups.py PARAMS, read with schema.param): specific_min_cpm (a count, not a cut: L2),
n_similar, sig_null, sig_clip, sig_show, sig_p (count of rows with p <= sig_p), sig_lines_top, pair_min_n,
module0_shown, top_default.

Output: on a terminal without --wide, columns that do not fit the terminal width are left out and named under their
table (`2 of 9 columns left out for width: conc, lfc_W0; --wide shows them`) and a text cell longer than CELL_MAX
characters ends with `... (k of N characters)`; --wide, and any output that is not a terminal, prints every column
and every character. --json prints the sections as JSON (surfaces.to_json: NaN null, infinities 'inf' / '-inf').
Characters the console encoding cannot show are replaced by '?' and counted on the last line.
"""
from __future__ import annotations

import difflib
import errno
import json
import math
import os
import re
import shutil
import sys
from dataclasses import replace

import numpy as np
import pandas as pd

from . import common, keys, schema
from . import surfaces as S

CONTRACT = "2.0.0"
CONSUMER = "tahoemap.query"

# Parameters (schema_parts/lookups.py PARAMS; read through schema.param)
TOP_DEFAULT = 15            # rows of every list unless --top is given
N_SIMILAR = 10              # similar: rows of P6 unless --top is given
SIG_NULL = 1000             # signature: random set pairs of the null
SIG_CLIP = 10.0             # signature: each z clipped at +-this before the means
SIG_SHOW = 25               # signature: rows of each list unless --top is given
SIG_P = 0.01                # signature: the rows with p <= this are counted
SIG_LINES_TOP = 5           # signature --lines: drug-doses per line and direction
READ_BLOCK_BYTES = 32 * 2 ** 20   # signature: bytes of rows one memory map of a blocked read touches
PAIR_MIN_N = 5              # pair: a Pearson r needs this many drug-doses with both values
SPECIFIC_MIN_CPM = 10.0     # line: tokens with pooled_cpm below this are counted under L2 (not a cut)
MODULE0_SHOWN = 60          # module 0: members shown unless --top is given
UNKNOWN_SHOWN = 20          # a name that gives no line: lines listed unless --top is given
CELL_MAX = 40               # terminal without --wide: characters of a text cell before the cut

USAGE = {"gene": "gene NAME [NAME ...]", "drug": "drug NAME [CONC]", "line": "line NAME", "pair": "pair A B",
         "module": "module ID", "similar": "similar NAME [CONC]",
         "signature": "signature --up A,B[,...] [--down C,D,...] [--lines] (or --up @FILE)"}
FORM = {"gene": "col", "drug": "drug", "dd": "dd", "line": "line"}

NODES = "graph/nodes.parquet"
MODULES = "graph/modules.parquet"
POOLED = "graph/module_pooled_z.npy"
POOLED_U = "graph/module_pooled_z_unscaled.npy"
SPREAD = "graph/module_line_spread.npy"
MLZ = "graph/module_line_z.npy"
MLZ_U = "graph/module_line_z_unscaled.npy"
RELATIONS = "relations/gene_relations.parquet"
FDR_CURVE = "relations/fdr_curve.csv"
GENE_UNIT = "embed/gene_unit.npy"
EMBED_DD = "embed/drugdoses.parquet"
GENE_DD = "tables/gene_dd.parquet"
DLR = "tables/drug_line_response.parquet"
TGENES = "tables/genes.parquet"
DDL_LFC = "tensor/DDL_lfc.npy"
DDL_LFC_W0 = "tensor/DDL_lfc_W0.npy"
DDL_Z = "tensor/DDL_z.npy"
DDL_Z_U = "tensor/DDL_z_unscaled.npy"
DD_Z = "atlas/effects/DD_z.npy"
DD_Z_U = "atlas/effects/DD_z_unscaled.npy"
DD_CALL = "atlas/effects/DD_call.npy"
DD_CALL_U = "atlas/effects/DD_call_unscaled.npy"
DD_LFC = "atlas/effects/DD_lfc.npy"
DD_LFC_W0 = "atlas/effects/DD_lfc_W0.npy"
GENE_PAIRS = "xref/crossref/gene_pairs.parquet"
XREF_DRUGS = "xref/crossref/drugs.parquet"

_G8_COLS = ("rank", "rank_tie_group", "cos", "abs_cos", "z_gene", "z_ba", "rank_ba", "mutual_rank", "specificity",
            "cos_half1", "cos_half2", "min_abs_half_cos", "max_abs_half_cos", "same_sign_halves", "fdr",
            "half_rule_code", "lines_shared", "lines_jaccard", "lineage_p", "of_n", "flag_ids")
_MODULE_COLS = ("n_genes", "n_nodes", "n_plus", "n_minus", "mean_cos_within_plus", "mean_cos_within_minus",
                "mean_cos_between_arms", "arms_opposite", "n_dd_with_value", "top_dd_up", "top_dd_up_z",
                "top_dd_up_n_tied_beyond", "top_dd_down", "top_dd_down_z", "top_dd_down_n_tied_beyond", "flag_ids")

NAN_COUNTS = {}             # NaN results of this module's computations (R12), printed on the last line
TOP_GIVEN = False           # set by run(): the user gave --top (lists whose own default is not TOP_DEFAULT)


# Names of the e1e107c module that retired legacy test blocks still name (tests/checks.py, tests/test_surfaces.py,
# tests/test_windows.py; tests/retire/lookups.txt): test_contract.imports_resolve resolves attribute uses through
# this dict (request lookups--5 asks the contract to count them RETIRED instead, as it does for from-imports).
DEPRECATED = {"Out": "harness", "_sig_matrix": "harness", "signature_null": "harness", "_similar_rows": "harness",
              "_top_genes_table": "harness", "_dmso": "harness", "_where": "harness"}


def _removed(name):
    def fn(*_a, **_k):
        raise RuntimeError(f"tahoemap.query.{name} was removed with the e1e107c look-ups (tests/retire/lookups.txt)")
    fn.__name__ = name
    return fn


def __getattr__(name):
    if name in DEPRECATED:
        return _removed(name)
    raise AttributeError(f"module 'tahoemap.query' has no attribute {name!r}")


class Stop(Exception):
    """Ends a look-up with an exit code and a text (no match, several matches, a missing input)."""

    def __init__(self, code, text):
        super().__init__(text)
        self.code = int(code)
        self.text = str(text)


# ----------------------------------------------------------------------------- parameters and options
def param(name):
    """A look-up parameter's value (schema.param; the record is in schema_parts/lookups.py)."""
    return schema.param(name)


def parse_top(v):
    """The --top value: a whole number of rows per list, or 'all' (also 0) for every row (0). For cli.py's argument
    parser (type=query.parse_top)."""
    if v is None:
        return None
    t = str(v).strip().lower()
    if t in ("all", "0"):
        return 0
    try:
        n = int(t)
    except ValueError:
        raise ValueError(f"--top takes a whole number of rows or 'all', not {v!r}") from None
    if n < 0:
        raise ValueError(f"--top takes a whole number of rows (>= 0) or 'all', not {v!r}")
    return n


def _top(opts, default):
    """(n, given): the rows of a list: --top N, None for --top all, else `default`."""
    t = parse_top(getattr(opts, "top", None))
    if t is None:
        return default, False
    return (None if t == 0 else int(t)), True


def _sizes(n):
    """Every list size of the dossier builders set to n (CORE-128)."""
    return {k: n for k in S.N_DOSSIER}


def _nan(name, count):
    if count:
        NAN_COUNTS[name] = NAN_COUNTS.get(name, 0) + int(count)


# ----------------------------------------------------------------------------- names (R7)
def _frame(out, kind):
    try:
        f = S._frame(out, kind)
    except S.InputAbsent as e:
        raise Stop(1, f"{kind}: {e.args[0] if e.args else 'the key tables'} is not in {out}: the effects stage has "
                      "not run") from None
    if f.columns.duplicated().any():
        # surfaces._lines renames the legacy Cell_ID_DepMap column of tables/lines.parquet to depmap_id beside the
        # converted depmap_id, so the line frame holds one name several times and surfaces.resolve fails on it
        # (request lookups--3): the first of each name is kept in the frame of this OUT state
        f = f.loc[:, ~f.columns.duplicated()].copy()
        S._ctx(out)._cache[{"gene": "genes", "drug": "drugs", "dd": "dds", "line": "lines"}[kind]] = f
    return f


def _label_rows(out, kind, ks):
    """A frame of the entities' keys with their labels and reads_total (the candidate list of R7)."""
    f = _frame(out, kind)
    kc = S.KEY_NAME[kind]
    df = pd.DataFrame({kc: np.asarray(ks, dtype=np.int64)})
    if kind == "gene":
        sub = f.set_index("col")
        for c in ("token_id", "label", "symbol"):
            if c in sub.columns:
                df[c] = [sub[c].get(int(k), "") for k in df[kc]]
    else:
        df = S._add_labels(df, kind, kc, out)
    if "reads_total" in f.columns:
        rt = f.set_index(kc)["reads_total"]
        df["reads_total"] = [rt.get(int(k), np.nan) for k in df[kc]]
    return df


def _candidates_text(out, kind, name, ks, n):
    """Every match of a name (key order), the first n shown with k of N (R7, LOOKUPS-EXPLORER-18)."""
    df = _label_rows(out, kind, ks)
    shown, k, total = S.cap(np.arange(len(df)), n)
    sec = S.Section(title=f"Matches of {kind} '{name}', by {S.KEY_NAME[kind]}", rows=df.iloc[shown].reset_index(
        drop=True), k=k, n_total=total, path=common.STAGE_DIRS["effects"] + "/keys", sid="R7")
    sec.note = f"Give the key: {FORM[kind]}:{int(ks[0])}" + ("" if k == total else "; --top all lists every match")
    return f"{len(ks)} matches for {kind} '{name}'\n\n" + S.to_markdown([sec])


def _close_labels(out, kind, name, n=8):
    """Labels close to a name as text (difflib; navigation only, R7)."""
    f = _frame(out, kind)
    cols = {"gene": ("symbol", "label"), "drug": ("drug",), "dd": ("drug",), "line": ("cell_name", "cell_line_id")}
    labs = []
    for c in cols[kind]:
        if c in f.columns:
            labs += [str(x) for x in f[c].dropna().astype(str) if str(x)]
    labs = sorted(set(labs))
    return difflib.get_close_matches(str(name), labs, n=n, cutoff=0.6)


ALL_ROWS_NOTE = "--top all lists every row (computed on display: no file holds these rows)"


def _computed(sec):
    """A list computed on display (R3): no file holds its N rows, so its k-of-N line names none (path None) and,
    when rows are left out, its note ends with how to list every row."""
    sec.path = None
    if sec.k < sec.n_total:
        sec.note = (sec.note + "; " if sec.note else "") + ALL_ROWS_NOTE
    return sec


def _no_match(out, kind, name, n):
    text = f"no {kind} matches '{name}'"
    close = _close_labels(out, kind, name)
    if close:
        text += f"\nClose labels: {', '.join(close)}"
    if kind == "line":                 # the lines by key, first n (LOOKUPS-EXPLORER-19)
        f = _frame(out, "line")
        ks = f["line"].astype(np.int64).tolist()
        nn = n if TOP_GIVEN else int(param("unknown_shown"))
        df = _label_rows(out, "line", ks)
        shown, k, total = S.cap(np.arange(len(df)), nn)
        sec = S.Section(title="Lines, by line", rows=df.iloc[shown].reset_index(drop=True), k=k, n_total=total,
                        path="atlas/effects/keys/lines.parquet", sid="R7",
                        note="" if k == total else "--top all lists every line")
        text += "\n\n" + S.to_markdown([sec]).rstrip("\n")
    return text


def resolve_one(out, kind, name, n):
    """The one key a name gives; Stop(1) with the close labels when it gives none, Stop(2) with every match when it
    gives several."""
    _frame(out, kind)
    try:
        ks = S.resolve(out, kind, name)
    except S.InputAbsent as e:
        raise Stop(1, f"{kind}: {e.args[0] if e.args else 'an input'} is not in {out}: the effects stage has not "
                      "run") from None
    nm = " ".join(str(x) for x in name) if isinstance(name, (list, tuple)) else str(name)
    if not ks:
        raise Stop(1, _no_match(out, kind, nm, n))
    if len(ks) > 1:
        raise Stop(2, _candidates_text(out, kind, nm, ks, n))
    return int(ks[0])


def _head(out, kind, key, title=None):
    label = str(S.labels_for(out, kind, [key]).iloc[0])
    lines = [title or f"# {kind} {label} ({S.KEY_NAME[kind]} {key})", S.ENTITY_ID[kind].format(key)]
    return lines, {"kind": kind, "key": int(key), "entity_id": S.ENTITY_ID[kind].format(key), "label": label}


def _vehicle_line(out):
    vr = S._vehicle_record(out)
    return [f"Vehicle: {vr.get('rule')} {vr.get('value')}"] if vr.get("rule") else []


# ----------------------------------------------------------------------------- small readers
def _labels(df, entity, keycol, out, prefix=""):
    """surfaces._add_labels; the rows unchanged when the entity's key table is absent (an output without it)."""
    try:
        return S._add_labels(df, entity, keycol, out, prefix=prefix)
    except S.InputAbsent:
        return df


def _exists(out, rel):
    return S._exists(out, rel)


def _info(out, stage):
    return S._info(out, stage)


def _line_cut_note(out):
    """The per-line cut as recorded by tables (LOOKUPS-EXPLORER-14)."""
    rel = "tables/info.json"
    info = S.read_json_strict(S._abs(out, rel)) if _exists(out, rel) else {}
    v = info.get("line_z_threshold")
    if v is None:
        return "Per-line cut: not recorded (tables/info.json)"
    return f"Per-line cut: abs(z) >= {common.fmt_num(v, 6)} (tables/info.json line_z_threshold)"


def _fit_set(out):
    """Bool per dd: embed/drugdoses.parquet in_fit (None when embed has not run)."""
    if not _exists(out, EMBED_DD):
        return None
    t = S._table(out, EMBED_DD, need=("dd", "in_fit"))
    D = int(t["dd"].max()) + 1 if len(t) else 0
    fit = np.zeros(D, dtype=bool)
    fit[t["dd"].astype(np.int64).to_numpy()] = t["in_fit"].fillna(False).astype(bool).to_numpy()
    return fit


def _definitions(out, sections):
    """`Definitions:` lines: the FileSpec definition of each stored column shown in a numeric section (by the
    section's source file; LOOKUPS-EXPLORER-44), once per (column, file)."""
    seen, res = set(), []
    for s in sections:
        if s.absent or s.sid == "C" or not s.path or not isinstance(s.rows, pd.DataFrame):
            continue
        try:
            spec = schema.spec_for(s.path)
        except Exception:  # noqa: BLE001 - a path without a FileSpec gives no definitions
            spec = None
        if spec is None:
            continue
        cols = {c.name: c for c in spec.columns}
        if spec.kind == "npy" and len(spec.columns) == 1:      # an array: its one Col, under the array's name
            stem = os.path.basename(s.path)[:-len(".npy")]
            cols = {stem: replace(spec.columns[0], name=stem)}
        for c in s.rows.columns:
            if c in cols and (c, s.path) not in seen and cols[c].definition and cols[c].role != "label" and \
                    not str(cols[c].definition).startswith("legacy:"):
                seen.add((c, s.path))
                res.append(f"Definitions: {c} ({s.path}): {cols[c].definition}")
    return res


# ----------------------------------------------------------------------------- gene (5.2)
def cmd_gene(out, names, opts, n):
    if not names:
        raise Stop(2, f"usage: {USAGE['gene']}")
    reports = []
    for nm in names:
        col = resolve_one(out, "gene", nm, n)
        head, rec = _head(out, "gene", col)
        secs = [s for s in S.gene_sections(out, col, _sizes(n))
                if s.sid != "G6" or getattr(opts, "single_lines", False)]
        for s in secs:
            if s.sid in ("G3", "G4", "G5"):          # n_lines_up / _down and n_dd_up / _down count at this cut
                s.note = (s.note + "; " if s.note else "") + _line_cut_note(out)
        if not getattr(opts, "single_lines", False):
            secs.insert(_after(secs, "G5"), S._absent(
                "Single (drug-dose, line) cells", "G6", "shown with --single-lines",
                note="All per-line values: tensor/DDL_z.npy; the stored cells: tables/drug_line_top.parquet"))
        reports.append((head, rec, secs))
    return reports


def _after(secs, sid):
    idx = [i for i, s in enumerate(secs) if s.sid == sid]
    return (idx[-1] + 1) if idx else len(secs)


# ----------------------------------------------------------------------------- drug (5.2)
def _response_strength(out, dd, n):
    """Lines by response_strength both ways (LOOKUPS-EXPLORER-48): drug_line_response rows of dd with the twins."""
    if not _exists(out, DLR):
        return [S._absent("Lines, by response_strength", "P4", "tables not run")]
    cols = S.with_twins(("response_strength", "response_r", "n_genes", "sel_z"), DLR, out)
    t = S._table(out, DLR, need=("dd", "line", "response_strength"), want=cols, key="dd", key_vals=[dd])
    t = _labels(t.drop(columns=["dd"]), "line", "line", out)
    t.insert(0, "dd", int(dd))
    try:
        spec = {c.name: c.definition for c in schema.spec_for(DLR).columns}
    except Exception:  # noqa: BLE001
        spec = {}
    note = (f"response_strength: {spec.get('response_strength', 'as stored in ' + DLR)} (effects: the line's mean "
            "beta over the used wells; beta 1 = the slope of the median line)")
    res = []
    for desc in (True, False):
        sec = S._ordered_section(f"dd {dd}: Lines, by response_strength {'descending' if desc else 'ascending'}, "
                                 "then line", t, "response_strength", "line", desc, n, DLR, sid="P4",
                                 note=note, level=("dd", "line"), out=out)
        sec.rows = sec.rows.drop(columns=["dd"])
        res.append(sec)
    return res


def _with_dose_extras(out, secs, n):
    res = []
    for s in secs:
        res.append(s)
        m = re.match(r"dd (\d+): ", s.title)
        if s.sid == "P5" and m:
            res += _response_strength(out, int(m.group(1)), n)
    return res


def _salt_forms(out, drug_rank):
    """Cross-reference: the drugs whose salt_words_removed equals this drug's (xref/crossref/drugs.parquet; the
    label rule of the xref package; LOOKUPS-EXPLORER-41)."""
    title = "Cross-reference: drugs with the same salt_words_removed"
    if not _exists(out, XREF_DRUGS):
        return S._absent(title, "X5s", "xref not run", xref=True)
    from . import xref_registry
    t = xref_registry.read(out, XREF_DRUGS, CONSUMER, ["drug_rank", "drug", "salt_words_removed",
                                                      "name_without_bracket_suffix"])
    me = t.loc[t["drug_rank"].astype(np.int64) == int(drug_rank), "salt_words_removed"]
    if not len(me):
        return S._absent(title, "X5s", f"{XREF_DRUGS} has no row of drug_rank {drug_rank}", xref=True)
    rows = t[t["salt_words_removed"].astype(str) == str(me.iloc[0])].sort_values("drug_rank", kind="stable")
    return S.Section(title=title, rows=rows.reset_index(drop=True), k=len(rows), n_total=len(rows), path=XREF_DRUGS,
                     xref=True, sid="X5s")


def _with_salt(out, drug_rank, secs):
    i = _after(secs, "X5")
    return secs[:i] + [_salt_forms(out, drug_rank)] + secs[i:]


def cmd_drug(out, names, opts, n):
    if not names:
        raise Stop(2, f"usage: {USAGE['drug']}")
    nm = " ".join(names)
    form = S._key_form(nm)
    if form is not None and form[0] == "dd":           # a drug-dose key: that one drug-dose
        dd = resolve_one(out, "dd", nm, n)
        head, rec = _head(out, "dd", dd)
        secs = _with_dose_extras(out, S.dd_sections(out, dd, _sizes(n)), n)
        return [(head, rec, _with_salt(out, S._drug_of(out, dd), secs))]
    try:
        dr = resolve_one(out, "drug", nm, n)
    except Stop as e:
        if e.code == 1 and len(names) >= 2:            # 'drug NAME CONC': one drug-dose
            dd = resolve_one(out, "dd", names, n)
            head, rec = _head(out, "dd", dd)
            secs = _with_dose_extras(out, S.dd_sections(out, dd, _sizes(n)), n)
            return [(head, rec, _with_salt(out, S._drug_of(out, dd), secs))]
        raise
    head, rec = _head(out, "drug", dr)
    return [(head, rec, _with_salt(out, dr, _with_dose_extras(out, S.drug_sections(out, dr, _sizes(n)), n)))]


# ----------------------------------------------------------------------------- line (5.2)
def cmd_line(out, names, opts, n):
    if not names:
        raise Stop(2, f"usage: {USAGE['line']}")
    line = resolve_one(out, "line", " ".join(names), n)
    head, rec = _head(out, "line", line)
    return [(head, rec, S.line_sections(out, line, _sizes(n)))]


# ----------------------------------------------------------------------------- similar (5.2)
def cmd_similar(out, names, opts, n):
    if not names:
        raise Stop(2, f"usage: {USAGE['similar']}")
    dds, kind, key = None, None, None
    form = S._key_form(" ".join(names))
    if form is not None and form[0] == "dd":
        dds = [resolve_one(out, "dd", " ".join(names), n)]
        kind, key = "dd", dds[0]
    elif len(names) >= 2:
        try:
            dds = [resolve_one(out, "dd", names, n)]
            kind, key = "dd", dds[0]
        except Stop as e:
            if e.code != 1:
                raise
    if dds is None:
        dr = resolve_one(out, "drug", " ".join(names), n)
        dds = S._dds_of(out, dr)
        kind, key = "drug", dr
    head, rec = _head(out, kind, key)
    sizes = _sizes(n)
    secs = []
    for dd in dds:
        for s in S._run("P6", S._p6, out, dd, sizes, "Drug-doses by cos_pooled, by rank"):
            s.title = f"dd {dd}: {s.title}"
            if not s.absent and "cos_pooled" in s.rows.columns and len(s.rows) and \
                    not np.isfinite(pd.to_numeric(s.rows["cos_pooled"], errors="coerce").to_numpy(np.float64)).any():
                s.note = (s.note + "; " if s.note else "") + ("stored order (no signature given): every cos_pooled "
                                                              "of this drug-dose is NaN")
            secs.append(s)
    return [(head, rec, secs)]


# ----------------------------------------------------------------------------- pair (5.2)
def _pearson(x, y, min_n):
    """(r, n) over the positions where both are finite; r NaN when n < min_n or a side has no spread."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    ok = np.isfinite(x) & np.isfinite(y)
    k = int(ok.sum())
    if k < min_n:
        return float("nan"), k
    a, b = x[ok] - x[ok].mean(), y[ok] - y[ok].mean()
    den = math.sqrt(float(np.dot(a, a)) * float(np.dot(b, b)))
    return (float(np.dot(a, b) / den) if den > 0 else float("nan")), k


def _pair_rows(out, a, b):
    """The relations rows (col_a, col_b) = (a, b) and (b, a) as stored (columns of _G8_COLS the file holds)."""
    t = S._table(out, RELATIONS, need=("col_a", "col_b", "rank", "cos"), want=_G8_COLS, key="col_a",
                 key_vals=sorted({a, b}))
    m = ((t["col_a"] == a) & (t["col_b"] == b)) | ((t["col_a"] == b) & (t["col_b"] == a))
    t = t[m].copy()
    t["_o"] = (t["col_a"] != a).astype(np.int64)
    return t.sort_values("_o", kind="stable").drop(columns=["_o"]).reset_index(drop=True)


def _computed_pair(out, a, b):
    """For an unstored (a, b), relations' own functions on the stored unit rows (LOOKUPS-EXPLORER-59): cos =
    relations.pair_cos of embed/gene_unit.npy rows a and b; the half cosines, fdr (relations/fdr_curve.csv at
    min_abs_half_cos when the half signs agree, 1 when they differ), same_sign_halves and half_rule_code by
    relations._half_values on gene_unit_half1 / _half2; rank_among_a = 1 + the tokens with a finite unit row whose
    abs cos with a is larger (n_tied: those with an equal abs cos); of_n = those tokens."""
    from . import relations
    S.check_inputs(out, GENE_UNIT, ())
    U = S.array_rows(out, GENE_UNIT)
    cos = relations.pair_cos(U[a], U[b])
    fin = np.all(np.isfinite(U), axis=1)
    fin[a] = False
    with np.errstate(invalid="ignore"):
        allc = np.abs((np.asarray(U[fin], np.float64) @ np.asarray(U[a], np.float64)).astype(np.float32))
    ac = np.float32(abs(cos))
    fincos = math.isfinite(cos)
    rec = {"col_a": [a], "col_b": [b], "cos": [np.float32(cos)], "abs_cos": [ac],
           "rank_among_a": [int(np.sum(allc > ac)) + 1 if fincos else -1],
           "n_tied": [int(np.sum(allc == ac)) - (1 if fincos and fin[b] else 0) if fincos else 0],
           "of_n": [int(fin.sum())]}
    halves = ("embed/gene_unit_half1.npy", "embed/gene_unit_half2.npy")
    if all(_exists(out, h) for h in halves) and _exists(out, FDR_CURVE):
        U1, U2 = (S.array_rows(out, h) for h in halves)
        hv = relations._half_values(U1, U2, np.array([a], np.int64), np.array([b], np.int64),
                                    np.array([cos], np.float32), pd.read_csv(S._abs(out, FDR_CURVE)))
        for c in ("cos_half1", "cos_half2", "min_abs_half_cos", "max_abs_half_cos", "same_sign_halves", "fdr",
                  "half_rule_code"):
            rec[c] = [np.asarray(hv[c])[0]]
    return pd.DataFrame(rec)


def _agreement(out, a, b, n):
    """Per-line and pooled Pearson r of the two tokens' lfc (LOOKUPS-EXPLORER-63)."""
    pmin = int(param("pair_min_n"))
    fit = _fit_set(out)
    secs = []
    if not _exists(out, DDL_LFC):
        secs.append(S._absent("Per-line agreement", "PL", "tensor not run"))
    else:
        X = S.array_rows(out, DDL_LFC, rows=[a, b]).astype(np.float64)        # 2 x D x L
        XW = S.array_rows(out, DDL_LFC_W0, rows=[a, b]).astype(np.float64) if _exists(out, DDL_LFC_W0) else None
        L = X.shape[2]
        rows = {"line": np.arange(L, dtype=np.int64)}
        for nm, arr in (("", X), ("_W0", XW)):
            if arr is None:
                continue
            r_all, n_all, r_fit, n_fit = [], [], [], []
            for l in range(L):
                r, k = _pearson(arr[0, :, l], arr[1, :, l], pmin)
                r_all.append(r)
                n_all.append(k)
                if fit is not None:
                    f = fit[:arr.shape[1]] if len(fit) >= arr.shape[1] else np.r_[fit, np.zeros(arr.shape[1] - len(fit),
                                                                                                  bool)]
                    r2, k2 = _pearson(arr[0, f, l], arr[1, f, l], pmin)
                else:
                    r2, k2 = float("nan"), 0
                r_fit.append(r2)
                n_fit.append(k2)
            rows[f"r{nm}"] = np.asarray(r_all)
            rows[f"n{nm}"] = np.asarray(n_all, dtype=np.int64)
            rows[f"r_fit{nm}"] = np.asarray(r_fit)
            rows[f"n_fit{nm}"] = np.asarray(n_fit, dtype=np.int64)
        df = pd.DataFrame(rows)
        order = ["line"] + [c for c in ("r", "r_W0", "n", "n_W0", "r_fit", "r_fit_W0", "n_fit", "n_fit_W0")
                            if c in df.columns]
        df = _labels(df[order], "line", "line", out)
        _nan("pair per-line r", int(np.isnan(df["r"]).sum()))
        sec = S._ordered_section("Lines, by per-line Pearson r of DDL_lfc[a] and DDL_lfc[b] descending, then line",
                                 df, "r", "line", True, n, None, sid="PL",
                                 note=f"r over the drug-doses with both values (n >= pair_min_n = {pmin}, else "
                                      "NaN); r_fit over embed's fit set (embed/drugdoses.parquet in_fit); _W0: the "
                                      "same on tensor/DDL_lfc_W0")
        secs.append(_computed(sec))
    if _exists(out, DD_LFC):
        rec = {"tokens": [f"col {a}, col {b}"]}
        for nm, rel in (("", DD_LFC), ("_W0", DD_LFC_W0)):
            if not _exists(out, rel):
                continue
            Z = S.array_rows(out, rel, cols=[a, b]).astype(np.float64)       # D x 2
            r, k = _pearson(Z[:, 0], Z[:, 1], pmin)
            rec[f"r{nm}"], rec[f"n{nm}"] = [r], [k]
            if fit is not None:
                f = fit[:Z.shape[0]]
                r2, k2 = _pearson(Z[:len(f)][f, 0], Z[:len(f)][f, 1], pmin)
                rec[f"r_fit{nm}"], rec[f"n_fit{nm}"] = [r2], [k2]
        df = pd.DataFrame(rec)
        order = ["tokens"] + [c for c in ("r", "r_W0", "n", "n_W0", "r_fit", "r_fit_W0", "n_fit", "n_fit_W0")
                              if c in df.columns]
        secs.append(S._one_row("Pooled agreement: Pearson r of DD_lfc[:, a] and DD_lfc[:, b]", df[order],
                               sid="PP", path=DD_LFC, note="r over every drug-dose with both values; r_fit over "
                                                           "embed's fit set; _W0: atlas/effects/DD_lfc_W0.npy"))
    return secs


def _shared_calls(out, a, b, n):
    """Drug-doses where both tokens have a nonzero stored call, by dd, with each token's gene_dd flag ids
    (LOOKUPS-EXPLORER-60: the flags as stored, not recomputed)."""
    if not _exists(out, GENE_DD):
        return S._absent("Drug-doses where both tokens have call != 0", "PC", "tables not run")
    cols = ("z", "z_unscaled", "call", "call_unscaled", "flag_ids")
    t = S._table(out, GENE_DD, need=("col", "dd", "z", "call"), want=cols, key="col", key_vals=sorted({a, b}))
    ta = t[t["col"] == a].drop(columns=["col"]).set_index("dd")
    tb = t[t["col"] == b].drop(columns=["col"]).set_index("dd")
    both = ta.join(tb, lsuffix="_a", rsuffix="_b", how="inner")
    both = both[(both["call_a"].fillna(0) != 0) & (both["call_b"].fillna(0) != 0)].sort_index(kind="stable")
    both = both.reset_index()
    ids = []
    for fa, fb in zip(both.get("flag_ids_a", pd.Series([""] * len(both))).fillna("").astype(str),
                      both.get("flag_ids_b", pd.Series([""] * len(both))).fillna("").astype(str)):
        ids.append({f"a:{x}" for x in fa.split(";") if x} | {f"b:{x}" for x in fb.split(";") if x})
    both = both.drop(columns=[c for c in ("flag_ids_a", "flag_ids_b") if c in both.columns])
    both = _labels(both, "dd", "dd", out)
    shown, k, total = S.cap(np.arange(len(both)), n)
    rows = both.iloc[shown].reset_index(drop=True)
    sec = S.Section(title="Drug-doses where both tokens have call != 0 (stored call), by dd", rows=rows, k=k,
                    n_total=total, path=GENE_DD, sid="PC",
                    note="Flags: the gene_dd flag_ids of token a ('a:' before the id) and of token b ('b:')")
    shown_ids = [ids[i] for i in shown]
    rows = rows.copy()
    rows["Flags"] = ["; ".join(sorted(s)) for s in shown_ids]
    sec.rows = rows
    sec.flag_ids = frozenset(x.split(":", 1)[1] for s in shown_ids for x in s)
    return sec


def _pair_xref(out, a, b):
    title = "Cross-reference: the pair in xref/crossref/gene_pairs.parquet"
    if not _exists(out, GENE_PAIRS):
        return S._absent(title, "X2", "xref not run", xref=True)
    try:
        from .surface_parts import xref as XP
        want = ["col_lo", "col_hi"] + list(XP.X2_COLS)
    except ImportError:
        want = None
    from . import xref_registry
    t = xref_registry.read(out, GENE_PAIRS, CONSUMER, want)
    lo, hi = min(a, b), max(a, b)
    rows = t[(t["col_lo"].astype(np.int64) == lo) & (t["col_hi"].astype(np.int64) == hi)].reset_index(drop=True)
    return S.Section(title=title, rows=rows, k=len(rows), n_total=len(rows), path=GENE_PAIRS, xref=True, sid="X2")


def _pair_comparisons(out, a, b):
    import importlib
    title = "Comparisons: rows of the pair (comparisons_view.pair_rows)"
    try:                     # imported here (R18)
        CV = importlib.import_module(f"{__package__}.comparisons_view")
    except ImportError:
        return S._absent(title, "C", "comparisons not available")
    if CV.load(out) is None:
        return S._absent(title, "C", "comparisons not run")
    df = CV.pair_rows(out, a, b)
    rows = df.reset_index(drop=True) if isinstance(df, pd.DataFrame) else pd.DataFrame()
    sec = S.Section(title=title, rows=rows, k=len(rows), n_total=len(rows), path="comparisons", sid="CP")
    if "flag_ids" in rows.columns:
        ids = S._stored_ids(rows)
        S._set_flags(sec, rows, ids)
    return sec


def cmd_pair(out, names, opts, n):
    if len(names) != 2:
        raise Stop(2, f"usage: {USAGE['pair']}")
    a = resolve_one(out, "gene", names[0], n)
    b = resolve_one(out, "gene", names[1], n)
    la, lb = (str(x) for x in S.labels_for(out, "gene", [a, b]))
    head = [f"# pair {la} {lb} (col {a}, col {b})", f"pair:col:{a}:col:{b}"]
    rec = {"kind": "pair", "key": [a, b], "entity_id": f"pair:col:{a}:col:{b}", "label": [la, lb]}
    secs = []
    if a == b:
        raise Stop(2, f"pair: both names give col {a}")
    if _exists(out, RELATIONS):
        t = _pair_rows(out, a, b)
        t = _labels(_labels(t, "gene", "col_b", out, prefix="b_"), "gene", "col_a", out, prefix="a_")
        sec = S.Section(title="Relations rows of (a, b) and (b, a) as stored", rows=t, k=len(t), n_total=len(t),
                        path=RELATIONS, sid="G8")
        S._pair_flag_column(sec, out, "col_a", "col_b", ("col", "gene_b"))
        secs.append(sec)
        stored = set(zip(t["col_a"].astype(np.int64), t["col_b"].astype(np.int64)))
        for x, y in ((a, b), (b, a)):
            if (x, y) not in stored:
                c = _labels(_computed_pair(out, x, y), "gene", "col_b", out, prefix="b_")
                secs.append(S._one_row(f"Computed: (col {x}, col {y}), not stored by relations", c, sid="G8c",
                                       path=GENE_UNIT,
                                       note="cos = relations.pair_cos of the embed/gene_unit.npy rows; rank_among_a "
                                            "= 1 + the tokens with a finite unit row whose abs cos with a is larger "
                                            "(n_tied: equal abs cos); the half columns, fdr and half_rule_code by "
                                            "relations' function on embed/gene_unit_half1.npy and _half2.npy"))
    else:
        secs.append(S._absent("Relations rows of (a, b) and (b, a)", "G8", "relations not run"))
        if _exists(out, GENE_UNIT):
            c = _labels(_computed_pair(out, a, b), "gene", "col_b", out, prefix="b_")
            secs.append(S._one_row(f"Computed: (col {a}, col {b}), relations not run", c, sid="G8c", path=GENE_UNIT,
                                   note="cos = relations.pair_cos of the embed/gene_unit.npy rows; rank_among_a = 1 "
                                        "+ the tokens with a finite unit row whose abs cos with a is larger"))
    secs += _agreement(out, a, b, n)
    secs.append(_shared_calls(out, a, b, n))
    secs.append(_pair_xref(out, a, b))
    secs.append(_pair_comparisons(out, a, b))
    return [(head, rec, secs)]


# ----------------------------------------------------------------------------- module (5.2)
def _module_id(text):
    m = re.fullmatch(r"\s*(?:module\s*:\s*|M)?(\d+)\s*", str(text), flags=re.I)
    return int(m.group(1)) if m else None


def cmd_module(out, names, opts, n):
    if len(names) != 1 or _module_id(names[0]) is None:
        raise Stop(2, f"usage: {USAGE['module']} (ID: a module number, M<id> or module:<id>)")
    m = _module_id(names[0])
    head = [f"# module M{m} (module {m})", f"module:module:{m}"]
    rec = {"kind": "module", "key": m, "entity_id": f"module:module:{m}", "label": f"M{m}"}
    for rel in (NODES, MODULES):
        if not _exists(out, rel):
            raise Stop(1, f"module: {rel} is not in {out}: the graph stage has not run")
    mt = S._table(out, MODULES, need=("module",), want=_MODULE_COLS)
    nodes = S._table(out, NODES, need=("col", "module"), want=("arm_code", "side_code", "axis_proj", "member_order"))
    mem = nodes[nodes["module"].astype(np.int64) == m].reset_index(drop=True)
    ids = set(mt["module"].astype(np.int64).tolist())
    if m not in ids and not len(mem):
        raise Stop(1, f"no module {m}: graph/modules.parquet holds modules {min(ids) if ids else '-'} .. "
                      f"{max(ids) if ids else '-'} ({len(ids)} rows)")
    secs = []
    row = mt[mt["module"].astype(np.int64) == m]
    if len(row):
        secs.append(S._one_row(f"Module M{m}", row, sid="G9", note=f"Row of {MODULES}", path=MODULES,
                               level=("module",), out=out))
    else:
        mm = S._recorded(_info(out, "graph"), "MIN_MODULE", "parameters")
        secs.append(S._absent(f"Module M{m}", "G9", f"module {m} has no row in {MODULES} (module 0: no community of "
                                                   f"at least {mm} tokens)"))
    top_given = parse_top(getattr(opts, "top", None)) is not None
    arms = sorted(set(mem["arm_code"].astype(np.int64).tolist()), reverse=True) if "arm_code" in mem.columns else [0]
    for arm in arms:
        part = mem[mem["arm_code"].astype(np.int64) == arm].reset_index(drop=True) if "arm_code" in mem.columns \
            else mem
        mo = part["member_order"].to_numpy() if "member_order" in part.columns else np.zeros(len(part))
        order = np.lexsort((part["col"].to_numpy(), mo))
        nn = n if (m != 0 or top_given) else MODULE0_SHOWN
        shown, k, total = S.cap(order, nn)
        cols = ["col"] + [c for c in ("arm_code", "side_code", "axis_proj", "member_order") if c in part.columns]
        rows = S._add_labels(part.iloc[shown][cols].reset_index(drop=True), "gene", "col", out)
        secs.append(S.Section(title=f"Members of M{m} with arm_code = {arm}, by member_order, then col", rows=rows,
                              k=k, n_total=total, path=NODES, sid="G9m",
                              note=f"N = the tokens of {NODES} with module = {m} and arm_code = {arm}"))
    r = mt["module"].astype(np.int64).tolist().index(m) if m in ids else None
    if r is not None and _exists(out, POOLED):
        vec = S.array_rows(out, POOLED, rows=r).astype(np.float64)
        un = S.array_rows(out, POOLED_U, rows=r) if _exists(out, POOLED_U) else None
        secs += S._pooled_z_sections(out, vec, un, np.arange(len(vec)), "dd", n, f"Module pooled z of M{m}", POOLED,
                                     entity="dd")
        for s in secs[-2:]:
            s.sid = "G10"
    if r is not None:
        secs += _module_lines(out, m, r, n)
    secs += _module_x4(out, mem, n)
    return [(head, rec, secs)]


def _module_lines(out, m, r, n):
    """Lines by module_line_spread (stored) and by the mean abs module_line_z over every drug-dose and over embed's fit
    set (LOOKUPS-EXPLORER-66), with the _unscaled twin."""
    secs = []
    if _exists(out, SPREAD):
        v = S.array_rows(out, SPREAD, rows=r).astype(np.float64).reshape(-1)
        df = S._add_labels(pd.DataFrame({"line": np.arange(len(v)), "module_line_spread": v}), "line", "line", out)
        secs.append(S._ordered_section(f"Lines, by module_line_spread of M{m} descending, then line", df,
                                       "module_line_spread", "line", True, n, SPREAD, sid="ML",
                                       note="module_line_spread as stored by graph (graph/README.md)"))
    if _exists(out, MLZ):
        fit = _fit_set(out)
        data = {}
        for nm, rel in (("", MLZ), ("_unscaled", MLZ_U)):
            if not _exists(out, rel):
                continue
            Z = np.abs(S.array_rows(out, rel, rows=r).astype(np.float64))      # D x L
            with np.errstate(invalid="ignore", divide="ignore"):
                cnt = np.isfinite(Z).sum(axis=0)
                data[f"mean_abs_z{nm}"] = np.where(cnt > 0, np.nansum(Z, axis=0) / np.maximum(cnt, 1), np.nan)
                data[f"n_dd{nm}"] = cnt.astype(np.int64)
                if fit is not None:
                    F = Z[fit[:Z.shape[0]]] if len(fit) >= Z.shape[0] else Z[:0]
                    cf = np.isfinite(F).sum(axis=0)
                    data[f"mean_abs_z_fit{nm}"] = np.where(cf > 0, np.nansum(F, axis=0) / np.maximum(cf, 1), np.nan)
                    data[f"n_dd_fit{nm}"] = cf.astype(np.int64)
        L = len(next(iter(data.values())))
        order = [c for c in ("mean_abs_z", "mean_abs_z_unscaled", "n_dd", "n_dd_unscaled", "mean_abs_z_fit",
                             "mean_abs_z_fit_unscaled", "n_dd_fit", "n_dd_fit_unscaled") if c in data]
        df = S._add_labels(pd.DataFrame({"line": np.arange(L), **{c: data[c] for c in order}}), "line", "line", out)
        _nan("module mean abs z", int(np.isnan(df["mean_abs_z"]).sum()))
        secs.append(_computed(S._ordered_section(
            f"Lines, by mean abs module_line_z of M{m} over every drug-dose descending, then line", df, "mean_abs_z",
            "line", True, n, None, sid="ML", note=f"mean over the drug-doses with a value of abs({MLZ}[module, dd, "
                                                  "line]); _fit: over embed's fit set (embed/drugdoses.parquet "
                                                  f"in_fit); _unscaled: the same on {MLZ_U}")))
        if "mean_abs_z_fit" in df.columns:
            secs.append(_computed(S._ordered_section(
                f"Lines, by mean abs module_line_z of M{m} over embed's fit set descending, then line", df,
                "mean_abs_z_fit", "line", True, n, None, sid="ML")))
    return secs


def _module_x4(out, mem, n):
    """X4 (validation/modules.csv row of the module) through the validate-genotype part, with the module's first
    member by col as the token (every member gives the same row)."""
    title = "Cross-reference: lists overlapping the module"
    if not len(mem):
        return [S._absent(title, "X4", "the module has no member", xref=True)]
    col = int(mem["col"].astype(np.int64).min())
    secs = S._run("X4", S._xref_absent("X4", title, "validate"), out, col, _sizes(n), title)
    return secs


# ----------------------------------------------------------------------------- signature (5.3)
def _gene_list(v):
    """--up / --down / --lines: 'A,B,C' or '@FILE' (names separated by commas, spaces or new lines; a file read by
    common.read_text_file: UTF-8 or UTF-16 with or without a BOM, CRLF or LF)."""
    v = str(v or "").strip()
    if not v:
        return []
    if v.startswith("@"):
        v = common.read_text_file(os.path.expanduser(v[1:]))
    return [x for x in re.split(r"[,\s;]+", v) if x]


def deciles(cpm, col):
    """Decile (0..9) of each token by pooled_cpm over the tokens with a finite value, ties by col; -1 for a token
    without a finite pooled_cpm (5.3)."""
    cpm = np.asarray(cpm, dtype=np.float64)
    fin = np.isfinite(cpm)
    dec = np.full(len(cpm), -1, dtype=np.int64)
    idx = np.flatnonzero(fin)
    if len(idx):
        o = idx[np.lexsort((np.asarray(col)[idx], cpm[idx]))]
        dec[o] = (np.arange(len(o)) * 10) // len(o)
    return dec


def _finite_mean(X):
    """(mean over the last axis of the finite values of X, in float64, NaN where none; count of the finite values).
    X is a gathered copy: its non-finite values are set to 0 in place (no second copy)."""
    fin = np.isfinite(X)
    cnt = fin.sum(axis=-1)
    np.copyto(X, 0, where=~fin)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = np.where(cnt > 0, X.sum(axis=-1, dtype=np.float64) / np.maximum(cnt, 1), np.nan)
    return mean, cnt


def signature_scores(Zc, up, dn):
    """s per row of Zc (rows x needed columns, clipped float32): mean over the finite up columns minus the mean over
    the finite down columns (an empty side adds 0); (s, n_up_measured, n_down_measured)."""
    D = Zc.shape[0]
    s = np.zeros(D, dtype=np.float64)
    nu = np.zeros(D, dtype=np.int64)
    nd = np.zeros(D, dtype=np.int64)
    for side, sign, cnt in ((up, 1.0, nu), (dn, -1.0, nd)):
        if not len(side):
            continue
        mean, cnt[:] = _finite_mean(Zc[:, np.asarray(side, dtype=np.int64)])
        s = s + sign * mean
    return s, nu, nd


def _smallest_k(R, k):
    """Per row of R, the positions of its k smallest values by value then position: the first k columns of a stable
    argsort of each row, found by a partition (rows where a value equal to the k-th smallest is left out of the
    partition's choice are sorted whole)."""
    n, m = R.shape
    if k <= 0:
        return np.zeros((n, 0), dtype=np.int64)
    if k >= m:
        return np.argsort(R, axis=1, kind="stable")[:, :k]
    part = np.argpartition(R, k - 1, axis=1)[:, :k]
    vals = np.take_along_axis(R, part, axis=1)
    res = np.take_along_axis(part, np.lexsort((part, vals), axis=1), axis=1).astype(np.int64)
    tied = (R <= vals.max(axis=1)[:, None]).sum(axis=1) > k
    if tied.any():
        res[tied] = np.argsort(R[tied], axis=1, kind="stable")[:, :k]
    return res


def null_sets(dec, up, dn, n_null, seed):
    """(I_up, I_dn): n_null x |up| and n_null x |dn| token cols, each member from the decile pool of its query token
    (the query tokens left out of the pools), without replacement inside a set; pools drawn in decile order, members
    of a pool in col order, a set's members the pool positions of the smallest of uniform randoms (no repeat, no
    retry). A pool smaller than its query tokens gives -1 for every draw of it."""
    rng = np.random.default_rng(seed)
    q = list(up) + list(dn)
    qset = set(int(x) for x in q)
    out_cols = np.full((n_null, len(q)), -1, dtype=np.int64)
    for d in sorted(set(int(dec[c]) for c in q)):
        members = [i for i, c in enumerate(q) if int(dec[c]) == d]
        pool = np.array([g for g in np.flatnonzero(dec == d) if int(g) not in qset], dtype=np.int64)
        if len(pool) < len(members):
            continue
        draw = _smallest_k(rng.random((n_null, len(pool))), len(members))
        for j, i in enumerate(members):
            out_cols[:, i] = pool[draw[:, j]]
    return out_cols[:, :len(up)], out_cols[:, len(up):]


def null_scores(Zc, I_up, I_dn):
    """Scores of the null set pairs on the clipped columns Zc (D x needed; I_* index columns of Zc): D x n_null; NaN
    for every set pair with a member -1 (a decile pool smaller than its query tokens), so a null set always has the
    size of the query set. One drug-dose at a time: its members gathered from its row (n_null x |side| values)."""
    D = Zc.shape[0]
    n_null = I_up.shape[0] if I_up.size else I_dn.shape[0]
    sides = [(np.clip(I, 0, None), sign) for I, sign in ((I_up, 1.0), (I_dn, -1.0)) if I.size]
    short = np.zeros(n_null, dtype=bool)
    for I in (I_up, I_dn):
        if I.size:
            short |= (I < 0).any(axis=1)
    res = np.zeros((D, n_null), dtype=np.float64)
    for r in range(D):
        z = Zc[r]
        for I, sign in sides:
            mean, _cnt = _finite_mean(np.take(z, I))
            res[r] += sign * mean
    res[:, short] = np.nan                                     # a set short of its query size (an undersized pool)
    return res


def _array_part(out, rel, rows=None, cols=None):
    """a[rows][:, cols] of an .npy array (rows on axis 0, cols on axis 1; None: all) as one preallocated array of
    its dtype, read in blocks of rows: each block opens and closes its own memory map, so the mapped pages held at
    once stay near READ_BLOCK_BYTES (5.3 memory: one copy of the needed columns; R11)."""
    with S.open_maps(out, [rel]) as m:
        shape, dt = tuple(m[rel].shape), m[rel].dtype
    rows = None if rows is None else np.asarray(rows, dtype=np.int64)
    cols = None if cols is None else np.asarray(cols, dtype=np.int64)
    n = shape[0] if rows is None else len(rows)
    res = np.empty((n,) + (shape[1:] if cols is None else (len(cols),) + shape[2:]), dtype=dt)
    row_bytes = int(np.prod(shape[1:], dtype=np.int64)) * dt.itemsize
    rb = max(1, READ_BLOCK_BYTES // max(1, row_bytes))
    for r0 in range(0, n, rb):
        r1 = min(n, r0 + rb)
        with S.open_maps(out, [rel]) as m:
            a = m[rel]
            if cols is None:
                res[r0:r1] = a[r0:r1] if rows is None else a[rows[r0:r1]]
            else:
                res[r0:r1] = (a[r0:r1] if rows is None else a[rows[r0:r1]])[:, cols]
            del a
    return res


def p_values(s, N):
    """p per drug-dose: (1 + finite nulls >= s) / (1 + finite nulls) for s > 0, with <= for s < 0; NaN otherwise and
    where no null is finite."""
    fin = np.isfinite(N)
    nf = fin.sum(axis=1)
    with np.errstate(invalid="ignore"):
        ge = (np.where(fin, N, -np.inf) >= s[:, None]).sum(axis=1)
        le = (np.where(fin, N, np.inf) <= s[:, None]).sum(axis=1)
    p = np.full(len(s), np.nan)
    pos, neg = s > 0, s < 0
    p[pos] = (1 + ge[pos]) / (1 + nf[pos])
    p[neg] = (1 + le[neg]) / (1 + nf[neg])
    p[nf == 0] = np.nan
    return p, nf


def _resolve_set(out, names, n):
    cols, unknown, several = [], [], []
    for nm in names:
        try:
            ks = S.resolve(out, "gene", nm)
        except S.InputAbsent as e:
            raise Stop(1, f"signature: {e.args[0] if e.args else 'an input'} is not in {out}") from None
        if not ks:
            unknown.append(nm)
        elif len(ks) > 1:
            several.append((nm, ks))
        else:
            cols.append(int(ks[0]))
    if several:
        nm, ks = several[0]
        raise Stop(2, "signature: " + _candidates_text(out, "gene", nm, ks, n))
    return cols, unknown


def cmd_signature(out, names, opts, n):
    up_n = _gene_list(getattr(opts, "up", None)) + [str(x) for x in names]
    dn_n = _gene_list(getattr(opts, "down", None))
    if not up_n and not dn_n:
        raise Stop(2, f"usage: {USAGE['signature']}")
    if not _exists(out, DD_Z):
        raise Stop(2, f"signature: needs {DD_Z} (effects not run)")
    up, unk_u = _resolve_set(out, up_n, n)
    dn, unk_d = _resolve_set(out, dn_n, n)
    up = list(dict.fromkeys(up))
    dup = [c for c in dn if c in up]
    dn = [c for c in dict.fromkeys(dn) if c not in up]
    if not up and not dn:
        raise Stop(1, "signature: none of the names is a token of this run: " + ", ".join(unk_u + unk_d))
    clip = float(param("sig_clip"))
    n_null = int(param("sig_null"))
    show_default = int(param("sig_show"))
    sig_p = float(param("sig_p"))
    top_given = parse_top(getattr(opts, "top", None)) is not None
    nshow = n if top_given else show_default
    g = S._genes(out)
    G = len(g)
    cpm = np.full(G, np.nan)
    if _exists(out, TGENES):
        t = S._table(out, TGENES, need=("col", "pooled_cpm"))
        cpm[t["col"].astype(np.int64).to_numpy()] = t["pooled_cpm"].to_numpy(np.float64)
        cpm_src = f"{TGENES} pooled_cpm"
    elif "pooled_cpm" in g.columns:            # an output whose tables stage did not run: the effects gene table
        cpm[g["col"].astype(np.int64).to_numpy()] = pd.to_numeric(g["pooled_cpm"], errors="coerce").to_numpy()
        cpm_src = "pooled_cpm of the effects gene table (tables not run)"
    else:
        raise Stop(2, f"signature: needs {TGENES} pooled_cpm for the null (tables not run)")
    dec = deciles(cpm, np.arange(G))
    seed = keys.label_free_seed("query.signature", *sorted(up), -1, *sorted(dn))
    I_up, I_dn = null_sets(dec, up, dn, n_null, seed)
    need = np.unique(np.r_[np.asarray(up + dn, np.int64), I_up[I_up >= 0], I_dn[I_dn >= 0]]).astype(np.int64)
    Iu = np.where(I_up >= 0, np.searchsorted(need, I_up), -1)
    Id = np.where(I_dn >= 0, np.searchsorted(need, I_dn), -1)
    qu = np.searchsorted(need, up).tolist()
    qd = np.searchsorted(need, dn).tolist()
    val = {}
    for tag, rel in (("", DD_Z), ("_unscaled", DD_Z_U)):      # the twin after the first copy is gone: same peak
        if tag and not _exists(out, rel):
            continue
        Zc = _array_part(out, rel, cols=need)                 # D x needed float32: the one clipped copy (5.3)
        np.clip(Zc, -clip, clip, out=Zc)
        sc, nu, nd = signature_scores(Zc, qu, qd)
        Nl = null_scores(Zc, Iu, Id)
        del Zc
        p, nf = p_values(sc, Nl)
        del Nl
        val[tag] = {"s": sc, "p": p, "n_null_finite": nf, "n_up_measured": nu, "n_down_measured": nd}
    s = val[""]["s"]
    D = len(s)
    for tag, rel in (("", DD_CALL), ("_unscaled", DD_CALL_U)):
        if _exists(out, rel):
            C = _array_part(out, rel, cols=np.asarray(up + dn, np.int64)) != 0
            val.setdefault(tag, {}).update(n_up_called=C[:, :len(up)].sum(axis=1).astype(np.int64),
                                           n_down_called=C[:, len(up):].sum(axis=1).astype(np.int64))
    _nan("signature s", int(np.isnan(s).sum()))
    cols = {"dd": np.arange(D, dtype=np.int64)}
    for c in ("s", "p", "n_null_finite", "n_up_measured", "n_down_measured", "n_up_called", "n_down_called"):
        for tag in ("", "_unscaled"):                         # each value, its twin in the next column (D1)
            v = val.get(tag, {}).get(c)
            cols[c + tag] = np.full(D, np.nan) if v is None else v
    df = pd.DataFrame(cols)
    df = _labels(df, "dd", "dd", out)
    secs = []
    for sign, title in ((1, "score > 0"), (-1, "score < 0")):
        m = (df["s"] > 0) if sign > 0 else (df["s"] < 0)
        sub = df[m].reset_index(drop=True)
        o = np.lexsort((sub["dd"].to_numpy(), -sign * sub["s"].to_numpy(), sub["p"].to_numpy()))
        shown, k, total = S.cap(o, nshow)
        rows = sub.iloc[shown].reset_index(drop=True)
        n_sig = int((sub["p"] <= sig_p).sum())
        way = "descending" if sign > 0 else "ascending"
        sec = S.Section(title=f"Drug-doses with {title}, by p ascending, then s {way}, then dd", rows=rows, k=k,
                        n_total=total, path=None, sid="SG",
                        note=f"{n_sig} of {total} rows with p <= sig_p = {common.fmt_num(sig_p)}; "
                             f"{int(np.sum(df['s'] == 0))} drug-doses with s = 0 and {int(np.isnan(s).sum())} with "
                             "s NaN are in neither list")
        S._flag_column(sec, out, ("dd",))
        secs.append(_computed(sec))
    if getattr(opts, "lines", False):
        secs += _signature_lines(out, up, dn, clip, getattr(opts, "lines"),
                                 n if top_given else int(param("sig_lines_top")))
    lab = S.labels_for(out, "gene", up + dn)
    query = pd.DataFrame({"side": ["up"] * len(up) + ["down"] * len(dn), "col": up + dn,
                          "decile": [int(dec[c]) for c in up + dn],
                          "pool_size": [int(np.sum(dec == dec[c])) - sum(1 for x in up + dn if dec[x] == dec[c])
                                        for c in up + dn]})
    query = S._add_labels(query, "gene", "col", out)
    del lab
    qsec = S._one_row("Query tokens", query, sid="SQ", path=TGENES,
                      note=(f"Names without a token: {', '.join(unk_u + unk_d)}; " if unk_u or unk_d else "") +
                           (f"in both sides, kept up: {', '.join(f'col {c}' for c in dup)}; " if dup else "") +
                           f"s = mean over the up tokens with a finite z of clip(z, -{common.fmt_num(clip)}, "
                           f"{common.fmt_num(clip)}) minus the same over the down tokens ({DD_Z}); null: {n_null} "
                           f"set pairs drawn by decile of {cpm_src} (seed {seed}); p = (1 + nulls >= s) / (1 + finite "
                           "nulls) for s > 0, with <= for s < 0; smallest p "
                           f"1/{n_null + 1}; a decile pool smaller than its query tokens gives NaN nulls "
                           "(n_null_finite counts the others; p NaN when none); each *_unscaled column: the same with "
                           f"the same null sets on {DD_Z_U} (calls: {DD_CALL_U})"
                           f"{'' if _exists(out, DD_Z_U) else ' (not in this output: NaN)'}")
    head = ["# signature", f"signature: up {len(up)}, down {len(dn)}"]
    rec = {"kind": "signature", "key": {"up": up, "down": dn}, "entity_id": "signature", "label": ""}
    return [(head, rec, [qsec] + secs)]


def _lines_wanted(out, spec):
    """--lines: every line (a bare --lines) or the lines a comma list names."""
    f = _frame(out, "line")
    if spec is True or str(spec).strip().lower() in ("", "all", "true"):
        return f["line"].astype(np.int64).tolist()
    res = []
    for nm in _gene_list(spec):
        res.append(resolve_one(out, "line", nm, TOP_DEFAULT))
    return res


def _signature_lines(out, up, dn, clip, spec, k_line):
    """The score per line on tensor/DDL_z[g, dd, line] (s_line) and on tensor/DDL_z_unscaled (its twin
    s_line_unscaled): per line its first k_line drug-doses both ways by s_line (sig_lines_top unless --top; None:
    every drug-dose). One array of the query rows is held at a time."""
    if not _exists(out, DDL_Z):
        return [S._absent("Per-line score", "SL", "tensor not run")]
    lines = _lines_wanted(out, spec)
    qu = list(range(len(up)))
    qd = list(range(len(up), len(up) + len(dn)))
    per = {}
    for tag, rel in (("", DDL_Z), ("_unscaled", DDL_Z_U)):
        if tag and not _exists(out, rel):
            continue
        X = _array_part(out, rel, rows=np.asarray(up + dn, np.int64))              # q x D x L float32
        np.clip(X, -clip, clip, out=X)
        per[tag] = {l: signature_scores(X[:, :, l].T, qu, qd) for l in lines}     # (s, n_up, n_down) per line
        del X
    res = []
    parts = {1: [], -1: []}
    for l in lines:
        s, nu, nd = per[""][l]
        su, nuu, ndu = per["_unscaled"][l] if "_unscaled" in per else (np.full(len(s), np.nan),) * 3
        df = pd.DataFrame({"line": l, "dd": np.arange(len(s), dtype=np.int64), "s_line": s, "s_line_unscaled": su,
                           "n_up_measured": nu, "n_up_measured_unscaled": nuu, "n_down_measured": nd,
                           "n_down_measured_unscaled": ndu})
        for sign in (1, -1):
            sub = df[(df["s_line"] > 0) if sign > 0 else (df["s_line"] < 0)].reset_index(drop=True)
            o = np.lexsort((sub["dd"].to_numpy(), -sign * sub["s_line"].to_numpy()))
            shown, k, total = S.cap(o, k_line)
            got = sub.iloc[shown].copy()
            got.insert(1, "n_of_line", f"{k} of {total}")
            parts[sign].append(got)
    for sign, title in ((1, "s_line > 0, descending"), (-1, "s_line < 0, ascending")):
        df = pd.concat(parts[sign], ignore_index=True) if parts[sign] else pd.DataFrame(
            columns=["line", "n_of_line", "dd", "s_line", "s_line_unscaled"])
        df = _labels(_labels(df, "dd", "dd", out), "line", "line", out)
        first = "every drug-dose" if k_line is None else f"first {k_line} drug-doses"
        res.append(S.Section(title=f"Per-line score ({title}), {first} per line, by line",
                             rows=df, k=len(df), n_total=len(df), path=None, sid="SL",
                             note=f"s_line: the score on {DDL_Z}[token, dd, line] (each z clipped at "
                                  f"+-{common.fmt_num(clip)}); s_line_unscaled and the *_unscaled counts: the same "
                                  f"on {DDL_Z_U}"
                                  f"{'' if '_unscaled' in per else ' (not in this output: NaN)'}; n_of_line: rows "
                                  f"shown of the line's drug-doses with that sign; {len(lines)} lines"
                                  + ("" if k_line is None else "; --top all lists every drug-dose of each line "
                                     "(computed on display: no file holds these rows)")))
    return res


# ----------------------------------------------------------------------------- output
def _narrow(sec, width):
    """A copy of a section for a terminal of `width` columns: the leading columns that fit (the first column and
    Flags kept), the others named in the note; text cells over CELL_MAX characters cut with '... (k of N
    characters)' (LOOKUPS-EXPLORER-07, -08)."""
    if sec.absent or sec.sid == "C" or not isinstance(sec.rows, pd.DataFrame) or not len(sec.rows.columns):
        return sec
    rows = sec.rows.copy()
    for c in rows.columns:
        if not (pd.api.types.is_numeric_dtype(rows[c]) or pd.api.types.is_bool_dtype(rows[c])):
            rows[c] = [(v[:CELL_MAX] + f"... ({CELL_MAX} of {len(v)} characters)") if isinstance(v, str) and
                       len(v) > CELL_MAX else v for v in rows[c]]
    disp = S._display_frame(rows)
    pre = 5 if sec.xref else 0
    w = {c: max([len(str(c)) + pre] + [len(str(v)) for v in disp[c]]) + 3 for c in disp.columns}
    cols = list(rows.columns)
    keep_set, used = set(), 1
    for i, unit in enumerate(twin_units(cols, sec.path)):     # a value and its twins: kept or left out together
        cw = 0
        for c in unit:
            cw += w.get(c, len(str(c)) + 3)
            if str(c).startswith("log10_q"):
                cw += w.get("q" + str(c)[len("log10_q"):], 0)
        if i == 0 or unit == ["Flags"] or used + cw <= width:
            keep_set.update(unit)
            used += cw
    keep = [c for c in cols if c in keep_set]
    dropped = [c for c in cols if c not in keep_set]
    if not dropped:
        return replace(sec, rows=rows)
    note = f"{len(dropped)} of {len(cols)} columns left out for width: {', '.join(map(str, dropped))}; --wide " \
           "shows them"
    return replace(sec, rows=rows[keep], note=(sec.note + "\n" if sec.note else "") + note)


TWIN_MARKS = ("_unscaled", "_uncorrected", "_unclipped", "_with_broad", "_W0")   # D1 twin names (R9)


def twin_units(cols, path=None):
    """The columns grouped into units, in the order of each unit's first column: a value with its twins (the
    columns its FileSpec declares twin_of it, and the columns whose name with every TWIN_MARKS part taken out is
    its name, e.g. z / z_unscaled, n_call_plus / n_call_unscaled_plus, best_up_z / best_up_unscaled_z); 'Flags'
    alone. A terminal keeps or leaves out a unit as a whole (R9: no value shown without its twin)."""
    def base(c):
        b = str(c)
        for m in TWIN_MARKS:
            b = b.replace(m, "")
        return b
    root = {c: c for c in cols}

    def find(c):
        while root[c] != c:
            root[c] = root[root[c]]
            c = root[c]
        return c
    by_base = {}
    for c in cols:
        if c != "Flags":
            by_base.setdefault(base(c), []).append(c)
    pairs = [(v[0], t) for v in by_base.values() for t in v[1:]]
    try:
        spec = schema.spec_for(path) if path else None
    except Exception:  # noqa: BLE001 - a path without a FileSpec: the names only
        spec = None
    for c in (spec.columns if spec is not None else ()):
        if c.twin_of and c.name in root and c.twin_of in root and "Flags" not in (c.name, c.twin_of):
            pairs.append((c.twin_of, c.name))
    for a, b in pairs:
        ra, rb = find(a), find(b)
        if ra != rb:
            first, second = (ra, rb) if cols.index(ra) < cols.index(rb) else (rb, ra)
            root[second] = first
    units = {}
    for c in cols:
        units.setdefault(find(c), []).append(c)
    return list(units.values())


XREF = "Cross-reference: "


def _xref_text(sec):
    """A cross-reference block for the console (R1: every line starts `Cross-reference: `, the table headers `Xref`):
    title, source file and field count, the table, the k-of-N line, the note, the flag ids of its rows."""
    title = str(sec.suite or sec.title)
    lines = [XREF + (title[len(XREF):] if title.startswith(XREF) else title)]
    if sec.absent:
        lines.append(XREF + S._kn_line(sec))
    else:
        lines.append(f"{XREF}{sec.path or '-'} ({len(sec.rows.columns)} fields)")
        lines += S._md_table(sec.rows, xref=True)
        lines.append(XREF + S._kn_line(sec))
    if sec.note:
        lines += [XREF + x for x in str(sec.note).split("\n")]
    if sec.flag_ids:            # flag text: a line starting 'Flags:' (R5), right under its block
        lines.append(f"Flags: {'; '.join(sorted(sec.flag_ids))} (ids set at the rows of this cross-reference block)")
    return lines


# Source files of the dossier sections, for the role of a column a section shows without naming its file in `path`
ROLE_FILES = ("tables/genes.parquet", "tables/gene_dd.parquet", "tables/line_effects.parquet",
              "tables/drug_line_top.parquet", "tables/drugdoses.parquet", "tables/drugs.parquet",
              "tables/drug_line_response.parquet", "tables/lines.parquet", "tables/wells.parquet",
              "embed/genes.parquet", "embed/drugdoses.parquet", "embed/drugs.parquet", "embed/drug_similarity.parquet",
              "graph/nodes.parquet", "graph/modules.parquet", "relations/gene_relations.parquet",
              "atlas/effects/keys/genes.parquet", "atlas/effects/keys/lines.parquet")


def _flag_role_names(path):
    """Column names of a flag role (contract 5.3: flag, flag_text, flag_tally, flag_record) for a section of `path`:
    the section's own FileSpec decides a column it declares, else the first file of ROLE_FILES that declares it."""
    roles = {}
    for rel in ROLE_FILES[::-1] + ((path,) if path else ()):
        try:
            spec = schema.spec_for(rel)
        except Exception:  # noqa: BLE001 - a path without a FileSpec adds nothing
            spec = None
        if spec is not None:
            roles.update({c.name: c.role for c in spec.columns})
    return {c for c, r in roles.items() if r in schema.FLAG_ROLES}


def _flag_headers(sec):
    """The section with each flag-role column headed 'Flags <name>' (values unchanged): flag-derived numbers sit in
    columns headed Flags, as the flag ids do (R5; the text rules of contract 5.6.4 treat them as flag text)."""
    if sec.absent or sec.xref or sec.sid == "C" or not isinstance(sec.rows, pd.DataFrame):
        return sec
    names = _flag_role_names(sec.path)
    ren = {c: f"Flags {c}" for c in sec.rows.columns if c in names and c not in ("Flags", "flag_ids")}
    return replace(sec, rows=sec.rows.rename(columns=ren)) if ren else sec


def _tie_groups(out, sec):
    """A table of tokens (a `col` column) gains gene_key_tie_group right after col (keys genes, contract 3.3.4):
    tokens with identical data share it (-1: no tie), so rows equal on value and tied by data are marked (R4) and
    read as one group by the text rules of contract 5.6.4."""
    if sec.absent or sec.sid == "C" or not isinstance(sec.rows, pd.DataFrame) or "col" not in sec.rows.columns \
            or "gene_key_tie_group" in sec.rows.columns or not len(sec.rows):
        return sec
    try:
        g = S._genes(out)
    except S.InputAbsent:
        return sec
    if "gene_key_tie_group" not in g.columns:
        return sec
    tg = g.set_index("col")["gene_key_tie_group"]
    rows = sec.rows.copy()
    vals = [int(tg.get(int(c), -1)) if pd.notna(c) else -1 for c in rows["col"]]
    rows.insert(list(rows.columns).index("col") + 1, "gene_key_tie_group", vals)
    return replace(sec, rows=rows)


FLAG_LEGEND_LINE = re.compile(r"^Flags: [A-Za-z0-9_]+: ")


def _ids_beyond_legend(secs):
    """Flag ids shown where the legend of surfaces.to_markdown (the numeric sections' flag_ids) does not reach: the
    ids set at the rows of the cross-reference blocks and the ids on the 'Flags:' lines under comparisons rows."""
    ids = set()
    for s in secs:
        if s.absent:
            continue
        if s.xref:
            ids |= set(s.flag_ids)
        elif s.sid == "C" and isinstance(s.rows, pd.DataFrame) and "line" in s.rows.columns:
            for x in map(str, s.rows["line"]):
                if x.startswith("Flags: ") and not FLAG_LEGEND_LINE.match(x):
                    ids |= {t.strip() for t in x[len("Flags: "):].split(";") if t.strip()}
    return ids


def render(out, head, sections, wide, width):
    """The report text: head, the vehicle line, the numeric sections, flag legend and comparisons through
    surfaces.to_markdown, the legend lines of the ids shown on comparisons rows and in cross-reference blocks (R5),
    then the cross-reference blocks (R1: last; every line marked), then the definitions."""
    secs = [_flag_headers(_tie_groups(out, s)) for s in sections]
    secs = secs if wide else [_narrow(s, width) for s in secs]
    text = "\n".join(head + _vehicle_line(out)) + "\n\n" + S.to_markdown([s for s in secs if not s.xref], out=out)
    in_legend = set().union(*[set(s.flag_ids) for s in secs if not s.xref and s.sid != "C"])
    more = sorted(_ids_beyond_legend(secs) - in_legend)
    if more:                    # one legend line per id shown (R5): the ids of comparisons rows and xref blocks
        text += "\n" + "\n".join(S.flag_legend(more, out)) + "\n"
    xr = [s for s in secs if s.xref]
    if xr:
        text += "\n" + "\n\n".join("\n".join(_xref_text(s)) for s in xr) + "\n"
    defs = _definitions(out, sections)
    if defs:
        text += "\n" + "\n".join(defs) + "\n"
    return text


def _emit(text):
    """Print through sys.stdout; characters the console encoding cannot encode become '?' and are counted on the
    last line (LOOKUPS-EXPLORER-74); a reader that went away ends the output quietly."""
    try:
        try:
            sys.stdout.write(text)
        except UnicodeEncodeError:
            enc = getattr(sys.stdout, "encoding", None) or "ascii"
            bad = sum(1 for ch in text if not ch.encode(enc, errors="ignore"))
            sys.stdout.write(text.encode(enc, errors="replace").decode(enc, errors="replace"))
            sys.stdout.write(f"{bad} characters replaced (console encoding {enc})\n")
        sys.stdout.flush()
    except OSError as e:          # piped into head, or `| more` and q (Windows: EINVAL)
        if not (isinstance(e, BrokenPipeError) or e.errno in (errno.EPIPE, errno.EINVAL)):
            raise
        try:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
        except OSError:
            pass


COMMANDS = {"gene": cmd_gene, "drug": cmd_drug, "line": cmd_line, "pair": cmd_pair, "module": cmd_module,
            "similar": cmd_similar, "signature": cmd_signature}


def run(out, command, names, opts):
    """(exit code, text) of one look-up; nothing is written under OUT."""
    NAN_COUNTS.clear()
    S._NAN_COUNTS.clear()
    n_default = int(param("n_similar")) if command == "similar" else int(param("top_default"))
    global TOP_GIVEN
    n, TOP_GIVEN = _top(opts, n_default)
    if not os.path.isdir(out):
        return 1, f"No output folder {out}: nothing has run there yet\n"
    try:
        reports = COMMANDS[command](out, [str(x) for x in names if str(x).strip()], opts, n)
    except Stop as e:
        return e.code, e.text.rstrip("\n") + "\n"
    except S.InputError as e:
        return 1, f"{command}: {e}\n"
    if getattr(opts, "json", False):
        res = [S.to_json(secs, head=rec) for _h, rec, secs in reports]
        return 0, json.dumps(res[0] if len(res) == 1 else res, sort_keys=True) + "\n"
    wide = bool(getattr(opts, "wide", False)) or not _isatty()
    width = shutil.get_terminal_size((120, 24)).columns
    texts = [render(out, head, secs, wide, width) for head, _rec, secs in reports]
    text = "\n".join(texts)
    nan = dict(S._NAN_COUNTS)
    for k, v in NAN_COUNTS.items():
        nan[k] = nan.get(k, 0) + v
    if nan:
        text += "NaN results: " + ", ".join(f"{k} {v}" for k, v in sorted(nan.items())) + "\n"
    return 0, text


def _isatty():
    try:
        return bool(sys.stdout.isatty())
    except (AttributeError, ValueError):
        return False


def main(a):
    """The look-up commands of cli.py: a.command in gene | drug | line | pair | module | similar | signature, a.names,
    a.top, a.out, a.json, a.wide, a.single_lines (signature: a.up, a.down, a.lines). Exit 0 with the report, 1 when
    a name gives nothing or an input is missing, 2 for several matches or a usage error."""
    out = getattr(a, "out", None) or "."
    code, text = run(out, a.command, getattr(a, "names", None) or [], a)
    _emit(text)
    if code:
        raise SystemExit(code)
    return 0
