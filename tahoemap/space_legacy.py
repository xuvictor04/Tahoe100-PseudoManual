"""Deprecated names of the space stages (30-space 6.3; contract 3.7): served by the module-level __getattr__ of
tahoemap.embed, tahoemap.relations and tahoemap.graph to the legacy importers until they convert. This module has no
CONTRACT; it is listed in the space schema part's LEGACY_MODULES and is deleted by plan/requests/space--final.md
(round 9) when no importer remains. The texts are the e1e107c texts with the entries of the units no longer written
(30-space 6.5) removed and without the words of common.BANNED_WORDS."""

import json
import os
import re

import numpy as np
import pandas as pd

# ----------------------------------------------------------------------------- embed (importer: validate.py)
def capped(order, ok, n):
    """The items of a ranked list (order: indices, strongest first) to show when it is cut at n: the n strongest, and
    any of the n strongest without an alert (ok[i] True) that would fall below the cut, in their ranked order."""
    order = np.asarray(order, dtype=np.int64)
    if order.size <= n:
        return order
    ok = np.asarray(ok, dtype=bool)
    keep = np.zeros(order.size, dtype=bool)
    keep[:n] = True
    keep[np.flatnonzero(ok[order])[:n]] = True
    return order[keep]


# importer: explorer.py (the column words of the e1e107c embed files that are still written)
EMBED_COLUMN_DOCS = {
    "embed/drug_similarity.parquet": {
        "dd": "drug-dose index", "drug": "drug", "dose": "dose (µM)",
        "rank": "rank of the other drug-dose by cos_pooled (1 = largest cosine), over every other drug-dose",
        "other_dd": "the other drug-dose's index", "other_drug": "the other drug", "other_dose": "its dose (µM)",
        "cos_pooled": "cosine of the pooled signatures: z clipped to +-10 where abs(z) >= 3 or log10 q < log10 Q_CUT, "
                      "0 elsewhere (empty when either signature is 0)",
        "cos_contexts": "cosine of the drug-doses' context vectors over the lines, concatenated",
        "n_shared_sig": "tokens called in both drug-doses with the same sign (DD_call)",
        "other_flags": "the flag ids of the other drug-dose (effects and tables, level dd)"},
    "embed/drugdoses.parquet": {
        "flags": "the flag ids of the drug-dose (effects and tables, level dd), '; '-joined"},
    "embed/drugs.parquet": {
        "flags": "the flag ids of the dose whose vector the drug gets"},
    "embed/broad_components.csv": {
        "top_pos_drugdoses": "the 5 drug-doses with the largest mean loading over their contexts on this component",
        "top_neg_drugdoses": "the 5 drug-doses with the smallest mean loading"}}

# ----------------------------------------------------------------------------- relations
# importers: validate.py (expressed_mask, read_sharing_pairs, read_sharing_source); query.py, vault.py (SAME_SIGN,
# SAME_SIGN_NOTE, NOVEL_COS, NOVEL_FDR); explorer.py (UNITS, COLUMN_DOCS)
NOVEL_COS = 0.5
NOVEL_FDR = 0.05
UNITS = ("rows = (token, partner) rows, each token's first partners by abs cos, so a pair can appear twice; pairs = "
         "distinct unordered token pairs")
SAME_SIGN = "same sign in both halves of the compounds"
SAME_SIGN_NOTE = "the halves share the lines and plates; only the compounds differ between them"
RELATIONS_COLUMN_DOCS = {"relations/gene_relations.parquet": {
    "evidence": "'half_rule_code <code>' (relations half_rule_code 2, 1 or 0; '' for -1)",
    "reproducible": "half_rule_code == 2: the same sign in the full space and in both halves, min abs half cos >= "
                    "REPRO_MIN and fdr <= REPRO_FDR",
    "n_lines_a": "lines not set in the core line flags line_cpm_lt_frac_median_line and line_cpm_lt_frac_pooled_cpm "
                 "for this token",
    "n_lines_b": "the same for the partner",
    "lines_shared": "lines counted for both tokens",
    "lines_jaccard": "lines_shared / lines counted for either token",
    "lineage_pair": "the flag pair_lines_restricted_jaccard_ge is set at the row",
    "lineage_p": "(1 + null pairs of the row's Jaccard bin with abs cos at least the row's) / (1 + null pairs of the "
                 "bin)"}}

# read-sharing copies (relations e1e107c; the pairs leave the stage for xref, 30-space 0.3)
READSHARE_PID = 95.0
READSHARE_KINDS = ("paralogue", "pseudogene", "read-through")
READSHARE_TEXT = {
    "paralogue": "near-identical paralogues ({pid:.0f}% protein identity): reads can be counted for either gene",
    "pseudogene": "a pseudogene and its parent gene (or two copies of one parent): reads can be counted for either "
                  "gene",
    "read-through": "{rt} is a read-through transcript that contains {part}: reads can be counted for either gene"}

