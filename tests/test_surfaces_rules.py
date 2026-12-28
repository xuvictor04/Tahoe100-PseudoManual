#!/usr/bin/env python3
"""test_surfaces_rules.py - the rules of the numeric dossier (tahoemap/surfaces.py; 70-surfaces 1, 2, 8.1).

    python tests/test_surfaces_rules.py [--workdir W] [--seed 0] [--out OUT] [--only a,b]

Runs on the seed-0 fixture output of tests/run_tests.py (<W>/out_seed0 and <W>/data_seed0) and on small frames:
kinds (every kind builds for the planted entities, chosen by key from the truth file), values_exact (numbers of
G3 / G4 / P1 / P4 / G8 equal their source cells to the float32 bit, also after a 9-digit text round trip),
planted_responder (the G3 first row of a planted gene is a planted drug at its top dose, z equal to DD_z[dd, col]),
orders (ties share a rank, key order, NaN last and counted), caps (k of N lines; --top all shows N; flags change no
row), no_banned_words (dossier texts and the owned sources), legacy_and_converted (on the fixture each section from
the landed part of its package exactly when source() gives "converted", else from its legacy reader; a surface part on
a frame with converted columns; a landed part with an e1e107c stamp keeps the legacy reader),
twins_beside (each corrected array column with its twin beside it), line_lists (L3 counts, L7 component tokens),
notes (G7, G8, G9, D1 notes; the per-KIND docstring), peak_real_width (every kind below 0.4 GB and 10 s at G =
62,713), comparisons, writes_nothing, review_remainder_imports, cellosaurus_link, cache_invalidation, pair_flags (the
Flags of P6 and G8 rows: stored ids and the registry ids of the pair level in both orientations; request vault--6),
twins_all_kinds (in every section of the planted gene, drug, dd and line dossiers each shown value is followed by the
twins its FileSpec declares; request vault--7).
"""
import argparse
import ast
import contextlib
import hashlib
import importlib
import importlib.machinery
import json
import os
import re
import shutil
import sys
import tempfile
import time
import types

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "surfaces-base", "kind": "unit", "required": "land"}

OWNED_SOURCES = ("tahoemap/surfaces.py", "tahoemap/surface_parts/__init__.py", "tahoemap/schema_parts/surfaces_base.py")
KN_RE = re.compile(r"^(all [\d,]+|[\d,]+ of [\d,]+( \(all: [^)]+\))?)(, [\d,]+ NaN)?( \(\+\d+ tied with row \d+\))?$")


def _S():
    return importlib.import_module("tahoemap.surfaces")


def _need_out(ctx):
    if not ctx.out or not os.path.isdir(os.path.join(ctx.out, "stages")):
        raise H.Skip("no fixture output (run tests/run_tests.py --seed 0 first)")
    return ctx.out


def _planted(ctx):
    """[(kind, key)] of every planted gene, drug, drug-dose and line of the truth (by key, never by name)."""
    pl = H.Planted(ctx.data, ctx.out)
    with open(os.path.join(ctx.data, "ground_truth.json"), encoding="utf-8") as fh:
        ent = json.load(fh).get("entities", {})
    got, miss = set(), []
    for e in ent.values():
        for kind, ids in (("gene", [int(g) for g in e.get("genes", [])]),
                          ("drug", [str(d) for d in e.get("drugs", [])]),
                          ("dd", [(str(d), float(c)) for d, c in e.get("dd", [])]),
                          ("line", [str(x) for x in e.get("lines", [])])):
            for i in ids:
                try:
                    got.add((kind, pl.key(kind, i)))
                except KeyError as ex:
                    miss.append((kind, i, str(ex)))
    return sorted(got), miss


def _legacy_vehicle(out, kind, ident):
    """True for a planted drug that is the run's vehicle (common.is_vehicle with the effects stamp's rule) while the
    drug rows are legacy: the e1e107c tables/drugs and drugdoses hold no vehicle row (the converted tables/drugs of
    tables holds it with is_vehicle; 70-surfaces 1.2, D1), so no dossier can exist and the answer must be 'no match'."""
    S = _S()
    vr = S._vehicle_record(out)
    if kind != "drug" or not vr.get("rule") or S.source(out, "D1") != "legacy":
        return False
    return bool(S.common.is_vehicle([str(ident)], S.common.VehicleRule(vr["rule"], vr["value"]))[0])


FORM = {"gene": "col", "drug": "drug", "dd": "dd", "line": "line"}


def _build(out, kind, key, n=None):
    return _S().build(out, kind, f"{FORM[kind]}:{key}", n)


_MEMO = {}


def _built(out, kind, key):
    """(text, entity_id) of the default dossier, kept for the checks of one run (kinds, no_banned_words)."""
    k = (out, kind, key, _S()._state_key(out))
    if k not in _MEMO:
        d = _build(out, kind, key)
        _MEMO[k] = (d.text, d.entity_id)
    return _MEMO[k]


def _secs(out, kind, key, n=None):
    S = _S()
    real, st = S._state_key(out)
    return S._build_cached(real, st, kind, int(key), S._n_key(n))[1]


def _numeric_text(text):
    """The text without its cross-reference blocks (third-party source values, R1)."""
    keep, skip = [], False
    for ln in text.splitlines():
        if ln.startswith("## "):
            skip = False
        if ln.startswith("Cross-reference:"):
            skip = True
        if skip and (ln.startswith("|") or ln.startswith("Cross-reference:")):
            continue
        keep.append(ln)
    return "\n".join(keep)


# ----------------------------------------------------------------------------- checks
def kinds(ctx):
    out = _need_out(ctx)
    ents, miss = _planted(ctx)
    by = {}
    bad = []
    t0 = time.time()
    for kind, key in ents:
        try:
            text, eid = _built(out, kind, key)
            if not text.startswith(f"# {kind} ") or eid != _S().ENTITY_ID[kind].format(key):
                bad.append(f"{kind} {key}: head {text.splitlines()[0]!r}")
            by[kind] = by.get(kind, 0) + 1
        except Exception as e:  # noqa: BLE001
            bad.append(f"{kind} {key}: {type(e).__name__}: {e}")
    lost, veh = [], []
    for kind, ident, why in miss:
        if _legacy_vehicle(out, kind, ident):
            r = _cli(["dossier", kind, str(ident), "--out", out])
            rc, err = r.returncode, r.stdout + r.stderr
            if rc == 1 and f"no {kind} matches" in err:
                veh.append(str(ident))
                continue
            lost.append(f"{kind} {ident}: vehicle without a legacy row gave exit {rc} {err.strip()[:120]!r}")
        else:
            lost.append(f"{kind} {ident}: {why}")
    want = {"gene", "drug", "dd", "line"}
    tok_p, tok_det = _tokens_only(out, ents)
    ok = not bad and not lost and want <= set(by) and not tok_p
    return ok, (f"{sum(by.values())} dossiers {dict(sorted(by.items()))} in {time.time() - t0:.0f} s; "
                f"{len(bad)} failed {bad[:3]}; {len(lost)} planted identities not found {lost[:3]}; "
                f"{len(veh)} vehicle drugs {veh} without a legacy drug row: exit 1 'no drug matches' (their dossier "
                f"comes with the converted tables/drugs); tokens only: {tok_det}; {len(tok_p)} problems {tok_p[:3]}")


def _tokens_only(out, ents):
    """Review F1: the e1e107c module columns (kind 'module' in atlas/effects/genes.csv, after the tokens in the dd x
    gene arrays) are not gene tokens: no key form resolves to them, P1/P2 list only token columns and count only them
    in N (the note names the module columns), L2/L3 count G tokens."""
    S = _S()
    from tahoemap import common
    p = []
    tok = S._genes(out)["col"].to_numpy(dtype=np.int64)
    mods = S._module_cols(out)
    tset = set(tok.tolist())
    for m in mods:
        if S.resolve(out, "gene", f"col:{m}") != []:
            p.append(f"col:{m} (kind module) resolves to a gene")
        if m in tset:
            p.append(f"col {m} (kind module) is in the token frame")
    r = _cli(["dossier", "gene", f"col:{mods[0]}", "--out", out]) if mods else None
    if r is not None and (r.returncode != 1 or "not a gene token" not in r.stdout):
        p.append(f"gene col:{mods[0]}: exit {r.returncode} {r.stdout.strip()[:100]!r}")
    z = np.load(os.path.join(out, "atlas", "effects", "DD_z.npy"), mmap_mode="r")
    n_p = 0
    try:
        for kind, key in ents:
            if kind not in ("dd", "drug"):
                continue
            for s in _secs(out, kind, key):
                if s.sid not in ("P1", "P2") or s.absent:
                    continue
                n_p += 1
                dd = int(s.title.split(":")[0].split()[1])
                row = np.asarray(z[dd], dtype=np.float64)[tok]
                want_n = int(np.sum(row > 0) if s.sid == "P1" else np.sum(row < 0))
                cols = set(int(c) for c in s.rows["col"].tolist())
                if not cols <= tset:
                    p.append(f"{kind} {key} {s.sid} dd {dd}: cols not tokens {sorted(cols - tset)[:3]}")
                if s.n_total != want_n:
                    p.append(f"{kind} {key} {s.sid} dd {dd}: N {s.n_total}, tokens with the sign {want_n}")
                if mods and "columns of kind module" not in s.note:
                    p.append(f"{kind} {key} {s.sid} dd {dd}: note does not name the module columns")
    finally:
        common.close_memmap(z)
        del z
    n_l = 0
    for kind, key in ents:
        if kind != "line":
            continue
        for s in _secs(out, kind, key):
            if s.sid in ("L2", "L3") and not s.absent:
                n_l += 1
                if s.n_total + s.n_nan != len(tok):
                    p.append(f"line {key} {s.sid}: N {s.n_total} + NaN {s.n_nan} != {len(tok)} tokens")
    return p, (f"{len(tok):,} tokens, {len(mods)} module columns {mods}; {n_p} P1/P2 sections (cols tokens, N = "
               f"tokens with the sign); {n_l} L2/L3 sections (N + NaN = G)")


