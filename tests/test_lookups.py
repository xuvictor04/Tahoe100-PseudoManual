#!/usr/bin/env python3
"""test_lookups.py - the rules of the look-ups (tahoemap/query.py; 70-surfaces 5, 8.1).

    python tests/test_lookups.py [--workdir W] [--seed 0] [--out OUT] [--data DATA] [--inert OUT2] [--only a,b]

Runs on the seed-0 fixture output of tests/run_tests.py (<W>/out_seed0 and <W>/data_seed0) and on small frames.
Entities are the planted ones of the truth file, by key (tests/_helpers.Planted), never fixed names (TESTS-43):
every_command (each command on planted keys and on their current labels: exit 0, the head line, k-of-N lines; a name
of several tokens exits 2 listing every match; an unknown name exits 1), values_exact (--json numbers of G3 / G4,
P1 / P2, P4, G8 equal their source cells to the float32 bit), pair_equals_relations (stored pairs printed bit-equal;
relations' functions reproduce every stored row of the planted tokens: cos, halves, fdr, half_rule_code, rank),
signature_null (decile pools of the query tokens, no repeat in a set, the query tokens never drawn, the seed from the
sorted keys whatever the name order; s, p and their twins s_unscaled, p_unscaled (DD_z_unscaled, the same null sets)
and --lines s_line, s_line_unscaled recomputed by a direct loop; a set short of its size by an undersized decile pool
gives a NaN null, p NaN without a finite null), columns_named_when_dropped (a narrow
terminal: every column shown or named under its table; a value and its twins shown or left out together; --wide
drops none; text cut with k of N characters), ties
(the look-ups' own orders: value then key, NaN last; equal values share a rank), writes_nothing (OUT tree before and
after every command), top_all (--top all: every list prints all N), caps (k of N text; the first k rows of the
declared order; --top 3; the shown keys identical on an inert random:1 output when given), computed_lists (a list
computed on display names no file in its k-of-N line and says '--top all lists every ...' when rows are left out),
similar (P6 rows = the
stored rows by rank, N = of_n), line_sel_z (L5 rows = tables/drug_line_response sel_z by value), console_replace (a
console that cannot encode a character: '?' and the count on the last line), no_banned_words (look-up texts without
their cross-reference blocks, and the owned sources), legend_complete (every flag id shown in a table, under a
comparisons row or a cross-reference block has one legend line), json_output, no_mmaps_open, peak_real_width (an
output at G = 62,713 tokens and L = 50 lines, legacy layout: gene, drug, line at D = 60, pair and signature at
D = 1,132, the signature with 3 + 1 and with 200 + 200 tokens and --lines: below 15 s and 0.7 GB; 70-surfaces 5.4).
"""
import argparse
import ast
import contextlib
import hashlib
import importlib
import io
import json
import os
import re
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

TEST = {"package": "lookups", "kind": "unit", "required": "land"}

OWNED_SOURCES = ("tahoemap/query.py", "tahoemap/schema_parts/lookups.py")
KN_RE = re.compile(r"^(all [\d,]+|[\d,]+ of [\d,]+( \(all: [^)]+\))?)(, [\d,]+ NaN)?( \(\+\d+ tied with row \d+\))?$")
LOOKUP_S, PEAK_GB = 15.0, 0.7                     # 70-surfaces 5.4
WIDE = {"G": 62713, "L": 50, "D": 60, "TOP": 10, "K": 32}
SIG_D = 1132                                      # REAL_DIMS drug-doses for the signature and pair fixture
FORM = {"gene": "col", "drug": "drug", "dd": "dd", "line": "line"}
INERT_OUT = None                                  # --inert: an inert random:1 output of the same data (caps)


def _Q():
    return importlib.import_module("tahoemap.query")


def _S():
    return importlib.import_module("tahoemap.surfaces")


def _need_out(ctx):
    if not ctx.out or not os.path.isdir(os.path.join(ctx.out, "stages")):
        raise H.Skip("no fixture output (run tests/run_tests.py --seed 0 first)")
    return ctx.out


def _planted(ctx):
    """{kind: [keys]} of the planted genes, drugs, drug-doses and lines of the truth (by key)."""
    pl = H.Planted(ctx.data, ctx.out)
    ent = pl.truth.get("entities", {})
    got = {"gene": set(), "drug": set(), "dd": set(), "line": set()}
    for e in ent.values():
        for kind, ids in (("gene", [int(g) for g in e.get("genes", [])]),
                          ("drug", [str(d) for d in e.get("drugs", [])]),
                          ("dd", [(str(d), float(c)) for d, c in e.get("dd", [])]),
                          ("line", [str(x) for x in e.get("lines", [])])):
            for i in ids:
                try:
                    got[kind].add(pl.key(kind, i))
                except KeyError:
                    pass
    return {k: sorted(v) for k, v in got.items()}


def _ns(command, names, **kw):
    import argparse as ap
    d = {"command": command, "names": [str(x) for x in names], "top": None, "json": False, "wide": True,
         "single_lines": False, "up": None, "down": None, "lines": False}
    d.update(kw)
    return ap.Namespace(**d)


def _run(out, command, names, **kw):
    """(code, text) of one look-up in this process (query.run: nothing printed, nothing written)."""
    return _Q().run(out, command, names, _ns(command, names, **kw))


def _cli(argv, env=None):
    e = dict(os.environ)
    e["PYTHONPATH"] = REPO + os.pathsep + e.get("PYTHONPATH", "")
    if env:
        e.update(env)
    return subprocess.run([sys.executable, "-m", "tahoemap", *argv], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=REPO, env=e, timeout=600)


def _sections(text):
    """[(title, k-of-N line, [table lines])] of a look-up text: per '## ' heading its first k-of-N line (numeric
    sections: right under the title; cross-reference blocks: under the table) and its pipe-table lines."""
    lines = text.split("\n")
    res, i = [], 0
    while i < len(lines):
        if lines[i].startswith("## "):
            title = lines[i][3:]
            k = i + 1
            body = []
            while k < len(lines) and not lines[k].startswith("## "):
                body.append(lines[k])
                k += 1
            kn = next((x for x in body if KN_RE.match(x) or x.startswith("0 of 0 rows: ")), "")
            tab, started = [], False
            for x in body:                       # the first contiguous run of table lines
                if x.startswith("|"):
                    tab.append(x)
                    started = True
                elif started:
                    break
            res.append((title, kn, tab))
            i = k
        else:
            i += 1
    return res


def _table(tab):
    """A pipe table as a DataFrame of strings (header, then rows; the separator line dropped)."""
    if len(tab) < 2:
        return pd.DataFrame()
    head = [c.strip() for c in tab[0].strip().strip("|").split("|")]
    rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in tab[2:]]
    return pd.DataFrame(rows, columns=head)


def _kn(kn):
    """(k, N) of a k-of-N line ('all N' gives k = N); None for '0 of 0 rows: ...'."""
    m = re.match(r"^all ([\d,]+)", kn)
    if m:
        v = int(m.group(1).replace(",", ""))
        return v, v
    m = re.match(r"^([\d,]+) of ([\d,]+)", kn)
    if m and "rows:" not in kn:
        return int(m.group(1).replace(",", "")), int(m.group(2).replace(",", ""))
    return None


