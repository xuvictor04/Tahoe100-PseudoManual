#!/usr/bin/env python3
"""test_explorer_app.py - the explorer pages (tahoemap/explorer_app: index.html, app.css, js/*.js; 70-surfaces 6.4,
8.1) on the explorer-data fixture output (contract 8.2).

    python tests/test_explorer_app.py [--workdir W] [--seed 0] [--out OUT] [--only a,b] [--scale-out OUT]
    python tests/test_explorer_app.py --page-texts BASE_OUT VARIANT_OUT [--variant K]

Static checks (no browser; the JavaScript runs in node when node is installed, else SKIP with the reason):
one_definition_js (the JS part of test_contract.one_definition: no JS file copies a registered parameter or flag
threshold as a literal, no 'constants.<NAME> ||' or '?? <number>' fallback; LOOKUPS-EXPLORER-154), no_words (every
string, comment and text of the owned files: no common.BANNED_WORDS match and none of the five characters; R6),
no_legacy (none of the e1e107c page names of LEGACY_NAMES: flag-word dictionaries and flag lists of the old
pages, the q text of a stored 0, direction, group and arrow routes, the review layer, the deleted d/ files; R3, R5,
R18), line_length (<= 120),
routes_static (every route of links.py has a page; links.GENE_TABS are tabs of the gene page; no direction, group or
arrows page; TESTS-182), paths_js (TM.path of every kind for keys around every file boundary, -1 included, equals
links.data_path and d/paths.js; LOOKUPS-EXPLORER-214), tsf_js (the JS decoder gives the arrays and columns
tsf_reader.read_shard gives, bit for bit, for one file of every kind; LOOKUPS-EXPLORER-132), flag_texts (TM.flagRender
equals flags.render for every registry entry, thresholds and record fields of both number types; TESTS-139, -157),
q_text (TM.fmt.qlog(x, 0) equals common.fmt_q(log10_q=x); R8), csv_names (CSV names cut to 72 characters get
'-<8 hex of sha256(name)>'; LOOKUPS-EXPLORER-216).

Browser checks (Playwright with its Chromium, else an installed Chrome; SKIP with the reason without one; the fixture
explorer opened from file:// through pathlib.Path(p).as_uri(); every wait is on the page's readiness flag, no fixed
sleep; entities picked by key or by data, never by name; arrays read with mmap_mode="r"): browser_links (TESTS-175),
browser_routes (TESTS-182), browser_search (TESTS-181), browser_line (TESTS-187), browser_xref (TESTS-188),
browser_similar (TESTS-191), browser_wells and browser_units (COMPLETENESS-1, -3), browser_values (LOOKUPS-EXPLORER-156,
TESTS-183: the stored values and the stored call, bit for bit in the CSV), browser_perline (TESTS-177, -192: the
per-line cells of a token against the tensor slab read with mmap_mode="r"), browser_map (request map--1: the map copy
opened from file://), browser_filters (TESTS-183), browser_corr (TESTS-184), page_equals_relations
(LOOKUPS-EXPLORER-173), browser_heat (LOOKUPS-EXPLORER-141), browser_modes (local, raw-like host, unreachable host
with the d/hosts.js error, another run; LOOKUPS-EXPLORER-134, -135), missing_part (LOOKUPS-EXPLORER-136: each part the
size guard moved, deleted in turn, shows its error box), browser_layout (1280, 420, 390 px), browser_timings (TESTS-197:
fail beyond 3 x the target), browser_suite (R2, TESTS-188: suite tables headed suite_list:<name> with the option;
--options-out), browser_peak (LOOKUPS-EXPLORER-133, -195: the cache and the heap after the heaviest gene,
drug-dose and line pages of the 62,713-token scale fixture, --scale-out; SKIP without it).

--page-texts renders the same routes (picked by key) on two outputs of the invariance variants and compares the page
texts after mapping the variant labels to the base labels (labels_mapped); the text of elements of class tm-option
(the vehicle rule) is reported OPTION when it differs in variant D (70-surfaces 8.2); with --inert (outputs of the
inert modes) the flag text (class tm-flag) is removed from both sides first and counted. The cross-reference blocks
(class tm-xref) are compared apart: a difference is XREF_LABEL in variants R and X and RULE (listed) in N and K,
where the cross-reference values follow the renamed reference cache by their label rules. Run facts (class
tm-runfact: file and volume sizes) are left out on both sides, as compare_outputs leaves out role run_fact.
"""
import argparse
import contextlib
import functools
import hashlib
import http.server
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "explorer-app", "kind": "unit", "required": "land"}

APP = os.path.join(REPO, "tahoemap", "explorer_app")
OWNED = ("tahoemap/explorer_app/index.html", "tahoemap/explorer_app/app.css", "tahoemap/explorer_app/js",
         "docs/explorer.md", "tahoemap/schema_parts/explorer_app.py", "tests/test_explorer_app.py")
CHARS = ("\u2192", "\u2190", "\u2191", "\u2193", "\u26a0")
TARGETS_MS = {"boot": 2000, "gene_page": 3000, "dd_page": 3000, "line_page": 3000}
READY_JS = ("() => { var r = document.documentElement.getAttribute('data-ready'); return !!(r && window.TM && "
            "TM.readyState && TM.readyState.hash === location.hash); }")
_CACHE = {}


def _js_files():
    d = os.path.join(APP, "js")
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith(".js")]


def _owned_files():
    out = []
    for rel in OWNED:
        p = os.path.join(REPO, *rel.split("/"))
        if os.path.isdir(p):
            out += [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.endswith(".js")]
        elif os.path.isfile(p):
            out.append(p)
    return out


