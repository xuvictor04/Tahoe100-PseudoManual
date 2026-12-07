#!/usr/bin/env python3
"""test_explorer - checks of the explorer stage (OUT/explorer) on a finished synthetic run (design section 11.1,
items 1-7): exact values, flags, records (drug pages: arrows found by salt base, control sets by whole name;
one `drivers` row per line and gene), completeness, the planted answers, determinism, sizes, and the memory of the
per-line pass (the tensor read in blocks, not mapped).

    python tests/test_explorer.py --out OUT --data DATA [--work DIR] [--keep]

check(out, data, report=None, work=None) runs every check. report: run_tests.py's check(stage, name, fn) (each fn
returns (ok, detail)); without it each result is printed. Returns the list of (name, status, detail). The checks read
OUT/explorer when it exists (else they build it in a copy of OUT); the determinism, size-guard and option checks run
the stage in copies of OUT under --work (default: OUT/../explorer_test_work/run_*, removed at the end unless --keep).
"""

import argparse
import json
import os
import shutil
import sys
import tempfile
import traceback

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)
from tahoemap import common as CM  # noqa: E402

# The real run's dimensions and row counts (the pushed results: stages/*.json and the published tables), for the
# size projection of item 7. Bytes per row of the record tables were measured on the published real tables
# (scratch measurement at the time this test was written: a floor for tables that are near-empty in synthetic data,
# e.g. annotations without network access).
REAL = {"genes": 16643, "columns": 16646, "drugdoses": 1132, "lines": 50, "wells": 1329, "plates": 14,
        "modules": 235, "drugs": 379, "dims": 64,
        "rows": {"tables/line_effects.parquet": 832150, "tables/drug_line_top.parquet": 367475,
                 "relations/gene_relations.parquet": 1507600, "direction/edges.parquet": 102590,
                 "direction/groups.parquet": 5915, "graph/nodes.parquet": 15076, "graph/edges.parquet": 179308,
                 "reference/annotations.parquet": 16643, "reference/gene_sets.parquet": 121626,
                 "reference/string_pairs.parquet": 626218, "tables/drug_effects.parquet": 539607,
                 "validation/novel_edges.csv": 2815, "validation/novel_members.csv": 10000,
                 "tables/genes.parquet": 16643, "embed/genes.parquet": 16643,
                 # tables added by the second wave (tables 5, embed 5, reference 2, direction 5, validate 7): one
                 # row per (drug-dose, line), 50 per drug-dose, one per drug-dose or drug; gene_tests and the
                 # mechanism rows estimated from the synthetic rows per gene / per drug
                 "tables/drug_line_response.parquet": 56600, "embed/drug_similarity.parquet": 56600,
                 "direction/selectivity.parquet": 1132, "reference/drug_annotations.parquet": 379,
                 "reference/drug_mechanisms.parquet": 700, "reference/drug_classes.parquet": 250,
                 "direction/gene_tests.parquet": 100000, "validation/line_controls.csv": 200}}
REAL_BYTES_PER_ROW = {"reference/annotations.parquet": 700.0, "reference/gene_sets.parquet": 12.0,
                      "reference/string_pairs.parquet": 8.0, "validation/novel_edges.csv": 120.0,
                      "validation/novel_members.csv": 80.0}
WEB_PROJECTED_MAX = 0.85e9


def _ex():
    from tahoemap import explorer as E
    return E


class Ctx:
    """The explorer under test and its sources, decoded once."""

    def __init__(self, out, data, work):
        E = _ex()
        self.out, self.data, self.work = out, data, work
        self.E = E
        self.xo = out
        if not os.path.isdir(os.path.join(out, "explorer")):
            self.xo = os.path.join(work, "built")
            _copy_out(out, self.xo)
            E.run(self.xo)
        self.root = os.path.join(self.xo, "explorer")
        self.web, self.dvol = os.path.join(self.root, "web"), os.path.join(self.root, "data")
        self.S = E.Src(self.xo)
        self.stamp = json.load(open(os.path.join(self.xo, "stages", "explorer.json"), encoding="utf-8"))
        self.man = json.load(open(os.path.join(self.root, "manifest.json"), encoding="utf-8"))
        self.truth = json.load(open(os.path.join(data, "ground_truth.json"), encoding="utf-8")) if data else {}
        self._sh = {}
        fx = self.S.fx
        self.DD = {k: np.load(os.path.join(fx, f"DD_{k}.npy")) for k in ("lfc", "z", "qup", "qdn", "poseff")}
        self.gK, self.C, self.D, self.L = self.S.gK, self.S.C, self.S.D, self.S.L
        self.flags = self.shard("web", "d/flags.js")[2]["flags"]
        self.core = self.shard("web", "d/core.js")
        self.sym = {s: i for i, s in enumerate(self.S.ix["genes"]["symbol"].astype(str)) if i < self.gK}

    def files(self, vol, prefix=""):
        root = self.web if vol == "web" else (self.dvol if vol == "data" else os.path.join(self.root, vol))
        out = []
        for r, _d, fs in os.walk(root):
            for f in fs:
                rel = os.path.relpath(os.path.join(r, f), root).replace(os.sep, "/")
                if rel.startswith(prefix) and rel.endswith(".js") and rel not in ("d/hosts.js", "probe.js", "app.js"):
                    out.append(rel)
        return sorted(out)

    def shard(self, vol, rel, cache=True):
        key = (vol, rel)
        if key in self._sh:
            return self._sh[key]
        root = self.web if vol == "web" else (self.dvol if vol == "data" else os.path.join(self.root, vol))
        v = self.E.read_shard(os.path.join(root, *rel.split("/")))
        if cache:
            self._sh[key] = v
        return v

    def gene_shard(self, col):
        return self.shard("web", f"d/{self.E.g_id(col // self.E.BUCKET)}.js")


def _copy_out(src, dst, with_explorer=False):
    """A copy of an output folder for a stage run (the big inputs hard-linked when possible; never modified in place:
    the stage writes new files)."""
    if os.path.exists(dst):
        shutil.rmtree(dst)

    def ign(d, names):
        return [n for n in names if os.path.abspath(d) == os.path.abspath(src)
                and n in (("explorer.tmp", "explorer.old") if with_explorer else ("explorer", "explorer.tmp",
                                                                                   "explorer.old"))]

    def cp(s, d):
        try:
            os.link(s, d)
        except OSError:
            shutil.copy2(s, d)
    shutil.copytree(src, dst, ignore=ign, copy_function=cp)
    p = os.path.join(dst, "stages", "explorer.json")
    if not with_explorer and os.path.exists(p):
        os.remove(p)


def _bits(a):
    a = np.ascontiguousarray(a)
    return a.view(f"u{a.dtype.itemsize}") if a.dtype.kind == "f" else a