def expressed_mask(out, gK):
    """(genes x lines bool, source text): the lines that truly express each gene - tensor/line_measured.npy (lines x
    genes, the mask behind tables n_lines_expressing), else tables/line_effects.parquet 'expressed'; (None, reason)
    when neither exists."""
    p = os.path.join(out, "tensor", "line_measured.npy")
    if os.path.exists(p):
        m = np.load(p, mmap_mode="r")
        if m.ndim == 2 and m.shape[1] >= gK:
            return np.ascontiguousarray(np.asarray(m[:, :gK], dtype=bool).T), "tensor/line_measured.npy"
    p = os.path.join(out, "tables", "line_effects.parquet")
    if os.path.exists(p):
        import pyarrow.parquet as pq
        if {"col", "line", "expressed"} <= set(pq.ParquetFile(p).schema_arrow.names):
            le = pd.read_parquet(p, columns=["col", "line", "expressed"])
            c = pd.to_numeric(le["col"], errors="coerce").fillna(-1).to_numpy(np.int64)
            ln = pd.to_numeric(le["line"], errors="coerce").fillna(-1).to_numpy(np.int64)
            L = int(ln.max()) + 1 if len(ln) else 0
            E = np.zeros((gK, max(L, 0)), dtype=bool)
            ok = (c >= 0) & (c < gK) & (ln >= 0)
            E[c[ok], ln[ok]] = le["expressed"].fillna(False).astype(bool).to_numpy()[ok]
            return E, "tables/line_effects.parquet expressed"
    return None, "not assessed (no tensor/line_measured.npy and no tables/line_effects.parquet)"


_PSEUDO_STEM = re.compile(r"^(.+?)P[0-9]*$")
_ONE_DIGIT = re.compile(r"^(.{5,}?)([0-9])$")
_PSEUDO_NAME = re.compile(r"^(\S+) pseudogene\b", re.I)


def _read_ann(out, ann):
    if ann is None:
        p = os.path.join(out, "reference", "annotations.parquet")
        if not os.path.exists(p):
            return None
        ann = pd.read_parquet(p)
    ann = ann.copy()
    if "col" not in ann:
        ann["col"] = np.arange(len(ann))
    return ann


def read_sharing_pairs(out, ann=None):
    """{(lo, hi): (kind, text)} for every pair of Tahoe genes (gene cols, lo < hi) whose reads can be counted for
    either gene (module docstring, 'Read-sharing copies'): kind 'paralogue' (reference/paralogues.parquet,
    max(identity, homology_identity) >= READSHARE_PID), 'pseudogene' (reference/annotations.parquet locus_type
    'pseudogene' and its parent, or two pseudogenes of one parent) or 'read-through' (locus_type 'readthrough' and
    its '-' parts); text = the alert reason. A pair matched by more than one rule keeps the first, in that order. ann:
    the annotations table (default: read from out); missing files or columns: those rules find nothing."""
    res = {}
    ann = _read_ann(out, ann)
    p = os.path.join(out, "reference", "paralogues.parquet")
    if os.path.exists(p):
        par = pd.read_parquet(p)
        if {"col_a", "col_b", "identity", "homology_identity"} <= set(par.columns):
            pid = np.fmax(pd.to_numeric(par["identity"], errors="coerce").to_numpy(np.float64),
                          pd.to_numeric(par["homology_identity"], errors="coerce").to_numpy(np.float64))
            ok = np.flatnonzero(pid >= READSHARE_PID)
            ca = par["col_a"].to_numpy(np.int64)[ok]
            cb = par["col_b"].to_numpy(np.int64)[ok]
            for x, y, v in sorted(zip(ca, cb, pid[ok]), key=lambda t: (min(t[0], t[1]), max(t[0], t[1]), -t[2])):
                if x != y:
                    k = (int(min(x, y)), int(max(x, y)))
                    if k not in res:
                        res[k] = ("paralogue", READSHARE_TEXT["paralogue"].format(pid=float(v)))
    if ann is None:
        return res
    col = pd.to_numeric(ann["col"], errors="coerce").fillna(-1).to_numpy(np.int64)

    def txt(c):
        return ann[c].fillna("").astype(str).to_numpy() if c in ann else np.array([""] * len(ann), dtype=object)
    sym, hs, lt, name = txt("symbol"), txt("hgnc_symbol"), txt("locus_type"), txt("name")
    c2s = {int(c): s_ for c, s_ in zip(col, sym)}
    s2c = {}
    for arr in (sym, hs):                                 # Tahoe's symbol first, then HGNC's
        for c, s_ in zip(col, arr):
            if s_ and c >= 0:
                s2c.setdefault(s_.upper(), int(c))
    parents = {}
    for i in np.flatnonzero(lt == "pseudogene"):
        c, P = int(col[i]), set()
        if c < 0:
            continue
        for s_ in dict.fromkeys(x.upper() for x in (sym[i], hs[i]) if x):
            m = _PSEUDO_STEM.match(s_)
            if not m:
                continue
            stem = m.group(1)
            if s2c.get(stem, c) != c:                     # symbol = parent + 'P' + digits
                P.add(s2c[stem])
                continue
            m2 = _ONE_DIGIT.match(stem)                   # a sibling differing in a last single digit
            if m2 and not m2.group(1)[-1].isdigit():
                for d in "0123456789":
                    sib = m2.group(1) + d
                    if d != m2.group(2) and s2c.get(sib, c) != c:
                        P.add(s2c[sib])
        m3 = _PSEUDO_NAME.match(name[i])                  # HGNC name 'X pseudogene N'
        if m3 and s2c.get(m3.group(1).upper(), c) != c:
            P.add(s2c[m3.group(1).upper()])
        if P:
            parents[c] = P
    pseudo = set()
    bypar = {}
    for c, P in parents.items():
        for q in P:
            pseudo.add((min(c, q), max(c, q)))
            bypar.setdefault(q, []).append(c)
    for q, cs in bypar.items():                           # two pseudogenes of one parent
        cs = sorted(set(cs))
        for i in range(len(cs)):
            for j in range(i + 1, len(cs)):
                pseudo.add((cs[i], cs[j]))
    for k in sorted(pseudo):
        res.setdefault(k, ("pseudogene", READSHARE_TEXT["pseudogene"]))
    for i in np.flatnonzero(lt == "readthrough"):
        c = int(col[i])
        if c < 0 or "-" not in sym[i]:
            continue
        for part in sym[i].split("-"):
            q = s2c.get(part.upper())
            if q is not None and q != c:
                k = (min(c, q), max(c, q))
                res.setdefault(k, ("read-through", READSHARE_TEXT["read-through"].format(rt=sym[i],
                                                                                      part=c2s.get(q) or part)))
    return res


