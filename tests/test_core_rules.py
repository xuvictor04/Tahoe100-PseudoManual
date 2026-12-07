#!/usr/bin/env python3
"""test_core_rules.py - the rules of the build, effects and tensor stages (plan/spec/10-core.md 10.2).

    python tests/test_core_rules.py [--seed 0] [--work DIR] [--only NAME]

Inside run_tests.py the checks read the fixture run (ctx.out, seed 0 with the plants of tests/synth_plants/core.py).
Standalone the test makes the synthetic data (with every plant) and runs build, effects and tensor itself in --work.
Unit checks build their own inputs in <work>/core_rules: small data folders for the build stops, copies of the
fixture's atlas for the effects and tensor stops and option runs, and one edited data folder (cells without a
cell-line id, two plates in one expression file, a tied barcode, one file removed, gene metadata without ensembl_id,
the output folder reached through a link inside the data folder), one planted data folder (the plants of 10-core
12.2 that change cells, counts, doses or wells: small_line, few_comp_genes, nan_conc_dose, tied_group_size,
lone_row_well, few_called, huge_z; see _planted_run), an effects rerun with one constant W1 column (constant_token)
and the e1e107c comparison of old_method_equivalence. Every expected number is recounted from the input files; no
planted count is written here.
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
import time
import types
import warnings

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (REPO, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402

TEST = {"package": "core", "kind": "pipeline", "required": "land"}

FX = "atlas/effects"
TD = "tensor"
CORE_MODULES = ("stream.py", "atlas_core.py", "tensor.py", "tlib.py")
# 10-core 10.4, GB; build memory 1.75 (not 1.67): 60 B per batch entry measured (review CORE-R4); tensor memory 0.66
# (not 0.60): the well-count pass, the read buffers and the line x gene arrays are counted (CORE-R1, CORE-R6)
EXPECTED_NEED = {"build": (1.747, 16.9), "effects": (0.49, 8.31), "tensor": (0.664, 105.6)}
EXPECTED_TMP = {"build": 0.0, "effects": 0.34, "tensor": 0.0}


def _mem():
    return float(os.environ.get("TAHOEMAP_TEST_MEMORY_GB") or 6)


def _mods():
    from tahoemap import atlas_core, common, flags, keys, stream, tensor, tlib
    return types.SimpleNamespace(A=atlas_core, common=common, flags=flags, keys=keys, ST=stream, TN=tensor, TL=tlib)


# ============================================================================================ shared reading
class Fix:
    """Lazy reads of one output folder (and its data folder)."""

    def __init__(self, out, data):
        self.out, self.data = out, data
        self._c = {}

    def p(self, rel):
        return os.path.join(self.out, *rel.split("/"))

    def pq(self, rel):
        if rel not in self._c:
            self._c[rel] = pd.read_parquet(self.p(rel))
        return self._c[rel]

    def js(self, rel):
        if rel not in self._c:
            with open(self.p(rel), encoding="utf-8") as fh:
                self._c[rel] = json.load(fh)
        return self._c[rel]

    def npy(self, rel):
        return np.load(self.p(rel), mmap_mode="r")

    def mask(self, fid, shape):
        """The flag's set positions as a dense bool array of `shape` (dense or record storage)."""
        M = _mods()
        df = M.flags.read_set(self.out, fid)
        kc = M.flags.key_columns(M.flags.entry(fid).level)
        m = np.zeros(shape, dtype=bool)
        if len(df):
            m[tuple(df[c].to_numpy(np.int64) for c in kc)] = True
        return m

    @property
    def wells(self):
        return self.pq(f"{FX}/wells.parquet")

    @property
    def genes(self):
        return self.pq(f"{FX}/genes.parquet")

    @property
    def lines(self):
        return self.pq(f"{FX}/lines.parquet")

    @property
    def dds(self):
        return self.pq(f"{FX}/drugdoses.parquet")

    @property
    def dims(self):
        return self.js(f"{FX}/info.json")["dims"]

    def profiles(self):
        if "profiles" not in self._c:
            self._c["profiles"] = _mods().keys.read(self.out, "profile")
        return self._c["profiles"]

    def recount(self):
        """Per well x token, per profile x token and per token sums of the expression files (entry 0 dropped), the
        set of raw cell_line_id texts, and the missing-id counts by raw form."""
        if "recount" not in self._c:
            self._c["recount"] = recount(self.data, self.wells, self.lines, self.profiles(), self.dims["G"])
        return self._c["recount"]


def expression_files(data):
    return sorted(glob.glob(os.path.join(data, "data", "*.parquet")))


def recount(data, wells, lines, prof, G):
    M = _mods()
    N, NP = len(wells), len(prof)
    wi_of = pd.Index(wells["sample"].astype(str))
    lk = lines[~lines["no_line_id"].to_numpy(bool)]
    li_of = pd.Index(lk["cell_line_id"].astype(str))
    lrow = lk["line"].to_numpy(np.int64)
    nol = lines.loc[lines["no_line_id"].to_numpy(bool), "line"].to_numpy(np.int64)
    pmap = np.full((N, len(lines)), -1, dtype=np.int64)
    pmap[prof["w"].to_numpy(np.int64), prof["line"].to_numpy(np.int64)] = np.arange(NP)
    well = np.zeros(N * G, dtype=np.float64)
    profile = np.zeros(NP * G, dtype=np.float64)
    ids, n_null, n_text = set(), 0, 0
    for f in expression_files(data):
        pf = pq.ParquetFile(f)
        for b in pf.iter_batches(columns=["sample", "cell_line_id", "genes", "expressions"], batch_size=20000):
            smp = b.column("sample").to_pandas().astype(str).to_numpy()
            cl = b.column("cell_line_id").to_pandas().to_numpy(dtype=object)
            miss, null = M.TL.missing_line_ids(cl)
            n_null += int(null.sum())
            n_text += int((miss & ~null).sum())
            ids.update(str(x) for x in cl[~miss])
            g, e = b.column("genes"), b.column("expressions")
            off = np.asarray(g.offsets, dtype=np.int64)
            off = off - off[0]
            tok = np.asarray(g.flatten(), dtype=np.int64)
            val = np.asarray(e.flatten(), dtype=np.float64)
            lens = np.diff(off)
            row = np.repeat(np.arange(len(lens)), lens)
            keep = np.ones(tok.size, dtype=bool)
            keep[off[:-1][lens > 0]] = False                       # entry 0: the marker
            w = wi_of.get_indexer(smp)
            li = li_of.get_indexer(cl.astype(str))
            ln = np.where(miss, nol[0] if nol.size else -1, np.where(li >= 0, lrow[np.maximum(li, 0)], -1))
            r, t, v = row[keep], tok[keep], val[keep]
            ok = (w[r] >= 0) & (t < G)
            well += np.bincount(w[r][ok] * G + t[ok], weights=v[ok], minlength=N * G)
            pi = pmap[w[r][ok], ln[r][ok]]
            ok2 = pi >= 0
            profile += np.bincount(pi[ok2] * G + t[ok][ok2], weights=v[ok][ok2], minlength=NP * G)
    well = well.reshape(N, G)
    return {"well": well, "profile": profile.reshape(NP, G), "token": well.sum(axis=0), "ids": ids,
            "line_id_missing": {"null": n_null, "text": n_text}}


def group_profile_counts(out, prof, wells, lines, G, plates=None):
    """Counts per profile summed over the group-file rows of each profile (optionally only profiles of `plates`)."""
    pb = os.path.join(out, "atlas", "pseudobulk")
    wi_of = pd.Index(wells["sample"].astype(str))
    lk = lines[~lines["no_line_id"].to_numpy(bool)]
    li_of = pd.Index(lk["cell_line_id"].astype(str))
    lrow = lk["line"].to_numpy(np.int64)
    nol = lines.loc[lines["no_line_id"].to_numpy(bool), "line"].to_numpy(np.int64)
    N, NP = len(wells), len(prof)
    pmap = np.full((N, len(lines)), -1, dtype=np.int64)
    pmap[prof["w"].to_numpy(np.int64), prof["line"].to_numpy(np.int64)] = np.arange(NP)
    want = None if plates is None else set(int(p) for p in plates)
    res = {}
    for f in sorted(glob.glob(os.path.join(pb, "group*_profiles.csv"))):
        pr = pd.read_csv(f, dtype={"sample": str, "cell_line_id": str}, keep_default_na=False)
        w = wi_of.get_indexer(pr["sample"].astype(str))
        nl = pr["no_line_id"].astype(str).str.lower().eq("true").to_numpy()
        li = li_of.get_indexer(pr["cell_line_id"].astype(str))
        ln = np.where(nl, nol[0] if nol.size else -1, np.where(li >= 0, lrow[np.maximum(li, 0)], -1))
        pi = pmap[w, ln]
        if want is not None:
            pl = wells["plate"].to_numpy(np.int64)[w]
            sel = np.isin(pl, list(want))
        else:
            sel = np.ones(len(pr), dtype=bool)
        if not sel.any():
            continue
        arr = np.load(os.path.join(os.path.dirname(f), os.path.basename(f).replace("_profiles.csv", ".npy")),
                      mmap_mode="r")
        rows = pr["row"].to_numpy(np.int64)
        for k in np.flatnonzero(sel):
            v = np.asarray(arr[rows[k], :G], dtype=np.float64)
            res[int(pi[k])] = res.get(int(pi[k]), 0.0) + v
    return res


# ============================================================================================ runs
def cli(argv, log, env_extra=None):
    env = dict(os.environ)
    env.setdefault("TAHOEMAP_TEST_MEMORY_GB", str(_mem()))
    env.update(env_extra or {})
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, "w", encoding="utf-8") as fh:
        r = subprocess.run([sys.executable, "-m", "tahoemap", *argv], cwd=REPO, env=env, stdout=fh,
                           stderr=subprocess.STDOUT)
    with open(log, encoding="utf-8", errors="replace") as fh:
        tail = fh.read()[-3000:]
    return r.returncode, tail


