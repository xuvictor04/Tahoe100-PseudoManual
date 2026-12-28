#!/usr/bin/env python3
"""test_map.py - the rules of stage map (tahoemap/html_map.py; 70-surfaces 4, 8.1).

    python tests/test_map.py [--workdir W] [--seed 0] [--out OUT] [--data DATA] [--only a,b]

Runs on the seed-0 fixture output of tests/run_tests.py (<W>/out_seed0) and on copies of it:
data_block (the page data parsed with json.loads from the tm-data element or the part files, never by a regex over the
data: TESTS-119; every data key of the inner spec set map_data; xref.js parsed), every_token (G rows, col 0..G-1;
zero-read tokens carry no_reads_in_source; R17, MAP-52), no_layout (tokens with NaN coordinates have null x and y and
are counted out of genes_drawn; the page prints 'x, y: no value'; MAP-87), caps (each per-token list equals the first
k rows of its ordered source with its N: partners by relations rank, drug-doses by z then dd, lines by (n_dd_up +
n_dd_down, response_sd, line) with ranks, ties beyond row k and NaN counts, module members by member_order, module
drug-doses by pooled z then dd; TESTS-41, -132), tie_keys (ranks and ties compare each order key on its own; MAP-R3),
absent_values (on a copy with an absent embed row, an absent tables/genes row and NaN sel_z / response_sd: null, not
-1, and NaN counts in the k of N lines, printed; MAP-R2, R4),
flagged_lists (rows carrying flags stay in their ranked place with their stored ids; replaces the core retire entry
of checks.py 'flagged drug-doses stay in the side panel's lists, with an alert'), values (drug rows equal
tables/gene_dd at 3 significant digits), twins (each value with a declared twin is beside it, and every twin an input
declares for a column the page shows is in the data, declared and printed beside it; TESTS-150, R9, MAP-R1), flag_text
(every code indexes flag_list; ids, rules and templates are the registry's, thresholds those in effect; TESTS-145),
module_names (modules named M<id>; no label column; MAP-23), parts (forced small limits: the data split into
part files at block boundaries, index.json lists them, the merged parts equal the inline object, the page loads
them; MAP-135, SURFACES-N03), no_mmaps_open (R11, after run_stage on a copy), browser (playwright when installed,
else headless Chrome or Chromium when found, else SKIP with the reason: no script error; ui#6 a double-click pins a
token; ui#7 the cos < 0 switch re-heats and pushes; cos colours by sign with grey for 0; cross-references after the
numbers in the side panel; TESTS-223, MAP-91), no_literal_rules (numbers in page text strings come from the stamp:
the JS string literals hold no number outside an allow list of drawing and formula constants; MAP-131), deprecated
(the legacy names other tests import are neutral; render gives a page), no_banned_words (page, data and the owned
sources; R6).
"""
import argparse
import ast
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "map", "kind": "unit", "required": "land"}

OWNED_SOURCES = ("tahoemap/html_map.py", "tahoemap/schema_parts/map.py")
TM_DATA = re.compile(r'<script id="tm-data" type="application/json">(.*?)</script>', re.S)


def _HM():
    import importlib
    return importlib.import_module("tahoemap.html_map")


def _need_map(ctx):
    if not ctx.out or not os.path.isfile(os.path.join(ctx.out, "map", "gene_map.html")):
        raise H.Skip("no fixture output with a map (run tests/run_tests.py --seed 0 first)")
    return ctx.out


def _call_arg(text, name):
    """The JSON object argument of a one-call js file `name(...)` (json.loads, never a regex over the data)."""
    t = text.strip()
    if not t.startswith(name + "(") or not t.endswith(");"):
        raise ValueError(f"not one call of {name}")
    inner = t[len(name) + 1:-2]
    if name == "TAHOE_MAP_PART":
        n, _, rest = inner.partition(",")
        return int(n), json.loads(rest)
    return json.loads(inner)


def page_data(mapdir):
    """(data object, how): the inline tm-data block, else the part files of index.json merged in part order."""
    page = open(os.path.join(mapdir, "gene_map.html"), encoding="utf-8").read()
    m = TM_DATA.search(page)
    if m:
        return json.loads(m.group(1)), "inline"
    idx = json.load(open(os.path.join(mapdir, "gene_map_data", "index.json"), encoding="utf-8"))
    D = {}
    for p in idx["parts"]:
        n, o = _call_arg(open(os.path.join(mapdir, p["file"]), encoding="utf-8").read(), "TAHOE_MAP_PART")
        if n != p["part"]:
            raise ValueError(f"{p['file']}: part number {n}, index says {p['part']}")
        for k, v in o.items():
            if k in D and isinstance(v, dict) and isinstance(D[k], dict):
                for c, arr in v.items():
                    D[k][c] = D[k][c] + arr if isinstance(arr, list) else arr
            else:
                D[k] = v
    return D, f"{len(idx['parts'])} parts"


_MEMO = {}


def _data(out):
    p = os.path.join(out, "map", "gene_map.html")
    k = (p, os.path.getmtime(p))
    if k not in _MEMO:
        _MEMO.clear()
        D, how = page_data(os.path.join(out, "map"))
        X = _call_arg(open(os.path.join(out, "map", "gene_map_data", "xref.js"), encoding="utf-8").read(),
                      "TAHOE_MAP_XREF")
        _MEMO[k] = (D, X, how)
    return _MEMO[k]


def _num(v):
    if v is None:
        return math.nan
    if isinstance(v, str):
        return {"inf": math.inf, "-inf": -math.inf}.get(v, math.nan)
    return float(v)


def _r3(x, d=3):
    x = float(x)
    if x != x:
        return None
    return float(f"{x:.{d}g}")


# ----------------------------------------------------------------------------- checks
def data_block(ctx):
    out = _need_map(ctx)
    from tahoemap import schema
    D, X, how = _data(out)
    want = {s.path.rsplit(".", 1)[0] for s in schema.load().inner_specs["map_data"]}
    xwant = {s.path.rsplit(".", 1)[0] for s in schema.load().inner_specs["map_xref"]}
    miss = sorted(want - set(D))
    extra = sorted(set(D) - want)
    xextra = sorted(set(X) - xwant)
    ok = not miss and not extra and not xextra
    return ok, (f"data {how}: {len(D)} keys parsed with json.loads, xref.js {len(X)} keys; missing {miss}, "
                f"undeclared {extra + xextra}")


