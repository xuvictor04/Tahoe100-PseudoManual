#!/usr/bin/env python3
"""test_harness.py - the harness's own checks (80-harness-docs 10.1): the compare_outputs controls, the p99 scale, the
relabel variants, the status mapping, the retire runner, the block inventory, the warn list, the generator at defaults,
plug-in isolation, the truth identities, the memory of a comparison, the peak measure, the inert blank rule,
remove_tree's guard, the Tahoe source text kept out of the outputs, the reference fixture's counts and cutter, and
(integration) a numbers-only truth, callers of the common helpers and the rules tests of the landed packages.

    python3 tests/test_harness.py [--workdir DIR] [--only NAME[,NAME...]] [--integration]

run(ctx) is called by tests/run_tests.py (discovery); standalone, the checks that need a finished output use
WORKDIR/out_seed0 and WORKDIR/data_seed0 when they exist (else SKIP). Each check prints one line
`[STATUS] test_harness::<check> -- <numbers>`; exit code 1 when any check fails.
"""

import argparse
import ast
import glob
import importlib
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
import pyarrow as pa
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
for _p in (HERE, REPO):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _helpers as H  # noqa: E402
import compare_outputs as CO  # noqa: E402

TEST = {"package": "harness", "kind": "unit", "required": "land"}
INTEGRATION_ONLY = ("truth_numbers_only", "orphan_helpers", "rules_tests_present")
Col, FileSpec, PairRule = CO.Col, CO.FileSpec, CO.PairRule


# ------------------------------------------------------------------------------------- compare_outputs controls
def _write(root, files):
    for rel, obj in files.items():
        p = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if rel.endswith(".parquet"):
            pq.write_table(obj, p)
        elif rel.endswith(".npy"):
            np.save(p, obj)
        elif rel.endswith(".json") or rel.endswith(".canvas"):
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(obj, fh)
        else:
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(obj)


def run_pair(base_files, var_files, specs, mode, variant="", relabel=None, inner_specs=None, entities=None,
             tie_rep=None, stages=None, flag_sources=None, gene_labels=None):
    tmp = tempfile.mkdtemp(prefix="tm_ctl_")
    try:
        b, v = os.path.join(tmp, "base"), os.path.join(tmp, "var")
        os.makedirs(b)
        os.makedirs(v)
        _write(b, base_files)
        _write(v, var_files)
        return CO.compare(b, v, mode, relabel=relabel, stages=stages, variant=variant, specs=specs,
                          inner_specs=inner_specs, entities=entities, tie_rep=tie_rep, flag_sources=flag_sources,
                          gene_labels=gene_labels)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def status_of(rep, unit):
    for u in rep.units:
        if u.unit == unit or f"{u.file}:{u.unit}".endswith(unit):
            return u.status
    return "absent"


def _t(**cols):
    return pa.table(cols)


def _rmap(**fields):
    m = {"gene": {"symbol": {}, "ensembl_id": {}, "token_id": {}}, "drug": {"drug": {}},
         "line": {"cell_line_id": {}, "cell_name": {}, "depmap_id": {}, "cellosaurus_id": {}},
         "plate": {"plate_label": {}}, "well": {"sample": {}}}
    for k, v in fields.items():
        ent, f = k.split("__")
        m[ent][f] = v
    return {"format": 1, "maps": m}


GENES = FileSpec("toy/genes.parquet", "toy", kind="parquet", keys=("col",), columns=(
    Col("col", "int32", "key", entity="gene"), Col("symbol", "string", "label", entity="gene", label_field="symbol"),
    Col("x", "float64", "value")))
TIED = FileSpec("toy/tied.parquet", "toy", kind="parquet", keys=("col",), tie_group="tg", columns=(
    Col("col", "int32", "key", entity="gene"), Col("rank", "int32", "order"), Col("value", "float64", "value"),
    Col("tg", "int32", "tie")))
LISTS = FileSpec("toy/lists.parquet", "toy", kind="parquet", keys=("col",), columns=(
    Col("col", "int32", "key", entity="gene"), Col("ms", "list<int32>", "key_ref", entity="gene", multiset=True),
    Col("seq", "list<int32>", "key_ref", entity="gene")))
EDGES = FileSpec("toy/edges.parquet", "toy", kind="parquet", keys=("a", "b"),
                 pairs=(PairRule("a", "b", (("ca", "cb"),)),), columns=(
    Col("a", "int32", "key_ref", entity="gene"), Col("b", "int32", "key_ref", entity="gene"),
    Col("ca", "string", "xref"), Col("cb", "string", "xref"), Col("w", "float64", "statistic")))
FLAGS = FileSpec("toy/flags.parquet", "toy", kind="parquet", keys=("col",), columns=(
    Col("col", "int32", "key", entity="gene"), Col("flags", "int64", "flag"), Col("v", "float64", "value")))
INFO = FileSpec("toy/info.json", "toy", kind="json", columns=(
    Col("minutes", "float64", "run_fact"), Col("*", "float64", "value")))
F32 = FileSpec("toy/f32.parquet", "toy", kind="parquet", keys=("col",), columns=(
    Col("col", "int32", "key", entity="gene"), Col("v", "float32", "value")))
F16 = FileSpec("toy/f16.npy", "toy", kind="npy", axes=("gene",), columns=(Col("values", "float16", "value"),))
RULED = FileSpec("toy/ruled.parquet", "toy", kind="parquet", keys=("col",), columns=(
    Col("col", "int32", "key", entity="gene"), Col("ann", "string", "xref", label_rule="hgnc_symbol_match"),
    Col("v", "float64", "value")))
XREF = FileSpec("toy/xref.parquet", "toy", kind="parquet", keys=("col",), columns=(
    Col("col", "int32", "key", entity="gene"), Col("target", "string", "xref")))
DDS = FileSpec("toy/dds.parquet", "toy", kind="parquet", keys=("dd",), columns=(
    Col("dd", "int32", "key", entity="dd"), Col("drug", "string", "label", entity="drug", label_field="drug")))
TEXT = FileSpec("toy/report.md", "toy", kind="md", text_rule="labels_mapped")
README = FileSpec("toy/README.md", "toy", kind="md", text_rule="exact", flag_text_marks=(CO.README_FLAG_MARK,))
LINES = FileSpec("toy/lines.parquet", "toy", kind="parquet", keys=("line",), columns=(
    Col("line", "int16", "key", entity="line"),
    Col("cell_line_id", "string", "label", entity="line", label_field="cell_line_id"),
    Col("cell_name", "string", "label", entity="line", label_field="cell_name")))
STAMP = FileSpec("toy/stamp.json", "toy", kind="json", columns=(
    Col("options.vehicle", "string", "option_record", option="vehicle"),
    Col("options.min_cells", "int64", "option_record", option="min_cells")))
BOX = FileSpec("toy/box.tsf", "toy", kind="canvas", inner="toy_box", text_rule="decoded")
TENSOR = FileSpec("toy/R.npy", "toy", kind="npy", axes=("profile", "gene"),
                  columns=(Col("values", "float32", "value"),))
NBR = FileSpec("toy/nbr.npy", "toy", kind="npy", axes=("gene", "k"),
               columns=(Col("values", "int32", "key_ref", entity="gene"),))
MEMBERS = FileSpec("toy/members.npy", "toy", kind="npy", axes=("module", "k"),
                   columns=(Col("values", "int32", "key_ref", entity="gene", multiset=True),))
ARRAY_ENTITIES = {"profile": "", "gene": "gene", "k": "", "module": ""}
ROOT_STAMP = FileSpec("stages/*.json", "", kind="json", columns=(
    Col("options.min_cells", "int64", "option_record", option="min_cells"), Col("flags_mode.flags", "string", "flag"),
    Col("n", "int64", "statistic")))
ROOT_OPTIONS = FileSpec("run_options.json", "", kind="json", required=False,
                        columns=(Col("*", "json", "option_record", option="*"),))


def _gene_ties(rep):
    rep = np.asarray(rep)
    return lambda out, e: rep if e == "gene" else None


def controls():
    """[(number, text, required, got)] for every control of 2.7."""
    out = []

    def add(n, text, want, got):
        out.append((n, text, want, got))

    g3 = _t(col=pa.array([0, 1, 2], pa.int32()), symbol=["A", "B", "C"], x=[1.0, 2.0, 3.0])
    rm = _rmap(gene__symbol={"A": "G_0", "B": "G_1", "C": "G_2"})
    ok_v = _t(col=pa.array([0, 1, 2], pa.int32()), symbol=["G_0", "G_1", "G_2"], x=[1.0, 2.0, 3.0])
    bad_v = _t(col=pa.array([0, 1, 2], pa.int32()), symbol=["G_1", "G_0", "G_2"], x=[1.0, 2.0, 3.0])
    r = run_pair({"toy/genes.parquet": g3}, {"toy/genes.parquet": ok_v}, [GENES], "invariance", "R", rm)
    add(0, "sanity: labels relabelled by the map", "SAME", status_of(r, "symbol"))
    r = run_pair({"toy/genes.parquet": g3}, {"toy/genes.parquet": bad_v}, [GENES], "invariance", "R", rm)
    add(1, "two genes' symbols swapped, map unchanged (R)", "DIFF", status_of(r, "symbol"))

    tb = _t(col=pa.array([0, 1, 2, 3], pa.int32()), rank=pa.array([0, 1, 2, 3], pa.int32()),
            value=[4.0, 3.0, 3.0, 1.0], tg=pa.array([-1, 1, 1, -1], pa.int32()))
    tv = _t(col=pa.array([0, 1, 2, 3], pa.int32()), rank=pa.array([0, 1, 2, 3], pa.int32()),
            value=[4.0, 3.0, 3.5, 1.0], tg=pa.array([-1, 1, 1, -1], pa.int32()))
    tb2 = _t(col=pa.array([0, 1, 2, 3], pa.int32()), rank=pa.array([0, 1, 2, 3], pa.int32()),
             value=[4.0, 3.0, 3.5, 1.0], tg=pa.array([-1, 1, 1, -1], pa.int32()))
    tv2 = _t(col=pa.array([0, 1, 2, 3], pa.int32()), rank=pa.array([0, 1, 2, 3], pa.int32()),
             value=[4.0, 3.5, 3.0, 1.0], tg=pa.array([-1, 1, 1, -1], pa.int32()))
    r = run_pair({"toy/tied.parquet": tb2}, {"toy/tied.parquet": tv2}, [TIED], "invariance", "P")
    add(2, "a non-order column swapped between two rows of one tie group (P)", "DIFF", status_of(r, "value"))
    del tb, tv
    tv3 = _t(col=pa.array([0, 1, 2, 3], pa.int32()), rank=pa.array([0, 2, 1, 3], pa.int32()),
             value=[4.0, 3.0, 3.5, 1.0], tg=pa.array([-1, 1, 1, -1], pa.int32()))
    r = run_pair({"toy/tied.parquet": tb2}, {"toy/tied.parquet": tv3}, [TIED], "invariance", "P")
    add(3, "only the rank swapped between two rows of one tie group (P)", "SAME",
        "SAME" if r.ok() and status_of(r, "rank") == "SAME" else status_of(r, "rank"))

    lt = pa.list_(pa.int32())
    lb = _t(col=pa.array([0, 1], pa.int32()), ms=pa.array([[1, 2, 3], [0]], lt), seq=pa.array([[1, 2, 3], [0]], lt))
    l1 = _t(col=pa.array([0, 1], pa.int32()), ms=pa.array([[1, 2, 4], [0]], lt), seq=pa.array([[1, 2, 3], [0]], lt))
    l2 = _t(col=pa.array([0, 1], pa.int32()), ms=pa.array([[3, 1, 2], [0]], lt), seq=pa.array([[1, 2, 3], [0]], lt))
    l3 = _t(col=pa.array([0, 1], pa.int32()), ms=pa.array([[1, 2, 3], [0]], lt), seq=pa.array([[3, 1, 2], [0]], lt))
    r = run_pair({"toy/lists.parquet": lb}, {"toy/lists.parquet": l1}, [LISTS], "invariance", "P")
    add(4, "one element of a list<int32> key_ref changed (P)", "DIFF", status_of(r, "ms"))
    r = run_pair({"toy/lists.parquet": lb}, {"toy/lists.parquet": l2}, [LISTS], "invariance", "P")
    add(4, "a multiset list permuted (P)", "SAME", status_of(r, "ms"))
    r = run_pair({"toy/lists.parquet": lb}, {"toy/lists.parquet": l3}, [LISTS], "invariance", "P")
    add(4, "an ordered list permuted (P)", "DIFF", status_of(r, "seq"))

    eb = _t(a=pa.array([0, 1], pa.int32()), b=pa.array([2, 3], pa.int32()), ca=["c0", "c1"], cb=["c2", "c3"],
            w=[0.5, 0.25])
    e1 = _t(a=pa.array([2, 1], pa.int32()), b=pa.array([0, 3], pa.int32()), ca=["c2", "c1"], cb=["c0", "c3"],
            w=[0.5, 0.25])
    e2 = _t(a=pa.array([2, 1], pa.int32()), b=pa.array([0, 3], pa.int32()), ca=["c0", "c1"], cb=["c2", "c3"],
            w=[0.5, 0.25])
    r = run_pair({"toy/edges.parquet": eb}, {"toy/edges.parquet": e1}, [EDGES], "invariance", "P")
    add(5, "edge (a, b) stored as (b, a) with the sided columns swapped (P)", "SAME", "SAME" if r.ok() else "DIFF")
    r = run_pair({"toy/edges.parquet": eb}, {"toy/edges.parquet": e2}, [EDGES], "invariance", "P")
    add(5, "edge (a, b) stored as (b, a), sided columns not swapped (P)", "DIFF", status_of(r, "ca"))

    fb = _t(col=pa.array([0, 1], pa.int32()), flags=pa.array([0, 4], pa.int64()), v=[1.0, 2.0])
    fv = _t(col=pa.array([0, 1], pa.int32()), flags=pa.array([0, 5], pa.int64()), v=[1.0, 2.0])
    r = run_pair({"toy/flags.parquet": fb}, {"toy/flags.parquet": fv}, [FLAGS], "inert", "blank")
    add(6, "a flag column changed (inert)", "EXCLUDED_FLAG changed 1",
        f"{status_of(r, 'flags')} changed {r.flag_units_changed}")
    r = run_pair({"toy/flags.parquet": fb}, {"toy/flags.parquet": fv}, [FLAGS], "invariance", "P")
    add(6, "a flag column changed (invariance P)", "DIFF", status_of(r, "flags"))

    jb = {"minutes": 1.5, "x_minutes": 2.0, "n": 3.0}
    r = run_pair({"toy/info.json": jb}, {"toy/info.json": dict(jb, minutes=9.0)}, [INFO], "invariance", "P")
    add(7, "a declared run_fact key changed (P)", "EXCLUDED_RUN_FACT", status_of(r, "minutes"))
    r = run_pair({"toy/info.json": jb}, {"toy/info.json": dict(jb, x_minutes=9.0)}, [INFO], "invariance", "P")
    add(7, "an undeclared key x_minutes changed (P)", "DIFF", status_of(r, "*"))

    r = run_pair({"toy/genes.parquet": g3}, {"toy/genes.parquet": g3, "toy/stray.txt": "x"}, [GENES],
                 "invariance", "P")
    add(8, "a file only in the variant", "EXTRA", status_of(r, "toy/stray.txt:*"))
    r = run_pair({"toy/genes.parquet": g3, "toy/info.json": jb}, {"toy/genes.parquet": g3}, [GENES, INFO],
                 "invariance", "P")
    add(8, "a required file only in the base", "MISSING_VARIANT", status_of(r, "toy/info.json:*"))
    r = run_pair({"toy/box.tsf": "TSF1"}, {"toy/box.tsf": "TSF1"}, [BOX], "invariance", "P",
                 inner_specs={"toy_box": [GENES]})
    add(8, "a container with no decoder (kind canvas); ok() False", "NOT_COMPARED False",
        f"{status_of(r, '*')} {r.ok()}")

    vb = _t(col=pa.array([0, 1, 2], pa.int32()), v=pa.array([1.0, 1.0, 1.0], pa.float32()))
    v2 = _t(col=pa.array([0, 1, 2], pa.int32()), v=pa.array([1.0, 1.0 + 2e-6, 1.0], pa.float32()))
    v5 = _t(col=pa.array([0, 1, 2], pa.int32()), v=pa.array([1.0, np.float32(1.0) + np.float32(5e-7), 1.0],
                                                           pa.float32()))
    r = run_pair({"toy/f32.parquet": vb}, {"toy/f32.parquet": v2}, [F32], "same")
    add(9, "float32 changed by 2e-6 relative", "DIFF", status_of(r, "v"))
    r = run_pair({"toy/f32.parquet": vb}, {"toy/f32.parquet": v5}, [F32], "same")
    add(9, "float32 changed by 5e-7 relative", "SAME", status_of(r, "v"))
    hb = np.ones(4, dtype=np.float16)
    h1, h3 = hb.copy(), hb.copy()
    h1[1] = np.nextafter(np.float16(1), np.float16(2))
    h3[1] = np.float16(1) + np.float16(3 * 2 ** -10)
    r = run_pair({"toy/f16.npy": hb}, {"toy/f16.npy": h1}, [F16], "same")
    add(9, "float16 changed by 1 ulp", "SAME", status_of(r, "values"))
    r = run_pair({"toy/f16.npy": hb}, {"toy/f16.npy": h3}, [F16], "same")
    add(9, "float16 changed by 3 ulp", "DIFF", status_of(r, "values"))

    rb = _t(col=pa.array([0, 1], pa.int32()), ann=["TP53 match", "none"], v=[1.0, 2.0])
    rv = _t(col=pa.array([0, 1], pa.int32()), ann=["no match", "none"], v=[1.0, 2.0])
    r = run_pair({"toy/ruled.parquet": rb}, {"toy/ruled.parquet": rv}, [RULED], "invariance", "K", _rmap())
    add(10, "a unit with label_rule differs (K)", "RULE", status_of(r, "ann"))
    r = run_pair({"toy/ruled.parquet": rb}, {"toy/ruled.parquet": rv}, [RULED], "invariance", "P")
    add(10, "a unit with label_rule differs (P)", "DIFF", status_of(r, "ann"))

    xb = _t(col=pa.array([0, 1], pa.int32()), target=["T1", ""])
    xv = _t(col=pa.array([0, 1], pa.int32()), target=["", ""])
    r = run_pair({"toy/xref.parquet": xb}, {"toy/xref.parquet": xv}, [XREF], "invariance", "R", _rmap())
    add(11, "an xref unit differs (R)", "XREF_LABEL", status_of(r, "target"))
    r = run_pair({"toy/xref.parquet": xb}, {"toy/xref.parquet": xv}, [XREF], "invariance", "P")
    add(11, "an xref unit differs (P)", "DIFF", status_of(r, "target"))

    r = run_pair({}, {}, [GENES], "same")
    add(12, "an empty output pair; ok()", "False", str(r.ok()))

    nb = _t(col=pa.array([0, 1], pa.int32()), v=pa.array([np.nan, np.nan], pa.float32()))
    nv = _t(col=pa.array([0, 1], pa.int32()), v=pa.array([1.0, np.nan], pa.float32()))
    r = run_pair({"toy/f32.parquet": nb}, {"toy/f32.parquet": nv}, [F32], "same")
    add(13, "NaN vs 1.0", "DIFF", status_of(r, "v"))
    r = run_pair({"toy/f32.parquet": nb}, {"toy/f32.parquet": nb}, [F32], "same")
    add(13, "NaN vs NaN", "SAME", status_of(r, "v"))

    drugs = ["Aspirin", "Bortezomib", "DMSO_TF"]
    kmap = {"Aspirin": "Bortezomib", "Bortezomib": "DMSO_TF", "DMSO_TF": "Aspirin"}
    db = _t(dd=pa.array([0, 1, 2], pa.int32()), drug=drugs)
    dv_free = _t(dd=pa.array([0, 1, 2], pa.int32()), drug=[kmap[d] for d in drugs])
    renamed = [kmap[d] for d in drugs]
    order = sorted(range(3), key=lambda i: renamed[i])
    dv_sorted = _t(dd=pa.array(list(range(3)), pa.int32()), drug=[renamed[i] for i in order])
    r = run_pair({"toy/dds.parquet": db}, {"toy/dds.parquet": dv_free}, [DDS], "invariance", "K",
                 _rmap(drug__drug=kmap))
    add(14, "drugs renamed (vehicle included), keys from label-free data (K)", "SAME", status_of(r, "drug"))
    r = run_pair({"toy/dds.parquet": db}, {"toy/dds.parquet": dv_sorted}, [DDS], "invariance", "K",
                 _rmap(drug__drug=kmap))
    add(14, "drugs renamed (vehicle included), key computed from sorted labels (K)", "DIFF", status_of(r, "drug"))

    km = _rmap(gene__symbol={"TP53": "MDM2", "MDM2": "TP53"})
    base_t = "TP53 log2 change 1.234 in 12 wells\n"
    r = run_pair({"toy/report.md": base_t}, {"toy/report.md": "MDM2 log2 change 1.235 in 12 wells\n"}, [TEXT],
                 "invariance", "K", km)
    add(15, "text: a number one unit off in the last digit (K)", "SAME", status_of(r, "text"))
    r = run_pair({"toy/report.md": base_t}, {"toy/report.md": "MDM2 log2 change 1.236 in 12 wells\n"}, [TEXT],
                 "invariance", "K", km)
    add(15, "text: a number two units off (K)", "DIFF", status_of(r, "text"))
    r = run_pair({"toy/report.md": base_t}, {"toy/report.md": "TP53 log2 change 1.234 in 12 wells\n"}, [TEXT],
                 "invariance", "K", km)
    add(15, "text: a label swapped (K)", "DIFF", status_of(r, "text"))

    ib = "# Report\nFlags: F1 (2 wells)\nvalue 3\n"
    r = run_pair({"toy/report.md": ib}, {"toy/report.md": "# Report\nFlags: none\nvalue 3\n"}, [TEXT], "inert",
                 "blank")
    add(16, "inert: a Flags: line changed", "SAME", status_of(r, "text"))
    r = run_pair({"toy/report.md": ib}, {"toy/report.md": "# Report\nFlags: F1 (2 wells)\nmean 3\n"}, [TEXT],
                 "inert", "blank")
    add(16, "inert: a non-flag line changed", "DIFF", status_of(r, "text"))

    lnb = _t(line=pa.array([0, 1], pa.int16()), cell_line_id=["CVCL_0023", "CVCL_0031"], cell_name=["A549", "MCF-7"])
    lm = _rmap(line__cell_line_id={"CVCL_0023": "CVCL_R000001", "CVCL_0031": "CVCL_R000000"},
               line__cell_name={"A549": "LN_000001", "MCF-7": "LN_000000"})
    lm["maps"]["line"]["cellosaurus_id"] = dict(lm["maps"]["line"]["cell_line_id"])
    lnv = _t(line=pa.array([0, 1], pa.int16()), cell_line_id=["CVCL_R000001", "CVCL_R000000"], cell_name=["", ""])
    r = run_pair({"toy/lines.parquet": lnb}, {"toy/lines.parquet": lnv}, [LINES], "invariance", "R", lm)
    add(17, "cell_line_id relabelled without Cell_ID_Cellosaur (join broken), cell_name read through it (R)", "DIFF",
        status_of(r, "cell_name"))

    rd = ("# toy (version 1)\n## Parameters\n| parameter | value |\n| Q_CUT | 0.05 |\n"
          "## Flag thresholds in effect\n| Flags: flag id | threshold | value | option |\n| F1 | t | 2 | - |\n")
    r = run_pair({"toy/README.md": rd}, {"toy/README.md": rd.replace("| F1 | t | 2 |", "| F1 | t | 9 |")}, [README],
                 "inert", "extreme")
    add(18, "README differs only in '## Flag thresholds in effect' (inert)", "SAME", status_of(r, "text"))
    r = run_pair({"toy/README.md": rd}, {"toy/README.md": rd.replace("| Q_CUT | 0.05 |", "| Q_CUT | 0.1 |")},
                 [README], "inert", "extreme")
    add(18, "README differs in '## Parameters' (inert)", "DIFF", status_of(r, "text"))

    vt = "# Report\nVehicle: DMSO_TF (drug label prefix DMSO)\nwells 12\n"
    dm = _rmap(drug__drug={"DMSO_TF": "VEH_TF0"})
    r = run_pair({"toy/report.md": vt}, {"toy/report.md": vt.replace("prefix DMSO", "option --vehicle")}, [TEXT],
                 "invariance", "D", dm)
    add(19, "a Vehicle: line changed (D)", "OPTION", status_of(r, "option spans"))
    r = run_pair({"toy/report.md": vt}, {"toy/report.md": vt.replace("prefix DMSO", "option --vehicle")}, [TEXT],
                 "invariance", "P")
    add(19, "a Vehicle: line changed (P)", "DIFF", status_of(r, "text"))

    sb = {"options": {"vehicle": "", "min_cells": 10}}
    r = run_pair({"toy/stamp.json": sb}, {"toy/stamp.json": {"options": {"vehicle": "VEH_TF0", "min_cells": 10}}},
                 [STAMP], "invariance", "D", dm)
    add(20, "option_record of dest vehicle changed (D)", "OPTION", status_of(r, "options.vehicle"))
    r = run_pair({"toy/stamp.json": sb}, {"toy/stamp.json": {"options": {"vehicle": "", "min_cells": 20}}},
                 [STAMP], "invariance", "D", dm)
    add(20, "option_record of dest min_cells changed (D)", "DIFF", status_of(r, "options.min_cells"))
    out.extend(array_controls())
    out.extend(root_controls())
    out.extend(container_controls())
    out.extend(key_source_controls())
    out.extend(xref_flag_controls())
    out.extend(label_order_controls())
    out.extend(compound_label_controls())
    return out