def stage_opts(out):
    """The options of the fixture run (run_options.json) as cli flags for build, effects and tensor."""
    o = {}
    p = os.path.join(out, "run_options.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as fh:
            o = json.load(fh)
    res = ["--memory-gb", str(_mem()), "--offline"]
    if o.get("min_cells") is not None:
        res += ["--min-cells", str(o["min_cells"])]
    return res


def run_core(data, out, log_dir, extra_build=(), extra_effects=(), to="tensor", opts=()):
    """build (--to build), then effects..to (two cli calls: the preflight of a fresh output reads REAL_DIMS)."""
    code, tail = cli(["run", "--to", "build", "--data", data, "--out", out, *opts, *extra_build],
                     os.path.join(log_dir, "build.log"))
    if code != 0:
        return code, "build: " + tail
    if to == "build":
        return 0, ""
    code, tail = cli(["run", "--from", "effects", "--to", to, "--data", data, "--out", out, *opts, *extra_effects],
                     os.path.join(log_dir, "effects.log"))
    return code, ("" if code == 0 else "effects/tensor: " + tail)


def copy_atlas(src_out, dest):
    """A copy of the fixture's atlas (and stage stamps) for a unit run that edits or reruns it."""
    if os.path.isdir(dest):
        H.remove_tree(dest)
    os.makedirs(dest)
    shutil.copytree(os.path.join(src_out, "atlas"), os.path.join(dest, "atlas"))
    if os.path.isdir(os.path.join(src_out, "stages")):
        shutil.copytree(os.path.join(src_out, "stages"), os.path.join(dest, "stages"))
    for f in ("run_options.json",):
        if os.path.exists(os.path.join(src_out, f)):
            shutil.copy2(os.path.join(src_out, f), os.path.join(dest, f))
    return dest


class State:
    def __init__(self, ctx):
        self.ctx = ctx
        self.F = Fix(ctx.out, ctx.data)
        self.scratch = os.path.join(ctx.workdir, "core_rules")
        os.makedirs(self.scratch, exist_ok=True)
        self._edited = None

    def s(self, *parts):
        return os.path.join(self.scratch, *parts)

    # ------------------------------------------------------------------ the edited data folder (one run)
    def edited(self):
        """(Fix of the edited run, plan dict). Edits (each recorded in plan): 6 wells of one file get 60 cells with
        cell_line_id null, 20 'nan', 20 ''; two files of two plates merged into one; one sample's barcode field
        split into two values of equal count; the last file of another plate removed (--allow-partial); gene
        metadata without ensembl_id; the output folder named 'x_profiles.csv' inside the data folder, reached through
        a link."""
        if self._edited is not None:
            return self._edited
        src = self.ctx.data
        root = self.s("edited")
        if os.path.isdir(root):
            H.remove_tree(root)
        data = os.path.join(root, "data_e")
        os.makedirs(os.path.join(data, "data"))
        shutil.copytree(os.path.join(src, "metadata"), os.path.join(data, "metadata"))
        gm = os.path.join(data, "metadata", "gene_metadata.parquet")
        pq.write_table(pq.read_table(gm).drop(["ensembl_id"]), gm)
        files = expression_files(src)
        smeta = pd.read_parquet(os.path.join(src, "metadata", "sample_metadata.parquet"))
        plate_of = dict(zip(smeta["sample"].astype(str), smeta["plate"].astype(str)))
        fplate = {f: plate_of.get(str(pq.read_table(f, columns=["sample"]).column("sample")[0]), "") for f in files}
        order = sorted(set(fplate.values()))
        by = {p: [f for f in files if fplate[f] == p] for p in order}
        pa_, pb_ = order[0], order[1]
        fa, fb = by[pa_][-1], by[pb_][0]                           # merged into one file
        pc_ = next(p for p in order[2:] if len(by[p]) > 1)
        frm = by[pc_][-1]                                          # removed (--allow-partial)
        pd_ = next(p for p in order[2:] if p != pc_)
        fe = by[pd_]                                               # cell edits (rewritten)
        keep = [f for f in files if f not in (fa, fb, frm)]
        n_total = len(files) - 1
        present = sorted(keep + ["MERGED"], key=lambda x: files.index(fa) if x == "MERGED" else files.index(x))
        plan = {"merged": [os.path.basename(fa), os.path.basename(fb)], "plates_merged": [pa_, pb_],
                "removed": os.path.basename(frm), "edited_plate": pd_}
        tabs = {f: pq.read_table(f) for f in fe}
        tabs, plan_e = _edit_cells(tabs, fe)
        plan.update(plan_e)
        for k, f in enumerate(present):
            dst = os.path.join(data, "data", f"train-{k:05d}-of-{n_total:05d}.parquet")
            if f == "MERGED":
                ta, tb = pq.read_table(fa), pq.read_table(fb)
                pq.write_table(pa.concat_tables([ta, tb.cast(ta.schema)]), dst)
            elif f in tabs:
                pq.write_table(tabs[f], dst)
            else:
                try:
                    os.symlink(f, dst)
                except OSError:
                    shutil.copy2(f, dst)
        if len(present) != n_total - 1:
            raise RuntimeError(f"edited data: {len(present)} files named for {n_total} - 1")
        link = os.path.join(root, "link_to_data")
        try:
            os.symlink(data, link, target_is_directory=True)
        except OSError:
            link = data
        out = os.path.join(link, "x_profiles.csv")
        code, tail = run_core(data, out, os.path.join(root, "logs"), extra_build=("--allow-partial",),
                              opts=stage_opts(self.ctx.out))
        plan["code"], plan["tail"] = code, tail
        plan["out_real"] = os.path.realpath(out)
        self._edited = (Fix(out, data), plan)
        return self._edited


NO_LINE_ID_FORMS = ["null"] * 60 + ["nan"] * 20 + [""] * 20


def _edit_cells(tabs, files):
    """In the first file: the first 6 samples with >= 20 cells get the 100 cells of NO_LINE_ID_FORMS (in 6 chunks).
    Over every file of the plate: one other sample with an even cell count gets barcode field 1 = value + 1 on half
    of its cells (two values of equal count)."""
    plan = {}
    f0 = files[0]
    t = tabs[f0]
    smp = t.column("sample").to_pandas().astype(str).to_numpy()
    cl = t.column("cell_line_id").to_pandas().to_numpy(dtype=object).copy()
    chunks = np.array_split(np.array(NO_LINE_ID_FORMS, dtype=object), 6)
    used = []
    for s in sorted(set(smp)):
        if len(used) == 6:
            break
        idx = np.flatnonzero(smp == s)
        if idx.size < 20:
            continue
        ch = chunks[len(used)]
        for i, form in zip(idx[:len(ch)], ch):
            cl[i] = None if form == "null" else form
        used.append(s)
    if len(used) < 6:
        raise RuntimeError("edited data: fewer than 6 samples with 20 cells in the first file")
    plan["no_line_id_wells"] = used
    plan["no_line_id_cells"] = {"null": 60, "nan": 20, "": 20}
    tabs[f0] = t.set_column(t.schema.get_field_index("cell_line_id"), "cell_line_id",
                            pa.array([None if x is None else str(x) for x in cl], pa.string()))
    cnt = {}
    for f in files:
        for x in tabs[f].column("sample").to_pylist():
            cnt[str(x)] = cnt.get(str(x), 0) + 1
    for s in sorted(cnt):
        if s in used or cnt[s] % 2 or cnt[s] < 4:
            continue
        vals = set()
        for f in files:
            tt = tabs[f]
            m = tt.column("sample").to_pandas().astype(str).to_numpy() == s
            vals.update(int(b.split("_")[0]) for b in np.asarray(tt.column("BARCODE_SUB_LIB_ID").to_pylist(),
                                                                   dtype=object)[m])
        if len(vals) != 1 or min(vals) >= 96:
            continue
        val = min(vals)
        left = cnt[s] // 2
        for f in files:
            tt = tabs[f]
            m = np.flatnonzero(tt.column("sample").to_pandas().astype(str).to_numpy() == s)
            bc = np.asarray(tt.column("BARCODE_SUB_LIB_ID").to_pylist(), dtype=object)
            for i in m[:left]:
                parts = str(bc[i]).split("_")
                parts[0] = f"{val + 1:02d}"
                bc[i] = "_".join(parts)
            left -= min(left, m.size)
            tabs[f] = tt.set_column(tt.schema.get_field_index("BARCODE_SUB_LIB_ID"), "BARCODE_SUB_LIB_ID",
                                    pa.array([str(x) for x in bc], pa.string()))
        plan["tied_sample"] = s
        plan["tied_values"] = [val, val + 1]
        break
    return tabs, plan


# ============================================================================================ checks (fixture)
def c_complete_version(S):
    F = S.F
    c = F.js(f"{FX}/complete.json")
    st = {}
    for s in ("build", "effects", "tensor"):
        with open(os.path.join(F.out, "stages", f"{s}.json"), encoding="utf-8") as fh:
            st[s] = json.load(fh)
    want = {"build": 4, "effects": 4, "tensor": 3}
    bad = [f"{s} version {st[s].get('version')} (want {v})" for s, v in want.items() if st[s].get("version") != v]
    bad += [f"{s} contract {st[s].get('contract')}" for s in st if st[s].get("contract") != "2.0.0"]
    if c.get("version") != 4:
        bad.append(f"complete.json version {c.get('version')}")
    # planted stop in the flag step: a copy, the flag step raises, no complete.json is left
    M = _mods()
    cp = copy_atlas(F.out, S.s("complete_stop"))
    cj = os.path.join(cp, *FX.split("/"), "complete.json")
    if os.path.exists(cj):
        os.remove(cj)
    orig = M.A.flag_genes

    def boom(*a, **k):
        raise RuntimeError("planted stop in the flag step")
    M.A.flag_genes = boom
    try:
        M.A.run_stage(cp, types.SimpleNamespace(memory_gb=_mem(), vehicle=None, exclude_plates=None,
                                                plate_factor_min_cpm=0.0))
        bad.append("the planted stop did not stop effects")
    except RuntimeError as e:
        if "planted stop" not in str(e):
            bad.append(f"other stop: {e}")
    finally:
        M.A.flag_genes = orig
    if os.path.exists(cj):
        bad.append("complete.json written by a stopped effects run")
    return (not bad), "; ".join(bad) or f"versions {want}, contract 2.0.0, stopped run left no complete.json"


def c_every_token_column(S):
    F = S.F
    M = _mods()
    gm = pd.read_parquet(os.path.join(F.data, "metadata", "gene_metadata.parquet"))
    G = int(pd.to_numeric(gm["token_id"]).max()) + 1
    bad = []
    if len(F.genes) != G or F.dims["G"] != G:
        bad.append(f"genes.parquet {len(F.genes)} rows, dims G {F.dims['G']}, metadata max token + 1 = {G}")
    from tahoemap.schema_parts import core as part
    n_arr = 0
    for fs in part.FILESPECS:
        if fs.kind != "npy" or "gene" not in tuple(fs.axes or ()) or "*" in fs.path or "{" in fs.path:
            continue
        p = F.p(fs.path)
        if not os.path.exists(p):
            continue
        a = np.load(p, mmap_mode="r")
        n_arr += 1
        if a.shape[list(fs.axes).index("gene")] != G:
            bad.append(f"{fs.path} shape {a.shape}")
        del a
    rc = F.recount()
    zero = rc["token"] == 0
    tok = F.genes["token_id"].to_numpy(np.int64)
    m = F.mask("no_reads_in_source", (G,))
    if not np.array_equal(m[np.argsort(tok)], zero):
        bad.append(f"no_reads_in_source {int(m.sum())} set, recount {int(zero.sum())} zero-read tokens")
    gk = M.keys.read(F.out, "gene")
    if "gene_key_tie_group" in gk:
        tg = gk["gene_key_tie_group"].to_numpy()
        zc = np.flatnonzero(zero[tok])
        if zc.size and np.unique(tg[zc]).size != 1:
            bad.append(f"zero-read tokens in {np.unique(tg[zc]).size} tie groups")
    zc = np.flatnonzero(zero[tok])
    for name in ("W1", "Z", "DD_lfc"):
        a = np.asarray(F.npy(f"{FX}/{name}.npy")[:, zc])
        if not np.isfinite(a).all():
            bad.append(f"{name}: {int((~np.isfinite(a)).sum())} non-finite values at zero-read tokens")
    return (not bad), "; ".join(bad) or f"G {G}, {n_arr} token arrays, {int(zero.sum())} zero-read tokens finite"


def c_every_line_written(S):
    """The fixture and the planted run (small_line: a line of 150 cells in 12 wells of one plate): every line a row
    of lines.parquet with finite line_cpm and A / DD_A values, the flag = n_cells rule; the planted line has 150 cells,
    its flag set, finite A, DD_A and tensor DDL_lfc values."""
    bad, txt = _lines_written(S.F)
    P, plan = _planted_or_fail(S)
    b2, _ = _lines_written(P)
    bad += [f"planted run: {b}" for b in b2]
    pl = plan["small_line"]
    row = P.lines[P.lines["cell_line_id"].astype(str) == pl["cell_line_id"]]
    if len(row) != 1:
        return False, "; ".join(bad + [f"planted line {pl['cell_line_id']}: {len(row)} rows"])
    li = int(row["line"].iloc[0])
    n_src = sum(int(np.sum(np.asarray(pq.read_table(f, columns=["cell_line_id"]).column("cell_line_id")
                                      .to_pylist(), dtype=object) == pl["cell_line_id"]))
                for f in expression_files(P.data))
    Lp = len(P.lines)
    fin = {"line_cpm": bool(np.isfinite(np.asarray(P.npy(f"{FX}/line_cpm.npy")[li])).all()),
           "A": bool(np.isfinite(np.asarray(P.npy(f"{FX}/A.npy"))[:, li]).any()),
           "DD_A": bool(np.isfinite(np.asarray(P.npy(f"{FX}/DD_A.npy"))[:, li]).any()),
           "DDL_lfc": bool(np.isfinite(np.asarray(P.npy(f"{TD}/DDL_lfc.npy")[:, :, li])).any())}
    flag = bool(P.mask("line_cells_lt_min_line_cells", (Lp,))[li])
    if int(row["n_cells"].iloc[0]) != n_src or n_src != pl["n_cells"] or not flag or not all(fin.values()):
        bad.append(f"planted line {li}: n_cells {int(row['n_cells'].iloc[0])} (source {n_src}), flag {flag}, "
                   f"finite {fin}")
    return (not bad), "; ".join(bad) or f"{txt}; planted line {li}: {n_src} cells, flag set, finite line_cpm, A, " \
                                        f"DD_A, DDL_lfc"


def _lines_written(F):
    rc = F.recount()
    L = len(F.lines)
    want = len(rc["ids"]) + (1 if sum(rc["line_id_missing"].values()) else 0)
    bad = []
    if L != want:
        bad.append(f"lines.parquet {L} rows, recount {want}")
    lc = F.npy(f"{FX}/line_cpm.npy")
    ok = F.lines["line_tot"].to_numpy(np.float64) > 0
    fin = np.isfinite(np.asarray(lc)).all(axis=1)
    if not fin[ok].all():
        bad.append(f"line_cpm rows not finite for lines {np.flatnonzero(ok & ~fin).tolist()}")
    for name, ax in (("A", 1), ("DD_A", 1)):
        a = np.asarray(F.npy(f"{FX}/{name}.npy"))
        lines_ok = np.isfinite(a).any(axis=0) if a.shape[1] == L else np.isfinite(a).any(axis=1)
        if not lines_ok.all():
            bad.append(f"{name}: lines without a finite value {np.flatnonzero(~lines_ok).tolist()}")
    thr = _mods().flags.threshold("line_cells_lt_min_line_cells", "min_line_cells")
    m = F.mask("line_cells_lt_min_line_cells", (L,))
    exp = F.lines["n_cells"].to_numpy(np.int64) < thr
    if not np.array_equal(m, exp):
        bad.append(f"line_cells_lt_min_line_cells {np.flatnonzero(m).tolist()} vs n_cells rule {np.flatnonzero(exp)}")
    return bad, f"{L} lines; line_cpm finite; flag = n_cells < {thr:g}"


def c_every_well_flagged(S):
    F = S.F
    sm = pd.read_csv(os.path.join(F.out, "atlas", "sample_map.csv"), dtype={"sample": str}, keep_default_na=False)
    W = F.wells
    bad = []
    if len(W) != len(sm):
        bad.append(f"wells {len(W)} vs sample_map {len(sm)}")
    fw = (S.ctx.truth.get("failed_well") or {}).get("sample")
    if not fw:
        raise H.Skip("truth has no failed_well")
    hit = np.flatnonzero(W["sample"].astype(str).to_numpy() == fw)
    if hit.size != 1:
        return False, f"failed well {fw}: {hit.size} rows"
    w = int(hit[0])
    G = F.dims["G"]
    wc = np.asarray(F.npy(f"{TD}/well_counts.npy")[w])
    has = wc > 0
    for name in ("W1", "Z"):
        v = np.asarray(F.npy(f"{FX}/{name}.npy")[w])
        if not np.isfinite(v[has]).all():
            bad.append(f"{name} of the failed well: {int((~np.isfinite(v[has])).sum())} non-finite where counted")
    a = np.asarray(F.npy(f"{FX}/A.npy")[w])
    if not np.isfinite(a).any():
        bad.append("A of the failed well not finite")
    m = F.mask("well_cells_lt_low_same_drug_gt_high", (len(W),))
    if not m[w]:
        bad.append("well_cells_lt_low_same_drug_gt_high not set on the failed well")
    d = int(W["dd"].iloc[w])
    used = np.asarray(F.dds["used_w"].iloc[d], dtype=np.int64)
    alln = np.flatnonzero(W["dd"].to_numpy(np.int64) == d)
    if not np.array_equal(np.sort(used), np.sort(alln)):
        bad.append(f"dd {d}: used wells {sorted(used.tolist())} vs all wells {sorted(alln.tolist())}")
    W2 = np.asarray(F.npy(f"{FX}/W2.npy")[np.sort(alln)], dtype=np.float64)
    with np.errstate(all="ignore"):
        mean = np.nanmean(W2, axis=0)
    dl = np.asarray(F.npy(f"{FX}/DD_lfc.npy")[d], dtype=np.float64)
    diff = np.nanmax(np.abs(mean - dl)) if np.isfinite(dl).any() else np.inf
    if not diff <= 1e-5:
        bad.append(f"DD_lfc of the failed well's dd differs from the mean over all its wells by {diff:.3g}")
    NP = len(F.profiles())
    n_comp = len(F.pq(f"{FX}/composition_shift.parquet"))
    if n_comp != NP:
        bad.append(f"composition_shift {n_comp} rows, NP {NP}")
    _ = G
    return (not bad), "; ".join(bad) or f"failed well {fw} kept with values and the flag; DD_lfc = mean of all wells"


def c_vehicle_dd_row(S):
    F = S.F
    W, D = F.wells, F.dds
    sm = pd.read_csv(os.path.join(F.out, "atlas", "sample_map.csv"), dtype={"sample": str, "drug": str},
                     keep_default_na=False).set_index("sample").reindex(W["sample"].astype(str))
    drug = sm["drug"].astype(str).str.strip().to_numpy()
    conc = W["conc"].to_numpy(np.float64)
    bad = []
    veh = W["is_vehicle"].to_numpy(bool)
    pairs = set(zip(drug[veh], np.round(conc[veh], 9)))
    vd = D[D["is_vehicle"].to_numpy(bool)]
    if len(vd) != len(pairs):
        bad.append(f"{len(vd)} vehicle dd rows for {len(pairs)} (drug, conc) pairs")
    want_D = len(set(zip(drug, np.nan_to_num(np.round(conc, 9), nan=-1.0),
                         np.where(np.isnan(conc), W["plate"].to_numpy(np.int64), -1))))
    if len(D) != want_D:
        bad.append(f"D {len(D)} vs recount {want_D}")
    for name, path in (("DD_lfc", f"{FX}/DD_lfc.npy"),):
        a = np.asarray(F.npy(path)[vd["dd"].to_numpy(np.int64)])
        if not np.isfinite(a).any(axis=1).all():
            bad.append(f"{name} vehicle rows without a finite value")
    a = np.asarray(F.npy(f"{TD}/DDL_lfc.npy")[:, vd["dd"].to_numpy(np.int64), :])
    if not np.isfinite(a).any():
        bad.append("DDL_lfc of the vehicle rows not finite")
    wcsv = pd.read_csv(F.p(f"{FX}/wells.csv"), keep_default_na=False)
    if "drugdose_row" in wcsv and "is_dmso" in wcsv:
        isv = wcsv["is_dmso"].astype(str).str.lower().isin(("true", "1"))
        if not (pd.to_numeric(wcsv.loc[isv, "drugdose_row"]) == -1).all():
            bad.append("legacy wells.csv drugdose_row of vehicle wells is not -1")
    return (not bad), "; ".join(bad) or f"D {len(D)}, {len(vd)} vehicle rows, finite"


def c_legacy_units(S):
    """10-core 3.11: the legacy CSV views as the rule states them (the content the e1e107c readers now see): genes.csv
    G rows of kind 'gene', n_lines_expressing = lines set in neither line_cpm_lt_frac_median_line nor line_no_reads
    (0 for a token without reads: review CORE-R3); wells.csv N rows with dd, vp and position_donors_used_median;
    drugdose.csv D rows, vehicle rows included, no annotation column, flags = registry ids, plates in plate order;
    lines.csv without driver_changes."""
    F = S.F
    M = _mods()
    G, N, L, D = (int(F.dims[k]) for k in ("G", "N", "L", "D"))
    bad = []
    g = pd.read_csv(F.p(f"{FX}/genes.csv"), keep_default_na=False)
    lm = F.mask("line_cpm_lt_frac_median_line", (L, G)) | F.mask("line_no_reads", (L, G))
    zero = F.genes["reads_total"].to_numpy(np.int64) == 0 if "reads_total" in F.genes else np.zeros(G, bool)
    if len(g) != G or set(g["kind"]) != {"gene"}:
        bad.append(f"genes.csv {len(g)} rows (G {G}), kinds {sorted(set(g['kind']))}")
    elif not (g["n_lines_expressing"].to_numpy(np.int64) == (~lm).sum(axis=0)).all():
        bad.append("genes.csv n_lines_expressing != lines set in neither line_cpm_lt_frac_median_line nor "
                   "line_no_reads")
    elif zero.any() and int(g["n_lines_expressing"].to_numpy()[zero].max()) != 0:
        bad.append("genes.csv: a token without reads is counted as expressed in a line")
    w = pd.read_csv(F.p(f"{FX}/wells.csv"), keep_default_na=False)
    miss = [c for c in ("dd", "vp", "position_donors_used_median") if c not in w]
    if len(w) != N or miss:
        bad.append(f"wells.csv {len(w)} rows (N {N}), missing {miss}")
    d = pd.read_csv(F.p(f"{FX}/drugdose.csv"), keep_default_na=False, dtype={"dose": str})
    ann = [c for c in ("targets", "moa_fine", "moa_broad", "approved") if c in d]
    veh = set(F.dds.loc[F.dds["is_vehicle"].to_numpy(bool), "drug"].astype(str))
    if len(d) != D or ann or not veh <= set(d["drug"].astype(str)):
        bad.append(f"drugdose.csv {len(d)} rows (D {D}), annotation columns {ann}, vehicle rows {sorted(veh)}")
    known = set(M.flags.ids())
    ids = {x.strip() for v in d["flags"].astype(str) for x in v.split(";") if x.strip()}
    if ids - known:
        bad.append(f"drugdose.csv flags not registry ids: {sorted(ids - known)[:3]}")
    order = {str(x): i for i, x in enumerate(F.pq(f"{FX}/plates.parquet")["plate_label"].astype(str))}
    unordered = [v for v in d["plates"].astype(str) if v and
                 [order.get(x, -1) for x in v.split(",")] != sorted(order.get(x, -1) for x in v.split(","))]
    if unordered:
        bad.append(f"drugdose.csv plates not in plate order: {unordered[:2]}")
    li = pd.read_csv(F.p(f"{FX}/lines.csv"), keep_default_na=False)
    if len(li) != L or "driver_changes" in li or "Organ" in li:
        bad.append(f"lines.csv {len(li)} rows (L {L}) or genotype columns present")
    return (not bad), "; ".join(bad) or (
        f"genes.csv {G} rows (tokens without reads {int(zero.sum())}, expressed in "
        f"{int(g['n_lines_expressing'].to_numpy()[zero].max()) if zero.any() else 0} lines); wells.csv {N} rows; "
        f"drugdose.csv {D} rows ({len(veh)} vehicle drug(s)), {len(ids)} flag ids, plates in plate order; "
        f"lines.csv {L} rows")


def c_tensor_checks(S):
    F = S.F
    M = _mods()
    ti = F.js(f"{TD}/info.json")
    bad = [f"{k} = {ti.get(k)}" for k in ("check_W1_max_diff", "check_W1_raw_max_diff", "check_W2_max_diff")
           if ti.get(k) != 0.0]
    cp = copy_atlas(F.out, S.s("tensor_corrupt"))
    w1 = np.load(os.path.join(cp, *FX.split("/"), "W1.npy"), mmap_mode="r+")
    fin = np.argwhere(np.isfinite(np.asarray(w1)))
    r, c = (int(x) for x in fin[len(fin) // 2])
    w1[r, c] += 1.0
    w1.flush()
    del w1
    try:
        M.TN.run_stage(cp, types.SimpleNamespace(memory_gb=_mem(), tensor_dtype="float32", no_well_tensor=True))
        bad.append("tensor ran on a corrupted W1")
    except M.TN.TensorCheck as e:
        msg = str(e)
        if "W1" not in msg or str(c) not in msg:
            bad.append(f"message does not name W1 and column {c}: {msg[:200]}")
    return (not bad), "; ".join(bad) or f"checks 0.0; corrupted W1[{r}, {c}] stopped tensor naming W1 and {c}"


def c_tensor_values_and_flags(S):
    F = S.F
    M = _mods()
    dims = F.dims
    G, N, L, D = dims["G"], dims["N"], dims["L"], dims["D"]
    bad = []
    prof = F.profiles()
    pw, pl = prof["w"].to_numpy(np.int64), prof["line"].to_numpy(np.int64)
    plate = F.wells["plate"].to_numpy(np.int64)
    base = np.asarray(F.npy(f"{FX}/plate_base.npy"))                      # (P, L, G)
    R = F.npy(f"{TD}/R.npy") if os.path.exists(F.p(f"{TD}/R.npy")) else None
    if R is not None:
        Rp = np.asarray(R[:, pw, pl])                                       # (G, NP)
        bf = np.isfinite(base[plate[pw], pl, :]).T
        n_bad = int((bf & ~np.isfinite(Rp)).sum())
        if n_bad:
            bad.append(f"R: {n_bad} non-finite values where the profile exists and the baseline is finite")
    used = [np.asarray(x, dtype=np.int64) for x in F.dds["used_w"]]
    has = np.zeros((D, L), dtype=bool)
    pres = np.zeros((N, L), dtype=bool)
    pres[pw, pl] = True
    for d, ii in enumerate(used):
        if ii.size:
            has[d] = pres[ii].any(axis=0)
    ddl = np.asarray(F.npy(f"{TD}/DDL_lfc.npy"))                           # (G, D, L)
    anyb = np.isfinite(base).any(axis=0).T                                  # (G, L)
    exp = has[None, :, :] & anyb[:, None, :]
    n_bad = int((exp & ~np.isfinite(ddl)).sum())
    if n_bad > 0:
        # a dd/line whose used wells' baselines are all NaN for the gene is allowed: recheck strictly
        strict = 0
        for d, ii in enumerate(used):
            for line in np.flatnonzero(has[d]):
                ww = ii[pres[ii, line]]
                okg = np.isfinite(base[plate[ww], line, :]).any(axis=0)
                strict += int((okg & ~np.isfinite(ddl[:, d, line])).sum())
        if strict:
            bad.append(f"DDL_lfc: {strict} non-finite values where a used profile and its baseline exist")
    lc = np.asarray(F.npy(f"{FX}/line_cpm.npy"), dtype=np.float64)
    med = F.genes["median_line_cpm"].to_numpy(np.float64)
    frac = M.flags.threshold("line_cpm_lt_frac_median_line", "frac")
    m = F.mask("line_cpm_lt_frac_median_line", (L, G))
    with np.errstate(invalid="ignore"):
        rule = lc < frac * med[None, :]
    if not np.array_equal(m, rule):
        bad.append(f"line_cpm_lt_frac_median_line differs from the rule at {int((m != rule).sum())} positions")
    em = F.p(f"{FX}/expr_mask.npy")
    if os.path.exists(em):
        e = np.load(em)
        mz = m | F.mask("line_no_reads", (L, G))
        if e.shape == m.shape and not np.array_equal(e, ~mz):
            bad.append(f"legacy expr_mask is not the complement of the two flags at {int((e == mz).sum())} positions")
    if R is not None and os.path.exists(F.p(f"{TD}/R_W0.npy")):
        RW = F.npy(f"{TD}/R_W0.npy")
        dw = F.npy(f"{TD}/DDL_lfc_W0.npy")
        rng = np.random.default_rng(0)
        worst = 0.0
        n = 0
        for _ in range(1000):
            d = int(rng.integers(D))
            if used[d].size == 0:
                continue
            g, line = int(rng.integers(G)), int(rng.integers(L))
            v = np.asarray(RW[g, used[d], line], dtype=np.float64)
            if not np.isfinite(v).any():
                continue
            worst = max(worst, abs(float(np.nanmean(v)) - float(dw[g, d, line])))
            n += 1
        if worst > 1e-6:
            bad.append(f"DDL_lfc_W0 vs mean of R_W0 over used wells: max diff {worst:.3g} over {n} cells")
    return (not bad), "; ".join(bad) or "R and DDL finite where profiles and baselines exist; flag = rule"


def c_line_measured_flag(S):
    F = S.F
    L, G = F.dims["L"], F.dims["G"]
    p = F.p(f"{TD}/line_measured.npy")
    if not os.path.exists(p):
        return False, "tensor/line_measured.npy missing"
    lm = np.load(p)
    f1 = F.mask("line_cpm_lt_frac_median_line", (L, G))
    f2 = F.mask("line_cpm_lt_frac_pooled_cpm", (L, G))
    f3 = F.mask("line_no_reads", (L, G))
    want = ~(f1 | f2 | f3)
    if lm.shape != want.shape:
        return False, f"shape {lm.shape} vs {want.shape}"
    n = int((lm != want).sum())
    zero = F.genes["reads_total"].to_numpy(np.int64) == 0
    nz = int(lm[:, zero].sum())
    ok = n == 0 and nz == 0
    return ok, (f"{n} positions differ; {nz} positions of tokens without reads measured" if not ok else
                f"line_measured = not (either line CPM flag or line_no_reads); {int(zero.sum())} tokens without "
                "reads measured in no line")


def c_r_raw_derivation(S):
    F = S.F
    M = _mods()
    if not os.path.exists(F.p(f"{TD}/R_W0.npy")):
        raise H.Skip("no well tensor (--no-well-tensor)")
    G = F.dims["G"]
    prof = F.profiles()
    comp = F.pq(f"{FX}/composition_shift.parquet")
    plates = sorted(set(F.wells["plate"].to_numpy(np.int64).tolist()))[:2]
    cnt = group_profile_counts(F.out, prof, F.wells, F.lines, G, plates)
    base = F.npy(f"{FX}/plate_base.npy")
    RW = F.npy(f"{TD}/R_W0.npy")
    pw, pl = prof["w"].to_numpy(np.int64), prof["line"].to_numpy(np.int64)
    plate = F.wells["plate"].to_numpy(np.int64)
    tot = comp["total_counts"].to_numpy(np.float64)
    sh = comp["shift_log2"].to_numpy(np.float64)
    tok = F.genes["token_id"].to_numpy(np.int64)                         # the gene axis is col: token_of[col]
    worst, n = 0.0, 0
    for pi, c in cnt.items():
        y = M.A.log_cpm(c[None, tok], np.array([tot[pi]]))[0].astype(np.float64)
        r = y - np.asarray(base[plate[pw[pi]], pl[pi]], dtype=np.float64)
        got = np.asarray(RW[:, pw[pi], pl[pi]], dtype=np.float64) + sh[pi]
        ok = np.isfinite(r)
        if (np.isfinite(got) != ok).any():
            return False, f"profile {pi}: finite pattern differs"
        worst = max(worst, float(np.max(np.abs(got[ok] - r[ok]))) if ok.any() else 0.0)
        n += 1
    return worst <= 1e-5, f"{n} profiles of plates {plates}: max |R_W0 + shift - (Y - base)| = {worst:.3g}"


def c_token_set_one_token(S):
    F = S.F
    M = _mods()
    G = F.dims["G"]
    tok = F.genes["token_id"].to_numpy(np.int64)
    rc = F.recount()["token"]
    cols = [c for c in np.linspace(0, G - 1, 40).astype(int) if rc[tok[c]] > 0][:5]
    sets = {f"t{c}": [int(tok[c])] for c in cols}
    res = M.A.token_set_effects(F.out, sets, _mem())
    worst = {}
    for c in cols:
        r = res[f"t{c}"]
        for name in ("W1", "W1_raw", "Z", "Z_unscaled", "DD_lfc", "DD_z"):
            a = np.asarray(F.npy(f"{FX}/{name}.npy")[:, c], dtype=np.float64)
            b = np.asarray(r[name], dtype=np.float64)
            if (np.isfinite(a) != np.isfinite(b)).any():
                worst[name] = np.inf
                continue
            ok = np.isfinite(a)
            worst[name] = max(worst.get(name, 0.0), float(np.max(np.abs(a[ok] - b[ok]))) if ok.any() else 0.0)
    bad = {k: v for k, v in worst.items() if not v <= 1e-6}
    return (not bad), f"5 tokens {cols}: max diffs " + ", ".join(f"{k} {v:.2g}" for k, v in worst.items())


OLD_EQ_TOL = 1e-5
# Runs `python -m tahoemap` of this repository with the e1e107c pass-1 plate factors f1 put in place of the new ones:
# the first plate-factor median of every sweeps call (sweep A) returns, per candidate group, the e1e107c factor of the
# group's wells (argv[1]: one value per well w, NaN where the old run has none). argv[2]: report json; then the cli.
INJECT_F1 = r'''
import json, sys
import numpy as np
from tahoemap import atlas_core as A, cli
f1_w = np.load(sys.argv[1])
st = {"v": None, "n": 0, "groups": []}
orig_raw, orig_sweeps = A._raw_fac, A.sweeps
def sweeps(ctx, v, wr):
    st["v"], st["n"] = v, 0
    return orig_sweeps(ctx, v, wr)
def raw_fac(ratio, pf_cols):
    raw, fac = orig_raw(ratio, pf_cols)
    st["n"] += 1
    if st["n"] == 1:
        gw = st["v"].g_of_w
        for g in range(fac.size):
            x = np.unique(f1_w[gw == g])
            x = x[np.isfinite(x)]
            st["groups"].append({"g": g, "new": float(fac[g]), "old": [float(y) for y in x]})
            if x.size == 1:
                fac[g] = x[0]
    return raw, fac
A._raw_fac, A.sweeps = raw_fac, sweeps
try:
    cli.main(sys.argv[3:])
finally:
    with open(sys.argv[2], "w", encoding="utf-8") as fh:
        json.dump(st["groups"], fh)
'''


def _oldeq_data(S, root):
    """(data folder, failed sample): the seed's synthetic data without plants, with the cells and the
    sample_metadata row of the e1e107c failed well (ground_truth.json failed_well) removed. Reused when its record
    names the same seed."""
    data = os.path.join(root, "data")
    rec_p = os.path.join(root, "data_record.json")
    seed = int(getattr(S.ctx, "seed", 0) or 0)
    if os.path.exists(rec_p):
        with open(rec_p, encoding="utf-8") as fh:
            rec = json.load(fh)
        if rec.get("seed") == seed and os.path.isdir(data):
            return data, rec["sample"]
    if os.path.isdir(data):
        H.remove_tree(data)
    r = subprocess.run([sys.executable, os.path.join(HERE, "make_synthetic_tahoe.py"), data, "--seed", str(seed),
                        "--plants", "none"], cwd=REPO, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"generator failed: {r.stdout[-1000:]}{r.stderr[-1000:]}")
    with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
        smp = str(json.load(fh)["failed_well"]["sample"])
    import pyarrow.compute as pc
    n_cells = 0
    for f in expression_files(data):
        t = pq.read_table(f)
        keep = pc.not_equal(t.column("sample").cast(pa.string()), smp)
        n = t.num_rows - int(pc.sum(keep.cast(pa.int64())).as_py() or 0)
        if n:
            n_cells += n
            pq.write_table(t.filter(keep), f)
    sp = os.path.join(data, "metadata", "sample_metadata.parquet")
    t = pq.read_table(sp)
    pq.write_table(t.filter(pc.not_equal(t.column("sample").cast(pa.string()), smp)), sp)
    with open(rec_p, "w", encoding="utf-8") as fh:
        json.dump({"seed": seed, "sample": smp, "cells_removed": n_cells}, fh)
    return data, smp


def _eq_cmp(o, n):
    """(values, differing, max |diff|): differing = finite in one array only, or |n - o| > 1e-5 x max(1, |o|)."""
    o = np.asarray(o, dtype=np.float64)
    n = np.asarray(n, dtype=np.float64)
    fo, fn = np.isfinite(o), np.isfinite(n)
    both = fo & fn
    d = np.where(both, np.abs(n - np.where(both, o, 0.0)), 0.0)
    bad = (fo != fn) | (d > OLD_EQ_TOL * np.maximum(1.0, np.abs(np.where(both, o, 0.0))))
    return int(o.size), int(bad.sum()), float(d.max()) if d.size else 0.0


class _OldMap:
    """Rows and columns of the e1e107c effects outputs mapped onto a new output: wells by sample, lines by
    cell_line_id, drug-doses by (drug, conc), plates by label; columns by token, comparable where the old expr_mask
    is true in every line."""

    def __init__(self, old_fx, new_fx):
        self.O, self.N = old_fx, new_fx
        og = pd.read_csv(os.path.join(old_fx, "genes.csv"))
        og = og[og["kind"] == "gene"]
        ng = pd.read_parquet(os.path.join(new_fx, "keys", "genes.parquet"))
        col_of = dict(zip(ng["token_id"].astype(np.int64), ng["col"].astype(np.int64)))
        oc = og["col"].to_numpy(np.int64)
        miss = [int(t) for t in og["token"] if int(t) not in col_of]
        if miss:
            raise RuntimeError(f"old gene tokens without a new column: {miss[:5]}")
        nc = np.array([col_of[int(t)] for t in og["token"]], dtype=np.int64)
        em = np.load(os.path.join(old_fx, "expr_mask.npy"))[:, oc]
        comp = em.all(axis=0)
        self.n_old_cols, self.n_comp = int(oc.size), int(comp.sum())
        self.oc, self.nc = oc[comp], nc[comp]
        self.ow = pd.read_csv(os.path.join(old_fx, "wells.csv"), dtype={"sample": str})
        nw = pd.read_parquet(os.path.join(new_fx, "wells.parquet"))
        w_of = dict(zip(nw["sample"].astype(str), nw["w"].astype(np.int64)))
        self.w = np.array([w_of.get(s, -1) for s in self.ow["sample"]], dtype=np.int64)
        od = pd.read_csv(os.path.join(old_fx, "drugdose.csv"))
        nd = pd.read_parquet(os.path.join(new_fx, "drugdoses.parquet"))
        d_of = {(str(a), round(float(c), 9)): int(d) for a, c, d in zip(nd["drug"], nd["conc"], nd["dd"])}
        self.d = np.array([d_of.get((str(a), round(float(c), 9)), -1) for a, c in zip(od["drug"], od["conc"])],
                          dtype=np.int64)
        self.od = od
        ol = pd.read_csv(os.path.join(old_fx, "lines.csv"), dtype={"cell_line_id": str})
        nl = pd.read_parquet(os.path.join(new_fx, "keys", "lines.parquet"))
        l_of = dict(zip(nl["cell_line_id"].astype(str), nl["line"].astype(np.int64)))
        self.l = np.array([l_of.get(x, -1) for x in ol["cell_line_id"]], dtype=np.int64)
        op = pd.read_csv(os.path.join(old_fx, "plates.csv"))
        npk = pd.read_parquet(os.path.join(new_fx, "keys", "plates.parquet"))
        p_of = dict(zip(npk["plate_label"].astype(str), npk["plate"].astype(np.int64)))
        self.p = np.array([p_of.get(str(x), -1) for x in op.iloc[:, 0]], dtype=np.int64)
        self.unmapped = {k: int((getattr(self, k) < 0).sum()) for k in ("w", "d", "l", "p")}
        dr = self.ow["drugdose_row"].to_numpy(np.int64)
        used = self.ow["used_in_drugdose"].astype(str).str.lower().isin(["true", "1"]).to_numpy()
        self.used = [np.flatnonzero(used & (dr == k)) for k in range(len(od))]
        ps = pd.read_csv(os.path.join(old_fx, "plate_scale.csv"))
        f1_of = {}
        for g, x in zip(ps["group"].astype(str), ps["factor_pass1"].astype(np.float64)):
            f1_of.setdefault(g, set()).add(float(x))
        self.f1_groups_ambiguous = sorted(g for g, s in f1_of.items() if len(s) != 1)
        self.f1_old = np.array([min(f1_of.get(str(g), {np.nan})) for g in self.ow["plate_scale_group"]])
        gid = pd.to_numeric(self.ow["plate_scale_group_id"], errors="coerce").to_numpy(np.float64)
        FG = np.load(os.path.join(old_fx, "plate_scale_gene.npy"))[:, self.oc].astype(np.float64)
        self.fg_old = np.where(np.isfinite(gid)[:, None], FG[np.where(np.isfinite(gid), gid, 0).astype(np.int64)],
                               1.0)

    def old(self, name):
        return np.load(os.path.join(self.O, name + ".npy"))

    def new(self, fx, name):
        return np.load(os.path.join(fx, name + ".npy"))


def _oldeq_pairs(M, fx):
    """[(name, old values, new values)] of the 10.2 equal list for the new effects folder fx."""
    O = M.old
    N = lambda n: M.new(fx, n)                                          # noqa: E731
    oc, nc, w, d, l, p = M.oc, M.nc, M.w, M.d, M.l, M.p
    oW1, oW2 = O("W1")[:, oc].astype(np.float64), O("W2")[:, oc].astype(np.float64)
    zfg = O("Z")[:, oc].astype(np.float64) * M.fg_old
    nw = pd.read_parquet(os.path.join(fx, "wells.parquet")).set_index("w")
    ng = pd.read_parquet(os.path.join(fx, "genes.parquet")).set_index("col")
    drug = ~M.ow["is_dmso"].astype(str).str.lower().isin(["true", "1"]).to_numpy()
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        sub = oW2[drug]
        c = np.nanmedian(sub, axis=0)
        s = 1.4826 * np.nanmedian(np.abs(sub - c), axis=0)
        sd = np.nanstd(sub, axis=0)
        s = np.where((s > 0) & np.isfinite(s), s, np.where(sd > 0, sd, np.nan))
        w0 = np.stack([np.nanmean(oW1[ii], axis=0) if ii.size else np.full(oc.size, np.nan) for ii in M.used])
        zk = []
        for ii in M.used:
            V = zfg[ii]
            k = np.isfinite(V).sum(axis=0)
            zk.append(np.where(k > 0, np.nansum(V, axis=0) / np.sqrt(np.maximum(k, 1)), np.nan))
        zk = np.stack(zk)
        nA = N("A")
        au = np.stack([np.nanmean(nA[w[ii]][:, l], axis=0) if ii.size else np.full(l.size, np.nan)
                       for ii in M.used])
    src = ng.loc[nc, "gene_scale_source"].to_numpy(np.int64)
    lines_ = lambda a, rows: a[rows][:, l]                              # noqa: E731
    return [
        ("line_cpm", O("line_cpm")[:, oc], N("line_cpm")[l][:, nc]),
        ("plate_offset", O("plate_offset")[:, oc], N("plate_offset")[p][:, nc]),
        ("composition shift", M.ow["composition_shift_log2"].to_numpy(np.float64),
         nw.loc[w, "composition_shift_log2"].to_numpy(np.float64)),
        ("W1", oW1, N("W1")[w][:, nc]),
        ("position effect (W1 - W2)", oW1 - oW2, N("position_effect")[w][:, nc]),
        ("W2", oW2, N("W2")[w][:, nc]),
        ("gene centre of W2", c, ng.loc[nc, "gene_center"].to_numpy(np.float64)),
        ("gene scale of W2", s[src < 2], ng.loc[nc, "gene_scale"].to_numpy(np.float64)[src < 2]),
        ("Z_unscaled vs Z x FG", zfg, N("Z_unscaled")[w][:, nc]),
        ("DD_lfc", O("DD_lfc")[:, oc], N("DD_lfc")[d][:, nc]),
        ("DD_poseff", O("DD_poseff")[:, oc], N("DD_poseff")[d][:, nc]),
        ("DD_lfc_W0 vs mean W1", w0, N("DD_lfc_W0")[d][:, nc]),
        ("DD_z_unscaled vs sum(Z x FG)/sqrt(k)", zk, N("DD_z_unscaled")[d][:, nc]),
        ("A2", O("A2"), lines_(N("A2"), w)),
        ("zA", O("zA"), lines_(N("zA"), w)),
        ("DD_A", O("DD_A"), lines_(N("DD_A"), d)),
        ("DD_Az", O("DD_Az"), lines_(N("DD_Az"), d)),
        ("DD_A_uncorrected vs mean A", au, lines_(N("DD_A_uncorrected"), d))]


OLD_EQ_F1 = ("position effect (W1 - W2)", "W2", "gene centre of W2", "gene scale of W2", "Z_unscaled vs Z x FG",
             "DD_lfc", "DD_poseff", "DD_z_unscaled vs sum(Z x FG)/sqrt(k)")


def _oldeq_expected_ne(M, fx):
    """'name differing/values' of the expected-not-equal list (plate factors and what reads them; called sets)."""
    O = M.old
    N = lambda n: M.new(fx, n)                                          # noqa: E731
    oc, nc, w, d, l = M.oc, M.nc, M.w, M.d, M.l
    nw = pd.read_parquet(os.path.join(fx, "wells.parquet")).set_index("w")
    nd = pd.read_parquet(os.path.join(fx, "drugdoses.parquet")).set_index("dd")
    ps = pd.read_csv(os.path.join(M.O, "plate_scale.csv"))
    f2_of = dict(zip(ps["group"].astype(str), ps["factor"].astype(np.float64)))
    f2_old = np.array([f2_of.get(str(g), np.nan) for g in M.ow["plate_scale_group"]])
    pairs = [("factor", f2_old, nw.loc[w, "plate_factor"].to_numpy(np.float64)),
             ("Z", O("Z")[:, oc], N("Z")[w][:, nc]), ("DD_z", O("DD_z")[:, oc], N("DD_z")[d][:, nc]),
             ("DD_qup", O("DD_qup")[:, oc], N("DD_qup")[d][:, nc]),
             ("n_sig_genes", M.od["n_sig_genes"].to_numpy(np.float64), nd.loc[d, "n_sig_genes"].to_numpy(np.float64)),
             ("beta", O("beta"), N("beta")[w][:, l])]
    res = []
    for name, o, n in pairs:
        size, bad, mx = _eq_cmp(o, n)
        res.append(f"{name} {bad}/{size}")
    return ", ".join(res)


def c_old_method_equivalence(S):
    """10-core 10.2 (TESTS-24): e1e107c (git archive) and this code on the seed's synthetic data without plants,
    copied without the e1e107c failed well. Old: build, effects with --unreliable-plates none --min-cells 1 (0 failed
    wells, else FAIL). New: build, effects with --plate-factor-min-cpm 2; a second new effects run takes the old
    pass-1 plate factors f1 (e1e107c computes them from its masked columns, which pick the pass-2 position donors).
    Equal within 1e-5 (absolute or relative) on the comparable rows and columns: the 10.2 list on the run with the
    old f1, and on the plain run every item that does not read f1. Reported, not failed: the f1 items of the plain
    run and the expected-not-equal list (plate factors, Z, DD_z, q, calls, beta)."""
    root = S.s("old_eq")
    os.makedirs(root, exist_ok=True)
    tree = H.e1e107c_tree(os.path.join(root, "e1e107c"), paths=("tahoemap",))
    if tree is None:
        raise H.Skip(f"commit {H.E1E107C} is not in this clone's history (git cat-file -e {H.E1E107C} fails)")
    data, smp = _oldeq_data(S, root)
    logs = os.path.join(root, "logs")
    os.makedirs(logs, exist_ok=True)
    old, new, inj = (os.path.join(root, x) for x in ("out_old", "out_new", "out_new_f1"))
    for f in (old, new, inj):
        if os.path.isdir(f):
            H.remove_tree(f)
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    with open(os.path.join(logs, "old.log"), "w", encoding="utf-8") as fh:
        r = subprocess.run([sys.executable, "-m", "tahoemap", "run", "--data", data, "--out", old, "--to", "effects",
                            "--unreliable-plates", "none", "--min-cells", "1", "--offline"], cwd=tree, env=env,
                           stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        with open(os.path.join(logs, "old.log"), encoding="utf-8", errors="replace") as fh:
            return False, f"e1e107c run failed: {fh.read()[-1500:]}"
    old_fx = os.path.join(old, *FX.split("/"))
    fw = pd.read_csv(os.path.join(old_fx, "failed_wells.csv"))
    if len(fw):
        return False, f"input copy still has a well set by the old rule ({len(fw)} failed wells: " \
                      f"{fw.iloc[:, 0].astype(str).tolist()[:5]}; removed {smp})"
    mem = ["--memory-gb", str(_mem()), "--offline"]
    code, tail = run_core(data, new, logs, to="effects", opts=mem, extra_effects=("--plate-factor-min-cpm", "2"))
    if code != 0:
        return False, f"new run failed: {tail[-1500:]}"
    new_fx = os.path.join(new, *FX.split("/"))
    M = _OldMap(old_fx, new_fx)
    if any(M.unmapped.values()) or M.f1_groups_ambiguous:
        return False, f"old rows without a new row {M.unmapped}; groups with two pass-1 factors " \
                      f"{M.f1_groups_ambiguous}"
    f1_w = np.full(len(pd.read_parquet(os.path.join(new_fx, "wells.parquet"))), np.nan)
    f1_w[M.w] = M.f1_old
    f1_path, rep_path = os.path.join(root, "f1_old.npy"), os.path.join(root, "f1_groups.json")
    np.save(f1_path, f1_w)
    copy_atlas(new, inj)
    env = dict(os.environ)
    env.setdefault("TAHOEMAP_TEST_MEMORY_GB", str(_mem()))
    with open(os.path.join(logs, "new_f1.log"), "w", encoding="utf-8") as fh:
        r = subprocess.run([sys.executable, "-c", INJECT_F1, f1_path, rep_path, "run", "--from", "effects", "--to",
                            "effects", "--data", data, "--out", inj, "--plate-factor-min-cpm", "2", *mem],
                           cwd=REPO, env=env, stdout=fh, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        with open(os.path.join(logs, "new_f1.log"), encoding="utf-8", errors="replace") as fh:
            return False, f"new run with the old f1 failed: {fh.read()[-1500:]}"
    with open(rep_path, encoding="utf-8") as fh:
        groups = json.load(fh)
    no_f1 = [g["g"] for g in groups if len(g["old"]) != 1]
    moved = sum(1 for g in groups if len(g["old"]) == 1 and g["old"][0] != g["new"])
    frac = M.n_comp / max(M.n_old_cols, 1)
    txt = [f"removed well {smp}; comparable columns {M.n_comp} of {M.n_old_cols} ({100 * frac:.1f} %); rows: "
           f"{M.w.size} wells, {M.l.size} lines, {M.d.size} drug-doses, {M.p.size} plates; old f1 put in "
           f"{len(groups) - len(no_f1)} of {len(groups)} groups ({moved} differ from the new f1)"]
    bad = []
    if frac < 0.90:
        bad.append(f"comparable columns {100 * frac:.1f} % < 90 %")
    if no_f1 or not groups:
        bad.append(f"groups without one old f1: {no_f1}")
    inj_fx = os.path.join(inj, *FX.split("/"))
    eq = []
    for name, o, n in _oldeq_pairs(M, inj_fx):
        size, nb, mx = _eq_cmp(o, n)
        eq.append(f"{name} {nb}/{size} (max {mx:.2g})")
        if nb:
            bad.append(f"{name} (old f1): {nb} of {size} differ")
    plain = []
    for name, o, n in _oldeq_pairs(M, new_fx):
        size, nb, mx = _eq_cmp(o, n)
        if name in OLD_EQ_F1:
            plain.append(f"{name} {nb}/{size}")
        elif nb:
            bad.append(f"{name} (plain run): {nb} of {size} differ")
    nw_plain = pd.read_parquet(os.path.join(new_fx, "wells.parquet")).set_index("w")
    size, nb, _ = _eq_cmp(M.f1_old, nw_plain.loc[M.w, "plate_factor_pass1"].to_numpy(np.float64))
    plain.insert(0, f"factor_pass1 {nb}/{size}")
    of = M.od["flags"].fillna("").astype(str).tolist()
    Fn = Fix(new, data)
    Dn = len(Fn.dds)
    for fid, label in (("dd_cells_lt_row_well_dose_rules", "toxic"), ("dd_cells_lt_other", "low cells (technical?)")):
        has = np.array([label in [x.strip() for x in f.split(";")] for f in of], dtype=bool)
        want = np.zeros(Dn, dtype=bool)
        want[M.d[has]] = True
        got = Fn.mask(fid, (Dn,))
        eq.append(f"{fid} vs e1e107c '{label}' {int(got.sum())}/{int(has.sum())}")
        if not np.array_equal(got, want):
            bad.append(f"{fid}: {int((got != want).sum())} drug-doses differ from the e1e107c label '{label}'")
    txt.append("equal with the old f1: " + ", ".join(eq))
    txt.append("plain run, expected not equal (f1 from the masked columns): " + ", ".join(plain))
    txt.append("expected not equal (old f1 run): " + _oldeq_expected_ne(M, inj_fx))
    if bad:
        txt.insert(0, "FAIL: " + "; ".join(bad))
    return (not bad), "\n".join(txt)


def c_conc_pairs(S):
    F = S.F
    pl = ((S.ctx.truth.get("plants") or {}).get("core") or {}).get("two_conc_pairs") or {}
    if not pl.get("sample"):
        raise H.Skip("the two_conc_pairs plant is not in this data")
    M = _mods()
    sm = pd.read_csv(os.path.join(F.out, "atlas", "sample_map.csv"), dtype={"sample": str, "conc_pairs": str},
                     keep_default_na=False)
    r = sm[sm["sample"] == pl["sample"]]
    if len(r) != 1:
        return False, f"sample {pl['sample']}: {len(r)} rows"
    pairs = M.TL.parse_conc_pairs(pl["value"])
    want_text = ";".join(f"{c:.6g} {u}" for c, u in pairs)
    got_n, got_t = int(r["n_conc_pairs"].iloc[0]), str(r["conc_pairs"].iloc[0])
    ok = got_n == len(pairs) == 2 and got_t == want_text and float(r["conc_source"].iloc[0]) == pairs[0][0]
    return ok, f"n_conc_pairs {got_n}, conc_pairs {got_t!r} (want {want_text!r}), " \
               f"conc_source {r['conc_source'].iloc[0]}"


def c_well_position_record(S):
    F = S.F
    b = F.js("atlas/build_info.json")["well_position"]
    sm = pd.read_csv(os.path.join(F.out, "atlas", "sample_map.csv"), keep_default_na=False)
    pur = pd.to_numeric(sm["slot_purity"], errors="coerce").to_numpy(np.float64)
    tied = sm["slot_top_tied"].astype(str).str.lower().eq("true").to_numpy()
    want = {"median_purity": float(np.nanmedian(pur)), "min_purity": float(np.nanmin(pur)),
            "n_samples_purity_lt_0_9": int((pur < 0.9).sum()), "n_slot_top_tied": int(tied.sum())}
    bad = []
    for k, v in want.items():
        g = b.get(k)
        if g is None or abs(float(g) - v) > 1e-9:
            bad.append(f"{k} {g} vs recount {v}")
    if not str(b.get("source", "")).startswith(("barcode field", "layout", "none")):
        bad.append(f"source {b.get('source')!r}")
    return (not bad), "; ".join(bad) or f"well_position {b}"


def c_build_record(S):
    F = S.F
    b = F.js("atlas/build_info.json")
    ei = F.js(f"{FX}/info.json").get("build") or {}
    ti = F.js(f"{TD}/info.json").get("build") or {}
    bad = []
    if b.get("file_list_source") != "local index":
        bad.append(f"file_list_source {b.get('file_list_source')!r}")
    n_files = len(expression_files(F.data))
    if b.get("n_files") != n_files:
        bad.append(f"n_files {b.get('n_files')} vs {n_files} files")
    for k in ("partial", "n_files_missing", "n_files_expected", "file_list_source"):
        if ei.get(k) != b.get(k) or ti.get(k) != b.get(k):
            bad.append(f"{k}: build {b.get(k)}, effects {ei.get(k)}, tensor {ti.get(k)}")
    E, plan = S.edited()
    if plan["code"] != 0:
        bad.append(f"edited run failed: {plan['tail'][-600:]}")
    else:
        b2 = E.js("atlas/build_info.json")
        for src, d in (("build", b2), ("effects", E.js(f"{FX}/info.json").get("build") or {}),
                       ("tensor", E.js(f"{TD}/info.json").get("build") or {})):
            if d.get("partial") is not True or d.get("n_files_missing") != 1:
                bad.append(f"edited run {src}: partial {d.get('partial')}, n_files_missing {d.get('n_files_missing')}")
    return (not bad), "; ".join(bad) or "local index; partial run: partial true, 1 missing in build, effects, tensor"


def c_source_tables_recorded(S):
    b = S.F.js("atlas/build_info.json")
    rows = b.get("source_tables_not_read") or []
    de = glob.glob(os.path.join(S.F.data, "metadata", "pseudobulk_differential_expression", "*.parquet"))
    hit = [r for r in rows if r.get("kind") == "pseudobulk"]
    files = {os.path.normcase(os.path.realpath(f)) for r in hit for f in r.get("files", [])}
    want = {os.path.normcase(os.path.realpath(f)) for f in de}
    return bool(hit) and want <= files, f"pseudobulk entries {len(hit)}, files {sorted(files)}"


def c_gene_metadata_conflict(S):
    F = S.F
    gm = pd.read_parquet(os.path.join(F.data, "metadata", "gene_metadata.parquet"))
    g = gm.astype({"gene_symbol": str}).groupby("token_id")
    n_sym = g["gene_symbol"].nunique()
    n_ens = g["ensembl_id"].nunique() if "ensembl_id" in gm else n_sym * 0
    want = int(((n_sym > 1) | (n_ens > 1)).sum())
    got = F.js(f"{FX}/info.json").get("n_tokens_metadata_conflict")
    bad = [] if got == want else [f"n_tokens_metadata_conflict {got} vs recount {want}"]
    genes = F.genes.set_index("token_id")
    for t in n_sym[n_sym > 1].index:
        syms = sorted(set(gm.loc[gm["token_id"] == t, "gene_symbol"].astype(str)))
        if str(genes.at[t, "symbol"]) != ";".join(syms):
            bad.append(f"token {t}: symbol {genes.at[t, 'symbol']!r}, want {';'.join(syms)!r}")
    return (not bad), "; ".join(bad) or f"{want} token(s) with two metadata rows; every symbol kept"


def c_nonfinite_counts(S):
    F = S.F
    bad = []
    n = 0
    for folder, info in ((FX, f"{FX}/info.json"), (TD, f"{TD}/info.json")):
        rec = F.js(info).get("nonfinite") or {}
        for name, c in rec.items():
            p = F.p(f"{folder}/{name}.npy")
            if not os.path.exists(p):
                bad.append(f"{folder}/{name}: no file")
                continue
            a = np.load(p, mmap_mode="r")
            if a.dtype.kind != "f":
                continue
            nan = pos = neg = 0
            flat = a.reshape(-1)
            step = 1 << 24
            for i in range(0, flat.size, step):
                x = np.asarray(flat[i:i + step])
                nan += int(np.isnan(x).sum())
                pos += int(np.isposinf(x).sum())
                neg += int(np.isneginf(x).sum())
            got = (c.get("nan"), c.get("posinf"), c.get("neginf"), c.get("size"))
            if got != (nan, pos, neg, int(a.size)):
                bad.append(f"{folder}/{name}: recorded {got}, recount {(nan, pos, neg, int(a.size))}")
            n += 1
            del a, flat
    return (not bad) and n > 0, "; ".join(bad[:8]) or f"{n} arrays recounted"


def c_well_counts_recount(S):
    F = S.F
    wc = np.asarray(F.npy(f"{TD}/well_counts.npy"), dtype=np.float64)
    rc = F.recount()["well"]
    tok = F.genes["token_id"].to_numpy(np.int64)
    want = np.rint(rc[:, tok])
    n = int((wc != want).sum())
    return n == 0, f"{n} of {wc.size} well x token counts differ from the recount" if n else \
        f"well_counts = recount ({wc.shape})"


def c_row_no_peers(S):
    """The fixture and the planted run (lone_row_well: a non-vehicle well alone in its plate row): row values NaN
    for wells without row peers; drug-dose row values the mean over used wells with a value."""
    bad, txt = _row_peers(S.F)
    P, plan = _planted_or_fail(S)
    b2, txt2 = _row_peers(P)
    bad += [f"planted run: {b}" for b in b2]
    r = P.wells[P.wells["sample"].astype(str) == plan["lone_row_well"]["sample"]]
    if len(r) != 1 or int(r["n_row_peers"].iloc[0]) != 0 or np.isfinite(r["row_cells_log2"].to_numpy(np.float64)).any():
        bad.append(f"planted lone well {plan['lone_row_well']['sample']}: {r[['n_row_peers', 'row_cells_log2']]}")
    return (not bad), "; ".join(bad) or f"fixture: {txt}; planted: {txt2} (the lone row well among them)"


def _row_peers(F):
    W = F.wells
    lone = (W["n_row_peers"].to_numpy(np.int64) == 0) | (W["slot"].to_numpy(np.int64) < 0)
    bad = []
    for c in ("row_cells_log2", "row_umi_per_cell_log2", "row_genes_per_cell_log2"):
        v = W[c].to_numpy(np.float64)
        if np.isfinite(v[lone]).any():
            bad.append(f"{c} finite for {int(np.isfinite(v[lone]).sum())} wells without row peers")
    D = F.dds
    for c in ("row_cells_log2", "cells_log2_vs_plate"):
        x = W[c].to_numpy(np.float64)
        want = np.array([np.nanmean(x[np.asarray(u, dtype=np.int64)]) if np.isfinite(
            x[np.asarray(u, dtype=np.int64)]).any() else np.nan for u in D["used_w"]])
        got = D[c].to_numpy(np.float64)
        if not np.allclose(got, want, equal_nan=True, atol=1e-9):
            bad.append(f"drugdoses {c} is not the mean over used wells with a value")
    return bad, f"{int(lone.sum())} wells without row peers have NaN row values"


def c_composition_branch(S):
    """The fixture and the planted run (few_comp_genes: a line whose CPM passes the composition rule for < 200
    tokens): flag line_composition_shift_not_computed = n_comp_genes < comp_min_genes, shift 0 for those lines."""
    res = []
    bad = []
    P, plan = _planted_or_fail(S)
    for name, F in (("fixture", S.F), ("planted", P)):
        b, n, lines_ = _comp_branch(F)
        bad += [f"{name}: {x}" for x in b]
        res.append(f"{name} {n} line(s) below the minimum")
        if name == "planted":
            pl = P.lines[P.lines["cell_line_id"].astype(str) == plan["few_comp_genes"]["cell_line_id"]]
            if len(pl) != 1 or int(pl["line"].iloc[0]) not in lines_:
                bad.append(f"planted line {plan['few_comp_genes']['cell_line_id']} is not below the minimum")
    return (not bad), "; ".join(bad) or ", ".join(res) + " (the planted line among them; flag set, shift 0)"


def _comp_branch(F):
    info = F.js(f"{FX}/info.json")
    cmin = info.get("comp_min_genes") or (info.get("parameters") or {}).get("COMP_MIN_GENES")
    if cmin is None:
        return ["info.json has no comp_min_genes"], 0, []
    L = F.dims["L"]
    m = F.mask("line_composition_shift_not_computed", (L,))
    exp = F.lines["n_comp_genes"].to_numpy(np.int64) < int(cmin)
    comp = F.pq(f"{FX}/composition_shift.parquet")
    sh0 = comp.groupby("line")["shift_log2"].apply(lambda s: bool((s == 0).all()))
    bad = []
    if not np.array_equal(m, exp):
        bad.append(f"flag {np.flatnonzero(m).tolist()} vs n_comp_genes < {cmin} {np.flatnonzero(exp).tolist()}")
    for line in np.flatnonzero(exp):
        if not sh0.get(line, True):
            bad.append(f"line {line}: shift not 0")
    return bad, int(exp.sum()), np.flatnonzero(exp).tolist()


def c_beta_small_n(S):
    """The fixture and the planted run (few_called: a drug-dose with a strong effect on 5 tokens): flag
    well_line_fit_n_lt_min = beta_n < n_min, beta NaN where beta_n is 0; the planted dd calls its 5 tokens, has
    dd_called_genes_lt_min set, and its used wells have finite betas from n < n_min genes with the flag set."""
    bad, txt = _beta_small(S.F)
    P, plan = _planted_or_fail(S)
    b2, _ = _beta_small(P)
    bad += [f"planted run: {b}" for b in b2]
    M = _mods()
    pl = plan["few_called"]
    dd = P.dds
    d = dd[(dd["drug"].astype(str) == pl["drug"]) & np.isclose(dd["conc"].to_numpy(np.float64), pl["conc"])]
    if len(d) != 1:
        return False, "; ".join(bad + [f"planted dd {pl['drug']} {pl['conc']}: {len(d)} rows"])
    di = int(d["dd"].iloc[0])
    col_of = dict(zip(P.pq(f"{FX}/keys/genes.parquet")["token_id"], P.pq(f"{FX}/keys/genes.parquet")["col"]))
    cols = [int(col_of[t]) for t in pl["tokens"]]
    call = np.asarray(P.npy(f"{FX}/DD_call.npy")[di])
    nsig = int(d["n_sig_genes"].iloc[0])
    mc = M.flags.threshold("dd_called_genes_lt_min", "min_called_genes")
    nmin = M.flags.threshold("well_line_fit_n_lt_min", "n_min")
    fl_dd = bool(P.mask("dd_called_genes_lt_min", (len(dd),))[di])
    wi = np.asarray(d["used_w"].iloc[0], dtype=np.int64)
    bn = np.asarray(P.npy(f"{FX}/beta_n.npy"))[wi]
    beta = np.asarray(P.npy(f"{FX}/beta.npy"))[wi]
    fm = P.mask("well_line_fit_n_lt_min", np.asarray(P.npy(f"{FX}/beta_n.npy")).shape)[wi]
    has = bn >= 1
    ok = (call[cols] == 1).all() and nsig < mc and fl_dd and has.any() and (bn[has] < nmin).all() \
        and fm[has].all() and np.isfinite(beta[has]).all()
    if not ok:
        bad.append(f"planted dd {di}: calls at the 5 tokens {call[cols].tolist()}, n_sig_genes {nsig}, flag {fl_dd}, "
                   f"beta_n {sorted(set(bn[has].tolist()))}, fit flag {bool(fm[has].all())}, finite beta "
                   f"{int(np.isfinite(beta[has]).sum())}/{int(has.sum())}")
    return (not bad), "; ".join(bad) or f"{txt}; planted dd {di}: {nsig} called genes (flag set), " \
                                        f"{int(has.sum())} well-line fits with n {sorted(set(bn[has].tolist()))} < " \
                                        f"{nmin:g}: finite beta, flag set"


def _beta_small(F):
    M = _mods()
    bn = np.asarray(F.npy(f"{FX}/beta_n.npy"))
    beta = np.asarray(F.npy(f"{FX}/beta.npy"))
    nmin = M.flags.threshold("well_line_fit_n_lt_min", "n_min")
    m = F.mask("well_line_fit_n_lt_min", bn.shape)
    bad = []
    if not np.array_equal(m, bn < nmin):
        bad.append(f"flag differs from beta_n < {nmin:g} at {int((m != (bn < nmin)).sum())} positions")
    if np.isfinite(beta[bn == 0]).any():
        bad.append("beta finite where beta_n is 0")
    small = (bn >= 1) & (bn < nmin)
    return bad, f"flag = beta_n < {nmin:g}; {int(np.isfinite(beta[small]).sum())} finite betas with 1 <= n < {nmin:g}"


def c_dd_cell_flags(S):
    F = S.F
    M = _mods()
    t, W = F.dds, F.wells
    e = "dd_cells_lt_row_well_dose_rules"
    th = {k: M.flags.threshold(e, k) for k in ("cells_max", "row_shift", "higher_min", "well_min")}
    cells = t["cells_log2_vs_plate"].to_numpy(np.float64)
    row = t["row_cells_log2"].to_numpy(np.float64)
    higher = t["cells_log2_max_higher_dose"].to_numpy(np.float64)
    wc, wr = W["cells_log2_vs_plate"].to_numpy(np.float64), W["row_cells_log2"].to_numpy(np.float64)

    def b(c, r):
        r0 = np.where(np.isfinite(r), r, 0.0)
        return np.where(np.abs(r0) > th["row_shift"], np.maximum(c, c - r0), c)
    bw = b(wc, wr)
    bmax = np.array([np.nanmax(bw[np.asarray(u, dtype=np.int64)]) if np.isfinite(bw[np.asarray(u, dtype=np.int64)])
                     .any() else np.nan for u in t["used_w"]])
    with np.errstate(invalid="ignore"):
        rule = (cells < th["cells_max"]) & (b(cells, row) < th["cells_max"]) & ~(higher >= th["higher_min"]) & \
            ~(bmax >= th["well_min"])
        other = (cells < M.flags.threshold("dd_cells_lt_other", "cells_max")) & ~rule
    D = len(t)
    m1, m2 = F.mask(e, (D,)), F.mask("dd_cells_lt_other", (D,))
    ok = np.array_equal(m1, rule) and np.array_equal(m2, other)
    return ok, f"rules {int(rule.sum())} / other {int(other.sum())} recomputed from the tables; flags " \
               f"{int(m1.sum())} / {int(m2.sum())} (old_method_equivalence compares them with the e1e107c labels)"


def c_q_underflow(S):
    """The fixture and the planted run (huge_z: one token of one drug-dose with DD_z > 38): DD_log10_qup is the
    float64 computation stored float32 and DD_qup its q; at the planted position q is 0 in float32 while log10 q is
    finite (calls use the log form)."""
    bad, txt = _q_under(S.F)
    P, plan = _planted_or_fail(S)
    b2, _ = _q_under(P)
    bad += [f"planted run: {b}" for b in b2]
    pl = plan["huge_z"]
    dd = P.dds
    d = dd[(dd["drug"].astype(str) == pl["drug"]) & np.isclose(dd["conc"].to_numpy(np.float64), pl["conc"])]
    if len(d) != 1:
        return False, "; ".join(bad + [f"planted dd {pl['drug']} {pl['conc']}: {len(d)} rows"])
    di = int(d["dd"].iloc[0])
    g = P.pq(f"{FX}/keys/genes.parquet")
    c = int(g.loc[g["token_id"] == pl["tokens"][0], "col"].iloc[0])
    z = float(P.npy(f"{FX}/DD_z.npy")[di, c])
    q = float(P.npy(f"{FX}/DD_qup.npy")[di, c])
    lq = float(P.npy(f"{FX}/DD_log10_qup.npy")[di, c])
    call = int(P.npy(f"{FX}/DD_call.npy")[di, c])
    if not (z > 38 and q == 0.0 and np.isfinite(lq) and lq < math.log10(float(np.finfo(np.float32).smallest_subnormal))
            and call == 1):
        bad.append(f"planted dd {di} column {c}: DD_z {z:.4g}, DD_qup {q}, log10 q {lq}, call {call}")
    return (not bad), "; ".join(bad) or f"{txt}; planted dd {di}: DD_z {z:.1f}, DD_qup 0 in float32, " \
                                        f"log10 q {lq:.1f}, called"


def _q_under(F):
    M = _mods()
    dz = np.asarray(F.npy(f"{FX}/DD_z.npy"), dtype=np.float64)
    lpu, lpd, lqu, lqd = M.A._tests(dz)
    got = np.asarray(F.npy(f"{FX}/DD_log10_qup.npy"), dtype=np.float64)
    ok = np.isfinite(lqu)
    worst = float(np.max(np.abs(got[ok] - lqu.astype(np.float32)[ok]))) if ok.any() else 0.0
    q = np.asarray(F.npy(f"{FX}/DD_qup.npy"))
    qq = M.common.q_from_log10(lqu)
    bad = []
    if worst > 0:
        bad.append(f"DD_log10_qup differs from the float64 computation by {worst:.3g}")
    if not np.array_equal(np.asarray(qq, dtype=q.dtype), q, equal_nan=True):
        bad.append("DD_qup is not q_from_log10(DD_log10_qup)")
    z = np.zeros((50, 1))
    z[0, 0] = 40.0
    _a, _b, lq, _d = M.A._tests(z)
    q32 = np.float32(10.0 ** lq[0, 0])
    if not (np.isfinite(lq[0, 0]) and lq[0, 0] < -300):
        bad.append(f"z = 40: log10 q {lq[0, 0]}")
    return bad, f"log10 q = float64 computation; z = 40 gives log10 q {lq[0, 0]:.1f} (q in float32 {q32})"


INJECT_CONST = r'''
import sys
import numpy as np
from tahoemap import atlas_core as A, cli
col = int(sys.argv[1])
orig_sweeps = A.sweeps
def sweeps(ctx, v, wr):
    m = np.load(A._p(ctx, A.FX + "/W1.npy"), mmap_mode="r+")
    m[:, col] = np.float32(0.0)
    m.flush()
    del m
    return orig_sweeps(ctx, v, wr)
A.sweeps = sweeps
cli.main(sys.argv[2:])
'''


def _constant_run(S):
    """(Fix, column) of an effects rerun on a copy of the fixture's atlas with one W1 column set to 0 in every
    well between pass 2 and the sweeps (constant_token of 10-core 12.2: counts cannot give a constant W1 column, as
    log CPM with its pseudo counts moves with each profile's library size). Column: the token with the most reads."""
    F = S.F
    cp = S.s("constant")
    copy_atlas(F.out, cp)
    g = F.genes
    col = int(g["col"].to_numpy(np.int64)[int(np.argmax(g["reads_total"].to_numpy(np.int64)))])
    env = dict(os.environ)
    env.setdefault("TAHOEMAP_TEST_MEMORY_GB", str(_mem()))
    log = S.s("logs", "constant.log")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    with open(log, "w", encoding="utf-8") as fh:
        r = subprocess.run([sys.executable, "-c", INJECT_CONST, str(col), "run", "--from", "effects", "--to", "effects",
                            "--data", F.data, "--out", cp, *stage_opts(F.out)], cwd=REPO, env=env, stdout=fh,
                           stderr=subprocess.STDOUT)
    if r.returncode != 0:
        with open(log, encoding="utf-8", errors="replace") as fh:
            raise RuntimeError(f"effects with a constant W1 column failed: {fh.read()[-1500:]}")
    return Fix(cp, F.data), col


def c_scale_source(S):
    """Fixture: scale NaN and Z NaN where the source is 2; a constant column gives source 2 (robust_center_scale).
    Stage: an effects run with one constant W1 column (constant_token): that column has source 2, NaN scale, NaN Z,
    Z_unscaled and DD_z, and info.json scale_source_counts counts it."""
    F = S.F
    M = _mods()
    src = F.genes["gene_scale_source"].to_numpy(np.int64)
    sc = F.genes["gene_scale"].to_numpy(np.float64)
    bad = []
    if np.isfinite(sc[src == 2]).any():
        bad.append("gene_scale finite where the source is 2")
    Z = np.asarray(F.npy(f"{FX}/Z.npy"))
    if np.isfinite(Z[:, src == 2]).any():
        bad.append("Z finite in a column of source 2")
    cnt = (F.js(f"{FX}/info.json").get("scale_source_counts") or {})
    rec = {str(k): int(v) for k, v in cnt.get("gene", cnt).items()} if isinstance(cnt, dict) else {}
    M_ = np.ones((20, 3))
    M_[:, 1] = np.arange(20)
    M_[:, 2] = np.nan
    c, s, so = M.TL.robust_center_scale(M_, np.arange(20))
    if int(so[0]) != 2 or np.isfinite(s[0]):
        bad.append(f"constant column: source {so[0]}, scale {s[0]}")
    C, col = _constant_run(S)
    gc = C.genes.set_index("col")
    cnt = C.js(f"{FX}/info.json").get("scale_source_counts") or {}
    nan = {n: bool(np.isnan(np.asarray(C.npy(f"{FX}/{n}.npy"))[:, col]).all()) for n in ("Z", "Z_unscaled", "DD_z")}
    src_c = int(gc.loc[col, "gene_scale_source"])
    want2 = int(np.sum(src == 2)) + 1
    if src_c != 2 or np.isfinite(float(gc.loc[col, "gene_scale"])) or not all(nan.values()) or \
            int(cnt.get("2", -1)) != want2:
        bad.append(f"constant W1 column {col}: source {src_c}, scale {gc.loc[col, 'gene_scale']}, all NaN {nan}, "
                   f"scale_source_counts {cnt} (want '2': {want2})")
    _ = rec
    return (not bad), "; ".join(bad) or f"sources {np.bincount(src, minlength=3).tolist()}; constant column -> 2, " \
                                        f"NaN; stage run with W1 column {col} constant: source 2, NaN scale, Z, " \
                                        f"Z_unscaled, DD_z; counted"


def c_unscaled_twins(S):
    F = S.F
    Z = np.asarray(F.npy(f"{FX}/Z.npy"), dtype=np.float64)
    Zu = np.asarray(F.npy(f"{FX}/Z_unscaled.npy"), dtype=np.float64)
    FG = np.asarray(F.npy(f"{FX}/plate_scale_gene.npy"), dtype=np.float64)
    vp = F.wells["vp"].to_numpy(np.int64)
    calc = Zu / FG[vp]
    ok = np.isfinite(Z)
    bad = int((np.isfinite(calc) != ok).sum())
    rel = np.abs(calc[ok] - Z[ok]) / np.maximum(np.abs(Z[ok]), 1e-30)
    worst = float(np.max(rel)) if rel.size else 0.0
    return bad == 0 and worst <= 1e-6, f"Z_unscaled / FG vs Z: max rel {worst:.2g}, finite-pattern diffs {bad}"


def c_z_from_parts(S):
    F = S.F
    W1 = np.asarray(F.npy(f"{FX}/W1.npy"), dtype=np.float32)
    eff = np.asarray(F.npy(f"{FX}/position_effect.npy"), dtype=np.float32)
    c2 = F.genes["gene_center"].to_numpy(np.float32)
    s2 = F.genes["gene_scale"].to_numpy(np.float32)
    FG = np.asarray(F.npy(f"{FX}/plate_scale_gene.npy"), dtype=np.float32)
    vp = F.wells["vp"].to_numpy(np.int64)
    with np.errstate(all="ignore"):
        Z = (((W1 - eff) - c2) / s2 / FG[vp]).astype(np.float64)
    got = np.asarray(F.npy(f"{FX}/Z.npy"), dtype=np.float64)
    ok = np.isfinite(got)
    n_pat = int((np.isfinite(Z) != ok).sum())
    worst = float(np.max(np.abs(Z[ok] - got[ok]))) if ok.any() else 0.0
    return n_pat == 0 and worst <= 1e-4, f"max |Z(parts) - Z| {worst:.2g}; finite-pattern diffs {n_pat}"


def c_plate_offset_vehicle(S):
    F = S.F
    po = np.asarray(F.npy(f"{FX}/plate_offset.npy"))
    W = F.wells
    has_veh = np.zeros(po.shape[0], dtype=bool)
    has_veh[W.loc[W["is_vehicle"].to_numpy(bool), "plate"].to_numpy(np.int64)] = True
    fin = np.isfinite(po).any(axis=1)
    ok = np.array_equal(fin, has_veh)
    v = S.exclude_run()
    detail = f"plate_offset finite for the {int(has_veh.sum())} plates with vehicle wells"
    if v is not None:
        E = v[0]
        a = np.load(E.p(f"{FX}/plate_offset.npy"))
        same = np.array_equal(a, np.asarray(po), equal_nan=True)
        ok = ok and same
        detail += f"; --vehicle named explicitly: plate_offset identical {same}"
    return ok, detail


def c_exclude_plates_view(S):
    res = S.exclude_run()
    if res is None:
        return False, "exclude-plates run failed"
    E, label, code, tail = res
    F = S.F
    bad = []
    if code != 0:
        return False, tail[-800:]
    n_same = 0
    for p in sorted(glob.glob(os.path.join(F.out, *FX.split("/"), "*.npy"))):
        q = E.p(f"{FX}/{os.path.basename(p)}")
        a, b = np.load(p, mmap_mode="r"), np.load(q, mmap_mode="r")
        if a.shape != b.shape or a.dtype != b.dtype or not np.array_equal(a, b, equal_nan=a.dtype.kind == "f"):
            bad.append(os.path.basename(p))
        else:
            n_same += 1
        del a, b
    view = E.p(f"{FX}/exclude_plates")
    if not os.path.isdir(view):
        bad.append("no exclude_plates view folder")
    P = F.dims["P"]
    pl = F.pq(f"{FX}/plates.parquet")
    idx = np.flatnonzero(pl["plate_label"].astype(str).to_numpy() == label)
    m = E.mask("plate_excluded_by_option", (P,))
    if idx.size != 1 or not m[idx[0]] or m.sum() != 1:
        bad.append(f"plate_excluded_by_option {np.flatnonzero(m).tolist()} for {label}")
    return (not bad), "; ".join(bad[:8]) or f"--exclude-plates {label}: {n_same} default arrays bitwise equal; view " \
                                            f"written; flag set"


def c_plate_factor_option(S):
    F = S.F
    cp = S.s("plate_factor")
    copy_atlas(F.out, cp)
    code, tail = cli(["run", "--from", "effects", "--to", "effects", "--data", F.data, "--out", cp,
                      *stage_opts(F.out), "--plate-factor-min-cpm", "2"], S.s("logs", "plate_factor.log"))
    if code != 0:
        return False, tail[-800:]
    E = Fix(cp, F.data)
    bad = []
    for name in ("W1", "W1_raw"):
        if not np.array_equal(np.load(F.p(f"{FX}/{name}.npy")), np.load(E.p(f"{FX}/{name}.npy")), equal_nan=True):
            bad.append(f"{name} changed by the option")
    st = E.js("stages/effects.json").get("options") or {}
    if st.get("plate_factor_min_cpm") != 2.0:
        bad.append(f"stamp options plate_factor_min_cpm {st.get('plate_factor_min_cpm')}")
    pooled = F.genes["pooled_cpm"].to_numpy(np.float64)
    worst = 0.0
    for X, R in ((0.0, F), (2.0, E)):
        vps = R.pq(f"{FX}/vps.parquet")
        pr1 = np.load(R.p(f"{FX}/plate_ratio_gene_pass1.npy")).astype(np.float64)
        cols = np.flatnonzero(pooled >= X)
        for raw, gv in zip(vps["factor_raw_pass1"].to_numpy(np.float64), vps["group_vp"].to_numpy(np.int64)):
            if not np.isfinite(raw):
                continue
            x = pr1[gv, cols]
            x = x[np.isfinite(x)]
            want = float(np.median(x)) if x.size else np.nan
            worst = max(worst, abs(want - raw) / max(abs(raw), 1e-12))
    a = F.pq(f"{FX}/vps.parquet")["factor_raw_pass1"].to_numpy(np.float64)
    b = E.pq(f"{FX}/vps.parquet")["factor_raw_pass1"].to_numpy(np.float64)
    n_diff = int((~np.isclose(a, b, equal_nan=True)).sum())
    if worst > 1e-6:
        bad.append(f"factor_raw_pass1 is not the median ratio over the columns at or above the option: {worst:.3g}")
    return (not bad), "; ".join(bad) or f"W1 unchanged; factor_raw_pass1 = median ratio over columns with pooled CPM " \
                                        f">= 0 (default) and >= 2 (option), max rel {worst:.2g}; {n_diff} vp factors " \
                                        "differ"


def c_float16_clipping(S):
    F = S.F
    M = _mods()
    arr = np.array([[[1.0, 70000.0], [-70000.0, 2.0]]], dtype=np.float32)
    st, cl = M.TN._clip16(arr, np.float16)
    bad = []
    if st.dtype != np.float16 or float(np.max(np.abs(st.astype(np.float32)))) > 65504 or cl is None:
        bad.append(f"_clip16: dtype {st.dtype}, record {cl}")
    cp = S.s("float16")
    copy_atlas(F.out, cp)
    code, tail = cli(["run", "--from", "tensor", "--to", "tensor", "--data", F.data, "--out", cp,
                      *stage_opts(F.out), "--tensor-dtype", "float16"], S.s("logs", "float16.log"))
    if code != 0:
        return False, tail[-800:]
    ti = Fix(cp, F.data).js(f"{TD}/info.json")
    d = np.load(os.path.join(cp, "tensor", "DDL_lfc.npy"), mmap_mode="r").dtype
    if d != np.float16 or "n_clipped" not in ti:
        bad.append(f"DDL_lfc dtype {d}, n_clipped {ti.get('n_clipped')}")
    return (not bad), "; ".join(bad) or f"_clip16 clips and records; float16 run n_clipped {ti.get('n_clipped')} " \
                                        f"(no planted value > 65504 in a stage run)"


def c_need_real_dims(S):
    from tahoemap import cli as C
    M = _mods()
    a = C.make_parser().parse_args(["run"])
    bad, txt = [], []
    for s in ("build", "effects", "tensor"):
        n = M.common.mem_need(s, M.common.REAL_DIMS, a)
        mem = float(n.mem_gb)
        disk = float(sum(n.disk_bytes.values())) / 1e9
        tmp = float(max(n.tmp_bytes.values()) if n.tmp_bytes else 0) / 1e9
        em, ed = EXPECTED_NEED[s]
        txt.append(f"{s} mem {mem:.3f} disk {disk:.3f} tmp {tmp:.3f}")
        if abs(mem - em) > 0.01 * em + 0.005 or abs(disk - ed) > 0.01 * ed + 0.05 or \
                abs(tmp - EXPECTED_TMP[s]) > 0.01 * max(EXPECTED_TMP[s], 0.0) + 0.005:
            bad.append(s)
    return (not bad), "; ".join(txt) + (f" (outside 1 %: {bad})" if bad else "")


def c_need_covers_outputs(S):
    """test_scale's disk rule (C9 item 6) on the fixture's build, effects and tensor files at the fixture's dims:
    every file covered by a disk_bytes key, each key of at least 100 MB and the total within 10 % + 1 MB."""
    import importlib
    import types as _t
    TS = importlib.import_module("test_scale")
    from tahoemap import cli as C
    M = _mods()
    out = S.F.out
    dims = TS.dims_for(out)
    bad, txt = [], []
    for st in ("build", "effects", "tensor"):
        ns = C.make_parser().parse_args([st, "--data", S.F.data, "--out", out, "--memory-gb", str(_mem())])
        need = M.common.mem_need(st, dims, ns)
        files = TS.stage_files(out, st, 0)
        info = _t.SimpleNamespace(peak_rss_bytes=None, peak_how="", poll_max={}, seconds=0.0, timed_out=False)
        probs, _ok, t = TS.measure_checks(need, info, out, None, files, 1e9)
        probs = [p_ for p_ in probs if not p_.startswith("temporary ")]   # temporaries are polled by test_scale only
        bad += [f"{st}: {p_}" for p_ in probs]
        txt.append(f"{st} {len(files)} files, {t.split('; ')[1]}")
    return (not bad), "; ".join(bad)[:1500] or "; ".join(txt)


def c_tensor_step_memory(S):
    """tensor run in-process on a copy of the fixture (TAHOEMAP_TEST_CHUNKS=min) under tracemalloc: the peak of the
    well-count pass and the column chunks, and the peak of the flag step, each above the bytes held when the step
    starts, within 1.10 x tensor.need_steps + 1 MB (the steps need() takes the largest of)."""
    import tracemalloc
    from tahoemap import cli as C
    M = _mods()
    cp = S.s("tensor_mem")
    copy_atlas(S.F.out, cp)
    opts = C.make_parser().parse_args(["tensor", "--data", S.F.data, "--out", cp, *stage_opts(S.F.out)])
    dims = M.common.dims_of(cp)
    want = M.TN.need_steps(dims, opts)
    got = {}
    orig = {n: getattr(M.TN, n) for n in ("well_counts_pass", "flag_line_genes", "write_flag_units")}

    def start(step):
        tracemalloc.reset_peak()
        got[step + "_base"] = tracemalloc.get_traced_memory()[0]

    def stop(step):
        got[step] = tracemalloc.get_traced_memory()[1] - got[step + "_base"]

    def wells_pass(*a, **k):
        start("chunks")
        return orig["well_counts_pass"](*a, **k)

    def line_genes(*a, **k):
        stop("chunks")
        start("flag")
        return orig["flag_line_genes"](*a, **k)

    def units(*a, **k):
        r = orig["write_flag_units"](*a, **k)
        stop("flag")
        return r
    old_env = os.environ.get("TAHOEMAP_TEST_CHUNKS")
    os.environ["TAHOEMAP_TEST_CHUNKS"] = "min"
    M.TN.well_counts_pass, M.TN.flag_line_genes, M.TN.write_flag_units = wells_pass, line_genes, units
    tracemalloc.start()
    try:
        M.flags.configure(opts)
        M.TN.run_stage(cp, opts)
    finally:
        tracemalloc.stop()
        for n, f in orig.items():
            setattr(M.TN, n, f)
        if old_env is None:
            os.environ.pop("TAHOEMAP_TEST_CHUNKS", None)
        else:
            os.environ["TAHOEMAP_TEST_CHUNKS"] = old_env
    lim = {"chunks": max(want["chunk"], want["wells"]), "flag": want["flag"]}
    bad = [k for k in lim if got.get(k, float("inf")) > 1.10 * lim[k] + (1 << 20)]
    txt = "; ".join(f"{k} step peak {got.get(k, float('nan')) / 1e6:.1f} MB, need {lim[k] / 1e6:.1f} MB" for k in lim)
    return (not bad), txt + (f" (over 1.10 x need + 1 MB: {bad})" if bad else "")


def c_atomic_writes(S):
    bad = []
    for m in CORE_MODULES:
        p = os.path.join(REPO, "tahoemap", m)
        tree = ast.parse(open(p, encoding="utf-8").read())
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
            base = f.value.id if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) else ""
            if name == "open" and not base:
                mode = n.args[1] if len(n.args) > 1 else next((k.value for k in n.keywords if k.arg == "mode"), None)
                if isinstance(mode, ast.Constant) and isinstance(mode.value, str) and "w" in mode.value:
                    bad.append(f"{m}:{n.lineno} open(..., {mode.value!r})")
            elif name == "dump" and base == "json":
                bad.append(f"{m}:{n.lineno} json.dump")
            elif name == "to_csv":
                bad.append(f"{m}:{n.lineno} .to_csv")
            elif name == "save" and base == "np":
                bad.append(f"{m}:{n.lineno} np.save")
            elif name in ("remove", "replace") and base == "os":
                bad.append(f"{m}:{n.lineno} os.{name}")
    return (not bad), "; ".join(bad[:12]) or f"no open(..., 'w'), json.dump, .to_csv, np.save, os.remove or " \
                                             f"os.replace in {', '.join(CORE_MODULES)} (the run log's append is not " \
                                             "an output write)"


def c_no_global_warnings(S):
    bad = []
    for m in CORE_MODULES:
        p = os.path.join(REPO, "tahoemap", m)
        tree = ast.parse(open(p, encoding="utf-8").read())
        inside = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.With) and any(isinstance(i.context_expr, ast.Call) and getattr(
                    i.context_expr.func, "attr", "") == "catch_warnings" for i in n.items):
                for k in ast.walk(n):
                    inside.add(id(k))
        imported = set()                                  # the package's own modules (relative imports)
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and (n.level or 0) > 0 and not n.module:
                imported.update(a.asname or a.name for a in n.names)
            elif isinstance(n, ast.Import):
                imported.update(a.asname or a.name for a in n.names if a.name.startswith("tahoemap"))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call):
                a = getattr(n.func, "attr", "")
                if a in ("filterwarnings", "simplefilter") and id(n) not in inside and n.args and \
                        isinstance(n.args[0], ast.Constant) and n.args[0].value == "ignore":
                    bad.append(f"{m}:{n.lineno} filterwarnings('ignore') outside catch_warnings")
                if a == "seterr":
                    bad.append(f"{m}:{n.lineno} np.seterr")
            if isinstance(n, (ast.Assign, ast.AugAssign)):
                tg = n.targets if isinstance(n, ast.Assign) else [n.target]
                for t in tg:
                    if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id in imported:
                        bad.append(f"{m}:{n.lineno} assignment to {t.value.id}.{t.attr}")
    return (not bad), "; ".join(bad[:12]) or "no warning filter outside catch_warnings, no np.seterr, no " \
                                             "assignment to another tahoemap module's attribute"


def c_artifact_flags_deleted(S):
    bad = []
    for m in CORE_MODULES:
        txt = open(os.path.join(REPO, "tahoemap", m), encoding="utf-8").read()
        for w in ("has_artifact", "ARTIFACT_FLAGS"):
            if w in txt:
                bad.append(f"{m} names {w}")
    return (not bad), "; ".join(bad) or "core modules neither define nor read has_artifact / ARTIFACT_FLAGS"


# ============================================================================================ checks (edited run)
def c_no_line_id_group(S):
    E, plan = S.edited()
    if plan["code"] != 0:
        return False, plan["tail"][-800:]
    lines = E.lines
    nl = lines[lines["no_line_id"].to_numpy(bool)]
    want = sum(plan["no_line_id_cells"].values())
    bad = []
    if len(nl) != 1 or int(nl["n_cells"].iloc[0]) != want:
        bad.append(f"no-line-id lines {len(nl)}, cells {nl['n_cells'].tolist()} (planted {want})")
    lm = E.js("atlas/build_info.json").get("line_id_missing") or {}
    c = plan["no_line_id_cells"]
    if lm.get("null") != c["null"] or lm.get("text") != c["nan"] + c[""]:
        bad.append(f"line_id_missing {lm}, planted {c}")
    if len(nl) == 1:
        li = int(nl["line"].iloc[0])
        lc = np.load(E.p(f"{FX}/line_cpm.npy"), mmap_mode="r")
        if not np.isfinite(np.asarray(lc[li])).all():
            bad.append("line_cpm of the no-line-id line not finite")
    return (not bad), "; ".join(bad) or f"one no-line-id line with {want} cells; line_id_missing {lm}"


def c_split_plate_sum(S):
    E, plan = S.edited()
    if plan["code"] != 0:
        return False, plan["tail"][-800:]
    G = E.dims["G"]
    rc = E.recount()["profile"]
    cnt = group_profile_counts(E.out, E.profiles(), E.wells, E.lines, G)
    n_bad = 0
    for pi, c in cnt.items():                                              # both indexed by token id
        if not np.array_equal(np.rint(c), np.rint(rc[pi])):
            n_bad += 1
    pb = os.path.join(E.out, "atlas", "pseudobulk")
    merged = None
    for f in sorted(glob.glob(os.path.join(pb, "group*_files.txt"))):
        if any(plan["merged"][0] in ln or "train-" in ln for ln in open(f, encoding="utf-8")):
            pass
    _ = merged
    return n_bad == 0 and len(cnt) == len(E.profiles()), f"{len(cnt)} profiles, {n_bad} differ from the recount " \
                                                         f"(two plates in one file: {plan['plates_merged']})"


def c_barcode_tie(S):
    E, plan = S.edited()
    if plan["code"] != 0:
        return False, plan["tail"][-800:]
    M = _mods()
    s = plan.get("tied_sample")
    if not s:
        return False, "no sample could be planted"
    sm = pd.read_csv(os.path.join(E.out, "atlas", "sample_map.csv"), dtype={"sample": str}, keep_default_na=False)
    r = sm[sm["sample"] == s]
    tied = str(r["slot_top_tied"].iloc[0]).lower() == "true"
    pb = os.path.join(E.out, "atlas", "pseudobulk")
    bcf = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(pb, "group*_barcodes.csv")))],
                    ignore_index=True)
    bcf["sample"] = bcf["sample"].astype(str)
    bcf = bcf.groupby(["sample", "field", "value"], as_index=False)["n"].sum()
    samples = sm["sample"].astype(str).tolist()
    plates = sm["plate"].astype(str).to_numpy()
    a = M.ST.well_positions(samples, plates, bcf)
    b = M.ST.well_positions(samples, plates, bcf.iloc[::-1].reset_index(drop=True))
    same = a[1] == b[1] and all(a[2][k].reset_index(drop=True).equals(b[2][k].reset_index(drop=True)) for k in
                                range(len(a[2])) if a[2][k] is not None)
    W = E.wells
    w = int(np.flatnonzero(W["sample"].astype(str).to_numpy() == s)[0])
    m = E.mask("well_position_tie", (len(W),))
    slot_val = int(r["slot"].iloc[0])
    lo = min(plan["tied_values"])
    shift = 1 if a[1] is not None else 0
    ok = tied and m[w] and same and slot_val == lo - shift
    return ok, f"sample {s}: tied {tied}, flag {bool(m[w])}, slot {slot_val} (values {plan['tied_values']}), " \
               f"reversed rows same {same}"