def every_token(ctx):
    out = _need_map(ctx)
    from tahoemap import keys
    D, _X, _h = _data(out)
    g = keys.read(out, "gene", ["col", "reads_total"]).sort_values("col")
    G = len(g)
    GN = D["genes"]
    probs = []
    if GN["col"] != list(range(G)):
        probs.append(f"genes cols are not 0..{G - 1}")
    codes = {c: i for i, c in enumerate(D["flag_list"]["id"])}
    zero = g["col"][g["reads_total"].to_numpy() == 0].tolist()
    nr = codes.get("no_reads_in_source")
    for c in zero:
        if nr is None or nr not in GN["flags"][c]:
            probs.append(f"col {c}: reads_total 0 without no_reads_in_source")
            break
    st = D["stamp"]
    if st["genes_total"] != G or st["genes_searchable"] != G:
        probs.append(f"stamp genes_total {st['genes_total']}, genes_searchable {st['genes_searchable']}, G {G}")
    return not probs, f"{G} tokens, {len(zero)} zero-read tokens with no_reads_in_source" if not probs \
        else "; ".join(probs)


def no_layout(ctx):
    out = _need_map(ctx)
    D, _X, _h = _data(out)
    nd = pd.read_parquet(os.path.join(out, "graph", "nodes.parquet"), columns=["col", "x", "y"]).set_index("col")
    GN = D["genes"]
    probs = []
    nan_cols = [c for c in GN["col"] if not (np.isfinite(nd.loc[c, "x"]) and np.isfinite(nd.loc[c, "y"]))] \
        if len(nd) else []
    for c in nan_cols:
        if GN["x"][c] is not None or GN["y"][c] is not None:
            probs.append(f"col {c}: NaN coordinates written as {GN['x'][c]}, {GN['y'][c]}")
    drawn = sum(1 for c in GN["col"] if GN["x"][c] is not None and GN["y"][c] is not None)
    if D["stamp"]["genes_drawn"] != drawn:
        probs.append(f"genes_drawn {D['stamp']['genes_drawn']} != {drawn}")
    if "x, y: no value" not in _HM()._TEMPLATE:
        probs.append("the page has no 'x, y: no value' text")
    # a copy of the data with NaN coordinates: the page's entry order puts the undrawn tokens last
    return not probs, f"{len(nan_cols)} tokens with NaN coordinates (null, not drawn), {drawn} drawn" if not probs \
        else "; ".join(probs[:5])


def _rows(tab, cols, key, k):
    """{key value: list of rows (tuples of cols)} of a column table."""
    res = {}
    for i in range(len(tab[key])):
        res.setdefault(tab[key][i], []).append(tuple(tab[c][i] for c in cols))
    return res


def caps(ctx):
    out = _need_map(ctx)
    from tahoemap import common
    HM = _HM()
    D, _X, _h = _data(out)
    G = len(D["genes"]["col"])
    probs, n = [], 0
    # partners: relations rows by rank, col_b; first map_n_partners; N = of_n
    rel = common.read_rows(out, "relations/gene_relations.parquet", ["col_a", "col_b", "rank", "of_n"])
    rel = rel.sort_values(["col_a", "rank", "col_b"], kind="stable")
    got = _rows(D["partners"], ["col_b"], "col", HM.MAP_N_PARTNERS)
    for c, g in rel.groupby("col_a", sort=True):
        want = [(int(b),) for b in g["col_b"].tolist()[:HM.MAP_N_PARTNERS]]
        n += 1
        if got.get(int(c), []) != want:
            probs.append(f"partners of col {c}: {got.get(int(c), [])[:3]} vs {want[:3]}")
        if D["genes"]["partners_n"][int(c)] != int(g["of_n"].iloc[0]):
            probs.append(f"partners_n of col {c}")
    # drug-doses: z > 0 by z desc, dd; z < 0 by z asc, dd
    gd = common.read_rows(out, "tables/gene_dd.parquet", ["col", "dd", "z"])
    z = gd["z"].to_numpy(dtype=np.float64)
    gotd = {}
    for i in range(len(D["drugs"]["col"])):
        gotd.setdefault((D["drugs"]["col"][i], D["drugs"]["sign"][i]), []).append(D["drugs"]["dd"][i])
    for sign in (1, -1):
        sub = gd[(z * sign) > 0].copy()
        sub["v"] = -sign * sub["z"].astype(np.float64)
        sub = sub.sort_values(["col", "v", "dd"], kind="stable")
        cnt = sub.groupby("col").size()
        for c, g in sub.groupby("col", sort=True):
            n += 1
            want = g["dd"].astype(int).tolist()[:HM.MAP_N_DRUGS]
            if gotd.get((int(c), sign), []) != want:
                probs.append(f"drugs of col {c} sign {sign}: {gotd.get((int(c), sign), [])[:3]} vs {want[:3]}")
            key = "n_dd_z_pos" if sign > 0 else "n_dd_z_neg"
            if D["genes"][key][int(c)] != int(cnt[c]):
                probs.append(f"{key} of col {c}")
    # lines: (n_dd_up + n_dd_down) desc, response_sd desc, line
    le = common.read_rows(out, "tables/line_effects.parquet", ["col", "line", "n_dd_up", "n_dd_down", "response_sd"])
    le["t"] = -(le["n_dd_up"].astype(float) + le["n_dd_down"].astype(float))
    le["nan"] = le["t"].isna() | le["response_sd"].isna()
    le["t"] = le["t"].fillna(np.inf)
    le["s"] = -le["response_sd"].astype(float)
    le["s"] = le["s"].fillna(np.inf)
    le = le.sort_values(["col", "t", "s", "line"], kind="stable")
    gotl = _rows(D["lines"], ["line", "rank"], "col", HM.MAP_N_LINES)
    k = HM.MAP_N_LINES
    for c, g in le.groupby("col", sort=True):
        n += 1
        ts = list(zip(g["t"].tolist(), g["s"].tolist()))           # the two order values, compared as a pair
        rk = [1 + next(j for j in range(i + 1) if ts[j] == ts[i]) for i in range(len(ts))]
        want = [(int(x), r) for x, r in zip(g["line"].tolist()[:k], rk[:k])]
        if gotl.get(int(c), []) != want:
            probs.append(f"lines of col {c}: {gotl.get(int(c), [])} vs {want}")
        if D["genes"]["lines_n"][int(c)] != len(g):
            probs.append(f"lines_n of col {c}")
        tb = sum(1 for x in ts[k:] if x == ts[k - 1]) if len(ts) > k else 0
        if D["genes"]["lines_tied_beyond"][int(c)] != tb:
            probs.append(f"lines_tied_beyond of col {c}: {D['genes']['lines_tied_beyond'][int(c)]} vs {tb}")
        if D["genes"]["lines_nan"][int(c)] != int(g["nan"].sum()):
            probs.append(f"lines_nan of col {c}")
    # module members by member_order; module drug-doses by pooled z then dd
    nd = pd.read_parquet(os.path.join(out, "graph", "nodes.parquet"), columns=["col", "module", "arm_code",
                                                                               "member_order"])
    mm = D["module_members"]
    gotm = {}
    for i in range(len(mm["module"])):
        gotm.setdefault((mm["module"][i], mm["arm_code"][i]), []).append(mm["col"][i])
    for (m, a), g in nd[nd["module"] > 0].groupby(["module", "arm_code"]):
        n += 1
        want = g.sort_values(["member_order", "col"])["col"].astype(int).tolist()[:HM.MAP_N_MEMBERS]
        if gotm.get((int(m), int(a)), []) != want:
            probs.append(f"members of M{m} arm {a}")
    Z = np.load(os.path.join(out, "graph", "module_pooled_z.npy"))
    mods = pd.read_parquet(os.path.join(out, "graph", "modules.parquet"), columns=["module"])["module"].tolist()
    md = D["module_drugs"]
    gotz = {}
    for i in range(len(md["module"])):
        gotz.setdefault((md["module"][i], md["sign"][i]), []).append(md["dd"][i])
    for r, m in enumerate(mods):
        for sign in (1, -1):
            n += 1
            v = Z[r].astype(np.float64)
            o = [d for d in np.lexsort((np.arange(len(v)), -sign * np.nan_to_num(v, nan=0), np.isnan(v))).tolist()
                 if np.isfinite(v[d])][:HM.MAP_N_MOD_DRUGS]
            if gotz.get((int(m), sign), []) != o:
                probs.append(f"module drugs of M{m} sign {sign}")
    # line card: drug_line_response rows of the line by sel_z descending (NaN last), then dd (MAP-114, -117)
    dl = pd.read_parquet(os.path.join(out, "tables", "drug_line_response.parquet"), columns=["dd", "line", "sel_z"])
    dl["nan"] = dl["sel_z"].isna()
    dl["v"] = -dl["sel_z"].fillna(0)
    dl = dl.sort_values(["line", "nan", "v", "dd"], kind="stable")
    LD, LM = D["line_dd"], D["lines_meta"]
    gotc = {}
    for i in range(len(LD["line"])):
        gotc.setdefault(LD["line"][i], []).append(LD["dd"][i])
    for l_, g in dl.groupby("line", sort=True):
        n += 1
        want = g["dd"].astype(int).tolist()[:HM.MAP_N_LINE_CARD]
        if gotc.get(int(l_), []) != want:
            probs.append(f"line card of line {l_}")
        if LM["line_dd_n"][LM["line"].index(int(l_))] != len(g):
            probs.append(f"line_dd_n of line {l_}")
        if LM["line_dd_nan"][LM["line"].index(int(l_))] != int(g["nan"].sum()):
            probs.append(f"line_dd_nan of line {l_}")
    if len(D["genes"]["col"]) != G:
        probs.append("genes rows")
    return not probs, f"{n} lists equal to the first k rows of their ordered source, N checked" if not probs \
        else f"{len(probs)} lists differ: " + "; ".join(probs[:6])