def _source_status(out):
    """{source key: status} of reference/sources.json ({} when it cannot be read)."""
    try:
        with open(os.path.join(out, "reference", "sources.json"), encoding="utf-8") as fh:
            return {k: (v or {}).get("status", "") for k, v in json.load(fh).get("sources", {}).items()}
    except (OSError, ValueError):
        return {}


def read_sharing_source(out):
    """What read_sharing_pairs could use: 'Compara 112 + HGNC', 'HGNC only (paralogues not loaded)', 'Compara 112
    only (HGNC not loaded)', 'not assessed (HGNC and the Compara paralogues not loaded)' or 'not assessed (reference
    stage not run)'."""
    if not os.path.exists(os.path.join(out, "reference", "annotations.parquet")):
        return "not assessed (reference stage not run)"
    st = _source_status(out)
    hgnc = st.get("hgnc", "") in ("cached", "downloaded")
    par = os.path.exists(os.path.join(out, "reference", "paralogues.parquet"))
    rel_ = "112"
    try:
        from .reference import COMPARA
        m = re.search(r"release-(\d+)", COMPARA["url"])
        rel_ = m.group(1) if m else rel_
    except Exception:  # noqa: BLE001
        pass
    if par and hgnc:
        return f"Compara {rel_} + HGNC"
    if hgnc:
        return "HGNC only (paralogues not loaded)"
    if par:
        return f"Compara {rel_} only (HGNC not loaded)"
    return "not assessed (HGNC and the Compara paralogues not loaded)"

# ----------------------------------------------------------------------------- graph (importer: explorer.py)
_COV_WORDS = (("umi_per_cell", "UMI per cell vs plate (log2)"), ("genes_per_cell", "genes per cell vs plate (log2)"),
              ("cells", "cells vs plate (log2)"), ("composition", "composition shift (log2)"))
GRAPH_COLUMN_DOCS = {"graph/modules.parquet": {
    **{f"cov_{k}_r": f"Pearson r between the module's pooled z and {w} over the drug-doses with both values"
       for k, w in _COV_WORDS},
    **{f"cov_{k}_rho": f"Spearman (rank) r between the module's pooled z and {w} over the drug-doses with both values"
       for k, w in _COV_WORDS}}}
GRAPH_FILE_DOCS = {"graph/modules.gmt": "one token set per module arm ('module <m> +' / 'module <m> -'), members by "
                                        "abs axis_proj"}

# the names each converted module serves (tahoemap.<module>.__getattr__)
SERVED = {"embed": {"capped": "capped", "COLUMN_DOCS": "EMBED_COLUMN_DOCS"},
          "relations": {"expressed_mask": "expressed_mask", "read_sharing_pairs": "read_sharing_pairs",
                        "read_sharing_source": "read_sharing_source", "SAME_SIGN": "SAME_SIGN",
                        "SAME_SIGN_NOTE": "SAME_SIGN_NOTE", "NOVEL_COS": "NOVEL_COS", "NOVEL_FDR": "NOVEL_FDR",
                        "UNITS": "UNITS", "COLUMN_DOCS": "RELATIONS_COLUMN_DOCS"},
          "graph": {"COLUMN_DOCS": "GRAPH_COLUMN_DOCS", "FILE_DOCS": "GRAPH_FILE_DOCS"}}


def served(module, name):
    """The value tahoemap.<module>.<name> serves (AttributeError for a name the module does not serve)."""
    attr = SERVED.get(module, {}).get(name)
    if attr is None:
        raise AttributeError(f"module 'tahoemap.{module}' has no attribute {name!r}")
    return globals()[attr]