def c_missing_columns_recorded(S):
    E, plan = S.edited()
    if plan["code"] != 0:
        return False, plan["tail"][-800:]
    b = E.js("atlas/build_info.json").get("metadata_columns_missing") or {}
    i = E.js(f"{FX}/info.json").get("metadata_columns_missing") or {}
    g = E.genes
    sym_ok = (g.loc[g["symbol"].astype(str) != "", "symbol"].size > 0)
    gm = os.path.normcase(os.path.realpath(os.path.join(E.data, "metadata", "gene_metadata.parquet")))
    files_b = {os.path.normcase(os.path.realpath(f)) for f in b.get("ensembl_id", [])}
    files_i = {os.path.normcase(os.path.realpath(f)) for f in i.get("ensembl_id", [])}
    ok = files_b == {gm} and files_i == {gm} and sym_ok and (g["ensembl_id"].astype(str) == "").all()
    return ok, f"build {b}, effects {i}; ensembl_id empty; symbols kept"


def c_realpath_output(S):
    E, plan = S.edited()
    if plan["code"] != 0:
        return False, plan["tail"][-800:]
    fi = E.js("atlas/file_index.json")
    real = os.path.normcase(plan["out_real"])
    paths = []

    def walk(o):
        if isinstance(o, str):
            paths.append(o)
        elif isinstance(o, dict):
            for k, v in o.items():
                walk(k)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(fi)
    inside = [p for p in paths if os.path.isabs(p) and os.path.normcase(os.path.realpath(p)).startswith(real)]
    return not inside, f"{len(inside)} indexed paths inside the output folder" if inside else \
        "build and effects ran in an output folder inside the data folder reached through a link; none indexed"