def tie_keys(ctx):
    """MAP-R3: line ranks and the rows tied beyond row k compare each order key on its own: two response_sd values one
    float32 step apart at n_dd_up + n_dd_down = 2,000 (where a sum tot x 1e6 + sd cannot tell them apart) are not
    tied; equal pairs are."""
    B = _HM().Builder
    sd = np.array([np.nextafter(np.float32(0.3), np.float32(1)), 0.3, 0.3, 0.2], dtype=np.float32).astype(np.float64)
    tot = np.full(4, 2000.0)
    g = np.zeros(4, dtype=np.int64)
    keys_ = (-tot, -sd)
    probs = []
    if (-tot[0] * 1e6 - sd[0]) != (-tot[1] * 1e6 - sd[1]):
        probs.append("the float64 sum separates the two values: the case does not test the keys")
    rank = B._comp_rank(g, keys_).tolist()
    if rank != [1, 2, 2, 4]:
        probs.append(f"ranks {rank}, want [1, 2, 2, 4]")
    b = object.__new__(B)
    t1 = B._tied_beyond(b, g, keys_, None, 1)
    t2 = B._tied_beyond(b, g, keys_, None, 2)
    if t1 != {} or t2 != {0: 1}:
        probs.append(f"tied beyond row 1 {t1}, row 2 {t2}; want {{}}, {{0: 1}}")
    return not probs, "ranks [1, 2, 2, 4] and ties beyond rows 1 and 2 of 0 and 1 for float32 neighbours at tot " \
        "2,000" if not probs else "; ".join(probs)