TOPS = FileSpec("toy/tops.parquet", "toy", keys=("dd",), columns=(
    Col("dd", "int32", "key", entity="dd"),
    Col("top", "string", "label", entity="gene", label_field="symbol", key_list="; ")))
GMT = FileSpec("toy/sig.gmt", "toy", kind="gmt", text_rule="labels_mapped")
LINE_EFF = FileSpec("toy/line_eff.parquet", "toy", keys=("col",), columns=(
    Col("col", "int32", "key", entity="gene"), Col("fl", "string", "flag"),
    Col("symbol", "string", "label", entity="gene", label_field="symbol"), Col("v", "float64", "value")))


def label_order_controls():
    """Controls 30-32: (30, request tables--2) a token's several symbols joined by ';' in a labels_mapped text compare
    as a multiset after relabelling; another symbol in the run stays DIFF. (31, tables--4) two tokens of one key tie
    group that swap places in a key_list label list and in a GMT line give SAME (P); the same swap between two
    untied tokens gives DIFF. (32, tables--5) two rows of one tie group whose flag column differs between the runs
    (inert mode): the label column SAME, as the flag column no longer pairs the rows; a changed label stays DIFF."""
    out = []
    rm = _rmap(gene__symbol={"SYNTH0955": "SNS4", "SYNTH0955B": "SKM2", "SYNTH0178": "SNS5"})
    r = CO.compare_text("a\tSYNTH0955;SYNTH0955B\n", "a\tSKM2;SNS4\n", relabel=rm, variant="N",
                        mode="invariance", is_path=False, kind="gmt")
    out.append((30, "several symbols of one token in the other order after relabelling (N)", "SAME",
                status_of(r, "text")))
    r = CO.compare_text("a\tSYNTH0955;SYNTH0955B\n", "a\tSKM2;SNS5\n", relabel=rm, variant="N",
                        mode="invariance", is_path=False, kind="gmt")
    out.append((30, "another symbol in a token's symbol run (N)", "DIFF", status_of(r, "text")))
    tie = _gene_ties([0, 1, 2, 2])
    labels = lambda o: [(0, "A"), (1, "B"), (2, "C"), (3, "D")]     # noqa: E731
    tb = _t(dd=pa.array([0], pa.int32()), top=["A; C; D; B"])
    for name, v, want in (("tied tokens swapped", "A; D; C; B", "SAME"), ("untied tokens swapped", "B; C; D; A",
                                                                         "DIFF")):
        r = run_pair({"toy/tops.parquet": tb}, {"toy/tops.parquet": _t(dd=pa.array([0], pa.int32()), top=[v])},
                     [TOPS], "invariance", "P", tie_rep=tie, gene_labels=labels)
        out.append((31, f"{name} in a key_list label list (P)", want, status_of(r, "top")))
    gb = "s1\td\tA\tC\tD\tB\n"
    for name, v, want in (("tied tokens swapped", "s1\td\tA\tD\tC\tB\n", "SAME"),
                          ("untied tokens swapped", "s1\td\tB\tC\tD\tA\n", "DIFF")):
        r = run_pair({"toy/sig.gmt": gb}, {"toy/sig.gmt": v}, [GMT], "invariance", "P", tie_rep=tie,
                     gene_labels=labels)
        out.append((31, f"{name} in a GMT line (P)", want, status_of(r, "text")))
    tie3 = _gene_ties([0, 1, 1])
    eb = _t(col=pa.array([0, 1, 2], pa.int32()), fl=["", "x", ""], symbol=["A", "B", "C"], v=[1.0, 2.0, 2.0])
    ev = _t(col=pa.array([0, 1, 2], pa.int32()), fl=["", "", "x"], symbol=["A", "B", "C"], v=[1.0, 2.0, 2.0])
    ev2 = _t(col=pa.array([0, 1, 2], pa.int32()), fl=["", "", "x"], symbol=["A", "B", "Z"], v=[1.0, 2.0, 2.0])
    r = run_pair({"toy/line_eff.parquet": eb}, {"toy/line_eff.parquet": ev}, [LINE_EFF], "inert", tie_rep=tie3)
    out.append((32, "flag column differs inside a tie group (inert): label column", "SAME", status_of(r, "symbol")))
    out.append((32, "flag column differs inside a tie group (inert): flag column", "EXCLUDED_FLAG",
                status_of(r, "fl")))
    r = run_pair({"toy/line_eff.parquet": eb}, {"toy/line_eff.parquet": ev2}, [LINE_EFF], "inert", tie_rep=tie3)
    out.append((32, "a label changed inside a tie group (inert)", "DIFF", status_of(r, "symbol")))
    return out


DD_TOPS = FileSpec("toy/dd_tops.parquet", "toy", keys=("dd",), columns=(
    Col("dd", "int32", "key", entity="dd"),
    Col("tops", "string", "label", entity="dd", label_field="*", key_list="; ", multiset=True)))


def compound_label_controls():
    """Controls 33-34: (33, request space--2) a '; '-joined gene symbol list one of whose elements is a token's
    ';'-joined symbols (the key table's symbol as stored): relabelled element by element gives SAME (R), also when
    the variant's own symbols sort the other way; an element with one other symbol gives DIFF. (34, request
    space--3) a '*' label unit declared multiset: the same elements in another order give SAME (P), one element
    changed gives DIFF."""
    out = []
    rm = _rmap(gene__symbol={"A1": "V1", "B1": "V2", "a": "x", "b": "y", "c": "z"})
    tb = _t(dd=pa.array([0], pa.int32()), top=["A1; a;b; B1"])
    for name, v, m, want in (("relabelled", "V1; x;y; V2", rm, "SAME"),
                             ("relabelled, the variant's symbols sorting the other way", "V1; x;y; V2",
                              _rmap(gene__symbol={"A1": "V1", "B1": "V2", "a": "y", "b": "x"}), "SAME"),
                             ("one symbol of the element changed", "V1; x;z; V2", rm, "DIFF")):
        r = run_pair({"toy/tops.parquet": tb}, {"toy/tops.parquet": _t(dd=pa.array([0], pa.int32()), top=[v])},
                     [TOPS], "invariance", "R", m)
        out.append((33, f"an 'a;b' element of a '; ' symbol list, {name} (R)", want, status_of(r, "top")))
    db = _t(dd=pa.array([0], pa.int32()), tops=["p 1 (+3.7); q 5 (+7.9); r 5 (+7.8)"])
    for name, v, want in (("the same elements in another order", "q 5 (+7.9); r 5 (+7.8); p 1 (+3.7)", "SAME"),
                          ("one element changed", "q 5 (+7.9); r 5 (+7.8); s 1 (+3.7)", "DIFF")):
        r = run_pair({"toy/dd_tops.parquet": db}, {"toy/dd_tops.parquet": _t(dd=pa.array([0], pa.int32()),
                                                                             tops=[v])},
                     [DD_TOPS], "invariance", "P")
        out.append((34, f"a '*' multiset label unit, {name} (P)", want, status_of(r, "tops")))
    return out


XFLAG_REC = FileSpec("toy/flags/zz_x_record.parquet", "toy", package="toy", keys=("col",), columns=(
    Col("col", "int32", "key", entity="gene"), Col("n_candidates", "int16", "flag_record")))
XFLAG_MASK = FileSpec("toy/flags/zz_x.npy", "toy", package="toy", kind="npy", axes=("gene",),
                      columns=(Col("mask", "bool", "flag"),))
XFLAG_IDS = FileSpec("toy/genes_ids.parquet", "toy", package="toy", keys=("col",), columns=(
    Col("col", "int32", "key", entity="gene"), Col("flag_ids", "string", "flag"), Col("v", "float64", "value")))


def xref_flag_controls():
    """Control 29 (request reference--5): the files of a flag whose registry source starts with 'xref:' (mask, record
    columns and rows) and the flag-role columns of its package's files give XREF_LABEL on difference in R (and X,
    which compares numeric stages only); the same files of a flag with source 'numeric' (negative control) and the
    xref flag in P stays DIFF; a value column of the same file stays DIFF. (In N and K the xref flag gives RULE since
    request xref--4: control 35.)"""
    out = []
    xs = {"zz_x": ("xref:toy", "toy")}
    ns = {"zz_x": ("numeric", "toy")}
    rb = _t(col=pa.array([0, 1, 2], pa.int32()), n_candidates=pa.array([4, 1, 2], pa.int16()))
    rv = _t(col=pa.array([0, 1, 2], pa.int32()), n_candidates=pa.array([2, 1, 2], pa.int16()))
    rv2 = _t(col=pa.array([0, 1], pa.int32()), n_candidates=pa.array([4, 1], pa.int16()))
    mb, mv = np.array([True, False, True]), np.array([True, True, True])
    ib = _t(col=pa.array([0, 1], pa.int32()), flag_ids=["zz_x", ""], v=[1.0, 2.0])
    iv = _t(col=pa.array([0, 1], pa.int32()), flag_ids=["", ""], v=[1.0, 2.0])
    iv2 = _t(col=pa.array([0, 1], pa.int32()), flag_ids=["zz_x", ""], v=[1.0, 2.5])
    rel_r, rel_m, rel_i = "toy/flags/zz_x_record.parquet", "toy/flags/zz_x.npy", "toy/genes_ids.parquet"
    ents = {"gene": "gene"}
    r = run_pair({rel_r: rb}, {rel_r: rv}, [XFLAG_REC], "invariance", "R", flag_sources=xs)
    out.append((29, "xref flag record field differs (R)", "XREF_LABEL", status_of(r, "n_candidates")))
    r = run_pair({rel_r: rb}, {rel_r: rv}, [XFLAG_REC], "invariance", "R", flag_sources=ns)
    out.append((29, "numeric flag record field differs (R)", "DIFF", status_of(r, "n_candidates")))
    r = run_pair({rel_r: rb}, {rel_r: rv}, [XFLAG_REC], "invariance", "P", flag_sources=xs)
    out.append((29, "xref flag record field differs (P)", "DIFF", status_of(r, "n_candidates")))
    r = run_pair({rel_r: rb}, {rel_r: rv2}, [XFLAG_REC], "invariance", "R", flag_sources=xs)
    out.append((29, "xref flag record rows differ (R)", "XREF_LABEL", status_of(r, "rows")))
    r = run_pair({rel_r: rb}, {rel_r: rv2}, [XFLAG_REC], "invariance", "R", flag_sources=ns)
    out.append((29, "numeric flag record rows differ (R)", "DIFF", status_of(r, "rows")))
    r = run_pair({rel_m: mb}, {rel_m: mv}, [XFLAG_MASK], "invariance", "R", entities=ents, flag_sources=xs)
    out.append((29, "xref flag mask differs (R)", "XREF_LABEL", status_of(r, "values")))
    r = run_pair({rel_m: mb}, {rel_m: mv}, [XFLAG_MASK], "invariance", "R", entities=ents, flag_sources=ns)
    out.append((29, "numeric flag mask differs (R)", "DIFF", status_of(r, "values")))
    r = run_pair({rel_i: ib}, {rel_i: iv}, [XFLAG_IDS], "invariance", "R", flag_sources=xs)
    out.append((29, "flag_ids of a package with an xref flag differ (R)", "XREF_LABEL", status_of(r, "flag_ids")))
    r = run_pair({rel_i: ib}, {rel_i: iv}, [XFLAG_IDS], "invariance", "R", flag_sources=ns)
    out.append((29, "flag_ids of a package without an xref flag differ (R)", "DIFF", status_of(r, "flag_ids")))
    r = run_pair({rel_i: ib}, {rel_i: iv2}, [XFLAG_IDS], "invariance", "R", flag_sources=xs)
    out.append((29, "a value column beside xref flag_ids differs (R)", "DIFF", status_of(r, "v")))
    out.extend(rule_flag_controls())
    out.extend(tied_pair_controls())
    out.extend(plate_option_controls())
    out.extend(vault_text_controls())
    out.extend(lookup_text_controls())
    return out