def _commands(ctx, pick_all=False):
    """[(command id, command, names, kwargs)] on planted keys (one entity per kind unless pick_all)."""
    out = _need_out(ctx)
    p = _planted(ctx)
    genes = p["gene"]
    if not genes:
        raise H.Skip("the truth names no planted gene")
    cmds = []
    many = {"gene": 10, "drug": 6, "line": 6, "dd": 4}
    for kind in ("gene", "drug", "line"):
        for k in (p[kind][:many[kind]] if pick_all else p[kind][:1]):
            cmds.append((f"{kind} {FORM[kind]}:{k}", kind, [f"{FORM[kind]}:{k}"], {}))
    for dd in (p["dd"][:many["dd"]] if pick_all else p["dd"][:1]):
        cmds.append((f"drug dd:{dd}", "drug", [f"dd:{dd}"], {}))
        cmds.append((f"similar dd:{dd}", "similar", [f"dd:{dd}"], {}))
    if p["drug"]:
        cmds.append((f"similar drug:{p['drug'][0]}", "similar", [f"drug:{p['drug'][0]}"], {}))
    if len(genes) >= 2:
        cmds.append(("pair", "pair", [f"col:{genes[0]}", f"col:{genes[1]}"], {}))
    if len(genes) >= 3:
        cmds.append(("signature", "signature", [], {"up": ",".join(f"col:{g}" for g in genes[:2]),
                                                    "down": f"col:{genes[2]}"}))
        cmds.append(("signature --lines", "signature", [], {"up": f"col:{genes[0]}", "lines": True}))
    m = _a_module(out)
    if m is not None:
        cmds.append((f"module {m}", "module", [str(m)], {}))
    cmds.append(("gene --single-lines", "gene", [f"col:{genes[0]}"], {"single_lines": True}))
    return cmds


def _a_module(out):
    p = os.path.join(out, "graph", "modules.parquet")
    if not os.path.exists(p):
        return None
    m = pd.read_parquet(p, columns=["module"])["module"].astype(int).tolist()
    return m[0] if m else None


_MEMO = {}


def _text(out, command, names, **kw):
    key = (out, command, tuple(names), tuple(sorted((k, str(v)) for k, v in kw.items())))
    if key not in _MEMO:
        _MEMO[key] = _run(out, command, names, **kw)
    return _MEMO[key]


# ----------------------------------------------------------------------------- checks
def every_command(ctx):
    """Each command on planted keys (and on the planted entities' current labels): exit 0, the head line, a valid
    k-of-N line under every section; a symbol of several tokens lists every match and exits 2; an unknown name exits
    1 (TESTS-43, -136; LOOKUPS-EXPLORER-18, -19)."""
    out = _need_out(ctx)
    bad, n = [], 0
    for cid, cmd, names, kw in _commands(ctx, pick_all=True):
        code, text = _text(out, cmd, names, **kw)
        n += 1
        secs = _sections(text)
        kn_bad = [t for t, kn, _tab in secs if not (KN_RE.match(kn) or kn.startswith("0 of 0 rows: "))]
        if code != 0 or not text.startswith("# ") or not secs or kn_bad or "Traceback" in text:
            bad.append(f"{cid}: exit {code}, {len(secs)} sections, bad k-of-N {kn_bad[:2]}")
    pl = H.Planted(ctx.data, ctx.out)
    p = _planted(ctx)
    S = _S()
    labs = []
    for kind in ("gene", "drug", "line"):
        if p[kind]:
            k = p[kind][0]
            lab = str(S.labels_for(out, kind, [k]).iloc[0])
            ks = S.resolve(out, kind, lab)
            code, text = _run(out, kind, [lab])
            want = 0 if len(ks) == 1 else 2
            labs.append(f"{kind} '{lab}': exit {code} ({len(ks)} matches)")
            if code != want or (want == 2 and f"{len(ks)} matches" not in text):
                bad.append(f"{kind} by label '{lab}': exit {code}, {len(ks)} matches")
    g = S._frame(out, "gene")
    dup = g[g["symbol"].astype(str).duplicated(keep=False) & (g["symbol"].astype(str) != "")]
    if len(dup):
        sym = str(dup["symbol"].iloc[0])
        nk = int((g["symbol"].astype(str) == sym).sum())
        code, text = _run(out, "gene", [sym])
        code_all, text_all = _run(out, "gene", [sym], top="all")
        rows = len(_table(_sections(text_all)[0][2])) if _sections(text_all) else -1
        labs.append(f"symbol '{sym}' of {nk} tokens: exit {code}, {rows} rows with --top all")
        if code != 2 or code_all != 2 or rows != nk:
            bad.append(f"symbol '{sym}' of {nk} tokens: exit {code}, --top all rows {rows}")
    ks3 = S._frame(out, "gene")["col"].astype(int).tolist()[:3]
    ctext = _Q()._candidates_text(out, "gene", "x", ks3, 2)
    labs.append(f"3 candidates with n = 2: {'2 of 3' in ctext}")
    if not ctext.startswith("3 matches for gene 'x'") or "2 of 3" not in ctext or f"col:{ks3[0]}" not in ctext:
        bad.append(f"candidate list {ctext[:80]!r}")
    code, text = _run(out, "gene", ["no-such-token-name-0"])
    code_l, text_l = _run(out, "line", ["no-such-line-name-0"])
    if code != 1 or code_l != 1 or "lines" not in text_l.lower():
        bad.append(f"unknown names: gene exit {code}, line exit {code_l}")
    del pl
    return not bad, f"{n} commands on planted keys, {len(bad)} problems {bad[:3]}; by label: {'; '.join(labs)}"


def _json(out, command, names, **kw):
    code, text = _text(out, command, names, json=True, **kw)
    if code != 0:
        raise AssertionError(f"{command} {names}: exit {code}: {text[:200]}")
    return json.loads(text)


def _f32_equal(json_v, src):
    S = _S()
    a = np.float32(S.json_number(json_v))
    b = np.float32(src)
    return (np.isnan(a) and np.isnan(b)) or a == b


def values_exact(ctx):
    """--json numbers equal their source cells to the float32 bit: G3 / G4 z and lfc (tables/gene_dd), P1 / P2 z
    (atlas/effects/DD_z row dd), P4 sel_z (tables/drug_line_response), G8 cos and fdr (relations)."""
    out = _need_out(ctx)
    p = _planted(ctx)
    col, dd = p["gene"][0], (p["dd"] or [0])[0]
    checked, bad = 0, []
    js = _json(out, "gene", [f"col:{col}"])
    gdd = pd.read_parquet(os.path.join(out, "tables", "gene_dd.parquet"), filters=[("col", "==", col)])
    gdd = gdd.set_index("dd")
    rel = pd.read_parquet(os.path.join(out, "relations", "gene_relations.parquet"), filters=[("col_a", "==", col)])
    rel = rel.set_index("col_b")
    for s in js["sections"]:
        if s["id"] in ("G3", "G4"):
            for r in s["rows"]:
                for c in ("z", "lfc", "z_unscaled", "lfc_W0"):
                    checked += 1
                    if not _f32_equal(r[c], gdd.loc[int(r["dd"]), c]):
                        bad.append(f"{s['id']} dd {r['dd']} {c}")
        if s["id"] == "G8":
            for r in s["rows"]:
                for c in ("cos", "fdr"):
                    checked += 1
                    if not _f32_equal(r[c], rel.loc[int(r["col_b"]), c]):
                        bad.append(f"G8 col_b {r['col_b']} {c}")
    js = _json(out, "drug", [f"dd:{dd}"])
    S = _S()
    z = S.array_rows(out, "atlas/effects/DD_z.npy", rows=dd)
    dlr = pd.read_parquet(os.path.join(out, "tables", "drug_line_response.parquet"), filters=[("dd", "==", dd)])
    dlr = dlr.set_index("line")
    for s in js["sections"]:
        if s["id"] in ("P1", "P2"):
            for r in s["rows"]:
                checked += 1
                if not _f32_equal(r["z"], z[int(r["col"])]):
                    bad.append(f"{s['id']} col {r['col']} z")
        if s["id"] == "P4" and "sel_z" in (s["columns"] or []):
            for r in s["rows"]:
                checked += 1
                if not _f32_equal(r["sel_z"], dlr.loc[int(r["line"]), "sel_z"]):
                    bad.append(f"P4 line {r['line']} sel_z")
    return checked > 0 and not bad, f"{checked} values compared, {len(bad)} differ {bad[:4]}"