def _f32_equal(json_v, src):
    S = _S()
    v = S.json_number(json_v)
    s = float(np.float32(src)) if np.asarray(src).dtype.kind == "f" and np.asarray(src).dtype.itemsize == 4 \
        else float(src)
    if np.isnan(v) and np.isnan(s):
        return True
    txt = float(f"{v:.9g}")
    return v == s and np.float32(txt) == np.float32(s)


def values_exact(ctx):
    out = _need_out(ctx)
    S = _S()
    ents, _m = _planted(ctx)
    genes = [k for kind, k in ents if kind == "gene"][:6]
    dds = [k for kind, k in ents if kind == "dd"][:3]
    z = np.load(os.path.join(out, "atlas", "effects", "DD_z.npy"), mmap_mode="r")
    lfc = np.load(os.path.join(out, "atlas", "effects", "DD_lfc.npy"), mmap_mode="r")
    n_checked, bad = 0, []
    try:
        for col in genes:
            js = S.to_json(_secs(out, "gene", col))
            for s in js["sections"]:
                if s["id"] in ("G3", "G4"):
                    for r in s["rows"]:
                        n_checked += 2
                        if not _f32_equal(r["z"], z[r["dd"], col]) or not _f32_equal(r["lfc"], lfc[r["dd"], col]):
                            bad.append(f"G3/G4 col {col} dd {r['dd']}")
                if s["id"] == "G8" and s["rows"]:
                    rel = pd.read_parquet(os.path.join(out, "relations", "gene_relations.parquet"),
                                          filters=[("col_a", "=", col)], columns=["col_b", "cos"])
                    m = dict(zip(rel["col_b"], rel["cos"].to_numpy()))
                    for r in s["rows"]:
                        n_checked += 1
                        if not _f32_equal(r["cos"], m[r["col_b"]]):
                            bad.append(f"G8 col {col} col_b {r['col_b']}")
        for dd in dds:
            js = S.to_json(_secs(out, "dd", dd))
            for s in js["sections"]:
                if s["id"] in ("P1", "P2"):
                    for r in s["rows"]:
                        n_checked += 1
                        if not _f32_equal(r["z"], z[dd, r["col"]]):
                            bad.append(f"P1 dd {dd} col {r['col']}")
                if s["id"] == "P4" and s["rows"]:
                    t = pd.read_parquet(os.path.join(out, "tables", "drug_line_response.parquet"),
                                        filters=[("dd", "=", dd)], columns=["line", "sel_z"])
                    m = dict(zip(t["line"], t["sel_z"].to_numpy()))
                    for r in s["rows"]:
                        n_checked += 1
                        if not _f32_equal(r["sel_z"], m[r["line"]]):
                            bad.append(f"P4 dd {dd} line {r['line']}")
    finally:
        from tahoemap import common
        common.close_memmap(z)
        common.close_memmap(lfc)
        del z, lfc
    # the --json command line itself
    r = _cli(["dossier", "gene", f"col:{genes[0]}", "--json", "--out", out])
    js = json.loads(r.stdout)
    cli_ok = r.returncode == 0 and any(s["id"] == "G3" for s in js["sections"])
    return (not bad and n_checked > 0 and cli_ok,
            f"{n_checked} values of {len(genes)} genes and {len(dds)} drug-doses; {len(bad)} unequal {bad[:3]}; "
            f"--json exit {r.returncode}")


def planted_responder(ctx):
    """The broad-twin genes are raised by three planted drugs at the top dose (ln effect 3.0): G3's first row of each
    is one of those drug-doses, and its z equals DD_z[dd, col] (8.2 acceptance)."""
    out = _need_out(ctx)
    pl = H.Planted(ctx.data, ctx.out)
    sec = ctx.truth.get("broad_twin") or {}
    ent = (ctx.truth.get("entities") or {}).get("plant_genes:BROAD_TWIN", {}).get("genes", [])
    if not sec or not ent:
        raise H.Skip("the truth has no broad_twin plant")
    top = max(float(x) for x in ctx.truth.get("doses_uM", [5.0]))
    want = {pl.key("dd", (d, top)) for d in sec["drugs"]}
    S = _S()
    z = np.load(os.path.join(out, "atlas", "effects", "DD_z.npy"), mmap_mode="r")
    bad, rows = [], []
    try:
        for tok in ent:
            col = pl.key("gene", int(tok))
            g3 = [s for s in S.to_json(_secs(out, "gene", col))["sections"] if s["id"] == "G3"][0]
            if not g3["rows"]:
                bad.append(f"col {col}: no G3 row")
                continue
            r = g3["rows"][0]
            rows.append((col, r["dd"], r["z"]))
            if r["dd"] not in want or not _f32_equal(r["z"], z[r["dd"], col]):
                bad.append(f"col {col}: first dd {r['dd']} (planted {sorted(want)}), z {r['z']}")
    finally:
        from tahoemap import common
        common.close_memmap(z)
        del z
    return not bad, f"{len(rows)} genes; first rows {rows[:3]}; {len(bad)} not the planted drug-dose {bad[:3]}"


def orders(ctx):
    S = _S()
    v = np.array([3.0, np.nan, 5.0, 5.0, 1.0, 3.0])
    k = np.array([4, 0, 2, 1, 3, 5])
    order, rank, n_nan = S.ordered(v, k, True)
    p = []
    if k[order].tolist() != [1, 2, 4, 5, 3, 0] or rank.tolist() != [1, 1, 3, 3, 5, 0] or n_nan != 1:
        p.append(f"descending: keys {k[order].tolist()} ranks {rank.tolist()} nan {n_nan}")
    order, rank, n_nan = S.ordered(v, k, False)
    if k[order].tolist() != [3, 4, 5, 1, 2, 0] or rank.tolist() != [1, 2, 2, 4, 4, 0]:
        p.append(f"ascending: keys {k[order].tolist()} ranks {rank.tolist()}")
    from tahoemap import keys as K
    idx, tied, n_fin = K.top_k(v, 3, k, True)
    if idx.tolist() != S.ordered(v, k, True)[0][:3].tolist() or tied != 1 or n_fin != 5:
        p.append(f"keys.top_k {idx.tolist()} tied {tied} n {n_fin}")
    df = pd.DataFrame({"dd": k, "z": v})
    sec = S._ordered_section("t", df, "z", "dd", True, 3, "x.npy")
    line = S._kn_line(sec)
    if sec.rows["#"].tolist() != ["1=", "1=", "3="] or line != "3 of 6 (all: x.npy), 1 NaN (+1 tied with row 3)":
        p.append(f"section ranks {sec.rows['#'].tolist()} line {line!r}")
    shown, kk, nn = S.cap(np.arange(6), None)
    if kk != 6 or nn != 6:
        p.append("cap(None) does not show all")
    return not p, f"{len(p)} problems {p}"


def _kn_lines(text):
    """The k-of-N line of every numeric section (the line after its title)."""
    lines = text.splitlines()
    res = []
    for i, ln in enumerate(lines[:-1]):
        if ln.startswith("## "):
            nxt = lines[i + 1]
            if nxt.startswith("Cross-reference:"):
                continue
            res.append((ln, nxt))
    return res


