#!/usr/bin/env python3
"""test_explorer_rules.py - the rules of stage explorer and of the exports (tahoemap/explorer.py, export.py, links.py,
tsf_reader.py; 70-surfaces 6, 8.1).

    python tests/test_explorer_rules.py [--workdir W] [--seed 0] [--out OUT] [--data DATA] [--only a,b]

Runs on the seed-0 fixture output of tests/run_tests.py (<W>/out_seed0; its explorer folder when the stage ran there,
else the stage is built in a hard-linked copy) and on copies of it:
paths (every kind of EXPLORER_PATHS: links.data_path equals the record, d/paths.js holds it, one file per kind present
read by tsf_reader.read_path; LOOKUPS-EXPLORER-214, CORE-136), rows_complete (every routed part decoded from every file
of its kind: the rows of each table part equal the source rows, the slices of each array part rebuild the source
array bit for bit, float16 x parts equal the source cast to float16; TESTS-158, -160, -164, COMPLETENESS-1, -2),
exact_pooled, stored_calls, page_equals_relations, set_page, genotype_parts (counts of rows_complete for the p parts
of atlas/effects/DD_*, the call parts, relations, comparisons sets and the xr/u and xr/l parts; TESTS-154, -155,
LOOKUPS-EXPLORER-156, -173, -211, COMPLETENESS-3), x_part_units (the x and p parts of the planted tokens and
drug-doses equal their sources, twins included; COMPLETENESS-1), units_reachable (R19: each unit of a source FileSpec
other than roles run_fact and text is in an inner spec of a part or in d/files.js with the size reason;
COMPLETENESS-2), every_token (D5: every col has its search row, its gene bucket rows and its x file; the zero-read
tokens' no_reads_in_source record is in the routed flag part; TESTS-167), planted (the planted level gene and its
targets: parts equal their sources; no flag word, no arrow; TESTS-166), flags and flag_texts (d/flags.js entries equal
the registry; every flag file of the run has its id there; TESTS-156, -157), module_pages (an m file per module with
its rows; CORE-61), rest_files (every keyed kind with tables has its rest file -1 in every run: the rows whose key
no key table lists; A4), docs (every column of every part has its definition in d/docs.js), inventory (d/files.js lists
every file of the source stages; the listed ones with bytes and the size reason), xref_parts (no numeric file holds an
xref column; d/search holds labels only; no xr/suite file without --with-suite-lists; TESTS-162, SURFACES-N07),
ties_label_free (key tables and search shards in key order; REVIEW-DATA-DOCS-272), no_words (the explorer's text
files and the owned sources hold no banned word or arrow; R6, TESTS-161), json_nonfinite (R15; LOOKUPS-EXPLORER-82),
split_large (a part above a forced file_max_mb is split and joins bit-equal), volumes (forced data_volume_max_mb = 1:
several data volumes, every file found through d/volumes.js, d/hosts.js per volume; SURFACES-N04), guard (a forced
small pages_max_mb moves search shards and d/files.js to data_1, nothing lost), determinism (two runs: equal
MANIFEST.tsv of every volume; TESTS-170), sizes (path, file and folder limits; TESTS-171), line_dd (--with-line-dd: y
files equal the per-line tensor slices as float16), docs_paths (the EXPLORER_PATHS table of docs/explorer-data.md is
the record; REVIEW-DATA-DOCS-250), dims and size_projection (need() at REAL_DIMS, G = 62,713; TESTS-152, -153),
ids_real_width (paths of the largest keys at REAL_DIMS within MAX_PATH; TESTS-214), map_copy (the web copy of the map
holds gene_map_data with every file of index.json and stamp.explorer_base '../'; request map--1), links (routes by
key and label, quoting, remotes, tabs; CORE-135..-137), pipeline_links (the test copies are hard links; removal per
file with errors counted; TESTS-82, -173), export_lists (results export: comparisons/ and xref/ present, no review or
direction folder, split parts join to the source, --no-split lists the file; explorer export: site and data_<k>
folders, publish scripts name every volume, upload lists never name EXPLORER_EXPORT.json, publish scripts or batches/,
no uploaded file holds the DEST or OUT path, --hash copies a changed file of equal size and time, a dropped volume is
removed; TESTS-198..-203, LOOKUPS-EXPLORER-228, -235, -242), readme_stage_order (the export README's stage table in
the order of common.STAGES; TESTS-202), no_mmaps_open (R11).
"""
import argparse
import ast
import glob
import hashlib
import json
import os
import re
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "explorer-data", "kind": "unit", "required": "land"}

OWNED_SOURCES = ("tahoemap/explorer.py", "tahoemap/export.py", "tahoemap/links.py", "tahoemap/tsf_reader.py",
                 "tahoemap/schema_parts/explorer_data.py")
_CACHE = {}


def _mods():
    import importlib
    return (importlib.import_module("tahoemap.explorer"),
            importlib.import_module("tahoemap.schema_parts.explorer_data"),
            importlib.import_module("tahoemap.tsf_reader"), importlib.import_module("tahoemap.links"))


def _work(ctx, name):
    d = os.path.join(ctx.workdir or H.workdir_from(None), "explorer_rules", name)
    if os.path.lexists(d):
        H.remove_tree(d)
    os.makedirs(d)
    return d


def _stage(out, **opts):
    """run_stage of the explorer on out (in-process; options as attributes)."""
    import argparse as ap
    X = _mods()[0]
    ns = ap.Namespace(out=out, memory_gb=float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB", "6")), line_dd=False,
                      site_url=None, data_url=None, pages_max_mb=None)
    for k, v in opts.items():
        setattr(ns, k, v)
    return X.run_stage(out, ns)


def _copy_out(ctx, name, with_explorer=False):
    """A hard-linked copy of the fixture output (TESTS-82: links, copies only where links fail, counted)."""
    out = _fixture(ctx)
    d = _work(ctx, name)
    n = H.link_tree(out, d, exclude=lambda r: (not with_explorer and (r == "explorer" or r.startswith("explorer/")
                                                                      or r.startswith("explorer.")))
                    or r.startswith(("explorer.tmp/", "explorer.old/")))
    return d, n


def _fixture(ctx):
    """The fixture output whose explorer the checks read: ctx.out when its explorer stage ran, else a hard-linked
    copy where the stage is built once (cached)."""
    if "fixture" in _CACHE:
        return _CACHE["fixture"]
    if not ctx.out or not os.path.isdir(os.path.join(ctx.out, "stages")):
        raise H.Skip("no fixture output (run tests/run_tests.py --seed 0 first)")
    if os.path.isfile(os.path.join(ctx.out, "explorer", "manifest.json")) and \
            os.path.isfile(os.path.join(ctx.out, "stages", "explorer.json")):
        _CACHE["fixture"] = ctx.out
        return ctx.out
    if not os.path.isfile(os.path.join(ctx.out, "map", "gene_map.html")):
        raise H.Skip("the fixture output has no map stage (run tests/run_tests.py --seed 0 first)")
    d = os.path.join(ctx.workdir or H.workdir_from(None), "explorer_rules", "built")
    if os.path.lexists(d):
        H.remove_tree(d)
    os.makedirs(d)
    H.link_tree(ctx.out, d, exclude=lambda r: r == "explorer" or r.startswith(("explorer/", "explorer.")))
    for f in ("explorer.json",):
        p = os.path.join(d, "stages", f)
        if os.path.exists(p):
            os.remove(p)
    info = _stage(d)
    from tahoemap import common
    common.stamp_stage(d, "explorer", _mods()[0].VERSION, info)
    _CACHE["fixture"] = d
    return d


def _root(ctx):
    return os.path.join(_fixture(ctx), "explorer")