def pair_equals_relations(ctx):
    """The pair look-up prints the stored relations rows of (a, b) and (b, a) bit-equal (LOOKUPS-EXPLORER-59); for
    every stored row of the planted tokens, query._computed_pair (relations.pair_cos, relations._half_values) gives
    the stored cos, half cosines, fdr, same_sign_halves and half_rule_code, and rank_among_a <= rank <=
    rank_among_a + n_tied."""
    out = _need_out(ctx)
    Q = _Q()
    genes = _planted(ctx)["gene"]
    rel = pd.read_parquet(os.path.join(out, "relations", "gene_relations.parquet"),
                          filters=[("col_a", "in", genes[:6])])
    n_rows, bad = 0, []
    for r in rel.itertuples():
        c = Q._computed_pair(out, int(r.col_a), int(r.col_b)).iloc[0]
        n_rows += 1
        eq = (c.cos == r.cos and c.cos_half1 == r.cos_half1 and c.cos_half2 == r.cos_half2 and
              ((c.fdr == r.fdr) or (np.isnan(c.fdr) and np.isnan(r.fdr))) and int(c.half_rule_code) ==
              int(r.half_rule_code) and bool(c.same_sign_halves) == bool(r.same_sign_halves) and
              c.rank_among_a <= r.rank <= c.rank_among_a + c.n_tied and int(c.of_n) == int(r.of_n))
        if not eq:
            bad.append(f"({r.col_a}, {r.col_b})")
    a, b = int(rel["col_a"].iloc[0]), int(rel["col_b"].iloc[0])
    js = _json(out, "pair", [f"col:{a}", f"col:{b}"])
    stored = [s for s in js["sections"] if s["id"] == "G8"][0]["rows"]
    n_cells = 0
    for row in stored:
        src = rel[(rel["col_a"] == row["col_a"]) & (rel["col_b"] == row["col_b"])]
        if not len(src):
            src = pd.read_parquet(os.path.join(out, "relations", "gene_relations.parquet"),
                                  filters=[("col_a", "==", int(row["col_a"]))])
            src = src[src["col_b"] == row["col_b"]]
        for c in ("cos", "fdr", "z_gene", "z_ba", "cos_half1", "cos_half2", "specificity"):
            n_cells += 1
            if not _f32_equal(row[c], src[c].iloc[0]):
                bad.append(f"pair ({row['col_a']}, {row['col_b']}) {c}")
        for c in ("rank", "rank_ba", "half_rule_code", "mutual_rank"):
            n_cells += 1
            if int(row[c]) != int(src[c].iloc[0]):
                bad.append(f"pair ({row['col_a']}, {row['col_b']}) {c}")
    return n_rows > 0 and len(stored) == 2 and not bad, (f"{n_rows} stored rows reproduced by relations' functions; "
                                                          f"pair ({a}, {b}): {len(stored)} rows, {n_cells} cells "
                                                          f"bit-equal; {len(bad)} problems {bad[:4]}")


def signature_null(ctx):
    """The null of 5.3 (LOOKUPS-EXPLORER-67, -68, -72): each null member lies in the pooled_cpm decile of its query
    token, no token repeats inside a set, no query token is drawn, the draws depend only on the sorted keys (a
    reordered query gives the same sets); s, p of the look-up equal a direct recomputation (float64 loop over the
    null sets); the seed is keys.label_free_seed('query.signature', *sorted(up), -1, *sorted(down))."""
    out = _need_out(ctx)
    Q = _Q()
    S = _S()
    from tahoemap import keys
    genes = _planted(ctx)["gene"]
    if len(genes) < 3:
        raise H.Skip("fewer than 3 planted genes")
    up, dn = genes[:2], genes[2:3]
    g = pd.read_parquet(os.path.join(out, "tables", "genes.parquet"), columns=["col", "pooled_cpm"])
    G = len(S._genes(out))
    cpm = np.full(G, np.nan)
    cpm[g["col"].to_numpy()] = g["pooled_cpm"].to_numpy(np.float64)
    dec = Q.deciles(cpm, np.arange(G))
    counts = np.bincount(dec[dec >= 0], minlength=10)
    seed = keys.label_free_seed("query.signature", *sorted(up), -1, *sorted(dn))
    Iu, Id = Q.null_sets(dec, up, dn, 200, seed)
    Iu2, Id2 = Q.null_sets(dec, list(reversed(up)), dn, 200, seed)
    bad = []
    allI = np.c_[Iu, Id]
    q = up + dn
    for j in range(allI.shape[0]):
        row = allI[j]
        if len(set(row.tolist())) != len(row):
            bad.append(f"set {j} repeats a token")
            break
        if set(row.tolist()) & set(q):
            bad.append(f"set {j} draws a query token")
            break
        if any(dec[row[i]] != dec[q[i]] for i in range(len(q))):
            bad.append(f"set {j} leaves a decile")
            break
    # a reversed name order: the same sets up to the order of the up members
    if not np.array_equal(np.sort(Iu, axis=1), np.sort(Iu2, axis=1)) and dec[up[0]] == dec[up[1]]:
        bad.append("reordered query gives other sets")
    js = _json(out, "signature", [], up=",".join(f"col:{c}" for c in up), down=f"col:{dn[0]}")
    secs = {s["id"]: s for s in js["sections"]}
    n_null = int(Q.param("sig_null"))
    clip = float(Q.param("sig_clip"))
    Iu, Id = Q.null_sets(dec, up, dn, n_null, seed)
    sg = [s for s in js["sections"] if s["id"] == "SG"]
    checked = 0
    # s, p on DD_z and their twins s_unscaled, p_unscaled on DD_z_unscaled with the same null sets (D1, R9)
    for tag, rel in (("", "atlas/effects/DD_z.npy"), ("_unscaled", "atlas/effects/DD_z_unscaled.npy")):
        if not os.path.exists(os.path.join(out, rel)):
            bad.append(f"{rel} not in the fixture")
            continue
        Z = np.clip(S.array_rows(out, rel).astype(np.float64), -clip, clip)

        def score(cu, cd, d):
            a = Z[d, cu]
            b = Z[d, cd]
            a, b = a[np.isfinite(a)], b[np.isfinite(b)]
            return (a.mean() if len(a) else 0.0) - (b.mean() if len(b) else 0.0)
        for sec in sg:
            for r in sec["rows"][:3]:
                d = int(r["dd"])
                s = score(up, dn, d)
                null = np.array([score(Iu[j], Id[j], d) for j in range(n_null)])
                if s > 0:
                    p = (1 + np.sum(null >= s)) / (1 + n_null)
                else:
                    p = (1 + np.sum(null <= s)) / (1 + n_null)
                checked += 1
                if not (np.isclose(S.json_number(r["s" + tag]), s, rtol=1e-9, atol=1e-12) and
                        np.isclose(S.json_number(r["p" + tag]), p, rtol=1e-12)):
                    bad.append(f"dd {d}: s{tag} {r['s' + tag]} vs {s}, p{tag} {r['p' + tag]} vs {p}")
    # --lines: s_line on tensor/DDL_z and its twin s_line_unscaled on tensor/DDL_z_unscaled, recomputed
    jl = _json(out, "signature", [], up=",".join(f"col:{c}" for c in up), down=f"col:{dn[0]}", lines=True)
    sl = [r for s in jl["sections"] if s["id"] == "SL" for r in s["rows"]]
    for tag, rel in (("", "tensor/DDL_z.npy"), ("_unscaled", "tensor/DDL_z_unscaled.npy")):
        if not os.path.exists(os.path.join(out, rel)):
            bad.append(f"{rel} not in the fixture")
            continue
        X = np.clip(S.array_rows(out, rel, rows=np.asarray(up + dn)).astype(np.float64), -clip, clip)
        for r in sl[:6]:
            d, li = int(r["dd"]), int(r["line"])
            want = X[:len(up), d, li].mean() - X[len(up):, d, li].mean()
            checked += 1
            if "s_line" + tag not in r or not np.isclose(S.json_number(r["s_line" + tag]), want, rtol=1e-9,
                                                         atol=1e-12):
                bad.append(f"line {li} dd {d}: s_line{tag} {r.get('s_line' + tag)} vs {want}")
    del secs
    # an undersized decile pool (3 tokens, 2 of them query tokens): every set short of its size has a NaN null
    dec_t = np.array([0] * 20 + [1] * 3)
    tu, td = Q.null_sets(dec_t, [0, 1, 20, 21], [], 5, 123)
    zt = np.random.default_rng(1).standard_normal((4, 23)).astype(np.float32)
    nt = Q.null_scores(zt, tu, td)
    pt, nft = Q.p_values(np.ones(4), nt)
    if not ((tu[:, 2:] == -1).all() and np.isnan(nt).all() and np.isnan(pt).all() and (nft == 0).all()):
        bad.append(f"undersized pool: sets {tu[0].tolist()}, {int(np.isfinite(nt).sum())} finite nulls, p {pt[:2]}")
    tu2, td2 = Q.null_sets(dec_t, [0, 1], [20], 5, 123)
    if not np.isfinite(Q.null_scores(zt, tu2, td2)).all():
        bad.append("a pool large enough gives NaN nulls")
    return checked > 0 and not bad, (f"deciles {counts.tolist()}; 200 sets checked (decile, no repeat, no query "
                                     f"token); seed {seed}; {checked} rows recomputed; undersized pool: NaN nulls, "
                                     f"p NaN; {len(bad)} problems {bad[:3]}")