def caps(ctx):
    out = _need_out(ctx)
    S = _S()
    ents, _m = _planted(ctx)
    pick = {}
    for kind, key in ents:
        pick.setdefault(kind, key)
    p, n_lines = [], 0
    for kind, key in sorted(pick.items()):
        for n in (None, {k: None for k in S.N_DOSSIER}):
            d = _build(out, kind, key, n)
            for title, ln in _kn_lines(d.text):
                n_lines += 1
                if not (KN_RE.match(ln) or ln.startswith("0 of 0 rows: ")):
                    p.append(f"{kind} {key} {title}: {ln!r}")
            if n is not None:
                for s in _secs(out, kind, key, n):
                    if not s.absent and s.path and s.k != s.n_total:
                        p.append(f"{kind} {key} {s.sid}: --top all shows {s.k} of {s.n_total}")
    # flags change no row: the same dossier with a toy flag set at random positions of every (dd, gene) and
    # (dd, line) cell; every section keeps its rows and order, only the Flags column changes
    gene = pick.get("gene")
    base = _secs(out, "gene", gene)
    with _toy_flags(out) as n_set:
        S._build_cached.cache_clear()
        flagged = _secs(out, "gene", gene)
    S._build_cached.cache_clear()
    moved, changed = [], 0
    for a, b in zip(base, flagged):
        ka = a.rows.drop(columns=["Flags"], errors="ignore")
        kb = b.rows.drop(columns=["Flags"], errors="ignore")
        if not ka.equals(kb) or a.k != b.k or a.n_total != b.n_total:
            moved.append(a.sid)
        if "Flags" in b.rows.columns and not a.rows.get("Flags", pd.Series(dtype=object)).equals(b.rows["Flags"]):
            changed += 1
    ok = not p and not moved and changed > 0 and n_set > 0
    return ok, (f"{n_lines} k-of-N lines of {len(pick)} entities, default and --top all; {len(p)} problems {p[:3]}; "
                f"toy flag at {n_set} positions: {changed} Flags columns changed, sections with rows moved {moved}")


@contextlib.contextmanager
def _toy_flags(out):
    """A registry entry 'zz_toy_rule' at level (dd, gene) whose dense mask (random, 30 % set) lies in a temporary
    folder; the registry and the flag unit lookup are restored on exit. Nothing is written under OUT."""
    S = _S()
    from tahoemap import flags
    tmp = tempfile.mkdtemp(prefix="tm_surf_flags_")
    z = np.load(os.path.join(out, "atlas", "effects", "DD_z.npy"), mmap_mode="r")
    shape = z.shape
    from tahoemap import common
    common.close_memmap(z)
    del z
    rng = np.random.default_rng(1)
    m = rng.random(shape) < 0.3
    path = os.path.join(tmp, "zz_toy_rule.npy")
    np.save(path, m)
    e = flags.FlagEntry(id="zz_toy_rule", level=("dd", "gene"), stage="tables", source="numeric",
                        function="tahoemap.tables.zz_toy", rule="a toy rule of the rules test", definition="toy",
                        inputs=(), thresholds={}, fields={}, template="toy", part="toy")
    old_reg, old_entry, old_unit = flags.registry, flags.entry, S._flag_unit
    reg = dict(old_reg())
    reg[e.id] = e
    flags.registry = lambda: reg
    flags.entry = lambda fid: reg[fid]
    S._flag_unit = lambda o, fid: (None, path) if fid == e.id else old_unit(o, fid)
    try:
        yield int(m.sum())
    finally:
        flags.registry, flags.entry, S._flag_unit = old_reg, old_entry, old_unit
        shutil.rmtree(tmp, ignore_errors=True)


def no_banned_words(ctx):
    S = _S()
    from tahoemap import common
    src_hits = []
    for rel in OWNED_SOURCES:
        p = os.path.join(REPO, *rel.split("/"))
        text = open(p, encoding="utf-8").read()
        tree = ast.parse(text)
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and common.banned_hits(n.value):
                src_hits.append(f"{rel}:{n.lineno} {S.banned_hits(n.value)}")
        for i, ln in enumerate(text.splitlines(), 1):
            if "#" in ln and common.banned_hits(ln[ln.index("#"):]):
                src_hits.append(f"{rel}:{i} comment {S.banned_hits(ln[ln.index('#'):])}")
    out_hits, n_texts = [], 0
    if ctx.out and os.path.isdir(os.path.join(ctx.out, "stages")):
        ents, _m = _planted(ctx)
        for kind, key in ents:
            t = _numeric_text(_built(ctx.out, kind, key)[0])
            n_texts += 1
            h = S.banned_hits(t)
            if h:
                out_hits.append(f"{kind} {key}: {h[:3]}")
    ok = not src_hits and not out_hits
    return ok, (f"{len(OWNED_SOURCES)} sources: {len(src_hits)} hits {src_hits[:3]}; {n_texts} dossier texts "
                f"(cross-reference blocks are source values, R1): {len(out_hits)} hits {out_hits[:3]}")


def legacy_and_converted(ctx):
    out = _need_out(ctx)
    S = _S()
    from tahoemap import common, schema, surface_parts
    ents, _m = _planted(ctx)
    gene = [k for kind, k in ents if kind == "gene"][0]
    # the fixture as it is (contract 6.2; requests reference--6, tables--3): a section comes from the surface part of
    # its package exactly when source() gives "converted" for its stage on this OUT and surface_parts.section(sid)
    # returns a reader (the part exists and its package has landed); every other section from its legacy reader (an
    # absent optional input: the placeholder, source legacy)
    S._build_cached.cache_clear()
    fixture = _secs(out, "gene", gene)
    src = {s.source for s in fixture if s.sid != "C"}
    conv_sids = sorted({s.sid for s in fixture if s.source == "converted"}, key=lambda x: (x[0], int(x[1:] or 0)))
    src_p = []
    for s in fixture:
        if s.sid == "C":
            continue
        part = S.source(out, s.sid) == "converted" and surface_parts.section(s.sid) is not None
        want = "converted" if part and not s.absent else "legacy"
        if s.source != want:
            src_p.append(f"{s.sid}: {s.source}, want {want}")
    # a surface part (tables) on a frame with the converted gene_dd columns (20-tables 2.2): the dispatch uses it,
    # the rendering prints its q from log10_q_up and its flag_ids as the Flags column
    frame = pd.DataFrame({"dd": [3, 1, 2, 0], "z": [2.0, 4.0, 2.0, np.nan], "z_unscaled": [1.9, 3.8, 2.1, np.nan],
                          "lfc": [0.5, 1.0, 0.5, np.nan], "lfc_W0": [0.4, 0.9, 0.6, np.nan],
                          "log10_q_up": [-3.2, -60.5, -1.0, np.nan], "call": [1, 1, 0, 0],
                          "call_unscaled": [1, 1, 0, 0], "n_lines_up": [3, 9, 1, 0], "n_lines_with_value": [18] * 4,
                          "flag_ids": ["", "dd_gene_vehicle_ref_sign_differs", "", ""]})

    def g3(o, col, n):
        sub = frame[frame["z"] > 0].reset_index(drop=True)
        sec = S._ordered_section("Drug-doses with z > 0, by z descending, then dd", sub, "z", "dd", True,
                                 n.get("drugs"), "tables/gene_dd.parquet")
        S._flag_column(sec, o, ("dd", "col"))
        return sec
    name = surface_parts.part_module("tables")
    mod = types.ModuleType(name)
    mod.__spec__ = importlib.machinery.ModuleSpec(name, None)
    mod.SECTIONS = {"G3": g3}
    old_landed = schema.landed_packages
    old_stamp, old_conv = common.read_stamp, common.is_converted
    old_mod = sys.modules.get(name)
    tstamp = dict(old_stamp(out, "tables") or {})

    def e1e_tables(o, st):
        # an e1e107c tables stamp (contract key, version 7) whatever this OUT's tables stamp is (request tables--3)
        if st == "tables":
            return dict(tstamp, version=S.E1E107C_VERSION["tables"], contract=common.CONTRACT)
        return old_stamp(o, st)
    rule_p = []
    try:
        # the reference of case (a): every tables section from its legacy reader (an e1e107c tables stamp)
        common.read_stamp = e1e_tables
        S._build_cached.cache_clear()
        legacy = _secs(out, "gene", gene)
        sys.modules[name] = mod
        schema.landed_packages = lambda: set(old_landed()) | {"tables"}
        # (a) review F7: the part has landed, but this output's tables stage is the e1e107c one (its stamp carries a
        # contract key, version 7): the legacy reader of this module
        S._build_cached.cache_clear()
        part_legacy = _secs(out, "gene", gene)
        # (b) a stamp written by a converted tables module (version above the e1e107c 7): the part's reader
        common.read_stamp = lambda o, st: (dict(tstamp, version=S.E1E107C_VERSION["tables"] + 1,
                                                contract=common.CONTRACT) if st == "tables" else old_stamp(o, st))
        common.is_converted = lambda m: True if m == "tables" else old_conv(m)
        S._build_cached.cache_clear()
        conv = _secs(out, "gene", gene)
        # (c) the rule of source() for every stage with an e1e107c version, all packages landed and converted
        schema.landed_packages = lambda: set(S.STAGE_PACKAGE.values())
        common.is_converted = lambda m: True
        for st, v in sorted(S.E1E107C_VERSION.items()):
            unit = common.STAGE_DIRS[st] + "/x.parquet"
            for rec, want in (({"contract": common.CONTRACT, "version": v}, "legacy"),
                              ({"contract": common.CONTRACT, "version": v + 1}, "converted"),
                              ({"version": v + 1}, "legacy")):
                common.read_stamp = lambda o, s_, r=rec, st_=st: r if s_ == st_ else old_stamp(o, s_)
                got = S.source(out, unit)
                if got != want:
                    rule_p.append(f"{st} stamp {rec}: {got}, want {want}")
    finally:
        schema.landed_packages = old_landed
        common.read_stamp, common.is_converted = old_stamp, old_conv
        if old_mod is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = old_mod
        S._build_cached.cache_clear()
    p3 = [s for s in part_legacy if s.sid == "G3"][0]
    c3 = [s for s in conv if s.sid == "G3"][0]
    l3 = [s for s in legacy if s.sid == "G3"][0]
    text = S.to_markdown([c3])
    titles_equal = [s.title for s in conv] == [s.title for s in legacy]
    legacy_kept = l3.source == "legacy" and p3.source == "legacy" and p3.rows.equals(l3.rows)
    ok = (not src_p and c3.source == "converted" and titles_equal and legacy_kept
          and c3.rows["dd"].tolist() == [1, 2, 3] and "q_up" in text and "3e-61" in text
          and "dd_gene_vehicle_ref_sign_differs" in text and c3.title == l3.title and not rule_p)
    return ok, (f"fixture: sources {sorted(src)} ({len(fixture)} sections), converted {conv_sids}, "
                f"{len(src_p)} sections against source() and the landed parts {src_p[:3]}; toy part landed with an "
                f"e1e107c tables stamp: G3 source {p3.source}, rows equal to the legacy reader {legacy_kept}; with a "
                f"converted stamp: G3 source {c3.source}, rows {c3.rows['dd'].tolist()}, titles equal {titles_equal}, "
                f"q text {'3e-61' in text}, flag id shown {'dd_gene_vehicle_ref_sign_differs' in text}; source() "
                f"rule over {len(S.E1E107C_VERSION)} stages: {len(rule_p)} problems {rule_p[:3]}")