def _read(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read()


# ----------------------------------------------------------------------------- fixture and site
def _fixture(ctx):
    """The explorer-data fixture output: ctx.out when its explorer stage ran, else the copy test_explorer_rules
    builds (contract 8.2: explorer-app runs on the explorer-data fixture)."""
    if "fixture" in _CACHE:
        return _CACHE["fixture"]
    if not ctx.out or not os.path.isdir(os.path.join(ctx.out, "stages")):
        raise H.Skip("no fixture output (run tests/run_tests.py --seed 0 first)")
    if os.path.isfile(os.path.join(ctx.out, "explorer", "manifest.json")):
        _CACHE["fixture"] = ctx.out
        return ctx.out
    import test_explorer_rules as R                       # the explorer-data fixture builder (read only)
    out = R._fixture(ctx)
    _CACHE["fixture"] = out
    return out


def _work(ctx, name, fresh=True):
    d = os.path.join(ctx.workdir or H.workdir_from(None), "explorer_app", name)
    if fresh and os.path.lexists(d):
        H.remove_tree(d)
    os.makedirs(d, exist_ok=True)
    return d


def make_site(out, dest, link=True):
    """A copy of OUT/explorer for the pages: web copied (app files written from tahoemap/explorer_app as the stage
    writes them), every data volume hard-linked (TESTS-175: no copy fallback above 1 GB). Returns (index.html,
    {linked, copied})."""
    from tahoemap import explorer as X
    src = os.path.join(out, "explorer")
    os.makedirs(dest, exist_ok=True)
    shutil.copytree(os.path.join(src, "web"), os.path.join(dest, "web"))
    n = {"linked": 0, "copied": 0}
    for v in sorted(os.listdir(src)):
        if not (v.startswith("data_") and os.path.isdir(os.path.join(src, v))):
            continue
        if link:
            r = H.link_tree(os.path.join(src, v), os.path.join(dest, v))
            n["linked"] += r["linked"]
            n["copied"] += r["copied"]
    web = os.path.join(dest, "web")

    class _W:
        written = {}
        tmp = dest
        put_text = X.Builder.put_text
    for f in ("index.html", "app.css", "app.js"):
        p = os.path.join(web, f)
        if os.path.exists(p):
            os.remove(p)
    w = _W()
    w.tmp = dest
    X.Builder.write_app(w)
    return os.path.join(web, "index.html"), n


def _site(ctx):
    if "site" in _CACHE:
        return _CACHE["site"]
    out = _fixture(ctx)
    d = _work(ctx, "site")
    src_bytes = sum(os.path.getsize(os.path.join(dp, f)) for dp, _ds, fs in os.walk(os.path.join(out, "explorer"))
                    for f in fs)
    idx, n = make_site(out, d)
    if n["copied"] and src_bytes > 2 ** 30:
        H.remove_tree(d)
        raise H.Skip(f"hard links failed for {n['copied']} files and the explorer folder holds "
                     f"{src_bytes / 2 ** 30:.1f} GiB: a copy above 1 GB is refused (TESTS-175)")
    _CACHE["site"] = (out, idx, n)
    return _CACHE["site"]


# ----------------------------------------------------------------------------- node harness (static JS checks)
NODE_STUB = r"""
globalThis.window = globalThis;
window.addEventListener = function () {};
globalThis.location = {hash: '', href: 'node'};
globalThis.history = {replaceState: function () {}};
globalThis.navigator = {userAgent: 'node'};
globalThis.CustomEvent = function () {};
globalThis.document = {getElementById: function () { return null; }, createElement: function () { return {}; },
  documentElement: {setAttribute: function () {}, removeAttribute: function () {}},
  addEventListener: function () {}, dispatchEvent: function () {}, head: {appendChild: function () {}}};
"""


def _node():
    for name in ("node", "nodejs"):
        p = shutil.which(name)
        if p:
            return p
    for p in ("/opt/node22/bin/node", "/usr/local/bin/node"):
        if os.path.exists(p):
            return p
    return None


def run_node(ctx, body, files=("00_util.js", "10_tsf.js", "20_load.js", "30_table.js", "90_csv.js"), timeout=300):
    """Runs the page files in node with a DOM stub, then `body` (JavaScript that prints one JSON line through
    print(obj)); returns the parsed object."""
    node = _node()
    if not node:
        raise H.Skip("node is not installed (the JavaScript checks run the page files in node)")
    src = [NODE_STUB] + [_read(os.path.join(APP, "js", f)) for f in files]
    src.append("function print(o) { process.stdout.write(JSON.stringify(o) + '\\n'); }\n")
    src.append("(async function () {\n" + body + "\n})().catch(function (e) { "
               "print({error: String(e && e.stack || e)}); });\n")
    d = _work(ctx, "node", fresh=False)
    p = os.path.join(d, f"run_{os.getpid()}_{abs(hash(body)) % 10 ** 8}.js")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("\n".join(src))
    r = subprocess.run([node, p], capture_output=True, text=True, timeout=timeout)
    os.remove(p)
    if r.returncode != 0:
        raise RuntimeError(f"node exited {r.returncode}: {r.stderr[-2000:]}")
    lines = [x for x in r.stdout.splitlines() if x.strip()]
    if not lines:
        raise RuntimeError(f"node printed nothing: {r.stderr[-2000:]}")
    obj = json.loads(lines[-1])
    if isinstance(obj, dict) and "error" in obj and len(obj) == 1:
        raise RuntimeError("node: " + obj["error"][:2000])
    return obj


# ----------------------------------------------------------------------------- static checks
def _strings_and_comments(text):
    """The string literals and comments of a JavaScript source (and its other text for html / css / md)."""
    out = []
    for m in re.finditer(r"//[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`(?:\\.|[^`\\])*`", text,
                         re.S):
        out.append(m.group(0))
    return out


def no_words(ctx):
    from tahoemap import common
    pats = [re.compile(r"\b" + p + r"\b", re.I) for p in common.BANNED_WORDS]
    hits, n = [], 0
    for p in _owned_files():
        if p.endswith(os.path.join("tests", "test_explorer_app.py")):
            continue                      # this file names the words and names it looks for
        text = _read(p)
        rel = os.path.relpath(p, REPO).replace(os.sep, "/")
        parts = _strings_and_comments(text) if p.endswith(".js") else [text]
        for s in parts:
            n += 1
            # identifiers in backticks (Markdown) are names, not prose (contract 1.6)
            s2 = re.sub(r"`[^`\n]*`", " ", s) if p.endswith(".md") else s
            for pat in pats:
                m = pat.search(s2)
                if m:
                    hits.append(f"{rel}: {m.group(0)!r} in {s2[max(0, m.start() - 40):m.end() + 40]!r}")
            for ch in CHARS:
                if ch in s:
                    hits.append(f"{rel}: character U+{ord(ch):04X}")
    return (not hits, f"{len(hits)} FAIL, {n} texts scanned in {len(_owned_files())} files" +
            ("; " + "; ".join(hits[:20]) if hits else ""))


LEGACY_NAMES = ("FLAG_WORDS", "ARTIFACT_FLAGS", "CAVEAT_FLAGS", "has_artifact", "hasArt", "Q_ZERO", "1e-45",
                "REL_DOCS", "GRADE_SHORT", "pairDirection", "pooledr", "d/below", "d/val", "dg/", "#/group",
                "arrows", "direction_view", "flagWord", "tp53Text", "TP53_DOC", "tok-art", "clean[",
                "mechanism_classes", "nb_tier", "probe.js", "ids.dg", "review")


def no_legacy(ctx):
    hits = []
    for p in _owned_files():
        if p.endswith(".md") or p.endswith(".py"):
            continue
        text = _read(p)
        rel = os.path.relpath(p, REPO).replace(os.sep, "/")
        for name in LEGACY_NAMES:
            if name in text:
                hits.append(f"{rel}: {name}")
        if re.search(r"#/(direction|group|arrows)\b|TM\.pages\.(direction|group|arrows)\b", text):
            hits.append(f"{rel}: a direction / group / arrows route")
    return (not hits, f"{len(hits)} FAIL, {len(LEGACY_NAMES)} names over {len(_owned_files())} files" +
            ("; " + "; ".join(hits[:20]) if hits else ""))


def one_definition_js(ctx):
    """No JS file copies a registered parameter or a flag threshold as a literal and no JS file writes a fallback
    for a missing constant (contract 5.9; LOOKUPS-EXPLORER-154)."""
    from tahoemap import flags, schema
    names = set(schema.load().params) | {t for e in flags.registry().values() for t in e.thresholds}
    names |= {n.upper() for n in names}
    hits, n = [], 0
    for p in _js_files():
        text = _read(p)
        rel = os.path.relpath(p, REPO).replace(os.sep, "/")
        code = re.sub(r"//[^\n]*", "", text)
        for i, line in enumerate(code.splitlines(), 1):
            n += 1
            if re.search(r"constants\.\w+\s*\|\|", line) or re.search(r"\?\?\s*-?\d", line):
                hits.append(f"{rel}:{i} a fallback for a missing constant")
            for m in re.finditer(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*[:=]\s*-?\d+(\.\d+)?\b", line):
                if m.group(1) in names:
                    hits.append(f"{rel}:{i} {m.group(1)} holds a literal copy of a registered parameter")
    return (not hits, f"{len(hits)} FAIL, {n} lines of {len(_js_files())} JS files against {len(names)} parameter "
            "and threshold names" + ("; " + "; ".join(hits[:20]) if hits else ""))


def line_length(ctx):
    long_ = []
    files = [os.path.join(APP, "index.html"), os.path.join(APP, "app.css")] + _js_files() + \
        [os.path.join(REPO, "tests", "test_explorer_app.py"), os.path.join(REPO, "tahoemap", "schema_parts",
                                                                        "explorer_app.py")]
    for p in files:
        if not os.path.exists(p):
            continue
        for i, line in enumerate(_read(p).splitlines(), 1):
            if len(line) > 120:
                long_.append(f"{os.path.relpath(p, REPO)}:{i} ({len(line)})")
    return (not long_, f"{len(long_)} FAIL over {len(files)} files" + ("; " + "; ".join(long_[:10]) if long_ else ""))


def _page_names(text):
    return set(re.findall(r"TM\.pages\.([A-Za-z_]+)\s*=", text))


def routes_static(ctx):
    from tahoemap import links
    allj = "\n".join(_read(p) for p in _js_files())
    pages = _page_names(allj)
    want = {"home", "gene", "drug", "dd", "line", "module", "pair", "browse", "search", "files", "plate", "set",
            "unit", "about", "doc", "downloads"}
    probs = [f"no page {w}" for w in sorted(want - pages)]
    probs += [f"page {p} (deleted feature)" for p in sorted(pages & {"group", "arrows", "direction"})]
    m = re.search(r"var TABS = \[(.*?)\];", _read(os.path.join(APP, "js", "80_gene.js")), re.S)
    tabs = re.findall(r"\['([a-z]+)'", m.group(1)) if m else []
    probs += [f"gene tab {t} of links.GENE_TABS missing" for t in links.GENE_TABS if t not in tabs]
    extra = [t for t in tabs if t not in links.GENE_TABS]
    return (not probs, f"{len(probs)} FAIL; {len(pages)} pages, gene tabs {tabs} (beyond links.GENE_TABS: {extra})" +
            ("; " + "; ".join(probs) if probs else ""))


def paths_js(ctx):
    from tahoemap import links
    from tahoemap.schema_parts.explorer_data import EXPLORER_PATHS as P
    keys = {}
    for kind, (pattern, _kd, _fam) in P["kinds"].items():
        if "{name}" in pattern:
            keys[kind] = ["core", "relations.fdr_curve", "a.b_c"]
        elif "{" not in pattern:
            keys[kind] = [0]
        else:
            keys[kind] = [-1, 0, 1, 15, 16, 99, 100, 101, 999, 1000, 1599, 1600, 4095, 4096, 62712, 99999]
    want = {k: [links.data_path(k, x) for x in v] for k, v in keys.items()}
    got = run_node(ctx, "TM.load.rec.paths = " + json.dumps(P) + ";\nvar keys = " + json.dumps(keys) +
                   ";\nvar out = {}; Object.keys(keys).forEach(function (k) { out[k] = keys[k].map(function (x) " +
                   "{ return TM.path(k, x); }); });\nprint(out);")
    bad = [f"{k} {keys[k][i]}: JS {got[k][i]!r}, links {w!r}" for k, ws in want.items() for i, w in enumerate(ws)
           if got.get(k, [None] * len(ws))[i] != w]
    n = sum(len(v) for v in keys.values())
    rec = ""
    try:
        from tahoemap import tsf_reader
        out = _fixture(ctx)
        rp = tsf_reader.paths_record(os.path.join(out, "explorer"))
        rec = "; d/paths.js equals EXPLORER_PATHS" if json.loads(json.dumps(rp)) == json.loads(json.dumps(P)) else \
            "; d/paths.js differs from EXPLORER_PATHS"
        if "differs" in rec:
            bad.append("d/paths.js of the fixture differs from EXPLORER_PATHS")
    except H.Skip:
        rec = "; no fixture to compare d/paths.js"
    return (not bad, f"{len(bad)} FAIL, {n - len(bad)} PASS of {n} paths over {len(keys)} kinds{rec}" +
            ("; " + "; ".join(bad[:10]) if bad else ""))


def tsf_js(ctx):
    """The JS decoder against tsf_reader for one file of every kind present (arrays bit for bit; table columns
    value for value)."""
    from tahoemap import tsf_reader as T
    out = _fixture(ctx)
    root = os.path.join(out, "explorer")
    files = []
    for vol in sorted(os.listdir(root)):
        vd = os.path.join(root, vol)
        if not os.path.isdir(vd):
            continue
        seen = set()
        for dp, _ds, fs in sorted(os.walk(vd)):
            for f in sorted(fs):
                if not f.endswith(".js") or f in ("app.js",):
                    continue
                rel = os.path.relpath(os.path.join(dp, f), vd).replace(os.sep, "/")
                kind = rel.split("/")[0] + ("/" + rel.split("/")[1] if rel.startswith(("xr/", "d/")) else "")
                if kind in seen or rel.startswith(("map/", "d/paths", "d/volumes", "d/hosts")):
                    continue
                seen.add(kind)
                files.append(os.path.join(dp, f))
    body = ["var fs = require('fs'); var res = {}; var files = " + json.dumps(files) + ";",
            "for (var i = 0; i < files.length; i++) {",
            "  var t = fs.readFileSync(files[i], 'ascii');",
            "  var m = /TAHOE_SHARD\\(\"([^\"]+)\",\"([^\"]*)\"\\)/.exec(t);",
            "  var sh = await TM.tsf.decode(m[2]); var o = {a: {}, t: {}};",
            "  Object.keys(sh.a).forEach(function (k) { var a = sh.a[k]; var v = a.raw || a.v; var h = 0;",
            "    var u = new Uint8Array(v.buffer, v.byteOffset, v.byteLength);",
            "    for (var j = 0; j < u.length; j++) h = (h * 31 + u[j]) >>> 0; o.a[k] = [a.t, a.shape, h]; });",
            "  Object.keys(sh.t).forEach(function (k) { var tb = sh.t[k]; o.t[k] = {}; tb.cols.forEach(function (c) {",
            "    var vals = []; for (var r = 0; r < tb.n; r++) { var x = c.get(r);",
            "      vals.push(typeof x === 'number' && isNaN(x) ? 'nan' : x); } o.t[k][c.name] = vals; }); });",
            "  res[files[i]] = o; }",
            "print(res);"]
    got = run_node(ctx, "\n".join(body))
    bad, n = [], 0
    hmap = {"<f4": "f32", "<f2": "f16", "<f8": "f64", "|i1": "i8", "|u1": "u8", "<i2": "i16", "<u2": "u16",
            "<i4": "i32", "<u4": "u32", "<i8": "i64", "<u8": "u64", "|b1": "u8"}
    for f in files:
        head, arrays, tables = T.read_shard(f)
        g = got[f]
        for k, a in arrays.items():
            n += 1
            a2 = np.ascontiguousarray(a.astype(a.dtype.newbyteorder("<")) if a.dtype != bool else a.astype(np.uint8))
            if a2.dtype.str in ("<i8", "<u8"):
                a2 = a2.astype("<f8")
            h = 0
            for byte in a2.tobytes():
                h = (h * 31 + byte) & 0xFFFFFFFF
            jt, jshape, jh = g["a"].get(k, [None, None, None])
            if jt is None or list(jshape) != list(a.shape) or jh != h:
                bad.append(f"{os.path.relpath(f, root)} array {k}: JS {jt} {jshape} {jh}, Python {a.dtype} "
                           f"{list(a.shape)} {h}")
        for k, tb in tables.items():
            for c, vals in tb.items():
                n += 1
                jv = g["t"].get(k, {}).get(c)
                pv = [x.item() if hasattr(x, "item") else x for x in (list(vals) if not isinstance(vals, list)
                                                                       else vals)]
                pv = ["nan" if isinstance(x, float) and math.isnan(x) else x for x in pv]
                if jv is None or len(jv) != len(pv) or any(not _same(a, b) for a, b in zip(jv, pv)):
                    bad.append(f"{os.path.relpath(f, root)} table {k} column {c}")
    return (not bad, f"{len(bad)} FAIL, {n - len(bad)} PASS of {n} arrays and columns in {len(files)} files (one "
            "per kind)" + ("; " + "; ".join(bad[:8]) if bad else ""))


def _same(a, b):
    if a is None or b is None:
        return a is None and b is None or (a == "nan" or b == "nan") and (a in (None, "nan") and b in (None, "nan"))
    if isinstance(b, (bool, np.bool_)) or isinstance(a, bool):
        return bool(a) == bool(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b or (abs(a - b) <= 1e-12 * max(abs(a), abs(b)))
    if isinstance(a, list) or isinstance(b, (list, tuple, np.ndarray)):
        return json.dumps(a) == json.dumps([x.item() if hasattr(x, "item") else x for x in b])
    return a == b


def flag_texts(ctx):
    """TM.flagRender (the pages' flags.render) against flags.render for every registry entry: thresholds as the
    registry floats, record fields with their dtypes (ints and floats), a value per format spec."""
    from tahoemap import flags
    reg = flags.registry()
    cases, want = [], []
    rng = np.random.default_rng(7)
    for i, e in sorted(reg.items()):
        for k in range(3):
            vals, ints = {}, {}
            for f, spec in (e.fields or {}).items():
                dt = str(spec.get("dtype", "float64"))
                if dt.startswith(("int", "uint")):
                    vals[f] = int(rng.integers(-50, 5000)) if not dt.startswith("uint") else int(rng.integers(0, 5000))
                    ints[f] = True
                elif dt == "bool":
                    vals[f] = bool(k % 2)
                    ints[f] = False
                else:
                    vals[f] = [0.0, 3.0, -0.125, 1e-05, 123456.789, 2.5][(k * 2 + len(f)) % 6] * (1 + rng.random())
                    vals[f] = float(np.float64(vals[f]))
                    ints[f] = False
            try:
                w = flags.render(i, vals)
            except (KeyError, TypeError) as ex:
                w = f"error {type(ex).__name__}"
            th = {n: flags.threshold(i, n) for n in e.thresholds}
            cases.append([i, vals, ints, {"template": e.template, "thresholds": th}])
            want.append(w)
    got = run_node(ctx, "var cases = " + json.dumps(cases) + ";\nvar out = cases.map(function (c) {\n"
                   "  TM.data = {flags: {}}; TM.data.flags[c[0]] = c[3];\n"
                   "  return TM.flagRender(c[0], c[1], c[2]); });\nprint(out);")
    bad = [f"{c[0]} {c[1]}: JS {g!r}, flags.render {w!r}" for c, g, w in zip(cases, got, want)
           if not w.startswith("error") and g != w]
    return (not bad, f"{len(bad)} FAIL, {len(cases) - len(bad)} PASS of {len(cases)} renders over {len(reg)} registry "
            "entries" + ("; " + "; ".join(bad[:6]) if bad else ""))


def q_text(ctx):
    from tahoemap import common
    xs = [-0.0001, -0.5, -1.0, -1.30103, -2.999999, -3.0, -45.0, -45.65, -123.4, -300.0001, -1000.5, 0.0, float("nan")]
    got = run_node(ctx, "var xs = " + json.dumps([x if x == x else None for x in xs]) + ";\nprint(xs.map(function (x) "
                   "{ return TM.fmt.qlog(x === null ? NaN : x, 0); }));")
    want = [common.fmt_q(log10_q=x) for x in xs]
    bad = [f"{x}: JS {g!r}, fmt_q {w!r}" for x, g, w in zip(xs, got, want) if g != w]
    return (not bad, f"{len(bad)} FAIL, {len(xs) - len(bad)} PASS of {len(xs)} log10 q values" +
            ("; " + "; ".join(bad) if bad else ""))


def csv_names(ctx):
    names = [["gdd", "col12"], ["a" * 30, "b" * 30, "c" * 30], ["x" * 100], ["xref.crossref.gene_pairs", "col5"]]
    got = run_node(ctx, "TM.data = {run: 'r123'}; var names = " + json.dumps(names) + ";\nprint(names.map(function "
                   "(n) { return TM.csv.fname(n); }));")
    bad = []
    for parts, g in zip(names, got):
        base = "_".join(re.sub(r"_+", "_", re.sub(r"[^A-Za-z0-9._-]+", "_", p)).strip("_") for p in parts) + "_r123"
        w = (base[:72] + "-" + hashlib.sha256(base.encode()).hexdigest()[:8] if len(base) > 72 else base) + ".csv"
        if g != w:
            bad.append(f"{parts}: JS {g!r}, expected {w!r}")
    return (not bad, f"{len(bad)} FAIL, {len(names) - len(bad)} PASS of {len(names)} names" +
            ("; " + "; ".join(bad) if bad else ""))


R_MIN_N = 5          # the minimum n of every Pearson r of the pages (70-surfaces 5(d); docs/explorer.md section 5)
# R9 twins: the uncorrected twin of a stored name is the name with one of these suffixes (70-surfaces R9)
TWIN_SUFFIXES = ("_W0", "_unscaled", "_uncorrected", "_unclipped", "_with_broad")


def top_k(ctx):
    """R4 (review EA-R5): TM.topK cuts an ordered list at k, counts the rows beyond k tied with row k and gives
    competition ranks ('2='); R7 (review EA-R7): TM.pearson and TM.rFromSums give numpy's r at n >= R_MIN_N and NaN
    below, with one constant; no page computes an r outside them."""
    cases = [([9, 7, 7, 7, 7, 3], 2), ([9, 8, 7], 10), ([5, 5, 5], 1), ([4, 3, 2, 1], 2), ([], 10)]
    got = run_node(ctx, "var cs = " + json.dumps(cases) + ";\nvar out = cs.map(function (c) { var v = c[0]; "
                   "var t = TM.topK(v.map(function (x, i) { return i; }), c[1], function (i) { return v[i]; }); "
                   "return [t.k, t.n, t.tied, t.rank, TM.topKText(t, 'X')]; });\n"
                   "var xs = [[1, 2, 3, 4, 5, 6], [2, 1, 4, 3, 6, 9]], ys = [[1, 2, 3, 4], [2, 1, 4, 3]];\n"
                   "print({top: out, min: TM.R_MIN_N, r6: TM.pearson(xs[0], xs[1]), r4: TM.pearson(ys[0], ys[1])});")
    bad = []
    want = [(2, 6, 3, ["1", "2="], "2 of 6 (all: X) (+3 tied with row 2)"), (3, 3, 0, ["1", "2", "3"], "all 3"),
            (1, 3, 2, ["1="], "1 of 3 (all: X) (+2 tied with row 1)"), (2, 4, 0, ["1", "2"], "2 of 4 (all: X)"),
            (0, 0, 0, [], "all 0")]
    for c, g, w in zip(cases, got["top"], want):
        if tuple(g[:3]) != w[:3] or g[3] != w[3] or g[4] != w[4]:
            bad.append(f"{c}: {g} != {list(w)}")
    if got["min"] != R_MIN_N:
        bad.append(f"TM.R_MIN_N {got['min']} != {R_MIN_N}")
    r6 = float(np.corrcoef([1, 2, 3, 4, 5, 6], [2, 1, 4, 3, 6, 9])[0, 1])
    if got["r6"][0] != 6 or abs(got["r6"][1] - r6) > 1e-12:
        bad.append(f"r at n 6: {got['r6']} != {r6}")
    if got["r4"][0] != 4 or got["r4"][1] is not None:
        bad.append(f"r at n 4 < R_MIN_N is not NaN: {got['r4']}")
    hits = []
    for f in _js_files():
        if os.path.basename(f) == "00_util.js":
            continue
        for i, line in enumerate(_read(f).splitlines(), 1):
            if re.search(r"Math\.sqrt\(\s*va\s*\*\s*vb\s*\)|\bn\s*>=\s*\d+\s*&&\s*va", line):
                hits.append(f"{os.path.basename(f)}:{i}")
    if hits:
        bad.append("an r computed outside TM.pearson / TM.rFromSums: " + ", ".join(hits))
    doc = _read(os.path.join(REPO, "docs", "explorer.md"))
    if f"n >= {R_MIN_N}" not in doc or re.search(r"n >= (?!%d)\d" % R_MIN_N, doc):
        bad.append(f"docs/explorer.md does not state the one minimum n >= {R_MIN_N} alone")
    return (not bad, f"{len(bad)} FAIL; {len(cases)} top-k cases (tie note, ranks), r at n 6 and 4 against numpy, "
            f"R_MIN_N {got['min']}" + ("; " + "; ".join(bad) if bad else ""))


# ----------------------------------------------------------------------------- browser helpers
class Session:
    """One browser page on the fixture site; go(hash) waits on the page's readiness flag (no fixed sleep)."""

    def __init__(self, browser, index, width=1300):
        import pathlib
        self.b = browser
        self.uri = pathlib.Path(index).resolve().as_uri()
        self.ctx = browser.new_context(viewport={"width": width, "height": 1000}, accept_downloads=True)
        self.page = self.ctx.new_page()
        self.console = []
        self.page.on("pageerror", lambda e: self.console.append(f"pageerror: {e}"))
        self.page.goto(self.uri + "#/")
        self.wait()

    def wait(self, timeout=120000):
        self.page.wait_for_function(READY_JS, timeout=timeout)
        return self.page.evaluate("document.documentElement.getAttribute('data-ready')")

    def go(self, h, timeout=120000):
        self.page.evaluate("h => { location.hash = h; }", h)
        return self.wait(timeout)

    def errors(self):
        return self.page.evaluate("TM.errors.slice()")

    def boxes(self):
        return self.page.evaluate("Array.from(document.querySelectorAll('.errbox')).map(function (e) { "
                                  "return e.innerText; })")

    def text(self, sel="#main"):
        return self.page.inner_text(sel)

    def close(self):
        self.ctx.close()


def _keys(out):
    k = os.path.join(out, "atlas", "effects", "keys")
    return {n: pd.read_parquet(os.path.join(k, n + ".parquet")) for n in ("genes", "dds", "drugs", "lines",
                                                                          "plates", "wells")}


def picks(out):
    """Entities picked by data (TESTS-178): the token with the largest reads_total, its first stored partner, the
    non-vehicle drug-dose with the largest reads_total and its drug, the line with the most cells, the plate with the
    most reads, the first module, set 0, unit 0, the zero-read token with a symbol."""
    if "picks" in _CACHE:
        return _CACHE["picks"]
    K = _keys(out)
    g = K["genes"].sort_values(["reads_total", "col"], ascending=[False, True])
    col = int(g["col"].iloc[0])
    dd = K["dds"][~K["dds"]["is_vehicle"].astype(bool)].sort_values(["reads_total", "dd"], ascending=[False, True])
    d0 = int(dd["dd"].iloc[0])
    rel = pd.read_parquet(os.path.join(out, "relations", "gene_relations.parquet"), columns=["col_a", "col_b", "rank"])
    rr = rel[rel["col_a"] == col].sort_values("rank")
    zero = K["genes"][(K["genes"]["reads_total"] == 0) & (K["genes"]["symbol"].astype(str) != "")].sort_values("col")
    with open(os.path.join(out, "graph", "info.json"), encoding="utf-8") as fh:
        ginfo = json.load(fh)
    mods = ginfo.get("modules") or []
    m0 = int(mods[0]) if mods and not isinstance(mods[0], dict) else 1
    p = {"col": col, "partner": int(rr["col_b"].iloc[0]) if len(rr) else (col + 1) % len(g), "dd": d0,
         "drug": int(K["dds"].set_index("dd").loc[d0, "drug_rank"]),
         "line": int(K["lines"].sort_values(["n_cells", "line"], ascending=[False, True])["line"].iloc[0]),
         "plate": int(K["plates"].sort_values(["reads_total", "plate"], ascending=[False, True])["plate"].iloc[0]),
         "module": m0, "set": 0, "unit": 0,
         "zero": (int(zero["col"].iloc[0]), str(zero["symbol"].iloc[0])) if len(zero) else None}
    _CACHE["picks"] = p
    return p


def routes(p):
    from tahoemap import links
    r = ["#/"] + [f"#/gene/col:{p['col']}/{t}" for t in links.GENE_TABS + ("wells",)]
    r += [f"#/gene/col:{p['col']}/line/line:{p['line']}", f"#/gene/col:{p['col']}/dd/{p['dd']}",
          f"#/gene/col:{p['col']}/drug/drug:{p['drug']}"]
    r += [f"#/dd/{p['dd']}/{t}" for t in ("overview", "genes", "lines", "similar", "pairs", "wells", "comparisons",
                                           "perline", "xref", "downloads")]
    r += [f"#/drug/drug:{p['drug']}/{t}" for t in ("overview", "genes", "similar", "xref", "downloads")]
    r += [f"#/line/line:{p['line']}/{t}" for t in ("overview", "drugs", "baseline", "similar", "comparisons", "xref",
                                                    "downloads")]
    r += [f"#/module/module:{p['module']}", f"#/plate/plate:{p['plate']}", f"#/set/{p['set']}", f"#/unit/{p['unit']}",
          f"#/pair/col:{p['col']}/col:{p['partner']}"]
    r += [f"#/browse/{k}" for k in ("genes", "drugs", "drugdoses", "lines", "modules", "plates", "sets")]
    r += ["#/files", "#/about", "#/about/counts", "#/about/flags", "#/about/validation", "#/doc/explorer.md",
          "#/downloads", f"#/search/col:{p['col']}"]
    return r


# ----------------------------------------------------------------------------- browser checks
def browser_links(ctx, s):
    out, idx, n = _site(ctx)
    home = s.page.evaluate("Array.from(document.querySelectorAll('#main a[href^=\"#/\"]')).map(function (a) { "
                           "return a.getAttribute('href'); })")
    bad = []
    for h in sorted(set(home)):
        st = s.go(h)
        if st in ("unknown",) or st.endswith(":error") or s.errors():
            bad.append(f"{h} -> {st}")
    s.go("#/")
    return (not bad, f"{len(bad)} FAIL, {len(set(home)) - len(bad)} PASS of {len(set(home))} home links; site data "
            f"volumes: {n['linked']} files hard-linked, {n['copied']} copied" + ("; " + "; ".join(bad) if bad else ""))


def browser_routes(ctx, s):
    out = _fixture(ctx)
    rs = routes(picks(out))
    bad, ok = [], 0
    for h in rs:
        st = s.go(h)
        e, b = s.errors(), s.boxes()
        if st.endswith(":error") or st == "unknown" or e or b:
            bad.append(f"{h}: ready {st}, {len(e)} errors, {len(b)} error boxes {(e + b)[:1]}")
        else:
            ok += 1
    # back and forward follow the history; unknown names say so
    s.go(rs[1])
    s.go(rs[2])
    s.page.go_back()
    s.wait()
    if s.page.evaluate("location.hash") != rs[1]:
        bad.append("back did not return to " + rs[1])
    s.page.go_forward()
    s.wait()
    if s.page.evaluate("location.hash") != rs[2]:
        bad.append("forward did not return to " + rs[2])
    if s.go("#/gene/zz_no_such_label_zz") != "gene:candidates" or "No token" not in s.text():
        bad.append("an unknown label does not say so")
    if s.go("#/no_such_page") != "unknown":
        bad.append("an unknown page kind does not say so")
    tabs = s.page.evaluate("TM.gene.TABS.map(function (t) { return t[0]; })")
    pages = s.page.evaluate("Object.keys(TM.pages)")
    gone = [x for x in pages if x in ("group", "arrows", "direction")]
    if gone:
        bad.append(f"deleted pages present: {gone}")
    return (not bad, f"{len(bad)} FAIL, {ok} PASS of {len(rs)} routes; back, forward, unknown names; gene tabs "
            f"{tabs}; pages {sorted(pages)}" + ("; " + "; ".join(bad[:10]) if bad else ""))


def browser_search(ctx, s):
    out = _fixture(ctx)
    p = picks(out)
    bad = []
    if p["zero"] is None:
        return ("skip", "the fixture has no zero-read token with a symbol")
    zc, zs = p["zero"]
    s.go("#/search/" + zs)
    hits = s.page.evaluate("Array.from(document.querySelectorAll('section[data-kind=\"gene\"] a')).map(function (a) "
                           "{ return a.getAttribute('href'); })")
    if f"#/gene/col:{zc}" not in hits:
        bad.append(f"search {zs!r} does not list col:{zc} (hits {hits[:5]})")
    st = s.go(f"#/gene/col:{zc}")
    flags_ = s.page.evaluate("(document.querySelector('.ghead [data-flags]') || {dataset: {}}).dataset.flags || ''")
    if "no_reads_in_source" not in flags_.split(";"):
        bad.append(f"col:{zc} does not show no_reads_in_source (flags {flags_!r}, ready {st})")
    # the top search box: Enter on an exact key form opens the page
    s.go("#/")
    box = s.page.locator(".top-search input.sq")
    box.fill(f"col:{p['col']}")
    box.press("Enter")
    s.wait()
    if s.page.evaluate("location.hash") != f"#/gene/col:{p['col']}":
        bad.append("Enter on a key form does not open the token page")
    # cross-reference terms only when ticked, under "Cross-reference:"
    from tahoemap import tsf_reader as T
    _h, _a, t = T.read_shard(os.path.join(out, "explorer", "data_1", "xr", "search.js"))
    term = str(t["terms"]["term"][0])[:6] if len(t["terms"]["term"]) else "zzz"
    s.go("#/search/" + term)
    if s.page.query_selector("section.tm-xref"):
        bad.append("cross-reference terms shown without the tick")
    s.go("#/search/" + term + "?xref=1")
    x = s.page.query_selector("section.tm-xref")
    if not x or "Cross-reference:" not in x.inner_text():
        bad.append("ticked cross-reference search shows no Cross-reference: section")
    return (not bad, f"{len(bad)} FAIL; zero-read token col:{zc} found and flagged; key form; cross-reference "
            f"search of {term!r}" + ("; " + "; ".join(bad) if bad else ""))


def _table_n(s, key):
    return s.page.evaluate("k => { var t = document.querySelector('.tbl[data-table=\"' + k + '\"]'); "
                           "return t ? +t.dataset.n : -1; }", key)


def browser_line(ctx, s):
    out = _fixture(ctx)
    p = picks(out)
    l = p["line"]
    rec = pd.read_parquet(os.path.join(out, "xref", "genotype", "records.parquet"), columns=["line"])
    want = int((rec["line"] == l).sum())
    bad = []
    s.go(f"#/line/line:{l}/xref")
    got = _table_n(s, "xl_xref_genotype_records")
    if got != want:
        bad.append(f"records rows of line {l}: page {got}, xref/genotype/records {want}")
    txt = s.text()
    if any(ch in txt for ch in CHARS):
        bad.append("an arrow or alert character on the line page")
    s.go(f"#/line/line:{l}/drugs")
    nd = _table_n(s, "ldlr")
    D = len(_keys(out)["dds"])
    if nd != D:
        bad.append(f"drug-doses of the line: page {nd}, D = {D}")
    if "All " + f"{D:,}" + " rows" not in s.text():
        bad.append("the drug-dose list does not state that it holds all rows")
    return (not bad, f"{len(bad)} FAIL; line {l}: {want} genotype records as stored, {nd} of {D} drug-doses" +
            ("; " + "; ".join(bad) if bad else ""))


def _suite_lists(out):
    """True when the run used --with-suite-lists: the xref stage info (the parts' records hold the key)."""
    def find(o):
        if isinstance(o, dict):
            return any((k == "with_suite_lists" and v is True) or find(v) for k, v in o.items())
        if isinstance(o, list):
            return any(find(v) for v in o)
        return False
    p = os.path.join(out, "xref", "info.json")
    if not os.path.isfile(p):
        return False
    with open(p, encoding="utf-8") as fh:
        return find(json.load(fh))


def browser_xref(ctx, s):
    out = _fixture(ctx)
    p = picks(out)
    bad = []
    suite = _suite_lists(out)
    s.go(f"#/drug/drug:{p['drug']}/xref")
    txt = s.text()
    if not s.page.query_selector(".tm-xref"):
        bad.append("the drug cross-reference tab has no tm-xref block")
    if not suite and ("suite_list:" in txt or s.page.query_selector(".tm-suite")):
        bad.append("suite-list blocks without --with-suite-lists")
    if "reference.drugs" not in txt:
        bad.append("the drug annotations (reference/drugs) are not in the cross-reference tab")
    s.go(f"#/gene/col:{p['col']}/drugs")
    heads = s.page.evaluate("Array.from(document.querySelectorAll('.tbl[data-table=\"gdd\"] th')).map(function (t) "
                            "{ return t.dataset.col; }).filter(function (x) { return x; })")
    from tahoemap import schema
    sp = schema.spec("tables/gene_dd.parquet")
    xr = [c.name for c in sp.columns if c.role == "xref"]
    if set(heads) & set(xr):
        bad.append(f"xref columns in the gene x drug-dose table: {sorted(set(heads) & set(xr))}")
    s.go(f"#/dd/{p['dd']}/lines")
    vals = s.page.evaluate("Array.from(document.querySelectorAll('.tbl[data-table=\"dlr\"] tbody tr')).slice(0, 10)"
                           ".map(function (tr) { var i = Array.from(tr.parentNode.parentNode.querySelectorAll('th'))"
                           ".findIndex(function (t) { return t.dataset.col === 'sel_z'; }); "
                           "return tr.children[i].textContent; })")
    nums = [float(v) for v in vals if v not in ("",)]
    if nums != sorted(nums, reverse=True):
        bad.append(f"lines of the drug-dose not by sel_z descending: {nums}")
    return (not bad, f"{len(bad)} FAIL; with_suite_lists {suite}; drug annotations in the Cross-reference tab; "
            f"{len(heads)} gene x drug-dose columns, none of role xref; lines by sel_z" +
            ("; " + "; ".join(bad) if bad else ""))


def browser_similar(ctx, s):
    out = _fixture(ctx)
    p = picks(out)
    from tahoemap import common
    sim = common.read_rows(out, "embed/drug_similarity.parquet", keys=[p["dd"]])
    sim = sim[sim["dd"] == p["dd"]].sort_values(["rank", "other_dd"])
    s.go(f"#/dd/{p['dd']}/similar")
    n = _table_n(s, "sim")
    first = s.page.evaluate("Array.from(document.querySelectorAll('.tbl[data-table=\"sim\"] tbody tr')).slice(0, 5)"
                            ".map(function (tr) { var hs = Array.from(tr.parentNode.parentNode.querySelectorAll('th'))"
                            ".map(function (t) { return t.dataset.col; }); var o = {}; hs.forEach(function (h, i) { "
                            "if (h) o[h] = tr.children[i].textContent; }); return o; })")
    bad = []
    if n != len(sim):
        bad.append(f"rows: page {n}, embed/drug_similarity {len(sim)}")
    for r, o in zip(sim.head(5).itertuples(), first):
        x = np.float32(float(o.get("cos_pooled") or "nan"))
        if f"(dd:{int(r.other_dd)})" not in o.get("other_dd", "") or not (x == np.float32(r.cos_pooled) or (
                np.isnan(x) and np.isnan(r.cos_pooled))):
            bad.append(f"rank {r.rank}: page {o.get('other_dd')} {o.get('cos_pooled')}, stored {r.other_dd} "
                       f"{r.cos_pooled}")
    txt = s.text().lower()
    for w in ("most like", "alert", "tier"):
        if w in txt:
            bad.append(f"text {w!r}")
    return (not bad, f"{len(bad)} FAIL; {n} similarity rows of dd {p['dd']} in stored rank order, cos values equal" +
            ("; " + "; ".join(bad) if bad else ""))


def browser_wells(ctx, s):
    out = _fixture(ctx)
    p = picks(out)
    col = p["col"]
    w = pd.read_parquet(os.path.join(out, "tables", "wells.parquet"), columns=["w", "is_vehicle", "slot"])
    N = len(w)
    s.go(f"#/gene/col:{col}/wells")
    n = _table_n(s, "wells")
    cells = s.page.evaluate("document.querySelectorAll('.plategrid td[data-w]').length")
    veh = s.page.evaluate("document.querySelectorAll('.plategrid td.tm-vehicle').length")
    opt = s.page.query_selector(".tm-option")
    bad = []
    if n != N:
        bad.append(f"wells table rows {n}, N = {N}")
    slot_ok = int(((w["slot"] >= 0) & (w["slot"] < 96)).sum())
    if cells != slot_ok:
        bad.append(f"grid cells {cells}, wells with a slot {slot_ok}")
    if veh != int(w[(w["slot"] >= 0) & (w["slot"] < 96)]["is_vehicle"].sum()):
        bad.append(f"vehicle marks {veh}, vehicle wells {int(w['is_vehicle'].sum())}")
    if not opt or not opt.inner_text().startswith("Vehicle: "):
        bad.append("no tm-option vehicle line")
    W1 = np.load(os.path.join(out, "atlas", "effects", "W1.npy"), mmap_mode="r")
    want = np.array(W1[:, col], dtype=np.float32) if W1.shape[0] == N else np.array(W1[col], dtype=np.float32)
    got = s.page.evaluate("Array.from(document.querySelectorAll('.tbl[data-table=\"wells\"] tbody tr')).slice(0, 20)"
                          ".map(function (tr) { var hs = Array.from(tr.parentNode.parentNode.querySelectorAll('th'))"
                          ".map(function (t) { return t.dataset.col; }); return [tr.dataset.i, tr.children["
                          "hs.indexOf('w1')].textContent]; })")
    for i, v in got:
        x = np.float32(float(v)) if v != "" else np.float32("nan")
        if not (x == want[int(i)] or (np.isnan(x) and np.isnan(want[int(i)]))):
            bad.append(f"w {i}: page {v}, W1 {want[int(i)]}")
    return (not bad, f"{len(bad)} FAIL; {n} of {N} wells listed, {cells} in the plate grids, {veh} vehicle marks, "
            f"w1 of 20 wells equal to atlas/effects/W1" + ("; " + "; ".join(bad[:6]) if bad else ""))


def browser_units(ctx, s):
    out = _fixture(ctx)
    col = picks(out)["col"]
    d = os.path.join(out, "xref", "genotype", "response")
    if not os.path.isdir(d):
        return ("skip", "xref/genotype/response is not in the fixture")
    T = np.load(os.path.join(d, "T.npy"), mmap_mode="r")
    lq = np.load(os.path.join(d, "log10_q.npy"), mmap_mode="r")
    tcol = np.array(T[:, col])
    qcol = np.array(lq[:, col])
    s.go(f"#/gene/col:{col}/xref")
    n = _table_n(s, "units")
    order = np.lexsort((np.arange(len(qcol)), np.where(np.isnan(qcol), np.inf, qcol)))
    first = s.page.evaluate("Array.from(document.querySelectorAll('.tbl[data-table=\"units\"] tbody tr')).slice(0, 5)"
                            ".map(function (tr) { var hs = Array.from(tr.parentNode.parentNode.querySelectorAll('th'))"
                            ".map(function (t) { return t.dataset.col; }); return [tr.dataset.i, tr.children["
                            "hs.indexOf('T')].textContent]; })")
    bad = []
    if n != T.shape[0]:
        bad.append(f"unit rows {n}, units {T.shape[0]}")
    for (i, v), u in zip(first, order[:5]):
        if int(i) != int(u):
            bad.append(f"order: page unit {i}, by log10_q then geno_unit {u}")
        x = np.float32(float(v)) if v else np.float32("nan")
        if not (x == np.float32(tcol[int(i)]) or (np.isnan(x) and np.isnan(tcol[int(i)]))):
            bad.append(f"unit {i}: T page {v}, stored {tcol[int(i)]}")
    return (not bad, f"{len(bad)} FAIL; {n} genotype units of col:{col} from xref/genotype/response, first 5 in the "
            "declared order with the stored T" + ("; " + "; ".join(bad[:6]) if bad else ""))


def _download(s, button_selector):
    with s.page.expect_download() as dl:
        s.page.click(button_selector)
    p = dl.value.path()
    with open(p, encoding="utf-8-sig") as fh:
        return dl.value.suggested_filename, pd.read_csv(fh, keep_default_na=False, dtype=str)


def browser_values(ctx, s):
    """The token's drug-dose table (tables/gene_dd rows of the token): the CSV of all rows holds the stored values
    bit for bit (float32 text reads back to the stored float32), the stored call column included."""
    out = _fixture(ctx)
    col = picks(out)["col"]
    from tahoemap import common
    gd = common.read_rows(out, "tables/gene_dd.parquet", keys=[col])
    gd = gd[gd["col"] == col].sort_values("dd").reset_index(drop=True)
    s.go(f"#/gene/col:{col}/drugs")
    name, df = _download(s, ".tbl[data-table=\"gdd\"] [data-csv=\"all\"]")
    df = df.astype({"dd": int}).sort_values("dd").reset_index(drop=True)
    bad, n = [], 0
    for c in ("lfc", "lfc_W0", "z", "z_unscaled", "log10_q_up", "log10_q_down", "lfc_vs_dmso", "call",
              "call_unscaled", "n_lines_up"):
        if c not in df.columns:
            bad.append(f"column {c} missing from the CSV")
            continue
        for a, b in zip(df[c], gd[c]):
            n += 1
            if isinstance(b, (float, np.floating)):
                x = np.float32(float(a)) if a != "" else np.float32("nan")
                if not (x == np.float32(b) or (np.isnan(x) and np.isnan(b))):
                    bad.append(f"{c}: {a} vs {b}")
            elif str(a) != str(int(b)):
                bad.append(f"{c}: {a} vs {b}")
    if len(df) != len(gd):
        bad.append(f"rows: CSV {len(df)}, tables/gene_dd {len(gd)}")
    return (not bad, f"{len(bad)} FAIL, {n - len(bad)} PASS of {n} values of {len(gd)} rows ({name}); the stored "
            "call column shown as stored" + ("; " + "; ".join(bad[:6]) if bad else ""))


def browser_filters(ctx, s):
    out = _fixture(ctx)
    col = picks(out)["col"]
    s.go(f"#/gene/col:{col}/drugs")
    s.page.fill(".tbl[data-table=\"gdd\"] input.tq", "zz_no_row_has_this")
    s.page.wait_for_function("() => !document.querySelector('.tbl[data-table=\"gdd\"] .banner-filter').hidden")
    t = s.page.inner_text(".tbl[data-table=\"gdd\"] .banner-filter")
    ok = "hidden by" in t and re.search(r"Showing 0 of [\d,]+ rows", t) is not None
    return (ok, f"banner: {t.strip()[:160]}")


def browser_corr(ctx, s):
    out = _fixture(ctx)
    p = picks(out)
    a, b = p["col"], p["partner"]
    from tahoemap import common
    gd = common.read_rows(out, "tables/gene_dd.parquet", keys=[a, b], columns=["col", "dd", "lfc"])
    D = len(_keys(out)["dds"])
    va = np.full(D, np.nan)
    vb = np.full(D, np.nan)
    va[gd[gd.col == a].dd.to_numpy()] = gd[gd.col == a].lfc.to_numpy(np.float64)
    vb[gd[gd.col == b].dd.to_numpy()] = gd[gd.col == b].lfc.to_numpy(np.float64)
    m = ~np.isnan(va) & ~np.isnan(vb)
    r = float(np.corrcoef(va[m], vb[m])[0, 1]) if m.sum() >= R_MIN_N else float("nan")
    s.go(f"#/pair/col:{a}/col:{b}")
    t = s.text()
    mm = re.search(r"over every drug-dose with both values: r = ([-0-9.e]+) \(n = (\d+)\)", t)
    bad = []
    if not mm:
        bad.append("no pooled r on the pair page")
    elif abs(float(mm.group(1)) - r) > 1e-9 * max(1, abs(r)) or int(mm.group(2)) != int(m.sum()):
        bad.append(f"pooled r: page {mm.group(1)} (n {mm.group(2)}), numpy {r} (n {int(m.sum())})")
    L = len(_keys(out)["lines"])
    ddl = np.load(os.path.join(out, "tensor", "DDL_lfc.npy"), mmap_mode="r")
    sa = np.array(ddl[a], dtype=np.float64)
    sb = np.array(ddl[b], dtype=np.float64)
    if sa.shape != (D, L):
        sa, sb = np.array(ddl[:, a], dtype=np.float64), np.array(ddl[:, b], dtype=np.float64)
    sa16, sb16 = sa.astype(np.float16).astype(np.float64), sb.astype(np.float16).astype(np.float64)
    rows = s.page.evaluate("Array.from(document.querySelectorAll('.tbl[data-table=\"pl\"] tbody tr')).map(function "
                           "(tr) { var hs = Array.from(tr.parentNode.parentNode.querySelectorAll('th')).map(function "
                           "(t) { return t.dataset.col; }); return [+tr.dataset.i, tr.children[hs.indexOf('r_all')]"
                           ".textContent, tr.children[hs.indexOf('n_all')].textContent]; })")
    for l, rt, nt in rows[:L]:
        x, y = sa16[:, l], sb16[:, l]
        mk = ~np.isnan(x) & ~np.isnan(y)
        want = float(np.corrcoef(x[mk], y[mk])[0, 1]) if mk.sum() >= R_MIN_N else float("nan")
        got = float(rt) if rt else float("nan")
        if not ((math.isnan(want) and math.isnan(got)) or abs(want - got) <= 1e-6 * max(1, abs(want))):
            bad.append(f"line {l}: per-line r page {rt}, numpy {want} (n {int(mk.sum())}, page {nt})")
    # the gene tab corr: pooled r with every token (reads every gene bucket on the click)
    s.go(f"#/gene/col:{a}/corr")
    s.page.click("[data-act=\"pooled-r\"]")
    s.page.wait_for_function("() => document.documentElement.getAttribute('data-ready') === 'gene/corr:done'",
                             timeout=600000)
    _name, pr = _download(s, ".tbl[data-table=\"pr\"] [data-csv=\"all\"]")
    allg = common.read_rows(out, "tables/gene_dd.parquet", columns=["col", "dd", "lfc"])
    piv = np.full((len(_keys(out)["genes"]), D), np.nan)
    piv[allg["col"].to_numpy(), allg["dd"].to_numpy()] = allg["lfc"].to_numpy(np.float64)
    nchk = 0
    for row in pr.head(40).itertuples():
        c = int(row.col)
        mk = ~np.isnan(piv[a]) & ~np.isnan(piv[c])
        want = float(np.corrcoef(piv[a][mk], piv[c][mk])[0, 1]) if mk.sum() >= R_MIN_N else float("nan")
        got = float(row.r) if row.r != "" else float("nan")
        nchk += 1
        if not ((math.isnan(want) and math.isnan(got)) or abs(want - got) <= 1e-9 * max(1, abs(want))):
            bad.append(f"corr tab col:{c}: page {row.r}, numpy {want}")
    return (not bad, f"{len(bad)} FAIL; pooled r of col:{a} and col:{b} = {r:.9g} over {int(m.sum())} drug-doses; "
            f"per-line r of {len(rows)} lines against numpy on the float16 tensor values; the corr tab's first "
            f"{nchk} rows of {len(pr)} against numpy" + ("; " + "; ".join(bad[:5]) if bad else ""))


def page_equals_relations(ctx, s):
    out = _fixture(ctx)
    col = picks(out)["col"]
    rel = pd.read_parquet(os.path.join(out, "relations", "gene_relations.parquet"))
    rel = rel[rel["col_a"] == col].sort_values(["rank", "col_b"]).reset_index(drop=True)
    s.go(f"#/gene/col:{col}/partners")
    name, df = _download(s, ".tbl[data-table=\"rel\"] [data-csv=\"all\"]")
    df = df.astype({"rank": int, "col_b": int}).sort_values(["rank", "col_b"]).reset_index(drop=True)
    bad = []
    if len(df) != len(rel):
        bad.append(f"rows: page {len(df)}, relations {len(rel)}")
    for c in ("cos", "z_gene", "z_ba", "fdr", "mutual_rank"):
        for a, b in zip(df[c], rel[c]):
            x = float(a) if a != "" else float("nan")
            if not (np.float32(x) == np.float32(b) or (math.isnan(x) and np.isnan(b))):
                bad.append(f"{c}: {a} vs {b}")
                break
    return (not bad, f"{len(bad)} FAIL; {len(df)} stored partner rows of col:{col} equal relations/gene_relations "
            "(cos, z_gene, z_ba, fdr, mutual_rank)" + ("; " + "; ".join(bad) if bad else ""))


def browser_heat(ctx, s):
    s.go("#/")
    r = s.page.evaluate("() => { var h = TM.heat({name: 't', rows: 3, cols: 40000, zoom: 1, value: function (r, c) "
                        "{ return (c % 7) - 3; }}); document.getElementById('main').appendChild(h.el); "
                        "var cs = h.el.querySelectorAll('canvas'); return [cs.length, Array.from(cs).map(function (c) "
                        "{ return c.width; })]; }")
    n, widths = r
    ok = n == math.ceil(40000 / 16384) and max(widths) <= 16384 and sum(widths) == 40000
    legend = s.page.evaluate("document.querySelector('.heat-legend').textContent")
    ok = ok and "blue < 0, grey = 0, red > 0" in legend
    return (ok, f"40,000 columns drawn in {n} canvases of widths {widths}; legend {legend[:80]!r}")


def browser_layout(ctx, s):
    out = _fixture(ctx)
    col = picks(out)["col"]
    bad = []
    for w in (1280, 420, 390):
        s.page.set_viewport_size({"width": w, "height": 900})
        for h in ("#/", f"#/gene/col:{col}"):
            s.go(h)
            sw = s.page.evaluate("document.documentElement.scrollWidth")
            if sw > w + 1:
                bad.append(f"{h} at {w} px: page width {sw}")
    s.page.set_viewport_size({"width": 1300, "height": 1000})
    return (not bad, f"{len(bad)} FAIL of 6 (home and token page at 1280, 420, 390 px)" +
            ("; " + "; ".join(bad) if bad else ""))


def browser_timings(ctx, s):
    out = _fixture(ctx)
    p = picks(out)
    t = {}
    t0 = time.time()
    s.page.reload()
    s.wait()
    t["boot"] = (time.time() - t0) * 1000
    for name, h in (("gene_page", f"#/gene/col:{p['col']}"), ("dd_page", f"#/dd/{p['dd']}"),
                    ("line_page", f"#/line/line:{p['line']}")):
        s.go("#/")
        t0 = time.time()
        s.go(h)
        t[name] = (time.time() - t0) * 1000
    over = [f"{k} {v:.0f} ms > 3 x {TARGETS_MS[k]} ms" for k, v in t.items() if v > 3 * TARGETS_MS[k]]
    return (not over, "; ".join(f"{k} {v:.0f} ms (target {TARGETS_MS[k]})" for k, v in t.items()) +
            ("; " + "; ".join(over) if over else ""))


def browser_map(ctx, s):
    """The web copy of the map (request map--1): opened from file:// beside the pages it loads with no script error,
    its stamp.explorer_base is '../', and the pages link to it by key (#col=<col>)."""
    out = _fixture(ctx)
    col = picks(out)["col"]
    s.go(f"#/gene/col:{col}")
    href = s.page.evaluate("() => { var a = document.querySelector('.ghead a[href^=\\'map/\\']'); "
                           "return a ? a.getAttribute('href') : ''; }")
    _o, idx, _n = _site(ctx)
    import pathlib
    p = s.ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(pathlib.Path(os.path.join(os.path.dirname(idx), "map", "gene_map.html")).as_uri() + f"#col={col}")
    p.wait_for_load_state("load")
    p.wait_for_function("() => !!window.TAHOE_MAP", timeout=60000)
    base = p.evaluate("() => { var el = document.getElementById('tm-data'); var D = el ? JSON.parse(el.textContent) "
                      ": window.TAHOE_MAP_DATA; return D && D.stamp ? D.stamp.explorer_base : null; }")
    p.close()
    bad = []
    if href != f"map/gene_map.html#col={col}":
        bad.append(f"token page map link {href!r}")
    if errs:
        bad.append(f"script errors on the map copy: {errs[:2]}")
    if base != "../":
        bad.append(f"stamp.explorer_base {base!r}")
    return (not bad, f"{len(bad)} FAIL; map copy opened from file:// with #col={col}: {len(errs)} script errors, "
            f"stamp.explorer_base {base!r}; token page link {href!r}" + ("; " + "; ".join(bad) if bad else ""))


def browser_perline(ctx, s):
    """The per-line cells of a token (gene tab Lines: every (drug-dose, line) cell of the token file x) equal the
    per-line tensor slices DDL_*[col] read with mmap_mode="r" (one token's slab; TESTS-177, -192), as float16."""
    out = _fixture(ctx)
    col = picks(out)["col"]
    s.go(f"#/gene/col:{col}/lines")
    name, df = _download(s, ".tbl[data-table=\"cells\"] [data-csv=\"all\"]")
    bad, n = [], 0
    for a in ("lfc", "lfc_W0", "lfc_raw", "z", "z_unscaled"):
        p = os.path.join(out, "tensor", f"DDL_{a}.npy")
        if not os.path.exists(p) or a not in df.columns:
            bad.append(f"{a}: missing ({os.path.exists(p)}, {a in df.columns})")
            continue
        t = np.load(p, mmap_mode="r")
        slab = np.array(t[col], dtype=np.float32).astype(np.float16)
        L = slab.shape[1]
        for dd, line, v in zip(df["dd"].astype(int), df["line"].astype(int), df[a]):
            n += 1
            x = np.float16(float(v)) if v != "" else np.float16("nan")
            w = slab[dd, line]
            if not (x == w or (np.isnan(x) and np.isnan(w))):
                bad.append(f"{a}[{dd}, {line}]: page {v}, tensor {w}")
                break
        del t
    return (not bad, f"{len(bad)} FAIL, {n} cells of col:{col} ({name}) equal the float16 of tensor/DDL_*[col] "
            f"(lfc, lfc_W0, lfc_raw, z, z_unscaled; {L} lines)" + ("; " + "; ".join(bad[:5]) if bad else ""))


# ----------------------------------------------------------------------------- data modes (local server)
class _RawHandler(http.server.SimpleHTTPRequestHandler):
    """Answers like raw.githubusercontent.com: text/plain, nosniff, CORS *."""

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def guess_type(self, path):
        return "text/plain; charset=utf-8"

    def log_message(self, *a):
        pass


@contextlib.contextmanager
def _server(root):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_RawHandler, directory=root))
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}/"
    finally:
        srv.shutdown()
        srv.server_close()