def c_base_name_replace(S):
    E, plan = S.edited()
    if plan["code"] != 0:
        return False, plan["tail"][-800:]
    n = len(glob.glob(os.path.join(E.out, "atlas", "pseudobulk", "group*_barcodes.csv")))
    return os.path.basename(E.out) == "x_profiles.csv" and os.path.exists(E.p(f"{FX}/complete.json")) and n > 0, \
        f"output folder {os.path.basename(E.out)!r}: build and effects complete, {n} barcode files"


def c_layout_csv(S):
    F = S.F
    sm = pd.read_csv(os.path.join(F.out, "atlas", "sample_map.csv"), dtype={"sample": str}, keep_default_na=False)
    root = S.s("layout")
    if os.path.isdir(root):
        H.remove_tree(root)
    os.makedirs(root)
    l0, l1 = os.path.join(root, "layout0.csv"), os.path.join(root, "layout1.csv")
    s = pd.to_numeric(sm["slot"]).astype(int)
    pd.DataFrame({"sample": sm["sample"], "slot": s}).to_csv(l0, index=False)
    pd.DataFrame({"sample": sm["sample"], "slot": s + 1}).to_csv(l1, index=False)
    res = []
    for k, lay in ((0, l0), (1, l1)):
        out = os.path.join(root, f"out{k}")
        code, tail = run_core(F.data, out, os.path.join(root, f"logs{k}"), extra_build=("--layout", lay), to="build",
                              opts=stage_opts(F.out))
        if code != 0:
            return False, tail[-800:]
        res.append(pd.read_csv(os.path.join(out, "atlas", "sample_map.csv"), dtype={"sample": str},
                               keep_default_na=False))
    same = res[0].equals(res[1])
    eq_fix = (pd.to_numeric(res[0]["slot"]).astype(int).to_numpy() == s.to_numpy()).all()
    return same and eq_fix, f"0- and 1-based layouts: sample_map equal {same}; slots equal the barcode slots {eq_fix}"