def _toy_out(tmp, drop=()):
    """A small OUT in the legacy layout (atlas/effects/genes.csv with 6 tokens and 1 module column, drugdose.csv with
    4 drug-doses) holding every converted dd x gene array of 10-core 3.10 (corrected and twins) except `drop`, and the
    converted embed/gene_vectors.npy and embed/component_gene_rank.npy. Nothing of the fixture is touched."""
    E = os.path.join(tmp, "atlas", "effects")
    os.makedirs(E)
    os.makedirs(os.path.join(tmp, "stages"))
    os.makedirs(os.path.join(tmp, "embed"))
    G, D = 6, 4
    pd.DataFrame({"col": range(G + 1), "kind": ["gene"] * G + ["module"], "token": list(range(G)) + [-1],
                  "symbol": [f"T{i}" for i in range(G)] + ["MOD"], "label": [f"T{i}" for i in range(G)] + ["MOD"]}
                 ).to_csv(os.path.join(E, "genes.csv"), index=False)
    pd.DataFrame({"drug": ["A", "A", "B", "B"], "dose": [1, 2, 1, 2], "conc": [1.0, 2.0, 1.0, 2.0]}).to_csv(
        os.path.join(E, "drugdose.csv"), index=False)
    rng = np.random.default_rng(3)
    z = np.array([[3.0, -2.0, 1.0, -4.0, 2.0, 0.0, 9.0], [-1.0, 2.5, -3.0, 1.5, 0.5, -0.5, -9.0],
                  [2.0, 2.0, -2.0, -2.0, 1.0, -1.0, 9.0], [1.0, -1.0, 4.0, -4.0, 3.0, -3.0, 9.0]], dtype=np.float32)
    arrs = {"DD_z": z}
    for nm in ("DD_z_unscaled", "DD_lfc", "DD_lfc_W0", "DD_lfc_raw"):
        arrs[nm] = (z * 0.9 + rng.standard_normal(z.shape)).astype(np.float32)
    for nm in ("DD_log10_qup", "DD_log10_qup_unscaled", "DD_log10_qdn", "DD_log10_qdn_unscaled"):
        arrs[nm] = (-np.abs(rng.standard_normal(z.shape)) * 3).astype(np.float32)
    arrs["DD_call"] = np.sign(z).astype(np.int8)
    arrs["DD_call_unscaled"] = np.sign(z).astype(np.int8)
    for nm, a in arrs.items():
        if nm not in drop:
            np.save(os.path.join(E, nm + ".npy"), a)
    gv = rng.standard_normal((G, 3)).astype(np.float32)
    gv[2, 1] = gv[4, 1]                     # a tie in component 1 (order by col)
    rank = np.zeros((G, 3), dtype=np.int32)
    for j in range(3):
        o = np.lexsort((np.arange(G), -gv[:, j].astype(np.float64)))
        rank[o, j] = np.arange(1, G + 1)
    np.save(os.path.join(tmp, "embed", "gene_vectors.npy"), gv)
    np.save(os.path.join(tmp, "embed", "component_gene_rank.npy"), rank)
    return arrs, gv, rank


def twins_beside(ctx):
    """Review F2 (D1, R9): in P1/P2 and G3/G4 every corrected column read from the atlas/effects arrays has its twin
    in the next column when the twin array exists (z / z_unscaled, lfc / lfc_W0 / lfc_raw, log10_q_* /
    log10_q_*_unscaled, call / call_unscaled), its values equal the array cells, and an absent twin array is named
    in the note; the module column of a legacy genes.csv is not listed (F1)."""
    S = _S()
    p, n_pairs = [], 0
    for drop in ((), ("DD_lfc_raw", "DD_log10_qup_unscaled")):
        tmp = tempfile.mkdtemp(prefix="tm_surf_twins_")
        try:
            arrs, _gv, _rk = _toy_out(tmp, drop)
            secs = [("P1", S._p_side(tmp, 0, S.N_DOSSIER, +1), 0, None), ("P2", S._p_side(tmp, 1, S.N_DOSSIER, -1),
                                                                         1, None),
                    ("G3", S._gene_dd_side(tmp, 2, S.N_DOSSIER, +1), None, 2),
                    ("G4", S._gene_dd_side(tmp, 3, S.N_DOSSIER, -1), None, 3)]
            for sid, sec, dd, col in secs:
                cols = list(sec.rows.columns)
                for a, b in S.DD_TWINS:
                    arr_b = dict(S._DD_ARRAYS).get(b)
                    if a not in cols:
                        continue
                    if arr_b in arrs and arr_b not in drop:
                        n_pairs += 1
                        if b not in cols or cols.index(b) != cols.index(a) + 1:
                            p.append(f"{sid} drop {drop}: {b} not beside {a} ({cols})")
                            continue
                        keyc = "col" if dd is not None else "dd"
                        for k, v in zip(sec.rows[keyc].tolist(), sec.rows[b].tolist()):
                            src = arrs[arr_b][dd, int(k)] if dd is not None else arrs[arr_b][int(k), col]
                            if not _f32_equal(S.json_value(v), src):
                                p.append(f"{sid}: {b} at {keyc} {k} {v} != {src}")
                    elif arr_b in drop and arr_b not in sec.note:
                        p.append(f"{sid}: absent {arr_b} not named in the note")
                if dd is not None and 6 in sec.rows["col"].tolist():
                    p.append(f"{sid}: the module column 6 is listed")
                disp = list(S._display_frame(sec.rows).columns)
                for c in [c for c in cols if c.startswith("log10_q")]:
                    q = "q" + c[len("log10_q"):]
                    if q not in disp or disp.index(q) != disp.index(c) + 1:
                        p.append(f"{sid}: q text {q} not after {c} in {disp}")
            if "columns of kind module (cols 6" not in secs[0][1].note:
                p.append(f"P1 note does not name the module column: {secs[0][1].note!r}")
        finally:
            S._ctx_cached.cache_clear()
            shutil.rmtree(tmp, ignore_errors=True)
    return not p and n_pairs > 0, f"{n_pairs} twin pairs checked on a toy output (all twins, two dropped); " \
                                  f"{len(p)} problems {p[:3]}"