def _eq_bits(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return a.dtype == b.dtype and a.shape == b.shape and np.array_equal(_bits(a), _bits(b))


# ----------------------------------------------------------------------------- 1. exactness
def t_exact_pooled(c):

    bad, n = [], 0
    G = {k: np.full((c.D, c.C), np.nan, np.float32) for k in ("lfc", "z", "q_up", "q_dn")}
    FLg = np.zeros((c.D, c.C), np.int64)
    for rel in c.files("web", "d/g/"):
        h, a, _t = c.shard("web", rel, cache=False)
        cols = a["cols"].astype(np.int64)
        for k, src in (("lfc", "lfc"), ("z", "z"), ("q_up", "qup"), ("q_dn", "qdn")):
            if not _eq_bits(a[k], np.ascontiguousarray(c.DD[src][:, cols].T)):
                bad.append(f"{rel} {k}")
            G[k][:, cols] = a[k].T
        FLg[:, cols] = a["flag"].T
        n += 1
    for k in G:
        if np.isnan(G[k]).all():
            bad.append(f"{k}: no values")
    P = {k: np.full((c.D, c.C), np.nan, np.float32) for k in G}
    FLp = np.zeros((c.D, c.C), np.int64)
    for rel in c.files("data", "p/"):
        h, a, _t = c.shard("data", rel, cache=False)
        dd = int(h["meta"]["dd"])
        for k, src in (("lfc", "lfc"), ("z", "z"), ("q_up", "qup"), ("q_dn", "qdn"), ("poseff", "poseff")):
            if not _eq_bits(a[k], c.DD[src][dd]):
                bad.append(f"{rel} {k}")
            if k in P:
                P[k][dd] = a[k]
        FLp[dd] = a["flag"]
        n += 1
    agree = all(_eq_bits(G[k], P[k]) for k in G) and np.array_equal(FLg, FLp)
    return (not bad and agree and n == len(c.files("web", "d/g/")) + c.D,
            f"{n} files: g/ and p/ equal DD_lfc / DD_z / DD_qup / DD_qdn (/ DD_poseff) through uint32 views (NaN "
            f"positions included); the two orientations agree: {agree}" + (f"; differing: {bad[:8]}" if bad else ""))


def t_exact_lines(c):
    S = c.S
    DL, DZ = S.npy("tensor/DDL_lfc.npy"), S.npy("tensor/DDL_z.npy")
    W = {k: np.load(os.path.join(S.fx, f"{k}.npy")) for k in ("W1", "W2", "Z")}
    cnt, pu = np.load(S.path("tensor/well_counts.npy")), np.load(os.path.join(S.fx, "posunc.npy"))
    pb = np.load(S.path("tensor/plate_base.npy"))
    small = {k: np.load(os.path.join(S.fx, f"{r}.npy")) for k, r in (("poff", "plate_offset"), ("slot", "slot_median"),
                                                                   ("psg", "plate_scale_gene"))}
    bad, n = [], 0
    for rel in c.files("data", "x/"):
        h, a, _t = c.shard("data", rel, cache=False)
        col = int(h["meta"]["col"])
        exp = {"w1": W["W1"][:, col], "w2": W["W2"][:, col], "wz": W["Z"][:, col], "wpu": pu[:, col].astype(np.uint8),
               "poseff": c.DD["poseff"][:, col], **{k: v[:, col] for k, v in small.items()}}
        if col < c.gK:
            exp.update(lfc=DL[col], z=DZ[col], counts=cnt[:, col], pbase=pb[:, :, col])
        for k, v in exp.items():
            if k not in a or not _eq_bits(a[k], np.ascontiguousarray(v)):
                bad.append(f"{rel} {k}")
        n += 1
    return (not bad and n == c.C, f"{n} x/ files ({c.C} columns): lfc / z equal DDL_*[col] through uint16 views; "
            "W1, W2, Z, counts, plate_base, plate_offset, slot_median, plate_scale_gene, posunc, poseff exact"
            + (f"; differing: {bad[:8]}" if bad else ""))


# ----------------------------------------------------------------------------- 2. flags
def t_flags(c):
    from tahoemap import tables as TB
    F = TB.gene_flag_inputs(c.xo)
    gK, D = c.gK, c.D
    d = np.repeat(np.arange(D), gK)
    g = np.tile(np.arange(gK), D)
    # the per-gene readings of the drug-dose tokens (tables.gene_flag_inputs nb and rise), as tables writes
    # drug_effects: a gene the neighbouring well does not move reads 'like a neighbouring well (not this gene)', a
    # gene that falls under a translation inhibitor has no translation token
    s, cl = TB.flag_strings(F["dd_flags"], d, F["posunc"][d, g], F["poseff"][d, g], F["pscale"][d, g],
                            TB.cc_pct(F["cc_share"][d, g], F["cc_cleared"][d, g]), F["nb"][d, g], F["rise"][d, g])
    codes = np.zeros((D, gK), np.int64)
    for rel in c.files("web", "d/g/"):
        if rel == "d/g/mod.js":
            continue
        _h, a, _t = c.shard("web", rel)
        codes[:, a["cols"]] = a["flag"].T
    dic = c.flags["s"].astype(object).to_numpy()
    dclean = c.flags["clean"].to_numpy(dtype=bool)
    got = dic[codes.ravel()]
    n_bad = int((got != s).sum())
    n_cbad = int((dclean[codes.ravel()] != cl).sum())
    # the same strings without the readings would differ wherever a reading applies (so the test can fail)
    s0, _ = TB.flag_strings(F["dd_flags"], d, F["posunc"][d, g], F["poseff"][d, g], F["pscale"][d, g],
                            TB.cc_pct(F["cc_share"][d, g], F["cc_cleared"][d, g]))
    n_read = int((s0 != s).sum())
    toks = {t for x in dic for t in str(x).split("; ") if t}
    new = [t for t in (CM.NB_FLAG, CM.NB_TOP, CM.NB_CLEARED, CM.TL_DD, CM.TL_RISE) if t in toks]
    words = c.core[0]["meta"]["FLAG_WORDS"]
    no_words = [t for t in toks if t not in words and not t.startswith("cell-cycle shift (explains")]
    # the summed modules: the same rule on their columns (explorer.module_readings)
    hm, am, _t = c.shard("web", "d/g/mod.js")
    nbm, rm = c.E.module_readings(c.xo, c.DD["z"][:, gK:], c.DD["lfc"][:, gK:])
    Cm = c.C - gK
    dm = np.repeat(np.arange(D), Cm)
    gm = np.tile(np.arange(Cm), D)
    pum = np.load(c.S.path("atlas/effects/DD_posunc.npy"))[:, gK:].astype(bool)
    psm = TB._dd_gene_scale(c.S.ix["wells"], c.S.fx, D, c.C)[:, gK:]
    sm, _ = TB.flag_strings(F["dd_flags"], dm, pum[dm, gm], c.DD["poseff"][:, gK:][dm, gm], psm[dm, gm], None,
                            None if nbm is None else nbm[dm, gm], None if rm is None else rm[dm, gm])
    n_mbad = int((dic[am["flag"].T.ravel()] != sm).sum())
    art = list(c.core[0]["meta"]["constants"]["ARTIFACT_FLAGS"])
    ok = n_bad == 0 and n_cbad == 0 and n_mbad == 0 and not no_words and art == list(CM.ARTIFACT_FLAGS)
    return (ok, f"{s.size:,} (drug-dose, gene) flag strings equal tables.flag_strings recomputed with the nb / rise "
            f"readings ({n_bad} differ; clean differs at {n_cbad}; the readings change {n_read:,} of them); the 3 "
            f"summed modules by the same rule ({n_mbad} differ); {len(dic)} distinct strings; new tokens present: "
            f"{new or 'none'}; tokens without plain words: {no_words or 'none'}; core ARTIFACT_FLAGS = "
            f"common.ARTIFACT_FLAGS ({len(art)} tokens): {art == list(CM.ARTIFACT_FLAGS)}")


def t_drug_effects(c):
    from tahoemap import tables as TB
    de = pd.read_parquet(c.S.path("tables/drug_effects.parquet"))
    bad = {}
    col, dd = de["col"].to_numpy(np.int64), de["dd"].to_numpy(np.int64)
    rows = {}
    for b in np.unique(col // c.E.BUCKET):
        _h, a, _t = c.shard("web", f"d/{c.E.g_id(int(b))}.js")
        rows[int(b)] = a
    cc_dd = list(c.core[1]["cc_dd"])
    drug_of = c.core[1]["drug_of_dd"]
    dic = c.flags["s"].astype(object).to_numpy()
    dclean = c.flags["clean"].to_numpy(dtype=bool)
    pats = np.array(list(TB.PATTERNS), dtype=object)
    cdd = c.core[2]["drugdoses"]
    nw = dict(zip(cdd["dd"].astype(int), pd.to_numeric(cdd["n_wells"], errors="coerce").fillna(-1).astype(int))) \
        if "n_wells" in cdd else {}
    for i in range(len(de)):
        a = rows[int(col[i] // c.E.BUCKET)]
        j = int(col[i] - a["cols"][0])
        k = int(dd[i])
        r = de.iloc[i]
        chk = {"lfc": np.float32(a["lfc"][j, k]).view(np.uint32) == np.float32(r["lfc"]).view(np.uint32),
               "z": np.float32(a["z"][j, k]).view(np.uint32) == np.float32(r["z"]).view(np.uint32),
               "q_up": np.float32(a["q_up"][j, k]).view(np.uint32) == np.float32(r["q_up"]).view(np.uint32),
               "q_down": np.float32(a["q_dn"][j, k]).view(np.uint32) == np.float32(r["q_down"]).view(np.uint32),
               "flags": dic[a["flag"][j, k]] == (r["flags"] if isinstance(r["flags"], str) else ""),
               "clean": bool(dclean[a["flag"][j, k]]) == bool(r["clean"]),
               "n_lines_measured": int(a["nl"][j, k, 0]) == int(r["n_lines_measured"]),
               "n_lines_up": int(a["nl"][j, k, 1]) == int(r["n_lines_up"]),
               "n_lines_down": int(a["nl"][j, k, 2]) == int(r["n_lines_down"]),
               "pattern_up": pats[a["pat"][j, drug_of[k], 0]] == r["pattern_up"],
               "pattern_down": pats[a["pat"][j, drug_of[k], 1]] == r["pattern_down"]}
        ccv = np.float32(a["cc"][j, cc_dd.index(k)]) if k in cc_dd else np.float32(np.nan)
        chk["cc_share"] = ccv.view(np.uint32) == np.float32(r["cc_share"]).view(np.uint32)
        if "lfc_vs_dmso" in de:                        # x/ 'lvd' (data volume) holds the same float32
            xa = c.shard("data", f"{c.E.x_id(int(col[i]))}.js")[1]
            chk["lfc_vs_dmso"] = "lvd" in xa and (np.float32(xa["lvd"][k]).view(np.uint32)
                                                  == np.float32(r["lfc_vs_dmso"]).view(np.uint32))
        if "n_wells" in de:
            chk["n_wells"] = int(nw[k]) == int(r["n_wells"])
        for kk, ok in chk.items():
            if not ok:
                bad[kk] = bad.get(kk, 0) + 1
    # the notable set: |z| >= KEEP_Z or q < Q_CUT, over every gene x drug-dose of the explorer
    keep = set()
    for b, a in ((b, c.gene_shard(b * c.E.BUCKET)[1]) for b in range((c.gK + 15) // 16)):
        jj, kk = np.nonzero((np.abs(a["z"]) >= TB.KEEP_Z) | (a["q_up"] < TB.Q_CUT) | (a["q_dn"] < TB.Q_CUT))
        keep |= set(zip((a["cols"][jj]).tolist(), kk.tolist()))
    same = keep == set(zip(col.tolist(), dd.tolist()))
    fl = c.stamp["info"]["checks"].get("flag_tables", {})
    fl_ok = all(v.get("different", 0) == 0 for k, v in fl.items() if isinstance(v, dict))
    return (not bad and same and fl_ok and bool(fl),
            f"{len(de):,} drug_effects rows: flags, clean, cc_share, n_lines_*, pattern_*, lfc, z, q, lfc_vs_dmso "
            f"(x/ lvd), n_wells equal the explorer's values (differing: {bad or 'none'}); notable set == "
            f"drug_effects pairs: {same}; the stage's flag check of drug_line_top, line_effects and "
            f"drug_line_response: " + ", ".join(f"{k} {v['rows']} rows, {v['different']} differ" for k, v in
                                                fl.items() if isinstance(v, dict)))


def t_nl_counts(c):
    from tahoemap import tables as TB
    le = pd.read_parquet(c.S.path("tables/line_effects.parquet"))
    t = c.core[0]["meta"]["constants"]["line_z_threshold"]
    meas = np.load(c.S.path("tensor/line_measured.npy"))
    up = le.pivot(index="col", columns="line", values="n_dd_up_all").to_numpy()
    dn = le.pivot(index="col", columns="line", values="n_dd_down_all").to_numpy()
    bad_le, bad_nl = 0, 0
    for col in range(c.gK):
        _h, a, _t = c.shard("data", f"{c.E.x_id(col)}.js", cache=False)
        Z, X = a["z"].astype(np.float32)[None], a["lfc"].astype(np.float32)[None]
        m = TB.line_counts(Z, X, t, measured=meas[:, col:col + 1], masks=True)
        bad_le += int((m[3][0].sum(axis=0) != up[col]).sum() + (m[4][0].sum(axis=0) != dn[col]).sum())
        g = c.gene_shard(col)[1]
        j = col - int(g["cols"][0])
        cnt = np.stack([mm[0].sum(axis=1) for mm in m], axis=-1)
        bad_nl += int((cnt != g["nl"][j]).sum())
    return (bad_le == 0 and bad_nl == 0, f"per-line T-counts from the x/ files reproduce line_effects n_dd_up_all / "
            f"n_dd_down_all for all {c.gK} genes x {c.L} lines ({bad_le} differ); g/ nl equals them ({bad_nl} differ)")


# ----------------------------------------------------------------------------- 3. records
def t_records(c):
    E = c.E
    S = c.S
    held, probs, n_tab, srcs = {}, [], 0, {}
    for vol in ("web", "data"):
        for rel in c.files(vol):
            h, _a, tabs = c.shard(vol, rel, cache=False)
            for name, df in tabs.items():
                src = E.TABLE_SOURCES.get((h["kind"], name))
                if src is None or "_row" not in df:
                    continue
                if src not in srcs:
                    srcs[src] = S.df(src)
                d = E.table_diff(srcs[src], df, projection=(h["kind"], name) in E.PROJECTIONS)
                n_tab += 1
                if d:
                    probs.append(f"{rel} {name}: {d}")
                held.setdefault((h["kind"], name, src), []).append(df["_row"].to_numpy())
    cover = {}
    for (k, name, src), parts in held.items():
        rows = np.concatenate(parts) if parts else np.zeros(0)
        cover[f"{k}.{name}"] = (len(np.unique(rows)), len(srcs[src]), src)
    full = ("gene-bucket.le", "line.le", "gene-bucket.dlt", "gene-bucket.rel", "gene-bucket.relb", "dir-groups.edges",
            "dir-groups.groups", "groups.groups", "gene-bucket.ann", "gene-bucket.node", "module.members",
            "gene-bucket.gedge", "gene-bucket.nmem", "drug.de", "core.wells", "core.drugdoses", "val.novel_members",
            "drug.dlr", "line.dlr", "drug.sim", "drug.sel", "drug.ann", "drug.mech", "drug.cls", "val.line_controls")
    short = [f"{k} {v[0]}/{v[1]}" for k, v in cover.items() if k in full and v[0] != v[1]]
    # direction: every edge in every bucket it touches
    ed = S.df("direction/edges.parquet")
    miss = 0
    for rel in c.files("web", "d/g/"):
        if rel == "d/g/mod.js":
            continue
        h, a, t = c.shard("web", rel)
        c0, c1 = h["meta"]["cols"]
        want = set(np.flatnonzero(ed["source_col"].between(c0, c1 - 1) | ed["target_col"].between(c0, c1 - 1)))
        miss += len(want ^ set(t["dir"]["_row"].tolist()))
    return (not probs and not short and miss == 0,
            f"{n_tab} record tables decoded: each equals its source (values exact, text unclipped); complete views "
            f"hold every source row ({'all' if not short else short}); every direction edge is in every bucket it "
            f"touches ({miss} misplaced)" + (f"; differences: {probs[:5]}" if probs else ""))


def t_drug_pages(c):
    """Drug pages (d/dr/): the arrows equal what the vault and `tahoe drug` list (direction_view: drug_target rows
    whose compounds name the drug or its salt base, e.g. 'Pitavastatin' for 'Pitavastatin (Calcium)'), plus the rows
    at the drug's doses; the control sets are those whose lists name one of its drug-doses, the drug name compared
    whole ('Irinotecan' never takes 'Irinotecan (hydrochloride) 5 uM'); and the matching rule on such a pair."""
    import re
    from tahoemap import direction_view as DV
    E, S = c.E, c.S
    ed = S.df("direction/edges.parquet")
    tdd = pd.to_numeric(ed["target_dd"], errors="coerce").fillna(-1).to_numpy()
    V = DV.Direction(c.xo)
    ctl = S.df("validation/control_sets.csv")
    item = re.compile(r"^(.+) (\S+) uM \(")
    ctl_drugs = []
    for row in ctl[[x for x in ("best_dd_up", "best_dd_down") if x in ctl]].fillna("").astype(str).itertuples(
            index=False):
        ctl_drugs.append({m.group(1) for t in row for it in t.split("; ") if it for m in [item.match(it)] if m})
    bad_dir, bad_ctl, salt_hit = [], [], []
    for rel in c.files("web", "d/dr/"):
        h, _a, t = c.shard("web", rel, cache=False)
        name, dds = h["meta"]["drug"], h["meta"]["dds"]
        want = {int(x) for x in V.drug_targets(name, collapse=False)["edge_id"]}
        n_dt = len(want)
        want |= {int(x) for x in np.flatnonzero(np.isin(tdd, dds))}
        got = set(t["dir"]["_row"].tolist()) if len(t["dir"]) else set()
        if got != want:
            bad_dir.append(f"{name}: {len(got)} on the page, {len(want)} listed by direction_view")
        base = str(DV.T.salt_base(name))
        if n_dt and base.lower() != name.lower():
            salt_hit.append(f"{name} ({n_dt})")
        wc = {r for r, ds in enumerate(ctl_drugs) if name in ds}
        gc = set(t["ctl"]["_row"].tolist()) if len(t["ctl"]) else set()
        if gc != wc:
            bad_ctl.append(f"{name}: {sorted(gc)} on the page, {sorted(wc)} name it")
    lists = [["Irinotecan (hydrochloride) 5 uM (+3.1); Cytarabine 0.5 uM (+2.0)", ""],
             ["Irinotecan 0.5 uM (+2.2, ⚠ toxic)", "Docetaxel (Trihydrate) 5 uM (-1.0)"]]
    unit = (E.control_set_rows(lists, "Irinotecan", ["0.5", "5"]) == [1]
            and E.control_set_rows(lists, "Irinotecan (hydrochloride)", ["5"]) == [0]
            and E.control_set_rows(lists, "Docetaxel", ["5"]) == [] and E.control_set_rows(lists, "Cytarabine",
                                                                                          ["0.5"]) == [0])
    n_dr = len(c.files("web", "d/dr/"))
    return (not bad_dir and not bad_ctl and unit and bool(salt_hit),
            f"{n_dr} drug pages: arrows equal direction_view's for every drug ({len(bad_dir)} differ), salt-form "
            f"drugs with drug_target arrows on their page: {', '.join(salt_hit[:6]) or 'none'}; control sets name the "
            f"drug whole ({len(bad_ctl)} differ); sibling-name rule on 'Irinotecan' / 'Irinotecan (hydrochloride)': "
            f"{unit}" + (f"; {bad_dir[:4]} {bad_ctl[:4]}" if bad_dir or bad_ctl else ""))


def t_drivers(c):
    """core.js `drivers`: one row per (line, recorded-variant gene) with every variant type of the gene ('; '-joined)
    and every protein change of the gene, so no change is shown under a type the source does not tie it to."""
    import re
    t = c.core[2]["drivers"]
    ln = c.S.df("tables/lines.parquet")
    bad, n = [], 0
    for li, (drv, chg) in enumerate(zip(ln["drivers"].fillna("").astype(str), ln["driver_changes"].fillna("")
                                        .astype(str))):
        types, changes = {}, {}
        for it in (x for x in drv.split("; ") if x):
            m = re.match(r"^(.+?)\((.*)\)$", it)
            g, ty = (m.group(1), m.group(2)) if m else (it, "")
            types.setdefault(g, [])
            if ty and ty not in types[g]:
                types[g].append(ty)
        for it in (x for x in chg.split("; ") if x):
            g, _, ch = it.partition(" ")
            types.setdefault(g, [])
            changes.setdefault(g, []).append(ch)
        sub = t[t["line"] == li]
        n += len(sub)
        got = {g: (ty, ch) for g, ty, ch in zip(sub["gene"], sub["type"], sub["change"])}
        want = {g: ("; ".join(types[g]), "; ".join(changes.get(g, []))) for g in types}
        if len(sub) != len(set(sub["gene"])) or got != want:
            bad.append((li, sorted(set(got.items()) ^ set(want.items()))[:2]))
    return not bad, (f"{n} driver rows, one per (line, gene), each with all its types and changes"
                     + (f"; wrong: {bad[:3]}" if bad else ""))


NEW_TABLES = {"tables/drug_line_response.parquet": [("drug", "dlr"), ("line", "dlr")],
              "embed/drug_similarity.parquet": [("drug", "sim")],
              "direction/selectivity.parquet": [("drug", "sel")],
              "reference/drug_annotations.parquet": [("drug", "ann")],
              "reference/drug_mechanisms.parquet": [("drug", "mech")],
              "reference/drug_classes.parquet": [("drug", "cls")],
              "direction/gene_tests.parquet": [("gene-bucket", "dtest"), ("groups", "dtestx")],
              "validation/line_controls.csv": [("val", "line_controls")]}
NEW_COLUMNS = {"tables/drugdoses.parquet": ["atlas_flags", "nb_tier", "nb_partner", "nb_where", "nb_alert",
                                            "mechanism_classes", "selective_lines"],
               "tables/drugs.parquet": ["dose_plates", "doses_share_a_plate", "chembl_id", "chembl_mechanisms",
                                        "annotation_status", "annotation_alert"],
               "tables/drug_effects.parquet": ["n_wells", "lfc_vs_dmso"],
               "relations/gene_relations.parquet": ["n_lines_a", "n_lines_b", "lines_shared", "lines_jaccard",
                                                    "lineage_pair", "lineage_p", "read_sharing", "read_sharing_risk"],
               "validation/module_labels.csv": ["label_display", "label_alert", "label_weak", "label_drugs",
                                                "read_sharing_genes", "chrY_genes", "covariate_tag"],
               "graph/modules.parquet": ["covariate_kinds", "covariate_tag"],
               "embed/drugdoses.parquet": ["resembles_note"],
               "direction/edges.parquet": ["mechanism_class", "mechanism_source", "compounds_source", "n_top", "m_top",
                                           "class_size", "share_supporting", "test_id", "n_same_test",
                                           "expected_false_group", "group_edges", "false_share", "false_share_upper",
                                           "distance_bp", "same_locus", "programme_sets", "nonspecific_share",
                                           "ti_share"],
               "direction/groups.parquet": ["allele", "n_heavily_mutated_altered", "n_heavily_mutated_intact"]}


def t_new_tables(c):
    """The second wave's tables: every row of each is in the explorer, counted row for row from the decoded files
    (the union of a family's _row over its files equals the source's rows, each row once per view), and the stamp
    counts agree."""
    S = c.S
    held = {}
    fam = {("drug", "*"): c.files("web", "d/dr/"), ("line", "*"): c.files("web", "d/l/"),
           ("gene-bucket", "*"): [r for r in c.files("web", "d/g/") if r != "d/g/mod.js"],
           ("groups", "*"): ["d/groups.js"], ("val", "*"): ["d/val.js"]}
    for (kind, _x), files in fam.items():
        for rel in files:
            h, _a, t = c.shard("web", rel, cache=kind == "gene-bucket")
            for name, df in t.items():
                if "_row" in df:
                    held.setdefault((h["kind"], name), []).append(df["_row"].to_numpy())
    out, ok = [], True
    for src, views in NEW_TABLES.items():
        if not S.has(src):
            out.append(f"{src}: not in this run")
            continue
        n = len(S.df(src))
        rows = [np.concatenate(held.get(v, [np.zeros(0, np.int64)])) for v in views]
        allr = np.concatenate(rows) if rows else np.zeros(0, np.int64)
        once = all(len(r) == len(np.unique(r)) for r in rows)
        whole = len(np.unique(allr)) == n
        rep = c.stamp["info"]["complete"].get(src, {})
        st = all(g == w for g, w in rep.get("views", {}).values()) and bool(rep)
        ok &= once and whole and st
        out.append(f"{src} {n:,} rows: views {'+'.join(f'{k}.{t}' for k, t in views)} hold "
                   f"{len(np.unique(allr)):,} (each once per view: {once}; stamp: {st})")
    return ok, "; ".join(out)


def t_docs(c):
    """Every column of every shown table has its meaning in core.js column_docs (the stage stops otherwise:
    stamp columns_undocumented), the second wave's columns among them; web/schema.json lists them."""
    docs = c.core[0]["meta"]["column_docs"]
    und = c.stamp["info"].get("columns_undocumented", {"?": "no record"})
    miss = []
    for src, cols in list(NEW_COLUMNS.items()) + [(k, None) for k in NEW_TABLES]:
        if not c.S.has(src):
            continue
        have = set(c.S.df(src).columns) - {"_row"}
        want = have if cols is None else [x for x in cols if x in have]
        miss += [f"{src}:{x}" for x in want if not ((docs.get(src) or {}).get("cols") or {}).get(x)]
    sp = os.path.join(c.web, "schema.json")
    sch = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    n_cols = sum(len(t["columns"]) for t in sch.get("tables", []))
    empty = [f"{t['table']}:{x['column']}" for t in sch.get("tables", []) if t.get("shown")
             for x in t["columns"] if not x["meaning"]]
    return (not und and not miss and n_cols > 0 and not empty,
            f"stamp columns_undocumented: {und or 'none'}; second-wave columns without words: {miss or 'none'}; "
            f"web/schema.json: {len(sch.get('tables', []))} tables, {n_cols} columns, shown columns without a "
            f"meaning: {empty[:5] or 'none'}")


# ----------------------------------------------------------------------------- 4. completeness
def t_complete(c):
    info = c.stamp["info"]
    bad = [f"{s} {v}: {g}/{w}" for s, r in info["complete"].items() for v, (g, w) in r["views"].items() if g != w]
    return (info.get("complete_ok") and not bad, f"stamp: {len(info['complete'])} source tables, every view holds "
            "the rows it must (" + ("all equal" if not bad else "; ".join(bad[:5])) + ")")


def t_inventory(c):
    E = c.E
    un = []
    n = 0
    for root, _d, fs in os.walk(c.xo):
        for f in fs:
            rel = os.path.relpath(os.path.join(root, f), c.xo).replace(os.sep, "/")
            n += 1
            if E.inventory_pattern(rel) is None:
                un.append(rel)
    return (not un, f"explorer.INVENTORY covers all {n:,} files of OUT" + (f"; not covered: {un[:10]}" if un else ""))


# ----------------------------------------------------------------------------- 5. planted answers
def _dd_index(c):
    dd = c.S.ix["drugdose"]
    return {(str(d), float(x)): i for i, (d, x) in enumerate(zip(dd["drug"].astype(str), dd["conc"]))}


def t_planted(c):
    T = c.truth
    out, ok = [], True
    ddi = _dd_index(c)
    names = list(c.S.ix["lines"]["cell_name"].astype(str))
    # CDKN1A: mean per-line z in the TP53-wt lines above the altered lines at the three DNA-damage drugs (5 uM)
    g = T.get("groups", {})
    wt = [names.index(x) for x in g.get("tp53_wt", []) if x in names]
    alt = [names.index(x) for x in g.get("tp53_altered", []) if x in names]
    _h, a, _t = c.shard("data", f"{c.E.x_id(c.sym['CDKN1A'])}.js")
    zz = a["z"].astype(np.float64)
    res = []
    for drug in ("Doxorubicin (hydrochloride)", "Topotecan (hydrochloride)", "5-Fluorouracil"):
        k = ddi[(drug, 5.0)]
        mw, ma = np.nanmean(zz[k, wt]), np.nanmean(zz[k, alt])
        res.append(mw > ma)
        out.append(f"CDKN1A {drug.split(' ')[0]} wt {mw:.1f} > altered {ma:.1f}")
    ok &= all(res) and len(wt) == 8 and len(alt) == 10
    # Doxorubicin 5 uM toxic, present for every gene; Bortezomib 5 uM toxic + transcription drop on every gene cell
    dic = c.flags["s"].astype(object).to_numpy()
    for drug, toks in (("Doxorubicin (hydrochloride)", ("toxic",)), ("Bortezomib", ("toxic", "transcription drop"))):
        k = ddi[(drug, 5.0)]
        h, a, _t = c.shard("data", f"{c.E.p_id(k)}.js")
        fl = dic[a["flag"][:c.gK]]
        good = all(all(tk in s.split("; ") for tk in toks) for s in fl) and len(a["lfc"]) == c.C
        ok &= good
        out.append(f"{drug.split(' ')[0]} 5 uM: {'; '.join(toks)} on all {len(fl)} genes: {good}")
    # NQO1: Dimethyl fumarate's top dose is the top raiser
    _h, a, _t = c.gene_shard(c.sym["NQO1"])
    j = c.sym["NQO1"] - int(a["cols"][0])
    top = int(np.nanargmax(a["z"][j]))
    want = max((x, i) for (d, x), i in ddi.items() if d == "Dimethyl fumarate")[1]
    ok &= top == want
    out.append(f"NQO1 top raiser dd {top} = Dimethyl fumarate top dose {want}: {top == want}")
    # MTAP: a position flag at the drug-doses of well H1, and a low baseline in the MTAP-null lines
    wells = c.core[2]["wells"]
    h1 = wells[(wells["well"] == "H1") & wells["used_in_drugdose"].astype(bool)]["drugdose_row"].astype(int)
    _h, a, _t = c.gene_shard(c.sym["MTAP"])
    j = c.sym["MTAP"] - int(a["cols"][0])
    pos = ("position effect removed", "position correction uncertain", "position not correctable")
    hit = [any(p in dic[a["flag"][j, k]] for p in pos) for k in h1]
    _h, la, _t = c.shard("web", "d/linecpm.js")
    cpm = la["line_cpm"][:, c.sym["MTAP"]]
    null = [names.index(x) for x in g.get("mtap_null", []) if x in names]
    rest = [i for i in range(c.L) if i not in null]
    low = float(np.mean(cpm[null])) < 0.3 * float(np.median(cpm[rest]))
    ok &= all(hit) and len(hit) > 0 and low
    out.append(f"MTAP position flag at {sum(hit)} of {len(hit)} H1 drug-doses; low baseline in {len(null)} null "
               f"lines: {low}")
    # the planted failed well: ground_truth.json 'failed_well' (plate, sample); absent -> KeyError (no default well)
    if "failed_well" not in T:
        raise KeyError("failed_well: not in ground_truth.json")
    fwt = T["failed_well"]
    fw = c.core[2]["failed_wells"]
    f_ok = bool(((fw["sample"].astype(str) == str(fwt["sample"])) & (fw["plate"].astype(str) == str(fwt["plate"])))
                .any())
    ok &= f_ok
    out.append(f"{fwt['plate']} {fwt['sample']} failed: {f_ok}")
    # TRIM72 below detection
    b = c.shard("web", "d/below.js")[2]["b"]
    t_ok = "TRIM72" in set(b["symbol"].astype(str))
    ok &= t_ok
    out.append(f"TRIM72 in below.js: {t_ok}")
    # NFE2L2: its level arrows are in its bucket
    ed = c.S.df("direction/edges.parquet")
    lv = set(ed.index[(ed["source"] == "NFE2L2") & (ed["kind"] == "level")])
    _h, _a, t = c.gene_shard(c.sym["NFE2L2"])
    n_ok = len(lv) > 0 and lv <= set(t["dir"]["_row"].tolist())
    ok &= n_ok
    out.append(f"NFE2L2: its {len(lv)} level arrows in its bucket: {n_ok}")
    # MG53-like genes: the highest-z drug-dose carries an artifact flag -> it is row 0 of the default order
    art = ~c.flags["clean"].to_numpy(dtype=bool)
    n_mg, n_bad = 0, 0
    for b_ in range((c.gK + 15) // 16):
        _h, a, _t = c.gene_shard(b_ * 16)
        for j in range(len(a["cols"])):
            z = a["z"][j].astype(np.float64)
            if not np.isfinite(z).any():
                continue
            top = int(np.nanargmax(z))
            if art[a["flag"][j, top]]:
                n_mg += 1
                order = np.lexsort((np.arange(z.size), np.isnan(z), -np.nan_to_num(z, nan=-np.inf)))
                n_bad += int(order[0] != top)
    ok &= n_mg > 0 and n_bad == 0
    out.append(f"{n_mg} MG53-like genes (strongest raiser flagged): its row is first in the z order for all "
               f"({n_bad} not)")
    return ok, "; ".join(out)


# ----------------------------------------------------------------------------- 6-7. stage runs in a copy
def t_determinism(c):
    E = c.E
    d = os.path.join(c.work, "det")
    _copy_out(c.out, d)
    E.run(d)
    m1 = json.load(open(os.path.join(d, "explorer", "manifest.json"), encoding="utf-8"))["manifest_sha256"]
    E.run(d)
    m2 = json.load(open(os.path.join(d, "explorer", "manifest.json"), encoding="utf-8"))["manifest_sha256"]
    shutil.rmtree(d, ignore_errors=True)
    return m1 == m2, (f"two stage runs: MANIFEST.tsv sha256 identical for every volume ({m1})" if m1 == m2 else
                      f"two stage runs: MANIFEST.tsv sha256 differ: {m1} vs {m2}")


def t_sizes(c):
    """Files <= 10 MB on synthetic data, folders <= 1,000 entries, paths <= 80 characters; and the web volume
    projected to the real dimensions <= 0.85 GB."""
    big, crowded, long_ = [], [], []
    for vol in ("web", "data"):
        root = os.path.join(c.root, vol)
        for r, ds, fs in os.walk(root):
            if len(ds) + len(fs) > 1000:
                crowded.append(r)
            for f in fs:
                rel = os.path.relpath(os.path.join(r, f), root).replace(os.sep, "/")
                if os.path.getsize(os.path.join(r, f)) > 10e6:
                    big.append(rel)
                if len(rel) > 80:
                    long_.append(rel)
    proj, parts = project_web(c)
    ok = not big and not crowded and not long_ and proj <= WEB_PROJECTED_MAX
    return ok, (f"files <= 10 MB ({big or 'all'}), folders <= 1,000 entries ({crowded or 'all'}), paths <= 80 "
                f"characters ({long_ or 'all'}); web volume projected to the real dimensions: {proj / 1e9:.2f} GB "
                f"(limit {WEB_PROJECTED_MAX / 1e9:.2f}): "
                + ", ".join(f"{k} {v / 1e6:.0f} MB" for k, v in parts.items()))


def project_web(c):
    """The web volume at the real dimensions, from this run's bytes: each array of the gene, line and module files by
    bytes per element times its real number of elements; each record table by bytes per row (the per-file overhead
    apart; REAL_BYTES_PER_ROW as a floor where synthetic tables are near empty) times the real rows of its source
    (times how often a view repeats rows); the other files by their natural unit."""
    E = c.E
    S = c.S
    R = REAL
    Gs, Ds, Ls = c.gK, c.D, c.L
    Ms = max(len(S.df("graph/modules.parquet")), 1)
    DRs = len(S.df("tables/drugs.parquet"))
    Ks = int(np.load(S.path("embed/gene_vectors.npy"), mmap_mode="r").shape[1])
    ccs = max(len(c.core[1]["cc_dd"]), 1)
    Gr, Dr, Lr, Mr, DRr, Kr = R["genes"], R["drugdoses"], R["lines"], R["modules"], R["drugs"], R["dims"]
    gd = Gr * Dr / (Gs * Ds)
    arr_scale = {("g", "lfc"): gd, ("g", "z"): gd, ("g", "q_up"): gd, ("g", "q_dn"): gd, ("g", "flag"): gd,
                 ("g", "nl"): gd, ("g", "pat"): Gr * DRr / (Gs * DRs), ("g", "lcen"): Gr * Lr / (Gs * Ls),
                 ("g", "lsc"): Gr * Lr / (Gs * Ls), ("g", "gvec"): Gr * Kr / (Gs * Ks),
                 ("g", "cc"): Gr * 54 / (Gs * ccs), ("g", "cols"): Gr / Gs,
                 ("l", "ms"): Mr * Dr * Lr / (Ms * Ds * Ls), ("m", "ms"): Mr * Dr * Lr / (Ms * Ds * Ls),
                 ("m", "pz"): Mr * Dr / (Ms * Ds)}
    fam_files = {"g": [r for r in c.files("web", "d/g/") if r != "d/g/mod.js"], "l": c.files("web", "d/l/"),
                 "m": c.files("web", "d/m/"), "dg": c.files("web", "d/dg/"), "dr": c.files("web", "d/dr/")}
    kinds = {"g": "gene-bucket", "l": "line", "m": "module", "dg": "dir-groups", "dr": "drug"}
    real_files = {"g": Gr / 16, "l": Lr, "m": Mr, "dg": 250, "dr": DRr}
    srcs = {}
    parts = {}
    for fam, files in fam_files.items():
        ab, tb, rows, empty = {}, {}, {}, {}
        for rel in files:
            _h, a, t = c.shard("web", rel, cache=fam == "g")
            for k, v in a.items():
                ab[k] = ab.get(k, 0) + len(E.shard_text("x", E.encode("x", "r", "k", arrays={k: v})))
            for k, df in t.items():
                if k not in empty:
                    empty[k] = len(E.shard_text("x", E.encode("x", "r", "k", tables={k: df.iloc[:0]})))
                tb[k] = tb.get(k, 0) + len(E.shard_text("x", E.encode("x", "r", "k", tables={k: df}))) - empty[k]
                rows[k] = rows.get(k, 0) + len(df)
        tot = 0.0
        for k, b in ab.items():
            tot += b * arr_scale.get((fam, k), 1.0)
        for k, b in tb.items():
            src = E.TABLE_SOURCES.get((kinds[fam], k))
            if src and src not in srcs:
                srcs[src] = len(S.df(src))
            n_src = srcs.get(src, Gs) if src else Gs
            n_real = R["rows"].get(src, n_src * Gr / Gs) if src else Gr
            rep = rows[k] / max(n_src, 1)                          # how often the view holds each source row
            per = b / rows[k] if rows[k] >= 100 else 0.0
            per = max(per, REAL_BYTES_PER_ROW.get(src, 0.0) * 1.34)
            tot += per * n_real * rep + empty[k] * real_files[fam]
        parts[fam] = tot
    sizes = {}
    for r, _d, fs in os.walk(c.web):
        for f in fs:
            rel = os.path.relpath(os.path.join(r, f), c.web).replace(os.sep, "/")
            if rel.startswith(("d/g/", "d/l/", "d/m/", "d/dg/", "d/dr/")):
                continue
            sizes[rel] = os.path.getsize(os.path.join(r, f))
    scale = {"d/core.js": Dr / Ds * 2, "d/ddarr.js": Dr * Lr / (Ds * Ls), "map/gene_map.html": 25e6 / max(
        sizes.get("map/gene_map.html", 1), 1), "d/docs.js": 1.5, "d/flags.js": 30, "d/sets.js": 1.0,
        "d/groups.js": R["rows"]["direction/groups.parquet"] / max(len(S.df("direction/groups.parquet")), 1)}
    other = 0.0
    for rel, b in sizes.items():
        other += b * scale.get(rel, Gr / Gs)
    parts["other files"] = other + 2.0e6                              # + sets.js (gene sets: none offline)
    return sum(parts.values()), parts


def t_guard(c):
    """--pages-max-mb 1 applies every move, records them and loses nothing (the stage stops, its files are left in
    explorer.tmp, the previous explorer is untouched); a limit between the sizes makes exactly the first move and
    succeeds, with the move in the stamp and core.js."""
    E = c.E
    d = os.path.join(c.work, "guard")
    _copy_out(c.xo, d, with_explorer=True)
    before = json.load(open(os.path.join(d, "explorer", "manifest.json"), encoding="utf-8"))["manifest_sha256"]
    msg = ""
    try:
        E.run(d, pages_max_mb=1)
        stopped = False
    except SystemExit as e:
        stopped, msg = True, str(e)
    tmp = os.path.join(d, "explorer.tmp")
    man = json.load(open(os.path.join(tmp, "manifest.json"), encoding="utf-8"))
    parts = [m["part"] for m in man["moves"]]
    after = json.load(open(os.path.join(d, "explorer", "manifest.json"), encoding="utf-8"))["manifest_sha256"]
    # nothing lost: every moved part is in data w/, and every web and w/ file holds exactly its sources
    X = E.Expect(d)
    probs, n_w = [], 0
    for vol, pre in (("data", "w/"), ("web", "d/l/"), ("web", "d/g/"), ("web", "d/m/")):
        root = os.path.join(tmp, vol)
        for r, _ds, fs in os.walk(os.path.join(root, *pre.split("/"))):
            for f in fs:
                probs += X.check(os.path.join(r, f))
                n_w += vol == "data"
    lost = 0
    for r, _ds, fs in os.walk(os.path.join(tmp, "web", "d", "g")):
        for f in fs:
            h, _a, t = E.read_shard(os.path.join(r, f))
            if h["kind"] == "gene-bucket" and "rel" not in t and "rel" not in (h["meta"].get("moved") or {}):
                lost += 1
    ok1 = stopped and parts == ["l.ms", "g.rel", "m.ms"] and before == after and not probs and lost == 0 and n_w > 0
    # a limit that needs exactly the first move
    first = man["moves"][0]
    web0 = c.stamp["info"]["volumes"]["web"]["bytes"]
    lim = (web0 - first["bytes_freed"] / 2) / 2 ** 20
    _copy_out(c.out, d)
    info = E.run(d, pages_max_mb=lim)
    core = E.read_shard(os.path.join(d, "explorer", "web", "d", "core.js"))[0]["meta"]
    X = E.Expect(d)
    p2 = []
    for vol in ("web", "data"):
        for r, _ds, fs in os.walk(os.path.join(d, "explorer", vol)):
            for f in fs:
                if f.endswith(".js") and f not in ("hosts.js", "probe.js", "app.js"):
                    p2 += X.check(os.path.join(r, f))
    ok2 = [m["part"] for m in info["moves"]] == ["l.ms"] and core["where"] == {"l.ms": "data"} and not p2 \
        and info["volumes"]["web"]["bytes"] <= lim * 2 ** 20
    shutil.rmtree(d, ignore_errors=True)
    return ok1 and ok2, (f"--pages-max-mb 1: stopped {stopped}, moves {parts}, {n_w} data w/ files, previous "
                         f"explorer untouched {before == after}, nothing lost ({len(probs)} differences, {lost} "
                         f"buckets without rel); --pages-max-mb {lim:.2f}: moves {[m['part'] for m in info['moves']]}, "
                         f"core where {core['where']}, every file exact ({len(p2)} differences)"
                         + (f"; {probs[:3]} {p2[:3]}" if probs or p2 else "") + f"; message: {msg[:200]}...")


def t_options(c):
    """--with-line-dd writes data_dd y/ (exact per-line values per drug-dose); --with-pooled-r writes d/pooledr.js."""
    E = c.E
    d = os.path.join(c.work, "opts")
    _copy_out(c.out, d)
    info = E.run(d, line_dd=True, pooled_r=True, data_url="https://raw.githubusercontent.com/o/r-data/main/")
    X = E.Expect(d)
    probs, n = [], 0
    for r, _ds, fs in os.walk(os.path.join(d, "explorer", "data_dd", "y")):
        for f in fs:
            probs += X.check(os.path.join(r, f))
            n += 1
    _h, a, _t = E.read_shard(os.path.join(d, "explorer", "web", "d", "pooledr.js"))
    z = np.load(os.path.join(d, "atlas", "effects", "DD_z.npy"))[:, :c.gK].T
    zq = np.where(np.isfinite(z), np.clip(np.rint(z * 100.0), -32767, 32767), -32768).astype(np.int16)
    hosts = open(os.path.join(d, "explorer", "web", "d", "hosts.js"), encoding="ascii").read()
    ok = n == c.D and not probs and np.array_equal(a["zq"], zq) and "r-data-dd/main/" in hosts \
        and info["volumes"]["data_dd"]["files"] >= c.D
    shutil.rmtree(d, ignore_errors=True)
    return ok, (f"data_dd: {n} y/ files exact ({len(probs)} differences); pooledr.js equals round(100 z); hosts.js "
                f"names the data and data_dd hosts: {hosts.strip()[:160]}")


_MEM_MAKE = """
import sys, numpy as np
a = np.lib.format.open_memmap(sys.argv[1], mode="w+", dtype=np.float16, shape=(6000, 500, 50))
for i in range(0, 6000, 500):
    a[i:i + 500] = np.random.default_rng(i).standard_normal((500, 500, 50)).astype(np.float16)
a.flush()
"""
_MEM_READ = """
import sys, json, numpy as np
sys.path.insert(0, sys.argv[2])
from tahoemap import explorer as E
before = E._peak_rss_mb()
R = E.NpyRows(sys.argv[1])
n = 0
for g0 in range(0, R.shape[0], E.LINE_CHUNK):
    blk = R.rows(g0, g0 + E.LINE_CHUNK)
    x = blk.astype(np.float32)
    n += blk.shape[0]
after = E._peak_rss_mb()
ref = np.load(sys.argv[1], mmap_mode="r")
same = all(np.array_equal(R.rows(a, a + 7).view(np.uint16), np.asarray(ref[a:a + 7]).view(np.uint16))
           for a in (0, 255, 256, 3001, 5995))
R.close()
print(json.dumps({"before": before, "after": after, "rows": n, "same": same}))
"""


def t_memory(c):
    """Step B reads the per-line tensor in blocks with file reads (explorer.NpyRows), not through a memory map, so
    the peak memory it reports counts the blocks in use, not the whole file (2 x 1.9 GB on the real data): reading
    every block of a 300 MB float16 tensor raises the process's peak by less than 100 MB, and the blocks are exact."""
    import subprocess
    p = os.path.join(c.work, "mem_tensor.npy")
    os.makedirs(c.work, exist_ok=True)
    subprocess.run([sys.executable, "-c", _MEM_MAKE, p], check=True)
    try:
        r = subprocess.run([sys.executable, "-c", _MEM_READ, p, REPO], check=True, capture_output=True, text=True)
        m = json.loads(r.stdout.strip().splitlines()[-1])
    finally:
        os.remove(p)
    if m["before"] is None or m["after"] is None:
        return (("skip" if m["same"] else False),
                "peak memory cannot be read on this system; blocks exact: " + str(m["same"]))
    grow = m["after"] - m["before"]
    return (m["same"] and m["rows"] == 6000 and grow < 100,
            f"300 MB tensor read in blocks of {c.E.LINE_CHUNK} rows: peak memory {m['before']} -> {m['after']} MB "
            f"(+{grow:.0f} MB; a memory map would add about 300 MB); blocks exact: {m['same']}")


CHECKS = [("1 exact: pooled values in g/ and p/", t_exact_pooled), ("1 exact: per-line and per-well values in x/",
                                                                     t_exact_lines),
          ("2 flags: every (drug-dose, gene) string", t_flags), ("2 flags: every drug_effects row", t_drug_effects),
          ("2 flags: nl and line_effects counts", t_nl_counts), ("3 records equal their sources", t_records),
          ("3 drug pages: arrows by salt base, control sets by whole name", t_drug_pages),
          ("3 drivers: one row per line and gene", t_drivers),
          ("3 new tables counted row for row", t_new_tables), ("3 every shown column documented", t_docs),
          ("4 completeness: stamp row counts", t_complete), ("4 completeness: INVENTORY covers OUT", t_inventory),
          ("5 planted answers", t_planted), ("6 determinism", t_determinism), ("7 sizes and limits", t_sizes),
          ("7 memory: the per-line tensor is read in blocks, not mapped", t_memory),
          ("7 size guard moves and loses nothing", t_guard), ("options: data_dd and pooled r", t_options)]


def check(out, data, report=None, work=None, keep=False):
    """Run every check on OUT (DATA: the synthetic data folder with ground_truth.json). report: run_tests.py's
    check(stage, name, fn); else each result is printed. Returns [(name, PASS / FAIL, detail)]."""
    out = os.path.abspath(out)
    own = work is None
    if work is None:                    # next to OUT: the copies are hard links on the same disk
        os.makedirs(os.path.join(os.path.dirname(out), "explorer_test_work"), exist_ok=True)
        work = tempfile.mkdtemp(prefix="run_", dir=os.path.join(os.path.dirname(out), "explorer_test_work"))
    os.makedirs(work, exist_ok=True)
    results = []

    def run_one(name, fn):
        try:
            ok, detail = fn()
            st = {"skip": "SKIP", "warn": "WARN"}.get(ok, "PASS" if ok else "FAIL") if isinstance(ok, str) else \
                ("PASS" if ok else "FAIL")
        except BaseException as e:  # noqa: BLE001  (SystemExit included: a stage that stops is a failure here)
            ok, st, detail = False, "FAIL", f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=4)}"
        results.append((name, st, detail))
        return ok, detail

    def emit(name, fn, bname):
        if report is not None:
            report("explorer", name, lambda: run_one(name, fn), block=f"test_explorer::{bname}")
        else:
            ok, detail = run_one(name, fn)
            print(f"  [{results[-1][1]}] explorer: {name} -- {detail}", flush=True)

    try:
        holder = {}

        def setup():
            holder["c"] = Ctx(out, data, work)
            return True, f"read {holder['c'].root}"
        emit("set-up: read the explorer (or build it in a copy)", setup, "setup")
        if "c" in holder:
            for name, fn in CHECKS:
                emit(name, lambda fn=fn: fn(holder["c"]), fn.__name__)
    finally:
        if own and not keep:
            shutil.rmtree(work, ignore_errors=True)
            try:
                os.rmdir(os.path.dirname(work))
            except OSError:
                pass
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, help="a finished synthetic output folder")
    ap.add_argument("--data", required=True, help="its synthetic data folder (ground_truth.json)")
    ap.add_argument("--work", default=None, help="scratch folder for the stage runs (default: a temporary folder)")
    ap.add_argument("--keep", action="store_true", help="keep the scratch folder")
    a = ap.parse_args()
    res = check(a.out, a.data, work=a.work, keep=a.keep)
    n = {s: sum(r[1] == s for r in res) for s in ("PASS", "FAIL")}
    print(f"\nexplorer: {n['PASS']} passed, {n['FAIL']} failed")
    sys.exit(1 if n["FAIL"] else 0)


if __name__ == "__main__":
    main()