def columns_named_when_dropped(ctx):
    """A narrow terminal (width 70, not --wide): every column of each section is shown or named on the 'columns left
    out for width' line under its table; a value and its twins (FileSpec twin_of, or the value's name plus a twin
    mark: _unscaled, _uncorrected, _unclipped, _with_broad, _W0) are shown or left out together on the sections of
    every command at widths 70 and 120 (R9, D1); a text cell over CELL_MAX characters ends with '... (k of N
    characters)'; with --wide no column is left out (LOOKUPS-EXPLORER-07, -08)."""
    out = _need_out(ctx)
    Q = _Q()
    S = _S()
    col = _planted(ctx)["gene"][0]
    secs = S.gene_sections(out, col, Q._sizes(5))
    bad, n_drop, n_secs = [], 0, 0
    for s in secs:
        if s.absent or s.sid == "C" or not len(s.rows.columns):
            continue
        n_secs += 1
        nar = Q._narrow(s, 70)
        shown = list(nar.rows.columns)
        m = re.search(r"(\d+) of (\d+) columns left out for width: (.*); --wide shows them", nar.note or "")
        dropped = [x.strip() for x in m.group(3).split(",")] if m else []
        n_drop += len(dropped)
        if sorted(map(str, shown + dropped)) != sorted(map(str, s.rows.columns)):
            bad.append(f"{s.title}: shown {len(shown)} + named {len(dropped)} != {len(s.rows.columns)}")
        if m and (int(m.group(1)) != len(dropped) or int(m.group(2)) != len(s.rows.columns)):
            bad.append(f"{s.title}: counts {m.group(0)}")
    # R9 / D1: a kept column keeps its twins (declared twin_of, or its name plus a twin mark), on every command's
    # sections at widths 70 and 120
    from tahoemap import schema
    marks = ("_unscaled", "_uncorrected", "_unclipped", "_with_broad", "_W0")
    n_twin, n_cmd = 0, 0
    for cid, cmd, names, kw in _commands(ctx):
        n_cmd += 1
        for _h, _rec, csecs in Q.COMMANDS[cmd](out, names, _ns(cmd, names, **kw), 5):
            for s0 in csecs:
                s1 = Q._flag_headers(Q._tie_groups(out, s0))
                if s1.absent or s1.sid == "C" or not isinstance(s1.rows, pd.DataFrame) or not len(s1.rows.columns):
                    continue
                cols = [str(c) for c in s1.rows.columns]
                tw = {(c, c + m) for c in cols for m in marks if c + m in cols}
                tw |= {(c, t) for t in cols for m in marks if m in t and t.replace(m, "") in cols
                       for c in [t.replace(m, "")] if c != t}
                try:
                    spec = schema.spec_for(s1.path) if s1.path else None
                except Exception:  # noqa: BLE001 - no FileSpec: the names only
                    spec = None
                tw |= {(c.twin_of, c.name) for c in (spec.columns if spec is not None else ())
                       if c.twin_of and c.name in cols and c.twin_of in cols}
                for width in (70, 120):
                    shown = set(map(str, Q._narrow(s1, width).rows.columns))
                    for a, b in sorted(tw):
                        n_twin += 1
                        if (a in shown) != (b in shown):
                            bad.append(f"{cid} {s1.sid} width {width}: {a if a in shown else b} shown without "
                                       f"its twin {b if a in shown else a}")
    toy = S.Section(title="t", rows=pd.DataFrame({"col": [1], "text": ["x" * 100]}), k=1, n_total=1, path=None)
    cut = Q._narrow(toy, 200).rows["text"].iloc[0]
    want = "x" * Q.CELL_MAX + f"... ({Q.CELL_MAX} of 100 characters)"
    if cut != want:
        bad.append(f"text cut {cut!r}")
    text_w = Q.render(out, ["# t"], secs, True, 70)
    if "left out for width" in text_w:
        bad.append("--wide left a column out")
    return not bad and n_drop > 0, (f"{n_secs} sections at width 70: {n_drop} columns left out, each named; twins "
                                    f"kept or left out with their value: {n_twin} (value, twin) cases of {n_cmd} "
                                    f"commands at widths 70 and 120; text cut form ok: {cut == want}; {len(bad)} "
                                    f"problems {bad[:3]}")


def _check_order(df, value, key, desc, nan_last=True):
    v = pd.to_numeric(df[value], errors="coerce").to_numpy(np.float64)
    k = pd.to_numeric(df[key], errors="coerce").to_numpy(np.float64)
    for i in range(1, len(v)):
        a, b = v[i - 1], v[i]
        if np.isnan(a) and not np.isnan(b):
            return False
        if np.isnan(a) or np.isnan(b):
            continue
        if (a < b) if desc else (a > b):
            return False
        if a == b and k[i - 1] > k[i]:
            return False
    return True