def line_lists(ctx):
    """Review F3: L3 prints the e1e107c conditions as counts (recomputed here from the files); L7 lists, for every
    component shown, its tokens by gene_vectors[:, j] descending and ascending, then col, first n with k of N (legacy:
    N = tokens of embed/included_cols; converted: component_gene_rank shown as stored over every token, N = G, path
    embed/component_gene_rank.npy, on the fixture as on the toy output: request space--6)."""
    out = _need_out(ctx)
    S = _S()
    from tahoemap import common
    ents, _m = _planted(ctx)
    lines = [k for kind, k in ents if kind == "line"][:3]
    tok = S._genes(out)["col"].to_numpy(dtype=np.int64)
    le = pd.read_parquet(os.path.join(out, "tables", "line_effects.parquet"), columns=["col", "line", "baseline_cpm"])
    L = len(S._lines(out))
    b = np.full((int(tok.max()) + 1, L), np.nan)
    b[le["col"].to_numpy(), le["line"].to_numpy()] = le["baseline_cpm"].to_numpy(dtype=np.float32)
    b = b[tok]
    g = S._genes(out)
    # the dossier's rule: the e1e107c count where the gene table holds n_lines_expressing (legacy outputs), else the
    # note "not in this output" (core's converted genes.parquet; the legacy genes.csv count is flag-derived and not
    # read: request amend-r2--1)
    nexp = g["n_lines_expressing"].to_numpy(dtype=np.float64) if "n_lines_expressing" in g.columns else None
    gv_path = os.path.join(out, "embed", "gene_vectors.npy")
    gv = np.load(gv_path, mmap_mode="r")
    rk_path = os.path.join(out, "embed", "component_gene_rank.npy")
    conv = S.source(out, "embed/gene_vectors.npy") == "converted"
    rk = np.load(rk_path, mmap_mode="r") if conv and os.path.exists(rk_path) else None
    inc = tok if conv else np.intersect1d(np.load(os.path.join(out, "embed", "included_cols.npy")), tok)
    want_path = "embed/component_gene_rank.npy" if conv else "embed/gene_vectors.npy"
    p, n_comp = [], 0
    try:
        for line in lines:
            secs = _secs(out, "line", line)
            lg = np.log2(b + 1.0)
            med = np.nanmedian(np.delete(lg, line, axis=1), axis=1)
            spec = lg[:, line] - med
            a = med >= np.log2(21)
            if nexp is not None:
                e = nexp >= 0.5 * L
                want = (f"median_other_log2 >= log2(21): {int(a.sum()):,}; n_lines_expressing >= 0.5 x {L} lines: "
                        f"{int(e.sum()):,}; both: {int((a & e).sum()):,}; both and spec < -1: "
                        f"{int((a & e & (spec < -1)).sum()):,}")
            else:
                want = (f"median_other_log2 >= log2(21): {int(a.sum()):,}; n_lines_expressing: not in this output; "
                        f"spec < -1 and the first: {int((a & (spec < -1)).sum()):,}")
            l3 = [s for s in secs if s.sid == "L3"][0]
            if want not in l3.note:
                p.append(f"line {line} L3 note {l3.note!r} lacks {want!r}")
            l2 = [s for s in secs if s.sid == "L2"][0]
            got = l2.rows["spec"].to_numpy(dtype=np.float64)
            o = np.lexsort((tok, -np.where(np.isnan(spec), -np.inf, spec)))[: len(got)]
            if not np.array_equal(got, spec[o]) or l2.rows["col"].tolist() != tok[o].tolist():
                p.append(f"line {line} L2 rows differ from the recomputed spec order")
            comps = [s for s in secs if s.sid == "L7" and s.title.startswith("Components")]
            shown = list(dict.fromkeys(int(j) for s in comps for j in s.rows["j"].tolist()))
            toks = [s for s in secs if s.sid == "L7" and s.title.startswith("Tokens of component")]
            if len(toks) != 2 * len(shown):
                p.append(f"line {line}: {len(toks)} token sections for {len(shown)} components shown")
            for s in toks:
                j = int(s.title.split()[3].rstrip(","))
                desc = "descending" in s.title
                v = np.asarray(gv[inc, j], dtype=np.float64)
                if conv and desc and rk is not None:            # the order of component_gene_rank (1 = largest)
                    o = np.lexsort((inc, np.asarray(rk[inc, j], dtype=np.int64)))
                else:
                    nan = np.isnan(v)
                    o = np.lexsort((inc, np.where(nan, 0.0, -v if desc else v), nan))
                k = min(S.N_DOSSIER["components"], len(inc))
                n_comp += 1
                if s.rows["col"].tolist() != inc[o][:k].tolist() or s.n_total != len(inc) or s.k != k:
                    p.append(f"line {line} component {j} {'desc' if desc else 'asc'}: cols "
                             f"{s.rows['col'].tolist()} k {s.k} of {s.n_total}; want {inc[o][:k].tolist()} of "
                             f"{len(inc)}")
                if s.path != want_path or "symbol" not in s.rows.columns:
                    p.append(f"line {line} component {j}: path {s.path} (want {want_path}), columns "
                             f"{list(s.rows.columns)}")
                if conv and (rk is None or "component_gene_rank" not in s.rows.columns or
                             s.rows["component_gene_rank"].tolist() != np.asarray(rk[inc[o][:k], j]).tolist()):
                    p.append(f"line {line} component {j}: component_gene_rank not shown as stored")
    finally:
        common.close_memmap(gv)
        del gv
        if rk is not None:
            common.close_memmap(rk)
            del rk
    # the converted array: component_gene_rank as stored, over every token
    tmp = tempfile.mkdtemp(prefix="tm_surf_comp_")
    try:
        _arrs, tgv, rk = _toy_out(tmp)
        for j in range(3):
            sd, sa = S._component_tokens(tmp, j, {"components": None})
            o = np.argsort(rk[:, j], kind="stable")
            asc = np.lexsort((np.arange(len(tgv)), tgv[:, j].astype(np.float64)))
            if sd.rows["col"].tolist() != o.tolist() or sd.rows["component_gene_rank"].tolist() != \
                    rk[o, j].tolist() or sa.rows["col"].tolist() != asc.tolist():
                p.append(f"toy component {j}: desc {sd.rows['col'].tolist()} asc {sa.rows['col'].tolist()}, "
                         f"rank order {o.tolist()}")
            if sd.path != "embed/component_gene_rank.npy" or sd.n_total != 6:
                p.append(f"toy component {j}: path {sd.path} N {sd.n_total}")
    finally:
        S._ctx_cached.cache_clear()
        shutil.rmtree(tmp, ignore_errors=True)
    return not p and n_comp > 0, (f"{len(lines)} lines: L3 counts and L2 order recomputed; {n_comp} component token "
                                  f"lists ({'converted: every token' if conv else 'legacy: included tokens'}, N "
                                  f"{len(inc)}, {want_path}) and a toy component_gene_rank; {len(p)} problems {p[:3]}")