def lookup_text_controls():
    """Controls 43-44 (request lookups--6, the console texts of the dossier and look-ups; compare_text reads the
    flag registry): (43) an id of a flag whose registry source starts with 'xref:' or 'suite_list:' differing in a
    `Flags` cell, on a `Flags:` list line or as a legend line 'Flags: <id>: ...' is removed from both texts and
    reported XREF_LABEL in R, RULE in N (the text SAME); an id of a numeric-source flag differing stays DIFF (R); the
    same xref id differing in P stays DIFF. (44) in a table with a gene_key_tie_group column the cells of an
    order-role column (component_gene_rank) that follow col inside a tie group are relaxed with col (P: SAME); a value
    cell moved between a tie-group row and an untied row stays DIFF."""
    out = []
    src = CO._flag_sources(None)
    xid = next((f for f, (s, _p) in sorted(src.items()) if s.startswith("xref:")), "")
    nid = next((f for f, (s, _p) in sorted(src.items()) if s == "numeric"), "")
    if not xid or not nid:
        return [(43, "registry flags of sources xref: and numeric", "present", f"xref {xid!r}, numeric {nid!r}")]

    def table(cell1, cell2):
        return (f"## T\nall 2\n| col | z | Flags |\n|---|---|---|\n| 1 | 2.5 | {cell1} |\n| 2 | 1.5 | {cell2} |\n"
                f"\nFlags: {nid}: rule n; thresholds none\n")
    tb = table(f"{xid}; {nid}", "")
    for v, name, var, unit, want in (
            ("R", "xref id in a Flags cell only in the base", table(nid, ""), "xref flag ids", "XREF_LABEL"),
            ("R", "the same: the rest of the text", table(nid, ""), "text", "SAME"),
            ("N", "xref id in a Flags cell only in the base", table(nid, ""), "xref flag ids", "RULE"),
            ("N", "the same: the rest of the text", table(nid, ""), "text", "SAME"),
            ("R", "numeric id in a Flags cell only in the base", table(xid, ""), "text", "DIFF"),
            ("P", "xref id in a Flags cell only in the base", table(nid, ""), "text", "DIFF")):
        r = CO.compare_text(tb, var, variant=v, mode="invariance", is_path=False, kind="txt")
        out.append((43, f"{name} ({v}): {unit}", want, status_of(r, unit)))
    lb = f"row a 1.0\nFlags: {xid}; {nid}\nrow b 2.0\nFlags: {xid}\n\nFlags: {xid}: rule x; thresholds none\n"
    for v, var, want in (("R", f"row a 1.0\nFlags: {nid}\nrow b 2.0\n", "SAME"),
                         ("K", f"row a 1.0\nFlags: {nid}\nrow b 2.0\n", "SAME"),
                         ("R", "row a 1.0\nrow b 2.0\n", "DIFF")):
        r = CO.compare_text(lb, var, variant=v, mode="invariance", is_path=False, kind="md")
        what = "xref id only in the base" + ("" if want == "SAME" else ", numeric id too")
        out.append((43, f"'Flags:' list and legend lines, {what} ({v}): text", want, status_of(r, "text")))
    h = "| col | symbol | gene_key_tie_group | component_gene_rank | z |\n|---|---|---|---|---|\n"
    tb = h + "| 4 | a | 4 | 17 | 0.25 |\n| 5 | b | 4 | 42 | 0.25 |\n| 6 | c | -1 | 90 | 3.75 |\n"
    for name, var, want in (
            ("the order cells of a tie group follow col",
             h + "| 4 | b | 4 | 17 | 0.25 |\n| 5 | a | 4 | 42 | 0.25 |\n| 6 | c | -1 | 90 | 3.75 |\n", "SAME"),
            ("a value cell moved between a tie-group row and an untied row",
             h + "| 4 | b | 4 | 17 | 3.75 |\n| 5 | a | 4 | 42 | 0.25 |\n| 6 | c | -1 | 90 | 0.25 |\n", "DIFF")):
        r = CO.compare_text(tb, var, variant="P", mode="invariance", is_path=False, kind="md")
        out.append((44, f"{name} (P)", want, status_of(r, "text")))
    return out


STAMP_T = FileSpec("stages/*.json", "", kind="json", columns=(
    Col("stage", "string", "text"), Col("options.*", "json", "option_record", option="*"),
    Col("info.*", "json", "statistic"), Col("info.*.*", "json", "statistic")))
RUN_OPTIONS_T = FileSpec("run_options.json", "", kind="json", columns=(
    Col("*", "json", "option_record", option="*"),))


LINE_NOTE = FileSpec("toy/Cell lines/{line}.md", "toy", kind="md", text_rule="labels_mapped")
GENE_NOTE = FileSpec("toy/Genes/{gene}.md", "toy", kind="md", text_rule="labels_mapped")
NOTE_CANVAS = FileSpec("toy/Modules/*.canvas", "toy", kind="canvas", text_rule="labels_mapped")


def vault_text_controls():
    """Controls 38-41 (request vault--1, the Markdown notes of stage vault): (38) a note named by a placeholder is
    paired through every label field of its entity (a line note titled by cell_name), a key suffix ' (line <n>)' and
    a ';' run of symbols in another order; a name no map holds stays MISSING. (39) token ids in a `token_id` table
    column and a 'token_id: <n>' line mapped through the token_id map (P); another id stays DIFF. (40) rows of one
    gene_key tie group (a gene_key_tie_group column, or a tie-group note [[T<col>]] in a note column) compared as a
    multiset with their col cells replaced by the group (P); the same swap between untied rows stays DIFF. (41) a
    canvas node text holding a token's ';' run in another order after relabelling (N) SAME; another symbol DIFF.
    (42, found by the amend-r6 invariance run R) a Markdown table all of whose columns are Xref columns is cut whole,
    so a cross-reference table with rows in one run and none in the other leaves no '||' lines; its count line is
    marked 'Cross-reference: ' by the vault."""
    out = []
    lm = _rmap(line__cell_line_id={"CVCL_A": "CVCL_X"}, line__cell_name={"LineA": "LineX", "LineB": "LineY"})
    note = "# LineA\nline: 0\n"
    vnote = "# LineX\nline: 0\n"
    for name, bn, vn, want in (("cell_name title", "LineA.md", "LineX.md", "SAME"),
                               ("title with a key suffix", "LineA (line 3).md", "LineX (line 3).md", "SAME"),
                               ("a title no map holds", "LineA.md", "LineZ.md", "MISSING")):
        r = run_pair({f"toy/Cell lines/{bn}": note}, {f"toy/Cell lines/{vn}": vnote}, [LINE_NOTE], "invariance", "R",
                     relabel=lm)
        got = status_of(r, "text") if want == "SAME" else ("MISSING" if any(
            u.status.startswith("MISSING") for u in r.units) else "absent")
        out.append((38, f"line note file: {name} (R)", want, got))
    gm = _rmap(gene__symbol={"S9": "V1", "S9B": "V2"})
    r = run_pair({"toy/Genes/S9;S9B.md": "# S9;S9B\n"}, {"toy/Genes/V2;V1.md": "# V2;V1\n"}, [GENE_NOTE],
                 "invariance", "R", relabel=gm)
    out.append((38, "gene note named by a ';' run of symbols in another order (R)", "SAME", status_of(r, "text")))
    tm = _rmap(gene__token_id={"10": "57", "57": "10", "90": "90"})
    tb = "---\ncol: 0\ntoken_id: 10\n---\n| col | token_id | reads_total |\n|---|---|---|\n| 0 | 10 | 5 |\n"
    for name, v, want in (("mapped token ids", "---\ncol: 0\ntoken_id: 57\n---\n| col | token_id | reads_total |\n"
                                               "|---|---|---|\n| 0 | 57 | 5 |\n", "SAME"),
                          ("another token id", "---\ncol: 0\ntoken_id: 90\n---\n| col | token_id | reads_total |\n"
                                               "|---|---|---|\n| 0 | 90 | 5 |\n", "DIFF")):
        r = CO.compare_text(tb, v, relabel=tm, variant="P", mode="invariance", is_path=False, kind="md")
        out.append((39, f"{name} in frontmatter and a token_id column (P)", want, status_of(r, "text")))
    tie = "| col | token_id | gene_key_tie_group |\n|---|---|---|\n| 4 | 7 | 4 |\n| 5 | 28 | 4 |\n| 6 | 9 | -1 |\n"
    for name, v, want in (
            ("tie group rows with their cols swapped", "| col | token_id | gene_key_tie_group |\n|---|---|---|\n"
             "| 4 | 28 | 4 |\n| 5 | 7 | 4 |\n| 6 | 9 | -1 |\n", "SAME"),
            ("an untied row changed", "| col | token_id | gene_key_tie_group |\n|---|---|---|\n"
             "| 4 | 7 | 4 |\n| 5 | 28 | 4 |\n| 6 | 19 | -1 |\n", "DIFF")):
        r = CO.compare_text(tie, v, variant="P", mode="invariance", is_path=False, kind="md")
        out.append((40, f"{name} (gene_key_tie_group column, P)", want, status_of(r, "text")))
    idx = "| col | symbol | token_id | note | reads_total |\n|---|---|---|---|---|\n| 4 | a | 7 | [[T4]] | 9 |\n" \
          "| 5 | b | 8 | [[T4]] | 9 |\n| 6 | c | 9 | [[G6]] | 3 |\n| 7 | d | 11 | [[G7]] | 2 |\n"
    for name, v, want in (
            ("tie-group note rows with their cols swapped", idx.replace("| 4 | a | 7 |", "| 4 | b | 8 |", 1)
             .replace("| 5 | b | 8 |", "| 5 | a | 7 |", 1), "SAME"),
            ("two untied rows swapped", idx.replace("| 6 | c | 9 | [[G6]] | 3 |", "| 6 | d | 11 | [[G6]] | 3 |")
             .replace("| 7 | d | 11 | [[G7]] | 2 |", "| 7 | c | 9 | [[G7]] | 2 |"), "DIFF")):
        r = CO.compare_text(idx, v, variant="P", mode="invariance", is_path=False, kind="md")
        out.append((40, f"{name} (gene index, P)", want, status_of(r, "text")))
    cm = _rmap(gene__symbol={"S9": "V1", "S9B": "V2", "S7": "V3"})
    cb = {"nodes": [{"id": "n0", "type": "text", "text": "col 5 S9;S9B"}], "edges": []}
    for name, txt, want in (("a ';' run of symbols in another order", "col 5 V2;V1", "SAME"),
                            ("another symbol in the run", "col 5 V2;V3", "DIFF")):
        cv = {"nodes": [{"id": "n0", "type": "text", "text": txt}], "edges": []}
        r = run_pair({"toy/Modules/M1.canvas": cb}, {"toy/Modules/M1.canvas": cv}, [NOTE_CANVAS], "invariance", "N",
                     relabel=cm)
        out.append((41, f"canvas node text: {name} (N)", want, status_of(r, "nodes")))
    xb = ("## Lists\nCross-reference: v/m.csv (2 fields)\n| Xref a | Xref b |\n|---|---|\n| 1 | S9 |\n"
          "Cross-reference: all 1\n\n## Next\nall 3\n")
    for name, v, want in (("an xref table with rows in one run only, its count line marked",
                           "## Lists\nCross-reference: v/m.csv (2 fields)\nCross-reference: all 0\n\n## Next\nall 3\n",
                           "SAME"),
                          ("the same with a numeric line changed after it",
                           "## Lists\nCross-reference: v/m.csv (2 fields)\nCross-reference: all 0\n\n## Next\nall 9\n",
                           "DIFF")):
        r = CO.compare_text(xb, v, relabel=cm, variant="R", mode="invariance", is_path=False, kind="md")
        out.append((42, f"{name} (R)", want, status_of(r, "text")))
    return out


def plate_option_controls():
    """Control 37 (request xref--8): with a plate map (K) the plate labels of --exclude-plates in run_options.json,
    a stamp's options and the record a stage returned are compared mapped variant -> base (the variant names the
    base's plate by its variant label: SAME; another plate: DIFF; without a plate map: DIFF); a stamp's row count
    `info.rows.<file>` follows the rows unit of that file (RULE when the rows are RULE, with the file in the rule;
    DIFF when they are DIFF or SAME, or when another key of the unit differs too)."""
    out = []
    pm = _rmap(plate__plate_label={"p1": "p4", "p4": "p1", "p2": "p2"})
    rb = _t(col=pa.array([0, 1, 2], pa.int32()), n_candidates=pa.array([4, 1, 2], pa.int16()))
    rv2 = _t(col=pa.array([0, 1], pa.int32()), n_candidates=pa.array([4, 1], pa.int16()))
    rel_r = "toy/flags/zz_x_record.parquet"
    specs = [XFLAG_REC, STAMP_T, RUN_OPTIONS_T]

    def stamp(opt, rec, rows=3, n=1):
        return {"stage": "toy", "options": {"exclude_plates": opt},
                "info": {"exclude_plates": rec, "rows": {"flags/zz_x_record": rows}, "n": {"x": n}}}

    def files(opt, rec, table=rb, rows=3, n=1):
        return {rel_r: table, "run_options.json": {"exclude_plates": opt}, "stages/toy.json": stamp(opt, rec, rows, n)}
    for v, relabel, val, want in (("K", pm, "p4", "SAME"), ("K", pm, "p2", "DIFF"), ("N", _rmap(), "p4", "DIFF")):
        r = run_pair(files("p1", ["p1"]), files(val, [val]), specs, "invariance", v, relabel=relabel)
        out.append((37, f"run_options.json exclude_plates 'p1' vs '{val}' ({v})", want,
                    status_of(r, "run_options.json:*")))
        out.append((37, f"stamp options.exclude_plates 'p1' vs '{val}' ({v})", want,
                    status_of(r, "stages/toy.json:options.*")))
        out.append((37, f"stamp info.exclude_plates ['p1'] vs ['{val}'] ({v})", want,
                    status_of(r, "stages/toy.json:info.*.*")))
    fs = {"xref": {"zz_x": ("xref:toy", "toy")}, "numeric": {"zz_x": ("numeric", "toy")}}

    def rule_of(rep, unit):
        u = next((u for u in rep.units if f"{u.file}:{u.unit}" == unit), None)
        return u.rule if u is not None else ""
    r = run_pair(files("p1", ["p1"]), files("p1", ["p1"], rv2, rows=2), specs, "invariance", "N",
                 flag_sources=fs["xref"])
    out.append((37, "the counted rows: xref flag record rows differ (N)", "RULE", status_of(r, "rows")))
    out.append((37, "stamp info.rows of that file 3 vs 2 (N)", "RULE", status_of(r, "stages/toy.json:info.*.*")))
    out.append((37, "the stamp unit's rule names the counted file", "rows of " + rel_r,
                rule_of(r, "stages/toy.json:info.*.*").split(":")[0]))
    r = run_pair(files("p1", ["p1"]), files("p1", ["p1"], rv2, rows=2, n=2), specs, "invariance", "N",
                 flag_sources=fs["xref"])
    out.append((37, "stamp info.rows follows RULE rows but info.n.x differs too (N)", "DIFF",
                status_of(r, "stages/toy.json:info.*.*")))
    r = run_pair(files("p1", ["p1"]), files("p1", ["p1"], rv2, rows=2), specs, "invariance", "N",
                 flag_sources=fs["numeric"])
    out.append((37, "stamp info.rows 3 vs 2, the counted rows DIFF (N, numeric flag)", "DIFF",
                status_of(r, "stages/toy.json:info.*.*")))
    r = run_pair(files("p1", ["p1"]), files("p1", ["p1"], rb, rows=2), specs, "invariance", "N",
                 flag_sources=fs["xref"])
    out.append((37, "stamp info.rows 3 vs 2, the counted rows SAME (N)", "DIFF",
                status_of(r, "stages/toy.json:info.*.*")))
    return out