def _rewrite(path, fn):
    """Rewrites a parquet file of a hardlinked copy as a new file (the original inode untouched), row group by row
    group (partitioned tables keep their row groups), with fn(pandas frame) -> frame applied to each."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(path)
    tmp = path + ".new"
    w = pq.ParquetWriter(tmp, pf.schema_arrow)
    try:
        for i in range(pf.metadata.num_row_groups):
            df = fn(pf.read_row_group(i).to_pandas())
            w.write_table(pa.Table.from_pandas(df, schema=pf.schema_arrow, preserve_index=False))
    finally:
        w.close()
        del pf
    os.replace(tmp, path)


def absent_values(ctx):
    """MAP-R2, R4 on a copy of OUT: token c1 without an embed/genes row (and NaN x, y), token c2 without a tables/genes
    row, 3 drug_line_response rows of the first line with sel_z NaN, 2 line_effects rows of token c3 with response_sd
    NaN.
    The data hold null (not -1) for the absent values (why -3 kept as the code of the absent embed row), the NaN rows
    are counted (lines_meta line_dd_nan, genes lines_nan) and the page prints 'no value' and ', n NaN'."""
    out = _need_map(ctx)
    tmp = tempfile.mkdtemp(prefix="tm_map_nan_")
    try:
        cp = _copy_out(out, os.path.join(tmp, "out"))
        D0, _X, _h = _data(out)
        G = len(D0["genes"]["col"])
        c1, c2, c3 = min(100, G - 1), min(101, G - 1), min(5, G - 1)
        _rewrite(os.path.join(cp, "embed", "genes.parquet"), lambda df: df[df["col"] != c1])

        def no_xy(df):                                  # no embed row: no vector, so no map position either
            df = df.copy()
            for c in ("x", "y", "xs", "ys", "xm", "ym", "xsm", "ysm"):
                if c in df.columns:
                    df.loc[df["col"] == c1, c] = np.nan
            return df
        _rewrite(os.path.join(cp, "graph", "nodes.parquet"), no_xy)
        _rewrite(os.path.join(cp, "tables", "genes.parquet"), lambda df: df[df["col"] != c2])
        l0 = int(D0["lines_meta"]["line"][0])
        dl = pd.read_parquet(os.path.join(cp, "tables", "drug_line_response.parquet"), columns=["dd", "line", "sel_z"])
        dds = sorted(dl.loc[(dl["line"] == l0) & dl["sel_z"].notna(), "dd"].astype(int).tolist())[:3]
        nan0 = int(dl.loc[dl["line"] == l0, "sel_z"].isna().sum())

        def put_nan(df):
            df = df.copy()
            df.loc[(df["line"] == l0) & df["dd"].isin(dds), "sel_z"] = np.nan
            return df
        _rewrite(os.path.join(cp, "tables", "drug_line_response.parquet"), put_nan)
        le = pd.read_parquet(os.path.join(cp, "tables", "line_effects.parquet"), columns=["col", "line", "n_dd_up",
                                                                                          "n_dd_down", "response_sd"])
        le3 = le[le["col"] == c3]
        lines3 = sorted(le3["line"].astype(int).tolist())[:2]
        nan3 = int((le3["response_sd"].isna() | le3["n_dd_up"].isna() | le3["n_dd_down"].isna()).sum())

        def put_nan_sd(df):
            df = df.copy()
            df.loc[(df["col"] == c3) & df["line"].isin(lines3), "response_sd"] = np.nan
            return df
        _rewrite(os.path.join(cp, "tables", "line_effects.parquet"), put_nan_sd)
        b = _builder(cp)
        root = os.path.join(tmp, "map")
        b.write_all("", root=root)
        D, _how = page_data(root)
        GN = D["genes"]
        probs = []
        if GN["n_responsive_contexts"][c1] is not None or GN["why"][c1] != -3 or GN["in_fit"][c1]:
            probs.append(f"col {c1} without an embed row: n_responsive_contexts {GN['n_responsive_contexts'][c1]}, "
                         f"why {GN['why'][c1]}, in_fit {GN['in_fit'][c1]}")
        for c in ("n_dd_with_value", "n_dd_up", "n_dd_down", "n_dd_up_unscaled", "n_dd_down_unscaled",
                  "n_lines_expressing"):
            if GN[c][c2] is not None:
                probs.append(f"col {c2} without a tables/genes row: {c} = {GN[c][c2]}")
        for c in ("n_dd_with_value", "n_dd_up", "n_dd_down", "n_dd_up_unscaled", "n_dd_down_unscaled",
                  "n_lines_expressing", "n_responsive_contexts"):
            neg = [i for i, v in enumerate(GN[c]) if v is not None and v < 0]
            if neg:
                probs.append(f"genes {c}: {len(neg)} negative values (col {neg[0]})")
        neg = [i for i, v in enumerate(GN["why"]) if v is not None and v < 0 and v != -3]
        if neg:
            probs.append(f"genes why: {len(neg)} codes other than -3")
        LM = D["lines_meta"]
        if LM["line_dd_nan"][0] != nan0 + len(dds):
            probs.append(f"line {l0}: line_dd_nan {LM['line_dd_nan'][0]}, want {nan0 + len(dds)}")
        if GN["lines_nan"][c3] != nan3 + len(lines3):
            probs.append(f"col {c3}: lines_nan {GN['lines_nan'][c3]}, want {nan3 + len(lines3)}")
        LN = D["lines"]
        shown = [LN["line"][i] for i in range(len(LN["col"])) if LN["col"][i] == c3]
        if any(x in shown[:-len(lines3)] for x in lines3) and len(shown) > len(lines3):
            probs.append(f"col {c3}: lines with a NaN order value {lines3} not last among the shown {shown}")
        res = None
        if _browser():
            js = ("M.tab('nodal'); M.selectCol(%d); r.t1 = M.panel(); M.selectCol(%d); r.t2 = M.panel(); "
                  "M.selectCol(%d); r.t3 = M.panel(); M.extra('line', %d); r.t4 = M.panel();" % (c1, c2, c3, l0))
            res = _browser_probe(os.path.join(root, "gene_map.html"), js, 2500)
            if res.get("errs") or res.get("exc"):
                probs.append(f"script errors {res.get('errs')} {res.get('exc')}")
            else:
                if "n_responsive_contexts = no value (no row in embed/genes.parquet)" not in res.get("t1", "") or \
                        "= -1" in res.get("t1", ""):
                    probs.append("the card of the token without an embed row does not print 'no value'")
                if not re.search(r"n_dd_with_value\s+no value", res.get("t2", "")):
                    probs.append("the card of the token without a tables/genes row does not print 'no value'")
                if f", {nan3 + len(lines3)} NaN" not in res.get("t3", ""):
                    probs.append(f"the Lines k of N line of col {c3} has no ', {nan3 + len(lines3)} NaN'")
                if f", {nan0 + len(dds)} NaN" not in res.get("t4", ""):
                    probs.append(f"the line card of line {l0} has no ', {nan0 + len(dds)} NaN'")
        how = "printed as 'no value' and ', n NaN' in the browser" if res is not None else \
            "no browser: text not checked"
        return not probs, (f"absent embed row (col {c1}): null and why -3; absent tables/genes row (col {c2}): null; "
                           f"line {l0}: {nan0 + len(dds)} NaN sel_z counted; col {c3}: {nan3 + len(lines3)} NaN "
                           f"order values counted and last; {how}") if not probs else "; ".join(probs[:6])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def flagged_lists(ctx):
    out = _need_map(ctx)
    from tahoemap import common
    D, _X, _h = _data(out)
    ids = D["flag_list"]["id"]
    DG = D["drugs"]
    gd = common.read_rows(out, "tables/gene_dd.parquet", ["col", "dd", "flag_ids"])
    stored = {(int(a), int(b)): {x for x in str(f).split(";") if x} for a, b, f in
              zip(gd["col"], gd["dd"], gd["flag_ids"].fillna(""))}
    probs, n_flagged = [], 0
    from tahoemap import flags
    reg = flags.registry()
    for i in range(len(DG["col"])):
        st = {x for x in stored.get((DG["col"][i], DG["dd"][i]), set()) if x in reg}
        st_num = {x for x in st if not _HM().is_xref_flag(reg[x])}
        shown = {ids[c] for c in DG["flags"][i]}
        if st_num:
            n_flagged += 1
        if not st_num <= shown:
            probs.append(f"(col {DG['col'][i]}, dd {DG['dd'][i]}): stored {sorted(st_num)} not all shown")
    ok = not probs and n_flagged > 0
    return ok, (f"{n_flagged} shown drug rows with stored flag ids, each in its ranked place with its ids" if ok else
                ("; ".join(probs[:5]) or "no shown drug row holds a flag id in the fixture"))


def values(ctx):
    out = _need_map(ctx)
    from tahoemap import common
    D, _X, _h = _data(out)
    DG = D["drugs"]
    gd = common.read_rows(out, "tables/gene_dd.parquet", ["col", "dd", "lfc", "lfc_W0", "z", "z_unscaled",
                                                          "log10_q_up", "log10_q_down", "lfc_vs_dmso"])
    gd = gd.set_index(["col", "dd"])
    probs, n = [], 0
    for i in range(len(DG["col"])):
        r = gd.loc[(DG["col"][i], DG["dd"][i])]
        for c in ("lfc", "lfc_W0", "z", "z_unscaled", "lfc_vs_dmso"):
            n += 1
            a, b = _num(DG[c][i]), _r3(r[c])
            if not ((b is None and a != a) or (b is not None and a == b)):
                probs.append(f"(col {DG['col'][i]}, dd {DG['dd'][i]}) {c}: {a} vs {b}")
        q = r["log10_q_up"] if DG["sign"][i] > 0 else r["log10_q_down"]
        n += 1
        if _num(DG["log10_q"][i]) != _r3(q) and not (q != q and DG["log10_q"][i] is None):
            probs.append(f"(col {DG['col'][i]}, dd {DG['dd'][i]}) log10_q")
    return not probs, f"{n} values equal to tables/gene_dd at 3 significant digits" if not probs \
        else "; ".join(probs[:5])


# page data key -> [(input FileSpec path, {page column: the input columns it shows})] (MAP-R1): the page columns taken
# from an input; a page column not renamed shows the input column of its own name
TWIN_SOURCES = {
    "genes": [("tables/genes.parquet", {}), ("embed/genes.parquet", {}), ("graph/nodes.parquet", {})],
    "drugs": [("tables/gene_dd.parquet", {"log10_q": ("log10_q_up", "log10_q_down"),
                                          "log10_q_unscaled": ("log10_q_up_unscaled", "log10_q_down_unscaled"),
                                          "n_lines": ("n_lines_up", "n_lines_down"),
                                          "n_lines_unscaled": ("n_lines_up_unscaled", "n_lines_down_unscaled")})],
    "lines": [("tables/line_effects.parquet", {})],
    "partners": [("relations/gene_relations.parquet", {})],
    "modules": [("graph/modules.parquet", {})],
    "edges": [("graph/edges.parquet", {})],
    "dd": [("tables/drugdoses.parquet", {})],
    "lines_meta": [("tables/lines.parquet", {})],
    "drug_meta": [("tables/drugs.parquet", {})],
    "line_dd": [("tables/drug_line_response.parquet", {})],
}
TWIN_WINDOW = 420              # characters of the page script between a value and its twin (the same table cell)


def _js_forms(name):
    """The ways the page script names a data column: X.name[...], X["name"], or for best_up_* / best_down_* the
    form X["best_" + s + "_..."] of the lines table."""
    forms = [f".{name}[", f'"{name}"]']
    m = re.match(r"best_(?:up|down)_(.+)$", name)
    if m:
        forms.append(f'"best_" + s + "_{m.group(1)}"]')
    return forms


def _positions(flat, name):
    res = []
    for f in _js_forms(name):
        i = flat.find(f)
        while i >= 0:
            res.append(i)
            i = flat.find(f, i + 1)
    return sorted(res)


def twins(ctx):
    """Every page column taken from an input FileSpec carries each twin the input declares for it (role twin,
    twin_of): in the data, declared with that twin_of in the map's INNER_SPECS, and printed by the page script within
    TWIN_WINDOW characters after the value (the same cell); plus the twins the map declares itself (MAP-R1, R9)."""
    out = _need_map(ctx)
    from tahoemap import schema
    D, _X, _h = _data(out)
    probs, n = [], 0
    inner = {sp.path.rsplit(".", 1)[0]: {c.name: c for c in sp.columns} for sp in schema.load().inner_specs["map_data"]}
    for key, cols in inner.items():
        for c in cols.values():
            if c.twin_of:
                n += 1
                if c.twin_of not in cols or c.name not in (D.get(key) or {}) or c.twin_of not in D[key]:
                    probs.append(f"{key}: {c.name} (twin of {c.twin_of})")
    flat = re.sub(r"\s+", " ", _HM()._TEMPLATE)
    n_src = 0
    for key, sources in TWIN_SOURCES.items():
        page_cols = list(D.get(key) or {})
        for rel, ren in sources:
            try:
                sp = schema.spec(rel)
            except Exception:  # noqa: BLE001 - an input without a FileSpec declares no twins
                continue
            have = {c.name for c in sp.columns}
            tw = {}
            for c in sp.columns:
                if c.role == "twin" and c.twin_of:
                    tw.setdefault(c.twin_of, []).append(c.name)
            shown_as = {sc: p for p in page_cols for sc in ren.get(p, (p,))}
            for p in page_cols:
                for sc in ren.get(p, (p,)):
                    if sc not in have:
                        continue
                    for t in tw.get(sc, []):
                        n_src += 1
                        q = shown_as.get(t)
                        if q is None:
                            probs.append(f"{key}.{p}: the twin {t} of {rel} is not in the page data")
                            continue
                        decl = inner.get(key, {}).get(q)
                        if decl is None or decl.twin_of != p:
                            probs.append(f"{key}.{q}: not declared with twin_of {p} in INNER_SPECS")
                        vp, tp = _positions(flat, p), _positions(flat, q)
                        if not any(0 < b - a <= TWIN_WINDOW for a in vp for b in tp):
                            probs.append(f"{key}.{q}: the page does not print it beside {p}")
    for a, b in (("twin(DG.lfc[r], DG.lfc_W0[r])", "lfc"), ("twin(DG.z[r], DG.z_unscaled[r])", "z"),
                 ("twin(DG.lfc_vs_dmso[r], DG.lfc_vs_dmso_W0[r])", "lfc_vs_dmso"),
                 ("twin(MD.z[r], MD.z_unscaled[r])", "module z"), ("DG.call_unscaled[r]", "call"),
                 ("qText(DG.log10_q_unscaled[r])", "q"),
                 ("twin(LN.response_sd[r], LN.response_sd_W0[r])", "response_sd"),
                 ("twin(LD.sel_z[q], LD.sel_z_unscaled[q])", "sel_z"), ("iv(LD.n_genes_unscaled[q])", "n_genes"),
                 ("twin(LD.abundance_z[q], LD.abundance_z_uncorrected[q])", "abundance_z"),
                 ("twin(LD.log2_rel_abundance[q], LD.log2_rel_abundance_uncorrected[q])", "log2_rel_abundance")):
        n += 1
        if a not in flat:
            probs.append(f"the page does not print {b} beside its twin")
    return not probs, (f"{n} twin columns and page cells, each beside its value; {n_src} twins of the inputs' shown "
                       "columns in the data, declared and printed beside their values") if not probs \
        else f"{len(probs)}: " + "; ".join(probs[:8])


def flag_text(ctx):
    out = _need_map(ctx)
    from tahoemap import flags, common
    D, X, _h = _data(out)
    reg = flags.registry()
    probs, n = [], 0
    for lst, data_keys, name in ((D["flag_list"], [D[k] for k in ("genes", "partners", "drugs", "lines", "modules",
                                                                     "dd", "lines_meta", "drug_meta", "line_dd")],
                                  "flag_list"),
                                 (X.get("xref_flag_list") or {"id": [], "code": []}, [X.get("xref_flags") or {}],
                                  "xref_flag_list")):
        F = len(lst["id"])
        for t in data_keys:
            for codes in t.get("flags", []):
                for c in codes:
                    n += 1
                    if not 0 <= c < F:
                        probs.append(f"{name}: code {c} outside 0..{F - 1}")
        for i, fid in enumerate(lst["id"]):
            e = reg.get(fid)
            if e is None:
                probs.append(f"{name}: {fid} not in the registry")
                continue
            if lst["template"][i] != e.template:
                probs.append(f"{fid}: template differs")
            info = common.read_json(os.path.join(out, *common.STAGE_DIRS.get(e.stage, e.stage).split("/"),
                                                 "info.json")) or {}
            thr = (info.get("flag_thresholds") or {}).get(fid) or {}
            if thr:
                want = e.rule.format(**thr)
                if lst["rule"][i] != want:
                    probs.append(f"{fid}: rule {lst['rule'][i]!r} vs {want!r}")
            if ("x" if name == "flag_list" else "") and is_x(e):
                probs.append(f"{fid}: an xref flag in the numeric flag list")
    return not probs, f"{n} codes, {len(D['flag_list']['id'])} + {len((X.get('xref_flag_list') or {}).get('id', []))}" \
        " ids with registry templates and rules with the thresholds in effect" if not probs else "; ".join(probs[:6])


def is_x(e):
    return _HM().is_xref_flag(e)


def module_names(ctx):
    out = _need_map(ctx)
    D, _X, _h = _data(out)
    tpl = _HM()._TEMPLATE
    probs = []
    if "label" in D["modules"] or "name" in D["modules"]:
        probs.append("modules hold a label column")
    for s in ('"M" + m.id', '"<b>M" + m'):
        if s not in tpl:
            probs.append(f"page lacks {s!r}")
    if "module_labels" in tpl or "_validation_labels" in tpl:
        probs.append("page reads module labels")
    return not probs, f"{len(D['modules']['module'])} modules named M<id>" if not probs else "; ".join(probs)


def _copy_out(out, dst):
    """A copy of OUT for writing tests (hardlinks where possible; stages and the map folder copied)."""
    if os.path.exists(dst):
        shutil.rmtree(dst)
    try:
        shutil.copytree(out, dst, copy_function=os.link, ignore=shutil.ignore_patterns("map", "stages", "explorer"))
    except OSError:
        shutil.copytree(out, dst, ignore=shutil.ignore_patterns("map", "stages", "explorer"))
    shutil.copytree(os.path.join(out, "stages"), os.path.join(dst, "stages"))
    return dst


def _builder(out):
    import argparse as ap
    HM = _HM()
    b = HM.Builder(out, ap.Namespace(out=out, site_url=None))
    b.phase_a()
    b.phase_b()
    b.phase_c()
    b.phase_d()
    return b


def parts(ctx):
    out = _need_map(ctx)
    tmp = tempfile.mkdtemp(prefix="tm_map_parts_")
    try:
        cp = _copy_out(out, os.path.join(tmp, "out"))
        b = _builder(cp)
        root = os.path.join(tmp, "parted")
        inline_mb, part_mb = 0.05, 0.5
        b.write_all("", inline_max=inline_mb, part_max=part_mb, root=root)
        idx = json.load(open(os.path.join(root, "gene_map_data", "index.json"), encoding="utf-8"))
        probs = []
        if idx["inline"] or len(idx["parts"]) < 2:
            probs.append(f"forced limits gave {len(idx['parts'])} parts (inline {idx['inline']})")
        page = open(os.path.join(root, "gene_map.html"), encoding="utf-8").read()
        if TM_DATA.search(page):
            probs.append("the page holds an inline block with the forced limit")
        tags = re.findall(r'<script src="(gene_map_data/part_\d+\.js)"></script>', page)
        if tags != [p["file"] for p in idx["parts"]]:
            probs.append(f"script tags {tags[:3]} differ from the index")
        # a part above the limit by more than one block holds one item only: a key the layout does not split (the
        # small keys and the one-block tables, such as edges at G 15,422) or one block of a per-token table
        blk = {k: {(x[0], x[1]) for x in t.blocks} for k, t in b.tables.items()}
        big = [p for p in idx["parts"] if p["bytes"] > part_mb * 1024 * 1024 + 600_000
               and not (len(p["keys"]) == 1 and (p["keys"][0] not in ("genes", "partners", "drugs", "lines") or
                                                 (p["col_lo"], p["col_hi"]) in blk.get(p["keys"][0], set())))]
        if big:
            probs.append(f"{len(big)} parts above the limit by more than one block, holding more than one item")
        n_one = sum(1 for p in idx["parts"] if p["bytes"] > part_mb * 1024 * 1024 + 600_000) - len(big)
        merged, _how = page_data(root)
        inline, _how2 = page_data(os.path.join(cp, "map")) if os.path.exists(os.path.join(cp, "map")) else (None, "")
        b2 = _builder(cp)
        b2.write_all("", root=os.path.join(tmp, "inline"))
        inline, _how2 = page_data(os.path.join(tmp, "inline"))
        for k in inline:
            if k == "stamp":
                continue
            if inline[k] != merged.get(k):
                probs.append(f"key {k}: merged parts differ from the inline object")
        res = _browser_probe(os.path.join(root, "gene_map.html"), "r.n = M.state().total;") \
            if _browser() else None
        if res is not None and (res.get("errs") or res.get("exc") or res.get("n") != len(inline["genes"]["col"])):
            probs.append(f"the parted page in the browser: {res}")
        return not probs, (f"{len(idx['parts'])} parts at {part_mb} MiB ({n_one} above it holding one item), merged "
                           "equal to the inline object; "
                           + ("loaded in the browser" if res is not None else "no browser: load not checked")) \
            if not probs else "; ".join(probs[:5])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def no_mmaps_open(ctx):
    out = _need_map(ctx)
    import argparse as ap
    from tahoemap import surfaces as S
    tmp = tempfile.mkdtemp(prefix="tm_map_mm_")
    try:
        cp = _copy_out(out, os.path.join(tmp, "out"))
        HM = _HM()
        info = HM.run_stage(cp, ap.Namespace(out=cp, site_url=None))
        ok = S.OPEN_MAPS == 0 and os.path.exists(os.path.join(cp, "map", "gene_map.html")) and \
            not os.path.exists(os.path.join(cp, "map.tmp")) and not os.path.exists(os.path.join(cp, "map.old"))
        again = HM.run_stage(cp, ap.Namespace(out=cp, site_url=None))
        ok = ok and again["swap"] == "swap" and S.OPEN_MAPS == 0
        return ok, f"run_stage twice on a copy: OPEN_MAPS {S.OPEN_MAPS}, swap {info['swap']} / {again['swap']}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ----------------------------------------------------------------------------- browser
def _browser():
    """('playwright', None) | ('chrome', path) | None."""
    try:
        import playwright.sync_api  # noqa: F401
        return ("playwright", None)
    except ImportError:
        pass
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(name)
        if p:
            return ("chrome", p)
    return None


PROBE = """<script>window.__errs=[];window.addEventListener('error',function(e){window.__errs.push(String(e.message)+
' @'+e.lineno);});</script>"""


def _browser_probe(page_path, js, wait_ms=1500):
    """Opens a copy of the page with a probe script that runs `js` (with M = window.TAHOE_MAP, r = the result
    object) after wait_ms, and returns r (JSON) or None without a browser."""
    br = _browser()
    if br is None:
        return None
    text = open(page_path, encoding="utf-8").read()
    probe = ("<script>setTimeout(function(){var M=window.TAHOE_MAP;var r={errs:window.__errs};try{" + js +
             "}catch(e){r.exc=String(e)+' '+e.stack;}var o=document.createElement('pre');o.id='tmprobe';"
             "o.textContent=JSON.stringify(r);document.body.appendChild(o);}," + str(wait_ms) + ");</script>")
    text = text.replace("<head>", "<head>" + PROBE, 1).replace("</body>", probe + "</body>")
    pp = os.path.join(os.path.dirname(page_path), "_tm_probe.html")
    with open(pp, "w", encoding="utf-8") as fh:
        fh.write(text)
    try:
        if br[0] == "playwright":
            from playwright.sync_api import sync_playwright
            import pathlib
            with sync_playwright() as p:
                b = p.chromium.launch()
                pg = b.new_page()
                pg.goto(pathlib.Path(pp).as_uri())
                pg.wait_for_selector("#tmprobe", timeout=60000)
                res = json.loads(pg.inner_text("#tmprobe"))
                b.close()
                return res
        import html as _html
        import pathlib
        r = subprocess.run([br[1], "--headless=new", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files",
                            f"--virtual-time-budget={wait_ms + 6000}", "--dump-dom", pathlib.Path(pp).as_uri()],
                           capture_output=True, text=True, timeout=180)
        m = re.search(r'<pre id="tmprobe">(.*?)</pre>', r.stdout, re.S)
        if not m:
            return {"exc": "no probe output", "stderr": r.stderr[-400:]}
        return json.loads(_html.unescape(m.group(1)))
    finally:
        try:
            os.remove(pp)
        except OSError:
            pass


BROWSER_JS = r"""
var G = M.state().total;
M.tab('nbr'); M.selectCol(M.colOf(0));
var s = M.sim('nbr'); r.nbr_n = s.n;
// ui#6: a double-click on a token of the neighbourhood pins it (first click, second click, dblclick)
var cv = document.querySelector('#pane-nbr canvas'), rect = cv.getBoundingClientRect();
var i = s.ids.length > 1 ? s.ids[1] : s.ids[0], sc = M.screen('nbr', i);
function ev(t, kind) { var o = {clientX: rect.left + sc.x, clientY: rect.top + sc.y, button: 0, pointerId: 1,
  bubbles: true}; cv.dispatchEvent(kind === 'm' ? new MouseEvent(t, o) : new PointerEvent(t, o)); }