# ============================================================================================ checks (unit runs)
def mini_data(S, name):
    """A small data folder: the metadata and the expression files of one plate (renamed train-0000k-of-0000n)."""
    root = S.s("mini", name)
    if os.path.isdir(root):
        H.remove_tree(root)
    data = os.path.join(root, "data")
    os.makedirs(os.path.join(data, "data"))
    shutil.copytree(os.path.join(S.ctx.data, "metadata"), os.path.join(data, "metadata"))
    files = expression_files(S.ctx.data)
    smeta = pd.read_parquet(os.path.join(S.ctx.data, "metadata", "sample_metadata.parquet"))
    plate_of = dict(zip(smeta["sample"].astype(str), smeta["plate"].astype(str)))
    first = {}
    for f in files:
        s0 = str(pq.read_table(f, columns=["sample"]).column("sample")[0])
        first.setdefault(plate_of[s0], []).append(f)
    plate = sorted(first)[0]
    sel = first[plate]
    for k, f in enumerate(sel):
        shutil.copy2(f, os.path.join(data, "data", f"train-{k:05d}-of-{len(sel):05d}.parquet"))
    return root, data


def build_in_process(data, out):
    M = _mods()
    os.makedirs(os.path.join(out, "atlas"), exist_ok=True)
    return M.ST.run_stage(out, types.SimpleNamespace(data_in=data, data=data, stream=False, reindex=True, workers=1,
                                                     batch_size=20000, limit_files=0, allow_partial=False,
                                                     layout=None, redo=True, memory_gb=_mem(),
                                                     allow_token_overflow=False))