def notes(ctx):
    """Review F5, F6: G7 prints min_responsive and min_active of embed/info.json; G8 names relations/fdr_curve.csv
    with its row count; a module-0 token prints the recorded smallest module size, never 'None'; D1 of a legacy
    output shows no column of the e1e107c embed/drugs row (one dose per drug) and names its dd; the module docstring
    lists every section of every KIND with its order, list size and the k-of-N rule."""
    out = _need_out(ctx)
    S = _S()
    p = []
    ents, _m = _planted(ctx)
    gene = [k for kind, k in ents if kind == "gene"][0]
    secs = _secs(out, "gene", gene)
    emb = json.load(open(os.path.join(out, "embed", "info.json"), encoding="utf-8"))
    g7 = [s for s in secs if s.sid == "G7"][0]
    for k in ("min_responsive", "min_active"):
        v = (emb.get("options") or {}).get(k, (emb.get("parameters") or {}).get(k, emb.get(k)))
        if f"{k} = {v}" not in g7.note:
            p.append(f"G7 note lacks {k} = {v}: {g7.note!r}")
    g8 = [s for s in secs if s.sid == "G8"][0]
    fc = os.path.join(out, "relations", "fdr_curve.csv")
    if os.path.exists(fc) and f"relations/fdr_curve.csv: {len(pd.read_csv(fc)):,} rows" not in g8.note:
        p.append(f"G8 note lacks the FDR curve: {g8.note!r}")
    nodes = pd.read_parquet(os.path.join(out, "graph", "nodes.parquet"), columns=["col", "module"])
    m0 = nodes.loc[nodes["module"] == 0, "col"].tolist()
    if m0:
        g9 = [s for s in _secs(out, "gene", int(m0[0])) if s.sid == "G9"][0]
        ginfo = json.load(open(os.path.join(out, "graph", "info.json"), encoding="utf-8"))
        mm = next((v for k in ("min_module_size", "MIN_MODULE", "min_module")       # as surfaces._min_module
                   for v in ((ginfo.get("parameters") or {}).get(k), ginfo.get(k)) if v is not None), None)
        if "None" in g9.absent or f"at least {mm} tokens" not in g9.absent:
            p.append(f"G9 of module-0 col {m0[0]}: {g9.absent!r} (graph/info.json {mm})")
    drug = [k for kind, k in ents if kind == "drug"][0]
    d1 = [s for s in _secs(out, "drug", drug) if s.sid == "D1"][0]
    ed = os.path.join(out, "embed", "drugs.parquet")
    if os.path.exists(ed) and "drug_rank" not in pd.read_parquet(ed).columns:
        if any(c in d1.rows.columns for c in ("n_sig_genes", "embed_n_sig_genes", "embed_dd")):
            p.append(f"D1 shows the e1e107c embed/drugs row: {list(d1.rows.columns)}")
        if "embed/drugs.parquet not shown" not in d1.note or ", dd " not in d1.note:
            p.append(f"D1 note: {d1.note!r}")
    doc = S.__doc__ or ""
    sids = ["G%d" % i for i in range(1, 11)] + ["D1", "D2"] + ["P%d" % i for i in range(1, 8)] + \
        ["L%d" % i for i in range(1, 8)]
    miss = [x for x in sids if not re.search(rf"(?m)^  {x}\b", doc)]
    heads = ("gene (gene_sections", "drug (drug_sections", "dd (dd_sections", "line (line_sections")
    if miss or "k-of-N rule" not in doc or not all(h in doc for h in heads):
        p.append(f"docstring: sections missing {miss}")
    for k in ("drugs: 12", "top_genes: 25", "baseline_hi: 25", "components: 5", "partners: 25"):
        if k not in doc:
            p.append(f"docstring lacks the list size {k!r}")
    return not p, f"G7, G8, G9 (module 0), D1 notes and the per-KIND docstring: {len(p)} problems {p[:3]}"


WIDE = {"G": 62713, "L": 50, "D": 60, "TOP": 10, "K": 32}     # REAL_DIMS tokens and lines; few drug-doses (disk)
PEAK_GB = 0.4                                                 # 70-surfaces 2.5: peak below 0.4 GB for every kind
DOSSIER_S = 10.0                                              # 70-surfaces 2.5: time below 10 s