def ties(ctx):
    """The look-ups' own lists follow their declared order (value, then the key ascending, NaN last; stable):
    signature rows by (p, s, dd); pair per-line r by (r desc, line); module members by (member_order, col); module
    lines by spread (desc, line); equal values share a rank ('2='); the rows of a frame with ties keep key order
    (LOOKUPS-EXPLORER-35, -45, -72)."""
    out = _need_out(ctx)
    genes = _planted(ctx)["gene"]
    bad, n = [], 0
    js = _json(out, "signature", [], up=",".join(f"col:{c}" for c in genes[:2]), down=f"col:{genes[2]}")
    for s in js["sections"]:
        if s["id"] != "SG":
            continue
        df = pd.DataFrame(s["rows"])
        desc = "score > 0" in s["title"]
        for i in range(1, len(df)):
            n += 1
            a, b = df.iloc[i - 1], df.iloc[i]
            ka = (a["p"], -a["s"] if desc else a["s"], a["dd"])
            kb = (b["p"], -b["s"] if desc else b["s"], b["dd"])
            if ka > kb:
                bad.append(f"signature row {i}")
    js = _json(out, "pair", [f"col:{genes[0]}", f"col:{genes[1]}"], top="all")
    for s in js["sections"]:
        if s["id"] == "PL":
            df = pd.DataFrame(s["rows"]).assign(r=lambda d: d["r"].map(_S().json_number))
            n += len(df)
            if not _check_order(df, "r", "line", True):
                bad.append("pair per-line order")
    m = _a_module(out)
    if m is not None:
        js = _json(out, "module", [str(m)], top="all")
        for s in js["sections"]:
            df = pd.DataFrame(s["rows"])
            if s["id"] == "G9m" and len(df):
                n += len(df)
                if not _check_order(df, "member_order", "col", False):
                    bad.append("module members order")
            if s["id"] == "ML" and "module_line_spread" in df.columns:
                n += len(df)
                if not _check_order(df.assign(v=df["module_line_spread"].map(_S().json_number)), "v", "line", True):
                    bad.append("module spread order")
    S = _S()
    toy = pd.DataFrame({"line": [3, 1, 2, 0], "v": [1.0, 2.0, 1.0, np.nan]})
    sec = S._ordered_section("t", toy, "v", "line", True, None, None)
    ranks = sec.rows["#"].tolist()
    if sec.rows["line"].tolist() != [1, 2, 3, 0] or ranks[:3] != ["1", "2=", "2="] or sec.n_nan != 1:
        bad.append(f"toy ties {sec.rows['line'].tolist()} {ranks}")
    return not bad and n > 0, f"{n} ordered rows checked; {len(bad)} problems {bad[:3]}"


def _tree_state(out):
    res = {}
    for dp, dirs, files in os.walk(out):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(dp, f)
            st = os.stat(p)
            res[os.path.relpath(p, out)] = (st.st_size, st.st_mtime_ns)
    return hashlib.sha256(json.dumps(sorted(res.items())).encode()).hexdigest(), len(res)


def writes_nothing(ctx):
    """Every look-up command (cli, with and without --json, and an unknown name) leaves the OUT tree unchanged (paths,
    sizes, modification times; CORE-134)."""
    out = _need_out(ctx)
    h0, n0 = _tree_state(out)
    codes = []
    for cid, cmd, names, kw in _commands(ctx):
        argv = [cmd, *names]
        if kw.get("up"):
            argv += ["--up", kw["up"]]
        if kw.get("down"):
            argv += ["--down", kw["down"]]
        if kw.get("lines"):
            argv += ["--lines"]
        if kw.get("single_lines"):
            argv += ["--single-lines"]
        for extra in ([], ["--json"]):
            r = _cli(argv + extra + ["--out", out])
            codes.append(r.returncode)
    r = _cli(["gene", "no-such-token-name-0", "--out", out])
    h1, n1 = _tree_state(out)
    ok = h0 == h1 and all(c == 0 for c in codes) and r.returncode == 1
    state = "unchanged" if h0 == h1 else "CHANGED"
    return ok, (f"{len(codes)} commands, exit codes {sorted(set(codes))}; unknown name exit {r.returncode}; "
                f"{n0} paths, tree {state}")


def top_all(ctx):
    """--top all: every list prints all its N rows (k == N on every k-of-N line, the table rows = N); --top 3: every
    list k = min(3, N) (CORE-128, TESTS-136)."""
    out = _need_out(ctx)
    p = _planted(ctx)
    bad, n = [], 0
    cmds = [("gene", [f"col:{p['gene'][0]}"], {}), ("line", [f"line:{p['line'][0]}"], {}) if p["line"] else None,
            ("drug", [f"dd:{p['dd'][0]}"], {}) if p["dd"] else None]
    m = _a_module(out)
    if m is not None:
        cmds.append(("module", [str(m)], {}))
    for c in [x for x in cmds if x]:
        cmd, names, kw = c
        for top in ("all", "3"):
            code, text = _text(out, cmd, names, top=top, **kw)
            for title, kn, tab in _sections(text):
                kv = _kn(kn)
                if kv is None or title.startswith("Comparisons") or "Comparisons" in title:
                    continue
                k, N = kv
                n += 1
                rows = max(0, len(tab) - 2)
                if top == "all" and (k != N or (tab and rows != N)):
                    bad.append(f"{cmd} --top all: {title}: {kn}, {rows} rows")
                if top == "3" and k > 3 and N > 3 and "one" not in title.lower():
                    if not title.startswith(("Doses", "Plates", "Token", "Drug", "Line", "Module M", "Vector",
                                             "Pooled", "Relations", "Query", "Cross-reference")):
                        bad.append(f"{cmd} --top 3: {title}: {kn}")
    return not bad and n > 0, f"{n} lists checked with --top all and --top 3; {len(bad)} problems {bad[:3]}"


def caps(ctx):
    """Every list is the first k rows of its declared order with its k of N line (R3; TESTS-227, -228): G3 rows of a
    planted token = gene_dd rows with z > 0 by (z desc, dd), first top, N = rows with z > 0; L5 of a planted line
    likewise; flags change no row: the shown keys of G3 / G4 / P1 / P2 / L4 / L5 equal those on an inert random:1
    output of the same data when one is given (--inert)."""
    out = _need_out(ctx)
    p = _planted(ctx)
    bad, n = [], 0
    for col in p["gene"][:5]:
        js = _json(out, "gene", [f"col:{col}"], top="7")
        gdd = pd.read_parquet(os.path.join(out, "tables", "gene_dd.parquet"), filters=[("col", "==", col)],
                              columns=["dd", "z"])
        for sid, sign in (("G3", 1), ("G4", -1)):
            s = [x for x in js["sections"] if x["id"] == sid][0]
            sub = gdd[(gdd["z"] > 0) if sign > 0 else (gdd["z"] < 0)]
            o = np.lexsort((sub["dd"].to_numpy(), -sign * sub["z"].to_numpy(np.float64)))
            want = sub["dd"].to_numpy()[o][:7].tolist()
            got = [int(r["dd"]) for r in s["rows"]]
            n += 1
            if got != want or s["n_total"] != len(sub) or s["k"] != min(7, len(sub)):
                bad.append(f"{sid} col {col}: {got[:3]} vs {want[:3]}, N {s['n_total']} vs {len(sub)}")
    inert = INERT_OUT
    n_inert = 0
    if inert and os.path.isdir(os.path.join(inert, "stages")):
        for col in p["gene"][:5]:
            a = _json(out, "gene", [f"col:{col}"])
            b = json.loads(_run(inert, "gene", [f"col:{col}"], json=True)[1])
            for sa, sb in zip(a["sections"], b["sections"]):
                if sa["id"] in ("G3", "G4", "G5", "G8"):
                    n_inert += 1
                    ka = [r.get("dd", r.get("line", r.get("col_b"))) for r in sa["rows"]]
                    kb = [r.get("dd", r.get("line", r.get("col_b"))) for r in sb["rows"]]
                    if ka != kb or sa["n_total"] != sb["n_total"]:
                        bad.append(f"inert: col {col} {sa['id']} keys differ")
    detail = f"; inert random:1 output: {n_inert} lists with the same keys" if inert else \
        "; no inert output given (--inert): flag inertness of the texts is test_inert --lookups"
    return not bad and n > 0, f"{n} lists equal to the first k of the declared order; {len(bad)} problems " \
                              f"{bad[:3]}{detail}"