def _edit_file(path, fn):
    t = pq.read_table(path)
    pq.write_table(fn(t), path)


def _list_edit(t, col, fn):
    a = t.column(col).combine_chunks()
    off = np.asarray(a.offsets, dtype=np.int64)
    off = off - off[0]
    vals = np.asarray(a.flatten()).copy()
    fn(vals, off)
    typ = a.type.value_type
    new = pa.ListArray.from_arrays(pa.array(off, pa.int32()), pa.array(vals, typ))
    return t.set_column(t.schema.get_field_index(col), col, new)


def _expect_stop(S, name, exc, edit, needle):
    M = _mods()
    root, data = mini_data(S, name)
    f0 = sorted(glob.glob(os.path.join(data, "data", "*.parquet")))[0]
    detail = edit(data, f0)
    try:
        build_in_process(data, os.path.join(root, "out"))
        return False, f"build ran ({detail})"
    except getattr(M.ST, exc) as e:
        msg = str(e)
        return (needle(detail) in msg), f"{exc}: {msg[:200]} (planted {detail})"


def c_marker_entry0(S):
    def edit(data, f0):
        def fn(vals, off):
            vals[off[0]] = 5
        _edit_file(f0, lambda t: _list_edit(t, "genes", fn))
        return os.path.basename(f0)
    return _expect_stop(S, "marker", "MarkerError", edit, lambda d: "5")