def _free_port():
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _write_hosts(web, hosts):
    with open(os.path.join(web, "d", "hosts.js"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("TAHOE_HOSTS(" + json.dumps({"hosts": hosts}, sort_keys=True) + ");\n")


def browser_modes(ctx, b):
    """The ways the pages reach the data volume: the local folder (file://), a raw-like host only (text/plain,
    nosniff), an unreachable host (the message names every source tried and the d/hosts.js error), a page of another
    run (refused, with the reason)."""
    out = _fixture(ctx)
    col = picks(out)["col"]
    res, bad = [], []
    base = _work(ctx, "modes")
    # 2: data only from a raw-like host
    d2 = os.path.join(base, "online")
    idx2, _n = make_site(out, d2)
    vols = [v for v in os.listdir(d2) if v.startswith("data_")]
    data_root = os.path.join(base, "online_host")
    os.makedirs(data_root)
    for v in vols:
        os.rename(os.path.join(d2, v), os.path.join(data_root, v))
    with _server(data_root) as url:
        _write_hosts(os.path.join(d2, "web"), {v: url + v + "/" for v in vols})
        s = Session(b, idx2)
        st = s.go(f"#/gene/col:{col}")
        src = s.page.evaluate("JSON.stringify(Object.keys(TM.load.status).map(function (v) { var x = "
                              "TM.load.status[v]; return v + ':' + x.state; }))")
        if st != "gene/overview" or s.boxes() or "online" not in src:
            bad.append(f"raw-like host: ready {st}, sources {src}, boxes {s.boxes()[:1]}")
        res.append(f"raw-like host {src}")
        s.close()
    # 4: unreachable host and no local folder; then d/hosts.js missing
    port = _free_port()
    _write_hosts(os.path.join(d2, "web"), {v: f"http://127.0.0.1:{port}/{v}/" for v in vols})
    s = Session(b, idx2)
    st = s.go(f"#/gene/col:{col}")
    bx = s.boxes()
    if not bx or f"127.0.0.1:{port}" not in bx[0] or "../data_1/" not in bx[0]:
        bad.append(f"unreachable host: ready {st}, box {bx[:1]}")
    res.append(f"unreachable host: error box naming {bx[0].count('://') if bx else 0} sources tried")
    s.close()
    os.remove(os.path.join(d2, "web", "d", "hosts.js"))
    s = Session(b, idx2)
    s.go(f"#/gene/col:{col}")
    bx = s.boxes()
    if not bx or "d/hosts.js" not in bx[0]:
        bad.append(f"hosts.js missing: box {bx[:1]}")
    res.append("d/hosts.js missing: named in the error box")
    s.close()
    # 5: the page of another run
    d5 = os.path.join(base, "other_run")
    idx5, _n = make_site(out, d5)
    from tahoemap import explorer as X, tsf_reader as T
    cp = os.path.join(d5, "web", "d", "core.js")
    head, arrays, tables = T.read_shard(cp)
    meta = dict(head["meta"])
    meta["run"] = "0123456789abcdef"
    body = X.encode("d/core", "0123456789abcdef", "meta", {}, {}, meta)
    with open(cp, "w", encoding="ascii", newline="\n") as fh:
        fh.write(X.shard_text("d/core", body))
    s = Session(b, idx5)
    st = s.page.evaluate("document.documentElement.getAttribute('data-ready')")
    if st == "boot:error":
        bad.append("another run: the start failed (the web meta files are of the page's run)")
    else:
        s.go(f"#/gene/col:{col}")
        bx = s.boxes()
        if not bx or "from run" not in bx[0]:
            bad.append(f"another run: box {bx[:1]}")
    res.append("another run: refused with the run ids")
    s.close()
    return (not bad, f"{len(bad)} FAIL of 4 modes besides file:// with the local folder; " + "; ".join(res) +
            ("; " + "; ".join(bad) if bad else ""))


def missing_part(ctx, b):
    """The size guard's moved parts (a forced small web limit on a copy): each moved part deleted in turn shows its
    error box on the page that reads it (LOOKUPS-EXPLORER-136)."""
    out = _fixture(ctx)
    import test_explorer_rules as R
    d = _work(ctx, "guard")
    H.link_tree(out, d, exclude=lambda r: r == "explorer" or r.startswith(("explorer/", "explorer.")))
    sp = os.path.join(d, "stages", "explorer.json")
    if os.path.exists(sp):
        os.remove(sp)
    with open(os.path.join(out, "explorer", "manifest.json"), encoding="utf-8") as fh:
        recs = json.load(fh)["volumes"]["web"]
    late = ("README.md", "MANIFEST.tsv", "d/paths.js", "d/volumes.js", "d/hosts.js")      # written after the guard
    app = {"index.html": len(_read(os.path.join(APP, "index.html")).encode("utf-8")),
           "app.css": len(_read(os.path.join(APP, "app.css")).encode("utf-8")),
           "app.js": sum(len((f"// ---- {os.path.basename(f)}\n" + _read(f).rstrip("\n") + "\n").encode("utf-8"))
                         for f in _js_files())}         # the app files as the stage writes them now
    for r in recs:                      # the docs copies as the stage writes them now
        if r["path"].startswith("docs/") and os.path.isfile(os.path.join(REPO, *r["path"].split("/"))):
            app[r["path"]] = os.path.getsize(os.path.join(REPO, *r["path"].split("/")))
    total = sum(app.get(r["path"], r["bytes"]) for r in recs if r["path"] not in late)
    fjs = sum(r["bytes"] for r in recs if r["path"].startswith("d/files"))
    limit = (total - fjs / 2) / 2 ** 20
    R._stage(d, pages_max_mb=limit)
    with open(os.path.join(d, "explorer", "manifest.json"), encoding="utf-8") as fh:
        man = json.load(fh)
    moves = man.get("moves") or []
    if not moves:                       # the web bytes of this code (d/docs.js holds the docs texts): measured, again
        recs = man["volumes"]["web"]
        total = sum(r["bytes"] for r in recs if r["path"] not in late)
        fjs = sum(r["bytes"] for r in recs if r["path"].startswith("d/files"))
        limit = (total - fjs / 2) / 2 ** 20
        sp = os.path.join(d, "stages", "explorer.json")
        if os.path.exists(sp):
            os.remove(sp)
        R._stage(d, pages_max_mb=limit)
        with open(os.path.join(d, "explorer", "manifest.json"), encoding="utf-8") as fh:
            moves = json.load(fh).get("moves") or []
    if not moves:
        return ("skip", f"the forced web limit of {limit:.2f} MiB moved no part")
    readers = {"d/files": "#/files", "d/search/": "#/search/zz"}
    res, bad = [], []
    for mv in moves:
        part = mv["part"]
        h = next((v for k, v in readers.items() if part.startswith(k)), None)
        if h is None:
            bad.append(f"no page reads moved part {part}")
            continue
        site = os.path.join(_work(ctx, "guard_site"), "x")
        idx, _n = make_site(d, site)
        p = os.path.join(site, mv["to"], *part.split("/"))
        if os.path.exists(p):
            os.remove(p)
        s = Session(b, idx)
        s.go(h)
        sel = f".errbox[data-errbox=\"{part}\"]"
        if not s.page.query_selector(sel):
            bad.append(f"{part}: no error box on {h} (boxes {s.boxes()[:1]})")
        else:
            res.append(f"{part}: error box on {h}")
        s.close()
    return (not bad, f"{len(bad)} FAIL, {len(res)} PASS of {len(moves)} moved parts (web limit {limit:.2f} MiB); " +
            "; ".join(res) + ("; " + "; ".join(bad) if bad else ""))


def browser_peak(ctx, b, scale_out=None):
    """Peak of the page cache and of the JavaScript heap after the heaviest gene, drug-dose and line pages of the
    real-width fixture (62,713 tokens), and after the pages that read many files on request (module members, set
    tests at a drug-dose, line sets and units of a line, every line set); the cache budget is TM.load.CACHE_MB
    (300 MiB)."""
    so = scale_out or os.environ.get("TAHOEMAP_SCALE_OUT")
    if not so or not os.path.isfile(os.path.join(so, "explorer", "manifest.json")):
        return ("skip", "needs the real-width explorer of tests/test_scale.py --stages explorer --genes 62713 "
                "(--scale-out OUT or TAHOEMAP_SCALE_OUT)")
    site = _work(ctx, "peak")
    idx, _n = make_site(so, site)
    K = _keys(so)
    G = len(K["genes"])
    root = os.path.join(so, "explorer")
    from tahoemap import links, tsf_reader as T

    def size(kind, key):
        rel = links.data_path(kind, key)
        try:
            return os.path.getsize(os.path.join(root, T.volume_of(root, rel), *rel.split("/")))
        except (KeyError, OSError):
            return 0
    col = max(range(0, G, max(1, G // 400)), key=lambda c: size("x", c))
    dd = max(range(len(K["dds"])), key=lambda d: size("p", d))
    line = max(range(len(K["lines"])), key=lambda x: size("l", x))
    s = Session(b, idx)
    res = []
    mods = s.page.evaluate("TM.data.modules")
    # the pages that read many files on request (review EA-R3, EA-R4): the largest module's members, the set tests
    # at a drug-dose, the line sets and genotype units of a line, every line set
    msize = {m: size("m", m) for m in mods}
    mod = max(mods, key=lambda m: msize[m]) if mods else 1
    for h, act, done in ((f"#/gene/col:{col}/lines", None, None), (f"#/gene/col:{col}/wells", None, None),
                         (f"#/dd/{dd}/genes", None, None), (f"#/line/line:{line}/drugs", None, None),
                         (f"#/module/module:{mod}", "members", "module:members"),
                         (f"#/dd/{dd}/comparisons", "read-cs", "dd/comparisons:done"),
                         (f"#/line/line:{line}/comparisons", "read-cs", "line/comparisons:done"),
                         (f"#/line/line:{line}/xref", "read-xu", "line/xref:done"),
                         ("#/browse/sets", "read-cs", "browse/sets:done")):
        t0 = time.time()
        st = s.go(h, timeout=600000)
        if act and s.page.query_selector(f"[data-act=\"{act}\"]"):
            s.page.click(f"[data-act=\"{act}\"]")
            s.page.wait_for_function(f"() => document.documentElement.getAttribute('data-ready') === '{done}'",
                                     timeout=3600000)
            st = done
        m = s.page.evaluate("[TM.load.stats(), performance.memory ? performance.memory.usedJSHeapSize : null]")
        res.append((h, st, time.time() - t0, m[0]["peak"], m[1]))
    s.close()
    cache_mb = max(r[3] for r in res) / 2 ** 20
    heap = max((r[4] or 0) for r in res) / 2 ** 20
    ok = all(not r[1].endswith(":error") for r in res) and cache_mb <= 300 + 100
    return (ok, f"cache peak {cache_mb:.1f} MiB (budget 300), JS heap {heap:.0f} MiB; " + "; ".join(
        f"{r[0]} {r[2]:.1f} s" for r in res))


def browser_suite(ctx, b, options_out=None):
    """With --with-suite-lists (an output of the option base: --options-out OUT or TAHOEMAP_OPTIONS_OUT): the suite
    tables are listed headed suite_list:<name> (class tm-suite) in About, Validation; without the option none is
    (browser_xref) (R2; TESTS-188)."""
    oo = options_out or os.environ.get("TAHOEMAP_OPTIONS_OUT")
    if not oo or not os.path.isfile(os.path.join(oo, "explorer", "manifest.json")):
        return ("skip", "needs an explorer output of a run with --with-suite-lists (--options-out OUT or "
                "TAHOEMAP_OPTIONS_OUT; the K:options base of test_invariance --keep)")
    if not _suite_lists(oo):
        return False, f"{oo}: xref/info.json does not record with_suite_lists"
    site = _work(ctx, "suite")
    idx, _n = make_site(oo, site)
    s = Session(b, idx)
    s.go("#/about/validation")
    n = s.page.evaluate("document.querySelectorAll('details.tm-suite').length")
    heads = s.page.evaluate("Array.from(document.querySelectorAll('details.tm-suite > summary')).map(function (x) "
                            "{ return x.textContent; })")
    ok = n > 0 and all(h.startswith("suite_list:") for h in heads)
    # the gene list pages of the suite lists (LOOKUPS-EXPLORER-210): headed suite_list:<source>, class tm-suite
    sets = pd.read_parquet(os.path.join(oo, "validation", "sets.parquet"))
    suite = sets[sets["source"].astype(str).str.startswith("suite_list:")]
    pages = []
    for v in suite["vlist"].astype(int).tolist():
        s.go(f"#/list/{v}")
        h1 = s.page.evaluate("(document.querySelector('.tm-suite h1') || {}).textContent || ''")
        pages.append(h1)
        if not h1.startswith("suite_list:"):
            ok = False
    s.close()
    return (ok and len(pages) > 0, f"{n} suite tables headed suite_list:<name> with the option: {heads[:4]}; "
            f"{len(pages)} suite gene list pages: {pages[:3]}")


# ----------------------------------------------------------------------------- page texts of two outputs
def _label_map(base, var):
    """variant label -> base label for every entity key (labels by key of both outputs)."""
    mp = {}
    kb, kv = _keys(base), _keys(var)
    for name, key, cols in (("genes", "col", ("symbol", "ensembl_id")), ("drugs", "drug_rank", ("drug",)),
                            ("dds", "dd", ("drug",)), ("lines", "line", ("cell_line_id",)),
                            ("plates", "plate", ("plate_label",)), ("wells", "w", ("sample",))):
        a = kb[name].set_index(key)
        b = kv[name].set_index(key)
        for c in cols:
            for k in a.index:
                x, y = str(b.loc[k, c]), str(a.loc[k, c])
                if x != y and x:
                    mp[x] = y
    a, b = kb["genes"].set_index("col"), kv["genes"].set_index("col")   # token ids (labels, variant P)
    _CACHE["tokens"] = {str(int(b.loc[k, "token_id"])): str(int(a.loc[k, "token_id"])) for k in a.index}
    for o, side in ((base, "b"), (var, "v")):
        p = os.path.join(o, "tables", "lines.parquet")
        if os.path.exists(p):
            _CACHE["lines_" + side] = pd.read_parquet(p)
    lb, lv = _CACHE.get("lines_b"), _CACHE.get("lines_v")
    if lb is not None and lv is not None:
        a, b = lb.set_index("line"), lv.set_index("line")
        for c in ("cell_name", "depmap_id", "cellosaurus_id"):
            if c in a.columns:
                for k in a.index:
                    x, y = str(b.loc[k, c]), str(a.loc[k, c])
                    if x != y and x:
                        mp[x] = y
    return mp


# the text of the page: text nodes joined with a tab after a cell and a newline after a block (a detached copy has
# no layout, so innerText would glue cells); run facts dropped, option, flag and cross-reference texts taken apart
TEXTS_JS = r"""inert => {
  var m = document.getElementById('main').cloneNode(true);
  m.querySelectorAll('.tm-runfact').forEach(function (e) { e.remove(); });
  var INLINE = /^(A|SPAN|CODE|STRONG|EM|B|I|SMALL|SUB|SUP)$/;
  function text(el) {
    var out = [];
    (function walk(n) {
      if (n.nodeType === 3) { out.push(n.nodeValue); return; }
      if (n.nodeType !== 1) return;
      var tag = String(n.tagName).toUpperCase(), cell = tag === 'TD' || tag === 'TH', block = !INLINE.test(tag);
      if (block && !cell) out.push('\n');
      for (var c = n.firstChild; c; c = c.nextSibling) walk(c);
      if (cell) out.push('\t');
      else if (block) out.push('\n');
    })(el);
    return out.join('').replace(/[ \t]*\n[\s]*/g, '\n');
  }
  function take(sel, top) {
    return Array.from(m.querySelectorAll(sel)).filter(function (e) {
      return !top || !e.parentNode.closest || !e.parentNode.closest(sel); }).map(function (e) {
      var t = text(e); e.remove(); return t; });
  }
  m.querySelectorAll('.tm-label').forEach(function (e) { e.textContent = '\u27e6' + e.textContent + '\u27e7'; });
  m.querySelectorAll('.tm-token').forEach(function (e) { e.textContent = '\u27ea' + e.textContent + '\u27eb'; });
  var o = take('.tm-option');
  var f = inert ? take('.tm-flag').join('|') : '';
  var x = take('.tm-xref', true);
  return [text(m), o, f, x];
}"""


LABEL_SPAN = re.compile("(\u27e6|\u27ea)(.*?)(\u27e7|\u27eb)", re.S)


def unmark(t):
    return LABEL_SPAN.sub(lambda m: m.group(2), t)


def map_text(t, rx, mp):
    """The variant text with its labels mapped to the base labels: a marked label (class tm-label) by its whole value
    (token ids included), the rest by whole-token matches of the label map."""
    toks = _CACHE.get("tokens", {})
    out, last = [], 0
    for m in LABEL_SPAN.finditer(t):
        seg = t[last:m.start()]
        out.append(rx.sub(lambda z: mp[z.group(1)], seg) if rx else seg)
        v = m.group(2)
        out.append(toks.get(v, v) if m.group(1) == "\u27ea" else mp.get(v, v))     # a token id, or a label
        last = m.end()
    seg = t[last:]
    out.append(rx.sub(lambda z: mp[z.group(1)], seg) if rx else seg)
    return "".join(out)


def page_texts(base, var, variant="", workdir=None, inert=False):
    """Renders the routes of picks(base) on both outputs and compares the texts after label mapping; returns
    (ok, detail). inert: the flag text (elements of class tm-flag) is removed from both sides first and the flag
    texts are counted as EXCLUDED_FLAG when they differ (contract 5.6.4)."""
    class C:
        pass
    ctx = C()
    ctx.workdir = workdir or H.workdir_from(None)
    mp = _label_map(base, var)
    toks = _CACHE.get("tokens", {})
    keys = sorted(mp, key=len, reverse=True)
    # whole-token match (contract 5.6.4): a label is not part of a longer word or number
    rx = re.compile(r"(?<![A-Za-z0-9_.])(" + "|".join(re.escape(k) for k in keys) + r")(?![A-Za-z0-9_])") if keys \
        else None
    _CACHE.clear()
    _CACHE["tokens"] = toks
    p = picks(base)
    rs = [r for r in routes(p) if "/corr" not in r and "/baseline" not in r]
    texts = {}
    with H.browser() as b:
        for side, out in (("base", base), ("variant", var)):
            d = _work(ctx, "texts_" + side)
            idx, _n = make_site(out, d)
            s = Session(b, idx)
            for h in rs:
                s.go(h)
                t = s.page.evaluate(TEXTS_JS, inert)
                texts[(side, h)] = t
            s.close()
    st = {"SAME": 0, "DIFF": 0, "OPTION": 0, "EXCLUDED_FLAG": 0, "XREF_LABEL": 0, "XREF_SAME": 0, "RULE": 0}
    diffs, rules = [], []
    for h in rs:
        tb, ob, fb, xb = texts[("base", h)]
        tv, ov, fv, xv = texts[("variant", h)]
        mx = [map_text(t, rx, mp) for t in xv]
        xb = [unmark(t) for t in xb]
        if xb or mx:
            if mx == xb:
                st["XREF_SAME"] += 1
            elif variant[:1] in ("R", "X"):
                st["XREF_LABEL"] += 1            # cross-reference text follows the random labels (contract 5.7)
            else:
                # N, K: the cross-reference values follow the renamed reference cache through their label rules
                # (records and lists matched by name); compare_outputs checks those units as RULE (contract 5.7)
                st["RULE"] += 1
                k = next((i for i, (x, y) in enumerate(zip(xb, mx)) if x != y), 0)
                a2, b2 = (xb[k] if k < len(xb) else ""), (mx[k] if k < len(mx) else "")
                c = next((i for i, (x, y) in enumerate(zip(a2, b2)) if x != y), min(len(a2), len(b2)))
                rules.append(f"RULE {h}: cross-reference block {k} at character {c}: {a2[max(0, c - 50):c + 50]!r} "
                             f"vs {b2[max(0, c - 50):c + 50]!r}")
        if inert and fb != fv:
            st["EXCLUDED_FLAG"] += 1
        mv = map_text(tv, rx, mp)
        tb = unmark(tb)
        if mv == tb:
            st["SAME"] += 1
        else:
            st["DIFF"] += 1
            k = next((i for i, (x, y) in enumerate(zip(tb, mv)) if x != y), min(len(tb), len(mv)))
            diffs.append(f"{h}: at character {k}: {tb[max(0, k - 60):k + 60]!r} vs {mv[max(0, k - 60):k + 60]!r}")
        ov = [map_text(t, rx, mp) for t in ov]                # option texts hold labels too (a plate label)
        ob = [unmark(t) for t in ob]
        if ob != ov:
            opt = variant.startswith("D") or variant.startswith("min_cells")
            st["OPTION" if opt else "DIFF"] += 1
            if not opt:
                diffs.append(f"{h}: vehicle line {ob} vs {ov}")
    ok = st["DIFF"] == 0
    return ok, (f"{st['DIFF']} DIFF, {st['SAME']} SAME, {st['OPTION']} OPTION, {st['EXCLUDED_FLAG']} pages with flag "
                f"text changed (EXCLUDED_FLAG), cross-reference blocks: {st['XREF_SAME']} pages SAME, "
                f"{st['XREF_LABEL']} XREF_LABEL, {st['RULE']} RULE (listed); {len(rs)} pages "
                f"({'inert mode' if inert else 'variant'} "
                f"{variant or '?'}, {len(mp)} labels mapped)" + ("; " + "; ".join(diffs[:8]) if diffs else "") +
                ("; " + "; ".join(rules[:6]) if rules else ""))


# ----------------------------------------------------------------------------- review checks (fix step)
def _twins_of(name):
    at = name.find("@")
    base, tail = (name[:at], name[at:]) if at >= 0 else (name, "")
    return [base + x + tail for x in TWIN_SUFFIXES]


def browser_twins(ctx, s):
    """R9, D1 (review EA-R2): in the default column set of every table and top list of the routes, each shown stored
    value whose twin its source holds has the twin shown after it, with only its other twins between them."""
    out = _fixture(ctx)
    rs = routes(picks(out))
    bad, n_sets, n_pairs = [], 0, 0
    js = ("Array.from(document.querySelectorAll('[data-cols]')).map(function (e) { var l = e.closest('[data-list]'); "
          "return [e.dataset.table || (l ? l.dataset.list : '?'), e.dataset.cols, e.dataset.avail]; })")
    unmarked = ("Array.from(document.querySelectorAll('.tbl, [data-list] table')).filter(function (e) { "
                "return !e.dataset.cols; }).length")
    for h in rs:
        s.go(h)
        um = s.page.evaluate(unmarked)
        if um:
            bad.append(f"{h}: {um} tables without their shown and stored names (data-cols, data-avail)")
        for name, cols, avail in s.page.evaluate(js):
            cols = cols.split("|") if cols else []
            av = set(avail.split("|")) if avail else set()
            n_sets += 1
            for i, c in enumerate(cols):
                for t in (x for x in _twins_of(c) if x in av):
                    n_pairs += 1
                    if t not in cols:
                        bad.append(f"{h} [{name}]: {c} shown without its twin {t}")
                        continue
                    j = cols.index(t)
                    if j < i or any(b not in _twins_of(c) for b in cols[i + 1:j]):
                        bad.append(f"{h} [{name}]: the twin {t} is not beside {c}")
    return (not bad, f"{len(bad)} FAIL; {n_pairs} shown (value, twin) pairs in {n_sets} default column sets of "
            f"{len(rs)} routes" + ("; " + "; ".join(bad[:8]) if bad else ""))


def browser_reachable(ctx, s):
    """Brief 1 ("DO NOT HIDE INFO"), R19 (review EA-R1): every d/files.js row with a kind opens its data file at
    #/file/<kind>/<key or name> (the files page links it) and the page holds the row's part; the gene page tab
    downloads holds every part of the token's files x and g; counts by status."""
    out = _fixture(ctx)
    from tahoemap import tsf_reader as T
    root = os.path.join(out, "explorer")
    _h, _a, tabs = T.read_path(root, "meta", "files")
    f = tabs["files"]
    rows = [(k, part, path) for k, part, path in zip(f["kind"], f["part"], f["path"]) if k]
    s.go("#/files?files.size=1000")
    links = s.page.evaluate("document.querySelectorAll('[data-open]').length")
    by = {}
    for k, part, path in rows:
        href = s.page.evaluate("a => TM.fileHref(a[0], a[1])", [k, part])
        by.setdefault(href.split("?")[0] if href else None, []).append((k, part, path, href))
    status, bad = {}, []

    def mark(st, msg=None):
        status[st] = status.get(st, 0) + 1
        if msg:
            bad.append(msg)
    for base, items in sorted(by.items(), key=lambda x: str(x[0])):
        if base is None:
            for k, part, path, _h2 in items:
                mark("no route", f"{path} (kind {k}): no route")
            continue
        st = s.go(items[0][3])
        if st == "file:ask":
            s.page.click("[data-act=\"read-file\"]")
            st = s.wait()
        if items[0][0] == "web":
            for k, part, path, _h2 in items:
                mark("shown" if st == "doc" else "error", None if st == "doc" else f"{path}: ready {st}")
            continue
        present = set(s.page.evaluate("Array.from(document.querySelectorAll('[data-part]')).map(function (e) { "
                                      "return e.dataset.part; })"))
        for k, part, path, href in items:
            if part in present:
                mark("shown")
            elif st.endswith(":error"):
                mark("error", f"{path}: {href} ready {st}")
            else:
                mark("missing", f"{path}: {href} has no part {part}")
    p = picks(out)
    col = p["col"]
    want = set()
    for kind in ("x", "g"):
        _hh, arrs, tbs = T.read_path(root, kind, col)
        want |= set(arrs) | set(tbs)
    s.go(f"#/gene/col:{col}/downloads")
    shown = set(s.page.evaluate("Array.from(document.querySelectorAll('[data-part]')).map(function (e) { "
                                "return e.dataset.part; })"))
    miss = sorted(want - shown)
    if miss:
        bad.append(f"gene tab downloads of col:{col}: {len(miss)} parts of x and g missing: {miss[:6]}")
    return (not bad and links == len(rows), f"{len(bad)} FAIL; {len(rows)} d/files.js rows with a kind ({links} "
            f"linked on #/files), {len(by)} data files opened: " + ", ".join(f"{v} {k}" for k, v in
                                                                          sorted(status.items())) +
            f"; gene tab downloads: {len(want) - len(miss)} of {len(want)} parts of x and g" +
            ("; " + "; ".join(bad[:8]) if bad else ""))


def browser_caps(ctx, s):
    """R3 (review EA-R6): the capped stored tables print k of N (the token's drug_line_top cells of D x L, its graph
    edges of G - 1), and About lists every cap of TM.CAPS with its parameter value (K_EDGES, N_MOD_DRUGS,
    N_SPREAD_DD among them), not a name pattern."""
    out = _fixture(ctx)
    p = picks(out)
    K = _keys(out)
    G, D, L = len(K["genes"]), len(K["dds"]), len(K["lines"])
    bad = []
    s.go(f"#/gene/col:{p['col']}/overview")
    t = s.page.evaluate("(document.querySelector('[data-cap=\"tables/drug_line_top\"]') || {}).textContent || ''")
    if f"of {D * L:,}" not in t and f"all {D * L:,}" not in t:
        bad.append(f"drug_line_top line without k of D x L ({D * L:,}): {t[:120]!r}")
    s.go(f"#/gene/col:{p['col']}/partners")
    t2 = s.page.evaluate("Array.from(document.querySelectorAll('[data-cap=\"graph/edges\"]')).map(function (e) { "
                         "return e.textContent; })")
    if not t2 or any(f"of {G - 1:,}" not in x and f"all {G - 1:,}" not in x for x in t2):
        bad.append(f"graph edges without k of G - 1: {t2[:2]}")
    s.go("#/about/counts")
    caps = s.page.evaluate("TM.CAPS.map(function (c) { return c[1]; })")
    txt = s.text()
    for name in ("TOP", "K_EDGES", "TOP_CELLS", "N_MOD_DRUGS", "N_SPREAD_DD"):
        if name not in caps:
            bad.append(f"About caps: no {name}")
    if "/top|cap/" in "".join(_read(f) for f in _js_files()):
        bad.append("a name pattern still picks caps")
    return (not bad, f"{len(bad)} FAIL; drug_line_top and graph edges as k of N; {len(caps)} caps in About "
            f"({', '.join(caps)})" + ("; " + "; ".join(bad) if bad else "") + ("" if "K_EDGES" in txt else
                                                                               "; K_EDGES not on the page"))


def browser_retained(ctx, b):
    """LOOKUPS-EXPLORER-133 (review EA-R3, EA-R4): the pages that read many files (module members, dd and line
    comparisons, line genotype units, browse sets, gene pooled r) keep no decoded file beyond the page cache. The cache
    is set to 1 MiB (TM.load.budget), every decoded file is recorded (TM.load.track), the action runs, the garbage
    collector runs (DevTools protocol) and TM.load.retained() lists the files read by the action still alive."""
    out = _fixture(ctx)
    p = picks(out)
    _o, idx, _n = _site(ctx)
    s = Session(b, idx)
    cdp = s.ctx.new_cdp_session(s.page)
    acts = [(f"#/module/module:{p['module']}", "members", "module:members"),
            (f"#/dd/{p['dd']}/comparisons", "read-cs", "dd/comparisons:done"),
            (f"#/line/line:{p['line']}/comparisons", "read-cs", "line/comparisons:done"),
            (f"#/line/line:{p['line']}/xref", "read-xu", "line/xref:done"),
            ("#/browse/sets", "read-cs", "browse/sets:done"),
            (f"#/gene/col:{p['col']}/corr", "pooled-r", "gene/corr:done")]
    res, bad = [], []
    try:
        for h, act, done in acts:
            s.go(h)
            s.page.evaluate("TM.load.budget(1); TM.load.track()")
            if not s.page.query_selector(f"[data-act=\"{act}\"]"):
                bad.append(f"{h}: no button {act}")
                continue
            s.page.click(f"[data-act=\"{act}\"]")
            s.page.wait_for_function(f"() => document.documentElement.getAttribute('data-ready') === '{done}'",
                                     timeout=600000)
            for _k in range(3):
                cdp.send("HeapProfiler.collectGarbage")
            kept = s.page.evaluate("TM.load.retained()")
            res.append(f"{h} {act}: {len(kept)} kept")
            if kept:
                bad.append(f"{h} {act}: {len(kept)} decoded files kept beyond the cache: {kept[:4]}")
            if s.errors():
                bad.append(f"{h}: script errors {s.errors()[:1]}")
            s.page.evaluate("TM.load.budget(TM.load.CACHE_MB)")
    finally:
        s.close()
    return (not bad, f"{len(bad)} FAIL; " + "; ".join(res) + ("; " + "; ".join(bad[:6]) if bad else ""))


def set_page(ctx, s):
    """LOOKUPS-EXPLORER-211 (review EA-R8): the gene list page computes the member cosines (embed/gene_unit of each
    member's x file, by blocks): per member the mean and max cosine to the other members and n equal numpy on
    OUT/embed/gene_unit.npy; the mean over the pairs is printed beside the stored mean_cos; a 500-member set timed."""
    out = _fixture(ctx)
    sets = pd.read_parquet(os.path.join(out, "validation", "sets.parquet"))
    lm = pd.read_parquet(os.path.join(out, "xref", "effects", "list_members.parquet"))
    if not len(sets):
        return ("skip", "validation/sets has no list in the fixture")
    row = sets.sort_values(["n_tokens", "vlist"], ascending=[False, True]).iloc[0]
    U = np.load(os.path.join(out, "embed", "gene_unit.npy"), mmap_mode="r")
    cols, seen = [], set()
    for cs in lm[lm["list_id"] == int(row["list_id"])]["cols"]:
        for c in cs:
            if int(c) not in seen:
                seen.add(int(c))
                cols.append(int(c))
    X = np.array(U[cols], dtype=np.float64)
    ok = ~np.isnan(X).any(axis=1)
    nrm = np.linalg.norm(X, axis=1)
    C = (X @ X.T) / np.outer(nrm, nrm)
    s.go(f"#/list/{int(row['vlist'])}")
    s.page.click("[data-act=\"member-cos\"]")
    s.page.wait_for_function("() => document.documentElement.getAttribute('data-ready') === 'list:done'",
                             timeout=600000)
    _n, df = _download(s, ".tbl[data-table=\"mcos\"] [data-csv=\"all\"]")
    bad = []
    for r in df.itertuples():
        i = cols.index(int(r.col))
        others = [j for j in range(len(cols)) if j != i and ok[j]] if ok[i] else []
        want_n = len(others)
        want_mean = float(C[i, others].mean()) if others else float("nan")
        want_max = float(C[i, others].max()) if others else float("nan")
        got_mean = float(r.mean) if r.mean == r.mean and r.mean != "" else float("nan")
        got_max = float(r.max) if r.max == r.max and r.max != "" else float("nan")
        if int(r.n) != want_n or not (math.isnan(want_mean) and math.isnan(got_mean) or
                                      abs(got_mean - want_mean) <= 1e-9) or not (
                math.isnan(want_max) and math.isnan(got_max) or abs(got_max - want_max) <= 1e-9):
            bad.append(f"col:{r.col}: page ({r.mean}, {r.max}, {r.n}), numpy ({want_mean}, {want_max}, {want_n})")
    pm = s.page.evaluate("(document.querySelector('[data-mean-cos]') || {dataset: {}}).dataset.meanCos")
    iu = np.triu_indices(len(cols), k=1)
    okp = ok[iu[0]] & ok[iu[1]]
    stored = float(row["mean_cos"])
    if pm in (None, "") or abs(float(pm) - stored) > 1e-5:
        bad.append(f"mean over the pairs {pm} against the stored mean_cos {stored}")
    if abs(float(pm or "nan") - float(C[iu][okp].mean())) > 1e-9:
        bad.append(f"mean over the pairs {pm} against numpy {float(C[iu][okp].mean())}")
    G = len(_keys(out)["genes"])
    n500 = min(500, G)
    s.go(f"#/list/cols/0-{n500 - 1}")
    t0 = time.time()
    s.page.click("[data-act=\"member-cos\"]")
    s.page.wait_for_function("() => document.documentElement.getAttribute('data-ready') === 'list:done'",
                             timeout=600000)
    secs = time.time() - t0
    ms = s.page.evaluate("TM.timings.member_cosines")
    if secs > 120:
        bad.append(f"{n500}-member set took {secs:.0f} s")
    return (not bad, f"{len(bad)} FAIL; list {row['list_name']} (vlist {int(row['vlist'])}): {len(df)} members "
            f"against numpy, mean over {int(okp.sum())} pairs {pm} (stored mean_cos {stored:.7g}); a {n500}-member "
            f"set in {secs:.1f} s (cosines {ms} ms)" + ("; " + "; ".join(bad[:5]) if bad else ""))


# ----------------------------------------------------------------------------- the run
STATIC = [one_definition_js, no_words, no_legacy, line_length, routes_static, paths_js, tsf_js, flag_texts, q_text,
          top_k, csv_names]
BROWSER = [browser_links, browser_routes, browser_search, browser_line, browser_xref, browser_similar,
           browser_wells, browser_units, browser_values, browser_filters, browser_corr, page_equals_relations,
           browser_heat, browser_map, browser_perline, browser_layout, browser_timings, browser_twins,
           browser_reachable, browser_caps, set_page]
BROWSER_OWN = [browser_modes, missing_part, browser_suite, browser_peak, browser_retained]


def run(ctx, only=None, scale_out=None, options_out=None):
    _CACHE.clear()
    res = []

    def one(fn, *a):
        if only and fn.__name__ not in only:
            return
        t0 = time.time()
        try:
            val = fn(*a)
        except H.Skip as e:
            val = ("skip", e.reason)
        except H.BLOCK_ERRORS as e:  # noqa: BLE001
            val = e
        TIMES[fn.__name__] = time.time() - t0
        res.append((fn.__name__, val))
    for fn in STATIC:
        one(fn, ctx)
    want = [f for f in BROWSER + BROWSER_OWN if not only or f.__name__ in only]
    if not want:
        return res
    try:
        _site(ctx)
    except H.Skip as e:
        res += [(f.__name__, ("skip", e.reason)) for f in want]
        return res
    try:
        with H.browser() as b:
            s = Session(b, _site(ctx)[1])
            try:
                for fn in BROWSER:
                    one(fn, ctx, s)
            finally:
                s.close()
            for fn in BROWSER_OWN:
                if fn is browser_peak:
                    one(fn, ctx, b, scale_out)
                elif fn is browser_suite:
                    one(fn, ctx, b, options_out)
                else:
                    one(fn, ctx, b)
    except H.Skip as e:
        done = {n for n, _v in res}
        res += [(f.__name__, ("skip", e.reason)) for f in want if f.__name__ not in done]
    return res


TIMES = {}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None, help="a finished fixture output (default <W>/out_seed<S>)")
    ap.add_argument("--data", default=None)
    ap.add_argument("--only", default=None, help="comma-separated check names")
    ap.add_argument("--scale-out", default=None, help="the real-width output of test_scale (browser_peak)")
    ap.add_argument("--options-out", default=None, help="an output of a run with --with-suite-lists (browser_suite)")
    ap.add_argument("--page-texts", nargs=2, metavar=("BASE_OUT", "VARIANT_OUT"), default=None)
    ap.add_argument("--variant", default="")
    ap.add_argument("--inert", action="store_true", help="with --page-texts: flag text removed (inert modes)")
    a = ap.parse_args()
    work = H.workdir_from(a.workdir)
    if a.page_texts:
        ok, det = page_texts(a.page_texts[0], a.page_texts[1], a.variant, work, a.inert)
        print(("PASS" if ok else "FAIL") + " test_explorer_app::page_texts " + det)
        return 0 if ok else 1
    data = a.data or os.path.join(work, f"data_seed{a.seed}")
    out = a.out or os.path.join(work, f"out_seed{a.seed}")
    ctx = H.Ctx(REPO, work, a.seed, data, out if os.path.isdir(os.path.join(out, "stages")) else "", {}, False,
                landed=set(H.landed_packages() or ()))
    t0 = time.time()
    n = {}
    for name, val in run(ctx, set(a.only.split(",")) if a.only else None, a.scale_out, a.options_out):
        st, det = H.to_status(f"test_explorer_app::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_explorer_app", f"test_explorer_app::{name}", st, det,
                                TIMES.get(name, 0.0), package="explorer-app"))
    print(f"\ntest_explorer_app: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