def similar(ctx):
    """similar on a planted drug-dose: the P6 rows are the first n stored rows of embed/drug_similarity.parquet by
    (rank, other_dd), N = of_n (D - 1), n = n_similar without --top; a drug prints P6 for each dose (TESTS-143, -147,
    -148)."""
    out = _need_out(ctx)
    p = _planted(ctx)
    if not p["dd"]:
        raise H.Skip("no planted drug-dose")
    Q = _Q()
    bad, n = [], 0
    for dd in p["dd"][:4]:
        js = _json(out, "similar", [f"dd:{dd}"])
        s = [x for x in js["sections"] if x["id"] == "P6"][0]
        t = pd.read_parquet(os.path.join(out, "embed", "drug_similarity.parquet"), filters=[("dd", "==", dd)])
        t = t.sort_values(["rank", "other_dd"], kind="stable")
        want = t["other_dd"].astype(int).tolist()[:int(Q.param("n_similar"))]
        got = [int(r["other_dd"]) for r in s["rows"]]
        n += 1
        if got != want or s["n_total"] != int(t["of_n"].iloc[0]):
            bad.append(f"dd {dd}: {got[:3]} vs {want[:3]}")
    if p["drug"]:
        dr = p["drug"][0]
        js = _json(out, "similar", [f"drug:{dr}"])
        n_p6 = sum(1 for x in js["sections"] if x["id"] == "P6")
        nd = len(_S()._dds_of(out, dr))
        if n_p6 != nd:
            bad.append(f"drug {dr}: {n_p6} P6 sections for {nd} doses")
    return not bad and n > 0, f"{n} drug-doses: P6 = stored rows by rank, N = of_n; {len(bad)} problems {bad[:3]}"


def line_sel_z(ctx):
    """The line look-up's L5 rows (drug-doses by sel_z descending, then dd) equal tables/drug_line_response.parquet
    sel_z of the line read directly (TESTS-116), first n, N = D."""
    out = _need_out(ctx)
    p = _planted(ctx)
    lines = p["line"] or [0]
    bad, n = [], 0
    for line in lines[:4]:
        js = _json(out, "line", [f"line:{line}"], top="9")
        s = [x for x in js["sections"] if x["id"] == "L5"][0]
        t = pd.read_parquet(os.path.join(out, "tables", "drug_line_response.parquet"),
                            columns=["dd", "line", "sel_z"])
        t = t[t["line"] == line]
        v = t["sel_z"].to_numpy(np.float64)
        o = np.lexsort((t["dd"].to_numpy(), np.where(np.isnan(v), 0, -v), np.isnan(v)))
        want = t["dd"].to_numpy()[o][:9].tolist()
        got = [int(r["dd"]) for r in s["rows"]]
        vals_ok = all(_f32_equal(r["sel_z"], t.set_index("dd").loc[int(r["dd"]), "sel_z"]) for r in s["rows"])
        n += 1
        if got != want or not vals_ok or s["n_total"] != len(t):
            bad.append(f"line {line}: {got[:3]} vs {want[:3]}")
    return not bad and n > 0, f"{n} lines: L5 = drug_line_response sel_z by value; {len(bad)} problems {bad[:3]}"


def console_replace(ctx):
    """A console whose encoding cannot show a character: the character becomes '?' and the last line counts the
    replaced characters; an encodable text is printed unchanged with no count (LOOKUPS-EXPLORER-74, TESTS-215)."""
    Q = _Q()
    res = []
    for text in ("dose 5 \u00b5M\nend\n", "plain\n"):
        buf = io.BytesIO()
        stream = io.TextIOWrapper(buf, encoding="ascii", errors="strict")
        with contextlib.redirect_stdout(stream):
            Q._emit(text)
        stream.flush()
        res.append(buf.getvalue().decode("ascii"))
    ok = res[0].endswith("1 characters replaced (console encoding ascii)\n") and "dose 5 ?M" in res[0] and \
        res[1] == "plain\n"
    out = ctx.out if ctx.out and os.path.isdir(os.path.join(ctx.out, "stages")) else None
    extra = ""
    if out:
        p = _planted(ctx)
        r = _cli(["gene", f"col:{p['gene'][0]}", "--out", out], env={"PYTHONIOENCODING": "cp1252"})
        ok = ok and r.returncode == 0
        extra = f"; cp1252 console gene look-up exit {r.returncode}"
    same = res[1] == "plain\n"
    return ok, f"ascii console: {res[0].splitlines()[-1]!r}; encodable text unchanged: {same}{extra}"


def pipe_closed(ctx):
    """Output into a reader that went away: EPIPE and Windows' EINVAL end the look-up quietly (stdout replaced by the
    null device), any other OSError is raised (test_windows::query, WIN-QUERY-1); every path a look-up prints in a
    k-of-N line is the OUT-relative FileSpec path with '/' separators, whatever os.sep is (WIN-QUERY-3)."""
    import errno
    Q = _Q()
    res = {}
    for name, err in (("EPIPE", errno.EPIPE), ("EINVAL", errno.EINVAL), ("ENOSPC", errno.ENOSPC)):
        class Gone(io.StringIO):
            def write(self, _t, _e=err):
                raise OSError(_e, "closed")
        real = sys.stdout
        gone = Gone()
        try:
            sys.stdout = gone
            try:
                Q._emit("a line\n")
                res[name] = "quiet" if sys.stdout is not gone else "kept"
            except OSError:
                res[name] = "raised"
        finally:
            if sys.stdout is not real and sys.stdout is not gone:
                sys.stdout.close()
            sys.stdout = real
    ok = res == {"EPIPE": "quiet", "EINVAL": "quiet", "ENOSPC": "raised"}
    out = ctx.out if ctx.out and os.path.isdir(os.path.join(ctx.out, "stages")) else None
    n_paths, bad = 0, []
    if out:
        for cid, cmd, names, kw in _commands(ctx)[:4]:
            for title, kn, _tab in _sections(_text(out, cmd, names, **kw)[1]):
                m = re.search(r"\(all: ([^)]+)\)", kn)
                if m:
                    n_paths += 1
                    if "\\" in m.group(1) or os.path.isabs(m.group(1)):
                        bad.append(m.group(1))
    return ok and not bad, f"{res}; {n_paths} paths in k-of-N lines, {len(bad)} not OUT-relative with '/' {bad[:2]}"


COMPUTED_TITLES = ("Lines, by per-line Pearson r", "Lines, by mean abs module_line_z", "Drug-doses with score",
                   "Per-line score")