def _synth_wide(tmp, G, L, D, TOP, K):
    """An output in the legacy layout at real token and line width (3 module columns after the G tokens, as at
    e1e107c): atlas/effects genes.csv, drugdose.csv, DD_z / DD_lfc / DD_qup / DD_qdn (D x (G + 3) float32), tables
    lines, line_effects (G x L rows in row groups of 256 tokens), drug_line_top (G x 2 x TOP rows), drug_line_response,
    embed line_response_vectors, gene_vectors (80 % of the tokens in included_cols). About 0.12 GB on disk."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    rng = np.random.default_rng(7)
    E, T, Em = (os.path.join(tmp, *x) for x in (("atlas", "effects"), ("tables",), ("embed",)))
    for d in (E, T, Em, os.path.join(tmp, "stages")):
        os.makedirs(d, exist_ok=True)
    GA = G + 3
    pd.DataFrame({"col": np.arange(GA), "kind": ["gene"] * G + ["module"] * 3,
                  "token": np.r_[np.arange(G), [-1, -1, -1]], "symbol": [f"S{i}" for i in range(GA)],
                  "label": [f"S{i}" for i in range(GA)], "pooled_cpm": rng.random(GA) * 100,
                  "median_line_cpm": rng.random(GA) * 100, "n_lines_expressing": rng.integers(0, L + 1, GA)}
                 ).to_csv(os.path.join(E, "genes.csv"), index=False)
    nd = D // 3
    pd.DataFrame({"drug": np.repeat([f"C{i:03d}" for i in range(nd)], 3), "dose": np.tile([0.05, 0.5, 5.0], nd),
                  "conc": np.tile([0.05, 0.5, 5.0], nd)}).to_csv(os.path.join(E, "drugdose.csv"), index=False)
    pd.DataFrame({"line": np.arange(L), "cell_line_id": [f"CVCL_{i:04d}" for i in range(L)],
                  "cell_name": [f"L{i}" for i in range(L)]}).to_parquet(os.path.join(T, "lines.parquet"))
    for nm in ("DD_z", "DD_lfc", "DD_qup", "DD_qdn"):
        np.save(os.path.join(E, nm + ".npy"), rng.standard_normal((nd * 3, GA), dtype=np.float32))
    w = None
    try:
        for s in range(0, G, 256):
            g = np.arange(s, min(G, s + 256), dtype=np.int32)
            n = len(g) * L
            t = pa.table({"col": np.repeat(g, L), "line": np.tile(np.arange(L, dtype=np.int16), len(g)),
                          "baseline_cpm": (rng.random(n) * 50).astype(np.float32), "expressed": rng.random(n) < 0.8,
                          "n_dd_up": rng.integers(0, 9, n).astype(np.int16),
                          "n_dd_down": rng.integers(0, 9, n).astype(np.int16),
                          "best_up_dd": rng.integers(0, D, n).astype(np.int32),
                          "best_up_z": rng.random(n).astype(np.float32)})
            if w is None:
                w = pq.ParquetWriter(os.path.join(T, "line_effects.parquet"), t.schema)
            w.write_table(t)
    finally:
        if w is not None:
            w.close()
    w = None
    try:
        for s in range(0, G, 4096):
            g = np.arange(s, min(G, s + 4096), dtype=np.int32)
            n = len(g) * 2 * TOP
            t = pa.table({"col": np.repeat(g, 2 * TOP), "direction": np.tile(np.repeat(["up", "down"], TOP), len(g)),
                          "rank": np.tile(np.arange(1, TOP + 1, dtype=np.int16), 2 * len(g)),
                          "dd": rng.integers(0, D, n).astype(np.int32), "line": rng.integers(0, L, n).astype(np.int16),
                          "lfc": rng.standard_normal(n, dtype=np.float32),
                          "z": rng.standard_normal(n, dtype=np.float32) * 4,
                          "pooled_lfc": rng.standard_normal(n, dtype=np.float32),
                          "pooled_z": rng.standard_normal(n, dtype=np.float32)})
            if w is None:
                w = pq.ParquetWriter(os.path.join(T, "drug_line_top.parquet"), t.schema)
            w.write_table(t, row_group_size=256 * 2 * TOP)
    finally:
        if w is not None:
            w.close()
    m = D * L
    pd.DataFrame({"dd": np.repeat(np.arange(D), L), "line": np.tile(np.arange(L), D), "measured": True,
                  "n_genes": rng.integers(0, 100, m), "sel_z": rng.standard_normal(m),
                  "abundance_z": rng.standard_normal(m), "log2_rel_abundance": rng.standard_normal(m),
                  "response_strength": rng.random(m)}).to_parquet(os.path.join(T, "drug_line_response.parquet"))
    np.save(os.path.join(Em, "line_response_vectors.npy"), rng.standard_normal((L, K)).astype(np.float32))
    gv = rng.standard_normal((G, K)).astype(np.float32)
    inc = np.flatnonzero(rng.random(G) < 0.8)
    gv[np.setdiff1d(np.arange(G), inc)] = np.nan
    np.save(os.path.join(Em, "gene_vectors.npy"), gv)
    np.save(os.path.join(Em, "included_cols.npy"), inc.astype(np.int64))
    with open(os.path.join(tmp, "stages", "effects.json"), "w", encoding="utf-8") as fh:
        json.dump({"stage": "effects", "version": 3, "contract": "2.0.0", "options": {}}, fh)


def peak_real_width(ctx):
    """Review F4 (70-surfaces 2.5): on an output in the legacy layout at real width (G = 62,713 tokens, L = 50 lines),
    the dossier of every kind peaks below 0.4 GB and runs below 10 s (peak of the child process, measured by the
    harness; the import of the package alone is about 0.17 GB)."""
    tmp = tempfile.mkdtemp(prefix="tm_surf_wide_")
    res, p = [], []
    try:
        t0 = time.time()
        _synth_wide(tmp, **WIDE)
        made = time.time() - t0
        env = dict(os.environ)
        env["PYTHONPATH"] = REPO + os.pathsep + env.get("PYTHONPATH", "")
        for kind, name in (("line", "line:3"), ("gene", "col:7"), ("dd", "dd:5"), ("drug", "drug:1")):
            info = H.run_streamed([sys.executable, "-m", "tahoemap", "dossier", kind, name, "--out", tmp],
                                  os.path.join(tmp, f"{kind}.log"), env=env, cwd=REPO)
            gb = None if info.peak_rss_bytes is None else info.peak_rss_bytes / 1e9
            res.append(f"{kind} {'n/a' if gb is None else f'{gb:.3f}'} GB {info.seconds:.1f} s")
            if info.code != 0 or info.seconds >= DOSSIER_S or (gb is not None and gb >= PEAK_GB):
                with open(os.path.join(tmp, f"{kind}.log"), encoding="utf-8", errors="replace") as fh:
                    tail = fh.read()[-300:]
                p.append(f"{kind} {name}: exit {info.code}, {info.seconds:.1f} s, peak {gb} GB {tail!r}")
            if gb is None:
                raise H.Skip(f"no peak measurement on this platform ({info.peak_how}); {res}")
    finally:
        H.remove_tree(tmp)
    return not p, (f"G = {WIDE['G']:,}, L = {WIDE['L']}, D = {WIDE['D']} (written in {made:.0f} s): {'; '.join(res)} "
                   f"(bounds {PEAK_GB} GB, {DOSSIER_S:g} s); {len(p)} problems {p[:2]}")


def comparisons(ctx):
    from tahoemap import common
    if not common.module_exists("comparisons_view"):
        raise H.Skip("comparisons has not landed (tahoemap/comparisons_view.py absent; round 5): the dossier prints "
                     "'0 of 0 rows: comparisons not available'")
    out = _need_out(ctx)
    S = _S()
    CV = importlib.import_module("tahoemap.comparisons_view")
    ents, _m = _planted(ctx)
    gene = [k for kind, k in ents if kind == "gene"][0]
    lines = S.comparisons_section(out, "gene", gene, S.N_DOSSIER["comparisons"])
    if CV.load(out) is None:
        return lines == ["0 of 0 rows: comparisons not run"], f"comparisons not run: {lines}"
    want = CV.dossier_section(out, "gene", gene, S.N_DOSSIER["comparisons"])
    want = [str(x) for x in (want if isinstance(want, (list, tuple)) else str(want).splitlines())]
    return lines == want, f"{len(lines)} lines equal to CV.dossier_section: {lines == want}"


def _tree_state(out):
    res = {}
    for dp, dirs, files in os.walk(out):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(dp, f)
            st = os.stat(p)
            res[os.path.relpath(p, out)] = (st.st_size, st.st_mtime_ns)
    return hashlib.sha256(json.dumps(sorted(res.items())).encode()).hexdigest(), len(res)


def _cli(argv):
    import subprocess
    env = dict(os.environ)
    env["PYTHONPATH"] = REPO + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run([sys.executable, "-m", "tahoemap", *argv], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=REPO, env=env, timeout=600)


def writes_nothing(ctx):
    out = _need_out(ctx)
    ents, _m = _planted(ctx)
    pick = {}
    for kind, key in ents:
        pick.setdefault(kind, key)
    h0, n0 = _tree_state(out)
    codes = []
    for kind, key in sorted(pick.items()):
        for extra in ([], ["--json"]):
            r = _cli(["dossier", kind, f"{FORM[kind]}:{key}", *extra, "--out", out])
            codes.append(r.returncode)
    r = _cli(["dossier", "gene", "no-such-token-name", "--out", out])
    h1, n1 = _tree_state(out)
    ok = h0 == h1 and all(c == 0 for c in codes) and r.returncode == 1
    return ok, (f"{len(codes)} commands, exit codes {codes}; unknown name exit {r.returncode}; {n0} paths, tree "
                f"{'unchanged' if h0 == h1 else 'CHANGED'}")


def _review_absent() -> bool:
    """tahoemap/review/ absent; a folder holding only __pycache__ counts as absent (contract 1.10)."""
    root = os.path.join(REPO, "tahoemap", "review")
    if not os.path.isdir(root):
        return True
    return not any(fs for dp, _d, fs in os.walk(root) if "__pycache__" not in dp.replace("\\", "/").split("/"))


def review_remainder_imports(ctx):
    from tahoemap import schema
    if "vault" in schema.landed_packages():
        # vault deleted the remainder in round 6 (REVIEW-DATA-DOCS-01, -10, -15, VAULT-03; request vault--4)
        import test_contract as TC
        st, det = TC.c_imports_resolve()
        hits = [x for x in re.split(r"; ", det) if "tahoemap/review/" in x.replace("\\", "/")]
        absent = _review_absent()
        return absent and not hits, (f"vault landed: tahoemap/review/ {'absent' if absent else 'PRESENT'}; "
                                     f"imports_resolve {st}, {len(hits)} hits under tahoemap/review/"
                                     + (f": {hits[:5]}" if hits else ""))
    mods = []
    for m in ("tahoemap.review", "tahoemap.review.tools", "tahoemap.review.verify"):
        importlib.import_module(m)
        mods.append(m)
    gone = [f for f in ("dossier", "runner", "fake", "keys", "history", "definitions")
            if os.path.exists(os.path.join(REPO, "tahoemap", "review", f + ".py"))]
    folders = [d for d in ("agents", "skills") if os.path.isdir(os.path.join(REPO, "tahoemap", "review", d))
               and any(fs for dp, _d, fs in os.walk(os.path.join(REPO, "tahoemap", "review", d))
                       if os.path.basename(dp) != "__pycache__")]
    import test_contract as TC
    st, det = TC.c_imports_resolve()
    review_fail = [x for x in re.split(r"; ", det) if "tahoemap/review/" in x] if st == "FAIL" else []
    legacy_701 = st == "LEGACY" and "tahoemap/review/tools.py:701" in det
    ok = not gone and not folders and legacy_701 and not review_fail
    if not ok and not gone and not folders and st == "FAIL" and "tahoemap/review/tools.py:701" in det:
        return False, (f"request-caused (surfaces-base--2, contract): imports_resolve {st}: {det[:400]}; the three "
                       f"modules import: {mods}")
    return ok, (f"{len(mods)} modules import; deleted files present {gone}, folders {folders}; imports_resolve "
                f"{st}: {det[:300]}")


def cellosaurus_link(ctx):
    out = _need_out(ctx)
    S = _S()
    lines = S._lines(out)
    with_id = lines[lines["cellosaurus_id"].astype(str).str.match(S.CELLOSAURUS_RE)]
    if with_id.empty:
        raise H.Skip("no line of the fixture has a Cellosaurus id")
    p = []
    for _i, r in with_id.head(3).iterrows():
        t = _build(out, "line", int(r["line"])).text
        url = f"https://www.cellosaurus.org/{r['cellosaurus_id']}"
        if url not in t:
            p.append(f"line {r['line']}: no {url}")
    # a line without an id prints no link
    old = S._lines
    fake = lines.copy()
    fake["cellosaurus_id"] = ""
    S._lines = lambda o: fake
    try:
        sec = S._l1(out, int(with_id["line"].iloc[0]), S.N_DOSSIER)
    finally:
        S._lines = old
    if "cellosaurus.org" in sec.note:
        p.append("a line without an id prints a link")
    return not p, f"{min(3, len(with_id))} lines with an id; {len(p)} problems {p}"


def cache_invalidation(ctx):
    out = _need_out(ctx)
    S = _S()
    tmp = tempfile.mkdtemp(prefix="tm_surf_cache_")
    try:
        o = os.path.join(tmp, "out")
        os.makedirs(o)
        for name in os.listdir(out):
            src = os.path.join(out, name)
            if name in ("tables", "stages"):
                shutil.copytree(src, os.path.join(o, name))
            elif name in ("atlas", "embed", "graph", "relations", "reference"):
                shutil.copytree(src, os.path.join(o, name), ignore=shutil.ignore_patterns("pseudobulk", "*.tmp"))
        rel = os.path.join(o, "tables", "drug_line_response.parquet")
        line = 0
        before = S.build(o, "line", f"line:{line}").text
        t = pd.read_parquet(rel)
        i = t.index[t["line"] == line][0]
        t.loc[i, "abundance_z"] = -987654.0
        tmp_p = rel + ".tmp"
        t.to_parquet(tmp_p, index=False)
        os.replace(tmp_p, rel)
        same_stamps = S.build(o, "line", f"line:{line}").text
        st = os.path.join(o, "stages", "tables.json")
        with open(st, encoding="utf-8") as fh:
            rec = json.load(fh)
        rec["finished"] = str(rec.get("finished", "")) + " "
        with open(st, "w", encoding="utf-8") as fh:
            json.dump(rec, fh)
        ns = os.stat(st).st_mtime_ns
        os.utime(st, ns=(ns + 10 ** 9, ns + 10 ** 9))
        after = S.build(o, "line", f"line:{line}").text
        ok = "-987654" not in before and same_stamps == before and "-987654" in after
        return ok, (f"before: value absent {'-987654' not in before}; table rewritten, stamps unchanged: cached text "
                    f"{same_stamps == before}; stamp rewritten: new value read {'-987654' in after}")
    finally:
        S._build_cached.cache_clear()
        shutil.rmtree(tmp, ignore_errors=True)


def _pair_sets(out, level):
    """{(k0, k1): set(ids)} of every registry flag whose key columns are `level` (flags.read_set)."""
    from tahoemap import flags
    reg = flags.registry()
    res = {}
    for fid in sorted(reg):
        try:
            kc = tuple(flags.key_columns(reg[fid].level))
        except Exception:  # noqa: BLE001 - a flag of a part without a folder
            continue
        if kc != tuple(level):
            continue
        try:
            df = flags.read_set(out, fid)
        except (FileNotFoundError, KeyError, OSError):
            continue
        for a, b in zip(df[kc[0]].astype(np.int64).tolist(), df[kc[1]].astype(np.int64).tolist()):
            res.setdefault((a, b), set()).add(fid)
    return res


def _stored_pair_ids(out, rel, a, b):
    import pyarrow.parquet as pq
    p = os.path.join(out, *rel.split("/"))
    if not os.path.exists(p) or "flag_ids" not in pq.read_schema(p).names:
        return {}
    t = pd.read_parquet(p, columns=[a, b, "flag_ids"])
    t = t[t["flag_ids"].astype(str).str.len() > 0]
    return {(int(x), int(y)): {i.strip() for i in re.split(r"[;,]", str(v)) if i.strip()}
            for x, y, v in zip(t[a], t[b], t["flag_ids"])}


def pair_flags(ctx):
    """Request vault--6 (R5; brief 1 'rather alert'): every shown P6 row of every drug-dose and every shown G8 row of
    the tokens with a gene-pair flag set (and of the first 40 tokens) shows in Flags exactly its stored flag_ids
    joined with the registry ids at (dd, dd_b) / (col, gene_b) in both orientations."""
    out = _need_out(ctx)
    S = _S()
    n = S.N_DOSSIER
    bad, per, n_ids = [], {"P6": 0, "G8": 0}, 0
    for sid, fn, level, rel, sa, sb, keys_ in (
            ("P6", S._p6, ("dd", "dd_b"), "embed/drug_similarity.parquet", "dd", "other_dd", None),
            ("G8", S._g8, ("col", "gene_b"), "relations/gene_relations.parquet", "col_a", "col_b", None)):
        if not os.path.exists(os.path.join(out, *rel.split("/"))):
            continue
        reg = _pair_sets(out, level)
        stored = _stored_pair_ids(out, rel, sa, sb)
        ks = pd.read_parquet(os.path.join(out, *rel.split("/")), columns=[sa])[sa].astype(np.int64)
        all_keys = sorted(set(ks.tolist()))
        if sid == "P6":
            keys_ = all_keys
        else:
            flagged = sorted({k for pair in reg for k in pair} & set(all_keys))
            keys_ = sorted(set(flagged[:200]) | set(all_keys[:40]))
        other = "other_dd" if sid == "P6" else "col_b"
        for key in keys_:
            for sec in S._run(sid, fn, out, key, n):
                if sec.rows is None or not len(sec.rows) or other not in sec.rows.columns:
                    continue
                if "Flags" not in sec.rows.columns:
                    bad.append(f"{sid} of {key}: no Flags column")
                    continue
                for o, cell in zip(sec.rows[other].astype(np.int64).tolist(), sec.rows["Flags"].tolist()):
                    want = stored.get((key, o), set()) | reg.get((key, o), set()) | reg.get((o, key), set())
                    got = {x.strip() for x in str(cell).split(";") if x.strip()}
                    per[sid] += 1
                    n_ids += len(got)
                    if got != want:
                        bad.append(f"{sid} of {key}, row {o}: shown {sorted(got)[:3]}, at its keys {sorted(want)[:3]}")
    detail = f"P6 {per['P6']} rows, G8 {per['G8']} rows, {n_ids} ids shown"
    if not per["P6"] and not per["G8"]:
        raise H.Skip("no P6 or G8 rows in this output")
    return not bad, (detail if not bad else f"{len(bad)} problem(s): " + "; ".join(bad[:5]) + f" ({detail})")


TWINS_PER_KIND = 30


def twins_all_kinds(ctx):
    """Request vault--7 (D1, R9; V-1 of plan/reviews/vault.md): in every non-xref section of the dossiers of the
    planted entities (the first TWINS_PER_KIND keys of every kind), each shown column whose FileSpec (the section's
    path) declares twins the file holds is followed by those twins, in FileSpec order."""
    out = _need_out(ctx)
    S = _S()
    from tahoemap import schema
    planted, _miss = _planted(ctx)
    if not planted:
        raise H.Skip("no planted entity resolved on this output")
    per = {}
    for kind, key in planted:                   # the first TWINS_PER_KIND planted keys of each kind (time)
        per.setdefault(kind, []).append((kind, key))
    planted = [x for kind in sorted(per) for x in sorted(per[kind])[:TWINS_PER_KIND]]
    # twins every FileSpec holding a column declares for it (a column merged from another file, as embed's
    # n_sig_genes in D2, needs only the twins all its files declare; as test_vault._union_twins)
    every = {}
    for sp in schema._merged_parts().specs:
        tws = {}
        for c in sp.columns:
            if c.twin_of:
                tws.setdefault(c.twin_of, set()).add(c.name)
        for c in sp.columns:
            every[c.name] = every.get(c.name, tws.get(c.name, set())) & tws.get(c.name, set())
    specs, bad, n_sec, n_val = {}, {}, 0, 0
    for kind, key in planted:
        for sec in _secs(out, kind, key):
            rel = sec.path
            if sec.xref or not rel or sec.rows is None or not len(sec.rows.columns):
                continue
            if rel not in specs:
                try:
                    cols_spec = schema.spec(rel).columns
                except Exception:  # noqa: BLE001 - a path without a FileSpec (a folder, an array)
                    specs[rel] = {}
                    continue
                p = os.path.join(out, *rel.split("/"))
                have = set(S._columns_of(p)) if os.path.isfile(p) and p.endswith((".parquet", ".csv")) else set()
                tw = {}
                for c in cols_spec:
                    if c.twin_of and c.name in have:
                        tw.setdefault(c.twin_of, []).append(c.name)
                specs[rel] = tw
            tw = specs[rel]
            if not tw:
                continue
            n_sec += 1
            cols = list(sec.rows.columns)
            for i, c in enumerate(cols):
                need = [t for t in tw.get(c, ()) if t in every.get(c, set())]
                if not need:
                    continue
                n_val += 1
                run, j = [], i + 1
                while j < len(cols) and cols[j] in tw[c]:     # the value's twins right after it
                    run.append(cols[j])
                    j += 1
                if any(t not in run for t in need):
                    k = (kind, sec.sid, c)
                    bad[k] = bad.get(k, 0) + 1
    detail = f"{len(planted)} dossiers, {n_sec} sections with declared twins, {n_val} shown values"
    if not bad:
        return True, detail + ", each followed by its twins"
    return False, (f"{len(bad)} (kind, section, value) without their twins after them: "
                   + "; ".join(f"{k[0]} {k[1]} {k[2]} x{v}" for k, v in sorted(bad.items())[:8]) + f" ({detail})")


CHECKS = [kinds, values_exact, planted_responder, orders, caps, no_banned_words, legacy_and_converted, twins_beside,
          line_lists, notes, peak_real_width, comparisons, writes_nothing, review_remainder_imports, cellosaurus_link,
          cache_invalidation, pair_flags, twins_all_kinds]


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
    truth = {}
    if os.path.exists(os.path.join(data, "ground_truth.json")):
        with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
            truth = json.load(fh)
    ctx = H.Ctx(REPO, work, a.seed, data, out if os.path.isdir(os.path.join(out, "stages")) else "", truth, False,
                landed=set(H.landed_packages() or ()))
    t0 = time.time()
    n = {}
    for name, val in run(ctx, set(a.only.split(",")) if a.only else None):
        st, det = H.to_status(f"test_surfaces_rules::{name}", val)
        n[st] = n.get(st, 0) + 1
        H.print_result(H.Result("test_surfaces_rules", f"test_surfaces_rules::{name}", st, det, 0.0,
                                package="surfaces-base"))
    print(f"\ntest_surfaces_rules: {', '.join(f'{v} {k}' for k, v in sorted(n.items()))} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