def _manifest(ctx):
    with open(os.path.join(_root(ctx), "manifest.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _all_files(ctx):
    """[(volume, rel)] of every file of the explorer."""
    root = _root(ctx)
    res = []
    for vol in sorted(os.listdir(root)):
        vd = os.path.join(root, vol)
        if not os.path.isdir(vd):
            continue
        for r, _d, fs in os.walk(vd):
            for f in fs:
                res.append((vol, os.path.relpath(os.path.join(r, f), vd).replace(os.sep, "/")))
    return sorted(res)


def _decoded(ctx):
    """Every TSF1 data file decoded once: {kind: [(rel, head, arrays, tables)]} (tables restored to the written
    dtypes)."""
    if "decoded" in _CACHE:
        return _CACHE["decoded"]
    _X, _ED, TR, _L = _mods()
    res = {}
    root = _root(ctx)
    for vol, rel in _all_files(ctx):
        if vol == "web" or not rel.endswith(".js"):
            continue
        head, arrays, tables = TR.read_frames(os.path.join(root, vol, *rel.split("/")))
        res.setdefault(head.get("kind"), []).append((rel, head, arrays, tables))
    _CACHE["decoded"] = res
    return res


def _keyed(dec, kind):
    """The decoded files of a kind but its rest file (meta 'rest': rows whose key no key table lists)."""
    return [d for d in dec.get(kind, []) if not (d[1].get("meta") or {}).get("rest")]


def rest_files(ctx):
    """Every keyed kind with table sources has its rest file (file key -1) in every run, holding exactly the rows
    whose key no file of the key tables holds (A4; inert to flag values: the inventory does not follow the rows)."""
    X, ED, _TR, L = _mods()
    dec = _decoded(ctx)
    kinds = sorted({r.kind for r in ED.route_list() if r.kind in X.REST_KINDS and r.key and r.form != "listed"})
    probs, n_rows, seen = [], 0, []
    for kind in kinds:
        rest = [d for d in dec.get(kind, []) if (d[1].get("meta") or {}).get("rest")]
        if not dec.get(kind):
            continue
        if len(rest) != 1:
            probs.append(f"{kind}: {len(rest)} rest files")
            continue
        rel, head, arrays, tables = rest[0]
        first = {"g": X.BUCKET, "xg": X.BUCKET, "cs": ED.CS_BLOCK, "xu": ED.XU_BLOCK}.get(kind, 1)
        if rel != L.data_path(kind, X.REST * first):
            probs.append(f"{kind}: rest file at {rel}")
        if arrays:
            probs.append(f"{kind}: rest file holds arrays {sorted(arrays)[:3]}")
        n_rows += sum(len(t) for t in tables.values())
        seen.append(kind)
    return (not probs, f"{len(seen)} kinds with a rest file ({', '.join(seen)}), {n_rows} rows in them"
            + (f"; {'; '.join(probs[:5])}" if probs else ""))


def _sources(ctx):
    _X, ED, _TR, _L = _mods()
    from tahoemap import schema
    out = _fixture(ctx)
    by = {}
    for r in ED.route_list():
        by.setdefault(r.src, []).append(r)
    files = _mods()[0].source_files(out)
    return out, files, by, schema


def _src_table(out, rel, spec):
    p = os.path.join(out, *rel.split("/"))
    if rel.endswith((".csv", ".tsv")):
        return pd.read_csv(p, sep="\t" if rel.endswith(".tsv") else ",")
    return pd.read_parquet(p)


def _eq_frame(a, b):
    """Rows equal value by value (NaN equals NaN; list cells as lists; numbers by value)."""
    if list(a.columns) != list(b.columns):
        return f"columns {list(a.columns)[:5]} vs {list(b.columns)[:5]}"
    if len(a) != len(b):
        return f"{len(a)} rows vs {len(b)}"
    for c in a.columns:
        x, y = a[c].to_numpy(dtype=object), b[c].to_numpy(dtype=object)
        for i in range(len(x)):
            u, v = x[i], y[i]
            if isinstance(u, (list, tuple, np.ndarray)) or isinstance(v, (list, tuple, np.ndarray)):
                if [None if (isinstance(e, float) and e != e) else e for e in list(u if u is not None else [])] != \
                        [None if (isinstance(e, float) and e != e) else e for e in list(v if v is not None else [])]:
                    return f"column {c} row {i}: {u!r} vs {v!r}"
                continue
            nu = u is None or (isinstance(u, float) and u != u) or u is pd.NA
            nv = v is None or (isinstance(v, float) and v != v) or v is pd.NA
            if nu or nv:
                if nu != nv:
                    return f"column {c} row {i}: {u!r} vs {v!r}"
                continue
            if isinstance(u, (int, float, np.integer, np.floating, bool, np.bool_)) and \
                    isinstance(v, (int, float, np.integer, np.floating, bool, np.bool_)):
                if float(u) != float(v):
                    return f"column {c} row {i}: {u!r} vs {v!r}"
            elif str(u) != str(v):
                return f"column {c} row {i}: {u!r} vs {v!r}"
    return ""


# ----------------------------------------------------------------------------- rows and slices
def _complete(ctx):
    """{source rel: (status, detail, kind, part)} of every routed part (the core of rows_complete)."""
    if "complete" in _CACHE:
        return _CACHE["complete"]
    X, ED, _TR, _L = _mods()
    out, files, by, schema = _sources(ctx)
    dec = _decoded(ctx)
    res = {}
    B = X.Builder.__new__(X.Builder)
    B.out = out
    mp = os.path.join(out, "graph", "modules.parquet")
    B.modules = np.sort(pd.read_parquet(mp, columns=["module"])["module"].to_numpy(np.int64)) \
        if os.path.exists(mp) else np.zeros(0, np.int64)
    for rel, s in files:
        for r in by.get(s.path, []):
            if r.form == "listed":
                continue
            part = ED.part_name(rel) if ("*" in r.src or "{" in r.src) else r.part
            got_t, got_a = [], []
            whole = _mods()[3].data_path(r.kind, ED.whole_name(r, part)) if r.kind in ("t", "xv", "xs") else ""
            cands = dec.get(r.kind, [])
            if whole:       # a whole file, or its parts (split by rows above file_max_mb) joined in part order
                pk = {f: int(m.group(1)) for f, *_x in cands
                      for m in [re.match(re.escape(whole[:-3]) + r"\.part(\d+)\.js$", f)] if m}
                cands = [c for c in cands if c[0] == whole] or sorted([c for c in cands if c[0] in pk],
                                                                      key=lambda c: pk[c[0]])
                if len(cands) > 1:
                    h0 = dict(cands[0][1])
                    h0.pop("part", None)
                    cands = [("joined", h0, {n: np.concatenate([c[2][n] for c in cands]) for n in cands[0][2]},
                              {n: pd.concat([c[3][n] for c in cands], ignore_index=True) for n in cands[0][3]})]
            for frel, head, arrays, tables in cands:
                if part in tables:
                    got_t.append(tables[part])
                elif part in arrays:
                    got_a.append((head, arrays[part]))
                elif s.kind == "json" and r.kind in ("t", "xv", "xs"):
                    got_a.append((head, head.get("meta")))
            key = rel + (f"#{part}" if r.projection else "")
            if s.kind == "json":
                with open(os.path.join(out, *rel.split("/")), encoding="utf-8") as fh:
                    want = json.load(fh)
                ok = bool(got_a) and X.jsonable(ED.without_legacy(want, s)) == got_a[0][1]
                res[key] = ("PASS" if ok else "FAIL", "" if ok else "meta differs", r.kind, part)
            elif s.kind in ("parquet", "csv", "tsv"):
                want = _src_table(out, rel, s)
                cols = [c.name for c in s.columns if not ED.is_legacy(c) and c.name in want.columns]
                want = want[cols].reset_index(drop=True)
                got = pd.concat(got_t, ignore_index=True) if got_t else want.iloc[0:0]
                got = got[[c for c in cols if c in got.columns]]
                kc = [r.key] if r.key in want.columns else []
                kc += [k for k in s.keys if k in want.columns and k not in kc]
                if kc:
                    want = want.sort_values(kc, kind="stable").reset_index(drop=True)
                    got = got.sort_values(kc, kind="stable").reset_index(drop=True)
                d = _eq_frame(got, want)
                res[key] = ("FAIL" if d else "PASS", d or f"{len(want)} rows", r.kind, part)
            elif s.kind == "npy":
                a = np.load(os.path.join(out, *rel.split("/")))
                if r.form == "whole":
                    ok = bool(got_a) and got_a[0][1].shape == a.shape and got_a[0][1].tobytes() == a.tobytes()
                    res[key] = ("PASS" if ok else "FAIL", f"shape {a.shape}", r.kind, part)
                    continue
                n = a.shape[r.axis]
                akeys = B.axis_keys(r.entity, n) if r.entity == "module" else np.arange(n)
                pieces = {}
                for head, v in got_a:
                    ks = (head.get("meta") or {}).get("keys") or []
                    if r.kind in ED.BLOCK_KINDS:
                        if r.entity in ("well", "vp", "profile", "dd") and r.kind in ("pl", "xd"):
                            meta = head.get("meta") or {}
                            ks = meta.get({"well": "wells", "vp": "vps", "profile": "profiles",
                                           "dd": "dds"}[r.entity]) or []
                        for j, k in enumerate(ks):
                            if j < v.shape[r.axis]:
                                pieces[int(k)] = np.take(v, j, axis=r.axis)
                    else:
                        pieces[int(ks[0])] = v
                want_all = a.astype(np.dtype(r.dtype)) if r.dtype else a
                bad = []
                for i in range(n):
                    k = int(akeys[i])
                    w = np.take(want_all, i, axis=r.axis)
                    g = pieces.get(k)
                    if g is None or g.size != w.size or np.ascontiguousarray(g).reshape(-1).tobytes() != \
                            np.ascontiguousarray(w).reshape(-1).tobytes():
                        bad.append(k)
                res[key] = ("FAIL" if bad else "PASS", f"{n} slices" + (f"; {len(bad)} differ or are missing, "
                                                                        f"first {bad[:5]}" if bad else ""),
                            r.kind, part)
    _CACHE["complete"] = res
    return res


def rows_complete(ctx):
    res = _complete(ctx)
    bad = [(k, v[1]) for k, v in res.items() if v[0] != "PASS"]
    return (not bad, f"{len(res)} parts checked against their sources, {len(res) - len(bad)} equal, {len(bad)} "
            f"differ" + (": " + "; ".join(f"{k}: {d}" for k, d in bad[:8]) if bad else ""))


def _subset(ctx, pred, what):
    res = _complete(ctx)
    sel = {k: v for k, v in res.items() if pred(k, v)}
    if not sel:
        return ("skip", f"no {what} in this run")
    bad = [k for k, v in sel.items() if v[0] != "PASS"]
    return (not bad, f"{len(sel)} {what} parts equal their sources bit for bit: {len(sel) - len(bad)}"
            + (f"; differ: {bad[:5]}" if bad else ""))


def exact_pooled(ctx):
    return _subset(ctx, lambda k, v: k.startswith("atlas/effects/DD_") and v[2] == "p", "pooled DD_* (p)")


def stored_calls(ctx):
    return _subset(ctx, lambda k, v: "DD_call" in k, "call")


def page_equals_relations(ctx):
    return _subset(ctx, lambda k, v: k.startswith("relations/gene_relations"), "relations")


def set_page(ctx):
    return _subset(ctx, lambda k, v: v[2] == "cs", "comparisons set (cs)")


def genotype_parts(ctx):
    return _subset(ctx, lambda k, v: k.startswith("xref/genotype/") and v[2] in ("xu", "xl", "xg", "xv"),
                   "genotype (xr/u, xr/l)")


def x_part_units(ctx):
    return _subset(ctx, lambda k, v: v[2] in ("x", "p"), "x and p")


# ----------------------------------------------------------------------------- R19
def units_reachable(ctx):
    """Each unit of a source FileSpec (converted stages of the explorer's sources) other than roles run_fact and
    text: in an inner spec of its route's part, or its file in d/files.js with the size reason (COMPLETENESS-2)."""
    X, ED, TR, _L = _mods()
    from tahoemap import common, schema
    sch = schema.load()
    by = {}
    for r in ED.route_list():
        by.setdefault(r.src, []).append(r)
    inner_paths = {}
    for name, lst in sch.inner_specs.items():
        if name.startswith("explorer_"):
            for s in lst:
                inner_paths.setdefault(name, {})[s.path] = {c.name for c in s.columns}
    out = _fixture(ctx)
    _h, _a, ft = TR.read_frames(os.path.join(out, "explorer", "web", "d", "files.js"))
    files = ft["files"]
    listed = set(files.loc[files["form"] == "listed", "path"])
    reasons = dict(zip(files["path"], files["reason"]))
    st = {"reachable": 0, "listed": 0, "legacy": 0, "not_converted": 0, "unreachable": 0}
    bad = []
    for s in sch.specs:
        if s.stage not in ED.SOURCE_STAGES or s.kind in ED.TEXT_KINDS:
            continue
        if not common.is_converted(s.stage):
            st["not_converted"] += 1
            continue
        for c in s.columns:
            if c.role in ("run_fact", "text"):
                continue
            if ED.is_legacy(c) or str(s.definition).lstrip().startswith("legacy:"):
                st["legacy"] += 1
                continue
            rts = [r for r in by.get(s.path, []) if r.form != "listed"]
            if rts:
                r = rts[0]
                sets = [f"explorer_{r.kind}"] if r.kind not in ("t", "xv", "xs") else [f"explorer_{r.kind}:{r.part}"]
                ok = any(c.name in cols or s.kind == "npy" for n in sets for cols in inner_paths.get(n, {}).values())
                if ok:
                    st["reachable"] += 1
                    continue
            if any(r.form == "listed" for r in by.get(s.path, [])):
                pat = schema.path_regex(s.path)
                hits = [p for p in listed if pat.match(p)]
                if hits and all("size above data_volume_max_mb" in str(reasons.get(p, "")) for p in hits) or not hits:
                    st["listed"] += 1
                    continue
            st["unreachable"] += 1
            bad.append(f"{s.path}:{c.name}")
    return (not bad, ", ".join(f"{k} {v}" for k, v in st.items()) + (f"; unreachable: {bad[:8]}" if bad else ""))


# ----------------------------------------------------------------------------- tokens, planted, flags
def every_token(ctx):
    X, ED, TR, L = _mods()
    from tahoemap import keys
    out = _fixture(ctx)
    G = len(keys.read(out, "gene", ["col"]))
    root = os.path.join(out, "explorer")
    seen = set()
    for p in sorted(glob.glob(os.path.join(root, "web", "d", "search", "*.js"))):
        _h, _a, t = TR.read_frames(p)
        seen |= set(int(c) for c in t["tokens"]["col"])
    probs = []
    if seen != set(range(G)):
        probs.append(f"search shards hold {len(seen)} of {G} cols")
    dec = _decoded(ctx)
    xs = {int((h.get("meta") or {}).get("keys", [-1])[0]) for _r, h, _a, _t in _keyed(dec, "x")}
    if xs != set(range(G)):
        probs.append(f"x files for {len(xs)} of {G} cols")
    gcols = set()
    for _r, h, _a, t in dec.get("g", []):
        if "gdd" in t:
            gcols |= set(int(c) for c in t["gdd"]["col"])
    if gcols and gcols != set(range(G)):
        probs.append(f"gene_dd rows for {len(gcols)} of {G} cols")
    zr = keys.read(out, "gene", ["col", "reads_total"])
    zero = set(zr.loc[zr["reads_total"] == 0, "col"].astype(int))
    flagged = set()
    for _r, h, a, t in dec.get("g", []):
        part = "atlas.effects.flags.no_reads_in_source_record"
        if part in t:
            flagged |= set(int(c) for c in t[part]["col"])
    for _r, h, a, _t in _keyed(dec, "x"):
        m = a.get("atlas.effects.flags.no_reads_in_source")
        if m is not None and bool(np.asarray(m).reshape(-1)[0]):
            flagged.add(int((h.get("meta") or {}).get("keys", [-1])[0]))
    if zero and not zero <= flagged:
        probs.append(f"{len(zero - flagged)} zero-read tokens without no_reads_in_source in their x file or the "
                     "record rows of g/")
    return (not probs, f"{G} tokens: search, x files, gene_dd rows; {len(zero)} zero-read tokens with "
            f"no_reads_in_source" + ("; " + "; ".join(probs) if probs else ""))


BANNED_CHARS = ("\u2192", "\u2190", "\u2191", "\u2193", "\u26a0")


def planted(ctx):
    """The planted level gene of plants.comparisons (by base token id) and its targets: x and g parts equal their
    sources (rows_complete covers them); the parts of these tokens hold no banned word and no arrow."""
    X, ED, TR, L = _mods()
    from tahoemap import common, keys
    out = _fixture(ctx)
    try:
        pl = ctx.planted()
        sec = pl.truth.get("plants", {}).get("comparisons", {}).get("nfe2l2_level", {})
        toks = [sec["token"]] + list(sec.get("target_tokens", []))[:5]
    except Exception as e:  # noqa: BLE001
        return ("skip", f"no planted level gene in the truth file ({type(e).__name__}: {e})")
    kg = keys.read(out, "gene", ["col", "token_id"])
    col_of = dict(zip(kg["token_id"].astype(int), kg["col"].astype(int)))
    cols = [col_of[pl.token(t)] for t in toks if pl.token(t) in col_of]
    probs = []
    root = os.path.join(out, "explorer")
    for c in cols:
        for kind, key in (("x", c), ("g", c)):
            head, arrays, tables = TR.read_path(root, kind, key)
            text = json.dumps(head.get("meta"), default=str) + " ".join(
                str(v) for t in tables.values() for col in t.values() if isinstance(col, list) for v in col[:2000])
            hits = common.banned_hits(text)
            if hits or any(ch in text for ch in BANNED_CHARS):
                probs.append(f"{kind} {c}: {hits[:2]}")
    comp = _complete(ctx)
    bad = [k for k, v in comp.items() if v[2] in ("x", "g") and v[0] != "PASS"]
    return (not probs and not bad, f"{len(cols)} planted tokens (cols {cols}): x and g parts equal their sources, no "
            "banned word" + (f"; {probs[:3]} {bad[:3]}" if probs or bad else ""))


def _flags_js(ctx):
    _X, _ED, TR, _L = _mods()
    h, _a, _t = TR.read_frames(os.path.join(_root(ctx), "web", "d", "flags.js"))
    return h.get("meta") or {}


def flags(ctx):
    from tahoemap import flags as F
    reg = F.registry()
    ids = _flags_js(ctx).get("ids") or {}
    out = _fixture(ctx)
    present = set()
    for rel, _s in _mods()[0].source_files(out):
        if "/flags/" in "/" + rel:
            stem = os.path.basename(rel).rsplit(".", 1)[0]
            stem = stem[:-7] if stem.endswith("_record") else stem
            if stem in reg:
                present.add(stem)
    probs = [f"{i} missing in d/flags.js" for i in sorted(present - set(ids))]
    for i, e in ids.items():
        r = reg.get(i)
        if r is None:
            probs.append(f"{i}: not a registry id")
            continue
        if e.get("rule") != r.rule or list(e.get("level") or []) != list(r.level) or e.get("stage") != r.stage:
            probs.append(f"{i}: entry differs from the registry")
    # R5: the thresholds in effect of every id whose registry entry has thresholds (stages with parts: each part's
    # info.json, e.g. xref/crossref/info.json)
    with_th = sorted(i for i in ids if i in reg and getattr(reg[i], "thresholds", None))
    null_th = [i for i in with_th if not ids[i].get("thresholds")]
    probs += [f"{i}: thresholds null in d/flags.js" for i in null_th]
    # 70-surfaces 6.3: d/core.js parameters of every stage (and of every part of a stage with parts)
    X = _mods()[0]
    from tahoemap import common
    h, _a, _t = _mods()[2].read_frames(os.path.join(_root(ctx), "web", "d", "core.js"))
    params = (h.get("meta") or {}).get("parameters") or {}
    want = 0
    for st in common.STAGES:
        for part, info in X.stage_infos(out, st).items():
            if isinstance(info.get("parameters"), dict) and st != "explorer":
                want += 1
                got = params.get(st)
                got = got.get(part) if part and isinstance(got, dict) else got
                if got is None:
                    probs.append(f"d/core.js parameters: no record of {st}{'/' + part if part else ''}")
    return (not probs, f"{len(ids)} ids in d/flags.js, {len(present)} flag ids with files in the run; "
            f"{len(with_th) - len(null_th)} of {len(with_th)} ids with registry thresholds have their thresholds in "
            f"effect; d/core.js parameters of {want} stage info files" + (f"; {probs[:5]}" if probs else ""))


def flag_texts(ctx):
    from tahoemap import flags as F
    reg = F.registry()
    ids = _flags_js(ctx).get("ids") or {}
    bad = [i for i, e in ids.items() if i in reg and (e.get("template") or "") != (getattr(reg[i], "template", "")
                                                                                   or "")]
    return (not bad, f"{len(ids)} templates equal the registry's" + (f"; differ: {bad[:5]}" if bad else ""))


def module_pages(ctx):
    dec = _decoded(ctx)
    out = _fixture(ctx)
    p = os.path.join(out, "graph", "modules.parquet")
    if not os.path.exists(p):
        return ("skip", "no graph/modules.parquet in this run")
    mods = set(pd.read_parquet(p, columns=["module"])["module"].astype(int))
    got = {int((h.get("meta") or {}).get("keys", [-1])[0]) for _r, h, _a, _t in _keyed(dec, "m")}
    rows = sum(len(t.get("module", [])) for _r, _h, _a, t in dec.get("m", []))
    return (got == mods and rows == len(mods), f"{len(got)} m files for {len(mods)} modules, {rows} module rows")


def docs(ctx):
    _X, _ED, TR, _L = _mods()
    from tahoemap import schema
    _h, _a, t = TR.read_frames(os.path.join(_root(ctx), "web", "d", "docs.js"))
    cols = t["cols"]
    have = set(zip(cols["path"], cols["column"]))
    sch = schema.load()
    miss = []
    for name, lst in sch.inner_specs.items():
        if not name.startswith("explorer_") or name in ("explorer_paths", "explorer_hosts", "explorer_volumes"):
            continue
        for s in lst:
            if s.path in ("meta.json", "header.json") and s.package == "explorer-data":
                continue
            for c in s.columns:
                src = next((x for x in sch.specs if x.stage == s.stage and x.package == s.package and
                            any(cc.name == c.name for cc in x.columns)), None)
                if src is not None and (src.path, c.name) not in have:
                    miss.append(f"{src.path}:{c.name}")
    undoc = int((cols["definition"].astype(str).str.strip() == "").sum())
    return (not miss and not undoc, f"{len(cols)} column definitions in d/docs.js; {len(miss)} part columns without "
            f"one, {undoc} empty" + (f": {miss[:5]}" if miss else ""))


def inventory(ctx):
    X, _ED, TR, _L = _mods()
    out = _fixture(ctx)
    _h, _a, t = TR.read_frames(os.path.join(out, "explorer", "web", "d", "files.js"))
    f = t["files"]
    want = {rel for rel, _s in X.source_files(out)}
    have = set(f["path"])
    miss = []
    if "validation/report.md" in want and not ((f["path"] == "validation/report.md") & (f["form"] == "copy")).any():
        miss.append("validation/report.md is not shown as text (70-surfaces 6.1)")
    lst = f[f["form"] == "listed"]
    bad_reason = [p for p, r in zip(lst["path"], lst["reason"]) if "size above data_volume_max_mb" not in str(r)]
    miss += sorted(want - have)
    # files shown by no part for want of a data unit: the form and reason follow the FileSpec (R19, A5): 'text' only
    # for the text kinds, 'legacy' only for legacy units, 'run_fact' only for run facts
    from tahoemap.schema_parts import explorer_data as ED2
    specs = dict(X.source_files(out))
    wrong, forms = [], {}
    copies = 0
    for p, form, reason, part in zip(f["path"], f["form"], f["reason"], f["part"]):
        if form in ("rows", "slice", "whole", "listed") or form.startswith(("rows ", "slice ", "whole ")):
            continue
        if form == "copy":          # a run text shown as text: its web copy equals the source byte for byte
            with open(os.path.join(out, *p.split("/")), "rb") as fa, \
                    open(os.path.join(out, "explorer", "web", *part.split("/")), "rb") as fb:
                if fa.read() != fb.read():
                    wrong.append(f"{p}: web copy {part} differs")
            copies += 1
            continue
        s = specs.get(p)
        forms[form] = forms.get(form, 0) + 1
        want_form, want_reason = X.unrouted_reason(s) if s is not None else ("?", "")
        if form != want_form or reason != want_reason or form == "unrouted":
            wrong.append(f"{p}: form {form} (want {want_form})")
        if form == "text" and s is not None and s.kind not in ED2.TEXT_KINDS:
            wrong.append(f"{p}: a {s.kind} file given the text reason")
    return (not miss and not bad_reason and not wrong,
            f"{len(have)} files in d/files.js, {len(want)} source files in OUT, {len(lst)} listed with the size "
            f"reason; {copies} run text(s) copied into the web volume (validation/report.md); shown by no part for "
            f"want of a data unit: {forms}" + (f"; missing {miss[:5]}" if miss else "")
            + (f"; other reasons {bad_reason[:3]}" if bad_reason else "") + (f"; {wrong[:5]}" if wrong else ""))


def xref_parts(ctx):
    _X, ED, TR, _L = _mods()
    from tahoemap import schema
    sch = schema.load()
    probs = []
    for name, lst in sch.inner_specs.items():
        k = name.split("_", 1)[1].split(":")[0] if name.startswith("explorer_") else ""
        if k in ("g", "x", "p", "l", "m", "dr", "pl", "cs", "t", "y"):
            for s in lst:
                if any(c.role == "xref" for c in s.columns) and s.package != "explorer-data":
                    probs.append(f"{name}:{s.path}")
    _h, _a, t = TR.read_frames(os.path.join(_root(ctx), "web", "d", "search", "00.js"))
    cols = set(t["tokens"].columns)
    if cols - {"col", "label", "symbol", "token_id", "ensembl_id", "gene_key_tie_group"}:
        probs.append(f"search shard columns {sorted(cols)}")
    info = {}
    try:
        with open(os.path.join(_fixture(ctx), "xref", "info.json"), encoding="utf-8") as fh:
            info = json.load(fh)
    except OSError:
        pass
    suite = [r for v, r in _all_files(ctx) if r.startswith("xr/suite/")]
    if suite and not info.get("with_suite_lists"):
        probs.append(f"{len(suite)} xr/suite files without --with-suite-lists")
    return (not probs, f"no numeric part holds an xref column; search shard columns {sorted(cols)}; "
            f"{len(suite)} suite files" + (f"; {probs[:5]}" if probs else ""))


def ties_label_free(ctx):
    _X, _ED, TR, _L = _mods()
    _h, _a, t = TR.read_frames(os.path.join(_root(ctx), "web", "d", "keys.js"))
    probs = []
    for name, df in t.items():
        k = df.columns[0]
        v = df[k].to_numpy()
        if len(v) and not np.all(np.diff(v.astype(np.int64)) > 0):
            probs.append(f"keys.js {name} not in {k} order")
    for p in sorted(glob.glob(os.path.join(_root(ctx), "web", "d", "search", "*.js"))):
        _h, _a, tt = TR.read_frames(p)
        c = tt["tokens"]["col"].to_numpy().astype(np.int64)
        if len(c) and not np.all(np.diff(c) > 0):
            probs.append(f"{os.path.basename(p)} not in col order")
    return (not probs, f"{len(t)} key tables and the search shards in key order" + (f"; {probs}" if probs else ""))


def no_words(ctx):
    from tahoemap import common
    probs = []
    root = _root(ctx)
    from tahoemap import schema
    try:
        import test_contract as TC
    except ImportError:
        TC = None
    for vol, rel in _all_files(ctx):
        if rel.endswith((".md", ".tsv")) or rel in ("index.html",):
            with open(os.path.join(root, vol, *rel.split("/")), encoding="utf-8") as fh:
                text = fh.read()
            if rel.endswith(".tsv"):
                continue
            spec = schema.spec_for(f"explorer/{vol}/{rel}")
            if spec is not None and getattr(spec, "xref_text_marks", ()) and TC is not None:
                # a copied run text (validation/report.md): its cross-reference spans quote source text as stored
                # (contract 1.6 (a)); the rest is checked, as test_contract.banned_words checks the source
                text = TC.xref_cut(text, spec.kind, spec.xref_text_marks)
            h = common.banned_hits(text)
            if h or any(ch in text for ch in BANNED_CHARS):
                probs.append(f"{vol}/{rel}: {h[:2]}")
    for rel in OWNED_SOURCES:
        with open(os.path.join(REPO, *rel.split("/")), encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                h = common.banned_hits(node.value)
                if h or any(ch in node.value for ch in BANNED_CHARS):
                    probs.append(f"{rel}:{node.lineno}: {h[:1] or 'arrow or alert sign'}")
    return (not probs, f"explorer text files and {len(OWNED_SOURCES)} owned sources scanned"
            + (f"; {probs[:6]}" if probs else ""))


# ----------------------------------------------------------------------------- format units
CUT_ALLOWED = (r"hexdigest\(\)\[:16\]", r"body\[:4\]", r"split\(\"/\"\)\[:2\]")


def text_cuts(ctx):
    """R3 / A4: no text or list the owned modules print or write is cut without 'k of N' (a slice [:n] of n >= 3 in
    a source line is a cut unless it is an id or a fixed-width field of CUT_ALLOWED); tsf_reader prints a part whole
    (and with --max-chars N ends the cut with '... (N of M characters)')."""
    import contextlib
    import io
    _X, _ED, TR, _L = _mods()
    hits = []
    for rel in OWNED_SOURCES:
        with open(os.path.join(REPO, rel), encoding="utf-8") as fh:
            for i, line in enumerate(fh, 1):
                code = line.split("#", 1)[0]
                for m in re.finditer(r"\[:(\d+)\]", code):
                    if int(m.group(1)) >= 3 and not any(re.search(a, code) for a in CUT_ALLOWED):
                        hits.append(f"{rel}:{i}")
                if re.search(r"[\"']\s*(,\s*)?\.\.\.[\"']", code):
                    hits.append(f"{rel}:{i} ('...' without k of N)")
    root = _root(ctx)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        TR.main(["--root", root, "g", "0", "gdd"])
    whole = TR._part_json(TR.read_part(root, "g", 0, "gdd"))
    full = buf.getvalue().rstrip("\n") == whole
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        TR.main(["--root", root, "g", "0", "gdd", "--max-chars", "50"])
    marked = buf.getvalue().rstrip("\n").endswith(f"(50 of {len(whole):,} characters; --max-chars 0 prints all)")
    ok = not hits and full and marked and len(whole) > 2000
    return (ok, f"owned sources: {len(hits)} cuts without k of N; tsf_reader part g 0 gdd printed whole "
            f"({len(whole):,} characters): {full}; --max-chars 50 marked: {marked}" + (f"; {hits[:8]}" if hits else ""))


def swap_fallback(ctx):
    """R14: when renaming the old folder fails (Windows: a handle inside it), the in-place update moves each file and
    lists every failure per path (stage info swap_fallback_errors, stale_not_removed) and manifest.json says complete
    false with the failed paths (export refuses it)."""
    X = _mods()[0]
    from tahoemap import common
    d = _work(ctx, "swap")
    final, tmp = os.path.join(d, "explorer"), os.path.join(d, "explorer.tmp")
    for root, files in ((final, {"manifest.json": '{"complete": true}', "web/a.js": "old", "web/gone.js": "old"}),
                        (tmp, {"manifest.json": '{"complete": true, "run": "new"}', "web/a.js": "new",
                               "web/b.js": "new"})):
        for rel, text in files.items():
            p = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(text)
    real_rename, real_replace, real_remove = os.rename, common.replace_file, common.remove_file

    def rename(a, b):
        if os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(final)):
            raise PermissionError("a handle inside the folder")
        return real_rename(a, b)

    def replace(a, b):
        if b.endswith("b.js"):
            raise PermissionError("locked")
        return real_replace(a, b)

    def remove(p):
        if p.endswith("gone.js"):
            raise PermissionError("locked")
        return real_remove(p)
    try:
        os.rename, common.replace_file, common.remove_file = rename, replace, remove
        res = X.swap_in(tmp, final)
    finally:
        os.rename, common.replace_file, common.remove_file = real_rename, real_replace, real_remove
    with open(os.path.join(final, "manifest.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    ok = (res["how"] == "in place" and res["errors"] == ["explorer/web/b.js: PermissionError"]
          and res["stale_not_removed"] == ["explorer/web/gone.js: PermissionError"] and man.get("complete") is False
          and man.get("swap_fallback_errors") == res["errors"] and man.get("run") == "new")
    return (ok, f"in-place update with one file not moved and one old file locked: errors {res['errors']}, stale "
            f"{res['stale_not_removed']}; manifest complete {man.get('complete')}, failed paths listed "
            f"{man.get('swap_fallback_errors') == res['errors']}")


def json_nonfinite(ctx):
    X = _mods()[0]
    from tahoemap import surfaces
    v = X.jsonable({"a": float("nan"), "b": float("inf"), "c": float("-inf"), "d": np.float32(1.5)})
    ok = v == {"a": None, "b": "inf", "c": "-inf", "d": 1.5}
    back = surfaces.json_value(float("nan"))
    return (ok and back is None, f"R15 coding: {v}; surfaces.json_value(NaN) = {back!r}")


def split_large(ctx):
    X, _ED, TR, _L = _mods()
    rng = np.random.default_rng(0)
    arr = rng.standard_normal((300, 50)).astype(np.float32)
    df = pd.DataFrame({"col": np.arange(4000, dtype=np.int64), "v": rng.standard_normal(4000)})
    keep = X.FILE_MAX_MB
    try:
        X.FILE_MAX_MB = 0.02
        texts = X.shard_texts("g/00/0000.js", "run", "g", {"a": arr}, {"t": df}, {"keys": [0]})
    finally:
        X.FILE_MAX_MB = keep
    heads, arrs, tabs = [], [], []
    for _rel, text in texts:
        _sid, body = TR.unwrap(text)
        h, a, t = TR.decode(body)
        heads.append(h)
        arrs.append(a["a"])
        tabs.append(pd.DataFrame(t["t"]))
    joined = np.concatenate(arrs)
    tj = pd.concat(tabs, ignore_index=True)
    ok = len(texts) > 1 and joined.tobytes() == arr.tobytes() and np.array_equal(tj["v"].to_numpy(), df["v"].to_numpy())
    ok = ok and all(h.get("part", {}).get("of") == len(texts) for h in heads)
    # a streamed whole array (a plate group of the build, t/atlas.pseudobulk/group<k>.js): cut up front from a memory
    # map into parts, each encoded and written alone; read_path of the explorer joins the parts to the source
    from tahoemap import surfaces
    out = _fixture(ctx)
    srcs = sorted(glob.glob(os.path.join(out, "atlas", "pseudobulk", "group*.npy")))
    n_parts, ok2 = 0, bool(srcs)
    if srcs:
        rel = os.path.relpath(srcs[0], out).replace(os.sep, "/")
        d = _work(ctx, "split_stream")
        try:
            X.FILE_MAX_MB = 1
            with surfaces.open_maps(out, [rel]) as maps:
                files = X.write_shard(d, "t/atlas.pseudobulk/group000.js", "run", "t", {"g": maps[rel]}, {}, {})
                want_k = X.n_parts(maps[rel].nbytes)
        finally:
            X.FILE_MAX_MB = keep
        n_parts = len(files)
        got = np.concatenate([TR.read_shard(os.path.join(d, *r.split("/")))[1]["g"] for r, _n in files])
        ok2 = n_parts == want_k and n_parts > 1 and \
            got.tobytes() == np.load(srcs[0]).tobytes() and all(n <= 2 ** 20 for _r, n in files)
        # the whole explorer: the group arrays are in t/atlas.pseudobulk/ and equal their sources
        root = os.path.join(out, "explorer")
        for q in srcs:
            name = os.path.basename(q)[:-4]
            _h, arrays, _t = TR.read_path(root, "t", f"atlas.pseudobulk/{name}")
            if arrays.get(f"atlas.pseudobulk.{name}") is None or \
                    arrays[f"atlas.pseudobulk.{name}"].tobytes() != np.load(q).tobytes():
                ok2 = False
    return (ok and ok2, f"{len(texts)} parts at a forced file_max_mb of 0.02 MiB; rejoined bit-equal: {ok}; a build "
            f"group array streamed into {n_parts} parts at 1 MiB, rejoined bit-equal, and the {len(srcs)} group arrays "
            f"of the explorer (t/atlas.pseudobulk/) equal their sources: {ok2}")


def _rebuild(ctx, name, **opts):
    d, n = _copy_out(ctx, name)
    p = os.path.join(d, "stages", "explorer.json")
    if os.path.exists(p):
        os.remove(p)
    return d, n, _stage(d, **opts)


def volumes(ctx):
    X, _ED, TR, _L = _mods()
    keep = X.DATA_VOLUME_MAX_MB
    try:
        X.DATA_VOLUME_MAX_MB = 1
        d, _n, info = _rebuild(ctx, "volumes")
    finally:
        X.DATA_VOLUME_MAX_MB = keep
    root = os.path.join(d, "explorer")
    vols = TR.js_object(os.path.join(root, "web", "d", "volumes.js"))
    hosts = TR.js_object(os.path.join(root, "web", "d", "hosts.js")).get("hosts") or {}
    names = [v["name"] for v in vols]
    probs = []
    n = 0
    for v in vols:
        for r, _ds, fs in os.walk(os.path.join(root, v["name"])):
            for f in fs:
                rel = os.path.relpath(os.path.join(r, f), os.path.join(root, v["name"])).replace(os.sep, "/")
                if rel in ("README.md", "MANIFEST.tsv"):
                    continue
                n += 1
                if TR.volume_of(root, rel) != v["name"]:
                    probs.append(f"{rel}: volumes.js finds {TR.volume_of(root, rel)}")
    miss = [v for v in names if v not in hosts]
    # the default host of every data volume is the repository export creates (links.data_volume_url, export.DATA_REPO)
    from tahoemap import export as EX
    rep = _L.github_repo()
    if rep:
        probs += [f"hosts.js {v}: {hosts.get(v)} (export: {EX._raw(rep[0], rep[1] + EX.DATA_REPO[v], 'main')})"
                  for v in names if v != "web" and hosts.get(v) != EX._raw(rep[0], rep[1] + EX.DATA_REPO[v], "main")]
    head, _a, _t = TR.read_path(root, "x", 0)
    return (len(names) > 1 and not probs and not miss, f"{len(names)} data volumes at data_volume_max_mb = 1 MiB, "
            f"{n} files each found in its volume through d/volumes.js; hosts for {len(names) - len(miss)} of "
            f"{len(names)}" + (f"; {probs[:3]} {miss[:3]}" if probs or miss else ""))


def guard(ctx):
    X, _ED, TR, _L = _mods()
    base = _manifest(ctx)
    late = ("README.md", "MANIFEST.tsv", "d/paths.js", "d/volumes.js", "d/hosts.js")    # written after the guard
    web = sum(r["bytes"] for r in base["volumes"]["web"] if r["path"] not in late)
    fj = sum(r["bytes"] for r in base["volumes"]["web"] if r["path"].startswith("d/files"))
    lim = (web - fj / 2) / 2 ** 20
    d, _n, info = _rebuild(ctx, "guard", pages_max_mb=lim)
    with open(os.path.join(d, "explorer", "manifest.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    moves = man.get("moves") or []
    n0 = sum(len(v) for v in base["volumes"].values())
    n1 = sum(len(v) for v in man["volumes"].values())
    moved = [m["part"] for m in moves]
    found = all(any(r["path"] == p for r in man["volumes"].get("data_1", [])) for p in moved)
    return (bool(moves) and n0 == n1 and found, f"{len(moves)} parts moved to data_1 at pages_max_mb {lim:.2f} "
            f"({', '.join(moved[:4])}); files {n1} = {n0}; every moved part in data_1: {found}")


def determinism(ctx):
    d1, _n, _i = _rebuild(ctx, "det1")
    d2, _n, _i = _rebuild(ctx, "det2")
    diffs = []
    for v in sorted(os.listdir(os.path.join(d1, "explorer"))):
        m1 = os.path.join(d1, "explorer", v, "MANIFEST.tsv")
        m2 = os.path.join(d2, "explorer", v, "MANIFEST.tsv")
        if os.path.isfile(m1):
            if not os.path.isfile(m2) or open(m1, encoding="utf-8").read() != open(m2, encoding="utf-8").read():
                diffs.append(v)
    return (not diffs, "two runs: every volume's MANIFEST.tsv equal" + (f"; differ: {diffs}" if diffs else ""))


def sizes(ctx):
    X = _mods()[0]
    man = _manifest(ctx)
    probs = []
    for vol, recs in man["volumes"].items():
        per = {}
        for r in recs:
            if len(r["path"]) > X.MAX_PATH:
                probs.append(f"{vol}/{r['path']} path {len(r['path'])}")
            if r["bytes"] > X.FILE_MAX_MB * 2 ** 20:
                probs.append(f"{vol}/{r['path']} {r['bytes']} bytes")
            d = r["path"].rsplit("/", 1)[0] if "/" in r["path"] else ""
            per[d] = per.get(d, 0) + 1
        probs += [f"{vol}/{d}: {n} entries" for d, n in per.items() if n > X.MAX_ENTRIES]
    web = sum(r["bytes"] for r in man["volumes"].get("web", []))
    return (not probs and web <= X.PAGES_MAX_MB * 2 ** 20,
            f"{sum(len(v) for v in man['volumes'].values())} files within MAX_PATH {X.MAX_PATH}, FILE_MAX_MB "
            f"{X.FILE_MAX_MB}, MAX_ENTRIES {X.MAX_ENTRIES}; web {web / 2 ** 20:.1f} MiB" + (f"; {probs[:5]}" if probs
                                                                                            else ""))


def line_dd(ctx):
    _X, _ED, TR, _L = _mods()
    d, _n, info = _rebuild(ctx, "line_dd", line_dd=True)
    root = os.path.join(d, "explorer")
    probs = []
    # every corrected array with its twins (D1, R9): lfc, lfc_W0, lfc_raw, z, z_unscaled
    want_parts = {"lfc", "lfc_W0", "lfc_raw", "z", "z_unscaled"}
    if set(_ED.LINE_DD.values()) != want_parts:
        probs.append(f"LINE_DD parts {sorted(_ED.LINE_DD.values())}")
    D = np.load(os.path.join(d, "tensor", "DDL_lfc.npy"), mmap_mode="r").shape[1]
    for rel, part in _ED.LINE_DD.items():
        a = np.load(os.path.join(d, *rel.split("/")), mmap_mode="r")
        for dd in (0, D - 1):
            head, arrays, _t = TR.read_path(root, "y", dd)
            want = np.asarray(a[:, dd, :]).astype(np.float16)
            if arrays.get(part) is None or arrays[part].tobytes() != want.tobytes():
                probs.append(f"y {dd}: {part} differs from {rel}")
        del a
    dd_vols = [v for v in os.listdir(root) if v.startswith("data_dd_")]
    return (not probs and bool(dd_vols), f"--with-line-dd: {len(dd_vols)} data_dd volume(s); y files of dd 0 and "
            f"the last hold {', '.join(sorted(_ED.LINE_DD.values()))} equal to their DDL_* sources as float16"
            + (f"; {probs}" if probs else ""))


def docs_paths(ctx):
    _X, ED, _TR, _L = _mods()
    want = paths_table(ED.EXPLORER_PATHS)
    p = os.path.join(REPO, "docs", "explorer-data.md")
    with open(p, encoding="utf-8") as fh:
        text = fh.read()
    m = re.search(r"<!-- gen:explorer_paths -->\n(.*?)<!-- /gen:explorer_paths -->", text, re.S)
    if m is None:
        return (False, "docs/explorer-data.md has no gen:explorer_paths block")
    names = set(re.findall(r"\(`docs/([a-z-]+\.md)`\)", text))
    gone = [n for n in ("review.md", "direction.md") if os.path.exists(os.path.join(REPO, "docs", n))]
    return (m.group(1) == want and not gone, "the EXPLORER_PATHS table of docs/explorer-data.md equals the record"
            if m.group(1) == want else "the EXPLORER_PATHS table of docs/explorer-data.md differs (regenerate it with "
            "--regenerate-docs)" + (f"; {gone} exist" if gone else "") + f"; {len(names)} docs named")


def paths_table(rec):
    L = ["| kind | path pattern | key | volume family |", "|---|---|---|---|"]
    for k, (pat, key, fam) in rec["kinds"].items():
        L.append(f"| `{k}` | `{pat}` | {key} | {fam} |")
    return "\n".join(L) + "\n"


def dims(ctx):
    from tahoemap import common
    import argparse as ap
    X = _mods()[0]
    n = X.need(common.REAL_DIMS, ap.Namespace(out=None, memory_gb=6.0, line_dd=False))
    return (common.REAL_DIMS.G == 62713, f"REAL_DIMS G {common.REAL_DIMS.G}; need at REAL_DIMS: memory "
            f"{n.mem_gb:.2f} GB, disk {sum(n.disk_bytes.values()) / 1e9:.1f} GB (bound "
            f"{sum(n.disk_bound.values()) / 1e9:.1f} GB)")


def _disk_vs_need(out, line_dd=False):
    """[(key, estimate, measured, bound)] of need(dims of OUT, out=OUT) against the explorer OUT holds, and the
    problems: a key outside 10 % + 1 MB of its estimate or above its bound (acceptance 8.2; review ED-R4)."""
    from tahoemap import common
    import argparse as ap
    X = _mods()[0]
    n = X.need(common.dims_of(out), ap.Namespace(out=out, memory_gb=6.0, line_dd=line_dd))
    rows, probs = [], []
    for k, v in sorted(n.disk_bytes.items()):
        got = H._glob_bytes(os.path.join(out, k))
        bd = n.disk_bound.get(k)
        rows.append((k, v, got, bd))
        if abs(got - v) > 0.10 * v + 1e6:
            probs.append(f"{k}: {got / 1e6:.2f} MB written, {v / 1e6:.2f} MB estimated")
        if bd is not None and got > bd:
            probs.append(f"{k}: {got / 1e6:.2f} MB above its bound {bd / 1e6:.2f} MB")
    return n, rows, probs


def size_projection(ctx):
    """need() against the fixture's explorer, key by key (within 10 % + 1 MB, at most the bound), and need() at
    REAL_DIMS with --with-line-dd from the fixture's sources (memory at most 6 GB, the web volume within
    pages_max_mb); with TAHOEMAP_EXPLORER_BIG_OUT (an OUT of the G 5,000 fixture with its explorer) the same key
    checks there (review ED-R4)."""
    from tahoemap import common
    import argparse as ap
    X = _mods()[0]
    out = _fixture(ctx)
    n0, rows, probs = _disk_vs_need(out)
    big = os.environ.get("TAHOEMAP_EXPLORER_BIG_OUT")
    txt_big = "no G 5,000 OUT given (TAHOEMAP_EXPLORER_BIG_OUT)"
    if big and os.path.isfile(os.path.join(big, "explorer", "manifest.json")):
        _n1, rows1, probs1 = _disk_vs_need(big)
        probs += [f"G {common.dims_of(big).G}: {x}" for x in probs1]
        txt_big = (f"G {common.dims_of(big).G:,}: {len(rows1)} keys, {sum(r[2] for r in rows1) / 1e6:.1f} MB written "
                   f"against {sum(r[1] for r in rows1) / 1e6:.1f} MB estimated")
    n = X.need(common.REAL_DIMS, ap.Namespace(out=out, memory_gb=6.0, line_dd=True))
    web = n.disk_bytes.get("explorer/web/**", 0)
    tot = sum(n.disk_bytes.values())
    if not (web <= X.PAGES_MAX_MB * 2 ** 20 and tot > 0 and n.mem_gb <= 6.0):
        probs.append("need(REAL_DIMS) above the limits")
    return (not probs, f"fixture G {common.dims_of(out).G:,}: {len(rows)} keys, "
            f"{sum(r[2] for r in rows) / 1e6:.1f} MB written against {sum(r[1] for r in rows) / 1e6:.1f} MB estimated, "
            f"each within 10 % + 1 MB and its bound; {txt_big}; need(REAL_DIMS) with --with-line-dd from the run's "
            f"sources: memory {n.mem_gb:.2f} GB, disk {tot / 1e9:.1f} GB ({len(n.disk_bytes)} keys; web "
            f"{web / 1e6:.0f} MB), {tot / (X.DATA_VOLUME_MAX_MB * 2 ** 20):.1f} data volumes"
            + (f"; {probs[:6]}" if probs else ""))


def _peak_of_stage(out):
    """Peak RSS (GB) of the explorer stage run in a child process on OUT with TAHOEMAP_TEST_CHUNKS=min (the blocks
    need() counts; the child's own high-water mark VmHWM on Linux: ru_maxrss carries the parent's over fork and exec),
    and the child's need (GB)."""
    import subprocess
    env = dict(os.environ, TAHOEMAP_TEST_CHUNKS="min")
    code = ("import resource, sys, argparse; sys.path.insert(0, %r); from tahoemap import explorer as X, common; "
            "o = argparse.Namespace(out=%r, memory_gb=6.0, line_dd=False, site_url=None, data_url=None, "
            "pages_max_mb=None); X.run_stage(%r, o); n = X.need(common.dims_of(%r), o); "
            "k = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024); "
            "hwm = [l for l in open('/proc/self/status') if l.startswith('VmHWM')] if sys.platform.startswith('linux') "
            "else []; k = int(hwm[0].split()[1]) * 1024 if hwm else k; "
            "print('PEAK', k, 'NEED', n.mem_gb)") % (REPO, out, out, out)
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-2000:])
    tail = r.stdout.split("PEAK")[-1].split()
    return float(tail[0]) / 1e9, float(tail[2])


def memory_need(ctx):
    """The stage's peak RSS (child process, TAHOEMAP_TEST_CHUNKS=min) on a copy of the fixture within 1.10 x need +
    0.10 GB and need within 3 x peak + 0.5 GB (acceptance 8.2; review ED-R3); with TAHOEMAP_EXPLORER_BIG_OUT the same
    on a copy of that OUT (the G 5,000 fixture)."""
    res, probs = [], []
    outs = [("fixture", None)]
    big = os.environ.get("TAHOEMAP_EXPLORER_BIG_OUT")
    if big and os.path.isdir(os.path.join(big, "stages")):
        outs.append(("big", big))
    for name, src in outs:
        if src is None:
            d, _n = _copy_out(ctx, "memory_need")
        else:
            d = _work(ctx, "memory_need_big")
            H.link_tree(src, d, exclude=lambda r: r == "explorer" or r.startswith(("explorer/", "explorer.")))
        p = os.path.join(d, "stages", "explorer.json")
        if os.path.exists(p):
            os.remove(p)
        gb, need = _peak_of_stage(d)
        ok = gb <= 1.10 * need + 0.10 and need <= 3 * gb + 0.5
        if not ok:
            probs.append(name)
        from tahoemap import common
        res.append(f"{name} (G {common.dims_of(d).G:,}): peak {gb:.3f} GB, need {need:.3f} GB")
        H.remove_tree(d)
    return (not probs, "; ".join(res) + ("" if len(outs) > 1 else "; no G 5,000 OUT given (TAHOEMAP_EXPLORER_BIG_OUT)")
            + (f"; outside the rule: {probs}" if probs else ""))


def ids_real_width(ctx):
    from tahoemap import common
    X, ED, _TR, L = _mods()
    D = common.REAL_DIMS
    keys = {"g": D.G - 1, "xg": D.G - 1, "x": D.G - 1, "p": D.D - 1, "y": D.D - 1, "l": D.L - 1, "dr": D.DR - 1,
            "pl": D.P - 1, "m": 999, "cs": 9999, "xu": 9999, "search": D.G - 1, "xd": D.DR - 1}
    probs, got = [], {}
    for k, v in keys.items():
        p = L.data_path(k, v)
        got[k] = p
        if len(p) > X.MAX_PATH:
            probs.append(f"{k}: {p}")
    return (not probs and got["x"] == "x/62/62712.js", f"largest keys at REAL_DIMS: {got['x']}, {got['g']}, "
            f"{got['p']}" + (f"; {probs}" if probs else ""))


def map_copy(ctx):
    root = _root(ctx)
    page = os.path.join(root, "web", "map", "gene_map.html")
    if not os.path.isfile(os.path.join(_fixture(ctx), "map", "gene_map.html")):
        return ("skip", "no map in this run")
    with open(page, encoding="utf-8") as fh:
        text = fh.read()
    m = re.search(r'<script id="tm-data" type="application/json">(.*?)</script>', text, re.S)
    idx_p = os.path.join(root, "web", "map", "gene_map_data", "index.json")
    with open(idx_p, encoding="utf-8") as fh:
        idx = json.load(fh)
    files = [idx["xref"]["file"]] + [r["file"] for r in idx.get("parts", [])]
    miss = [f for f in files if not os.path.isfile(os.path.join(root, "web", "map", *f.split("/")))]
    base = None
    if m is not None:
        base = json.loads(m.group(1)).get("stamp", {}).get("explorer_base")
    else:
        for r in idx.get("parts", []):
            if "stamp" in (r.get("keys") or []):
                with open(os.path.join(root, "web", "map", *r["file"].split("/")), encoding="utf-8") as fh:
                    t = fh.read()
                base = json.loads(t[t.index(",") + 1:t.rstrip().rindex(")")]).get("stamp", {}).get("explorer_base")
    sha_ok = all(_sha(os.path.join(root, "web", "map", *r["file"].split("/"))) == r["sha256"]
                 for r in [idx["page"], idx["xref"]] + idx.get("parts", []))
    return (base == "../" and not miss and sha_ok, f"map copy: explorer_base {base!r}; {len(files)} files of "
            f"index.json present ({len(miss)} missing); index.json sha256 equal to the copies: {sha_ok}")


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def links(ctx):
    L = _mods()[3]
    import urllib.parse
    site = "https://owner.github.io/repo/"
    bad = []
    for label in ("Idarubicin (hydrochloride)", "HepG2/C3A", "SYM (ENSG00000123)", "a b#c?d%e", "TRIM72"):
        for u in (L.drug(site, label), L.line(site, label), L.gene(site, label, "drugs"), L.module(site, label),
                  L.search(site, label)):
            seg = u.split("#/", 1)[1].split("/")[1]
            if urllib.parse.unquote(seg) != label or any(ch in seg for ch in " ()/#?"):
                bad.append((label, u))
    want = {"https://owner.github.io/repo/#/gene/col:12/comparisons": L.gene(site, 12, "comparisons"),
            "https://owner.github.io/repo/#/gene/TRIM72/line/line:3": L.gene(site, "TRIM72", sub=("line", 3)),
            "https://owner.github.io/repo/#/drug/drug:4": L.drug(site, 4),
            "https://owner.github.io/repo/#/line/line:2": L.line(site, 2),
            "https://owner.github.io/repo/#/module/module:7": L.module(site, 7),
            "https://owner.github.io/repo/#/pair/col:1/col:2": L.pair(site, 1, 2),
            "https://owner.github.io/repo/map/gene_map.html#col=5": L.map_gene(site, 5),
            "https://owner.github.io/repo/#/dd/12/lines": L.dd(site, 12, "lines")}
    bad += [(w, g) for w, g in want.items() if w != g]
    if "direction" in L.GENE_TABS or "comparisons" not in L.GENE_TABS or hasattr(L, "group"):
        bad.append("GENE_TABS / group route")
    remotes = {"https://github.com/o/r.git": ("o", "r"), "git@github.com:o/r.git": ("o", "r"),
               "http://local_proxy@127.0.0.1:43173/git/o/r": ("o", "r"), "https://gitlab.com/o/r.git": None}
    bad += [(u, w) for u, w in remotes.items() if L.parse_remote(u) != w]
    if L.gene(None, 1) is not None or L.site_url("none") is not None:
        bad.append("no site gives None")
    # one naming of the data repositories (70-surfaces 6.2, 6.8): the stage's default d/hosts.js URL names the
    # repository export creates and its publish scripts push to
    from tahoemap import export as EX
    for v in ("data_1", "data_12", "data_dd_3"):
        want_u = EX._raw("o", "r" + EX.DATA_REPO[v], "main")
        if L.data_volume_url(v, repo=("o", "r")) != want_u:
            bad.append(f"data_volume_url({v}) {L.data_volume_url(v, repo=('o', 'r'))} != export's {want_u}")
    if L.data_volume_url("data_2", "https://h/{volume}/") != "https://h/data_2/":
        bad.append("--data-url {volume} not substituted")
    for kw in ({"tab": "nope"}, {"tab": "drugs", "sub": ("line", 1)}, {"sub": ("nope", 1)}):
        try:
            L.gene(site, 1, **kw)
            bad.append(f"links.gene accepted {kw}")
        except ValueError:
            pass
    return (not bad, f"{len(want)} routes by key, 25 label routes quoted, {len(remotes)} remotes"
            + (f"; {bad[:4]}" if bad else ""))


def pipeline_links(ctx):
    d, n = _copy_out(ctx, "links_probe")
    from tahoemap import common
    errors = 0
    for r, _ds, fs in os.walk(d, topdown=False):
        for f in fs:
            try:
                common.remove_file(os.path.join(r, f))
            except OSError:
                errors += 1
    H.remove_tree(d)
    return (n["linked"] > 0 and errors == 0, f"test copy of the fixture: {n['linked']} files hard-linked, "
            f"{n['copied']} copied (links failed), {n['excluded']} left out; removed per file with "
            f"common.remove_file, {errors} errors")


# ----------------------------------------------------------------------------- exports
def export_lists(ctx):
    from tahoemap import export as E
    out = _fixture(ctx)
    probs = []
    dest = _work(ctx, "export_results")
    H.remove_tree(dest)
    rec = E.export(out, dest, max_mb=0.5)
    for f in ("comparisons", "xref"):
        if not os.path.isdir(os.path.join(dest, f)) and os.path.isdir(os.path.join(out, f)):
            probs.append(f"no {f}/")
    for f in ("review", "direction"):
        if os.path.exists(os.path.join(dest, f)):
            probs.append(f"{f}/ exported")
    joined = 0
    for jp in glob.glob(os.path.join(dest, "**", "*.join.txt"), recursive=True):
        with open(jp, encoding="utf-8") as fh:
            lines = [x.strip() for x in fh if x.strip() and not x.startswith("#")]
        parts, sha = lines[:-1], lines[-1].split()[-1]
        h = hashlib.sha256()
        for p in parts:
            with open(os.path.join(os.path.dirname(jp), p), "rb") as fh:
                h.update(fh.read())
        src = os.path.join(out, os.path.relpath(jp, dest)[:-len(".join.txt")])
        if h.hexdigest() != sha or sha != _sha(src):
            probs.append(f"{jp}: parts do not join to the source")
        joined += 1
    with open(os.path.join(dest, "README.md"), encoding="utf-8") as fh:
        readme = fh.read()
    if "probable" in readme or "\u26a0" in readme:
        probs.append("README holds reading words or the alert sign")
    # --hash: a changed file of equal size and time is copied again
    victim = "run_options.json"
    dp = os.path.join(dest, victim)
    st = os.stat(dp)
    with open(dp, "rb") as fh:
        data = bytearray(fh.read())
    data[0:1] = b" " if data[0:1] != b" " else b"\n"
    with open(dp, "wb") as fh:
        fh.write(bytes(data))
    os.utime(dp, ns=(st.st_atime_ns, st.st_mtime_ns))
    E.export(out, dest, force=True, max_mb=0.5, hash_check=True)
    if _sha(dp) != _sha(os.path.join(out, victim)):
        probs.append("--hash did not copy a changed file of equal size and time")
    dest2 = _work(ctx, "export_nosplit")
    H.remove_tree(dest2)
    rec2 = E.export(out, dest2, max_mb=0.5, no_split=True)
    if not rec2["too_large"]:
        probs.append("--no-split listed no file")
    # explorer export
    dx = _work(ctx, "export_explorer")
    H.remove_tree(dx)
    rx = E.explorer_export(out, dx, github="o/r")
    vols = sorted(os.listdir(os.path.join(out, "explorer")))
    for v in vols:
        if os.path.isdir(os.path.join(out, "explorer", v)) and not os.path.isdir(os.path.join(dx, E.folder_of(v))):
            if not v.startswith("data_dd_"):
                probs.append(f"no DEST folder for {v}")
    lists = []
    for p in glob.glob(os.path.join(dx, "batches", "*.txt")):
        with open(p, encoding="utf-8") as fh:
            lists += [x.strip() for x in fh if x.strip()]
    bad = [x for x in lists if x in ("EXPLORER_EXPORT.json", "publish.ps1", "publish.sh") or x.startswith("batches/")]
    if bad:
        probs.append(f"upload lists name {bad[:3]}")
    with open(os.path.join(dx, "publish.sh"), encoding="utf-8") as fh:
        sh = fh.read()
    with open(os.path.join(dx, "publish.ps1"), encoding="utf-8") as fh:
        ps = fh.read()
    for v in rx["data_repos"]:
        if v not in sh or v not in ps:
            probs.append(f"publish scripts do not name {v}")
    leak = 0
    for p in lists[:400]:
        for folder in [E.folder_of(v) for v in vols]:
            q = os.path.join(dx, folder, *p.split("/"))
            if os.path.isfile(q) and q.endswith((".md", ".js", ".tsv", ".html")):
                with open(q, encoding="utf-8", errors="replace") as fh:
                    t = fh.read()
                if dx in t or out in t:
                    leak += 1
    if leak:
        probs.append(f"{leak} uploaded files hold the DEST or OUT path")
    # a dropped volume is removed: fake an earlier export with one more volume
    extra = os.path.join(dx, "data_9")
    os.makedirs(os.path.join(extra, "g"), exist_ok=True)
    with open(os.path.join(extra, "g", "x.js"), "w", encoding="utf-8") as fh:
        fh.write("x")
    with open(os.path.join(extra, "MANIFEST.tsv"), "w", encoding="utf-8") as fh:
        fh.write("path\tbytes\tsha256\ng/x.js\t1\t" + hashlib.sha256(b"x").hexdigest() + "\n")
    with open(os.path.join(dx, E.RECORD), encoding="utf-8") as fh:
        r0 = json.load(fh)
    r0.setdefault("volumes", {})["data_9"] = {"files": 1}
    with open(os.path.join(dx, E.RECORD), "w", encoding="utf-8") as fh:
        json.dump(r0, fh)
    E.explorer_export(out, dx, force=True, github="o/r")
    if os.path.exists(os.path.join(extra, "g", "x.js")) or os.path.isdir(os.path.join(extra, "g")):
        probs.append("the files of a dropped volume stayed")
    return (not probs, f"results export: {rec['files']} files, {joined} split files join to their sources, "
            f"--no-split lists {len(rec2['too_large'])}; explorer export: {len(rx['data_repos'])} data volume(s), "
            f"{len(lists)} upload list rows" + (f"; {probs[:5]}" if probs else ""))


def release_assets(ctx):
    """R19 / D1: every file d/files.js lists is above data_volume_max_mb at REAL_DIMS by its own bytes, and its
    reason names where it is published; export --explorer --with-effects writes every RELEASE_TENSORS file (the
    per-line tensor with every twin, R and R_W0) as parts below 2 GiB that join along axis 1 to the source bit for
    bit; RELEASE_ASSETS.txt names them."""
    from tahoemap import export as E
    X, ED, TR, _L = _mods()
    out = _fixture(ctx)
    probs = []
    _h, _a, t = TR.read_frames(os.path.join(out, "explorer", "web", "d", "files.js"))
    f = t["files"]
    lim = ED.EXPLORER_PATHS["data_volume_max_mb"] * 2 ** 20
    lst = f[f["form"] == "listed"]
    for p, rb, reason in zip(lst["path"], lst["real_bytes"], lst["reason"]):
        if int(rb) <= lim:
            probs.append(f"{p}: listed at {int(rb):,} B at REAL_DIMS (not above the limit)")
        if p in ED.RELEASE_TENSORS and "release files" not in reason or p not in ED.RELEASE_TENSORS and \
                "in OUT only" not in reason:
            probs.append(f"{p}: reason {reason!r}")
    if set(ED.RELEASE_TENSORS) != {"tensor/DDL_lfc.npy", "tensor/DDL_lfc_W0.npy", "tensor/DDL_lfc_raw.npy",
                                   "tensor/DDL_z.npy", "tensor/DDL_z_unscaled.npy", "tensor/R.npy",
                                   "tensor/R_W0.npy"} or tuple(E.RELEASE_TENSORS) != tuple(ED.RELEASE_TENSORS):
        probs.append(f"RELEASE_TENSORS {E.RELEASE_TENSORS}")
    dx = _work(ctx, "export_release")
    H.remove_tree(dx)
    E.explorer_export(out, dx, github="o/r", with_effects=True)
    with open(os.path.join(dx, "RELEASE_ASSETS.txt"), encoding="utf-8") as fh:
        ra = fh.read()
    n_ok = 0
    for rel in ED.RELEASE_TENSORS:
        src = os.path.join(out, *rel.split("/"))
        if not os.path.exists(src):
            continue
        parts = sorted(glob.glob(os.path.join(dx, "release", *rel[:-4].split("/")) + ".part*.npy"),
                       key=lambda q: int(re.search(r"\.part(\d+)\.npy$", q).group(1)))
        if not parts:
            probs.append(f"{rel}: no release parts")
            continue
        a = np.load(src, mmap_mode="r")
        joined = np.concatenate([np.load(q) for q in parts], axis=1)
        if joined.shape != a.shape or joined.tobytes() != np.asarray(a).tobytes():
            probs.append(f"{rel}: release parts do not join to the source")
        elif any(os.path.getsize(q) >= E.ASSET_MAX for q in parts):
            probs.append(f"{rel}: a part of 2 GiB or more")
        else:
            n_ok += 1
        del a, joined
        if f"release/{rel[:-4]}.part1.npy" not in ra:
            probs.append(f"{rel}: not in RELEASE_ASSETS.txt")
    return (not probs, f"{len(lst)} listed files above data_volume_max_mb by their own bytes with their reason; "
            f"{n_ok} release tensors join to their sources bit for bit" + (f"; {probs[:5]}" if probs else ""))


def _publish_setup(ctx):
    """(OUT copy cut into 2 data volumes, DEST of export --explorer for github o/r), built once."""
    if "publish" in _CACHE:
        return _CACHE["publish"]
    X = _mods()[0]
    from tahoemap import export as E
    base = _manifest(ctx)
    data = sum(r["bytes"] for v, recs in base["volumes"].items() if v != "web" for r in recs)
    keep = X.DATA_VOLUME_MAX_MB
    try:
        X.DATA_VOLUME_MAX_MB = max(1, int(data / 2 ** 20 * 0.6))     # two data volumes
        d, _n, info = _rebuild(ctx, "publish_out")
    finally:
        X.DATA_VOLUME_MAX_MB = keep
    from tahoemap import common
    common.stamp_stage(d, "explorer", X.VERSION, info)
    dest = _work(ctx, "publish_dest")
    H.remove_tree(dest)
    E.explorer_export(d, dest, github="o/r")
    _CACHE["publish"] = (d, dest)
    return d, dest


def _publish_e2e(ctx, kind, shell):
    """publish.<kind> run twice against local bare repositories standing in for GitHub's (the site repository with
    the branches finalized and results, one data repository per volume); the refs after each run (the retired
    test_export.py publish blocks; review ED-R9)."""
    import shutil
    import subprocess
    from tahoemap.common import find_git
    git = find_git()
    d, dest = _publish_setup(ctx)
    e2e = _work(ctx, "e2e_" + kind)
    home = os.path.join(e2e, "home")
    os.makedirs(home)
    env = dict(os.environ, HOME=home, GIT_CONFIG_NOSYSTEM="1", TAHOE_PYTHON=sys.executable, TAHOE_GIT=git)
    env.pop("GIT_CONFIG_GLOBAL", None)

    def g(*args, cwd=e2e):
        return subprocess.run([git, *args], cwd=cwd, capture_output=True, text=True, env=env)
    g("config", "--global", "user.name", "tahoemap test")
    g("config", "--global", "user.email", "test@example.invalid")
    g("config", "--global", "gc.auto", "20")
    g("config", "--global", "gc.autoDetach", "false")
    with open(os.path.join(dest, "EXPLORER_EXPORT.json"), encoding="utf-8") as fh:
        rec = json.load(fh)
    vols = sorted(rec["data_repos"])
    site_r = os.path.join(e2e, "site.git")
    data_r = {v: os.path.join(e2e, f"{v}.git") for v in vols}
    for r in [site_r] + list(data_r.values()):
        g("init", "-q", "--bare", r)
    seed = os.path.join(e2e, "seed")
    os.makedirs(seed)
    g("init", "-q", cwd=seed)
    with open(os.path.join(seed, "a.txt"), "w", encoding="utf-8") as fh:
        fh.write("code\n")
    g("add", "-A", cwd=seed)
    g("commit", "-q", "-m", "code", cwd=seed)
    g("push", "-q", site_r, "HEAD:refs/heads/finalized", cwd=seed)
    g("push", "-q", site_r, "HEAD:refs/heads/results", cwd=seed)
    g("symbolic-ref", "HEAD", "refs/heads/finalized", cwd=site_r)
    before = g("for-each-ref", "--format=%(refname) %(objectname)", cwd=site_r).stdout.split("\n")
    sp = os.path.join(dest, "publish." + kind)
    with open(sp, encoding="utf-8") as fh:
        keep = txt = fh.read()
    for v in vols:
        txt = txt.replace(f"https://github.com/o/r{_mods_export().DATA_REPO[v]}.git", data_r[v])
    txt = txt.replace("https://github.com/o/r.git", site_r)
    with open(sp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(txt)
    probs, facts = [], []
    try:
        for run in (1, 2):
            r = subprocess.run(shell + [sp], cwd=e2e, capture_output=True, text=True, env=env)
            refs = [x for x in g("for-each-ref", "--format=%(refname) %(objectname)", cwd=site_r).stdout.split("\n")
                    if x]
            names = sorted(x.split()[0] for x in refs)
            kept = [x for x in before if x and x not in refs]
            hosts = g("show", "site:d/hosts.js", cwd=site_r).stdout
            if r.returncode or kept or names != ["refs/heads/finalized", "refs/heads/results", "refs/heads/site"]:
                probs.append(f"run {run}: exit {r.returncode}, refs {names}, changed {kept}; "
                             f"{(r.stderr or '')[-300:]}")
            site_n = g("rev-list", "--count", "site", cwd=site_r).stdout.strip()
            if site_n != "1":
                probs.append(f"run {run}: site has {site_n} commits")
            for v in vols:
                dr = data_r[v]
                dnames = sorted(x.split()[0] for x in g("for-each-ref", "--format=%(refname) %(objectname)",
                                                        cwd=dr).stdout.split("\n") if x)
                main = g("rev-parse", "main", cwd=dr).stdout.strip()
                count = g("rev-list", "--count", "main", cwd=dr).stdout.strip()
                n_files = len([x for x in g("ls-tree", "-r", "--name-only", "main", cwd=dr).stdout.split("\n") if x])
                want = len(_vol_rows(os.path.join(d, "explorer", v))) + 1
                if dnames != ["refs/heads/main"] or count != str(rec["parts"][v]["lists"]) or \
                        f"/{main}/" not in hosts or n_files != want:
                    probs.append(f"run {run} {v}: refs {dnames}, {count} commits ({rec['parts'][v]['lists']} lists), "
                                 f"{n_files} files ({want}), pinned {f'/{main}/' in hosts}")
            facts.append(f"run {run}: exit {r.returncode}")
    finally:
        with open(sp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(keep)
        shutil.rmtree(e2e, ignore_errors=True)
    return (not probs, f"publish.{kind} twice against local bare repositories, {len(vols)} data volumes "
            f"({', '.join(vols)}): {'; '.join(facts)}; site repository refs finalized and results unchanged plus "
            f"site (one commit); each data repository only main, one commit per upload list, every file, its "
            f"commit pinned in site/d/hosts.js" + (f"; {probs[:4]}" if probs else ""))


def _mods_export():
    from tahoemap import export as E
    return E


def _vol_rows(root):
    with open(os.path.join(root, "MANIFEST.tsv"), encoding="utf-8") as fh:
        return [ln for ln in fh.read().split("\n")[1:] if ln.strip()]


def explorer_command_line(ctx):
    """python -m tahoemap export DEST --explorer --out OUT --github o/r on an explorer of two data volumes: exit 0,
    the next steps name publish.ps1, Settings > Pages and every data repository; --pin-data VOLUME=SHA from the
    command line pins that volume in site/d/hosts.js (the retired test_export.py block; review ED-R9)."""
    import subprocess
    E = _mods_export()
    _X, _ED, TR, _L = _mods()
    d, _dest = _publish_setup(ctx)
    dest = _work(ctx, "pub_cli")
    H.remove_tree(dest)
    r = subprocess.run([sys.executable, "-m", "tahoemap", "export", dest, "--explorer", "--out", d, "--github", "o/r"],
                       cwd=REPO, capture_output=True, text=True, encoding="utf-8", errors="replace")
    with open(os.path.join(dest, "EXPLORER_EXPORT.json"), encoding="utf-8") as fh:
        vols = sorted(json.load(fh)["data_repos"])
    last = vols[-1]
    r2 = subprocess.run([sys.executable, "-m", "tahoemap", "export", dest, "--explorer", "--pin-data",
                         f"{last}=abcdef1"], cwd=REPO, capture_output=True, text=True, encoding="utf-8",
                        errors="replace")
    hosts = TR.js_object(os.path.join(dest, "site", "d", "hosts.js")).get("hosts") or {}
    names = [f"r{E.DATA_REPO[v]}" for v in vols]
    ok = (r.returncode == 0 and "publish.ps1" in r.stdout and "Settings > Pages" in r.stdout and len(vols) > 1
          and all(n in r.stdout for n in names) and r2.returncode == 0 and "/abcdef1/" in (hosts.get(last) or ""))
    return (ok, f"export --explorer from the command line: exit {r.returncode}; next steps name {names}; --pin-data "
            f"{last}=abcdef1: exit {r2.returncode}, hosts {last} {hosts.get(last)}"
            + ("" if ok else f"; {(r.stdout + r.stderr)[-300:]} {(r2.stdout + r2.stderr)[-200:]}"))


def publish_end_to_end(ctx):
    """publish.sh (bash) end to end on an explorer cut into two data volumes (review ED-R9)."""
    import shutil
    from tahoemap.common import find_git
    bash = shutil.which("bash")
    if os.name == "nt" or not bash or not find_git():
        return ("skip", "Windows (publish_ps1_end_to_end runs there)" if os.name == "nt" else
                "bash missing" if not bash else "git missing")
    return _publish_e2e(ctx, "sh", [bash])


def publish_ps1_end_to_end(ctx):
    """publish.ps1 (PowerShell) end to end, the same checks as publish_end_to_end."""
    import shutil
    from tahoemap.common import find_git
    ps = shutil.which("pwsh") or shutil.which("powershell")
    if not ps or not find_git():
        return ("skip", "PowerShell missing (pwsh or powershell not on PATH)" if not ps else "git missing")
    return _publish_e2e(ctx, "ps1", [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"])


def readme_stage_order(ctx):
    from tahoemap import common
    dest = os.path.join(ctx.workdir or H.workdir_from(None), "explorer_rules", "export_results")
    p = os.path.join(dest, "README.md")
    if not os.path.isfile(p):
        export_lists(ctx)
    with open(p, encoding="utf-8") as fh:
        text = fh.read()
    rows = re.findall(r"^\| ([a-z]+) \| [-0-9?]+ \|", text, re.M)
    order = [s for s in rows if s in common.STAGES]
    return (order == [s for s in common.STAGES if s in order] and len(order) == len(common.STAGES),
            f"stage table rows in the order of common.STAGES: {order}")


def assets_refresh(ctx):
    """cli on a hard-linked copy with a stand-in tahoemap/explorer_app: the plan is 'explorer' alone (its page files
    changed); running it copies the page files only (app.js = the scripts joined in name order; the data files keep
    their inode); the plan is then empty; status prints the explorer's volumes and its row checks."""
    from tahoemap import cli
    X = _mods()[0]
    d, _n = _copy_out(ctx, "assets", with_explorer=True)
    for vol in os.listdir(os.path.join(d, "explorer")):          # the pages are rewritten in place: copies
        if vol == "web":
            web = os.path.join(d, "explorer", vol)
            for r, _ds, fs in os.walk(web):
                for f in fs:
                    p = os.path.join(r, f)
                    with open(p, "rb") as fh:
                        b = fh.read()
                    os.remove(p)
                    with open(p, "wb") as fh:
                        fh.write(b)
    app = os.path.join(os.path.dirname(d), "assets_app")
    if os.path.lexists(app):
        H.remove_tree(app)
    os.makedirs(os.path.join(app, "js"))
    for rel, text in (("index.html", "<!DOCTYPE html><title>stand-in page</title>\n"), ("app.css", "b{}\n"),
                      ("js/10_b.js", "var B = 2;\n"), ("js/00_a.js", "var A = 1;\n")):
        with open(os.path.join(app, *rel.split("/")), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    orig_sha, orig_dir = X.assets_sha, X.APP_DIR
    X.APP_DIR = app
    X.assets_sha = lambda app_dir=app: orig_sha(app_dir)
    try:
        ap = cli.make_parser()
        a = ap.parse_args(["run", "--out", d, "--offline"])
        a.defaults = {k: ap.get_default(k) for k in cli.REMEMBERED}
        a.data_in = a.data = d
        cli.remember_options(a, set(), save=False)
        todo, why = cli.plan(a)
        data = os.path.join(d, "explorer", "data_1", "x", "00")
        probe = sorted(os.listdir(data))[:3]
        before = {f: os.stat(os.path.join(data, f)).st_ino for f in probe}
        cli._run_stage("explorer", a)
        after = {f: os.stat(os.path.join(data, f)).st_ino for f in probe}
        web = os.path.join(d, "explorer", "web")
        with open(os.path.join(web, "app.js"), encoding="utf-8") as fh:
            appjs = fh.read()
        with open(os.path.join(d, "stages", "explorer.json"), encoding="utf-8") as fh:
            st = json.load(fh)
        todo2, _w = cli.plan(a)
        lines = cli.explorer_status(d)
    finally:
        X.assets_sha, X.APP_DIR = orig_sha, orig_dir
    joined = appjs == "// ---- 00_a.js\nvar A = 1;\n// ---- 10_b.js\nvar B = 2;\n"
    ok = (todo == ["explorer"] and before == after and joined and st["info"]["assets_sha"] == orig_sha(app)
          and todo2 == [] and len(lines) >= 3 and "rows:" in lines[1] and "every row" in lines[1])
    return ok, (f"plan {todo} ({why}); data files untouched {before == after}; app.js joined in name order {joined}; "
                f"then plan {todo2}; status: {' | '.join(lines[:2])}")


def no_mmaps_open(ctx):
    from tahoemap import surfaces
    _fixture(ctx)
    return (surfaces.OPEN_MAPS == 0, f"surfaces.OPEN_MAPS = {surfaces.OPEN_MAPS} after the stage and the checks")


def paths(ctx):
    X, ED, TR, L = _mods()
    sys.path.insert(0, HERE)
    import importlib
    TC = importlib.import_module("test_contract")
    probs, n = TC.explorer_path_problems(ED.EXPLORER_PATHS, L.data_path)
    root = _root(ctx)
    obj = TR.paths_record(root)
    if json.loads(json.dumps(obj)) != json.loads(json.dumps(ED.EXPLORER_PATHS)):
        probs.append("d/paths.js differs from EXPLORER_PATHS")
    dec = _decoded(ctx)
    read = []
    for kind, lst in sorted(dec.items()):
        lst = _keyed(dec, kind)
        if kind in ED.EXPLORER_PATHS["kinds"] and kind not in ("t", "xv", "xs") and lst:
            ks = (lst[0][1].get("meta") or {}).get("keys") or [0]
            key = ks[0]
            try:
                TR.read_path(root, kind, key)
                read.append(kind)
            except Exception as e:  # noqa: BLE001
                probs.append(f"{kind} {key}: {type(e).__name__}: {e}")
    js = "explorer-app has not landed: the JS scheme is its test" if "explorer-app" not in (ctx.landed or set()) \
        else "the JS scheme is checked by test_explorer_app"
    return (not probs, f"{n} paths of {len(ED.EXPLORER_PATHS['kinds'])} kinds equal the record; d/paths.js equals it; "
            f"read_path for kinds {', '.join(read)}; {js}" + (f"; {probs[:4]}" if probs else ""))


CHECKS = [paths, rows_complete, exact_pooled, stored_calls, page_equals_relations, set_page, genotype_parts,
          x_part_units, units_reachable, every_token, planted, flags, flag_texts, module_pages, rest_files, docs,
          inventory, xref_parts, ties_label_free, no_words, text_cuts, swap_fallback, json_nonfinite, split_large,
          volumes, guard, determinism, sizes, line_dd, docs_paths, dims, size_projection, memory_need, ids_real_width,
          map_copy, links, pipeline_links, export_lists, release_assets, explorer_command_line, publish_end_to_end,
          publish_ps1_end_to_end, readme_stage_order, assets_refresh, no_mmaps_open]


def run(ctx, only=None):
    """[(check name, value)] for the runner (statuses by tests/_helpers.to_status)."""
    _CACHE.clear()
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


def regenerate_docs():
    """Writes the EXPLORER_PATHS table into docs/explorer-data.md (the gen:explorer_paths block)."""
    _X, ED, _TR, _L = _mods()
    p = os.path.join(REPO, "docs", "explorer-data.md")
    with open(p, encoding="utf-8") as fh:
        text = fh.read()
    new = re.sub(r"(<!-- gen:explorer_paths -->\n)(.*?)(<!-- /gen:explorer_paths -->)",
                 lambda m: m.group(1) + paths_table(ED.EXPLORER_PATHS) + m.group(3), text, flags=re.S)
    if new != text:
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(new)
    return new != text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None, help="a finished fixture output (default <W>/out_seed<S>)")
    ap.add_argument("--data", default=None, help="its data folder (default <W>/data_seed<S>)")
    ap.add_argument("--only", default=None, help="comma-separated check names")
    ap.add_argument("--regenerate-docs", action="store_true", help="write the EXPLORER_PATHS table into "
                    "docs/explorer-data.md and exit")
    a = ap.parse_args()
    if a.regenerate_docs:
        print("docs/explorer-data.md " + ("rewritten" if regenerate_docs() else "unchanged"))
        return 0
    work = H.workdir_from(a.workdir)
    data = a.data or os.path.join(work, f"data_seed{a.seed}")
    out = a.out or os.path.join(work, f"out_seed{a.seed}")
    ctx = H.Ctx(REPO, work, a.seed, data, out if os.path.isdir(os.path.join(out, "stages")) else "", {}, False,
                landed=set(H.landed_packages() or ()))
    t0 = time.time()
    n = {}
    for name, val in run(ctx, set(a.only.split(",")) if a.only else None):
        st, det = H.to_status(f"test_explorer_rules::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_explorer_rules", f"test_explorer_rules::{name}", st, det, 0.0,
                                package="explorer-data"))
    print(f"\ntest_explorer_rules: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