def computed_lists(ctx):
    """R3: a list computed on display (pair per-line r, module mean abs z, signature lists and per-line scores) has
    no file holding its N rows: its k-of-N line names no file, and with rows left out (--top 3) the section says
    '--top all lists every row' (or every drug-dose of each line)."""
    out = _need_out(ctx)
    genes = _planted(ctx)["gene"]
    if len(genes) < 3:
        raise H.Skip("fewer than 3 planted genes")
    runs = [("pair", [f"col:{genes[0]}", f"col:{genes[1]}"], {}),
            ("signature", [], {"up": f"col:{genes[0]},col:{genes[1]}", "down": f"col:{genes[2]}", "lines": True})]
    m = _a_module(out)
    if m is not None:
        runs.append(("module", [str(m)], {}))
    seen, bad = 0, []
    for cmd, names, kw in runs:
        code, text = _run(out, cmd, names, top="3", **kw)
        if code != 0:
            bad.append(f"{cmd}: exit {code}")
            continue
        parts = text.split("\n## ")
        for part in parts[1:]:
            title = part.split("\n", 1)[0]
            if not title.startswith(COMPUTED_TITLES):
                continue
            seen += 1
            kn = next((x for x in part.split("\n")[1:] if KN_RE.match(x)), "")
            k_n = _kn(kn) if kn else None
            if "(all: " in kn:
                bad.append(f"{cmd} '{title[:40]}': {kn}")
            capped = (k_n is not None and k_n[0] < k_n[1]) or re.search(r"\| \d+ of \d+ \|", part)
            if capped and "--top all lists every" not in part:
                bad.append(f"{cmd} '{title[:40]}': rows left out without '--top all lists every'")
    return seen >= 3 and not bad, f"{seen} computed lists at --top 3; {len(bad)} problems {bad[:3]}"


def _numeric_text(text):
    keep, skip = [], False
    for ln in text.split("\n"):
        if ln.startswith("## "):
            skip = ln[3:].startswith(("Cross-reference", "suite_list:"))
        if ln.startswith(("Cross-reference: ", "Definitions: ")):
            continue
        if not skip:
            keep.append(ln)
    return "\n".join(keep)