def c_token_overflow(S):
    def edit(data, f0):
        def fn(vals, off):
            vals[off[0] + 1] = 999999
        _edit_file(f0, lambda t: _list_edit(t, "genes", fn))
        return "999999"
    return _expect_stop(S, "token_overflow", "TokenOverflow", edit, lambda d: d)


def c_sample_conflict(S):
    state = {}

    def edit(data, f0):
        t = pq.read_table(f0)
        smp = t.column("sample").to_pandas().astype(str).to_numpy()
        drug = t.column("drug").to_pandas().astype(str).to_numpy().copy()
        s = sorted(set(smp))[0]
        idx = np.flatnonzero(smp == s)
        drug[idx[: idx.size // 2]] = "PlantedOtherDrug"
        t = t.set_column(t.schema.get_field_index("drug"), "drug", pa.array(drug, t.schema.field("drug").type))
        pq.write_table(t, f0)
        state["s"] = s
        return s
    return _expect_stop(S, "sample_conflict", "SampleConflict", edit, lambda d: d)


def c_unit_conflict(S):
    def edit(data, f0):
        sm = os.path.join(data, "metadata", "sample_metadata.parquet")
        df = pd.read_parquet(sm)
        t = pd.concat([pq.read_table(f, columns=["sample", "drug"]).to_pandas()
                       for f in sorted(glob.glob(os.path.join(data, "data", "*.parquet")))]).drop_duplicates()
        n = t.groupby("drug")["sample"].nunique()
        d = str(n[n >= 2].index.sort_values()[0])                 # a drug with two wells in the folder
        s0 = str(t.loc[t["drug"] == d, "sample"].astype(str).sort_values().iloc[0])
        i = df.index[df["sample"].astype(str) == s0][0]
        df.at[i, "drugname_drugconc"] = str(df.at[i, "drugname_drugconc"]).replace("'uM'", "'nM'")
        pq.write_table(pa.Table.from_pandas(df, preserve_index=False).cast(pq.read_schema(sm)), sm)
        return d
    return _expect_stop(S, "unit_conflict", "UnitConflict", edit, lambda d: d.strip())


def c_unreadable_file_stops(S):
    """CORE-50: a file whose plate column cannot be read (no statistics, every value null) stops the build naming
    the file."""
    def edit(data, f0):
        t = pq.read_table(f0)
        i = t.schema.get_field_index("plate")
        t = t.set_column(i, "plate", pa.nulls(t.num_rows, t.schema.field("plate").type))
        pq.write_table(t, f0, write_statistics=False)
        return os.path.basename(f0)
    return _expect_stop(S, "unreadable", "UnreadablePlate", edit, lambda d: d)


def c_profile_integrity(S):
    F = S.F
    M = _mods()
    cp = copy_atlas(F.out, S.s("profile_integrity"))
    pr = sorted(glob.glob(os.path.join(cp, "atlas", "pseudobulk", "group*_profiles.csv")))[0]
    df = pd.read_csv(pr, dtype={"sample": str, "cell_line_id": str}, keep_default_na=False)
    df.loc[0, "total_counts"] = float(df.loc[0, "total_counts"]) + 7.0
    df.to_csv(pr, index=False)
    s = str(df.loc[0, "sample"])
    try:
        M.A.run_stage(cp, types.SimpleNamespace(memory_gb=_mem(), vehicle=None, exclude_plates=None,
                                                plate_factor_min_cpm=0.0))
        return False, "effects ran with a profile total that differs from its counts"
    except M.A.TotalMismatch as e:
        return s in str(e), f"TotalMismatch: {str(e)[:200]}"


def c_build_workers_memory(S):
    """Review CORE-R4: the build's worker count holds each worker's accumulator, batch buffers and its own
    interpreter and modules; together with the main process they stay within --memory-gb on a machine with many
    CPUs; need(--stream) counts the files in flight of that many workers."""
    from tahoemap import cli as C
    M = _mods()
    ST, cm = M.ST, M.common
    G = int(cm.REAL_DIMS.G)
    rows = int(np.ceil(cm.REAL_DIMS.NP / cm.REAL_DIMS.P))
    wb = ST.worker_bytes(G)
    bad, txt = [], []
    if wb < rows * G * 4 + ST.BUILD_BATCH_ENTRIES * 60 + 0.23e9:
        bad.append(f"worker_bytes {wb:,} below accumulator + 60 B per batch entry + 0.23 GB")
    real_cpu = os.cpu_count
    old_env = os.environ.pop("TAHOEMAP_TEST_CHUNKS", None)
    try:
        os.cpu_count = lambda: 64
        for mem in (2.0, 6.0, 25.6, 64.0):
            w = ST._workers(types.SimpleNamespace(workers=0, memory_gb=mem), 14, G)
            used = cm.INTERPRETER_GB + 0.15 + w * wb / 1e9
            txt.append(f"{mem:g} GB: {w} workers ({used:.1f} GB)")
            if w > 1 and used > mem:
                bad.append(f"--memory-gb {mem:g}: {w} workers hold {used:.2f} GB")
        a = C.make_parser().parse_args(["run", "--stream", "--memory-gb", "25.6"])
        n = cm.mem_need("build", cm.REAL_DIMS, a)
        w = ST._workers(types.SimpleNamespace(workers=0, memory_gb=25.6), int(cm.REAL_DIMS.P), G)
        want = (ST.PREFETCH + 1) * w * ST.HF_FILE_BYTES
        got = n.tmp_bytes.get("tmp:hf/in_flight/*")
        if got != want:
            bad.append(f"need(--stream) files in flight {got} for {w} workers (want {want})")
    finally:
        os.cpu_count = real_cpu
        if old_env is not None:
            os.environ["TAHOEMAP_TEST_CHUNKS"] = old_env
    return (not bad), "; ".join(bad) or (f"worker {wb / 1e9:.3f} GB; 64 CPUs: " + ", ".join(txt)
                                         + f"; in flight at 25.6 GB: {want / 1e9:.1f} GB")


def c_streamed_partial(S):
    """Review CORE-R5 (a): a streamed build whose file list names fewer files than expected stops unless
    --allow-partial, and then records partial = true with the missing count (as the local build, CORE-46); a
    --limit-files build is not partial. The network steps are replaced by stand-ins."""
    M = _mods()
    ST = M.ST

    class Reached(Exception):
        pass
    got = {}

    def finish(args, idx, recs, G, **k):
        got.update(k)
        raise Reached
    names = [f"data/train-{i:05d}-of-03388.parquet" for i in range(5)]
    res = []
    for allow, limit in ((False, 0), (True, 0), (False, 3)):
        got.clear()
        hf = S.s("stream_partial", f"hf_{int(allow)}_{limit}")
        if os.path.isdir(hf):
            H.remove_tree(hf)
        os.makedirs(hf)
        args = types.SimpleNamespace(out=S.s("stream_partial", f"atlas_{int(allow)}_{limit}"), limit_files=limit,
                                     workers=1, batch_size=10, allow_partial=allow)
        saved = {n: getattr(ST, n) for n in ("fetch_metadata", "list_files", "plate_of", "run_groups",
                                             "finish_build", "_gene_g")}
        saved_disc = ST.T.discover
        try:
            ST.fetch_metadata = lambda d: None
            ST.list_files = lambda: (list(names), "api")
            ST.plate_of = lambda r: (r, "plateA")
            ST.run_groups = lambda *a, **k: []
            ST.finish_build = finish
            ST._gene_g = lambda idx: (10, {})
            ST.T.discover = lambda *a, **k: {}
            try:
                ST.build(args, hf)
                res.append(("no stop", None))
            except SystemExit as e:
                res.append(("stop", str(e)))
            except Reached:
                res.append(("finished", dict(got)))
        finally:
            for n, f in saved.items():
                setattr(ST, n, f)
            ST.T.discover = saved_disc
    bad = []
    if res[0][0] != "stop" or "--allow-partial" not in (res[0][1] or ""):
        bad.append(f"5 of 3388 files listed, no --allow-partial: {res[0]}")
    if res[1][0] != "finished" or not res[1][1].get("partial") or res[1][1].get("missing") != 3383:
        bad.append(f"with --allow-partial: {res[1]}")
    if res[2][0] != "finished" or res[2][1].get("partial"):
        bad.append(f"--limit-files 3: {res[2]}")
    return (not bad), "; ".join(bad)[:900] or ("5 of 3388 listed: stop naming --allow-partial; with it partial true, "
                                               "missing 3383; --limit-files 3: not partial")


def c_not_copied_kept(S):
    """Review CORE-R5 (b): the streamed copy of the drug metadata leaves out the *-notes-approval columns and keeps
    their names, so a second build on the same copy records the same source_columns_not_copied."""
    M = _mods()
    d = S.s("not_copied")
    if os.path.isdir(d):
        H.remove_tree(d)
    os.makedirs(d)
    col = "test" + M.ST.NOT_COPIED_SUFFIX
    pq.write_table(pa.table({"drug": ["a", "b"], col: ["x", "y"], "moa": ["m", "n"]}),
                   os.path.join(d, "drug_metadata.parquet"))
    first = M.ST._drop_not_copied(d)
    second = M.ST._drop_not_copied(d)
    left = pq.read_schema(os.path.join(d, "drug_metadata.parquet")).names
    ok = first == [col] and second == [col] and col not in left and left == ["drug", "moa"]
    return ok, f"first build {first}, second build {second}; copy columns {left}"


def c_group_choice_tie(S):
    """plate_groups on a table; and the planted run (tied_group_size: four plate-doses of one plate with 19
    non-vehicle wells each, the rest of the plate fewer): every vp of the plate uses the smallest tied vp, which is
    marked group_choice_tied."""
    M = _mods()
    vps = pd.DataFrame({"plate": [0, 0, 0, 1, 1], "n_drug_wells": [5, 5, 3, 30, 30]})
    gv, tied, cand = M.A.plate_groups(types.SimpleNamespace(vps=vps))
    ok = gv[0] == 0 and gv[1] == 0 and gv[2] == 0 and tied[0] and gv[3] == 3 and gv[4] == 4 and not tied[3]
    txt = f"group_vp {gv.tolist()}, tied {tied.astype(int).tolist()} (the smaller vp of a tie, marked)"
    P, plan = _planted_or_fail(S)
    pl = plan["tied_group_size"]
    pk = P.pq(f"{FX}/keys/plates.parquet")
    pi = int(pk.loc[pk["plate_label"].astype(str) == pl["plate"], "plate"].iloc[0])
    v = P.pq(f"{FX}/vps.parquet")
    v = v[v["plate"].to_numpy(np.int64) == pi]
    n = v["n_drug_wells"].to_numpy(np.int64)
    top = v["vp"].to_numpy(np.int64)[n == pl["n_each"]]
    want = int(top.min()) if top.size else -1
    t = v.set_index("vp")
    ok2 = top.size == len(pl["doses"]) and n.max() == pl["n_each"] and (t["group_vp"] == want).all() and \
        bool(t.loc[want, "group_choice_tied"]) and int(t["group_choice_tied"].sum()) == 1
    return bool(ok and ok2), f"{txt}; planted plate {pl['plate']}: vps {t.index.tolist()} with n_drug_wells " \
                             f"{n.tolist()} -> group_vp {sorted(set(t['group_vp'].tolist()))}, tied " \
                             f"{t.index[t['group_choice_tied'].to_numpy(bool)].tolist()}"


def c_nan_conc_dose(S):
    """The planted run (nan_conc_dose: one drug's concentration 'n/a' on two plates): one drug-dose per plate with
    NaN conc and dose text 'plate <plate index>', holding that plate's well (10-core 1.5, CORE-36)."""
    P, plan = _planted_or_fail(S)
    pl = plan["nan_conc_dose"]
    dd = P.dds
    rows = dd[(dd["drug"].astype(str) == pl["drug"]) & dd["conc"].isna()]
    W = P.wells.set_index("w")
    bad = []
    if len(rows) != len(pl["samples"]):
        bad.append(f"{len(rows)} NaN-conc rows for {len(pl['samples'])} wells")
    got = set()
    for _, r in rows.iterrows():
        ws = np.asarray(r["used_w"], dtype=np.int64)
        pls = set(W.loc[ws, "plate"].astype(int)) if ws.size else set()
        got.update(W.loc[ws, "sample"].astype(str))
        if len(pls) != 1 or str(r["dose"]) != f"plate {next(iter(pls))}" or int(r["plate"]) != next(iter(pls)):
            bad.append(f"dd {int(r['dd'])}: dose {r['dose']!r}, plate {r['plate']}, wells on plates {sorted(pls)}")
    if got != set(pl["samples"]):
        bad.append(f"wells {sorted(got)} vs planted {pl['samples']}")
    return (not bad), "; ".join(bad) or f"{len(rows)} drug-doses of {pl['drug']} with NaN conc, dose " \
                                        f"{sorted(rows['dose'].astype(str))}, one planted well each"


def c_replicate_top_ties(S):
    M = _mods()
    v = np.arange(1000, dtype=np.float64) % 600
    v[[10, 20, 30]] = 1e6
    col = np.arange(v.size, dtype=np.int64)
    idx, nt, n = M.keys.top_k(np.abs(v), 500, key=col)
    r_idx, r_nt, _ = M.keys.top_k(np.abs(v[::-1]), 500, key=col[::-1])
    same = np.array_equal(np.sort(idx), np.sort(col[::-1][r_idx]))
    thr = np.sort(np.abs(v))[::-1][499]
    beyond = int((np.abs(v) == thr).sum()) - int((np.abs(v[idx]) == thr).sum())
    ok = idx.size == 500 and nt == beyond and same
    return ok, f"top 500 with ties at the cut: {nt} tied beyond (recount {beyond}); reversed input same {same}"


# ============================================================================================ runner
FIXTURE = ["complete_version", "every_token_column", "every_line_written", "every_well_flagged", "vehicle_dd_row",
           "legacy_units", "tensor_checks", "tensor_values_and_flags", "line_measured_flag", "r_raw_derivation",
           "token_set_one_token", "old_method_equivalence", "conc_pairs", "well_position_record", "build_record",
           "source_tables_recorded", "gene_metadata_conflict", "nonfinite_counts", "well_counts_recount",
           "row_no_peers", "composition_branch", "beta_small_n", "dd_cell_flags", "q_underflow", "scale_source",
           "unscaled_twins", "z_from_parts", "plate_offset_vehicle", "exclude_plates_view", "plate_factor_option",
           "float16_clipping", "need_real_dims", "need_covers_outputs", "tensor_step_memory", "atomic_writes",
           "no_global_warnings", "artifact_flags_deleted"]
EDITED = ["no_line_id_group", "split_plate_sum", "barcode_tie", "missing_columns_recorded", "realpath_output",
          "base_name_replace", "layout_csv", "nan_conc_dose"]
UNIT = ["marker_entry0", "token_overflow", "sample_conflict", "unit_conflict", "unreadable_file_stops",
        "profile_integrity", "group_choice_tie", "replicate_top_ties", "build_workers_memory", "streamed_partial",
        "not_copied_kept"]
CHECKS = FIXTURE + EDITED + UNIT


def _exclude_run(S):
    if getattr(S, "_excl", None) is not None:
        return S._excl
    F = S.F
    pl = F.pq(f"{FX}/plates.parquet")
    label = str(pl["plate_label"].iloc[-1])
    cp = S.s("exclude")
    copy_atlas(F.out, cp)
    veh = str(F.dds.loc[F.dds["is_vehicle"].to_numpy(bool), "drug"].iloc[0]).strip()
    code, tail = cli(["run", "--from", "effects", "--to", "effects", "--data", F.data, "--out", cp,
                      *stage_opts(F.out), "--exclude-plates", label, "--vehicle", veh], S.s("logs", "exclude.log"))
    S._excl = (Fix(cp, F.data), label, code, tail)
    return S._excl


State.exclude_run = _exclude_run


# ------------------------------------------------------------------ the planted run (10-core 12.2 plants)
PLANT_LINES = {"small_line": "CVCL_PL01", "few_comp_genes": "CVCL_PL02"}
PLANT_EDITS = {"few_called": (16.0, 0.0), "huge_z": (1.0, 20.0)}  # counts x factor + reads added per cell


_CONC_FIELD = re.compile(r"(,\s*)([^,()]+?)(\s*,\s*['\"][^'\"]*['\"]\s*\))")


def _conc_text(old, value):
    """drugname_drugconc text with the concentration of its first (drug, conc, unit) triple replaced by value."""
    return _CONC_FIELD.sub(lambda m: m.group(1) + value + m.group(3), str(old), count=1)


def _planted_run(S):
    """(Fix of the planted run, plan): the core plants of 10-core 12.2 that change cells, counts, doses or wells, made
    here in a copy of the fixture's data and run build -> tensor with the fixture's options (they are not plants of
    the shared fixture: delivery, deviations). Rules (no random draw; plates = the plates with one dose in >= 90 %
    of their non-vehicle wells, in label order; drugs = the truth's inert drugs in order):
      small_line      150 cells of the first 12 non-vehicle wells (by slot) of plate 5 get a new cell_line_id
      few_comp_genes  12 cells of the first 34 non-vehicle wells of plate 6 get another new cell_line_id and keep
                      only the reads of 150 tokens (the line passes the composition rule for < 200 tokens)
      nan_conc_dose   inert drug 3 on plates 1 and 2: drugname_drugconc concentration 'n/a'
      tied_group_size plate 4: the non-vehicle wells by slot get 0.1, 0.2, 0.3, 0.4 uM (19 wells each); the rest keep
                      their dose (< 19 wells): four plate-doses tie for the group
      lone_row_well   plate 3, row C: every well but the first non-vehicle one removed (cells and metadata rows)
      few_called      the wells of inert drug 1 at plate 1's dose: counts of 5 tokens x 16
      huge_z          the wells of inert drug 2 at plate 1's dose: 20 reads of 1 token added to every cell"""
    if getattr(S, "_planted", None) is not None:
        return S._planted
    F = S.F
    src = S.ctx.data
    root = S.s("planted")
    if os.path.isdir(root):
        H.remove_tree(root)
    data = os.path.join(root, "data_p")
    os.makedirs(os.path.join(data, "data"))
    shutil.copytree(os.path.join(src, "metadata"), os.path.join(data, "metadata"))
    sm_p = os.path.join(data, "metadata", "sample_metadata.parquet")
    sm_t = pq.read_table(sm_p)
    sm = sm_t.to_pandas()
    sm["sample"] = sm["sample"].astype(str)
    fw = F.wells[["sample", "slot", "is_vehicle", "conc", "dd"]].copy()
    fw["sample"] = fw["sample"].astype(str)
    meta = sm[["sample", "plate", "drug"]].merge(fw, on="sample", how="inner")
    meta["plate"] = meta["plate"].astype(str)
    drugw = meta[~meta["is_vehicle"].astype(bool)].sort_values(["plate", "slot"])
    one_dose = [p for p in sorted(drugw["plate"].unique(), key=lambda x: (len(x), x))
                if drugw.loc[drugw["plate"] == p, "conc"].value_counts(normalize=True).iloc[0] >= 0.9]
    inert = [d for d in ((S.ctx.truth.get("method_v3") or {}).get("inert_drugs") or [])
             if (drugw["drug"].astype(str) == d).any()]
    if len(one_dose) < 6 or len(inert) < 3:
        raise H.Skip(f"the planted run needs 6 plates of one main dose and 3 inert drugs ({len(one_dose)}, "
                     f"{len(inert)})")
    p0, p1, p2, p3, p4, p5 = one_dose[:6]
    on = {p: drugw[drugw["plate"] == p] for p in one_dose[:6]}
    plan = {}
    remove, relabel, scale, conc_new = set(), {}, {}, {}
    # small_line, few_comp_genes
    sm_w = on[p4]["sample"].tolist()[:12]
    for i, s in enumerate(sm_w):
        relabel[s] = (13 if i < 6 else 12, PLANT_LINES["small_line"], None)
    g = F.genes
    keep_tok = np.sort(g.loc[g["reads_total"].to_numpy(np.int64) > 0, "token_id"].to_numpy(np.int64))[1:151]
    fc_w = on[p5]["sample"].tolist()[:34]
    for s in fc_w:
        relabel[s] = (12, PLANT_LINES["few_comp_genes"], keep_tok)
    plan["small_line"] = {"cell_line_id": PLANT_LINES["small_line"], "n_cells": 150, "plate": p4, "samples": sm_w}
    plan["few_comp_genes"] = {"cell_line_id": PLANT_LINES["few_comp_genes"], "n_cells": 12 * len(fc_w),
                              "plate": p5, "n_tokens": int(keep_tok.size)}
    # few_called, huge_z: SYNTH tokens by token id (5 with pooled CPM 100-400; the one with the smallest CPM)
    syn = g[g["symbol"].astype(str).str.startswith("SYNTH")].sort_values("token_id")
    cpm = syn["pooled_cpm"].to_numpy(np.float64)
    few_tok = syn.loc[(cpm > 100) & (cpm < 400), "token_id"].to_numpy(np.int64)[:5]
    huge_tok = int(syn["token_id"].to_numpy(np.int64)[int(np.argmin(cpm))])
    for key, drug, toks in (("few_called", inert[0], few_tok), ("huge_z", inert[1], np.array([huge_tok]))):
        d0 = on[p0].loc[on[p0]["drug"].astype(str) == drug, "dd"]
        ws = fw.loc[fw["dd"] == int(d0.iloc[0]), "sample"].tolist()
        for s in ws:
            scale[s] = [(int(t), *PLANT_EDITS[key]) for t in toks]
        plan[key] = {"drug": drug, "conc": float(on[p0]["conc"].iloc[0]), "samples": ws,
                     "tokens": [int(t) for t in toks], "factor": PLANT_EDITS[key][0], "added": PLANT_EDITS[key][1]}
    # nan_conc_dose
    nd = inert[2]
    nan_w = [s for p in (p0, p1) for s in on[p].loc[on[p]["drug"].astype(str) == nd, "sample"]]
    for s in nan_w:
        conc_new[s] = "'n/a'"
    plan["nan_conc_dose"] = {"drug": nd, "plates": [p0, p1], "samples": nan_w}
    # tied_group_size
    tw = on[p3]["sample"].tolist()
    if not 0 < len(tw) - 76 < 19:
        raise H.Skip(f"plate {p3}: {len(tw)} non-vehicle wells (the tie needs 77..94)")
    doses = (0.1, 0.2, 0.3, 0.4)
    for i, s in enumerate(tw[:76]):
        conc_new[s] = repr(doses[i // 19])
    plan["tied_group_size"] = {"plate": p3, "doses": list(doses), "n_each": 19, "n_rest": len(tw) - 76}
    # lone_row_well
    rowc = meta[(meta["plate"] == p2) & (meta["slot"] // 12 == 2)].sort_values("slot")
    lone = rowc.loc[~rowc["is_vehicle"].astype(bool), "sample"].iloc[0]
    remove.update(s for s in rowc["sample"] if s != lone)
    plan["lone_row_well"] = {"plate": p2, "sample": lone, "removed": sorted(remove)}
    # metadata
    sm2 = sm[~sm["sample"].isin(remove)].copy()
    for s, c in conc_new.items():
        i = sm2.index[sm2["sample"] == s][0]
        old = str(sm2.at[i, "drugname_drugconc"])
        new = _conc_text(old, c)
        got = _mods().TL.parse_conc_pairs(new)
        want = float("nan") if c.startswith("'") else float(c)
        if len(got) != 1 or not (got[0][0] == want or (math.isnan(want) and math.isnan(got[0][0]))):
            raise RuntimeError(f"sample {s}: drugname_drugconc {old!r} -> {new!r} reads {got}")
        sm2.at[i, "drugname_drugconc"] = new
    pq.write_table(pa.Table.from_pandas(sm2, schema=sm_t.schema, preserve_index=False), sm_p)
    cl_p = os.path.join(data, "metadata", "cell_line_metadata.parquet")
    cl_t = pq.read_table(cl_p)
    cl = cl_t.to_pandas()
    add = pd.concat([cl.iloc[[0]]] * len(PLANT_LINES), ignore_index=True)
    for k, (name, cid) in enumerate(PLANT_LINES.items()):
        add.at[k, "Cell_ID_Cellosaur"] = cid
        add.at[k, "cell_name"] = f"PLANT{k + 1}"
        add.at[k, "Cell_ID_DepMap"] = f"ACH-99999{k}"
    pq.write_table(pa.Table.from_pandas(pd.concat([cl, add], ignore_index=True), schema=cl_t.schema,
                                        preserve_index=False), cl_p)
    # expression files
    touched = remove | set(relabel) | set(scale)
    left = {s: v[0] for s, v in relabel.items()}
    for f in expression_files(src):
        dst = os.path.join(data, "data", os.path.basename(f))
        if not touched.intersection(pq.read_table(f, columns=["sample"]).column("sample").to_pylist()):
            try:
                os.symlink(f, dst)
            except OSError:
                shutil.copy2(f, dst)
            continue
        t = pq.read_table(f)
        df = t.to_pandas()
        smp = df["sample"].astype(str).to_numpy()
        for i in range(len(df)):
            s = smp[i]
            if s in relabel and left[s] > 0:
                left[s] -= 1
                df.at[i, "cell_line_id"] = relabel[s][1]
                kt = relabel[s][2]
                if kt is not None:
                    gg, ee = np.asarray(df.at[i, "genes"]), np.asarray(df.at[i, "expressions"])
                    m = np.isin(gg, kt)
                    m[0] = True                                         # entry 0: the marker
                    df.at[i, "genes"], df.at[i, "expressions"] = gg[m], ee[m]
            if s in scale:
                gg, ee = np.asarray(df.at[i, "genes"]), np.array(df.at[i, "expressions"], dtype=np.float32)
                for tok, fac, plus in scale[s]:
                    m = gg == tok
                    m[0] = False
                    if plus and not m.any():                            # a token the cell has no read of
                        k = 1 + int(np.searchsorted(gg[1:], tok))
                        gg, ee = np.insert(gg, k, tok), np.insert(ee, k, np.float32(0))
                        m = gg == tok
                        m[0] = False
                    ee[m] = ee[m] * np.float32(fac) + np.float32(plus)
                df.at[i, "genes"], df.at[i, "expressions"] = gg, ee
        df = df[~pd.Series(smp).isin(remove).to_numpy()]
        pq.write_table(pa.Table.from_pandas(df, schema=t.schema, preserve_index=False), dst)
    short = {s: n for s, n in left.items() if n}
    if short:
        raise RuntimeError(f"planted run: samples with fewer cells than relabelled: {short}")
    out = os.path.join(root, "out")
    code, tail = run_core(data, out, os.path.join(root, "logs"), opts=stage_opts(F.out))
    plan["code"], plan["tail"] = code, tail
    S._planted = (Fix(out, data), plan)
    return S._planted


State.planted = _planted_run


def _planted_or_fail(S):
    """(Fix, plan) of the planted run; raises when its pipeline failed."""
    P, plan = S.planted()
    if plan["code"] != 0:
        raise RuntimeError(f"planted run failed: {plan['tail'][-1500:]}")
    return P, plan


def run(ctx):
    """[(check name, value)] for run_tests.py (required: land)."""
    if not getattr(ctx, "pipeline_ok", True):
        return [(n, ("skip", "the fixture pipeline failed")) for n in CHECKS]
    S = State(ctx)
    res = []
    for name in CHECKS:
        fn = globals()[f"c_{name}"]
        r = H.run_block(f"test_core_rules::{name}", fn, S, required=TEST["required"], package=TEST["package"],
                        test="test_core_rules")
        H.print_result(r)
        res.append(r)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--work", default=os.path.join(REPO, "tests", "_work_core_rules"))
    ap.add_argument("--only", default="", help="comma list of check names")
    ap.add_argument("--reuse", action="store_true", help="keep the data and the run of --work when present")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    data = os.path.join(work, f"data_seed{a.seed}")
    out = os.path.join(work, f"out_seed{a.seed}")
    t0 = time.time()
    if not (a.reuse and os.path.exists(os.path.join(data, "ground_truth.json"))):
        if os.path.isdir(data):
            H.remove_tree(data)
        r = subprocess.run([sys.executable, os.path.join(HERE, "make_synthetic_tahoe.py"), data, "--seed",
                            str(a.seed)], cwd=REPO, capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f"generator failed: {r.stdout[-1500:]}{r.stderr[-1500:]}")
    if not (a.reuse and os.path.exists(os.path.join(out, *FX.split("/"), "complete.json"))
            and os.path.exists(os.path.join(out, "tensor", "info.json"))):
        if os.path.isdir(out):
            H.remove_tree(out)
        code, tail = run_core(data, out, os.path.join(work, "logs"), opts=["--min-cells", "10", "--memory-gb",
                                                                            str(_mem()), "--offline"])
        if code != 0:
            sys.exit(f"pipeline failed: {tail[-2000:]}")
        with open(os.path.join(out, "run_options.json"), "w", encoding="utf-8") as fh:
            json.dump({"min_cells": 10}, fh)
    with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
        truth = json.load(fh)
    ctx = H.Ctx(REPO, work, a.seed, data, out, truth, False)
    global CHECKS
    if a.only:
        CHECKS = [c for c in CHECKS if c in set(a.only.split(","))]
    res = run(ctx)
    n = H.summary(res)
    print(f"\ntest_core_rules: {H.summary_text(n)} ({time.time() - t0:.0f} s)")
    sys.exit(1 if n.get("FAIL", 0) else 0)


if __name__ == "__main__":
    main()