ev('pointerdown'); ev('pointerup'); ev('pointerdown'); ev('pointerup'); ev('dblclick', 'm');
var s2 = M.sim('nbr'); var u = s2.ids.indexOf(i); r.pinned = u >= 0 ? (s2.fixed[u] & 1) : -1;
// ui#7: the cos < 0 switch: push, re-heated
document.querySelector("#pane-nbr [data-k='opp1']").click();
var s3 = M.sim('nbr'); r.opposite = s3.opposite; r.alpha = s3.alpha; r.moving = s3.moving;
r.colours = [M.cosColour(0), M.cosColour(0.5), M.cosColour(-0.5), M.cosColour(null)];
M.tab('nodal'); M.selectCol(M.colOf(0));
var t = M.panel(); r.panel_len = t.length;
var ix = t.indexOf('Cross-reference'), ip = t.indexOf('Partners, by relations rank');
r.xref_after = ix > ip && ip >= 0; r.kofn = /\d+ of [\d,]+|all [\d,]+/.test(t);
M.tab('help'); r.has_spread = M.hasSpread(); M.spread(1); var p1 = M.positions().x.slice(0, 50); M.spread(0);
var p0 = M.positions().x.slice(0, 50);
r.spread_moves = !r.has_spread || p0.some(function (v, k) { return Math.abs(v - p1[k]) > 1e-6; }); M.spread(1);
r.edges = M.data.edges.col_a.length;
M.tab('tour'); r.tour = M.tour().n; M.tab('mod'); r.mod = M.sim('mod').n; M.tab('all'); r.all = M.sim('all').n;
r.help = M.help().length;
M.extra('dd', M.data.dd.dd[0]); r.dd = M.panel().length; M.extra('line', M.data.lines_meta.line[0]);
r.line = M.panel().length;
"""


def browser(ctx):
    out = _need_map(ctx)
    br = _browser()
    if br is None:
        raise H.Skip("no browser: playwright is not installed and no Chrome or Chromium binary was found")
    r = _browser_probe(os.path.join(out, "map", "gene_map.html"), BROWSER_JS, 2500)
    probs = []
    if r.get("errs") or r.get("exc"):
        probs.append(f"script errors {r.get('errs')} {r.get('exc')}")
    if r.get("pinned") != 1:
        probs.append(f"ui#6: double-click did not pin (fixed bit {r.get('pinned')})")
    if r.get("opposite") != "repel" or not r.get("moving"):
        probs.append(f"ui#7: switch gave {r.get('opposite')}, moving {r.get('moving')}")
    if r.get("colours") != ["#999999", "#1f77b4", "#ff7f0e", "#999999"]:
        probs.append(f"cos colours {r.get('colours')}")
    if not r.get("spread_moves"):
        probs.append("Spread 0 and 1 give the same positions")
    if not r.get("xref_after") or not r.get("kofn"):
        probs.append(f"panel: xref after numbers {r.get('xref_after')}, k of N {r.get('kofn')}")
    return not probs, (f"{br[0]}: no script error; pin, cos < 0 push, colours, panel order; tabs nbr {r.get('nbr_n')}, "
                       f"tour {r.get('tour')}, module {r.get('mod')}, all {r.get('all')} tokens") if not probs \
        else "; ".join(probs)


# ----------------------------------------------------------------------------- source checks
ALLOWED_NUMBER_TEXT = ("1.6", "2D", "0.5 + 0.6", "1 hop", "0, 1, 2", "half_rule_code 2", "half_rule_code >= 1",
                       "arm_code 1", "arm_code −1", "0 (", "module 0", "0 modules", "0 drawn tokens", "0 of 0",
                       "0 tour rows", "x 100", "1: the selected token", "2: also", "3, 4:", "Spread 0 / 1", "0: the",
                       "1: the spread", "-D tour", "2 same sign", "1 one half", "0 neither", "% of the first",
                       "100", "-3", "3e")


def _js_strings(src):
    """The string literals of the page script (quotes ' and "), with their text; comments, template literals and
    regular expression literals skipped."""
    res, i, n, prev = [], 0, len(src), ""
    while i < n:
        ch = src[i]
        if ch in "'\"`":
            j = i + 1
            while j < n and src[j] != ch:
                j += 2 if src[j] == "\\" else 1
            if ch != "`":
                res.append(src[i + 1:j])
            i = j + 1
            prev = ch
            continue
        if src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i)
            i = n if j < 0 else j + 2
            continue
        if ch == "/" and (prev == "" or prev in "(,=:[!&|?{};+-*%<>~^"):
            j, cls = i + 1, False
            while j < n and src[j] != "\n":
                c = src[j]
                if c == "\\":
                    j += 2
                    continue
                if c == "[":
                    cls = True
                elif c == "]":
                    cls = False
                elif c == "/" and not cls:
                    break
                j += 1
            i = j + 1
            prev = "/"
            continue
        if not ch.isspace():
            prev = ch
        i += 1
    return res


def no_literal_rules(ctx):
    tpl = _HM()._TEMPLATE
    i = tpl.index('<script>\n"use strict";')
    js = tpl[i:tpl.rindex("</script>")]
    probs, n = [], 0
    for s in _js_strings(js):
        if not re.search(r"[A-Za-z]{3}", s):
            continue                                    # selectors, colours, HTML attribute values
        t = re.sub(r"<[^>]*>", " ", s)                  # tags and their attributes (sizes, styles)
        t = re.sub(r"[\w-]+='[^']*'", " ", t)           # attributes of a tag split over two literals
        t = re.sub(r"rgba?\([^)]*\)", " ", t)            # colours
        t = re.sub(r"&#?\w+;", " ", t)
        for a in ALLOWED_NUMBER_TEXT:
            t = t.replace(a, " ")
        t = re.sub(r"\b(?:axis|col|dd|line|M|tokens?|map_\w+|part_NN|R15|R\d+|A\d)\b", " ", t)
        n += 1
        # 0, 1 and 2 as definitions (signs at 0, codes -1 / 0 / 1 / 2, 1 - cos, ^2, depth and rank texts) are allowed;
        # a list size, cut or threshold is any other number
        m = next((x for x in re.finditer(r"(?<![\w.#-])\d+(?:\.\d+)?(?![\w])", t) if x.group(0) not in ("0", "1", "2")),
                 None)
        if m:
            probs.append(f"{m.group(0)!r} in {s[:80]!r}")
    return not probs, f"{n} text literals, no number outside the stamp's parameters and recorded rules" \
        if not probs else f"{len(probs)}: " + "; ".join(probs[:8])


def deprecated(ctx):
    HM = _HM()
    probs = []
    for name in HM.DEPRECATED:
        v = getattr(HM, name)
        if callable(v):
            try:
                v("x", 5) if name == "_snippet" else v()
            except TypeError:
                pass
    if HM.selective_by_line("x") != {} or HM.N_DIR != 0 or "tm-data" not in HM.render({"stamp": {}}):
        probs.append("legacy names are not neutral")
    if HM._snippet("abc def", 5) != "abc d":
        probs.append("_snippet")
    return not probs, f"{len(HM.DEPRECATED)} legacy names served (selective_by_line {{}}, N_DIR 0); render" \
        if not probs else "; ".join(probs)


def no_banned_words(ctx):
    from tahoemap import common
    probs, n = [], 0
    for rel in OWNED_SOURCES + ("tests/test_map.py",):
        src = open(os.path.join(REPO, *rel.split("/")), encoding="utf-8").read()
        if rel == "tests/test_map.py":
            continue
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                hits = common.banned_hits(node.value)
                if hits:
                    probs.append(f"{rel}:{getattr(node, 'lineno', 0)}: {hits[0][0]}")
        n += 1
    if ctx.out and os.path.isfile(os.path.join(ctx.out, "map", "gene_map.html")):
        for p in [os.path.join(ctx.out, "map", "gene_map.html")] + \
                sorted(glob.glob(os.path.join(ctx.out, "map", "gene_map_data", "part_*.js"))):
            hits = common.banned_hits(open(p, encoding="utf-8").read())
            n += 1
            if hits:
                probs.append(f"{os.path.relpath(p, ctx.out)}: {hits[0][0]}")
    return not probs, f"{n} sources and page files, 0 hits (xref.js holds source text as stored: role xref)" \
        if not probs else "; ".join(probs[:8])


CHECKS = (data_block, every_token, no_layout, caps, tie_keys, absent_values, flagged_lists, values, twins, flag_text,
          module_names, parts, no_mmaps_open, browser, no_literal_rules, deprecated, no_banned_words)


def run(ctx, only=None):
    """[(check name, value)] for the runner (statuses by tests/_helpers.to_status)."""
    res = []
    for fn in CHECKS:
        if only and fn.__name__ not in only:
            continue
        try:
            val = fn(ctx)
        except H.Skip as e:
            val = ("skip", e.reason)
        except H.BLOCK_ERRORS as e:  # noqa: BLE001
            val = e
        res.append((fn.__name__, val))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None, help="a finished fixture output (default <W>/out_seed<S>)")
    ap.add_argument("--data", default=None, help="its data folder (default <W>/data_seed<S>)")
    ap.add_argument("--only", default=None, help="comma-separated check names")
    a = ap.parse_args()
    work = H.workdir_from(a.workdir)
    data = a.data or os.path.join(work, f"data_seed{a.seed}")
    out = a.out or os.path.join(work, f"out_seed{a.seed}")
    ctx = H.Ctx(REPO, work, a.seed, data, out if os.path.isdir(os.path.join(out, "stages")) else "", {}, False,
                landed=set(H.landed_packages() or ()))
    t0 = time.time()
    n = {}
    for name, val in run(ctx, set(a.only.split(",")) if a.only else None):
        st, det = H.to_status(f"test_map::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_map", f"test_map::{name}", st, det, 0.0, package="map"))
    print(f"\ntest_map: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