def no_banned_words(ctx):
    """R6: the look-up texts of every command (without their cross-reference blocks, which quote source text, and
    without the label cells) hold no word of common.BANNED_WORDS and no arrow or alert sign; nor do the string
    literals and docstrings of the owned sources."""
    from tahoemap import common
    bad, n = [], 0
    for rel in OWNED_SOURCES:
        with open(os.path.join(REPO, rel), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                n += 1
                hits = [m for m, _p in common.banned_hits(node.value)]
                if hits:
                    bad.append(f"{rel}:{node.lineno} {hits[:2]}")
    out = ctx.out if ctx.out and os.path.isdir(os.path.join(ctx.out, "stages")) else None
    n_text = 0
    if out:
        S = _S()
        labs = set()
        for kind in ("gene", "drug", "line"):
            f = S._frame(out, kind)
            for c in ("symbol", "label", "drug", "cell_name"):
                if c in f.columns:
                    labs |= {str(x) for x in f[c].dropna()}
        for cid, cmd, names, kw in _commands(ctx):
            code, text = _text(out, cmd, names, **kw)
            t = _numeric_text(text)
            for lab in sorted(labs, key=len, reverse=True):
                if len(lab) > 3 and lab in t:
                    t = t.replace(lab, " ")
            n_text += 1
            hits = [m for m, _p in common.banned_hits(t)]
            if hits:
                bad.append(f"{cid}: {sorted(set(hits))[:3]}")
    return not bad, f"{n} string literals of {len(OWNED_SOURCES)} sources, {n_text} look-up texts; {len(bad)} hits " \
                    f"{bad[:4]}"


FLAG_ID = re.compile(r"^[a-z][a-z0-9_]*$")


def _flag_ids_shown(text):
    """(ids shown, [legend ids]) of a look-up text: ids in the cells of a column headed 'Flags' (or 'Xref Flags')
    and on 'Flags: a; b' lines (comparisons rows, cross-reference blocks); legend lines are 'Flags: <id>: <rule>'."""
    shown, legend, col = set(), [], None
    for ln in text.split("\n"):
        if ln.startswith("Flags: "):
            body = ln[len("Flags: "):]
            m = re.match(r"^([a-z][a-z0-9_]*): ", body)
            if m:
                legend.append(m.group(1))
            else:
                body = re.sub(r" \(ids set at .*\)$", "", body)
                shown |= {x.strip() for x in body.split(";") if FLAG_ID.match(x.strip())}
            continue
        tab = ln[len("Cross-reference: "):] if ln.startswith("Cross-reference: |") else ln
        if not tab.startswith("|"):
            col = None
            continue
        cells = [c.strip() for c in tab.strip().strip("|").split("|")]
        if "Flags" in cells or "Xref Flags" in cells:
            col = cells.index("Flags") if "Flags" in cells else cells.index("Xref Flags")
        elif col is not None and col < len(cells) and not set(cells) <= {"---"}:
            shown |= {x.strip() for x in cells[col].split(";") if FLAG_ID.match(x.strip())}
    return shown, legend


def legend_complete(ctx):
    """R5: every flag id a look-up text shows (Flags cells of the numeric tables, 'Flags:' lines under comparisons
    rows and under cross-reference blocks) has exactly one legend line 'Flags: <id>: <rule>; thresholds ...'."""
    out = _need_out(ctx)
    bad, n_ids, n_txt = [], 0, 0
    for cid, cmd, names, kw in _commands(ctx, pick_all=True):
        code, text = _text(out, cmd, names, **kw)
        if code != 0:
            bad.append(f"{cid}: exit {code}")
            continue
        n_txt += 1
        shown, legend = _flag_ids_shown(text)
        n_ids += len(shown)
        miss = sorted(shown - set(legend))
        twice = sorted({x for x in legend if legend.count(x) > 1})
        if miss or twice:
            bad.append(f"{cid}: no legend line {miss[:4]}, legend twice {twice[:4]}")
    return n_txt > 0 and n_ids > 0 and not bad, (f"{n_txt} look-up texts, {n_ids} (text, id) shown, each with one "
                                                 f"legend line; {len(bad)} problems {bad[:3]}")


def json_output(ctx):
    """--json: one JSON document per command; every section has id, title, k, n_total, path, rows; NaN as null and
    infinities as strings (R15), so json.loads with strict constants reads it."""
    out = _need_out(ctx)
    bad, n = [], 0
    for cid, cmd, names, kw in _commands(ctx):
        code, text = _text(out, cmd, names, json=True, **kw)

        def strict(c):
            raise ValueError(f"constant {c}")
        try:
            js = json.loads(text, parse_constant=strict)
        except ValueError as e:
            bad.append(f"{cid}: {e}")
            continue
        n += 1
        for s in js.get("sections", []):
            if not all(k in s for k in ("id", "title", "k", "n_total", "path", "rows")):
                bad.append(f"{cid}: section keys {sorted(s)}")
                break
    return not bad and n > 0, f"{n} JSON documents; {len(bad)} problems {bad[:3]}"


def no_mmaps_open(ctx):
    """After every command (in this process) no memory map opened through surfaces is left open (R11)."""
    out = _need_out(ctx)
    S = _S()
    for cid, cmd, names, kw in _commands(ctx):
        _run(out, cmd, names, **kw)
    return S.OPEN_MAPS == 0, f"surfaces.OPEN_MAPS = {S.OPEN_MAPS} after {len(_commands(ctx))} commands"


def _wide_out(tmp):
    """The legacy-layout output of test_surfaces_rules at G = 62,713 tokens, L = 50 lines, D = 60 drug-doses, plus a
    second folder for signature and pair at D = 1,132: atlas/effects genes.csv, drugdose.csv, DD_z, DD_lfc (D x G
    float32), embed/gene_unit.npy (G x 64), relations/fdr_curve.csv and a sparse tensor/DDL_lfc.npy (G x D x L)."""
    import test_surfaces_rules as TS
    a = os.path.join(tmp, "a")
    TS._synth_wide(a, **WIDE)
    b = os.path.join(tmp, "b")
    G, L, D = WIDE["G"], WIDE["L"], SIG_D
    rng = np.random.default_rng(11)
    E = os.path.join(b, "atlas", "effects")
    for d in (E, os.path.join(b, "embed"), os.path.join(b, "relations"), os.path.join(b, "tensor"),
              os.path.join(b, "stages")):
        os.makedirs(d, exist_ok=True)
    pd.DataFrame({"col": np.arange(G), "kind": "gene", "token": np.arange(G), "symbol": [f"S{i}" for i in range(G)],
                  "label": [f"S{i}" for i in range(G)], "pooled_cpm": rng.random(G) * 100}).to_csv(
        os.path.join(E, "genes.csv"), index=False)
    nd = D // 3 + 1
    pd.DataFrame({"drug": np.repeat([f"C{i:03d}" for i in range(nd)], 3)[:D],
                  "dose": np.tile([0.05, 0.5, 5.0], nd)[:D], "conc": np.tile([0.05, 0.5, 5.0], nd)[:D]}).to_csv(
        os.path.join(E, "drugdose.csv"), index=False)
    for nm in ("DD_z", "DD_z_unscaled", "DD_lfc"):
        np.save(os.path.join(E, nm + ".npy"), rng.standard_normal((D, G), dtype=np.float32))
    os.makedirs(os.path.join(b, "tables"), exist_ok=True)
    pd.DataFrame({"line": np.arange(L), "cell_line_id": [f"CVCL_{i:04d}" for i in range(L)],
                  "cell_name": [f"L{i}" for i in range(L)]}).to_parquet(os.path.join(b, "tables", "lines.parquet"))
    U = rng.standard_normal((G, 64)).astype(np.float32)
    U /= np.linalg.norm(U, axis=1, keepdims=True)
    np.save(os.path.join(b, "embed", "gene_unit.npy"), U)
    pd.DataFrame({"t": np.linspace(0, 1, 101), "fdr": np.linspace(0.5, 0.0, 101)}).to_csv(
        os.path.join(b, "relations", "fdr_curve.csv"), index=False)
    from tahoemap import common
    for nm in ("DDL_lfc", "DDL_z", "DDL_z_unscaled"):          # sparse G x D x L files: rows 7, 8 written
        m = np.lib.format.open_memmap(os.path.join(b, "tensor", nm + ".npy"), mode="w+", dtype=np.float32,
                                      shape=(G, D, L))
        m[7] = rng.standard_normal((D, L), dtype=np.float32)
        m[8] = rng.standard_normal((D, L), dtype=np.float32)
        m.flush()
        common.close_memmap(m)
        del m
    with open(os.path.join(b, "stages", "effects.json"), "w", encoding="utf-8") as fh:
        json.dump({"stage": "effects", "version": 3, "contract": "2.0.0", "options": {}}, fh)
    return a, b


def peak_real_width(ctx):
    """70-surfaces 5.4 at real width (the measured part of `test_scale --lookups`, which needs a 62,713-token
    pipeline): gene, drug, line on a legacy-layout output at G = 62,713, L = 50, D = 60 (WIDE; the converted readers
    are measured by test_scale --lookups only); pair (computed cos, per-line r on a sparse G x 1,132 x 50 tensor) and
    signature (the null over 1,132 x 62,713 z and its unscaled twin) at D = 1,132, with 3 + 1 tokens and with 200 up
    + 200 down tokens over every decile and --lines (every line): each below 15 s and 0.7 GB peak (child process,
    measured by the harness)."""
    if os.name == "nt":
        raise H.Skip("platform: posix only (the sparse 14 GB tensor file of the pair fixture)")
    free = H.free_gb(tempfile.gettempdir()) if hasattr(H, "free_gb") else None
    tmp = tempfile.mkdtemp(prefix="tm_lookups_wide_")
    res, prob = [], []
    try:
        t0 = time.time()
        a, b = _wide_out(tmp)
        made = time.time() - t0
        env = dict(os.environ)
        env["PYTHONPATH"] = REPO + os.pathsep + env.get("PYTHONPATH", "")
        runs = [(a, ["gene", "col:7"]), (a, ["drug", "drug:1"]), (a, ["line", "line:3"]),
                (b, ["pair", "col:7", "col:8"]), (b, ["signature", "--up", "col:7,col:9,col:11", "--down", "col:8"])]
        big = os.path.join(tmp, "sig_up.txt"), os.path.join(tmp, "sig_down.txt")
        for path, start in zip(big, (0, 7)):                    # 200 up + 200 down tokens spread over every decile
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("\n".join(f"col:{c}" for c in range(start, WIDE["G"], WIDE["G"] // 200)[:200]))
        runs.append((b, ["signature", "--up", "@" + big[0], "--down", "@" + big[1], "--lines"]))
        for out, argv in runs:
            log = os.path.join(tmp, f"{argv[0]}.log")
            info = H.run_streamed([sys.executable, "-m", "tahoemap", *argv, "--out", out], log, env=env, cwd=REPO)
            gb = None if info.peak_rss_bytes is None else info.peak_rss_bytes / 1e9
            what = argv[0] + (" 200+200 --lines" if "--lines" in argv else "")
            res.append(f"{what} {'n/a' if gb is None else f'{gb:.3f}'} GB {info.seconds:.1f} s")
            if info.code != 0 or info.seconds >= LOOKUP_S or (gb is not None and gb >= PEAK_GB):
                with open(log, encoding="utf-8", errors="replace") as fh:
                    tail = fh.read()[-300:]
                prob.append(f"{' '.join(argv)}: exit {info.code}, {info.seconds:.1f} s, peak {gb} GB {tail!r}")
            if gb is None:
                raise H.Skip(f"no peak measurement on this platform ({info.peak_how}); {res}")
    finally:
        H.remove_tree(tmp)
    return not prob, (f"legacy layout, G = {WIDE['G']:,}, L = {WIDE['L']}; D = {WIDE['D']} (gene, drug, line) and "
                      f"{SIG_D:,} (pair, signature); written in {made:.0f} s"
                      f"{'' if free is None else f', {free:.1f} GB free'}: {'; '.join(res)} (bounds {PEAK_GB} GB, "
                      f"{LOOKUP_S:g} s); {len(prob)} problems {prob[:2]}")


CHECKS = [every_command, values_exact, pair_equals_relations, signature_null, columns_named_when_dropped, ties,
          writes_nothing, top_all, caps, computed_lists, similar, line_sel_z, console_replace, pipe_closed,
          no_banned_words, legend_complete, json_output, no_mmaps_open, peak_real_width]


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
    global INERT_OUT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None, help="a finished fixture output (default <W>/out_seed<S>)")
    ap.add_argument("--data", default=None, help="its data folder (default <W>/data_seed<S>)")
    ap.add_argument("--inert", default=None, help="an inert random:1 output of the same data (caps)")
    ap.add_argument("--only", default=None, help="comma-separated check names")
    a = ap.parse_args()
    INERT_OUT = a.inert
    work = H.workdir_from(a.workdir)
    data = a.data or os.path.join(work, f"data_seed{a.seed}")
    out = a.out or os.path.join(work, f"out_seed{a.seed}")
    truth = {}
    if os.path.exists(os.path.join(data, "ground_truth.json")):
        with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
            truth = json.load(fh)
    ctx = H.Ctx(REPO, work, a.seed, data, out if os.path.isdir(os.path.join(out, "stages")) else "", truth, False,
                landed=set(H.landed_packages() or ()))
    t0 = time.time()
    n = {}
    for name, val in run(ctx, set(a.only.split(",")) if a.only else None):
        st, det = H.to_status(f"test_lookups::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_lookups", f"test_lookups::{name}", st, det, 0.0, package="lookups"))
    print(f"\ntest_lookups: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