def tied_pair_controls():
    """Control 36 (request xref--6): a pair table (PairRule with sided xref columns) whose keys hold a token of a
    three-token gene tie group {2, 3, 4} (one member with a sided value, as TRIM72 in the zero-read group): the pair
    set picking another member, and a pair inside the group in the other lo/hi order (P), give no DIFF (the sided
    xref units EXCLUDED_LABEL, the statistic SAME); the same change with untied tokens stays DIFF, and so does a
    sided value changed in a row whose keys hold no tied token, beside tied rows."""
    out = []
    tie = _gene_ties([0, 1, 2, 2, 2])
    ident = _gene_ties([0, 1, 2, 3, 4])
    i32 = pa.int32()
    eb = _t(a=pa.array([0, 2, 0], i32), b=pa.array([2, 3, 1], i32), ca=["c0", "chr16", "c0"], cb=["chr16", "", "c1"],
            w=[0.5, 0.25, 0.75])
    ev = _t(a=pa.array([0, 3, 0], i32), b=pa.array([3, 2, 1], i32), ca=["c0", "", "c0"], cb=["", "chr16", "c1"],
            w=[0.5, 0.25, 0.75])
    ev2 = _t(a=pa.array([0, 3, 0], i32), b=pa.array([3, 2, 1], i32), ca=["c0", "", "c0"], cb=["", "chr16", "c9"],
             w=[0.5, 0.25, 0.75])
    rel = "toy/edges.parquet"
    r = run_pair({rel: eb}, {rel: ev}, [EDGES], "invariance", "P", tie_rep=tie)
    for u in ("ca", "cb"):
        out.append((36, f"sided xref column {u}, pairs of a three-token tie group's members (P)", "EXCLUDED_LABEL",
                    status_of(r, u)))
    out.append((36, "statistic beside them (P)", "SAME", status_of(r, "w")))
    out.append((36, "the report (P)", "ok", "ok" if r.ok() else "not ok"))
    r = run_pair({rel: eb}, {rel: ev2}, [EDGES], "invariance", "P", tie_rep=tie)
    out.append((36, "a sided value changed in an untied row beside the tied rows (P)", "DIFF", status_of(r, "cb")))
    eu = _t(a=pa.array([0, 2, 0], i32), b=pa.array([2, 3, 1], i32), ca=["c0", "chr16", "c0"], cb=["", "", "c1"],
            w=[0.5, 0.25, 0.75])
    r = run_pair({rel: eb}, {rel: eu}, [EDGES], "invariance", "P", tie_rep=ident)
    out.append((36, "the same sided value changed with untied tokens (P)", "DIFF", status_of(r, "cb")))
    return out


def rule_flag_controls():
    """Control 35 (request xref--4): in variants N and K the files of a flag whose registry source starts with 'xref:'
    or 'suite_list:' (mask, record columns and rows) and the flag-role columns of its package's files give RULE (the
    rule names the flag id) on difference; the same files of a flag with source 'numeric' (negative control) stay
    DIFF in N; a value column beside the flag_ids stays DIFF; the xref flag in D stays DIFF."""
    out = []
    srcs = {"xref": {"zz_x": ("xref:toy", "toy")}, "suite_list": {"zz_x": ("suite_list:toy", "toy")},
            "numeric": {"zz_x": ("numeric", "toy")}}
    rb = _t(col=pa.array([0, 1, 2], pa.int32()), n_candidates=pa.array([4, 1, 2], pa.int16()))
    rv = _t(col=pa.array([0, 1, 2], pa.int32()), n_candidates=pa.array([2, 1, 2], pa.int16()))
    rv2 = _t(col=pa.array([0, 1], pa.int32()), n_candidates=pa.array([4, 1], pa.int16()))
    mb, mv = np.array([True, False, True]), np.array([True, True, True])
    ib = _t(col=pa.array([0, 1], pa.int32()), flag_ids=["zz_x", ""], v=[1.0, 2.0])
    iv = _t(col=pa.array([0, 1], pa.int32()), flag_ids=["", ""], v=[1.0, 2.0])
    iv2 = _t(col=pa.array([0, 1], pa.int32()), flag_ids=["", ""], v=[1.0, 2.5])
    rel_r, rel_m, rel_i = "toy/flags/zz_x_record.parquet", "toy/flags/zz_x.npy", "toy/genes_ids.parquet"
    ents = {"gene": "gene"}

    def rule_of(rep, unit):
        u = next((u for u in rep.units if u.unit == unit), None)
        return u.rule if u is not None else ""
    for v in ("N", "K"):
        for src in ("xref", "suite_list", "numeric"):
            want = "DIFF" if src == "numeric" else "RULE"
            fs = srcs[src]
            r = run_pair({rel_r: rb}, {rel_r: rv}, [XFLAG_REC], "invariance", v, flag_sources=fs)
            out.append((35, f"{src} flag record field differs ({v})", want, status_of(r, "n_candidates")))
            if want == "RULE":
                out.append((35, f"{src} flag record field ({v}): the rule names the flag id", "zz_x",
                            rule_of(r, "n_candidates")))
            r = run_pair({rel_r: rb}, {rel_r: rv2}, [XFLAG_REC], "invariance", v, flag_sources=fs)
            out.append((35, f"{src} flag record rows differ ({v})", want, status_of(r, "rows")))
            r = run_pair({rel_m: mb}, {rel_m: mv}, [XFLAG_MASK], "invariance", v, entities=ents, flag_sources=fs)
            out.append((35, f"{src} flag mask differs ({v})", want, status_of(r, "values")))
            r = run_pair({rel_i: ib}, {rel_i: iv}, [XFLAG_IDS], "invariance", v, flag_sources=fs)
            out.append((35, f"flag_ids of a package with a {src} flag differ ({v})", want, status_of(r, "flag_ids")))
        r = run_pair({rel_i: ib}, {rel_i: iv2}, [XFLAG_IDS], "invariance", v, flag_sources=srcs["xref"])
        out.append((35, f"a value column beside xref flag_ids differs ({v})", "DIFF", status_of(r, "v")))
    r = run_pair({rel_m: mb}, {rel_m: mv}, [XFLAG_MASK], "invariance", "D", entities=ents, flag_sources=srcs["xref"])
    out.append((35, "xref flag mask differs (D)", "DIFF", status_of(r, "values")))
    return out


def key_source_controls():
    """Control 28 (request contract--3): a toy output (specs given, no key tables) takes its tie_rep from tie_rep= or
    the identity, whether `tahoemap.keys` is importable or not; a real output (merged schema) without key tables
    gives LookupError 'keys of <entity> missing' (or 'contract module missing' without `tahoemap.keys`)."""
    out = []
    tmp = tempfile.mkdtemp(prefix="tm_ctl_")
    try:
        b, v = os.path.join(tmp, "base"), os.path.join(tmp, "var")
        os.makedirs(b)
        os.makedirs(v)
        def rep_of(specs):
            ctx = CO.Ctx(b, v, "invariance", None, "P", specs, None, None, None)
            try:
                return f"returned {ctx.rep('base', 'gene')!r}"
            except LookupError as e:
                return f"LookupError: {e}"
        out.append((28, "toy output without key tables: tie_rep of gene", "returned None", rep_of([GENES])))
        try:
            importlib.import_module("tahoemap.keys")
            want = "LookupError: keys of gene missing"
        except ImportError:
            want = "LookupError: contract module missing: tahoemap.keys"
        out.append((28, "real output without key tables: tie_rep of gene", want, rep_of(None)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out


def tsf_text(sid, arrays, tables, meta=None):
    """A TAHOE_SHARD line (TSF1, docs/explorer-data.md) holding numeric arrays and tables of numeric or "str"
    columns: the encoder of the container controls (tahoemap.tsf_reader decodes it)."""
    import base64
    import struct
    import zlib
    types = {"float32": "f32", "float64": "f64", "int32": "i32", "int16": "i16", "int8": "i8", "uint8": "u8"}
    blobs, off = [], 0
    head = {"id": sid, "kind": "toy", "run": "r0", "arrays": {}, "tables": {}, "meta": meta or {}}

    def put(a):
        nonlocal off
        raw = np.ascontiguousarray(a).astype(np.dtype(a.dtype).newbyteorder("<")).tobytes()
        rec = {"t": types[str(a.dtype)], "off": off, "n": len(raw)}
        pad = (-len(raw)) % 8
        blobs.append(raw + b"\0" * pad)
        off += len(raw) + pad
        return rec
    for k, a in arrays.items():
        head["arrays"][k] = dict(put(np.asarray(a)), shape=list(np.shape(a)))
    for k, cols in tables.items():
        n = len(next(iter(cols.values())))
        cs = []
        for c, v in cols.items():
            if isinstance(v, np.ndarray):
                cs.append(dict(put(v), name=c))
            else:
                cs.append({"name": c, "t": "str", "v": list(v)})
        head["tables"][k] = {"n": n, "cols": cs}
    hb = json.dumps(head).encode("utf-8")
    hb += b" " * ((-len(hb)) % 8)
    body = b"TSF1" + struct.pack("<I", len(hb)) + hb + b"".join(blobs)
    return f'TAHOE_SHARD("{sid}","{base64.b64encode(zlib.compress(body)).decode("ascii")}");\n'


PAGE = FileSpec("toy/page.html", "toy", kind="html", text_rule="exact", inner="toy_page")
PART = FileSpec("toy/part_03.js", "toy", kind="js", text_rule="exact", inner="toy_page")
SHARD = FileSpec("toy/0000.js", "toy", kind="tsf", inner="toy_shard")
PAGE_INNER = [FileSpec("genes.parquet", "toy", kind="parquet", keys=("col",), columns=(
    Col("col", "int64", "key", entity="gene"), Col("x", "float64", "value"))),
    FileSpec("stamp.json", "toy", kind="json", columns=(Col("made", "string", "run_fact"),
                                                        Col("n", "int64", "statistic")))]
SHARD_INNER = [FileSpec("lfc.npy", "toy", kind="npy", axes=("dd",), columns=(Col("values", "float32", "value"),)),
               FileSpec("rows.parquet", "toy", kind="parquet", keys=("dd",), columns=(
                   Col("dd", "int32", "key", entity="dd"), Col("drug", "string", "label", entity="drug",
                                                              label_field="drug"))),
               FileSpec("meta.json", "toy", kind="json", columns=(Col("n", "int64", "statistic"),)),
               FileSpec("header.json", "toy", kind="json", columns=(
                   Col("id", "string", "text"), Col("kind", "string", "text"), Col("run", "string", "run_fact")))]
INNER = {"toy_page": PAGE_INNER, "toy_shard": SHARD_INNER}


def container_controls():
    """Controls of the containers (review H8): an html page with its tm-data block, a js part, a tsf shard."""
    out = []

    def add(n, text, want, got):
        out.append((n, text, want, got))

    def page(data, title="Gene map"):
        return (f'<html><head><title>{title}</title></head><body><div id="m"></div>\n'
                f'<script id="tm-data" type="application/json">{json.dumps(data)}</script></body></html>\n')
    d = {"genes": {"col": [0, 1, 2], "x": [0.5, 1.5, 2.5]}, "stamp": {"made": "2026-12-07 01:00", "n": 3}}
    dv = {"genes": {"col": [2, 0, 1], "x": [2.5, 0.5, 1.5]}, "stamp": {"made": "2026-12-08 09:30", "n": 3}}
    r = run_pair({"toy/page.html": page(d)}, {"toy/page.html": page(dv)}, [PAGE], "invariance", "P",
                 inner_specs=INNER)
    add(25, "html: tm-data rows permuted, a run_fact changed (P)", "SAME True",
        f"{status_of(r, 'toy/page.html#genes.parquet:x')} {r.ok()}")
    d2 = {"genes": {"col": [0, 1, 2], "x": [0.5, 1.5, 2.6]}, "stamp": d["stamp"]}
    r = run_pair({"toy/page.html": page(d)}, {"toy/page.html": page(d2)}, [PAGE], "invariance", "P",
                 inner_specs=INNER)
    add(25, "html: a value of the tm-data block changed (P)", "DIFF", status_of(r, "toy/page.html#genes.parquet:x"))
    r = run_pair({"toy/page.html": page(d)}, {"toy/page.html": page(d, "Gene map 2")}, [PAGE], "invariance", "P",
                 inner_specs=INNER)
    add(25, "html: the page shell changed (P)", "DIFF", status_of(r, "toy/page.html:text"))
    js = "TAHOE_MAP_PART(3, " + json.dumps(d) + ");\n"
    r = run_pair({"toy/part_03.js": js}, {"toy/part_03.js": "TAHOE_MAP_PART(3, " + json.dumps(dv) + ");\n"}, [PART],
                 "invariance", "P", inner_specs=INNER)
    add(26, "js part: the call's JSON rows permuted (P)", "SAME True",
        f"{status_of(r, 'toy/part_03.js#genes.parquet:x')} {r.ok()}")
    r = run_pair({"toy/part_03.js": js}, {"toy/part_03.js": "TAHOE_MAP_PART(3, " + json.dumps(d2) + ");\n"}, [PART],
                 "invariance", "P", inner_specs=INNER)
    add(26, "js part: a value changed (P)", "DIFF", status_of(r, "toy/part_03.js#genes.parquet:x"))
    lfc = np.array([0.25, -1.5, 3.0], dtype=np.float32)
    rows = {"dd": np.array([0, 1, 2], dtype=np.int32), "drug": ["Aspirin", "Bortezomib", "DMSO_TF"]}
    sb = tsf_text("d0", {"lfc": lfc}, {"rows": rows}, {"n": 3})
    sv = tsf_text("d0", {"lfc": lfc}, {"rows": {"dd": rows["dd"], "drug": ["D_000", "D_001", "DMSO_TF"]}}, {"n": 3})
    rm = _rmap(drug__drug={"Aspirin": "D_000", "Bortezomib": "D_001"})
    r = run_pair({"toy/0000.js": sb}, {"toy/0000.js": sv}, [SHARD], "invariance", "R", rm, inner_specs=INNER)
    add(27, "tsf: drug labels relabelled (R)", "SAME True", f"{status_of(r, 'toy/0000.js#rows.parquet:drug')} {r.ok()}")
    lfc2 = lfc.copy()
    lfc2[1] = -1.25
    r = run_pair({"toy/0000.js": sb}, {"toy/0000.js": tsf_text("d0", {"lfc": lfc2}, {"rows": rows}, {"n": 3})},
                 [SHARD], "invariance", "P", inner_specs=INNER)
    add(27, "tsf: an array value changed (P)", "DIFF", status_of(r, "toy/0000.js#lfc.npy:values"))
    r = run_pair({"toy/0000.js": sb}, {"toy/0000.js": sb}, [SHARD], "invariance", "P")
    add(27, "tsf: inner spec set not declared; ok()", "NOT_COMPARED False", f"{status_of(r, '*')} {r.ok()}")
    return out


def root_controls():
    """Controls of the stage-less files (review H6): stamps of the compared stages and the other files of the
    contract part are compared with the stage, by their roles."""
    out = []

    def add(n, text, want, got):
        out.append((n, text, want, got))
    x = np.array([1.0, 2.0])
    xs = FileSpec("toy/x.npy", "toy", kind="npy", axes=("i",), columns=(Col("values", "float64", "value"),))
    st = {"options": {"min_cells": 10}, "flags_mode": {"flags": "normal"}, "n": 3}
    base = {"toy/x.npy": x, "stages/toy.json": st, "run_options.json": {"min_cells": 10}}
    specs = [xs, ROOT_STAMP, ROOT_OPTIONS]
    r = run_pair(base, dict(base, **{"stages/toy.json": dict(st, n=4)}), specs, "invariance", "P", stages=["toy"])
    add(23, "a value of the compared stage's stamp changed (P, stages given)", "DIFF", status_of(r, "n"))
    r = run_pair(base, dict(base, **{"stages/toy.json": dict(st, flags_mode={"flags": "blank"})}), specs, "inert",
                 "blank", stages=["toy"])
    add(23, "flags_mode.flags of the stamp changed (inert)", "EXCLUDED_FLAG changed 1",
        f"{status_of(r, 'flags_mode.flags')} changed {r.flag_units_changed}")
    r = run_pair(base, dict(base, **{"run_options.json": {"min_cells": 20}}), specs, "inert", "min_cells",
                 stages=["toy"])
    add(23, "run_options.json min_cells changed (inert min_cells)", "OPTION", status_of(r, "run_options.json:*"))
    r = run_pair(dict(base, **{"stages/other.json": st}), dict(base, **{"stages/other.json": dict(st, n=9)}), specs,
                 "same", stages=["toy"])
    add(23, "the stamp of a stage not compared differs", "SAME", "SAME" if r.ok() and status_of(
        r, "stages/other.json:n") == "absent" else status_of(r, "stages/other.json:n"))
    r = run_pair(base, dict(base, **{"stray_top.txt": "x"}), specs, "same", stages=["toy"])
    add(23, "an undeclared file at the top of OUT", "EXTRA", status_of(r, "stray_top.txt:*"))
    num = FileSpec("tables/t.npy", "tables", kind="npy", axes=("i",), columns=(Col("values", "float64", "value"),))
    later = FileSpec("xref/t.npy", "xref", kind="npy", axes=("i",), columns=(Col("values", "float64", "value"),))
    r = run_pair({"tables/t.npy": x, "xref/t.npy": x}, {"tables/t.npy": x, "xref/t.npy": x * 2}, [num, later],
                 "invariance", "X", stages=["tables", "xref"])
    add(24, "variant X with the stage list given: a later stage differs (review H7)", "SAME xref",
        f"{'SAME' if r.ok() and status_of(r, 'xref/t.npy:values') == 'absent' else 'compared'} "
        f"{','.join(r.schema_only)}")
    return out


def array_controls():
    """Controls of the array path (review H3, H5): tie groups of an axis other than 0, key-holding arrays."""
    out = []

    def add(n, text, want, got):
        out.append((n, text, want, got))
    rng = np.random.default_rng([0, 2101])
    rb = rng.standard_normal((300, 6)).astype(np.float32)
    rb[:, 4] = rb[:, 5] + 1.0                           # genes 4 and 5: one tie group, different slices
    rv = rb.copy()
    rv[:, [4, 5]] = rb[:, [5, 4]]
    ties = _gene_ties([0, 1, 2, 3, 4, 4])
    r = run_pair({"toy/R.npy": rb}, {"toy/R.npy": rv}, [TENSOR], "invariance", "P", entities=ARRAY_ENTITIES,
                 tie_rep=ties)
    add(21, "array: the slices of two tied genes (axis 1) swapped (P)", "SAME", status_of(r, "values"))
    rv2 = rv.copy()
    rv2[7, 4] += 1.0
    r = run_pair({"toy/R.npy": rb}, {"toy/R.npy": rv2}, [TENSOR], "invariance", "P", entities=ARRAY_ENTITIES,
                 tie_rep=ties)
    add(21, "array: one value inside a tied slice changed (P)", "DIFF", status_of(r, "values"))
    rv3 = rb.copy()
    rv3[:, [1, 2]] = rb[:, [2, 1]]
    r = run_pair({"toy/R.npy": rb}, {"toy/R.npy": rv3}, [TENSOR], "invariance", "P", entities=ARRAY_ENTITIES,
                 tie_rep=ties)
    add(21, "array: the slices of two untied genes swapped (P)", "DIFF", status_of(r, "values"))
    nb = np.array([[1, 2], [0, 3], [4, 0], [5, 1], [2, 1], [3, 0]], dtype=np.int32)
    nv = nb.copy()
    nv[0] = [2, 1]
    nv[4] = [1, 2]
    gt = _gene_ties([0, 1, 1, 3, 4, 5])
    r = run_pair({"toy/nbr.npy": nb}, {"toy/nbr.npy": nv}, [NBR], "invariance", "P", entities=ARRAY_ENTITIES,
                 tie_rep=gt)
    add(22, "key_ref array: tied members (genes 1, 2) exchanged (P)", "SAME", status_of(r, "values"))
    nv2 = nb.copy()
    nv2[0] = [1, 3]
    r = run_pair({"toy/nbr.npy": nb}, {"toy/nbr.npy": nv2}, [NBR], "invariance", "P", entities=ARRAY_ENTITIES,
                 tie_rep=gt)
    add(22, "key_ref array: a member replaced by an untied index (P)", "DIFF", status_of(r, "values"))
    nv3 = nb.copy()
    nv3[1] = [3, 0]
    r = run_pair({"toy/nbr.npy": nb}, {"toy/nbr.npy": nv3}, [NBR], "invariance", "P", entities=ARRAY_ENTITIES,
                 tie_rep=gt)
    add(22, "key_ref array (ordered): one row's members permuted (P)", "DIFF", status_of(r, "values"))
    r = run_pair({"toy/members.npy": nb}, {"toy/members.npy": nv3}, [MEMBERS], "invariance", "P",
                 entities=ARRAY_ENTITIES, tie_rep=gt)
    add(22, "key_ref array (multiset): one row's members permuted (P)", "SAME", status_of(r, "values"))
    return out


def compare_controls(ctx):
    """The controls of 80-harness-docs 2.7: each planted change gives its required status."""
    res = controls()
    wrong = [f"{n} {text}: required {want}, got {got}" for n, text, want, got in res if want != got]
    nums = sorted({n for n, *_r in res})
    return not wrong, (f"{len(res)} controls (numbers {nums[0]}-{nums[-1]}), {len(wrong)} wrong" +
                       (f": {wrong}" if wrong else ""))


# ------------------------------------------------------------------------------------------------ p99 scale
def p99_exact(ctx):
    """scale_blocks (block passes over 16-bit histograms) and scale_of equal np.percentile(|x| finite, 99,
    method='inverted_cdf') on 10 random arrays of each of float64, float32, float16 with NaN, inf and zeros, and on
    arrays whose rank-k bin holds more than CHUNK values (equal values; values of one narrow range)."""
    rng = np.random.default_rng([0, 1199])
    bad, n = [], 0
    for dt in (np.float64, np.float32, np.float16):
        for i in range(10):
            size = int(rng.integers(1, 5000))
            x = (rng.standard_normal(size) * 10.0 ** float(rng.integers(-3, 4))).astype(dt)
            k = int(rng.integers(0, max(1, size // 10)))
            if k:
                idx = rng.choice(size, size=k, replace=False)
                x[idx[: k // 3]] = np.nan
                x[idx[k // 3: 2 * k // 3]] = np.inf
                x[idx[2 * k // 3:]] = 0
            a = np.abs(x[np.isfinite(x)]).astype(np.float64)
            want = float(np.percentile(a, 99, method="inverted_cdf")) if a.size and np.any(a) else 1.0
            want = want if want > 0 else 1.0
            got1, got2 = CO.scale_of(x), CO.scale_blocks(x)
            n += 1
            if not (got1 == want and got2 == want):
                bad.append((np.dtype(dt).name, i, size, want, got1, got2))
    # large bins (more than CO.CHUNK values in the bin of rank k): the further 16-bit passes of scale_source
    big = 3 * CO.CHUNK // 2
    for dt in (np.float64, np.float32):
        u = rng.uniform(0, 1, big).astype(dt)
        cases = (("1.5 CHUNK equal values", np.concatenate([u, np.full(big, 2.5, dt)])),
                 ("3 CHUNK values in [1, 1.0001)", (1 + rng.uniform(0, 1e-4, 2 * big)).astype(dt)))
        for what, x in cases:
            want = float(np.percentile(np.abs(x).astype(np.float64), 99, method="inverted_cdf"))
            got = CO.scale_blocks(x)
            n += 1
            if got != want:
                bad.append((np.dtype(dt).name, what, want, got))
    return not bad, f"{n} arrays, {len(bad)} unequal" + (f": {bad[:3]}" if bad else "")


# ------------------------------------------------------------------------------------------------ relabel
TOY_ARGS = ["--plates", "3", "--lines", "12", "--cells", "5", "--genes", "1000"]


def _toy_data(ctx, name="toy_data", extra=(), gen=None):
    """A small generator run under the work folder (cached by its argument list)."""
    d = os.path.join(ctx.workdir, "harness", name)
    key = json.dumps([TOY_ARGS, list(extra), gen or "", os.path.getmtime(gen or os.path.join(HERE,
                                                                                         "make_synthetic_tahoe.py"))])
    stamp = os.path.join(d, "toy.key")
    if os.path.exists(stamp) and open(stamp, encoding="utf-8").read() == key:
        return d
    if os.path.lexists(d):
        H.remove_tree(d)
    os.makedirs(os.path.dirname(d), exist_ok=True)
    argv = [sys.executable, gen or os.path.join(HERE, "make_synthetic_tahoe.py"), d, "--seed", "0", *TOY_ARGS,
            *extra]
    r = subprocess.run(argv, capture_output=True, text=True, cwd=REPO, timeout=900)
    if r.returncode != 0:
        raise RuntimeError(f"generator exit {r.returncode}: {(r.stdout + r.stderr)[-600:]}")
    with open(stamp, "w", encoding="utf-8") as fh:
        fh.write(key)
    return d


def _files(root):
    out = {}
    for dp, _dn, fs in os.walk(root):
        for f in fs:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, root).replace(os.sep, "/")] = p
    return out


def relabel_maps(ctx):
    """Every variant on a toy data set (generator --plates 3 --lines 10 --cells 5 --genes 200; 3 is the generator's
    smallest plate count): maps one-to-one; maps.line.cellosaurus_id == maps.line.cell_line_id; no R/N label starts
    with DMSO; N labels absent from the reference cache strings; P keeps G and every cell's entry 0; S file and
    row-group counts (5,003 rows, groups of 701); X cache files hold headers only."""
    import relabel_synthetic as RS
    src = _toy_data(ctx)
    base = os.path.join(ctx.workdir, "harness")
    fixtures = os.path.join(HERE, "fixtures", "reference_cache")
    cache_strings = RS._cache_strings(fixtures)
    probs, done = [], []
    for v in ("R", "N", "K", "P", "D", "S", "X"):
        dst = os.path.join(base, f"toy_{v}")
        cdst = os.path.join(base, f"toy_{v}_cache")
        for p in (dst, cdst):
            if os.path.lexists(p):
                H.remove_tree(p)
        rec = RS.make_variant(src, dst, v, seed=0, cache=(fixtures, cdst) if v in ("N", "K", "X") else None)
        maps = rec["maps"]
        for ent, fields in maps.items():
            for f, m in fields.items():
                if len(set(m.values())) != len(m):
                    probs.append(f"{v}: {ent}.{f} not one-to-one")
        if maps["line"]["cellosaurus_id"] != maps["line"]["cell_line_id"]:
            probs.append(f"{v}: cellosaurus_id map differs from cell_line_id map")
        if v in ("R", "N"):
            dm = [x for f in maps.values() for m in f.values() for x in m.values() if str(x).upper().startswith("DMSO")]
            if dm:
                probs.append(f"{v}: new labels starting with DMSO {dm[:3]}")
        if v == "N":
            hit = [x for f in maps.values() for m in f.values() for x in m.values()
                   if str(x).upper() in cache_strings]
            if hit:
                probs.append(f"N: {len(hit)} new labels in the reference cache, e.g. {hit[:3]}")
        if v == "K":
            fixed = [k for f in maps.values() for m in f.values() for k, x in m.items() if k == x and k != RS.VEHICLE]
            if fixed:
                probs.append(f"K: {len(fixed)} labels map to themselves")
        if v == "P":
            gb = pq.read_table(os.path.join(src, "metadata", "gene_metadata.parquet")).num_rows
            gv = pq.read_table(os.path.join(dst, "metadata", "gene_metadata.parquet")).num_rows
            e0b, e0v = _entry0(src), _entry0(dst)
            if gb != gv or e0b != e0v:
                probs.append(f"P: G {gb} -> {gv}; entry 0 counts equal {e0b == e0v}")
        if v == "S":
            n_rows = sum(pq.ParquetFile(p).metadata.num_rows for p in glob.glob(os.path.join(src, "data", "*.parquet")))
            files = sorted(glob.glob(os.path.join(dst, "data", "*.parquet")))
            want_files = math.ceil(n_rows / RS.ROWS_S)
            groups = [pq.ParquetFile(p).metadata.num_row_groups for p in files]
            rows = [pq.ParquetFile(p).metadata.num_rows for p in files]
            want_groups = [math.ceil(r / RS.GROUP_S) for r in rows]
            if len(files) != want_files or groups != want_groups or sum(rows) != n_rows:
                probs.append(f"S: {len(files)} files (want {want_files}), groups {groups[:3]} (want "
                             f"{want_groups[:3]}), rows {sum(rows)} of {n_rows}")
        if v == "X":
            big = []
            for rel, p in _files(cdst).items():
                if rel.endswith(".gz"):
                    import gzip
                    with gzip.open(p, "rt", encoding="utf-8") as fh:
                        body = [ln for ln in fh if not ln.startswith("#")]
                    if body:
                        big.append(f"{rel}: {len(body)} records")
                elif rel.endswith(".json"):
                    with open(p, encoding="utf-8") as fh:
                        obj = json.load(fh)
                    full = [k for k, x in (obj.items() if isinstance(obj, dict) else []) if k != "requests"
                            and isinstance(x, (list, dict)) and len(x)]
                    if full:
                        big.append(f"{rel}: non-empty {full[:3]}")
                elif rel.endswith((".tsv", ".txt")):
                    with open(p, encoding="utf-8") as fh:
                        n_ln = sum(1 for ln in fh if ln.strip())
                    if n_ln > 1:
                        big.append(f"{rel}: {n_ln} lines")
            if big:
                probs.append(f"X: cache files with records {big[:3]}")
        done.append(v)
    for v in done:
        for p in (os.path.join(base, f"toy_{v}"), os.path.join(base, f"toy_{v}_cache")):
            if os.path.lexists(p):
                H.remove_tree(p)
    return not probs, f"{len(done)} variants on the toy data; {len(probs)} problems" + (f": {probs}" if probs else "")


def _entry0(d):
    """Multiset of (genes[0], expressions[0]) over every cell of a data folder."""
    from collections import Counter
    c = Counter()
    for p in sorted(glob.glob(os.path.join(d, "data", "*.parquet"))):
        t = pq.read_table(p, columns=["genes", "expressions"])
        g = t.column("genes").combine_chunks()
        e = t.column("expressions").combine_chunks()
        off_g, off_e = g.offsets.to_numpy(), e.offsets.to_numpy()
        vg, ve = g.values.to_numpy(), e.values.to_numpy()
        lens = np.diff(off_g)
        has = lens > 0
        c.update(zip(vg[off_g[:-1][has]].tolist(), ve[off_e[:-1][has]].tolist()))
    return c


# ------------------------------------------------------------------------------------------------ statuses
def status_mapping(ctx):
    """The table of 80-harness-docs 1.1 on every listed return form."""
    warn_ok = "toy::a block listed in NON_REQUIRED_WARN"      # the list may be empty (validate-genotype--2)
    H.NON_REQUIRED_WARN[warn_ok] = "toy entry of status_mapping"
    cases = [("b", True, "PASS"), ("b", (True, "d"), "PASS"), ("b", (True, "d", 3), "PASS"), ("b", False, "FAIL"),
             ("b", (False, "d"), "FAIL"), ("b", None, "FAIL"), ("b", ("skip", "no tool"), "SKIP"),
             ("b", ("skip", ""), "FAIL"), ("b", H.Skip("no tool"), "SKIP"), ("b", H.Skip(""), "FAIL"),
             ("b", "warn", "FAIL"), ("b", ("warn", "d"), "FAIL"), (warn_ok, ("warn", "d"), "WARN"),
             (warn_ok, "warn", "WARN"), ("b", ValueError("x"), "FAIL"), ("b", 3.5, "FAIL"), ("b", "text", "FAIL"),
             ("b", (np.bool_(True), "d"), "PASS"), ("b", (np.bool_(False), "d"), "FAIL")]
    bad = []
    try:
        for block, value, want in cases:
            got = H.to_status(block, value)[0]
            if got != want:
                bad.append((block[:20], repr(value)[:30], want, got))
    finally:
        H.NON_REQUIRED_WARN.pop(warn_ok, None)
    r = H.run_block("x::p", lambda: True, platform="windows" if H.this_platform() == "posix" else "posix")
    plat_ok = r.status == "SKIP" and r.required == "none" and r.detail.startswith("platform:")
    r2 = H.run_block("x::e", lambda: 1 / 0)
    exc_ok = r2.status == "FAIL" and "ZeroDivisionError" in r2.detail

    def exits():
        sys.exit("export --include: RUN_REPORT.md does not exist")
    r3 = H.run_block("x::x", exits)                     # request contract--2: one block's FAIL, not the run's end
    exit_ok = r3.status == "FAIL" and "SystemExit: export --include: RUN_REPORT.md does not exist" in r3.detail
    return not bad and plat_ok and exc_ok and exit_ok, (
        f"{len(cases)} return forms, {len(bad)} wrong {bad}; other platform SKIP required none: {plat_ok}; exception "
        f"FAIL with traceback: {exc_ok}; SystemExit FAIL with its message: {exit_ok}")


# ------------------------------------------------------------------------------------------------ retire
def retire_entries(ctx):
    """Parsing, prefix matching (unique, >= 20 characters after ::), the until rule and the five statuses of 8.5 on
    toy entries; then the real tests/retire/*.txt files parse and match."""
    import run_tests as RT
    tmp = tempfile.mkdtemp(prefix="tm_retire_", dir=ctx.workdir)
    try:
        blocks = [{"block_id": "checks::alpha beta gamma delta epsilon one", "aliases": "s: alpha one"},
                  {"block_id": "checks::alpha beta gamma delta epsilon two", "aliases": ""},
                  {"block_id": "checks::short", "aliases": ""},
                  {"block_id": "test_x::unique long block name here", "aliases": ""}]
        lines = ["# comment", "",
                 "checks::short\ttest_y::ok_check\t-\treason",                              # exact id
                 "checks::alpha beta gamma delta epsilon\t-\t-\tD3",                         # prefix of two: FAIL
                 "test_x::unique long block name\t-\t-\tdeleted feature",                   # 22: match
                 "test_x::uniq\t-\t-\tD3",                                                  # < 20: no match
                 "bad line without tabs",                                                   # malformed
                 "checks::alpha beta gamma delta epsilon two\ttest_none::x\tcore\tlater"]   # until core
        with open(os.path.join(tmp, "toy.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        entries, problems = RT.read_retire(tmp)
        problems += RT.match_entries(entries, blocks)
        got = {e.block: e.match for e in entries}
        parse_ok = len(entries) == 5 and sum("malformed" in p for p in problems) == 1
        match_ok = (got.get("checks::short") == "checks::short"
                    and got.get("test_x::unique long block name") == "test_x::unique long block name here"
                    and got.get("checks::alpha beta gamma delta epsilon") is None
                    and got.get("test_x::uniq") is None
                    and sum("checks::alpha beta gamma delta epsilon" in p for p in problems) >= 1
                    and sum("test_x::uniq" in p for p in problems) >= 1)
        H.add_work_root(tmp)
        # statuses (retired_status): replacement '-' with D3 -> RETIRED; '-' without -> FAIL; PASSed -> RETIRED;
        # ran and not PASS -> FAIL; file missing -> RETIRED_PENDING
        E = RT.RetireEntry
        by_id = {"test_y::ok_check": H.Result("test_y", "test_y::ok_check", "PASS", "", 0, "land", "core"),
                 "test_y::bad_check": H.Result("test_y", "test_y::bad_check", "FAIL", "", 0, "land", "core")}
        tests = {"test_y"}
        st = [RT.retired_status(E("f", 1, "b", "-", "-", "D3: removed"), by_id, tests)[0],
              RT.retired_status(E("f", 1, "b", "-", "-", "no reason given"), by_id, tests)[0],
              RT.retired_status(E("f", 1, "b", "test_y::ok_check", "-", "r"), by_id, tests)[0],
              RT.retired_status(E("f", 1, "b", "test_y::bad_check", "-", "r"), by_id, tests)[0],
              RT.retired_status(E("f", 1, "b", "test_new::check", "-", "r"), by_id, tests)[0],
              RT.retired_status(E("f", 1, "b", "test_y::not_run", "-", "r"), by_id, tests)[0]]
        status_ok = st == ["RETIRED", "FAIL", "RETIRED", "FAIL", "RETIRED_PENDING", "FAIL"]
        # the until rule: an entry whose package landed is ignored by the runner
        runner = RT.Runner(False, landed=("core",))
        until_core = [e for e in runner.entries if e.until == "core"]
        until_ok = not any(runner.retired.get(e.match) is e for e in until_core)
        real_e, real_p = RT.read_retire()
        real_p += RT.match_entries(real_e, RT.read_blocks_tsv())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ok = parse_ok and match_ok and status_ok and until_ok and not real_p
    return ok, (f"toy: {len(entries)} entries parsed, {len(problems)} problems (parse {parse_ok}, matching "
                f"{match_ok}); statuses {st} ({status_ok}); until rule {until_ok}; tests/retire: {len(real_e)} "
                f"entries, {len(real_p)} problems {real_p[:3]}")


def blocks_inventory(ctx):
    """tests/retire/blocks.tsv equals the block inventory found in the legacy files (run_tests --list-blocks)."""
    import run_tests as RT
    have = RT.read_blocks_tsv()
    want = RT.legacy_blocks(True)
    hk = [(r["block_id"], r["owner"], r["aliases"], r["platform"]) for r in have]
    wk = [(r["block_id"], r["owner"], r["aliases"], r["platform"]) for r in want]
    miss = sorted({x[0] for x in wk} - {x[0] for x in hk})
    extra = sorted({x[0] for x in hk} - {x[0] for x in wk})
    return hk == wk, (f"{len(hk)} rows in blocks.tsv, {len(wk)} found; missing {miss[:5]}, extra {extra[:5]}; "
                      f"same order and fields: {hk == wk}")


def warn_list(ctx):
    """Every NON_REQUIRED_WARN entry names a block id of tests/retire/blocks.tsv or of a discovered test."""
    import run_tests as RT
    ids = {r["block_id"] for r in RT.read_blocks_tsv()}
    stems = {os.path.basename(p)[:-3] for p, _t, _pr in RT.discover()}
    bad = [b for b in H.NON_REQUIRED_WARN if b not in ids and b.split("::", 1)[0] not in stems]
    return not bad, f"{len(H.NON_REQUIRED_WARN)} entries; {len(bad)} name no block: {bad}"


# ------------------------------------------------------------------------------------------------ generator
def generator_sha1():
    """sha1 of the generator and its metadata snapshot (CRLF read as LF), the definition of the truth key
    `generator_sha1` (computed here from the files, independently of the generator's own function)."""
    import hashlib
    h = hashlib.sha1()
    for f in ("make_synthetic_tahoe.py", "tahoe_meta_snapshot.py"):
        with open(os.path.join(HERE, f), "rb") as fh:
            h.update(fh.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()


# truth keys whose value the spec changes: checked against their new definition instead of the e1e107c value
SPEC_CHANGED_KEYS = {"generator": "80 4.3 names its new section `generator`; its `file` must equal the e1e107c value",
                     "generator_sha1": "sha1 of the edited generator and snapshot (80 4.1, 4.2); must equal the sha1 "
                                       "of the current files",
                     "direction": "request comparisons--4: numbers and identities only; must equal the e1e107c "
                                  "section with every `expected` text removed"}


def _without_expected(x):
    """x with every dict key 'expected' removed, at any depth (the truth's direction section, comparisons--4)."""
    if isinstance(x, dict):
        return {k: _without_expected(v) for k, v in x.items() if k != "expected"}
    if isinstance(x, list):
        return [_without_expected(v) for v in x]
    return x


def _no_plugin_defaults(truth):
    """True when a data folder's ground truth says it was made at the defaults with no plug-in: generator.plants empty
    and no option given but --seed 0 and --plants none (request core--5)."""
    gen = truth.get("generator") if isinstance(truth.get("generator"), dict) else {}
    if gen.get("plants") != [] or gen.get("seed") != 0:
        return False
    argv = [str(a) for a in (gen.get("argv") or [])]
    rest, i = [], 0
    while i < len(argv):
        a = argv[i]
        if a in ("--seed", "--plants") and i + 1 < len(argv):
            if (a, argv[i + 1]) not in (("--seed", "0"), ("--plants", "none")):
                return False
            i += 2
            continue
        if a.startswith(("--seed=", "--plants=")):
            if a not in ("--seed=0", "--plants=none"):
                return False
        else:
            rest.append(a)
        i += 1
    return not rest


def generator_unchanged(ctx):
    """At defaults (seed 0, no plug-in, no new option) every file under data/ and metadata/ is byte-identical to the
    e1e107c generator's, and every e1e107c key of ground_truth.json keeps its value, except the keys the spec
    redefines (SPEC_CHANGED_KEYS): `generator` must be the new section with `file` equal to the e1e107c string,
    `generator_sha1` must equal the sha1 of the current generator and snapshot files, and `direction` must equal the
    e1e107c section without its `expected` texts (request comparisons--4)."""
    tree = H.e1e107c_tree(os.path.join(ctx.workdir, "e1e107c"), ("tests",))
    if tree is None:
        return "skip", "commit e1e107c not in this clone (git fetch origin e1e107c)"
    old = os.path.join(ctx.workdir, "harness", "e1e107c_gen_seed0")
    stamp = os.path.join(old, "e1e.key")
    if not (os.path.exists(stamp) and open(stamp, encoding="utf-8").read() == tree):
        if os.path.lexists(old):
            H.remove_tree(old)
        os.makedirs(os.path.dirname(old), exist_ok=True)
        r = subprocess.run([sys.executable, os.path.join(tree, "tests", "make_synthetic_tahoe.py"), old, "--seed", "0"],
                           cwd=tree, capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            return False, f"e1e107c generator exit {r.returncode}: {(r.stdout + r.stderr)[-400:]}"
        with open(stamp, "w", encoding="utf-8") as fh:
            fh.write(tree)
    sha_now = generator_sha1()
    new = ctx.data
    if new and os.path.exists(os.path.join(new, "ground_truth.json")):
        with open(os.path.join(new, "ground_truth.json"), encoding="utf-8") as fh:
            t_ = json.load(fh) or {}
        if t_.get("generator_sha1") != sha_now or not _no_plugin_defaults(t_):
            new = ""            # made by an older generator, or with plug-ins / options: make a fresh one (core--5)
    else:
        new = ""
    if not new:
        new = os.path.join(ctx.workdir, "harness", "gen_seed0")
        if os.path.lexists(new):
            H.remove_tree(new)
        r = subprocess.run([sys.executable, os.path.join(HERE, "make_synthetic_tahoe.py"), new, "--seed", "0",
                            "--plants", "none"], cwd=REPO, capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            return False, f"generator exit {r.returncode}: {(r.stdout + r.stderr)[-400:]}"
    fo, fn = _files(old), _files(new)
    rels = sorted(r for r in fo if r.startswith(("data/", "metadata/")))
    missing = [r for r in rels if r not in fn]
    differ = [r for r in rels if r in fn and not _same_bytes(fo[r], fn[r])]
    added = sorted(r for r in fn if r.startswith(("data/", "metadata/")) and r not in fo)
    with open(os.path.join(old, "ground_truth.json"), encoding="utf-8") as fh:
        to = json.load(fh)
    with open(os.path.join(new, "ground_truth.json"), encoding="utf-8") as fh:
        tn = json.load(fh)
    kept = [k for k in to if k not in SPEC_CHANGED_KEYS]
    keys_changed = [k for k in kept if k not in tn or tn[k] != to[k]]
    spec_bad = []
    gen = tn.get("generator")
    if not (isinstance(gen, dict) and gen.get("file") == to.get("generator")):
        spec_bad.append(f"generator.file {gen.get('file') if isinstance(gen, dict) else gen!r} != e1e107c "
                        f"{to.get('generator')!r}")
    if tn.get("generator_sha1") != sha_now:
        spec_bad.append(f"generator_sha1 {tn.get('generator_sha1')} != sha1 of the current files {sha_now}")
    if "direction" in to and tn.get("direction") != _without_expected(to["direction"]):
        spec_bad.append("direction != the e1e107c section without its `expected` texts")
    ok = not missing and not differ and not added and not keys_changed and not spec_bad
    return ok, (f"{len(rels)} files under data/ and metadata/: {len(differ)} differ, {len(missing)} missing, "
                f"{len(added)} added; {len(kept)} of {len(to)} e1e107c truth keys compared by value, "
                f"{len(keys_changed)} changed {keys_changed[:5]}; {len(SPEC_CHANGED_KEYS)} keys checked against their "
                f"new definition (generator.file == {to.get('generator')!r}: "
                f"{'generator.file' not in ' '.join(spec_bad)}; generator_sha1 == sha1 of the current generator and "
                f"snapshot {sha_now[:12]}: {'generator_sha1' not in ' '.join(spec_bad)}; direction == the e1e107c "
                f"section without `expected`: {'direction' not in ' '.join(spec_bad)})"
                f"{'; ' + '; '.join(spec_bad) if spec_bad else ''}; "
                f"new keys {sorted(set(tn) - set(to))}")


def _same_bytes(a, b):
    if os.path.getsize(a) != os.path.getsize(b):
        return False
    with open(a, "rb") as fa, open(b, "rb") as fb:
        while True:
            x, y = fa.read(1 << 20), fb.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


TOY_PLANT = '''"""A toy plug-in of test_harness::plants_isolated: doubles one gene's counts in one well (own stream)."""
from . import Plant

PLANTS = [Plant("toy_isolation", "harness", 1150, "expression", "gene index 7: counts + Poisson(2) in plate1 slot 3")]


def well(ctx, plate, slot, cells):
    if plate == "plate1" and slot == 3:
        r = ctx.rng(slot)
        cells["counts"][:, 7] += r.poisson(2.0, size=cells["counts"].shape[0]).astype(cells["counts"].dtype)


def truth(ctx):
    return {"gene_index": 7, "plate": "plate1", "slot": 3}
'''


def plants_isolated(ctx):
    """A toy plug-in with its own stream (copy of the generator with tests/synth_plants/toy_isolation.py) changes no
    data row other than the cells of the well it edits, and in those only the genes / expressions lists; the
    metadata files are byte-identical except the two that summarise those cells, where only the edited well's rows
    differ (sample_metadata: its sample; the pseudobulk DE table: its plate, drug and dose)."""
    tmp = os.path.join(ctx.workdir, "harness", "plant_gen")
    if os.path.lexists(tmp):
        H.remove_tree(tmp)
    os.makedirs(os.path.join(tmp, "tests", "synth_plants"))
    for f in ("make_synthetic_tahoe.py", "tahoe_meta_snapshot.py"):
        shutil.copy(os.path.join(HERE, f), os.path.join(tmp, "tests", f))
    shutil.copy(os.path.join(HERE, "synth_plants", "__init__.py"), os.path.join(tmp, "tests", "synth_plants"))
    with open(os.path.join(tmp, "tests", "synth_plants", "toy_isolation.py"), "w", encoding="utf-8") as fh:
        fh.write(TOY_PLANT)
    gen = os.path.join(tmp, "tests", "make_synthetic_tahoe.py")
    a = _toy_data(ctx, "plant_none", ["--plants", "none"], gen)
    b = _toy_data(ctx, "plant_toy", ["--plants", "toy_isolation"], gen)
    fa, fb = _files(a), _files(b)
    meta_diff = [r for r in fa if r.startswith("metadata/") and (r not in fb or not _same_bytes(fa[r], fb[r]))]
    with open(os.path.join(a, "ground_truth.json"), encoding="utf-8") as fh:
        edited = [x for x in json.load(fh)["layout"] if x["plate"] == "plate1" and _slot_of(x["sample"], a) == 3]
    meta_rows, meta_other = _summary_rows_changed(fa, fb, meta_diff, edited[0] if edited else None)
    n_rows = n_changed = 0
    outside, other_cols = [], []
    for rel in sorted(r for r in fa if r.startswith("data/")):
        ta, tb = pq.read_table(fa[rel]), pq.read_table(fb[rel])
        if ta.num_rows != tb.num_rows or ta.column_names != tb.column_names:
            outside.append(f"{rel}: shape")
            continue
        n_rows += ta.num_rows
        for c in ta.column_names:
            xa, xb = ta.column(c).to_pylist(), tb.column(c).to_pylist()
            diff = [i for i in range(len(xa)) if xa[i] != xb[i]]
            if not diff:
                continue
            if c not in ("genes", "expressions"):
                other_cols.append(f"{rel}:{c}")
                continue
            plates = ta.column("plate").to_pylist()
            samples = ta.column("sample").to_pylist()
            bad = [i for i in diff if plates[i] != "plate1" or not _slot_of(samples[i], a) == 3]
            outside += [f"{rel} row {i}" for i in bad[:3]]
            if c == "genes":
                n_changed += len(diff)
    with open(os.path.join(b, "ground_truth.json"), encoding="utf-8") as fh:
        tr = json.load(fh)
    truth_ok = tr.get("plants", {}).get("toy_isolation", {}).get("slot") == 3
    ok = not meta_other and not outside and not other_cols and n_changed > 0 and truth_ok and bool(edited)
    return ok, (f"{n_rows} cells; {n_changed} changed, all in plate1 slot 3: {not outside} {outside[:3]}; other "
                f"columns changed {other_cols[:3]}; metadata files differing {meta_diff}, rows of the edited well "
                f"{meta_rows}, other differences {meta_other[:3]}; truth plants section {truth_ok}")


SUMMARY_FILES = ("metadata/sample_metadata.parquet",
                 "metadata/pseudobulk_differential_expression/train-00000-of-00001.parquet")


def _summary_rows_changed(fa, fb, meta_diff, well):
    """Rows changed in the two metadata files that summarise cells: {file: rows of the edited well} and every other
    difference (another file, a changed shape or columns, a row of another well)."""
    rows, other = {}, []
    for rel in meta_diff:
        if rel not in SUMMARY_FILES or rel not in fb or well is None:
            other.append(rel)
            continue
        ta, tb = pq.read_table(fa[rel]).to_pandas(), pq.read_table(fb[rel]).to_pandas()
        if ta.shape != tb.shape or list(ta.columns) != list(tb.columns):
            other.append(f"{rel}: shape {ta.shape} {tb.shape}")
            continue
        changed = (ta.astype(str) != tb.astype(str)).any(axis=1)
        if rel.endswith("sample_metadata.parquet"):
            mine = ta["sample"].astype(str) == well["sample"]
        else:
            mine = ((ta["plate"].astype(str) == well["plate"].replace("plate", "")) &
                    (ta["drug"].astype(str) == well["drug"]) &
                    ((ta["concentration"].astype(float) - float(well["conc"])).abs() < 1e-9))
        rows[rel.split("/")[-1]] = int((changed & mine).sum())
        n_bad = int((changed & ~mine).sum())
        if n_bad:
            other.append(f"{rel}: {n_bad} rows of other wells")
    return rows, other


_SLOTS = {}


def _slot_of(sample, data):
    """The layout slot (1..96) of a sample, from the truth's layout."""
    if data not in _SLOTS:
        with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
            lay = json.load(fh).get("layout", [])
        rows = "ABCDEFGH"
        _SLOTS[data] = {x["sample"]: rows.index(x["well"][0]) * 12 + int(x["well"][1:]) for x in lay}
    return _SLOTS[data].get(sample)


# ------------------------------------------------------------------------------------------------ truth identities
def truth_identities(ctx):
    """Every planted identity of the truth's `entities` resolves: on the base data through Planted.index in OUT
    (genes, lines, plates, wells, samples, drugs, drug-doses), and on toy variants K and P through Planted.label /
    token to a label present in the variant's data or metadata."""
    import relabel_synthetic as RS
    out_ok = bool(ctx.out and os.path.isdir(os.path.join(ctx.out, "atlas")))
    n_base, miss_base, dropped = 0, [], []
    if out_ok:
        pl = H.Planted(ctx.data, ctx.out)
        legacy_drop = _legacy_dropped(ctx.out)
        for key, ent in pl.truth.get("entities", {}).items():
            for kind, vals in ent.items():
                for v in vals:
                    n_base += 1
                    entity = {"genes": "gene", "lines": "line", "plates": "plate", "wells": "well",
                              "samples": "sample", "drugs": "drug", "dd": "dd"}[kind]
                    ident = tuple(v) if isinstance(v, list) else v
                    try:
                        pl.index(entity, ident)
                    except KeyError as e:
                        where = legacy_drop.get((entity, ident)) if _is_legacy(pl, entity) else None
                        if where:
                            dropped.append(f"{key} {kind} {v}: {where}")
                        else:
                            miss_base.append(f"{key} {kind} {v}: {e}")
    src = _toy_data(ctx)
    n_var, miss_var = 0, []
    for v in ("K", "P"):
        dst = os.path.join(ctx.workdir, "harness", f"toy_ident_{v}")
        if os.path.lexists(dst):
            H.remove_tree(dst)
        RS.make_variant(src, dst, v, seed=0)
        have = _labels_in(dst)
        base_truth = json.load(open(os.path.join(src, "ground_truth.json"), encoding="utf-8"))
        pv = H.Planted(dst)
        rm = json.load(open(os.path.join(dst, "relabel_map.json"), encoding="utf-8"))
        for key, ent in base_truth.get("entities", {}).items():
            for kind, vals in ent.items():
                for x in vals:
                    n_var += 1
                    got = _variant_identity(pv, rm, kind, x)
                    if got is None or not _present(have, kind, got):
                        miss_var.append(f"{v} {key} {kind} {x} -> {got}")
        H.remove_tree(dst)
    ok = (out_ok or ctx.integration is False) and not miss_base and not miss_var and n_var > 0
    return (("skip", f"no finished output; variants: {n_var} identities, {len(miss_var)} unresolved {miss_var[:3]}")
            if not out_ok and not miss_var else
            (ok, f"base OUT: {n_base} identities, {len(miss_base)} unresolved {miss_base[:3]}; {len(dropped)} not "
                 f"in the index table of the legacy OUT and found where it lists them {dropped}; toy K and P: {n_var} "
                 f"identities, {len(miss_var)} unresolved {miss_var[:3]}"))


def _is_legacy(pl, entity):
    """True when Planted resolves `entity` from an e1e107c file (no keys table of a converted stage)."""
    try:
        return pl._table(entity)[0] == "legacy"
    except KeyError:
        return False


def _legacy_dropped(out):
    """Identities the e1e107c OUT leaves out of the tables Planted.index reads, by design, and the table that lists
    them: a failed well and its sample (atlas/effects/failed_wells.csv, not wells.csv) and the vehicle (wells.csv
    rows with is_dmso True; drugdose.csv holds no vehicle row). Used only where Planted reads an e1e107c table."""
    import pandas as pd
    eff = os.path.join(out, "atlas", "effects")
    if not os.path.isdir(eff):
        return {}
    got = {}
    fw = os.path.join(eff, "failed_wells.csv")
    if os.path.exists(fw):
        for r in pd.read_csv(fw, dtype={"sample": str, "plate": str, "well": str}).itertuples():
            got[("sample", r.sample)] = "listed in atlas/effects/failed_wells.csv"
            got[("well", (r.plate, r.well))] = "listed in atlas/effects/failed_wells.csv"
    wl = os.path.join(eff, "wells.csv")
    if os.path.exists(wl):
        w = pd.read_csv(wl, usecols=["drug", "is_dmso"], dtype={"drug": str})
        for d in sorted(set(w.loc[w["is_dmso"].astype(str) == "True", "drug"])):
            got[("drug", d)] = "the vehicle: wells.csv rows with is_dmso True"
    return got


def _variant_identity(pv, rm, kind, x):
    """The variant's label of a base identity: the truth is rewritten for K and P (labels_of variant), so the map
    of relabel_map.json gives the variant label (Planted.label is the identity there)."""
    maps = rm["maps"]
    if kind == "genes":
        m = maps["gene"].get("token_id", {})
        return int(m.get(str(int(x)), x)) if m else pv.token(int(x))
    if kind == "drugs":
        return maps["drug"]["drug"].get(x, x)
    if kind == "dd":
        return [maps["drug"]["drug"].get(x[0], x[0]), x[1]]
    if kind == "lines":
        return maps["line"]["cell_line_id"].get(x, x)
    if kind == "plates":
        return maps["plate"]["plate_label"].get(x, x)
    if kind == "wells":
        return [maps["plate"]["plate_label"].get(x[0], x[0]), x[1]]
    if kind == "samples":
        return maps["well"]["sample"].get(x, x)
    return None


def _labels_in(d):
    """Label sets of a data folder: token ids (gene metadata), drugs, lines, plates, samples, (plate, well)."""
    gm = pq.read_table(os.path.join(d, "metadata", "gene_metadata.parquet")).to_pandas()
    tok = set(int(t) for t in gm["token_id"])
    sm = pq.read_table(os.path.join(d, "metadata", "sample_metadata.parquet")).to_pandas()
    drugs, lines, plates, samples = set(), set(), set(sm["plate"].astype(str)), set(sm["sample"].astype(str))
    for p in glob.glob(os.path.join(d, "data", "*.parquet")):
        t = pq.read_table(p, columns=["drug", "cell_line_id", "plate", "sample"])
        drugs |= set(t.column("drug").unique().to_pylist())
        lines |= set(t.column("cell_line_id").unique().to_pylist())
        plates |= set(t.column("plate").unique().to_pylist())
        samples |= set(t.column("sample").unique().to_pylist())
    with open(os.path.join(d, "ground_truth.json"), encoding="utf-8") as fh:
        lay = json.load(fh).get("layout", [])
    wells = {(x["plate"], x["well"]) for x in lay}
    return {"genes": tok, "drugs": drugs, "lines": lines, "plates": plates, "samples": samples, "wells": wells}


def _present(have, kind, got):
    if kind == "dd":
        return got[0] in have["drugs"]
    if kind == "wells":
        return tuple(got) in have["wells"]
    return got in have[kind]


# ------------------------------------------------------------------------------------------------ compare memory
MEMORY_ROWS = 5_000_000                                 # the table case of compare_memory (80 2.6 bound)
MEMORY_ARRAY = (4000, 20000, 200)                       # float32 rows x genes, tied genes (0.32 GB per run)
MEMORY_TABLE = FileSpec("toy/pairs.parquet", "toy", kind="parquet", keys=("a", "b", "c"), columns=(
    Col("a", "int32", "key_ref", entity="gene"), Col("b", "int32", "key_ref", entity="dd"),
    Col("c", "int16", "key_ref", entity="line"), Col("v", "float32", "statistic"), Col("w", "float64", "value")))


def _memory_data(root):
    """The two synthetic run pairs of compare_memory (made once per workdir): a 5,000,000-row table with three key
    columns (the variant's rows permuted, row groups of 2**20 rows) and a 4000 x 20000 float32 array whose last 200
    genes form one tie group (the variant's tied slices permuted)."""
    stamp = os.path.join(root, "made.json")
    want = {"rows": MEMORY_ROWS, "array": list(MEMORY_ARRAY), "format": 1}
    if os.path.exists(stamp):
        with open(stamp, encoding="utf-8") as fh:
            if json.load(fh) == want:
                return
    if os.path.lexists(root):
        H.remove_tree(root)
    rng = np.random.default_rng([0, 2602])
    n = MEMORY_ROWS
    t = pa.table({"a": np.repeat(np.arange(n // 1000 + 1, dtype=np.int32), 1000)[:n],
                  "b": np.tile(np.arange(1000, dtype=np.int32), n // 1000 + 1)[:n],
                  "c": pa.array(np.arange(n, dtype=np.int64) % 7, pa.int16()),
                  "v": rng.standard_normal(n).astype(np.float32), "w": rng.standard_normal(n)})
    perm = rng.permutation(n)
    for side, tt in (("table_b", t), ("table_v", t.take(pa.array(perm)))):
        os.makedirs(os.path.join(root, side, "toy"))
        pq.write_table(tt, os.path.join(root, side, "toy", "pairs.parquet"), row_group_size=1 << 20)
    del t, perm
    rows, g, tied = MEMORY_ARRAY
    swap = np.arange(g)
    swap[g - tied:] = g - tied + rng.permutation(tied)
    for side in ("array_b", "array_v"):
        os.makedirs(os.path.join(root, side, "toy"))
        with open(os.path.join(root, side, "toy", "R.npy"), "wb") as fh:
            np.lib.format.write_array_header_1_0(fh, {"descr": "<f4", "fortran_order": False, "shape": (rows, g)})
            for i in range(0, rows, 250):
                m = np.random.default_rng([0, 2603, i]).standard_normal((min(250, rows - i), g), dtype=np.float32)
                m[:, g - tied:] = np.round(m[:, g - tied:])     # tied genes: slices that differ but often tie
                fh.write((m if side == "array_b" else m[:, swap]).tobytes())
    with open(stamp, "w", encoding="utf-8") as fh:
        json.dump(want, fh)


def memory_case(kind, root, out_json):
    """One synthetic comparison of compare_memory, run in a child process (--memory-case)."""
    if kind == "table":
        rep = CO.compare(os.path.join(root, "table_b"), os.path.join(root, "table_v"), "same", specs=[MEMORY_TABLE])
    else:
        g, tied = MEMORY_ARRAY[1], MEMORY_ARRAY[2]
        rep_arr = np.arange(g)
        rep_arr[g - tied:] = g - tied
        rep = CO.compare(os.path.join(root, "array_b"), os.path.join(root, "array_v"), "invariance", variant="P",
                         specs=[TENSOR], entities=ARRAY_ENTITIES,
                         tie_rep=lambda out, e: rep_arr if e == "gene" else None)
    rep.to_json(out_json)
    print(rep.text())
    return 0 if rep.ok() else 1


def _memory_run(ctx, name, argv, bound_gb, bound_s=90):
    log = os.path.join(ctx.workdir, "harness", f"compare_memory_{name}.log")
    js = os.path.join(ctx.workdir, "harness", f"compare_memory_{name}.json")
    for p in (log, js):
        if os.path.exists(p):
            os.remove(p)
    info = H.run_streamed(argv + ["--json" if name == "out" else "--memory-json", js], log, cwd=REPO)
    peak = (info.peak_rss_bytes or 0) / 1e9
    try:
        with open(js, encoding="utf-8") as fh:
            rep = json.load(fh)
    except (OSError, ValueError):
        rep = {}
    counts = {k: v for k, v in (rep.get("counts") or {}).items() if v}
    ok = info.code == 0 and bool(rep.get("ok")) and info.peak_rss_bytes is not None and peak < bound_gb and \
        info.seconds < bound_s
    return ok, rep, (f"{name}: exit {info.code}, ok() {rep.get('ok')}, counts {counts}, peak {peak:.3f} GB "
                     f"(bound {bound_gb:.2f}), {info.seconds:.1f} s (bound {bound_s})"), info


def compare_memory(ctx):
    """compare_outputs memory and time, each comparison in a child process measured by run_streamed (80 2.6;
    review H3, H4): (1) a table of 5,000,000 rows with three key columns, rows permuted in the variant, mode same:
    peak under 0.3 + 3 x rows x 8 B x (n_keys + 2) = 0.90 GB; (2) a 4000 x 20000 float32 array (0.32 GB per run)
    with a tie group of 200 genes whose slices are permuted, invariance P: peak under 1.0 GB; (3) the seed-0 OUT
    against itself (mode same): peak under 1.0 GB, under 90 s (not counted while no stage is converted)."""
    root = os.path.join(ctx.workdir, "harness", "compare_memory")
    t0 = time.time()
    _memory_data(root)
    made = time.time() - t0
    parts, ok_all = [], True
    bound_t = 0.3 + 3 * MEMORY_ROWS * 8 * (3 + 2) / 1e9
    for name, bound in (("table", bound_t), ("array", 1.0)):
        ok, _rep, txt, info = _memory_run(ctx, name, [sys.executable, os.path.join(HERE, "test_harness.py"),
                                                      "--memory-case", name, "--case-dir", root], bound)
        ok_all &= ok
        parts.append(txt)
    how = info.peak_how
    if ctx.out and os.path.isdir(os.path.join(ctx.out, "stages")):
        ok, rep, txt, _info = _memory_run(ctx, "out", [sys.executable, os.path.join(HERE, "compare_outputs.py"),
                                                      ctx.out, ctx.out, "--mode", "same"], 1.0)
        counts = rep.get("counts") or {}
        if not any(int(v) for v in counts.values()) and rep.get("legacy_stages"):
            parts.append(f"seed-0 OUT: no converted stage (0 units; legacy {len(rep['legacy_stages'])} stages), "
                         f"not counted")
        else:
            ok_all &= ok
            parts.append("seed-0 OUT " + txt)
    else:
        parts.append("seed-0 OUT: none (run_tests makes WORKDIR/out_seed0)")
    return ok_all, "; ".join(parts) + f"; data made in {made:.0f} s; peak: {how}"


def peak_measure(ctx):
    """run_streamed measures the child, not the parent process (80 1.2; review H2): from this process holding 0.5 GB, a
    child running `pass` measures under 0.1 GB, and a child holding 0.3 GB of its own measures 0.3 to 0.45 GB."""
    log = os.path.join(ctx.workdir, "harness", "peak_measure.log")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    hold = np.ones(int(0.5e9 // 8))
    try:
        a = H.run_streamed([sys.executable, "-c", "pass"], log, cwd=REPO)
        b = H.run_streamed([sys.executable, "-c", "import numpy as np, time; x = np.ones(int(0.3e9 // 8)); "
                            "time.sleep(0.3); print(float(x.sum()))"], log, cwd=REPO)
    finally:
        del hold
    if a.peak_rss_bytes is None or b.peak_rss_bytes is None:
        return "skip", f"peak memory not measurable here ({a.peak_how or 'no method'})"
    if "fallback" in a.peak_how:
        return "skip", f"this platform gives only an upper bound: {a.peak_how}"
    pa_, pb_ = a.peak_rss_bytes / 1e9, b.peak_rss_bytes / 1e9
    ok = pa_ < 0.1 and 0.3 <= pb_ <= 0.45 and a.code == 0 and b.code == 0
    return ok, (f"parent process holding 0.5 GB: child `pass` {pa_:.3f} GB (bound < 0.1), child holding 0.3 GB "
                f"{pb_:.3f} GB (bound 0.3..0.45); {a.peak_how}")


def glob_bytes_once(ctx):
    """_helpers._glob_bytes counts each file once (review H10; the disk and temporaries rules of test_scale and the
    generator's data size use it): files of 50, 100, 200 and 300 B at depths 1 to 4; `DIR/**` gives 650 B, a folder
    500 B, `DIR/**/*.bin` 650 B."""
    d = tempfile.mkdtemp(prefix="tm_glob_", dir=os.path.join(ctx.workdir, "harness"))
    try:
        for rel, n in (("w.bin", 50), ("a/x.bin", 100), ("a/b/y.bin", 200), ("a/b/c/z.bin", 300)):
            p = os.path.join(d, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as fh:
                fh.write(b"0" * n)
        got = {"DIR/**": H._glob_bytes(os.path.join(d, "**")), "DIR/a/b": H._glob_bytes(os.path.join(d, "a", "b")),
               "DIR/**/*.bin": H._glob_bytes(os.path.join(d, "**", "*.bin"))}
    finally:
        shutil.rmtree(d, ignore_errors=True)
    want = {"DIR/**": 650, "DIR/a/b": 500, "DIR/**/*.bin": 650}
    return got == want, f"bytes {got} (want {want})"


# ------------------------------------------------------------------------------------------------ inert blank rule
FLAG_SPECS = [
    FileSpec("toy/flags/F1.npy", "toy", kind="npy", axes=("gene",), columns=(Col("mask", "bool", "flag"),)),
    FileSpec("toy/flags/F1_record.parquet", "toy", keys=("gene",),
             columns=(Col("gene", "int32", "key"), Col("q", "float64", "flag_record"))),
    FileSpec("toy/flags/F2_record.parquet", "toy", keys=("gene",), columns=(Col("gene", "int32", "key"),)),
    FileSpec("toy/t.parquet", "toy", keys=("gene",),
             columns=(Col("gene", "string", "key"), Col("n_flags", "int32", "flag_tally"),
                      Col("x", "float64", "value"))),
]


def inert_base_flags(ctx):
    """test_inert's blank rule reads the base itself (80 6 step 3; review H12): with toy FileSpecs, a base whose flag
    mask, flag tally and flag records are all unset needs no change; one set mask position, one non-zero tally or one
    record row each makes the blank mode require a change; a non-zero value of role value does not."""
    import test_inert as TIN
    d = tempfile.mkdtemp(prefix="tm_flags_", dir=os.path.join(ctx.workdir, "harness"))
    res = {}
    try:
        def write(mask=0, tally=0, rec1=0, rec2=0, x=1.5):
            os.makedirs(os.path.join(d, "toy", "flags"), exist_ok=True)
            m = np.zeros(5, dtype=bool)
            m[:mask] = True
            np.save(os.path.join(d, "toy", "flags", "F1.npy"), m)
            pq.write_table(pa.table({"gene": pa.array(range(rec1), pa.int32()),
                                     "q": pa.array([0.01] * rec1, pa.float64())}),
                           os.path.join(d, "toy", "flags", "F1_record.parquet"))
            pq.write_table(pa.table({"gene": pa.array(range(rec2), pa.int32())}),
                           os.path.join(d, "toy", "flags", "F2_record.parquet"))
            pq.write_table(pa.table({"gene": ["g1", "g2", "g3"], "n_flags": pa.array([0, tally, 0], pa.int32()),
                                     "x": [x, 0.0, None]}), os.path.join(d, "toy", "t.parquet"))
        cases = [("all unset", {}, False), ("one mask position", {"mask": 1}, True),
                 ("a tally of 2", {"tally": 2}, True), ("a record row with fields", {"rec1": 1}, True),
                 ("a key-only record row", {"rec2": 1}, True), ("values only", {"x": 9.0}, False)]
        for name, kw, want in cases:
            write(**kw)
            got, why = TIN._base_has_flag(d, specs=FLAG_SPECS)
            res[name] = (got, want, why)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    wrong = {k: v for k, v in res.items() if v[0] != v[1]}
    return not wrong, (f"{len(res)} bases, {len(wrong)} wrong; " +
                       "; ".join(f"{k}: change required {v[0]} ({v[2]})" for k, v in res.items()))


# ------------------------------------------------------------------------------------------------ remove_tree
def remove_tree_guard(ctx):
    """remove_tree refuses a path outside the work folders (and the system temp folder); removes read-only files."""
    import stat
    import tempfile
    roots = [ctx.workdir, tempfile.gettempdir(), H.default_workdir()]
    parents = [REPO, os.path.dirname(REPO), os.path.expanduser("~"), os.getcwd()]
    free = [p for p in parents if os.path.isdir(p) and os.access(p, os.W_OK)
            and not any(H.is_inside(p, r) for r in roots)]
    if not free:
        raise H.Skip(f"no writable folder outside the work folder and {tempfile.gettempdir()} among {parents}")
    outside = os.path.join(free[0], f"tahoemap_not_a_test_folder_{os.getpid()}")
    try:
        H.remove_tree(outside + "_absent")       # a missing path: no-op
        os.makedirs(outside)
        try:
            H.remove_tree(outside)
            refused = False
        except Exception:  # noqa: BLE001
            refused = True
        still = os.path.isdir(outside)
    finally:
        if os.path.isdir(outside):
            os.rmdir(outside)
    d = os.path.join(ctx.workdir, "harness", "ro_tree")
    os.makedirs(os.path.join(d, "sub"), exist_ok=True)
    f = os.path.join(d, "sub", "ro.txt")
    with open(f, "w") as fh:
        fh.write("x")
    os.chmod(f, stat.S_IREAD)
    os.chmod(os.path.join(d, "sub"), stat.S_IREAD | stat.S_IEXEC)
    H.add_work_root(ctx.workdir)
    try:
        H.remove_tree(d)
        gone = not os.path.lexists(d)
        err = ""
    except Exception as e:  # noqa: BLE001
        gone, err = False, f"{type(e).__name__}: {e}"
    return refused and still and gone, (f"outside the work folders ({outside}): refused {refused}, kept {still}; "
                                        f"read-only file and folder removed {gone} {err}")


# ------------------------------------------------------------------------------------------------ source text
APPROVAL_COLUMN = "gpt-notes-approval"


def source_text_not_copied(ctx):
    """No file of OUT (any kind; parquet string columns read) holds any of the 94 Tahoe approval-note texts of
    tahoe_meta_snapshot.DRUG_ROWS or their column name, except reference/sources.json in its reason entry; no module
    under tahoemap/ names the column outside one exclusion constant (string constants, AST scan)."""
    import tahoe_meta_snapshot as S
    i = S.DRUG_COLUMNS.index(APPROVAL_COLUMN)
    texts = sorted({str(r[i]) for r in S.DRUG_ROWS if r[i]}, key=len, reverse=True)
    mods = []
    for p in glob.glob(os.path.join(REPO, "tahoemap", "**", "*.py"), recursive=True):
        with open(p, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        consts = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                  and APPROVAL_COLUMN in n.value]
        if consts:
            mods.append((os.path.relpath(p, REPO), len(consts)))
    mod_ok = len(mods) <= 1 and all(n == 1 for _p, n in mods)
    if not (ctx.out and os.path.isdir(ctx.out)):
        return (("skip", f"no finished output; modules naming the column: {mods}") if mod_ok else
                (False, f"modules naming the column: {mods}"))
    hits, n_files = [], 0
    needles = [t.encode("utf-8") for t in texts if len(t) >= 12] + [APPROVAL_COLUMN.encode()]
    for rel, p in sorted(_files(ctx.out).items()):
        n_files += 1
        found = _file_hits(p, needles)
        if not found:
            continue
        if rel == "reference/sources.json" and found == [APPROVAL_COLUMN.encode()]:
            continue
        hits.append(f"{rel}: {len(found)}")
    ok = not hits and mod_ok
    return ok, (f"{n_files} files of OUT, {len(texts)} distinct texts: {len(hits)} files hold one {hits[:5]}; "
                f"modules naming the column: {mods}")


def _file_hits(p, needles):
    found = set()
    if p.endswith(".parquet"):
        try:
            t = pq.read_table(p)
        except Exception:  # noqa: BLE001
            t = None
        if t is not None:
            for name in t.column_names:
                if APPROVAL_COLUMN.encode() in name.encode():
                    found.add(APPROVAL_COLUMN.encode())
                typ = t.schema.field(name).type
                if pa.types.is_string(typ) or pa.types.is_large_string(typ):
                    vals = t.column(name).unique().to_pylist()
                    blob = "\n".join(v for v in vals if v).encode("utf-8")
                    found.update(n for n in needles if n in blob)
            return sorted(found)
    size = os.path.getsize(p)
    if size > (512 << 20):
        return []
    with open(p, "rb") as fh:
        blob = fh.read()
    if p.endswith((".gz", ".br")):
        import gzip
        try:
            blob = gzip.decompress(blob) if p.endswith(".gz") else blob
        except OSError:
            pass
        if p.endswith(".br"):
            try:
                import brotli
                blob = brotli.decompress(blob)
            except Exception:  # noqa: BLE001
                pass
    return sorted(n for n in needles if n in blob)


# ------------------------------------------------------------------------------------------------ integration
def truth_numbers_only(ctx):
    """(integration) no string value of ground_truth.json other than an identity holds a run of 3 or more letters
    that is not an identity (entity labels, sample and plate names, symbols)."""
    with open(os.path.join(ctx.data, "ground_truth.json"), encoding="utf-8") as fh:
        truth = json.load(fh)
    ids = _labels_in(ctx.data)
    known = {str(x) for k in ("drugs", "lines", "plates", "samples") for x in ids[k]}
    gm = pq.read_table(os.path.join(ctx.data, "metadata", "gene_metadata.parquet")).to_pandas()
    known |= set(gm.iloc[:, 0].astype(str)) | set(gm.iloc[:, 1].astype(str))
    cm = pq.read_table(os.path.join(ctx.data, "metadata", "cell_line_metadata.parquet")).to_pandas()
    known |= set(cm["cell_name"].astype(str))
    bad = []

    def walk(x, path):
        if isinstance(x, dict):
            for k, v in x.items():
                walk(v, f"{path}.{k}")
        elif isinstance(x, list):
            for i, v in enumerate(x):
                walk(v, f"{path}[{i}]")
        elif isinstance(x, str) and x not in known:
            rest = x
            for w in sorted(known, key=len, reverse=True):
                if w and w in rest:
                    rest = rest.replace(w, " ")
            if re.search(r"[A-Za-z]{3,}", rest):
                bad.append(path)
    walk(truth, "truth")
    top = sorted({p.split(".")[1].split("[")[0] for p in bad})
    return not bad, f"{len(bad)} prose strings, in sections {top[:12]}"


def orphan_helpers(ctx):
    """(integration) every public function of tahoemap/common.py and tahoemap/tlib.py has a caller in tahoemap/,
    tests/ or tools/, or is listed in contract 3.1 or a DEPRECATED dict."""
    names = []
    for mod in ("common", "tlib"):
        p = os.path.join(REPO, "tahoemap", mod + ".py")
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        names += [(mod, n.name) for n in tree.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
    used = set()
    for root in ("tahoemap", "tests", "tools"):
        for p in glob.glob(os.path.join(REPO, root, "**", "*.py"), recursive=True):
            with open(p, encoding="utf-8") as fh:
                try:
                    tree = ast.parse(fh.read())
                except SyntaxError:
                    continue
            for n in ast.walk(tree):
                if isinstance(n, ast.Attribute):
                    used.add(n.attr)
                elif isinstance(n, ast.Name):
                    used.add(n.id)
                elif isinstance(n, ast.alias):
                    used.add(n.name.split(".")[-1])
    listed = set()
    contract = os.path.join(REPO, "plan", "spec", "01-contract.md")
    if os.path.exists(contract):
        with open(contract, encoding="utf-8") as fh:
            listed = set(re.findall(r"def ([a-z_][a-z0-9_]*)\(", fh.read()))
    dep = set()
    for mod in ("common", "tlib"):
        try:
            m = importlib.import_module(f"tahoemap.{mod}")
        except ImportError:
            continue
        dep |= set(getattr(m, "DEPRECATED", {}) or {})
    orphans = [f"{m}.{n}" for m, n in names if n not in used and n not in listed and n not in dep]
    return not orphans, f"{len(names)} public functions; {len(orphans)} without a caller {orphans[:10]}"


RULES_TESTS = {"contract": "test_contract", "harness": "test_harness", "core": "test_core_rules",
               "surfaces-base": "test_surfaces_rules", "tables": "test_tables_rules", "reference": "test_reference",
               "space": "test_relations_rules", "docs": "test_docs", "comparisons": "test_comparisons",
               "xref": "test_xref", "validate-genotype": "test_xref_genotype", "vault": "test_vault",
               "map": "test_map", "lookups": "test_lookups", "explorer-data": "test_explorer_rules",
               "explorer-app": "test_explorer_app", "integration": "test_upgrade"}


def rules_tests_present(ctx):
    """(integration) every landed package has its rules test file (contract 7) with a module-level TEST dict."""
    import run_tests as RT
    landed = sorted(set(ctx.landed or ()) | set(H.landed_packages() or ()))
    bad = []
    for pkg in landed:
        stem = RULES_TESTS.get(pkg)
        p = os.path.join(HERE, f"{stem}.py") if stem else None
        if not stem or not os.path.exists(p) or not RT._has_test_dict(p):
            bad.append(f"{pkg}: {stem}")
    return not bad, f"{len(landed)} landed packages {landed}; {len(bad)} without a rules test {bad}"


# ------------------------------------------------------------------------------------------------ reference fixture
FIXTURE_COUNTS = {"header": 5, "genes": 295, "synthetic_drugs": 94, "drug_rows": 110, "tahoe_rows": 16,
                  "chembl_release": "ChEMBL_37", "fetched": "2026-11-10T02:15:18Z"}


def reference_fixture(ctx):
    """tests/fixtures/reference_cache (10.2): the counts its README states, and tools/cut_reference_fixture.py run on
    the committed files (--features gene --tahoe-rows) gives the same GTF text and the same JSON values."""
    import gzip
    import tahoe_meta_snapshot as SNAP
    fx = os.path.join(HERE, "fixtures", "reference_cache")
    gtf = os.path.join(fx, "Homo_sapiens.GRCh38.112.gtf.gz")
    with open(gtf, "rb") as fh:
        text = gzip.decompress(fh.read()).decode("utf-8")
    lines = text.splitlines()
    header = sum(1 for x in lines if x.startswith("#!"))
    recs = [x.split("\t") for x in lines if not x.startswith("#")]
    genes = [r for r in recs if len(r) > 8 and r[2] == "gene"]
    ids = {re.search(r'gene_id "([^"]+)"', r[8]).group(1) for r in genes}
    names = {m.group(1) for r in genes for m in [re.search(r'gene_name "([^"]+)"', r[8])] if m}
    col = SNAP.CELL_LINE_COLUMNS.index("Driver_Gene_Symbol")
    no_id = sorted({e for _g, e in SNAP.NAMED_GENES} - ids)
    no_sym = sorted({r[col] for r in SNAP.CELL_LINE_ROWS if r[col]} - names)
    with open(os.path.join(fx, "chembl_drugs.json"), encoding="utf-8") as fh:
        cj = json.load(fh)
    drug_rows = [d["drug"] for d in cj.get("drugs", [])]
    labels = [r[0] for r in SNAP.DRUG_ROWS]
    got = {"header": header, "genes": len(genes), "synthetic_drugs": len(set(labels) & set(drug_rows)),
           "drug_rows": len(drug_rows), "tahoe_rows": len(cj.get("tahoe_rows", [])),
           "chembl_release": cj.get("chembl_release"), "fetched": cj.get("fetched")}
    diff = {k: (got[k], v) for k, v in FIXTURE_COUNTS.items() if got[k] != v}
    out = tempfile.mkdtemp(prefix="tm_cut_", dir=os.path.join(ctx.workdir, "harness"))
    try:
        r = subprocess.run([sys.executable, os.path.join(REPO, "tools", "cut_reference_fixture.py"), "--gtf", gtf,
                            "--chembl-cache", fx, "--out", out, "--features", "gene", "--tahoe-rows",
                            os.path.join(fx, "chembl_drugs.json")], capture_output=True, text=True, cwd=REPO)
        same_gtf = same_json = False
        if r.returncode == 0:
            with open(os.path.join(out, "Homo_sapiens.GRCh38.112.gtf.gz"), "rb") as fh:
                same_gtf = gzip.decompress(fh.read()).decode("utf-8") == text
            with open(os.path.join(out, "chembl_drugs.json"), encoding="utf-8") as fh:
                cut = json.load(fh)
            same_json = all(cut.get(k) == v for k, v in cj.items() if k != "note")
    finally:
        shutil.rmtree(out, ignore_errors=True)
    ok = not diff and not no_id and not no_sym and same_gtf and same_json
    return ok, (f"counts {got}; differing from the README {diff}; NAMED_GENES ids missing {no_id[:5]}, "
                f"`Driver_Gene_Symbol` genes missing {no_sym[:5]}; the cutter on the committed files: exit "
                f"{r.returncode}, same GTF text {same_gtf}, same JSON values {same_json}")


# ------------------------------------------------------------------------------------------------ owned texts
OWNED_TEXT_FILES = (
    "tests/_helpers.py", "tests/compare_outputs.py", "tests/relabel_synthetic.py", "tests/test_invariance.py",
    "tests/test_inert.py", "tests/test_scale.py", "tests/test_harness.py", "tests/run_tests.py",
    "tests/pipeline_with_fixtures.py", "tests/checks.py", "tests/make_synthetic_tahoe.py", "tests/test_fix_back.py",
    "tests/test_surfaces.py", "tests/test_explorer.py", "tests/test_explorer_browser.py", "tests/test_export.py",
    "tests/test_windows.py", "tests/synth_plants/__init__.py", "tests/__init__.py", "tools/cut_reference_fixture.py",
    "tahoemap/schema_parts/harness.py", "docs/testing.md", "tests/retire/README.md",
    "tests/fixtures/reference_cache/README.md")
# printed texts are scanned in the harness's own modules; the legacy blocks of the shared test files print the
# words of the e1e107c outputs they test and are rewritten by the packages that own them (tests/retire/blocks.tsv)
PRINTED_TEXT_FILES = ("tests/_helpers.py", "tests/compare_outputs.py", "tests/relabel_synthetic.py",
                      "tests/test_invariance.py", "tests/test_inert.py", "tests/test_scale.py", "tests/test_harness.py",
                      "tests/run_tests.py", "tests/pipeline_with_fixtures.py", "tests/synth_plants/__init__.py",
                      "tools/cut_reference_fixture.py")
# identifier spans removed before matching (contract 1.6): backticked names (backticked text with a space is prose
# and is scanned: a quoted e1e107c sentence is named by where it is written instead), names with '_' or a digit or a
# dot inside, file names (a heading in capitals is prose and is scanned)
IDENT_SPANS = re.compile(r"`[^`\s]*`|\b[\w-]*[_\d][\w.-]*\b|\b\w+(?:\.\w+)+\b")


def _printed_strings(tree, printed=True):
    """[(line, text)] of the docstrings and (printed) of the texts a block prints: string parts of the values of
    `return` statements and of the arguments of print(...) and check(...) calls."""
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            ds = ast.get_docstring(node, clean=False)
            if ds:
                out.append((node.body[0].lineno, ds))
        if not printed:
            continue
        roots = []
        if isinstance(node, ast.Return) and node.value is not None:
            roots.append(node.value)
        elif isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) in (
                "print", "check"):
            roots.extend(node.args)
        for r in roots:
            for sub in ast.walk(r):
                if isinstance(sub, ast.Compare):        # a searched constant ('x' in text) is not printed
                    continue
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                    if not any(isinstance(p, ast.Compare) and any(sub is c for c in ast.walk(p))
                               for p in ast.walk(r)):
                        out.append((sub.lineno, sub.value))
    return out


def scan_owned_texts(hits_fn, repo=REPO, files=OWNED_TEXT_FILES):
    """[(file, line, word, context)] of BANNED_WORDS / BANNED_SIGNS hits (hits_fn: common.banned_hits) in the
    harness-owned docstrings, printed texts and docs, identifier spans removed."""
    found = []
    for rel in files:
        p = os.path.join(repo, *rel.split("/"))
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as fh:
            txt = fh.read()
        texts = [(1, txt)] if rel.endswith(".md") else _printed_strings(ast.parse(txt), rel in PRINTED_TEXT_FILES)
        for line, t in texts:
            clean = IDENT_SPANS.sub(" ", t)
            for word, pos in hits_fn(clean):
                found.append((rel, line, word, clean[max(0, pos - 40):pos + 30].replace("\n", " ")))
    return found


def texts_numbers_only(ctx):
    """No BANNED_WORDS and no BANNED_SIGNS (common.banned_hits) in the docstrings of every harness-owned file, the
    printed texts (return values, print and check arguments) of the harness's own modules and the harness docs,
    identifier spans removed (80 17.1 item 7; review H9)."""
    try:
        hits_fn = importlib.import_module("tahoemap.common").banned_hits
    except (ImportError, AttributeError):
        return "skip", "contract module missing: tahoemap.common.banned_hits"
    probe = tempfile.mkdtemp(prefix="tm_scan_", dir=os.path.join(ctx.workdir, "harness"))
    try:                            # the scanner finds a planted docstring word and a printed sign, not an identifier
        os.makedirs(os.path.join(probe, "tests"))
        with open(os.path.join(probe, "tests", "_helpers.py"), "w", encoding="utf-8") as fh:
            fh.write('def f(driver_x):\n    """the driver `driver_x`"""\n    print("\u26a0 x", driver_x)\n')
        planted = scan_owned_texts(hits_fn, probe, ("tests/_helpers.py",))
    finally:
        shutil.rmtree(probe, ignore_errors=True)
    found = scan_owned_texts(hits_fn)
    ok = not found and len(planted) == 2
    return ok, (f"planted probe: {len(planted)} hits (want 2); {len(OWNED_TEXT_FILES)} files; {len(found)} hits" +
                (": " + "; ".join(f"{f}:{ln} {w!r} ({c})" for f, ln, w, c in found[:20]) if found else ""))


# ------------------------------------------------------------------------------------------------ driver
CHECKS = [compare_controls, p99_exact, relabel_maps, status_mapping, retire_entries, blocks_inventory, warn_list,
          generator_unchanged, plants_isolated, truth_identities, compare_memory, peak_measure, glob_bytes_once,
          inert_base_flags, remove_tree_guard, source_text_not_copied, reference_fixture, texts_numbers_only,
          truth_numbers_only, orphan_helpers, rules_tests_present]


def run(ctx, only=None, echo=False):
    """[Result] of every check (the integration-only ones run in integration mode; otherwise a result that does not
    pass is SKIP "integration check" with its numbers). The runner prints the results; `echo` prints them here."""
    res = []
    os.makedirs(os.path.join(ctx.workdir, "harness"), exist_ok=True)
    H.add_work_root(ctx.workdir)
    for fn in CHECKS:
        name = fn.__name__
        if only and name not in only:
            continue
        integ = name in INTEGRATION_ONLY
        r = H.run_block(f"test_harness::{name}", fn, ctx, required="integration" if integ else "land",
                        package="harness", test="test_harness")
        if integ and not ctx.integration and r.status != "PASS":
            r.status, r.detail = "SKIP", f"integration check (required in integration mode): {r.status} {r.detail}"
        if echo:
            H.print_result(r)
        res.append(r)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--only", default=None, help="comma-separated check names")
    ap.add_argument("--integration", action="store_true")
    ap.add_argument("--memory-case", choices=("table", "array"), help=argparse.SUPPRESS)
    ap.add_argument("--case-dir", help=argparse.SUPPRESS)
    ap.add_argument("--memory-json", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.memory_case:
        return memory_case(a.memory_case, a.case_dir, a.memory_json)
    work = H.workdir_from(a.workdir)
    os.makedirs(work, exist_ok=True)
    data = os.path.join(work, f"data_seed{a.seed}")
    out = os.path.join(work, f"out_seed{a.seed}")
    truth = {}
    if os.path.exists(os.path.join(data, "ground_truth.json")):
        with open(os.path.join(data, "ground_truth.json"), encoding="utf-8") as fh:
            truth = json.load(fh)
    ctx = H.Ctx(REPO, work, a.seed, data, out if os.path.isdir(os.path.join(out, "stages")) else "", truth,
                a.integration, landed=set(H.landed_packages() or ()))
    t0 = time.time()
    res = run(ctx, set(a.only.split(",")) if a.only else None, echo=True)
    n = H.summary(res)
    print(f"\ntest_harness: {H.summary_text(n)} ({time.time() - t0:.0f} s)")
    return 1 if n.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
